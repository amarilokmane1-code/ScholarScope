"""
Author: Lokmane AMARI

test_sqlite.py - runs every SQL script on SQLite and saves the results.

The Oracle scripts are translated on the fly (see sqlite_db.py) and all the demonstration
queries (03_queries.sql: Q1-Q15, 04_advanced_queries.sql: Q16-Q29) are executed, each script
on a fresh database. The results are saved in tests/query_results.json and used by the report.
The final project runs on Oracle Live SQL; this is only an automated check.
Usage: python tests/test_sqlite.py      (the assertions live in tests/test_database.py)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sqlite_db import ROOT, SQL, TABLES, build_db, build_world_db, run_script  # noqa: E402


def main():
    con = build_db()
    for t in TABLES:
        print(f"{t:22s}{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:5d} rows")
    results = {}
    for script in ("03_queries.sql", "04_advanced_queries.sql"):
        results.update(run_script(SQL / script, build_db()))
    results.update(run_script(SQL / "07_world_queries.sql", build_world_db()))   # v4: world layer
    for qid, out in results.items():
        print(f"\n{qid}: {len(out['rows'])} row(s)  {out['cols']}")
        for r in out["rows"][:4]:
            print("   ", r)
    (ROOT / "tests" / "query_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
