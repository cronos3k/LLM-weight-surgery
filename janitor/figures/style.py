"""Shared look for all EOW paper figures.

One place for palette, typography, axis styling and the save helper, so every
figure script only describes *what* it plots.

Colour roles (fixed, never cycled):
    OURS      the weight edit we propose (blue)
    ALT       the strongest non-edit / comparison arm (orange)
    REF       the reference model, e.g. the official sibling (aqua)
    BASE      the unedited model and null controls (neutral grey)
"""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

# --- palette (validated categorical order: blue, orange, aqua) -------------
OURS = "#2a78d6"
OURS_LIGHT = "#86b6ef"
ALT = "#eb6834"
REF = "#1baf7a"
BASE = "#9c9a92"
BASE_DARK = "#52514e"
INK = "#0b0b0b"
INK_2 = "#52514e"
INK_3 = "#8a8983"
GRID = "#e4e3df"
SURFACE = "#ffffff"

# Paper column widths (inches): single column and full width.
SINGLE = 3.5
DOUBLE = 7.2

REPO_ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = REPO_ROOT / "results" / "figures"


def apply() -> None:
    """Set matplotlib rcParams for all figures."""
    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.labelsize": 8,
        "axes.labelcolor": INK_2,
        "axes.edgecolor": INK_3,
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "x",
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "xtick.color": INK_3,
        "ytick.color": INK_3,
        "xtick.labelcolor": INK_2,
        "ytick.labelcolor": INK_2,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "legend.fontsize": 7.5,
        "legend.frameon": False,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "errorbar.capsize": 0,
    })


def ci_color(lo: float, hi: float, positive=OURS, negative=ALT) -> str:
    """Colour an effect by whether its CI excludes zero (and in which direction)."""
    if lo > 0:
        return positive
    if hi < 0:
        return negative
    return BASE


def zero_line(ax, axis: str = "x") -> None:
    """Draw the no-effect reference line."""
    if axis == "x":
        ax.axvline(0, color=INK_3, lw=0.8, zorder=1)
    else:
        ax.axhline(0, color=INK_3, lw=0.8, zorder=1)


def note(fig, text: str, width: int = 150) -> None:
    """Attach a small source/footnote; `save` places it just below all axes and labels."""
    import textwrap
    fig._eow_note = textwrap.fill(text, width)


def _place_note(fig, gap_in: float = 0.12) -> None:
    text = getattr(fig, "_eow_note", None)
    if not text:
        return
    renderer = fig.canvas.get_renderer()
    boxes = [a.get_tightbbox(renderer) for a in fig.axes]
    boxes += [l.get_window_extent(renderer) for l in fig.legends]
    y0_px = min(b.y0 for b in boxes if b is not None)
    x0_px = min(b.x0 for b in boxes if b is not None)
    y = (y0_px - gap_in * fig.dpi) / (fig.get_figheight() * fig.dpi)
    x = max(x0_px / (fig.get_figwidth() * fig.dpi), 0.0)
    fig.text(x, y, text, ha="left", va="top", fontsize=6.5, color=INK_3, linespacing=1.3)


def save(fig, name: str) -> list[Path]:
    """Write <name>.pdf (vector, for the paper) and <name>.png (preview)."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    _place_note(fig)
    out = []
    for ext in ("pdf", "png"):
        path = FIG_DIR / f"{name}.{ext}"
        fig.savefig(path, bbox_inches="tight", pad_inches=0.04)
        out.append(path)
    plt.close(fig)
    return out
