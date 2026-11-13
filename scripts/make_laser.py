"""LASER-style patch: keep the top `keep` fraction of singular components of chosen matrices
(the rest are removed). One hypothesis per patch: 'matrix M of layer L carries removable noise'."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch

from janitor.edits.primitives import spectral_trim
from janitor.patches.patch import Ledger, Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--layers", required=True)
    ap.add_argument("--matrix", default="mlp.up_proj")
    ap.add_argument("--keep", type=float, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    torch.set_num_threads(32)
    ck = SafetensorsCheckpoint(args.model)
    layers = [int(x) for x in args.layers.split(",")]
    deltas = []
    for l in layers:
        n = f"model.language_model.layers.{l}.{args.matrix}.weight"
        deltas.append(spectral_trim(n, ck.get(n), keep=args.keep))
    p = Patch("spectral_trim", {"layers": layers, "matrix": args.matrix, "keep": args.keep}, deltas,
              parent=ck.checkpoint_id(), hypothesis=f"low singular components of {args.matrix} in {layers} are noise")
    d = p.save(Path(args.out))
    Ledger(Path(args.out).parent / "ledger.jsonl").log("propose", patch=p.id, primitive=p.primitive, params=p.params)
    print(json.dumps({"patch": str(d), "id": p.id}))


if __name__ == "__main__":
    main()
