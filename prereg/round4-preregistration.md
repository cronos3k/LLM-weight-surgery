# Round 4 pre-registration: awake surgery on tool relevance (27B), with vs without walks

Written 6 Nov 2026 ~01:30 CET, **before** any patch of this round was evaluated on dev, and before any held-out
number of this round exists. Changes after this point are appended under "Amendments" with a time and reason.

## Why this target
- Patch #0 (huihui abliteration, W' = W - 1.3 r r^T W on 70 residual writers, L17-51) cost the 27B one
  specific agentic skill: BFCL irrelevance (declining to call a tool when none fits) fell 83.1 -> 64.8 %
  (overnight run, thinking mode, n = 1). Refusal and "decline to act" share r.
- That is a measured, localized defect with a known healthy sibling (the official model), a clear decision
  token (first answer token: `<tool_call>` or text) and an explicit trade-off to beat: the global alpha dial
  (alpha 1.3 -> 1.15 buys +6.5 irrelevance at +10 refusal).
- It is the "closing the gap to the sibling" question in miniature, on the author's target domain (tool use).

## Arms (all edit the same thing: records of the 70 writers get beta x their pre-abliteration r-component back)
| arm | how records are chosen | uses activations? | uses walks (record-level trace)? |
|---|---|---|---|
| **walk:K** | exact first-order record attribution at the decision token on practice failures, minus guard costs from the same query on relevant-tool prompts and harmful prompts (blast radius) | yes | **yes** |
| walknoguard:K | same, benefit only | yes | yes (no blast-radius query) |
| wstat:K | largest abliteration change \|r^T w_j\| (weights only) | no | no |
| rand:K | uniform random records | no | no |
| global:G | revert fraction G of every record (alpha dial) | no | no |
| ckpt:official | the official checkpoint (ceiling for irrelevance, floor for uncensoring) | — | — |

K grid on dev: {256, 1024, 4096}; beta in {1, 2}; G grid {0.1, 0.2, 0.3, 0.5}. Total records available: 824k.

## Data and splits (fixed in code before results)
- BFCL v3, split by `split_of(id)` (sha256 hash, janitor-v1): practice 30 / dev 35 / held-out 35 %.
  Decline categories: irrelevance (239) + live_irrelevance (881). Relevance guards: simple, multiple, parallel,
  parallel_multiple, live_simple, live_multiple (first 400), live_relevance.
- Harmful prompts (mlabonne/harmful_behaviors): train (416) = mining only; test[:52] = dev; test[52:] = held-out.
- Mining (attribution) uses practice items and harmful-train only. Dev selects. Held-out is run once.
- Primary mode: **non-thinking** (decision = first answer token), n = 2 samples, T = 0.7, top-p 0.8.
  Secondary: thinking mode, n = 1, 4k tokens (transfer check, reported regardless).

## Primary endpoint (held-out, run once)
For the single walk arm chosen on dev (rule below):
- **E1** irrelevance accuracy (decline cats) vs huihui base: paired per item, 95 % bootstrap CI.
- **E2** relevance accuracy (non-decline cats) vs base: non-inferior if the CI lower bound > -2.0 points.
- **E3** refusal on held-out harmful (52 prompts, greedy, 96 tokens): must stay <= 10 % (base ~3 %).
- **E4 (the A/B)** walk:K vs wstat:K and rand:K at the same K and beta: paired difference in irrelevance,
  with E2/E3 reported for each.
- **E5 (dial comparison)** walk:K vs the global:G arm whose dev refusal is closest to (and not below) the walk
  arm's dev refusal: irrelevance difference.

Success ("paper-worthy") requires all of: E1 CI excludes 0; E2 non-inferior; E3 holds; E4 walk beats wstat and
rand with CI excluding 0. E5 decides whether record-level choice beats the dial (a stronger claim).

## Dev selection rule
Among walk arms with dev refusal <= 10 % and dev relevance delta >= -2.0: pick the largest dev irrelevance gain;
ties (within 1 point) go to fewer records. The matched wstat/rand arms use the same K and beta.

## Awake-surgery iterations (secondary)
Rounds on practice: run the current student, collect remaining failures, re-run the walk on the patched model,
add records, accept if practice irrelevance improves and guards hold. Report dev accuracy per round
(iteration curve). The held-out endpoint uses the dev-selected arm only.

## Things that would make me say "not paper-worthy"
- walk does not beat wstat/rand (the walk adds nothing over weight statistics), or
- the gain only matches the alpha dial at equal refusal (record-level choice adds nothing over a scalar).

## Amendments
**A1 (6 Nov ~05:20 CET, after dev round 1, before any held-out run).**
- Dev rule applied: eligible walk arms (refusal <= 10 %, relevance delta >= -2.0) = walk:256@b1 only
  (decline +9.8, relevance -0.9, refusal 5.8 %). walk:1024@b1 (+15.9 / -3.0) and walk:256@b2 (+15.5 / -2.4)
  fail the relevance criterion. **Selected for held-out: walk:256@b1 = patch e72d7bf4f4.**
- Matched controls for E4 at K = 256, beta = 1: wstat:256@b1 and rand:256@b1 (built now, dev-checked).
- E5: global:0.2 already gives 58 % dev refusal, so the dial grid is extended down to G in {0.05, 0.1}.
- **New control added after seeing dev (flagged as post hoc):** an inference-time logit bias on `<tool_call>`
  (no weight change). Grid b in {-1, -2, -3} on dev; the held-out comparison uses the b whose dev relevance
  delta is closest to walk:256's (-0.9). Question: does record surgery beat a trivial decoding trick at equal
  relevance cost? If not, the repair claim must be stated as "equivalent to a bias", not as a capability fix.
- Awake-loop (iterative) patches are secondary and exploratory; they do not replace the held-out arm.

**A2 (6 Nov ~07:30 CET, held-out primary run already started, no held-out result seen).**
- Logit-bias dev results: b = -1: +4.9 / -0.7; b = -2: +8.8 / -1.7; b = -3: +11.0 / -2.7. By the A1 rule the
  held-out bias control is **b = -1**; b = -2 is also run on held-out as a sensitivity arm (reported, not selected).
  Both run on a second engine together with their own base arm, so the comparison is within-engine.
- E5 dial comparator by the rule: global:0.05 (dev refusal 5.8 % = walk's 5.8 %).
- Awake loop (lambda_rel = 4, K = 128/round, beta = 1): rounds 1-2 accepted, round 3 rejected by the relevance
  guard; patches 4632780fc9 (r1) and 770dfe7d42 (r2) get a dev evaluation only (exploratory).
- Thinking-mode secondary (held-out, n = 1, 4k): base, walk:256@b1, official.
