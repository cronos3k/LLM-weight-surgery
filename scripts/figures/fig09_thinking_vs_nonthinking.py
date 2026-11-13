"""Fig 9. Weight edit vs decoding-time logit bias: they tie when the model answers directly, separate when it thinks."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
import numpy as np

from janitor.figures import style as S
from janitor.figures.data import TOOL_GAP_CLOSED, TOOL_MODES

ARM_COLORS = {"Walk 256 (ours)": S.OURS, "Logit bias −2": S.ALT, "Official Qwen3.8-27B": S.REF}


def main():
    modes = list(TOOL_MODES)
    arms = list(ARM_COLORS)
    fig, ax = plt.subplots(figsize=(S.SINGLE * 1.5, 2.8))
    x = np.arange(len(modes))
    w = 0.26
    for k, arm in enumerate(arms):
        for xi, mode in zip(x, modes):
            d, lo, hi = TOOL_MODES[mode][arm]
            xx = xi + (k - 1) * w
            ax.bar(xx, d, width=w * 0.92, color=ARM_COLORS[arm], edgecolor="white", linewidth=1, zorder=3,
                   label=arm if xi == 0 else None)
            ax.plot([xx, xx], [lo, hi], color=S.INK_2, lw=1, zorder=4)
            ax.annotate(f"{d:+.1f}", (xx, hi), xytext=(0, 2), textcoords="offset points", ha="center",
                        va="bottom", fontsize=6.6, color=S.INK)
    for xi, mode in zip(x, modes):
        ax.annotate(f"walk closes {TOOL_GAP_CLOSED[mode]} % of gap", (xi, -3.6), ha="center", fontsize=6.6,
                    color=S.INK_2, style="italic")
    S.zero_line(ax, "y")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{m} mode" for m in modes])
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", visible=True)
    ax.set_ylim(-4.5, 24)
    ax.set_ylabel("Δ decline vs unedited, pp (95 % CI)")
    ax.set_title("The edit changes the decision, not just the first token", color=S.INK)
    ax.legend(loc="upper center", ncol=3, fontsize=6.3, columnspacing=1.0, handlelength=1.2)
    S.note(fig, "Held-out BFCL. The walk patch was mined only on non-thinking decision tokens and applied unchanged in "
                "thinking mode (n = 1, 4k). Each arm vs its own engine's base. Walk vs bias in thinking mode: "
                "+5.1 [+2.3, +8.2]. Source: 08 §4, §6.", width=85)
    return S.save(fig, "fig09_thinking_vs_nonthinking")


if __name__ == "__main__":
    print(main())
