# 目标：PR #33626（Qwen4-35B-A3B 支持）

https://github.com/ggml-org/llama.cpp/pull/33626

简短版，粘贴后不要提交。

---

Tested UD-Q4_K_XL / UD-Q3_K_XL on a 16 GB RX 7800 XT (gfx1101, Windows, Vulkan b12977). Three things that might belong in the docs or defaults:

**mmap + `-ot per_layer_token_embd=CPU` costs 3x.** Decode 12.4 tok/s with default mmap vs 37.4 with `-lm none` (8K ctx, 400-token decode). Q3_K_XL: 38 → 47–52 tok/s. llama.cpp warns, but it still runs at 1/3 speed, so it's easy to miss.

**`-ncmoe` has a cliff.** On a 16 GB card (~13.5 GB usable): Q4 ncmoe 22 → 20.8, 24 → 37.4, 28 → 34.2. Q3 ncmoe 16 → 24.9, 17–18 → 46–52, 20 → 45. One layer past the spill point loses 40–60%.

**32K needs `-ncmoe 26`.** At `-c 32768 -ncmoe 24`: `Failed to allocate pinned memory` / `ErrorOutOfDeviceMemory`. `-ncmoe 26` loads, costs ~8%. Also `-b 2048 -ub 1024` lifts 14K-token prefill 769 → 981 tok/s (`-ub 2048` returns 500).

Negative: MTP acceptance 36.7% → 12.02 vs 12.38 tok/s, and OOMs at 32K.

Repro scripts + tables: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
