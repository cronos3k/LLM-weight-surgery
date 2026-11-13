"""Fig 11. Awake surgery: replay, walk the remaining failures on the patched model, patch, re-verify (exploratory)."""
import _bootstrap  # noqa: F401
import matplotlib.pyplot as plt

from janitor.figures import style as S
from janitor.figures.data import AWAKE_ROUNDS


def main():
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(S.DOUBLE * 0.8, 2.4), gridspec_kw={"wspace": 0.4})
    acc = [r for r in AWAKE_ROUNDS if r[5]]
    rej = [r for r in AWAKE_ROUNDS if not r[5]]
    ax.plot([r[0] for r in acc], [r[1] for r in acc], color=S.OURS, lw=2, zorder=3)
    ax.plot([r[0] for r in acc], [r[1] for r in acc], "o", color=S.OURS, ms=6.5, mec="white", mew=1.2,
            zorder=4, label="accepted")
    ax.plot([acc[-1][0], rej[0][0]], [acc[-1][1], rej[0][1]], color=S.BASE, lw=1.4, ls=(0, (3, 2)), zorder=2)
    ax.plot([r[0] for r in rej], [r[1] for r in rej], "X", color=S.ALT, ms=7, zorder=4,
            label="rejected by relevance guard")
    for r in AWAKE_ROUNDS:
        ax.annotate(f"{r[1]:.1f}", (r[0], r[1]), xytext=(0, 6), textcoords="offset points", ha="center",
                    fontsize=6.6, color=S.INK)
    ax.set_xticks([r[0] for r in AWAKE_ROUNDS])
    ax.set_xlabel("Surgery round (+128 records each)")
    ax.set_ylabel("Practice decline failures, % (replay)")
    ax.set_ylim(10, 28)
    ax.grid(axis="y", visible=True)
    ax.legend(loc="lower left", fontsize=6.4)
    ax.set_title("A  Failures fall every round", color=S.INK)

    rounds = [r[0] for r in acc]
    ax2.plot(rounds, [r[3] for r in acc], "o-", color=S.OURS, ms=6.5, mec="white", mew=1.2, lw=2,
             label="decline Δ")
    ax2.plot(rounds, [r[4] for r in acc], "s-", color=S.BASE_DARK, ms=6, mec="white", mew=1.2, lw=1.4,
             label="relevance Δ")
    for r in acc:
        ax2.annotate(f"{r[3]:+.1f}", (r[0], r[3]), xytext=(0, 6), textcoords="offset points", ha="center",
                     fontsize=6.6, color=S.INK)
    S.zero_line(ax2, "y")
    ax2.set_xticks(rounds)
    ax2.set_xlabel("Surgery round")
    ax2.set_ylabel("Dev Δ vs base, pp")
    ax2.set_ylim(-2, 10)
    ax2.grid(axis="y", visible=True)
    ax2.legend(loc="upper left", fontsize=6.4)
    ax2.set_title("B  Dev gain grows, side effect stays flat", color=S.INK)
    S.note(fig, "Exploratory. Each round replays all practice items on the current student, walks the remaining "
                "failures on the patched model, adds 128 records (β = 1, λ_rel = 4), verifies by exact replay, and "
                "accepts or rolls back. Round 3 was rolled back (replay relevance −2.5 > tolerance 2). The round-2 "
                "patch also transfers to thinking mode: +4.9 [+1.8, +7.7] held-out, relevance +1.0. Source: 08 §5, §6.",
           width=120)
    return S.save(fig, "fig11_awake_iterations")


if __name__ == "__main__":
    print(main())
