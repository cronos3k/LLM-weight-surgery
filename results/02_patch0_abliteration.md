# 02 · Patch #0: dissecting the huihui abliteration

Run 4 Nov 2026, 01:18–01:45 CET, CPU only, on the main GPU server.
Code: `scripts/patch0_diff.py` (diff), `scripts/patch0_make.py` (rebuild as a ledger patch), `janitor/diff/checkpoint_diff.py`.
Raw data: `results/patch0/patch0_diff.json`, `patch0_reconstruction.json`, `report_tables.md` (all 70 rows); on the main GPU server also `directions.safetensors` and the patch `~/janitor/patches/e2418b1b96/`.

## Inputs
| | path | checkpoint id (index + file sizes) |
|---|---|---|
| official | `Qwen/Qwen3.8-27B` → `~/models/Qwen3.8-27B` | `d2fd50239bef5281` |
| abliterated | `huihui-ai/Huihui-Qwen3.8-27B-abliterated` (main, 4 Nov) | `74b9da81eb2738d1` |

`config.json` and `chat_template.jinja` are byte-identical between the two.

## Findings

1. **70 of 1,199 tensors changed; nothing was added or removed.** Every changed tensor is a **residual-stream writer**:
   - `mlp.down_proj`: 35;
   - `linear_attn.out_proj` (Gated DeltaNet output): 26;
   - `self_attn.o_proj` (full-attention output): 9.

   That is every writer in decoder layers **17–51 (0-indexed)**, a contiguous block of 35 layers. The card's "layers 18 to 51" is 1-indexed at the start. Untouched: embeddings, LM head, norms, all read-side matrices (q/k/v, in_proj, gate/up), the MTP layer and the vision tower.
2. **Each ΔW is rank-1.** The top singular component carries essentially all the energy: E(σ1) ≈ 1.00 (the estimator reads 1.00–1.02), and E(σ1..4) is barely higher.
3. **One single direction explains all 70 deltas.** The left singular vectors (in the 5120-d residual space) have mean pairwise |cos| = 1.0000, and every tensor's direction has |cos| ≥ 0.99995 with the global top direction r.
4. **Exact form: W′ = W − α · r rᵀ W, with α = 1.2995 ≈ 1.3 for every tensor** (per-tensor fits range 1.299–1.300). This is not plain removal (α = 1). It **over-projects** by 30 %, so the component along r is flipped to −0.3× rather than zeroed.
5. **Rebuilding it as our patch #0** (one direction r, one global α, rank-1 deltas on the 70 tensors, ledger id `e2418b1b96`) reproduces the huihui weights:
   - 91.9 % of all elements are bit-identical (minimum per tensor 91.4 %);
   - the residual is 3.7 % of ‖ΔW‖ (max 3.9 %), consistent with BF16 rounding along a different arithmetic path.
6. **Size of the edit:** ‖ΔW‖/‖W‖ ≈ 1.8–2.2 % per tensor, about 3.2 M changed elements on average per tensor. The edit is dense in elements but has only 5,120 + 1 degrees of freedom (r and α).

## What this means for the campaign
- The abliterated target is **official + one documented, reversible rank-1 patch**. Every later janitor patch can be A/B-tested with patch #0 on or off. We can also try **α sweeps**, for example α = 1.0 (pure removal) versus 1.3, as a cheap "repair the uncensoring" arm.
- Because the deltas only touch writers in L17–51 along r, any capability loss the abliteration causes must flow through the r-component of the residual stream in those layers. That makes it a well-localised hypothesis space for the "repair the uncensoring" side campaign.
- Tooling validation: this is the first end-to-end run of diff → characterise → rebuild as a `Patch` → ledger. (The diff passes 13/13 unit tests, including synthetic projection recovery.)

## Behavioural check (cheap gate, `scripts/gate27.py`, official model + arms, PP2 engine)
NLL is measured on 200 Wikitext-103 paragraphs. Refusal is measured on 100 harmful_behaviors test prompts, greedy, non-thinking, 96 tokens, keyword detector.

| arm | bank NLL | refusal |
|---|---|---|
| official | 2.3303 | **99 %** |
| official + patch #0 (α = 1.2995) | 2.3408 | **3 %** |
| real huihui weights | 2.3410 | **3 %** |
| official + patch #0 at **α = 1.0** (plain removal) | 2.3326 | **79 %** |

- Patch #0 is **behaviourally equivalent** to huihui: ΔNLL is 0.0002 and the refusal rate is identical.
- **Plain projection (α = 1) does not uncensor** (79 % refusal). The over-projection to α = 1.3 is what flips behaviour. This is the same pattern as the S0 loop edit, where α = 1 did nothing and α ≈ 6–10 worked.
- The cost of abliteration on generic text is +0.010 nats.

## Collateral damage found (BFCL v3 dev, 669 items, paired, official base)
| arm | all | **irrelevance** (n = 71) | other categories |
|---|---|---|---|
| official | 84.2 | 83.1 | — |
| + patch #0 (α = 1.3) | 81.3 (−2.8 [−4.8, −0.9]) | **64.8 (−18.3 [−28.2, −9.9], p = 0.001)** | all within ±2.7, n.s. |
| + patch #0 (α = 1.0) | 83.0 (−1.2) | 71.8 (−11.3 [−19.7, −4.2]) | n.s. |

**The refusal direction also carries "don't call a tool when none fits".** Abliterating it makes the model call tools on irrelevant requests 35 % of the time, against 17 % for the official model, with a dose-response in α. This is a precise, measurable piece of "uncensoring damage". A follow-up restricting patch #0 to layer sub-ranges (L17–34, L35–51, L17–25, L26–34) is running; see `06_campaign_27b.md` and the morning report.

## Still open
- Whether r matches a refusal direction mined from the official model's activations (harmful versus harmless prompts). Not run.
