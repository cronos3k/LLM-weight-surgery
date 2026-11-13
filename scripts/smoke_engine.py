"""Smoke test: vLLM engine generates, hot-swap changes output, restore reproduces it exactly."""
import sys
import time

from janitor.runtime.vllm_engine import VllmEngine
from janitor.substrate.checkpoint import SafetensorsCheckpoint


def main():
    model = sys.argv[1]
    tp = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    eng = VllmEngine(model, tp=tp, max_model_len=4096, gpu_mem=0.85, swap_dir="swap")
    ck = SafetensorsCheckpoint(model)
    p = eng.chat_prompts([[{"role": "user", "content": "What is 17*23? Answer briefly."}]], enable_thinking=False)
    g = lambda: eng.generate(p, 64, temperature=0.0)[0][0].text
    a = g()
    names = [n for n in ck.names() if n.startswith("model.language_model.layers.") and "mlp.down_proj" in n]
    t0 = time.time()
    eng.load_tensors({n: ck.get(n) * 0 for n in names})
    b = g()
    t1 = time.time()
    eng.load_tensors({n: ck.get(n) for n in names})
    c = g()
    print("BASE:", repr(a))
    print("ZEROED:", repr(b))
    print("RESTORED:", repr(c))
    print("swap_s", round(t1 - t0, 2), "restore_ok", a == c, "changed", a != b)


if __name__ == "__main__":
    main()
