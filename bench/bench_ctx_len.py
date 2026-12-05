# -*- coding: utf-8 -*-
"""Context-length sweep for Qwen4-35B-A3B Q4_K_XL on RX 7800 XT 16G.

For each context size: start llama-server, feed a prompt filling ~70% of the
context, generate 128 tokens, record prefill/decode speed, then kill the server.

Results are appended to results/ctx_sweep.json after every run so a crash or
manual stop does not lose completed measurements.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib import error, request

ROOT = Path(r"C:\Users\18497\Documents\deepseek-harness\self-bulid")
EXE = ROOT / "llama_b12977" / "llama-server.exe"
MODEL = (ROOT / "models" / "Qwen4-35B-A3B-GGUF" / "UD-Q4_K_XL"
         / "Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf")
OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(parents=True, exist_ok=True)
RESULT_FILE = OUT / "ctx_sweep.json"
PORT = 8299
BASE = f"http://127.0.0.1:{PORT}"

# ctx -> ncmoe candidates (first one that loads wins)
PLAN = {
    16384: [26],
    32768: [26],
    65536: [26, 28, 30],
    131072: [30, 32],
}

FILLER = ("The history of local language models is a long story of ideas that seemed "
          "impossible until they became ordinary. Every token costs memory bandwidth, "
          "and every layer costs a little more patience. ")


def log(*a):
    print(*a, flush=True)


def free_gb() -> float:
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"],
        capture_output=True, text=True)
    try:
        return round(int(out.stdout.strip()) / 1024 / 1024, 1)
    except Exception:
        return -1.0


def kill_servers():
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"],
                   capture_output=True)


def wait_health(timeout_s: float) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with request.urlopen(f"{BASE}/health", timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False


def build_prompt(ctx: int) -> str:
    target_chars = int(ctx * 0.7 * 4)  # ~4 chars/token for English
    reps = max(1, target_chars // len(FILLER))
    return FILLER * reps + "\n\nNow answer in one short sentence: what is memory bandwidth?"


def run_completion(prompt: str, n_predict: int = 128) -> dict:
    body = json.dumps({
        "prompt": prompt,
        "n_predict": n_predict,
        "temperature": 0.0,
        "cache_prompt": False,
    }).encode()
    req = request.Request(f"{BASE}/completion", data=body,
                          headers={"Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=1800) as r:
            return json.loads(r.read())
    except error.HTTPError as e:
        return {"_error": f"HTTP {e.code}", "_body": e.read().decode("utf-8", "replace")[:400]}
    except Exception as e:  # noqa: BLE001
        return {"_error": f"{type(e).__name__}: {e}"}


def append(result: dict):
    data = []
    if RESULT_FILE.exists():
        try:
            data = json.loads(RESULT_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append(result)
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_one(ctx: int, ncmoe: int) -> dict:
    logf = OUT / f"server_ctx{ctx}_ncmoe{ncmoe}.log"
    args = [
        str(EXE), "-m", str(MODEL),
        "-lm", "none", "-ot", "per_layer_token_embd=CPU",
        "-ncmoe", str(ncmoe), "--moe-cache-mib", "2048",
        "-c", str(ctx), "-ngl", "999", "-fa", "off",
        "-t", "6", "-np", "1", "-b", "2048", "-ub", "1024",
        "--host", "127.0.0.1", "--port", str(PORT), "--no-warmup",
    ]
    log("start:", " ".join(args))
    mem0 = free_gb()
    with open(logf, "w", encoding="utf-8", errors="replace") as fh:
        proc = subprocess.Popen(args, stdout=fh, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        ok = wait_health(360)
        if not ok:
            tail = logf.read_text(encoding="utf-8", errors="replace")[-1500:]
            return {"ctx": ctx, "ncmoe": ncmoe, "ok": False,
                    "error": "server did not become healthy", "free_gb_before": mem0,
                    "log_tail": tail}
        mem1 = free_gb()
        prompt = build_prompt(ctx)
        log(f"ctx={ctx} ncmoe={ncmoe} prompt_chars={len(prompt)} free={mem1}GB -> requesting")
        t0 = time.time()
        resp = run_completion(prompt)
        elapsed = time.time() - t0
        if "_error" in resp:
            tail = logf.read_text(encoding="utf-8", errors="replace")[-900:]
            return {"ctx": ctx, "ncmoe": ncmoe, "ok": False,
                    "error": resp["_error"], "body": resp.get("_body", ""),
                    "free_gb_before": mem0, "log_tail": tail}
        tm = resp.get("timings", {})
        return {
            "ctx": ctx,
            "ncmoe": ncmoe,
            "ok": True,
            "free_gb_before": mem0,
            "free_gb_loaded": mem1,
            "prompt_tokens": tm.get("prompt_n"),
            "prefill_tok_s": round(tm.get("prompt_per_second") or 0, 2),
            "decode_tok_s": round(tm.get("predicted_per_second") or 0, 2),
            "generated_tokens": tm.get("predicted_n"),
            "wall_s": round(elapsed, 1),
        }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True)
        time.sleep(3)


def main():
    only = sys.argv[1:] or None
    results = []
    for ctx, candidates in PLAN.items():
        if only and str(ctx) not in only:
            continue
        for ncmoe in candidates:
            kill_servers()
            time.sleep(2)
            res = run_one(ctx, ncmoe)
            append(res)
            results.append(res)
            log("result:", json.dumps(res, ensure_ascii=False))
            kill_servers()
            if res.get("ok"):
                break
    log("done")


if __name__ == "__main__":
    main()

