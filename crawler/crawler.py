"""
Author: Lokmane AMARI

crawler.py - Web crawler for researchers' publications (OpenAlex)
=================================================================

Fundamentals of Programming and Data Management - course project.

The crawler starts from a list of researcher names ("seeds"), resolves each
name to an OpenAlex author profile, then visits the author's publication pages
(cursor pagination) and collects for every publication:
  * bibliographic data   : title, date, type, DOI, number of citations
  * venue                : journal / conference / book series, ISSN, publisher
  * topic                : primary research topic and its scientific field
  * keywords             : up to 3 keywords
  * authorships          : every co-author, author position, affiliation

Optionally (--depth 1) the crawl is extended to the co-authors found in the
first pass (breadth-first visit of the co-authorship graph).

The result is saved as a compact JSON file (data/dataset.json) that is then
transformed into SQL INSERT statements by build_sql.py.

Note: dblp.org was the first candidate source, but it protects its pages with a
bot-protection proof-of-work page; OpenAlex is an open scholarly catalogue that
explicitly allows programmatic access, so it is the source used here.

Usage
-----
    pip install requests
    python crawler.py                       # default seeds, 25 works each
    python crawler.py --per-author 50 --depth 1 --out ../data/dataset.json
    python crawler.py --names "Vincenzo Moscato" "Flora Amato"
"""

import argparse
import json
import logging
import os
import time
from collections import Counter
from pathlib import Path

import requests

BASE_URL = "https://api.openalex.org"
CONTACT_EMAIL = "student@example.com"   # OpenAlex "polite pool": put your e-mail here
REQUEST_DELAY = 0.2                      # seconds between two requests (politeness)
MAX_RETRIES = 4

DEFAULT_SEEDS = [
    "Vincenzo Moscato",
    "Antonio Picariello",
    "Giancarlo Sperlì",
    "Flora Amato",
]

log = logging.getLogger("crawler")


def short_id(url):
    """'https://openalex.org/A5081965427' -> 'A5081965427' (None stays None)."""
    return url.rsplit("/", 1)[-1] if url else None


