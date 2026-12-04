# Draft: comment for a llama.cpp issue / Discussion

Suggested places (pick one; don't spam multiple):
- The Qwen4 support PR's comment thread: https://github.com/ggml-org/llama.cpp/pull/33626
- Issue about Vulkan/qwen4exp prefill: https://github.com/ggml-org/llama.cpp/issues/28160
- llama.cpp Discussions → "Show off your results" category (new thread)

Keep it data-first and short. Do not use marketing tone.

---

**Qwen4-35B-A3B on 16 GB AMD (Vulkan, Windows): `-lm none` vs mmap is a 3x factor**

Sharing measurements from a b12977 Vulkan build on Windows 11, since this cost me most of an afternoon:

Hardware: Ryzen 5 7500F, 32 GB DDR5-6400, RX 7800 XT 16 GB (gfx1101), desktop compositor running (DWM ~2 GB).
Model: unsloth UD-Q4_K_XL (36.2 GB, 10.7 GiB `per_layer_token_embd` engram), UD-Q3_K_XL.

With the default load mode plus `-ot per_layer_token_embd=CPU`, llama.cpp warns:

```
W llama_model_loader: tensor overrides to CPU are used with mmap enabled - consider using --load-mode none for better performance
```

Measured, 8K ctx, 400-token decode, same command otherwise:

| load mode | decode |
|---|---|
| mmap | 12.4 tok/s |
| `-lm none` | 37.4 tok/s |

Q3_K_XL goes 38 → 47–52 tok/s. So it is not a small effect, and the warning is easy to miss because the model still runs.

Two more things that may be useful:

1. The `-ncmoe` sweet spot is immediately above the VRAM spill cliff. On this card (13.5 GB usable), Q4_K_XL: ncmoe 22 → 20.8 tok/s, ncmoe 24 → 37.4, ncmoe 28 → 34.2. Q3_K_XL: 16 → 24.9, 17–18 → 46–52, 20 → 45.
2. "Shared memory usage" alone is misleading: Q4 at ncmoe 24 shows 14.1 GB dedicated + 11.8 GB shared while decoding at 37 tok/s, because that shared part is the engram table (one lookup per token). Per-token random reads of expert weights are what hurt.
3. At `-c 32768`, `-ncmoe 24` fails with `Failed to allocate pinned memory` / `ErrorOutOfDeviceMemory`; `-ncmoe 26` loads and costs ~8%.
4. Prefill improves with `-b 2048 -ub 1024` (14K-token prompt: 769 → 981 tok/s); `-ub 2048` returns HTTP 500 at that context size.
5. MTP (`--spec-type draft-mtp`) is a loss here: acceptance 36.7% → 12.02 vs 12.38 tok/s, and at 32K it needs an extra ~1.2 GB compute buffer and OOMs.

Repro scripts are in the repo linked below (fixed-length bench, per-PID GPU memory sampler). If anyone wants to retest on gfx1101 with a different build, the numbers should be easy to compare.

Repo: <link to your GitHub repo>

---

Notes for the author before posting:
- Replace `<link>` with the repo URL.
- Mention the build hash + driver version if asked.
- If posting to #28160, trim the first two bullet points that don't apply to that issue (lazy-mode specifics are about mmap, ours is about not using mmap) and lead with the prefill/ub data instead.
