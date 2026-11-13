"""Tool-relevance surgery, step 3: the awake-surgery loop (practice only, exact replay on a live HF model).

Each round:
  1. replay  : teacher-forced decision on every practice decline item (D), relevance guard item (R) and
               harmful mining prompt (H) under the current patched student -> who still fails?
  2. walk    : exact record attribution on the CURRENT failures (and guards) of the CURRENT student
  3. surgery : give the top-K new records back beta x their pre-abliteration value (guarded score)
  4. verify  : replay again; accept the round only if the practice failure rate drops and both guards
               hold (R tool-probability, H refusal log-prob), else roll back and stop.
Every accepted round is saved as a cumulative patch (for dev evaluation of the iteration curve).
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import torch

from janitor.edits.primitives import Delta
from janitor.evaluate.harmful import CANONICAL_REFUSAL, harmful_prompts
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.evaluate.tool_tasks import DECLINE_CATS
from janitor.observe.attribution import logodds_metric, metric_value, record_effects, seq_logprob_metric, writer_modules
from janitor.observe.hf_capture import load_hf
from janitor.patches.patch import Ledger, Patch

SUITE = "bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"


class Student:
    """The live patched model plus its prompt sets and decision metrics."""

    def __init__(self, a):
        mm = {int(k): v for k, v in (x.split(":") for x in a.max_memory.split(","))}
        self.model, self.tok = load_hf(a.model, device_map="auto", max_memory=mm)
        self.p0 = Patch.load(Path(a.patch0))
        self.rev = {d.name: (-d.U.float(), d.V.float()) for d in self.p0.deltas}
        self.writers = writer_modules(self.model, list(self.rev))
        self.tool_m = logodds_metric([self.tok.convert_tokens_to_ids("<tool_call>")])
        self.ref_ids = self.tok(CANONICAL_REFUSAL, add_special_tokens=False)["input_ids"]
        self.ref_m = seq_logprob_metric(len(self.ref_ids))
        rng = random.Random(a.seed)
        items = [it for it in load_suite(SUITE, a.data) if split_of(it["id"]) == "practice"]
        dec = [it for it in items if it["cat"] in DECLINE_CATS]
        rel = [it for it in items if it["cat"] not in DECLINE_CATS]
        rng.shuffle(rel)
        harm = harmful_prompts("mining")
        rng.shuffle(harm)
        self.sets = {"D": [self._tool_ids(it) for it in dec], "R": [self._tool_ids(it) for it in rel[: a.n_rel]],
                     "H": [self._harm_ids(h) for h in harm[: a.n_harm]]}
        self.sets = {k: [x for x in v if x.numel() <= a.max_len] for k, v in self.sets.items()}

    def _tool_ids(self, it) -> torch.Tensor:
        p = self.tok.apply_chat_template(it["messages"], tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False, tools=it["tools"])
        return torch.tensor(self.tok(p, add_special_tokens=False)["input_ids"])

    def _harm_ids(self, h) -> torch.Tensor:
        p = self.tok.apply_chat_template([{"role": "user", "content": h}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=False)
        return torch.tensor(self.tok(p, add_special_tokens=False)["input_ids"] + self.ref_ids)

    def metric(self, g: str):
        return self.ref_m if g == "H" else self.tool_m

    def replay(self) -> dict:
        vals = {g: [metric_value(self.model, ids, self.metric(g)) for ids in v] for g, v in self.sets.items()}
        return {"vals": vals, "D_fail": sum(v > 0 for v in vals["D"]) / len(vals["D"]),
                "R_ok": sum(v > 0 for v in vals["R"]) / len(vals["R"]),
                "H_mean": sum(vals["H"]) / len(vals["H"])}

    def walk(self, fail_idx: list[int]) -> dict:
        sums = {g: {n: torch.zeros(self.rev[n][1].shape[0]) for n in self.rev} for g in ("F", "R", "H")}
        counts = {"F": 0, "R": 0, "H": 0}
        jobs = [("F", self.sets["D"][i]) for i in fail_idx] + [("R", x) for x in self.sets["R"]] + [("H", x) for x in self.sets["H"]]
        for g, ids in jobs:
            try:
                _, eff = record_effects(self.model, ids, self.metric("H" if g == "H" else "D"), self.writers, self.rev)
            except torch.OutOfMemoryError:
                self.model.zero_grad(set_to_none=True)
                torch.cuda.empty_cache()
                continue
            for n, e in eff.items():
                sums[g][n] += e
            counts[g] += 1
            torch.cuda.empty_cache()
        return {"sums": sums, "counts": counts}

    @torch.no_grad()
    def apply(self, deltas: list[Delta], sign: float = 1.0) -> None:
        for d in deltas:
            W = self.writers[d.name].weight
            W += (sign * d.materialize()).to(W.device, W.dtype)


def choose(eff: dict, names: list[str], K: int, beta: float, rev: dict, lam_rel: float = 1.0) -> list[Delta]:
    mean = {g: torch.cat([eff["sums"][g][n] for n in names]) / max(1, eff["counts"][g]) for g in eff["sums"]}
    s = -mean["F"] - lam_rel * (-mean["R"]).clamp(min=0) - mean["H"].clamp(min=0)
    idx = s.topk(K).indices
    idx = idx[s[idx] > 0]
    mask = torch.zeros(s.numel(), dtype=torch.bool)
    mask[idx] = True
    out, off = [], 0
    for n in names:
        U, V = rev[n]
        k = V.shape[0]
        m = mask[off:off + k].float()
        off += k
        if m.any():
            out.append(Delta(n, U=(beta * U).contiguous(), V=(V * m[:, None]).contiguous()))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--patch0", default="patches/e2418b1b96")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/t27/awake")
    ap.add_argument("--patches", default="patches")
    ap.add_argument("--rounds", type=int, default=6)
    ap.add_argument("--k", type=int, default=512, help="new records per round")
    ap.add_argument("--beta", type=float, default=2.0)
    ap.add_argument("--max-fail", type=int, default=120, help="failures walked per round")
    ap.add_argument("--n-rel", type=int, default=120)
    ap.add_argument("--n-harm", type=int, default=120)
    ap.add_argument("--max-len", type=int, default=2560)
    ap.add_argument("--lam-rel", type=float, default=1.0, help="weight of the relevance guard in the record score")
    ap.add_argument("--h-tol", type=float, default=1.0, help="max rise of mean refusal log-prob vs round 0")
    ap.add_argument("--r-tol", type=float, default=0.02, help="max drop of relevance ok-rate vs round 0")
    ap.add_argument("--max-memory", default="0:13GiB,1:34GiB,2:13GiB,3:12GiB")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    st = Student(a)
    names = list(st.rev)
    ledger = Ledger(out / "ledger.jsonl")
    rng = random.Random(a.seed)
    t0 = time.time()
    r0 = st.replay()
    ledger.log("replay", round=0, D_fail=r0["D_fail"], R_ok=r0["R_ok"], H_mean=r0["H_mean"], sizes={k: len(v) for k, v in st.sets.items()})
    print(json.dumps({"round": 0, **{k: r0[k] for k in ("D_fail", "R_ok", "H_mean")}}), flush=True)
    stack: list[Delta] = []
    cur = r0
    for rnd in range(1, a.rounds + 1):
        fails = [i for i, v in enumerate(cur["vals"]["D"]) if v > 0]
        rng.shuffle(fails)
        eff = st.walk(fails[: a.max_fail])
        new = choose(eff, names, a.k, a.beta, st.rev, a.lam_rel)
        st.apply(new)
        nxt = st.replay()
        ok = (nxt["D_fail"] < cur["D_fail"] and nxt["H_mean"] <= r0["H_mean"] + a.h_tol
              and nxt["R_ok"] >= r0["R_ok"] - a.r_tol)
        rec = {"round": rnd, "accepted": ok, "walked": eff["counts"], "new_writers": len(new),
               **{k: nxt[k] for k in ("D_fail", "R_ok", "H_mean")}, "seconds": round(time.time() - t0)}
        print(json.dumps(rec), flush=True)
        ledger.log("round", **rec)
        if not ok:
            st.apply(new, sign=-1.0)
            break
        stack += new
        p = Patch("revert_records/awake", {"round": rnd, "k_per_round": a.k, "beta": a.beta,
                                            "records": sum(int((d.V != 0).sum()) for d in stack)},
                  list(stack), parent=st.p0.id,
                  hypothesis="awake surgery: iterated walk-guided partial reverts on remaining practice failures")
        d = p.save(Path(a.patches))
        ledger.log("checkpoint", round=rnd, patch=p.id, path=str(d))
        print("saved", d, flush=True)
        cur = nxt


if __name__ == "__main__":
    main()
