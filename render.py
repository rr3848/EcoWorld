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

    def _shore_foam(self, mask, color=(248, 250, 244), blur=4, lo=0.03, hi=0.30, alpha=200):
        """只取羽化后 alpha 的窄带，得到贴着岸线的细浪花，而不是一圈雾。"""
        h, w = mask.shape
        small = pygame.Surface((w, h), pygame.SRCALPHA)
        small.fill((0, 0, 0, 0))
        for y, x in zip(*np.nonzero(mask)):
            small.set_at((int(x), int(y)), (255, 255, 255, 255))
        big = pygame.transform.smoothscale(small, (self.mw, self.mh))
        a = pygame.surfarray.array_alpha(big).astype(np.float32) / 255.0
        for _ in range(blur):
            a = (a * 2 + np.roll(a, 1, 0) + np.roll(a, -1, 0)
                 + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 6.0
        band = ((a > lo) & (a < hi)).astype(np.float32)
        band = (band + np.roll(band, 1, 0) + np.roll(band, -1, 1)) / 3.0
        img = pygame.Surface((self.mw, self.mh), pygame.SRCALPHA)
        img.fill((color[0], color[1], color[2], 255))
        pa = pygame.surfarray.pixels_alpha(img)
        pa[:] = np.clip(band * alpha, 0, 255).astype(np.uint8)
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

    def _lakes(self):
        """复现 environment 里的三次椭圆抽样，用于矢量绘制平滑湖岸。"""
        cfg = self.cfg
        w, h = cfg.grid_w, cfg.grid_h
        rng = np.random.default_rng(cfg.seed + 7)
        lakes = []
        for _ in range(3):
            cx = int(rng.integers(w // 5, w * 4 // 5))
            cy = int(rng.integers(h // 5, h * 4 // 5))
            rx = int(rng.integers(3, max(4, w // 8)))
            ry = int(rng.integers(2, max(3, h // 8)))
            lakes.append((cx, cy, rx, ry))
        return lakes

    def _build_water_layers(self):
        """连续距离场绘制湖体：多湖重叠自然合并，不会出现内圈描边。"""
        t = self.t
        lakes = self._lakes()
        W, H = self.mw, self.mh
        X, Y = np.meshgrid(np.arange(W, dtype=np.float32) + 0.5,
                           np.arange(H, dtype=np.float32) + 0.5)
        s = np.full((H, W), 9.0, dtype=np.float32)
        scale = np.full((H, W), 9.0, dtype=np.float32)
        for i, (cx, cy, rx, ry) in enumerate(lakes):
            ax = max(3.0, rx * t)
            ay = max(2.5, ry * t)
            dx = (X - (cx * t + t / 2.0)) / ax
            dy = (Y - (cy * t + t / 2.0)) / ay
            th = np.arctan2(dy, dx)
            k = 1 + 0.07 * np.sin(3 * th + i * 1.7) + 0.045 * np.sin(5 * th + i * 2.9)
            r = np.sqrt(dx * dx + dy * dy) / k
            closer = r < s
            s = np.where(closer, r, s)
            scale = np.where(closer, (ax + ay) * 0.5, scale)
        d = (s - 1.0) * scale          # 到岸线的像素距离，水下为负

        def band(lo, hi, color, feather=1.5, alpha=255):
            a = np.clip((d - lo) / feather, 0, 1) * np.clip((hi - d) / feather, 0, 1)
            arr = np.zeros((H, W, 4), dtype=np.uint8)
            arr[..., 0], arr[..., 1], arr[..., 2] = color
            arr[..., 3] = (a * alpha).astype(np.uint8)
            return pygame.image.frombuffer(arr.tobytes(), (W, H), "RGBA").convert_alpha()

        layers = {}
        layers["sand"] = band(0.4, 15.0, C_SAND, 2.0, 240)
        layers["edge"] = band(-2.8, 0.6, C_WATER_EDGE, 2.0, 255)
        layers["mid"] = band(-7.2, -2.4, C_WATER_MID, 2.4, 255)
        layers["deep"] = band(-80.0, -6.8, C_WATER_DEEP, 3.2, 255)
        layers["ripple"] = self._ripples(lakes, t, d)
        layers["foam"] = band(-4.6, -1.8, (250, 252, 246), 1.0, 200)
        return layers

    def _ripples(self, lakes, t, d):
        H, W = self.mh, self.mw
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        rng = np.random.default_rng(self.cfg.seed + 91)
        for cx, cy, rx, ry in lakes:
            for _ in range(int(rx * ry * 1.4) + 8):
                ang = rng.uniform(0, 2 * np.pi)
                rad = np.sqrt(rng.uniform(0, 0.72))
                px = cx * t + t // 2 + np.cos(ang) * rad * (rx * t - 5)
                py = cy * t + t // 2 + np.sin(ang) * rad * (ry * t - 4)
                w = int(rng.integers(6, 12))
                pygame.draw.arc(surf, (208, 240, 236, 115),
                                pygame.Rect(int(px), int(py), w, 3), 0.2, 2.9, 1)
        a = np.clip((-d - 1.5) / 2.0, 0, 1)
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        arr[..., 3] = (a * 255).astype(np.uint8)
        mask = pygame.image.frombuffer(arr.tobytes(), (W, H), "RGBA").convert_alpha()
        surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return surf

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
        # 深色描边，让灌木有剪影感
        pygame.draw.circle(surf, (28, 56, 34), (cx, cy + 1), r + 1)
        pygame.draw.circle(surf, (54, 96, 50), (cx, cy + 1), r)
        pygame.draw.circle(surf, (74, 122, 60), (cx - 1, cy), r - 1)
        pygame.draw.circle(surf, (100, 146, 74), (cx - r // 2, cy - r // 2), max(1, r // 2))
        pygame.draw.circle(surf, (128, 172, 92), (cx - r // 2 - 1, cy - r // 2 - 1), max(1, r // 4))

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

        for key in ("sand", "edge", "mid", "deep", "ripple", "foam"):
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


# ---------------- 动物精灵（侧面插画风） ----------------
def _shadow(surf, cx, cy, w, h, alpha=46):
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (18, 32, 22, alpha), sh.get_rect())
    surf.blit(sh, (cx - w // 2, cy - h // 2 + 3))


def draw_rabbit(surf, cx, cy, ai=False):
    """朝右的侧视兔子：奶油色身体 + 深色描边 + 竖耳。"""
    body = (248, 244, 232)
    shade = (218, 210, 190)
    edge = (74, 66, 56)
    _shadow(surf, cx, cy + 6, 20, 8)
    if ai:
        ring = pygame.Surface((34, 34), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 206, 92, 40), (17, 17), 16)
        pygame.draw.circle(ring, (255, 210, 100, 210), (17, 17), 16, 2)
        surf.blit(ring, (cx - 17, cy - 19))
    # 后腿与尾巴
    pygame.draw.circle(surf, edge, (cx - 8, cy + 3), 4)
    pygame.draw.circle(surf, body, (cx - 8, cy + 3), 3)
    # 身体
    pygame.draw.ellipse(surf, edge, (cx - 8, cy - 4, 15, 12))
    pygame.draw.ellipse(surf, body, (cx - 7, cy - 3, 13, 10))
    pygame.draw.ellipse(surf, shade, (cx - 5, cy + 2, 10, 5))
    # 头
    pygame.draw.circle(surf, edge, (cx + 5, cy - 3), 5)
    pygame.draw.circle(surf, body, (cx + 5, cy - 3), 4)
    # 两只竖耳（一前一后）
    pygame.draw.polygon(surf, edge, [(cx + 1, cy - 6), (cx + 2, cy - 15), (cx + 5, cy - 6)])
    pygame.draw.polygon(surf, body, [(cx + 2, cy - 7), (cx + 3, cy - 13), (cx + 4.6, cy - 7)])
    pygame.draw.polygon(surf, edge, [(cx + 5, cy - 6), (cx + 8, cy - 14), (cx + 9, cy - 5)])
    pygame.draw.polygon(surf, body, [(cx + 5.8, cy - 6.5), (cx + 7.6, cy - 12), (cx + 8.3, cy - 6)])
    # 前腿、眼、鼻
    pygame.draw.line(surf, edge, (cx + 4, cy + 6), (cx + 5, cy + 9), 2)
    pygame.draw.circle(surf, (40, 34, 30), (cx + 7, cy - 4), 1)
    pygame.draw.circle(surf, (206, 150, 150), (cx + 9, cy - 2), 1)


def draw_fox(surf, cx, cy):
    """朝右的侧视狐狸：橙色身体、白胸白尾尖、蓬松大尾巴。"""
    fur = (214, 120, 56)
    dark = (170, 84, 40)
    cream = (248, 240, 224)
    edge = (66, 42, 28)
    _shadow(surf, cx, cy + 6, 24, 9)
    # 尾巴（向左甩，尾尖白）
    pygame.draw.polygon(surf, edge, [(cx - 7, cy + 1), (cx - 18, cy - 3), (cx - 15, cy + 3), (cx - 7, cy + 6)])
    pygame.draw.polygon(surf, fur, [(cx - 7, cy + 2), (cx - 16, cy - 1), (cx - 14, cy + 2), (cx - 7, cy + 5)])
    pygame.draw.circle(surf, cream, (cx - 15, cy), 3)
    # 身体
    pygame.draw.ellipse(surf, edge, (cx - 8, cy - 4, 16, 12))
    pygame.draw.ellipse(surf, fur, (cx - 7, cy - 3, 14, 10))
    pygame.draw.ellipse(surf, cream, (cx - 2, cy + 1, 8, 6))
    # 脖子与头
    pygame.draw.polygon(surf, edge, [(cx + 3, cy - 5), (cx + 11, cy - 3), (cx + 11, cy + 2), (cx + 3, cy + 3)])
    pygame.draw.polygon(surf, fur, [(cx + 3, cy - 4), (cx + 10, cy - 2), (cx + 10, cy + 2), (cx + 3, cy + 2)])
    # 耳朵
    pygame.draw.polygon(surf, edge, [(cx + 3, cy - 7), (cx + 5, cy - 13), (cx + 8, cy - 6)])
    pygame.draw.polygon(surf, fur, [(cx + 4, cy - 7), (cx + 5.4, cy - 11), (cx + 7, cy - 6)])
    pygame.draw.polygon(surf, edge, [(cx + 7, cy - 6), (cx + 10, cy - 11), (cx + 11, cy - 5)])
    pygame.draw.polygon(surf, dark, [(cx + 8, cy - 6), (cx + 9.6, cy - 9.6), (cx + 10.4, cy - 5)])
    # 眼与鼻尖
    pygame.draw.circle(surf, (34, 26, 22), (cx + 7, cy - 3), 1)
    pygame.draw.circle(surf, (34, 26, 22), (cx + 11, cy - 1), 1)
    # 腿
    pygame.draw.line(surf, edge, (cx + 1, cy + 6), (cx + 1, cy + 10), 2)
    pygame.draw.line(surf, edge, (cx + 6, cy + 6), (cx + 6, cy + 10), 2)