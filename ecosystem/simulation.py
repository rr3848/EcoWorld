# -*- coding: utf-8 -*-
"""模拟主循环：把环境、兔子、狐狸装在一起推进。

对外提供两种用法：
1) 训练/评估：`sim = Simulation(cfg); obs = sim.reset(); while ...: obs, r, done = sim.step_rl(action)`
2) 演示界面：`sim.step()` 让规则策略接管全部个体，或 `sim.step(ai_action=...)` 让 DQN 接管焦点个体。
"""
import math
import random

import numpy as np

from .environment import Environment, DIRS8
from .animals import Rabbit, Fox


class Simulation:
    def __init__(self, cfg):
        self.cfg = cfg
        self.rng = np.random.default_rng(cfg.seed)
        self.env = Environment(cfg)
        self.rabbits = []
        self.foxes = []
        self.tick = 0
        self.next_id = 1
        self.history = []
        self.reset_stats()

    # ---------------- 统计 ----------------
    def reset_stats(self):
        self.stat_rabbit_eats = 0
        self.stat_fox_kills = 0
        self.stat_births_r = 0
        self.stat_births_f = 0
        self.stat_deaths_r = 0
        self.stat_deaths_f = 0

    # ---------------- 初始化 ----------------
    def reset(self, ai_rabbit=True):
        cfg = self.cfg
        self.rng = np.random.default_rng(cfg.seed)
        self.env = Environment(cfg)
        self.tick = 0
        self.next_id = 1
        self.history = []
        self.reset_stats()
        self.rabbits = []
        self.foxes = []
        for i in range(cfg.rabbit_init):
            x, y = self.env.random_free_cell(self.rng)
            self.rabbits.append(Rabbit(x, y, cfg, self._nid(), ai=(ai_rabbit and i == 0)))
        for _ in range(cfg.fox_init):
            x, y = self.env.random_free_cell(self.rng)
            self.foxes.append(Fox(x, y, cfg, self._nid()))
        self._log()
        return self.observe() if ai_rabbit else None

    def _nid(self):
        self.next_id += 1
        return self.next_id

    # ---------------- 查询 ----------------
    @property
    def ai_rabbit(self):
        for r in self.rabbits:
            if r.ai and r.alive:
                return r
        return None

    def nearest_fox(self, x, y, radius):
        best, bd = None, 1e9
        for f in self.foxes:
            if not f.alive:
                continue
            d = math.hypot(f.x - x, f.y - y)
            if d <= radius and d < bd:
                best, bd = f, d
        return best

    def nearest_rabbit(self, x, y, radius):
        best, bd = None, 1e9
        for r in self.rabbits:
            if not r.alive:
                continue
            d = math.hypot(r.x - x, r.y - y)
            if d <= radius and d < bd:
                best, bd = r, d
        return best

    @property
    def rabbit_count(self):
        return sum(1 for r in self.rabbits if r.alive)

    @property
    def fox_count(self):
        return sum(1 for f in self.foxes if f.alive)

    # ---------------- 观测 ----------------
    def observe(self, rabbit=None) -> np.ndarray:
        """焦点兔子的局部视野：草量 / 障碍 / 狐狸 三通道 + 自身状态。"""
        r = rabbit or self.ai_rabbit
        k = self.cfg.obs_radius
        size = 2 * k + 1
        grass = np.zeros((size, size), dtype=np.float32)
        block = np.zeros((size, size), dtype=np.float32)
        threat = np.zeros((size, size), dtype=np.float32)
        for i in range(size):
            for j in range(size):
                x, y = r.x + (j - k), r.y + (i - k)
                if not self.env.in_bounds(x, y):
                    block[i, j] = 1.0
                    continue
                grass[i, j] = self.env.grass_at(x, y)
                if not self.env.walkable[y, x]:
                    block[i, j] = 1.0
                for f in self.foxes:
                    if f.alive and f.x == x and f.y == y:
                        threat[i, j] = 1.0
        own = np.array([
            r.energy / self.cfg.rabbit_energy_max,
            min(1.0, r.age / self.cfg.rabbit_max_age),
            1.0 if self.nearest_fox(r.x, r.y, 4) is not None else 0.0,
        ], dtype=np.float32)
        return np.concatenate([grass.ravel(), block.ravel(), threat.ravel(), own])

    @staticmethod
    def obs_dim(cfg) -> int:
        size = 2 * cfg.obs_radius + 1
        return size * size * 3 + 3

    # ---------------- 推进 ----------------
    def step(self, ai_action=None):
        """推进一个 tick。若给了 ai_action，则焦点兔子执行该动作。"""
        self.env.step()
        self.tick += 1
        ate = 0.0

        # 兔子
        for r in list(self.rabbits):
            if not r.alive:
                continue
            act = None
            if r.ai and ai_action is not None:
                act = ai_action
            info = r.step(self, act)
            if r.ai and ai_action is not None:
                ate = info["ate"]

        # 狐狸
        for f in list(self.foxes):
            if f.alive:
                f.step(self)

        # 繁殖
        self._reproduce()
        # 清理尸体
        self.stat_deaths_r += sum(1 for r in self.rabbits if not r.alive)
        self.stat_deaths_f += sum(1 for f in self.foxes if not f.alive)
        self.rabbits = [r for r in self.rabbits if r.alive]
        self.foxes = [f for f in self.foxes if f.alive]
        self._log()
        return ate

    def _reproduce(self):
        cfg = self.cfg
        # 密度制约：种群越接近环境容纳量，繁殖概率越低。
        # 没有这一项，兔群会先爆炸再崩溃，曲线是锯齿而不是生态学里的 S 形。
        cap_r, cap_f = 220.0, 26.0
        dens_r = max(0.0, 1.0 - self.rabbit_count / cap_r)
        dens_f = max(0.0, 1.0 - self.fox_count / cap_f)

        # 兔子
        for r in list(self.rabbits):
            if not r.alive or r.energy < cfg.rabbit_repro_energy:
                continue
            if random.random() < cfg.rabbit_repro_prob * dens_r:
                x, y = self._near_free(r.x, r.y)
                if x is not None:
                    r.energy -= cfg.rabbit_repro_cost
                    self.rabbits.append(Rabbit(x, y, cfg, self._nid()))
                    self.stat_births_r += 1
        # 狐狸
        for f in list(self.foxes):
            if not f.alive or f.energy < cfg.fox_repro_energy:
                continue
            if random.random() < cfg.fox_repro_prob * dens_f:
                x, y = self._near_free(f.x, f.y)
                if x is not None:
                    f.energy -= cfg.fox_repro_cost
                    self.foxes.append(Fox(x, y, cfg, self._nid()))
                    self.stat_births_f += 1

    def _near_free(self, x, y):
        for _ in range(12):
            dx, dy = random.choice(DIRS8)
            nx, ny = x + dx, y + dy
            if self.env.is_free(nx, ny):
                return nx, ny
        return None, None

    # ---------------- 记录 ----------------
    def _log(self):
        self.history.append({
            "tick": self.tick,
            "rabbits": self.rabbit_count,
            "foxes": self.fox_count,
            "grass": round(self.env.grass.mean(), 4),
            "births": self.stat_births_r + self.stat_births_f,
            "deaths": self.stat_deaths_r + self.stat_deaths_f,
            "kills": self.stat_fox_kills,
        })

    def snapshot(self):
        return {
            "tick": self.tick,
            "season": self.env.season_name(),
            "rabbits": self.rabbit_count,
            "foxes": self.fox_count,
            "grass": self.env.grass.mean(),
            "ai": self.ai_rabbit,
        }