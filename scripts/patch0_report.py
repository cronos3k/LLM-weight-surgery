"""Render results/patch0/patch0_diff.json as markdown tables (stdout)."""
import json
import sys
from collections import Counter

r = json.load(open(sys.argv[1]))
T = r["tensors"]
print(f"- compared tensors: {r['n_common']}, changed: {len(T)}, only-in-official: {len(r['only_in_a'])}, only-in-huihui: {len(r['only_in_b'])}")
print(f"- checkpoint ids: official `{r['a_id']}`, huihui `{r['b_id']}`; diff took {r['seconds']:.0f} s")
kinds = Counter(t["name"].split(".layers.")[-1].split(".", 1)[-1] if ".layers." in t["name"] else t["name"] for t in T)
print("\n| tensor kind | # changed |\n|---|---|")
for k, v in kinds.most_common():
    print(f"| `{k}` | {v} |")
layers = sorted({t["layer"] for t in T})
print(f"\n- layers touched: {layers[0] if layers else None}–{layers[-1] if layers else None} ({len(layers)} layers)")
print("\n| tensor | shape | n changed | rel ‖ΔW‖ | E(σ1) | E(σ1..4) | proj-fit resid | α | side |\n|---|---|---|---|---|---|---|---|---|")
for t in sorted(T, key=lambda t: (t["layer"], t["name"])):
    nm = t["name"].replace("model.language_model.", "")
    pf, al = t.get("proj_fit_resid"), t.get("proj_fit_alpha")
    pf_s = "" if pf is None else f"{pf:.3f}"
    al_s = "" if al is None else f"{al:.3f}"
    print(f"| `{nm}` | {tuple(t['shape'])} | {t['n_changed']} | {t['rel_frob']:.2e} | {t['energy_top1']:.4f} | {t['energy_top4']:.4f} | "
          f"{pf_s} | {al_s} | {t.get('fit_side', '')} |")
if "global_direction_abs_cos" in r:
    g = r["global_direction_abs_cos"]
    vals = sorted(g.values())
    print(f"\n- mean |cos| between per-tensor directions (off-diagonal): {r['direction_abs_cos_mean_offdiag']:.4f}")
    print(f"- |cos| of each per-tensor direction with the global top direction: min {vals[0]:.4f}, median {vals[len(vals)//2]:.4f}, max {vals[-1]:.4f}")
