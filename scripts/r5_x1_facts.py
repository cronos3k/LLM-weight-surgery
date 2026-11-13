"""Round 5 X1 step 2: the fixed fact set (written before any edit). 4 chosen LRE relations, capped at 200
subjects each (lowest sha256 of the subject first), plus the 96 round-3 capitals. T0 = LRE's first template
(the edit template), T1/T2 = paraphrases. `insert_rel` is the relation word of the LQL INSERT key prompt."""
import hashlib
import json
from pathlib import Path

from janitor.evaluate.facts import CAPITAL_TEMPLATES, load_capitals, load_lre, split_of_fact

REL = {
    "landmark_on_continent": {"templates": ["{} is on the continent of", "{} is located on the continent of", "Q: On which continent is {}?\nA:"], "insert_rel": "continent"},
    "landmark_in_country": {"templates": ["{} is in the country of", "{} is located in the country of", "Q: In which country is {}?\nA:"], "insert_rel": "country"},
    "company_hq": {"templates": ["{} is headquartered in the city of", "The headquarters of {} are in the city of", "Q: In which city is {} headquartered?\nA:"], "insert_rel": "headquarters"},
    "product_by_company": {"templates": ["{} was created by", "{} is a product of", "Q: Which company makes {}?\nA:"], "insert_rel": "maker"},
}
out = {}
for rel, spec in REL.items():
    R = load_lre("data", rel)
    assert R["templates"][0] == spec["templates"][0]
    facts = sorted(R["facts"], key=lambda f: hashlib.sha256(f[0].encode()).hexdigest())[:200]
    out[rel] = {**spec, "facts": [{"subject": s, "query": s, "object": o, "split": split_of_fact(rel, s)} for s, o in facts]}
out["capitals"] = {"templates": [t.replace("{x}", "{}") for t in CAPITAL_TEMPLATES], "insert_rel": "capital",
                   "facts": [{"subject": x, "query": q, "object": y, "split": split_of_fact("capitals", x)}
                             for x, q, y in load_capitals("data_local/facts_states.json")]}
Path("data_local/r5_facts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print({r: (len(v["facts"]), sum(f["split"] == "practice" for f in v["facts"])) for r, v in out.items()})
