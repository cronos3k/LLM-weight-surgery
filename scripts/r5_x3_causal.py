"""Round 5 X3: the teacher's causal check (T-causal) and the causal truth, per P3 table.

For each of the 30 stuck prefixes (rebuilt exactly as in s27_p3_tables.py), run 25 rows in one batch:
row 0 = baseline, rows 1..24 = one table record ablated each. Closing effect per record (amendment A2):
  E = z(dL) - z(dP),  dL = change in max log p(</think>), dP = change in mean projection of the
  layer-55 output on the deliberation direction delib[56]; z across the 24 rows of the table.
  greedy, 256 tokens            -> T-causal picks = 6 largest E
  sampled T0.6/p0.95/k20, 1024 tokens, seeds 0..3 (dL, dP averaged before z) -> causal truth = 12 largest E
Writes runs/r5/x3/causal.json after every table (resumable). Does not read the truth labels.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import torch

from janitor.evaluate.diagnosis import top_k_labels
from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.observe.ablation import RowAblation, rollout
from janitor.observe.hf_capture import load_hf


def prefixes(gens: str, data: str, n: int) -> list[dict]:
    """Same records and order as s27_p3_tables.py (random.Random(0) shuffle of practice length-capped samples)."""
    rng = random.Random(0)
    items = {it["id"]: it for s in ("he+", "mbpp+") for it in load_suite(s, data)}
    recs = [r for r in load_jsonl(gens) if split_of(r["id"]) == "practice" and r["finish"] == "length"]
    rng.shuffle(recs)
    return [{"id": r["id"], "question": items[r["id"]]["question"], "think": r["text"].split("</think>")[0]} for r in recs[:n]]


def zscore(x: torch.Tensor) -> torch.Tensor:
    return (x - x.mean()) / x.std().clamp(min=1e-8)


def effects(base_L, base_P, L, P) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    dL, dP = L - base_L, P - base_P
    return dL, dP, zscore(dL) - zscore(dP)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--gens", default="runs/b27/practice+dev__base_hh_code.jsonl")
    ap.add_argument("--tables", default="runs/s27p3/tables.json")
    ap.add_argument("--dirs", default="runs/s27/dirs/delib_dirs.pt")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/r5/x3/causal.json")
    ap.add_argument("--phase", default="greedy,sampled")
    ap.add_argument("--greedy-steps", type=int, default=256)
    ap.add_argument("--sampled-steps", type=int, default=1024)
    ap.add_argument("--seeds", default="0,1,2,3")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-memory", default="0:11GiB,1:40GiB,2:11GiB,3:9GiB")
    ap.add_argument("--prefill-chunk", type=int, default=512)
    a = ap.parse_args()
    T = json.loads(Path(a.tables).read_text())
    pre = prefixes(a.gens, a.data, len(T))
    assert [p["id"] for p in pre] == [t["id"] for t in T], "prefix order differs from tables.json"
    for p, t in zip(pre, T):
        assert p["think"][-1500:] == t["tail"]
    out_path = Path(a.out)
    res = json.loads(out_path.read_text()) if out_path.exists() else {"tables": [{"pos": i + 1, "id": t["id"]} for i, t in enumerate(T)]}
    mm = {int(k): v for k, v in (x.split(":") for x in a.max_memory.split(","))}
    model, tok = load_hf(a.model, device_map="auto", max_memory=mm)
    model.eval()
    u = torch.load(a.dirs)["delib"][56].float()
    close_id = tok.convert_tokens_to_ids("</think>")
    eos = [tok.convert_tokens_to_ids(t) for t in ("<|im_end|>", "<|endoftext|>")]
    abl = RowAblation(model, sorted({r["layer"] for t in T for r in t["table"]}))
    n_tab = a.limit or len(T)
    with abl:
        for i in range(n_tab):
            t, p, R = T[i], pre[i], res["tables"][i]
            prompt = tok.apply_chat_template([{"role": "user", "content": p["question"]}], tokenize=False,
                                             add_generation_prompt=True, enable_thinking=True)
            ids = torch.tensor(tok(prompt + p["think"], add_special_tokens=False)["input_ids"])
            labels = [r["label"] for r in t["table"]]
            abl.assign([None] + [(r["layer"], r["feature"]) for r in t["table"]])
            if "greedy" in a.phase and "t_causal_picks" not in R:
                t0 = time.time()
                g = rollout(model, ids, 25, a.greedy_steps, close_id, eos, u, 55, prefill_chunk=a.prefill_chunk)
                dL, dP, E = effects(g["L"][0], g["P"][0], g["L"][1:], g["P"][1:])
                R["greedy"] = {"base": {"L": float(g["L"][0]), "P": float(g["P"][0])},
                               "rows": {lab: {"dL": float(x), "dP": float(y), "E": float(e)} for lab, x, y, e in zip(labels, dL, dP, E)},
                               "seconds": round(time.time() - t0)}
                R["t_causal_picks"] = top_k_labels({lab: float(e) for lab, e in zip(labels, E)}, 6)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(res, indent=1))
                print(json.dumps({"pos": i + 1, "phase": "greedy", "seconds": R["greedy"]["seconds"], "len": int(ids.numel())}), flush=True)
            if "sampled" in a.phase and "causal_truth" not in R:
                t0 = time.time()
                R.setdefault("sampled", {"per_seed": {}})
                for s in [int(x) for x in a.seeds.split(",")]:
                    if str(s) in R["sampled"]["per_seed"]:
                        continue
                    g = rollout(model, ids, 25, a.sampled_steps, close_id, eos, u, 55,
                                sample={"temperature": 0.6, "top_k": 20, "top_p": 0.95}, seed=s, prefill_chunk=a.prefill_chunk)
                    R["sampled"]["per_seed"][str(s)] = {"L": g["L"].tolist(), "P": g["P"].tolist()}
                    out_path.write_text(json.dumps(res, indent=1))
                    print(json.dumps({"pos": i + 1, "phase": "sampled", "seed": s, "seconds": round(time.time() - t0)}), flush=True)
                ps = R["sampled"]["per_seed"].values()
                dL = torch.stack([torch.tensor(v["L"][1:]) - v["L"][0] for v in ps]).mean(0)
                dP = torch.stack([torch.tensor(v["P"][1:]) - v["P"][0] for v in ps]).mean(0)
                E = zscore(dL) - zscore(dP)
                R["sampled"]["rows"] = {lab: {"dL": float(x), "dP": float(y), "E": float(e)} for lab, x, y, e in zip(labels, dL, dP, E)}
                R["causal_truth"] = top_k_labels({lab: float(e) for lab, e in zip(labels, E)}, 12)
                out_path.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
