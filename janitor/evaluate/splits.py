"""Fixed, disjoint task splits (declared before looking at any failure)."""
from __future__ import annotations

from janitor.evaluate.math_tasks import load_gsm8k, load_math500

SPLITS = {  # disjoint; fixed before looking at any failure
    "practice": ("gsm8k", "train", 0, 400),
    "dev": ("gsm8k", "train", 1000, 1400),
    "heldout": ("gsm8k", "test", 0, 1319),
    "math500": ("math500", None, 0, 500),
}


def items_for(split: str, data_root: str) -> list[dict]:
    src, sp, a, b = SPLITS[split]
    its = load_gsm8k(data_root, sp) if src == "gsm8k" else load_math500(data_root)
    return its[a:b]
