# Paper figures

One script per figure; shared code in `janitor/figures/`:

| file | role |
|---|---|
| `janitor/figures/style.py` | palette (blue = our edit, orange = strongest alternative, aqua = official sibling, grey = base/controls), typography, footnote placement, `save()` → PDF + PNG |
| `janitor/figures/data.py` | every plotted number, transcribed from `results/*.md`, each block citing its report section |
| `janitor/figures/plots.py` | reusable primitives: `forest()` (effect + 95 % CI, coloured by verdict), `value_bars()` |

Render all: `python scripts/figures/make_all.py` (needs matplotlib + numpy). Output: `results/figures/figNN_*.{pdf,png}`.

| fig | shows | source |
|---|---|---|
| 01 scorecard | every held-out effect, gains and nulls | MORNING_REPORT §1/§4, 07 §F, 08 §4/§6 |
| 02 small model held-out | 0.8B GSM8K / MATH-500 vs best sampling | MORNING_REPORT §1, §3 |
| 03 dose response | over-subtraction vs projection, NLL cost | MORNING_REPORT §1, §3 |
| 04 record choice (loops) | DELETE fails, DB-chosen UPDATE works | 07 §B |
| 05 deliberation 27B | mechanism moves, accuracy null | 07 §C, §F; MORNING_REPORT §4 |
| 06 fact edits blast radius | LarQL INSERT vs rank-one UPDATE on Gemma 3 4B | 07 §E |
| 07 tool repair held-out | decline / relevance / refusal per arm | 08 §4 |
| 08 paired comparisons | walk minus each alternative | 08 §4, §6 |
| 09 thinking vs non-thinking | weight edit vs logit bias | 08 §4, §6 |
| 10 dev frontier | gain vs side effect, guard ablation | 08 §3 |
| 11 awake iterations | round-by-round surgery (exploratory) | 08 §5, §6 |

If a report number changes, edit `data.py` only and re-render.
