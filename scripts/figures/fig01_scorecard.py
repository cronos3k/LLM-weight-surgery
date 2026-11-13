"""Fig 1. Scorecard: every held-out effect of the weight edits, including the nulls."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt

from janitor.figures import style as S
from janitor.figures.data import SCORECARD
from janitor.figures.plots import forest


def main():
    groups = []
    for e in SCORECARD:
        if e.group not in groups:
            groups.append(e.group)
    heights = [sum(e.group == g for e in SCORECARD) for g in groups]
    fig, axes = plt.subplots(len(groups), 1, figsize=(S.DOUBLE, 0.42 * len(SCORECARD) + 1.3),
                             sharex=True, gridspec_kw={"height_ratios": heights, "hspace": 0.55})
    for ax, g in zip(axes, groups):
        rows = [e for e in SCORECARD if e.group == g]
        labeled = [e.__class__(e.label.strip() + (f"  ({e.note})" if e.note else ""), e.delta, e.lo, e.hi)
                   for e in rows]
        forest(ax, labeled, xlim=(-6, 44))
        ax.set_title(g, color=S.INK, pad=4)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        if ax is not axes[-1]:
            ax.set_xlabel("")
    axes[-1].set_xlabel("Held-out change vs unedited model, percentage points (95 % paired CI)")
    fig.suptitle("Weight surgery without training: held-out effects", x=0.01, ha="left",
                 fontsize=10, fontweight="bold", y=1.0)
    S.note(fig, "Blue: CI excludes 0 (gain). Grey: not significant. No gradient training in any arm. "
                "Sources: MORNING_REPORT §1/§4, 07 §F, 08 §4/§6.")
    return S.save(fig, "fig01_scorecard")


if __name__ == "__main__":
    print(main())
