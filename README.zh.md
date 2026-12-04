# 中文说明（简版）

完整数据见 [README.md](README.md)（英文，面向 GitHub/llama.cpp 读者）。

## 一句话结论

RX 7800 XT 16G + 32G DDR5，llama.cpp b12977 Vulkan：

| 配置 | 上下文 | decode |
|---|---|---|
| Q4_K_XL，默认 mmap | 8K | 12.4 tok/s |
| Q4_K_XL，`-lm none` | 8K | **37.4 tok/s** |
| Q4_K_XL，`-lm none` | 32K | **36.0 tok/s**（14K token 时 29.7） |
| Q3_K_XL，`-lm none` | 8K | **47–52 tok/s** |

## 三个关键点

1. **不要用 mmap**：`-lm none` + `-ot per_layer_token_embd=CPU`，否则 engram 表在页缓存里来回倒腾，速度只剩 1/3。
2. **`-ncmoe` 找溢出边界**：16G 卡净可用约 13.5G，差一层就掉 40–60%（Q4 甜点 24、Q3 甜点 17–18）。
3. **32K 要降 2 层**：`-ncmoe 26`，再配 `-b 2048 -ub 1024` 提 prefill。

## 复现

- `bench/bench_probe.py`：定长 400 token 测 decode
- `bench/bench_ctx.py`：长文 prefill/decode
- `bench/probe_vram2.ps1`：按 PID 采专用/共享显存

数据本人实测，文字由 AI 协助整理。
