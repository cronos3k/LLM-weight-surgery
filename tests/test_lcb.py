from janitor.evaluate.lcb_tasks import run_item


def test_stdin_and_functional(tmp_path):
    it = {"method": None, "tests": [{"input": "1\n", "output": "2024\n"}, {"input": "11", "output": "2025"}]}
    code = "x=int(input())\nprint(sum(i*j for i in range(1,10) for j in range(1,10) if i*j!=x))\n"
    assert run_item(it, code, workdir=str(tmp_path))[0]
    assert not run_item(it, "print(0)\n", workdir=str(tmp_path))[0]
    f = {"method": "add", "tests": [{"input": "1\n2", "output": "3"}]}
    sol = "class Solution:\n    def add(self, a, b):\n        return a + b\n"
    assert run_item(f, sol, workdir=str(tmp_path))[0]
