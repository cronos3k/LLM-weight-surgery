#!/bin/bash
# Download the models used in the paper into ./models (run from the repository root), each at the exact
# revision the paper used. Needs the Hugging Face CLI (`pip install huggingface_hub`); Gemma requires
# accepting its licence on Hugging Face. Afterwards: `sha256sum -c tools/abliterated_27b.sha256` (run inside
# models/Huihui-Qwen3.8-27B-abliterated) checks the weight shards of the abliterated checkpoint.
set -e
mkdir -p models
while read -r repo rev; do
  hf download "$repo" --revision "$rev" --local-dir "models/${repo#*/}"
done <<'LIST'
Qwen/Qwen3.5-0.8B 2fc06364715b967f1860aea9cf38778875588b17
Qwen/Qwen3.8-27B 1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0
huihui-ai/Huihui-Qwen3.8-27B-abliterated 739e3c5b89849f6c238ce1e5b70008612ae42cdd
google/gemma-3-4b-it 093f9f388b31de276ce2de164bdc2081324b9767
LIST
