"""Patch format, overlay stack and append-only ledger."""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import torch
from safetensors.torch import load_file, save_file

from janitor.edits.primitives import Delta


@dataclass
class Patch:
    primitive: str
    params: dict[str, Any]
    deltas: list[Delta]
    parent: str = ""
    hypothesis: str = ""
    author: str = "teacher"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    created_at: float = field(default_factory=time.time)

    def touched(self) -> list[str]:
        return [d.name for d in self.deltas]

    def n_weights_changed(self) -> int:
        n = 0
        for d in self.deltas:
            m = d.materialize()
            n += int((m != 0).sum())
        return n

    def save(self, directory: Path) -> Path:
        directory = Path(directory) / self.id
        directory.mkdir(parents=True, exist_ok=True)
        tensors: dict[str, torch.Tensor] = {}
        for i, d in enumerate(self.deltas):
            if d.dense is not None:
                tensors[f"{i}.dense"] = d.dense.contiguous().cpu()
            else:
                tensors[f"{i}.U"] = d.U.contiguous().cpu()
                tensors[f"{i}.V"] = d.V.contiguous().cpu()
        save_file(tensors, str(directory / "deltas.safetensors"))
        meta = {k: v for k, v in asdict(self).items() if k != "deltas"}
        meta["delta_names"] = self.touched()
        (directory / "patch.json").write_text(json.dumps(meta, indent=2, default=str))
        return directory

    @classmethod
    def load(cls, directory: Path) -> "Patch":
        directory = Path(directory)
        meta = json.loads((directory / "patch.json").read_text())
        t = load_file(str(directory / "deltas.safetensors"))
        deltas = []
        for i, name in enumerate(meta.pop("delta_names")):
            if f"{i}.dense" in t:
                deltas.append(Delta(name, dense=t[f"{i}.dense"]))
            else:
                deltas.append(Delta(name, U=t[f"{i}.U"], V=t[f"{i}.V"]))
        return cls(deltas=deltas, **meta)


class PatchStack:
    """Ordered overlay on an immutable base. Base tensors come from a getter."""

    def __init__(self, base_get: Callable[[str], torch.Tensor]):
        self.base_get = base_get
        self.patches: list[Patch] = []

    def push(self, p: Patch) -> None:
        self.patches.append(p)

    def pop(self) -> Patch:
        return self.patches.pop()

    def touched(self) -> list[str]:
        out: list[str] = []
        for p in self.patches:
            for n in p.touched():
                if n not in out:
                    out.append(n)
        return out

    def materialize(self, names: list[str] | None = None) -> dict[str, torch.Tensor]:
        """Return {name: patched tensor} for every touched tensor (or the given names)."""
        names = names or self.touched()
        out = {}
        for n in names:
            W = self.base_get(n)
            acc = torch.zeros(W.shape, dtype=torch.float32)
            for p in self.patches:
                for d in p.deltas:
                    if d.name == n:
                        acc += d.materialize().cpu()
            out[n] = (W.float() + acc).to(W.dtype)
        return out


class Ledger:
    """Append-only JSONL log of proposals, evaluations and decisions."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: str, **kw: Any) -> None:
        rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "event": event, **kw}
        with self.path.open("a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    def read(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text().splitlines() if l.strip()]
