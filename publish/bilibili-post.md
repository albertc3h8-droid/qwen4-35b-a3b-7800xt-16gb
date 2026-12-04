# B 站发布草稿

两种形态都给了：**动态**（短，适合先发）和**专栏文章**（长，贴数据）。选一个即可，不要两边同时刷屏。

## 动态（约 300 字）

> Qwen4-35B-A3B 在 16G 显卡上跑起来了，实测 RX 7800 XT + 32G 内存：
> Q4 量化 37 tok/s（32K 上下文 36），Q3 量化 47–52 tok/s。
>
> 关键就一个参数：别用默认的 mmap 加载，加 `-lm none`，否则直接掉到 12 tok/s。第 40 层那个 engram 表一定要用 `-ot per_layer_token_embd=CPU` 放内存。
>
> 另外 16G 卡可用显存实际只有 13.5G，`-ncmoe` 差一层就掉 40%，得从低往高扫。
>
> 完整数据表和复现脚本放 GitHub 了：<仓库链接>
> （数据本人实测，文字由 AI 协助整理）

## 专栏文章标题建议

- 《16G 显存跑 Qwen4-35B-A3B：从 12 tok/s 到 37 tok/s 的调参记录》
- 《Qwen4-35B-A3B 在 7800XT 上的实测：哪些参数有用，哪些是坑》

## 专栏正文

大家好，分享一下这两天在 RX 7800 XT（16G）+ 32G DDR5 上跑 Qwen4-35B-A3B 的实测记录。数据都是本机跑的，命令贴在最后，文字部分由 AI 协助整理。

### 结论先行

| 配置 | 上下文 | decode |
|---|---|---|
| Q4，默认 mmap | 8K | 12.4 tok/s |
| Q4，`-lm none` | 8K | **37.4 tok/s** |
| Q4，`-lm none` | 32K | **36.0 tok/s** |
| Q3，`-lm none` | 8K | **47–52 tok/s** |

### 一、`-lm none` 是决定性的

Qwen4 带一个约 10.7 GiB 的 n-gram 表（engram），必须 `-ot per_layer_token_embd=CPU` 放 CPU。但默认 mmap 模式下它会在文件页缓存里反复进出，llama.cpp 自己会警告，很多人会忽略——结果就是速度只剩三分之一。

### 二、显存按净额算，`-ncmoe` 找溢出边界

16G 卡实际可用约 13.5G（桌面合成器占 2G）。每层专家 Q4 约 497 MiB。实测 ncmoe 22 → 20.8、24 → 37.4、28 → 34.2 tok/s，差一层就是断崖。

### 三、32K 上下文要降 2 层

`-c 32768 -ncmoe 24` 会 `Failed to allocate pinned memory`，改 26 才能装下，代价约 8%。KV 本身很省（只有 10/40 层存 KV，32K 才 0.66G），瓶颈在权重和计算缓冲。

### 四、长文 prefill 用 `-ub 1024`

14K token 的 prefill 从 769 提到 981 tok/s；`-ub 2048` 长文会 500，别贪。

### 五、没用的（省得大家踩）

- `-fa on` 无收益
- MTP 投机解码接受率 36.7%，纯亏，32K 还 OOM
- Qwen3 小模型当 draft：词表不兼容
- Windows 上 ROCm 官方构建：7800XT 枚举不到设备
- 线程数、moe-cache 大小：都没差别

### 六、启动命令

32K 质量优先（Q4）：

```
llama-server -m ...UD-Q4_K_XL-00001-of-00002.gguf ^
  -lm none -ot per_layer_token_embd=CPU -ncmoe 26 --moe-cache-mib 2048 ^
  -c 32768 -ngl 999 -fa off -t 6 -b 2048 -ub 1024
```

8K 速度优先（Q3）：

```
... -ncmoe 18 -c 8192 ...
```

完整数据和脚本：<仓库链接>

（数据本人实测，文字由 AI 协助整理；只在 Windows/Vulkan、单卡 7800XT、32G 内存上验证。）
