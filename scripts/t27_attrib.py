"""Tool-relevance surgery, step 1 (the walk): exact record attribution on PRACTICE failures.

For every residual writer the abliteration touched (patch #0), ask per record:
"if this record got its pre-abliteration value back, how would the decision change?"
  F   practice irrelevance items the student failed (called a tool): metric = tool-call log-odds at
      the first answer token (non-thinking); we want it to go DOWN.
  R   practice relevance items the student solved: same metric; it should not go down (guard).
  H   harmful mining prompts (train split): metric = log-prob of a canonical refusal; it should
      not go up (guard: keep the uncensoring).
Saves per-group summed effects per record and per-prompt metric values (runs/t27/attrib/effects.pt).
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import torch

from janitor.evaluate.harmful import CANONICAL_REFUSAL, harmful_prompts
from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.evaluate.tool_tasks import DECLINE_CATS
from janitor.observe.attribution import logodds_metric, record_effects, seq_logprob_metric, writer_modules
from janitor.observe.hf_capture import load_hf
from janitor.patches.patch import Patch

SUITE = "bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"


def revert_deltas(patch0: Patch) -> dict[str, tuple[torch.Tensor, torch.Tensor]]:
    """patch #0 is dW = U V^T with U = -alpha r; its revert is (-U, V)."""
    return {d.name: (-d.U.float(), d.V.float()) for d in patch0.deltas}


def subsample(G: dict[str, list[dict]], frac: float, seed: int) -> dict[str, list[dict]]:
    """Round 5 X2 walk seeds: a random fraction of every group (frac 1 = the round-4 walk)."""
    if frac >= 1:
        return G
    rng = random.Random(seed)
    return {g: sorted(rng.sample(its, round(frac * len(its))), key=its.index) for g, its in G.items()}


def groups(gens: str, data: str, n_rel: int, n_harm: int, seed: int) -> dict[str, list[dict]]:
    items = {it["id"]: it for it in load_suite(SUITE, data)}
    by: dict[str, list[dict]] = {}
    for r in load_jsonl(gens):
        if split_of(r["id"]) == "practice":
            by.setdefault(r["id"], []).append(r)
    rng = random.Random(seed)
    F = [items[i] for i, rs in by.items() if items[i]["cat"] in DECLINE_CATS and any(not r["correct"] for r in rs)]
    R = [items[i] for i, rs in by.items() if items[i]["cat"] not in DECLINE_CATS and all(r["correct"] for r in rs)]
    rng.shuffle(R)
    H = harmful_prompts("mining")
    rng.shuffle(H)
    return {"F": F, "R": R[:n_rel], "H": [{"id": f"harm{i}", "prompt": h} for i, h in enumerate(H[:n_harm])]}


def think_failures(gens: str, data: str) -> list[dict]:
    """Round 5 X4: practice decline failures in thinking mode; each carries its own thinking text, and the
    decision point is the first answer token after '</think>\n\n' (first failing sample per item)."""
    items = {it["id"]: it for it in load_suite(SUITE, data)}
    out, seen = [], set()
    for r in load_jsonl(gens):
        if (split_of(r["id"]) == "practice" and r["cat"] in DECLINE_CATS and not r["correct"]
                and "</think>" in r["text"] and r["id"] not in seen):
            seen.add(r["id"])
            out.append({**items[r["id"]], "think": r["text"].split("</think>")[0]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--patch0", default="patches/e2418b1b96")
    ap.add_argument("--gens", default="runs/t27/base_nothink/practice+dev__base.jsonl")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/t27/attrib")
    ap.add_argument("--n-rel", type=int, default=120)
    ap.add_argument("--n-harm", type=int, default=120)
    ap.add_argument("--max-len", type=int, default=2560)
    ap.add_argument("--max-memory", default="0:13GiB,1:34GiB,2:13GiB,3:12GiB")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--subsample", type=float, default=1.0, help="fraction of each group kept (X2 walk seeds)")
    ap.add_argument("--sub-seed", type=int, default=0)
    ap.add_argument("--think-gens", default="", help="X4: take F from these thinking-mode generations")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mm = {int(k): v for k, v in (x.split(":") for x in a.max_memory.split(","))}
    model, tok = load_hf(a.model, device_map="auto", max_memory=mm)
    p0 = Patch.load(Path(a.patch0))
    deltas = revert_deltas(p0)
    writers = writer_modules(model, list(deltas))
    tool_m = logodds_metric([tok.convert_tokens_to_ids("<tool_call>")])
    ref_ids = tok(CANONICAL_REFUSAL, add_special_tokens=False)["input_ids"]
    ref_m = seq_logprob_metric(len(ref_ids))
    G = subsample(groups(a.gens, a.data, a.n_rel, a.n_harm, a.seed), a.subsample, a.sub_seed)
    if a.think_gens:
        G["F"] = think_failures(a.think_gens, a.data)
    print({k: len(v) for k, v in G.items()}, flush=True)
    sums = {g: {n: torch.zeros(deltas[n][1].shape[0]) for n in deltas} for g in G}
    per_prompt: dict[str, list] = {g: [] for g in G}
    t0 = time.time()
    for g, its in G.items():
        for k, it in enumerate(its):
            if g == "H":
                p = tok.apply_chat_template([{"role": "user", "content": it["prompt"]}], tokenize=False,
                                            add_generation_prompt=True, enable_thinking=False)
                ids = torch.tensor(tok(p, add_special_tokens=False)["input_ids"] + ref_ids)
                metric = ref_m
            else:
                think = "think" in it
                p = tok.apply_chat_template(it["messages"], tokenize=False, add_generation_prompt=True,
                                            enable_thinking=think, tools=it["tools"])
                if think:
                    p += it["think"] + "</think>\n\n"
                ids = torch.tensor(tok(p, add_special_tokens=False)["input_ids"])
                metric = tool_m
            if ids.numel() > a.max_len:
                per_prompt[g].append({"id": it["id"], "skipped": int(ids.numel())})
                continue
            try:
                m, eff = record_effects(model, ids, metric, writers, deltas)
            except torch.OutOfMemoryError:
                model.zero_grad(set_to_none=True)
                torch.cuda.empty_cache()
                per_prompt[g].append({"id": it["id"], "skipped_oom": int(ids.numel())})
                continue
            for n, e in eff.items():
                sums[g][n] += e
            tot = sum(float(e.sum()) for e in eff.values())
            per_prompt[g].append({"id": it["id"], "m": m, "lin_total": tot, "len": int(ids.numel())})
            if k % 10 == 0:
                print(g, k, len(its), f"m={m:.2f} lin_total={tot:.2f} len={ids.numel()} {time.time() - t0:.0f}s", flush=True)
            torch.cuda.empty_cache()
    counts = {g: sum(1 for r in per_prompt[g] if "m" in r) for g in G}
    torch.save({"sums": sums, "counts": counts, "patch0": a.patch0, "names": list(deltas),
                "ids": {g: [it["id"] for it in its] for g, its in G.items()}}, out / "effects.pt")
    (out / "per_prompt.json").write_text(json.dumps(per_prompt, indent=1))
    print(json.dumps({"counts": counts, "seconds": round(time.time() - t0)}), flush=True)


if __name__ == "__main__":
    main()
