"""Residual-stream capture with HF transformers (teacher-forced, no gradients)."""
from __future__ import annotations

import os

import torch


def load_hf(model_dir: str, device_map="cuda:0", dtype=torch.bfloat16, max_memory=None):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_dir)
    kw = {"max_memory": max_memory} if max_memory else {}
    model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=dtype, device_map=device_map, **kw)
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    return model, tok


@torch.no_grad()
def hidden_states(model, ids: torch.Tensor, positions: list[int] | None = None) -> torch.Tensor:
    """ids: [T] -> [L+1, T', H] float32 on CPU (index 0 = embeddings, l = output of layer l-1).
    If positions is given, only those token positions are kept (indexed on device)."""
    out = model(input_ids=ids[None].to(model.device), output_hidden_states=True, use_cache=False)
    if positions is not None:
        pos = torch.tensor(positions)
        return torch.stack([h[0, pos.to(h.device)].float().cpu() for h in out.hidden_states])
    return torch.stack([h[0].float().cpu() for h in out.hidden_states])


def diff_of_means(pos: list[torch.Tensor], neg: list[torch.Tensor]) -> torch.Tensor:
    """pos/neg: lists of [L+1, n_i, H]; returns per-layer unit direction [L+1, H]."""
    mp = torch.cat(pos, dim=1).mean(dim=1)
    mn = torch.cat(neg, dim=1).mean(dim=1)
    d = mp - mn
    return d / d.norm(dim=-1, keepdim=True)


def separability(pos: list[torch.Tensor], neg: list[torch.Tensor], dirs: torch.Tensor) -> list[float]:
    """Per-layer AUC of the projection onto dirs[l] (pos vs neg tokens)."""
    P = torch.cat(pos, dim=1)
    N = torch.cat(neg, dim=1)
    aucs = []
    for l in range(dirs.shape[0]):
        sp = (P[l] @ dirs[l])
        sn = (N[l] @ dirs[l])
        # AUC via rank statistic on a subsample
        sp = sp[torch.randperm(sp.numel())[:4000]]
        sn = sn[torch.randperm(sn.numel())[:4000]]
        allv = torch.cat([sp, sn])
        ranks = allv.argsort().argsort().float()
        auc = (ranks[: sp.numel()].sum() - sp.numel() * (sp.numel() - 1) / 2) / (sp.numel() * sn.numel())
        aucs.append(float(auc))
    return aucs
