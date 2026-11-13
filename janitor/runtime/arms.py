"""Arm switching on a live engine: 'base', a patch dir, 'ckpt:<dir>' (swap in another checkpoint's
differing tensors) or several joined with '+' (stacked in order)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from janitor.patches.patch import Patch, PatchStack
from janitor.substrate.checkpoint import SafetensorsCheckpoint


class ArmSwitcher:
    def __init__(self, eng, base_dir: str, ckpt_diff: str = "results/patch0/patch0_diff.json", chunk: int = 0):
        # tensors per hot-swap; small GPUs (the 20 GB 3080) need small chunks (env JANITOR_SWAP_CHUNK)
        chunk = chunk or int(os.environ.get("JANITOR_SWAP_CHUNK", "16"))
        self.eng, self.ck, self.chunk = eng, SafetensorsCheckpoint(base_dir), chunk
        self.ckpt_diff = ckpt_diff
        self.dirty: list[str] = []

    def _load(self, tensors: dict) -> None:
        ks = list(tensors)
        for i in range(0, len(ks), self.chunk):
            self.eng.load_tensors({k: tensors[k] for k in ks[i:i + self.chunk]})

    def reset(self) -> None:
        if self.dirty:
            for i in range(0, len(self.dirty), self.chunk):
                self.eng.load_tensors({n: self.ck.get(n) for n in self.dirty[i:i + self.chunk]})
        self.dirty = []

    def set(self, arm: str) -> str:
        """Switch the engine to `arm`; returns a short arm name."""
        self.reset()
        if arm == "base":
            return "base"
        parts, names = arm.split("+"), []
        getter = self.ck.get
        overrides: dict = {}
        stack = PatchStack(lambda n: overrides[n] if n in overrides else getter(n))
        for part in parts:
            if part.startswith("ckpt:"):
                other = SafetensorsCheckpoint(part[5:])
                for t in json.loads(Path(self.ckpt_diff).read_text())["tensors"]:
                    overrides[t["name"]] = other.get(t["name"])
                names.append(Path(part[5:]).name[:12])
            else:
                p = Patch.load(Path(part))
                stack.push(p)
                names.append(p.id)
        mats = dict(overrides)
        mats.update(stack.materialize())
        self._load(mats)
        self.dirty = list(mats)
        return "+".join(names)
