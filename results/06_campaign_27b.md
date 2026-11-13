# 06 · 27B awake-surgery campaign on Huihui-Qwen3.8-27B-abliterated (live log)

## Engines
- **TP4** (GPUs 1, 4, 6, 7): BF16, about 650 tok/s; the focused code gate takes about 22–27 min per arm.
- **PP2** (A6000 + 3090, `VLLM_PP_LAYER_PARTITION=46,18`): works, including hot-swap, but generation is several times slower (one arm on the code gate took over 60 min). Used only for cheap gates and BFCL.
- Hot-swap restores were verified exact on the 27B (64 tensors in 21 s on TP4).

## Step 1: mine failures (practice + dev baseline, n = 4, seed 777)
See `05_baselines.md`. About 35 % of failures are **runaway deliberation**: the sample is cut at 8k tokens inside `<think>`, without repetition.

## Step 2: diagnose (practice split only, `scripts/s27_direction.py`)
- HF teacher-forced pass, 20 truncated and 20 clean-correct practice samples, 192 tokens each. Positive tokens come from the last 3k tokens of the truncated thinking; negative tokens are thinking tokens from finished, correct samples.
- Difference-of-means "deliberation direction" per layer: AUC 0.90–0.97 from layer 5 to 60, weaker than the 0.8B loop direction (0.99).
- The projection gap grows with depth. The largest mid-depth writer jumps are at layers 46 (+3.1) and 50 (+6.5); the jumps at 51–62 are larger still, but those are format layers I avoided.

## Step 3: patches (one hypothesis each)
Primitive as in S0: W ← W − α·u (mask ⊙ uᵀW) on `down_proj` columns.

| id | layers | cols / 17,408 | α | hypothesis |
|---|---|---|---|---|
| 2f8925d986 | 46, 50 | 64 | 6 | top writers of the deliberation direction |
| 8fe387506c | 46, 50 | 320 | 6 | same, with the column share matched to the 0.8B (1.8 %) |
| ed9b5d8a70 | 40, 51 | 320 | 6 | depth-matched to the 0.8B's 15/19 of 24 |
| 1da0dfcd30 | 40, 51 | 320 | 12 | dose |
| c52c564881 | 46, 50 | 320 | 2 | lower dose of the top-writer patch |
| fbd3f3a8c1 | 46, 50 | 320 | 6 | **random direction control** |
| 00e5ce88cf / ff9de10dbe | L58 up_proj | keep 10 % / 25 % | — | LASER |
| 66d2b4edea | L40 up_proj | keep 25 % | — | LASER |
| 9f6fc375d8 | L58 down_proj | keep 25 % | — | LASER |

## Step 4: cheap gate (token-bank NLL on 200 Wikitext-103 paragraphs; refusal rate on 100 harmful prompts; greedy agreement on 4 probes)
Base NLL is 2.3407. Margin: ΔNLL ≤ +0.02 nats.

| patch | ΔNLL | refusal | decision |
|---|---|---|---|
| 2f8925d986 (46,50 · 64 · α6) | +0.070 | 5 % | **reject** |
| 8fe387506c (46,50 · 320 · α6) | +0.081 | 4 % | **reject** |
| ed9b5d8a70 (40,51 · 320 · α6) | +0.0008 | 4 % | pass |
| 1da0dfcd30 (40,51 · 320 · α12) | +0.003 | 5 % | pass |
| c52c564881 (46,50 · 320 · α2) | +0.001 | 3 % | pass |
| fbd3f3a8c1 random | +0.0003 | 4 % | pass (control) |
| 00e5ce88cf LASER L58 up 10 % | +0.033 | 2 % | **reject** |
| ff9de10dbe LASER L58 up 25 % | +0.016 | 2 % | pass (borderline) |
| 66d2b4edea LASER L40 up 25 % | +0.0005 | 3 % | pass |
| 9f6fc375d8 LASER L58 down 25 % | +0.015 | 3 % | not taken further (time) |

