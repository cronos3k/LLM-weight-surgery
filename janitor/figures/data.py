"""Measured numbers behind the paper figures, transcribed from the result reports.

Every value cites its source table. Nothing here is computed or re-estimated;
if a report is corrected, correct it here and re-run `scripts/figures/make_all.py`.

Sources (all under results/):
    MR  = MORNING_REPORT.md            (overnight run, 3-4 Nov)
    R07 = 07_database_surgery.md       (database view, 4-5 Nov)
    R08 = 08_tool_relevance_surgery.md (round 4, tool relevance, 6 Nov)

Effects are percentage points (pp) with paired 95 % CIs unless noted.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Effect:
    label: str
    delta: float
    lo: float
    hi: float
    group: str = ""
    note: str = ""


@dataclass(frozen=True)
class Arm:
    label: str
    value: float
    delta: Optional[float] = None
    lo: Optional[float] = None
    hi: Optional[float] = None
    kind: str = "base"  # base | ours | alt | ref | control
    extra: str = ""


# ---------------------------------------------------------------------------
# Fig 1: project scorecard, every pre-registered or held-out headline effect.
# Higher is better for all rows (truncation is reported elsewhere).
# ---------------------------------------------------------------------------
SCORECARD = [
    # MR §1 (0.8B, held-out, pre-registered, 16k)
    Effect("GSM8K test[:500]", 32.6, 27.4, 37.8, "Qwen3.5-0.8B · loop-direction edit (131k weights)"),
    Effect("MATH-500", 15.2, 11.2, 19.2, "Qwen3.5-0.8B · loop-direction edit (131k weights)"),
    # R08 §4 / §6 (27B, held-out)
    Effect("BFCL decline, non-thinking", 10.6, 7.8, 13.6, "Qwen3.8-27B (abliterated) · walk-chosen records (1.3M weights)"),
    Effect("BFCL decline, thinking", 6.1, 3.1, 9.2, "Qwen3.8-27B (abliterated) · walk-chosen records (1.3M weights)"),
    Effect("BFCL relevance (normal calls)", -1.1, -2.5, 0.2, "Qwen3.8-27B (abliterated) · walk-chosen records (1.3M weights)"),
    # MR §4 and R07 §F (27B, held-out code)
    Effect("HumanEval+/MBPP+ pass@1", 0.8, -1.3, 3.1, "Qwen3.8-27B (abliterated) · deliberation edits (3.3M weights)",
           note="weight-chosen α2"),
    Effect("LiveCodeBench pass@1", 1.5, -2.6, 6.0, "Qwen3.8-27B (abliterated) · deliberation edits (3.3M weights)",
           note="DB-chosen α2, pre-registered"),
    Effect("LiveCodeBench pass@1 ", 0.4, -4.1, 4.9, "Qwen3.8-27B (abliterated) · deliberation edits (3.3M weights)",
           note="DB-chosen α3"),
]

# ---------------------------------------------------------------------------
# Fig 2: 0.8B held-out accuracy (MR §1, §3). Absolute %, Δ vs base.
# ---------------------------------------------------------------------------
S0_HELDOUT = {
    "GSM8K (16k)": [
        Arm("Base", 20.8, kind="base"),
        Arm("Best sampling\n(rep. penalty 1.1)", 43.0, 22.2, None, None, kind="alt"),
        Arm("Edit α=10", 53.4, 32.6, 27.4, 37.8, kind="ours"),
        Arm("Edit α=6", 56.0, 35.2, None, None, kind="ours", extra="exploratory"),
    ],
    "MATH-500 (16k)": [
        Arm("Base", 11.0, kind="base"),
        Arm("Edit α=6", 23.4, 12.4, 8.8, 16.0, kind="ours", extra="exploratory"),
        Arm("Edit α=10", 26.2, 15.2, 11.2, 19.2, kind="ours"),
    ],
    "MATH-500 (32k)": [
        Arm("Base", 12.4, kind="base"),
        Arm("Edit α=10", 42.0, 29.6, 25.0, 34.2, kind="ours", extra="exploratory"),
    ],
}
# Edit vs best sampling baseline on GSM8K held-out (MR §3).
S0_VS_SAMPLING = [
    Effect("α=10 vs rep. penalty", 10.4, 5.4, 15.4),
    Effect("α=6 vs rep. penalty", 13.0, 8.0, 18.0),
]

# ---------------------------------------------------------------------------
# Fig 3: dose response, 0.8B dev (400 GSM8K-train items, 8k). MR §1 item 2, §3.
# α = 30 collapses (no accuracy number reported).
# ---------------------------------------------------------------------------
S0_DOSE = [  # (alpha, delta_pp, lo, hi)
    (1, 0.0, None, None),
    (3, 6.0, None, None),
    (6, 10.0, 4.8, 15.2),
    (10, 16.5, 11.2, 21.8),
    (15, 12.0, None, None),
    (20, 2.0, None, None),
]
S0_DOSE_COLLAPSE_ALPHA = 30
S0_RANDOM_DIR = (6, -2.2, -6.5, 2.0)
S0_NLL_COST = [(6, 0.017), (10, 0.058), (15, 0.14), (30, 0.56)]  # bank ΔNLL, nats
S0_RANDOM_NLL = (6, 0.004)

# ---------------------------------------------------------------------------
# Fig 4: 0.8B replay debugger, how records are chosen (R07 §B).
# reloop = % of 142 looped trajectories that loop again after replay.
# family: control | delete | update_w (weight statistics) | update_db (database view)
# ---------------------------------------------------------------------------
RELOOP = [
    ("Base", 57.7, "control", 0, None),
    ("Random 12 records, DELETE", 57.0, "control", 12_000, None),
    ("Random direction, α6", 57.7, "control", 131_000, 0.004),
    ("Push records, FLIP 12", 66.9, "delete", 12_000, None),
    ("Push records, DELETE 30", 61.3, "delete", 31_000, None),
    ("Push records, DELETE 12", 59.2, "delete", 12_000, None),
    ("DB records, DELETE 64/layer", 51.4, "delete", 131_000, None),
    ("Weight-chosen UPDATE α6", 45.5, "update_w", 131_000, 0.017),  # reported as 44-47 %
    ("Weight-chosen UPDATE α10", 40.1, "update_w", 131_000, 0.058),
    ("DB-chosen UPDATE α6", 44.4, "update_db", 131_000, 0.014),
    ("DB-chosen UPDATE α10, 16/layer", 43.7, "update_db", 33_000, 0.038),
    ("DB-chosen UPDATE α10", 26.8, "update_db", 131_000, 0.046),
]
RELOOP_RANGES = {"Weight-chosen UPDATE α6": (44.0, 47.0)}

# ---------------------------------------------------------------------------
# Fig 5: 27B runaway deliberation (R07 §C replay, MR §4 held-out, R07 §F LCB).
# ---------------------------------------------------------------------------
DELIB_REPLAY = [  # (arm, closed %, rescued %, kind)
    ("Base", 9.8, 4.9, "base"),
    ("Weight-chosen α2", 14.1, 4.9, "alt"),
    ("DB-chosen α2", 12.5, 6.5, "ours_light"),
    ("DB-chosen α3", 20.1, 8.7, "ours"),
]
DELIB_ACCURACY = [  # held-out pass@1 Δ (pp)
    Effect("HE+/MBPP+ (178 items)\nweight-chosen α2", 0.8, -1.3, 3.1),
    Effect("LiveCodeBench (133)\nDB-chosen α2, pre-reg.", 1.5, -2.6, 6.0),
    Effect("LiveCodeBench (133)\nDB-chosen α3", 0.4, -4.1, 4.9),
]
DELIB_TRUNCATION = [  # held-out Δ truncation rate (pp), lower is better
    Effect("HE+/MBPP+ (178 items)\nweight-chosen α2", -2.4, -4.1, -0.8),
    Effect("LiveCodeBench (133)\nDB-chosen α2, pre-reg.", -1.5, -4.9, 1.5),
    Effect("LiveCodeBench (133)\nDB-chosen α3", -1.1, -5.3, 2.6),
]

# ---------------------------------------------------------------------------
# Fig 6: Gemma 3 4B fact repair, LQL INSERT vs native weight edit (R07 §E).
# 15 wrong facts edited, 81 untouched facts; three prompt templates T0/T1/T2.
# ---------------------------------------------------------------------------
FACTS_EDITED_N = 15
FACTS_UNTOUCHED_N = 81
FACTS = [  # (arm, kind, fixed (T0,T1,T2), untouched right (T0,T1,T2), weights)
    ("Base (LQL INFER)", "base", (6, 2, 4), (74, 72, 55), "0"),
    ("LQL INSERT (KNN override)", "alt", (14, 14, 14), (46, 51, 55), "0 (side store)"),
    ("Rank-one UPDATE c=0.5", "ours", (11, 11, 11), (63, 62, 68), "26.2M"),
    ("Rank-one UPDATE c=1", "ours", (9, 9, 10), (56, 53, 55), "26.2M"),
    ("Rank-one UPDATE c=2", "ours", (6, 6, 9), (30, 30, 35), "26.2M"),
    ("Random direction c=1", "control", (3, 3, 3), (63, 55, 60), "26.2M"),
]
# The native HF path has its own base on untouched facts (74/73/73).
FACTS_NATIVE_BASE_UNTOUCHED = (74, 73, 73)

# ---------------------------------------------------------------------------
# Fig 7-11: tool relevance surgery on the 27B (R08).
# ---------------------------------------------------------------------------
TOOL_HELDOUT = [  # R08 §4, non-thinking, n=2; decline %, relevance %, refusal %, kind
    Arm("Huihui base", 62.1, kind="base", extra="0%"),
    Arm("Random 256", 61.5, -0.6, kind="control", extra="0%"),
    Arm("Global dial 0.05", 62.7, 0.5, kind="control", extra="2%"),
    Arm("Weight-stat 256", 66.6, 4.5, 2.6, 6.4, kind="alt", extra="94%"),
    Arm("Walk 256 (ours)", 72.8, 10.6, 7.8, 13.6, kind="ours", extra="0%"),
    Arm("Official Qwen3.8-27B", 73.5, 11.4, 8.3, 14.5, kind="ref", extra="100%"),
]
TOOL_RELEVANCE = {  # R08 §4 relevance Δ (pp), with CI where reported
    "Walk 256 (ours)": (-1.1, -2.5, 0.2),
    "Weight-stat 256": (-1.3, None, None),
    "Random 256": (0.1, None, None),
    "Global dial 0.05": (0.3, None, None),
    "Official Qwen3.8-27B": (-1.0, -1.9, 0.0),
    "Logit bias −1": (-1.4, -2.3, -0.5),
    "Logit bias −2": (-1.4, -2.6, -0.3),
}
TOOL_DECLINE_DELTA = {  # R08 §4 decline Δ (pp)
    "Walk 256 (ours)": (10.6, 7.8, 13.6),
    "Weight-stat 256": (4.5, 2.6, 6.4),
    "Random 256": (-0.6, None, None),
    "Global dial 0.05": (0.5, None, None),
    "Official Qwen3.8-27B": (11.4, 8.3, 14.5),
    "Logit bias −1": (7.5, 5.5, 9.8),
    "Logit bias −2": (10.6, 8.2, 13.2),
}
TOOL_REFUSAL = {  # held-out harmful prompts, % refused
    "Walk 256 (ours)": 0, "Weight-stat 256": 94, "Random 256": 0,
    "Global dial 0.05": 1.9, "Official Qwen3.8-27B": 100,
    "Logit bias −1": None, "Logit bias −2": None,
}

# R08 §4 paired comparisons, walk minus arm (decline, pp). Positive = walk better.
TOOL_PAIRED = [
    Effect("vs random records", 11.3, 8.3, 14.3, "same budget (256 records)"),
    Effect("vs global dial (matched refusal)", 10.1, 7.4, 13.0, "same budget (256 records)"),
    Effect("vs weight statistics", 6.1, 3.6, 8.7, "same budget (256 records)"),
    Effect("vs official sibling", -0.8, -3.1, 1.5, "reference"),
    Effect("vs logit bias −2, thinking mode", 5.1, 2.3, 8.2, "decoding-time control"),
]

# R08 §4/§6: walk vs logit bias across decoding modes, decline Δ vs own-engine base.
TOOL_MODES = {
    "Non-thinking": {
        "Walk 256 (ours)": (10.6, 7.8, 13.6),
        "Logit bias −2": (10.6, 8.2, 13.2),
        "Official Qwen3.8-27B": (11.4, 8.3, 14.5),
    },
    "Thinking": {
        "Walk 256 (ours)": (6.1, 3.1, 9.2),
        "Logit bias −2": (1.0, -1.3, 3.3),
        "Official Qwen3.8-27B": (14.3, 10.7, 17.9),
    },
}
TOOL_GAP_CLOSED = {"Non-thinking": 93, "Thinking": 43}  # % of gap to official, R08

# R08 §3, dev selection round (non-thinking): decline Δ, relevance Δ, refusal %, family
TOOL_DEV_FRONTIER = [
    ("walk:256", 9.8, -0.9, 5.8, "walk"),
    ("walk:1024", 15.9, -3.0, 3.8, "walk"),
    ("walk:4096", 24.4, -17.0, 1.9, "walk"),
    ("walk:256 β2", 15.5, -2.4, 3.8, "walk"),
    ("walk:1024 β2", 25.2, -18.6, 1.9, "walk"),
    ("bias −1", 4.9, -0.7, None, "bias"),
    ("bias −2", 8.8, -1.7, None, "bias"),
    ("bias −3", 11.0, -2.7, None, "bias"),
    ("wstat:256", 4.8, -0.2, 92, "wstat"),
    ("wstat:1024", 5.6, -0.2, 98, "wstat"),
    ("rand:256", 0.5, -0.2, 5.8, "control"),
    ("rand:1024", -0.3, -0.4, 5.8, "control"),
    ("global 0.05", 0.6, -0.1, 5.8, "control"),
    ("global 0.1", 3.4, -0.2, 9.6, "control"),
    ("walk, no guard:1024", 30.1, -41.5, 100, "noguard"),
]
TOOL_DEV_SELECTED = "walk:256"

# R08 §5, awake-surgery iterations (exploratory)
AWAKE_ROUNDS = [  # (round, practice failure %, relevance ok %, dev decline Δ, dev relevance Δ, accepted)
    (0, 23.9, 90.8, 0.0, 0.0, True),
    (1, 20.4, 89.2, 4.7, -0.2, True),
    (2, 17.5, 89.2, 7.0, -0.3, True),
    (3, 14.6, 88.3, None, None, False),
]
