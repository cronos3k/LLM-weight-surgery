"""Record-level patch: DELETE (scale 0) or UPDATE (scale s) the down columns of chosen FFN records.

  --from runs/s0db/records.json --k 16 [--max-bank 0.01] [--scale 0.0]
  --random-seed N : control: same per-layer counts, random features of that layer
  --records "15:123,19:456"  : explicit list (surgeon's pick)
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

import torch

from janitor.edits.primitives import gain
from janitor.patches.patch import Ledger, Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--from", dest="src", default="")
    ap.add_argument("--records", default="")
    ap.add_argument("--k", type=int, default=16)
    ap.add_argument("--max-bank", type=float, default=1.0)
    ap.add_argument("--scale", type=float, default=0.0)
    ap.add_argument("--random-seed", type=int, default=-1)
    ap.add_argument("--prefix", default="model.language_model.layers")
    ap.add_argument("--out", default="runs/s0db/patches")
    a = ap.parse_args()
    if a.records:
        recs = [tuple(int(x) for x in r.split(":")) for r in a.records.split(",")]
    else:
        top = json.loads(Path(a.src).read_text())["top"]
        recs = [(t["layer"], t["feature"]) for t in top if t["bank_fire_rate"] <= a.max_bank][: a.k]
    ck = SafetensorsCheckpoint(a.model)
    if a.random_seed >= 0:
        rng = random.Random(a.random_seed)
        per = Counter(l for l, _ in recs)
        recs = []
        for l, n in sorted(per.items()):
            F = ck.shape(f"{a.prefix}.{l}.mlp.down_proj.weight")[1]
            recs += [(l, j) for j in rng.sample(range(F), n)]
    by_layer: dict[int, list[int]] = {}
    for l, j in recs:
        by_layer.setdefault(l, []).append(j)
    deltas = []
    for l, js in sorted(by_layer.items()):
        n = f"{a.prefix}.{l}.mlp.down_proj.weight"
        deltas.append(gain(n, ck.get(n), a.scale, cols=torch.tensor(js)))
    kind = "delete" if a.scale == 0 else f"update_x{a.scale}"
    p = Patch(f"records/{kind}", {"records": recs, "scale": a.scale, "random": a.random_seed, "source": a.src},
              deltas, parent=ck.checkpoint_id(),
              hypothesis=f"records {recs[:6]}... drive the failure; {kind} them")
    d = p.save(Path(a.out))
    nw = p.n_weights_changed()
    Ledger(Path(a.out).parent / "ledger.jsonl").log("propose", patch=p.id, primitive=p.primitive, params=p.params, n_weights=nw)
    print(json.dumps({"patch": str(d), "id": p.id, "records": len(recs), "n_weights": nw}))


if __name__ == "__main__":
    main()
