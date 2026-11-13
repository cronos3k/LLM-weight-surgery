"""Bridge between janitor ledger patches / prompts and the LarQL fork (vindex keys, LQL scripts, gate dumps).

  vindex_key(name)                    checkpoint tensor name -> vindex key ("layers.N....weight")
  column_deltas(patch)                ledger patch -> [(vindex key, column, delta)] for every edited record
  lql_string(s)                       escape text for an LQL string literal
  update_weights_lql(deltas)          LQL `UPDATE WEIGHTS` statements for those deltas
  parse_infer(stdout)                 per INFER block: [(token, prob)]
  write_prompt_file(prompts, path)    one JSON-string line per prompt (parity-trace format)
  load_gate_dump(dir, i)              [n_layers, num_features] gates of prompt i, plus (layer_lo, layer_hi)
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import numpy as np

PREFIXES = ("model.language_model.", "language_model.model.", "model.")


def vindex_key(name: str) -> str:
    for p in PREFIXES:
        if name.startswith(p):
            return name[len(p):]
    return name


def column_deltas(patch) -> list[tuple[str, int, np.ndarray]]:
    """Ledger deltas are low rank, dW = U Vᵀ; record j's column delta is U · V[j]ᵀ."""
    out = []
    for d in patch.deltas:
        U = d.U.float().numpy()
        V = d.V.float().numpy()
        for j in np.nonzero(np.abs(V).sum(1) > 0)[0]:
            out.append((vindex_key(d.name), int(j), (U @ V[j]).astype("<f4")))
    return out


def lql_string(s: str) -> str:
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def update_weights_lql(deltas) -> list[str]:
    return [f'UPDATE WEIGHTS SET delta = "{base64.b64encode(d.astype("<f4").tobytes()).decode()}" '
            f'WHERE tensor = "{k}" AND column = {j};' for k, j, d in deltas]


def parse_infer(stdout: str) -> list[list[tuple[str, float]]]:
    blocks = stdout.split("Predictions (walk FFN):")[1:]
    return [[(t.strip(), float(p) / 100) for t, p in re.findall(r"\n\s+\d+\.\s+(.+?)\s{2,}\(([\d.]+)%\)", "\n" + b.split("\n\n")[0])]
            for b in blocks]


def write_prompt_file(prompts: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(p) for p in prompts) + "\n", encoding="utf-8")


def load_gate_dump(d: Path, i: int) -> tuple[np.ndarray, int, int]:
    meta = json.loads((d / "meta.json").read_text())
    lo, hi, nf = meta["layer_lo"], meta["layer_hi"], meta["num_features"]
    g = np.fromfile(d / f"prompt_{i}.f32", dtype="<f4").reshape(hi - lo + 1, nf)
    return g, lo, hi
