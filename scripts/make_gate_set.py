"""Build a failure-focused gate set from a baseline run: every item (in --split) with >= 1 failed
sample, plus --n-pass random all-pass items as a regression guard. Re-sample both arms with NEW seeds
when using it, so regression-to-the-mean affects A and B equally."""
import argparse
import json
import random

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import split_of

ap = argparse.ArgumentParser()
ap.add_argument("--gens", required=True)
ap.add_argument("--split", default="dev")
ap.add_argument("--n-pass", type=int, default=40)
ap.add_argument("--out", required=True)
a = ap.parse_args()
per = {}
for r in load_jsonl(a.gens):
    if split_of(r["id"]) == a.split:
        per.setdefault(r["id"], []).append(r["correct"])
fail = sorted(k for k, v in per.items() if not all(v))
ok = sorted(k for k, v in per.items() if all(v))
random.Random(0).shuffle(ok)
ids = fail + ok[: a.n_pass]
json.dump(ids, open(a.out, "w"))
print(json.dumps({"fail_items": len(fail), "pass_items": min(a.n_pass, len(ok)), "total": len(ids)}))
