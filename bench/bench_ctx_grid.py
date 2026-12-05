# -*- coding: utf-8 -*-
"""Uniform -ncmoe grid per context size, for a multi-line chart.

Each context size gets the same ncmoe points so the lines can be compared
directly; points that OOM simply leave a gap in that line.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from urllib import error, request

ROOT = Path(r"C:\Users\18497\Documents\deepseek-harness\self-bulid")
EXE = ROOT / "llama_b12977" / "llama-server.exe"
MODEL = (ROOT / "models" / "Qwen4-35B-A3B-GGUF" / "UD-Q4_K_XL"
         / "Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf")
OUT = Path(__file__).resolve().parent / "results"
RESULT_FILE = OUT / "ctx_grid.json"
PORT = 8299
BASE = f"http://127.0.0.1:{PORT}"

CTX_LIST = [16384, 32768, 65536, 131072]
GRID = [24, 26, 28, 30, 32]

FILLER = ("The history of local language models is a long story of ideas that seemed "
          "impossible until they became ordinary. Every token costs memory bandwidth, "
          "and every layer costs a little more patience. ")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def kill_servers():
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)


def wait_health(timeout_s=360):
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
    target_chars = int(ctx * 0.5 * 4)
    reps = max(1, target_chars // len(FILLER))
    return FILLER * reps + "\n\nAnswer in one short sentence: what is memory bandwidth?"


def run_completion(prompt: str, n_predict=128):
    body = json.dumps({"prompt": prompt, "n_predict": n_predict,
                       "temperature": 0.0, "cache_prompt": False}).encode()
    req = request.Request(f"{BASE}/completion", data=body,
                          headers={"Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=1800) as r:
            return json.loads(r.read())
    except error.HTTPError as e:
        return {"_error": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"_error": f"{type(e).__name__}: {e}"}


def attempt(ctx: int, ncmoe: int) -> dict:
    logf = OUT / f"grid_ctx{ctx}_ncmoe{ncmoe}.log"
    args = [str(EXE), "-m", str(MODEL), "-lm", "none",
            "-ot", "per_layer_token_embd=CPU", "-ncmoe", str(ncmoe),
            "--moe-cache-mib", "2048", "-c", str(ctx), "-ngl", "999",
            "-fa", "off", "-t", "6", "-np", "1", "-b", "2048", "-ub", "1024",
            "--host", "127.0.0.1", "--port", str(PORT), "--no-warmup"]
    kill_servers()
    time.sleep(2)
    with open(logf, "w", encoding="utf-8", errors="replace") as fh:
        proc = subprocess.Popen(args, stdout=fh, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        if not wait_health():
            return {"ctx": ctx, "ncmoe": ncmoe, "ok": False, "error": "no health"}
        resp = run_completion(build_prompt(ctx))
        if "_error" in resp:
            return {"ctx": ctx, "ncmoe": ncmoe, "ok": False, "error": resp["_error"]}
        tm = resp.get("timings", {})
        return {"ctx": ctx, "ncmoe": ncmoe, "ok": True,
                "prompt_tokens": tm.get("prompt_n"),
                "prefill_tok_s": round(tm.get("prompt_per_second") or 0, 2),
                "decode_tok_s": round(tm.get("predicted_per_second") or 0, 2)}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True)
        time.sleep(2)


def append(rec: dict):
    data = json.loads(RESULT_FILE.read_text(encoding="utf-8")) if RESULT_FILE.exists() else []
    data.append(rec)
    RESULT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    for ctx in CTX_LIST:
        for ncmoe in GRID:
            rec = attempt(ctx, ncmoe)
            append(rec)
            log(f"ctx={ctx} ncmoe={ncmoe} ok={rec['ok']} "
                f"decode={rec.get('decode_tok_s')} prefill={rec.get('prefill_tok_s')} "
                f"err={rec.get('error', '')}")
    log("done")


if __name__ == "__main__":
    main()
