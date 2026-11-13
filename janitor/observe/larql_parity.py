"""Parity between LarQL's walk-FFN trace (`larql parity-trace`) and the native record view (HF).

Both sides report, at the last prompt token, every layer's FFN gate pre-activations
(gate_proj of the normalised FFN input) and the next-token distribution.

  native_trace(model, tok, prompts, top_features, top_tokens)  -> same JSON shape as parity-trace
  compare(larql, native, ks=(10, 20))                          -> per-prompt and summary agreement
"""
from __future__ import annotations

import json

import torch

from janitor.observe.records import decoder_layers


def read_prompts(path: str) -> list[str]:
    out = []
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.strip():
            out.append(json.loads(line) if line.startswith('"') else line)
    return out


@torch.no_grad()
def native_trace(model, tok, prompts: list[str], top_features: int = 20, top_tokens: int = 10) -> dict:
    gates: dict[int, torch.Tensor] = {}
    hooks = [layer.mlp.gate_proj.register_forward_hook(lambda m, i, o, l=l: gates.__setitem__(l, o[0, -1].float().cpu()))
             for l, layer in enumerate(decoder_layers(model))]
    records = []
    try:
        for p in prompts:
            ids = tok(p, return_tensors="pt").input_ids.to(model.device)
            probs = model(input_ids=ids).logits[0, -1].float().softmax(-1).cpu()
            v, i = probs.topk(top_tokens)
            layers = []
            for l in sorted(gates):
                g = gates[l]
                idx = g.abs().topk(top_features).indices.tolist()
                layers.append({"layer": l, "features": [{"feature": j, "gate": float(g[j])} for j in idx],
                               "all": g})
            records.append({"prompt": p, "token_ids": ids[0].tolist(),
                            "predictions": [{"token": tok.decode([int(a)]), "prob": float(b)} for a, b in zip(i, v)],
                            "probs": probs, "layers": layers})
    finally:
        for h in hooks:
            h.remove()
    return {"records": records}


def compare(larql: dict, native: dict, ks=(10, 20)) -> dict:
    per_prompt = []
    for L, N in zip(larql["records"], native["records"]):
        assert L["prompt"] == N["prompt"]
        same_ids = L["token_ids"] == N["token_ids"]
        lt = [p["token"].strip() for p in L["predictions"]]
        nt = [p["token"].strip() for p in N["predictions"]]
        top1 = lt[0] == nt[0]
        # LarQL decodes whitespace tokens to "", so several different tokens can share a string; compare
        # probabilities only for tokens whose stripped string is non-empty and unique in both lists.
        def unique(preds):
            s = [p["token"].strip() for p in preds]
            return {t: p["prob"] for t, p in zip(s, preds) if t and s.count(t) == 1}
        lu, nu = unique(L["predictions"]), unique(N["predictions"])
        shared = [t for t in lt[:5] if t in lu and t in nu]
        dprob = max((abs(lu[t] - nu[t]) for t in shared), default=0.0)
        nl = {x["layer"]: x for x in N["layers"]}
        layer_rows = []
        for x in L["layers"]:
            y = nl[x["layer"]]
            lf = [f["feature"] for f in x["features"]]
            nf = [f["feature"] for f in y["features"]]
            row = {"layer": x["layer"]}
            for k in ks:
                row[f"same_set@{k}"] = set(lf[:k]) == set(nf[:k])
                row[f"jaccard@{k}"] = len(set(lf[:k]) & set(nf[:k])) / len(set(lf[:k]) | set(nf[:k]))
            row["same_order@10"] = lf[:10] == nf[:10]
            row["max_abs_dgate"] = max(abs(f["gate"] - float(y["all"][f["feature"]])) for f in x["features"])
            row["max_abs_gate"] = max(abs(f["gate"]) for f in x["features"])
            layer_rows.append(row)
        per_prompt.append({"prompt": L["prompt"], "same_token_ids": same_ids, "top1_same": top1,
                           "max_abs_dprob_top5": dprob, "larql_top1": lt[0], "native_top1": nt[0],
                           "layers": layer_rows})
    rows = [r for p in per_prompt for r in p["layers"]]
    summary = {
        "prompts": len(per_prompt),
        "token_ids_identical": sum(p["same_token_ids"] for p in per_prompt),
        "top1_identical": sum(p["top1_same"] for p in per_prompt),
        "max_abs_dprob_top5": max(p["max_abs_dprob_top5"] for p in per_prompt),
        "layer_rows": len(rows),
        **{f"same_set@{k}": sum(r[f"same_set@{k}"] for r in rows) for k in ks},
        **{f"mean_jaccard@{k}": sum(r[f"jaccard@{k}"] for r in rows) / len(rows) for k in ks},
        "same_order@10": sum(r["same_order@10"] for r in rows),
        "max_abs_dgate": max(r["max_abs_dgate"] for r in rows),
        "max_rel_dgate": max(r["max_abs_dgate"] / max(r["max_abs_gate"], 1e-9) for r in rows),
    }
    return {"summary": summary, "per_prompt": per_prompt}
