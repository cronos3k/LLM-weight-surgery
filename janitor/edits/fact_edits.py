"""Native fact edits for round 5 X1 (generalises scripts/facts_rank1.py, the round-3 arm).

For each fact to fix (prompt p = T0, object y): k_l = down_proj input at the last token of p in layer l,
d = unit(U[first token of " y"] - U[current top-1]) (or a random unit vector for the control),
total push delta = c * ||W_L k_L|| * d with L the last edit layer. Each edit layer gets delta / |layers| as a
ROME-whitened rank-one update  W_l += delta_l (C_l^-1 k_l)^T / (k_l^T C_l^-1 k_l), C_l = key covariance on a
generic-text bank. layers = [24] is the round-3 arm (A3); layers = 16..24 is the MEMIT-style spread (A4).
Edits are applied one fact after another.
"""
from __future__ import annotations

import torch

from janitor.observe.records import decoder_layers


@torch.no_grad()
def key_covariance_inv(model, tok, layers: list[int], texts: list[str], ridge: float = 1e-2, max_len: int = 256) -> dict:
    keys = {l: [] for l in layers}
    hs = [decoder_layers(model)[l].mlp.down_proj.register_forward_pre_hook(
        lambda m, a, l=l: keys[l].append(a[0][0].float().cpu())) for l in layers]
    try:
        for t in texts:
            model(input_ids=tok(t, return_tensors="pt").input_ids[:, :max_len].to(model.device))
    finally:
        for h in hs:
            h.remove()
    out = {}
    for l in layers:
        K = torch.cat(keys[l])
        C = K.T @ K / K.shape[0]
        C += ridge * C.diagonal().mean() * torch.eye(C.shape[0])
        out[l] = torch.linalg.inv(C)
    return out


@torch.no_grad()
def top1(model, tok, prompt: str) -> int:
    ids = tok(prompt, return_tensors="pt").input_ids.to(model.device)
    return int(model(input_ids=ids).logits[0, -1].argmax())


@torch.no_grad()
def apply_edits(model, tok, edits: list[tuple[str, str]], layers: list[int], c: float, Cinv: dict,
                random_dir: bool = False, seed: int = 0) -> int:
    """edits: [(T0 prompt, object)]. Returns the number of facts actually pushed."""
    g = torch.Generator().manual_seed(seed)
    U = model.get_output_embeddings().weight
    downs = {l: decoder_layers(model)[l].mlp.down_proj for l in layers}
    cap = {}
    hs = [downs[l].register_forward_pre_hook(lambda m, a, l=l: cap.__setitem__(l, a[0][0, -1].float().cpu())) for l in layers]
    pushed = 0
    try:
        for p, y in edits:
            cur = top1(model, tok, p)
            tgt = tok(" " + y, add_special_tokens=False)["input_ids"][0]
            if tgt == cur and not random_dir:
                continue
            d = torch.randn(U.shape[1], generator=g) if random_dir else (U[tgt] - U[cur]).float().cpu()
            d = d / d.norm()
            L = layers[-1]
            W = downs[L].weight
            delta = c * (W.float() @ cap[L].to(W.device)).norm().cpu() * d / len(layers)
            for l in layers:
                k = cap[l]
                ck = Cinv[l] @ k
                upd = torch.outer(delta, ck) / (k @ ck)
                downs[l].weight += upd.to(downs[l].weight.device, downs[l].weight.dtype)
            pushed += 1
    finally:
        for h in hs:
            h.remove()
    return pushed
