**English** | [中文](README.zh.md)

# Qwen4-35B-A3B on a 16 GB AMD GPU (Windows/Vulkan): 3x speedup from dropping `mmap`

Practical benchmark notes for running **Qwen4-35B-A3B** (Unsloth UD-Q4_K_XL / UD-Q3_K_XL) on a **16 GB AMD Radeon RX 7800 XT** with **32 GB DDR5**, using **llama.cpp b12977 (Vulkan)** on Windows 11.

All numbers below are measured by the author on this exact machine (2026-12-04). Text was organized with AI assistance; data and commands were run for real.

## Hardware / software

| Item | Value |
|---|---|
| CPU | AMD Ryzen 5 7500F (6C/12T) |
| RAM | 32 GB DDR5-6400 (2×16 GB, ~60 GB/s memmove) |
| GPU | AMD Radeon RX 7800 XT **16 GB** (gfx1101, RDNA3) |
| OS | Windows 11, driver 32.0.32029.2010 |
| Runtime | llama.cpp **b12977**, Vulkan build (`llama-b12977-bin-win-vulkan-x64.zip`) |
| Model | `unsloth/Qwen4-35B-A3B-GGUF`: `UD-Q4_K_XL` (36.2 GB, 10.7 GiB engram) and `UD-Q3_K_XL` (30.9 GB) |

## TL;DR

| Config | Context | Decode | Notes |
|---|---|---|---|
| Q4_K_XL, default mmap | 8K | **12.4 tok/s** | llama.cpp warns about mmap + tensor override |
| Q4_K_XL, `-lm none`, `-ncmoe 24` | 8K | **37.4 tok/s** | 3x faster |
| Q4_K_XL, `-lm none`, `-ncmoe 26`, `-ub 1024` | 32K | **36.0 tok/s** (short), 29.7 @14K tokens | prefill 981 tok/s @14K |
| Q4_K_XL, `-lm none`, `-ncmoe 24`, 16K filled | 16K | **34.7 tok/s** | fastest point at 16K |
| Q4_K_XL, `-lm none`, `-ncmoe 29`, 64K filled | 64K | **28.5 tok/s** | fastest point at 64K |
| Q3_K_XL, `-lm none`, `-ncmoe 18` | 8K | **47–52 tok/s** | fastest usable config |

Every context size has its own sweet spot for `-ncmoe`; see section 3.

The single biggest win is **`-lm none`**: with the default mmap plus `-ot per_layer_token_embd=CPU`, the 10.7 GiB engram table keeps churning through the file page cache, and decode collapses to ~1/3 of what the hardware can do.

## 1. `-lm none` instead of mmap

Qwen4 stores a ~20B-parameter n-gram ("engram") table as `per_layer_token_embd`, ~30% of a 4-bit GGUF. On a 16 GB card it must live on the CPU side:

```
-ot per_layer_token_embd=CPU
```

llama.cpp itself warns:

```
W llama_model_loader: tensor overrides to CPU are used with mmap enabled - consider using --load-mode none for better performance
```

Measured, same machine, 8K context, 400-token decode:

| Load mode | Q4 decode |
|---|---|
| mmap (default) | 12.4 tok/s |
| `-lm none` | 37.4 tok/s |

![Load mode comparison](charts/fig1_load_mode.png)

Q3_K_XL behaves the same, just from a higher baseline (38 → 47–52 tok/s).

With `-lm none` the CPU-side tensors are read straight into RAM. RAM usage on this box: Q4 at `-ncmoe 24` ≈ 23 GB; Q3 at `-ncmoe 18` ≈ 19 GB. Both fit in 32 GB.

## 2. Budget VRAM as net, not nominal — and find the `-ncmoe` cliff

On a 16 GB card with a desktop compositor running, usable VRAM is ≈ 13.5 GB (DWM alone held ~2 GB here). Per-layer expert size:

- Q4_K_XL: ≈ 497 MiB of experts per layer
- Q3_K_XL: ≈ 410 MiB per layer

`-ncmoe N` = number of layers whose experts stay on CPU; `40 − N` layers of experts (plus attention) go to the GPU. Sweep N and watch for a cliff:

**Q3_K_XL, `-lm none`, 8K** (decode, 400 tokens):

| `-ncmoe` | decode |
|---|---|
| 14 | 30.4 |
| 15 | 23.3 |
| 16 | 24.9 |
| **18** | **47.0–51.7** |
| 20 | 45.0–48.0 |

**Q4_K_XL, `-lm none`, 8K**:

| `-ncmoe` | decode |
|---|---|
| 20 | 17.9 |
| 22 | 20.8 |
| **24** | **37.0–37.5** |
| 28 | 34.2 |

The sweet spot is *just past* the point where the GPU stops spilling: one layer too many and decode drops 40–60%.

![ncmoe sweep](charts/fig2_ncmoe_sweep.png)

### What "spilling" actually looks like

Sampled with `\GPU Process Memory(*)\Dedicated Usage` / `Shared Usage` filtered to the `llama-server` PID:

| Config | Dedicated | Shared | decode |
|---|---|---|---|
| Q3, ncmoe 17 | 14,155 MiB | 612 MiB | 38–45 |
| Q3, ncmoe 16 | 14,136 MiB | 1,001 MiB | 25–27 |
| Q4, ncmoe 24 | 14,091 MiB | 11,826 MiB | 37.4 |

Note the last row: **11.8 GB in shared memory and still fast**, because that shared allocation is the engram table (looked up once per token). What kills performance is *random per-token reads of expert weights* landing in shared memory. So "shared memory usage" alone is not a useful warning sign — sample it per tensor role, or just measure tok/s while sweeping `-ncmoe`.

## 3. Context length moves the sweet spot — resweep `-ncmoe` per context

