"""Fig 3. Over-subtraction, not projection: dose response of the 0.8B loop edit (dev)."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt

from janitor.figures import style as S
from janitor.figures.data import (S0_DOSE, S0_DOSE_COLLAPSE_ALPHA, S0_NLL_COST, S0_RANDOM_DIR,
                                  S0_RANDOM_NLL)


def main():
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(S.DOUBLE, 2.5), gridspec_kw={"wspace": 0.3})

    a = [d[0] for d in S0_DOSE]
    v = [d[1] for d in S0_DOSE]
    S.zero_line(ax, "y")
    ax.plot(a, v, color=S.OURS, lw=2, zorder=3)
    ax.plot(a, v, "o", color=S.OURS, ms=6, mec="white", mew=1.2, zorder=4, label="loop direction")
    for al, d, lo, hi in S0_DOSE:
        if lo is not None:
            ax.plot([al, al], [lo, hi], color=S.OURS, lw=1.6, alpha=0.55, zorder=2)
    ra, rv, rlo, rhi = S0_RANDOM_DIR
    ax.plot([ra, ra], [rlo, rhi], color=S.BASE, lw=1.6, zorder=2)
    ax.plot(ra, rv, "s", color=S.BASE, ms=6, mec="white", mew=1.2, zorder=4, label="random direction")
    ax.annotate("α = 1: textbook projection,\nno effect", (1, 0), xytext=(1.6, 20.5),
                fontsize=6.8, color=S.INK_2, arrowprops=dict(arrowstyle="-", color=S.INK_3, lw=0.6))
    ax.text(26.5, 3.5, f"α = {S0_DOSE_COLLAPSE_ALPHA}: model\ncollapses (off scale)", ha="right",
            fontsize=6.8, color=S.ALT)
    ax.set_xlabel("Edit strength α  (α = 1 is orthogonal projection)")
    ax.set_ylabel("Δ accuracy vs base, pp (dev)")
    ax.set_title("Task gain peaks far beyond projection", color=S.INK)
    ax.set_xlim(0, 27)
    ax.set_ylim(-8, 24)
    ax.grid(axis="y", visible=True)
    ax.legend(loc="upper right")

    na = [d[0] for d in S0_NLL_COST]
    nv = [d[1] for d in S0_NLL_COST]
    ax2.plot(na, nv, color=S.ALT, lw=2, zorder=3)
    ax2.plot(na, nv, "o", color=S.ALT, ms=6, mec="white", mew=1.2, zorder=4, label="loop direction")
    ax2.plot(*S0_RANDOM_NLL, "s", color=S.BASE, ms=6, mec="white", mew=1.2, zorder=4, label="random direction")
    for al, c in S0_NLL_COST:
        ax2.annotate(f"+{c:.3f}", (al, c), xytext=(5, -2), textcoords="offset points", fontsize=6.8,
                     color=S.INK_2, va="top")
    ax2.set_yscale("log")
    ax2.set_xlabel("Edit strength α")
    ax2.set_ylabel("Generic-text cost, Δ NLL (nats, log)")
    ax2.set_title("…and generic-text cost grows with dose", color=S.INK)
    ax2.set_xlim(0, 33)
    ax2.grid(axis="y", visible=True)
    ax2.legend(loc="lower right")

    S.note(fig, "Qwen3.5-0.8B, 400 GSM8K-train dev items, 8k tokens, paired. CIs shown where reported (α = 6, 10, random). "
                "α = 6 matched α = 10 on held-out at a third of the NLL cost. Source: MORNING_REPORT §1, §3.")
    return S.save(fig, "fig03_dose_response")


if __name__ == "__main__":
    print(main())
