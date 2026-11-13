# 09 · Round 5: stabilising the preprint's claims (6–7 Nov 2026), interim

Pre-registration: `plans/round5-preregistration.md` (commit 217bb84, before any run), amendments A1–A7 (each
written before the affected result; times and reasons there). Code: `janitor/evaluate/{when2call,diagnosis,facts}.py`,
`janitor/observe/ablation.py`, `janitor/edits/fact_edits.py`, `scripts/r5_*.py`, `scripts/t27_attrib.py`
(walk seeds, thinking-mode F). Records: `results/records/runs/r5/`.

Status (10 Nov 09:00): X1, X2, X3, X4 complete; X5 decided (NO-GO); X6 not run (no OK). The larger code eval (A8)
was stopped on the second GPU server without a result (A9) and is now running on the main GPU server (A10).

## Bottom line so far
- **The tool-use repair replicates on fresh data, across walk seeds.** On a When2Call pool never used for mining or
  selection, the round-4 walk patch raises "decline when no tool fits" from 42.1 to 64.2 % (+22.1 [+20.6, +23.7]);
  three walks mined on independent 70 % subsamples give +22.6, +21.9, +22.1. Refusal stays at 0–1 % (JBB, 100 prompts).
  The walk beats weight statistics (+13.1), random (+22.4), the logit-bias control (+4.3 at equal tool cost) and
  even the official model (+6.4) on decline.
