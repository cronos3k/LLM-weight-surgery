"""Per-row record ablation during generation (round 5 X3, the teacher's causal check).

Each batch row carries at most one ablated record (layer l, feature j): input channel j of layer l's
mlp.down_proj is zeroed at every position, which equals zeroing that record's column for that row only.
All rows share the same prefix, so a whole table (24 ablations + 1 baseline) runs as one batch.

  RowAblation(model, layers)      context manager; .assign([(l, j) | None per row])
  rollout(model, ids, B, ...)     greedy or sampled continuation of B copies of `ids`; per row returns
                                  L = max log p(close_id) over generated steps and
                                  P = mean projection of the layer-`probe_layer` output on unit u
"""
from __future__ import annotations

import torch

from janitor.observe.records import decoder_layers


class RowAblation:
    def __init__(self, model, layers: list[int]):
        self.mods = {l: decoder_layers(model)[l].mlp.down_proj for l in layers}
        self.rows: dict[int, list[tuple[int, int]]] = {}
        self.handles = []

    def assign(self, per_row: list[tuple[int, int] | None]) -> None:
        self.rows = {}
        for b, rec in enumerate(per_row):
            if rec is not None:
                self.rows.setdefault(rec[0], []).append((b, rec[1]))

    def _hook(self, l):
        def pre(_mod, args):
            todo = self.rows.get(l)
            if not todo:
                return None
            x = args[0].clone()
            for b, j in todo:
                x[b, ..., j] = 0
            return (x,) + tuple(args[1:])
        return pre

    def __enter__(self):
        self.handles = [m.register_forward_pre_hook(self._hook(l)) for l, m in self.mods.items()]
        return self

    def __exit__(self, *exc):
        for h in self.handles:
            h.remove()
        self.handles = []


def _filter(logits: torch.Tensor, temperature: float, top_k: int, top_p: float) -> torch.Tensor:
    logits = logits / temperature
    if top_k:
        kth = logits.topk(top_k, dim=-1).values[..., -1:]
        logits = logits.masked_fill(logits < kth, float("-inf"))
    if top_p < 1:
        srt, idx = logits.sort(dim=-1, descending=True)
        cum = srt.softmax(-1).cumsum(-1)
        drop = cum - srt.softmax(-1) > top_p
        logits = logits.masked_fill(drop.scatter(-1, idx, drop), float("-inf"))
    return logits


@torch.no_grad()
def rollout(model, ids: torch.Tensor, B: int, steps: int, close_id: int, eos_ids: list[int], u: torch.Tensor,
            probe_layer: int, sample: dict | None = None, seed: int = 0, prefill_chunk: int = 2048) -> dict:
    """sample=None -> greedy; else {'temperature', 'top_k', 'top_p'} with one generator per row seeded `seed`
    (identical streams across rows, so the baseline row and ablated rows are paired)."""
    from transformers import DynamicCache
    dev = model.get_input_embeddings().weight.device
    cap = {}
    h = decoder_layers(model)[probe_layer].register_forward_hook(
        lambda m, a, o: cap.__setitem__("h", (o[0] if isinstance(o, tuple) else o)[:, -1].float()))
    try:
        cache = DynamicCache(config=model.config)
        x = ids.to(dev).unsqueeze(0).expand(B, -1)
        for s in range(0, x.shape[1], prefill_chunk):
            out = model(input_ids=x[:, s:s + prefill_chunk], past_key_values=cache, use_cache=True, logits_to_keep=1)
        gens = [torch.Generator(device=dev).manual_seed(seed) for _ in range(B)] if sample else None
        alive = torch.ones(B, dtype=torch.bool, device=dev)
        L = torch.full((B,), float("-inf"), device=dev)
        Psum = torch.zeros(B, device=dev)
        n = torch.zeros(B, device=dev)
        uu = (u / u.norm()).to(dev).float()
        toks = []
        for _ in range(steps):
            logits = out.logits[:, -1].float()
            lp = logits.log_softmax(-1)
            proj = cap["h"].to(dev) @ uu
            L = torch.where(alive, torch.maximum(L, lp[:, close_id]), L)
            Psum += proj * alive
            n += alive
            if sample:
                f = _filter(logits, **sample).softmax(-1)
                nxt = torch.stack([torch.multinomial(f[b], 1, generator=gens[b]) for b in range(B)]).squeeze(-1)
            else:
                nxt = logits.argmax(-1)
            toks.append(nxt)
            alive &= ~torch.isin(nxt, torch.tensor(eos_ids, device=dev))
            if not alive.any():
                break
            out = model(input_ids=nxt[:, None], past_key_values=cache, use_cache=True, logits_to_keep=1)
    finally:
        h.remove()
    return {"L": L.cpu(), "P": (Psum / n.clamp(min=1)).cpu(), "tokens": torch.stack(toks, 1).cpu()}
