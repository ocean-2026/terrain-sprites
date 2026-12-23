# -*- coding: utf-8 -*-
"""高度场山地精灵原型：iso 体素列绘制 + 光照分档"""
import os, sys, math
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_terrain_atlas as G

W, H, CELL_W, CELL_H, DY0 = G.W, G.H, G.CELL_W, G.CELL_H, G.DY0
K_WORLD = (math.sqrt(2)/64)/math.cos(math.radians(30))   # 逻辑px(屏幕竖直) → 世界高度

ROCK = ["#22252b", "#33383f", "#464c55", "#5c636d", "#757d88", "#949ca7", "#b8c0ca", "#dbe2ea"]
SNOW = ["#7d90a1", "#a7b9c7", "#d3e0e8", "#f2f8fb"]

def ev_noise(seed, cells, us, vs):
    """在任意 (u,v)∈[0,1)² 上求周期 value noise（与 pnoise 同分布，平滑插值）。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells))
    x = us * cells; y = vs * cells
    i0 = np.floor(x).astype(int); j0 = np.floor(y).astype(int)
    fx = x - i0; fy = y - j0
    fx = fx*fx*(3-2*fx); fy = fy*fy*(3-2*fy)
    i0 %= cells; j0 %= cells; i1 = (i0+1) % cells; j1 = (j0+1) % cells
    a = g[j0, i0]; b = g[j0, i1]; c = g[j1, i0]; d = g[j1, i1]
    return (a*(1-fx)+b*fx)*(1-fy) + (c*(1-fx)+d*fx)*fy

def ev_fbm(seeds, layers, us, vs):
    o = 0; wsum = 0
    for s, (cells, wgt) in zip(seeds, layers):
        o = o + ev_noise(s, cells, us, vs) * wgt; wsum += wgt
    return o / wsum

def make_peak_height(seed, variant=0):
    def gauss(us, vs, cu, cv, amp, sg):
        return amp * np.exp(-(((us-cu)/sg)**2 + ((vs-cv)/sg)**2))

    def H(us, vs):
        us = np.asarray(us, float); vs = np.asarray(vs, float)
        du = us - 0.5; dv = vs - 0.5
        r = np.sqrt(du*du + dv*dv) / 0.5
        if variant == 0:    # 主峰 + 两肩
            h = 25.0 * np.clip(1 - r/1.00, 0, 1)**1.45
            h = h + gauss(us, vs, 0.32, 0.40, 10.0, 0.15) + gauss(us, vs, 0.67, 0.61, 11.0, 0.16)
            rugged = 4.5
        elif variant == 1:  # 雪峰：更高更尖
            h = 28.0 * np.clip(1 - r/0.98, 0, 1)**1.32
            h = h + gauss(us, vs, 0.33, 0.61, 8.0, 0.14) + gauss(us, vs, 0.66, 0.42, 7.0, 0.13)
            rugged = 4.5
        else:               # 双峰锯齿
            h = 21.0 * np.clip(1 - r/1.02, 0, 1)**1.45
            h = h + gauss(us, vs, 0.35, 0.42, 13.0, 0.15) + gauss(us, vs, 0.64, 0.59, 13.0, 0.15)
            rugged = 5.5
        # 山脊噪声：ridged fbm
        n1 = ev_noise(seed, 6, us, vs)
        n2 = ev_noise(seed+1, 12, us, vs)
        n3 = ev_noise(seed+2, 24, us, vs)
        ridged = (1 - np.abs(2*n1-1))*0.55 + (1 - np.abs(2*n2-1))*0.30 + (1 - np.abs(2*n3-1))*0.15
        mask = np.clip(h / 12.0, 0, 1)
        h = h + (ridged - 0.45) * rugged * mask
        # 高频碎石抖动
        h = h + (ev_noise(seed+3, 40, us, vs) - 0.5) * 1.5 * mask
        # 边缘窗口：到边界 0
        d = np.minimum(np.minimum(us, 1-us), np.minimum(vs, 1-vs))
        w = np.clip(d / 0.045, 0, 1)
        w = w*w*(3-2*w)
        h = np.maximum(h, 0) * w
        return h
    return H

def make_mountain_hf(seed, variant=0, snow=None):
    Hfn = make_peak_height(seed, variant)
    if snow is None: snow = (variant == 1)
    cv = G.new_canvas()
    # 底层：岩石地面（山脚碎石地，压暗一档做衬底）
    gp = G.rock_topdown(seed + 900).astype(np.int16)
    gp = (gp * 0.72 + np.array(G.C("#2a2e34"), np.int16) * 0.28).astype(np.uint8)
    cv = G.warp(gp, cv)

    eps = 0.006
    L = np.array([-0.72, 0.46, 0.52]); L = L / np.linalg.norm(L)
    snowline = 20.0 if variant == 1 else 28.0

    STEPS = 220
    for xi in range(W):
        a = (xi + 0.5 - 32) / 32.0          # u - v
        s0 = max(0.0, a); s1 = min(1.0, 1.0 + a)
        if s1 - s0 < 1e-4:
            continue
        ts = (np.arange(STEPS) + 0.5) / STEPS
        s = s0 + (s1 - s0) * ts
        v = s - a
        h = Hfn(s, v)
        h_u = (Hfn(s + eps, v) - Hfn(s - eps, v)) / (2 * eps)
        h_v = (Hfn(s, v + eps) - Hfn(s, v - eps)) / (2 * eps)
        # 法线
        nx = -K_WORLD * h_u; nz = -K_WORLD * h_v
        inv = 1.0 / np.sqrt(nx*nx + 1 + nz*nz)
        nx *= inv; ny = inv; nz *= inv
        # 分面光照：水平朝向（左亮右暗）为主 + 向上法线微亮
        hdot = nx * (-0.7071) + nz * 0.7071
        diff = np.clip(0.44 + 0.28 * ny + 0.46 * hdot, 0.0, 1.0)
        # 噪声抖动（打破色带）
        jit = (ev_noise(seed+7, 32, s, v) - 0.5) * 0.20 + (ev_noise(seed+8, 12, s, v) - 0.5) * 0.14
        val = diff + jit
        y_base = (2*s - a) * 16.0
        y_top = y_base - h

        # 颜色（做索引预计算，逐样本取色，按段绘制）
        # 岩石色阶
        idx = np.zeros(len(s), int)
        for t in (0.27, 0.38, 0.48, 0.58, 0.68, 0.79):
            idx = idx + (val > t)
        cols = np.array([G.C(c) for c in ROCK], np.uint8)[idx]
        # 雪
        if snow:
            sn = h + (ev_noise(seed+11, 8, s, v) - 0.5) * 9.0 + (ev_noise(seed+12, 24, s, v) - 0.5) * 3.5
            smask = sn > snowline
            if smask.any():
                sidx = np.zeros(len(s), int)
                for t in (0.44, 0.66, 0.84):
                    sidx = sidx + (val > t)
                scols = np.array([G.C(c) for c in SNOW], np.uint8)[sidx]
                cols[smask] = scols[smask]
        # 绘制：由后向前，每样本从 y_top 画到 y_base，裁剪到剖分菱形
        for k in range(len(s)):
            if h[k] < 1.8:
                continue
            yt = int(round(DY0 + y_top[k]))
            yb = int(round(DY0 + y_base[k]))
            col = cols[k]
            for row in range(yt, min(yb, DY0 + H - 1) + 1):
                if row < 0:
                    continue
                if row >= DY0:
                    ly = row - DY0
                    if not G.DIAMOND[ly, xi]:
                        continue
                cv[row, xi, :3] = col
                cv[row, xi, 3] = 255
    return cv

if __name__ == "__main__":
    out = []
    for v, seed in ((0, 520), (1, 560), (2, 580)):
        cv = make_mountain_hf(seed, v)
        out.append(cv)
    # 拼接预览：并排 3 张，3× 放大
    sheet = np.zeros((CELL_H, CELL_W*3, 4), np.uint8)
    for i, cv in enumerate(out):
        sheet[:, i*CELL_W:(i+1)*CELL_W] = cv
    big = np.repeat(np.repeat(sheet, 4, axis=0), 4, axis=1)
    im = Image.fromarray(big, "RGBA")
    bg = Image.new("RGBA", im.size, (6, 20, 28, 255))
    bg.alpha_composite(im)
    bg.convert("RGB").save(os.path.join(G.ROOT, "shots", "proto_mountain.png"))
    # 真实尺寸拼接：4 座山拼 2×2 + 周围草地
    print("ok")
