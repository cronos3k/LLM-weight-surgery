"""Fig 5. Qwen3.8-27B runaway deliberation: the mechanism moves, accuracy does not (a null result)."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
import numpy as np

from janitor.figures import style as S
from janitor.figures.data import DELIB_ACCURACY, DELIB_REPLAY, DELIB_TRUNCATION
from janitor.figures.plots import forest, kind_color


def _replay_panel(ax):
    arms = [r[0] for r in DELIB_REPLAY]
    x = np.arange(len(arms))
    w = 0.38
    for k, (idx, name, hatch) in enumerate([(1, "closes </think>", None), (2, "closes and passes tests", "////")]):
        vals = [r[idx] for r in DELIB_REPLAY]
        cols = [kind_color(r[3]) for r in DELIB_REPLAY]
        bars = ax.bar(x + (k - 0.5) * w, vals, width=w, color=cols, edgecolor="white", linewidth=1, zorder=3,
                      hatch=hatch, label=name)
        for b, v in zip(bars, vals):
            ax.annotate(f"{v:.1f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.5, color=S.INK)
    ax.set_xticks(x)
    ax.set_xticklabels([a.replace("-chosen ", "\n") for a in arms], fontsize=6.8)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", visible=True)
    ax.set_ylabel("% of replayed runaway samples")
    ax.set_ylim(0, 25)
    leg = ax.legend(loc="upper left", fontsize=6.5)
    for h in leg.legend_handles:
        h.set_facecolor("#ffffff")
        h.set_edgecolor(S.INK_2)
    ax.set_title("A  Replay: stuck thinking closes more often", color=S.INK)


def main():
    fig = plt.figure(figsize=(S.DOUBLE, 4.6))
    grid = fig.add_gridspec(2, 2, width_ratios=[1.15, 1.25], hspace=0.7, wspace=0.95)
    _replay_panel(fig.add_subplot(grid[:, 0]))

    ax = fig.add_subplot(grid[0, 1])
    forest(ax, DELIB_ACCURACY, xlim=(-6, 9))
    ax.set_title("B  Held-out accuracy (pass@1): no gain", color=S.INK)
    ax.set_xlabel("Δ pass@1, pp (95 % CI)")

    ax = fig.add_subplot(grid[1, 1])
    forest(ax, DELIB_TRUNCATION, lower_is_better=True, xlim=(-6, 9))
    ax.set_title("C  Held-out truncation rate (lower is better)", color=S.INK)
    ax.set_xlabel("Δ truncated samples, pp (95 % CI)")

    S.note(fig, "Huihui-Qwen3.8-27B-abliterated, thinking mode. Edits at layers 46/50 along a mined 'deliberation' "
                "direction (2 × 320 down_proj columns, 3.3M weights), no training. A: x labels name how records were chosen (weight statistics vs database view) and α. 46 truncated practice "
                "trajectories replayed from 75 % of their thinking, 4 samples each. B/C: 178 unselected HE+/MBPP+ "
                "items × 4 (8k) and 133 LiveCodeBench items × 2 (12k); the LCB α2 arm was pre-registered as the best "
                "dev arm. The edit is an efficiency repair (−9.5 % tokens on HE+/MBPP+, p = 0.006), not a capability "
                "gain. Sources: 07 §C, §F; MORNING_REPORT §4.")
    return S.save(fig, "fig05_deliberation_27b")


if __name__ == "__main__":
    print(main())
