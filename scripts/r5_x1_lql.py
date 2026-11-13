"""Round 5 X1, LarQL path (fork binary): INFER every (fact, template) of the LQL subset (amendment A5),
optionally after LQL INSERTs (arm A1) inside a patch. One REPL session per run.
  --mode base            all subset facts, no edits
  --mode a1 --edits F    held-out subset facts; INSERT every fact listed in F (json list of [relation, subject])
"""
import os
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from janitor.evaluate.facts import first_token_correct


def lql_subset(F: dict, per_rel: int = 30) -> set[tuple[str, str]]:
    out = set()
    for rel, spec in F.items():
        subs = [f["subject"] for f in spec["facts"]]
        if rel != "capitals":
            subs = sorted(subs, key=lambda s: hashlib.sha256(f"r5x1-lql:{s}".encode()).hexdigest())[:per_rel]
        out |= {(rel, s) for s in subs}
    return out


def q(s: str) -> str:
    return s.replace("\\", "\\\\").replace("\n", "\n").replace('"', '\\"')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", default="data_local/r5_facts.json")
    ap.add_argument("--vindex", default="vindex/gemma3-4b.vindex")
    ap.add_argument("--bin", default="larql")
    ap.add_argument("--mode", choices=["base", "a1"], required=True)
    ap.add_argument("--edits", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    F = json.loads(Path(a.facts).read_text())
    sub = lql_subset(F)
    edits = {tuple(e) for e in json.loads(Path(a.edits).read_text())} if a.edits else set()
    lines = [f'USE "{a.vindex}";']
    if a.mode == "a1":
        lines.append(f'BEGIN PATCH "{Path(a.out).with_suffix(".vlp")}";')
        for rel, spec in F.items():
            for f in spec["facts"]:
                if (rel, f["subject"]) in edits:
                    lines.append(f'INSERT INTO EDGES (entity, relation, target) VALUES ("{q(f["subject"])}", "{spec["insert_rel"]}", "{q(f["object"])}");')
    queries = []
    for rel, spec in F.items():
        for f in spec["facts"]:
            if (rel, f["subject"]) not in sub or (a.mode == "a1" and f["split"] != "heldout"):
                continue
            for ti, t in enumerate(spec["templates"]):
                lines.append(f'INFER "{q(t.format(f["query"]))}" TOP 1;')
                queries.append((rel, f, ti))
    if a.mode == "a1":
        lines.append("SAVE PATCH;")
    Path(a.out).with_suffix(".lql").write_text("\n".join(lines) + "\n")
    r = subprocess.run([a.bin, "repl"], input="\n".join(lines) + "\n", capture_output=True, text=True,
                       env={"LD_LIBRARY_PATH": os.environ.get("LARQL_LIBS", ""), "PATH": "/usr/bin:/bin"})
    preds = re.findall(r"Predictions \(walk FFN\):\n\s+1\.\s+(.+?)\s{2,}\(", r.stdout)
    rows = [{"relation": rel, "subject": f["subject"], "split": f["split"], "template": ti, "pred": p,
             "edited": (rel, f["subject"]) in edits, "correct": first_token_correct(p, f["object"])}
            for (rel, f, ti), p in zip(queries, preds)]
    Path(a.out).write_text(json.dumps({"n_queries": len(queries), "n_parsed": len(preds), "rows": rows}, ensure_ascii=False, indent=1))
    print("parsed", len(preds), "of", len(queries))


if __name__ == "__main__":
    main()