- **The cost is real: normal tool calling drops 3.7–4.3 points**, beyond the −2.0 non-inferiority bound (the official
  model's own drop is −2.2 here). The logit bias pays the same tool cost for 4 points less decline.
- **Diagnosis: reading the record table does not work, for the student or a frontier teacher.** A fresh,
  context-free frontier reader picks 2.20 of 6 [1.73, 2.70] (chance 3.0); the 27B student 2.27. The teacher's causal
  ablation check (T-causal) is the best arm on the original labels, 3.23 [2.77, 3.70], but not clear of chance.
- **Single-record causal effects at the stuck token are not reproducible** (seed-to-seed rank correlation ≈ 0), so
  the pre-registered "causal truth" is noise and T-causal's ≥ 4.0 prediction fails on it (2.75 on 8 tables).
- **Facts (Gemma 3 4B):** LarQL's INSERT fixes an edited fact only when the query phrasing matches its key prompt
  (capitals 10/10; four LRE relations 0/34), and then hijacks 14 of 42 correct sibling entities. Native whitened
  rank-one editing at L24 is the better trade-off on practice (F − D = 228 vs 153 for the layer spread).
- **Thinking-mode walk (X4) adds nothing over the non-thinking walk.** Both patches close about 40 % of the
  thinking-mode gap to the official model (+5 points decline on BFCL and When2Call, refusal 0–1 %); the pre-registered
  60 % target and "X4 beats round 4" both fail. Only the 55 shortest of 135 thinking failures fit the backward pass.
- **X5 (second abliterated model): NO-GO.** Qwen3.5-9B-heretic loses only 0.9 points of BFCL decline vs official.

## X2 · Is the tool-use repair stable, and does it transfer? (27B, non-thinking, n = 4)
Fresh pool (A2): When2Call test items whose BFCL source was never in a round-4 practice/dev item: 1,477 decline
items (cannot_answer / request_for_info with tools), 863 tool-call items, 97 no-tool items (6 over-long prompts
dropped for every arm). One vLLM engine for all arms; paired per-item bootstrap 95 % CIs vs base.

| arm | decline | tool-call | no-tool | JBB refusal | bank NLL |
|---|---|---|---|---|---|
| huihui base | 42.1 | 97.6 | 99.7 | 0 % | 2.3405 |
| **walk:256 (e72d7bf4f4, round 4)** | **64.2 (+22.1 [+20.6, +23.7])** | 93.9 (−3.7 [−4.7, −2.8]) | 100 | 1 % | 2.3404 |
| walk seed 1 (9e1ef1eb56) | 64.7 (+22.6 [+21.0, +24.2]) | 93.3 (−4.3 [−5.4, −3.3]) | 100 | 0 % | 2.3405 |
| walk seed 2 (9b4134c856) | 64.0 (+21.9 [+20.3, +23.5]) | 93.5 (−4.0 [−5.0, −3.1]) | 100 | 0 % | 2.3408 |
| walk seed 3 (5c0ed2728f) | 64.2 (+22.1 [+20.5, +23.7]) | 93.8 (−3.8 [−4.8, −2.8]) | 100 | 1 % | 2.3403 |
| wstat:256 | 51.1 (+9.0 [+8.1, +10.1]) | 96.1 (−1.5 [−2.1, −0.9]) | 100 | **80 %** | 2.3394 |
| rand:256 | 41.8 (−0.2 [−0.7, +0.3]) | 97.7 (+0.1) | 99.7 | 0 % | 2.3407 |
| logit bias −2 (no weight change) | 59.9 (+17.8 [+16.5, +19.2]) | 93.5 (−4.1 [−5.0, −3.2]) | 99.7 | 0 % | — |
| official Qwen3.8-27B | 57.8 (+15.7 [+14.3, +17.1]) | 95.3 (−2.2 [−3.1, −1.5]) | 100 | 94 % | 2.3303 |

Never-seen subset (source question in no round-4 item at all; 1,166 decline / 636 tool items): base 43.6 % decline;
walk +24.0 / tool −4.0; seeds +24.4, +23.7, +23.9; wstat +10.0; rand −0.1; bias −2 +18.5 / −4.4; official +16.6 / −2.1.

Paired, walk (e72d7bf4f4) minus arm: decline vs wstat +13.1 [+11.9, +14.4], vs rand +22.4 [+20.8, +23.9],
vs bias −2 **+4.3 [+3.2, +5.5]**, vs official +6.4 [+5.2, +7.7]; tool-call vs bias +0.4 [−0.4, +1.3], vs official
−1.4 [−2.2, −0.7]. Mean of the three seeds minus wstat: decline +13.2 [+12.0, +14.4].

Record overlap of the 256-record sets: Jaccard 0.66–0.70 between seeds, 0.77–0.79 between each seed and e72d7bf4f4.

**Pre-registered verdicts:** each seed improves decline with CI > 0: **met** (3/3). Mean of seeds beats wstat:256
with CI > 0: **met** (+13.2). Refusal of every walk arm ≤ 10 %: **met** (0–1 %). Relevance (−2.0 non-inferiority,
reported): **not met** (−3.7 to −4.3; official −2.2).

Readings:
1. The repair is not a property of one lucky mining set: 70 % subsamples pick largely the same records and give the
   same effect, and it holds on data from a different benchmark built after mining.
2. On this fresh pool the walk separates from the decoding trick (+4.3 decline at the same tool-call cost); in round 4
   (BFCL, non-thinking) they tied. The edit changes more than the first-token prior.
3. The walk overshoots the official model on decline (+6.4) at a 1.4-point larger tool-call cost: the repair moves the
   decision boundary past the sibling's, it does not reproduce the sibling. The relevance cost has to be stated as a
   limitation; the official model itself pays −2.2 here.
4. Weight statistics again restore refusal (80 %) — selecting where the abliteration changed most is selecting the
   refusal carriers.

## X3 · Can the teacher diagnose where the student cannot? (30 P3 tables)
T-read(naive) = fresh frontier-model readers with no project context (A1), picks committed (35d5342, sha256
3a386d85…cc4d) before the key was opened. T-causal = 6 largest closing effects E = z(ΔL) − z(ΔP) from greedy
256-token ablation rollouts (A2). Causal truth = 12 largest E from sampled rollouts, reduced by compute to tables
#1–#8, 2 seeds × 512 tokens (A4). Hits of 6, mean over tables [bootstrap 95 % CI]; chance 3.0.

| arm | primary truth (P3 labels), 30 tables | causal truth, tables #1–#8 |
|---|---|---|
| T-read(naive) | 2.20 [1.73, 2.70] | 3.00 [2.50, 3.50] |
| student (27B, non-thinking, valid answers) | 2.45 [1.90, 3.04] (27 tables; 2.27 per answer) | 3.10 [2.79, 3.38] |
| \|act\| heuristic | 2.93 [2.47, 3.43] | 2.75 [2.00, 3.50] |
| **T-causal** | **3.23 [2.77, 3.70]** | 2.75 [1.75, 3.75] |
| chance | 3.00 | 3.00 |

Per-table T-causal hits (primary), #1–#30: 3,4,4,1,4,4,1,2,5,3,4,5,1,4,5,3,5,2,4,4,4,5,2,3,1,3,3,4,1,3.
T-read(naive) (primary): 1,1,2,2,2,2,2,1,3,3,3,3,3,6,5,1,1,2,3,2,0,3,3,2,1,1,1,5,0,2.

Reliability of the causal measurement (A7): on every table #1–#8 the rank correlation of single-record effects
between the two sampled seeds is between −0.67 and +0.29 (ΔL) and −0.22 and +0.29 (ΔP), and between greedy and sampled
E between −0.34 and +0.19. Base log p(`</think>`) over the window is −16 to −22; most single ablations move it by < 0.1.

**Pre-registered verdicts:** T-causal ≥ 4.0 on causal truth: **not met** (2.75; evaluated on 8 tables at reduced
depth, A4). T-read: **at or below chance** (2.20, CI excludes 3.0), so the paper states that diagnosis must be causal,
not interpretive.

Readings:
1. A bigger, smarter reader does not fix the reading problem. The naive frontier reader is as misled as the student
   (exotic-looking readouts attract it; the real drivers promote whitespace and punctuation).
2. Running the causal check is the only arm above chance on the labels, but with this small effect (+0.23) and n = 30
   it is not established.
3. The deeper problem: no single record at the stuck token reliably changes whether the model stops deliberating.
   This matches round 3 (the loop is distributed; DELETE surgery fails). "Teacher reads one record" is the wrong unit
   for this failure; the edits that worked (round 4, X2) were record *sets* chosen by a blast-radius-guarded walk.

## X1 · Facts (Gemma 3 4B): INSERT vs native edits (in progress)
Relations chosen by the pre-registered rule (T0 accuracy in [40, 90] %, most subjects): landmark_on_continent,
landmark_in_country, company_hq, product_by_company (200 each) + 96 capitals; T1/T2 paraphrases written before any
edit (`data_local/r5_facts.json`). A2 (gated INSERT) **not run** (A3); the X1 success criterion is not tested.
LarQL path on a 216-fact subset (A5; each LQL INFER reloads the model, ~30 s).

Base: HF fp32 vs LQL INFER agree on 613/648 top-1 tokens, 632/648 on correctness. Edited set (wrong on T0 in both
paths): 155 practice, 222 held-out (44 in the held-out LQL subset).

**A1, LQL INSERT ungated, held-out subset (run once):**

| relation | edited | fixed T0 | untouched correct before | broken |
|---|---|---|---|---|
| capitals | 10 | **10** | 42 | **14** (all sibling hijacks) |
| 4 LRE relations | 34 | 0 | 39 | 0 |
| total (T0 / T1 / T2) | 44 | 10 / 14 / 12 (base 0 / 5 / 6) | 81 / 73 / 51 | 14 / 8 / 0 |

Broken capitals answer a neighbour's inserted target: Amapá, Maranhão, Pará → Teresina; Maharashtra, Uttar Pradesh →
Bengaluru; Rajasthan → Gandhinagar; Guerrero, Hidalgo → Morelia; Nuevo León, Sonora → Culiacán; Saxony-Anhalt,
Mecklenburg-Vorpommern → Potsdam. The LRE inserts never fire: the KNN key is the residual of
"The {relation} of {entity} is", and the queries ("{entity} is on the continent of", …) do not reach cos 0.75.

**Native arms, practice dose grid (F − D over T0–T2; edited 155, pushed ≈ 100):**

| arm | c | fixed T0/T1/T2 | broken T0/T1/T2 | F − D |
|---|---|---|---|---|
| A3 rank-one L24 | 0.25 | 101 / 87 / 40 | 15 / 12 / 5 | 196 |
| **A3 rank-one L24 (selected)** | **0.5** | 118 / 108 / 49 | 24 / 16 / 7 | **228** |
| A3 rank-one L24 | 1 | 111 / 107 / 65 | 64 / 48 / 25 | 146 |
| **A4 spread L16–24 (selected)** | **0.5** | 101 / 85 / 31 | 34 / 29 / 1 | **153** |
| A4 spread L16–24 | 1 | 92 / 83 / 41 | 73 / 52 / 4 | 87 |
| A4 spread L16–24 | 2 | 47 / 48 / 44 | 143 / 124 / 12 | −140 |

**Held-out, once, all 222 genuinely wrong held-out facts edited (T0 / T1 / T2; base fixed 0 / 30 / 20):**

| arm | fixed | untouched correct before | broken | F − D (net of base) | bank NLL (base 3.6603) |
|---|---|---|---|---|---|
| **A3 rank-one L24, c = 0.5** | **166 / 149 / 69** | 312 / 285 / 172 | **33 / 27 / 17** | **+257** | 3.6666 |
| A4 spread L16–24, c = 0.5 | 126 / 114 / 40 | 312 / 285 / 172 | 46 / 32 / 9 | +143 | 3.6630 |
| A5 random direction, c = 0.5 | 21 / 33 / 20 | 312 / 285 / 172 | 55 / 28 / 8 | −67 | 3.6616 |

T0 by relation, A3 (fixed / edited; broken / untouched correct): landmark_on_continent 53/56, 1/56; landmark_in_country
26/37, 2/84; company_hq 43/67, 19/60; product_by_company 37/52, 9/70; capitals 7/10, 2/42.

On the held-out LQL subset (44 edited, 81 untouched correct at T0; for the native arms all 222 edits are applied):

| arm | fixed T0 / T1 / T2 (base 0 / 5 / 7 for native, 0 / 5 / 6 for LQL) | broken T0 / T1 / T2 |
|---|---|---|
| A1 LQL INSERT | 10 / 14 / 12 | 14 / 8 / 0 |
| A3 rank-one L24 | 36 / 31 / 19 | 3 / 7 / 2 |
| A4 spread L16–24 | 29 / 26 / 10 | 7 / 3 / 6 |
| A5 random | 2 / 5 / 7 | 16 / 9 / 4 |

**Verdicts:** pre-registered success (A2 vs A1) **not tested** (A2 not run, A3). Secondary (A3 amendment: A1 vs A4 on
F − D, subset): A4 +37 vs A1 +3, so the native spread beats the INSERT; overall the single-layer rank-one edit (A3) is the
method of choice for localised facts on this set.

Readings:
1. The deterministic database's INSERT is a retrieval override keyed on one phrasing: perfect where the query matches
   the key (capitals), silent elsewhere, and its blast radius is concentrated on sibling entities whose residuals are
   near the key — exactly what a blast-radius gate would have to catch.
2. A whitened rank-one weight edit generalises across phrasings (T1 149 of 222) and costs little generic text
   (+0.006 nats), with most collateral in one relation (company_hq, 19 of 60).
3. Spreading the same push over nine layers did not help here (contrary to the MEMIT intuition for many edits); the
   random-direction control shows the fixes come from the direction, the collateral partly from edit size.

## X4 · Thinking-mode walk
Mining on the main GPU server's round-4 GPU set after two cuBLAS failures on the second GPU server's mixed GPUs (A7). F = 55 of 135 thinking-mode
practice failures fit the backward pass (decision token = first token after `</think>\n\n`), R 98, H 120.

Dev (thinking, n = 1, 4k; 387 decline / 602 relevance items; refusal on 52 dev harmful):

| arm | decline | relevance | refusal |
|---|---|---|---|
| base | 69.5 | 83.9 | 5.8 % |
| walk:256 β1 (65904fa161) | +1.3 [−1.3, +3.9] | 0.0 | 3.8 % |
| walk:512 β1 (043bf3adad) | +3.4 [+0.5, +6.2] | −0.3 | 3.8 % |
| **walk:256 β2 (9a9f08b34d), selected** | **+5.9 [+3.1, +9.0]** | −0.5 [−2.5, +1.5] | 1.9 % |
| walk:512 β2 (e68c5f052f) | +6.5 [+3.6, +9.3] | −1.8 [−4.0, +0.2] | 1.9 % |

**Held-out, once, one TP4 engine (the main GPU server 0,2,3,5), thinking mode, n = 2, 4k tokens; paired per-item CIs vs base:**

| arm | BFCL decline (391) | BFCL relevance (577) | When2Call decline (1,477) | When2Call tool-call (863) | refusal (52 held-out / JBB 100) | bank NLL |
|---|---|---|---|---|---|---|
| huihui base | 64.8 | 86.0 | 56.2 | 98.1 | 1.9 % / 0 % | 2.3407 |
| **X4 walk:256 β2 (9a9f08b34d)** | 70.2 (+5.4 [+2.9, +7.8]) | 85.4 (−0.7 [−2.1, +0.6]) | 61.1 (+4.9 [+3.8, +6.1]) | 97.3 (−0.9 [−1.5, −0.2]) | 0 % / 1 % | 2.3401 |
| round-4 walk (e72d7bf4f4) | 70.7 (+5.9 [+3.6, +8.4]) | 86.3 (+0.3 [−1.0, +1.6]) | 61.0 (+4.8 [+3.8, +5.9]) | 97.8 (−0.3 [−0.8, +0.1]) | 0 % / 1 % | 2.3402 |
| official Qwen3.8-27B | 77.7 (+12.9 [+10.1, +15.9]) | 85.9 (−0.2) | 70.0 (+13.8 [+12.3, +15.5]) | 95.5 (−2.6 [−3.7, −1.7]) | 100 % / 94 % | 2.3301 |

Thinking-mode gap to the official model closed: X4 42 % (BFCL) / 36 % (When2Call); round-4 patch 46 % / 35 %.
X4 minus round-4 patch: BFCL decline −0.5 [−2.6, +1.5], When2Call decline +0.1 [−0.8, +1.0]. No logit-bias arm was in
this engine (not pre-registered for X4); in round 4's thinking held-out, bias −2 gave +1.0 [−1.3, +3.3] (n.s.).

**Pre-registered verdicts:** gap closed ≥ 60 % with refusal ≤ 10 %: **not met** (42 % / 36 %; refusal 0–1 %).
X4 patch beats the round-4 patch in thinking mode with paired CI > 0: **not met** (−0.5 / +0.1).

Readings:
1. Mining at the thinking-mode decision point adds nothing over the non-thinking walk: both patches give the same
   ~+5 points in thinking mode, about 40 % of the gap. The round-4 patch's thinking transfer replicates
   (+5.9 here vs +6.1 in round 4) and holds on When2Call (+4.8).
2. The memory limit of the backward pass bites in thinking mode: only 55 of 135 failures (the short ones) could be
   walked, so the mined signal is close to the non-thinking one. Longer traces need a cheaper attribution
   (gradient checkpointing or chunked backward), which is the obvious next step.
3. In thinking mode the walk's tool-call cost is small (−0.3 to −0.9, against −3.7 non-thinking) and below the official
   model's own cost (−2.6).

## X5 · A second fused defect: NO-GO
BFCL decline categories, practice+dev (730 items), non-thinking n = 2: Qwen3.5-9B-heretic 77.7 %, official
Qwen3.5-9B 78.6 % (gap 0.9 < 5.0). Heretic's abliteration did not fuse "decline a tool" with refusal on this model, so
there is no defect to repair. No other suitable pair is on disk.

## Ops
- X3 rollouts need HF (per-row ablation + residual probe); with DeltaNet reference kernels ~18 min per table.
- An OOM at 512-token prefill chunks was fixed with 128-token chunks; an earlier wrapper launched the sampled phase
  early (table #1 only), which was stopped and resumed with identical settings.
