"""S0: build candidate loop-removal patches from mined directions (one hypothesis per patch).

Patch families:
  cols64   : Exp-8-like. In down_proj of the chosen layers, project the loop direction out of the
             64 output columns (neurons) most aligned with it.
  full     : project it out of the whole down_proj of the chosen layers.
  writers  : abliteration-style. Project out of every residual writer (down_proj, o_proj / out_proj)
             in a band of layers, using each layer's own direction.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch

from janitor.edits.primitives import project_out
from janitor.patches.patch import Ledger, Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint

PFX = "model.language_model.layers"


def writers(ck: SafetensorsCheckpoint, layer: int) -> list[str]:
    cands = [f"{PFX}.{layer}.mlp.down_proj.weight", f"{PFX}.{layer}.self_attn.o_proj.weight",
             f"{PFX}.{layer}.linear_attn.out_proj.weight"]
    names = set(ck.names())
    return [c for c in cands if c in names]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--dirs", required=True)
    ap.add_argument("--contrast", default="loop_vs_clean")
    ap.add_argument("--layers", required=True, help="comma list of decoder layers")
    ap.add_argument("--family", required=True, choices=["cols64", "full", "writers"])
    ap.add_argument("--alpha", type=float, default=1.0)
    ap.add_argument("--ncols", type=int, default=64)
    ap.add_argument("--out", required=True)
    ap.add_argument("--random-seed", type=int, default=-1, help=">=0: replace the direction by a random unit vector (control)")
    args = ap.parse_args()
    ck = SafetensorsCheckpoint(args.model)
    dirs = torch.load(args.dirs)[args.contrast]
    layers = [int(x) for x in args.layers.split(",")]
    deltas = []
    for l in layers:
        u = dirs[l + 1]  # hidden_states[l+1] is the residual after layer l
        if args.random_seed >= 0:
            g = torch.Generator().manual_seed(args.random_seed + l)
            u = torch.randn(u.shape, generator=g)
        if args.family == "writers":
            for n in writers(ck, l):
                deltas.append(project_out(n, ck.get(n), u, args.alpha))
        else:
            n = f"{PFX}.{l}.mlp.down_proj.weight"
            W = ck.get(n)
            cols = None
            if args.family == "cols64":
                cols = (u.float() @ W.float()).abs().topk(args.ncols).indices
            deltas.append(project_out(n, W, u, args.alpha, cols=cols))
    p = Patch(f"project_out/{args.family}", {"layers": layers, "alpha": args.alpha, "contrast": args.contrast if args.random_seed < 0 else f"random{args.random_seed}",
                                             "ncols": args.ncols if args.family == "cols64" else None},
              deltas, parent=ck.checkpoint_id(),
              hypothesis=f"loop direction ({args.contrast}) written by layers {layers} drives repetition")
    d = p.save(Path(args.out))
    nw = p.n_weights_changed()
    Ledger(Path(args.out).parent / "ledger.jsonl").log("propose", patch=p.id, primitive=p.primitive, params=p.params,
                                                      n_weights=nw, tensors=p.touched())
    print(json.dumps({"patch": str(d), "id": p.id, "n_weights": nw, "tensors": len(deltas)}))


if __name__ == "__main__":
    main()
