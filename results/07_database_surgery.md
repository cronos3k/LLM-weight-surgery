# 07 · The missing half: the model as a deterministic database (4 Nov 2026, 09:50–)

the author's critique: last night's surgeon never *looked at the active brain*. Every edit was chosen from activation statistics (difference-of-means directions, then |uᵀW| column ranking), never by reading which records actually fire on the failing trajectory, editing those, and replaying.

## A. Tooling status
| path | status |
|---|---|
| fork binary `~/larql_fresh` (May) | Runs. **No qwen3_5 support:** extraction needs plain `model.layers.*` keys (I wrote `scripts/remap_text_only.py`), and INFER/TRACE cannot execute Gated DeltaNet. down_meta extraction takes ~210 s per layer, so the Gemma 3 4B vindex (34 layers) takes about 2 h. It is being built for the LQL cross-check. The existing `~/vindex-model` (Gemma 3 4B) is an old format with no `weight_manifest.json`, so INFER fails. |
| upstream `chrishayuk/larql` HEAD bb15f82 (3 Nov) | Has a Gated DeltaNet execution kernel (`larql-vindex/src/format/vindex3/opplan/exec/gated_delta.rs`) and a qwen3_5 plan/explain path. **Not built in this project** (third-party code was not built). |
| native database view in the toolkit (`janitor/observe/records.py`) | **Live.** Exact and dense (no KNN approximation), on GPU, works for qwen3_5. A record is (layer l, feature j); its activation per token is the j-th input of `down_proj` (pre-hook). DESCRIBE = unembedding · down column. Replay = teacher-forced prefix. UPDATE/DELETE = column edits inside a ledger patch. Blast radius = firing rate on a generic-text bank. |

## A2. LarQL on a supported model, and parity of the native view (Gemma 3 4B, 12:10)
- Fresh fork vindex `~/janitor/vindex/gemma3-4b.vindex` (level all, f16; about 2 h to extract).
- `INFER "The capital of France is" TOP 5 COMPARE`: the walk-FFN (gate-KNN) top-5 is **identical** to dense, at the same probabilities (Paris 80.64 %, a 2.38 %, : 2.35 %, the 1.99 %, ** 1.29 %).
- `EXPLAIN INFER` returns the per-layer trace of fired features, with gate values and down-token readouts.
- **The native record view reproduces LarQL's trace exactly** (`scripts/parity_larql.py`, HF fp32, CPU). The same top features with the same gate values appear at every checked layer: L16 F1222 −2.7, F4566 +2.4 ("city"); L20 F5115 +3.1; L24 F4532 +5.2 ("French"); L30 F228 +3.4 ("Cincinnati"); L33 F4109 +7.0, F3662 +5.3, F5585 −5.2. Dense: Paris 81.1 % (fp32) against 80.64 % (f16 vindex).
- So the native tool *is* the LarQL database view, made exact and ported to architectures LarQL can't run yet (qwen3_5 DeltaNet).

## B. 0.8B: debugger on the loop failure (practice for mining, dev for A/B, paired, presence 1.5, 8k)
**Replay gate** (`scripts/replay_gate.py`): 142 looped practice trajectories, replayed to their exact loop-onset token, then 768 greedy tokens under each arm. "reloop" = the tail is repetitive again.

