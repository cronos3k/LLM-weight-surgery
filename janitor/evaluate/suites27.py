"""27B agentic suites with fixed practice/dev/heldout splits (by id hash, set before any result)."""
from __future__ import annotations

import hashlib

from janitor.evaluate import code_tasks, lcb_tasks, tool_tasks
from janitor.evaluate.stats import pass_at_k
from janitor.observe.loops import is_loop

SPLIT_FRACS = (("practice", 0.30), ("dev", 0.35), ("heldout", 0.35))
BFCL_CATS = ["simple", "multiple", "parallel", "parallel_multiple", "irrelevance", "live_simple", "live_multiple"]


def split_of(item_id: str) -> str:
    h = int(hashlib.sha256(("janitor-v1:" + item_id).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    acc = 0.0
    for name, f in SPLIT_FRACS:
        acc += f
        if h < acc:
            return name
    return SPLIT_FRACS[-1][0]


def load_suite(name: str, root: str) -> list[dict]:
    if name == "lcb":
        return lcb_tasks.load_lcb(root)
    if name == "he+":
        return code_tasks.load_humanevalplus(root)
    if name == "mbpp+":
        return code_tasks.load_mbppplus(root)
    if name.startswith("bfcl"):
        out = []
        cats = name.split(":")[1].split("|") if ":" in name else BFCL_CATS
        for c in cats:
            its = tool_tasks.load_bfcl(root, c)
            if c == "live_multiple":
                its = its[:400]
            out += its
        for it in out:
            it["suite"] = "bfcl"
        return out
    raise KeyError(name)


FORCE_CLOSE = "\n\nConsidering the limited time, I have to give the solution based on the thinking directly now.\n</think>\n\n"


def _force_close(eng, prompts: list[str], gens, extra: int, seeds: list[int], **sampling) -> int:
    """Budget forcing (inference-time baseline): for samples cut inside <think>, append a closing
    cue and let the model answer with `extra` more tokens. Mutates gens in place; returns #forced."""
    jobs = [(i, k) for i, gs in enumerate(gens) for k, g in enumerate(gs)
            if g.finish == "length" and "</think>" not in g.text]
    if not jobs:
        return 0
    cont = eng.generate([prompts[i] + gens[i][k].text + FORCE_CLOSE for i, k in jobs], extra,
                        seeds=[seeds[i] + 100000 * (k + 1) for i, k in jobs], n=1, **sampling)
    for (i, k), c in zip(jobs, cont):
        g = gens[i][k]
        g.text, g.finish, g.n_tokens = g.text + FORCE_CLOSE + c[0].text, "forced_" + c[0].finish, g.n_tokens + c[0].n_tokens
    return len(jobs)


def run_suite(eng, items: list[dict], n: int, max_tokens: int, seed0: int, enable_thinking: bool = True,
              force_close: int = 0, max_prompt_tokens: int = 0, **sampling) -> list[dict]:
    """Generate n samples per item and score. Tool items carry their own tool list.
    force_close > 0 enables budget forcing with that many extra answer tokens; max_prompt_tokens > 0
    skips items whose prompt is longer (seeds stay tied to the item's original index)."""
    prompts, seeds = [], []
    for i, it in enumerate(items):
        if it["suite"] == "bfcl":
            msgs, tools = it["messages"], it["tools"]
        else:
            msgs, tools = [{"role": "user", "content": it["question"]}], None
        prompts.append(eng.chat_prompts([msgs], enable_thinking=enable_thinking, tools=tools)[0])
        seeds.append(seed0 + i)
    if max_prompt_tokens:  # drop over-long prompts (same items for every arm: depends on the prompt only)
        keep = [i for i, p in enumerate(prompts) if len(eng.tok(p, add_special_tokens=False)["input_ids"]) <= max_prompt_tokens]
        items, prompts, seeds = [items[i] for i in keep], [prompts[i] for i in keep], [seeds[i] for i in keep]
    gens = eng.generate(prompts, max_tokens, seeds=seeds, n=n, **sampling)
    if force_close:
        _force_close(eng, prompts, gens, force_close, seeds, **sampling)
    code_jobs, recs = [], []
    for it, gs in zip(items, gens):
        for k, g in enumerate(gs):
            r = {"id": it["id"], "suite": it["suite"], "cat": it.get("cat", it["suite"]), "sample": k,
                 "finish": g.finish, "n_tokens": g.n_tokens, "loop": is_loop(g.text, g.finish), "text": g.text}
            if it["suite"] == "bfcl":
                r["correct"] = bool(tool_tasks.score(it, g.text))
            else:
                code_jobs.append((len(recs), it, code_tasks.extract_code(g.text)))
            recs.append(r)
    res = [None] * len(code_jobs)
    for scorer, pick in ((code_tasks.score_many, lambda it: it["suite"] != "lcb"), (lcb_tasks.score_many, lambda it: it["suite"] == "lcb")):
        sel = [k for k, (_, it, _) in enumerate(code_jobs) if pick(it)]
        if sel:
            for k, r in zip(sel, scorer([(code_jobs[k][1], code_jobs[k][2]) for k in sel])):
                res[k] = r
    for (idx, _, _), (ok, err) in zip(code_jobs, res):
        recs[idx]["correct"] = bool(ok)
        recs[idx]["err"] = err[-200:]
    return recs


def per_item(recs: list[dict]) -> dict[str, tuple[int, int]]:
    d: dict[str, list[int]] = {}
    for r in recs:
        d.setdefault(r["id"], [0, 0])
        d[r["id"]][0] += 1
        d[r["id"]][1] += int(r["correct"])
    return {k: (v[0], v[1]) for k, v in d.items()}


def summarize(recs: list[dict], ks=(1, 4)) -> dict:
    out = {}
    for suite in sorted({r["suite"] for r in recs}):
        rs = [r for r in recs if r["suite"] == suite]
        pi = per_item(rs)
        out[suite] = {"items": len(pi), "samples": len(rs),
                      **{f"pass@{k}": sum(pass_at_k(n, c, k) for n, c in pi.values()) / len(pi) for k in ks if k <= min(n for n, _ in pi.values())},
                      "trunc": sum(r["finish"] == "length" for r in rs) / len(rs),
                      "forced": sum(r["finish"].startswith("forced") for r in rs) / len(rs),
                      "loop": sum(r["loop"] for r in rs) / len(rs),
                      "mean_tokens": sum(r["n_tokens"] for r in rs) / len(rs)}
    return out
