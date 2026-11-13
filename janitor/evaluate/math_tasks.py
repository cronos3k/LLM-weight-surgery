"""GSM8K / MATH answer extraction and scoring."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

MATH_INSTR = "Please reason step by step, and put your final answer within \\boxed{}."


def load_gsm8k(root: str, split: str) -> list[dict]:
    df = pd.read_parquet(Path(root) / "gsm8k" / "main" / f"{split}-00000-of-00001.parquet")
    return [{"id": f"gsm8k-{split}-{i}", "question": r.question, "answer": r.answer.split("####")[-1].strip()}
            for i, r in enumerate(df.itertuples())]


def load_math500(root: str) -> list[dict]:
    p = Path(root) / "MATH-500" / "test.jsonl"
    df = pd.read_json(p, lines=True)
    return [{"id": f"math500-{r.unique_id}", "question": r.problem, "answer": str(r.answer)} for r in df.itertuples()]


def last_boxed(text: str) -> str | None:
    i = text.rfind("\\boxed")
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth, k = 0, j
    while k < len(text):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
        k += 1
    return None


def strip_thinking(text: str) -> str:
    return text.split("</think>")[-1] if "</think>" in text else text


def _norm(s: str) -> str:
    s = s.strip().replace("\\!", "").replace("$", "").replace("\\,", "").replace(" ", "")
    s = re.sub(r"\\text\{(.*?)\}", r"\1", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("^\\circ", "").replace("^{\\circ}", "")
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.rstrip(".")
    if re.fullmatch(r"-?[\d,]+(\.\d+)?", s):
        s = s.replace(",", "")
        try:
            f = float(s)
            s = str(int(f)) if f == int(f) else str(f)
        except (ValueError, OverflowError):
            pass
    return s


def extract(text: str) -> str | None:
    """Final answer from the *answer* part (after </think>), boxed first, then last number."""
    t = strip_thinking(text)
    b = last_boxed(t)
    if b is not None:
        return b
    nums = re.findall(r"-?\d[\d,]*(?:\.\d+)?", t)
    return nums[-1] if nums else None


def is_correct(text: str, gold: str) -> bool:
    if "</think>" not in text and "<think>" in text:
        pass  # thinking never closed; still try
    pred = extract(text)
    return pred is not None and _norm(pred) == _norm(gold)
