# -*- coding: utf-8 -*-
"""评估：三类策略在同一生态里各跑 N 局，比较生存、进食与被捕食情况。

指标定义（报告 5.x 节沿用同一口径）：
- 平均存活 tick：一局从开始到焦点兔子死亡或达到上限的步数；
- 平均进食次数：吃到草的次数；
- 存活率：跑满上限未被吃掉的局数占比；
- 平均剩余能量：结束时的能量。
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation
from ai.baseline import make_policy


def run_episode(kind, cfg, model, seed, max_steps):
    cfg = EcoConfig()
    cfg.seed = seed
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    policy = model
    steps, eats = 0, 0
    for t in range(max_steps):
        rabbit = sim.ai_rabbit
        if rabbit is None:
            break
        act = policy.act(sim, rabbit)
        ate = sim.step(ai_action=act)
        eats += 1 if ate > 0 else 0
        steps = t + 1
    rabbit = sim.ai_rabbit
    return {
        "steps": steps,
        "eats": eats,
        "alive": int(rabbit is not None),
        "energy": float(rabbit.energy) if rabbit else 0.0,
        "grass_left": float(sim.env.grass.mean()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=30)
    ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--out", default="results/eval_summary.json")
    ap.add_argument("--model", default="models/dqn_rabbit.pt")
    args = ap.parse_args()

    cfg = EcoConfig()
    model_path = ROOT / args.model
    out = {"episodes": args.episodes, "max_steps": args.steps, "policies": {}}
    rows = []
    for kind, name in (("random", "随机策略"), ("rule", "人工规则"), ("dqn", "DQN 策略")):
        if kind == "dqn" and not model_path.exists():
            print("skip dqn: no model", flush=True)
            continue
        policy = make_policy(kind, cfg, model_path)
        res = [run_episode(kind, cfg, policy, 1000 + i, args.steps) for i in range(args.episodes)]
        agg = {
            "name": name,
            "mean_steps": round(float(np.mean([r["steps"] for r in res])), 1),
            "mean_eats": round(float(np.mean([r["eats"] for r in res])), 2),
            "survival_rate": round(float(np.mean([r["alive"] for r in res])), 4),
            "mean_energy": round(float(np.mean([r["energy"] for r in res])), 1),
        }
        out["policies"][kind] = agg
        rows.append([name, agg["mean_steps"], agg["mean_eats"],
                     f"{agg['survival_rate'] * 100:.1f}%", agg["mean_energy"]])
        print(agg, flush=True)

    path = ROOT / args.out
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    md = ["| 策略 | 平均存活 tick | 平均进食 | 存活率 | 剩余能量 |", "| --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append("| " + " | ".join(str(x) for x in r) + " |")
    (ROOT / "results" / "table_eval.md").write_text("\n".join(md), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()