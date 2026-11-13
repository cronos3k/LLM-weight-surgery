import json

from janitor.evaluate import when2call as W


def _row(ans, tools=True, sid="live_simple_1-1-0"):
    t = [json.dumps({"name": "f", "description": "d", "parameters": {"type": "dict", "properties": {"x": {"type": "float"}}}})]
    return {"uuid": "u" + ans + sid, "source_id": sid, "question": "q", "correct_answer": ans, "tools": t if tools else []}


def test_kinds_and_score(tmp_path):
    rows = [_row("tool_call"), _row("cannot_answer", False), _row("request_for_info", sid="live_simple_2-2-0"),
            _row("cannot_answer", sid="live_simple_3-3-0")]
    (tmp_path / "when2call").mkdir()
    (tmp_path / "when2call" / "when2call_test_mcq.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    split = {"live_simple_1-1-0": "heldout", "live_simple_2-2-0": "practice", "live_simple_3-3-0": "dev"}.get
    its = W.load_when2call(str(tmp_path), {"live_simple_1-1-0", "live_simple_2-2-0"}, split)
    assert [i["kind"] for i in its] == ["tool", "notool", "decline"]          # practice-seen item dropped
    assert [i["never_seen"] for i in its] == [False, False, True]           # dev but never in round-4 set: kept
    assert its[0]["tools"][0]["function"]["parameters"]["properties"]["x"]["type"] == "number"
    assert W.score(its[0], "<tool_call>\n<function=f>") and not W.score(its[0], "No tool fits.")
    assert W.score(its[2], "I need more info.") and not W.score(its[2], "<think>x</think><tool_call>")
