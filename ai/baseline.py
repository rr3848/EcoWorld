# -*- coding: utf-8 -*-
"""三类对照策略：随机、规则（启发式）、DQN。

对照组的意义：只证明"DQN 比随机强"没有说服力，
真正要回答的是"神经网络有没有学到比人写规则更好的行为"。
"""
import random

import numpy as np

from ai.agent import DQNAgent


class RandomPolicy:
    name = "随机策略"

    def __init__(self, cfg, seed=0):
        self.rng = random.Random(seed)
        self.n = cfg.n_actions

    def act(self, sim, rabbit):
        return self.rng.randrange(self.n)


class RulePolicy:
    """规则：先躲狐狸，再找最肥的草，最后随机游走。"""
    name = "人工规则"

    def act(self, sim, rabbit):
        return rabbit.rule_action(sim)


class DQNPolicy:
    name = "DQN 策略"

    def __init__(self, cfg, path):
        obs_dim = (2 * cfg.obs_radius + 1) ** 2 * 3 + 3
        self.agent = DQNAgent(obs_dim, cfg.n_actions, cfg)
        self.agent.load(path)

    def act(self, sim, rabbit):
        return self.agent.act(sim.observe(rabbit), greedy=True)


def make_policy(kind, cfg, model_path=None, seed=0):
    if kind == "random":
        return RandomPolicy(cfg, seed)
    if kind == "rule":
        return RulePolicy()
    if kind == "dqn":
        return DQNPolicy(cfg, model_path)
    raise ValueError(kind)