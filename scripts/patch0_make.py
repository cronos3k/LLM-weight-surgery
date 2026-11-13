"""Patch #0: rebuild the huihui abliteration as a ledger patch (one direction, rank-1 per tensor)
and check how exactly official + patch reproduces the huihui tensors.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from safetensors.torch import load_file

from janitor.edits.primitives import project_out
from janitor.patches.patch import Ledger, Patch
from janitor.substrate.checkpoint import SafetensorsCheckpoint


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--diff", default="results/patch0/patch0_diff.json")
    ap.add_argument("--dirs", default="results/patch0/directions.safetensors")
    ap.add_argument("--alpha", type=float, default=0.0, help="0 = refit one global alpha")
    ap.add_argument("--out", default="patches")
    args = ap.parse_args()
    A, B = SafetensorsCheckpoint(args.a), SafetensorsCheckpoint(args.b)
    rep = json.loads(Path(args.diff).read_text())
    names = [t["name"] for t in rep["tensors"]]
    r = load_file(args.dirs)["__global__"].float()
    r = r / r.norm()
    # Refit one global alpha by least squares over all tensors: dW = -a r (r^T W)
    num = den = 0.0
    for n in names:
        W, D = A.get(n).float(), B.get(n).float() - A.get(n).float()
        rW = r @ W
        num += float((r @ D) @ rW)
        den += float(rW @ rW)
    alpha = args.alpha or -num / den
    deltas, stats = [], []
    for n in names:
        W, Wb = A.get(n), B.get(n)
        d = project_out(n, W, r, alpha)
        rec = d.apply(W)  # bf16
        eq = float((rec == Wb).float().mean())
        err = float((rec.float() - Wb.float()).norm() / (Wb.float() - W.float()).norm())
        stats.append({"name": n, "bitwise_equal_frac": eq, "rel_err_vs_dW": err})
        deltas.append(d)
    p = Patch("project_out/abliteration", {"alpha": alpha, "direction": "global top singular dir of 70 dW"},
              deltas, parent=A.checkpoint_id(), author="huihui-ai (reconstructed)",
              hypothesis="huihui abliteration = one refusal direction projected out of residual writers L17-51")
    pd = p.save(Path(args.out))
    Ledger(Path(args.out) / "ledger.jsonl").log("propose", patch=p.id, primitive=p.primitive, params=p.params,
                                                tensors=len(deltas), source="patch0")
    eqs = [s["bitwise_equal_frac"] for s in stats]
    errs = [s["rel_err_vs_dW"] for s in stats]
    summ = {"patch": str(pd), "id": p.id, "alpha": alpha, "n_tensors": len(deltas),
            "bitwise_equal_frac_mean": sum(eqs) / len(eqs), "bitwise_equal_frac_min": min(eqs),
            "rel_err_vs_dW_mean": sum(errs) / len(errs), "rel_err_vs_dW_max": max(errs)}
    Path("results/patch0/patch0_reconstruction.json").write_text(json.dumps({"summary": summ, "per_tensor": stats}, indent=1))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
