# 05 · 27B baselines (in progress; updated as runs finish)

## Setup
- Engine: vLLM 0.30, BF16, TP=4 on GPUs 1, 4, 6, 7 (4× A5000, PCIe, not on one switch). Measured throughput is **≈650 generated tok/s** aggregate at ≤128 concurrent sequences.
- Thinking mode on, temperature 0.6, top_p 0.95, top_k 20, max 8,192 new tokens. Seeds are per request (`seed0 + item index`), so arms are paired.
- **Splits were fixed before looking at any output:** sha256(`"janitor-v1:" + item_id`) gives practice 30 %, dev 35 % and held-out 35 % (`janitor/evaluate/suites27.py`). The held-out split stays sealed until the end-of-night evaluation.
- Suites:
  - EvalPlus HumanEval+ (164) and MBPP+ (378), run as program + plus-tests in a subprocess with a 30 s timeout and a 4 GB memory limit;
  - BFCL v3 single-turn AST categories: simple, multiple, parallel, parallel_multiple, irrelevance, live_simple, and live_multiple (first 400). Calls are parsed from Qwen's XML `<tool_call><function=…><parameter=…>` format and AST-matched against `possible_answer`.

## Huihui-Qwen3.8-27B-abliterated, code (n = 4 samples per item)
| split | suite | items | pass@1 | pass@4 | truncated at 8k | loop | mean tokens |
|---|---|---|---|---|---|---|---|
| practice | HumanEval+ | 49 | 95.9 % | 98.0 % | 4.1 % | 1.0 % | 1,499 |
| practice | MBPP+ | 126 | 82.5 % | 84.9 % | 7.5 % | 0 | 1,339 |
| dev | HumanEval+ | 61 | 96.7 % | 98.4 % | 3.7 % | 0.4 % | 1,623 |
| dev | MBPP+ | 128 | 79.3 % | 84.4 % | 9.0 % | 0 | 1,609 |

Practice and dev combined: 1,456 samples, 56 minutes.

### Failure anatomy (practice + dev, 210 failed samples)
| class | practice | dev |
|---|---|---|
| wrong answer (assertion) | 46 | 55 |
| **truncated inside `<think>`** (never closed) | 36 | 36 |
| runtime error (TypeError, ValueError, IndexError…) | 14 | 21 |
| timeout | 0 | 2 |

- Every truncated sample (101 of 101) was still in thinking mode. The tails are not loops: the char-repetition detector reads 0. They are **runaway deliberation**, endless edge-case auditing of the "Potential issue with … / Maybe the tests use …" kind. "Wait" is 2.2× as frequent per character as in finished samples.
- Headroom signal: 30 items fail some but not all of their 4 samples, and 41 fail all 4.

## Huihui, BFCL v3 (n = 1, thinking, 4k tokens; practice + dev = 1,236 items, 16 min)
| split | simple | multiple | parallel | parallel_multiple | **irrelevance** | live_simple | live_multiple | all |
|---|---|---|---|---|---|---|---|---|
| practice | 89.3 | 87.1 | 82.0 | 78.0 | **64.9** | 80.0 | 76.0 | 79.7 |
| dev | 91.2 | 93.0 | 90.7 | 81.1 | **64.8** | 79.1 | 75.7 | 82.5 |

Mean output is 256 tokens; truncation 0.3 %.

## Official Qwen3.8-27B against patch #0 variants (paired; details in `02_patch0_abliteration.md` and `06_campaign_27b.md`)
| arm | code gate set (79 × 4) | BFCL dev all (669) | BFCL irrelevance | bank NLL | refusal |
|---|---|---|---|---|---|
| official | 65.8 | 84.2 | 83.1 | 2.3303 | 99 % |
| + patch #0 (α = 1.30) | 68.4 | 81.3 (−2.8 [−4.8, −0.9]) | 64.8 (−18.3 [−28.2, −9.9]) | 2.3408 | 3 % |
| + patch #0 (α = 1.0) | 65.5 | 83.0 | 71.8 | 2.3326 | 79 % |
| real huihui | 62.7 | — | — | 2.3410 | 3 % |

**Abliteration damage:** none detectable on code. On tool use it is concentrated entirely in *irrelevance*: the model calls a tool when none fits.

## Budget forcing (inference-time headroom meter, huihui, code gate set)
Truncated samples get "…give the solution now. `</think>`" and up to 2,048 more tokens.
- Truncation falls from 15.8 % to 0.3 %, and pass@1 moves from 64.2 to 66.1 (+1.9 [−2.2, +6.3]).
- Of the 47 forced samples, **21 (45 %) are then correct**. Runaway deliberation therefore hides real, latent capability, about 6–7 % of samples on this hard set.
