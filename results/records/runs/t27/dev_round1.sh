#!/bin/bash
# usage: dev_round1.sh GPUS TAG ARMS
cd ~/janitor
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$1 PYTHONPATH=pylib:.
M=models/Huihui-Qwen3.8-27B-abliterated
S="bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"
~/arena_venv/bin/python scripts/gate27.py --model $M --arms $3 --out runs/t27/gate_dev_$2 --harm-split dev --n-harm 52
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split dev --arms $3 --out runs/t27/dev_$2 --n 2 --max-tokens 2048 --no-think --seed0 5151
