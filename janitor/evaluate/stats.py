"""Paired statistics for A/B comparisons."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class PairedResult:
    n: int
    mean_a: float
    mean_b: float
    delta: float
    ci_lo: float
    ci_hi: float
    p_value: float  # two-sided sign-flip permutation test on paired differences

    def fmt(self, pct: bool = True) -> str:
        s = 100.0 if pct else 1.0
        return (f"A={self.mean_a*s:.1f} B={self.mean_b*s:.1f} Δ={self.delta*s:+.1f} "
                f"[95% CI {self.ci_lo*s:+.1f}, {self.ci_hi*s:+.1f}] p={self.p_value:.3f} n={self.n}")


def paired(a, b, n_boot: int = 10000, seed: int = 0) -> PairedResult:
    """a, b: per-item scores (same items, same order). Bootstraps the mean difference b - a."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    assert a.shape == b.shape and a.ndim == 1 and a.size > 0
    d = b - a
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, d.size, size=(n_boot, d.size))
    boots = d[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    signs = rng.choice([-1.0, 1.0], size=(n_boot, d.size))
    perm = np.abs((signs * d).mean(axis=1))
    p = float((np.sum(perm >= abs(d.mean()) - 1e-12) + 1) / (n_boot + 1))
    return PairedResult(int(d.size), float(a.mean()), float(b.mean()), float(d.mean()), float(lo), float(hi), p)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator (Chen et al. 2021)."""
    if n - c < k:
        return 1.0
    return 1.0 - float(np.prod(1.0 - k / np.arange(n - c + 1, n + 1)))


def boot_mean(x, n_boot: int = 10000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of per-unit scores with a percentile bootstrap 95 % CI over units."""
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(seed)
    boots = x[rng.integers(0, x.size, size=(n_boot, x.size))].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(x.mean()), float(lo), float(hi)
