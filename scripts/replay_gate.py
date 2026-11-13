"""Replay debugger as a gate: re-run each failing PRACTICE trajectory's exact prefix up to the token
where it went wrong (loop onset), continue greedily under each arm, and measure whether the
failure re-forms (repetitive tail) or the model escapes (closes thinking / reaches an answer).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from janitor.evaluate.math_tasks import MATH_INSTR
from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.splits import items_for
from janitor.observe.loops import loop_onset, tail_repetition
from janitor.runtime.arms import ArmSwitcher
from janitor.runtime.vllm_engine import VllmEngine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--gens", default="runs/s0/practice__base.jsonl")
    ap.add_argument("--data", default="data")
    ap.add_argument("--arms", required=True)
    ap.add_argument("--out", default="runs/s0db/replay")
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--new", type=int, default=768)
    a = ap.parse_args()
    qs = {it["id"]: it["question"] for it in items_for("practice", a.data)}
    eng = VllmEngine(a.model, tp=1, max_model_len=10240, gpu_mem=0.85, swap_dir=str(Path(a.out) / "swap"))
    sw = ArmSwitcher(eng, a.model)
    prompts = []
    for r in load_jsonl(a.gens):
        if not r["loop"]:
            continue
        on = loop_onset(r["text"])
        if on is None or on < 500:
            continue
        p = eng.chat_prompts([[{"role": "user", "content": f"{qs[r['id']]}\n{MATH_INSTR}"}]])[0]
        prompts.append(p + r["text"][:on])
        if len(prompts) >= a.n:
            break
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for arm in a.arms.split(","):
        name = sw.set(arm)
        gens = eng.generate(prompts, a.new, temperature=0.0)
        texts = [g[0].text for g in gens]
        rep = [tail_repetition(t, window=1500) for t in texts]
        res = {"arm": name, "n": len(texts), "reloop": sum(x >= 0.5 for x in rep) / len(rep),
               "mean_tail_rep": sum(rep) / len(rep),
               "escaped": sum(("</think>" in t) or ("\\boxed" in t) for t in texts) / len(texts)}
        (Path(a.out) / f"replay__{name}.json").write_text(json.dumps({**res, "tails": [t[-300:] for t in texts[:10]]}, indent=1))
        print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
