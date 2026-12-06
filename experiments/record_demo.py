# -*- coding: utf-8 -*-
"""无头录制演示视频：不打开窗口，直接把界面逐帧渲染成 MP4。

用法：python experiments/record_demo.py --seconds 24 --fps 25 --speed 3
输出：results/demo.mp4
"""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame
import imageio.v2 as imageio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import EcoApp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=24)
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--speed", type=int, default=3)
    ap.add_argument("--out", default="results/demo.mp4")
    args = ap.parse_args()

    app = EcoApp(use_ai=True)
    app.speed = 1  # 手动控制推进，避免 run() 里的循环
    n_frames = args.seconds * args.fps
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)

    writer = imageio.get_writer(str(out), fps=args.fps, codec="libx264",
                                quality=8, macro_block_size=1)
    for i in range(n_frames):
        for _ in range(args.speed):
            app.step_once()
        app.draw()
        pygame.display.flip()
        frame = pygame.surfarray.array3d(app.screen).swapaxes(0, 1)
        writer.append_data(frame)
        if (i + 1) % 50 == 0:
            print(f"frame {i + 1}/{n_frames}", flush=True)
    writer.close()
    pygame.quit()
    print("saved", out, flush=True)


if __name__ == "__main__":
    main()