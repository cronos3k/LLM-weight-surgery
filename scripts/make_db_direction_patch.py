"""Hybrid record-level UPDATE: choose records with the database view (loop-specific firing), then
update their value vectors by removing alpha x their write along the loop direction:
  W[:, j] <- W[:, j] - alpha * u (u^T W[:, j])   for chosen j.
Selection score per record j in layer l:
  'act'    : spec_j * max(0, u^T down_j * sign)  (fires in loops AND writes the loop direction)
  'weight' : |u^T down_j|                        (last night's rule, for reference)
"""
import argparse
import json
from pathlib import Path

import torch

from janitor.edits.primitives import Delta, project_out
from janitor.patches.patch import Ledger, Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="models/Qwen3.5-0.8B")
ap.add_argument("--stats", default="runs/s0db/records_stats.pt")
ap.add_argument("--dirs", default="runs/s0/dirs/loop_dirs.pt")
ap.add_argument("--layers", default="15,19")
ap.add_argument("--ncols", type=int, default=64)
ap.add_argument("--alpha", type=float, default=6.0)
ap.add_argument("--select", default="act", choices=["act", "weight"])
ap.add_argument("--delete", action="store_true", help="zero the chosen records instead of the direction update")
ap.add_argument("--out", default="runs/s0db/patches")
ap.add_argument("--dir-key", default="loop_vs_clean")
a = ap.parse_args()
st = torch.load(a.stats)
dirs = torch.load(a.dirs)[a.dir_key]
ck = SafetensorsCheckpoint(a.model)
deltas, chosen = [], {}
for l in [int(x) for x in a.layers.split(",")]:
    n = f"model.language_model.layers.{l}.mlp.down_proj.weight"
    W = ck.get(n)
    u = dirs[l + 1].float()
    u = u / u.norm()
    w = u @ W.float()  # write of each record along u
    if a.select == "weight":
        score = w.abs()
    else:
        spec = st[l]["spec"]
        score = spec.clamp(min=0) * w.clamp(min=0) + (-spec).clamp(min=0) * (-w).clamp(min=0)  # net push along u in loops
    cols = score.topk(a.ncols).indices
    chosen[l] = cols.tolist()
    if a.delete:
        D = torch.zeros_like(W, dtype=torch.float32)
        D[:, cols] = -W.float()[:, cols]
        deltas.append(Delta(n, dense=D))
    else:
        deltas.append(project_out(n, W, u, a.alpha, cols=cols))
kind = "delete" if a.delete else f"dirupdate_a{a.alpha}"
p = Patch(f"records/{kind}/{a.select}", {"layers": a.layers, "ncols": a.ncols, "alpha": a.alpha, "select": a.select, "records": chosen},
          deltas, parent=ck.checkpoint_id(), hypothesis=f"records chosen by {a.select}; {kind}")
d = p.save(Path(a.out))
nw = p.n_weights_changed()
overlap = None
Ledger(Path(a.out).parent / "ledger.jsonl").log("propose", patch=p.id, primitive=p.primitive, params={k: v for k, v in p.params.items() if k != "records"}, n_weights=nw)
print(json.dumps({"id": p.id, "n_weights": nw, "select": a.select, "kind": kind}))
