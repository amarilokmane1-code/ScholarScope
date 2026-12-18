"""
Author: Lokmane AMARI

linkpred.py - "Who will collaborate next?"  Temporal link prediction on the co-authorship graph.

Problem (Liben-Nowell & Kleinberg, 2007): given the co-authorship graph observed in a training
window [t0, t1], rank the pairs of researchers who have NEVER written together by their
likelihood of co-authoring a paper in the following label window [l0, l1].

Protocol (no look-ahead):
  * core researchers  = >= 2 papers in the training window and >= 1 in the label window
  * candidates        = every pair of core researchers not linked in the training graph
  * positives         = candidates that co-author at least one paper in the label window
  * split A (fit)     = train 2014-2018 -> labels 2019-2021   (the models are trained here)
  * split B (test)    = train 2018-2022 -> labels 2023-2025   (never seen during training)
  * prospective test  = train 2021-2025 -> papers actually published in 2026 (fetched separately,
                        after the predictions are computed from data <= 2025 only)

Predictors: 8 classic structural scores (common neighbours, Jaccard, Adamic-Adar, resource
allocation, preferential attachment, Katz, shortest-path, time-decayed Adamic-Adar), semantic
similarity (topics, fields, institution), activity, and two learned models (logistic regression,
gradient boosting) with an ablation over the feature groups.
"""
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ["cn", "jaccard", "adamic_adar", "resource_alloc", "pref_attach", "katz",
            "inv_path", "aa_decay", "topic_cos", "field_cos", "same_inst", "act_min",
            "act_max", "recent_min"]
GROUPS = {"structure": FEATURES[:8], "semantic": FEATURES[8:11], "activity": FEATURES[11:]}
HEURISTICS = FEATURES[:8]
KATZ_BETA, DECAY_TAU = 0.05, 2.0


# ------------------------------------------------------------------ data access
def papers(data):
    """(work_id, year, [author ids], topic, field, [institution ids]) for every work."""
    for wid, w in data["works"].items():
        if not w[1]:
            continue
        auth = list(dict.fromkeys(a for a, _, _ in w[9]))
        insts = [i for _, _, i in w[9]]
        yield wid, int(w[1][:4]), auth, w[6], w[7], insts


class Window:
    """Everything known about the researchers in the years [y0, y1]."""

    def __init__(self, data, y0, y1):
        self.y0, self.y1 = y0, y1
        self.G = nx.Graph()
        self.n_papers, self.recent = Counter(), Counter()
        self.topics, self.fields = defaultdict(Counter), defaultdict(Counter)
        self.inst = defaultdict(Counter)
        for wid, y, auth, topic, field, insts in papers(data):
            if not y0 <= y <= y1:
                continue
            for a, i in zip(auth, insts):
                self.n_papers[a] += 1
                if y >= y1 - 1:
                    self.recent[a] += 1
                if topic:
                    self.topics[a][topic] += 1
                if field:
                    self.fields[a][field] += 1
                if i:
                    self.inst[a][i] += 1
                self.G.add_node(a)
            for a, b in combinations(auth, 2):
                if self.G.has_edge(a, b):
                    e = self.G[a][b]
                    e["weight"] += 1
                    e["last"] = max(e["last"], y)
                else:
                    self.G.add_edge(a, b, weight=1, last=y)

    def pairs_in(self, nodes):
        """Co-authored pairs (frozensets) restricted to `nodes`."""
        return {frozenset(e) for e in self.G.edges if e[0] in nodes and e[1] in nodes}


# --------------------------------------------------------------- feature engine
def _cos(c1, c2):
    if not c1 or not c2:
        return 0.0
    dot = sum(v * c2.get(k, 0) for k, v in c1.items())
    return dot / math.sqrt(sum(v * v for v in c1.values()) * sum(v * v for v in c2.values()))


def features(win, pairs):
    """Feature matrix (len(pairs) x len(FEATURES)) computed ONLY from the window `win`."""
    G, T = win.G, win.y1
    nodes = sorted({x for p in pairs for x in p})
    # Katz (paths of length 2..4) on the whole training graph, rows of the candidate nodes only
    order = list(G.nodes)
    idx = {n: i for i, n in enumerate(order)}
    A = nx.to_scipy_sparse_array(G, nodelist=order, weight=None, format="csr").astype(float)
    rows = sp.csr_array(A[[idx[n] for n in nodes]])
    A2 = rows @ A
    A3 = A2 @ A
    A4 = A3 @ A
    K = (KATZ_BETA ** 2) * A2 + (KATZ_BETA ** 3) * A3 + (KATZ_BETA ** 4) * A4
    K = K.tocsr()
    krow = {n: i for i, n in enumerate(nodes)}
    # shortest paths (cut at 4 hops) from every candidate node
    spl = {n: nx.single_source_shortest_path_length(G, n, cutoff=4) for n in nodes}
    deg = dict(G.degree)
    nbr = {n: set(G[n]) for n in nodes}
    inst = {n: (win.inst[n].most_common(1)[0][0] if win.inst[n] else None) for n in nodes}

    def decay(a, b):
        return math.exp(-(T - G[a][b]["last"]) / DECAY_TAU)

    X = np.zeros((len(pairs), len(FEATURES)))
    for r, (u, v) in enumerate(pairs):
        common = nbr[u] & nbr[v]
        union = nbr[u] | nbr[v]
        aa = sum(1 / math.log(deg[z]) for z in common if deg[z] > 1)
        ra = sum(1 / deg[z] for z in common)
        aad = sum(decay(u, z) * decay(v, z) / math.log(deg[z]) for z in common if deg[z] > 1)
        d = spl[u].get(v)
        X[r] = [len(common), len(common) / len(union) if union else 0, aa, ra,
                math.log1p(deg[u] * deg[v]), K[krow[u], idx[v]],
                1 / d if d else 0, aad,
                _cos(win.topics[u], win.topics[v]), _cos(win.fields[u], win.fields[v]),
                float(inst[u] is not None and inst[u] == inst[v]),
                math.log1p(min(win.n_papers[u], win.n_papers[v])),
                math.log1p(max(win.n_papers[u], win.n_papers[v])),
                min(win.recent[u], win.recent[v])]
    return X


