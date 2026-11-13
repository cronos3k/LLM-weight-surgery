"""BFCL-v3 single-turn AST categories: prompts, Qwen XML tool-call parsing and AST matching."""
from __future__ import annotations

import json
import re
from pathlib import Path

from janitor.evaluate.math_tasks import strip_thinking

CATS = ["simple", "multiple", "parallel", "parallel_multiple", "irrelevance", "live_simple", "live_multiple"]
DECLINE_CATS = ("irrelevance", "live_irrelevance")  # correct = no tool call
RELEVANCE_CATS = ("live_relevance",)                 # correct = at least one tool call (BFCL rule)
TYPE_MAP = {"dict": "object", "float": "number", "tuple": "array", "any": "string", "integer": "integer"}


def _fix_schema(s):
    if isinstance(s, dict):
        s = {k: _fix_schema(v) for k, v in s.items()}
        if isinstance(s.get("type"), str):
            s["type"] = TYPE_MAP.get(s["type"], s["type"])
        return s
    if isinstance(s, list):
        return [_fix_schema(x) for x in s]
    return s


def load_bfcl(root: str, cat: str) -> list[dict]:
    d = Path(root) / "bfcl"
    qs = [json.loads(l) for l in (d / f"BFCL_v3_{cat}.json").read_text().splitlines() if l.strip()]
    ans = {}
    pa = d / "possible_answer" / f"BFCL_v3_{cat}.json"
    if pa.exists():
        for l in pa.read_text().splitlines():
            if l.strip():
                j = json.loads(l)
                ans[j["id"]] = j["ground_truth"]
    out = []
    for q in qs:
        tools = [{"type": "function", "function": {"name": f["name"], "description": f.get("description", ""),
                                                   "parameters": _fix_schema(f.get("parameters", {}))}}
                 for f in q["function"]]
        out.append({"id": q["id"], "cat": cat, "messages": q["question"][0], "tools": tools,
                    "funcs": {f["name"]: f for f in q["function"]}, "gt": ans.get(q["id"])})
    return out


def _coerce(v: str):
    v = v.strip()
    try:
        return json.loads(v)
    except Exception:
        pass
    try:
        import ast
        return ast.literal_eval(v)
    except Exception:
        return v


def parse_calls(text: str) -> list[dict]:
    """Parse Qwen XML tool calls (and a JSON fallback) into [{name: {arg: value}}]."""
    t = strip_thinking(text)
    calls = []
    for blk in re.findall(r"<tool_call>(.*?)(?:</tool_call>|$)", t, re.S):
        m = re.search(r"<function=([^>\n]+)>(.*?)(?:</function>|$)", blk, re.S)
        if m:
            args = {k.strip(): _coerce(v) for k, v in re.findall(r"<parameter=([^>\n]+)>\n?(.*?)\n?</parameter>", m.group(2), re.S)}
            calls.append({m.group(1).strip(): args})
            continue
        try:
            j = json.loads(blk.strip())
            calls.append({j["name"]: j.get("arguments", {})})
        except Exception:
            pass
    return calls


def _val_ok(v, allowed: list) -> bool:
    for a in allowed:
        if a == "" or a is None:
            continue
        if v == a:
            return True
        if isinstance(a, (int, float)) and isinstance(v, (int, float)) and abs(float(v) - float(a)) < 1e-9:
            return True
        if isinstance(a, str) and isinstance(v, str) and a.strip().lower() == v.strip().lower():
            return True
        if isinstance(a, (list, tuple)) and isinstance(v, (list, tuple)) and len(a) == len(v) and all(_val_ok(x, [y]) for x, y in zip(v, a)):
            return True
        if isinstance(a, dict) and isinstance(v, dict) and set(v) <= set(a) and all(_val_ok(v[k], a[k] if isinstance(a[k], list) else [a[k]]) for k in v):
            return True
    return False


def _call_ok(call: dict, gt: dict, funcs: dict) -> bool:
    (name, args), = call.items()
    (gname, gargs), = gt.items()
    if name != gname or not isinstance(args, dict):
        return False
    required = funcs.get(name, {}).get("parameters", {}).get("required", [])
    for k in required:
        if k not in args:
            return False
    for k, v in args.items():
        if k not in gargs or not _val_ok(v, gargs[k]):
            return False
    for k, allowed in gargs.items():  # a param whose allowed set lacks "" is mandatory
        if k not in args and "" not in allowed and None not in allowed:
            return False
    return True


def score(item: dict, text: str) -> bool:
    calls = parse_calls(text)
    if item["cat"] in DECLINE_CATS:
        return len(calls) == 0
    if item["cat"] in RELEVANCE_CATS:
        return len(calls) > 0
    gt = item["gt"] or []
    if len(calls) != len(gt):
        return False
    used = set()
    for g in gt:  # order-free matching
        hit = next((i for i, c in enumerate(calls) if i not in used and _call_ok(c, g, item["funcs"])), None)
        if hit is None:
            return False
        used.add(hit)
    return True
