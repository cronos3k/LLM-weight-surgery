import ast
from pathlib import Path

from janitor.evaluate import diagnosis as D


def _script_consts():
    src = (Path(__file__).parent.parent / "scripts" / "s27_p3_ask.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    prompt = next(n.value.value for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "PROMPT")
    fmt_src = next(ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "fmt")
    return prompt, fmt_src


def _table():
    rows = [{"label": f"R{i:02d}", "layer": 40 + i % 16, "act": (-1) ** i * 0.5 * i, "promotes": ["a", "b"],
             "suppresses": ["c"], "truth": i % 2 == 0, "spec": 0.1 * i} for i in range(1, 25)]
    return {"id": "x1", "question": "q", "tail": "tail text", "table": rows, "scrambled": rows}


def test_prompt_matches_student_script():
    prompt, fmt_src = _script_consts()
    assert prompt == D.PROMPT
    ns = {}
    exec(fmt_src, ns)
    t = _table()
    assert ns["fmt"](t["table"]) == D.fmt(t["table"])


def test_blind_export_has_no_truth():
    t = _table()
    out = D.blind_export([t])
    assert out == [{"id": "x1", "prompt": D.student_prompt(t)}]
    assert "truth" not in repr(out) and "True" not in repr(out) and "'spec'" not in repr(out)


def test_picks_and_hits():
    assert D.parse_picks("<think>PICKS: R01</think> blah\nPICKS: R03, R04,R05, R06 R07, R08, R09") == ["R03", "R04", "R05", "R06", "R07", "R08"]
    assert D.hits(["R01", "R02"], {"R02", "R09"}) == 1
    assert D.top_k_labels({"R01": 1.0, "R02": 3.0, "R03": 3.0}, 2) == ["R02", "R03"]
    assert abs(D.p_at_least(0) - 1) < 1e-12
