"""
Author: Lokmane AMARI

test_database.py - pytest suite for the SQL layer (generator, schema, constraints, queries).
Every test builds a fresh in-memory database from the real scripts (see sqlite_db.py).
Run with:  python -m pytest tests -v
"""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "crawler"))
import build_sql  # noqa: E402
from sqlite_db import ROOT, SQL, build_db, h_index, run_script  # noqa: E402

DATA = json.loads((ROOT / "data" / "dataset.json").read_text(encoding="utf-8"))


@pytest.fixture
def con():
    return build_db()


@pytest.fixture(scope="module")
def results():
    r = run_script(SQL / "03_queries.sql", build_db())
    r.update(run_script(SQL / "04_advanced_queries.sql", build_db()))
    return r


# ------------------------------------------------------------- generator
def test_sql_literal_escaping():
    assert build_sql.q("l'Informatica") == "'l''Informatica'"
    assert build_sql.q(None) == "NULL" and build_sql.q("") == "NULL"
    assert build_sql.q(42) == "42"


def test_generated_script_is_up_to_date():
    """sql/02_data.sql must be exactly what build_sql.py produces from dataset.json."""
    assert build_sql.build(DATA) == (SQL / "02_data.sql").read_text(encoding="utf-8")


# ---------------------------------------------------------------- loading
def test_row_counts_match_dataset(con):
    n = lambda t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    assert n("PUBLICATIONS") == len(DATA["works"])
    assert n("RESEARCHERS") == len(DATA["authors"])
    assert n("AUTHORSHIPS") == sum(len(w[9]) for w in DATA["works"].values())
    assert n("CITES") == len(DATA["cites"])
    assert n("CITATIONS_BY_YEAR") == sum(len(v) for v in DATA["cby"].values())
    assert n("RESEARCHERS WHERE is_seed = 'Y'") == len(DATA["seed"])


def test_every_publication_has_exactly_one_first_author(con):
    bad = con.execute("SELECT publication_id FROM PUBLICATIONS p WHERE (SELECT COUNT(*) "
                      "FROM AUTHORSHIPS a WHERE a.publication_id = p.publication_id "
                      "AND a.author_position = 'first') > 1").fetchall()
    assert bad == []


# ------------------------------------------------------------ constraints
@pytest.mark.parametrize("stmt", [
    "INSERT INTO CITES VALUES ('W3083961251', 'W3083961251')",            # self-citation CHECK
    "INSERT INTO CITES VALUES ('W3083961251', 'W0')",                     # FK cited
    "INSERT INTO CITATIONS_BY_YEAR VALUES ('W3083961251', 1800, 3)",      # year CHECK
    "INSERT INTO CITATIONS_BY_YEAR VALUES ('W3083961251', 2020, 0)",      # count CHECK
    "INSERT INTO AUTHORSHIPS VALUES ('W3083961251', 'A5056262036', 'first', NULL)",  # trigger
    "INSERT INTO AUTHORSHIPS VALUES ('W3083961251', 'A0000000000', 'middle', NULL)", # FK
    "INSERT INTO AUTHORSHIPS VALUES ('W3083961251', 'A5056262036', 'second', NULL)", # CHECK
    "UPDATE PUBLICATIONS SET cited_by_count = -1 WHERE publication_id = 'W3083961251'",
])
def test_integrity_violations_are_rejected(con, stmt):
    with pytest.raises(sqlite3.Error):
        con.execute(stmt)


def test_on_delete_cascade_and_set_null(con):
    pid = DATA["cites"][0][1]                      # a cited publication
    con.execute("DELETE FROM PUBLICATIONS WHERE publication_id = ?", (pid,))
    for t, col in [("CITES", "cited_id"), ("AUTHORSHIPS", "publication_id"),
                   ("CITATIONS_BY_YEAR", "publication_id"),
                   ("PUBLICATION_KEYWORDS", "publication_id")]:
        assert con.execute(f"SELECT COUNT(*) FROM {t} WHERE {col} = ?", (pid,)).fetchone()[0] == 0
    vid = con.execute("SELECT venue_id FROM PUBLICATIONS WHERE venue_id IS NOT NULL").fetchone()[0]
    n = con.execute("SELECT COUNT(*) FROM PUBLICATIONS WHERE venue_id = ?", (vid,)).fetchone()[0]
    con.execute("DELETE FROM VENUES WHERE venue_id = ?", (vid,))
    assert con.execute("SELECT COUNT(*) FROM PUBLICATIONS WHERE venue_id IS NULL "
                       "AND publication_id IN (SELECT publication_id FROM PUBLICATIONS)"
                       ).fetchone()[0] >= n                  # papers kept, link set to NULL


