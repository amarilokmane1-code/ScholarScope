"""
Author: Lokmane AMARI

test_lab.py - tests of the v3 research layer: Merkle provenance, link prediction and citation
forecasting. The most important ones are the ANTI-LEAKAGE tests: they delete every piece of
information posterior to the training window and check that the features do not change.
Run with:  python -m pytest tests -v
"""
import copy
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in ("provenance", "lab", "tests"):
    sys.path.insert(0, str(ROOT / p))
import forecast  # noqa: E402
import linkpred  # noqa: E402
import merkle  # noqa: E402
from sqlite_db import build_db  # noqa: E402

DATA = json.loads((ROOT / "data" / "dataset.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------- provenance
def test_merkle_root_is_deterministic_and_matches_manifest():
    man = json.loads((ROOT / "data" / "MANIFEST.json").read_text(encoding="utf-8"))
    _, _, r = merkle.tree(DATA)
    assert r.hex() == man["datasets"]["dataset.json"]["merkle_root"]
    assert merkle.tree(copy.deepcopy(DATA))[2] == r


def test_database_stores_the_same_root():
    con = build_db()
    (root,) = con.execute("SELECT merkle_root FROM DATASET_SNAPSHOTS").fetchone()
    assert root == merkle.tree(DATA)[2].hex()


def test_any_single_change_is_detected():
    _, _, r = merkle.tree(DATA)
    d = copy.deepcopy(DATA)
    wid = sorted(d["works"])[0]
    d["works"][wid][4] += 1                      # one citation more on one paper
    assert merkle.tree(d)[2] != r
    d = copy.deepcopy(DATA)
    d["authors"][sorted(d["authors"])[0]] += " "  # one space in one name
    assert merkle.tree(d)[2] != r


def test_inclusion_proofs_for_every_record():
    recs, leaves, r = merkle.tree(DATA)
    n = len(leaves)
    for m in range(n):
        path = merkle.proof(leaves, m)
        assert len(path) <= math.ceil(math.log2(n))
        assert merkle.verify_proof(leaves[m], m, n, path, r)
    assert not merkle.verify_proof(leaves[0], 1, n, merkle.proof(leaves, 0), r)   # wrong index
    forged = merkle.leaf_hash(("works", "W0", ["forged"]))
    assert not merkle.verify_proof(forged, 0, n, merkle.proof(leaves, 0), r)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 7, 8, 9, 31, 64, 100])
def test_proofs_on_all_tree_shapes(n):
    L = [merkle.leaf_hash(("x", str(i), i)) for i in range(n)]
    r = merkle.root(L)
    assert all(merkle.verify_proof(L[m], m, n, merkle.proof(L, m), r) for m in range(n))


# -------------------------------------------------------------- link prediction
def toy():
    """a-b, a-c, b-c, c-d written in 2020; e-d in 2024 (future)."""
    w = lambda y, au: [f"T{au}", f"{y}-01-01", "article", None, 0, None, "t", "f", "",
                       [[a, "m", "I1"] for a in au]]
    return {"works": {"W1": w(2020, ["a", "b", "c"]), "W2": w(2020, ["c", "d"]),
                      "W3": w(2024, ["e", "d"])}, "authors": {}}


def test_heuristics_on_toy_graph():
    win = linkpred.Window(toy(), 2019, 2022)
    X = linkpred.features(win, [("a", "d"), ("b", "d")])
    f = {k: X[0, i] for i, k in enumerate(linkpred.FEATURES)}
    assert f["cn"] == 1                                  # common neighbour: c
    assert f["jaccard"] == pytest.approx(1 / 2)          # N(a)={b,c}, N(d)={c}: |{c}|/|{b,c}|
    assert f["adamic_adar"] == pytest.approx(1 / math.log(3))
    assert f["resource_alloc"] == pytest.approx(1 / 3)
    assert f["inv_path"] == pytest.approx(1 / 2)
    assert "e" not in win.G                              # 2024 is outside the window


def strip_after(data, year):
    d = copy.deepcopy(data)
    d["works"] = {k: w for k, w in d["works"].items() if int(w[1][:4]) <= year}
    return d


def test_link_features_use_no_future_information():
    split = linkpred.make_split(DATA, (2019, 2021), (2022, 2025), min_train=1)
    past_only = linkpred.Window(strip_after(DATA, 2021), 2019, 2021)
    X2 = linkpred.features(past_only, split["pairs"])
    assert np.array_equal(split["X"], X2)


def test_candidates_are_never_linked_in_training():
    split = linkpred.make_split(DATA, (2019, 2021), (2022, 2025), min_train=1)
    G = split["window"].G
    assert split["pairs"] and not any(G.has_edge(u, v) for u, v in split["pairs"])


# ----------------------------------------------------------------- forecasting
def test_forecast_features_use_no_future_information():
    S, _ = forecast.series({**DATA, "cby": DATA["cby"]})
    for wid, s in list(S.items())[:20]:
        for t in (2022, 2024):
            if t - 1 < s["year"]:
                continue
            cut = dict(s, c={y: v for y, v in s["c"].items() if y <= t - 1})
            assert forecast.feats(s, t)[0] == forecast.feats(cut, t)[0]


def test_forecast_samples_target_is_the_year_count():
    S, _ = forecast.series(DATA)
    X, y, naive, ids, yrs = forecast.samples(S, [2024])
    for i in range(len(y)):
        assert y[i] == S[ids[i]]["c"].get(2024, 0)
        assert naive[i][0] == S[ids[i]]["c"].get(2023, 0)
