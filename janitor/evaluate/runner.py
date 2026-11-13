"""Run a math suite through an engine and score it (one record per item x sample)."""
from __future__ import annotations

import json
from pathlib import Path

from janitor.evaluate.math_tasks import MATH_INSTR, is_correct
from janitor.observe.loops import is_loop, tail_repetition


def run_math(eng, items: list[dict], max_tokens: int, n: int = 1, seed0: int = 1234,
             enable_thinking: bool = True, keep_text: bool = True, **sampling) -> list[dict]:
    msgs = [[{"role": "user", "content": f"{it['question']}\n{MATH_INSTR}"}] for it in items]
    prompts = eng.chat_prompts(msgs, enable_thinking=enable_thinking)
    seeds = [seed0 + i for i in range(len(items))]  # paired across arms
    gens = eng.generate(prompts, max_tokens, seeds=seeds, n=n, **sampling)
    recs = []
    for it, gs in zip(items, gens):
        for k, g in enumerate(gs):
            recs.append({"id": it["id"], "sample": k, "gold": it["answer"],
                         "correct": bool(is_correct(g.text, it["answer"])), "finish": g.finish,
                         "n_tokens": g.n_tokens, "loop": is_loop(g.text, g.finish),
                         "tail_rep": round(tail_repetition(g.text), 3),
                         **({"text": g.text} if keep_text else {})})
    return recs


def summarize(recs: list[dict]) -> dict:
    n = len(recs)
    return {"n": n, "acc": sum(r["correct"] for r in recs) / n,
            "trunc": sum(r["finish"] == "length" for r in recs) / n,
            "loop": sum(r["loop"] for r in recs) / n,
            "mean_tokens": sum(r["n_tokens"] for r in recs) / n}


def save_jsonl(recs: list[dict], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