def test_citation_log_trigger(con):
    con.execute("UPDATE PUBLICATIONS SET cited_by_count = cited_by_count + 5 "
                "WHERE publication_id = 'W3083961251'")
    con.execute("UPDATE PUBLICATIONS SET cited_by_count = cited_by_count "
                "WHERE publication_id = 'W3083961251'")       # unchanged -> no log
    assert con.execute("SELECT old_count, new_count FROM CITATION_LOG").fetchall() == [(373, 378)]


# ---------------------------------------------------------------- queries
def test_no_query_fails(results):
    failed = {q: r["rows"] for q, r in results.items()
              if r["cols"] == ["error"] and q not in ("Q14", "Q15")}
    assert failed == {}
    assert len(results) == 29


def test_expected_errors(results):
    assert "ORA-20001" in results["Q14"]["rows"][0][0]
    assert "FOREIGN KEY" in results["Q15"]["rows"][0][0]


def test_h_index_sql_equals_plsql_and_python(results, con):
    q17 = {r[0]: r[2] for r in results["Q17"]["rows"]}
    q28 = {r[0]: r[2] for r in results["Q28"]["rows"]}
    assert q17 == q28
    for name, h in q17.items():
        cites = [c for (c,) in con.execute(
            "SELECT p.cited_by_count FROM PUBLICATIONS p JOIN AUTHORSHIPS a "
            "ON a.publication_id = p.publication_id JOIN RESEARCHERS r "
            "ON r.researcher_id = a.researcher_id WHERE r.full_name = ?", (name,))]
        assert h == h_index(cites) <= len(cites)


def test_h_index_function():
    assert h_index([10, 8, 5, 4, 3]) == 4
    assert h_index([25, 8, 5, 3, 3]) == 3
    assert h_index([]) == 0 and h_index([0, 0]) == 0


def test_pivot_matches_group_by(results):
    q2 = {r[0]: r[1] for r in results["Q2"]["rows"]}
    q23 = {r[0]: sum(r[1:]) for r in results["Q23"]["rows"]}
    assert q2 == q23


def test_rollup_grand_total(results):
    rows = results["Q22"]["rows"]
    grand = [r for r in rows if r[0] == "== ALL FIELDS =="]
    assert len(grand) == 1
    detail = [r for r in rows if r[1] != "(subtotal)"]
    assert grand[0][2] == sum(r[2] for r in detail)
    assert grand[0][3] == sum(r[3] for r in detail)


def test_running_total_is_cumulative(results):
    last = {}
    for name, year, n, cum in results["Q18"]["rows"]:
        assert cum == last.get(name, 0) + n
        last[name] = cum


def test_recursive_bfs_distances(results):
    dist = dict(results["Q20"]["rows"])
    assert dist[0] == 1                                   # the source itself
    assert sum(dist.values()) <= len(DATA["authors"])


def test_division_result_really_covers_every_year(results, con):
    years = {y for (y,) in con.execute(
        "SELECT DISTINCT pub_year FROM PUBLICATIONS WHERE pub_year BETWEEN 2020 AND 2024")}
    for (name,) in results["Q24"]["rows"]:
        got = {y for (y,) in con.execute(
            "SELECT DISTINCT p.pub_year FROM PUBLICATIONS p JOIN AUTHORSHIPS a "
            "ON a.publication_id = p.publication_id JOIN RESEARCHERS r "
            "ON r.researcher_id = a.researcher_id WHERE r.full_name = ?", (name,))}
        assert years <= got


def test_transitive_closure_against_python(results):
    children = {}
    for citing, cited in DATA["cites"]:
        children.setdefault(cited, set()).add(citing)

    def reach(p, seen=None):
        seen = set() if seen is None else seen
        for c in children.get(p, ()):
            if c not in seen:
                seen.add(c)
                reach(c, seen)
        return seen

    titles = {w: v[0] for w, v in DATA["works"].items()}
    best = max(len(reach(p)) for p in children)
    assert results["Q21"]["rows"][0][1] == best
    top = results["Q21"]["rows"][0][0]
    assert any(len(reach(p)) == best and titles[p] == top for p in children)
