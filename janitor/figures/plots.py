"""Reusable plot primitives (forest plot, labelled bars) on top of `style`."""
from __future__ import annotations

from typing import Iterable, Optional, Sequence

import numpy as np

from . import style as S
from .data import Effect


def forest(ax, effects: Sequence[Effect], *, unit: str = "pp", colors: Optional[Sequence[str]] = None,
           lower_is_better: bool = False, label_values: bool = True, xlim=None) -> None:
    """Horizontal forest plot: one row per effect, point + 95 % CI, zero line.

    Colour encodes the verdict: CI excludes zero in the good direction (OURS),
    in the bad direction (ALT), or not at all (BASE grey). Rows run top to bottom
    in the order given.
    """
    y = np.arange(len(effects))[::-1]
    S.zero_line(ax, "x")
    for yi, e, c in zip(y, effects, colors or [None] * len(effects)):
        if c is None:
            good_lo, good_hi = (-e.hi, -e.lo) if lower_is_better else (e.lo, e.hi)
            c = S.ci_color(good_lo, good_hi)
        ax.plot([e.lo, e.hi], [yi, yi], color=c, lw=2.0, solid_capstyle="round", zorder=3)
        ax.plot(e.delta, yi, "o", ms=6, color=c, mec="white", mew=1.2, zorder=4)
        if label_values:
            sign = "+" if e.delta > 0 else ("−" if e.delta < 0 else "")
            txt = f"{sign}{abs(e.delta):.1f}  [{_fmt(e.lo)}, {_fmt(e.hi)}]"
            ax.annotate(txt, (max(e.hi, 0), yi), xytext=(5, 0), textcoords="offset points",
                        va="center", ha="left", fontsize=6.8, color=S.INK_2)
    ax.set_yticks(y)
    ax.set_yticklabels([e.label for e in effects])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel(f"Δ {unit} (95 % CI)")
    if xlim:
        ax.set_xlim(*xlim)


def _fmt(v: float) -> str:
    return f"{v:+.1f}".replace("-", "−")


def kind_color(kind: str) -> str:
    return {
        "ours": S.OURS, "ours_light": S.OURS_LIGHT, "alt": S.ALT, "ref": S.REF,
        "base": S.BASE_DARK, "control": S.BASE,
    }[kind]


def value_bars(ax, labels: Sequence[str], values: Sequence[float], colors: Sequence[str], *,
               width: float = 0.66, fmt: str = "{:.1f}", top_labels: Optional[Iterable[str]] = None,
               ymax: Optional[float] = None) -> np.ndarray:
    """Vertical bars with the value printed above each bar (optionally a 2nd line)."""
    x = np.arange(len(values))
    ax.bar(x, values, width=width, color=colors, edgecolor="white", linewidth=1.0, zorder=3)
    tops = list(top_labels) if top_labels is not None else [""] * len(values)
    for xi, v, t in zip(x, values, tops):
        txt = fmt.format(v) + (f"\n{t}" if t else "")
        ax.annotate(txt, (xi, v), xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7, color=S.INK, linespacing=1.15)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", visible=True)
    if ymax is not None:
        ax.set_ylim(0, ymax)
    return x