# ------------------------------------------------------------------- one split
def make_split(data, train, label, min_train=2, min_label=1):
    """Candidates, features and labels for one temporal split."""
    tr, lb = Window(data, *train), Window(data, *label)
    core = {a for a, n in tr.n_papers.items() if n >= min_train and lb.n_papers[a] >= min_label}
    core &= set(tr.G.nodes)
    cand = [(u, v) for u, v in combinations(sorted(core), 2) if not tr.G.has_edge(u, v)]
    new = lb.pairs_in(core)
    y = np.array([frozenset(p) in new for p in cand], dtype=int)
    return {"train": train, "label": label, "core": core, "pairs": cand,
            "X": features(tr, cand), "y": y, "window": tr}


def precision_at(y, s, k):
    top = np.argsort(-s, kind="stable")[:k]
    return float(y[top].mean())


def scores(y, s):
    k = max(10, int(y.sum()))          # R-precision style: k = number of true new links
    return {"auc": round(float(roc_auc_score(y, s)), 4),
            "ap": round(float(average_precision_score(y, s)), 4),
            "p_at_100": round(precision_at(y, s, 100), 4),
            "r_precision": round(precision_at(y, s, k), 4)}


def models():
    return {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(
            C=0.5, class_weight="balanced", max_iter=2000)),
        "gboost": HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_leaf_nodes=15, l2_regularization=1.0,
            class_weight="balanced", random_state=0),
    }


def cols(names):
    return [FEATURES.index(f) for f in names]


def evaluate(fit, test):
    """Heuristics + learned models (fit on split A, evaluated on split B) + ablation."""
    out = {"heuristics": {}, "models": {}, "ablation": {}}
    for f in HEURISTICS:
        out["heuristics"][f] = scores(test["y"], test["X"][:, FEATURES.index(f)])
    out["random"] = {"ap": round(float(test["y"].mean()), 4), "auc": 0.5}
    fitted = {}
    for name, m in models().items():
        m.fit(fit["X"], fit["y"])
        fitted[name] = m
        out["models"][name] = scores(test["y"], m.predict_proba(test["X"])[:, 1])
    ablations = {"structure": GROUPS["structure"],
                 "structure+semantic": GROUPS["structure"] + GROUPS["semantic"],
                 "structure+activity": GROUPS["structure"] + GROUPS["activity"],
                 "semantic+activity": GROUPS["semantic"] + GROUPS["activity"],
                 "all": FEATURES}
    for name, fs in ablations.items():
        m = models()["gboost"]
        m.fit(fit["X"][:, cols(fs)], fit["y"])
        out["ablation"][name] = scores(test["y"], m.predict_proba(test["X"][:, cols(fs)])[:, 1])
    return out, fitted


def describe(split):
    return {"train_years": list(split["train"]), "label_years": list(split["label"]),
            "core_researchers": len(split["core"]), "candidate_pairs": len(split["pairs"]),
            "new_links": int(split["y"].sum()),
            "positive_rate": round(float(split["y"].mean()), 5)}


def predict_future(data, model, train, min_train=2, names=None, seeds=(), top=25):
    """Rank the never-linked pairs of currently active researchers (>= min_train papers in
    `train`, at least one in its last 2 years). Returns pairs, scores and the window."""
    tr = Window(data, *train)
    core = {a for a, n in tr.n_papers.items() if n >= min_train and tr.recent[a] >= 1}
    cand = [(u, v) for u, v in combinations(sorted(core), 2) if not tr.G.has_edge(u, v)]
    s = model.predict_proba(features(tr, cand))[:, 1]
    order = np.argsort(-s, kind="stable")
    names = names or {}
    ranked = [{"a": cand[i][0], "b": cand[i][1], "a_name": names.get(cand[i][0], cand[i][0]),
               "b_name": names.get(cand[i][1], cand[i][1]), "score": round(float(s[i]), 4)}
              for i in order]
    seed_set = set(seeds)
    return {"core": core, "pairs": cand, "scores": s, "ranked": ranked,
            "top": ranked[:top],
            "top_with_seed": [r for r in ranked if r["a"] in seed_set or r["b"] in seed_set][:top]}
