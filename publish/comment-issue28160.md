# 目标：issue #28160（lazy-mode auto 把 qwen4exp prefill 砍半）

https://github.com/ggml-org/llama.cpp/issues/28160

简短版，粘贴后不要提交。

---

Not reproducible on my setup (b12977, gfx1101). Same command, only `--lazy-mode` changed:

| `--lazy-mode` | prefill @4361 tok | prefill @5363 tok |
|---|---|---|
| auto (default) | 291.8 tok/s | 538.7 tok/s |
| off | 292.0 tok/s | 548.3 tok/s |

Within noise, not ~2x. Hardware: RX 7800 XT 16 GB (gfx1101), Windows 11, b12977 Vulkan, Qwen4-35B-A3B UD-Q4_K_XL with `-ot per_layer_token_embd=CPU`, `-lm mmap`, `-ncmoe 24`, `-c 16384`, `-ub 1024`.

Possibly fixed after build 10723, or model-specific — your report used Qwen3.8-Flash-Next IQ4_XS, I used a later Qwen4-35B-A3B quant.

FWIW load mode matters far more here: `-lm none` gives 743 tok/s prefill @4.4K and 37.4 tok/s decode, vs ~292 and ~17 with mmap.

Repro scripts: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
