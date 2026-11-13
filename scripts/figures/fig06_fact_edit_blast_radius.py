"""Fig 6. Gemma 3 4B fact repair: fixes vs collateral damage (LarQL INSERT vs native rank-one UPDATE)."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
import numpy as np

from janitor.figures import style as S
from janitor.figures.data import FACTS, FACTS_EDITED_N, FACTS_NATIVE_BASE_UNTOUCHED, FACTS_UNTOUCHED_N
from janitor.figures.plots import kind_color

OFFSETS = {
    "Base (LQL INFER)": (6, -10),
    "LQL INSERT (KNN override)": (-8, 6),
    "Rank-one UPDATE c=0.5": (6, 4),
    "Rank-one UPDATE c=1": (6, 4),
    "Rank-one UPDATE c=2": (6, 4),
    "Random direction c=1": (6, 4),
}


def main():
    fig, ax = plt.subplots(figsize=(S.SINGLE * 1.45, 3.4))
    ax.grid(axis="y", visible=True)
    native_base = 100 * np.mean(FACTS_NATIVE_BASE_UNTOUCHED) / FACTS_UNTOUCHED_N
    ax.axhline(native_base, color=S.INK_3, lw=0.8, ls=(0, (3, 2)), zorder=1)
    ax.text(101, native_base + 1, "base, native path", fontsize=6.5, color=S.INK_3, ha="right", va="bottom")

    native = [r for r in FACTS if r[0].startswith("Rank-one")]
    xs = [100 * np.mean(r[2]) / FACTS_EDITED_N for r in native]
    ys = [100 * np.mean(r[3]) / FACTS_UNTOUCHED_N for r in native]
    ax.plot(xs, ys, color=S.OURS, lw=1.2, alpha=0.6, zorder=2)

    for label, kind, fixed, kept, weights in FACTS:
        fx = 100 * np.array(fixed) / FACTS_EDITED_N
        ky = 100 * np.array(kept) / FACTS_UNTOUCHED_N
        c = kind_color(kind)
        ax.plot([fx.min(), fx.max()], [ky.mean()] * 2, color=c, lw=1, zorder=3)
        ax.plot([fx.mean()] * 2, [ky.min(), ky.max()], color=c, lw=1, zorder=3)
        ax.plot(fx.mean(), ky.mean(), "o", ms=7, color=c, mec="white", mew=1.2, zorder=4)
        dx, dy = OFFSETS[label]
        ax.annotate(label, (fx.mean(), ky.mean()), xytext=(dx, dy), textcoords="offset points", fontsize=6.6,
                    color=S.INK_2, ha="right" if dx < 0 else "left")
    ax.annotate("ideal", (100, 100), xytext=(-4, -4), textcoords="offset points", ha="right", va="top",
                fontsize=6.6, color=S.INK_3, style="italic")
    ax.set_xlim(0, 102)
    ax.set_ylim(25, 102)
    ax.set_xlabel(f"Edited facts fixed, % of {FACTS_EDITED_N}")
    ax.set_ylabel(f"Untouched facts still right, % of {FACTS_UNTOUCHED_N}")
    ax.set_title("Every fix has a blast radius", color=S.INK)
    S.note(fig, "Gemma 3 4B, 15 wrong sub-national capitals edited, 81 untouched; dot = mean of 3 prompt templates, "
                "whiskers = range. LQL INSERT is a KNN retrieval override (no weight change); all 49 facts it breaks "
                "are hijacked by a neighbouring entity's insert (e.g. every NE Indian state → 'Dispur'). Native "
                "rank-one UPDATE at L24 (ROME-whitened, 26.2M weights) trades fixes for collateral smoothly. "
                "Source: 07 §E.", width=80)
    return S.save(fig, "fig06_fact_edit_blast_radius")


if __name__ == "__main__":
    print(main())
