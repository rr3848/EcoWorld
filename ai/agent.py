# -*- coding: utf-8 -*-
"""DQN 智能体：经验回放、ε-贪心、目标网络、模型存取。"""
import random
from collections import deque

import numpy as np
import torch
import torch.nn as nn

from .dqn_model import DQN


class ReplayBuffer:
    def __init__(self, capacity: int):
        self.buf = deque(maxlen=capacity)

    def push(self, s, a, r, s2, done):
        self.buf.append((s, a, r, s2, done))

    def sample(self, batch: int):
        idx = np.random.choice(len(self.buf), batch, replace=False)
        data = [self.buf[i] for i in idx]
        s, a, r, s2, d = zip(*data)
        return (np.array(s, dtype=np.float32), np.array(a, dtype=np.int64),
                np.array(r, dtype=np.float32), np.array(s2, dtype=np.float32),
                np.array(d, dtype=np.float32))

    def __len__(self):
        return len(self.buf)


class DQNAgent:
    def __init__(self, obs_dim: int, n_actions: int, cfg, device: str = "cpu"):
        self.cfg = cfg
        self.obs_dim, self.n_actions = obs_dim, n_actions
        self.device = torch.device(device)
        self.policy = DQN(obs_dim, n_actions).to(self.device)
        self.target = DQN(obs_dim, n_actions).to(self.device)
        self.target.load_state_dict(self.policy.state_dict())
        self.opt = torch.optim.Adam(self.policy.parameters(), lr=cfg.lr)
        self.loss_fn = nn.SmoothL1Loss()
        self.buffer = ReplayBuffer(cfg.buffer_size)
        self.steps = 0

    def epsilon(self) -> float:
        c = self.cfg
        frac = min(1.0, self.steps / c.eps_decay_steps)
        return c.eps_start + frac * (c.eps_end - c.eps_start)

    @torch.no_grad()
    def act(self, obs, greedy: bool = False) -> int:
        if not greedy and random.random() < self.epsilon():
            return random.randrange(self.n_actions)
        x = torch.as_tensor(obs, dtype=torch.float32, device=self.device).unsqueeze(0)
        q = self.policy(x)
        return int(q.argmax(dim=1).item())

    @torch.no_grad()
    def q_values(self, obs):
        x = torch.as_tensor(obs, dtype=torch.float32, device=self.device).unsqueeze(0)
        return self.policy(x).squeeze(0).cpu().numpy()

    def push(self, *args):
        self.buffer.push(*args)

    def learn(self):
        cfg = self.cfg
        if len(self.buffer) < cfg.batch_size:
            return None
        s, a, r, s2, d = self.buffer.sample(cfg.batch_size)
        s = torch.as_tensor(s, device=self.device)
        a = torch.as_tensor(a, device=self.device)
        r = torch.as_tensor(r, device=self.device)
        s2 = torch.as_tensor(s2, device=self.device)
        d = torch.as_tensor(d, device=self.device)

        q = self.policy(s).gather(1, a.unsqueeze(1)).squeeze(1)
        with torch.no_grad():
            # Double DQN：用在线网络选动作，用目标网络估值，抑制高估
            next_a = self.policy(s2).argmax(dim=1, keepdim=True)
            next_q = self.target(s2).gather(1, next_a).squeeze(1)
            y = r + cfg.gamma * (1 - d) * next_q
        loss = self.loss_fn(q, y)
        self.opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(self.policy.parameters(), 10.0)
        self.opt.step()

        self.steps += 1
        if self.steps % cfg.target_sync == 0:
            self.target.load_state_dict(self.policy.state_dict())
        return float(loss.item())

    def save(self, path):
        torch.save({"state_dict": self.policy.state_dict(),
                    "obs_dim": self.obs_dim,
                    "n_actions": self.n_actions}, path)

    def load(self, path):
        ckpt = torch.load(path, map_location=self.device, weights_only=False)
        self.policy.load_state_dict(ckpt["state_dict"])
        self.target.load_state_dict(ckpt["state_dict"])
        return ckpt