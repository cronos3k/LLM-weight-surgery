"""27B suites: generate + score on a split, for several arms in one engine (hot-swapped, paired seeds).

Arms: see janitor.runtime.arms ('base', patch dir, 'ckpt:<dir>', 'a+b' stacks).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from janitor.evaluate.runner import save_jsonl
from janitor.evaluate.suites27 import load_suite, run_suite, split_of, summarize
from janitor.patches.patch import Ledger
from janitor.runtime.arms import ArmSwitcher
from janitor.runtime.vllm_engine import VllmEngine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.8-27B")
    ap.add_argument("--data", default="data")
    ap.add_argument("--suites", default="he+,mbpp+,bfcl")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--arms", default="base")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tp", type=int, default=4)
    ap.add_argument("--pp", type=int, default=1, help="pipeline stages (set VLLM_PP_LAYER_PARTITION for uneven GPUs)")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--seed0", type=int, default=777)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-think", action="store_true")
    ap.add_argument("--tag", default="")
    ap.add_argument("--items-file", default="", help="json list of item ids to restrict to (e.g. a focused gate set)")
    ap.add_argument("--force-close", type=int, default=0, help="budget forcing: extra answer tokens (0 = off)")
    ap.add_argument("--tool-bias", type=float, default=0.0,
                    help="inference-time control: logit bias added to <tool_call> (negative = fewer tool calls)")
    ap.add_argument("--ckpt-diff", default="results/patch0/patch0_diff.json",
                    help="names of tensors that differ, for ckpt:<dir> arms")
    args = ap.parse_args()

    items = []
    for s in args.suites.split(","):
        its = [it for it in load_suite(s, args.data) if split_of(it["id"]) in args.split.split("+")]
        items += its[: args.limit] if args.limit else its
    if args.items_file:
        keep = set(json.loads(Path(args.items_file).read_text()))
        items = [it for it in items if it["id"] in keep]
    out = Path(args.out)
    ledger = Ledger(out / "ledger.jsonl")
    eng = VllmEngine(args.model, tp=args.tp, max_model_len=args.max_tokens + 4096, gpu_mem=0.90,
                     swap_dir=str(out / "swap"), pipeline_parallel_size=args.pp, max_num_seqs=128,
                     max_num_batched_tokens=4096)
    sw = ArmSwitcher(eng, args.model, ckpt_diff=args.ckpt_diff)
    for arm in args.arms.split(","):
        name = sw.set(arm)
        name += args.tag
        t0 = time.time()
        sampling = {"temperature": 0.6, "top_p": 0.95, "top_k": 20} if not args.no_think else {"temperature": 0.7, "top_p": 0.8, "top_k": 20}
        if args.tool_bias:
            sampling["logit_bias"] = {eng.tok.convert_tokens_to_ids("<tool_call>"): args.tool_bias}
        recs = run_suite(eng, items, args.n, args.max_tokens, args.seed0, enable_thinking=not args.no_think,
                         force_close=args.force_close, max_prompt_tokens=4096, **sampling)
        s = {"arm": name, "split": args.split, "seconds": round(time.time() - t0, 1), "n": args.n,
             "think": not args.no_think, "tool_bias": args.tool_bias, "force_close": args.force_close, "items_file": args.items_file, "max_tokens": args.max_tokens, "suites": summarize(recs)}
        save_jsonl(recs, out / f"{args.split}__{name}.jsonl")
        ledger.log("eval", **s)
        print(json.dumps(s), flush=True)


if __name__ == "__main__":
    main()
