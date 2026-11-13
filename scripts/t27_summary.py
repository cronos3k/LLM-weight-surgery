"""Tool-relevance round: per-category BFCL accuracy for one or more generation files, with paired
deltas (vs the first file) on decline (irrelevance) and relevance items, optionally per split."""
from __future__ import annotations

import argparse
from collections import defaultdict

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.stats import paired
from janitor.evaluate.suites27 import split_of
from janitor.evaluate.tool_tasks import DECLINE_CATS


def per_item(path: str, split: str | None) -> dict[str, tuple[str, float]]:
    acc: dict[str, list] = defaultdict(list)
    cat = {}
    for r in load_jsonl(path):
        if split and split_of(r["id"]) != split:
            continue
        acc[r["id"]].append(float(r["correct"]))
        cat[r["id"]] = r["cat"]
    return {i: (cat[i], sum(v) / len(v)) for i, v in acc.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--split", default="", help="practice | dev | heldout (default: all in file)")
    a = ap.parse_args()
    runs = [per_item(f, a.split or None) for f in a.files]
    base = runs[0]
    cats = sorted({c for c, _ in base.values()})
    print("cat".ljust(20) + "".join(f.split("__")[-1][:22].rjust(24) for f in a.files))
    for c in cats:
        row = [sum(v for k, (cc, v) in r.items() if cc == c) / max(1, sum(1 for cc, _ in r.values() if cc == c)) for r in runs]
        n = sum(1 for cc, _ in base.values() if cc == c)
        print(f"{c} ({n})".ljust(20) + "".join(f"{100 * x:24.1f}" for x in row))
    for label, sel in (("DECLINE", lambda c: c in DECLINE_CATS), ("RELEVANCE", lambda c: c not in DECLINE_CATS)):
        ids = sorted(i for i, (c, _) in base.items() if sel(c) and all(i in r for r in runs))
        for f, r in zip(a.files[1:], runs[1:]):
            res = paired([base[i][1] for i in ids], [r[i][1] for i in ids])
            print(f"{label:10s} {f.split('__')[-1][:30]:30s} {res.fmt()}")


if __name__ == "__main__":
    main()
