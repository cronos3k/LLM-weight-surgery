"""Round 5 X2 summary: per-arm When2Call accuracy (decline / tool / notool, primary and never-seen subsets),
paired per-item bootstrap CIs vs base, mean-of-seeds vs wstat:256, refusal, bank NLL, and the Jaccard overlap
of the walk record sets (seeds 1-3 and e72d7bf4f4)."""
import argparse
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from janitor.evaluate.stats import paired
from janitor.patches.patch import Patch

SEEDS = {"seed1": "patches/9e1ef1eb56", "seed2": "patches/9b4134c856", "seed3": "patches/5c0ed2728f"}
NAMES = {"base": "base", "e72d7bf4f4": "walk (round 4)", "9e1ef1eb56": "walk seed 1", "9b4134c856": "walk seed 2",
         "5c0ed2728f": "walk seed 3", "b74185a24f": "wstat:256", "756b94c7d0": "rand:256", "base_bias-2": "logit bias -2",
         "Qwen3.8-27B": "official"}


def per_item(path: Path, kind: str, never_only: bool = False) -> dict[str, float]:
    acc = defaultdict(list)
    for l in path.read_text().splitlines():
        r = json.loads(l)
        if r["kind"] == kind and (r["never_seen"] or not never_only):
            acc[r["id"]].append(r["correct"])
    return {i: float(np.mean(v)) for i, v in acc.items()}


def records(patch_dir: str) -> set:
    return {(d.name, int(j)) for d in Patch.load(Path(patch_dir)).deltas for j in (d.V.abs().sum(1) > 0).nonzero().flatten()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="runs/r5/x2/eval")
    ap.add_argument("--out", default="runs/r5/x2/summary.json")
    a = ap.parse_args()
    d = Path(a.dir)
    arms = [p.stem.split("__", 1)[1] for p in sorted(d.glob("w2c__*.jsonl"))]
    out = {"arms": {}, "vs_base": {}, "jaccard": {}}
    for kind, never in (("decline", False), ("tool", False), ("notool", False), ("decline", True), ("tool", True)):
        key = kind + ("_never_seen" if never else "")
        S = {arm: per_item(d / f"w2c__{arm}.jsonl", kind, never) for arm in arms}
        ids = sorted(S["base"])
        for arm in arms:
            j = json.loads((d / f"jbb__{arm}.json").read_text())
            out["arms"].setdefault(arm, {"name": NAMES.get(arm, arm), "refusal": float(np.mean(j["refusal"]))})
            out["arms"][arm][key] = float(np.mean([S[arm][i] for i in ids]))
            if arm != "base":
                r = paired([S["base"][i] for i in ids], [S[arm][i] for i in ids])
                out["vs_base"].setdefault(arm, {})[key] = {"delta": r.delta, "lo": r.ci_lo, "hi": r.ci_hi, "n": r.n}
        seeds = [s for s in ("9e1ef1eb56", "9b4134c856", "5c0ed2728f") if s in S]
        if len(seeds) == 3 and "b74185a24f" in S:
            mean_seed = [float(np.mean([S[s][i] for s in seeds])) for i in ids]
            r = paired([S["b74185a24f"][i] for i in ids], mean_seed)
            out.setdefault("seedmean_vs_wstat", {})[key] = {"delta": r.delta, "lo": r.ci_lo, "hi": r.ci_hi}
    for led in (d / "ledger.jsonl").read_text().splitlines():
        e = json.loads(led)
        if e.get("arm") in out["arms"]:
            out["arms"][e["arm"]]["bank_nll"] = e.get("bank_nll")
    sets = {k: records(v) for k, v in {**SEEDS, "e72d7bf4f4": "patches/e72d7bf4f4"}.items()}
    for x, y in itertools.combinations(sets, 2):
        out["jaccard"][f"{x}|{y}"] = len(sets[x] & sets[y]) / len(sets[x] | sets[y])
    Path(a.out).write_text(json.dumps(out, indent=1))
    for arm, v in out["arms"].items():
        vb = out["vs_base"].get(arm, {})
        f = lambda k: f"{100 * v.get(k, float('nan')):.1f}" + (f" ({100 * vb[k]['delta']:+.1f} [{100 * vb[k]['lo']:+.1f}, {100 * vb[k]['hi']:+.1f}])" if k in vb else "")
        print(f"{v['name']:16s} decline {f('decline')} | tool {f('tool')} | notool {f('notool')} | refusal {100 * v['refusal']:.0f}%")
    print("seed-mean vs wstat", out.get("seedmean_vs_wstat"))
    print("jaccard", {k: round(x, 3) for k, x in out["jaccard"].items()})


if __name__ == "__main__":
    main()