class OpenAlexCrawler:
    def __init__(self, per_author=25, year_from=2019, year_to=2025,
                 types=("article", "book-chapter")):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = f"edu-crawler/1.0 (mailto:{CONTACT_EMAIL})"
        self.per_author = per_author
        self.year_from, self.year_to = year_from, year_to
        self.types = types
        # output structure (same format as data/dataset.json)
        self.data = {"authors": {}, "inst": {}, "src": {}, "works": {},
                     "seed": [], "researchers": {}}

    # ------------------------------------------------------------------ HTTP
    def get(self, path, params=None):
        """GET with politeness delay and exponential back-off on errors / HTTP 429."""
        params = dict(params or {})
        params["mailto"] = CONTACT_EMAIL
        if os.environ.get("OPENALEX_API_KEY"):          # optional personal key (higher budget)
            params["api_key"] = os.environ["OPENALEX_API_KEY"]
        for attempt in range(MAX_RETRIES):
            time.sleep(REQUEST_DELAY)
            try:
                r = self.session.get(BASE_URL + path, params=params, timeout=30)
                if r.status_code == 200:
                    return r.json()
                log.warning("HTTP %s on %s (attempt %d): %s", r.status_code, path,
                            attempt + 1, r.text[:200])
            except requests.RequestException as exc:
                log.warning("network error %s (attempt %d)", exc, attempt + 1)
            time.sleep(2 ** attempt)
        raise RuntimeError(f"giving up on {path}")

    # ------------------------------------------------------------- authors
    def resolve_author(self, name):
        """Return the OpenAlex id of the best match for a researcher name."""
        res = self.get("/authors", {"search": name, "per-page": 5})["results"]
        if not res:
            log.error("no author found for %r", name)
            return None
        best = max(res, key=lambda a: a["works_count"])   # most productive homonym
        log.info("%s -> %s (%s works)", name, short_id(best["id"]), best["works_count"])
        return short_id(best["id"])

    def crawl_profile(self, author_id):
        """Researcher profile: ORCID, metrics and last known institution."""
        a = self.get(f"/authors/{author_id}")
        inst = (a.get("last_known_institutions") or [None])[0]
        if inst and inst.get("id"):
            self.data["inst"][short_id(inst["id"])] = [
                inst["display_name"], inst.get("country_code"), inst.get("type")]
        self.data["researchers"][author_id] = [
            a["display_name"],
            short_id(a.get("orcid")),
            a.get("works_count"),
            a.get("cited_by_count"),
            a["summary_stats"].get("h_index"),
            a["summary_stats"].get("i10_index"),
            short_id(inst["id"]) if inst else None,
        ]
        self.data["authors"][author_id] = a["display_name"]

    # --------------------------------------------------------------- works
    def crawl_works(self, author_id):
        """Visit the publication pages of an author (cursor pagination)."""
        flt = (f"author.id:{author_id},"
               f"publication_year:{self.year_from}-{self.year_to},"
               f"type:{'|'.join(self.types)}")
        cursor, collected, coauthors = "*", 0, Counter()
        while cursor and collected < self.per_author:
            page = self.get("/works", {"filter": flt, "sort": "cited_by_count:desc",
                                       "per-page": min(50, self.per_author), "cursor": cursor})
            for w in page["results"]:
                if collected >= self.per_author:
                    break
                coauthors.update(self.parse_work(w))
                collected += 1
            cursor = page["meta"].get("next_cursor") if page["results"] else None
        log.info("  %s: %d works visited", author_id, collected)
        return coauthors

    def parse_work(self, w):
        """Extract one publication and its linked entities. Returns co-author ids."""
        wid = short_id(w["id"])
        found = set()
        if wid in self.data["works"]:
            # already stored (co-authored by an author visited earlier): still count co-authors
            return {a for a, _, _ in self.data["works"][wid][9]}
        src = (w.get("primary_location") or {}).get("source") or {}
        sid = short_id(src.get("id"))
        if sid:
            self.data["src"][sid] = [src.get("display_name"), src.get("type"),
                                     src.get("issn_l"), src.get("host_organization_name")]
        authorships = []
        for au in w.get("authorships", [])[:12]:
            if not (au.get("author") or {}).get("id"):
                continue
            aid = short_id(au["author"]["id"])
            self.data["authors"][aid] = au["author"]["display_name"]
            inst = next((i for i in au.get("institutions", []) if i.get("id")), None)
            iid = None
            if inst:
                iid = short_id(inst["id"])
                self.data["inst"][iid] = [inst["display_name"], inst.get("country_code"),
                                          inst.get("type")]
            authorships.append([aid, au["author_position"][0], iid])  # f / m / l
            found.add(aid)
        topic = w.get("primary_topic") or {}
        doi = w.get("doi")
        self.data["works"][wid] = [
            w["title"],
            w.get("publication_date"),
            w.get("type"),
            doi.replace("https://doi.org/", "") if doi else None,
            w.get("cited_by_count", 0),
            sid,
            topic.get("display_name"),
            (topic.get("field") or {}).get("display_name"),
            "|".join(k["display_name"] for k in (w.get("keywords") or [])[:3]),
            authorships,
        ]
        return found

    # ------------------------------------------------------------ enrichment
    def enrich(self, batch_size=50):
        """Second pass (v2): for every collected work, fetch
          * referenced_works -> citation links *inside* the dataset (CITES relationship)
          * counts_by_year   -> citations received per year (time series)
        Works are requested in batches with the OR filter openalex:W1|W2|..., so 54 works
        cost 2 HTTP requests instead of 54."""
        ids = sorted(self.data["works"])
        refs, cby = {}, {}
        for i in range(0, len(ids), batch_size):
            chunk = ids[i:i + batch_size]
            page = self.get("/works", {"filter": "openalex:" + "|".join(chunk),
                                       "select": "id,referenced_works,counts_by_year",
                                       "per-page": batch_size})
            for w in page["results"]:
                wid = short_id(w["id"])
                refs[wid] = sorted({short_id(r) for r in w.get("referenced_works") or []})
                cby[wid] = sorted([c["year"], c["cited_by_count"]]
                                  for c in w.get("counts_by_year") or [] if c["cited_by_count"])
        known = set(ids)
        # keep only links whose both ends are in the database (referential integrity)
        self.data["cites"] = sorted([a, b] for a, rr in refs.items() for b in rr
                                    if b in known and b != a)
        self.data["cby"] = {w: cby[w] for w in sorted(cby)}
        self.data["n_refs"] = {w: len(refs[w]) for w in sorted(refs)}
        log.info("enrichment: %d internal citation links, %d yearly counts",
                 len(self.data["cites"]), sum(len(v) for v in cby.values()))
        return self.data

    # ----------------------------------------------------------------- run
    def run(self, names, depth=0, max_authors=50):
        """Breadth-first crawl: seeds first, then (depth>=1) their co-authors."""
        # The BFS visits the graph level by level. Inside a level the frontier is ranked by
        # the number of joint papers with the authors of the previous level (closest
        # collaborators first), so a --max-authors budget is spent on the most relevant people
        # and is shared fairly among all the seeds.
        frontier, seen = [], set()
        for n in names:
            aid = self.resolve_author(n)
            if aid:
                self.data["seed"].append(aid)
                frontier.append(aid)
        level = 0
        while frontier and len(seen) < max_authors:
            nxt = Counter()
            for aid in frontier:
                if aid in seen or len(seen) >= max_authors:
                    continue
                seen.add(aid)
                log.info("visiting %s (level %d)", aid, level)
                self.crawl_profile(aid)
                nxt.update(self.crawl_works(aid))
            if level >= depth:
                break
            frontier = [c for c, _ in sorted(nxt.items(), key=lambda x: (-x[1], x[0]))
                        if c not in seen]
            level += 1
        return self.data


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--names", nargs="+", default=DEFAULT_SEEDS)
    ap.add_argument("--per-author", type=int, default=25)
    ap.add_argument("--depth", type=int, default=0)
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "data" / "dataset.json"))
    ap.add_argument("--year-from", type=int, default=2019)
    ap.add_argument("--year-to", type=int, default=2025)
    ap.add_argument("--max-authors", type=int, default=50,
                    help="maximum number of researchers visited by the BFS")
    ap.add_argument("--no-enrich", action="store_true",
                    help="skip the second pass (citation links and yearly citations)")
    ap.add_argument("--enrich-only", action="store_true",
                    help="do not crawl again: only enrich the works already in --out")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    c = OpenAlexCrawler(per_author=args.per_author, year_from=args.year_from,
                        year_to=args.year_to)
    if args.enrich_only:
        c.data = json.loads(Path(args.out).read_text(encoding="utf-8"))
        data = c.enrich()
    else:
        data = c.run(args.names, depth=args.depth, max_authors=args.max_authors)
        if not args.no_enrich:
            data = c.enrich()
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("saved %d works, %d authors, %d venues, %d institutions -> %s",
             len(data["works"]), len(data["authors"]), len(data["src"]),
             len(data["inst"]), args.out)


if __name__ == "__main__":
    main()
