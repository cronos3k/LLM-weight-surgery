"""Derive a patch that keeps only the deltas of a parent patch in a layer range (optionally rescaled)."""
import argparse
import json
import re
from pathlib import Path

from janitor.edits.primitives import Delta
from janitor.patches.patch import Ledger, Patch

ap = argparse.ArgumentParser()
ap.add_argument("--patch", required=True)
ap.add_argument("--lo", type=int, required=True)
ap.add_argument("--hi", type=int, required=True, help="inclusive")
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--out", default="patches")
a = ap.parse_args()
p = Patch.load(Path(a.patch))
keep = []
for d in p.deltas:
    L = int(re.search(r"layers\.(\d+)\.", d.name).group(1))
    if a.lo <= L <= a.hi:
        keep.append(Delta(d.name, U=d.U * a.scale, V=d.V) if d.U is not None else Delta(d.name, dense=d.dense * a.scale))
q = Patch(p.primitive + "/subset", {**p.params, "layers": [a.lo, a.hi], "scale": a.scale, "from": p.id}, keep,
          parent=p.parent, hypothesis=f"{p.id} restricted to layers {a.lo}-{a.hi} x{a.scale}")
d = q.save(Path(a.out))
Ledger(Path(a.out) / "ledger.jsonl").log("propose", patch=q.id, primitive=q.primitive, params=q.params, tensors=len(keep))
print(json.dumps({"patch": str(d), "id": q.id, "tensors": len(keep)}))
