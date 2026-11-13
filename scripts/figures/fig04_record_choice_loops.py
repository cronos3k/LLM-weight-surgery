"""Fig 4. Qwen3.5-0.8B replay debugger: which records to edit, and how (DELETE vs UPDATE)."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

from janitor.figures import style as S
from janitor.figures.data import RELOOP, RELOOP_RANGES

FAMILIES = {
    "control": ("Controls", S.BASE),
    "delete": ("DELETE / FLIP records (remove the 'bad facts')", S.ALT),
    "update_w": ("UPDATE along loop direction, records chosen by weight statistics", S.OURS_LIGHT),
    "update_db": ("UPDATE along loop direction, records chosen by the database view", S.OURS),
}


def _weights(n: int) -> str:
    return "0" if n == 0 else f"{n // 1000}k"


def main():
    rows = RELOOP
    y = np.arange(len(rows))[::-1]
    fig, ax = plt.subplots(figsize=(S.DOUBLE, 3.6))
    base = rows[0][1]
    ax.axvline(base, color=S.INK_3, lw=0.8, ls=(0, (3, 2)), zorder=1)
    for yi, (label, val, fam, n, nll) in zip(y, rows):
        ax.barh(yi, val, height=0.68, color=FAMILIES[fam][1], edgecolor="white", linewidth=1, zorder=3)
        if label in RELOOP_RANGES:
            lo, hi = RELOOP_RANGES[label]
            ax.plot([lo, hi], [yi, yi], color=S.INK_2, lw=1.2, zorder=4)
        extra = f"{_weights(n)} weights" + (f", ΔNLL +{nll:.3f}" if nll is not None else "")
        x_lab = max(val, RELOOP_RANGES.get(label, (0, 0))[1])
        ax.annotate(f"{val:.1f} %   ({extra})", (x_lab, yi), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=6.8, color=S.INK_2)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0, 95)
    ax.set_xlabel("Re-loop rate after replay to the loop-onset token, % (lower is better)")
    ax.set_title("Deleting records does not cure loops; updating the right records does", color=S.INK)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in FAMILIES.values()], loc="upper left",
              bbox_to_anchor=(0, -0.13), ncol=2, fontsize=6.8, handlelength=1.2)
    S.note(fig, "142 looped practice trajectories, replayed to the exact loop-onset token, 768 greedy tokens per arm. "
                "Dashed line: base. 'Weight-chosen α6' was reported as 44–47 % (bar = midpoint, line = range). "
                "At equal α and weight count the database-chosen records re-loop 26.8 % vs 40.1 % and cost less "
                "generic text (+0.046 vs +0.058 nats). On dev accuracy at 8k the two selections tie. "
                "Source: 07_database_surgery §B.")
    return S.save(fig, "fig04_record_choice_loops")


if __name__ == "__main__":
    print(main())
