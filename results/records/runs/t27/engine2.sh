#!/bin/bash
cd ~/janitor
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0,2,3,5 PYTHONPATH=pylib:. JANITOR_SWAP_CHUNK=2 JANITOR_GPU_MEM=0.85
M=models/Huihui-Qwen3.8-27B-abliterated
S="bfcl:irrelevance|live_irrelevance|live_relevance|simple|multiple|parallel|parallel_multiple|live_simple|live_multiple"
E="--model $M --data data --suites $S --n 2 --max-tokens 2048 --no-think"
~/arena_venv/bin/python scripts/b27_eval.py $E --split heldout --arms base --tag _e2 --out runs/t27/heldout_bias --seed0 9393
for b in -1 -2; do ~/arena_venv/bin/python scripts/b27_eval.py $E --split heldout --arms base --tag _bias$b --tool-bias $b --out runs/t27/heldout_bias --seed0 9393; done
~/arena_venv/bin/python scripts/gate27.py --model $M --arms patches/4632780fc9,patches/770dfe7d42 --out runs/t27/gate_dev_awake --harm-split dev --n-harm 52
~/arena_venv/bin/python scripts/b27_eval.py $E --split dev --arms patches/4632780fc9,patches/770dfe7d42 --out runs/t27/dev_awake --seed0 5151
~/arena_venv/bin/python scripts/b27_eval.py --model $M --data data --suites "$S" --split heldout --arms base,patches/e72d7bf4f4,ckpt:models/Qwen3.8-27B --out runs/t27/heldout_think --n 1 --max-tokens 4096 --seed0 9393
