"""Write a text-only copy of a qwen3_5 checkpoint with plain HF keys (model.layers.*, model.embed_tokens,
lm_head) so tools that expect Qwen2-style names (LarQL's FFN extraction) can read it. Vision and MTP
tensors are dropped; config is flattened from text_config. Files are copied, never linked."""
import argparse
import json
import shutil
from pathlib import Path

from safetensors.torch import save_file

from janitor.substrate.checkpoint import SafetensorsCheckpoint

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--dst", required=True)
ap.add_argument("--shard-gb", type=float, default=4.0)
a = ap.parse_args()
src, dst = Path(a.src), Path(a.dst)
dst.mkdir(parents=True, exist_ok=True)
ck = SafetensorsCheckpoint(src)
cfg = json.loads((src / "config.json").read_text())
tc = cfg.get("text_config", cfg)
tc = {**tc, "architectures": ["Qwen3_5ForCausalLM"], "model_type": tc.get("model_type", "qwen3_5_text")}
(dst / "config.json").write_text(json.dumps(tc, indent=1))
for f in ["tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt", "chat_template.jinja", "generation_config.json"]:
    if (src / f).exists():
        shutil.copyfile(src / f, dst / f)
wmap, shard, size, idx = {}, {}, 0, 0
names = [n for n in ck.names() if n.startswith("model.language_model.") or n == "lm_head.weight"]


def flush():
    global shard, size, idx
    if shard:
        fn = f"model-{idx:05d}.safetensors"
        save_file(shard, str(dst / fn))
        for k in shard:
            wmap[k] = fn
        idx += 1
        shard, size = {}, 0


for n in names:
    new = n.replace("model.language_model.", "model.")
    t = ck.get(n)
    shard[new] = t
    size += t.numel() * t.element_size()
    if size > a.shard_gb * 1e9:
        flush()
if "lm_head.weight" not in names and tc.get("tie_word_embeddings"):
    pass  # tied: tools read embed_tokens
flush()
(dst / "model.safetensors.index.json").write_text(json.dumps({"metadata": {}, "weight_map": wmap}, indent=1))
print(json.dumps({"tensors": len(wmap), "shards": idx}))
