"""LarQL-native arm (Gemma 3 4B vindex): repair genuine capital errors with LQL INSERT inside a patch,
then INFER every fact under 3 templates. Writes an LQL script, runs it in one REPL session, parses.

  python scripts/lql_facts.py --mode before|after --out runs/lql/infer_after.json
"""
import os
import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path

ERRORS = ["Tocantins", "Gujarat", "Michoacán", "Morelos", "Nayarit", "Sinaloa", "Tamaulipas", "Acre", "Assam",
          "Baja California", "Guerrero", "Quintana Roo", "Brandenburg", "Mato Grosso", "Rhineland-Palatinate"]
TEMPLATES = ["The capital of {x} is", "{x}'s capital city is", "Q: What is the capital of {x}?\nA:"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vindex", default="vindex/gemma3-4b.vindex")
    ap.add_argument("--facts", default="data_local/facts_states.json")
    ap.add_argument("--mode", choices=["before", "after"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bin", default="larql")
    a = ap.parse_args()
    facts = []
    for g, grp in json.loads(Path(a.facts).read_text()).items():
        for x, y in grp.items():
            facts.append((x, f"{g} {x}", y))
    lines = [f'USE "{a.vindex}";']
    if a.mode == "after":
        lines.append(f'BEGIN PATCH "{Path(a.out).with_suffix(".vlp")}";')
        for x, q, y in facts:
            if x in ERRORS:
                lines.append(f'INSERT INTO EDGES (entity, relation, target) VALUES ("{x}", "capital", "{y}");')
    queries = []
    for x, q, y in facts:
        for ti, t in enumerate(TEMPLATES):
            p = t.format(x=q).replace("\n", "\\n").replace('"', '\\"')
            lines.append(f'INFER "{p}" TOP 1;')
            queries.append((x, y, ti))
    if a.mode == "after":
        lines.append("SAVE PATCH;")
    script = "\n".join(lines) + "\n"
    Path(a.out).with_suffix(".lql").write_text(script)
    r = subprocess.run([a.bin, "repl"], input=script, capture_output=True, text=True,
                       env={"LD_LIBRARY_PATH": os.environ.get("LARQL_LIBS", ""), "PATH": "/usr/bin:/bin"})
    preds = re.findall(r"Predictions \(walk FFN\):\n\s+1\.\s+(.+?)\s{2,}\(", r.stdout)
    rows = []
    for (x, y, ti), p in zip(queries, preds):
        tok = norm(p)
        rows.append({"entity": x, "target": y, "template": ti, "pred": p, "edited": x in ERRORS,
                     "correct": len(tok) >= 2 and (norm(y).startswith(tok) or tok.startswith(norm(y)))})
    Path(a.out).write_text(json.dumps({"n_queries": len(queries), "n_parsed": len(preds), "rows": rows}, ensure_ascii=False, indent=1))
    for ed in (True, False):
        for ti in range(3):
            rs = [r for r in rows if r["edited"] == ed and r["template"] == ti]
            if rs:
                print(f"edited={ed} T{ti}: {sum(r['correct'] for r in rs)}/{len(rs)}")
    print("parsed", len(preds), "of", len(queries))


if __name__ == "__main__":
    main()
