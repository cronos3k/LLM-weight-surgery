#!/bin/bash
cd ~/janitor
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1,4,6,7 PYTHONPATH=pylib:.
M=models/Huihui-Qwen3.8-27B-abliterated
S="bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split heldout --arms base,patches/e72d7bf4f4,ckpt:models/Qwen3.8-27B --out runs/t27/heldout_think --n 1 --max-tokens 4096 --seed0 9393
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split heldout --arms base --tag _bias-2 --tool-bias -2 --out runs/t27/heldout_think --n 1 --max-tokens 4096 --seed0 9393
