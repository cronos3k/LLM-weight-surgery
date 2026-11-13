import json

import torch
from safetensors.torch import save_file

from janitor.edits.primitives import project_out
from janitor.patches.patch import Patch
from janitor.runtime.arms import ArmSwitcher


class FakeEngine:
    def __init__(self, base):
        self.w = {k: v.clone() for k, v in base.items()}

    def load_tensors(self, t):
        for k, v in t.items():
            self.w[k] = v.clone()


def test_arm_switch_roundtrip(tmp_path):
    base = {"a.o_proj.weight": torch.randn(8, 4), "b.down_proj.weight": torch.randn(8, 4)}
    other = {k: v + 1 for k, v in base.items()}
    (tmp_path / "base").mkdir()
    (tmp_path / "other").mkdir()
    save_file(base, str(tmp_path / "base" / "model.safetensors"))
    save_file(other, str(tmp_path / "other" / "model.safetensors"))
    diff = tmp_path / "diff.json"
    diff.write_text(json.dumps({"tensors": [{"name": "a.o_proj.weight"}]}))
    p = Patch("project_out", {}, [project_out("b.down_proj.weight", base["b.down_proj.weight"], torch.randn(8))])
    pdir = p.save(tmp_path / "patches")
    eng = FakeEngine(base)
    sw = ArmSwitcher(eng, str(tmp_path / "base"), ckpt_diff=str(diff))
    sw.set(f"ckpt:{tmp_path / 'other'}+{pdir}")
    assert torch.equal(eng.w["a.o_proj.weight"], other["a.o_proj.weight"])
    assert torch.allclose(eng.w["b.down_proj.weight"], p.deltas[0].apply(base["b.down_proj.weight"]))
    sw.set("base")
    for k in base:
        assert torch.equal(eng.w[k], base[k])
