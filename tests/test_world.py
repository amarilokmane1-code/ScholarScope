"""
Author: Lokmane AMARI

test_world.py - tests of the world layer (v4): data consistency, the world tables and their
constraints, SQL queries cross-checked against Python, anti-leakage of the gravity forecast,
the web app data and the browser engine (run with Node if it is installed).
"""
import json
import math
import shutil
import sqlite3
import subprocess
import sys
from collections import deque
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "world"))
import world_model as WM  # noqa: E402
from sqlite_db import SQL, WORLD_TABLES, build_world_db, run_script  # noqa: E402

W = json.loads((ROOT / "world" / "data" / "world.json").read_text(encoding="utf-8"))
EGOS = W["egos"]


@pytest.fixture(scope="module")
def con():
    return build_world_db()


@pytest.fixture(scope="module")
def Q(con):
    return run_script(SQL / "07_world_queries.sql", con)


# ---------------------------------------------------------------- the data itself
def test_both_sides_of_every_partnership_agree():
    """n(C,D) asked from C must equal n(D,C) asked from D: 40x39/2 pairs x 12 years."""
    for y, col in W["collab"].items():
        for a in EGOS:
            for b in EGOS:
                if a < b:
                    assert col[a].get(b, 0) == col[b].get(a, 0), (y, a, b)


def test_a_country_never_exceeds_the_world_nor_its_partners_itself():
    for y, out in W["output"].items():
        tot = W["with_country"][y]
        assert tot <= W["world_total"][y]
        assert all(n <= tot for n in out.values())
        assert all(W["oa"][y].get(c, 0) <= n for c, n in out.items())
    for y, col in W["collab"].items():
        for e in EGOS:
            self_n = col[e][e]
            assert self_n == W["output"][y][e]          # the ego's own count = its output
            assert all(n <= self_n for n in col[e].values())


# ---------------------------------------------------------------- database
def test_world_tables_loaded(con):
    n = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in WORLD_TABLES}
    assert n["COUNTRIES"] > 150 and n["WORLD_OUTPUT"] == len(W["output"])
    pairs = sum(1 for col in W["collab"].values() for a in EGOS for b, m in col[a].items()
                if b in EGOS and a < b and m > 0)
    assert n["COUNTRY_COLLAB"] == pairs


@pytest.mark.parametrize("sql", [
    "INSERT INTO COUNTRY_COLLAB VALUES ('US', 'CN', 2020, 5)",          # pair stored once: a < b
    "INSERT INTO COUNTRY_COLLAB VALUES ('CN', 'ZZ', 2020, 5)",          # unknown country
    "INSERT INTO COUNTRY_OUTPUT VALUES ('IT', 2031, 10, 0)",            # unknown year
    "INSERT INTO COUNTRY_OUTPUT VALUES ('IT', 2025, 10, 0)",            # duplicate key
    "UPDATE COUNTRY_OUTPUT SET n_open_access = n_works + 1 WHERE iso2 = 'IT'",  # OA > total
    "INSERT INTO COUNTRIES VALUES ('XX', 'Nowhere', 'Europe', NULL, 95, 0, 0)",  # latitude
])
def test_world_constraints_reject_bad_rows(sql):
    c = build_world_db()
    with pytest.raises(sqlite3.Error):
        c.execute(sql)


def test_all_world_queries_run(Q):
    assert set(Q) == {f"Q{i}" for i in range(30, 42)}
    for q, r in Q.items():
        assert r["cols"] != ["error"], (q, r["rows"])
        assert r["rows"], q


def test_q30_shares_match_python(Q):
    tot = W["with_country"]["2025"]
    for rnk, name, n, pct in Q["Q30"]["rows"]:
        assert pct == pytest.approx(round(100 * n / tot, 2))
    top = sorted(W["output"]["2025"].values(), reverse=True)[:10]
    assert [r[2] for r in Q["Q30"]["rows"]] == top


def test_q32_crossover_matches_python(Q):
    years = sorted(int(y) for y in W["output"])
    first = next(y for y in years if W["output"][str(y)]["CN"] > W["output"][str(y)]["US"])
    assert Q["Q32"]["rows"][0][0] == first


def test_q39_recursive_hops_match_bfs(Q):
    col = W["collab"]["2025"]
    adj = {a: {b for b in EGOS if b != a and max(col[a].get(b, 0), col[b].get(a, 0)) >= 10000} for a in EGOS}
    dist, dq = {"IT": 0}, deque(["IT"])
    while dq:
        u = dq.popleft()
        for v in adj[u]:
            if v not in dist and dist[u] < 4:
                dist[v] = dist[u] + 1
                dq.append(v)
    hist = {}
    for d in dist.values():
        hist[d] = hist.get(d, 0) + 1
    assert {r[0]: r[1] for r in Q["Q39"]["rows"]} == hist


def test_q40_division_matches_python(Q, con):
    col = W["collab"]["2025"]
    names = dict(con.execute("SELECT iso2, name FROM COUNTRIES"))
    expect = sorted(names[a] for a in EGOS
                    if all(col[a].get(b, 0) > 0 for b in EGOS if b != a))
    assert [r[0] for r in Q["Q40"]["rows"]] == expect


def test_q41_correlation_matches_numpy(Q):
    col, out = W["collab"]["2025"], W["output"]["2025"]
    x, y = [], []
    for a in EGOS:
        for b in EGOS:
            if a < b and col[a].get(b, 0) > 0:
                x.append(math.log(col[a][b]))
                y.append(math.log(out[a]) + math.log(out[b]))
    assert Q["Q41"]["rows"][0] == [len(x), round(float(np.corrcoef(x, y)[0, 1]), 3)]


# ---------------------------------------------------------------- forecasting
def test_gravity_features_use_no_future_information():
    w, meta = WM.load()
    S, M = WM.series(w, meta)
    cut = 2021
    S2 = {k: {y: v for y, v in s.items() if y <= cut} for k, s in S.items()}
    M2 = {c: {y: v for y, v in m.items() if y <= cut} for c, m in M.items()}
    for pair in list(S)[:300]:
        assert WM.feats(S, M, meta, pair, cut) == WM.feats(S2, M2, meta, pair, cut)


def test_forecast_results_are_out_of_time():
    r = json.loads((ROOT / "world" / "results" / "world_results.json").read_text(encoding="utf-8"))
    ev = r["evaluation"]
    for t in ("2024", "2025"):
        m = ev[t]["methods"]
        assert set(m) == {"gravity_poisson", "last_value", "linear_trend", "compound_growth"}
        assert ev[t]["pairs"] > 1000
    # regression guard: the gravity model must stay better than "no change" on unseen years
    assert ev["2025"]["methods"]["gravity_poisson"]["wape"] < ev["2025"]["methods"]["last_value"]["wape"]
    lo, hi = r["forecast_2027"][0]["lo"], r["forecast_2027"][0]["hi"]
    assert lo <= r["forecast_2027"][0]["f_2027"] <= hi


# ---------------------------------------------------------------- web app
def test_web_data_is_valid_and_consistent():
    txt = (ROOT / "webapp" / "data" / "world.js").read_text(encoding="utf-8")
    data = json.loads(txt[txt.index("=") + 1:].rstrip().rstrip(";"))
    assert data["years"][-1] == 2025 and len(data["total"]) == len(data["years"])
    assert data["countries"]["CN"]["out"][-1] == W["output"]["2025"]["CN"]
    assert data["pairs"][0][2] == max(n for _, _, n, _ in data["pairs"])


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_browser_engine():
    r = subprocess.run(["node", str(ROOT / "webapp" / "test_engine.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
