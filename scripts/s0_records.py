"""S0-DB: walk the 0.8B's FFN records on its own failing (looping) PRACTICE trajectories.

For each looped sample we replay the exact prefix and read every record's activation at
  pre  = tokens of productive reasoning before the loop onset,
  loop = tokens inside the loop,
  onset= the first tokens of the loop (where the trajectory goes wrong),
plus a generic-text bank (blast radius). Each record (l, j) gets:
  spec     = mean act(loop) - mean act(pre)                 (loop-specific firing)
  push     = mean over loop tokens of act * <U[next], down_j> (direct push on the repeated next token)
  onset    = mean act(onset) - mean act(pre)
  bank_fr  = share of bank tokens where |act| > the layer's 99th-percentile bank |act|
Writes runs/s0db/records.json (ranked, with DESCRIBE readouts) and records_stats.pt.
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
from janitor.evaluate.token_bank import load_bank
from janitor.observe.hf_capture import load_hf
from janitor.observe.loops import loop_onset
from janitor.observe.records import RecordTracer, decoder_layers, describe, unembedding


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Qwen3.5-0.8B")
    ap.add_argument("--gens", default="runs/s0/practice__base.jsonl")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/s0db")
    ap.add_argument("--n-samples", type=int, default=60)
    ap.add_argument("--n-tok", type=int, default=128)
    ap.add_argument("--n-bank", type=int, default=120)
    ap.add_argument("--top", type=int, default=60)
    args = ap.parse_args()
    random.seed(0)
    model, tok = load_hf(args.model)
    tr = RecordTracer(model)
    L = len(decoder_layers(model))
    U = unembedding(model).float()
    qs = {it["id"]: it["question"] for it in items_for("practice", args.data)}
    recs = [r for r in load_jsonl(args.gens) if r["loop"]]
    random.shuffle(recs)

    acc = {k: {l: None for l in range(L)} for k in ("pre", "loop", "onset", "push")}
    cnt = {k: 0 for k in acc}

    def add(kind, l, v, n):
        acc[kind][l] = v if acc[kind][l] is None else acc[kind][l] + v
        if l == 0:
            cnt[kind] += n

    used = 0
    for r in recs:
        if used >= args.n_samples:
            break
        on = loop_onset(r["text"])
        if on is None:
            continue
        prompt = tok.apply_chat_template([{"role": "user", "content": f"{qs[r['id']]}\n{MATH_INSTR}"}],
                                         tokenize=False, add_generation_prompt=True, enable_thinking=True)
        plen = len(tok(prompt, add_special_tokens=False)["input_ids"])
        enc = tok(prompt + r["text"], add_special_tokens=False, return_offsets_mapping=True)
        ids = torch.tensor(enc["input_ids"])
        on_tok = next((i for i, (a, b) in enumerate(enc["offset_mapping"]) if a >= len(prompt) + on), None)
        if on_tok is None or on_tok - plen < 200 or ids.numel() - on_tok < 200:
            continue
        pre = sorted(random.sample(range(plen, on_tok), args.n_tok))
        loop = sorted(random.sample(range(on_tok + 50, ids.numel() - 1), args.n_tok))
        onset = list(range(on_tok, on_tok + 16))
        pos = pre + loop + onset
        A = tr.trace(ids, pos)
        nxt = ids[torch.tensor(loop) + 1]
        for l in range(L):
            a = A[l]
            add("pre", l, a[: len(pre)].sum(0), len(pre))
            add("loop", l, a[len(pre): len(pre) + len(loop)].sum(0), len(loop))
            add("onset", l, a[len(pre) + len(loop):].sum(0), len(onset))
            W = decoder_layers(model)[l].mlp.down_proj.weight.float()  # [H, F]
            proj = (U[nxt.to(U.device)] @ W).cpu()  # [n, F]: <U[next], down_j>
            add("push", l, (a[len(pre): len(pre) + len(loop)] * proj).sum(0), len(loop))
        used += 1
        print("sample", used, flush=True)

    # Bank (generic text) for blast radius
    bank_hi = {}
    bank_acts = {l: [] for l in range(L)}
    for t in load_bank(args.n_bank):
        ids = torch.tensor(tok(t, add_special_tokens=False)["input_ids"][:256])
        A = tr.trace(ids)
        for l in range(L):
            bank_acts[l].append(A[l])
    stats = {}
    rows = []
    for l in range(L):
        B = torch.cat(bank_acts[l])
        thr = torch.quantile(B.abs().flatten()[torch.randperm(B.numel())[:2_000_000]], 0.99)
        bank_hi[l] = float(thr)
        fr = (B.abs() > thr).float().mean(0)
        m = {k: acc[k][l] / cnt[k] for k in acc}
        spec = m["loop"] - m["pre"]
        onset = m["onset"] - m["pre"]
        stats[l] = {"spec": spec, "onset": onset, "push": m["push"], "bank_fr": fr, "thr": thr}
        for j in range(spec.numel()):
            rows.append((l, j, float(spec[j]), float(m["push"][j]), float(onset[j]), float(fr[j])))
    Path(args.out).mkdir(parents=True, exist_ok=True)
    torch.save(stats, Path(args.out) / "records_stats.pt")
    # rank by loop push (records that drive the repeated token), require low blast radius
    def z(vals):
        t = torch.tensor(vals)
        return ((t - t.mean()) / t.std()).tolist()
    zs, zp = z([r[2] for r in rows]), z([r[3] for r in rows])
    scored = sorted([(zp[i] + zs[i], *rows[i]) for i in range(len(rows))], reverse=True)
    top = []
    for s, l, j, spec, push, onset, fr in scored[: args.top]:
        d = describe(model, tok, l, j)
        top.append({"score": round(s, 3), "layer": l, "feature": j, "spec": round(spec, 4), "push": round(push, 4),
                    "onset": round(onset, 4), "bank_fire_rate": round(fr, 4), "promotes": d["promotes"],
                    "suppresses": d["suppresses"]})
    (Path(args.out) / "records.json").write_text(json.dumps({"n_samples": used, "n_tok": args.n_tok, "top": top}, indent=1, ensure_ascii=False))
    for t in top[:25]:
        print(json.dumps(t, ensure_ascii=False))


if __name__ == "__main__":
    main()
