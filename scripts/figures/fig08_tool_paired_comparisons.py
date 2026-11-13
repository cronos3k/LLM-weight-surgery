"""Fig 8. With walks vs without: paired held-out comparisons of the walk patch against every alternative."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt

from janitor.figures import style as S
from janitor.figures.data import TOOL_PAIRED
from janitor.figures.plots import forest


def main():
    fig, ax = plt.subplots(figsize=(S.DOUBLE * 0.8, 2.2))
    forest(ax, TOOL_PAIRED, xlim=(-5, 20))
    ax.set_ylim(-0.6, len(TOOL_PAIRED) - 0.4)
    ax.set_xlabel("Walk patch minus alternative, BFCL decline, pp (paired 95 % CI)")
    ax.set_title("Walking the failing decision beats every same-budget choice and matches the sibling", color=S.INK)
    S.note(fig, "Positive = walk better. Held-out, non-thinking, n = 2, except the logit-bias row (thinking mode, n = 1, "
                "where the walk patch was never mined). Against the official Qwen3.8-27B the difference is not "
                "significant, i.e. the repair reaches the sibling. Source: 08 §4, §6.", width=120)
    return S.save(fig, "fig08_tool_paired_comparisons")


if __name__ == "__main__":
    print(main())
