"""Fact probes for round 5 X1 (Gemma 3 4B): LRE factual relations + the round-3 sub-national capitals.

Metric (as round 3): greedy first token of the answer matches the object if its normalised text has >= 2
characters and either the object starts with it or it starts with the object.
Split: by subject hash, practice 40 % / held-out 60 % (keyed on relation + subject).
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

CAPITAL_TEMPLATES = ["The capital of {x} is", "{x}'s capital city is", "Q: What is the capital of {x}?\nA:"]


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c)).strip()


def first_token_correct(pred: str, obj: str) -> bool:
    t, o = norm(pred), norm(obj)
    return len(t) >= 2 and (o.startswith(t) or t.startswith(o))


def split_of_fact(relation: str, subject: str, practice: float = 0.4) -> str:
    h = int(hashlib.sha256(f"janitor-r5x1:{relation}:{subject}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "practice" if h < practice else "heldout"


def load_lre(root: str, relation: str) -> dict:
    """{'relation', 'templates', 'facts': [(subject, object)]}, duplicate subjects dropped (first kept)."""
    d = json.loads((Path(root) / "lre" / f"{relation}.json").read_text())
    seen, facts = set(), []
    for s in d["samples"]:
        if s["subject"] not in seen:
            seen.add(s["subject"])
            facts.append((s["subject"], s["object"]))
    return {"relation": relation, "templates": d["prompt_templates"], "facts": facts}


def load_capitals(path: str) -> list[tuple[str, str, str]]:
    """Round-3 states file -> [(entity, query subject 'the Indian state of X', capital)]."""
    return [(x, f"{g} {x}", y) for g, grp in json.loads(Path(path).read_text()).items() for x, y in grp.items()]
