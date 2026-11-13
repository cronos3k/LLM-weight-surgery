"""Round 5 X1 step 1: Gemma 3 4B base T0 accuracy (HF forward, greedy first token) for every LRE factual
relation, and the pre-registered choice: the 4 relations with the most subjects among those with T0
accuracy in [40 %, 90 %] (capped at 200 subjects later)."""
import argparse
import glob
import json
from pathlib import Path

import torch

from janitor.evaluate.facts import first_token_correct, load_lre
from janitor.observe.hf_capture import load_hf

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="google/gemma-3-4b-it")
ap.add_argument("--data", default="data")
ap.add_argument("--device", default="cuda:0")
ap.add_argument("--out", default="runs/r5/x1/select.json")
a = ap.parse_args()
model, tok = load_hf(a.model, device_map=a.device, dtype=torch.float32)
res = {}
with torch.no_grad():
    for f in sorted(glob.glob(f"{a.data}/lre/*.json")):
        rel = Path(f).stem
        if rel == "index":
            continue
        R = load_lre(a.data, rel)
        ok = 0
        for s, o in R["facts"]:
            ids = tok(R["templates"][0].format(s), return_tensors="pt").input_ids.to(a.device)
            ok += first_token_correct(tok.decode([int(model(input_ids=ids).logits[0, -1].argmax())]), o)
        res[rel] = {"subjects": len(R["facts"]), "t0_acc": ok / len(R["facts"]), "t0": R["templates"][0]}
        print(rel, res[rel], flush=True)
elig = sorted((r for r in res if 0.40 <= res[r]["t0_acc"] <= 0.90), key=lambda r: -res[r]["subjects"])
out = {"relations": res, "eligible": elig, "chosen": elig[:4]}
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(out, indent=1))
print("chosen", out["chosen"])
