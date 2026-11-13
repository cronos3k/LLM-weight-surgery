"""Checkpoint I/O and identity for sharded safetensors checkpoints."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import torch
from safetensors import safe_open


@dataclass
class SafetensorsCheckpoint:
    """Read-only, lazily opened view over a (possibly sharded) safetensors checkpoint."""

    path: Path
    _index: dict[str, str] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        idx = self.path / "model.safetensors.index.json"
        if idx.exists():
            self._index = json.loads(idx.read_text())["weight_map"]
        else:
            for f in sorted(self.path.glob("*.safetensors")):
                with safe_open(str(f), "pt") as h:
                    for k in h.keys():
                        self._index[k] = f.name

    def names(self) -> list[str]:
        return sorted(self._index)

    def file_of(self, name: str) -> str:
        return self._index[name]

    def get(self, name: str) -> torch.Tensor:
        with safe_open(str(self.path / self._index[name]), "pt") as h:
            return h.get_tensor(name)

    def shape(self, name: str) -> tuple[int, ...]:
        with safe_open(str(self.path / self._index[name]), "pt") as h:
            return tuple(h.get_slice(name).get_shape())

    def tensor_hash(self, name: str) -> str:
        return tensor_hash(self.get(name))

    def checkpoint_id(self) -> str:
        """Cheap identity: hash of the index plus the per-file sizes (full hashing is slow for 50 GB)."""
        h = hashlib.sha256()
        for fname in sorted(set(self._index.values())):
            p = self.path / fname
            h.update(fname.encode())
            h.update(str(p.stat().st_size).encode())
        h.update(json.dumps(self._index, sort_keys=True).encode())
        return h.hexdigest()[:16]


def tensor_hash(t: torch.Tensor) -> str:
    t = t.detach().contiguous().cpu()
    return hashlib.sha256(t.view(torch.uint8).numpy().tobytes() if t.dtype != torch.bool else t.numpy().tobytes()).hexdigest()[:16]
