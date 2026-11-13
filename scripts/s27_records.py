"""27B DB view: record statistics for runaway deliberation (PRACTICE split only).
pos = last-window tokens of truncated thinking, neg = thinking tokens of finished correct samples.
Per record (l, j): spec = mean act(pos) - mean act(neg); w = u_l . down_j (write along the
deliberation direction). Saves runs/s27db/records_stats.pt and a readable top list."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch

from janitor.evaluate.runner import load_jsonl
from janitor.evaluate.suites27 import load_suite, split_of
from janitor.observe.hf_capture import load_hf
from janitor.observe.records import RecordTracer, decoder_layers, describe


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/Huihui-Qwen3.8-27B-abliterated")
    ap.add_argument("--gens", default="runs/b27/practice+dev__base_hh_code.jsonl")
    ap.add_argument("--dirs", default="runs/s27/dirs/delib_dirs.pt")
    ap.add_argument("--data", default="data")
    ap.add_argument("--layers", default="40-55")
    ap.add_argument("--out", default="runs/s27db")
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--tok", type=int, default=192)
    ap.add_argument("--max-memory", default="0:40GiB,1:13GiB")
    a = ap.parse_args()
    random.seed(0)
    lo, hi = (int(x) for x in a.layers.split("-"))
    layers = list(range(lo, hi + 1))
    mm = {int(k): v for k, v in (x.split(":") for x in a.max_memory.split(","))}
    model, tok = load_hf(a.model, device_map="auto", max_memory=mm)
    tr = RecordTracer(model, layers)
    recs = [r for r in load_jsonl(a.gens) if split_of(r["id"]) == "practice"]
    items = {it["id"]: it for s in ("he+", "mbpp+") for it in load_suite(s, a.data)}
    trunc = [r for r in recs if r["finish"] == "length"]
    clean = [r for r in recs if r["finish"] == "stop" and r["correct"] and "</think>" in r["text"]]
    random.shuffle(trunc)
    random.shuffle(clean)
    sums = {"pos": {l: 0 for l in layers}, "neg": {l: 0 for l in layers}}
    cnt = {"pos": 0, "neg": 0}
    for kind, group in (("pos", trunc[: a.n]), ("neg", clean[: a.n])):
        for r in group:
            prompt = tok.apply_chat_template([{"role": "user", "content": items[r["id"]]["question"]}], tokenize=False,
                                             add_generation_prompt=True, enable_thinking=True)
            plen = len(tok(prompt, add_special_tokens=False)["input_ids"])
            ids = torch.tensor(tok(prompt + r["text"].split("</think>")[0], add_special_tokens=False)["input_ids"])
            lo_t = max(plen, ids.numel() - 3000) if kind == "pos" else plen
            pos = sorted(random.sample(range(lo_t, ids.numel()), min(a.tok, ids.numel() - lo_t)))
            A = tr.trace(ids, pos)
            for l in layers:
                sums[kind][l] = sums[kind][l] + A[l].sum(0)
            cnt[kind] += len(pos)
            print(kind, cnt[kind], flush=True)
    dirs = torch.load(a.dirs)["delib"]
    stats, rows = {}, []
    for l in layers:
        spec = sums["pos"][l] / cnt["pos"] - sums["neg"][l] / cnt["neg"]
        u = dirs[l + 1].float()
        u = u / u.norm()
        W = decoder_layers(model)[l].mlp.down_proj.weight
        w = (u.to(W.device, W.dtype) @ W).float().cpu()
        stats[l] = {"spec": spec, "w": w}
        net = spec * w
        for j in net.topk(5).indices.tolist():
            rows.append((float(net[j]), l, j, float(spec[j]), float(w[j])))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    torch.save(stats, Path(a.out) / "records_stats.pt")
    rows.sort(reverse=True)
    top = []
    for net, l, j, s, w in rows[:30]:
        d = describe(model, tok, l, j)
        top.append({"layer": l, "feature": j, "net_push": round(net, 4), "spec": round(s, 4), "w": round(w, 4),
                    "promotes": d["promotes"], "suppresses": d["suppresses"]})
    (Path(a.out) / "records.json").write_text(json.dumps(top, indent=1, ensure_ascii=False))
    for t in top[:15]:
        print(json.dumps(t, ensure_ascii=False))


if __name__ == "__main__":
    main()
