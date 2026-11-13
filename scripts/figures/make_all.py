"""Render every paper figure into results/figures/ (PDF for the paper, PNG for preview)."""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main():
    for script in sorted(HERE.glob("fig[0-9][0-9]_*.py")):
        module = importlib.import_module(script.stem)
        for path in module.main():
            print(path)


if __name__ == "__main__":
    main()
