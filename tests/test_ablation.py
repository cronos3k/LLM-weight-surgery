import torch

from janitor.observe.ablation import _filter


def test_filter_top_k_top_p():
    logits = torch.tensor([[4.0, 3.0, 2.0, 1.0, 0.0]])
    f = _filter(logits.clone(), temperature=1.0, top_k=3, top_p=1.0)
    assert torch.isinf(f[0, 3:]).all() and torch.isfinite(f[0, :3]).all()
    f = _filter(logits.clone(), temperature=1.0, top_k=0, top_p=0.5)  # p(top1) = 0.64 > 0.5: keep only it
    assert torch.isfinite(f[0, 0]) and torch.isinf(f[0, 1:]).all()
