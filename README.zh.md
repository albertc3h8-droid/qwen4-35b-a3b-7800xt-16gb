[English](README.md) | **中文**

# Qwen4-35B-A3B 在 16GB AMD 显卡（Windows/Vulkan）上的实测：放弃 mmap 提速 3 倍

本文记录在 **16GB 的 RX 7800 XT** + **32GB DDR5** 上，用 **llama.cpp b12977（Vulkan）** 在 Windows 11 上跑 **Qwen4-35B-A3B**（Unsloth UD-Q4_K_XL / UD-Q3_K_XL）的实测数据。

以下数字均为作者在本机实测（2026-12-04）。文字由 AI 协助整理，命令与数据均为实际运行结果。

## 硬件与软件

| 项目 | 配置 |
|---|---|
| CPU | AMD Ryzen 5 7500F（6C/12T） |
| 内存 | 32 GB DDR5-6400（2×16 GB，memmove 约 60 GB/s） |
| 显卡 | AMD Radeon RX 7800 XT **16 GB**（gfx1101，RDNA3） |
| 系统 | Windows 11，驱动 32.0.32029.2010 |
| 运行时 | llama.cpp **b12977** Vulkan 版（`llama-b12977-bin-win-vulkan-x64.zip`） |
| 模型 | `unsloth/Qwen4-35B-A3B-GGUF`：`UD-Q4_K_XL`（36.2 GB，含 10.7 GiB engram）与 `UD-Q3_K_XL`（30.9 GB） |

## 结论速览

| 配置 | 上下文 | decode | 备注 |
|---|---|---|---|
| Q4_K_XL，默认 mmap | 8K | **12.4 tok/s** | llama.cpp 会警告 mmap + 张量 override |
| Q4_K_XL，`-lm none`，`-ncmoe 24` | 8K | **37.4 tok/s** | 3 倍 |
| Q4_K_XL，`-lm none`，`-ncmoe 26`，`-ub 1024` | 32K | **36.0 tok/s**（短问答），14K token 时 29.7 | 14K token prefill 981 tok/s |
| Q4_K_XL，`-lm none`，`-ncmoe 24`，16K 填满 | 16K | **34.7 tok/s** | 16K 的最快点 |
| Q4_K_XL，`-lm none`，`-ncmoe 29`，64K 填满 | 64K | **28.5 tok/s** | 64K 的最快点 |
| Q3_K_XL，`-lm none`，`-ncmoe 18` | 8K | **47–52 tok/s** | 最快可用配置 |

每个上下文长度都有自己的 `-ncmoe` 最优点，见第三节。

最关键的一个参数是 **`-lm none`**：默认 mmap 加 `-ot per_layer_token_embd=CPU` 时，10.7 GiB 的 engram 表会在文件页缓存里反复进出，decode 直接掉到硬件能力的 1/3。

## 一、用 `-lm none` 替代 mmap

Qwen4 有一个约 20B 参数的 n-gram 表（engram，存在 `per_layer_token_embd` 里），4bit 量化下约占 10.7 GiB。16GB 卡上必须放 CPU 侧：

```
-ot per_layer_token_embd=CPU
```

llama.cpp 自己会打警告：

```
W llama_model_loader: tensor overrides to CPU are used with mmap enabled - consider using --load-mode none for better performance
```

同一台机器、8K 上下文、400 token decode 实测：

| 加载方式 | Q4 decode |
|---|---|
| mmap（默认） | 12.4 tok/s |
| `-lm none` | 37.4 tok/s |

Q3_K_XL 同理，只是基线更高（38 → 47–52 tok/s）。

![加载方式对比](charts/fig1_load_mode.png)

`-lm none` 后 CPU 侧张量直接读进内存。本机内存占用：Q4 在 `-ncmoe 24` 约 23 GB，Q3 在 `-ncmoe 18` 约 19 GB，32GB 都装得下。

## 二、显存按“净额”算，找 `-ncmoe` 的溢出台阶

