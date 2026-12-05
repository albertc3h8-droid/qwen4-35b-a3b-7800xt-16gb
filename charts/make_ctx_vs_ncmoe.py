# -*- coding: utf-8 -*-
"""Multi-line chart: decode speed vs -ncmoe, one line per context size.

Data merged from bench/results/ctx_speed_sweep.json and ctx_grid.json.
OOM / load failures are drawn as red crosses at the bottom of the plot.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "bench" / "results"
OUT = HERE

plt.rcParams.update({
    "font.family": ["Microsoft YaHei", "SimHei", "sans-serif"],
    "axes.unicode_minus": False,
    "figure.dpi": 200,
    "savefig.dpi": 200,
    "axes.edgecolor": "#cccccc",
    "axes.linewidth": 0.8,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9,
    "legend.fontsize": 9.5,
    "figure.facecolor": "white",
})

records = []
for name in ("ctx_speed_sweep.json", "ctx_grid.json"):
    p = RES / name
    if p.exists():
        records.extend(json.loads(p.read_text(encoding="utf-8")))

# (ctx, ncmoe) -> list of decode values of successful runs
ok = {}
fail = set()
for r in records:
    key = (r["ctx"], r["ncmoe"])
    if r.get("ok") and r.get("decode_tok_s"):
        ok.setdefault(key, []).append(r["decode_tok_s"])
    else:
        fail.add(key)

series = {16384: ("16K", "#2f6fd0"), 32768: ("32K", "#e07b39"), 65536: ("64K", "#3f9a5d")}

fig, ax = plt.subplots(figsize=(7.6, 4.0))
for ctx, (label, color) in series.items():
    xs, ys = [], []
    for (c, n), vals in sorted(ok.items()):
        if c == ctx:
            xs.append(n)
            ys.append(float(np.mean(vals)))
    ax.plot(xs, ys, "-o", color=color, linewidth=1.9, markersize=5.5,
            label=f"{label} 上下文", zorder=3)

    # mark failures for this context along the bottom
    fx = sorted(n for (c, n) in fail if c == ctx)
    if fx:
        ax.scatter(fx, [1.2] * len(fx), marker="x", color=color, s=42,
                   linewidths=1.8, zorder=4)

for (c, n) in sorted(fail):
    if c == 131072:
        continue

ax.annotate("× = 装不下（OOM／加载失败）", xy=(0.015, 0.02), xycoords="axes fraction",
            fontsize=9, color="#c0392b")

ax.set_xlabel("-ncmoe（留在 CPU 的专家层数，越大越省显存、算得越慢）")
ax.set_ylabel("decode 速度（tok/s）")
ax.set_xticks(sorted({n for (_, n) in ok} | {n for (_, n) in fail if n <= 32}))
ax.set_ylim(0, 38)
ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
ax.set_axisbelow(True)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0.0, 0.10))
ax.set_title("不同上下文档位下，decode 速度随 -ncmoe 的变化（Q4_K_XL）")

fig.tight_layout()
fig.text(0.5, -0.045,
         "注：128K 上下文从 -ncmoe 24 起就无法加载，图上没有它的曲线。",
         ha="center", va="top", fontsize=9.2, color="#7a4b00")
fig.savefig(OUT / "fig4_ctx_vs_ncmoe.png", bbox_inches="tight")
print("wrote fig4_ctx_vs_ncmoe.png")


