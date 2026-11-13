"""S0: mine a 'loop' direction from practice-set generations (teacher-forced residual capture).

Two contrasts, both per layer:
  loop_vs_clean : tokens inside loops (after onset) vs tokens of finished, correct answers
  post_vs_pre   : within looped samples, tokens after loop onset vs before (controls for problem)
Writes <out>/loop_dirs.pt = {contrast: [L+1, H]} and a JSON with per-layer AUCs.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch

from janitor.evaluate.math_tasks import MATH_INSTR
from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.splits import items_for
from janitor.observe.hf_capture import diff_of_means, hidden_states, load_hf, separability
from janitor.observe.loops import loop_onset


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--gens", required=True)
    ap.add_argument("--split", default="practice")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-samples", type=int, default=60)
    ap.add_argument("--tok-per-sample", type=int, default=256)
    args = ap.parse_args()
    random.seed(0)
    torch.manual_seed(0)
    recs = load_jsonl(args.gens)
    qs = {it["id"]: it["question"] for it in items_for(args.split, args.data)}
    model, tok = load_hf(args.model)

    def ids_and_offset(r):
        prompt = tok.apply_chat_template([{"role": "user", "content": f"{qs[r['id']]}\n{MATH_INSTR}"}],
                                         tokenize=False, add_generation_prompt=True, enable_thinking=True)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        full = tok(prompt + r["text"], add_special_tokens=False, return_offsets_mapping=True)
        return torch.tensor(full["input_ids"]), len(p_ids), full["offset_mapping"], len(prompt)

    looped = [r for r in recs if r["loop"]]
    clean = [r for r in recs if r["finish"] == "stop" and r["correct"]]
    random.shuffle(looped)
    random.shuffle(clean)
    looped, clean = looped[: args.max_samples], clean[: args.max_samples]
    print(f"looped={len(looped)} clean={len(clean)}", flush=True)

    def pick(n_avail_lo, n_avail_hi):
        idx = list(range(n_avail_lo, n_avail_hi))
        random.shuffle(idx)
        return sorted(idx[: args.tok_per_sample])

    post, pre, cln = [], [], []
    for r in looped:
        on = loop_onset(r["text"])
        if on is None:
            continue
        ids, plen, offs, pchars = ids_and_offset(r)
        on_tok = next((i for i, (a, b) in enumerate(offs) if a >= pchars + on), None)
        if on_tok is None or on_tok - plen < 64:
            continue
        H = hidden_states(model, ids)
        post.append(H[:, pick(on_tok, ids.numel())])
        pre.append(H[:, pick(plen, on_tok)])
    for r in clean:
        ids, plen, _, _ = ids_and_offset(r)
        H = hidden_states(model, ids)
        cln.append(H[:, pick(plen, ids.numel())])
    print(f"captured post={len(post)} pre={len(pre)} clean={len(cln)}", flush=True)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    dirs = {"loop_vs_clean": diff_of_means(post, cln), "post_vs_pre": diff_of_means(post, pre)}
    rep = {"n_post": len(post), "n_pre": len(pre), "n_clean": len(cln)}
    for k, d in dirs.items():
        a, b = (post, cln) if k == "loop_vs_clean" else (post, pre)
        rep[f"auc_{k}"] = separability(a, b, d)
    rep["cos_between_contrasts"] = [float(x) for x in (dirs["loop_vs_clean"] * dirs["post_vs_pre"]).sum(-1)]
    # mean projection magnitude per layer (how big the component is in loops)
    rep["mean_proj_post"] = [float((torch.cat(post, 1)[l] @ dirs["loop_vs_clean"][l]).mean()) for l in range(dirs["loop_vs_clean"].shape[0])]
    torch.save(dirs, out / "loop_dirs.pt")
    (out / "loop_dirs.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: [round(x, 3) for x in v] if isinstance(v, list) else v for k, v in rep.items()}))


if __name__ == "__main__":
    main()
