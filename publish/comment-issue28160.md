# 目标：issue #28160（Vulkan 上 lazy-mode auto 把 qwen4exp 的 prefill 砍半）

https://github.com/ggml-org/llama.cpp/issues/28160

已在本机补测 `--lazy-mode off`，结论：**在 b12977 上不复现**。正文已实测更新，粘贴后不要提交。正文：

---

I tried to reproduce this on a different AMD card and a newer build, and the lazy-mode regression does not show up here.

Hardware: RX 7800 XT 16 GB (gfx1101, RDNA3), Windows 11, llama.cpp **b12977** Vulkan build, Ryzen 5 7500F, 32 GB DDR5. Model: Qwen4-35B-A3B UD-Q4_K_XL (qwen4exp arch, 10.7 GiB engram) with `-ot per_layer_token_embd=CPU`, `-lm mmap`, `-ncmoe 24`, `--moe-cache-mib 2048`, `-c 16384`, `-fa off`, `-b 2048 -ub 1024`.

Same command, only `--lazy-mode` changed:

| `--lazy-mode` | prefill @4361 tokens | prefill @5363 tokens | decode |
|---|---|---|---|
| auto (default) | 291.8 tok/s | 538.7 tok/s | 17.4 tok/s |
| off | 292.0 tok/s | 548.3 tok/s | 15.7 tok/s |

So on this build/card the difference is within noise (0.1% and 1.8%), not the ~2x from the report. Two possible explanations, both testable by you:

1. The regression was introduced by commit 2578138 ("llama: improve TENSOR_READ_LAZY handling", build 10723) and has since been fixed by b12977 — worth checking the changelog rather than assuming.
2. It depends on the specific model: the report used Qwen3.8-Flash-Next IQ4_XS, I used a later Qwen4-35B-A3B UD-Q4_K_XL. Different expert layout/engram split could change how much lazy reads cost.

For completeness, on this same machine the *bigger* prefill factor is not lazy-mode but load mode: with `-lm none` (no mmap) prefill at 4361 tokens is 743 tok/s with `-ub 1024` and 981 tok/s at ~14K tokens, i.e. roughly 2.5x what mmap gives — while decode also goes from ~17 to 37.4 tok/s. If lazy-mode was an mmap-specific workaround, dropping mmap entirely may be the more useful path for this model on 16 GB cards.

Repro scripts (fixed-length decode + long-prompt prefill) are in the repo below; happy to test other builds on gfx1101 if it helps narrow this down.

Repo: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
