import torch

from janitor.observe.attribution import logodds_metric, metric_value, record_effects, seq_logprob_metric, writer_modules


def _tiny():
    from transformers import LlamaConfig, LlamaForCausalLM
    torch.manual_seed(0)
    cfg = LlamaConfig(vocab_size=64, hidden_size=32, intermediate_size=48, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, max_position_embeddings=64)
    m = LlamaForCausalLM(cfg).float().eval()
    for p in m.parameters():
        p.requires_grad_(False)
    return m


def _check(metric):
    model = _tiny()
    ids = torch.randint(0, 64, (12,))
    ws = writer_modules(model)
    name = "model.layers.1.mlp.down_proj.weight"
    assert name in ws and "model.layers.0.self_attn.o_proj.weight" in ws
    H, F = ws[name].weight.shape
    U, V = torch.randn(H, 1), torch.randn(F, 1)
    deltas = {n: (torch.zeros(w.weight.shape[0], 1), torch.zeros(w.weight.shape[1], 1)) for n, w in ws.items()}
    deltas[name] = (U, V)
    m0, eff = record_effects(model, ids, metric, ws, deltas)
    assert abs(m0 - metric_value(model, ids, metric)) < 1e-4
    eps = 1e-3
    for j in (0, 7, 31):
        W = ws[name].weight
        col = (U[:, 0] * V[j, 0]) * eps
        W[:, j] += col
        m1 = metric_value(model, ids, metric)
        W[:, j] -= col
        assert abs((m1 - m0) / eps - float(eff[name][j])) < 2e-2 * max(1.0, abs(float(eff[name][j])))
    assert float(eff["model.layers.0.mlp.down_proj.weight"].abs().sum()) == 0.0


def test_logodds_effect_matches_finite_difference():
    _check(logodds_metric([3, 5]))


def test_seq_logprob_effect_matches_finite_difference():
    _check(seq_logprob_metric(4))
