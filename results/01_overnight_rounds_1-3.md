# Morning report: janitor overnight run, 3–4 Nov 2026

Run on the main GPU server from 01:03 to 09:12 (night of 3–4 Nov 2026). **No gradient training anywhere**, and there was no training baseline arm.

Detail files (all in `results/`):
- `00_recon.md`
- `02_patch0_abliteration.md`
- `04_s0_rehearsal.md`
- `05_baselines.md`
- `06_campaign_27b.md`

Code:
- `janitor/` (substrate, runtime, observe, edits, patches, evaluate, diff; 14 unit tests pass);
- `scripts/` (one script per step).

Ledgers, gate records and patch metadata are in `results/records/` (`runs/*/`, `patches/`).

---

## 1. Headlines

1. **The S0 rehearsal on Qwen3.5-0.8B replicates Exp 8 with our own tooling and our own mined direction.** Pre-registered, held-out, paired, 16k budget:

   | held-out set | base | edited | Δ [95 % CI] |
   |---|---|---|---|
   | GSM8K test[:500] | 20.8 % | **53.4 %** | **+32.6 [+27.4, +37.8]** |
   | MATH-500 | 11.0 % | **26.2 %** | **+15.2 [+11.2, +19.2]** |
   | MATH-500 at 32k (exploratory) | 12.4 % | **42.0 %** | **+29.6 [+25.0, +34.2]** |

   - The edit changes 131,072 weights: 64 `down_proj` columns in layers 15 and 19, W ← W − α·u(mask⊙uᵀW) with α = 10.
   - Loops fall from 55–75 % to 1–10 %.
   - Random directions at the same α do nothing.
   - The layers came out of the data (largest writers of the loop direction), and they are the ones the paper used.
2. **Over-subtraction, not projection.** The textbook projection (α = 1) does nothing.
   - In S0, the dose curve is an inverted U: α = 1 → 0, 3 → +6, 6 → +10, **10 → +16.5**, 15 → +12, 20 → +2, 30 → collapse (dev, 8k).
   - The huihui abliteration is the same story: at α = 1.0 it leaves 79 % refusal, and only its α = 1.3 uncensors.
   - A training prior would have predicted the opposite in both places.
3. **Patch #0 is decoded and owned.** huihui = **one** direction r projected out of all 70 residual writers in layers 17–51, W′ = W − 1.2995·r rᵀW. Each ΔW is rank-1, the directions agree at |cos| = 1.0000, and the rebuilt patch is 92 % bit-identical. It is behaviourally equivalent: bank NLL Δ is 0.0002 and the refusal rate is identical (3 %).
4. **The abliteration does precise collateral damage.**
   - Code: none detectable.
   - BFCL tool use: −2.8 overall, almost all of it in **irrelevance**, 83.1 → **64.8 % (−18.3 [−28.2, −9.9])**. The uncensored model calls tools when it should decline.
   - Refusal and "decline to act" share the direction. The coupling holds across layers: neither half of the band uncensors, and neither half alone does the damage. There is a dose trade-off:

   | α | refusal | irrelevance (practice + dev) |
   |---|---|---|
   | 1.3 (huihui) | 3 % | 61.1 % |
   | 1.2 | 7 % | 66.2 % |
   | 1.15 | 13 % | 67.6 % |
   | official | 99 % | 80.1 % |

5. **27B awake surgery: a mechanism-level effect, but no confirmed task gain.**
   - About 35 % of the 27B's code failures are runaway deliberation: cut at 8k inside `<think>`, without loops.
   - **Budget forcing shows real headroom.** 45 % of truncated samples are correct when forced to answer.
   - A deliberation direction mined on practice (AUC ≈ 0.93), edited at its true top-writer layers (46, 50) at α = 2:
     - cuts truncation by 4.1 points [−7.9, −0.6] and output length by 10 %, at no NLL cost;
     - but pass@1 moves only +1.6 [−2.2, +5.7] on the 79-item hard gate (n.s.).
   - Higher doses there break generic text (α = 4: +0.042 nats; α = 6: +0.07). Depth-matched layers (40, 51), LASER and a random control are all null.
   - **On 178 unselected held-out items** (exploratory): truncation −2.4 points [−4.1, −0.8] and tokens −9.5 % (both p = 0.006), pass@1 +0.8 [−1.3, +3.1].
   - So the edit is a real, replicated **efficiency** repair (same accuracy, about 10 % less compute), not yet a capability gain.
