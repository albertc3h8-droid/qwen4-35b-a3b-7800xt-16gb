# -*- coding: utf-8 -*-
"""Generate article charts for the Qwen4-35B-A3B on RX 7800 XT write-up."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent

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
    "xtick.labelsize": 10,
    "ytick.labelsize": 9.5,
    "figure.facecolor": "white",
})

BLUE = "#2f6fd0"
ORANGE = "#e07b39"
GREY = "#8a8f98"


def style_ax(ax, ylabel):
    ax.set_ylabel(ylabel)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- fig 1: load mode
fig, ax = plt.subplots(figsize=(7.2, 3.6))
x = np.arange(2)
width = 0.32
mmap_vals = [12.4, 38.0]
none_vals = [37.4, 49.5]
b1 = ax.bar(x - width / 2, mmap_vals, width, label="mmap（默认）", color=GREY)
b2 = ax.bar(x + width / 2, none_vals, width, label="-lm none", color=BLUE)

for bars in (b1, b2):
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:.1f}", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9.5, xytext=(0, 2),
                    textcoords="offset points")

for i, (a, b) in enumerate(zip(mmap_vals, none_vals)):
    ax.annotate(f"×{b / a:.1f}", (i, max(a, b) + 4.5), ha="center",
                fontsize=12, fontweight="bold", color="#c0392b")

ax.set_xticks(x)
ax.set_xticklabels(["Q4_K_XL（33.7 GiB）", "Q3_K_XL（30.9 GiB）"])
ax.set_ylim(0, 62)
style_ax(ax, "decode 速度（tok/s）")
ax.set_title("同一模型、同一条命令，只改加载方式")
ax.legend(frameon=False, loc="upper left", fontsize=9.5)
fig.tight_layout()
fig.savefig(OUT / "fig1_load_mode.png", bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig 2: ncmoe sweep
q4_x = [20, 22, 24, 28]
q4_y = [17.9, 20.8, 37.4, 34.2]
q3_x = [16, 17, 18, 20]
q3_y = [24.9, 46.0, 52.0, 45.0]

fig, ax = plt.subplots(figsize=(7.2, 3.8))
ax.plot(q4_x, q4_y, "-o", color=BLUE, linewidth=1.8, markersize=5, label="Q4_K_XL")
ax.plot(q3_x, q3_y, "-s", color=ORANGE, linewidth=1.8, markersize=5, label="Q3_K_XL")

for xs, ys in ((q4_x, q4_y), (q3_x, q3_y)):
    for xv, yv in zip(xs, ys):
        ax.annotate(f"{yv:.1f}", (xv, yv), textcoords="offset points",
                    xytext=(0, 9), ha="center", fontsize=8.5, color="#444444")

ax.annotate("24 层刚好吃满显存\n差 2 层就掉到 20", xy=(24, 37.4), xytext=(25.2, 12),
            fontsize=9, color="#c0392b",
            arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.2))
ax.annotate("18 层是 Q3 的甜点", xy=(18.2, 52.6), xytext=(20.6, 58.5),
            fontsize=9, color="#b06020",
            arrowprops=dict(arrowstyle="->", color="#b06020", lw=1.2))

ax.set_xlabel("-ncmoe（留在 CPU 的专家层数，越大越省显存）")
style_ax(ax, "decode 速度（tok/s）")
ax.set_ylim(0, 66)
ax.set_xlim(15.2, 29.2)
ax.set_xticks(sorted(set(q4_x + q3_x)))
ax.set_title("ncmoe 是台阶不是斜坡：扫到刚好不溢出那一层")
ax.legend(frameon=False, loc="lower right", fontsize=9.5)
fig.tight_layout()
fig.savefig(OUT / "fig2_ncmoe_sweep.png", bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig 3: prefill batch size
fig, ax = plt.subplots(figsize=(5.4, 3.2))
labels = ["-ub 512（默认）", "-ub 1024"]
vals = [769, 981]
bars = ax.bar(labels, vals, width=0.45, color=["#a8b8cc", "#2f6fd0"])
for bar, v in zip(bars, vals):
    ax.annotate(f"{v} tok/s", (bar.get_x() + bar.get_width() / 2, v),
                ha="center", va="bottom", fontsize=10, xytext=(0, 3),
                textcoords="offset points")
ax.annotate("+28%", (0.5, 900), ha="center", fontsize=13, fontweight="bold", color="#c0392b")
ax.set_ylim(0, 1150)
style_ax(ax, "prefill 速度（tok/s）")
ax.set_title("14K token 长文的 prefill")
fig.tight_layout()
fig.savefig(OUT / "fig3_prefill.png", bbox_inches="tight")
plt.close(fig)

print("wrote:", *(p.name for p in sorted(OUT.glob("fig*.png"))))

