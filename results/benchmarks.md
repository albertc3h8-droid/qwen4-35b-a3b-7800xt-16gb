# Raw benchmark data (2026-12-04)

Machine: Ryzen 5 7500F, 32 GB DDR5-6400, RX 7800 XT 16 GB, Win11, llama.cpp b12977 (Vulkan).
Method: `/v1/chat/completions` with `max_tokens=400` (or 64 for long-prompt runs), temperature 0, thinking off; `timings.predicted_per_second`.

## Throughput

| Model | Load mode | `-ncmoe` | Context | Prompt tokens | Decode (tok/s) | Prefill (tok/s) |
|---|---|---|---|---|---|---|
| Q4_K_XL | mmap | 32 | 8192 | 48 | 12.38 | 13.2 |
| Q4_K_XL | `-lm none` | 24 | 8192 | 48 | 37.4 | 18.7 |
| Q4_K_XL | `-lm none` | 24 | 8192 | 4 | 37.0–37.5 | 39–40 |
| Q4_K_XL | `-lm none` | 26 | 32768 | 48 | 36.0 | 18.1 |
| Q4_K_XL | `-lm none` | 26 | 32768 | 4.3K | 32.8 | 742 (`-ub 1024`) |
| Q4_K_XL | `-lm none` | 26 | 32768 | 14K | 29.7 | 981 (`-ub 1024`) |
| Q3_K_XL | mmap | 17 | 8192 | 48 | 37.6–39.1 | 14.4 |
| Q3_K_XL | `-lm none` | 18 | 8192 | 48 | 47.0 | — |
| Q3_K_XL | `-lm none` | 18 | 8192 | 4 | 51.7 | 57 |

## `-ncmoe` sweeps

Q3_K_XL, `-lm none`, 8K context:

| `-ncmoe` | Decode (tok/s) |
|---|---|
| 14 | 30.4 |
| 15 | 23.3 |
| 16 | 24.9 |
| 17 | 46.2 / 50.1 |
| 18 | 47.0 / 51.7 |
| 20 | 45.0 / 48.0 |

Q4_K_XL, `-lm none`, 8K context:

| `-ncmoe` | Decode (tok/s) |
|---|---|
| 20 | 17.9 |
| 22 | 20.8 |
| 24 | 37.0–37.5 |
| 28 | 34.2 |

Q4_K_XL, mmap, 8K context (for reference):

| `-ncmoe` | Decode (tok/s) | Shared VRAM leak |
|---|---|---|
| 10 | 11.6–13.9 | 9.7 GB |
| 20 | 12.5 | 3.4 GB |
| 32 | 12.4 | 0.48 GB |

## VRAM per PID (Windows `GPU Process Memory` counters)

| Config | Dedicated | Shared | Decode |
|---|---|---|---|
| Q3_K_XL, ncmoe 17 | 14,155 MiB | 612 MiB | 38–45 |
| Q3_K_XL, ncmoe 16 | 14,136 MiB | 1,001 MiB | 25–27 |
| Q3_K_XL, ncmoe 14 + moe-cache 512 | 13,839 MiB | 487 MiB | 30.4 |
| Q4_K_XL, ncmoe 24 | 14,091 MiB | 11,826 MiB (engram) | 37.4 |

## Prefill vs ubatch (Q4_K_XL, `-lm none`, `-ncmoe 26`, 32K context)

| `-ub` | @4.3K tokens | @14K tokens |
|---|---|---|
| 512 | 581 | 769 |
| 1024 | 743 | 981 |
| 2048 | 867 | HTTP 500 |
| 4096 | n/a | HTTP 500 |

## Speculative decoding / MTP

| Setup | Acceptance | Decode (tok/s) |
|---|---|---|
| Q4, no spec | — | 12.38 (mmap) / 37.4 (`-lm none`) |
| Q4 + MTP n=3 | 36.7% (209/570), mean len 2.10 | 12.02 |
| Q3 + MTP n=3 | — | 20.8 (baseline 37.6) |
| Q4 32K + MTP n=2 | — | load fails: needs +1.2 GB compute buffer |
| Q4 + Qwen3-0.6B draft | — | rejected: incompatible vocab |

Draft-only speed reference: Qwen3-0.6B Q8_0, full GPU, 296 tok/s generation.

## Failed loads

- `-c 32768 -ncmoe 24`: `Failed to allocate pinned memory`, `ErrorOutOfDeviceMemory`
- `-ub 2048/4096` with 14K-token prompt at 32K: HTTP 500 during prefill
- ROCm build (b12977, Windows): `--list-devices` → `(none)`

## lazy-mode comparison (mmap only, #28160)

Same command, only `--lazy-mode` changed. mmap + `-ot per_layer_token_embd=CPU`,
`-ncmoe 24`, `--moe-cache-mib 2048`, `-c 16384`, `-fa off`, `-b 2048 -ub 1024`:

| `--lazy-mode` | prefill @4361 tok | prefill @5363 tok | decode |
|---|---|---|---|
| auto (default) | 291.8 tok/s | 538.7 tok/s | 17.4 tok/s |
| off | 292.0 tok/s | 548.3 tok/s | 15.7 tok/s |

Conclusion: on b12977 + gfx1101 the ~2x prefill regression from issue #28160 does not reproduce.
For comparison, `-lm none` gives 743 tok/s @4361 and 981 tok/s @14K tokens (and 37.4 tok/s decode),
so load mode matters far more than lazy-mode here.
