"""
Author: Lokmane AMARI

merkle.py - verifiable datasets with a Merkle tree (RFC 6962, the structure used by
Certificate Transparency logs and, in spirit, by Git).

Every record of a crawl (one author, one work, one citation link, ...) becomes a LEAF:
    leaf_hash = SHA-256(0x00 || canonical JSON of [section, key, value])
Internal nodes hash their two children with another prefix (domain separation, which blocks
second-preimage attacks):
    node_hash = SHA-256(0x01 || left || right)
The ROOT (64 hex characters) is a fingerprint of the whole dataset:
  * change one character of one record and the root changes;
  * an INCLUSION PROOF of about log2(n) hashes proves that a record belongs to the dataset
    without revealing or re-hashing the others.
The root is printed in the report, written to data/MANIFEST.json and stored in the database
(table DATASET_SNAPSHOTS), so a reader can check that the data of the report is the data crawled.

Usage:
    python provenance/merkle.py build              # (re)write data/MANIFEST.json
    python provenance/merkle.py verify             # recompute and compare with the manifest
    python provenance/merkle.py prove works W3083961251    # print and check an inclusion proof
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASETS = {"dataset.json": ROOT / "data" / "dataset.json",
            "lab_dataset.json": ROOT / "lab" / "data" / "lab_dataset.json"}
MANIFEST = ROOT / "data" / "MANIFEST.json"


def _h(b):
    return hashlib.sha256(b).digest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def records(data):
    """Deterministic list of (section, key, value) records of a crawl."""
    out = []
    for section in sorted(data):
        v = data[section]
        if isinstance(v, dict):
            out += [(section, k, v[k]) for k in sorted(v)]
        else:
            out += [(section, str(i), x) for i, x in enumerate(v)]
    return out


def leaf_hash(rec):
    return _h(b"\x00" + canonical(list(rec)))


def _split(n):
    """Largest power of two strictly smaller than n (RFC 6962)."""
    k = 1
    while k * 2 < n:
        k *= 2
    return k


def root(leaves):
    n = len(leaves)
    if n == 0:
        return _h(b"")
    if n == 1:
        return leaves[0]
    k = _split(n)
    return _h(b"\x01" + root(leaves[:k]) + root(leaves[k:]))


def proof(leaves, m):
    """Audit path of leaf m (RFC 6962 section 2.1.1)."""
    n = len(leaves)
    if n <= 1:
        return []
    k = _split(n)
    if m < k:
        return proof(leaves[:k], m) + [root(leaves[k:])]
    return proof(leaves[k:], m - k) + [root(leaves[:k])]


def verify_proof(leaf, m, n, path, expected_root):
    """Recompute the root from one leaf and its audit path (RFC 9162 algorithm)."""
    fn, sn, r = m, n - 1, leaf
    for p in path:
        if sn == 0:
            return False
        if fn % 2 == 1 or fn == sn:
            r = _h(b"\x01" + p + r)
            while fn % 2 == 0 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            r = _h(b"\x01" + r + p)
        fn >>= 1
        sn >>= 1
    return sn == 0 and r == expected_root


def tree(data):
    recs = records(data)
    leaves = [leaf_hash(r) for r in recs]
    return recs, leaves, root(leaves)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_manifest():
    man = {"algorithm": "Merkle tree, RFC 6962 (SHA-256, 0x00 leaf / 0x01 node prefixes)",
           "source": "OpenAlex REST API (api.openalex.org)", "crawled_on": "2026-12-18",
           "datasets": {}}
    for name, path in DATASETS.items():
        if not path.exists():
            continue
        recs, leaves, r = tree(load(path))
        man["datasets"][name] = {"records": len(recs), "merkle_root": r.hex(),
                                 "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(man, indent=1), encoding="utf-8")
    return man


def verify_manifest():
    man = load(MANIFEST)
    ok = True
    for name, info in man["datasets"].items():
        _, _, r = tree(load(DATASETS[name]))
        good = r.hex() == info["merkle_root"]
        ok &= good
        print(f"{name:18s} {'OK      ' if good else 'TAMPERED'} root {r.hex()[:16]}...")
    return ok


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "verify"
    if cmd == "build":
        for k, v in build_manifest()["datasets"].items():
            print(f"{k:18s} {v['records']:6d} records  root {v['merkle_root']}")
    elif cmd == "verify":
        sys.exit(0 if verify_manifest() else 1)
    elif cmd == "prove":
        section, key = argv[2], argv[3]
        recs, leaves, r = tree(load(DATASETS["dataset.json"]))
        m = next(i for i, x in enumerate(recs) if x[0] == section and x[1] == key)
        path = proof(leaves, m)
        print(f"record {section}/{key} = leaf {m} of {len(leaves)}; audit path of {len(path)} hashes:")
        for p in path:
            print("  ", p.hex())
        print("proof valid:", verify_proof(leaves[m], m, len(leaves), path, r))


if __name__ == "__main__":
    main(sys.argv)