6. **Methodology lessons, recorded honestly:**
   - choosing the S0 patch by dev accuracy alone picked α = 10, which costs +0.058 nats of generic text, while α = 6 (+0.017) did as well on held-out (56.0 %, exploratory);
   - vLLM per-request seeds do not reproduce samples across runs, so pairing is per item, not per sample;
   - there is an unexplained +5.7-point gap between the rebuilt patch #0 and the real huihui weights on the hard gate, while the random control was exactly 0. Treat ±5-point single-gate deltas there as noise-level.

---

## 2. What ran (timeline, CET)
| time | what |
|---|---|
| 00:55–01:05 | recon; downloads (0.8B; huihui 55 GB at ≈55 MB/s); waited for the Z-Image queue to finish |
| 01:05–01:20 | toolkit skeleton + tests; vLLM hot-swap verified (0.8B 0.5 s, 27B 21 s for 64 tensors, exact restore) |
| 01:18–01:45 | patch #0 diff (CPU) and rebuild |
| 01:10–05:30 | S0: baselines → direction mining → 20+ A/B arms → α sweep → 16k → pre-registered held-out |
| 01:17–03:00 | 27B huihui baselines (code n = 4, BFCL n = 1) |
| 02:40–08:00 | 27B: deliberation-direction mining, 12 patches, cheap gates, medium gates, official-model arms, budget forcing, repair side campaign |
| 07:55–09:12 | 27B held-out (exploratory), BFCL regression, S0 exploratory completions; clean stop at 09:12 |

## 3. S0 in one table (dev, 400 GSM8K-train items, paired, presence penalty 1.5, 8k unless noted)
| arm | acc | Δ |
|---|---|---|
| base | 16.75 | — |
| repetition penalty 1.1 (sampling baseline) | 22.5 | +5.8 [+1.0, +10.8] |
| 2× budget (16k), base | 18.5 | ≈+1.8 |
| projection α = 1, any placement (5 arms) | 12–14 | ≈0 (vs no-penalty base) |
| random direction α = 6 | 14.5 | −2.2 [−6.5, +2.0] |
| **loop direction α = 6** (Exp-8 recipe) | 26.75 | +10.0 [+4.8, +15.2] |
| **loop direction α = 10** | **33.25** | **+16.5 [+11.2, +21.8]** |
| α = 6 at 16k | 57.25 (base 18.5) | **+38.8 [+33.5, +44.0]** |

Generic-text cost (bank NLL): α = 6 +0.017, α = 10 +0.058, α = 15 +0.14, α = 30 +0.56, random +0.004.

**Held-out GSM8K test[:500] at 16k, against the best sampling baseline** (repetition penalty 1.1 + presence 1.5, exploratory):

| arm | acc | Δ vs repetition-penalty baseline |
|---|---|---|
| base | 20.8 | — |
| repetition-penalty baseline | **43.0** | — |
| α = 10 edit | 53.4 | +10.4 [+5.4, +15.4] |
| α = 6 edit | 56.0 | +13.0 [+8.0, +18.0] |

So **a good sampling setting recovers about two thirds of what the edit does**. The edit still wins clearly. This is the honest size of "repair beyond prompting".

MATH-500 at 16k, α = 6 (exploratory): 23.4 % (+12.4 [+8.8, +16.0]); α = 10 gives 26.2 %.

## 4. 27B (Huihui-Qwen3.8-27B-abliterated)
**Baselines** (huihui, thinking, 8k, n = 4):

| split | HumanEval+ pass@1 / pass@4 | MBPP+ pass@1 / pass@4 |
|---|---|---|
| dev | 96.7 / 98.4 | 79.3 / 84.4 |
| held-out | 87.5 / 92.6 | 80.2 / 87.1 |

BFCL (practice + dev, n = 1): 81.2 % overall, irrelevance 64.8 %.

**Campaign** (focused gate: 39 dev items with any baseline failure + 40 all-pass guards, × 4 samples, fresh seeds):

| patch | cheap gate (ΔNLL) | pass@1 Δ | truncation Δ |
|---|---|---|---|
| deliberation dir, L46/50, 64 cols, α6 | **reject** (+0.070) | — | — |
| same, 320 cols, α6 | **reject** (+0.081) | — | — |
| same, 320 cols, α4 | **reject** (+0.042) | — | — |
| **same, 320 cols, α2** (c52c564881) | pass (+0.001) | +1.6 [−2.2, +5.7] | **−4.1 [−7.9, −0.6]** |
| L40/51, 320 cols, α6 / α12 | pass | +0.3 / −1.3 | 0.0 / +1.9 |
| random direction, L46/50, 320 cols, α6 | pass | +0.0 [−2.8, +2.8] | −0.6 |
| LASER L40 up_proj keep 25 % | pass | −2.2 [−5.4, +0.6] | +3.5 |
| LASER L58 up_proj keep 10 % | **reject** (+0.033) | — | — |
| budget forcing (inference time) | — | +1.9 [−2.2, +6.3] | −15.5 (by construction) |

