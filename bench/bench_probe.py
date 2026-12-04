import json
import time
import urllib.request

URL = "http://127.0.0.1:8199/v1/chat/completions"

payload = {
    "messages": [{"role": "user", "content": "用 400 字左右解释 MoE 模型的专家卸载为什么比稠密模型更省显存。"}],
    "max_tokens": 400,
    "temperature": 0.7,
    "top_p": 0.8,
    "stream": False,
    "chat_template_kwargs": {"enable_thinking": False},
}
req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
t0 = time.time()
with urllib.request.urlopen(req, timeout=3600) as r:
    body = json.loads(r.read().decode())
wall = time.time() - t0
t = body.get("timings", {})
print(f"wall={wall:.1f}s prompt_n={t.get('prompt_n')} prefill={t.get('prompt_per_second')}")
print(f"decode_n={t.get('predicted_n')} decode={t.get('predicted_per_second')}")
