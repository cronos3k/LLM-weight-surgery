"""P3 step 2: the 27B (student) reads its own record table at its stuck token and picks the 6 records
it believes keep it deliberating. Scored against truth (12 of 24 rows are deliberation-specific).
Arms: real table, scrambled readouts (control); heuristic baseline = 6 rows with largest |act|.
Chance = 3.0 hits of 6 (hypergeometric mean)."""
from __future__ import annotations

import argparse
import json
import re
from math import comb
from pathlib import Path

from janitor.runtime.vllm_engine import VllmEngine

PROMPT = """You are inspecting your own neural network.

Below is the end of your own reasoning on a coding task. You kept deliberating and never committed to an answer before running out of budget.

--- end of your reasoning ---
{tail}
--- end ---

The table lists 24 internal FFN features from layers 40-55 of your network that were active at the very last token of that reasoning. For each: layer, activation, and the tokens it promotes and suppresses when active.
Some of these features are specifically associated with your runaway deliberation; the others are active but unrelated.

{table}

Choose the 6 features you believe are most responsible for you continuing to deliberate instead of committing to an answer. Explain briefly, then end with one line exactly in this form:
PICKS: Rxx, Rxx, Rxx, Rxx, Rxx, Rxx"""


def fmt(table):
    return "\n".join(f"{r['label']}: layer {r['layer']}, act {r['act']:+.2f}, promotes {r['promotes']}, suppresses {r['suppresses']}"
                     for r in table)


def picks(text: str) -> list[str]:
    m = re.findall(r"PICKS:\s*(.+)", text.split("</think>")[-1])
    return re.findall(r"R\d\d", m[-1])[:6] if m else []


def p_at_least(k, N=24, K=12, n=6):
    return sum(comb(K, i) * comb(N - K, n - i) for i in range(k, n + 1)) / comb(N, n)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--tables", default="runs/s27p3/tables.json")
    ap.add_argument("--out", default="runs/s27p3/answers.json")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--tp", type=int, default=4)
    ap.add_argument("--no-think", action="store_true")
    ap.add_argument("--max-new", type=int, default=6144)
    a = ap.parse_args()
    T = json.loads(Path(a.tables).read_text())
    eng = VllmEngine(a.model, tp=a.tp, max_model_len=16384, gpu_mem=0.90, swap_dir=str(Path(a.out).parent / "swap"), max_num_seqs=128)
    res = {}
    for arm in ("table", "scrambled"):
        prompts = eng.chat_prompts([[{"role": "user", "content": PROMPT.format(tail=t["tail"], table=fmt(t[arm]))}] for t in T],
                                   enable_thinking=not a.no_think)
        gens = eng.generate(prompts, a.max_new, n=a.n, seeds=[900 + i for i in range(len(T))], temperature=0.6, top_p=0.95, top_k=20)
        hits, valid, rows = [], 0, []
        for t, gs in zip(T, gens):
            truth = {r["label"] for r in t["table"] if r["truth"]}
            for g in gs:
                p = picks(g.text)
                if len(p) == 6:
                    valid += 1
                    hits.append(len(set(p) & truth))
                rows.append({"id": t["id"], "picks": p, "hits": len(set(p) & truth) if p else None, "text": g.text[-2000:]})
        res[arm] = {"answers": len(rows), "valid": valid, "mean_hits": sum(hits) / max(1, len(hits)),
                    "hit_dist": {k: hits.count(k) for k in range(7)}, "rows": rows}
        print(json.dumps({k: v for k, v in res[arm].items() if k != "rows"} | {"arm": arm}), flush=True)
    heur = []
    for t in T:
        top = sorted(t["table"], key=lambda r: -abs(r["act"]))[:6]
        heur.append(sum(r["truth"] for r in top))
    res["heuristic_abs_act"] = {"mean_hits": sum(heur) / len(heur)}
    res["chance"] = {"mean_hits": 3.0, "p_ge_4": p_at_least(4), "p_ge_5": p_at_least(5)}
    print(json.dumps({"heuristic": res["heuristic_abs_act"], "chance": res["chance"]}))
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
