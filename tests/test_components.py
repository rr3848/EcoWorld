# -*- coding: utf-8 -*-
"""组件级自测：不依赖界面，验证生态规则与网络输入输出形状。

运行：python tests/test_components.py
"""
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation
from ai.dqn_model import DQN, count_params
from ai.agent import DQNAgent


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    assert cond, name


def test_environment():
    cfg = EcoConfig()
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    check("观测维度", sim.observe().shape == (78,))
    check("初始兔子数", sim.rabbit_count == cfg.rabbit_init)
    check("初始狐狸数", sim.fox_count == cfg.fox_init)
    check("地图边界不可通行", not sim.env.is_free(0, 0))
    g0 = sim.env.grass.mean()
    for _ in range(50):
        sim.step()
    check("草量会恢复", sim.env.grass.mean() >= g0 * 0.5)


def test_animals():
    cfg = EcoConfig()
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    r = sim.ai_rabbit
    check("焦点兔存在", r is not None)
    for _ in range(5):
        sim.step(ai_action=4)
    r = sim.ai_rabbit
    check("能量被上限约束", r is None or r.energy <= cfg.rabbit_energy_max + 1e-6)
    check("站在草地上能吃到东西", sim.stat_rabbit_eats > 0)


def test_model():
    cfg = EcoConfig()
    net = DQN(78, 9)
    x = torch.zeros(4, 78)
    check("网络输出形状", net(x).shape == (4, 9))
    check("参数量小于 5 万", count_params(net) < 50000)
    agent = DQNAgent(78, 9, cfg)
    check("贪心动作范围", 0 <= agent.act(np.zeros(78, dtype=np.float32), greedy=True) < 9)


def test_reproduce_cap():
    """长时间运行后种群不应灭绝或爆炸。"""
    cfg = EcoConfig()
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    for _ in range(600):
        sim.step()
    n = sim.rabbit_count
    check("600 tick 后兔群仍在合理区间", 20 <= n <= 260)


if __name__ == "__main__":
    test_environment()
    test_animals()
    test_model()
    test_reproduce_cap()
    print("ALL PASS")