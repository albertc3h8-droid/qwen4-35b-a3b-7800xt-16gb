# 知乎回答草稿

适用问题（措辞可换）：「Qwen4-35B-A3B 在消费级显卡上怎么跑？16G 显卡能跑吗？」

发布时第一段请保留披露：数据实测、文字 AI 协助整理。不要改这句。

---

先说结论：**16G 显卡能跑，Q4 量化 36–37 tok/s，Q3 能到 47–52 tok/s**，但前提是别用默认的 mmap 加载方式，否则直接掉到 12 tok/s。

我的机器：Ryzen 5 7500F + 32G DDR5-6400 + RX 7800 XT 16G，Win11，llama.cpp b12977 Vulkan 版。以下数字都是本机实测。

## 一、决定性的一个参数：-lm none

Qwen4 有一个 20B 参数左右的 n-gram 表（engram，存在 `per_layer_token_embd` 里），4bit 量化下约占 10.7 GiB，必须放 CPU 侧：

```
-ot per_layer_token_embd=CPU
```

llama.cpp 会打警告但很多人会忽略：

```
tensor overrides to CPU are used with mmap enabled - consider using --load-mode none for better performance
```

实测同一个模型、同一条命令只改加载方式：

| 加载方式 | Q4 decode |
|---|---|
| mmap（默认） | 12.4 tok/s |
| `-lm none` | 37.4 tok/s |

Q3 也一样：38 → 47–52 tok/s。这一条比换量化、调线程、开关 FA 加起来都重要。

## 二、显存要按“净额”算，-ncmoe 的甜点在溢出边界上方 1 层

16G 卡在 Windows 下实际可用约 13.5G（桌面合成器 DWM 就占 ~2G）。每层专家：Q4 约 497 MiB，Q3 约 410 MiB。`-ncmoe N` 表示 N 层专家留在 CPU。

Q4_K_XL 实测：ncmoe 20 → 17.9、22 → 20.8、**24 → 37.4**、28 → 34.2。
Q3_K_XL：16 → 24.9、**17–18 → 46–52**、20 → 45。

差一层就是断崖式下跌（40–60%），所以要从低往高扫，找到刚不溢出的那个点。

另外提醒：**“共享显存占用高”不等于慢**。Q4 在 ncmoe 24 时共享显存 11.8G，但仍有 37 tok/s——那是 engram 表，每 token 只查一次。真正致命的是每 token 都要随机读的专家权重被挤进共享显存。

## 三、32K 上下文：要降 2 层 ncmoe

`-c 32768 -ncmoe 24` 会直接加载失败：

```
ggml_vulkan: Failed to allocate pinned memory
vk::Device::allocateMemory: ErrorOutOfDeviceMemory
```

改成 `-ncmoe 26` 就能装下，代价是 decode 从 37.4 掉到 36.0（短问答）、14K token 上下文时 29.7。

好消息是 Qwen4 的 KV 极省：只有 10/40 层存 KV（QSA 每 1024 token 稀疏窗口），32K 上下文 KV 才 0.66G。所以 32K 的瓶颈是权重和计算缓冲，不是 KV。

## 四、长文 prefill 用 -ub 1024

14K token 的 prefill：默认 `-ub 512` 是 769 tok/s，`-ub 1024` 提到 981；`-ub 2048` 更快但长文会返回 500（计算缓冲不够）。所以 32K 配置下 1024 是稳定上限。

## 五、我试过但没用的（省得大家再踩）

- `-fa on`：无收益，Q4 11.84 vs 12.38。
- MTP 投机解码：接受率只有 36.7%，12.02 vs 12.38，纯亏；32K 下还要多 1.2G 计算缓冲，直接 OOM。
- 拿 Qwen3-0.6B 当 draft：报 `the target and draft vocabs are not compatible`，词表必须同源，等 Qwen4 自家小模型。
- 线程数 6/8/12：没差别。
- `--moe-cache-mib` 2048 vs 512：没差别。
- Windows 上官方 ROCm 构建：7800XT（gfx1101）枚举不到设备，`--list-devices` 输出 `(none)`，别浪费时间。

## 六、可直接抄的配置

32K、质量优先（Q4）：

```
llama-server -m ...UD-Q4_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 26 --moe-cache-mib 2048 ^
  -c 32768 -ngl 999 -fa off -t 6 -b 2048 -ub 1024
```

8K、速度优先（Q3，47–52 tok/s）：

```
... -ncmoe 18 -c 8192 ...
```

完整的数据表、复现脚本（定长 bench、显存采样）放在我的 GitHub 仓库：<仓库链接>

局限：只在 Windows + Vulkan、单卡 7800XT、32G 内存上验证；N 卡 CUDA 和 Mac Metal 的数字会不一样。超过 32K 的上下文在这台机器上没有验证过。
