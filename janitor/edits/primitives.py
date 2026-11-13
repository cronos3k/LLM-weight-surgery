"""Edit primitives: pure functions (tensor, params) -> Delta. They never write files.

Convention: weights are stored HF-style as [out_features, in_features], so a matrix
writing into the residual stream (o_proj, down_proj, out_proj) has the residual
dimension on axis 0.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch

FORBIDDEN_SUBSTRINGS = ("embed_tokens", "lm_head", "model.norm.weight", "language_model.norm.weight")


@dataclass
class Delta:
    """Low-rank update dW = U @ V.T (U: [out, r], V: [in, r]) or a dense update."""

    name: str
    U: torch.Tensor | None = None
    V: torch.Tensor | None = None
    dense: torch.Tensor | None = None

    def materialize(self) -> torch.Tensor:
        if self.dense is not None:
            return self.dense
        assert self.U is not None and self.V is not None
        return self.U.float() @ self.V.float().T

    def apply(self, W: torch.Tensor) -> torch.Tensor:
        return (W.float() + self.materialize().to(W.device)).to(W.dtype)

    @property
    def rank(self) -> int:
        return self.U.shape[1] if self.U is not None else -1


def check_allowed(name: str) -> None:
    if any(s in name for s in FORBIDDEN_SUBSTRINGS):
        raise PermissionError(f"edits to {name} are forbidden by policy")


def _unit(u: torch.Tensor) -> torch.Tensor:
    u = u.float().flatten()
    return u / u.norm()


def project_out(name: str, W: torch.Tensor, u: torch.Tensor, alpha: float = 1.0,
                cols: torch.Tensor | None = None) -> Delta:
    """Remove direction u from the *output* side of W: W <- W - alpha * u u^T W.

    If cols is given, only those input columns are edited (Exp-8 style partial edit).
    """
    check_allowed(name)
    u = _unit(u).to(W.device)
    Wf = W.float()
    proj = u @ Wf  # [in]
    if cols is not None:
        mask = torch.zeros_like(proj)
        mask[cols] = 1.0
        proj = proj * mask
    return Delta(name, U=(-alpha * u)[:, None], V=proj[:, None])


def project_out_input(name: str, W: torch.Tensor, u: torch.Tensor, alpha: float = 1.0) -> Delta:
    """Remove direction u from the *input* side of W: W <- W - alpha * W u u^T."""
    check_allowed(name)
    u = _unit(u).to(W.device)
    Wu = W.float() @ u
    return Delta(name, U=(-alpha * Wu)[:, None], V=u[:, None])


def spectral_trim(name: str, W: torch.Tensor, keep: float, shrink: float = 0.0) -> Delta:
    """LASER-style: keep the top `keep` fraction of singular components; the rest are
    multiplied by `shrink` (0 removes them). Returned as a low-rank delta."""
    check_allowed(name)
    U, S, Vh = torch.linalg.svd(W.float(), full_matrices=False)
    k = max(1, int(round(keep * S.numel())))
    tail = slice(k, None)
    coef = (shrink - 1.0) * S[tail]
    return Delta(name, U=U[:, tail] * coef, V=Vh[tail].T.contiguous())


def gain(name: str, W: torch.Tensor, scale: float, rows: torch.Tensor | None = None,
         cols: torch.Tensor | None = None) -> Delta:
    """Scale selected rows or columns (never the whole tensor)."""
    check_allowed(name)
    if rows is None and cols is None:
        raise PermissionError("whole-tensor scaling is forbidden by policy")
    D = torch.zeros_like(W, dtype=torch.float32)
    if rows is not None:
        D[rows] = W.float()[rows] * (scale - 1.0)
    if cols is not None:
        D[:, cols] = W.float()[:, cols] * (scale - 1.0)
    return Delta(name, dense=D)
