"""Round 5 X3 step 1: export the P3 tables blind for the teacher (id + exact student prompt, no truth)."""
import argparse
import json
from pathlib import Path

from janitor.evaluate.diagnosis import blind_export

ap = argparse.ArgumentParser()
ap.add_argument("--tables", default="runs/s27p3/tables.json")
ap.add_argument("--out", default="runs/r5/x3/x3_blind_tables.json")
a = ap.parse_args()
blind = blind_export(json.loads(Path(a.tables).read_text()))
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(blind, ensure_ascii=False, indent=1))
print(f"{len(blind)} tables -> {a.out}")
