# -*- coding: utf-8 -*-
"""无界面冒烟测试：让生态自己跑 1200 tick，打印种群变化，确认不会瞬间灭绝或爆炸。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import EcoConfig
from ecosystem import Simulation


def main():
    cfg = EcoConfig()
    sim = Simulation(cfg)
    sim.reset(ai_rabbit=True)
    print(f"start rabbits={sim.rabbit_count} foxes={sim.fox_count} grass={sim.env.grass.mean():.3f}")
    for t in range(1200):
        sim.step()
        if (t + 1) % 200 == 0:
            s = sim.snapshot()
            print(f"t={s['tick']:4d} {s['season']} rabbits={s['rabbits']:3d} "
                  f"foxes={s['foxes']:2d} grass={s['grass']:.3f}")
    print("peak rabbits", max(h["rabbits"] for h in sim.history))
    print("peak foxes", max(h["foxes"] for h in sim.history))


if __name__ == "__main__":
    main()