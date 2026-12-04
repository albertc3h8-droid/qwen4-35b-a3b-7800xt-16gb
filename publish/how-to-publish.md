# 发布步骤（需要你本人确认后再执行）

当前环境检查结果：
- `git` 已安装，但 **`user.name` / `user.email` 未配置**
- `gh` CLI 已登录账号：**albertc3h8-droid**
- 直连 GitHub API 被 SSL 拦，需要走本机代理 `127.0.0.1:7897`

## 1. 补 git 身份（只需一次）

```powershell
git config --global user.name "albertc3h8-droid"
git config --global user.email "<你的 GitHub 邮箱>"
```

邮箱可以用 GitHub 提供的 noreply 地址：`<userid>+albertc3h8-droid@users.noreply.github.com`。

## 2. 本地仓库初始化并提交

```powershell
cd C:\Users\18497\Documents\deepseek-harness\self-bulid\qwen4-7800xt-16gb
git init
git add .
git commit -m "Qwen4-35B-A3B on 16GB RX 7800 XT: benchmarks and configs"
```

## 3. 创建公开仓库并推送（走代理）

```powershell
$env:HTTPS_PROXY = "http://127.0.0.1:7897"
$env:HTTP_PROXY  = "http://127.0.0.1:7897"
gh repo create qwen4-35b-a3b-7800xt-16gb --public --source . --push
```

如果 `gh` 不走代理，先 `gh auth status` 确认，再试：

```powershell
git remote add origin https://github.com/albertc3h8-droid/qwen4-35b-a3b-7800xt-16gb.git
git push -u origin main
```

## 4. 仓库设置（提升可搜索性）

```powershell
gh repo edit --add-topic qwen4,llama-cpp,vulkan,amd,local-llm,moe,16gb --description "Qwen4-35B-A3B on a 16GB RX 7800 XT: 3x speedup from dropping mmap, ncmoe/context tuning, MTP negative results"
```

## 5. 发布到论坛

这三个需要**你本人账号手动发**，我不会代发：

1. **llama.cpp**：用 `publish/llama-cpp-comment.md`，挑一个目标（PR #33626 评论 / #28160 相关 / Discussions 新帖），把 `<link>` 换成仓库地址。
2. **知乎**：用 `publish/zhihu-answer.md`，找一个相关问题回答或发文章。
3. **B 站**：用 `publish/bilibili-post.md`，先发动态，再考虑专栏。

发布前自查：
- 第一段保留“数据实测、AI 协助整理”的披露
- 没有“首先/其次/总之”“希望对你有帮助”这类模板句
- 仓库链接可访问

## 6. 发布后

- 如果有人质疑数据，让对方用 `bench/bench_probe.py` 在同样构建上复测
- 有新的 issue/PR（比如 MTP 在 Vulkan 修好）时更新 README 的 negative results 部分