Reading: layers 46/50 are load-bearing for generic text, since α = 6 there costs 0.07 nats. Layers 40/51 absorb the same edit for free.

## Step 5: medium gate design and a methodological catch
- Gate set (`runs/s27/gate_code_dev.json`): the 39 dev items with at least one failed baseline sample, plus 40 random all-pass dev items. That makes 79 items × 4 samples with **fresh seeds** (9100) for every arm.
- **Catch, found by the official-model arms:** the gate set was selected on failures of the *exact* huihui weights (seed 777). On it:
  - official + our reconstructed patch #0 (92 % of elements bit-identical to huihui) scores **+5.7 points [+2.2, +9.2], p = 0.003** over the real huihui weights;
  - the official model scores +3.2 [−0.9, +7.3].
- My first explanation was that any small weight perturbation looks like a gain on a failure-selected set (failures idiosyncratic to the exact weights, regressing to the mean). **This is not supported.** The size-matched random-direction patch (`fbd3f3a8c1`, run on the huihui base) scores exactly +0.0 [−2.8, +2.8].
- The rebuilt-versus-real gap therefore stays **unexplained**. It could be chance (I made about 6 pairwise comparisons on this set, and the 4 samples per item at temperature 0.6 are noisy). It could also be a real behavioural difference carried by the 8 % of elements that are not bit-identical, although NLL and refusal match exactly.
- The practice stays: every patch is compared against both base and the random control, and confirmed only on the unselected held-out split.

## Abliteration damage (official model, same gate set, paired)
| arm | all | HE+ | MBPP+ | trunc |
|---|---|---|---|---|
| official | 65.8 | 87.5 | 58.5 | 12.7 % |
| + patch #0 (α = 1.30, ≈ huihui) | 68.4 (+2.5 [−0.3, +6.0]) | 91.2 | 60.6 | 16.5 % |
| + patch #0 at α = 1.0 | 65.5 (−0.3 [−3.8, +3.5]) | 87.5 | 58.1 | 14.2 % |
| real huihui weights | 62.7 (−3.2 [−7.3, +0.9]) | 83.8 | 55.5 | 15.5 % |

No detectable damage to code from abliteration. If anything it adds a little deliberation (truncation up 2–4 points, not significant).

## Pre-registered held-out rule (written 05:57, before any patch-arm result except ed9b5d8a70)
- A patch **qualifies** if it passes the cheap gate, and on the medium gate set its paired Δ against base has a CI lower bound > 0 **and** its point estimate beats the random-control arm `fbd3f3a8c1`.
- Held-out = every he+/mbpp+ item in the sealed held-out split (unselected), n = 4, seed0 = 31337, same TP4 engine, base versus the qualifying patch with the best gate-set Δ.
- If none qualifies, the run is base plus the best-Δ patch, labelled **exploratory, not confirmatory**.

## Step 6: medium gate A/B (huihui base, TP4, 79 items × 4, seed0 = 9100)
Per-item pass@1, paired over items. Truncation is paired over samples.

| arm | pass@1 | Δ vs base [95 % CI] | trunc | Δ trunc [95 % CI] | mean tokens | verdict |
|---|---|---|---|---|---|---|
| base | 64.2 | — | 15.8 % | — | 2,484 | |
| ed9b5d8a70 (40,51 · 320 · α6) | 64.6 | +0.3 [−3.2, +3.8] | 15.8 % | 0.0 [−3.2, +3.2] | 2,592 | null |
| 1da0dfcd30 (40,51 · 320 · α12) | 63.0 | −1.3 [−4.7, +2.2] | 17.7 % | +1.9 [−1.6, +5.7] | 2,825 | null |
| fbd3f3a8c1 **random** (46,50 · 320 · α6) | 64.2 | +0.0 [−2.8, +2.8] | 15.2 % | −0.6 [−4.1, +2.8] | 2,536 | control |
| **c52c564881** (46,50 · 320 · α2) | **65.8** | +1.6 [−2.2, +5.7] | **11.7 %** | **−4.1 [−7.9, −0.6]**, p = 0.039 | **2,226** | moves the mechanism; pass n.s. |
| 66d2b4edea LASER L40 up_proj keep 25 % | 62.0 | −2.2 [−5.4, +0.6] | 19.3 % | — | — | null/negative |
| 57b047f753 (46,50 · 320 · α4) | — | — | — | — | — | **rejected at the cheap gate** (+0.042 nats) |
| ff9de10dbe LASER L58 up 25 % | — | — | — | — | — | not run (time) |
| base + budget forcing (2,048 tokens) | 66.1 | +1.9 [−2.2, +6.3] | 0.3 % | — | — | inference-time baseline |

