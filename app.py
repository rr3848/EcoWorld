# -*- coding: utf-8 -*-
"""ECO WORLD 主界面（pygame）。

布局（1280×720）：
┌────────────────────────────────────────────┬──────────────┐
│  ECO WORLD   ECOSYSTEM ACTIVE              │  兔子 / 狐狸  │
│  ┌──────────────────────────────────────┐  │  覆盖 / 健康  │
│  │            生态地图（平滑渲染）        │  │  控制台       │
│  │                                      │  │  AI 决策 Q 值 │
│  └──────────────────────────────────────┘  │  种群曲线     │
└────────────────────────────────────────────┴──────────────┘

操作：
空格 暂停/继续   ↑↓ 调速   T 切换 AI/规则   Q 决策箭头
R 重置   F 截图   ESC 退出   鼠标点击地图查看格子、点击按钮控制
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation
from ecosystem.animals import Rabbit
from ecosystem.environment import DIRS8
from ai.agent import DQNAgent
from render import TerrainRenderer

W, H = 1280, 720
HEADER = 66
MAP_X, MAP_Y = 22, 78
MAP_W, MAP_H = 896, 616
PANEL_X, PANEL_W = 942, 316

BG = (12, 23, 18)
HEADER_BG = (9, 19, 15)
CARD = (21, 38, 30)
CARD_2 = (27, 47, 37)
LINE = (44, 70, 55)
TEXT = (236, 244, 238)
DIM = (137, 162, 146)
ACCENT = (108, 226, 150)
ACCENT_SOFT = (64, 150, 104)
FOX = (240, 150, 78)
WARN = (232, 120, 96)


def _font(size, bold=False):
    for name in ("microsoftyahei", "simhei", "dengxian", "arial"):
        try:
            f = pygame.font.SysFont(name, size, bold=bold)
            if f:
                return f
        except Exception:
            continue
    return pygame.font.Font(None, size)


def blit_text(surf, text, font, color, pos, anchor="topleft"):
    img = font.render(text, True, color)
    rect = img.get_rect(**{anchor: pos})
    surf.blit(img, rect)
    return rect


def card(surf, rect, color=CARD, radius=16, border=None):
    r = pygame.Rect(rect)
    shadow = pygame.Surface((r.w + 8, r.h + 8), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 60), (0, 0, r.w + 8, r.h + 8), border_radius=radius + 3)
    surf.blit(shadow, (r.x - 4, r.y - 2))
    pygame.draw.rect(surf, color, r, border_radius=radius)
    if border:
        pygame.draw.rect(surf, border, r, 1, border_radius=radius)


class EcoApp:
    def __init__(self, use_ai=True, seed=None):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("ECO WORLD - AI 生态模拟")
        self.clock = pygame.time.Clock()

        self.f_title = _font(34, bold=True)
        self.f_sub = _font(12)
        self.f_num = _font(34, bold=True)
        self.f_label = _font(13)
        self.f_body = _font(14)
        self.f_small = _font(12)
        self.f_btn = _font(14, bold=True)

        self.cfg = EcoConfig()
        if seed is not None:
            self.cfg.seed = seed
        self.base_regrow = self.cfg.grass_regrow
        self.climate = 1.0          # 1.0 正常 / 0.5 干旱 / 1.5 湿润
        self.sim = Simulation(self.cfg)
        self.sim.reset(ai_rabbit=True)
        self.terrain = TerrainRenderer(self.sim, self.cfg)

        self.agent = None
        self.use_ai = use_ai
        self.load_agent()

        self.paused = False
        self.speed = 4
        self.frame = 0
        self.show_q = True
        self.qvals = None
        self.last_action = 4
        self.running = True
        self.buttons = []
        self.rng = np.random.default_rng(1234)

    # ---------------- 资源 ----------------
    def load_agent(self):
        path = ROOT / "models" / "dqn_rabbit.pt"
        if not path.exists():
            return
        self.agent = DQNAgent(Simulation.obs_dim(self.cfg), self.cfg.n_actions, self.cfg)
        self.agent.load(path)

    # ---------------- 主循环 ----------------
    def run(self):
        while self.running:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN:
                    self.on_key(e.key)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.on_click(e.pos)
            if not self.paused:
                for _ in range(self.speed):
                    self.step_once()
            self.draw()
            pygame.display.flip()
            self.clock.tick(60)
        pygame.quit()

    def on_key(self, key):
        if key == pygame.K_SPACE:
            self.paused = not self.paused
        elif key == pygame.K_UP:
            self.speed = min(16, self.speed * 2)
        elif key == pygame.K_DOWN:
            self.speed = max(1, self.speed // 2)
        elif key == pygame.K_t:
            self.use_ai = not self.use_ai
        elif key == pygame.K_q:
            self.show_q = not self.show_q
        elif key == pygame.K_r:
            self.reset_world()
        elif key == pygame.K_f:
            Path(ROOT / "results").mkdir(exist_ok=True)
            pygame.image.save(self.screen, str(ROOT / "results" / f"shot_{self.frame}.png"))
        elif key == pygame.K_ESCAPE:
            self.running = False

    def on_click(self, pos):
        for b in self.buttons:
            if b["rect"].collidepoint(pos):
                self.do_action(b["key"])
                return
        if MAP_X <= pos[0] < MAP_X + MAP_W and MAP_Y <= pos[1] < MAP_Y + MAP_H:
            x = (pos[0] - MAP_X) // self.cfg.tile
            y = (pos[1] - MAP_Y) // self.cfg.tile
            g = self.sim.env.grass_at(int(x), int(y))
            print(f"cell ({x},{y}) grass={g:.2f} walkable={self.sim.env.is_free(int(x), int(y))}")

    def do_action(self, key):
        if key == "pause":
            self.paused = not self.paused
        elif key == "climate":
            cycle = [1.0, 0.5, 1.5]
            i = cycle.index(self.climate) if self.climate in cycle else 0
            self.climate = cycle[(i + 1) % 3]
            self.cfg.grass_regrow = self.base_regrow * self.climate
        elif key == "add":
            for _ in range(8):
                x, y = self.sim.env.random_free_cell(self.rng)
                self.sim.rabbits.append(Rabbit(x, y, self.cfg, self.sim._nid()))
        elif key == "reset":
            self.reset_world()

    def reset_world(self):
        self.cfg.grass_regrow = self.base_regrow
        self.climate = 1.0
        self.sim = Simulation(self.cfg)
        self.sim.reset(ai_rabbit=True)
        self.terrain = TerrainRenderer(self.sim, self.cfg)
        self.qvals = None

    def step_once(self):
        self.frame += 1
        if self.use_ai and self.agent is not None and self.sim.ai_rabbit is None:
            alive = [r for r in self.sim.rabbits if r.alive]
            if alive:
                alive[0].ai = True
        rabbit = self.sim.ai_rabbit
        act = None
        if rabbit is not None and self.agent is not None and self.use_ai:
            obs = self.sim.observe(rabbit)
            act = self.agent.act(obs, greedy=True)
            self.last_action = act
            if self.show_q:
                self.qvals = self.agent.q_values(obs)
        self.sim.step(ai_action=act)

    # ---------------- 绘制 ----------------
    def draw(self):
        s = self.screen
        s.fill(BG)
        self.draw_header()
        self.draw_map()
        self.draw_panel()

    def draw_header(self):
        s = self.screen
        pygame.draw.rect(s, HEADER_BG, (0, 0, W, HEADER))
        pygame.draw.line(s, (26, 44, 34), (0, HEADER - 1), (W, HEADER - 1))
        blit_text(s, "ECO WORLD", self.f_title, TEXT, (MAP_X, 6))
        blit_text(s, "AI-DRIVEN ARTIFICIAL ECOSYSTEM", self.f_sub, DIM, (MAP_X + 2, 44))

        snap = self.sim.snapshot()
        # 状态胶囊
        pill = pygame.Rect(W - 250, 16, 228, 34)
        pygame.draw.rect(s, (20, 44, 31), pill, border_radius=17)
        pygame.draw.rect(s, ACCENT_SOFT, pill, 1, border_radius=17)
        pygame.draw.circle(s, ACCENT, (pill.x + 18, pill.centery), 4)
        label = "ECOSYSTEM ACTIVE" if not self.paused else "PAUSED"
        blit_text(s, label, self.f_small, ACCENT, (pill.x + 32, pill.centery - 8))

        info = f"tick {snap['tick']}   {snap['season']}   x{self.speed}"
        blit_text(s, info, self.f_body, DIM, (W - 250 - 24, 26), anchor="topright")

    def draw_map(self):
        arrows = None
        rabbit = self.sim.ai_rabbit
        if rabbit is not None and self.use_ai and self.qvals is not None:
            order = np.argsort(self.qvals)[::-1][:3]
            arrows = []
            cx, cy = rabbit.x * self.cfg.tile + self.cfg.tile // 2, rabbit.y * self.cfg.tile + self.cfg.tile // 2
            for rank, i in enumerate(order):
                dx, dy = DIRS8[int(i)]
                if (dx, dy) == (0, 0):
                    continue
                arrows.append((cx, cy, dx, dy, rank))
        canvas = self.terrain.render(self.sim, arrows=arrows)
        self.screen.blit(canvas, (MAP_X, MAP_Y))

    def _stat_card(self, rect, label, value, unit, color):
        card(self.screen, rect)
        blit_text(self.screen, label, self.f_label, DIM, (rect[0] + 16, rect[1] + 12))
        blit_text(self.screen, str(value), self.f_num, color, (rect[0] + 15, rect[1] + 34))
        if unit:
            blit_text(self.screen, unit, self.f_small, DIM,
                      (rect[0] + 15 + self.f_num.size(str(value))[0] + 6, rect[1] + 54))

    def draw_panel(self):
        s = self.screen
        snap = self.sim.snapshot()
        rabbits, foxes = snap["rabbits"], snap["foxes"]
        grass = snap["grass"]
        health = self.health_index(snap)

        w1, w2, hh = 150, 150, 88
        self._stat_card((PANEL_X, MAP_Y, w1, hh), "兔子数量", rabbits, "只", TEXT)
        self._stat_card((PANEL_X + w1 + 16, MAP_Y, w2, hh), "狐狸数量", foxes, "只", FOX)
        self._stat_card((PANEL_X, MAP_Y + hh + 12, w1, hh), "植物覆盖率", f"{grass * 100:.0f}", "%", TEXT)
        self._stat_card((PANEL_X + w1 + 16, MAP_Y + hh + 12, w2, hh), "生态健康指数", health, "",
                        ACCENT if health >= 60 else WARN)

        self.draw_buttons(MAP_Y + 2 * hh + 24)
        self.draw_ai_card((PANEL_X, 392, PANEL_W, 172))
        self.draw_curve_card((PANEL_X, 576, PANEL_W, 116))

    def health_index(self, snap):
        cap_r = 220.0
        g = min(1.0, snap["grass"] / 0.30)
        balance = max(0.0, 1.0 - abs(snap["rabbits"] - 0.55 * cap_r) / cap_r)
        pred = min(1.0, snap["foxes"] / 8.0)
        val = 100 * (0.45 * g + 0.35 * balance + 0.20 * pred)
        return int(max(0, min(100, val)))

    def draw_buttons(self, y):
        s = self.screen
        self.buttons = []
        bw, bh = 150, 44
        rows = [
            [("pause", "继续模拟" if self.paused else "暂停模拟", CARD_2,
              ACCENT if self.paused else TEXT),
             ("climate", {1.0: "干旱实验", 0.5: "恢复正常", 1.5: "湿润实验"}[self.climate],
              CARD_2, (232, 168, 96) if self.climate != 1.0 else TEXT)],
            [("add", "兔群 +8", CARD_2, TEXT),
             ("reset", "重置世界", CARD_2, TEXT)],
        ]
        for ri, row in enumerate(rows):
            for ci, (key, label, col, tcol) in enumerate(row):
                rect = pygame.Rect(PANEL_X + ci * (bw + 16), y + ri * (bh + 8), bw, bh)
                pygame.draw.rect(s, col, rect, border_radius=12)
                pygame.draw.rect(s, LINE, rect, 1, border_radius=12)
                blit_text(s, label, self.f_btn, tcol, (rect.centerx + 6, rect.centery), anchor="center")
                pygame.draw.circle(s, ACCENT if key not in ("reset", "climate") else
                                   (WARN if key == "reset" else (232, 168, 96)),
                                   (rect.x + 16, rect.centery), 3)
                self.buttons.append({"key": key, "rect": rect})

    def draw_ai_card(self, rect):
        s = self.screen
        card(s, rect)
        blit_text(s, "AI 决策", self.f_body, TEXT, (rect[0] + 16, rect[1] + 12))
        state = "DQN 已接管" if (self.use_ai and self.agent) else ("规则策略" if not self.use_ai else "未找到模型")
        blit_text(s, state, self.f_small, ACCENT if self.use_ai and self.agent else DIM,
                  (rect[0] + rect[2] - 16, rect[1] + 14), anchor="topright")
        if self.qvals is None:
            blit_text(s, "按 Q 显示 9 个动作的 Q 值", self.f_small, DIM, (rect[0] + 16, rect[1] + 52))
            return
        names = ["左上", "上", "右上", "左", "停", "右", "左下", "下", "右下"]
        q = self.qvals
        lo, hi = float(q.min()), float(q.max())
        best = int(np.argmax(q))
        bar_x = rect[0] + 58
        bar_w = rect[2] - 58 - 52
        for i in range(9):
            row = rect[1] + 42 + i * 14
            blit_text(s, names[i], self.f_small, DIM, (rect[0] + 16, row - 1))
            pygame.draw.rect(s, (34, 52, 41), (bar_x, row + 2, bar_w, 7), border_radius=4)
            norm = (q[i] - lo) / max(hi - lo, 1.5)
            col = ACCENT if i == best else (86, 148, 112)
            pygame.draw.rect(s, col, (bar_x, row + 2, max(3, int(bar_w * norm)), 7), border_radius=4)
            blit_text(s, f"{q[i]:.1f}", self.f_small,
                      ACCENT if i == best else DIM,
                      (rect[0] + rect[2] - 16, row - 1), anchor="topright")

    def draw_curve_card(self, rect):
        s = self.screen
        card(s, rect)
        hist = self.sim.history[-600:]
        blit_text(s, "种群曲线", self.f_body, TEXT, (rect[0] + 16, rect[1] + 10))
        blit_text(s, "近 600 tick", self.f_small, DIM, (rect[0] + rect[2] - 16, rect[1] + 12),
                  anchor="topright")
        if len(hist) < 2:
            return
        gx, gy = rect[0] + 16, rect[1] + 40
        gw, gh = rect[2] - 32, rect[3] - 54
        max_r = max(10, max(x["rabbits"] for x in hist))
        max_f = max(4, max(x["foxes"] for x in hist))
        n = len(hist)
        pr, pf = [], []
        for i, hh in enumerate(hist):
            px = gx + int(i / (n - 1) * gw)
            pr.append((px, gy + gh - int(hh["rabbits"] / max_r * gh)))
            pf.append((px, gy + gh - int(hh["foxes"] / max_f * gh)))
        # 面积填充
        poly_r = pr + [(gx + gw, gy + gh), (gx, gy + gh)]
        overlay = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        pygame.draw.polygon(overlay, (236, 244, 238, 26),
                            [(x - rect[0], yy - rect[1]) for x, yy in poly_r])
        s.blit(overlay, (rect[0], rect[1]))
        pygame.draw.lines(s, (238, 244, 238), False, pr, 2)
        pygame.draw.lines(s, FOX, False, pf, 2)
        # 图例
        blit_text(s, f"兔 {max_r}", self.f_small, (238, 244, 238), (gx + 2, gy + 2))
        blit_text(s, f"狐 {max_f}", self.f_small, FOX, (gx + 62, gy + 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--shot", default=None, help="无头模式：保存一张截图后退出")
    ap.add_argument("--ticks", type=int, default=300)
    args = ap.parse_args()
    if args.shot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

    app = EcoApp(use_ai=not args.no_ai, seed=args.seed)
    if args.shot:
        for _ in range(args.ticks):
            app.step_once()
        app.draw()
        pygame.display.flip()
        Path(args.shot).parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(app.screen, args.shot)
        pygame.quit()
        return
    app.run()


if __name__ == "__main__":
    main()