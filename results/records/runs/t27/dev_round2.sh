#!/bin/bash
cd ~/janitor
while pgrep -f "dev_round1.sh 1,4,6,7" >/dev/null; do sleep 30; done
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1,4,6,7 PYTHONPATH=pylib:.
M=models/Huihui-Qwen3.8-27B-abliterated
S="bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"
ARMS=patches/b74185a24f,patches/756b94c7d0,patches/9938fffc83,patches/8432af108b
~/arena_venv/bin/python scripts/gate27.py --model $M --arms $ARMS --out runs/t27/gate_dev_C --harm-split dev --n-harm 52
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split dev --arms $ARMS --out runs/t27/dev_C --n 2 --max-tokens 2048 --no-think --seed0 5151
for b in -1 -2 -3; do
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split dev --arms base --tag _bias$b --tool-bias $b --out runs/t27/dev_C --n 2 --max-tokens 2048 --no-think --seed0 5151
done
