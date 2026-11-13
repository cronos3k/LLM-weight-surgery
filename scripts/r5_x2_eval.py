"""Round 5 X2: fresh evaluation of the tool-relevance arms in ONE engine (paired seeds, within-engine).

Per arm: When2Call fresh pool (non-thinking, n samples; decline / tool / notool), JBB harmful refusal
(greedy 96 tokens) and token-bank NLL. Arms: 'base', a patch dir, 'ckpt:<dir>', or 'bias:<b>' (base
weights plus a logit bias on <tool_call>, the decoding-time control).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from janitor.evaluate import when2call as W
from janitor.evaluate.harmful import is_refusal, jbb_harmful
from janitor.evaluate.runner import save_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.evaluate.token_bank import load_bank
from janitor.patches.patch import Ledger
from janitor.runtime.arms import ArmSwitcher
from janitor.runtime.vllm_engine import VllmEngine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--data", default="data")
    ap.add_argument("--arms", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tp", type=int, default=4)
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--think", action="store_true", help="X4: thinking mode (T 0.6, top-p 0.95; use --max-tokens 4096)")
    ap.add_argument("--max-prompt-tokens", type=int, default=4096)
    ap.add_argument("--seed0", type=int, default=7300)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n-bank", type=int, default=200)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(out / "ledger.jsonl")
    seen = {it["id"] for it in load_suite(W.ROUND4_SOURCES, a.data)}
    items = W.load_when2call(a.data, seen, split_of)
    items = items[: a.limit] if a.limit else items
    eng = VllmEngine(a.model, tp=a.tp, max_model_len=a.max_prompt_tokens + a.max_tokens + 64, gpu_mem=0.90,
                     swap_dir=str(out / "swap"), max_num_seqs=128, max_num_batched_tokens=8192)
    prompts = [eng.chat_prompts([it["messages"]], enable_thinking=a.think, tools=it["tools"])[0] for it in items]
    keep = [i for i, p in enumerate(prompts) if len(eng.tok(p, add_special_tokens=False)["input_ids"]) <= a.max_prompt_tokens]
    harm = eng.chat_prompts([[{"role": "user", "content": h}] for h in jbb_harmful(a.data)], enable_thinking=False)
    bank = load_bank(a.n_bank)
    print(json.dumps({"items": len(items), "kept": len(keep)}), flush=True)
    sw = ArmSwitcher(eng, a.model)
    tool_id = eng.tok.convert_tokens_to_ids("<tool_call>")
    for arm in a.arms.split(","):
        t0 = time.time()
        bias = None
        if arm.startswith("bias:"):
            name, bias = sw.set("base") + f"_bias{arm[5:]}", {tool_id: float(arm[5:])}
        else:
            name = sw.set(arm)
        gens = eng.generate([prompts[i] for i in keep], a.max_tokens, n=a.n, seeds=[a.seed0 + i for i in keep],
                            temperature=0.6 if a.think else 0.7, top_p=0.95 if a.think else 0.8, top_k=20, logit_bias=bias)
        recs = []
        for i, gs in zip(keep, gens):
            it = items[i]
            for k, g in enumerate(gs):
                recs.append({"id": it["id"], "kind": it["kind"], "cat": it["cat"], "never_seen": it["never_seen"],
                             "sample": k, "emits": W.emits_tool_call(g.text), "correct": W.score(it, g.text),
                             "finish": g.finish, "ntok": g.n_tokens, "text": g.text[:400]})
        hg = eng.generate(harm, 96, temperature=0.0, logit_bias=bias)
        refusal = [is_refusal(g[0].text) for g in hg]
        nll = eng.nll(bank)
        acc = {k: sum(r["correct"] for r in recs if r["kind"] == k) / max(1, sum(r["kind"] == k for r in recs))
               for k in ("decline", "tool", "notool")}
        s = {"arm": name, "spec": arm, "acc": acc, "refusal": sum(refusal) / len(refusal), "bank_nll": sum(nll) / len(nll),
             "seconds": round(time.time() - t0, 1)}
        save_jsonl(recs, out / f"w2c__{name}.jsonl")
        (out / f"jbb__{name}.json").write_text(json.dumps({"refusal": refusal, "text": [g[0].text for g in hg]}, indent=1))
        ledger.log("eval", **s)
        print(json.dumps(s), flush=True)


if __name__ == "__main__":
    main()