16GB 卡在桌面合成器运行时可用显存约 13.5 GB（DWM 自身占约 2 GB）。每层专家大小：

- Q4_K_XL：约 497 MiB/层
- Q3_K_XL：约 410 MiB/层

`-ncmoe N` 表示 N 层专家留在 CPU，`40 − N` 层专家（含注意力）进 GPU。逐层扫描会看到一个台阶：

**Q3_K_XL，`-lm none`，8K**（400 token decode）：

| `-ncmoe` | decode |
|---|---|
| 14 | 30.4 |
| 15 | 23.3 |
| 16 | 24.9 |
| **18** | **47.0–51.7** |
| 20 | 45.0–48.0 |

**Q4_K_XL，`-lm none`，8K**：

| `-ncmoe` | decode |
|---|---|
| 20 | 17.9 |
| 22 | 20.8 |
| **24** | **37.0–37.5** |
| 28 | 34.2 |

甜点在“刚好不溢出”的溢出一侧上方 1 层：多放一层就掉 40–60%。

![ncmoe 扫参](charts/fig2_ncmoe_sweep.png)

### “溢出”长什么样

用 `\GPU Process Memory(*)\Dedicated Usage` / `Shared Usage` 按 `llama-server` 的 PID 采样：

| 配置 | 专用 | 共享 | decode |
|---|---|---|---|
| Q3，ncmoe 17 | 14,155 MiB | 612 MiB | 38–45 |
| Q3，ncmoe 16 | 14,136 MiB | 1,001 MiB | 25–27 |
| Q4，ncmoe 24 | 14,091 MiB | 11,826 MiB | 37.4 |

注意最后一行：**共享显存 11.8 GB 仍然很快**，因为那是 engram 表（每 token 只查一次）。真正致命的是**每 token 都要随机读的专家权重**被挤进共享内存。所以单看“共享显存占用”没有意义，要结合张量类型，或者干脆边扫 `-ncmoe` 边测 tok/s。

## 三、上下文越长，`-ncmoe` 最优点越靠上——每个挡位都要重扫

`-c 32768 -ncmoe 24` 直接加载失败：

```
ggml_vulkan: Failed to allocate pinned memory
ggml_vulkan: vk::Device::allocateMemory: ErrorOutOfDeviceMemory
```

所以 8K 的最优点 `-ncmoe 24` 不能直接搬到长上下文。这里有两个坑：

1. **“能装下的最小 `-ncmoe`”不是最快的。** 那一点上专家权重溢进共享系统内存，decode 会掉到 11–22 tok/s。必须扫一段窗口取最快点。
2. 每个上下文长度都要单独扫，每翻一倍甜点通常上移 1–5 层。

实测条件：prompt 填到各上下文约 50%，生成 128 token，`-b 2048 -ub 1024`。

| 上下文 | 最快 `-ncmoe` | decode | prefill | 备注 |
|---|---|---|---|---|
| 8K | 24 | 37.4 | 581（4.3K） | 基线 |
| 16K | 24 | **34.7** | 1203（8.2K） | `20→17.2`、`22→20.3`（溢出）、`27→32.4` |
| 32K | 25 | **32.6** | 860（16.5K） | `24→21.0`（溢出）、`26→32.1`、`28→29.7` |
| 64K | 29 | **28.5** | 1065（32.9K） | `28` OOM、`30→26.9`、`31→25.3` |
| 128K | — | — | — | 装不下：`30` 在 12K token OOM，`32` 在 25K token OOM |

![decode 随上下文与 ncmoe 变化](charts/fig4_ctx_vs_ncmoe.png)

原始输出：`bench/results/ctx_sweep.json`、`ctx_speed_sweep.json`、`ctx_grid.json`；
脚本：`bench/bench_ctx_len.py`、`bench/bench_ctx_speed.py`、`bench/bench_ctx_grid.py`。

