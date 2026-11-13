"""LiveCodeBench (code_generation_lite) loader and test runner: stdin and functional (LeetCode) problems."""
from __future__ import annotations

import base64
import json
import os
import pickle
import subprocess
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from janitor.evaluate.code_tasks import extract_code

FUNC_RUNNER = r'''
import json, sys
{code}
def _main():
    data = sys.stdin.read().split("\n")
    args = [json.loads(x) for x in data if x.strip() != ""]
    obj = Solution()
    meth = getattr(obj, {method!r})
    res = meth(*args)
    print(json.dumps(res))
_main()
'''


def _decode_private(s: str) -> list[dict]:
    try:
        return json.loads(s)
    except Exception:
        return json.loads(pickle.loads(zlib.decompress(base64.b64decode(s.encode("utf-8")))))


def load_lcb(root: str, files=("test5.jsonl", "test6.jsonl"), max_tests: int = 20) -> list[dict]:
    out = []
    for fn in files:
        with open(Path(root) / "lcb" / fn) as f:
            for line in f:
                d = json.loads(line)
                tests = json.loads(d["public_test_cases"]) + _decode_private(d["private_test_cases"])
                tests = tests[:max_tests]
                starter = d.get("starter_code") or ""
                if starter.strip():
                    q = (f"{d['question_content']}\n\nComplete the following starter code. Return the complete solution "
                         f"(class Solution with the method) in one ```python code block.\n```python\n{starter}\n```")
                    method = starter.split("def ")[1].split("(")[0].strip() if "def " in starter else None
                else:
                    q = (f"{d['question_content']}\n\nWrite a Python 3 program that reads from standard input and writes to "
                         "standard output. Return it in one ```python code block.")
                    method = None
                out.append({"id": f"lcb/{d['question_id']}", "suite": "lcb", "difficulty": d["difficulty"],
                            "question": q, "tests": tests, "method": method, "date": d["contest_date"][:10]})
    return out


def _norm_out(s: str) -> list[str]:
    return [ln.strip() for ln in s.strip().splitlines() if ln.strip() != ""]


def _eq_func(got: str, exp: str) -> bool:
    try:
        return json.loads(got.strip()) == json.loads(exp.strip())
    except Exception:
        return got.strip() == exp.strip()


def run_item(item: dict, code: str, workdir: str = "sandbox", per_test_timeout: float = 6.0, total_timeout: float = 60.0) -> tuple[bool, str]:
    Path(workdir).mkdir(parents=True, exist_ok=True)
    prog = FUNC_RUNNER.format(code=code, method=item["method"]) if item["method"] else code
    with tempfile.NamedTemporaryFile("w", suffix=".py", dir=workdir, delete=False) as f:
        f.write(prog)
        path = f.name
    spent = 0.0
    try:
        for t in item["tests"]:
            if spent > total_timeout:
                return False, "total_timeout"
            try:
                r = subprocess.run(["bash", "-c", f"ulimit -v 4000000; exec python3 -I {path}"], input=t["input"],
                                   capture_output=True, text=True, timeout=per_test_timeout, cwd=workdir)
            except subprocess.TimeoutExpired:
                return False, "timeout"
            spent += per_test_timeout if r.returncode else 0.5
            if r.returncode != 0:
                return False, (r.stderr or "")[-300:]
            ok = _eq_func(r.stdout, t["output"]) if item["method"] else _norm_out(r.stdout) == _norm_out(t["output"])
            if not ok:
                return False, "wrong_answer"
        return True, ""
    finally:
        os.unlink(path)


def score_many(items_codes: list[tuple[dict, str]], workers: int = 40) -> list[tuple[bool, str]]:
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda ic: run_item(ic[0], ic[1]), items_codes))


def code_of(text: str) -> str:
    return extract_code(text)
