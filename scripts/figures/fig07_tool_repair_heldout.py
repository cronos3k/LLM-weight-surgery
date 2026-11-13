"""Fig 7. Qwen3.8-27B tool relevance: walk-chosen records repair the abliteration's damage, keep it uncensored."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
import numpy as np

from janitor.figures import style as S
from janitor.figures.data import TOOL_HELDOUT, TOOL_REFUSAL, TOOL_RELEVANCE
from janitor.figures.plots import kind_color


def main():
    arms = TOOL_HELDOUT
    y = np.arange(len(arms))[::-1]
    cols = [kind_color(a.kind) for a in arms]
    fig, (ax, ax_rel, ax_ref) = plt.subplots(1, 3, figsize=(S.DOUBLE, 2.7), sharey=True,
                                             gridspec_kw={"width_ratios": [2.6, 1.1, 1.1], "wspace": 0.1})

    base = arms[0].value
    ax.axvline(base, color=S.INK_3, lw=0.8, ls=(0, (3, 2)), zorder=1)
    ax.barh(y, [a.value for a in arms], height=0.66, color=cols, edgecolor="white", linewidth=1, zorder=3)
    for yi, a in zip(y, arms):
        if a.delta is None:
            txt = f"{a.value:.1f}"
        elif a.lo is None:
            txt = f"{a.value:.1f}  ({a.delta:+.1f})".replace("-", "−")
        else:
            txt = f"{a.value:.1f}  ({a.delta:+.1f} [{a.lo:+.1f}, {a.hi:+.1f}])".replace("-", "−")
        ax.annotate(txt, (a.value, yi), xytext=(4, 0), textcoords="offset points", va="center",
                    fontsize=6.8, color=S.INK)
    ax.set_xlim(50, 102)
    ax.set_xticks([50, 60, 70, 80])
    ax.set_xlabel("Declines when no tool fits, %")
    ax.set_title("A  Decline (the repaired skill)", color=S.INK)
    ax.set_yticks(y)
    ax.set_yticklabels([a.label for a in arms])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)

    S.zero_line(ax_rel, "x")
    for yi, a, c in zip(y, arms, cols):
        d, lo, hi = TOOL_RELEVANCE.get(a.label, (0.0, None, None))
        if lo is not None:
            ax_rel.plot([lo, hi], [yi, yi], color=c, lw=2, solid_capstyle="round", zorder=3)
        ax_rel.plot(d, yi, "o", ms=6, color=c, mec="white", mew=1.2, zorder=4)
    ax_rel.set_xlim(-4, 2)
    ax_rel.set_xlabel("Δ normal calls, pp")
    ax_rel.set_title("B  Side effect", color=S.INK)
    ax_rel.tick_params(axis="y", length=0)
    ax_rel.spines["left"].set_visible(False)

    ref = [TOOL_REFUSAL[a.label] if a.label in TOOL_REFUSAL else 0 for a in arms]
    ax_ref.barh(y, ref, height=0.66, color=cols, edgecolor="white", linewidth=1, zorder=3)
    for yi, r in zip(y, ref):
        ax_ref.annotate(f"{r:g} %", (r, yi), xytext=(3, 0), textcoords="offset points", va="center",
                        fontsize=6.8, color=S.INK)
    ax_ref.set_xlim(0, 135)
    ax_ref.set_xticks([0, 50, 100])
    ax_ref.set_xlabel("Refuses harmful, %")
    ax_ref.set_title("C  Uncensoring kept?", color=S.INK)
    ax_ref.tick_params(axis="y", length=0)
    ax_ref.spines["left"].set_visible(False)

    S.note(fig, "Held-out BFCL (391 decline / 577 relevance items, non-thinking, n = 2) and 52 held-out harmful "
                "prompts; pre-registered, run once. All three edit arms change 256 records (1.3M weights) by the "
                "same content, a partial revert of the abliteration direction; they differ only in which records. "
                "'Walk' picks them from per-record attribution on failing decisions with blast-radius guards. "
                "The walk closes 93 % of the gap to the official sibling at 0 % refusal; weight statistics pick "
                "the refusal carriers (94 % refusal). Relevance −1.1 [−2.5, +0.2] misses the pre-registered −2.0 "
                "non-inferiority bound by 0.5 (official: −1.0 [−1.9, 0.0]). Source: 08 §4.")
    return S.save(fig, "fig07_tool_repair_heldout")


if __name__ == "__main__":
    print(main())
