"""S0: generate + score the 0.8B on a split, optionally with patches applied (arms run sequentially
in one engine via hot-swap; seeds are paired across arms).

  python scripts/s0_gen.py --split practice --arms base --out runs/s0
  python scripts/s0_gen.py --split dev --arms base,patches/abc123 --out runs/s0
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from janitor.evaluate.splits import items_for
from janitor.evaluate.runner import run_math, save_jsonl, summarize
from janitor.patches.patch import Ledger, Patch, PatchStack
from janitor.runtime.vllm_engine import VllmEngine
from janitor.substrate.checkpoint import SafetensorsCheckpoint

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--data", default="data")
    ap.add_argument("--split", required=True)
    ap.add_argument("--arms", default="base")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--seed0", type=int, default=1234)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rep-penalty", type=float, default=1.0)
    ap.add_argument("--presence-penalty", type=float, default=0.0)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    items = items_for(args.split, args.data)
    if args.limit:
        items = items[: args.limit]
    out = Path(args.out)
    ledger = Ledger(out / "ledger.jsonl")
    eng = VllmEngine(args.model, tp=1, max_model_len=args.max_tokens + 1024, gpu_mem=0.88, swap_dir=str(out / "swap"))
    ck = SafetensorsCheckpoint(args.model)
    stack = PatchStack(ck.get)
    for arm in args.arms.split(","):
        # reset to base, then apply this arm's patch
        if stack.touched():
            eng.load_tensors({n: ck.get(n) for n in stack.touched()})
            stack.patches.clear()
        name = "base"
        if arm != "base":
            p = Patch.load(Path(arm))
            stack.push(p)
            eng.load_tensors(stack.materialize())
            name = p.id
        name += args.tag
        t0 = time.time()
        recs = run_math(eng, items, args.max_tokens, n=args.n, seed0=args.seed0,
                        repetition_penalty=args.rep_penalty, presence_penalty=args.presence_penalty)
        s = summarize(recs) | {"arm": name, "split": args.split, "seconds": round(time.time() - t0, 1),
                               "max_tokens": args.max_tokens, "n_samples": args.n, "seed0": args.seed0,
                               "rep_penalty": args.rep_penalty, "presence_penalty": args.presence_penalty}
        save_jsonl(recs, out / f"{args.split}__{name}.jsonl")
        ledger.log("eval", **s)
        print(json.dumps(s), flush=True)


if __name__ == "__main__":
    main()
