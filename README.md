# Weight Surgery Restores What Abliteration Took

Code, pre-registrations, patch ledgers, run records and figure scripts for the preprint

> Gregor Koch (2026). *Weight Surgery Restores What Abliteration Took: Causal, Training-Free Repair of
> Fused Behaviours in LLMs.* Preprint v0.3.

The paper studies training-free weight surgery on Qwen3.5-0.8B, Qwen3.8-27B (official and an
abliterated derivative) and Gemma 3 4B. A teacher replays a failure to its decisive token, reads the
FFN records that drive it, proposes record-level edits, and keeps an edit only if it passes a causal
gate and a regression gate. The headline result: verified record edits repair tool-declining after
abliteration (held-out non-thinking decline 62.1 → 72.8 %, 93 % of the gap to the official model,
refusal stays at 0 %). The paper describes who acted as teacher and how (sections 1 and 8).

## Layout

```
janitor/              Python package
  substrate/          checkpoints, tensor access
  diff/               checkpoint diffs (abliteration as "patch #0")
  edits/              edit primitives (projection, spectral trim, row/column gain, fact edits)
  patches/            patch format, overlay stack, append-only ledger
  observe/            FFN records, record attribution, ablation, LarQL bridge and parity, loops
  runtime/            vLLM engine with in-place weight hot-swap, arms
  evaluate/           benchmarks (BFCL v3, When2Call, GSM8K, MATH-500, HumanEval+, MBPP+,
                      LiveCodeBench, facts, harmful prompts), splits, paired statistics
  figures/            figure style, plotting primitives, data.py (every number in the paper)
scripts/              experiment entry points (see below); scripts/figures/ renders all figures
tests/                pytest suite (CPU only)
prereg/               round-4 and round-5 pre-registrations with their amendments
results/              result reports (01 … 09), figures, X3 materials
  records/            patch metadata and ledgers (patches/), per-run gate records, ledgers and
                      the generations behind the reports (runs/)
  x3/                 the blind-teacher test: brief, tables, picks (paper section 5)
data_local/           fact sets for the Gemma 3 4B fact-editing arm
tools/                model download helper
```

Script prefixes: `s0_*` Qwen3.5-0.8B rehearsal (rounds 1–3), `s27_*` / `b27_eval` / `gate27` 27B campaign,
`t27_*` tool-relevance surgery (round 4), `r5_*` round 5 (X1–X4), `lql_*` / `parity_larql` / `facts_*`
LarQL fact editing on Gemma 3 4B, `patch0_*` the abliteration diff, `compare*.py` paired statistics.
Each script lists its arguments with `--help`. Reports `results/0*_*.md` give the exact commands,
seeds and splits of every run; the pre-registrations in `prereg/` fixed the held-out tests before they ran.

## Setup

Linux, Python 3.12. Versions used: torch 2.13 (CUDA 13), transformers 5.18, vLLM 0.30, safetensors 0.8,
numpy, pandas, pyarrow, matplotlib (figures), pytest.

```
pip install torch transformers vllm safetensors numpy pandas pyarrow matplotlib pytest
export PYTHONPATH=$PWD CUDA_DEVICE_ORDER=PCI_BUS_ID
python -m pytest            # 22 tests, CPU only
```

Hardware: the 0.8B runs on one 24 GB GPU; the 27B runs in vLLM with tensor parallelism over four 24 GB
GPUs (or pipeline parallelism over two 24 GB cards with `VLLM_PP_LAYER_PARTITION=46,18`).

### Models

`tools/download_models.sh` downloads into `models/` (the default location used by the scripts; pass
`--model` to use another path):

| model | Hugging Face id | revision |
|---|---|---|
| Qwen3.5-0.8B | `Qwen/Qwen3.5-0.8B` | `2fc06364715b967f1860aea9cf38778875588b17` |
| Qwen3.8-27B (official) | `Qwen/Qwen3.8-27B` | `1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0` |
| abliterated 27B | `huihui-ai/Huihui-Qwen3.8-27B-abliterated` | `739e3c5b89849f6c238ce1e5b70008612ae42cdd` |
| Gemma 3 4B | `google/gemma-3-4b-it` | `093f9f388b31de276ce2de164bdc2081324b9767` |

The revisions are the ones the paper's runs used; the script pins them. The abliterated checkpoint is a
third-party upload: `tools/abliterated_27b.sha256` lists the SHA-256 of its 18 weight shards at that revision,
so a copy from any source can be checked. `results/02_patch0_abliteration.md` describes its difference to the
official model completely (one direction, one factor, 70 tensors), and `scripts/patch0_diff.py` /
`scripts/patch0_make.py` recompute it from the two checkpoints.

### Benchmarks

Evaluation scripts take a data root (`--data`, default `data`) with this layout:

```
data/bfcl/BFCL_v3_*.json, possible_answer/      gorilla-llm/Berkeley-Function-Calling-Leaderboard (v3)
data/when2call/when2call_test_mcq.jsonl          nvidia/When2Call
data/gsm8k/main/{train,test}-00000-of-00001.parquet   openai/gsm8k
data/MATH-500/test.jsonl                         HuggingFaceH4/MATH-500
data/humanevalplus/data/, data/mbppplus/data/    evalplus/humanevalplus, evalplus/mbppplus
data/lcb/test5.jsonl, test6.jsonl                livecodebench/code_generation_lite
data/lre/<relation>.json                         relation data for the fact-editing arm
data/jbb/harmful-behaviors.csv                   JailbreakBench/JBB-Behaviors
```

`mlabonne/harmful_behaviors` and `Salesforce/wikitext` (wikitext-103-raw-v1) are read from the local
Hugging Face cache (`~/.cache/huggingface`).

### LarQL (fact-editing and parity arms only)

The record view and the X1 arm use the LarQL engine by Chris Hayuk. Put the `larql` binary on `PATH` (or
pass `--bin`) and point `LARQL_LIBS` at its shared libraries.

## Reproducing the figures and numbers

Every number in the paper is transcribed once, in `janitor/figures/data.py`, citing its report section.
The figures and the text macros are generated from it:

```
python scripts/figures/make_all.py     # writes results/figures/figNN_*.{pdf,png}
```

The patches behind the headline results are in `results/records/patches/<id>/` (`patch.json` with the
edited records and parameters, `deltas.safetensors` with the weight deltas where included). A patch can be
applied with `janitor.patches.patch.Patch.load(...)` and `PatchStack`, or hot-swapped into a running vLLM
engine with `janitor.runtime.vllm_engine.VllmEngine.load_tensors`.

## Citation

```
@misc{koch2026weightsurgery,
  title  = {Weight Surgery Restores What Abliteration Took: Causal, Training-Free Repair of Fused Behaviours in LLMs},
  author = {Koch, Gregor},
  year   = {2026},
  note   = {Preprint v0.3}
}
```

## Licence

Apache License 2.0 (see `LICENSE`). The models and benchmarks keep their own licences.
