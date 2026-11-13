"""Paired A/B comparison of two run files (same items, same seeds): accuracy + loop + truncation deltas.

  python scripts/compare.py runs/s0/dev__base_pp15.jsonl runs/s0/dev__X_pp15.jsonl [more B files...]
"""
import json
import sys

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.stats import paired


def keyed(path):
    return {(r["id"], r["sample"]): r for r in load_jsonl(path)}


def main():
    A = keyed(sys.argv[1])
    for bpath in sys.argv[2:]:
        B = keyed(bpath)
        ks = sorted(set(A) & set(B))
        out = {"A": sys.argv[1].split("/")[-1], "B": bpath.split("/")[-1], "n": len(ks)}
        for m, f in [("acc", lambda r: float(r["correct"])), ("loop", lambda r: float(r["loop"])),
                     ("trunc", lambda r: float(r["finish"] == "length"))]:
            res = paired([f(A[k]) for k in ks], [f(B[k]) for k in ks])
            out[m] = res.fmt()
        out["rescued"] = sum((not A[k]["correct"]) and B[k]["correct"] for k in ks)
        out["lost"] = sum(A[k]["correct"] and not B[k]["correct"] for k in ks)
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
