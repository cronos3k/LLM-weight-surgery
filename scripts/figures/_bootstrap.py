"""Make `janitor` importable when a figure script is run directly, and apply the style."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from janitor.figures import style  # noqa: E402

style.apply()
