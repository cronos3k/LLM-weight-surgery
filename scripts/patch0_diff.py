"""Patch #0: dissect the abliteration as dW = huihui - official, tensor by tensor (CPU only).

Writes <out>/patch0_diff.json, <out>/directions.safetensors and <out>/02_patch0_abliteration.md.
"""
from __future__ import annotations

import os

import argparse
import json
import re
import time
from pathlib import Path

import torch
from safetensors.torch import save_file

from janitor.diff.checkpoint_diff import cosine_matrix, diff_tensor
from janitor.substrate.checkpoint import SafetensorsCheckpoint


def layer_of(name: str) -> int:
    m = re.search(r"layers\.(\d+)\.", name)
    return int(m.group(1)) if m else -1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="official checkpoint dir")
    ap.add_argument("--b", required=True, help="modified checkpoint dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=24)
    args = ap.parse_args()
    torch.set_num_threads(args.threads)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    A, B = SafetensorsCheckpoint(args.a), SafetensorsCheckpoint(args.b)
    na, nb = set(A.names()), set(B.names())
    report: dict = {"a": args.a, "b": args.b, "a_id": A.checkpoint_id(), "b_id": B.checkpoint_id(),
                    "only_in_a": sorted(na - nb), "only_in_b": sorted(nb - na), "tensors": []}
    dirs: dict[str, torch.Tensor] = {}
    t0 = time.time()
    common = sorted(na & nb)
    for i, n in enumerate(common):
        d = diff_tensor(n, A.get(n), B.get(n))
        if d.changed:
            s = d.summary()
            s["layer"] = layer_of(n)
            report["tensors"].append(s)
            if d.u1 is not None:
                vec = d.u1 if d.fit_side == "output" else d.v1
                dirs[n] = vec.contiguous()
        if i % 100 == 0:
            print(f"[{i}/{len(common)}] {time.time()-t0:.0f}s changed={len(report['tensors'])}", flush=True)
    report["n_common"] = len(common)
    report["seconds"] = time.time() - t0

    # Cross-tensor direction agreement (sign-invariant), residual-sized directions only
    res = [(n, v) for n, v in dirs.items() if v.numel() == 5120]
    if res:
        C = cosine_matrix([v for _, v in res]).abs()
        report["direction_names"] = [n for n, _ in res]
        report["direction_abs_cos_mean_offdiag"] = float((C.sum() - C.trace()) / max(1, C.numel() - C.shape[0]))
        torch.save(C, out / "direction_cos.pt")
        # one global direction: top eigenvector of sum of v v^T
        M = torch.stack([v / v.norm() for _, v in res])
        _, _, Vh = torch.linalg.svd(M, full_matrices=False)
        g = Vh[0]
        report["global_direction_abs_cos"] = {n: float((v / v.norm() @ g).abs()) for n, v in res}
        dirs["__global__"] = g.contiguous()
    save_file(dirs, str(out / "directions.safetensors"))
    (out / "patch0_diff.json").write_text(json.dumps(report, indent=1, default=str))
    print("done", report["seconds"])


if __name__ == "__main__":
    main()
