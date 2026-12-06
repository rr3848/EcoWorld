# -*- coding: utf-8 -*-
"""把 results 下的原始数据画成报告用的图。

输出：
  results/fig_train_curve.png    训练奖励与存活步数曲线
  results/fig_policy_compare.png 三种策略的柱状对比
  results/fig_pops.png           AI 焦点兔与规则焦点兔的种群曲线
  results/fig_predation.png      不同捕食压力下的兔群数量
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"

# 中文字体与负号（SimHei 缺 U+2212，必须用 ASCII 减号）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

C_RABBIT = "#e8dcc0"
C_FOX = "#cc6a34"
C_AI = "#7ec884"
C_DIM = "#8aa08e"


def load_csv(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        for line in f:
            parts = line.strip().split(",")
            if len(parts) != len(header):
                continue
            rows.append({k: float(v) for k, v in zip(header, parts)})
    return rows


def smooth(x, k=25):
    if len(x) < k:
        return x
    kernel = np.ones(k) / k
    return np.convolve(x, kernel, mode="valid")


def fig_train_curve():
    path = RES / "train_log.csv"
    if not path.exists():
        return
    rows = load_csv(path)
    ep = [r["episode"] for r in rows]
    rew = [r["reward"] for r in rows]
    steps = [r["steps"] for r in rows]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    ax1.plot(ep, rew, color="#b9c9bd", lw=0.6, alpha=0.45, label="单局奖励")
    if len(rew) > 30:
        ax1.plot(ep[24:], smooth(rew), color="#2f6b41", lw=2.0, label="滑动平均(25)")
    ax1.set_ylabel("回合累计奖励")
    ax1.grid(alpha=0.25)

    ax2.plot(ep, steps, color="#e0b0a0", lw=0.6, alpha=0.5, label="单局存活步数")
    if len(steps) > 30:
        ax2.plot(ep[24:], smooth(steps), color="#8c3f18", lw=2.0, label="滑动平均(25)")
    ax2.set_ylabel("存活 tick")
    ax2.set_xlabel("训练回合")
    ax2.grid(alpha=0.25)

    for ax in (ax1, ax2):
        ax.legend(loc="upper left", fontsize=8, frameon=False)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(RES / "fig_train_curve.png")
    plt.close(fig)


def fig_policy_compare():
    path = RES / "eval_summary.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))["policies"]
    if not data:
        return
    keys = [k for k in ("random", "rule", "dqn") if k in data]
    names = [data[k]["name"] for k in keys]
    steps = [data[k]["mean_steps"] for k in keys]
    eats = [data[k]["mean_eats"] for k in keys]

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2))
    colors = ["#9fb3a4", "#c9b87a", "#4f9a63"][: len(keys)]
    axes[0].bar(names, steps, color=colors)
    axes[0].set_title("平均存活 tick")
    for i, v in enumerate(steps):
        axes[0].text(i, v, f"{v:.0f}", ha="center", va="bottom", fontsize=8)
    axes[1].bar(names, eats, color=colors)
    axes[1].set_title("平均进食次数")
    for i, v in enumerate(eats):
        axes[1].text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=8)
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(RES / "fig_policy_compare.png")
    plt.close(fig)


def fig_pops():
    path = RES / "exp_ecology.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    A = data.get("A_ai_effect", {})
    if not A:
        return
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    style = {"dqn": ("DQN 焦点兔", C_AI, "-"), "rule": ("规则焦点兔", C_DIM, "--")}
    for key, (label, col, ls) in style.items():
        if key not in A:
            continue
        arr = np.array(A[key])
        ax.plot(arr[:, 0], arr[:, 1], color=col, ls=ls, lw=1.6, label=label)
    ax.set_xlabel("tick")
    ax.set_ylabel("兔子数量")
    ax.set_title("焦点兔策略对整体种群的影响")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(RES / "fig_pops.png")
    plt.close(fig)


def fig_predation():
    path = RES / "exp_ecology.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8")).get("B_predation", {})
    if not data:
        return
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    for key in sorted(data, key=lambda k: int(k)):
        arr = np.array(data[key])
        ax.plot(arr[:, 0], arr[:, 1], lw=1.5, label=f"狐狸 {key} 只")
    ax.set_xlabel("tick")
    ax.set_ylabel("兔子数量")
    ax.set_title("捕食压力对兔群规模的影响")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(RES / "fig_predation.png")
    plt.close(fig)


def main():
    fig_train_curve()
    fig_policy_compare()
    fig_pops()
    fig_predation()
    print("figures done", flush=True)


if __name__ == "__main__":
    main()