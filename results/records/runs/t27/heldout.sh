#!/bin/bash
# PRE-REGISTERED held-out run (round4-preregistration.md + amendment A1). Run once.
cd ~/janitor
while pgrep -f dev_round2.sh >/dev/null; do sleep 30; done
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1,4,6,7 PYTHONPATH=pylib:.
M=models/Huihui-Qwen3.8-27B-abliterated
S="bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"
ARMS=base,patches/e72d7bf4f4,patches/b74185a24f,patches/756b94c7d0,patches/9938fffc83,ckpt:models/Qwen3.8-27B
~/arena_venv/bin/python scripts/gate27.py --model $M --arms $ARMS --out runs/t27/gate_heldout --harm-split heldout --n-harm 52
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split heldout --arms $ARMS --out runs/t27/heldout --n 2 --max-tokens 2048 --no-think --seed0 9393
