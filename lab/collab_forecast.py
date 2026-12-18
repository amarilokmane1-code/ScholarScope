"""
Author: Lokmane AMARI

collab_forecast.py - "Who will they collaborate with next?" for ANY researcher in OpenAlex.

    python lab/collab_forecast.py --names "Vincenzo Moscato" "Flora Amato"
    python lab/collab_forecast.py --data lab/data/lab_dataset.json      # offline, existing crawl

Self-validating forecasts: the tool crawls the researcher(s) and their closest co-authors,
then, before predicting anything, backtests the method on that very network (train on old
years, test on the last three years it did not see) and prints the measured accuracy next to
the predictions. A user therefore knows how much to trust the list for THIS network.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "crawler"))
from linkpred import Window, describe, evaluate, make_split, predict_future  # noqa: E402


def forecast(data, end_year, top=15):
    E = end_year
    A = make_split(data, (E - 11, E - 7), (E - 6, E - 4))
    B = make_split(data, (E - 7, E - 3), (E - 2, E))
    if A["y"].sum() < 5 or B["y"].sum() < 5:
        raise SystemExit("Not enough new collaborations in this network to validate the method: "
                         "crawl more authors (--max-authors) or more years.")
    res, fitted = evaluate(A, B)
    fut = predict_future(data, fitted["logistic"], (E - 4, E), names=data["authors"],
                         seeds=data["seed"], top=10 ** 9)
    ever = {frozenset(e) for e in Window(data, E - 11, E).G.edges}
    seeds = set(data["seed"])
    fresh = [r for r in fut["ranked"] if frozenset((r["a"], r["b"])) not in ever
             and (r["a"] in seeds or r["b"] in seeds)]
    m, rnd = res["models"]["logistic"], res["random"]["ap"]
    return {"validation": {**describe(B), **m, "lift_over_random": round(m["ap"] / rnd, 1)},
            "predictions": [{"seed": r["a_name"] if r["a"] in seeds else r["b_name"],
                             "new_collaborator": r["b_name"] if r["a"] in seeds else r["a_name"],
                             "rank_score": r["score"]} for r in fresh[:top]]}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--names", nargs="+", help="researcher name(s) to crawl from OpenAlex")
    ap.add_argument("--data", help="use an existing crawl (JSON) instead of crawling")
    ap.add_argument("--end-year", type=int, default=2025, help="last complete year of data")
    ap.add_argument("--max-authors", type=int, default=40)
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--out", help="save the result as JSON")
    a = ap.parse_args()
    if a.data:
        data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    elif a.names:
        from crawler import OpenAlexCrawler
        c = OpenAlexCrawler(per_author=50, year_from=a.end_year - 11, year_to=a.end_year)
        data = c.run(a.names, depth=1, max_authors=a.max_authors)
    else:
        ap.error("give --names or --data")
    res = forecast(data, a.end_year, a.top)
    v = res["validation"]
    print(f"\nSelf-validation on this network (trained on {a.end_year - 11}-{a.end_year - 4}, "
          f"tested on {a.end_year - 2}-{a.end_year}, never seen):")
    print(f"  {v['candidate_pairs']} candidate pairs, {v['new_links']} real new collaborations")
    print(f"  AUC {v['auc']}   average precision {v['ap']} = {v['lift_over_random']}x random   "
          f"precision@100 {v['p_at_100']}")
    print(f"\nMost likely NEW collaborations (never co-authored in {a.end_year - 11}-{a.end_year}):")
    for i, p in enumerate(res["predictions"], 1):
        print(f"  {i:2d}. {p['seed']:28s} + {p['new_collaborator']}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
