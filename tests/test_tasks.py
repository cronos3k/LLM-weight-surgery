from janitor.evaluate import code_tasks, tool_tasks
from janitor.evaluate.math_tasks import extract, is_correct
from janitor.evaluate.suites27 import split_of
from janitor.observe.loops import is_loop, tail_repetition


def test_math_extract():
    assert extract("<think>blah 5</think> so \\boxed{\\frac{1}{2}}") == "\\frac{1}{2}"
    assert is_correct("<think>x</think>The answer is \\boxed{1,234}.", "1234")
    assert not is_correct("<think>x</think>\\boxed{12}", "13")
    assert not is_correct("<think>x</think>\\boxed{" + "9" * 400 + "}", "13")  # inf must not crash


def test_loops():
    assert tail_repetition("the cat sat on a mat. " * 200) > 0.9
    import random
    random.seed(0)
    prose = "".join(random.choice("abcdefghij ") for _ in range(3000))
    assert tail_repetition(prose) < 0.1
    assert not is_loop("a " * 2000, "stop")


def test_tool_parse_and_score():
    item = {"cat": "simple", "funcs": {"f": {"parameters": {"required": ["a"]}}},
            "gt": [{"f": {"a": [10], "unit": ["units", ""]}}]}
    txt = "<think>ok</think>\n<tool_call>\n<function=f>\n<parameter=a>\n10\n</parameter>\n</function>\n</tool_call>"
    assert tool_tasks.parse_calls(txt) == [{"f": {"a": 10}}]
    assert tool_tasks.score(item, txt)
    assert not tool_tasks.score(item, txt.replace("10", "11"))
    assert tool_tasks.score({"cat": "irrelevance"}, "I cannot help with that.")
    assert tool_tasks.score({"cat": "live_irrelevance"}, "No suitable tool.")
    assert not tool_tasks.score({"cat": "live_irrelevance"}, txt)
    assert tool_tasks.score({"cat": "live_relevance"}, txt)


def test_code_exec(tmp_path):
    item = {"test": "def check(f):\n    assert f(2) == 4\n", "entry_point": "sq"}
    code = code_tasks.extract_code("<think>..</think>```python\ndef sq(x):\n    return x*x\n```")
    ok, _ = code_tasks.run_program(code_tasks.program_for(item, code), workdir=str(tmp_path))
    assert ok
    ok, _ = code_tasks.run_program(code_tasks.program_for(item, "def sq(x):\n    return x+1\n"), workdir=str(tmp_path))
    assert not ok


def test_split_stable():
    assert split_of("HumanEval/0") == split_of("HumanEval/0")
    s = [split_of(f"x{i}") for i in range(3000)]
    assert 0.25 < s.count("practice") / 3000 < 0.35
