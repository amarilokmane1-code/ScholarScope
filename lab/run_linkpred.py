"""
Author: Lokmane AMARI

run_linkpred.py - runs the complete link-prediction study and saves lab/results/linkpred.json.

  1. retrospective test : models fit on split A, evaluated on split B (+ bootstrap 95% CIs)
  2. prospective test   : features from 2021-2025 only, scored against the papers that were
                          really published in 2026 (fetched from OpenAlex, cached)
  3. forecast           : the most likely new collaborations from 2026 on.
Usage:  python lab/run_linkpred.py
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fetch import works_of  # noqa: E402
from linkpred import (FEATURES, Window, describe, evaluate, features, make_split,  # noqa: E402
                      predict_future, scores)

DATA = json.loads((HERE / "data" / "lab_dataset.json").read_text(encoding="utf-8"))
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
RNG = np.random.default_rng(42)
B_BOOT = 1000


def bootstrap(y, score_sets, ref=None, other=None):
    """95% bootstrap CIs of the average precision of each scorer; optionally the paired
    difference AP(ref) - AP(other) and the share of resamples where it is <= 0."""
    n = len(y)
    aps = {k: [] for k in score_sets}
    diff = []
    for _ in range(B_BOOT):
        i = RNG.integers(0, n, n)
        if y[i].sum() == 0:
            continue
        cur = {k: average_precision_score(y[i], s[i]) for k, s in score_sets.items()}
        for k in score_sets:
            aps[k].append(cur[k])
        if ref:
            diff.append(cur[ref] - cur[other])
    ci = {k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
          for k, v in aps.items()}
    res = {"ap_ci95": ci}
    if ref:
        d = np.array(diff)
        res["paired"] = {"compare": f"{ref} - {other}", "mean_diff": round(float(d.mean()), 4),
                         "ci95": [round(float(np.percentile(d, 2.5)), 4),
                                  round(float(np.percentile(d, 97.5)), 4)],
                         "share_le_0": round(float((d <= 0).mean()), 4)}
    return res


def col(X, f):
    return X[:, FEATURES.index(f)]


def main():
    names = DATA["authors"]
    # ---------------------------------------------------------- 1. retrospective
    A = make_split(DATA, (2014, 2018), (2019, 2021))
    B = make_split(DATA, (2018, 2022), (2023, 2025))
    retro, fitted = evaluate(A, B)
    sets = {"logistic": fitted["logistic"].predict_proba(B["X"])[:, 1],
            "aa_decay": col(B["X"], "aa_decay"), "adamic_adar": col(B["X"], "adamic_adar"),
            "katz": col(B["X"], "katz")}
    retro["bootstrap"] = bootstrap(B["y"], sets, ref="aa_decay", other="adamic_adar")
    retro["bootstrap_model_vs_aa"] = bootstrap(B["y"], {k: sets[k] for k in ("logistic", "adamic_adar")},
                                               ref="logistic", other="adamic_adar")["paired"]
    coef = fitted["logistic"].named_steps["logisticregression"].coef_[0]
    retro["logistic_coefficients"] = {f: round(float(c), 3) for f, c in zip(FEATURES, coef)}

    # ------------------------------------------- 2. prospective (2026, never seen)
    train = (2021, 2025)
    fut = predict_future(DATA, fitted["logistic"], train, names=names, seeds=DATA["seed"])
    works26 = works_of(fut["core"], 2026, HERE / "data" / "works_2026.json")
    linked26 = set()
    for auth in works26.values():
        a = [x for x in auth if x in fut["core"]]
        linked26 |= {frozenset((u, v)) for i, u in enumerate(a) for v in a[i + 1:]}
    y26 = np.array([frozenset(p) in linked26 for p in fut["pairs"]], dtype=int)
    win = Window(DATA, *train)
    X26 = features(win, fut["pairs"])
    pros = {"train_years": list(train), "label_year": 2026,
            "active_researchers": len(fut["core"]), "candidate_pairs": len(fut["pairs"]),
            "works_2026_fetched": len(works26), "new_links_2026": int(y26.sum()),
            "positive_rate": round(float(y26.mean()), 5)}
    if y26.sum():
        pros["logistic"] = scores(y26, fut["scores"])
        pros["gboost"] = scores(y26, fitted["gboost"].predict_proba(X26)[:, 1])
        for f in ("aa_decay", "adamic_adar", "katz", "cn", "pref_attach"):
            pros[f] = scores(y26, col(X26, f))
        pros["random"] = {"ap": round(float(y26.mean()), 5), "auc": 0.5}
        # how many of the top-k forecasts actually happened in 2026
        order = np.argsort(-fut["scores"], kind="stable")
        pros["hits_top"] = {k: int(y26[order[:k]].sum()) for k in (10, 25, 50, 100)}
        pros["hits_examples"] = [
            {"a": names.get(fut["pairs"][i][0]), "b": names.get(fut["pairs"][i][1]),
             "rank": int(r + 1)} for r, i in enumerate(order[:100]) if y26[i]][:10]

    # ----------------------------------------------------------- 3. forecast
    # Forecast lists: only pairs that NEVER co-authored anywhere in the data (2014-2025), so
    # the list contains genuinely new collaborations, not renewed ones.
    ever = {frozenset(e) for e in Window(DATA, 2014, 2025).G.edges}
    fresh = [r for r in fut["ranked"] if frozenset((r["a"], r["b"])) not in ever]
    seeds = set(DATA["seed"])
    keep = ("a_name", "b_name", "score", "already_in_2026")
    for r in fresh:
        r["already_in_2026"] = frozenset((r["a"], r["b"])) in linked26
    res = {"split_A": describe(A), "split_B": describe(B), "retrospective": retro,
           "prospective_2026": pros,
           "forecast_never_linked_pairs": len(fresh),
           "forecast_top": [{k: r[k] for k in keep} for r in fresh[:25]],
           "forecast_seed": [{k: r[k] for k in keep} for r in fresh
                             if r["a"] in seeds or r["b"] in seeds][:25]}
    (OUT / "linkpred.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("split_A", "split_B", "prospective_2026")},
                     ensure_ascii=False, indent=1))
    print(json.dumps(retro["bootstrap"], indent=1), retro["bootstrap_model_vs_aa"])
    print(json.dumps(res["forecast_seed"][:10], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
