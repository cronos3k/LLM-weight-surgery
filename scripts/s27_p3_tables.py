"""P3 step 1: build the 27B's own record tables at its stuck token (PRACTICE truncated samples).

For each sample: replay the exact prefix, read records of layers 40-55 at the last thinking token.
  truth   = 12 records with highest act * spec   (active AND specific to runaway deliberation)
  foils   = 12 records with equally high |act| but spec <= median (active, not specific)
Rows are shuffled and labelled R01..R24; each row shows layer, activation and DESCRIBE readout.
A scrambled-control copy permutes the readouts across rows (tests whether content is used).
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.observe.hf_capture import load_hf
from janitor.observe.records import RecordTracer, describe


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--gens", default="runs/b27/practice+dev__base_hh_code.jsonl")
    ap.add_argument("--stats", default="runs/s27db/records_stats.pt")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/s27p3/tables.json")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--max-memory", default="0:38GiB,1:16GiB,2:16GiB")
    a = ap.parse_args()
    rng = random.Random(0)
    st = torch.load(a.stats)
    layers = sorted(st)
    mm = {int(k): v for k, v in (x.split(":") for x in a.max_memory.split(","))}
    model, tok = load_hf(a.model, device_map="auto", max_memory=mm)
    tr = RecordTracer(model, layers)
    from janitor.substrate.checkpoint import SafetensorsCheckpoint
    U = SafetensorsCheckpoint(a.model).get("lm_head.weight").float()
    items = {it["id"]: it for s in ("he+", "mbpp+") for it in load_suite(s, a.data)}
    recs = [r for r in load_jsonl(a.gens) if split_of(r["id"]) == "practice" and r["finish"] == "length"]
    rng.shuffle(recs)
    out = []
    for r in recs[: a.n]:
        prompt = tok.apply_chat_template([{"role": "user", "content": items[r["id"]]["question"]}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=True)
        think = r["text"].split("</think>")[0]
        ids = torch.tensor(tok(prompt + think, add_special_tokens=False)["input_ids"])
        A = tr.trace(ids, [ids.numel() - 1])
        cand = []
        for l in layers:
            act = A[l][0]
            spec = st[l]["spec"]
            for j in act.abs().topk(64).indices.tolist():
                cand.append((l, j, float(act[j]), float(spec[j]), float(act[j] * spec[j])))
        cand.sort(key=lambda c: -c[4])
        truth = cand[:12]
        med = sorted(c[3] for c in cand)[len(cand) // 2]
        pool = [c for c in cand[12:] if c[3] <= med]
        pool.sort(key=lambda c: -abs(c[2]))
        foils = pool[:12]
        rows = [(c, True) for c in truth] + [(c, False) for c in foils]
        rng.shuffle(rows)
        table = []
        for i, ((l, j, act, spec, _), is_t) in enumerate(rows):
            d = describe(model, tok, l, j, k=6, U=U)
            table.append({"label": f"R{i + 1:02d}", "layer": l, "feature": j, "act": round(act, 2),
                          "promotes": d["promotes"], "suppresses": d["suppresses"], "truth": is_t})
        perm = list(range(len(table)))
        rng.shuffle(perm)
        scrambled = [{**row, "promotes": table[perm[i]]["promotes"], "suppresses": table[perm[i]]["suppresses"]}
                     for i, row in enumerate(table)]
        out.append({"id": r["id"], "question": items[r["id"]]["question"], "tail": think[-1500:],
                    "table": table, "scrambled": scrambled})
        print(len(out), flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
