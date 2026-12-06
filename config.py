# -*- coding: utf-8 -*-
"""ECO WORLD 全局配置。

所有可调参数集中在这里，界面上的滑杆改的就是这份配置的运行时副本。
"""
from dataclasses import dataclass, asdict, field


@dataclass
class EcoConfig:
    # ---------- 地图 ----------
    grid_w: int = 64
    grid_h: int = 44
    tile: int = 14              # 单个格子像素
    panel_w: int = 300          # 右侧信息面板宽度

    # ---------- 植物 ----------
    grass_max: float = 1.0      # 单格草量上限
    grass_regrow: float = 0.012  # 每 tick 恢复量（乘以降雨系数）
    grass_spread: float = 0.35  # 邻格补种强度（草会向空地蔓延）
    water_ratio: float = 0.10   # 水域占比
    rock_ratio: float = 0.04    # 岩石占比

    # ---------- 兔子 ----------
    rabbit_init: int = 40
    rabbit_max_age: int = 1200
    rabbit_energy_max: float = 100.0
    rabbit_energy_start: float = 60.0
    rabbit_metabolism: float = 0.45      # 每 tick 消耗
    rabbit_move_cost: float = 0.10       # 额外移动消耗
    rabbit_eat_gain: float = 28.0
    rabbit_eat_threshold: float = 0.15   # 格内草量高于此值才能吃
    rabbit_repro_energy: float = 80.0
    rabbit_repro_cost: float = 30.0
    rabbit_repro_prob: float = 0.015
    rabbit_vision: int = 2               # 感知半径（决定观测窗口）

    # ---------- 狐狸 ----------
    fox_init: int = 7
    fox_max_age: int = 1600
    fox_energy_max: float = 140.0
    fox_energy_start: float = 90.0
    fox_metabolism: float = 0.40
    fox_move_cost: float = 0.10
    fox_eat_gain: float = 55.0
    fox_vision: int = 6
    fox_repro_energy: float = 120.0
    fox_repro_cost: float = 55.0
    fox_repro_prob: float = 0.003

    # ---------- 模拟 ----------
    ticks_per_year: int = 1200   # 一年多少 tick（用于季节）
    season_amplitude: float = 0.45
    seed: int = 42

    # ---------- 强化学习 ----------
    obs_radius: int = 2          # 观测窗口 5x5（半径 2）
    n_actions: int = 9
    gamma: float = 0.96
    lr: float = 5e-4
    batch_size: int = 64
    buffer_size: int = 50000
    target_sync: int = 400       # 每多少步同步目标网络
    eps_start: float = 1.0
    eps_end: float = 0.05
    eps_decay_steps: int = 40000
    train_episodes: int = 600
    episode_steps: int = 500

    def to_dict(self):
        return asdict(self)


DEFAULT = EcoConfig()

# 配色（像素风，偏暖绿）
COLORS = {
    "grass_low": (108, 142, 74),
    "grass_high": (64, 112, 52),
    "water": (58, 116, 140),
    "rock": (118, 112, 104),
    "bg": (24, 34, 30),
    "panel": (30, 42, 36),
    "text": (232, 238, 230),
    "text_dim": (150, 168, 152),
    "rabbit": (238, 232, 216),
    "rabbit_ai": (255, 235, 140),
    "fox": (204, 106, 52),
    "accent": (126, 200, 132),
    "danger": (214, 96, 92),
}
