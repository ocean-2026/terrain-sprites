#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""空投降落伞精灵（游戏内「空投建造场集装箱」用）。

体素穹顶伞衣（蓝白扇区，与建造场蓝白配色一致，顶部有排气孔）+ 像素吊索汇聚到底部挂点。
伞衣用与建筑完全相同的体素渲染管线（yaw45 / pitch30 / S=2.78 / outline），吊索用 PIL 画像素折线。
产物：build/units_game/para_yard.png（RGBA）+ para_meta.json（anchor = 底部挂点 = 集装箱顶部挂接处）。
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import fold_unfold as FU  # noqa: E402
import unit_render as UR  # noqa: E402

PROJ = HERE.parent.parent.parent
OUT = PROJ / "build" / "units_game"
OUT.mkdir(parents=True, exist_ok=True)

S = 2.78                      # 与建造场同像素密度（atlas px / voxel）
R = 34.0                      # 伞衣半径（vox）
HH = 17.0                     # 伞衣穹高（vox）
SHELL = 3.0                   # 伞衣壳厚（vox）
N = 84                        # 体素网格宽（x、y 同）
LINE_LEN = 150                # 吊索长度（px）
CX = CY = N / 2.0

PAL = [(233, 240, 246), (62, 128, 208), (233, 240, 246), (44, 98, 170),
       (233, 240, 246), (62, 128, 208), (233, 240, 246), (44, 98, 170)]


def build_vol():
    h = int(HH) + 3
    occ = np.zeros((h, N, N), bool)
    rgb = np.zeros((h, N, N, 3), np.uint8)
    xs = np.arange(N) + 0.5
    ys = np.arange(N) + 0.5
    X, Y = np.meshgrid(xs, ys, indexing="xy")          # [y, x]
    r = np.hypot(X - CX, Y - CY)
    inside = r <= R
    zsurf = HH * np.sqrt(np.clip(1.0 - (r / R) ** 2, 0.0, 1.0))
    ang = np.arctan2(Y - CY, X - CX)
    sec = np.floor((ang + math.pi) / (2 * math.pi) * 8).astype(int) % 8
    for z in range(h):
        zc = z + 0.5
        shell = (zc <= zsurf + 0.35) & (zc >= zsurf - SHELL)
        skirt = (r >= R - 3.2) & (zc <= zsurf + 0.35)             # 伞缘裙边加厚
        vent = r < 3.4                                             # 顶部排气孔
        m = inside & (shell | skirt) & (~vent)
        occ[z] = m
        for yy in range(N):
            row = m[yy]
            if not row.any():
                continue
            cols = np.nonzero(row)[0]
            c = np.array([PAL[int(s)][:] for s in sec[yy, cols]], dtype=np.float64)
            rim = zc < 2.0
            if rim:
                c *= 0.72
            elif zc > zsurf[yy, cols].max() - 1.2:
                pass
            rgb[z, yy, cols] = np.clip(c, 0, 255).astype(np.uint8)
    return dict(occ=occ, rgb=rgb, emi=np.zeros((h, N, N), bool), mat=np.zeros((h, N, N), np.uint8))


def main():
    vol = build_vol()
    item = FU.make_item("para", vol, 0.0, 0.0, 0.0)
    buf, mapper = UR.render_scene([item], 45.0, 30.0, S, pad=10, fit=None, emi_gain=1.0, outline=True)
    bh, bw = buf.shape[:2]
    H = bh + LINE_LEN + 6
    canvas = Image.new("RGBA", (bw, H), (0, 0, 0, 0))
    canvas.alpha_composite(Image.fromarray(buf, "RGBA"), (0, 0))
    dr = ImageDraw.Draw(canvas)
    ax, ay = bw // 2, H - 6
    col = (34, 48, 64, 255)
    col2 = (70, 92, 116, 255)
    for i, deg in enumerate(range(0, 360, 45)):
        th = math.radians(deg + 22.5)
        rp = R * 0.985
        px, py = mapper(np.array([CX + rp * math.cos(th), CY + rp * math.sin(th), 0.6]))
        x0, y0 = int(round(px)), int(round(py))
        steps = max(2, int(max(abs(ax - x0), abs(ay - y0))))
        for s in range(steps + 1):
            k = s / steps
            xx = int(round(x0 + (ax - x0) * k))
            yy = int(round(y0 + (ay - y0) * k))
            dr.point((xx, yy), fill=(col if i % 2 == 0 else col2))
            if k > 0.55:                       # 收拢段加粗为 2px
                dr.point((xx + 1, yy), fill=col)
    canvas.save(OUT / "para_yard.png")
    meta = dict(image="para_yard.png", w=bw, h=H, anchor=[ax, ay], canopy=[bw, bh], radiusVox=R, scale=S)
    (OUT / "para_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("para sprite", canvas.size, "anchor", (ax, ay), "canopy h", bh)


if __name__ == "__main__":
    main()