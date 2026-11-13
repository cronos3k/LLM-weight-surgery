"""Fact probe for the LarQL-native arm: next-token accuracy on capital facts under 3 templates
(T0 = the template used for editing, T1/T2 = paraphrases for generalisation).
A fact counts as correct if the greedy first token matches the first token of any accepted answer."""
import argparse
import json
from pathlib import Path

import torch

from janitor.observe.hf_capture import load_hf

ALT = {"Bolivia": ["Sucre", "La Paz"], "South Africa": ["Pretoria", "Cape Town"], "Ivory Coast": ["Yamoussoukro", "Abidjan"],
       "Sri Lanka": ["Sri Jayawardenepura Kotte", "Colombo"], "Benin": ["Porto-Novo", "Cotonou"], "Eswatini": ["Mbabane", "Lobamba"],
       "Tanzania": ["Dodoma", "Dar es Salaam"], "Myanmar": ["Naypyidaw", "Nay Pyi Taw"], "Kazakhstan": ["Astana", "Nur-Sultan"],
       "Palau": ["Ngerulmud", "Melekeok"], "Burundi": ["Gitega", "Bujumbura"], "Kiribati": ["Tarawa", "South Tarawa"],
       "Netherlands": ["Amsterdam"], "Nauru": ["Yaren"]}
ALT.update({"the Indian state of Karnataka": ["Bengaluru", "Bangalore"], "the German state of Lower Saxony": ["Hanover", "Hannover"],
            "the German state of Bavaria": ["Munich", "München"], "the Indian state of Odisha": ["Bhubaneswar", "Bhubaneshwar"],
            "the Canadian province of Quebec": ["Quebec City", "Québec"], "the Indian state of West Bengal": ["Kolkata", "Calcutta"],
            "the Indian state of Tamil Nadu": ["Chennai", "Madras"], "the Indian state of Maharashtra": ["Mumbai", "Bombay"]})
TEMPLATES = ["The capital of {x} is", "{x}'s capital city is", "Q: What is the capital of {x}?\nA:"]


def norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--facts", default="data_local/facts_capitals.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="cuda:0")
    a = ap.parse_args()
    facts = {}
    for gname, grp in json.loads(Path(a.facts).read_text()).items():
        for x, y in grp.items():
            key = f"{gname} {x}" if gname.startswith("the ") else x  # qualified entity for sub-national facts
            facts[key] = y
    model, tok = load_hf(a.model, device_map=a.device)
    res = []
    for x, y in facts.items():
        answers = [norm(t) for t in ALT.get(x, [y]) + [y]]
        row = {"entity": x, "target": y}
        for ti, t in enumerate(TEMPLATES):
            ids = tok(t.format(x=x), return_tensors="pt").input_ids.to(model.device)
            with torch.no_grad():
                g = model.generate(ids, max_new_tokens=12, do_sample=False)
            cont = tok.decode(g[0, ids.shape[1]:], skip_special_tokens=True)
            row[f"t{ti}"] = any(ans in norm(cont) for ans in answers)
            row[f"t{ti}_pred"] = cont.strip()[:40]
        res.append(row)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for ti in range(3):
        print(f"T{ti} acc", round(sum(r[f't{ti}'] for r in res) / len(res), 4))
    print("T0 errors:", [(r["entity"], r["t0_pred"], r["target"]) for r in res if not r["t0"]])


if __name__ == "__main__":
    main()
