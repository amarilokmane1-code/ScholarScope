"""
Author: Lokmane AMARI

fetch.py - fetches from OpenAlex the papers published in a given year by a set of researchers
(used for the prospective test: predictions are made with data <= 2025, then compared with the
papers that were really published in 2026). Results are cached in lab/data/ so that the
experiment is reproducible offline.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crawler"))
from crawler import OpenAlexCrawler, short_id  # noqa: E402


def works_of(author_ids, year, cache, batch=50):
    """{work_id: [author ids]} for the works of `author_ids` published in `year`."""
    cache = Path(cache)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    c = OpenAlexCrawler()
    out = {}

    def fetch(ids):
        # Without an API key OpenAlex serves only the first page (200 results) of a query, so a
        # batch whose answer does not fit in one page is split in two (recursively).
        flt = f"author.id:{'|'.join(ids)},publication_year:{year}"
        page = c.get("/works", {"filter": flt, "select": "id,authorships", "per-page": 200})
        if page["meta"]["count"] > 200 and len(ids) > 1:
            fetch(ids[:len(ids) // 2])
            fetch(ids[len(ids) // 2:])
            return
        for w in page["results"]:
            out[short_id(w["id"])] = sorted({short_id(a["author"]["id"])
                                             for a in w.get("authorships", [])
                                             if (a.get("author") or {}).get("id")})

    ids = sorted(author_ids)
    for i in range(0, len(ids), batch):
        fetch(ids[i:i + batch])
    cache.write_text(json.dumps(out, indent=0), encoding="utf-8")
    return out
