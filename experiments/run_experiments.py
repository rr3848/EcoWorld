# -*- coding: utf-8 -*-
"""三组生态实验（不含 DQN 自身评估，那部分在 ai/evaluate.py）。

实验 A：AI 兔子对种群曲线的影响（DQN 焦点兔 vs 规则焦点兔，各跑 1800 tick）
实验 B：捕食压力扫描（狐狸 0 / 5 / 10 / 18 只，各跑 1500 tick，看兔群数量）
实验 C：气候扰动（降雨系数 0.5 与 1.5 下的草量与兔群）

输出统一写 results/exp_*.json，供 analyze_results.py 画图。
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation
from ai.baseline import make_policy


def run(kind, ticks, seed, cfg_patch=None, model=None):
    cfg = EcoConfig()
    cfg.seed = seed
    if cfg_patch:
        for k, v in cfg_patch.items():
            setattr(cfg, k, v)
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    policy = model
    series = []
    for t in range(ticks):
        rabbit = sim.ai_rabbit
        act = None
        if rabbit is not None and policy is not None:
            act = policy.act(sim, rabbit)
        sim.step(ai_action=act)
        if t % 10 == 0:
            series.append([t, sim.rabbit_count, sim.fox_count, round(float(sim.env.grass.mean()), 4)])
    return series


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    ticks = 900 if args.quick else 1800
    model_path = ROOT / "models" / "dqn_rabbit.pt"
    cfg = EcoConfig()
    out = {}

    # ---- 实验 A：AI vs 规则 ----
    policies = {"rule": make_policy("rule", cfg)}
    if model_path.exists():
        policies["dqn"] = make_policy("dqn", cfg, model_path)
    A = {}
    for key, pol in policies.items():
        A[key] = run("ai" if key == "dqn" else "rule", ticks, 2024, None, pol)
    out["A_ai_effect"] = A
    print("A done", flush=True)

    # ---- 实验 B：捕食压力 ----
    B = {}
    for nf in (0, 5, 10, 18):
        B[str(nf)] = run("rule", 1200 if args.quick else 1500, 77, {"fox_init": nf})
        print("B fox_init", nf, "done", flush=True)
    out["B_predation"] = B

    # ---- 实验 C：气候扰动 ----
    C = {}
    for name, factor in (("dry", 0.5), ("wet", 1.5)):
        cfg2 = EcoConfig()
        cfg2.seed = 91
        cfg2.grass_regrow = cfg2.grass_regrow * factor
        sim = Simulation(cfg2)
        sim.reset(ai_rabbit=True)
        series = []
        for t in range(1500):
            sim.step(ai_action=make_policy("rule", cfg2).act(sim, sim.ai_rabbit)
                     if sim.ai_rabbit else None)
            if t % 10 == 0:
                series.append([t, sim.rabbit_count, sim.fox_count,
                               round(float(sim.env.grass.mean()), 4)])
        C[name] = series
        print("C", name, "done", flush=True)
    out["C_climate"] = C

    path = ROOT / "results" / "exp_ecology.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()