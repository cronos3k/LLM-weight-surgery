"""Parity gate: LarQL fork (`larql parity-trace` on a vindex) vs the native record view (HF fp32, CPU).

  python scripts/r5_larql_parity.py --model models/Qwen3.5-0.8B \
      --vindex vindex/qwen35-08b.vindex --out runs/r5/parity/qwen35-08b.json
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import torch

from janitor.observe.hf_capture import load_hf
from janitor.observe.larql_parity import compare, native_trace, read_prompts

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--vindex", required=True)
ap.add_argument("--prompts", default="data_local/r5_parity_prompts.txt")
ap.add_argument("--bin", default="larql")
ap.add_argument("--top-features", type=int, default=20)
ap.add_argument("--out", required=True)
a = ap.parse_args()
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
larql_json = out.with_suffix(".larql.json")
if not larql_json.exists():
    subprocess.run([a.bin, "parity-trace", a.vindex, "--prompts", a.prompts, "--top-features", str(a.top_features),
                    "-o", str(larql_json)], check=True, env={**os.environ, "LD_LIBRARY_PATH": os.environ.get("LARQL_LIBS", "")})
larql = json.loads(larql_json.read_text())
model, tok = load_hf(a.model, device_map="cpu", dtype=torch.float32)
native = native_trace(model, tok, read_prompts(a.prompts), a.top_features)
res = compare(larql, native)
out.write_text(json.dumps(res, indent=1))
print(json.dumps(res["summary"], indent=1))
