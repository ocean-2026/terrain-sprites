#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TACTICAL GRID — 程序化地形精灵图集生成器
================================================
投影：ISO 2:1（与 tactical_grid 的 three.js OrthographicCamera pitch=30° yaw=45° 一致）
逻辑菱形：64 × 32 px（width : height = 2 : 1）
逻辑单元格：64 × 96 px（底部 32px 为脚下菱形，上方 64px 可站立树木/山崖等立体元素）
导出：整体 2× 最近邻放大 → 单格 128 × 192 px，8 列 × 5 行 = 1024 × 960 px

产物（build/）：
  terrain_atlas.png           透明底精灵图集（8×5 = 40 格）
  terrain_atlas.json          图集元数据（含与 HTML TILE_TYPES 对齐的类型表）
  terrain_atlas_labeled.png   带标注的浏览版（深色底）
  terrain_map_preview.png     拼接地形预览（验证无缝 / 遮挡 / 道路自动拼接，逻辑 3×）
  terrain_map_preview_2x.png  同一预览按「逻辑 2×」输出（200% 屏幕分辨率）
"""
import json
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
os.makedirs(BUILD, exist_ok=True)

# ----------------------------------------------------------------------------
# 几何常量
# ----------------------------------------------------------------------------
W, H = 64, 32            # 逻辑菱形
CELL_W, CELL_H = 64, 96  # 逻辑单元格
DY0 = CELL_H - H         # 64：菱形在单元格中的起始行
CX, CY = 32, DY0 + 16    # 32, 80：脚下菱形中心（锚点）
SCALE = 2
COLS, ROWS = 8, 5

_atlas_y, _atlas_x = np.mgrid[0:H, 0:W]
_dx = _atlas_x + 0.5 - W / 2
_dy = _atlas_y + 0.5 - H / 2
# 严格小于 1：像素中心永不落在边界上（半整数 / 32），因此这是平面的严格无缝剖分
DIAMOND = (np.abs(_dx) / (W / 2) + np.abs(_dy) / (H / 2)) < 1.0
_U = (((_dx / (W / 2)) + (_dy / (H / 2))) / 2 + 0.5) * W
_V = (((_dy / (H / 2)) - (_dx / (W / 2))) / 2 + 0.5) * W
SU = np.clip(_U.astype(int), 0, W - 1)
SV = np.clip(_V.astype(int), 0, W - 1)

CELL_MASK = np.zeros((CELL_H, CELL_W), bool)
CELL_MASK[DY0:DY0 + H, :] = DIAMOND


# ----------------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------------
def C(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def new_canvas():
    return np.zeros((CELL_H, CELL_W, 4), np.uint8)


def warp(topdown, canvas=None, dy=DY0):
    """把 64×64 俯视方图按 ISO 2:1 采样进菱形区域。"""
    if canvas is None:
        canvas = new_canvas()
    sub = np.asarray(topdown)[SV, SU]
    region = canvas[dy:dy + H, 0:W]
    region[DIAMOND, :3] = np.clip(sub[DIAMOND], 0, 255).astype(np.uint8)
    region[DIAMOND, 3] = 255
    return canvas


def pnoise(seed, cells, size=64):
    """周期性 value noise，周期 = size（cells 需整除 size）。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells))
    t = (np.arange(size) + 0.5) / size * cells
    i0 = np.floor(t).astype(int)
    f = t - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % cells
    i0 %= cells
    fy = f[:, None]
    fx = f[None, :]
    a = g[np.ix_(i0, i0)]
    b = g[np.ix_(i0, i1)]
    c = g[np.ix_(i1, i0)]
    d = g[np.ix_(i1, i1)]
    top = a * (1 - fx) + b * fx
    bot = c * (1 - fx) + d * fx
    return top * (1 - fy) + bot * fy


def fbm(seeds, layers, size=64, norm=True):
    out = 0.0
    wsum = 0.0
    for s, (cells, weight) in zip(seeds, layers):
        out = out + pnoise(s, cells, size) * weight
        wsum += weight
    out = out / wsum
    if norm:
        lo, hi = out.min(), out.max()
        if hi - lo > 1e-9:
            out = (out - lo) / (hi - lo)
    return out


def ramp(vals, colors, thresholds):
    idx = np.zeros(vals.shape, int)
    for t in thresholds:
        idx = idx + (vals > t)
    pal = np.array([C(c) for c in colors], np.uint8)
    return pal[idx]


def put(cv, x, y, col, a=255):
    x = int(x); y = int(y)
    if 0 <= x < CELL_W and 0 <= y < CELL_H:
        cv[y, x, :3] = col
        cv[y, x, 3] = a


def put_d(cv, x, y, col):
    """只在脚下菱形内落笔。"""
    x = int(x); y = int(y)
    if 0 <= x < CELL_W and 0 <= y < CELL_H and CELL_MASK[y, x]:
        cv[y, x, :3] = col
        cv[y, x, 3] = 255


def darken_d(cv, x, y, factor):
    x = int(x); y = int(y)
    if 0 <= x < CELL_W and 0 <= y < CELL_H and CELL_MASK[y, x]:
        cv[y, x, :3] = np.clip(cv[y, x, :3].astype(float) * factor, 0, 255).astype(np.uint8)


def in_diamond_cell(x, y):
    return 0 <= x < CELL_W and 0 <= y < CELL_H and CELL_MASK[y, x]


# ----------------------------------------------------------------------------
# 地面纹理（64×64 俯视，周期 = 64 → 拼接无缝）
# ----------------------------------------------------------------------------
GRASS = ["#2b4a33", "#3a6340", "#48764a", "#588a55", "#6f9f63"]
SAND = ["#8b7850", "#a5905e", "#bda76f", "#d2bd86", "#e2cf9c"]
DIRT = ["#46372a", "#5a4734", "#705a43", "#887055", "#9f8668"]
ROCKG = ["#353940", "#484d55", "#5c626b", "#747b85", "#9198a2"]
WATER = ["#0f334b", "#164560", "#1e5573", "#286a89", "#3a849f", "#63aec0", "#9ed7de"]


def grass_topdown(seed):
    v = fbm([seed, seed + 1, seed + 2], [(4, 0.42), (8, 0.36), (16, 0.22)])
    return ramp(v, GRASS[:4], [0.36, 0.70, 0.88])


def draw_grass_tufts(cv, seed, count=14, flowers=False):
    rng = np.random.default_rng(seed + 77)
    placed = 0
    tries = 0
    pts = []
    while placed < count and tries < 600:
        tries += 1
        x = int(rng.integers(4, W - 4))
        y = int(rng.integers(DY0 + 3, DY0 + H - 3))
        # 需要完整 3×2 都在菱形内
        if not all(in_diamond_cell(x + ox, y + oy) for ox in (-1, 0, 1) for oy in (0, 1)):
            continue
        if any(abs(x - px) < 4 and abs(y - py) < 3 for px, py in pts):
            continue
        pts.append((x, y))
        placed += 1
        # 草簇：中间高光 + 两侧叶 + 下方暗影
        put_d(cv, x, y - 1, C(GRASS[4]))
        put_d(cv, x - 1, y, C(GRASS[4]))
        put_d(cv, x + 1, y, C(GRASS[3]))
        put_d(cv, x, y, C(GRASS[4]))
        put_d(cv, x, y + 1, C(GRASS[0]))
    if flowers:
        for fx, fy in pts[:2]:
            put_d(cv, fx + 2, fy - 1, C("#d8d6a6"))
            put_d(cv, fx + 2, fy, C(GRASS[0]))


