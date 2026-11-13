"""Diff two checkpoints tensor by tensor and characterise each delta's structure."""
from __future__ import annotations

from dataclasses import dataclass

import torch


@dataclass
class TensorDiff:
    name: str
    shape: tuple[int, ...]
    changed: bool
    n_changed: int = 0
    frob: float = 0.0
    rel_frob: float = 0.0          # ||dW|| / ||W||
    top_sv: list[float] | None = None
    energy_top1: float = 0.0       # sigma_1^2 / ||dW||_F^2
    energy_top4: float = 0.0
    u1: torch.Tensor | None = None  # left singular vector (axis-0 space)
    v1: torch.Tensor | None = None  # right singular vector (axis-1 space)
    proj_fit_resid: float | None = None  # ||dW - (-a u u^T W)|| / ||dW||, the "pure projection" test
    proj_fit_alpha: float | None = None
    fit_side: str = "output"

    def summary(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k not in ("u1", "v1")}


def diff_tensor(name: str, A: torch.Tensor, B: torch.Tensor, q: int = 8) -> TensorDiff:
    """dW = B - A, in float32."""
    if A.shape != B.shape:
        raise ValueError(f"{name}: shape mismatch {A.shape} vs {B.shape}")
    Af, Bf = A.float(), B.float()
    D = Bf - Af
    nz = int((D != 0).sum())
    if nz == 0:
        return TensorDiff(name, tuple(A.shape), False)
    frob = float(D.norm())
    td = TensorDiff(name, tuple(A.shape), True, nz, frob, frob / max(float(Af.norm()), 1e-30))
    if D.ndim != 2:
        return td
    k = min(q, min(D.shape))
    U, S, V = torch.svd_lowrank(D, q=k + 4, niter=4)
    S = S[:k]
    td.top_sv = [float(s) for s in S]
    tot = frob ** 2
    td.energy_top1 = float(S[0] ** 2 / tot)
    td.energy_top4 = float((S[:4] ** 2).sum() / tot)
    td.u1, td.v1 = U[:, 0].clone(), V[:, 0].clone()
    # Test the abliteration form dW = -a * u u^T W (output-side projection), u = u1
    u = td.u1
    uW = u @ Af
    denom = float(uW @ uW)
    if denom > 0:
        a = -float((u @ D) @ uW) / denom
        R = D + a * torch.outer(u, uW)
        td.proj_fit_alpha = a
        td.proj_fit_resid = float(R.norm()) / frob
    # Input-side form dW = -a * W v v^T, v = v1; keep whichever fits better
    v = td.v1
    Wv = Af @ v
    denom = float(Wv @ Wv)
    if denom > 0:
        a = -float(Wv @ (D @ v)) / denom
        r = float((D + a * torch.outer(Wv, v)).norm()) / frob
        if td.proj_fit_resid is None or r < td.proj_fit_resid:
            td.proj_fit_alpha, td.proj_fit_resid = a, r
            td.fit_side = "input"
    return td


def cosine_matrix(vs: list[torch.Tensor]) -> torch.Tensor:
    M = torch.stack([v.float() / v.float().norm() for v in vs])
    return M @ M.T
