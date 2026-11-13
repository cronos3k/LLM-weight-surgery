# 04 · S0 rehearsal: Exp-8 loop-direction edit on Qwen3.5-0.8B

(Updated through the night. Final held-out numbers are in the morning report.)

## Protocol
- Model: `Qwen/Qwen3.5-0.8B` BF16, vLLM 0.30, one GPU per arm, weights hot-swapped in place. Swaps take ~0.5 s, and a restore was verified bit-exact.
- Thinking on, temperature 0.6, top_p 0.95, top_k 20, **max 8,192 new tokens** (Exp 8 used 32k). The prompt is the question plus "Please reason step by step, and put your final answer within \boxed{}." Per-request seeds are paired across arms (seed0 = 1234).
- Splits (GSM8K, fixed in `janitor/evaluate/splits.py` before any run):
  - practice = train[0:400], used only for mining the direction;
  - dev = train[1000:1400], used for A/B;
  - held-out = GSM8K test (1,319) and MATH-500, run once at the end.
- Statistics: paired bootstrap 95 % CI (10k resamples), sign-flip permutation p-value, n = 400 (`scripts/compare.py`).
- "loop" means the sample hit max_tokens and its tail is repetitive (char 40-gram reuse ≥ 0.5).

## Direction mining (practice only; `scripts/s0_direction.py`)
- Practice base: 14.25 % correct, 98.75 % truncated, 53 % loops. Only 5 of 400 answers finished and were correct.
- Teacher-forced HF pass, 256 random tokens per sample, 42 looped and 5 clean samples. Two difference-of-means contrasts per layer:
  - `loop_vs_clean`: tokens after loop onset versus clean, finished, correct reasoning tokens;
  - `post_vs_pre`: within looped samples, after onset versus before it.
- Both separate tokens with AUC ≈ 0.99 from layer 7 on, and the two directions agree at cos ≈ 0.96.
- **Writer-layer choice from the data:** the per-layer jump in the mean projection is largest for layers 19 (+1.75) and 15 (+0.77). These are **the same layers Exp 8 edited, found independently** before I read the paper's recipe.

## Edit primitive
W ← W − α · u (mask ⊙ uᵀW) on `mlp.down_proj` of the chosen layers. The mask keeps the 64 input columns (neurons) with the largest |uᵀW[:, j]|. In the Exp 8 logs this is "top64 alpha6" (W = W0 − 6·outer(u, mask64·(u@W0))). α = 1 is plain projection. 131,072 weights change for 2 layers × 64 columns.

## A/B results on dev (n = 400, paired)
Sampling baselines (no weight edit):

| arm | acc | Δ vs base (same sampling) | loop | trunc |
|---|---|---|---|---|
| base, no penalty | 14.0 | — | 53.5 | 98.2 |
| base, presence 1.5 (**reference A** below) | 16.75 | +2.8 [−2.0, +7.5] | 48.2 | 91.2 |
| base, presence 1.5, second seed set | 17.5 | +0.8 [−4.0, +5.2] vs A | 47.0 | 88.8 |
| base, repetition penalty 1.1 | 22.5 | +5.8 [+1.0, +10.8] vs A | 34.5 | 82.2 |
| base, presence 1.5, 16k tokens | 18.5 | — | 53 | 87.5 |

Weight edits, all with presence penalty 1.5 and paired against reference A unless noted. "lvc" = `loop_vs_clean`, "pvp" = `post_vs_pre`.

| patch | direction | layers / cols | α | acc | Δ [95 % CI] | loop | rescued / lost |
|---|---|---|---|---|---|---|---|
| 65950142c1* | pvp | 15,19 / 64 | 1 | 12.5 | −1.5 [−6.0, +2.8] | 50.5 | 36 / 42 |
| bee2767aa1* | lvc | 15,19 / 64 | 1 | 13.25 | −0.8 [−5.0, +3.2] | 48.2 | 33 / 36 |
| 599dc2aa5c* | pvp | 15,19 / all | 1 | 12.25 | −1.8 [−6.0, +2.5] | 48.2 | 36 / 43 |
| 1d44e32c21* | pvp | all writers L8–22 | 1 | 14.0 | 0.0 [−4.8, +4.8] | 47.2 | 47 / 47 |
| d6f05bdbe2* | **random** | 15,19 / 64 | 1 | 15.0 | +1.0 [−3.2, +5.2] | 54.0 | 41 / 37 |
| 790dedede8* | **random** | 15,19 / all | 1 | 12.25 | −1.8 [−6.0, +2.5] | 51.0 | 35 / 42 |
| 2bd119220a | pvp | all writers L8–22 (p10c replica) | 1.5 | 20.25 | +3.5 [−1.2, +8.2] | 48.0 | 57 / 43 |
| 1b648d159c | pvp | 15,19 / 64 | 2 | 20.0 | +3.2 [−1.5, +7.8] | 30.5 | 52 / 39 |
| 0a62c5410c | pvp | 15,19 / 64 | 6 | 18.75 | +2.0 [−3.0, +6.8] | 16.2 | 52 / 44 |
| 18ee5941a2 | pvp | 15,19 / 64 | 12 | 20.0 | +3.2 [−1.5, +8.0] | 10.2 | 52 / 39 |
| 982126baf0 | **random** | 15,19 / 64 | 6 | 14.5 | −2.2 [−6.5, +2.0] | 46.2 | 36 / 45 |
| 627fcb0c17 | lvc | 15,19 / 64 | 3 | 22.5 | +5.8 [+1.0, +10.5] | 17.2 | 59 / 36 |
| **e7c28df8b7** | lvc | 15,19 / 64 | **6** (Exp-8 recipe) | **26.75** | **+10.0 [+4.8, +15.2]**, p < 0.001 | 7.0 | 80 / 40 |
| **30d26e5346** | lvc | 15,19 / 64 | **10** | **33.25** | **+16.5 [+11.2, +21.8]** | 2.0 | 94 / 28 |

