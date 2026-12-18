"""
Author: Lokmane AMARI

crawl_world.py - the WORLD layer (v4): the geography of science from OpenAlex.

Instead of downloading millions of papers, it asks OpenAlex to count them on the server
(group_by): one request returns, for one filter, the number of works of every country (or every
field). This gives the scientific output of ~200 countries per year and the international
co-authorship network: for each "ego" country C and year Y, the number of works co-signed by
institutions of C and of every other country D.

Every answer is cached in world/data/cache.json, so the crawl can stop (daily budget of the
free API) and resume where it stopped: python world/crawl_world.py
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data" / "cache.json"
OUT = HERE / "data" / "world.json"
API = "https://api.openalex.org/works"
YEARS = list(range(2000, 2026))          # output per country
COLLAB_YEARS = list(range(2014, 2026))   # co-authorship network
N_EGO = 40                               # ego countries of the network (largest producers)
FIELD_YEARS = (2015, 2025)


class Budget(Exception):
    pass


class Client:
    def __init__(self):
        self.cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.calls = 0
        self.s = requests.Session()

    def group(self, filt, by):
        key = f"{filt}|{by}"
        if key in self.cache:
            return self.cache[key]
        p = {"filter": filt, "group_by": by, "mailto": "student@example.com"}
        if os.environ.get("OPENALEX_API_KEY"):
            p["api_key"] = os.environ["OPENALEX_API_KEY"]
        for attempt in range(4):
            r = self.s.get(API, params=p, timeout=60)
            if r.status_code == 429 or (r.status_code == 401 and "budget" in r.text.lower()):
                raise Budget(r.text[:200])
            if r.status_code == 200:
                break
            time.sleep(2 ** attempt)
        else:
            r.raise_for_status()
        js = r.json()
        res = {"total": js["meta"]["count"],
               "groups": {g["key"].rsplit("/", 1)[-1]: [g["key_display_name"], g["count"]]
                          for g in js["group_by"]}}
        self.cache[key] = res
        self.calls += 1
        if self.calls % 20 == 0:
            self.save()
        time.sleep(0.12)
        return res

    def save(self):
        CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def crawl(c):
    world = {"output": {}, "oa": {}, "collab": {}, "fields": {}, "field_names": {}}
    for y in YEARS:                                   # works per country per year
        g = c.group(f"publication_year:{y}", "authorships.institutions.country_code")
        world["output"][y] = {k: v[1] for k, v in g["groups"].items()}
        world.setdefault("world_total", {})[y] = g["total"]
        g = c.group(f"publication_year:{y},open_access.is_oa:true",
                    "authorships.institutions.country_code")
        world["oa"][y] = {k: v[1] for k, v in g["groups"].items()}
    # denominator of every share: papers with at least one identified country (one request)
    g = c.group(f"publication_year:{YEARS[0]}-{YEARS[-1]},authorships.institutions.country_code:!null",
                "publication_year")
    world["with_country"] = {int(k): v[1] for k, v in g["groups"].items()}
    last = world["output"][YEARS[-1]]
    egos = [k for k, _ in sorted(last.items(), key=lambda kv: -kv[1]) if k.isalpha()][:N_EGO]
    world["egos"] = egos
    for y in COLLAB_YEARS:                            # co-authorship network
        for e in egos:
            g = c.group(f"publication_year:{y},authorships.institutions.country_code:{e}",
                        "authorships.institutions.country_code")
            world["collab"].setdefault(y, {})[e] = {k: v[1] for k, v in g["groups"].items()}
    for y in FIELD_YEARS:                             # specialisation by field
        g = c.group(f"publication_year:{y}", "primary_topic.field.id")
        world["fields"].setdefault(y, {})["WORLD"] = {k: v[1] for k, v in g["groups"].items()}
        world["field_names"].update({k: v[0] for k, v in g["groups"].items()})
        for e in egos:
            g = c.group(f"publication_year:{y},authorships.institutions.country_code:{e}",
                        "primary_topic.field.id")
            world["fields"][y][e] = {k: v[1] for k, v in g["groups"].items()}
    return world


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    c = Client()
    try:
        world = crawl(c)
    except Budget as e:
        c.save()
        print(f"stopped after {c.calls} new requests: daily budget reached ({e}).\n"
              f"{len(c.cache)} answers cached; run again later to resume.")
        sys.exit(2)
    c.save()
    world["crawled_on"] = time.strftime("%Y-%m-%d")
    world["source"] = "OpenAlex REST API, group_by=authorships.institutions.country_code"
    OUT.write_text(json.dumps(world, ensure_ascii=False), encoding="utf-8")
    print(f"{c.calls} new requests, {len(c.cache)} cached; world.json written")


if __name__ == "__main__":
    main()
