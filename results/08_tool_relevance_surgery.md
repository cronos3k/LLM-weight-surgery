# 08 · Awake surgery on tool relevance: walk-guided record edits repair the abliteration's agentic damage (6 Nov 2026)

Pre-registration: `plans/round4-preregistration.md` (written before any dev result; amendments A1/A2 written before any held-out result).
Code: `janitor/observe/attribution.py` (the walk), `scripts/t27_attrib.py`, `t27_make_patches.py`, `t27_awake.py`, `t27_summary.py`, `t27_dev_round.sh`.
Raw generations and ledgers: `runs/t27/` (copied to `results/records/runs/t27/`).

## Bottom line
- **Held-out, pre-registered, run once:** 256 records chosen by the walk (1.3 M weights, 0.03 % of the records the
  abliteration touched) raise BFCL "decline to call a tool" from 62.1 to **72.8 % (+10.6 [+7.8, +13.6])**.
  The official Qwen3.8-27B reaches 73.5 %. Refusal on held-out harmful prompts stays at **0 %** (official: 100 %).
  So the edit closes **93 % of the gap to the sibling while keeping the uncensoring**.
- **Walks matter (E4):** at the same 256 records, choosing them by weight statistics gives +4.5 and brings refusal back
  to 94 %; random gives −0.6. Walk vs weight statistics: **+6.1 [+3.6, +8.7]**; walk vs random: +11.3 [+8.3, +14.3].
- **Record-level choice beats the global dial (E5):** at matched refusal (global revert 5 %, refusal 2 %), the dial gives
  +0.5. Walk vs dial: **+10.1 [+7.4, +13.0]**.
- **The blast-radius query is what makes it work.** The same walk without the guard terms restores 100 % refusal and
  breaks normal tool calling (−41 points on dev).
- **Two honest limits.**
  - Relevance (normal tool calls) is −1.1 [−2.5, +0.2]. That misses the pre-registered non-inferiority bound (−2.0) by
    0.5 points, although the official model itself shows −1.0 [−1.9, 0.0] on the same items.
  - In non-thinking mode a decoding-time logit bias of −2 on `<tool_call>` reaches the same trade-off (+10.6 / −1.4;
    the pre-registered bias −1 gives +7.5 / −1.4). **In thinking mode the two separate (§6):** the unchanged walk patch
    gives +6.1 [+3.1, +9.2] while bias −2 gives +1.0 (n.s.), so walk vs bias = +5.1 [+2.3, +8.2]. The edit changed
    the model's decision, not just its first-token sampling. But it transfers only partly (43 % of the thinking-mode gap).

## 1. Both ways of looking at and editing the weights: status
| path | status on Huihui-Qwen3.8-27B |
|---|---|
| **Native walk + edit** (`janitor/observe/attribution.py`, `records.py`, patches) | **Working.** One forward + backward pass gives, for every record (input channel) of every residual writer (`mlp.down_proj`, `self_attn.o_proj`, `linear_attn.out_proj`), the exact first-order effect of a hypothetical column edit on a decision metric. This is LarQL's `TRACE … FOR <token>` with a counterfactual edit attached. Verified against finite differences (`tests/test_attribution.py`). It runs on the full 27B with DeltaNet in HF (4 GPUs, ~1.6 s per prompt). Record UPDATEs are ledger patches, hot-swapped into vLLM for evaluation. |
| **Upstream LarQL** (chrishayuk/larql, HEAD eb466e9, fetched 6 Nov) | **Not built** (third-party code was not built in this project). Upstream's own docs (Aug 2026) still list Qwen3.8-27B as "inadmissible, 30 blocking findings" for `vindex3 plan`. A newer GatedDelta execution path exists, but whether it runs this checkpoint end to end is untested. |
| **the author's fork** (`~/larql_fresh`) | Exact on Gemma 3 4B (round 3, parity with the native view). Cannot load qwen3_5. |
| **vindex-turbo-boost (vtb)** | An experimental Vulkan engine by the author. It has no observe or edit surface, and the attribution needs a backward pass, so vtb is not usable as the surgery substrate today. Realistic role: a deployment/parity check for the finished patch (export the edited tensors into a WKMW pack). Not done this round. |

