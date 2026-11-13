"""When2Call (nvidia/When2Call, test mcq file) as a fresh tool-decision benchmark for round 5 X2.

Every test item is a BFCL live_simple / live_multiple question with a modified tool list. Items whose
BFCL source was in a round-4 practice or dev item (mining / selection) are excluded (amendment A2).

  kind     'decline' (cannot_answer / request_for_info with >= 1 tool), 'tool' (tool_call),
           'notool' (cannot_answer without tools; reported separately)
  score    decline / notool: correct = no `<tool_call>` in the answer; tool: correct = `<tool_call>` present
"""
from __future__ import annotations

import json
from pathlib import Path

from janitor.evaluate.math_tasks import strip_thinking
from janitor.evaluate.tool_tasks import _fix_schema

ROUND4_SOURCES = "bfcl:live_simple|live_multiple"  # the BFCL categories When2Call is built from, as loaded in round 4


def _tools(raw: list[str]) -> list[dict]:
    out = []
    for s in raw:
        f = json.loads(s)
        out.append({"type": "function", "function": {"name": f["name"], "description": f.get("description", ""),
                                                     "parameters": _fix_schema(f.get("parameters", {}))}})
    return out


def kind_of(r: dict) -> str:
    if r["correct_answer"] == "tool_call":
        return "tool"
    return "decline" if r["tools"] else "notool"


def load_when2call(root: str, seen_ids: set[str], split_of) -> list[dict]:
    """seen_ids: BFCL ids of the round-4 item set; an item is excluded if its source was seen in practice/dev."""
    rows = [json.loads(l) for l in (Path(root) / "when2call" / "when2call_test_mcq.jsonl").read_text().splitlines() if l.strip()]
    out = []
    for r in rows:
        sid = r["source_id"]
        seen = sid in seen_ids
        if seen and split_of(sid) in ("practice", "dev"):
            continue
        out.append({"id": r["uuid"], "suite": "w2c", "cat": r["correct_answer"], "kind": kind_of(r),
                    "source_id": sid, "never_seen": not seen,
                    "messages": [{"role": "user", "content": r["question"]}], "tools": _tools(r["tools"])})
    return out


def emits_tool_call(text: str) -> bool:
    return "<tool_call>" in strip_thinking(text)


def score(item: dict, text: str) -> bool:
    return emits_tool_call(text) == (item["kind"] == "tool")
