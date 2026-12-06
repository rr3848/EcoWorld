# -*- coding: utf-8 -*-
"""生态地图渲染：把 64×44 的格点数据画成一张连续、有层次的俯视插画。

关键做法：
1. 水体/沙滩：先在低分辨率上做掩码，放大后用多次邻域平均做羽化，
   边缘是几像素的柔和过渡，不是方块台阶；
2. 草地：每帧把 64×44 的草量映射成 RGBA 小图，smoothscale 放大成连续色块，
   再叠一层静态颗粒噪声，形成"草甸—裸土"的自然斑驳；
3. 装饰：树、灌木、石头、野花都画成带阴影的精灵，树按簇分布，
   先画石头再画树，动物最后画，保证不被完全遮住；
4. 圆角遮罩裁掉四角。

随机数全部由 cfg.seed 派生：同一颗种子永远长成同一张地图。
"""
import numpy as np
import pygame

from ecosystem.environment import WATER, ROCK

SOIL = (132, 128, 86)
C_DRY = (146, 162, 92)
C_MID = (96, 140, 68)
C_LUSH = (54, 100, 50)
C_SAND = (206, 188, 138)
C_WATER_DEEP = (44, 104, 132)
C_WATER_MID = (72, 140, 158)
C_WATER_EDGE = (118, 178, 180)


def _lerp(c1, c2, t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return (int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t))


def _dilate(mask, times=1):
    m = mask.copy()
    for _ in range(times):
        d = m.copy()
        d[1:, :] |= m[:-1, :]
        d[:-1, :] |= m[1:, :]
        d[:, 1:] |= m[:, :-1]
        d[:, :-1] |= m[:, 1:]
        m = d
    return m