def make_grass(seed, flowers=False):
    cv = new_canvas()
    warp(grass_topdown(seed), cv)
    draw_grass_tufts(cv, seed, count=13, flowers=flowers)
    return cv


def sand_topdown(seed):
    x = np.arange(W)[None, :]
    y = np.arange(H * 2)[:, None]
    yy, xx = np.mgrid[0:64, 0:64]
    # 沙纹：大致横向（屏幕水平方向 = u+v 等值线），用周期噪声给相位
    phase = pnoise(seed + 5, 4)
    base = fbm([seed, seed + 1, seed + 2], [(4, 0.4), (8, 0.35), (16, 0.25)])
    cols = ramp(base, SAND[:4], [0.34, 0.66, 0.86]).astype(np.int16)
    xx = np.arange(64)[None, :]
    yy = np.arange(64)[:, None]
    band = np.sin(2 * np.pi * ((xx + yy) / 8.0 + phase * 1.15))
    hi = band > 0.55
    lo = band < -0.62
    cols[hi] = (cols[hi] * 0.68 + np.array(C(SAND[4])) * 0.32).astype(np.int16)
    cols[lo] = (cols[lo] * 0.74 + np.array(C(SAND[0])) * 0.26).astype(np.int16)
    return cols.astype(np.uint8)


def make_sand(seed):
    cv = new_canvas()
    warp(sand_topdown(seed), cv)
    rng = np.random.default_rng(seed + 31)
    # 小石子 / 贝壳点
    for _ in range(5):
        for _try in range(50):
            x = int(rng.integers(5, W - 5)); y = int(rng.integers(DY0 + 4, DY0 + H - 4))
            if all(in_diamond_cell(x + ox, y + oy) for ox in (-1, 0, 1) for oy in (-1, 0)):
                put_d(cv, x, y, C(SAND[1])); put_d(cv, x, y - 1, C(SAND[4]))
                put_d(cv, x + 1, y + 1, C(SAND[0]))
                break
    return cv


def dirt_topdown(seed):
    v = fbm([seed, seed + 1, seed + 4], [(4, 0.45), (8, 0.35), (16, 0.2)])
    cols = ramp(v, DIRT[:4], [0.32, 0.62, 0.86])
    clod = pnoise(seed + 9, 16) > 0.74
    arr = cols.astype(np.int16)
    arr[clod] = (arr[clod] * 0.7 + np.array(C(DIRT[0])) * 0.3).astype(np.int16)
    return arr.astype(np.uint8)


def make_dirt(seed):
    cv = new_canvas()
    warp(dirt_topdown(seed), cv)
    rng = np.random.default_rng(seed + 55)
    for _ in range(4):
        for _try in range(40):
            x = int(rng.integers(5, W - 5)); y = int(rng.integers(DY0 + 4, DY0 + H - 4))
            if all(in_diamond_cell(x + ox, y + oy) for ox in (-1, 0, 1) for oy in (0, 1)):
                put_d(cv, x, y, C(DIRT[4])); put_d(cv, x - 1, y + 1, C(DIRT[0]))
                put_d(cv, x + 1, y, C(DIRT[2]))
                break
    return cv


def rock_topdown(seed, lighten=0, snow=False):
    v = fbm([seed, seed + 1, seed + 3], [(4, 0.4), (8, 0.35), (16, 0.25)])
    cols = ramp(v, ROCKG[:4], [0.33, 0.66, 0.87])
    # 石板裂缝：噪声等值线
    c = pnoise(seed + 21, 4)
    crack = np.abs(c - 0.5) < 0.022
    arr = cols.astype(np.int16)
    arr[crack] = (arr[crack] * 0.45 + np.array(C(ROCKG[0])) * 0.55).astype(np.int16)
    # 亮棱：等值线相邻亮侧
    edge_hi = (c > 0.5) & (np.roll(crack, 1, axis=0) | np.roll(crack, 1, axis=1))
    arr[edge_hi] = (arr[edge_hi] * 0.5 + np.array(C(ROCKG[4])) * 0.5).astype(np.int16)
    if snow:
        sn = fbm([seed + 40, seed + 41], [(4, 0.6), (8, 0.4)])
        sm = sn > 0.60
        arr[sm] = (arr[sm] * 0.25 + np.array(C("#cdd7de")) * 0.75).astype(np.int16)
        sm2 = sn > 0.74
        arr[sm2] = np.array(C("#eef4f7"))
    return arr.astype(np.uint8)


def draw_boulder(cv, bx, by, rx, ry, seed, clip=True):
    """小石块：左上亮、右下暗、底部 1px 接触阴影。"""
    rng = np.random.default_rng(seed)
    put_fn = put_d if clip else put
    # 接触阴影
    for dx in range(-rx, rx + 2):
        for dy in range(0, 2):
            if ((dx - 0.5) / (rx + 0.8)) ** 2 + ((dy - 0.2) / 1.25) ** 2 <= 1:
                x, y = bx + dx + 1, by + dy + 1
                if clip:
                    darken_d(cv, x, y, 0.68)
                else:
                    if 0 <= x < CELL_W and 0 <= y < CELL_H and cv[y, x, 3]:
                        cv[y, x, :3] = (cv[y, x, :3] * 0.68).astype(np.uint8)
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            q = (dx / (rx + 0.35)) ** 2 + (dy / (ry + 0.35)) ** 2
            if q > 1.0:
                continue
            if rng.random() < 0.06:
                continue
            # 光照：左上亮
            l = (-dx / max(rx, 1)) * 0.62 - dy / max(ry, 1) * 0.62 + (0.25 - q * 0.35)
            if l > 0.42:
                col = C(ROCKG[4])
            elif l > 0.08:
                col = C(ROCKG[3])
            elif l > -0.25:
                col = C(ROCKG[2])
            else:
                col = C(ROCKG[1])
            put_fn(cv, bx + dx, by + dy, col)


def make_rock(seed, variant=0):
    cv = new_canvas()
    warp(rock_topdown(seed), cv)
    rng = np.random.default_rng(seed + 8)
    spots = [(20, 76, 5, 3), (40, 88, 6, 4), (46, 76, 3, 2), (14, 86, 3, 2), (32, 70, 2, 2)]
    if variant == 1:
        spots = [(18, 88, 4, 3), (36, 78, 7, 4), (48, 84, 3, 2), (26, 70, 3, 2), (42, 92, 2, 2)]
    for i, (bx, by, rx, ry) in enumerate(spots):
        draw_boulder(cv, bx, by, rx, ry, seed + 100 + i, clip=True)
    return cv


