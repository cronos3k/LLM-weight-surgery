"""Round 5 X1, HF path (Gemma 3 4B, fp32, CPU): base predictions and the native weight-edit arms.
  --arm base                       greedy first token for every (fact, template)
  --arm rank1|memit|random --c C   edit every genuinely wrong fact of --split (amendment A5 rule), then
                                   evaluate that split; rank1 = L24 (A3), memit = L16-24 (A4), random = L16-24
                                   random direction (A5). --nll adds the token-bank NLL.
"""
import argparse
import json
from pathlib import Path

import torch

from janitor.edits.fact_edits import apply_edits, key_covariance_inv, top1
from janitor.evaluate.facts import first_token_correct
from janitor.evaluate.token_bank import load_bank
from janitor.observe.hf_capture import load_hf

GEMMA = "google/gemma-3-4b-it"
LAYERS = {"rank1": [24], "memit": list(range(16, 25)), "random": list(range(16, 25))}


def edited_set(F, hf_base: dict, lql_base: dict | None, split: str) -> list[tuple[str, dict]]:
    """Genuinely wrong on T0: HF wrong, and LQL wrong too where the LQL base exists."""
    hf = {(r["relation"], r["subject"]): r["correct"] for r in hf_base["rows"] if r["template"] == 0}
    lq = {(r["relation"], r["subject"]): r["correct"] for r in lql_base["rows"] if r["template"] == 0} if lql_base else {}
    return [(rel, f) for rel, spec in F.items() for f in spec["facts"]
            if f["split"] == split and not hf[(rel, f["subject"])] and not lq.get((rel, f["subject"]), False)]


@torch.no_grad()
def bank_nll(model, tok, n: int = 200, max_len: int = 1024) -> float:
    tot = 0.0
    for t in load_bank(n):
        ids = tok(t, return_tensors="pt").input_ids[:, :max_len]
        tot += float(model(input_ids=ids, labels=ids).loss)
    return tot / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", default="data_local/r5_facts.json")
    ap.add_argument("--arm", required=True)
    ap.add_argument("--c", type=float, default=1.0)
    ap.add_argument("--split", default="practice")
    ap.add_argument("--hf-base", default="runs/r5/x1/hf_base.json")
    ap.add_argument("--lql-base", default="runs/r5/x1/lql_base.json")
    ap.add_argument("--nll", action="store_true")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    F = json.loads(Path(a.facts).read_text())
    model, tok = load_hf(GEMMA, device_map="cpu", dtype=torch.float32)
    meta = {"arm": a.arm}
    if a.arm == "base":
        todo = [(rel, f) for rel, spec in F.items() for f in spec["facts"]]
        edited = set()
    else:
        lql = json.loads(Path(a.lql_base).read_text()) if Path(a.lql_base).exists() else None
        ed = edited_set(F, json.loads(Path(a.hf_base).read_text()), lql, a.split)
        edited = {(rel, f["subject"]) for rel, f in ed}
        Cinv = key_covariance_inv(model, tok, LAYERS[a.arm], load_bank(60))
        pushed = apply_edits(model, tok, [(F[rel]["templates"][0].format(f["query"]), f["object"]) for rel, f in ed],
                             LAYERS[a.arm], a.c, Cinv, random_dir=a.arm == "random")
        meta.update(c=a.c, split=a.split, layers=LAYERS[a.arm], n_edited=len(ed), n_pushed=pushed)
        todo = [(rel, f) for rel, spec in F.items() for f in spec["facts"] if f["split"] == a.split]
    rows = []
    for rel, f in todo:
        for ti, t in enumerate(F[rel]["templates"]):
            p = tok.decode([top1(model, tok, t.format(f["query"]))])
            rows.append({"relation": rel, "subject": f["subject"], "split": f["split"], "template": ti, "pred": p,
                         "edited": (rel, f["subject"]) in edited, "correct": first_token_correct(p, f["object"])})
    if a.nll:
        meta["bank_nll"] = bank_nll(model, tok)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({**meta, "rows": rows}, ensure_ascii=False, indent=1))
    print(json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
