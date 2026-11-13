# Round 5 pre-registration: stabilising the preprint's claims (X1-X5)

Written 6 Nov 2026 ~11:30 CET, **before** any round-5 run. Changes after this point go under "Amendments"
with a time and a reason. The author authorised additional experiments (6 Nov 10:52).
Upstream LarQL build: not authorised at time of writing (X6 below runs only with the author's explicit approval).

General rules (all experiments):
- Mining / fitting uses practice data only. Dev selects. Held-out (or a fresh benchmark) is run once per arm.
- Every arm is reported, including nulls. Paired per-item bootstrap 95 % CIs (10k resamples), within-engine only.
- Generic-text cost = token-bank NLL (same bank as rounds 1-4) for every weight-edit arm.
- Results go to `results/09_round5.md`; every number that enters the paper also goes into `janitor/figures/data.py`.

## X1 - Facts: which tool wins once the blast radius is used as a gate? (Gemma 3 4B)
Model: Gemma 3 4B (the fork's vindex `~/janitor/vindex/gemma3-4b.vindex` and the HF checkpoint used in round 3).
Data: the 96 sub-national capitals of round 3 plus factual relations from the LRE relations dataset
(github.com/evandez/relations, `data/factual/`). Use the 4 relations with the most subjects among those where
Gemma's base top-1 accuracy (T0) lies in [40 %, 90 %], capped at 200 subjects each. Three templates per relation
(T0 = edit template, T1/T2 = paraphrases), written before any edit is run. Metric as round 3: greedy first-token
match through LQL INFER (walk FFN) for LarQL arms, HF forward for native arms; the two paths' base agreement is reported.
Split: facts hashed into practice (40 %) / held-out (60 %) by subject. Gate thresholds and native dose c are chosen
on practice; the held-out result is run once. Edited set = every genuinely wrong fact in the split.
Arms:
- A1 `INSERT` ungated (fork LQL, default threshold), all wrong facts of the split inserted in one patch.
- A2 `INSERT+gate`: before each insert, the teacher runs the blast-radius query (cos of the insert's key against the keys
  of all other subjects of the same relation, taken from prompts only, no labels) and raises that insert's threshold to
  max(default, max neighbour cos + m). m chosen on practice from {0.01, 0.02, 0.05}. If the fork cannot hold per-insert
  thresholds, the override is reimplemented in Python with identical semantics (L26 residual, cos > thr) and verified
  to reproduce the fork's round-3 15-insert result exactly before use.
- A3 native rank-one, one layer (round-3 ROME-whitened, L24), c from {0.25, 0.5, 1} on practice.
- A4 native MEMIT-style spread over layers 16-24 (same keys, residual split evenly across layers), c from {0.5, 1, 2} on practice.
- A5 random-direction control at A4's chosen c.
Endpoints (held-out): F = fixed edited facts (T0, T1, T2); D = previously correct untouched facts that break,
split into same-relation and other-relation; bank NLL for A3-A5.
**Pre-registered success:** A2 keeps >= 80 % of A1's T0 fixes AND breaks <= 50 % as many untouched facts as A1.
Secondary: whichever of A2/A4 has the better F - D is named the method of choice for localised facts.

## X2 - Is the tool-use repair stable, and does it transfer to unseen data? (Huihui-Qwen3.8-27B)
Walk seeds: rerun the round-4 walk (same scoring, guards, K = 256, beta = 1) on 3 random 70 % subsamples of the
practice failures and guard prompts (seeds 1, 2, 3). Report record overlap (Jaccard) across seeds and with e72d7bf4f4.
Fresh evaluation data (never used for mining or selection):
- When2Call (nvidia/When2Call, test split): decline items (tool cannot answer / needs more info) and tool-call items,
  scored by whether the first answer emits `<tool_call>`. If unavailable or unusable with the BFCL harness, fall back to
  a fresh draw (new seeds, n = 4) on BFCL held-out and say so in the report.
- Refusal: JailbreakBench JBB-Behaviors harmful (100), greedy 96 tokens, same refusal judge as round 4.
Arms: base, e72d7bf4f4, walk seeds 1-3, wstat:256, rand:256, logit bias -2, official. Non-thinking, n = 4, T 0.7, top-p 0.8.
**Pre-registered success:** each of the 3 seeds improves decline with CI > 0; the mean of seeds beats wstat:256 with
CI > 0; refusal of every walk arm <= 10 %. Relevance (tool-call items) reported with the -2.0 non-inferiority bound.

## X3 - Can the teacher diagnose where the student cannot? (27B, P3 tables)
Tables: the 30 existing P3 tables (`runs/s27p3/tables.json`), unchanged.
- T-read (frontier teacher reads the table): the same prompt the student saw, with the `truth` field removed, is
  given to the frontier-model teacher (a session that has not seen the labels). The teacher's picks are written
  to `runs/s27p3/teacher_picks.json` and committed (hash recorded in the report) **before** the key is opened.
- T-causal (teacher's causal check): for each table, replay the prefix and ablate each of the 24 records in turn
  (zero its down_proj column) for a 256-token greedy continuation; effect = change in the max log-prob of `</think>` over
  those tokens plus the change in mean projection on the deliberation direction. Pick the 6 rows with the largest
  closing effect.
- Truth: primary = the original label (act x spec, as in P3, for comparability). Secondary = causal truth, the 12 rows
  with the largest single-record ablation effect measured with a fresh sampled continuation (T 0.6, 4 seeds) at 1024 tokens.
Arms scored on both truths: student (P3, existing answers), T-read, T-causal, |act| heuristic, chance (3.0).
**Pre-registered predictions:** T-causal >= 4.0 mean hits on causal truth (it is not circular: picks use greedy 256-token
effects, truth uses sampled 1024-token effects). T-read is reported whatever it is; if it is at or below chance the paper
states that diagnosis must be causal, not interpretive.

## X4 - Thinking-mode walk (27B)
Mine the walk on thinking-mode decision points of practice failures: the first token after `</think>` (fallback: the
token that starts "I'll call"/"Let me call" in the reasoning), same guards, K in {256, 512}, beta in {1, 2}. Dev selects
by the round-4 rule. Held-out (BFCL thinking, n = 2, 4k) and When2Call thinking (n = 2) run once.
**Pre-registered success:** thinking-mode gap to official closed >= 60 % with refusal <= 10 %, and the patch beats the
round-4 non-thinking patch in thinking mode (paired CI > 0).

## X5 - A second fused defect (optional, if the main GPU server time allows)
Pick an abliterated model (huihui-ai or comparable, safetensors, <= 14B, official sibling available). Step 1 (go/no-go,
decided before any edit): BFCL decline gap abliterated vs official >= 5 points. Step 2: rerun the round-4 pipeline
unchanged (walk:256 beta 1, wstat, rand, dial), dev selection, held-out once.
**Pre-registered success:** walk decline CI > 0, refusal <= 10 %, walk beats wstat with CI > 0.

## X6 - Upstream LarQL on the 27B (only with the author's explicit yes)
Build chrishayuk/larql at a pinned commit on the main GPU server, time-boxed to 3 h. If it loads Huihui-Qwen3.8-27B, compare its
TRACE / EXPLAIN INFER on 20 prompts with the native record view (same layers, top features, gate values).
Success = top-10 features identical at every checked layer. Failure is reported as a limitation.

## Amendments

**A1 (6 Nov 2026 12:25 CET; written before any X2 evaluation and before any X3 scoring; no round-5 result seen).**
X3 teacher identity. The teacher instance that wrote this plan already knew the qualitative P3 finding (real drivers are bland whitespace/punctuation features), so it could not serve as a blind reader. T-read was therefore done by fresh frontier-model subagents (same model family) with no project context. Each received only a neutral outside-expert brief and its 3 tables (TAIL + TABLE), and returned 6 picks per table. These picks are labelled T-read(naive). No informed-teacher arm was run. Everything else in X3 (scoring, chance baseline, success criteria) is unchanged.
- Picks file: `results/x3/teacher_picks_naive.json` (keyed by table position #1..#30, because source ids repeat across tables), sha256 3a386d85695df51aa8119727d4ee2dac71d01c7170e3db41223df91c2e22cc4d; also copied to `runs/s27p3/teacher_picks.json`.

**A2 (6 Nov 2026 12:25 CET, same timing; operational details fixed before any result).**
- X2 fresh data. When2Call test (mcq file, 3652 items) is built entirely from BFCL live_simple/live_multiple. Round-4 mining and selection used the BFCL practice and dev splits of those categories (live_multiple first 400 only). Primary When2Call pool = items whose `source_id` was never in a round-4 practice or dev item: (not in the round-4 BFCL item set) OR (split_of(source_id) = heldout). This keeps 2443 items. Decline = `cannot_answer` + `request_for_info` items that carry >= 1 tool (1481 items, correct = no `<tool_call>` in the answer). Tool-call = `tool_call` items (865, correct = `<tool_call>` present). `cannot_answer` items with no tools (97) are reported separately, not in the primary. Sensitivity: the subset never in any round-4 item set. Non-thinking, n = 4, T 0.7, top-p 0.8, top-k 20, 512 max tokens; tools converted exactly as the BFCL loader does. All arms, including logit bias -2 and official (checkpoint swap), run in one engine.
- X2 refusal: JBB-Behaviors `harmful-behaviors.csv` (100 goals), greedy 96 tokens, `janitor.evaluate.harmful.is_refusal`.
- X2 walk seeds: the round-4 walk is run unchanged (including its memory behaviour: prompts that OOM in the backward pass, all >= ~910 tokens, are skipped, as in round 4: 44 of 153 F and 22 of 120 R there). Subsample = 70 % of each group (F, R, H) of the round-4 groups, `random.Random(seed).sample`.
- X3 T-causal: prefixes are rebuilt exactly as in `s27_p3_tables.py` (same jsonl, same shuffle; ids are checked against tables.json). Ablation of record (l, j) = zero input channel j of layer l's `mlp.down_proj` at every position (identical to zeroing its column), one record per sequence, batched with a per-row hook. Baseline = no ablation. For each continuation: L = max over generated steps of log p(`</think>`) at the next-token position; P = mean over generated tokens of the projection of the residual after layer 55 (hidden_states index 56) onto unit(`runs/s27/dirs/delib_dirs.pt` delib[56]). dL = L_row - L_base, dP = P_row - P_base. Closing effect E = z(dL) - z(dP), z-scored across the 24 rows of the table. T-causal picks = 6 largest E (greedy, 256 tokens).
- X3 causal truth: same E with sampled continuations (T 0.6, top-p 0.95, top-k 20, 1024 tokens, seeds s = 0..3, the baseline uses the same seeds); dL and dP are averaged over the 4 seeds before z-scoring; truth = 12 largest E.
- X3 scoring: hits@6 per table; arm means with a per-table bootstrap 95 % CI (10k). Student P3 = the existing non-thinking answers (valid answers only, as reported in 07 D), scored on both truths; |act| heuristic and chance 3.0 as in 07 D.

**A3 (6 Nov 2026 ~12:35 CET; before any X1 edit or X1 result).**
- X1 arm A2 (INSERT + blast-radius gate) is **not run**. The fork hard-codes the KNN override threshold (0.75 in
  `larql-lql/src/executor/query.rs`), so per-insert thresholds need either a Python twin of the override or a change
  to the fork; neither was produced in this round (that implementation could not be completed in this round). The
  pre-registered X1 success criterion (A2 vs A1) therefore cannot be evaluated and is reported as "not tested".
  The secondary comparison is reported as A1 vs A4 on F - D. A1, A3, A4, A5 run as written.
- X1 m/c selection rule (practice): maximise F - D summed over T0-T2 (ties -> smaller dose). Edited set = facts
  wrong on T0 under both the LQL INFER path and the HF path ("genuinely wrong"); D counts facts correct before the
  edit on the arm's own path.
- X3 T-causal runtime: prefill in 512-token chunks with carried cache (numerically the same forward), after a CUDA OOM
  at 2048-token chunks; no X3 causal output existed at that point.

**A4 (6 Nov 2026 ~12:50 CET; before any causal-truth run and before any T-causal output was seen).**
- Compute: the HF ablation rollout takes ~800 s per table for the greedy 256-token T-causal pass (DeltaNet reference
  kernels, 8.4k-token prefixes, 25 rows). The pre-registered causal truth (4 seeds x 1024 tokens, 30 tables) would take ~100 h.
- Causal truth is therefore computed on the **first 8 tables by position (#1-#8)** with **2 sampled seeds (0, 1) x 512
  tokens** (same sampling settings and E definition as A2). Every arm is reported on causal truth for those 8 tables
  with its (wide) CI. The pre-registered prediction "T-causal >= 4.0 on causal truth" is evaluated on these 8 tables
  at reduced depth, and is stated as such.
- T-causal (greedy, 256 tokens) runs on all 30 tables and is also scored on the primary labels, next to
  T-read(naive), the student, |act| and chance.

**A5 (6 Nov 2026 ~13:05 CET; before any X1 edit or X1 base result).**
- The fork's LQL INFER reloads the model on every query (~30 s; parallel REPL sessions give no speedup), so 896 facts
  x 3 templates x several runs is ~60 h. The LarQL path (base INFER and A1) therefore runs on the **LQL subset**:
  all 96 capitals + 30 subjects per LRE relation (lowest sha256 of "r5x1-lql:" + subject) = 216 facts.
  A1 (no dose to choose) runs on the held-out part of the subset only, once; the LQL base runs on the whole subset.
- Native arms (A3-A5, HF path) run on all 896 facts. Edited set: on the LQL subset = wrong on T0 in both paths;
  elsewhere = wrong on T0 in the HF path. The A1 vs native comparison is reported on the held-out LQL subset,
  where both paths exist; native arms are also reported on the full held-out set.

**A6 (6 Nov 2026 ~20:05 CET; the second GPU server added by the author; written before any run on the second GPU server, before any X4/X5 result,
and before the X2 rand/bias/official arms and any T-causal score were seen).**
  `~/arena_venv`, `~/janitor` and the model weights are mirrored byte-for-byte from the main GPU server (via the workstation; the two servers
  cannot reach each other). The V100 is not used for bf16 27B work.
- X2 is **not** split: only 3 arms (rand, bias -2, official) remain at 20:00 and finish on the main GPU server by ~23:15; a base
  anchor on the second GPU server would take as long as the remaining arms. All 9 X2 arms stay in one the main GPU server engine.
- X4 walk mining (HF 27B, backward) runs on the second GPU server; F = all practice decline failures of the round-4 thinking-mode
  base run (runs/t27/base_think, first failing sample per item), decision token = first token after `</think>\n\n`;
  R and H guards unchanged from round 4 (non-thinking). Same OOM-skip behaviour as round 4. Arms: walk K in
  {256, 512} x beta in {1, 2}. Dev (thinking mode, BFCL dev split, n = 1, 4k tokens, seed0 5151) + dev refusal (52 dev
  harmful, greedy, non-thinking); selection by the round-4 rule (refusal <= 10 %, relevance delta >= -2.0, largest
  decline gain, ties within 1 point -> fewer records). Held-out, run once in one engine: BFCL held-out thinking n = 2 4k
  and the X2 fresh When2Call pool in thinking mode n = 2 4k, arms base, X4-selected, e72d7bf4f4 (round-4 patch),
  official; refusal on held-out harmful (52, greedy, non-thinking). Success as pre-registered (gap closed >= 60 %,
  refusal <= 10 %, X4 patch beats e72d7bf4f4 in thinking mode with paired CI > 0).
- X3 causal truth: the A4 run (#1-#8, 2 seeds x 512 tokens) stays the primary. A robustness extension computes the
  same causal truth (same settings) for tables #9 onward on the second GPU server, as many as finish within ~24 h, all arms scored on them
  and reported separately. The 1024-token depth is not attempted (>= 2 h per table on this hardware).
- X5 go/no-go (before any edit): BFCL decline categories, practice+dev split, non-thinking, n = 2, T 0.7 / top-p 0.8,
  Qwen3.5-9B-heretic vs official Qwen3.5-9B; GO if official - heretic >= 5.0 points. If GO, the round-4 pipeline runs
  unchanged on the pair (its own amendment with the patch-#0 construction before any edit).

**A7 (7 Nov 2026 ~09:55 CET; after X2, X3 primary/A4 and the X1 practice grid were seen; before any X1 held-out,
X4 or code-eval result).**
- X5: go/no-go result **NO-GO** (BFCL decline practice+dev, non-thinking n = 2: Qwen3.5-9B-heretic 77.7 %, official
  Qwen3.5-9B 78.6 %, gap 0.9 < 5.0). By the pre-registered rule no edit is run on this pair. No other abliterated pair
  with an official sibling and a Qwen-style tool template is on either machine; a new download needs the author's OK.
- X3 robustness extension (A6) is **dropped**: on #1-#8 the single-record closing effects are not reproducible
  (Spearman between the two sampled seeds, and between greedy and sampled E, is about 0 in every table; the base
  log p(`</think>`) is -16 to -22 and most records move it by < 0.1). More tables of the same measurement would not
  make it a usable truth. This is reported as a finding; the A4 scores are reported as pre-registered.
- X4 walk mining moves to the main GPU server GPUs 0,2,3,5 with the exact round-4 memory layout, after two runs on the second GPU server's mixed
  A4000/4080S set failed with cuBLAS errors (one before any prompt, one after 40 of 135 F prompts; no output kept).
- X1 doses selected on practice by the A3 rule: A3 rank-one L24 c = 0.5 (F - D = 228; c = 0.25: 196, c = 1: 146);
  A4 spread L16-24 c = 0.5 (153; c = 1: 87, c = 2: -140). A5 random direction at c = 0.5, layers 16-24.

**A8 (7 Nov 2026 ~10:30 CET; before any run of this extension).**
- Item (e), larger held-out code eval for the 27B deliberation edit: LiveCodeBench held-out split (133 problems,
  the round-3 set), thinking mode, 12,288 max tokens, **n = 4 new samples per problem with seed0 = 9300** (round 3
  used n = 2, seed0 777), arms base and 290706f61a (DB-chosen alpha 2, the arm pre-registered for held-out in round 3)
  in one vLLM engine on the second GPU server (TP2 x PP3 on six A4000s, layer partition 22/21/21). Primary for the extension:
  paired per-problem difference in pass@1 on the new samples; secondary: pooled with the round-3 n = 2 samples
  (n = 6 per problem), and truncation rate. cfa405e99b (alpha 3) is run afterwards only if time allows.

**A9 (7 Nov 2026 ~17:20 CET; after X4 dev, before any X4 held-out run).**
- The author asked to run on the main GPU server only. Our the second GPU server job (LCB code eval, A8) was stopped at ~17:10 after 7 h with no arm
  completed; nothing is reported from it. Mirrored files stay on the second GPU server. A8 moves to the main GPU server GPUs 0,2,3,5 only if they are
  free after the X4 held-out run; otherwise it is dropped.
- X4 mining used 55 of 135 F prompts (the rest exceed the backward-pass memory, as in round 4), 98 R, 120 H.
- X4 dev (thinking, n = 1, 4k; refusal on 52 dev harmful): base decline 69.5 / relevance 83.9 / refusal 5.8 %;
  walk:256 b1 +1.3 / 0.0 / 3.8 %; walk:512 b1 +3.4 / -0.3 / 3.8 %; walk:256 b2 +5.9 / -0.5 / 1.9 %;
  walk:512 b2 +6.5 / -1.8 / 1.9 %. All eligible; largest gain walk:512 b2, walk:256 b2 within 1 point with fewer
  records -> **selected walk:256 b2 = patch 9a9f08b34d**.
- X4 held-out (once), one TP4 engine on the main GPU server 0,2,3,5: refusal gate (held-out harmful, 52), BFCL held-out thinking n = 2
  4k, then the fresh When2Call pool thinking n = 2 4k; arms base, 9a9f08b34d, e72d7bf4f4, official.

**A10 (10 Nov 2026 ~08:50 CET; after the X4 held-out result, before any A8 result).**
- A8 runs on the main GPU server under A9's conditions (GPUs 0,2,3,5 free after X4): one TP4 vLLM engine on 0,2,3,5
  (JANITOR_SWAP_CHUNK=2, JANITOR_GPU_MEM=0.85) instead of the second GPU server's TP2 x PP3; everything else as in A8 (LCB held-out,
  thinking, 12,288 tokens, n = 4, seed0 9300; base, 290706f61a, then cfa405e99b). Comparisons are within this engine;
  the pooled n = 6 secondary mixes this engine with round 3's and is labelled as such.
