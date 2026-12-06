# -*- coding: utf-8 -*-
"""训练焦点兔子：一个 DQN 个体在生态里学会"吃饱、躲狐狸、活下去"。

训练时的世界比演示小一些（兔 20 只、狐 4 只），目的是让一步模拟更快；
评估与演示回到正式配置。这种"训练简化、评估复原"的做法在报告里会写明。

用法：
  python ai/train.py --episodes 600 --steps 400
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation
from ai.agent import DQNAgent


def make_cfg(args):
    cfg = EcoConfig()
    cfg.train_episodes = args.episodes
    cfg.episode_steps = args.steps
    cfg.seed = args.seed
    if args.small:
        cfg.rabbit_init = 20
        cfg.fox_init = 3
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=600)
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--small", action="store_true", default=True)
    ap.add_argument("--out", default="models/dqn_rabbit.pt")
    ap.add_argument("--log", default="results/train_log.csv")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--alive-bonus", type=float, default=0.02)
    ap.add_argument("--death-penalty", type=float, default=1.0)
    ap.add_argument("--fox-penalty", type=float, default=0.05)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    cfg = make_cfg(args)
    sim = Simulation(cfg)
    obs_dim = Simulation.obs_dim(cfg)
    agent = DQNAgent(obs_dim, cfg.n_actions, cfg)
    if args.resume:
        agent.load(args.resume)
    print(f"obs_dim={obs_dim} params={sum(p.numel() for p in agent.policy.parameters()):,} "
          f"episodes={args.episodes}", flush=True)

    log_path = ROOT / args.log
    log_path.parent.mkdir(parents=True, exist_ok=True)
    f = open(log_path, "w", newline="", encoding="utf-8")
    writer = csv.writer(f)
    writer.writerow(["episode", "steps", "reward", "eats", "energy_end", "alive",
                     "epsilon", "loss", "seconds"])

    t0 = time.perf_counter()
    best_avg = -1e9
    reward_window = []
    for ep in range(1, args.episodes + 1):
        obs = sim.reset(ai_rabbit=True)
        ep_r, eats, loss_acc, n_loss = 0.0, 0, 0.0, 0
        steps_done = 0
        for t in range(args.steps):
            a = agent.act(obs)
            ate = sim.step(ai_action=a)
            rabbit = sim.ai_rabbit
            dead = rabbit is None
            r = args.alive_bonus + 2.0 * min(1.0, ate / 20.0)
            if dead:
                r -= args.death_penalty
                obs2 = np.zeros_like(obs)
            else:
                obs2 = sim.observe(rabbit)
                if sim.nearest_fox(rabbit.x, rabbit.y, 3) is not None:
                    r -= args.fox_penalty
            agent.push(obs, a, r, obs2, float(dead))
            loss = agent.learn()
            if loss is not None:
                loss_acc += loss
                n_loss += 1
            ep_r += r
            eats += 1 if ate > 0 else 0
            steps_done = t + 1
            obs = obs2
            if dead:
                break

        reward_window.append(ep_r)
        avg_r = float(np.mean(reward_window[-50:]))
        rabbit = sim.ai_rabbit
        e_end = rabbit.energy if rabbit else 0.0
        writer.writerow([ep, steps_done, round(ep_r, 3), eats, round(e_end, 2),
                         int(not dead), round(agent.epsilon(), 4),
                         round(loss_acc / max(1, n_loss), 4),
                         round(time.perf_counter() - t0, 1)])
        f.flush()

        if ep % 10 == 0 or ep == 1:
            print(f"ep{ep:04d} steps={steps_done:3d} R={ep_r:7.2f} avg50={avg_r:7.2f} "
                  f"eats={eats:2d} eps={agent.epsilon():.3f} "
                  f"t={time.perf_counter() - t0:6.0f}s", flush=True)
        if ep >= 100 and avg_r > best_avg:
            best_avg = avg_r
            (ROOT / "models").mkdir(exist_ok=True)
            agent.save(ROOT / args.out)

    f.close()
    (ROOT / "models").mkdir(exist_ok=True)
    agent.save(ROOT / args.out)
    meta = {"obs_dim": obs_dim, "params": int(sum(p.numel() for p in agent.policy.parameters())),
            "episodes": args.episodes, "steps": args.steps, "best_avg50_reward": round(best_avg, 3),
            "seed": args.seed, "train_seconds": round(time.perf_counter() - t0, 1)}
    (ROOT / "models" / "train_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                     encoding="utf-8")
    print("DONE", json.dumps(meta, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