\* run without the presence penalty; compared against base without penalty (14.0).

## Pre-registered held-out test (written 03:31, before any held-out generation)
- Candidate choice: whichever of e7c28df8b7 (α = 6) and 30d26e5346 (α = 10) has higher **dev** accuracy at 16k tokens (presence 1.5).
- Held-out: GSM8K test[0:500] and MATH-500 (all 500), n = 1, 16k tokens, presence 1.5, seed0 = 1234. One run each for base and the chosen patch, paired. No further changes after that.

## α sweep, completed (lvc direction, L15+19, 64 cols, presence 1.5, dev, 8k)
| α | acc | Δ vs base 16.75 | loop | bank ΔNLL (nats) |
|---|---|---|---|---|
| 1 | 13.25* | ≈0 | 48 | — |
| 3 (627fcb0c17) | 22.5 | +5.8 [+1.0, +10.5] | 17.2 | — |
| 6 (e7c28df8b7) | 26.75 | +10.0 [+4.8, +15.2] | 7.0 | **+0.017** |
| 10 (30d26e5346) | **33.25** | **+16.5 [+11.2, +21.8]** | 2.0 | **+0.058** |
| 15 (f3b9b1c7f4) | 29.0 | — | 0.0 | +0.142 |
| 20 (55a4cf48f9) | 18.75 | — | 0.5 | — |
| 30 (40253aeaee) | 6.5 | — | 4.3 | +0.556 |
| random, α = 6 (982126baf0) | 14.5 | −2.2 [−6.5, +2.0] | 46.2 | +0.004 |

Variants at α = 6: 256 columns gives 28.75 % (+12.0); 4 layers (14, 15, 18, 19) gives 28.0 % (+11.2). Neither beats 64 columns at 2 layers by much.

**At 16k tokens (dev):** base 18.5 %, α = 6 57.25 % (**+38.8 [+33.5, +44.0]**, 164 rescued / 9 lost), α = 10 60.0 %.

## HELD-OUT, pre-registered (α = 10 = 30d26e5346, chosen by the 16k dev rule; run once)
| set | base | edit | Δ [95 % CI] | rescued / lost | loops |
|---|---|---|---|---|---|
| GSM8K test[:500], 16k | 20.8 | **53.4** | **+32.6 [+27.4, +37.8]**, p < 0.001 | 193 / 30 | 55.2 → 1.2 % |
| MATH-500, 16k | 11.0 | **26.2** | **+15.2 [+11.2, +19.2]**, p < 0.001 | 96 / 20 | 74.4 → 4.6 % |

## Exploratory (not pre-registered)
| run | base | edit | Δ |
|---|---|---|---|
| MATH-500 at **32k** (Exp-8 budget), α = 10 | 12.4 | **42.0** | **+29.6 [+25.0, +34.2]**; 162 rescued / 14 lost |
| GSM8K test[:500], 16k, **α = 6** | 20.8 | **56.0** | **+35.2 [+30.2, +40.0]** |

For comparison, Exp 8 reported MATH-500 7.9 → 48.1 at 32k with math-verify grading. My grader is strict string matching after light normalisation, so both of my arms are underestimates.

## Readings so far
1. **The precedent replicates.** The direction we mined plus the Exp-8 recipe gives a large, significant gain, and random directions at the same α do nothing. The edit removes an obstacle: loops collapse from 48 % to 2–7 %.
2. **Plain projection (α = 1) does nothing** in any placement, including the abliteration-style "all writers" variant. The effect needs strong over-subtraction (α ≥ 3), which "everyone knows" projection would not predict. Huihui's abliteration also uses α = 1.3 rather than 1.
3. **The direction matters.** With `post_vs_pre` (within-loop contrast), loops still collapse but accuracy barely moves. With `loop_vs_clean` (loop versus good reasoning), accuracy moves a lot. Loop removal alone is not enough: the edit must also push towards the productive state.
4. **The weight edit beats the sampling baselines.** α = 6–10 (+10 to +16.5) beats repetition penalty 1.1 (+5.8) and a 2× token budget (+1.75).
5. The 8k budget caps everything (72–93 % are still truncated). The gain grows with budget (8k: +16.5; 16k: +38.8 on dev), as in Exp 8.
6. **The dose curve is an inverted U** (peak near α = 10 at 8k), and the generic-text cost grows monotonically with α. α = 6 is the better trade-off: about the same held-out gain (56.0 against 53.4, exploratory) at 0.017 instead of 0.058 nats. Choosing by dev accuracy alone picked the costlier patch. Next time the selection rule should include the NLL gate.
7. Caveat on pairing: vLLM per-request seeds do not reproduce samples exactly across separate runs. Only 13 % of 27B samples shared their first 2,000 characters across runs. The pairing is by item, which is valid but reduces variance less than exact pairing would.
