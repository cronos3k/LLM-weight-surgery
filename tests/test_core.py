import numpy as np
import pytest
import torch

from janitor.diff.checkpoint_diff import diff_tensor
from janitor.edits.primitives import gain, project_out, project_out_input, spectral_trim
from janitor.evaluate.stats import pass_at_k, paired
from janitor.patches.patch import Ledger, Patch, PatchStack


def test_project_out_removes_direction():
    torch.manual_seed(0)
    W = torch.randn(16, 8)
    u = torch.randn(16)
    W2 = project_out("model.layers.0.mlp.down_proj.weight", W, u).apply(W)
    assert torch.allclose((u / u.norm()) @ W2, torch.zeros(8), atol=1e-5)


def test_project_out_cols_only_touches_cols():
    W = torch.randn(16, 8)
    d = project_out("x.down_proj.weight", W, torch.randn(16), cols=torch.tensor([1, 3]))
    m = d.materialize()
    assert (m[:, [0, 2, 4, 5, 6, 7]] == 0).all() and (m[:, [1, 3]] != 0).any()


def test_project_out_input():
    W = torch.randn(8, 16)
    u = torch.randn(16)
    W2 = project_out_input("x.q_proj.weight", W, u).apply(W)
    assert torch.allclose(W2 @ (u / u.norm()), torch.zeros(8), atol=1e-5)


def test_spectral_trim_rank():
    W = torch.randn(20, 10)
    W2 = spectral_trim("x.up_proj.weight", W, keep=0.3).apply(W)
    assert torch.linalg.matrix_rank(W2) == 3


def test_policy():
    with pytest.raises(PermissionError):
        project_out("model.embed_tokens.weight", torch.randn(4, 4), torch.randn(4))
    with pytest.raises(PermissionError):
        gain("x.o_proj.weight", torch.randn(4, 4), 2.0)


def test_diff_detects_projection():
    torch.manual_seed(1)
    A = torch.randn(64, 32)
    u = torch.randn(64)
    B = project_out("x.o_proj.weight", A, u, alpha=0.7).apply(A)
    d = diff_tensor("x", A, B)
    assert d.changed and d.energy_top1 > 0.999
    assert d.proj_fit_resid < 1e-3 and abs(d.proj_fit_alpha - 0.7) < 1e-3
    assert abs(abs(float(d.u1 @ (u / u.norm()))) - 1) < 1e-4
    assert not diff_tensor("y", A, A.clone()).changed


def test_patch_roundtrip_and_stack(tmp_path):
    base = {"a.o_proj.weight": torch.randn(8, 4)}
    p = Patch("project_out", {"alpha": 1}, [project_out("a.o_proj.weight", base["a.o_proj.weight"], torch.randn(8))])
    q = Patch.load(p.save(tmp_path))
    assert q.id == p.id and torch.allclose(q.deltas[0].materialize(), p.deltas[0].materialize())
    st = PatchStack(base.__getitem__)
    st.push(q)
    out = st.materialize()
    assert torch.allclose(out["a.o_proj.weight"], p.deltas[0].apply(base["a.o_proj.weight"]))
    st.pop()
    assert st.touched() == []
    L = Ledger(tmp_path / "l.jsonl")
    L.log("propose", patch=p.id)
    assert L.read()[0]["patch"] == p.id


def test_stats():
    a = np.array([0, 0, 1, 1] * 25)
    r = paired(a, a)
    assert r.delta == 0 and r.p_value > 0.5
    r = paired(np.zeros(100), np.ones(100))
    assert r.delta == 1 and r.p_value < 0.01
    assert pass_at_k(10, 0, 1) == 0 and pass_at_k(10, 10, 5) == 1
    assert abs(pass_at_k(10, 3, 1) - 0.3) < 1e-9