def make_void(seed=5):
    cv = new_canvas()
    v = fbm([seed, seed + 1], [(4, 0.5), (16, 0.5)])
    cols = ramp(v, ["#17181c", "#1b1c21", "#1f2026"], [0.36, 0.7])
    warp(cols, cv)
    return cv


# ----------------------------------------------------------------------------
# 水域（4 帧循环动画）
# ----------------------------------------------------------------------------
def make_water(seed_base=300, frames=4):
    outs = []
    for f in range(frames):
        depth = fbm([seed_base, seed_base + 1], [(4, 0.6), (8, 0.4)])
        cols = ramp(depth, WATER[:4], [0.36, 0.70, 0.90]).astype(np.int16)
        xx = np.arange(W)[None, :]
        yy = np.arange(H * 2)[:, None]
        # 波带：屏幕水平方向（u+v 等值线）的波纹，4 帧走 1 个完整周期
        phase_n = pnoise(seed_base + 7, 4)
        phase = 2 * np.pi * ((xx + yy) / 64.0 * 5.0 + phase_n * 1.25 + f / frames)
        wave = np.sin(phase)
        glint = pnoise(seed_base + 9, 8)
        glint = np.roll(glint, f * 2, axis=1)
        crest = (wave > 0.80) & (glint > 0.42)
        crest2 = (wave > 0.93) & (glint > 0.56)
        cols[crest] = (cols[crest] * 0.35 + np.array(C(WATER[4])) * 0.65).astype(np.int16)
        cols[crest2] = np.array(C(WATER[5]))
        # 波谷压暗
        trough = (wave < -0.8) & (glint < 0.56)
        cols[trough] = (cols[trough] * 0.55 + np.array(C("0c2b40")) * 0.45).astype(np.int16)
        cv = new_canvas()
        warp(cols.astype(np.uint8), cv)
        outs.append(cv)
    return outs


# ----------------------------------------------------------------------------
# 道路（16 向自动拼接：bit0=N, bit1=E, bit2=S, bit3=W）
# ----------------------------------------------------------------------------
ROAD_ASPHALT = ["#2c2d33", "#3a3b42", "#46474f", "#53555e"]
ROAD_SHOULDER = ["#3a362e", "#4b4639", "#5c5646", "#6e6754"]
ROAD_CURB = "#666a74"
ROAD_LINE = "#c9b25e"
ROAD_LINE_DK = "#8f7d42"


def make_road(mask, seed=400):
    half = 15
    lo, hi = 32 - half, 32 + half - 1  # 17..46 (30 px)
    # ---- 路肩（被清理过的碎石土）----
    sv = fbm([seed, seed + 1, seed + 2], [(4, 0.4), (8, 0.35), (16, 0.25)])
    shoulder = ramp(sv, ROAD_SHOULDER[:4], [0.34, 0.66, 0.87]).astype(np.int16)

    # ---- 沥青区域 ----
    asphalt = np.zeros((64, 64), bool)
    asphalt[lo:hi + 1, lo:hi + 1] = True  # 中心块
    if mask & 1:  # N
        asphalt[0:lo + 1, lo:hi + 1] = True
    if mask & 2:  # E
        asphalt[lo:hi + 1, hi + 1:64] = True
    if mask & 4:  # S
        asphalt[hi + 1:64, lo:hi + 1] = True
    if mask & 8:  # W
        asphalt[lo:hi + 1, 0:lo + 1] = True
    if mask == 0:
        asphalt = np.zeros((64, 64), bool)
        yy, xx = np.mgrid[0:64, 0:64]
        # 孤立路块：圆角铺装
        asphalt = ((np.abs(xx + 0.5 - 32) ** 2 + np.abs(yy + 0.5 - 32) ** 2) <= 15.5 ** 2)

    av = fbm([seed + 20, seed + 21], [(8, 0.55), (16, 0.45)])
    acols = ramp(av, ROAD_ASPHALT, [0.36, 0.72, 0.92]).astype(np.int16)

    # 靠边 1px 路缘。把 topdown 四边视为“向外延续”（边界像素视为已有沥青），
    # 这样从地块边界出界的路不再画横向路缘——否则相邻道路格会在拼接处各画一条
    # 1px 路缘，路面上出现一道道横向接缝（道路 16 向自动拼接就不无缝了）。
    def pad_open(a):
        p = np.pad(a, 1, constant_values=False)
        p[0, 1:-1] = a[0, :]
        p[-1, 1:-1] = a[-1, :]
        p[1:-1, 0] = a[:, 0]
        p[1:-1, -1] = a[:, -1]
        return p

    po = pad_open(asphalt)
    inner = asphalt & po[:-2, 1:-1] & po[2:, 1:-1] & po[1:-1, :-2] & po[1:-1, 2:]
    edge = asphalt & ~inner

    cols = shoulder
    cols[asphalt] = acols[asphalt]
    cols[edge] = np.array(C(ROAD_CURB))

    # 磨损：路缘内侧 1px 压暗一档（同样在地块边界处不截断）
    pi = pad_open(inner)
    inner2 = inner & pi[:-2, 1:-1] & pi[2:, 1:-1] & pi[1:-1, :-2] & pi[1:-1, 2:]
    wear = inner & ~inner2
    cols[wear] = (cols[wear] * 0.72 + np.array(C(ROAD_ASPHALT[0])) * 0.28).astype(np.int16)

    # ---- 中线虚线（沿各连接方向，距中心 8px 内留空）----
    def dash(coord):
        return (coord // 4) % 2 == 0

    line = np.zeros((64, 64), bool)
    if mask & 1:
        for y in range(0, 32 - 8):
            if dash(y):
                line[y, 31:33] = True
    if mask & 4:
        for y in range(32 + 8, 64):
            if dash(y):
                line[y, 31:33] = True
    if mask & 8:
        for x in range(0, 32 - 8):
            if dash(x):
                line[31:33, x] = True
    if mask & 2:
        for x in range(32 + 8, 64):
            if dash(x):
                line[31:33, x] = True
    line &= asphalt
    # 虚线两侧压暗一点形成嵌线感
    cols[line] = np.array(C(ROAD_LINE))

    cv = new_canvas()
    warp(cols.astype(np.uint8), cv)
    return cv


# ----------------------------------------------------------------------------
# 山地（抬升的岩石台地，带左右崖壁）
# ----------------------------------------------------------------------------
MTN_PAL = {
    "mid":   "#5c636d", "light": "#7b838e", "hi": "#9aa2ad", "hi2": "#bcc4ce",
    "dark":  "#454b54", "dark2": "#32373e", "deep": "#24282e", "line": "#1c2026",
    "snow":  "#eef4f8", "snow2": "#c9d6e0", "snow3": "#98acbd",
}
MP = {k: C(v) for k, v in MTN_PAL.items()}


def _poly(im, pts, col):
    ImageDraw.Draw(im).polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=col + (255,))