| arm | weights | reloop | dev acc (n = 400) | Δ vs base [95 % CI] | bank ΔNLL |
|---|---|---|---|---|---|
| base | 0 | 57.7 % | 16.75 | — | — |
| last night: |uᵀW| top-64, α6 (e7c28df8b7) | 131k | 44–47 % | 26.75 | +10.0 [+4.8, +15.2] | +0.017 |
| last night: |uᵀW| top-64, α10 (30d26e5346) | 131k | 40.1 % | 33.25 | +16.5 [+11.2, +21.8] | +0.058 |
| random dir α6 (982126baf0) | 131k | 57.7 % | 14.5 | −2.2 | +0.004 |
| **DB records by direct push, DELETE 12** (99426e8dae) | 12k | 59.2 % | 16.0 | −0.8 | — |
| DB records by push, FLIP 12 (902ebbf2e7) | 12k | 66.9 % | 11.5 | worse | — |
| DB records by push, DELETE 30 (a4dea9334d) | 31k | 61.3 % | 12.0 | −4.8 | — |
| random 12 records, DELETE / FLIP (db0b69360a / b19ee36563) | 12k | 57.0 / 60.6 % | — / 16.75 | ≈0 | — |
| per-layer causal scan: DELETE the 16 most loop-specific, low-blast records of layer l (24 arms) | 16k each | best L16 51.4 %, L10 52.8 %; all others 53–61 % | — | — | — |
| **DB-chosen records (fire in loops × write the loop dir), UPDATE α6, 64/layer** (9c470d65e6) | 131k | 44.4 % | 25.75 | +9.0 [+4.0, +14.2] | **+0.014** |
| **DB-chosen, UPDATE α10, 64/layer** (692f5128fc) | 131k | **26.8 %** | 30.5 | +13.8 [+8.8, +18.8] (vs α10 weight-chosen: −2.8 [−8.0, +2.5]) | **+0.046** |
| **DB-chosen, UPDATE α10, 16/layer** (e01663359c) | 33k | 43.7 % | 25.0 | +8.2 [+3.2, +13.2] | +0.038 |
| DB-chosen, UPDATE α6, 16/layer (7ddc8a4a43) | 33k | 47.2 % | — | — | +0.013 |
| DB-chosen, DELETE 64/layer (811844685b / L10,16: 806580799a) | 131k | 51.4 / 57.0 % | — | — | — |

### Readings
1. **Symptom records are not cause records.** The records with the strongest direct push on the repeated token sit in the last two layers and decode as output formatting. Deleting or flipping them leaves the loop intact or makes it worse.
2. **The loop is not stored in a few records.** In a causal per-layer scan, deleting each layer's 16 most loop-specific, rarely-firing records changes re-looping by at most 6 points. DELETE-style database surgery (remove the bad facts) does not work for this failure class.
3. **What works is an UPDATE of record values along a shared direction**, and the database view picks *which* records better. Records that fire in loops *and* write the loop direction re-loop 26.8 % against 40.1 % at equal α and weights, and cost less generic text (+0.046 against +0.058 nats; +0.014 against +0.017 at α6). On dev accuracy at 8k the two selections tie, since both have about 2 % loops and accuracy is capped by truncation.
4. The replay debugger is a valid, cheap gate (minutes rather than tens of minutes). It ranks known-good and known-null arms correctly, but it overstated the dev-accuracy advantage of DB selection.

