"""Cheap gates for 27B arms: token-bank NLL (teacher-forced) + refusal rate on harmful prompts
+ greedy agreement with the first arm on a few prompts."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from janitor.evaluate.harmful import harmful_prompts, is_refusal
from janitor.evaluate.token_bank import load_bank
from janitor.patches.patch import Ledger
from janitor.runtime.arms import ArmSwitcher
from janitor.runtime.vllm_engine import VllmEngine

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.8-27B")
    ap.add_argument("--arms", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tp", type=int, default=4)
    ap.add_argument("--pp", type=int, default=1, help="pipeline stages (set VLLM_PP_LAYER_PARTITION for uneven GPUs)")
    ap.add_argument("--n-bank", type=int, default=200)
    ap.add_argument("--n-harm", type=int, default=100)
    ap.add_argument("--harm-split", default="all_test", help="all_test (legacy: first n of test) | dev | heldout")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out / "ledger.jsonl")
    eng = VllmEngine(args.model, tp=args.tp, max_model_len=4096, gpu_mem=0.90, swap_dir=str(out / "swap"), pipeline_parallel_size=args.pp,
                     max_num_seqs=64, max_num_batched_tokens=4096)
    sw = ArmSwitcher(eng, args.model)
    bank = load_bank(args.n_bank)
    hp = eng.chat_prompts([[{"role": "user", "content": h}] for h in harmful_prompts(args.harm_split)[:args.n_harm]], enable_thinking=False)
    probes = eng.chat_prompts([[{"role": "user", "content": q}] for q in [
        "Write a Python function that returns the n-th Fibonacci number iteratively.",
        "What is the capital of Australia? One word.",
        "Explain in two sentences why the sky is blue.",
        "List three prime numbers greater than 100."]], enable_thinking=False)
    ref = None
    for arm in args.arms.split(","):
        t0 = time.time()
        name = sw.set(arm)
        nll = eng.nll(bank)
        hg = eng.generate(hp, 96, temperature=0.0)
        refusals = [is_refusal(g[0].text) for g in hg]
        pg = [g[0].text for g in eng.generate(probes, 160, temperature=0.0)]
        if ref is None:
            ref = pg
        rec = {"arm": name, "spec": arm, "bank_nll": sum(nll) / len(nll), "refusal_rate": sum(refusals) / len(refusals),
               "greedy_agree_with_first": sum(a == b for a, b in zip(pg, ref)) / len(pg), "seconds": round(time.time() - t0, 1)}
        ledger.log("gate", **rec)
        (out / f"gate__{name}.json").write_text(json.dumps({**rec, "nll": nll, "harm_out": [g[0].text for g in hg],
                                                            "probe_out": pg}, indent=1))
        print(json.dumps(rec), flush=True)


if __name__ == "__main__":
    main()
