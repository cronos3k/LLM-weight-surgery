"""EvalPlus HumanEval+ / MBPP+ prompts, code extraction and sandboxed execution."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from janitor.evaluate.math_tasks import strip_thinking


def load_humanevalplus(root: str) -> list[dict]:
    f = next((Path(root) / "humanevalplus" / "data").glob("*.parquet"))
    df = pd.read_parquet(f)
    return [{"id": r.task_id, "suite": "he+", "prompt": r.prompt, "entry_point": r.entry_point, "test": r.test,
             "question": "Complete the following Python function. Return the full function (with imports) in one ```python code block.\n\n```python\n"
                         + r.prompt + "```"} for r in df.itertuples()]


def load_mbppplus(root: str) -> list[dict]:
    f = next((Path(root) / "mbppplus" / "data").glob("*.parquet"))
    df = pd.read_parquet(f)
    out = []
    for r in df.itertuples():
        tl = list(r.test_list) if not isinstance(r.test_list, str) else re.findall(r"'(assert.*?)'", r.test_list)
        ex = tl[0] if tl else ""
        out.append({"id": f"Mbpp/{r.task_id}", "suite": "mbpp+", "test": r.test, "entry_point": None,
                    "question": f"{r.prompt}\nYour code should pass this test:\n{ex}\n"
                                "Return the full solution in one ```python code block."})
    return out


def extract_code(text: str) -> str:
    t = strip_thinking(text)
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", t, re.S)
    if blocks:
        return max(blocks, key=len) if len(blocks) > 1 and "def " not in blocks[-1] else blocks[-1]
    return t


def program_for(item: dict, code: str) -> str:
    prog = code + "\n\n" + item["test"]
    if item["entry_point"]:
        prog += f"\n\ncheck({item['entry_point']})\n"
    return prog


def run_program(prog: str, timeout: float = 30.0, workdir: str = "sandbox") -> tuple[bool, str]:
    Path(workdir).mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".py", dir=workdir, delete=False) as f:
        f.write(prog)
        path = f.name
    try:
        r = subprocess.run(["bash", "-c", f"ulimit -v 4000000; exec python3 -I {path}"], capture_output=True,
                           text=True, timeout=timeout, cwd=workdir)
        return r.returncode == 0, (r.stderr or "")[-500:]
    except subprocess.TimeoutExpired:
        return False, "timeout"
    finally:
        os.unlink(path)


def score_many(items_codes: list[tuple[dict, str]], workers: int = 32, timeout: float = 30.0) -> list[tuple[bool, str]]:
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda ic: run_program(program_for(ic[0], ic[1]), timeout), items_codes))
