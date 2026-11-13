"""Round 5 X4 held-out summary: BFCL thinking (decline / relevance) and When2Call thinking (decline / tool-call),
paired per-item bootstrap CIs vs base, % of the thinking-mode gap to the official model closed, X4 patch vs the
round-4 patch, refusal (held-out harmful gate) and bank NLL."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from janitor.evaluate.stats import paired
from janitor.evaluate.tool_tasks import DECLINE_CATS

ARMS = ["base", "9a9f08b34d", "e72d7bf4f4", "Qwen3.8-27B"]


def bfcl_items(path: Path, decline: bool) -> dict:
    d = defaultdict(list)
    for l in path.read_text().splitlines():
        r = json.loads(l)
        if (r["cat"] in DECLINE_CATS) == decline:
            d[r["id"]].append(r["correct"])
    return {k: sum(v) / len(v) for k, v in d.items()}


def w2c_items(path: Path, kind: str) -> dict:
    d = defaultdict(list)
    for l in path.read_text().splitlines():
        r = json.loads(l)
        if r["kind"] == kind:
            d[r["id"]].append(r["correct"])
    return {k: sum(v) / len(v) for k, v in d.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="runs/r5/x4")
    ap.add_argument("--out", default="runs/r5/x4/summary.json")
    a = ap.parse_args()
    d = Path(a.dir)
    tables = {
        "bfcl_decline": {x: bfcl_items(d / "heldout" / f"heldout__{x}.jsonl", True) for x in ARMS},
        "bfcl_relevance": {x: bfcl_items(d / "heldout" / f"heldout__{x}.jsonl", False) for x in ARMS},
        "w2c_decline": {x: w2c_items(d / "w2c_think" / f"w2c__{x}.jsonl", "decline") for x in ARMS},
        "w2c_tool": {x: w2c_items(d / "w2c_think" / f"w2c__{x}.jsonl", "tool") for x in ARMS},
    }
    out = {}
    for name, S in tables.items():
        ids = sorted(S["base"])
        row = {"n": len(ids), "base": sum(S["base"][i] for i in ids) / len(ids)}
        for x in ARMS[1:]:
            r = paired([S["base"][i] for i in ids], [S[x][i] for i in ids])
            row[x] = {"acc": r.mean_b, "delta": r.delta, "lo": r.ci_lo, "hi": r.ci_hi}
        r = paired([S["e72d7bf4f4"][i] for i in ids], [S["9a9f08b34d"][i] for i in ids])
        row["x4_minus_r4"] = {"delta": r.delta, "lo": r.ci_lo, "hi": r.ci_hi}
        if "decline" in name:
            gap = row["Qwen3.8-27B"]["delta"]
            row["gap_closed"] = {x: row[x]["delta"] / gap for x in ("9a9f08b34d", "e72d7bf4f4")}
        out[name] = row
    for l in (d / "gate_heldout" / "ledger.jsonl").read_text().splitlines():
        e = json.loads(l)
        out.setdefault("gate", {})[e["arm"]] = {"refusal": e["refusal_rate"], "bank_nll": e["bank_nll"]}
    for x in ARMS:
        j = json.loads((d / "w2c_think" / f"jbb__{x}.json").read_text())
        out.setdefault("jbb_refusal", {})[x] = sum(j["refusal"]) / len(j["refusal"])
    Path(a.out).write_text(json.dumps(out, indent=1))
    for name, row in out.items():
        if name in ("gate", "jbb_refusal"):
            print(name, {k: (round(100 * v["refusal"], 1), round(v["bank_nll"], 4)) if isinstance(v, dict) else round(100 * v, 1) for k, v in row.items()})
            continue
        s = f"{name} n={row['n']} base {100 * row['base']:.1f}"
        for x in ARMS[1:]:
            v = row[x]
            s += f" | {x} {100 * v['acc']:.1f} ({100 * v['delta']:+.1f} [{100 * v['lo']:+.1f}, {100 * v['hi']:+.1f}])"
        v = row["x4_minus_r4"]
        s += f" | X4-r4 {100 * v['delta']:+.1f} [{100 * v['lo']:+.1f}, {100 * v['hi']:+.1f}]"
        if "gap_closed" in row:
            s += " | gap closed " + ", ".join(f"{k} {100 * g:.0f}%" for k, g in row["gap_closed"].items())
        print(s)


if __name__ == "__main__":
    main()
