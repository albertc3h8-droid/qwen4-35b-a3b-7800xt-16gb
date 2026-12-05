以下数据是我在自己那台 Ryzen 5 7500F + RX 7800 XT 16G 的 Windows 机器上实测的，文字由 AI 协助整理。

结论先说：这块 16G 显存的 RX 7800 XT 能跑 Qwen4-35B-A3B——Q4 量化 36–37 tok/s，Q3 能到 47–52 tok/s。前提是别用默认的 mmap 加载，否则只有 12 tok/s。

我的机器：Ryzen 5 7500F + 32G DDR5-6400 + RX 7800 XT 16G，Win11，llama.cpp b12977 Vulkan 版。以下均为本机实测。

一、关键就一个参数：-lm none

（图 1：加载方式对比）

Qwen4 带了一张约 10.7 GiB 的 n-gram 表（engram），得用 -ot per_layer_token_embd=CPU 把它放到 CPU 侧。这时如果还用默认的 mmap 加载，这张表每生成一个 token 都要走一遍文件页缓存，速度直接掉回 12 tok/s。llama.cpp 启动日志里那句“tensor overrides to CPU are used with mmap enabled - consider using --load-mode none”说的就是这件事。把加载方式切成 -lm none 之后，Q4 量化从 12.4 tok/s 提到 37.4 tok/s，Q3 从 38 提到约 49.5。

二、ncmoe 是台阶，不是斜坡

（图 2：ncmoe 扫参）

16G 卡实际可用约 13.5G，桌面合成器 DWM 就占约 2G。每层专家 Q4 约 497 MiB、Q3 约 410 MiB，所以 -ncmoe 差两层就是 40–60% 的落差，要从低往高扫到刚好不溢出。另外，“共享显存占用高”不等于慢：Q4 在 ncmoe 24 时共享显存 11.8G，仍有 37 tok/s——那是每 token 只查一次的 engram 表；真正致命的是每 token 随机读的专家权重被挤进共享显存。

三、上下文能开多大：32K 最稳，64K 是上限，128K 装不下

上下文一大，能塞进显存的专家层就少，-ncmoe 要跟着往上调。我给 16K、32K、64K 各扫了一串 -ncmoe，每个上下文一条线，横轴是卸载层数、纵轴是生成速度：

（图 3：上下文长度 × -ncmoe）

- 16K：-ncmoe 24 最快，decode 33–35 tok/s，再往上加层数就一路往下掉
- 32K：-ncmoe 25–26 最快，decode 31–33 tok/s；低于 25 就溢出，掉到 21 左右
- 64K：-ncmoe 29 起才装得下，27–28 tok/s
- 128K：-ncmoe 24 就加载失败，这条线不存在

曲线形状说明两件事。左边那段陡降，是专家权重被挤出显存、走共享显存取数，速度掉到十几；右边那段缓降，是越来越多专家层跑在 CPU 上。所以别抄死一个数：同样 -ncmoe 24，16K 下是 34，放到 32K 只剩 21。换上下文就重新扫一遍，从「能用」往上试到「刚好不溢出」为止。

一句话：日常 32K 最稳，64K 能用但只有 28 左右，128K 在这台 16G 卡上只存在于纸面。KV 其实很省（只有 10/40 层存 KV，32K 才 0.66G），吃掉显存的是计算缓冲加专家权重。

顺带解释两个参数，调上下文时会用到：

-b 2048 是一次最多攒多少 token，-ub 是每次前向真正算多少 token（ubatch）。-ub 从 512 提到 1024，14K token 的长文 prefill 从 769 提到 981 tok/s；再提到 2048 会更快，但计算缓冲超显存，长文直接返回 500。所以 32K 配置下 1024 是稳定上限。

（图 4：长文 prefill 对比）

四、试过但没用的

- -fa on：无收益，Q4 开不开都是 11.8 和 12.4 tok/s
- MTP 投机解码：接受率只有 36.7%，纯亏，32K 下还多占 1.2G 缓冲直接 OOM
- 拿 Qwen3-0.6B 当 draft 模型：报词表不兼容，投机解码要求两个模型同词表
- 线程数 6/8/12：没有差别
- --moe-cache-mib 2048 和 512：没有差别
- lazy-mode auto/off：b12977 上没差别（291.8 vs 292.0 tok/s prefill）
- 官方 Windows ROCm 构建：枚举不到 gfx1101，--list-devices 输出 none
- 服务运行时再启动第二个实例：会把在跑的服务挤到 17 tok/s，调参前先杀旧进程

五、可直接抄的配置

32K、质量优先（Q4，最稳）：llama-server -m ...UD-Q4_K_XL-00001-of-00002.gguf -lm none -ot per_layer_token_embd=CPU -ncmoe 26 --moe-cache-mib 2048 -c 32768 -ngl 999 -fa off -t 6 -b 2048 -ub 1024 --host 127.0.0.1 --port 8199 --no-warmup

64K 想试的话：同上，把 -c 32768 换成 -c 65536、-ncmoe 26 换成 -ncmoe 30，速度会掉到 24 tok/s 左右。

8K、速度优先（Q3，47–52 tok/s）：同上，换 UD-Q3_K_XL 的 00001、-ncmoe 18、-c 8192。

完整数据表与复现脚本在 GitHub：https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb

局限：只在 Windows + Vulkan、单卡 7800XT、32G 内存上验证；N 卡 CUDA 与 Mac Metal 的数字会不一样。
