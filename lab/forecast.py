"""
Author: Lokmane AMARI

forecast.py - "How many citations will a paper receive next year?"

Every (paper, year t) pair is one sample. The features use ONLY the citation history up to t-1
and static attributes known at publication time; the target is the number of citations
received in year t (OpenAlex counts_by_year).

Out-of-time evaluation (no look-ahead):
  * fit        : target years 2016-2023
  * validation : 2024   (used once, to pick the model reported as "best")
  * test       : 2025   (models refit on 2016-2024)
  * hold-out   : 2026   (models refit on 2016-2025; 2026 is almost complete on 18/12/2026)
Baselines: last year, mean of the last 2 years, linear trend. Models: Poisson GLM and gradient
boosting with Poisson loss; 80% prediction intervals by quantile gradient boosting.
Then: 2027 forecasts of the citations of the papers of each seed researcher.
Usage:  python lab/forecast.py      (writes lab/results/forecast.json)
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
LAST = 2026


def series(data):
    """{work: {"year": y, "c": {year: count}, static attributes}}."""
    fields = Counter(w[7] for w in data["works"].values())
    top_fields = [f for f, _ in fields.most_common(6)]
    out = {}
    for wid, w in data["works"].items():
        if not w[1]:
            continue
        out[wid] = {"year": int(w[1][:4]), "c": dict((y, n) for y, n in data["cby"].get(wid, [])),
                    "n_auth": len(w[9]), "n_refs": data.get("n_refs", {}).get(wid, 0),
                    "field": [float(w[7] == f) for f in top_fields],
                    "authors": [a for a, _, _ in w[9]]}
    return out, top_fields


def feats(s, t):
    """Features of a paper for target year t (history <= t-1 only)."""
    c = s["c"]
    c1, c2, c3 = (c.get(t - k, 0) for k in (1, 2, 3))
    cum = sum(v for y, v in c.items() if y <= t - 1)
    age = t - s["year"]
    return [age, np.log1p(c1), np.log1p(c2), np.log1p(c3), np.log1p(cum),
            np.log1p(c1) - np.log1p(c2), np.log1p(s["n_auth"]), np.log1p(s["n_refs"]),
            *s["field"]], (c1, c2)


def samples(S, years):
    X, y, naive, ids, yrs = [], [], [], [], []
    for wid, s in S.items():
        for t in years:
            if t - 1 < s["year"]:            # need at least one observed year
                continue
            f, (c1, c2) = feats(s, t)
            X.append(f); y.append(s["c"].get(t, 0)); naive.append((c1, c2))
            ids.append(wid); yrs.append(t)
    return np.array(X), np.array(y, float), np.array(naive, float), ids, np.array(yrs)


def models():
    return {
        "poisson_glm": make_pipeline(StandardScaler(), PoissonRegressor(alpha=1e-3, max_iter=3000)),
        "gboost_poisson": HistGradientBoostingRegressor(loss="poisson", max_iter=400,
                                                        learning_rate=0.05, max_leaf_nodes=15,
                                                        l2_regularization=1.0, random_state=0),
    }


def quantile_models():
    return {q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300,
                                             learning_rate=0.05, max_leaf_nodes=15,
                                             random_state=0) for q in (0.1, 0.9)}


def metrics(y, p):
    return {"mae": round(float(np.mean(np.abs(y - p))), 3),
            "rmse": round(float(np.sqrt(np.mean((y - p) ** 2))), 3),
            "spearman": round(float(spearmanr(y, p).statistic), 4),
            "total_error_pct": round(float(100 * (p.sum() - y.sum()) / y.sum()), 2)}


def run_year(S, fit_years, test_year):
    X, y, _, _, _ = samples(S, fit_years)
    Xt, yt, nv, ids, _ = samples(S, [test_year])
    preds = {"last_year": nv[:, 0], "mean_2y": nv.mean(1),
             "trend": np.clip(2 * nv[:, 0] - nv[:, 1], 0, None)}
    for name, m in models().items():
        m.fit(X, y)
        preds[name] = m.predict(Xt)
    res = {"n_train": len(y), "n_test": len(yt),
           "methods": {k: metrics(yt, v) for k, v in preds.items()}}
    lo, hi = (m.fit(X, y).predict(Xt) for m in quantile_models().values())
    res["interval80_coverage"] = round(float(np.mean((yt >= np.floor(lo)) & (yt <= np.ceil(hi)))), 3)
    return res, preds, yt, ids


def main():
    data = json.loads((HERE / "data" / "lab_dataset.json").read_text(encoding="utf-8"))
    names = data["authors"]
    S, top_fields = series(data)
    out = {"papers": len(S), "fields": top_fields}

    # validation 2024 -> choose the model, then test 2025 and hold-out 2026
    val, _, _, _ = run_year(S, range(2016, 2024), 2024)
    # The forecasts reported below are PORTFOLIO TOTALS (all the papers of a researcher), so the
    # model is chosen on the validation year by the error on the total (MAE favours the median
    # paper and is reported too: on single papers the naive last-year baseline is hard to beat).
    best = min(val["methods"], key=lambda k: abs(val["methods"][k]["total_error_pct"]))
    out["validation_2024"] = val
    out["chosen_on_validation"] = best
    out["selection_criterion"] = "smallest |error on the total| in the validation year 2024"
    test, p25, y25, ids25 = run_year(S, range(2016, 2025), 2025)
    out["test_2025"] = test
    hold, p26, y26, ids26 = run_year(S, range(2016, 2026), 2026)
    out["holdout_2026"] = hold

    # portfolio check per seed researcher (2025 test year, chosen model vs naive)
    port = {}
    for sid in data["seed"]:
        m = np.array([sid in S[w]["authors"] for w in ids25])
        port[names[sid]] = {"papers": int(m.sum()), "actual_2025": int(y25[m].sum()),
                            "forecast_2025": round(float(p25[best][m].sum()), 1),
                            "naive_2025": int(p25["last_year"][m].sum())}
    out["seed_portfolio_2025"] = port

    # empirical 80% interval for a portfolio total: ratio actual / forecast of the chosen model
    # on every seed and every backtest year 2022-2026 (each year forecast from the past only)
    ratios = []
    for t in range(2022, LAST + 1):
        _, pt, yt, it = run_year(S, range(2016, t), t)
        for sid in data["seed"]:
            mk = np.array([sid in S[w]["authors"] for w in it])
            if pt[best][mk].sum() > 0:
                ratios.append(float(yt[mk].sum() / pt[best][mk].sum()))
    lo_r, hi_r = np.percentile(ratios, [10, 90])
    out["portfolio_ratio_backtest"] = {"n": len(ratios), "p10": round(float(lo_r), 3),
                                       "p90": round(float(hi_r), 3),
                                       "median": round(float(np.median(ratios)), 3)}

    # forecast 2027 from history <= 2026 (model refit on every year up to 2026)
    X, y, _, _, _ = samples(S, range(2016, LAST + 1))
    m = models()[best].fit(X, y) if best in models() else None
    fc = {}
    for sid in data["seed"]:
        ws = [w for w, s in S.items() if sid in s["authors"]]
        F = np.array([feats(S[w], LAST + 1)[0] for w in ws])
        point = m.predict(F) if m is not None else np.array([S[w]["c"].get(LAST, 0) for w in ws])
        fc[names[sid]] = {"papers": len(ws), "observed_2026": int(sum(S[w]["c"].get(LAST, 0) for w in ws)),
                          "forecast_2027": round(float(point.sum()), 1),
                          "interval80": [round(float(point.sum() * lo_r), 1),
                                         round(float(point.sum() * hi_r), 1)]}
    out["seed_forecast_2027"] = fc
    # history of the seeds' portfolios (for the figure)
    out["seed_history"] = {names[sid]: {y: int(sum(S[w]["c"].get(y, 0) for w in S
                                                    if sid in S[w]["authors"]))
                                        for y in range(2015, LAST + 1)} for sid in data["seed"]}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "forecast.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("papers", "chosen_on_validation", "validation_2024",
                                          "test_2025", "holdout_2026", "seed_portfolio_2025",
                                          "seed_forecast_2027")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