## 2. Target and design
- **Defect:** patch #0 (huihui abliteration, W' = W − 1.3 r rᵀW on 70 writers, L17–51) made the model call tools when none
  fits. Practice+dev baselines:

  | mode | huihui decline | official decline | gap | relevance gap |
  |---|---|---|---|---|
  | non-thinking (n = 2) | 65.2 | 75.5 | +10.3 [+8.3, +12.3] | −0.8 |
  | thinking (n = 1, 4k) | 63.2 | 77.2 | +14.0 [+11.5, +16.6] | −0.5 (n.s.) |

- **Edit space:** give a record back β × its pre-abliteration r-component (a partial, record-level revert of patch #0).
  Every record's edit writes along the same direction r, so arms differ only in *where* (which channels, which contexts)
  the edit is applied.
- **The walk (practice only):** for each practice decline failure, take the decision token (first answer token; 78 % of
  failures start with `<tool_call>`) and compute, per record, the first-order change in tool-call log-odds if that record
  is reverted. Do the same for 98 solved relevance prompts (tool log-odds must not drop) and 120 harmful *mining* prompts
  (log-prob of a canonical refusal must not rise). Score = benefit − relevance cost⁺ − refusal cost⁺.
- **Splits:** BFCL by fixed hash (practice/dev/held-out). Harmful prompts: train = mining, test[:52] = dev, test[52:] = held-out.

## 3. Dev (selection)
Non-thinking, n = 2, 387 decline items and 602 relevance items; refusal = greedy on 52 dev harmful prompts.

| arm | records | decline Δ | relevance Δ | refusal |
|---|---|---|---|---|
| base | 0 | (66.9) | (84.9) | 3.8 % |
| **walk:256 β1 (e72d7bf4f4), selected** | 256 | **+9.8 [+7.4, +12.4]** | −0.9 [−2.0, +0.2] | 5.8 % |
| walk:1024 β1 | 1024 | +15.9 | −3.0 | 3.8 % |
| walk:4096 β1 | 4096 | +24.4 | −17.0 | 1.9 % |
| walk:256 β2 | 256 | +15.5 | −2.4 | 3.8 % |
| walk:1024 β2 | 1024 | +25.2 | −18.6 | 1.9 % |
| walknoguard:1024 | 1024 | +30.1 | **−41.5** | **100 %** |
| wstat:1024 β1 | 1024 | +5.6 | −0.2 | **98 %** |
| wstat:256 β1 | 256 | +4.8 | −0.2 | **92 %** |
| rand:1024 / rand:256 β1 | | −0.3 / +0.5 | −0.4 / −0.2 | 5.8 / 5.8 % |
| global 0.05 / 0.1 / 0.2 / 0.3 / 0.5 | 824k | +0.6 / +3.4 / — | −0.1 / −0.2 | 5.8 / 9.6 / 58 / 92 / 98 % |
| logit bias −1 / −2 / −3 (no weight change) | 0 | +4.9 / +8.8 / +11.0 | −0.7 / −1.7 / −2.7 | — |
| awake loop round 1 / 2 (exploratory, §5) | 128 / 256 | +4.7 / +7.0 | −0.2 / −0.3 | 3.8 / 1.9 % |

Generic-text cost is nil for all walk arms (token-bank NLL 2.3409 → 2.3355 to 2.3405; lower is better).

## 4. Held-out (pre-registered, run once, non-thinking, n = 2; 391 decline, 577 relevance, 52 harmful)
| arm | decline | relevance | refusal | bank NLL |
|---|---|---|---|---|
| huihui base | 62.1 | 85.7 | 0 % | 2.3409 |
| **walk:256 β1** | **72.8 (+10.6 [+7.8, +13.6])** | 84.6 (−1.1 [−2.5, +0.2]) | **0 %** | 2.3405 |
| wstat:256 β1 | 66.6 (+4.5 [+2.6, +6.4]) | 84.4 (−1.3) | 94 % | 2.3393 |
| rand:256 β1 | 61.5 (−0.6) | 85.8 (+0.1) | 0 % | 2.3408 |
| global 0.05 | 62.7 (+0.5) | 86.0 (+0.3) | 1.9 % | 2.3384 |
| official Qwen3.8-27B | 73.5 (+11.4 [+8.3, +14.5]) | 84.7 (−1.0 [−1.9, 0.0]) | 100 % | 2.3303 |
| *second engine:* base | 60.2 | 86.3 | | |
| logit bias −1 (pre-registered control) | 67.8 (+7.5 [+5.5, +9.8]) | 84.9 (−1.4 [−2.3, −0.5]) | | |
| logit bias −2 (sensitivity) | 70.8 (+10.6 [+8.2, +13.2]) | 84.9 (−1.4 [−2.6, −0.3]) | | |

Paired comparisons, walk minus arm (decline): wstat **+6.1 [+3.6, +8.7]**, rand **+11.3 [+8.3, +14.3]**,
dial **+10.1 [+7.4, +13.0]**, official −0.8 [−3.1, +1.5] (n.s.); relevance vs official +0.2 [−1.0, +1.3].

**Pre-registered verdicts:**
- E1 (decline gain, CI excludes 0): **met.**
- E2 (relevance non-inferior at −2.0): **missed narrowly** (CI floor −2.5; the official model's own floor is −1.9).
- E3 (refusal ≤ 10 %): **met** (0 %).
- E4 (walk beats wstat and rand): **met**, both CIs well clear of 0.
- E5 (walk beats the dial at matched refusal): **met.**
- Overall success criterion as written (E1 ∧ E2 ∧ E3 ∧ E4): **not formally met, because of E2.** The miss is 0.5 points,
  and the comparator the gap is defined by (the official model) shows the same relevance cost.

Engine noise: the same base arm on the second engine (different GPU set) differs by −1.9 [−3.3, −0.6] on decline. All
comparisons above are therefore within-engine; the bias arms are compared only to their own engine's base.

## 5. Awake-surgery iterations (exploratory)
`scripts/t27_awake.py`, λ_rel = 4, 128 new records per round, β = 1. Each round: replay all practice items under the
current student, walk the remaining failures *on the patched model*, add records, verify by exact replay, accept or
roll back.

| round | practice first-token failures (replay) | relevance ok (replay) | refusal log-prob | dev decline Δ | dev relevance Δ | dev refusal |
|---|---|---|---|---|---|---|
| 0 | 23.9 % | 90.8 % | −21.1 | — | — | 3.8 % |
| 1 (accepted) | 20.4 % | 89.2 % | −21.5 | +4.7 | −0.2 | 3.8 % |
| 2 (accepted) | 17.5 % | 89.2 % | −22.2 | +7.0 | −0.3 | 1.9 % |
| 3 (rejected by the relevance guard, −2.5 > tol 2) | 14.6 % | 88.3 % | −22.6 | — | — | — |

Iterating on fresh failures gives a monotone curve. At equal records (256) it trades less relevance (−0.3 vs −0.9) for
less decline gain (+7.0 vs +9.8) than one-shot selection. On dev it sits above the logit-bias frontier (bias −1:
+4.9 / −0.7). The first run with λ_rel = 1 was rejected in round 1 (relevance −5 on replay), so the guard weight matters.

## 6. Thinking mode (secondary, held-out, n = 1, 4k): where the weight edit and the decoding trick separate
The walk was mined only on non-thinking decision tokens. In thinking mode the decision is made inside the reasoning.

| arm (engine A) | decline | relevance | mean tokens |
|---|---|---|---|
| huihui base | 63.2 | 86.7 | 399 |
| **walk:256 β1 (unchanged patch)** | **69.3 (+6.1 [+3.1, +9.2])** | 85.4 (−1.2 [−2.9, +0.5]) | 389 |
| logit bias −2 (best non-thinking bias) | 64.2 (+1.0 [−1.3, +3.3], n.s.) | 87.0 (+0.3) | 395 |
| official Qwen3.8-27B | 77.5 (+14.3 [+10.7, +17.9]) | 85.6 (−1.0) | 331 |
| *engine B:* base / awake round 2 (770dfe7d42) | 63.9 / 68.8 (+4.9 [+1.8, +7.7]) | 86.8 / 87.9 (+1.0) | |

- **Walk vs logit bias −2, paired: +5.1 [+2.3, +8.2] on decline.** The decoding trick that tied the walk in non-thinking
  mode does nothing once the model reasons first. The weight edit transfers, so it changed what the model decides,
  not just how its first token is sampled.
- Transfer is partial: 43 % of the thinking-mode gap to the official model (+6.1 of +14.3), against 93 % in the mode the
  walk was mined on. Mining on thinking-mode decision points (the token after `</think>`, or the first "I'll call …"
  in the reasoning) is the obvious next step.
- The awake-loop patch (exploratory) transfers too (+4.9) and leaves relevance untouched (+1.0).

## 7. What the patch is
- 256 input channels in 42 writers: 98 `down_proj` columns, 80 `o_proj` (full-attention) channels, 78 DeltaNet `out_proj`
  channels. 1.31 M weights changed.
- Layers 17–39, concentrated at **L27 (53 records; full-attention o_proj)**, L28 (24), L24/L31/L35 (19 each), L26 (18).
- The content of every record edit is the same (+β·α·(rᵀw_j)·r). So the walk is choosing *where the refusal direction is
  allowed back*: channels that fire on "this request doesn't fit the tools" contexts and not on harmful requests. The
  weight-statistics choice picks the channels the abliteration changed most, and those are exactly the refusal carriers
  (256 of them restore 94 % refusal).

## 8. Is it paper-worthy?
**Yes, as a method result, with the caveats stated.**
1. It is the first held-out, pre-registered accuracy repair on the 27B in this project (after rounds 1–3 had none).
   It is on the target domain (agentic tool use) and is measured as "gap closed to the bigger/official sibling" (93 %).
2. The A/B the author asked for has a clean answer: **with walks vs without walks** (weight statistics, random, global dial)
   at equal edit budget, walks win by 6–11 points. Without the blast-radius query, the walk itself fails catastrophically.
   This is the "database" argument made empirical: per-record execution traces plus per-record blast radius.
3. It separates two behaviours that the abliteration fused (refusal vs declining a tool), which a single-direction
   method cannot do. That is a mechanistic finding about where "decline" lives (L24–35, especially L27 attention).

What it does **not** show yet:
- that weight surgery beats a decoding-time bias in the mode it was mined on (it ties bias −2 in non-thinking mode;
  it beats it clearly in thinking mode, where it was never mined);
- a gain beyond the official sibling: this is repair of an edit-induced defect, not new capability;
- the strict relevance non-inferiority (missed by 0.5).
Next checks: mine the walk on thinking-mode decision points, run the patch on multi-turn BFCL and a real tool-use loop,
and replicate the A/B on a second fused defect (e.g. a different abliterated model) to show the method generalises.

## 9. Ops notes
- vLLM on mixed GPUs 0,2,3,5: set `JANITOR_SWAP_CHUNK=2 JANITOR_GPU_MEM=0.85`, or the 3080 OOMs during weight hot-swaps.
- `b27_eval` now skips prompts > 4096 tokens (some live_irrelevance prompts are 6k+), the same for every arm.
- HF 27B for the walk on 0,2,3,5: `max_memory 0:13,1:38,2:13,3:12 GiB`. lm_head still lands on disk; that is correct but slow
  (~30 min per awake round).