KV 本身很省：Qwen4 只有 40 层中的 10 层存 KV（QSA，1024 token 稀疏窗口），其余 30 层是 Gated DeltaNet 的固定状态。8K 时 KV 约 160 MiB + 40 MiB indexer；32K 约 0.66 GB；64K 约 1.3 GB。**长上下文的显存是被专家层和计算缓冲吃掉的，不是 KV。**

## 四、prefill：`-b 2048 -ub 1024`

默认 `-ub 512` 浪费了 prefill 性能：

| `-ub` | prefill @4.3K | prefill @14K |
|---|---|---|
| 512 | 581 | 769 |
| **1024** | **743** | **981** |
| 2048 | 867 | 14K 时 HTTP 500（计算缓冲不够） |

`-ub 2048` 短上下文可用，但 32K 下长文档会失败。`-c 32768` 时 1024 是稳定上限。

## 五、负结果（这些在这台机器上没用）

- **`-fa on`**：Q4 11.84 vs 12.38；Q3 38.25 vs 37.6–39.1。没有收益。稀疏 FA kernel 只做了 CUDA 优化。
- **MTP 投机解码**（`--spec-type draft-mtp`）：接受率 36.7%（209/570，平均接受长度 2.10），Q4 12.02 vs 12.38；Q3 掉到 20.8 vs 37.6。接受率不到约 50% 就是负收益。32K 下还要多约 1.2 GB 计算缓冲，`-ncmoe 26` 会 OOM。
- **跨家族 draft 模型**：Qwen3-0.6B 作为 `-md` 直接报 `the target and draft vocabs are not compatible`。draft 必须与目标同词表，等 Qwen4 官方小模型。
- **线程数**：`-t 6`、`-t 8`、`-t 12` 都在噪声范围内。
- **`--moe-cache-mib`**：2048 与 512 MB 实测无差别（14 层 + 512 MB 缓存时 30.4 tok/s）。
- **`--poll 100`**：无变化。
- **Windows 上的 ROCm**：官方 `llama-b12977-bin-win-rocm` 在 gfx1101 上 `--list-devices` 输出 `(none)`；`HSA_OVERRIDE_GFX_VERSION=11.0.0/1/2` 和把 ROCm 7.1 SDK 加进 `PATH` 都无效。
- **同时跑两个服务实例**：第一个在服务时启动第二个，会把第一个的权重挤出去（36 → 17 tok/s）。A/B 测试前先杀掉旧进程。

## 推荐命令

32K、质量优先（Q4_K_XL）：

```
llama-server -m Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 26 --moe-cache-mib 2048 ^
  -c 32768 -ngl 999 -fa off -t 6 -b 2048 -ub 1024 ^
  --host 127.0.0.1 --port 8199 --no-warmup
```

8K、速度优先（Q3_K_XL）：

```
llama-server -m Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 18 --moe-cache-mib 2048 ^
  -c 8192 -ngl 999 -fa off -t 6 ^
  --host 127.0.0.1 --port 8199 --no-warmup
```

注意：UD-Q3_K_XL 的第二个分片与 UD-Q4_K_XL 的第二个分片字节完全相同（`sha256 419b9385…`），可以硬链接，不必再下载 11.5 GB。

## 复现方法

- `bench/bench_probe.py`：固定 400 token decode，读 `/v1/chat/completions` 返回的 `timings`
- `bench/bench_ctx.py`：长 prompt 的 prefill/decode（字符数 → token）
- `bench/probe_vram2.ps1`：按 PID 采专用/共享显存，45 秒平均

方法：每次只改一个参数、每次重启服务、保持桌面合成器运行（它也算进预算），至少两次取中位数。

## 局限

- 单机、单显卡型号、仅 Windows + Vulkan；NVIDIA/CUDA 与 Mac/Metal 的数字会不同。
- 只测了 Q4_K_XL 与 Q3_K_XL，其他量化会改变 `-ncmoe` 甜点。
- 32K 以上上下文在这台 32GB 机器上没有验证。
