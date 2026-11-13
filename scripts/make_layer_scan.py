"""Per-layer record candidates for a causal replay scan: in each layer, the K records with the highest
loop-specific firing (spec = act_loop - act_pre) among those with bank fire rate <= max_bank.
Writes one DELETE patch per layer and a manifest mapping layer -> patch id."""
import argparse
import json
from pathlib import Path

import torch

from janitor.edits.primitives import gain
from janitor.patches.patch import Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="models/Qwen3.5-0.8B")
ap.add_argument("--stats", default="runs/s0db/records_stats.pt")
ap.add_argument("--k", type=int, default=16)
ap.add_argument("--max-bank", type=float, default=0.02)
ap.add_argument("--key", default="spec", choices=["spec", "onset"])
ap.add_argument("--scale", type=float, default=0.0)
ap.add_argument("--out", default="runs/s0db/scan")
a = ap.parse_args()
st = torch.load(a.stats)
ck = SafetensorsCheckpoint(a.model)
man = {}
for l, s in st.items():
    score = s[a.key].clone()
    score[s["bank_fr"] > a.max_bank] = -1e9
    js = score.topk(a.k).indices
    n = f"model.language_model.layers.{l}.mlp.down_proj.weight"
    p = Patch(f"records/scan_{a.key}", {"layer": int(l), "records": js.tolist(), "scale": a.scale}, [gain(n, ck.get(n), a.scale, cols=js)],
              parent=ck.checkpoint_id(), hypothesis=f"loop-specific records of layer {l} cause the loop")
    p.save(Path(a.out))
    man[int(l)] = {"id": p.id, "records": js.tolist(), "spec_mean": float(s[a.key][js].mean())}
Path(a.out).mkdir(parents=True, exist_ok=True)
(Path(a.out) / f"manifest_{a.key}_k{a.k}_s{a.scale}.json").write_text(json.dumps(man, indent=1))
print(json.dumps({l: m["id"] for l, m in man.items()}))
