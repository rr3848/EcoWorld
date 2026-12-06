# -*- coding: utf-8 -*-
"""DQN 网络：三层全连接，输入局部视野 + 自身状态，输出 9 个动作的 Q 值。

为什么不用卷积？观测只有 5×5 的小窗口，用 MLP 已经足够，
而且 78→128→128→9 一共不到 3 万参数，CPU 上训练几分钟就能出结果。
"""
import torch
import torch.nn as nn


class DQN(nn.Module):
    def __init__(self, obs_dim: int, n_actions: int, hidden: int = 128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, n_actions),
        )

    def forward(self, x):
        return self.net(x)


def count_params(model) -> int:
    return sum(p.numel() for p in model.parameters())