At `-c 32768` with `-ncmoe 24` the model fails to load:

```
ggml_vulkan: Failed to allocate pinned memory
ggml_vulkan: vk::Device::allocateMemory: ErrorOutOfDeviceMemory
```

So the 8K optimum (`-ncmoe 24`) does not transfer to longer contexts. Two traps here:

1. **The smallest `-ncmoe` that merely loads is not the fastest.** At that point expert weights spill into shared system memory and decode collapses to 11–22 tok/s. Always sweep a window and take the fastest point.
2. Each context size needs its own sweep; the sweet spot moves up by 1–5 layers per doubling.

Measured with a prompt filled to ~50% of each context, 128 generated tokens, `-b 2048 -ub 1024`:

| Context | Fastest `-ncmoe` | Decode | Prefill | Notes |
|---|---|---|---|---|
| 8K | 24 | 37.4 | 581 @4.3K | baseline |
| 16K | 24 | **34.7** | 1203 @8.2K | `-ncmoe 20→17.2`, `22→20.3` (spilling), `27→32.4` |
| 32K | 25 | **32.6** | 860 @16.5K | `24→21.0` (spilling), `26→32.1`, `28→29.7` |
| 64K | 29 | **28.5** | 1065 @32.9K | `28` OOM, `30→26.9`, `31→25.3` |
| 128K | — | — | — | does not fit: `30` OOM at 12K tokens, `32` OOM at 25K tokens |

![decode vs context and ncmoe](charts/fig4_ctx_vs_ncmoe.png)

Raw output for the fixed-per-context runs and the grid: `bench/results/ctx_sweep.json`,
`bench/results/ctx_speed_sweep.json`, `bench/results/ctx_grid.json`;
scripts: `bench/bench_ctx_len.py`, `bench/bench_ctx_speed.py`, `bench/bench_ctx_grid.py`.

KV is tiny here: Qwen4 stores KV only on 10 of 40 layers (QSA, 1024-token sparse window); the other 30 are Gated DeltaNet with a fixed state. KV at 8K ≈ 160 MiB + 40 MiB indexer; 32K ≈ 0.66 GB; 64K ≈ 1.3 GB. **Long context costs VRAM through expert layers and compute buffers, not KV.**

## 4. Prefill: `-b 2048 -ub 1024`

Default `-ub 512` left prefill on the table:

| `-ub` | prefill @4.3K | prefill @14K |
|---|---|---|
| 512 | 581 | 769 |
| **1024** | **743** | **981** |
| 2048 | 867 | HTTP 500 at 14K (compute buffers too small) |

`-ub 2048` is fine for short contexts, but at 32K it fails on long documents. `-ub 1024` is the safe upper bound at `-c 32768`.

## 5. Negative results (things that don't help here)

- **`-fa on`**: Q4 11.84 vs 12.38; Q3 38.25 vs 37.6–39.1. No gain. Sparse-FA kernels are CUDA-optimized; on Vulkan the QSA path is not faster.
- **MTP speculative decoding** (`--spec-type draft-mtp`): acceptance 36.7% (209/570, mean accepted length 2.10) → 12.02 vs 12.38 tok/s on Q4; Q3 collapsed to 20.8 vs 37.6. Negative until acceptance > ~50%. At 32K it also needs an extra ~1.2 GB compute buffer and OOMs at `-ncmoe 26`.
- **Cross-family draft model**: Qwen3-0.6B as `-md` fails immediately: `the target and draft vocabs are not compatible`. The draft must share the target tokenizer; wait for an official Qwen4 small model.
- **Thread count**: `-t 6`, `-t 8`, `-t 12` all within noise.
- **`--moe-cache-mib`**: 2048 vs 512 MB made no measurable difference at 512 MB (tested with 14 layers + 512 MB cache: 30.4 tok/s).
- **`--poll 100`**: no change.
- **ROCm on Windows**: official `llama-b12977-bin-win-rocm` enumerates no devices on gfx1101 (`--list-devices` → `(none)`); `HSA_OVERRIDE_GFX_VERSION=11.0.0/1/2` and adding the ROCm 7.1 SDK to `PATH` did not help.
- **Two server instances**: starting a second instance while the first is serving evicts the first one's weights (36 → 17 tok/s). Kill the old process before A/B testing.

## Recommended commands

32K, quality first (Q4_K_XL):

```
llama-server -m Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 26 --moe-cache-mib 2048 ^
  -c 32768 -ngl 999 -fa off -t 6 -b 2048 -ub 1024 ^
  --host 127.0.0.1 --port 8199 --no-warmup
```

8K, speed first (Q3_K_XL):

```
llama-server -m Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 18 --moe-cache-mib 2048 ^
  -c 8192 -ngl 999 -fa off -t 6 ^
  --host 127.0.0.1 --port 8199 --no-warmup
```

Note: UD-Q3_K_XL's second shard is byte-identical to UD-Q4_K_XL's second shard (`sha256 419b9385…`); you can hard-link it instead of downloading 11.5 GB twice.

## Reproducing the measurements

- `bench/bench_probe.py` — fixed 400-token decode, reads `timings` from `/v1/chat/completions`
- `bench/bench_ctx.py` — long-prompt prefill/decode (chars → tokens)
- `bench/probe_vram2.ps1` — per-PID dedicated/shared GPU memory, 45 s average

Method: change one knob per run, restart the server between runs, keep the desktop compositor running (it is part of the budget), and take medians of at least two runs.

## Caveats

- Single machine, single GPU model, Windows + Vulkan only; NVIDIA/CUDA or Mac/Metal numbers will differ.
- Only Q4_K_XL and Q3_K_XL were tested; other quants will shift the `-ncmoe` sweet spot.
- Context beyond 32K was not validated on this 32 GB machine.
