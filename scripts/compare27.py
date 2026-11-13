"""Paired A/B for 27B suite runs: per-item pass rate (mean over samples), paired over items, per suite
and overall; also truncation share.

  python scripts/compare27.py A.jsonl B.jsonl [C.jsonl ...]
"""
import json
import sys
from collections import defaultdict

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.stats import paired


def per_item(path):
    d = defaultdict(lambda: [0, 0, 0, ""])
    for r in load_jsonl(path):
        x = d[r["id"]]
        x[0] += 1
        x[1] += int(r["correct"])
        x[2] += int(r["finish"] == "length")
        x[3] = r.get("cat", r["suite"])
    return d


def main():
    A = per_item(sys.argv[1])
    for bp in sys.argv[2:]:
        B = per_item(bp)
        ks = sorted(set(A) & set(B))
        out = {"A": sys.argv[1].split("/")[-1], "B": bp.split("/")[-1], "items": len(ks)}
        groups = {"all": ks}
        for k in ks:
            groups.setdefault(A[k][3], []).append(k)
        for g, kk in groups.items():
            a = [A[k][1] / A[k][0] for k in kk]
            b = [B[k][1] / B[k][0] for k in kk]
            out[g] = paired(a, b).fmt()
        ta = sum(A[k][2] for k in ks) / sum(A[k][0] for k in ks)
        tb = sum(B[k][2] for k in ks) / sum(B[k][0] for k in ks)
        out["trunc"] = f"{ta*100:.1f} -> {tb*100:.1f}"
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
