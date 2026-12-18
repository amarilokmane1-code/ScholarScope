"""
Author: Lokmane AMARI

world_model.py - analysis and forecasting of the world network of science (v4).

1. Indicators per country and year: output, share of world output, open-access share,
   international collaboration rate (share of a country's papers co-signed with any of the
   other egos), revealed comparative advantage (RCA) by field.
2. The world co-authorship network of each year: nodes = countries, edge weight = papers
   co-signed. Symmetry check: n(C,D) seen from C must equal n(D,C) seen from D.
3. Forecasting the international collaboration of every pair of countries two years ahead,
   with a GRAVITY MODEL (the classic model of trade, here of science): the expected flow between
   i and j grows with their masses and their past ties,
        log E[n_ij(t+2)] = b0 + b1 log n_ij(t) + b2 log n_ij(t-1) + b3 log n_ij(t-3)
                         + b4 log M_i(t) + b5 log M_j(t) + b6 same_region + b7 growth_i + b8 growth_j
   fitted as a Poisson GLM on target years 2018-2023 and tested OUT OF TIME on 2024 and 2025,
   against 3 baselines (last value, linear trend, compound growth of the last 3 years).
   Then the model is refit on everything and forecasts 2027 (2026 is still being indexed),
   with 80% intervals taken from the backtest errors.

Writes world/results/world_results.json.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
from scipy.stats import spearmanr
from sklearn.linear_model import PoissonRegressor

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
H = 2                                       # forecast horizon (years)


def load():
    w = json.loads((HERE / "data" / "world.json").read_text(encoding="utf-8"))
    meta = {c["iso2"]: c for c in json.loads((HERE / "data" / "countries.json")
                                             .read_text(encoding="utf-8"))}
    for k in ("output", "oa", "collab", "fields", "world_total", "with_country"):
        w[k] = {int(y): v for y, v in w[k].items()}
    return w, meta


def pair_counts(w, y):
    """n(C,D) for every unordered pair with at least one ego, symmetrised when both are egos."""
    col, egos = w["collab"][y], set(w["egos"])
    out = {}
    for c, row in col.items():
        for d, n in row.items():
            if d == c or not d.isalpha() or len(d) != 2:
                continue
            key = tuple(sorted((c, d)))
            if d in egos:
                out[key] = max(out.get(key, 0), n)   # both directions seen: identical (checked)
            else:
                out[key] = n
    return out


def symmetry(w):
    egos, bad, tot = w["egos"], [], 0
    for y, col in w["collab"].items():
        for a in egos:
            for b in egos:
                if a < b:
                    x, z = col[a].get(b, 0), col[b].get(a, 0)
                    tot += 1
                    if x != z:
                        bad.append(abs(x - z) / max(x, z))
    return {"pairs_checked": tot, "exact": tot - len(bad),
            "max_rel_diff": round(max(bad), 5) if bad else 0.0}


def indicators(w, meta):
    years = sorted(w["output"])
    last = years[-1]
    out = {}
    for c in w["egos"]:
        o = {y: w["output"][y].get(c, 0) for y in years}
        oa = {y: w["oa"][y].get(c, 0) for y in years}
        intl = {}
        for y, col in w["collab"].items():
            partners = sum(n for d, n in col[c].items() if d != c and d.isalpha())
            intl[y] = partners
        n_partners = sum(1 for d, n in w["collab"][last][c].items() if d != c and n > 0)
        top = sorted(((d, n) for d, n in w["collab"][last][c].items() if d != c and d.isalpha()),
                     key=lambda t: -t[1])[:5]
        out[c] = {"name": meta.get(c, {}).get("name", c),
                  "region": meta.get(c, {}).get("region", ""),
                  "output": o, "share": {y: o[y] / w["with_country"][y] for y in years},
                  "oa_share": {y: (oa[y] / o[y] if o[y] else None) for y in years},
                  "partner_links": intl, "n_partners": n_partners,
                  "top_partners": [[d, n] for d, n in top],
                  "cagr_10y": (o[last] / o[last - 10]) ** 0.1 - 1 if o[last - 10] else None}
    # RCA: share of field f in country c / share of f in the world
    rca = {}
    for y, F in w["fields"].items():
        wt = sum(F["WORLD"].values())
        for c in w["egos"]:
            ct = sum(F[c].values())
            rca.setdefault(c, {})[y] = {f: round((F[c].get(f, 0) / ct) / (n / wt), 3)
                                       for f, n in F["WORLD"].items() if ct and n}
    return out, rca


def networks(w, meta):
    res = {}
    for y in sorted(w["collab"]):
        G = nx.Graph()
        egos = w["egos"]
        for (a, b), n in pair_counts(w, y).items():
            if a in egos and b in egos and n > 0:
                G.add_edge(a, b, weight=n, dist=1 / n)
        bt = nx.betweenness_centrality(G, weight="dist")
        st = dict(G.degree(weight="weight"))
        res[y] = {"strength": st, "betweenness": bt,
                  "density": nx.density(G), "edges": G.number_of_edges()}
    return res


# ------------------------------------------------------------------ forecasting
def series(w, meta):
    """pair -> {year: n}; country -> {year: output}"""
    S = defaultdict(dict)
    for y in w["collab"]:
        for k, n in pair_counts(w, y).items():
            S[k][y] = n
    M = {c: {y: w["output"][y].get(c, 0) for y in w["output"]} for c in meta}
    return S, M


def feats(S, M, meta, pair, t):
    """features from years <= t only."""
    s = S[pair]
    lg = lambda v: math.log1p(v)
    n0, n1, n3 = s.get(t, 0), s.get(t - 1, 0), s.get(t - 3, 0)
    a, b = pair
    ma, mb = M.get(a, {}).get(t, 0), M.get(b, {}).get(t, 0)
    ga = lg(ma) - lg(M.get(a, {}).get(t - 3, 0))
    gb = lg(mb) - lg(M.get(b, {}).get(t - 3, 0))
    same = float(meta.get(a, {}).get("region") == meta.get(b, {}).get("region"))
    return [lg(n0), lg(n1), lg(n3), lg(ma), lg(mb), same, ga, gb, lg(n0) - lg(n3)]


FEATS = ["log n(t)", "log n(t-1)", "log n(t-3)", "log mass i", "log mass j", "same region",
         "growth i (3y)", "growth j (3y)", "pair growth (3y)"]


def baselines(s, t):
    n0, n1, n3 = s.get(t, 0), s.get(t - 1, 0), s.get(t - 3, 0)
    trend = max(0.0, n0 + H * (n0 - n3) / 3)
    cagr = n0 * ((n0 / n3) ** (H / 3)) if n3 > 0 and n0 > 0 else n0
    return {"last_value": n0, "linear_trend": trend, "compound_growth": cagr}


def dataset(S, M, meta, targets, min_n=20):
    X, y, P, B, T = [], [], [], [], []
    for pair, s in S.items():
        for tt in targets:
            t = tt - H
            if s.get(t, 0) < min_n or t - 3 not in s:
                continue
            X.append(feats(S, M, meta, pair, t))
            y.append(s.get(tt, 0))
            P.append(pair)
            B.append(baselines(s, t))
            T.append(tt)
    return np.array(X), np.array(y, float), P, B, T


def metrics(y, p):
    p = np.asarray(p, float)
    ape = np.abs(p - y) / np.maximum(y, 1)
    return {"mape": round(float(np.median(ape)) * 100, 2),
            "wape": round(float(np.abs(p - y).sum() / y.sum()) * 100, 2),
            "spearman_growth": None, "total_error_pct": round(float((p.sum() - y.sum()) / y.sum() * 100), 2)}


def evaluate(S, M, meta, w):
    out = {}
    for test in (2024, 2025):
        tr = list(range(2018, test - H + 1))         # targets whose features & labels are past
        Xtr, ytr, *_ = dataset(S, M, meta, tr)
        Xte, yte, P, B, T = dataset(S, M, meta, [test])
        m = PoissonRegressor(alpha=1e-4, max_iter=3000).fit(Xtr, ytr)
        pred = {"gravity_poisson": m.predict(Xte)}
        for k in B[0]:
            pred[k] = np.array([b[k] for b in B])
        base_now = np.array([S[p].get(test - H, 0) for p in P])
        res = {}
        for k, p in pred.items():
            r = metrics(yte, p)
            # does the method rank the pairs by how much they GROW? (the hard part)
            r["spearman_growth"] = round(float(spearmanr(p / base_now, yte / base_now)[0]), 4) \
                if k != "last_value" else 0.0
            res[k] = r
        logr = np.log(yte / np.maximum(pred["gravity_poisson"], 1))
        out[test] = {"pairs": len(yte), "train_samples": len(ytr), "methods": res,
                     "log_ratio_q": [round(float(q), 4) for q in np.quantile(logr, [0.1, 0.5, 0.9])]}
        if test == 2025:
            out["coef"] = dict(zip(FEATS, [round(float(c), 4) for c in m.coef_]))
    return out


def forecast(S, M, meta, w, ev):
    last = max(w["collab"])
    Xtr, ytr, *_ = dataset(S, M, meta, list(range(2018, last + 1)))
    m = PoissonRegressor(alpha=1e-4, max_iter=3000).fit(Xtr, ytr)
    q10, _, q90 = ev[last]["log_ratio_q"]
    rows = []
    for pair, s in S.items():
        if s.get(last, 0) < 50 or last - 3 not in s:
            continue
        f = float(m.predict(np.array([feats(S, M, meta, pair, last)]))[0])
        n = s[last]
        rows.append({"a": pair[0], "b": pair[1], "n_2025": n, "f_2027": round(f, 1),
                     "lo": round(f * math.exp(q10), 1), "hi": round(f * math.exp(q90), 1),
                     "growth": round(f / n - 1, 4),
                     "hist": {y: s.get(y, 0) for y in sorted(w["collab"])}})
    rows.sort(key=lambda r: -r["f_2027"])
    return rows


def main():
    w, meta = load()
    RES.mkdir(exist_ok=True)
    sym = symmetry(w)
    ind, rca = indicators(w, meta)
    net = networks(w, meta)
    S, M = series(w, meta)
    ev = evaluate(S, M, meta, w)
    fc = forecast(S, M, meta, w, ev)
    years = sorted(w["output"])
    res = {"crawled_on": w.get("crawled_on"), "egos": w["egos"], "symmetry": sym,
           "world_total": w["world_total"], "with_country": w["with_country"], "indicators": ind, "rca": rca,
           "field_names": w["field_names"],
           "network": {y: {"strength": v["strength"], "betweenness": v["betweenness"],
                           "density": round(v["density"], 4), "edges": v["edges"]}
                       for y, v in net.items()},
           "evaluation": ev, "forecast_2027": fc,
           "pairs_2025": [[a, b, n] for (a, b), n in sorted(pair_counts(w, years[-1]).items(),
                                                           key=lambda kv: -kv[1])]}
    (RES / "world_results.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print("symmetry", sym)
    for t in (2024, 2025):
        print(t, ev[t]["pairs"], {k: (v["wape"], v["total_error_pct"], v["spearman_growth"])
                                  for k, v in ev[t]["methods"].items()})
    print("coef", ev["coef"])
    print("top forecasts", [(r["a"], r["b"], r["n_2025"], r["f_2027"]) for r in fc[:5]])
    fast = sorted([r for r in fc if r["n_2025"] >= 2000], key=lambda r: -r["growth"])[:8]
    print("fastest", [(r["a"], r["b"], r["n_2025"], r["f_2027"]) for r in fast])


if __name__ == "__main__":
    main()
