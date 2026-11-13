"""Record-level attribution at a decision token: the database query "TRACE ... FOR <token>",
made exact with one forward + backward pass on a live HF model.

A *writer* is a Linear that adds into the residual stream (mlp.down_proj, self_attn.o_proj,
linear_attn.out_proj). Its *records* are its input channels: record (writer, j) writes
act_j(t) * W[:, j] into the residual at every position t.

For a scalar metric m of the forward pass (e.g. tool-call log-odds at the decision position),
the first-order change in m from adding a column update dW[:, j] to record j is

    effect_j = sum_t act_j(t) * g(t) . dW[:, j],    g(t) = dm / d(writer output at t).

With dW low-rank (dW = U V^T, e.g. reverting an abliteration: U = alpha r, V = r^T W_ref)
this is  effect_j = sum_k V[j, k] * sum_t act_j(t) (g(t) . U[:, k]),  so one backward pass
scores every record of every writer for that hypothetical edit.

  writer_modules(model)               -> {checkpoint tensor name: nn.Linear}
  logodds_metric(token_ids)           -> metric on last-position logits
  seq_logprob_metric(n)               -> metric = summed log-prob of the last n input tokens
  record_effects(model, ids, ...)     -> (m, {name: effect per record})
"""
from __future__ import annotations

from typing import Callable

import torch

from janitor.observe.records import decoder_layers

WRITER_SUFFIXES = ("mlp.down_proj", "self_attn.o_proj", "linear_attn.out_proj")


def writer_modules(model, names: list[str] | None = None) -> dict[str, torch.nn.Module]:
    """Map checkpoint tensor names ('...layers.<i>.<suffix>.weight') to live Linear modules.
    Matching is on the 'layers.<i>.<suffix>' tail, so it works whether the live model is the
    text-only CausalLM (model.layers) or the multimodal wrapper (model.language_model.layers)."""
    live = {}
    for i, layer in enumerate(decoder_layers(model)):
        for suf in WRITER_SUFFIXES:
            try:
                live[f"layers.{i}.{suf}"] = layer.get_submodule(suf)
            except AttributeError:
                continue
    if names is None:
        return {f"model.{k}.weight": m for k, m in live.items()}
    out = {}
    for n in names:
        tail = n[n.index("layers."):].removesuffix(".weight")
        if tail not in live:
            raise KeyError(f"no live module for {n}")
        out[n] = live[tail]
    return out


def logodds_metric(token_ids: list[int]) -> Callable[[torch.Tensor], torch.Tensor]:
    """m = log P(next token in S) - log P(next token not in S), at the last position."""
    S = torch.tensor(token_ids)

    def m(logits: torch.Tensor) -> torch.Tensor:  # logits [1, K, V]
        l = logits[0, -1].float()
        mask = torch.zeros_like(l, dtype=torch.bool)
        mask[S.to(l.device)] = True
        return torch.logsumexp(l[mask], 0) - torch.logsumexp(l[~mask], 0)

    m.keep = 1
    return m


def seq_logprob_metric(n: int) -> Callable[[torch.Tensor], torch.Tensor]:
    """m = summed log-prob of the last n input tokens (teacher-forced), e.g. a canonical refusal."""

    def m(logits: torch.Tensor, ids: torch.Tensor) -> torch.Tensor:  # logits for the last n+1 positions
        lp = torch.log_softmax(logits[0, :-1].float(), -1)
        tgt = ids[-n:].to(lp.device)
        return lp.gather(1, tgt[:, None]).sum()

    m.keep = n + 1
    m.needs_ids = True
    return m


def record_effects(model, ids: torch.Tensor, metric, writers: dict[str, torch.nn.Module],
                   deltas: dict[str, tuple[torch.Tensor, torch.Tensor]]) -> tuple[float, dict[str, torch.Tensor]]:
    """First-order effect on `metric` of giving each record its column of dW = U V^T.

    deltas: {writer name: (U [H, k], V [in, k])}; returns (metric value, {name: effect [in] on CPU}).
    """
    store: dict[str, tuple[torch.Tensor, torch.Tensor]] = {}
    hooks = []
    for name, mod in writers.items():
        def fwd(m, args, out, name=name):
            out.retain_grad()
            store[name] = (args[0][0].detach(), out)
        hooks.append(mod.register_forward_hook(fwd))
    try:
        emb = model.get_input_embeddings()(ids[None].to(model.get_input_embeddings().weight.device))
        emb = emb.detach().requires_grad_(True)
        out = model(inputs_embeds=emb, use_cache=False, logits_to_keep=metric.keep)
        val = metric(out.logits, ids) if getattr(metric, "needs_ids", False) else metric(out.logits)
        val.backward()
    finally:
        for h in hooks:
            h.remove()
    effects = {}
    with torch.no_grad():
        for name, (acts, o) in store.items():
            U, V = deltas[name]
            g = o.grad[0].float()                             # [T, H]
            gu = g @ U.to(g.device, torch.float32)            # [T, k]
            agu = acts.float().T @ gu                         # [in, k]
            effects[name] = (agu * V.to(agu.device, torch.float32)).sum(1).cpu()
    model.zero_grad(set_to_none=True)
    return float(val.detach()), effects


@torch.no_grad()
def metric_value(model, ids: torch.Tensor, metric) -> float:
    out = model(input_ids=ids[None].to(model.get_input_embeddings().weight.device), use_cache=False,
                logits_to_keep=metric.keep)
    return float(metric(out.logits, ids) if getattr(metric, "needs_ids", False) else metric(out.logits))
