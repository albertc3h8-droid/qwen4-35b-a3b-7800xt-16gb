# 目标：PR #33626（Qwen4-35B-A3B 支持）

https://github.com/ggml-org/llama.cpp/pull/33626

粘贴进评论框后**不要提交**，等人确认。正文：

---

Thanks for the Qwen4 support. I've been running UD-Q4_K_XL / UD-Q3_K_XL on a 16 GB RX 7800 XT (gfx1101, Windows 11, Vulkan, build b12977) and want to report a few things that may be useful for the docs or defaults.

**1. mmap + `-ot per_layer_token_embd=CPU` costs 3x on this setup.** With the default load mode, decode is 12.4 tok/s; with `-lm none` it's 37.4 tok/s (same command otherwise, 8K ctx, 400-token decode). llama.cpp does warn:

```
W llama_model_loader: tensor overrides to CPU are used with mmap enabled - consider using --load-mode none for better performance
```

but it's easy to miss because it still runs (just at 1/3 speed). Q3_K_XL goes 38 → 47–52 tok/s. Is that expected for a model with a 10.7 GiB engram table, or is the warning meant to cover exactly this case?

**2. `-ncmoe` has a cliff, not a slope.** On a 16 GB card (~13.5 GB usable with the compositor running), Q4_K_XL: ncmoe 22 → 20.8 tok/s, 24 → 37.4, 28 → 34.2. Q3_K_XL: 16 → 24.9, 17–18 → 46–52, 20 → 45. One layer past the spill point loses 40–60%. Worth documenting "sweep from low to high and take one layer above the cliff".

**3. 32K context needs `-ncmoe 26`.** At `-c 32768 -ncmoe 24`:

```
ggml_vulkan: Failed to allocate pinned memory
ggml_vulkan: vk::Device::allocateMemory: ErrorOutOfDeviceMemory
```

`-ncmoe 26` loads and costs ~8% decode. KV itself is small (10 QSA layers only), so the limit is weights + compute buffers, not KV.

**4. `-b 2048 -ub 1024` helps prefill a lot here:** 14K-token prompt 769 → 981 tok/s; `-ub 2048` returns HTTP 500 at that context size.

**5. MTP is a net loss on this hardware:** acceptance 36.7% (209/570, mean accepted length 2.10) → 12.02 vs 12.38 tok/s, and at 32K it needs ~1.2 GB extra compute buffer and OOMs at `-ncmoe 26`.

Raw tables, the two bench scripts and the configs are in the repo below; happy to retest if a build changes behavior.

Repo: https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb
