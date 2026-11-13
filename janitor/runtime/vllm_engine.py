"""vLLM-backed engine with in-place weight hot-swap (base + patch overlay, no reload).

Set CUDA_VISIBLE_DEVICES before constructing (the process owns its GPUs).
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import torch
from safetensors.torch import save_file

os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
os.environ.setdefault("VLLM_ALLOW_INSECURE_SERIALIZATION", "1")


def _worker_load(self, path: str) -> int:
    """Runs inside each vLLM worker: load tensors from `path` into the live model."""
    from safetensors.torch import load_file
    t = load_file(path)
    self.model_runner.model.load_weights(list(t.items()))
    torch.cuda.synchronize()
    return len(t)


@dataclass
class Gen:
    text: str
    finish: str
    n_tokens: int


class VllmEngine:
    def __init__(self, model_dir: str, tp: int = 1, max_model_len: int = 16384,
                 gpu_mem: float = 0.88, swap_dir: str | None = None, **kw):
        from vllm import LLM
        gpu_mem = float(os.environ.get("JANITOR_GPU_MEM", gpu_mem))  # override per engine (mixed GPUs)
        self.model_dir = model_dir
        self.swap_dir = Path(swap_dir or tempfile.mkdtemp(prefix="swap_", dir=os.getcwd()))
        self.swap_dir.mkdir(parents=True, exist_ok=True)
        kw.setdefault("limit_mm_per_prompt", {"image": 0, "video": 0})
        self.llm = LLM(model=model_dir, tensor_parallel_size=tp, max_model_len=max_model_len,
                       gpu_memory_utilization=gpu_mem, enable_prefix_caching=True,
                       seed=0, **kw)
        self.tok = self.llm.get_tokenizer()
        self._swaps = 0

    def chat_prompts(self, messages: list[list[dict]], enable_thinking: bool = True,
                     tools: list | None = None) -> list[str]:
        out = []
        for m in messages:
            kw = {"tools": tools} if tools else {}
            out.append(self.tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True,
                                                    enable_thinking=enable_thinking, **kw))
        return out

    def generate(self, prompts: list[str], max_tokens: int, temperature: float = 0.6,
                 top_p: float = 0.95, top_k: int = 20, seeds: list[int] | None = None,
                 n: int = 1, presence_penalty: float = 0.0, repetition_penalty: float = 1.0,
                 stop: list[str] | None = None, logit_bias: dict[int, float] | None = None) -> list[list[Gen]]:
        from vllm import SamplingParams
        sps = []
        for i in range(len(prompts)):
            sps.append(SamplingParams(n=n, max_tokens=max_tokens, temperature=temperature, top_p=top_p,
                                      top_k=top_k, seed=None if seeds is None else seeds[i],
                                      presence_penalty=presence_penalty,
                                      repetition_penalty=repetition_penalty, stop=stop,
                                      logit_bias=logit_bias))
        res = self.llm.generate(prompts, sps, use_tqdm=False)
        return [[Gen(o.text, o.finish_reason, len(o.token_ids)) for o in r.outputs] for r in res]

    def nll(self, texts: list[str], max_len: int = 1024) -> list[float]:
        """Mean per-token NLL of each text (teacher-forced, via prompt logprobs). Cheap regression gate."""
        from vllm import SamplingParams
        from vllm.inputs import TokensPrompt
        ids = [self.tok(t, add_special_tokens=False)["input_ids"][:max_len] for t in texts]
        sp = SamplingParams(max_tokens=1, prompt_logprobs=0, temperature=0.0)
        res = self.llm.generate([TokensPrompt(prompt_token_ids=i) for i in ids], sp, use_tqdm=False)
        out = []
        for r, i in zip(res, ids):
            lps = [d[t].logprob for d, t in zip(r.prompt_logprobs[1:], i[1:]) if d is not None]
            out.append(-sum(lps) / max(1, len(lps)))
        return out

    def load_tensors(self, tensors: dict[str, torch.Tensor]) -> None:
        """Overwrite named HF-checkpoint tensors in the live model (all TP ranks)."""
        self._swaps += 1
        p = self.swap_dir / f"swap_{self._swaps}.safetensors"
        save_file({k: v.contiguous().cpu() for k, v in tensors.items()}, str(p))
        self.llm.collective_rpc(_worker_load, args=(str(p),))
        self.llm.reset_prefix_cache()
        p.unlink()
