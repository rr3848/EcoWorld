# -*- coding: utf-8 -*-
"""生态环境：地形、草地、季节与空间查询。

地形只有三类：草地（可行走）、水、岩石。水与岩石不可通行，
既是视觉边界，也构成动物路径上的天然障碍。
"""
import numpy as np

from .plants import GrassField

GRASS, WATER, ROCK = 0, 1, 2
DIRS8 = [(-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]


class Environment:
    def __init__(self, cfg):
        self.cfg = cfg
        self.w, self.h = cfg.grid_w, cfg.grid_h
        self.terrain = np.zeros((self.h, self.w), dtype=np.uint8)
        self.tick = 0
        self._gen_terrain()
        self.walkable = self.terrain == GRASS
        self.grass = GrassField(self.w, self.h, cfg, self.walkable)
        self.water_mask = self.terrain == WATER
        self.rock_mask = self.terrain == ROCK

    # ---------------- 地形生成 ----------------
    def _gen_terrain(self):
        rng = np.random.default_rng(self.cfg.seed + 7)
        h, w = self.h, self.w
        # 湖：几个椭圆叠在一起，避免规则圆形
        for _ in range(3):
            cx, cy = rng.integers(w // 5, w * 4 // 5), rng.integers(h // 5, h * 4 // 5)
            rx, ry = rng.integers(3, max(4, w // 8)), rng.integers(2, max(3, h // 8))
            ys, xs = np.ogrid[:h, :w]
            mask = ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2 <= 1.0
            self.terrain[mask] = WATER
        # 岩石：小簇状分布
        n_rock = int(self.cfg.rock_ratio * w * h)
        for _ in range(n_rock):
            cx, cy = rng.integers(0, w), rng.integers(0, h)
            if self.terrain[cy, cx] == GRASS:
                self.terrain[cy, cx] = ROCK
        # 边缘一圈岩石，形成"世界边界"
        self.terrain[0, :] = ROCK
        self.terrain[-1, :] = ROCK
        self.terrain[:, 0] = ROCK
        self.terrain[:, -1] = ROCK

    # ---------------- 时间 ----------------
    def season_factor(self) -> float:
        """一年一个余弦周期，春夏旺、秋冬弱。"""
        phase = 2 * np.pi * (self.tick % self.cfg.ticks_per_year) / self.cfg.ticks_per_year
        return 1.0 - self.cfg.season_amplitude * (1 - np.cos(phase)) / 2

    def step(self):
        self.tick += 1
        self.grass.step(self.season_factor())

    def season_name(self) -> str:
        p = (self.tick % self.cfg.ticks_per_year) / self.cfg.ticks_per_year
        if p < 0.25:
            return "春"
        if p < 0.5:
            return "夏"
        if p < 0.75:
            return "秋"
        return "冬"

    # ---------------- 空间查询 ----------------
    def in_bounds(self, x, y) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def is_free(self, x, y) -> bool:
        return self.in_bounds(x, y) and self.walkable[y, x]

    def random_free_cell(self, rng) -> tuple:
        for _ in range(400):
            x, y = int(rng.integers(1, self.w - 1)), int(rng.integers(1, self.h - 1))
            if self.walkable[y, x]:
                return x, y
        return self.w // 2, self.h // 2

    def grass_at(self, x, y) -> float:
        if not self.in_bounds(x, y):
            return 0.0
        return float(self.grass.amount[y, x])