### Pre-registered predictions (from the coordinator brief)
- **P1** (≥10× fewer weights at equal benefit): **not met.** The best I found is 4× fewer (16 instead of 64 records per layer at α10 ≈ last night's α6: 43.7 % against 44.4 % reloop; dev +8.2 against +10.0).
- **P2** (lower NLL cost): **supported** at both α tested on the 0.8B (−0.003 to −0.012 nats at equal α), and on the 27B (below).
- **P3** (student self-diagnosis agrees with records): **not tested.** A 0.8B student can't do it; it is planned for the 27B.

## C. 27B: debugger on runaway deliberation (practice-only mining, `scripts/s27_records.py`)
- 24 truncated and 24 clean practice samples, 192 tokens each, layers 40–55. Records are scored by spec × (write along the deliberation direction).
- DB-chosen UPDATE patches at layers 46/50 (320 records each unless noted). Bank ΔNLL against base 2.3411:

| patch | records | α | ΔNLL | weight-chosen at the same/near α |
|---|---|---|---|---|
| 290706f61a | 2 × 320 | 2 | +0.0006 | c52c564881 (α2): +0.001 |
| cfa405e99b | 2 × 320 | **3** | **+0.015 (passes)** | 57b047f753 (α4): +0.042 (rejected); α6: +0.07–0.08 |
| a1752a8ff9 | 2 × 80 | 4 | +0.026 (fails) | — |

**Replay debugger on the 27B** (`scripts/replay_gate27.py`). 46 truncated practice trajectories are replayed from 75 % of their runaway thinking, with 4 samples each at temperature 0.6 and 3,072 new tokens. "closed" = closes `</think>`; "rescued" = closes and the code passes the plus-tests.

| arm | closed | rescued | mean new tokens |
|---|---|---|---|
| base | 9.8 % | 4.9 % | 2,997 |
| c52c564881 (weight-chosen, α2) | 14.1 % | 4.9 % | 2,916 |
| 290706f61a (DB-chosen, α2) | 12.5 % | 6.5 % | 2,928 |
| **cfa405e99b (DB-chosen, α3)** | **20.1 %** | **8.7 %** | 2,865 |

**Code gate** (79 focused dev items × 4, seed0 = 9100, second TP4 engine on GPUs 0/2/3/5; its base reproduces engine A's base exactly):

| arm | pass@1 | Δ [95 % CI] | trunc |
|---|---|---|---|
| base | 64.2 | — | 15.5 % |
| cfa405e99b (DB α3) | 64.6 | +0.3 [−3.8, +4.1] (HE+ +3.8, MBPP+ −0.8) | 12.3 % |
| 290706f61a (DB α2) | 64.2 | +0.0 [−3.2, +2.8] (HE+ +2.5, MBPP+ −0.8) | 14.2 % |

### Reading (27B)
- Database-guided record choice **lets the dose rise without breaking generic text**. α3 passes the NLL gate (+0.015), while weight-chosen α4 failed (+0.042). On replay it doubles both thinking closure and code rescues against base, and beats last night's patch.
- **It still does not turn the efficiency gain into an accuracy gain** at this sample size: +0.3 [−3.8, +4.1] on the gate set. The headroom is real (budget forcing rescues 45 % of truncated samples, but truncation is only about 15 % of samples). The DB patch converts only a few points of truncation into closed answers, and some of those answers are wrong, as the 8.7 % replay rescue against 20.1 % closure shows.
- Honest bottom line for the headline question: **not yet.** The database view improved surgical precision (dose per unit of collateral damage). It did not produce a measurable capability gain on the 27B.

## D. P3: can the 27B diagnose itself from its own record table? (started 21:04, 4 Nov)
**Setup** (`scripts/s27_p3_tables.py`, `scripts/s27_p3_ask.py`):
- 30 runaway-deliberation practice samples (code, truncated inside `<think>`).
- Each prefix is replayed and the records of layers 40–55 are read at the last token. The table holds 24 rows, shuffled and unlabelled:
  - 12 **truth** rows: highest act × spec, i.e. active *and* specific to runaway deliberation (spec mined on separate practice samples);
  - 12 **foils**: equally or more active, spec ≤ median.
- Each row shows layer, activation, and DESCRIBE readouts (top-6 tokens promoted and suppressed).
- The 27B sees the last 1,500 characters of its own stuck reasoning plus the table, and picks 6 rows. n = 4 samples per table.
- Control: the same table with readouts permuted across rows. Baseline: the 6 rows with the largest |act|.
- Chance = 3.0 hits (hypergeometric; P(≥ 4) = 0.32, P(≥ 5) = 0.077).

**Results, thinking mode (6k-token budget):**

| arm | valid answers | mean hits / 6 |
|---|---|---|
| real table | 26 / 120 | **1.88** (dist 0:3, 1:9, 2:8, 3:4, 6:2) |
| scrambled readouts | 26 / 120 | 2.54 |
| heuristic (largest \|act\|) | 30 | 2.93 |
| chance | — | 3.00 |

- 94 of 120 answers never finished: the model **ran away deliberating about its own deliberation**, the same failure it was asked to diagnose.
- On the valid answers, its picks are **below chance** and below the scrambled-readout control. The readouts actively mislead it: it is drawn to rows whose tokens look meaningful (often foils with large activations and exotic readouts), while the truth rows mostly promote whitespace and punctuation.
- **P3 not supported** in this form. A non-thinking arm (2k tokens) is running to get n ≈ 120 valid answers.

**Results, non-thinking mode (2k tokens):**

| arm | valid | mean hits / 6 | distribution 0..6 |
|---|---|---|---|
| real table | 84 / 120 | **2.27** | 9, 19, 21, 19, 8, 7, 1 |
| scrambled readouts | 84 / 120 | 2.99 | 1, 4, 20, 36, 17, 5, 1 |
| heuristic (largest \|act\|) | 30 | 2.93 | — |
| chance | — | 3.00 | (hypergeometric SD 1.08, so SE ≈ 0.12 at n = 84) |

**Reading:**
- With the real readouts, the student's picks fall **about 6 SE below chance**. With scrambled readouts they sit exactly at chance.
- So the model *does use* the readouts, but its interpretation of what its own features mean is **systematically wrong** for this failure. It reads "exotic, meaningful-looking promoted tokens" as the cause, while the records that really drive runaway deliberation are bland (they promote whitespace and punctuation).
- **P3 is rejected**, with a clean, significant negative. Self-reports from the record table should not be trusted without the teacher's causal check. This matches the plan's warning that "self-report is data, not truth".

## E. LarQL-native arm: Gemma 3 4B fact repair through real LQL (5 Nov, 00:00–03:30)
**What the fork's LQL can and cannot do (from its source, `larql-lql/src/executor/mutation.rs`, `lifecycle.rs`):**
- `INSERT INTO EDGES` = **Architecture B, a KNN retrieval override.** It captures the residual at L26 and stores (key → target) in a side KNN store; INFER replaces the prediction when cos > threshold. It is **not a weight edit**; COMPILE serialises the KNN store separately.
- `UPDATE EDGES SET target …` changes only the record's **metadata** (`top_token`, `c_score`), not its down vector.
- `DELETE` marks the record deleted in the overlay. COMPILE bakes only down/gate/up overrides, and nothing in this build creates them.
- So weight surgery on existing records through the fork's LQL needs code changes or the upstream build (still not approved).

**Experiment:**
- 96 sub-national capitals (24 Brazilian, 25 Indian, 18 Mexican, 10 Canadian, 13 German, 6 Australian states). Gemma 3 4B gets **15 genuinely wrong** (Gujarat → Ahmedabad, Sinaloa → Mazatlán, Tamaulipas → Tampico, Quintana Roo → Cancún, Assam → Guwahati, Brandenburg → Berlin, Rhineland-Palatinate → Koblenz, …).
- Metric: greedy top-1 next token through LQL `INFER` (walk FFN, dense parity verified), under 3 templates. T0 is the edit template "The capital of {x} is"; T1 "{x}'s capital city is" and T2 "Q: … A:" are paraphrases.

| arm | weights changed | edited facts fixed (T0 / T1 / T2) | untouched facts still right (T0 / T1 / T2) |
|---|---|---|---|
| base (LQL INFER) | 0 | 6 / 2 / 4 of 15 | 74 / 72 / 55 of 81 |
| **LQL INSERT** ×15 in BEGIN PATCH (KNN override) | 0 (side store) | **14 / 14 / 14** | **46 / 51 / 55** |
| native rank-one UPDATE at L24, ROME-whitened, c = 0.5 (HF, same metric) | 26.2 M (rank 15) | 11 / 11 / 11 | 63 / 62 / 68 (base on this path: 74 / 73 / 73) |
| same, c = 1 | 26.2 M | 9 / 9 / 10 | 56 / 53 / 55 |
| same, c = 2 | 26.2 M | 6 / 6 / 9 | 30 / 30 / 35 |
| random direction, c = 1 (control) | 26.2 M | 3 / 3 / 3 | 63 / 55 / 60 |

**Readings:**
1. **The LQL INSERT override is the best fixer** (14/15, and it transfers to paraphrases), but it has a **large, specific blast radius.** All 49 newly broken answers are hijacked by an inserted target from a *neighbouring entity*:
   - every Northeast Indian state (Arunachal, Manipur, Meghalaya, Nagaland, Tripura) now answers "Dispur", from the Assam insert;
   - the northern Brazilian states answer "Palmas" or "Cuiabá";
   - Rajasthan answers "Gandhinagar".

   The retrieval key (the L26 residual) can't separate sibling entities. This is precisely what the coordinator's "query the blast radius before each edit" step would catch. It should be a gate: the override needs a tighter cos threshold, or an entity-specific key.
2. **Native weight editing at one layer** trades fixes for collateral smoothly. Even ROME-style whitening can't separate 15 same-relation edits at one layer (the known ROME interference). MEMIT-style spreading over layers is the obvious next step.
3. The random-direction control shows that the collateral scales with edit size; only the fixes depend on direction.
4. For the paper: on this task the KNN override is **not a weight edit** and must be reported separately. Neither path is free. The deterministic database makes the blast radius *measurable* before committing, which is its real value here.

## F. Harder suite: LiveCodeBench, truncation-heavy (4–5 Nov, 22:10–05:20)
**Setup:**
- LCB code_generation_lite test5 + test6: 342 problems from 2024–25 (84 easy, 104 medium, 154 hard); stdin and LeetCode-functional formats; up to 20 public + private tests each (`janitor/evaluate/lcb_tasks.py`).
- Splits by the fixed hash: practice 95, dev 114, held-out 133.
- Huihui-Qwen3.8-27B-abliterated, thinking on, 12,288 max tokens, n = 2, TP4.
- Patches were mined on HE+/MBPP+ **practice** and are applied unchanged: a transfer test.

| split | arm | pass@1 | Δ vs base [95 % CI] | truncated | mean tokens |
|---|---|---|---|---|---|
| dev (114) | base | 53.9 | — | 51.8 % | 7,985 |
| dev | DB-chosen α3 (cfa405e99b) | 56.6 | +2.6 [−2.2, +7.5], p = 0.39 | 50.4 % | 7,731 |
| dev | random control (fbd3f3a8c1) | 52.2 | −1.8 [−5.7, +2.2] | 52.6 % | 8,074 |
| dev | α3 vs random | | +4.4 [+0.0, +9.2], p = 0.09 | | |
| dev | **DB-chosen α2 (290706f61a)** | **58.8** | **+4.8 [+0.9, +9.2], p = 0.044** (uncorrected; 3 arms) | 50.9 % | — |
| **held-out** | **α2 (pre-registered: best dev arm)** | 59.8 | **+1.5 [−2.6, +6.0], p = 0.61** | 47.7 % (−1.5 [−4.9, +1.5]) | 7,566 (−194 [−399, +12], p = 0.07) |
| **held-out (133)** | base | 58.3 | — | 49.2 % | 7,760 |
| **held-out** | DB-chosen α3 | 58.6 | **+0.4 [−4.1, +4.9]**, p = 1.0 | 48.1 % (−1.1 [−5.3, +2.6]) | 7,560 (−200 [−412, +5], p = 0.06) |

**Reading:**
- **The pre-registered held-out test fails for both DB patches.** α2 (best on dev, +4.8, p = 0.044 uncorrected) gives +1.5 [−2.6, +6.0] on held-out; α3 gives +0.4. The dev gain was a selection effect across 3 arms.
- Even in a regime where half of all samples are cut off mid-thought, so the headroom is real, the database-guided deliberation edit **does not produce a held-out accuracy gain**.
- Its small dev advantage was not confirmed. The only consistent trace is a small token saving (about −2.6 % on held-out, borderline).
- Together with the HE+/MBPP+ results: on the 27B, the "runaway deliberation" mechanism can be shortened, but shortening it doesn't convert into solved problems, either at this edit size or with the records the database view picks.
