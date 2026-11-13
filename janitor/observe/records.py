"""The FFN as a database of records (layer, feature), read off a live model (exact, dense, no KNN).

A record (l, j) is one FFN feature: key = gate/up row j, value = down column j of layer l.
Its activation on token t is the j-th input of layer l's down_proj (captured with a pre-hook),
so a forward pass over a prefix gives the exact table  acts[l][t, j].

  RecordTracer.trace(ids)        -> {layer: [T, F] activations}  (replay a prefix)
  describe(model, tok, l, j)     -> what the record writes, decoded through the unembedding
  blast_radius(acts, records)    -> share of bank tokens on which each record fires
"""
from __future__ import annotations

from contextlib import contextmanager

import torch


def decoder_layers(model):
    m = model.model
    return m.language_model.layers if hasattr(m, "language_model") else m.layers


def unembedding(model) -> torch.Tensor:
    return model.get_output_embeddings().weight  # [V, H]


class RecordTracer:
    def __init__(self, model, layers: list[int] | None = None):
        self.model = model
        self.layers = layers if layers is not None else list(range(len(decoder_layers(model))))
        self._acts: dict[int, torch.Tensor] = {}

    @contextmanager
    def _hooks(self, positions: torch.Tensor | None):
        hs = []
        for l in self.layers:
            mod = decoder_layers(self.model)[l].mlp.down_proj

            def pre(m, args, l=l):
                a = args[0][0]  # [T, F]
                self._acts[l] = (a[positions.to(a.device)] if positions is not None else a).float().cpu()

            hs.append(mod.register_forward_pre_hook(pre))
        try:
            yield
        finally:
            for h in hs:
                h.remove()

    @torch.no_grad()
    def trace(self, ids: torch.Tensor, positions: list[int] | None = None) -> dict[int, torch.Tensor]:
        """Teacher-forced replay of `ids`; returns activations at `positions` (or all)."""
        self._acts = {}
        pos = torch.tensor(positions) if positions is not None else None
        with self._hooks(pos):
            self.model(input_ids=ids[None].to(self.model.device), use_cache=False)
        return dict(self._acts)


@torch.no_grad()
def describe(model, tok, layer: int, feature: int, k: int = 8, U: torch.Tensor | None = None) -> dict:
    """Top tokens the record promotes / suppresses when it fires positively.
    Pass U (the [V, H] unembedding) when the model's head is offloaded to the meta device."""
    W = decoder_layers(model)[layer].mlp.down_proj.weight[:, feature].float()
    U = (unembedding(model) if U is None else U).float().to(W.device)
    logits = U @ W
    top = logits.topk(k).indices.tolist()
    bot = (-logits).topk(k).indices.tolist()
    return {"layer": layer, "feature": feature, "norm": float(W.norm()),
            "promotes": [tok.decode([i]) for i in top], "suppresses": [tok.decode([i]) for i in bot]}


def fire_rate(acts: torch.Tensor, thresh: float) -> torch.Tensor:
    """acts [T, F] -> per-feature share of tokens with |act| > thresh."""
    return (acts.abs() > thresh).float().mean(0)


def blast_radius(bank_acts: dict[int, torch.Tensor], records: list[tuple[int, int]], thresh_by_layer: dict[int, float]) -> dict:
    return {(l, j): float((bank_acts[l][:, j].abs() > thresh_by_layer[l]).float().mean()) for l, j in records}
