"""Fig 10. Dev selection: gain vs side effect for every arm, and why the blast-radius guard matters."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from janitor.figures import style as S
from janitor.figures.data import TOOL_DEV_FRONTIER, TOOL_DEV_SELECTED

FAMILIES = {
    "walk": ("Walk-chosen records (ours)", S.OURS, "o"),
    "noguard": ("Walk without blast-radius guard", S.OURS, "o"),
    "bias": ("Logit bias on <tool_call> (no weight change)", S.ALT, "D"),
    "wstat": ("Weight-statistics records", S.REF, "s"),
    "control": ("Random records / global dial", S.BASE, "o"),
}
XLIM = (-4.0, 2.6)
# Label placement (points offset, alignment); unlisted points are not labelled.
LABELS = {
    "walk:256": ((-7, 5), "right"),
    "walk:1024": ((-7, 4), "right"),
    "walk:256 β2": ((7, -2), "left"),
    "bias −1": ((-7, -2), "right"),
    "bias −2": ((-7, -2), "right"),
    "bias −3": ((-7, -2), "right"),
    "wstat:1024": ((7, -3), "left"),
}
LABEL_TEXT = {"wstat:1024": "wstat:256 / 1024\n(refusal 92 / 98 %)"}


def main():
    fig, ax = plt.subplots(figsize=(S.DOUBLE * 0.75, 3.4))
    ax.grid(axis="y", visible=True)
    S.zero_line(ax, "x")
    S.zero_line(ax, "y")
    off_scale = []
    for name, dec, rel, refusal, fam in TOOL_DEV_FRONTIER:
        _, color, marker = FAMILIES[fam]
        if rel < XLIM[0]:
            off_scale.append((name, dec, rel, refusal, fam))
            ax.plot(XLIM[0], dec, "<", ms=6, color=color, zorder=4, clip_on=False)
            continue
        ax.plot(rel, dec, marker, ms=6.5, color=color, mec="white", mew=1.1, zorder=4)
        if name in LABELS:
            (dx, dy), ha = LABELS[name]
            ax.annotate(LABEL_TEXT.get(name, name), (rel, dec), xytext=(dx, dy), textcoords="offset points",
                        fontsize=6.3, color=S.INK_2, ha=ha, va="center")
    for fam in ("walk", "bias"):
        line = sorted([r for r in TOOL_DEV_FRONTIER if r[4] == fam and "β2" not in r[0]], key=lambda r: r[1])
        ax.plot([r[2] for r in line], [r[1] for r in line], color=FAMILIES[fam][1], lw=1, alpha=0.5, zorder=2)

    sel = next(r for r in TOOL_DEV_FRONTIER if r[0] == TOOL_DEV_SELECTED)
    ax.plot(sel[2], sel[1], "o", ms=12, mfc="none", mec=S.INK, mew=1, zorder=5)

    lines = [f"Off scale to the left (relevance < {XLIM[0]:.0f}):"]
    for name, dec, rel, refusal, fam in off_scale:
        extra = f", refusal {refusal:g} %" if fam == "noguard" else ""
        tag = "walk, no guard:1024" if fam == "noguard" else name
        lines.append(f"  {tag}: relevance {rel:+.1f}, decline {dec:+.1f}{extra}")
    ax.text(XLIM[0] + 0.12, 31, "\n".join(lines).replace("-", "−").replace("−radius", "-radius"),
            fontsize=6.2, color=S.INK_2, va="top", linespacing=1.35)

    ax.set_xlim(*XLIM)
    ax.set_ylim(-3, 32)
    ax.set_xlabel("Δ normal tool calls (relevance), pp   (← worse)")
    ax.set_ylabel("Δ decline, pp   (better ↑)")
    ax.set_title("Dev: gain against side effect (circled = arm taken to held-out)", color=S.INK)
    handles = [Line2D([], [], marker=FAMILIES[f][2], ls="", color=FAMILIES[f][1], mec="white", ms=6.5,
                      label=FAMILIES[f][0]) for f in ("walk", "bias", "wstat", "control")]
    ax.legend(handles=handles, loc="lower left", fontsize=6.3)
    S.note(fig, "BFCL dev, non-thinking, n = 2 (387 decline, 602 relevance items). Walk arms: 256 / 1024 / 4096 records "
                "at β = 1 (line) and β = 2. Selection used dev only; held-out was run once (Fig. 7). The walk without "
                "its blast-radius guard terms restores 100 % refusal and breaks normal tool calling. Weight-statistics "
                "arms buy little decline and restore refusal. Source: 08 §3.", width=110)
    return S.save(fig, "fig10_tool_dev_frontier")


if __name__ == "__main__":
    print(main())