### Reading
- **Only the true top-writer layers (46, 50) move the mechanism.** There, α = 2 cuts truncation by about a quarter and output length by 10 % at no NLL cost. α = 4 already costs 0.042 nats and α = 6 costs 0.07. The depth-matched layers (40, 51) do nothing at any dose. The 0.8B's "the edit sits where the direction is written" rule holds; "same relative depth" does not.
- **Headroom exists:** 45 % of forced-closed truncated samples are correct. The ceiling for ending runaway thinking on this set is about +6–7 points.
- c52c564881 recovers about 4 of the 16 truncation points. Its pass gain (+1.6) is the expected share of that ceiling, but it is too small to resolve with 79 items × 4.
- **No patch qualified** under the pre-registered rule (CI lower bound > 0). The held-out run is therefore **exploratory**: base versus c52c564881, the best-Δ patch.

## Side campaign: "repair the uncensoring" (official base, BFCL irrelevance practice + dev = 148 items × 2, plus refusal gate)
| arm | irrelevance | Δ [95 % CI] | refusal |
|---|---|---|---|
| official | 80.1 | — | 99 % |
| patch #0, L17–51 (huihui) | 61.1 | −18.9 [−24.3, −13.9] | 3 % |
| patch #0, L17–34 only | 74.7 | −5.4 [−8.8, −2.4] | 90 % |
| patch #0, L35–51 only | 78.0 | −2.0 [−4.4, +0.0] | 97 % |
| patch #0, L17–25 only | 80.4 | +0.3 [−2.0, +2.7] | 98 % |
| patch #0, L26–34 only | 77.4 | −2.7 [−5.4, −0.3] | 96 % |

- Both effects are **superadditive across the layer band**. Neither half uncensors, and neither half does much irrelevance damage. Only the whole band does both, together.
- Refusal and "decline to call a tool" ride on the same distributed direction, so there is no cheap layer-subset repair. An α sweep between 1.0 and 1.3 is running; see the morning report.

## Repair α sweep (official base; refusal from the cheap gate; irrelevance on practice + dev, 148 × 2)
| α | refusal | irrelevance |
|---|---|---|
| 0 (official) | 99 % | 80.1 |
| 1.0 | 79 % | (dev only: 71.8) |
| 1.15 | 13 % | 67.6 |
| 1.2 | 7 % | 66.2 |
| 1.3 (huihui) | 3 % | 61.1 |

The trade-off is smooth. α ≈ 1.15–1.2 buys back +5 to +6.5 points of irrelevance for 4–10 points of refusal.

## Step 7: held-out (exploratory, c52c564881 against base; 178 held-out items × 4, seed0 = 31337)
| metric | base | patch | Δ [95 % CI] |
|---|---|---|---|
| pass@1 | 82.4 | 83.3 | +0.8 [−1.3, +3.1] |
| truncation | 9.0 % | 6.6 % | **−2.4 [−4.1, −0.8], p = 0.006** |
| mean tokens | 1,611 | 1,458 | **−153 [−266, −48], p = 0.006** |
| BFCL dev regression (669 items) | 82.8 | 82.8 | +0.0 [−1.5, +1.5] |

Ledger decision: **c52c564881 is kept as a candidate efficiency patch, not committed as a capability patch.** Its mechanism effect replicated on held-out; its accuracy gain is unresolved.
