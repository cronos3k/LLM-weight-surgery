"""Repetition / loop detection on generated text (token-free, char n-gram based)."""
from __future__ import annotations


def tail_repetition(text: str, window: int = 2000, n: int = 40) -> float:
    """Fraction of n-char shingles in the last `window` chars that occur more than once.
    ~0 for normal prose, close to 1 for a degenerate loop."""
    t = text[-window:]
    if len(t) < 2 * n:
        return 0.0
    sh = [t[i:i + n] for i in range(0, len(t) - n, 7)]
    seen: dict[str, int] = {}
    for s in sh:
        seen[s] = seen.get(s, 0) + 1
    rep = sum(c for c in seen.values() if c > 1)
    return rep / len(sh)


def is_loop(text: str, finish: str, thresh: float = 0.5) -> bool:
    return finish == "length" and tail_repetition(text) >= thresh


def loop_onset(text: str, n: int = 40, step: int = 200, thresh: float = 0.5) -> int | None:
    """Approximate char offset where the repetitive regime starts (first window above thresh)."""
    for start in range(0, max(1, len(text) - 1000), step):
        if tail_repetition(text[start:start + 1000], window=1000, n=n) >= thresh:
            return start
    return None
