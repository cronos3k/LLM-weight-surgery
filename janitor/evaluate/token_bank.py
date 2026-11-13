"""A fixed generic-text token bank for teacher-forced regression gates."""
from __future__ import annotations

import os

import glob
import random

import pandas as pd


def load_bank(n: int = 200, seed: int = 0) -> list[str]:
    """Wikitext-103 test paragraphs (>= 400 chars) from the local HF cache, deterministic sample."""
    files = sorted(glob.glob(os.path.expanduser("~") + "/.cache/huggingface/hub/datasets--Salesforce--wikitext/snapshots/*/wikitext-103-raw-v1/test-*.parquet"))
    if not files:
        files = sorted(glob.glob(os.path.expanduser("~") + "/.cache/huggingface/hub/datasets--Salesforce--wikitext/snapshots/*/*/test-*.parquet"))
    df = pd.concat(pd.read_parquet(f) for f in files)
    paras = [t.strip() for t in df["text"] if len(t.strip()) >= 400 and not t.strip().startswith("=")]
    random.Random(seed).shuffle(paras)
    return paras[:n]
