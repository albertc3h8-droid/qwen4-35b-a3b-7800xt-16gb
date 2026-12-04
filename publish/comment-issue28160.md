# 目标：issue #28160（Vulkan 上 lazy-mode auto 把 qwen4exp 的 prefill 砍半）

https://github.com/ggml-org/llama.cpp/issues/28160

这份回复只针对该 issue 的 prefill 话题，不要贴 Qwen4 的完整调参表。粘贴后**不要提交**。正文：

---

Data point from a different AMD card, though with a different load mode, in case it helps triangulate the lazy-mode issue.

Hardware: RX 7800 XT 16 GB (gfx1101, RDNA3), Windows 11, Vulkan build b12977, ryzen 5 7500F, 32 GB DDR5. Model: Qwen4-35B-A3B UD-Q4_K_XL (qwen4exp arch, 10.7 GiB engram) with `-ot per_layer_token_embd=CPU`.

I did **not** test `--lazy-mode off` with mmap (I dropped mmap entirely after seeing decode collapse from 37.4 to 12.4 tok/s when the engram table is paged through the file cache). So this is not a direct confirmation of the regression — treat it as a boundary condition for the report.

What I can add about prefill on this card:

- With `-lm none` (no mmap), prefill at 4.3K tokens is 581 tok/s with `-ub 512` and 743 tok/s with `-ub 1024`; at 14K tokens it's 769 → 981 tok/s. So ubatch size alone moves prefill by ~28% and 27% respectively.
- `-ub 2048` returns HTTP 500 on a 14K-token prompt at 32K context (`failed to allocate compute pp buffers`), i.e. there is a compute-buffer ceiling that interacts with context size.
- If the lazy-mode auto/off regression is about how TENSOR_READ_LAZY interacts with mmap on this architecture, it may be worth checking whether `-ub` changes the magnitude — in my runs the prefill numbers were stable across repeated restarts, so it looks deterministic rather than a warm-up artifact.

Repro scripts (fixed-length decode + long-prompt prefill) are in the repo below; I can run `--lazy-mode off` with mmap on request if that helps confirm the issue on gfx1101.

Repo: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
