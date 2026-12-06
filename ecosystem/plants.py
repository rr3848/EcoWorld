# -*- coding: utf-8 -*-
"""植物层：草地生长、扩散与被啃食。

把草量建模成 0~1 的连续场，而不是"有草/没草"的开关。
这样狐狸看不见草的变化、兔子却能感到细微差异，视觉上也会出现深浅过渡。
"""
import numpy as np


class GrassField:
    def __init__(self, w: int, h: int, cfg, walkable: np.ndarray):
        self.w, self.h = w, h
        self.cfg = cfg
        self.walkable = walkable
        self.amount = np.zeros((h, w), dtype=np.float32)
        self._init_patch()

    def _init_patch(self):
        # 用几块低频噪声铺底，形成"草甸-沙地"的自然分布
        rng = np.random.default_rng(self.cfg.seed)
        base = np.zeros((self.h, self.w), dtype=np.float32)
        for _ in range(14):
            cx, cy = rng.integers(0, self.w), rng.integers(0, self.h)
            r = rng.integers(4, 12)
            ys, xs = np.ogrid[: self.h, : self.w]
            mask = (xs - cx) ** 2 + (ys - cy) ** 2 <= r * r
            base[mask] += 0.25
        noise = rng.normal(0, 0.12, (self.h, self.w)).astype(np.float32)
        val = np.clip(base * 0.8 + noise + 0.35, 0, 1)
        self.amount = np.where(self.walkable, val, 0).astype(np.float32)

    def step(self, season_factor: float = 1.0):
        """一步生长：Logistic 式恢复 + 邻格扩散。"""
        a = self.amount
        cap = self.cfg.grass_max
        growth = self.cfg.grass_regrow * season_factor * (a + 0.05) * (cap - a) * 4.0
        # 扩散：四周平均与自己做差，空地靠邻格"补种"
        pad = np.pad(a, 1, mode="edge")
        neigh = (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]) / 4.0
        spread = self.cfg.grass_spread * self.cfg.grass_regrow * season_factor * (neigh - a) * 10.0
        a += growth + spread
        np.clip(a, 0.0, cap, out=a)
        a[~self.walkable] = 0.0

    def eat(self, x: int, y: int, amount: float) -> float:
        """啃食，返回实际吃到的草量。"""
        cur = float(self.amount[y, x])
        got = min(cur, amount)
        self.amount[y, x] = cur - got
        return got

    def total(self) -> float:
        return float(self.amount.sum())

    def mean(self) -> float:
        return float(self.amount.mean())