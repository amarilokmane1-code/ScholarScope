"""
Author: Lokmane AMARI

run_all.py - rebuilds the whole project from data/dataset.json, in order:
  1. sql/02_data.sql          (crawler/build_sql.py)
  2. tests                    (pytest: 29 tests)
  3. tests/query_results.json (tests/test_sqlite.py: runs Q1-Q29)
  4. figures + dashboard data (analytics/analyze.py)
  5. report/Project_Report.pdf (report/build_report.py)
v3: the Merkle manifest is verified first; with --lab the research experiments are re-run
(link prediction, forecasting, figures; offline, from lab/data/ and its cached 2026 papers).
v4: the world layer is rebuilt from world/data (python world/crawl_world.py re-crawls it).
Add --crawl to crawl OpenAlex again first (needs internet).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ["provenance/merkle.py", "verify"],
    ["crawler/build_sql.py"],
    ["world/world_model.py"],          # v4: world indicators + gravity forecast (offline)
    ["world/build_world_sql.py"],
    ["world/export_web.py"],
    ["world/figures_world.py"],
    ["-m", "pytest", "tests", "-q"],
    ["tests/test_sqlite.py"],
    ["analytics/analyze.py"],
    ["report/build_report.py"],
]
if "--lab" in sys.argv:
    i = STEPS.index(["analytics/analyze.py"])
    STEPS[i:i] = [["lab/run_linkpred.py"], ["lab/forecast.py"], ["lab/figures.py"]]
if "--crawl" in sys.argv:
    STEPS.insert(0, ["crawler/crawler.py"])

for step in STEPS:
    print(f"\n=== python {' '.join(step)}")
    r = subprocess.run([sys.executable, *step], cwd=ROOT, stdout=subprocess.DEVNULL
                       if step[0].startswith(("analytics", "lab/run", "lab/fore", "world/world_model")) else None)
    if r.returncode:
        sys.exit(f"step failed: {' '.join(step)}")
print("\nall steps OK")
