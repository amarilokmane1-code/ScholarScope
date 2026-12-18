"""
Author: Lokmane AMARI
Offline unit tests of the crawler: the HTTP layer is replaced by fake OpenAlex answers.
Run with:  python -m pytest tests      (or simply: python tests/test_crawler.py)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crawler"))
import crawler  # noqa: E402

AUTHOR = {"id": "https://openalex.org/A1", "display_name": "Ada Test", "works_count": 3,
          "orcid": "https://orcid.org/0000-0001", "cited_by_count": 10,
          "summary_stats": {"h_index": 2, "i10_index": 0},
          "last_known_institutions": [{"id": "https://openalex.org/I9", "display_name": "Uni",
                                       "country_code": "IT", "type": "education"}]}


def work(n, cites=7):
    return {"id": f"https://openalex.org/W{n}", "title": f"Paper {n}",
            "publication_date": "2024-01-02", "type": "article",
            "doi": f"https://doi.org/10.1/x{n}", "cited_by_count": cites,
            "primary_location": {"source": {"id": "https://openalex.org/S5", "display_name": "J",
                                            "type": "journal", "issn_l": "1234-5678",
                                            "host_organization_name": "Pub"}},
            "primary_topic": {"display_name": "Topic", "field": {"display_name": "CS"}},
            "keywords": [{"display_name": "k1"}, {"display_name": "k2"}],
            "authorships": [
                {"author": {"id": "https://openalex.org/A1", "display_name": "Ada Test"},
                 "author_position": "first",
                 "institutions": [{"id": "https://openalex.org/I9", "display_name": "Uni",
                                   "country_code": "IT", "type": "education"}]},
                {"author": {"id": "https://openalex.org/A2", "display_name": "Bob"},
                 "author_position": "last", "institutions": []}]}


class FakeAPI:
    """Replaces OpenAlexCrawler.get; records the calls; serves 2 pages of works."""

    def __init__(self):
        self.calls = []

    def __call__(self, crawler_self, path, params=None):
        self.calls.append((path, dict(params or {})))
        if path == "/authors":
            return {"results": [dict(AUTHOR, works_count=1), AUTHOR]}   # 2 homonyms
        if path.startswith("/authors/"):
            return AUTHOR
        flt = (params or {}).get("filter", "")
        if flt.startswith("openalex:"):                                    # enrichment pass
            return {"results": [
                {"id": "https://openalex.org/W2",
                 "referenced_works": ["https://openalex.org/W1", "https://openalex.org/W999",
                                      "https://openalex.org/W2"],
                 "counts_by_year": [{"year": 2025, "cited_by_count": 3},
                                    {"year": 2024, "cited_by_count": 0}]},
                {"id": "https://openalex.org/W1", "referenced_works": [], "counts_by_year": []}]}
        if params.get("cursor") == "*":
            return {"results": [work(1, 9)], "meta": {"next_cursor": "page2"}}
        return {"results": [work(2, 4)], "meta": {"next_cursor": None}}


def make(monkeypatch=None, per_author=5):
    api = FakeAPI()
    crawler.OpenAlexCrawler.get = lambda self, path, params=None: api(self, path, params)
    return crawler.OpenAlexCrawler(per_author=per_author), api


def test_resolution_and_extraction():
    c, _ = make()
    d = c.run(["Ada Test"])
    assert d["seed"] == ["A1"]                               # most productive homonym chosen
    assert d["works"]["W1"] == ["Paper 1", "2024-01-02", "article", "10.1/x1", 9, "S5", "Topic",
                                "CS", "k1|k2", [["A1", "f", "I9"], ["A2", "l", None]]]
    assert d["researchers"]["A1"] == ["Ada Test", "0000-0001", 3, 10, 2, 0, "I9"]
    assert d["authors"] == {"A1": "Ada Test", "A2": "Bob"}


def test_cursor_pagination_follows_next_cursor():
    c, api = make()
    d = c.run(["Ada Test"])
    assert set(d["works"]) == {"W1", "W2"}
    cursors = [p.get("cursor") for path, p in api.calls if path == "/works"]
    assert cursors == ["*", "page2"]


def test_pagination_stops_at_per_author_limit():
    c, api = make(per_author=1)
    d = c.run(["Ada Test"])
    assert list(d["works"]) == ["W1"]
    assert sum(1 for path, _ in api.calls if path == "/works") == 1


def test_enrichment_keeps_only_internal_links():
    c, api = make()
    c.run(["Ada Test"])
    d = c.enrich()
    assert d["cites"] == [["W2", "W1"]]          # W999 (outside DB) and self-loop W2 dropped
    assert d["cby"] == {"W1": [], "W2": [[2025, 3]]}   # zero counts dropped
    assert d["n_refs"] == {"W1": 0, "W2": 3}           # raw number of references
    batch = [p for path, p in api.calls if p.get("filter", "").startswith("openalex:")]
    assert len(batch) == 1 and batch[0]["filter"] == "openalex:W1|W2"


def test_short_id():
    assert crawler.short_id("https://openalex.org/A5081965427") == "A5081965427"
    assert crawler.short_id(None) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("crawler tests OK")
