# -*- coding: utf-8 -*-
"""ECO WORLD 主界面（pygame）。

布局：
┌──────────────────────────────┬───────────────┐
│  生态地图（像素风）           │  状态面板      │
│                              │  种群曲线      │
│                              │  AI 决策       │
└──────────────────────────────┴───────────────┘

操作：
空格 暂停/继续    ↑↓ 调速    T 切换 AI/规则    R 重置
鼠标点击查看格子  F 截图     ESC 退出
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import EcoConfig, COLORS
from ecosystem import Simulation
from ecosystem.environment import WATER, ROCK
from ai.agent import DQNAgent

W, H = 1196, 660
TOP = 46
PANEL_X = 896


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t))


class EcoApp:
    def __init__(self, use_ai=True, seed=None):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("ECO WORLD - AI 生态模拟")
        self.clock = pygame.time.Clock()
        self.font = self._font(15)
        self.font_s = self._font(12)
        self.font_l = self._font(22)
        self.font_xl = self._font(30)

        self.cfg = EcoConfig()
        if seed is not None:
            self.cfg.seed = seed
        self.sim = Simulation(self.cfg)
        self.sim.reset(ai_rabbit=True)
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

    def _font(self, size):
        for name in ("microsoftyahei", "simhei", "dengxian", "arial"):
            try:
                return pygame.font.SysFont(name, size)
            except Exception:
                continue
        return pygame.font.Font(None, size)

    def load_agent(self):
        path = ROOT / "models" / "dqn_rabbit.pt"
        if not path.exists():
            return
        cfg = self.cfg
        self.agent = DQNAgent(Simulation.obs_dim(cfg), cfg.n_actions, cfg)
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
            self.sim = Simulation(self.cfg)
            self.sim.reset(ai_rabbit=True)
            self.qvals = None
        elif key == pygame.K_f:
            Path(ROOT / "results").mkdir(exist_ok=True)
            pygame.image.save(self.screen, str(ROOT / "results" / f"shot_{self.frame}.png"))
        elif key == pygame.K_ESCAPE:
            self.running = False

    def on_click(self, pos):
        if pos[0] < PANEL_X and pos[1] > TOP:
            x = pos[0] // self.cfg.tile
            y = (pos[1] - TOP) // self.cfg.tile
            g = self.sim.env.grass_at(x, y)
            print(f"cell ({x},{y}) grass={g:.2f} walkable={self.sim.env.is_free(x, y)}")

    def step_once(self):
        self.frame += 1
        # 演示模式：焦点兔死亡后从种群中随机指定一只接棒，保证 AI 一直可见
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
        s.fill(COLORS["bg"])
        self.draw_top()
        self.draw_map()
        self.draw_panel()

    def draw_top(self):
        s = self.screen
        pygame.draw.rect(s, COLORS["panel"], (0, 0, W, TOP))
        title = self.font_l.render("ECO WORLD", True, COLORS["text"])
        s.blit(title, (14, 9))
        sub = self.font_s.render("AI-DRIVEN ARTIFICIAL ECOSYSTEM", True, COLORS["text_dim"])
        s.blit(sub, (160, 15))
        snap = self.sim.snapshot()
        info = f"tick {snap['tick']}   {snap['season']}   x{self.speed}" + ("   [暂停]" if self.paused else "")
        txt = self.font.render(info, True, COLORS["text"])
        s.blit(txt, (W - txt.get_width() - 16, 13))

    def draw_map(self):
        s = self.screen
        cfg = self.cfg
        t = cfg.tile
        env = self.sim.env
        for y in range(cfg.grid_h):
            for x in range(cfg.grid_w):
                terra = env.terrain[y, x]
                rect = (x * t, TOP + y * t, t, t)
                if terra == WATER:
                    s.fill(COLORS["water"], rect)
                elif terra == ROCK:
                    s.fill(COLORS["rock"], rect)
                else:
                    a = env.grass.amount[y, x]
                    col = lerp_color(COLORS["grass_low"], COLORS["grass_high"], a)
                    s.fill(col, rect)
                    # 草叶点缀：按坐标做确定性伪随机，画面有颗粒感但不闪烁
                    if a > 0.45 and ((x * 7 + y * 13) % 5 == 0):
                        tip = (min(255, col[0] + 18), min(255, col[1] + 22), min(255, col[2] + 10))
                        pygame.draw.line(s, tip, (x * t + 3, TOP + y * t + t - 3),
                                         (x * t + 4, TOP + y * t + t - 6), 1)

        # 兔子：身体 + 两只耳朵，焦点个体多一圈金环
        for r in self.sim.rabbits:
            cx, cy = r.x * t + t // 2, TOP + r.y * t + t // 2
            body = COLORS["rabbit_ai"] if r.ai else COLORS["rabbit"]
            pygame.draw.ellipse(s, body, (cx - 4, cy - 3, 8, 6))
            pygame.draw.line(s, body, (cx - 2, cy - 3), (cx - 3, cy - 7), 1)
            pygame.draw.line(s, body, (cx + 2, cy - 3), (cx + 3, cy - 7), 1)
            pygame.draw.circle(s, (60, 58, 48), (cx + 3, cy - 1), 1)
            if r.ai:
                pygame.draw.circle(s, COLORS["rabbit_ai"], (cx, cy), t // 2 + 2, 1)
        # 狐狸：大三角身体 + 尾巴
        for f in self.sim.foxes:
            cx, cy = f.x * t + t // 2, TOP + f.y * t + t // 2
            pygame.draw.polygon(s, COLORS["fox"], [(cx - 5, cy + 4), (cx + 5, cy + 4), (cx, cy - 6)])
            pygame.draw.line(s, COLORS["fox"], (cx + 4, cy + 3), (cx + 8, cy + 1), 2)
            pygame.draw.circle(s, (40, 26, 18), (cx - 1, cy - 3), 1)

        # AI 决策箭头
        rabbit = self.sim.ai_rabbit
        if rabbit and self.use_ai and not self.qvals is None:
            self.draw_decision_arrows(rabbit)

    def draw_decision_arrows(self, rabbit):
        from ecosystem.environment import DIRS8
        cfg = self.cfg
        t = cfg.tile
        cx, cy = rabbit.x * t + t // 2, TOP + rabbit.y * t + t // 2
        q = self.qvals
        order = np.argsort(q)[::-1][:3]
        qmax = float(q.max())
        for rank, i in enumerate(order):
            dx, dy = DIRS8[int(i)]
            if (dx, dy) == (0, 0):
                pygame.draw.circle(self.screen, COLORS["accent"], (cx, cy), t, 2)
                continue
            length = t * (3.0 - 0.6 * rank)
            col = COLORS["accent"] if rank == 0 else (120, 170, 130)
            end = (cx + dx * length, cy + dy * length)
            pygame.draw.line(self.screen, col, (cx, cy), end, 2 if rank == 0 else 1)
            pygame.draw.circle(self.screen, col, (int(end[0]), int(end[1])), 2)

    def draw_panel(self):
        s = self.screen
        pygame.draw.rect(s, COLORS["panel"], (PANEL_X, TOP, W - PANEL_X, H - TOP))
        x0 = PANEL_X + 18
        y = TOP + 14

        snap = self.sim.snapshot()
        s.blit(self.font_s.render("种群", True, COLORS["text_dim"]), (x0, y)); y += 20
        s.blit(self.font_xl.render(str(snap["rabbits"]), True, COLORS["text"]), (x0, y))
        s.blit(self.font_s.render("兔子", True, COLORS["text_dim"]), (x0 + 56, y + 12))
        s.blit(self.font_xl.render(str(snap["foxes"]), True, COLORS["fox"]), (x0 + 120, y))
        s.blit(self.font_s.render("狐狸", True, COLORS["text_dim"]), (x0 + 162, y + 12))
        y += 44

        s.blit(self.font_s.render(f"草地覆盖 {snap['grass'] * 100:.1f}%", True, COLORS["text_dim"]), (x0, y))
        y += 8
        bar_w = W - PANEL_X - 40
        pygame.draw.rect(s, (48, 62, 52), (x0, y + 12, bar_w, 8), border_radius=4)
        pygame.draw.rect(s, COLORS["accent"], (x0, y + 12, int(bar_w * min(1, snap["grass"])), 8),
                         border_radius=4)
        y += 40

        ai_state = "DQN 已接管" if (self.use_ai and self.agent) else ("规则策略" if not self.use_ai else "未找到模型")
        col = COLORS["accent"] if self.use_ai and self.agent else COLORS["text_dim"]
        s.blit(self.font.render("AI 决策", True, COLORS["text"]), (x0, y))
        s.blit(self.font_s.render(ai_state, True, col), (x0 + 78, y + 3))
        y += 26
        if self.qvals is not None:
            self.draw_qbars(x0, y, bar_w)
        else:
            s.blit(self.font_s.render("按 Q 显示 9 个动作的 Q 值", True, COLORS["text_dim"]), (x0, y))
        y += 9 * 15 + 12

        self.draw_curves(x0, y, bar_w, 120)

        hint = ["空格 暂停    ↑↓ 调速    T AI/规则", "Q 决策箭头    R 重置    ESC 退出"]
        hy = H - 54
        for line in hint:
            s.blit(self.font_s.render(line, True, COLORS["text_dim"]), (x0, hy))
            hy += 20

    def draw_qbars(self, x0, y, width):
        from ecosystem.environment import DIRS8
        names = ["左上", "上", "右上", "左", "停", "右", "左下", "下", "右下"]
        q = self.qvals
        lo, hi = float(q.min()), float(q.max())
        for i in range(9):
            norm = (q[i] - lo) / (hi - lo + 1e-6)
            row = y + i * 15
            self.screen.blit(self.font_s.render(names[i], True, COLORS["text_dim"]), (x0, row - 2))
            pygame.draw.rect(self.screen, (46, 58, 50), (x0 + 20, row + 2, width - 60, 8), border_radius=3)
            col = COLORS["accent"] if i == int(np.argmax(q)) else (96, 140, 110)
            pygame.draw.rect(self.screen, col, (x0 + 20, row + 2, int((width - 60) * norm), 8),
                             border_radius=3)
            self.screen.blit(self.font_s.render(f"{q[i]:.1f}", True, COLORS["text_dim"]),
                             (x0 + width - 38, row - 2))

    def draw_curves(self, x0, y, width, height):
        s = self.screen
        hist = self.sim.history[-600:]
        if len(hist) < 2:
            return
        s.blit(self.font_s.render("种群曲线（近 600 tick）", True, COLORS["text_dim"]), (x0, y))
        y += 20
        pygame.draw.rect(s, (40, 52, 44), (x0, y, width, height), border_radius=4)
        max_r = max(10, max(h["rabbits"] for h in hist))
        max_f = max(4, max(h["foxes"] for h in hist))
        n = len(hist)
        pts_r, pts_f = [], []
        for i, h in enumerate(hist):
            px = x0 + int(i / (n - 1) * (width - 4)) + 2
            pts_r.append((px, y + height - 2 - int(h["rabbits"] / max_r * (height - 6))))
            pts_f.append((px, y + height - 2 - int(h["foxes"] / max_f * (height - 6))))
        if len(pts_r) > 1:
            pygame.draw.lines(s, COLORS["rabbit"], False, pts_r, 2)
            pygame.draw.lines(s, COLORS["fox"], False, pts_f, 2)
        s.blit(self.font_s.render(f"max 兔 {max_r} / 狐 {max_f}", True, COLORS["text_dim"]),
               (x0 + 6, y + 4))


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
