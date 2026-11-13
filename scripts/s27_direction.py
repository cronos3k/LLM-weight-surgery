"""27B: mine a 'runaway deliberation' direction from PRACTICE-split code generations.

Contrast (per layer, difference of means of residual states):
  pos = tokens from the last part of truncated thinking (sample hit max_tokens, never closed </think>)
  neg = thinking tokens of finished, correct samples
Also reports per-layer AUC and the per-layer growth of the mean projection (to pick writer layers).
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.observe.hf_capture import diff_of_means, hidden_states, load_hf, separability


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--gens", required=True)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-samples", type=int, default=24)
    ap.add_argument("--tok-per-sample", type=int, default=192)
    ap.add_argument("--late-window", type=int, default=3000)
    ap.add_argument("--max-memory", default="0:44GiB,1:22GiB")
    args = ap.parse_args()
    random.seed(0)
    torch.manual_seed(0)
    recs = [r for r in load_jsonl(args.gens) if split_of(r["id"]) == "practice"]
    items = {it["id"]: it for s in ("he+", "mbpp+") for it in load_suite(s, args.data)}
    mm = {int(k): v for k, v in (x.split(":") for x in args.max_memory.split(","))}
    model, tok = load_hf(args.model, device_map="auto", max_memory=mm)

    def encode(r):
        prompt = tok.apply_chat_template([{"role": "user", "content": items[r["id"]]["question"]}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=True)
        p = tok(prompt, add_special_tokens=False)["input_ids"]
        think = r["text"].split("</think>")[0]
        full = tok(prompt + think, add_special_tokens=False)["input_ids"]
        return torch.tensor(full), len(p)

    trunc = [r for r in recs if r["finish"] == "length"]
    clean = [r for r in recs if r["finish"] == "stop" and r["correct"] and "</think>" in r["text"]]
    random.shuffle(trunc)
    random.shuffle(clean)
    trunc, clean = trunc[: args.max_samples], clean[: args.max_samples]
    print(f"trunc={len(trunc)} clean={len(clean)}", flush=True)
    pos, neg = [], []
    for group, store, late in ((trunc, pos, True), (clean, neg, False)):
        for r in group:
            ids, plen = encode(r)
            lo = max(plen, ids.numel() - args.late_window) if late else plen
            idx = list(range(lo, ids.numel()))
            random.shuffle(idx)
            store.append(hidden_states(model, ids, sorted(idx[: args.tok_per_sample])))
            print(len(store), flush=True)
    d = diff_of_means(pos, neg)
    auc = separability(pos, neg, d)
    P = torch.cat(pos, 1)
    N = torch.cat(neg, 1)
    proj_gap = [float((P[l] @ d[l]).mean() - (N[l] @ d[l]).mean()) for l in range(d.shape[0])]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.save({"delib": d}, out / "delib_dirs.pt")
    rep = {"n_pos": len(pos), "n_neg": len(neg), "auc": auc, "proj_gap": proj_gap,
           "gap_increment": [proj_gap[l + 1] - proj_gap[l] for l in range(len(proj_gap) - 1)]}
    (out / "delib_dirs.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: [round(x, 3) for x in v] if isinstance(v, list) else v for k, v in rep.items()}))


if __name__ == "__main__":
    main()