def _pxline(arr, pts, col, dash=0, skip=0):
    """Bresenham 1px 折线；dash>0 时隔 dash 段跳 skip 段。"""
    seg = 0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1; sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = int(round(x0)), int(round(y0))
        xi, yi = int(round(x1)), int(round(y1))
        steps = 0
        while True:
            if 0 <= x < CELL_W and 0 <= y < CELL_H and arr[y, x, 3]:
                if dash == 0 or ((seg + steps) % (dash + skip)) < dash:
                    arr[y, x, :3] = col
            if x == xi and y == yi:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x += sx
            if e2 <= dx:
                err += dx; y += sy
            steps += 1
        seg += steps


def make_mountain(seed=520, h=37, snow=False, variant=None):
    """手绘分面像素山体：variant 0 岩石主峰 / 1 雪峰 / 2 双峰。"""
    if variant is None:
        variant = 1 if snow else 0
    cv = new_canvas()
    # 底衬：压暗的碎石地（填满菱形，保证脚下不透明）
    gp = rock_topdown(seed + 900).astype(np.int16)
    gp = (gp * 0.78 + np.array(C("#2c3037"), np.int16) * 0.22).astype(np.uint8)
    warp(gp, cv)
    im = Image.fromarray(cv, "RGBA")

    if variant == 2:   # 双峰
        outline = [(2, 80), (8, 74), (12, 68), (16, 58), (20, 49), (23, 46), (27, 52), (31, 58),
                   (33, 60), (37, 53), (41, 48), (44, 45), (47, 52), (51, 60), (56, 68), (60, 74),
                   (63, 80), (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    elif variant == 1: # 雪峰
        outline = [(2, 80), (9, 72), (14, 63), (18, 54), (23, 46), (27, 40), (30, 42), (33, 48),
                   (37, 52), (41, 55), (45, 54), (49, 61), (53, 67), (58, 74), (63, 80),
                   (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    else:
        outline = [(2, 80), (9, 73), (14, 65), (19, 56), (24, 48), (28, 43), (31, 47), (35, 52),
                   (41, 56), (45, 54), (49, 60), (53, 67), (58, 74), (63, 80),
                   (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    _poly(im, outline, MP["mid"])

    if variant == 2:
        # 左峰亮面
        _poly(im, [(2,80),(8,74),(12,68),(16,58),(20,49),(23,46),(29,56),(27,72),(29,90),(24,91),(16,87),(8,83)], MP["light"])
        _poly(im, [(16,58),(20,49),(23,46),(25,52),(21,60),(17,64)], MP["hi"])
        _poly(im, [(20,49),(23,46),(24,50),(22,55)], MP["hi2"])
        # 中鞍暗部
        _poly(im, [(23,46),(29,56),(33,60),(31,72),(33,92),(32,95),(29,90),(27,72),(29,56)], MP["dark"])
        # 右峰亮面（左半）
        _poly(im, [(33,60),(37,53),(41,48),(44,45),(45,52),(41,60),(38,68),(35,74),(34,86)], MP["light"])
        _poly(im, [(37,53),(41,48),(44,45),(44,49),(40,55),(38,58)], MP["hi"])
        _poly(im, [(41,48),(44,45),(44,48),(42,51)], MP["hi2"])
        # 右峰暗面
        _poly(im, [(44,45),(47,52),(51,60),(56,68),(60,74),(63,80),(56,83),(48,87),(40,91),(34,90),(35,74),(38,68),(41,60),(45,52)], MP["dark"])
        _poly(im, [(47,52),(51,60),(56,68),(60,74),(63,80),(56,83),(48,87),(46,78),(44,68),(46,60),(49,60)], MP["dark2"])
        _poly(im, [(51,60),(56,68),(60,74),(63,80),(56,83),(54,76),(51,68)], MP["deep"])
        ridge_hl = [[(23, 46), (24, 54), (24, 64)], [(44, 45), (45, 54), (44, 64)]]
        ridge_dk = [[(24, 50), (25, 56), (24, 64), (25, 76), (23, 86)], [(45, 48), (46, 56), (44, 64), (43, 76), (41, 86)]]
    else:
        apex = (28, 43) if variant == 0 else (27, 40)
        ridge = [apex, (28.5, 52), (27, 62), (28.5, 72), (26, 82), (28, 90)]
        if variant == 0:
            right_poly = [apex, (31,47), (35,52), (41,56), (45,54), (49,60), (53,67), (58,74), (63,80),
                          (56,83), (48,87), (40,91), (32,95), (28,90), (26,82), (28.5,72), (27,62), (28.5,52)]
        else:
            right_poly = [apex, (30,42), (33,48), (37,52), (41,55), (45,54), (49,61), (53,67), (58,74), (63,80),
                          (56,83), (48,87), (40,91), (32,95), (28,90), (26,82), (28.5,72), (27,62), (28.5,52)]
        _poly(im, right_poly, MP["dark"])
        _poly(im, [(45,54),(41,56),(40,62),(43,60),(47,60)], MP["mid"])          # 次峰受光小面
        _poly(im, [(45,54),(49,60),(53,67),(58,74),(63,80),(56,83),(48,87),(45,80),(43,70),(45,62),(48,58)], MP["dark2"])
        _poly(im, [(49,60),(53,67),(58,74),(63,80),(56,83),(53,76),(50,68)], MP["deep"])

        if variant == 0:
            left_poly = [(2,80),(9,73),(14,65),(19,56),(24,48),apex,(28.5,52),(27,62),(28.5,72),(26,82),(28,90),(24,91),(16,87),(8,83)]
        else:
            left_poly = [(2,80),(9,72),(14,63),(18,54),(23,46),apex,(28.5,52),(27,62),(28.5,72),(26,82),(28,90),(24,91),(16,87),(8,83)]
        _poly(im, left_poly, MP["light"])
        if variant == 0:
            _poly(im, [(19,56),(24,48),apex,(25,52),(22,58),(18,64),(14,65)], MP["hi"])
            _poly(im, [(24,48),(27,44),(26,50),(23,52)], MP["hi2"])
        else:
            _poly(im, [(18,54),(23,46),apex,(25,52),(22,58),(18,64),(14,63)], MP["hi"])
            _poly(im, [(23,46),(26,42),(25,49),(22,50)], MP["hi2"])
        # 左下坡折角次级面 + 中部过渡面
        _poly(im, [(9,73),(14,65),(18,66),(16,74),(12,80),(8,83),(2,80)], MP["mid"])
        _poly(im, [(24,48),(25,60),(23,72),(22,82),(18,82),(20,70),(20,60)], MP["mid"])

        # 雪顶
        if variant == 1:
            snow_pts = [(27, 40), (30, 42), (33, 48), (31, 52), (29, 48), (27, 54), (24, 50), (22, 55), (19, 58), (20, 52), (23, 46)]
            _poly(im, snow_pts, MP["snow"])
            _poly(im, [(27, 40), (30, 42), (33, 48), (31, 52), (29, 48), (27, 54), (26, 50), (26, 44)], MP["snow2"])
            _poly(im, [(28, 42), (30, 42), (33, 48), (31, 52), (29, 48), (28, 45)], MP["snow3"])
            _poly(im, [(45, 54), (43, 57), (42, 60), (45, 58), (47, 60)], MP["snow2"])
            _poly(im, [(45, 54), (47, 60), (48, 57)], MP["snow3"])
        ridge_hl = [[apex, (28, 52), (27, 58)]]
        ridge_dk = [[apex, (30, 48), (30, 56), (29, 64)]]

    arr = np.array(im)

    # 山脊高光：断续细线（不用纯白，避免像白线缝合）
    for seg in ridge_hl:
        _pxline(arr, seg, MP["hi"], dash=2, skip=1)
    for seg in ridge_dk:
        _pxline(arr, seg, MP["deep"], dash=3, skip=2)

    rng = np.random.default_rng(seed + 17)

    def put(x, y, col):
        if 0 <= x < CELL_W and 0 <= y < CELL_H and arr[y, x, 3]:
            arr[y, x, :3] = col

    faces = {
        0: {"dark": [(34, 56, 8), (48, 68, 9), (40, 78, 8), (52, 78, 6), (30, 66, 6), (36, 86, 7)],
            "light": [(10, 76, 6), (16, 70, 6), (22, 62, 5), (12, 82, 5), (20, 78, 5)]},
        1: {"dark": [(33, 56, 8), (48, 68, 9), (40, 78, 8), (52, 78, 6), (30, 66, 6), (36, 86, 7)],
            "light": [(10, 76, 6), (15, 68, 6), (21, 60, 5), (11, 82, 5), (18, 78, 5)]},
        2: {"dark": [(38, 62, 7), (46, 62, 8), (50, 70, 8), (40, 78, 8), (52, 78, 6), (30, 62, 6), (35, 84, 7), (46, 84, 6)],
            "light": [(10, 76, 6), (15, 68, 6), (20, 58, 5), (11, 82, 5), (20, 78, 5), (36, 62, 5)]},
    }[variant]
    for (x, y, n) in faces["dark"]:
        cx, cy = x, y
        for i in range(n):
            put(cx, cy, MP["deep"])
            if rng.random() < 0.6:
                cx += 1
            cy += 1
            if i % 2 == 0 and rng.random() < 0.5:
                put(cx + 1, cy, MP["dark2"])
    for (x, y, n) in faces["light"]:
        cx, cy = x, y
        col = MP["hi"] if rng.random() < 0.6 else MP["mid"]
        for i in range(n):
            if rng.random() < 0.75:
                put(cx, cy, col)
            cx += 1 if rng.random() < 0.5 else 0
            cy += 1

    # 山脚散石（落在菱形内、仍在底衬地面上的位置）
    bedrock = [(6, 82), (10, 86), (14, 84), (52, 86), (57, 82), (46, 90), (20, 90), (38, 93)]
    for (x, y) in bedrock[: 4 + variant]:
        if CELL_MASK[y, x] and arr[y, x, :3].tolist() == arr[y, x, :3].tolist():
            # 只画在底衬岩石地上（颜色接近底衬）
            base_px = cv[y, x, :3]
            if np.array_equal(arr[y, x, :3], base_px):
                arr[y, x, :3] = MP["hi"]; arr[y, x + 1, :3] = MP["mid"]
                arr[min(95, y + 1), x, :3] = MP["dark2"]
    return arr


# ----------------------------------------------------------------------------
# 森林（草地 + 立体树木）
# ----------------------------------------------------------------------------
PINE = ["#16301f", "#224430", "#315a3c", "#437248", "#5c8c58"]
LEAF = ["#1c3824", "#2b5331", "#3c6c3c", "#548a4c", "#74a865"]
TRUNK = ["#2e2318", "#493726", "#644c35"]


def stamp_pine(cv, bx, by, height=22, half_w=6, seed=0):
    """针叶松：三层锯齿三角冠 + 树干。by 为树根底部行。"""
    rng = np.random.default_rng(seed)
    trunk_h = 4
    canopy_h = height - trunk_h
    top_y = by - height + 1
    # 树干
    for k in range(trunk_h + 1):
        y = by - k
        put(cv, bx, y, C(TRUNK[1]))
        put(cv, bx - 1 if False else bx + 1, y, C(TRUNK[0]))
    # 树冠：3 个叠层三角
    tiers = [
        (top_y, int(canopy_h * 0.30), max(2, int(half_w * 0.42))),
        (top_y + int(canopy_h * 0.20), int(canopy_h * 0.36), max(3, int(half_w * 0.72))),
        (top_y + int(canopy_h * 0.44), int(canopy_h * 0.56), half_w),
    ]
    for ti, (ty, th, hw) in enumerate(tiers):
        bottom = min(by - trunk_h + 1, ty + th)
        rows = bottom - ty
        if rows <= 0:
            continue
        for r in range(rows):
            y = ty + r
            t = (r + 1) / rows
            # 锯齿：每层底部略收
            wcur = max(1, int(round(hw * t)))
            if r == rows - 1 and ti < 2:
                wcur = max(1, int(round(hw * 0.88)))
            for dx in range(-wcur, wcur + 1):
                x = bx + dx
                rel = (dx + wcur) / (2 * wcur) if wcur > 0 else 0.5
                # 左侧受光
                if rel < 0.26:
                    col = PINE[4]
                elif rel < 0.5:
                    col = PINE[3]
                elif rel < 0.76:
                    col = PINE[2]
                else:
                    col = PINE[1]
                # 每层底边压暗一格
                if r == rows - 1:
                    col = PINE[0] if rel > 0.45 else PINE[2]
                # 少量随机针叶亮点
                if col == PINE[3] and rng.random() < 0.10:
                    col = PINE[4]
                put(cv, x, y, C(col))
        # 层间底部阴影
    # 顶芽高光
    put(cv, bx, top_y, C(PINE[4]))
    put(cv, bx - 1, top_y + 1, C(PINE[4]))


def stamp_round_tree(cv, bx, by, radius=6, trunk_h=5, seed=0):
    rng = np.random.default_rng(seed + 5)
    # 树干
    for k in range(trunk_h + 1):
        y = by - k
        put(cv, bx, y, C(TRUNK[2]))
        put(cv, bx + 1, y, C(TRUNK[0]))
    cy = by - trunk_h - radius + 2
    rx = radius + 0.6
    ry = radius
    for dy in range(-radius - 1, radius + 2):
        for dx in range(-radius - 2, radius + 3):
            # 略带噪声的圆形树冠
            ang = math.atan2(dy, dx)
            wob = 1.0 + 0.10 * math.sin(ang * 5 + seed) + 0.06 * math.sin(ang * 3 + seed * 2)
            q = (dx / (rx * wob)) ** 2 + (dy / (ry * wob)) ** 2
            if q > 1.0:
                continue
            # 左上受光
            l = (-dx * 0.62 - dy * 0.78) / radius + (0.3 - q * 0.32)
            if l > 0.62:
                col = LEAF[4]
            elif l > 0.22:
                col = LEAF[3]
            elif l > -0.18:
                col = LEAF[2]
            elif l > -0.55:
                col = LEAF[1]
            else:
                col = LEAF[0]
            if col == LEAF[3] and rng.random() < 0.12:
                col = LEAF[4]
            if col in (LEAF[1], LEAF[2]) and rng.random() < 0.10:
                col = LEAF[0]
            put(cv, bx + dx, cy + dy, C(col))


def tree_shadow(cv, bx, by, rx, ry):
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            if (dx / (rx + 0.3)) ** 2 + (dy / (ry + 0.3)) ** 2 <= 1.0:
                x, y = bx + dx + 2, by + dy + 1
                if in_diamond_cell(x, y):
                    darken_d(cv, x, y, 0.70)


def make_forest(variant=0):
    seed = 610 if variant == 0 else 620
    cv = new_canvas()
    warp(grass_topdown(seed), cv)
    draw_grass_tufts(cv, seed, count=8)
    if variant == 0:
        trees = [
            ("pine", 28, 78, 28, 8),
            ("round", 16, 86, 6, 5),
            ("pine", 44, 88, 21, 6),
        ]
    else:
        trees = [
            ("pine", 43, 78, 25, 7),
            ("round", 24, 83, 8, 5),
            ("pine", 34, 89, 15, 5),
        ]
    # 先画阴影
    for kind, bx, by, a, b in trees:
        if kind == "pine":
            tree_shadow(cv, bx, by, 7, 2)
        else:
            tree_shadow(cv, bx, by, a + 1, 2)
    # 再按树根 y 排序画树（后方先画）
    for i, (kind, bx, by, a, b) in enumerate(sorted(trees, key=lambda t: t[2])):
        if kind == "pine":
            stamp_pine(cv, bx, by, height=a, half_w=b, seed=seed + i * 11)
        else:
            stamp_round_tree(cv, bx, by, radius=a, trunk_h=b, seed=seed + i * 13)
    return cv


# ----------------------------------------------------------------------------
# 汇总图集
# ----------------------------------------------------------------------------
MTN_H = 37  # 逻辑 px 山峰高度（≈ 0.94 world units）
MTN_WORLD_H = round(MTN_H * (math.sqrt(2) / 64) / math.cos(math.radians(30)), 2)

TYPES = [
    {"id": 0, "key": "EMPTY", "name": "空", "color": "#1e1e22", "walkable": True, "height": 0.0},
    {"id": 1, "key": "GRASS", "name": "草地", "color": "#3a7d44", "walkable": True, "height": 0.0},
    {"id": 2, "key": "WATER", "name": "水域", "color": "#2b5d8a", "walkable": False, "height": 0.0},
    {"id": 3, "key": "MOUNTAIN", "name": "山地", "color": "#6b6b6b", "walkable": False, "height": MTN_WORLD_H},
    {"id": 4, "key": "ROAD", "name": "道路", "color": "#4a4a52", "walkable": True, "height": 0.0},
    {"id": 5, "key": "SAND", "name": "沙地", "color": "#b09a68", "walkable": True, "height": 0.0},
    {"id": 6, "key": "FOREST", "name": "森林", "color": "#2f5e3a", "walkable": False, "height": 0.0},
    {"id": 7, "key": "ROCK", "name": "岩石", "color": "#5a6068", "walkable": True, "height": 0.0},
    {"id": 8, "key": "DIRT", "name": "泥土", "color": "#6b563f", "walkable": True, "height": 0.0},
]
TYPE_BY_KEY = {t["key"]: t for t in TYPES}


def make_grass_c(seed=303):
    """带磨损裸土痕的草地：稀疏小土斑（~7% 覆盖）、与草色混合过渡，避免满地泥点。"""
    g = grass_topdown(seed).astype(np.int16)
    d = dirt_topdown(seed + 9).astype(np.int16)
    mask = pnoise(seed + 31, 8) > 0.80
    blend = (g * 0.34 + d * 0.66).astype(np.int16)
    g[mask] = blend[mask]
    cv = new_canvas()
    warp(g.astype(np.uint8), cv)
    draw_grass_tufts(cv, seed, count=12)
    return cv


def make_dirt_c(seed=253):
    """潮湿泥地：更深、更冷的泥色。"""
    wet = ["#2e251c", "#3d3126", "#4e3f30", "#62503c", "#7a654c"]
    v = fbm([seed, seed + 1, seed + 4], [(4, 0.45), (8, 0.35), (16, 0.2)])
    cols = ramp(v, wet[:4], [0.30, 0.62, 0.86]).astype(np.int16)
    puddle = pnoise(seed + 19, 8) > 0.70
    cols[puddle] = (cols[puddle] * 0.45 + np.array(C("#22201f")) * 0.55).astype(np.int16)
    cv = new_canvas()
    warp(cols.astype(np.uint8), cv)
    rng = np.random.default_rng(seed + 3)
    for _ in range(3):
        for _try in range(40):
            x = int(rng.integers(6, W - 6)); y = int(rng.integers(DY0 + 5, DY0 + H - 5))
            if all(in_diamond_cell(x + ox, y + oy) for ox in (-1, 0, 1) for oy in (0, 1)):
                put_d(cv, x, y, C(wet[4])); put_d(cv, x - 1, y + 1, C(wet[0]))
                break
    return cv


def make_rock_c(seed=273):
    cv = new_canvas()
    warp(rock_topdown(seed), cv)
    spots = [(24, 82, 8, 5), (42, 90, 5, 3), (47, 76, 4, 3), (15, 75, 3, 2), (32, 70, 2, 2)]
    for i, (bx, by, rx, ry) in enumerate(spots):
        draw_boulder(cv, bx, by, rx, ry, seed + 200 + i, clip=True)
    return cv


def make_forest_c():
    seed = 630
    cv = new_canvas()
    warp(grass_topdown(seed), cv)
    draw_grass_tufts(cv, seed, count=7)
    trees = [
        ("pine", 24, 78, 27, 8),
        ("round", 41, 81, 7, 5),
        ("pine", 15, 88, 16, 5),
        ("round", 33, 90, 5, 4),
    ]
    for kind, bx, by, a, b in trees:
        if kind == "pine":
            tree_shadow(cv, bx, by, 7, 2)
        else:
            tree_shadow(cv, bx, by, a + 1, 2)
    for i, (kind, bx, by, a, b) in enumerate(sorted(trees, key=lambda t: t[2])):
        if kind == "pine":
            stamp_pine(cv, bx, by, height=a, half_w=b, seed=seed + i * 11)
        else:
            stamp_round_tree(cv, bx, by, radius=a, trunk_h=b, seed=seed + i * 13)
    return cv


def build_sprites():
    sprites = []

    def add(name, cv, key, variant=0, **extra):
        t = TYPE_BY_KEY[key]
        d = {"name": name, "type": key, "typeId": t["id"], "variant": variant,
             "canvas": cv, "elevation": 0}
        d.update(extra)
        sprites.append(d)

    add("void", make_void(), "EMPTY")
    add("grass_a", make_grass(101), "GRASS", 0)
    add("grass_b", make_grass(202, flowers=True), "GRASS", 1)
    add("grass_c", make_grass_c(303), "GRASS", 2)
    add("grass_d", make_grass(404, flowers=True), "GRASS", 3)
    add("sand_a", make_sand(211), "SAND", 0)
    add("sand_b", make_sand(222), "SAND", 1)
    add("sand_c", make_sand(233), "SAND", 2)
    add("dirt_a", make_dirt(231), "DIRT", 0)
    add("dirt_b", make_dirt(242), "DIRT", 1)
    add("dirt_c", make_dirt_c(253), "DIRT", 2)
    add("rock_a", make_rock(251, 0), "ROCK", 0)
    add("rock_b", make_rock(262, 1), "ROCK", 1)
    add("rock_c", make_rock_c(273), "ROCK", 2)
    add("forest_a", make_forest(0), "FOREST", 0)
    add("forest_b", make_forest(1), "FOREST", 1)
    add("forest_c", make_forest_c(), "FOREST", 2)
    add("mountain_a", make_mountain(520, h=MTN_H, variant=0), "MOUNTAIN", 0, elevation=MTN_H)
    add("mountain_b", make_mountain(560, h=MTN_H, variant=1), "MOUNTAIN", 1, elevation=MTN_H)
    add("mountain_c", make_mountain(580, h=MTN_H, variant=2), "MOUNTAIN", 2, elevation=MTN_H)
    for f, cv in enumerate(make_water()):
        add(f"water_{f}", cv, "WATER", f, frame=f)
    return sprites


def build_roads():
    out = []
    for mask in range(16):
        cv = make_road(mask)
        t = TYPE_BY_KEY["ROAD"]
        conns = [n for bit, n in ((1, "N"), (2, "E"), (4, "S"), (8, "W")) if mask & bit]
        out.append({"name": f"road_{mask}", "type": "ROAD", "typeId": t["id"], "variant": mask,
                    "canvas": cv, "elevation": 0, "connectMask": mask, "connects": conns})
    return out


# 固定格位（8 列 × 5 行）
def layout():
    sprites = build_sprites()
    roads = build_roads()
    order = [
        ["void", "grass_a", "grass_b", "grass_c", "grass_d", "sand_a", "sand_b", "sand_c"],
        ["dirt_a", "dirt_b", "dirt_c", "rock_a", "rock_b", "rock_c", "forest_a", "forest_b"],
        ["forest_c", "mountain_a", "mountain_b", "mountain_c", "water_0", "water_1", "water_2", "water_3"],
        ["road_0", "road_1", "road_2", "road_3", "road_4", "road_5", "road_6", "road_7"],
        ["road_8", "road_9", "road_10", "road_11", "road_12", "road_13", "road_14", "road_15"],
    ]
    all_sp = {s["name"]: s for s in sprites + roads}
    grid = []
    for r, row in enumerate(order):
        for c, name in enumerate(row):
            s = dict(all_sp[name])
            s["col"] = c
            s["row"] = r
            grid.append(s)
    # 验证所有精灵都排进去了
    assert len(grid) == len(sprites) + len(roads), (len(grid), len(sprites) + len(roads))
    used = {s["name"] for s in grid}
    missing = [n for n in all_sp if n not in used]
    assert not missing, missing
    return grid


def export_atlas(grid):
    atlas = np.zeros((ROWS * CELL_H, COLS * CELL_W, 4), np.uint8)
    for s in grid:
        c, r = s["col"], s["row"]
        atlas[r * CELL_H:(r + 1) * CELL_H, c * CELL_W:(c + 1) * CELL_W] = s["canvas"]
    # 2× 最近邻放大
    big = np.repeat(np.repeat(atlas, SCALE, axis=0), SCALE, axis=1)
    Image.fromarray(big, "RGBA").save(os.path.join(BUILD, "terrain_atlas.png"))
    return big


def export_json(grid, big):
    entries = []
    for s in grid:
        c, r = s["col"], s["row"]
        e = {
            "name": s["name"], "type": s["type"], "typeId": s["typeId"], "variant": s["variant"],
            "col": c, "row": r,
            "x": c * CELL_W * SCALE, "y": r * CELL_H * SCALE,
            "w": CELL_W * SCALE, "h": CELL_H * SCALE,
            "footprint": {"x": c * CELL_W * SCALE, "y": r * CELL_H * SCALE + DY0 * SCALE,
                          "w": W * SCALE, "h": H * SCALE},
            "anchor": {"x": CX * SCALE, "y": CY * SCALE},
            "elevation": s.get("elevation", 0) * SCALE,
        }
        for k in ("frame", "connectMask", "connects"):
            if k in s:
                e[k] = s[k]
        entries.append(e)
    types_out = []
    for t in TYPES:
        members = [e["name"] for e in entries if e["typeId"] == t["id"]]
        item = dict(t)
        item["sprites"] = members
        if t["key"] == "WATER":
            item["frames"] = 4
            item["fps"] = 4
        if t["key"] == "MOUNTAIN":
            item["elevationPx"] = MTN_H * SCALE
        types_out.append(item)

    meta = {
        "name": "TACTICAL GRID terrain atlas",
        "version": "1.0.0",
        "image": "terrain_atlas.png",
        "size": {"w": big.shape[1], "h": big.shape[0]},
        "columns": COLS, "rows": ROWS,
        "exportScale": SCALE,
        "cell": {"w": CELL_W * SCALE, "h": CELL_H * SCALE, "logicalW": CELL_W, "logicalH": CELL_H},
        "tile": {"w": W * SCALE, "h": H * SCALE, "logicalW": W, "logicalH": H, "ratio": "2:1"},
        "footprintInCell": {"x": 0, "y": DY0 * SCALE, "w": W * SCALE, "h": H * SCALE},
        "anchorInCell": {"x": CX * SCALE, "y": CY * SCALE,
                         "desc": "脚下菱形中心（对应地块世界中心投影点）；绘制时把该点对齐到地块屏幕位置"},
        "projection": "ISO 2:1 — 对应 three.js OrthographicCamera pitch=30° yaw=45°，PX_PER_UNIT=73.2",
        "worldUnitsPerLogicalPx": round((math.sqrt(2) / 64), 6),
        "worldUnitsPerElevationLogicalPx": round((math.sqrt(2) / 64) / math.cos(math.radians(30)), 6),
        "notes": [
            "每个地块单元格 128×192 物理px；脚下菱形占底部 128×64，上方 128px 为立体元素（山崖/树冠）预留",
            "road_NN 的 NN 为 4 位连接掩码：bit0=N, bit1=E, bit2=S, bit3=W（N=(col,row-1)，E=(col+1,row)…）",
            "water_0..3 为 4 帧循环动画（约 4fps）",
            "按 (col,row) 排序绘制即可得到正确的等距遮挡（row+col 小者先画）",
            "锚点 anchor 在每个单元格内的坐标相同：(64,160)；sprites[].anchor 为格内坐标，footprint/x/y 为图集绝对坐标",
        ],
        "types": types_out,
        "sprites": entries,
    }
    with open(os.path.join(BUILD, "terrain_atlas.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


# ----------------------------------------------------------------------------
# 标注预览 & 拼接预览
# ----------------------------------------------------------------------------
def font(size, cjk=False):
    if cjk:
        return ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", size)


def export_labeled(grid):
    S = 3  # 逻辑 1px → 3px
    cw, ch = CELL_W * S, CELL_H * S
    pad_x, pad_y = 14, 14
    label_h = 44
    header_h = 64
    Wt = COLS * (cw + pad_x) + pad_x
    Ht = header_h + ROWS * (ch + label_h + pad_y) + pad_y
    img = Image.new("RGB", (Wt, Ht), "#040c12")
    d = ImageDraw.Draw(img)
    f_title = font(24)
    f_sub = font(13)
    f_name = font(15)
    f_small = font(11, cjk=True)
    d.text((pad_x + 4, 14), "TACTICAL GRID // TERRAIN SPRITE ATLAS", font=f_title, fill="#00e5ff")
    d.text((pad_x + 4, 42),
           f"cells {COLS}x{ROWS}  |  logical 64x32 iso-2:1 diamond, cell 64x96  |  export {SCALE}x  |  anchor (32,80) logical",
           font=f_sub, fill=(120, 170, 185))
    for s in grid:
        c, r = s["col"], s["row"]
        x0 = pad_x + c * (cw + pad_x)
        y0 = header_h + r * (ch + label_h + pad_y)
        # 面板底
        d.rectangle([x0 - 2, y0 - 2, x0 + cw + 1, y0 + ch + 1], fill="#07151d", outline=(0, 90, 110))
        # 网格参考线（脚底菱形中轴）
        cx0 = x0 + CX * S
        cy0 = y0 + CY * S
        d.line([cx0 - 6, cy0, cx0 + 6, cy0], fill=(0, 120, 140))
        d.line([cx0, cy0 - 6, cx0, cy0 + 6], fill=(0, 120, 140))
        # 放大 3× 贴精灵
        cell = s["canvas"]
        up = np.repeat(np.repeat(cell, S, axis=0), S, axis=1)
        pim = Image.fromarray(up, "RGBA")
        img.paste(pim, (x0, y0), pim)
        # 标签
        ty = y0 + ch + 6
        d.text((x0 + 2, ty), s["name"], font=f_name, fill="#9fe8f5")
        tdef = TYPE_BY_KEY[s["type"]]
        sub = f'{tdef["name"]}  #{tdef["id"]}  {s["type"]}'
        h_str = f'  H={s.get("elevation", 0)}px' if s.get("elevation") else ""
        d.text((x0 + 2, ty + 20), sub + h_str, font=f_small, fill=(96, 150, 165))
    img.save(os.path.join(BUILD, "terrain_atlas_labeled.png"))


def blit_sprite_map(map_rows, grid, scale=3, bg="#040c12", pad=64):
    """map_rows: list[list[str]] 每格为精灵名；返回 RGB Image。"""
    lut = {s["name"]: s["canvas"] for s in grid}
    rows = len(map_rows)
    cols = len(map_rows[0])
    w = (cols + rows) * (W // 2) + pad * 2
    h = (cols + rows) * (H // 2) + CELL_H * 2 + pad * 2
    canvas = Image.new("RGB", (w, h), bg)
    # 排序绘制：按 col+row 递增
    order = sorted(((c, r) for r in range(rows) for c in range(cols)), key=lambda t: (t[0] + t[1], t[1]))
    ox = pad + (rows - 1) * (W // 2) + 40
    oy = pad + 96
    for c, r in order:
        name = map_rows[r][c]
        if not name:
            continue
        spr = lut[name]
        x = ox + (c - r) * (W // 2)
        y = oy + (c + r) * (H // 2) - DY0
        pim = Image.fromarray(spr, "RGBA")
        canvas.paste(pim, (x, y), pim)
    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.NEAREST)
    return canvas


def sample_map():
    """16×12 的手工示例地图，用于验证拼接/遮挡/道路 16 向。"""
    R, Cc = 12, 16
    m = [["grass_a"] * Cc for _ in range(R)]
    # 变化草皮
    for r in range(R):
        for c in range(Cc):
            if (c * 7 + r * 5) % 3 == 0:
                m[r][c] = "grass_b"
    # 湖
    for (c, r) in [(2, 3), (2, 4), (3, 4), (3, 5), (4, 5)]:
        m[r][c] = "water_0"
    # 沙滩环
    for (c, r) in [(1, 3), (1, 4), (2, 5), (3, 6), (4, 6), (5, 5), (4, 4), (2, 2)]:
        m[r][c] = "sand_a"
    m[5][1] = "sand_b"
    # 岩石 / 泥土
    for (c, r) in [(7, 2), (8, 2), (7, 3)]:
        m[r][c] = "rock_a"
    m[3][8] = "rock_b"
    for (c, r) in [(10, 7), (11, 7), (10, 8), (11, 8), (12, 8)]:
        m[r][c] = "dirt_a"
    m[8][12] = "dirt_b"
    # 山
    for (c, r) in [(12, 2), (13, 2), (11, 3), (12, 3), (13, 3), (12, 4)]:
        m[r][c] = "mountain_a"
    m[2][13] = "mountain_b"
    # 森林
    for (c, r) in [(5, 8), (6, 8), (5, 9), (6, 9), (7, 9)]:
        m[r][c] = "forest_a"
    m[9][6] = "forest_b"
    m[8][8] = "forest_b"
    # 道路（自动拼接）
    road_cells = {}
    # 横向主路 r=5, c=0..15
    for c in range(0, 16):
        road_cells[(c, 5)] = True
    # 竖向支路 c=8, r=5..11
    for r in range(5, 12):
        road_cells[(8, r)] = True
    # 竖向支路 c=12, r=1..5
    for r in range(1, 6):
        road_cells[(12, r)] = True
    # 横向支路 r=9, c=8..13
    for c in range(8, 14):
        road_cells[(c, 9)] = True
    road_cells[(13, 8)] = True  # 一条向上尽头
    for (c, r) in road_cells:
        mask = 0
        if (c, r - 1) in road_cells: mask |= 1
        if (c + 1, r) in road_cells: mask |= 2
        if (c, r + 1) in road_cells: mask |= 4
        if (c - 1, r) in road_cells: mask |= 8
        m[r][c] = f"road_{mask}"
    return m


def export_map_preview(grid):
    m = sample_map()
    img = blit_sprite_map(m, grid, scale=3)
    img.save(os.path.join(BUILD, "terrain_map_preview.png"))
    # 2× 版（按真实屏幕逻辑分辨率：每格 64×32）
    img1 = blit_sprite_map(m, grid, scale=1)
    img1 = img1.resize((img1.width * 2, img1.height * 2), Image.NEAREST)
    img1.save(os.path.join(BUILD, "terrain_map_preview_2x.png"))


def main():
    grid = layout()
    big = export_atlas(grid)
    meta = export_json(grid, big)
    export_labeled(grid)
    export_map_preview(grid)
    print("atlas:", big.shape, "sprites:", len(grid), "mountain world h:", MTN_WORLD_H)
    print("written to", BUILD)


if __name__ == "__main__":
    main()