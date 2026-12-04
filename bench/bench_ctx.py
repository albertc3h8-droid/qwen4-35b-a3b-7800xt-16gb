import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8199"

TEXT = {
    "zh": "人工智能推理引擎需要把权重放进显存与内存的不同层级，MoE 架构把专家分布在设备之间，每个 token 只激活少数专家，从而在总参数量很大的情况下保持较低的算力需求。为了把长文本放进上下文，需要评估 KV 缓存大小、注意力实现和预填充速度。",
    "en": "Speculative decoding uses a small draft model to propose several tokens, then verifies them with the larger target model in one forward pass. It helps when the draft model is much faster than the target and its acceptance rate is high enough. ",
}


def build_prompt(n_chars: int, lang: str = "zh") -> str:
    unit = TEXT[lang]
    return (unit * (n_chars // len(unit) + 1))[:n_chars]


def run(n_chars: int, max_tokens: int = 64, lang: str = "zh") -> dict:
    body = {
        "messages": [{"role": "user", "content": build_prompt(n_chars, lang) + "\n\n请用一句话总结上面内容。"}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "stream": False,
    }
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode())
    wall = time.time() - t
    tm = d.get("timings", {})
    return {
        "n_chars": n_chars,
        "prompt_n": tm.get("prompt_n"),
        "prompt_tps": tm.get("prompt_per_second"),
        "decode_n": tm.get("predicted_n"),
        "decode_tps": tm.get("predicted_per_second"),
        "wall_s": round(wall, 1),
    }


if __name__ == "__main__":
    for n in [int(x) for x in sys.argv[1:]] or [16000]:
        print(json.dumps(run(n), ensure_ascii=False), flush=True)
