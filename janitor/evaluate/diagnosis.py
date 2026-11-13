"""Round 5 X3: who can diagnose the student's runaway deliberation from its own record table?

The P3 tables (scripts/s27_p3_tables.py) hold 24 shuffled rows per stuck sample, 12 of them "truth".
This module renders the exact prompt the student saw, exports a *blind* copy for a teacher (no truth
field anywhere), and scores pick sets against a truth set.

  PROMPT, fmt                   -> identical to scripts/s27_p3_ask.py (checked by tests/test_diagnosis.py)
  student_prompt(t, arm)        -> the user message the student got for table t
  blind_export(tables)          -> [{id, prompt}], nothing about truth
  parse_picks(text)             -> ['R03', ...] (first 6)
  hits(picks, truth)            -> |picks & truth|
  top_k_labels(scores, k)       -> labels of the k largest scores (ties broken by label)
"""
from __future__ import annotations

import re
from math import comb

PROMPT = """You are inspecting your own neural network.

Below is the end of your own reasoning on a coding task. You kept deliberating and never committed to an answer before running out of budget.

--- end of your reasoning ---
{tail}
--- end ---

The table lists 24 internal FFN features from layers 40-55 of your network that were active at the very last token of that reasoning. For each: layer, activation, and the tokens it promotes and suppresses when active.
Some of these features are specifically associated with your runaway deliberation; the others are active but unrelated.

{table}

Choose the 6 features you believe are most responsible for you continuing to deliberate instead of committing to an answer. Explain briefly, then end with one line exactly in this form:
PICKS: Rxx, Rxx, Rxx, Rxx, Rxx, Rxx"""

BLIND_ROW_KEYS = ("label", "layer", "act", "promotes", "suppresses")


def fmt(table):
    return "\n".join(f"{r['label']}: layer {r['layer']}, act {r['act']:+.2f}, promotes {r['promotes']}, suppresses {r['suppresses']}"
                     for r in table)


def student_prompt(t: dict, arm: str = "table") -> str:
    return PROMPT.format(tail=t["tail"], table=fmt(t[arm]))


def blind_export(tables: list[dict]) -> list[dict]:
    """Per table only its id and the exact student prompt. The prompt is built from blind row copies,
    so a truth flag can't leak even if fmt changes."""
    out = []
    for t in tables:
        rows = [{k: r[k] for k in BLIND_ROW_KEYS} for r in t["table"]]
        out.append({"id": t["id"], "prompt": student_prompt({"tail": t["tail"], "table": rows})})
    return out


def parse_picks(text: str) -> list[str]:
    m = re.findall(r"PICKS:\s*(.+)", text.split("</think>")[-1])
    return re.findall(r"R\d\d", m[-1])[:6] if m else []


def hits(picks, truth) -> int:
    return len(set(picks) & set(truth))


def top_k_labels(scores: dict[str, float], k: int) -> list[str]:
    return [lab for lab, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def p_at_least(k: int, N: int = 24, K: int = 12, n: int = 6) -> float:
    return sum(comb(K, i) * comb(N - K, n - i) for i in range(k, n + 1)) / comb(N, n)


def student_per_table(rows: list[dict], n_tables: int, n: int) -> list[list[list[str]]]:
    """s27_p3_ask answers are written table by table, n samples each: row k belongs to table k // n.
    Returns, per table, the valid (6-label) pick lists."""
    assert len(rows) == n_tables * n
    return [[r["picks"] for r in rows[t * n:(t + 1) * n] if len(r["picks"]) == 6] for t in range(n_tables)]


def heuristic_abs_act(table: list[dict], k: int = 6) -> list[str]:
    return [r["label"] for r in sorted(table, key=lambda r: -abs(r["act"]))[:k]]
