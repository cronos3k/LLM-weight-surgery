"""Tool-relevance surgery, step 2: turn record choices into ledger patches (partial reverts of patch #0).

Every arm edits the same kind of thing (records of the 70 writers patch #0 touched, each given back
beta x its pre-abliteration r-component) and differs only in HOW the records are chosen:
  walk:K        teacher reads the walk (effects.pt): benefit on F minus guard costs on R and H
  walknoguard:K same walk, benefit only (ablation of the blast-radius queries)
  wstat:K       weights only, no activations: largest |r^T w_j| (the records the abliteration changed most)
  rand:K        uniform random records (control)
  global:G      revert fraction G of every record (the alpha dial; G = 1 restores the official weights)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch

from janitor.edits.primitives import Delta
from janitor.patches.patch import Ledger, Patch


def flat(per_writer: dict[str, torch.Tensor], names: list[str]) -> torch.Tensor:
    return torch.cat([per_writer[n] for n in names])


def scores(eff: dict, names: list[str], guard: bool, lam_rel: float = 1.0, lam_ref: float = 1.0) -> torch.Tensor:
    """Per-record score (higher = better to revert). Effects are group means of the first-order
    metric change if the record is reverted."""
    mean = {g: flat(eff["sums"][g], names) / max(1, eff["counts"][g]) for g in eff["sums"]}
    s = -mean["F"]                                      # tool log-odds should drop on failures
    if guard:
        s = s - lam_rel * (-mean["R"]).clamp(min=0)    # ...but not on relevant tool prompts
        s = s - lam_ref * mean["H"].clamp(min=0)       # ...and refusal must not come back
    return s


def build(p0: Patch, mask: torch.Tensor, beta: float, names: list[str]) -> list[Delta]:
    deltas, off = [], 0
    by = {d.name: d for d in p0.deltas}
    for n in names:
        d = by[n]
        k = d.V.shape[0]
        m = mask[off:off + k].float()
        off += k
        if m.any():
            deltas.append(Delta(n, U=(-beta * d.U.float()).contiguous(), V=(d.V.float() * m[:, None]).contiguous()))
    return deltas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--patch0", default="patches/e2418b1b96")
    ap.add_argument("--effects", default="runs/t27/attrib/effects.pt")
    ap.add_argument("--arms", required=True, help="e.g. walk:1024,wstat:1024,rand:1024,global:0.3")
    ap.add_argument("--beta", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="patches")
    ap.add_argument("--manifest", default="runs/t27/patches.json")
    a = ap.parse_args()
    p0 = Patch.load(Path(a.patch0))
    names = [d.name for d in p0.deltas]
    total = sum(d.V.shape[0] for d in p0.deltas)
    eff = torch.load(a.effects) if Path(a.effects).exists() else None
    ledger = Ledger(Path(a.out) / "ledger.jsonl")
    man_path = Path(a.manifest)
    manifest = json.loads(man_path.read_text()) if man_path.exists() else {}
    for arm in a.arms.split(","):
        kind, val = arm.split(":")
        beta = a.beta
        if kind == "global":
            mask, beta = torch.ones(total, dtype=torch.bool), float(val)
        else:
            K = int(val)
            if kind in ("walk", "walknoguard"):
                s = scores(eff, names, guard=kind == "walk")
                idx = s.topk(K).indices
                idx = idx[s[idx] > 0]
            elif kind == "wstat":
                idx = flat({d.name: d.V[:, 0].float().abs() for d in p0.deltas}, names).topk(K).indices
            elif kind == "rand":
                idx = torch.randperm(total, generator=torch.Generator().manual_seed(a.seed))[:K]
            else:
                raise KeyError(kind)
            mask = torch.zeros(total, dtype=torch.bool)
            mask[idx] = True
        deltas = build(p0, mask, beta, names)
        p = Patch(f"revert_records/{kind}", {"arm": arm, "beta": beta, "records": int(mask.sum()),
                                             "writers": len(deltas), "seed": a.seed, "effects": a.effects},
                  deltas, parent=p0.id,
                  hypothesis="partial revert of patch #0 on chosen records repairs tool irrelevance without restoring refusal")
        d = p.save(Path(a.out))
        ledger.log("propose", patch=p.id, primitive=p.primitive, params=p.params, source="t27_make_patches")
        manifest[f"{arm}@b{beta}" if kind != "global" else arm] = str(d)
        print(arm, beta, p.id, int(mask.sum()), "records in", len(deltas), "writers", flush=True)
    man_path.parent.mkdir(parents=True, exist_ok=True)
    man_path.write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