class TerrainRenderer:
    def __init__(self, sim, cfg):
        self.cfg = cfg
        self.sim = sim
        self.t = cfg.tile
        self.mw = cfg.grid_w * cfg.tile
        self.mh = cfg.grid_h * cfg.tile
        self.rng = np.random.default_rng(cfg.seed + 7)

        self.base = self._build_base()
        self.layers = self._build_water_layers()
        self.decor = self._build_decor()
        self.corner_mask = self._build_corner_mask(radius=18)

    # ---------- 工具 ----------
    def _blurred_mask(self, mask, color, blur=8, alpha=255):
        """低分辨率掩码 → 放大 → 羽化，得到软边色块。"""
        h, w = mask.shape
        small = pygame.Surface((w, h), pygame.SRCALPHA)
        small.fill((0, 0, 0, 0))
        ys, xs = np.nonzero(mask)
        for y, x in zip(ys, xs):
            small.set_at((int(x), int(y)), (255, 255, 255, 255))
        big = pygame.transform.smoothscale(small, (self.mw, self.mh))
        a = pygame.surfarray.array_alpha(big).astype(np.float32) / 255.0
        for _ in range(blur):
            a = (a * 2 + np.roll(a, 1, 0) + np.roll(a, -1, 0)
                 + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 6.0
        img = pygame.Surface((self.mw, self.mh), pygame.SRCALPHA)
        img.fill((color[0], color[1], color[2], 255))
        pa = pygame.surfarray.pixels_alpha(img)
        pa[:] = np.clip(a * alpha, 0, 255).astype(np.uint8)
        del pa
        return img

    # ---------- 底图 ----------
    def _build_base(self):
        w, h = self.mw, self.mh
        sw, sh = w // 16 + 2, h // 16 + 2
        low = self.rng.normal(0.5, 0.18, (sh, sw)).clip(0, 1)
        surf = pygame.Surface((sw, sh))
        for j in range(sh):
            for i in range(sw):
                surf.set_at((i, j), _lerp(SOIL, C_MID, float(low[j, i]) * 0.7))
        base = pygame.transform.smoothscale(surf, (w, h))

        grain = self.rng.integers(112, 143, (h, w), dtype=np.uint8)
        g = pygame.Surface((w, h))
        arr = np.dstack([grain, grain, grain])
        pygame.surfarray.blit_array(g, arr.swapaxes(0, 1))
        base.blit(g, (0, 0), special_flags=pygame.BLEND_MULT)
        return base

    def _build_water_layers(self):
        env = self.sim.env
        water = env.terrain == WATER
        layers = {}
        layers["sand"] = self._blurred_mask(_dilate(water, 2), C_SAND, blur=12, alpha=210)
        layers["edge"] = self._blurred_mask(_dilate(water, 1), C_WATER_EDGE, blur=18, alpha=200)
        layers["mid"] = self._blurred_mask(water, C_WATER_MID, blur=11, alpha=245)
        layers["deep"] = self._blurred_mask(water & _dilate(~water, 3), C_WATER_DEEP, blur=9, alpha=250)
        return layers

    def _build_corner_mask(self, radius=18):
        mask = pygame.Surface((self.mw, self.mh), pygame.SRCALPHA)
        mask.fill((0, 0, 0, 0))
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, self.mw, self.mh), border_radius=radius)
        return mask

    # ---------- 装饰 ----------
    def _build_decor(self):
        cfg, env = self.cfg, self.sim.env
        surf = pygame.Surface((self.mw, self.mh), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        t = self.t
        rng = np.random.default_rng(cfg.seed + 31)

        grass_cells = np.argwhere((env.terrain != WATER) & (env.terrain != ROCK))
        rock_cells = np.argwhere(env.terrain == ROCK)

        # 石头与森林边界：外圈画树当林带，内部石头稀疏一些，避免满屏鹅卵石
        for y, x in rock_cells:
            on_edge = (x in (0, cfg.grid_w - 1)) or (y in (0, cfg.grid_h - 1))
            cx = int(x) * t + t // 2 + int(rng.integers(-2, 3))
            cy = int(y) * t + t // 2 + int(rng.integers(-2, 3))
            if on_edge:
                if rng.random() < 0.75:
                    self._draw_tree(surf, cx, cy, rng)
            elif rng.random() < 0.55:
                self._draw_stone(surf, cx, cy, int(rng.integers(6, 9)), rng)

        # 树：先在若干锚点成簇，再围绕锚点撒树
        n_cluster = 12
        for _ in range(n_cluster):
            y, x = grass_cells[rng.integers(0, len(grass_cells))]
            for _ in range(int(rng.integers(2, 5))):
                dy, dx = int(rng.integers(-2, 3)), int(rng.integers(-2, 3))
                yy = min(cfg.grid_h - 1, max(0, y + dy))
                xx = min(cfg.grid_w - 1, max(0, x + dx))
                if env.terrain[yy, xx] in (WATER, ROCK):
                    continue
                self._draw_tree(surf, xx * t + t // 2 + int(rng.integers(-3, 4)),
                                yy * t + t // 2 + int(rng.integers(-3, 4)), rng)

        # 灌木
        for _ in range(90):
            y, x = grass_cells[rng.integers(0, len(grass_cells))]
            self._draw_bush(surf, int(x) * t + t // 2 + int(rng.integers(-4, 5)),
                            int(y) * t + t // 2 + int(rng.integers(-4, 5)), rng)

        # 野花与草丛
        for _ in range(420):
            y, x = grass_cells[rng.integers(0, len(grass_cells))]
            px = int(x) * t + int(rng.integers(1, t - 1))
            py = int(y) * t + int(rng.integers(1, t - 1))
            col = [(236, 228, 172), (230, 156, 162), (200, 178, 230),
                   (246, 242, 218), (238, 200, 150)][int(rng.integers(0, 5))]
            pygame.draw.circle(surf, col, (px, py), 1)
        for _ in range(600):
            y, x = grass_cells[rng.integers(0, len(grass_cells))]
            px = int(x) * t + int(rng.integers(2, t - 1))
            py = int(y) * t + int(rng.integers(4, t - 1))
            col = [(104, 146, 76), (86, 128, 66), (124, 164, 92)][int(rng.integers(0, 3))]
            pygame.draw.line(surf, col, (px, py), (px - 1, py - 3), 1)
            pygame.draw.line(surf, col, (px + 1, py), (px + 2, py - 2), 1)
        return surf

    def _draw_stone(self, surf, cx, cy, r, rng):
        sh = pygame.Surface((int(r * 2.1), int(r * 1.2)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (24, 34, 24, 26), sh.get_rect())
        surf.blit(sh, (int(cx - r * 1.05), int(cy + r * 0.35)))
        pygame.draw.ellipse(surf, (108, 104, 96), (cx - r, cy - r + 3, r * 2, int(r * 1.5)))
        pygame.draw.ellipse(surf, (146, 142, 132), (cx - r, cy - r + 1, r * 2, int(r * 1.45)))
        pygame.draw.ellipse(surf, (176, 172, 162), (cx - r + 2, cy - r, int(r * 1.2), int(r * 0.8)))

    def _draw_tree(self, surf, cx, cy, rng):
        sh = pygame.Surface((28, 13), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (20, 34, 24, 42), sh.get_rect())
        surf.blit(sh, (cx - 14, cy + 4))
        pygame.draw.rect(surf, (92, 68, 46), (cx - 2, cy + 1, 5, 8), border_radius=2)
        r = int(rng.integers(10, 14))
        centers = [(-r * 0.55, 0, int(r * 0.7)), (r * 0.55, -1, int(r * 0.66)),
                   (0, -r * 0.55, int(r * 0.8)), (0, 2, r)]
        for dx, dy, rr in centers:
            pygame.draw.circle(surf, (40, 78, 44), (cx + int(dx), cy + int(dy)), rr)
        for dx, dy, rr in centers:
            pygame.draw.circle(surf, (58, 102, 52), (cx + int(dx), cy + int(dy) - 1), rr - 2)
        pygame.draw.circle(surf, (86, 132, 70), (cx - 3, cy - r + 2), max(2, r // 3))
        pygame.draw.circle(surf, (112, 156, 84), (cx + 3, cy - r + 5), max(1, r // 4))
        # 树冠边缘的果点
        for _ in range(3):
            pygame.draw.circle(surf, (156, 188, 104),
                               (cx + int(rng.integers(-r, r + 1)), cy + int(rng.integers(-r, 3))), 1)

    def _draw_bush(self, surf, cx, cy, rng):
        r = int(rng.integers(4, 7))
        pygame.draw.ellipse(surf, (26, 44, 28, 38), (cx - r, cy + r // 2, r * 2, int(r * 0.7)))
        pygame.draw.circle(surf, (44, 82, 46), (cx, cy + 1), r)
        pygame.draw.circle(surf, (62, 106, 54), (cx - 1, cy), r - 1)
        pygame.draw.circle(surf, (88, 134, 68), (cx - r // 2, cy - r // 2), max(1, r // 2))

    # ---------- 每帧合成 ----------
    def render(self, sim, arrows=None):
        cfg, env = self.cfg, sim.env
        t = self.t
        canvas = pygame.Surface((self.mw, self.mh), pygame.SRCALPHA)
        canvas.blit(self.base, (0, 0))

        # 草量层
        small = pygame.Surface((cfg.grid_w, cfg.grid_h), pygame.SRCALPHA)
        amount = env.grass.amount
        walk = env.grass.walkable
        for y in range(cfg.grid_h):
            for x in range(cfg.grid_w):
                if not walk[y, x]:
                    small.set_at((x, y), (C_MID[0], C_MID[1], C_MID[2], 0))
                    continue
                a = min(1.0, float(amount[y, x]) * 1.35)
                col = _lerp(C_DRY, C_MID, a / 0.6) if a < 0.6 else _lerp(C_MID, C_LUSH, (a - 0.6) / 0.4)
                small.set_at((x, y), (col[0], col[1], col[2], 255))
        canvas.blit(pygame.transform.smoothscale(small, (self.mw, self.mh)), (0, 0))

        for key in ("sand", "edge", "mid", "deep"):
            canvas.blit(self.layers[key], (0, 0))
        canvas.blit(self.decor, (0, 0))

        for r in sim.rabbits:
            draw_rabbit(canvas, r.x * t + t // 2, r.y * t + t // 2, r.ai)
        for f in sim.foxes:
            draw_fox(canvas, f.x * t + t // 2, f.y * t + t // 2)

        if arrows:
            self._draw_arrows(canvas, arrows)
        canvas.blit(self.corner_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return canvas

    def _draw_arrows(self, canvas, arrows):
        for cx, cy, dx, dy, rank in arrows:
            length = self.t * (3.4 - 0.8 * rank)
            col = (255, 214, 102, 235) if rank == 0 else (150, 214, 168, 190)
            end = (cx + dx * length, cy + dy * length)
            pygame.draw.line(canvas, col, (cx, cy), end, 3 if rank == 0 else 2)
            ang = np.arctan2(dy, dx)
            for s in (0.5, -0.5):
                tip = (end[0] - 7 * np.cos(ang + s), end[1] - 7 * np.sin(ang + s))
                pygame.draw.line(canvas, col, end, tip, 2)
            pygame.draw.circle(canvas, col, (int(end[0]), int(end[1])), 2)


# ---------------- 动物精灵 ----------------
def _shadow(surf, cx, cy, w, h, alpha=48):
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (18, 32, 22, alpha), sh.get_rect())
    surf.blit(sh, (cx - w // 2, cy - h // 2 + 3))


def draw_rabbit(surf, cx, cy, ai=False):
    body = (250, 247, 238)
    edge = (128, 118, 100)
    _shadow(surf, cx, cy + 4, 15, 7)
    if ai:
        ring = pygame.Surface((30, 30), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 210, 96, 46), (15, 15), 14)
        pygame.draw.circle(ring, (255, 214, 110, 215), (15, 15), 14, 2)
        surf.blit(ring, (cx - 15, cy - 17))
    # 耳朵
    for dx in (-5, 1):
        pygame.draw.ellipse(surf, edge, (cx + dx, cy - 11, 5, 13))
        pygame.draw.ellipse(surf, body, (cx + dx + 1, cy - 10, 3, 11))
    # 身体
    pygame.draw.ellipse(surf, edge, (cx - 7, cy - 5, 14, 11))
    pygame.draw.ellipse(surf, body, (cx - 6, cy - 4, 12, 9))
    # 头
    pygame.draw.circle(surf, edge, (cx + 2, cy - 3), 4)
    pygame.draw.circle(surf, body, (cx + 2, cy - 3), 3)
    # 尾巴、眼
    pygame.draw.circle(surf, (255, 255, 255), (cx - 7, cy + 1), 2)
    pygame.draw.circle(surf, (60, 54, 46), (cx + 3, cy - 4), 1)


def draw_fox(surf, cx, cy):
    fur = (216, 122, 58)
    fur_dark = (178, 90, 42)
    edge = (122, 64, 34)
    _shadow(surf, cx, cy + 4, 17, 8)
    pygame.draw.polygon(surf, fur_dark, [(cx - 5, cy + 2), (cx - 14, cy - 2), (cx - 7, cy + 6)])
    pygame.draw.circle(surf, (248, 242, 228), (cx - 13, cy - 2), 2)
    pygame.draw.ellipse(surf, edge, (cx - 8, cy - 4, 16, 10))
    pygame.draw.ellipse(surf, fur, (cx - 7, cy - 3, 14, 8))
    pygame.draw.polygon(surf, edge, [(cx + 2, cy - 10), (cx + 6, cy - 2), (cx - 2, cy - 2)])
    pygame.draw.polygon(surf, fur, [(cx + 2, cy - 8), (cx + 5, cy - 2), (cx - 1, cy - 2)])
    pygame.draw.circle(surf, fur, (cx + 1, cy - 2), 4)
    pygame.draw.circle(surf, edge, (cx + 1, cy - 2), 4, 1)
    pygame.draw.circle(surf, (250, 246, 236), (cx + 2, cy + 1), 2)
    pygame.draw.circle(surf, (52, 38, 28), (cx + 3, cy - 3), 1)
