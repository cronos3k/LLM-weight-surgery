"""Fig 2. Qwen3.5-0.8B: the loop-direction edit on held-out math, against the best sampling setting."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt

from janitor.figures import style as S
from janitor.figures.data import S0_HELDOUT, S0_VS_SAMPLING
from janitor.figures.plots import forest, kind_color, value_bars

SHORT = {"Best sampling\n(rep. penalty 1.1)": "Best\nsampling"}


def _delta_line(arm) -> str:
    return "" if arm.delta is None else f"+{arm.delta:.1f}"


def main():
    panels = list(S0_HELDOUT.items())
    fig = plt.figure(figsize=(S.DOUBLE, 4.3))
    grid = fig.add_gridspec(2, len(panels), height_ratios=[2.4, 1], hspace=0.75, wspace=0.18,
                            width_ratios=[len(a) for _, a in panels])
    axes = [fig.add_subplot(grid[0, i]) for i in range(len(panels))]
    for i, (ax, (title, arms)) in enumerate(zip(axes, panels)):
        labels = [SHORT.get(a.label, a.label).replace("Edit ", "") + ("*" if a.extra == "exploratory" else "")
                  for a in arms]
        value_bars(ax, labels, [a.value for a in arms], [kind_color(a.kind) for a in arms],
                   top_labels=[_delta_line(a) for a in arms], ymax=68)
        ax.set_title(title, color=S.INK)
        if i:
            ax.set_yticklabels([])
    axes[0].set_ylabel("Held-out accuracy, %")

    ax = fig.add_subplot(grid[1, :])
    forest(ax, S0_VS_SAMPLING, xlim=(-2, 22))
    ax.set_title("GSM8K held-out: edit minus best sampling setting (paired)", color=S.INK)
    ax.set_ylim(-0.6, 1.6)

    S.note(fig, "Grey: base. Orange: best sampling baseline (repetition penalty 1.1 + presence 1.5). "
                "Blue: weight edit W ← W − α·u(mask⊙uᵀW) on 64 down_proj columns in layers 15/19 "
                "(131k weights), no training. Second line on bars = Δ vs base in pp; 95 % paired CIs for the "
                "pre-registered arms are in Fig. 1. *exploratory. Sampling recovers about two thirds of the "
                "gain; the edit still wins by 10 to 13 points. Source: MORNING_REPORT §1, §3.")
    return S.save(fig, "fig02_small_model_heldout")


if __name__ == "__main__":
    print(main())
