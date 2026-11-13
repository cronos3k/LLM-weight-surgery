"""Cross-check the native record view against LarQL EXPLAIN INFER on the same prompt (Gemma 3 4B).
Prints, per layer, the top-k features by |gate pre-activation| at the last token (LarQL's "gate=" column)."""
import json
import sys

import torch

from janitor.observe.hf_capture import load_hf
from janitor.observe.records import decoder_layers

model_dir, prompt = sys.argv[1], sys.argv[2]
k = int(sys.argv[3]) if len(sys.argv) > 3 else 3
model, tok = load_hf(model_dir, device_map=sys.argv[4] if len(sys.argv) > 4 else "cuda:0", dtype=torch.float32)
gates = {}
hs = []
for l, layer in enumerate(decoder_layers(model)):
    hs.append(layer.mlp.gate_proj.register_forward_hook(lambda m, i, o, l=l: gates.__setitem__(l, o[0, -1].float().cpu())))
ids = tok(prompt, return_tensors="pt").input_ids.to(model.device)
with torch.no_grad():
    out = model(input_ids=ids)
p = out.logits[0, -1].float().softmax(-1)
top = p.topk(5)
print("dense:", [(tok.decode([i]), round(float(v) * 100, 2)) for v, i in zip(top.values, top.indices)])
res = {}
for l in sorted(gates):
    g = gates[l]
    idx = g.abs().topk(k).indices.tolist()
    res[l] = [(j, round(float(g[j]), 1)) for j in idx]
    print(f"L{l}: " + "  ".join(f"F{j} gate={v:+.1f}" for j, v in res[l]))
json.dump(res, open("runs/parity_native.json", "w"))
