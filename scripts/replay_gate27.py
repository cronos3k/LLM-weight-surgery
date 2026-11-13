"""27B replay debugger: take PRACTICE samples that ran away (truncated inside <think>), replay their
exact prefix up to `--frac` of the thinking, continue under each arm, and measure
  closed  = share that close </think> within --new tokens,
  rescued = share whose continuation then passes the unit tests,
  tokens  = mean tokens generated."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from janitor.evaluate import code_tasks
from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.runtime.arms import ArmSwitcher
from janitor.runtime.vllm_engine import VllmEngine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--gens", default="runs/b27/practice+dev__base_hh_code.jsonl")
    ap.add_argument("--data", default="data")
    ap.add_argument("--arms", required=True)
    ap.add_argument("--out", default="runs/s27db/replay")
    ap.add_argument("--frac", type=float, default=0.75)
    ap.add_argument("--new", type=int, default=3072)
    ap.add_argument("--n", type=int, default=4, help="samples per prefix")
    ap.add_argument("--tp", type=int, default=4)
    a = ap.parse_args()
    items = {it["id"]: it for s in ("he+", "mbpp+") for it in load_suite(s, a.data)}
    eng = VllmEngine(a.model, tp=a.tp, max_model_len=12288, gpu_mem=0.90, swap_dir=str(Path(a.out) / "swap"))
    sw = ArmSwitcher(eng, a.model)
    jobs = []
    for r in load_jsonl(a.gens):
        if split_of(r["id"]) != "practice" or r["finish"] != "length":
            continue
        p = eng.chat_prompts([[{"role": "user", "content": items[r["id"]]["question"]}]])[0]
        cut = r["text"][: int(len(r["text"]) * a.frac)]
        jobs.append((items[r["id"]], p + cut))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for arm in a.arms.split(","):
        name = sw.set(arm)
        gens = eng.generate([j[1] for j in jobs], a.new, seeds=[4242 + i for i in range(len(jobs))], n=a.n,
                            temperature=0.6, top_p=0.95, top_k=20)
        flat = [(it, g) for (it, _), gs in zip(jobs, gens) for g in gs]
        closed = [("</think>" in g.text) for _, g in flat]
        res = code_tasks.score_many([(it, code_tasks.extract_code(g.text)) for it, g in flat])
        rescued = [c and ok for c, (ok, _) in zip(closed, res)]
        out = {"arm": name, "prefixes": len(jobs), "samples": len(flat), "closed": sum(closed) / len(flat),
               "rescued": sum(rescued) / len(flat), "mean_new_tokens": sum(g.n_tokens for _, g in flat) / len(flat)}
        (Path(a.out) / f"replay__{name}.json").write_text(json.dumps(out, indent=1))
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
