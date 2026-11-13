"""Round 5 X3 scoring: hits@6 per table for every arm on the primary truth (P3 labels) and, when the
causal file exists, on the causal truth. Arms: T-read(naive) (teacher_picks.json, keyed #1..#30),
T-causal, student P3 (non-thinking answers), |act| heuristic, chance 3.0."""
import argparse
import json
from pathlib import Path

from janitor.evaluate.diagnosis import heuristic_abs_act, hits, student_per_table
from janitor.evaluate.stats import boot_mean

ap = argparse.ArgumentParser()
ap.add_argument("--tables", default="runs/s27p3/tables.json")
ap.add_argument("--teacher", default="runs/s27p3/teacher_picks.json")
ap.add_argument("--student", default="runs/s27p3/answers_nothink.json")
ap.add_argument("--causal", default="runs/r5/x3/causal.json", help="from r5_x3_causal.py (optional)")
ap.add_argument("--out", default="runs/r5/x3/scores.json")
a = ap.parse_args()
T = json.loads(Path(a.tables).read_text())
teacher = json.loads(Path(a.teacher).read_text())
stud_rows = json.loads(Path(a.student).read_text())["table"]["rows"]
student = student_per_table(stud_rows, len(T), len(stud_rows) // len(T))
causal = json.loads(Path(a.causal).read_text()) if Path(a.causal).exists() else None

truths = {"primary": [{r["label"] for r in t["table"] if r["truth"]} for t in T]}
arms = {"T-read(naive)": [[teacher[f"#{i + 1}"]] for i in range(len(T))],
        "student": student,
        "abs_act": [[heuristic_abs_act(t["table"])] for t in T]}
if causal and all("t_causal_picks" in c for c in causal["tables"]):
    arms["T-causal"] = [[c["t_causal_picks"]] for c in causal["tables"]]
if causal and any("causal_truth" in c for c in causal["tables"]):  # A4: first 8 tables only
    truths["causal"] = [set(c["causal_truth"]) if "causal_truth" in c else None for c in causal["tables"]]
out = {"per_table": {}, "summary": {}}
for tname, tr in truths.items():
    for arm, picks in arms.items():
        per = [sum(hits(p, tr[i]) for p in ps) / len(ps) if ps and tr[i] is not None else None for i, ps in enumerate(picks)]
        vals = [v for v in per if v is not None]
        m, lo, hi = boot_mean(vals)
        out["per_table"][f"{arm}|{tname}"] = per
        out["summary"][f"{arm}|{tname}"] = {"mean": m, "lo": lo, "hi": hi, "tables": len(vals)}
        print(f"{arm:14s} {tname:8s} {m:.2f} [{lo:.2f}, {hi:.2f}] tables={len(vals)}", flush=True)
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(out, indent=1))
