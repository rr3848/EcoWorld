# -*- coding: utf-8 -*-
"""动物行为：兔子（可被 DQN 接管）与狐狸（规则驱动）。

设计上把"怎么动"和"能量怎么收支"分开：
- 移动策略由 policy 决定（规则策略或神经网络）；
- 能量收支、死亡、繁殖由本模块统一结算，保证任何一种策略都活在同一个物理规则下。
"""
import math
import random

from .environment import DIRS8

STAY = 4  # DIRS8 中 (0,0) 的下标


class Animal:
    kind = "animal"

    def __init__(self, x, y, energy, cfg, aid):
        self.x, self.y = x, y
        self.energy = energy
        self.age = 0
        self.alive = True
        self.cfg = cfg
        self.id = aid

    def move(self, act, env):
        dx, dy = DIRS8[act]
        nx, ny = self.x + dx, self.y + dy
        if env.is_free(nx, ny):
            self.x, self.y = nx, ny
            return True
        return False

    def distance(self, other):
        return math.hypot(self.x - other.x, self.y - other.y)

    def tick_age(self):
        self.age += 1

    def die(self):
        self.alive = False


class Rabbit(Animal):
    kind = "rabbit"

    def __init__(self, x, y, cfg, aid, ai=False):
        super().__init__(x, y, cfg.rabbit_energy_start, cfg, aid)
        self.ai = ai  # 是否为 DQN 接管的个体

    # ---------- 规则策略：逃狐狸 > 吃草 > 随机游走 ----------
    def rule_action(self, sim):
        cfg = self.cfg
        fox = sim.nearest_fox(self.x, self.y, cfg.fox_vision + 2)
        if fox is not None and self.distance(fox) < 5.5:
            # 朝远离狐狸的方向走（八方向里选最远的可行格）
            best, best_d = STAY, -1
            for a, (dx, dy) in enumerate(DIRS8):
                nx, ny = self.x + dx, self.y + dy
                if not sim.env.is_free(nx, ny):
                    continue
                d = math.hypot(nx - fox.x, ny - fox.y)
                if d > best_d:
                    best, best_d = a, d
            return best
        # 找视野内草最多的格子
        best, best_g = STAY, -1.0
        for a, (dx, dy) in enumerate(DIRS8):
            nx, ny = self.x + dx, self.y + dy
            if not sim.env.is_free(nx, ny):
                continue
            g = sim.env.grass_at(nx, ny)
            if g > best_g:
                best, best_g = a, g
        if best_g < cfg.rabbit_eat_threshold and random.random() < 0.6:
            return random.randrange(len(DIRS8))
        return best

    def step(self, sim, action=None):
        cfg = self.cfg
        act = self.rule_action(sim) if action is None else int(action)
        moved = self.move(act, sim.env)
        cost = cfg.rabbit_metabolism + (cfg.rabbit_move_cost if moved else 0.0)
        self.energy -= cost
        self.tick_age()

        # 进食：一次啃掉比较多，迫使兔子不断换格子（否则站着不动就能吃饱）
        gained = 0.0
        if sim.env.grass_at(self.x, self.y) > cfg.rabbit_eat_threshold:
            got = sim.env.grass.eat(self.x, self.y, 0.60)
            gained = got * cfg.rabbit_eat_gain / 0.60
            self.energy = min(cfg.rabbit_energy_max, self.energy + gained)
            sim.stat_rabbit_eats += 1

        if self.energy <= 0 or self.age > cfg.rabbit_max_age:
            self.die()
        return {"moved": moved, "ate": gained}


class Fox(Animal):
    kind = "fox"

    def __init__(self, x, y, cfg, aid):
        super().__init__(x, y, cfg.fox_energy_start, cfg, aid)

    def step(self, sim):
        cfg = self.cfg
        prey = sim.nearest_rabbit(self.x, self.y, cfg.fox_vision)
        act = STAY
        if prey is not None:
            dx = (prey.x > self.x) - (prey.x < self.x)
            dy = (prey.y > self.y) - (prey.y < self.y)
            for a, (ddx, ddy) in enumerate(DIRS8):
                if (ddx, ddy) == (dx, dy):
                    act = a
                    break
        else:
            act = random.randrange(9)

        moved = self.move(act, sim.env)
        self.energy -= cfg.fox_metabolism + (cfg.fox_move_cost if moved else 0.0)
        self.tick_age()

        if prey is not None and prey.x == self.x and prey.y == self.y:
            prey.die()
            self.energy = min(cfg.fox_energy_max, self.energy + cfg.fox_eat_gain)
            sim.stat_fox_kills += 1

        if self.energy <= 0 or self.age > cfg.fox_max_age:
            self.die()