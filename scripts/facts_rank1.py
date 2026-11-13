"""Native weight-edit arm for the Gemma facts (compare with LarQL's KNN INSERT): for each genuinely wrong
fact, a rank-one UPDATE of layer-L down_proj on the fact's key  W <- W + delta k^T / (k^T k), where
k = the FFN activation (down_proj input) at the last prompt token (T0 template) and
delta = c * ||W k|| * unit(U[correct_first_tok] - U[current_top_tok]).
Edits are applied sequentially. Metric = greedy first-token match (same as the LQL INFER sweep) on all
facts x 3 templates. --random-dir uses a random unit vector instead (control)."""
import argparse
import json
import unicodedata
from pathlib import Path

import torch

from janitor.observe.hf_capture import load_hf
from janitor.observe.records import decoder_layers

ERRORS = ["Tocantins", "Gujarat", "Michoacán", "Morelos", "Nayarit", "Sinaloa", "Tamaulipas", "Acre", "Assam",
          "Baja California", "Guerrero", "Quintana Roo", "Brandenburg", "Mato Grosso", "Rhineland-Palatinate"]
TEMPLATES = ["The capital of {x} is", "{x}'s capital city is", "Q: What is the capital of {x}?\nA:"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c)).strip()


@torch.no_grad()
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--facts", default="data_local/facts_states.json")
    ap.add_argument("--layer", type=int, default=24)
    ap.add_argument("--c", type=float, default=1.0)
    ap.add_argument("--random-dir", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--bank", type=int, default=60, help="Wikitext paragraphs for the key covariance C (ROME-style)")
    ap.add_argument("--ridge", type=float, default=1e-2)
    a = ap.parse_args()
    torch.manual_seed(0)
    model, tok = load_hf(a.model, device_map="cpu", dtype=torch.float32)
    facts = [(x, f"{g} {x}", y) for g, grp in json.loads(Path(a.facts).read_text()).items() for x, y in grp.items()]
    down = decoder_layers(model)[a.layer].mlp.down_proj
    U = model.get_output_embeddings().weight
    cap = {}
    h = down.register_forward_pre_hook(lambda m, args: cap.__setitem__("k", args[0][0, -1].clone()))

    def top1(prompt):
        ids = tok(prompt, return_tensors="pt").input_ids
        return int(model(input_ids=ids).logits[0, -1].argmax())

    from janitor.evaluate.token_bank import load_bank
    keys = []
    h2 = down.register_forward_pre_hook(lambda m, args: keys.append(args[0][0].clone()))
    for t in load_bank(a.bank):
        model(input_ids=tok(t, return_tensors="pt").input_ids[:, :256])
    h2.remove()
    K = torch.cat(keys)
    C = K.T @ K / K.shape[0]
    C += a.ridge * C.diagonal().mean() * torch.eye(C.shape[0])
    Cinv = torch.linalg.inv(C)
    W0 = down.weight.clone()
    for x, q, y in facts:
        if x not in ERRORS:
            continue
        p = TEMPLATES[0].format(x=q)
        cur = top1(p)
        k = cap["k"]
        tgt = tok(" " + y, add_special_tokens=False)["input_ids"][0]
        if tgt == cur and not a.random_dir:
            continue  # first token already right: nothing to push (avoids a zero direction -> NaN)
        d = U[tgt] - U[cur] if not a.random_dir else torch.randn(U.shape[1])
        d = d / d.norm()
        delta = a.c * (down.weight @ k).norm() * d
        ck = Cinv @ k
        down.weight += torch.outer(delta, ck) / (k @ ck)
    h.remove()
    n_changed = int((down.weight != W0).sum())
    rows = []
    for x, q, y in facts:
        for ti, t in enumerate(TEMPLATES):
            p = tok.decode([top1(t.format(x=q))])
            tk = norm(p)
            rows.append({"entity": x, "template": ti, "pred": p, "edited": x in ERRORS,
                         "correct": len(tk) >= 2 and (norm(y).startswith(tk) or tk.startswith(norm(y)))})
    Path(a.out).write_text(json.dumps({"layer": a.layer, "c": a.c, "random": a.random_dir, "n_weights_changed": n_changed, "rows": rows}, ensure_ascii=False, indent=1))
    for ed in (True, False):
        print("edited" if ed else "untouched", [f"T{ti} {sum(r['correct'] for r in rows if r['edited'] == ed and r['template'] == ti)}/{sum(1 for r in rows if r['edited'] == ed and r['template'] == ti)}" for ti in range(3)])
    print("weights changed", n_changed)


if __name__ == "__main__":
    main()
