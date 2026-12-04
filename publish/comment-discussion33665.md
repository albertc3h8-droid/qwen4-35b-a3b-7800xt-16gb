# 目标：Discussion #33665（Qwen4 三层内存规划器，OdeenChang，0 评论）

https://github.com/ggml-org/llama.cpp/discussions/33665

英文短文，评论区贴。粘贴后不要提交。

---

Nice tool — one data point from a 16 GB card that may be worth folding into the planner defaults.

Setup: RX 7800 XT 16 GB (gfx1101), Windows 11, llama.cpp b12977 Vulkan, Qwen4-35B-A3B UD-Q4_K_XL, 32 GB DDR5.

- engram via `-ot per_layer_token_embd=CPU` + default mmap: **12.4 tok/s** decode; same command with `-lm none`: **37.4 tok/s**. The mmap warning is easy to miss because it still runs, just at 1/3 speed.
- `-ncmoe` cliff on this card (~13.5 GB usable): ncmoe 22 → 20.8, 24 → 37.4, 28 → 34.2 tok/s.
- 32K context needs `-ncmoe 26`; 24 fails with `Failed to allocate pinned memory` / `ErrorOutOfDeviceMemory`. Gets 36.0 tok/s short-context, 29.7 at 14K tokens.
- `-b 2048 -ub 1024` lifts 14K-token prefill from 769 to 981 tok/s (`-ub 2048` returns HTTP 500 there).
- UD-Q3_K_XL at ncmoe 18: 47–52 tok/s decode.

Since the calculator recommends `--lazy-mode auto`: we tested auto vs off with mmap on b12977 and saw no difference (291.8 vs 292.0 tok/s prefill @4.4K), so #28160 looks fixed by now — load mode was the bigger lever.

Raw tables and repro scripts: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
