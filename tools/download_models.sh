#!/bin/bash
# Download the models used in the paper into ./models (run from the repository root).
# Needs the Hugging Face CLI (`pip install huggingface_hub`); Gemma requires accepting its licence on Hugging Face.
set -e
mkdir -p models
for m in Qwen/Qwen3.5-0.8B Qwen/Qwen3.8-27B huihui-ai/Huihui-Qwen3.8-27B-abliterated google/gemma-3-4b-it; do
  hf download "$m" --local-dir "models/${m#*/}"
done