**Held-out (exploratory, because nothing met the pre-registered CI criterion):** base versus c52c564881. 178 unselected held-out items × 4, seed0 = 31337, TP4.

| metric | base | c52c564881 | Δ [95 % CI], paired per item |
|---|---|---|---|
| pass@1, all | 82.4 | 83.3 | +0.8 [−1.3, +3.1], p = 0.53 |
| HumanEval+ (54 items) | 87.5 | 85.6 | −1.9 [−5.1, +1.4] |
| MBPP+ (124 items) | 80.2 | 82.3 | +2.0 [−0.6, +4.8] |
| **truncated at 8k** | 9.0 % | **6.6 %** | **−2.4 [−4.1, −0.8], p = 0.006** |
| **mean output tokens** | 1,611 | **1,458** | **−153 (−9.5 %) [−266, −48], p = 0.006** |

**Regression check (BFCL v3 dev, 669 items, huihui base):** c52c564881 changes the total by **+0.0 [−1.5, +1.5]**. Every category is within noise; irrelevance is −4.2 [−9.9, +0.0], n.s., worth watching. Token-bank NLL is +0.001 and refusal is unchanged (3 %).

**Reading:** the deliberation edit (3.3 M weights in two down_proj matrices, no gradients) **replicates its mechanism on unselected items**. The model stops deliberating sooner, truncates about a quarter less often and writes about 10 % fewer tokens, **with no loss of accuracy**. It is an efficiency repair, not (yet) a capability gain. The task-level gain the headroom allows (about half of the truncated samples are solvable) is too small to resolve at this n.

## 5. What surprised me
- How far over-subtraction beats projection, and that the same thing shows up in huihui's α = 1.3.
- That I could rediscover the paper's layers (15, 19) from the data before reading the recipe.
- How cleanly the abliteration's damage localises: one BFCL category, with a smooth α trade-off and superadditive layer coupling.
- That the 27B's failure mode is **not** loops but over-careful deliberation, and that it can be shortened by an edit at its top writers. The pass-rate effect is small because the ceiling is small (about 6 points) on a model that is already strong.

## 6. Recommended next steps
1. **27B deliberation edit, properly powered.**
   - About 400 hard items (LiveCodeBench or a harder code suite) where truncation is common, so the ceiling is larger.
   - A dose grid α ∈ {1.5, 2, 2.5, 3} at layers 46/50, with column counts {160, 320, 640}.
   - Add an AlphaEdit-style null-space constraint against token-bank keys, to buy dose without the NLL cost.
2. **Choose patches on a Pareto front (task Δ against NLL cost)**, not on task Δ alone. The S0 α = 6 versus α = 10 result shows why.
3. **Repair the uncensoring with a second direction.**
   - Mine a "tool relevance" direction (irrelevant versus relevant tool prompts) and project r only along its orthogonal complement (r′ = r − (r·t)t). Then test refusal and irrelevance together.
   - The α trade-off says the two behaviours share r, but they may separate in a rotated basis.
4. **Fix seed reproducibility** (batch-invariant sampling, or re-scoring fixed samples teacher-forced) to get true per-sample pairing and roughly halve the CI widths.
5. **Run S0 under Exp 8's full protocol** (32k, math-verify, n = 4, AMC / Olympiad / IFEval) with the α = 6 patch, to compare directly with their 48.1 on MATH-500.
6. Phase B (LarQL tooling) and the self-editing variant were not started tonight.

## 7. Machine state
- Checked at 09:12: all experiment processes had exited and every GPU is released (8 × 0 %, 15 MiB). Disk free is 828 GB; `~/janitor` takes 2.4 GB.
- Ledgers, gate records, patch metadata, mined-direction stats and the generations used in the reports are in `results/records/`; other raw generations were not kept.
- The base models were not modified. New files:
  - models: `~/models/Qwen3.5-0.8B`, `~/models/Huihui-Qwen3.8-27B-abliterated`;
  - everything else: `~/janitor/` (code, data, runs, logs, patches).
- I installed nothing into your venvs. I use `~/arena_venv` read-only, plus `~/janitor/pylib` for pytest, pandas, pyarrow and accelerate.
