#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TACTICAL GRID — 程序化地形精灵图集生成器 v4
================================================
模型：地形 = 材质(GRASS/DIRT/ROCK/SAND/SNOW/WATER/ROAD) × 高度等级(0..5) + 坡(slope) + 覆雪(cover) + 地块积水状态(pond)。
  · 附加状态都是地形格的状态（不改材质/等级/坡/几何，只换精灵；同一 InstancedMesh，不新增图层 / draw call；二者互斥）
      - 覆雪 cover=1：snowcover_<MAT>_f<fringe> / snowcover_<MAT>_h<L>：GRASS/DIRT/ROCK；轮廓/fringe/峭壁与 base 完全一致，
        顶面为迎风偏置的斑块状积雪（SNOW 调色板 + 抖动软边），柱体峭壁顶缘加雪檐/结霜唇（15+12=27 个）
      - 地块积水状态 pond=1..3：pond_<MAT>_s<state>_f<fringe>：GRASS/DIRT/SAND，仅 LV0 平地非坡（36 个）
          s1 潮湿（浸湿压暗 + 湿泥斑 + 零星水光，仍见原地表）
          s2 浅积水（菱形内 1–3 个连通浅水洼约 55%–70% 面积，半透明薄水层 + 湿边 + 天空反光/高光）
          s3 积水/淹没（水面铺满约 90%–97%，只留湿润岸沿/材质唇边；水色比湖 WATER 略浅略浑并带材质色相）
      - 覆雪物件（6）：pine_snow_s/m/l、bush_snow_a、boulder_snow_a/b（顶部积雪）
  · 高度 0：平铺菱形；N/W 邻格（画在身后）与本格不同时，向身后溢出一圈不规则“自然搭接”边缘（fringe）
  · 高度 1..5：台地柱体 —— 抬升的顶面菱形 + 朝前的两面峭壁（SE 暗面 / SW 亮面），层高 16 逻辑 px（0.4082 世界单位）
  · 坡 slope_<MAT>_<dir>_b<L>：GRASS / ROCK / SNOW 三种材质 × 4 方向(N/E/S/W) × 低边等级 L=0..4；
    斜顶面（同一周期俯视纹理仿射映射 + tint(L)..tint(L+1) 明度插值）+ 自带从地面画满的 SE/SW 峭壁
  · 树木 / 灌木 / 巨石是独立“物件层”(OBJECTS)，不烘进地形格；每个物件 128×288，锚点在脚下菱形中心
  · 新增材质 SNOW（雪）：flat f0..f3 + 柱体 h1..h5 + 坡（GRASS/ROCK/SNOW 出坡）
投影：ISO 2:1（与 tactical_grid 的 three.js OrthographicCamera pitch=30° yaw=45° 一致）
逻辑菱形 64×32；逻辑单元格 64×144（菱形贴底 DY0=112，锚点 32,128）；2× 最近邻导出 → 单格 128×288
图集 8 列自动排行：206 个精灵（v3 137 + 覆雪 27 + 积水状态 36 + 覆雪物件 6）→ 8 列 × 26 行 = 1024 × 7488 px（末 2 格空）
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
W, H = 64, 32
CELL_W, CELL_H = 64, 144
DY0 = CELL_H - H          # 112：脚下菱形贴底（逻辑 px），其上方留给抬升顶面/峭壁/树冠
CX, CY = 32, 128          # 锚点：脚下菱形中心（逻辑 px；atlas 2× = 64, 256）
SCALE = 2
COLS, ROWS = 8, 26        # 206 精灵按 8 列自动排行 → 26 行（末 2 格空）
MAX_LEVEL = 5
LIFT_PER_LEVEL = 16       # 每级高度在屏幕上抬升 16 逻辑 px（= 0.4082 世界单位）；LV5 抬升 80 逻辑 px = 2.041 世界单位
# 高度明度：抬高后的顶面按等级略微提亮，俯视时高度级一眼可辨（6 级：LV0..LV5）
HEIGHT_TINT = {0: 1.0, 1: 1.05, 2: 1.10, 3: 1.15, 4: 1.20, 5: 1.26}
HEIGHT_STEP_WORLD = round(LIFT_PER_LEVEL * (math.sqrt(2) / 64) / math.cos(math.radians(30)), 4)  # 0.4082
SLOPE_MATS = ["GRASS", "ROCK", "SNOW"]   # 出坡的材质
SLOPE_DIRS = ["N", "E", "S", "W"]        # 坡的抬升方向（邻格中心偏移：N(+32,-16) E(+32,+16) S(-32,+16) W(-32,-16) 逻辑 px）
SLOPE_BASE_LEVELS = list(range(0, MAX_LEVEL))   # 低边等级 L=0..4（坡面从 L 升到 L+1）
# v4：覆雪 cover（0 无 / 1 覆雪）与 地块积水状态 pond（0 干 / 1 潮湿 / 2 浅积水 / 3 积水）
COVER_SNOW_MATS = ["GRASS", "DIRT", "ROCK"]     # 可覆雪材质（雪地 SNOW 已是雪，不再覆雪）
POND_MATS = ["GRASS", "DIRT", "SAND"]           # 可积水材质（仅 LV0 平地）；WATER/ROAD/ROCK/SNOW/VOID/坡不可有积水
POND_STATES = [1, 2, 3]                          # 1 潮湿 / 2 浅积水 / 3 积水（淹没）
SNOW_OBJ = ["#8fa6c0", "#a9bfd6", "#c4d7e8", "#dde9f5", "#f4f9fd"]   # 覆雪物件的雪色（暗→亮）
SNOWCOVER_EDGE = 0.15                            # 雪斑边缘抖动带宽（软边）
BASE_OBJECTS = ["pine_s", "pine_m", "pine_l", "oak_a", "oak_b", "oak_s", "bush_a", "bush_b",
                "boulder_a", "boulder_b", "pebbles"]
SNOW_OBJECTS = [("pine_snow_s", "pine_s"), ("pine_snow_m", "pine_m"), ("pine_snow_l", "pine_l"),
                ("bush_snow_a", "bush_a"), ("boulder_snow_a", "boulder_a"), ("boulder_snow_b", "boulder_b")]

_ay, _ax = np.mgrid[0:H, 0:W]
_adx = _ax + 0.5 - W / 2
_ady = _ay + 0.5 - H / 2
DIAMOND = (np.abs(_adx) / (W / 2) + np.abs(_ady) / (H / 2)) < 1.0
_U = (((_adx / (W / 2)) + (_ady / (H / 2))) / 2 + 0.5) * W
_V = (((_ady / (H / 2)) - (_adx / (W / 2))) / 2 + 0.5) * W
SU = np.clip(_U.astype(int), 0, W - 1)
SV = np.clip(_V.astype(int), 0, W - 1)

# 全单元格（相对锚点）的俯视采样坐标，周期 64：供“溢出搭接”像素连续续采样
_yy, _xx = np.mgrid[0:CELL_H, 0:CELL_W]
_fdx = _xx + 0.5 - CX
_fdy = _yy + 0.5 - CY
FU = np.mod((((_fdx / (W / 2)) + (_fdy / (H / 2))) / 2 + 0.5) * W, W).astype(int) % 64
FV = np.mod((((_fdy / (H / 2)) - (_fdx / (W / 2))) / 2 + 0.5) * W, W).astype(int) % 64
FXC = _xx + 0.5 - CX
FYC = _yy + 0.5 - CY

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


def warp(topdown, canvas=None, dy=DY0, cx=CX):
    """把 64×64 周期俯视图采样进指定中心/行偏移的菱形区域。"""
    if canvas is None:
        canvas = new_canvas()
    sub = np.asarray(topdown)[SV, SU]
    region = canvas[dy:dy + H, cx - 32:cx + 32]
    region[DIAMOND, :3] = np.clip(sub[DIAMOND], 0, 255).astype(np.uint8)
    region[DIAMOND, 3] = 255
    return canvas


def pnoise(seed, cells, size=64):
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
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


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


def mix(c1, c2, t):
    a = np.array(c1, float); b = np.array(c2, float)
    return tuple(int(v) for v in (a * (1 - t) + b * t))


# ----------------------------------------------------------------------------
# 材质调色板与俯视纹理（周期 64 → 无缝）
# ----------------------------------------------------------------------------
GRASS = ["#2b4a33", "#3a6340", "#48764a", "#588a55", "#6f9f63"]
SAND = ["#8b7850", "#a5905e", "#bda76f", "#d2bd86", "#e2cf9c"]
DIRT = ["#46372a", "#5a4734", "#705a43", "#887055", "#9f8668"]
ROCKG = ["#353940", "#484d55", "#5c626b", "#747b85", "#9198a2"]
SNOWG = ["#8fa3ba", "#a9bccf", "#c1d2e2", "#d8e5f1", "#edf5fb"]
WATER = ["#0f334b", "#164560", "#1e5573", "#286a89", "#3a849f", "#63aec0", "#9ed7de"]


def grass_td(seed=101):
    # 高频占比较多：降低大色块对比，平铺时周期性重复感更弱
    v = fbm([seed, seed + 1, seed + 2], [(8, 0.30), (16, 0.40), (32, 0.30)])
    return ramp(v, GRASS[:4], [0.37, 0.66, 0.86])


def sand_td(seed=211):
    base = fbm([seed, seed + 1, seed + 2], [(4, 0.40), (8, 0.35), (16, 0.25)])
    cols = ramp(base, SAND[:4], [0.34, 0.66, 0.86]).astype(np.int16)
    phase = pnoise(seed + 5, 4)
    xx = np.arange(64)[None, :]
    yy = np.arange(64)[:, None]
    band = np.sin(2 * np.pi * ((xx + yy) / 8.0 + phase * 1.15))
    hi = band > 0.55
    lo = band < -0.62
    cols[hi] = (cols[hi] * 0.68 + np.array(C(SAND[4])) * 0.32).astype(np.int16)
    cols[lo] = (cols[lo] * 0.74 + np.array(C(SAND[0])) * 0.26).astype(np.int16)
    return cols.astype(np.uint8)


def dirt_td(seed=231):
    v = fbm([seed, seed + 1, seed + 4], [(4, 0.45), (8, 0.35), (16, 0.2)])
    cols = ramp(v, DIRT[:4], [0.32, 0.62, 0.86]).astype(np.int16)
    clod = pnoise(seed + 9, 16) > 0.74
    cols[clod] = (cols[clod] * 0.7 + np.array(C(DIRT[0])) * 0.3).astype(np.int16)
    return cols.astype(np.uint8)


def rock_td(seed=251):
    v = fbm([seed, seed + 1, seed + 3], [(4, 0.4), (8, 0.35), (16, 0.25)])
    cols = ramp(v, ROCKG[:4], [0.33, 0.66, 0.87]).astype(np.int16)
    c = pnoise(seed + 21, 4)
    crack = np.abs(c - 0.5) < 0.022
    cols[crack] = (cols[crack] * 0.45 + np.array(C(ROCKG[0])) * 0.55).astype(np.int16)
    edge_hi = (c > 0.5) & (np.roll(crack, 1, axis=0) | np.roll(crack, 1, axis=1))
    cols[edge_hi] = (cols[edge_hi] * 0.5 + np.array(C(ROCKG[4])) * 0.5).astype(np.int16)
    return cols.astype(np.uint8)


def snow_td(seed=271):
    """雪地俯视纹理：浅雪白 + 蓝灰阴影的颗粒/微起伏（周期 64 无缝）。"""
    base = fbm([seed, seed + 1, seed + 2], [(4, 0.45), (8, 0.30), (16, 0.25)])
    cols = ramp(base, SNOWG[:4], [0.34, 0.64, 0.86]).astype(np.int16)
    # 蓝灰阴影洼地（低频起伏 + 风蚀纹）
    drift = fbm([seed + 11, seed + 12], [(3, 0.55), (6, 0.45)])
    shade = drift < 0.40
    cols[shade] = (cols[shade] * 0.62 + np.array(C("#93a8c1")) * 0.38).astype(np.int16)
    # 细颗粒（高频亮点 / 暗点）
    grain = pnoise(seed + 21, 32)
    hi = grain > 0.86
    lo = grain < 0.14
    cols[hi] = (cols[hi] * 0.45 + np.array(C("#f8fcff")) * 0.55).astype(np.int16)
    cols[lo] = (cols[lo] * 0.72 + np.array(C(SNOWG[0])) * 0.28).astype(np.int16)
    # 稀疏冰晶亮点
    spark = (pnoise(seed + 33, 16) > 0.90) & (grain > 0.55)
    cols[spark] = np.array(C("#ffffff"))
    return cols.astype(np.uint8)


# 材质定义（顺序即 demo 中的 material id）
MATERIALS = [
    {"key": "VOID",   "id": 0, "name": "虚空", "color": "#14161b", "walkable": True,  "td": None},
    {"key": "GRASS",  "id": 1, "name": "草地", "color": "#3a7d44", "walkable": True,  "td": grass_td(101)},
    {"key": "WATER",  "id": 2, "name": "水域", "color": "#2b5d8a", "walkable": False, "td": None},
    {"key": "ROCK",   "id": 3, "name": "岩石", "color": "#5a6068", "walkable": True,  "td": rock_td(251)},
    {"key": "ROAD",   "id": 4, "name": "道路", "color": "#4a4a52", "walkable": True,  "td": None},
    {"key": "SAND",   "id": 5, "name": "沙地", "color": "#b09a68", "walkable": True,  "td": sand_td(211)},
    {"key": "DIRT",   "id": 6, "name": "泥土", "color": "#6b563f", "walkable": True,  "td": dirt_td(231)},
    {"key": "SNOW",   "id": 7, "name": "雪地", "color": "#d7e3ef", "walkable": True,  "td": snow_td(271)},
]
MAT_BY_KEY = {m["key"]: m for m in MATERIALS}
STRATA_MATS = ["GRASS", "DIRT", "ROCK", "SAND", "SNOW"]   # 参与 地形=材质×高度 的五种可抬升材质

# 峭壁配色（由亮到暗的可抬升地层，按材质）与顶缘“草唇/砂唇/岩唇/雪檐”色
WALL_PAL = {
    "GRASS": ["#241c14", "#33281d", "#443527", "#544230", "#65503a"],
    "DIRT":  ["#221b14", "#30261c", "#413325", "#51402e", "#604c38"],
    "ROCK":  ["#1f2328", "#2b3037", "#383e47", "#464d57", "#555d69"],
    "SAND":  ["#6b5c3a", "#817049", "#95815a", "#a99266", "#bda578"],
    # 压实雪 / 冰壁：蓝灰分层（暗→亮）
    "SNOW":  ["#3c4d63", "#4c6079", "#5e758f", "#738ba5", "#8aa2bc"],
}
LIP_PAL = {
    "GRASS": ["#1f3b25", "#2a4f2e", "#356037", "#427240", "#528650"],
    "DIRT":  ["#3a2d20", "#4a3929", "#5b4633", "#6b543e", "#7c644b"],
    "ROCK":  ["#545b66", "#646c78", "#757e8b", "#868f9c", "#98a1ae"],
    "SAND":  ["#a08a5c", "#b29b6a", "#c3ab79", "#d0b988", "#dcc898"],
    # 雪檐唇：亮白蓝
    "SNOW":  ["#b6c8da", "#cbdbea", "#dfeaf4", "#eef5fb", "#f9fcff"],
}
LIP_DEPTH = {"GRASS": 4, "DIRT": 2, "ROCK": 2, "SAND": 2, "SNOW": 3}


def make_void(seed=5):
    cv = new_canvas()
    cols = ramp(fbm([seed, seed + 1], [(4, 0.6), (8, 0.4)]), ["#0f1116", "#14171d", "#191d24", "#1e222a"], [0.34, 0.66, 0.88])
    warp(cols, cv)
    return cv


# ----------------------------------------------------------------------------
# 平铺材质（高度 0）+ 自然搭接边缘（fringe）
#   fringeMask: bit0 = N 邻（身后右上）不同 → 沿 NE 上右边缘向外溢出
#               bit1 = W 邻（身后左上）不同 → 沿 NW 上左边缘向外溢出
# ----------------------------------------------------------------------------
def _vn1d(s, g):
    n = len(g)
    t = (s % 1.0) * n
    i0 = np.floor(t).astype(int) % n
    i1 = (i0 + 1) % n
    f = t - np.floor(t)
    f = f * f * (3 - 2 * f)
    return g[i0] * (1 - f) + g[i1] * f


def _fringe_amp(mat, s):
    """沿边缘参数 s∈[0,1] 的溢出宽度（px）。"""
    rng = np.random.default_rng({"GRASS": 11, "SAND": 22, "DIRT": 33, "ROCK": 44, "SNOW": 55}[mat])
    g1 = rng.random(6)
    g2 = rng.random(23)
    p1 = _vn1d(s, g1)
    p2 = _vn1d(s, g2)
    if mat == "GRASS":
        return 1.1 + 4.0 * p1 + 2.9 * np.maximum(0.0, p2 - 0.30)
    if mat == "SAND":
        return 0.8 + 3.2 * p1 + 1.6 * np.maximum(0.0, p2 - 0.40)
    if mat == "DIRT":
        return 0.8 + 3.6 * p1 + 1.4 * np.maximum(0.0, p2 - 0.42)
    if mat == "SNOW":
        return 1.0 + 3.4 * p1 + 2.0 * np.maximum(0.0, p2 - 0.38)
    return 0.8 + 3.2 * p1 + 1.8 * np.maximum(0.0, p2 - 0.45)   # ROCK


def make_flat(mat, fmask):
    cv = new_canvas()
    td = MAT_BY_KEY[mat]["td"]
    warp(td, cv)
    if fmask == 0:
        return cv
    region = np.zeros((CELL_H, CELL_W), bool)
    dx, dy = FXC, FYC
    for bit, kind in ((1, "N"), (2, "W")):
        if not (fmask & bit):
            continue
        if kind == "N":   # NE 边：从 top(0,-16) 到 right(32,0)，线 x-2y-32=0
            d_out = (dx - 2 * dy - 32) / math.sqrt(5)
            s = (dx * 32 + (dy + 16) * 16) / 1280.0
            c_s = (-0.0, -16.0)
            c_e = (32.0, 0.0)
        else:             # NW 边：从 left(-32,0) 到 top(0,-16)，线 x+2y+32=0
            d_out = -(dx + 2 * dy + 32) / math.sqrt(5)
            s = ((dx + 32) * 32 + dy * (-16)) / 1280.0
            c_s = (-32.0, 0.0)
            c_e = (0.0, -16.0)
        scl = np.clip(s, 0.0, 1.0)
        amp = _fringe_amp(mat, scl)
        dist_s = np.hypot(dx - c_s[0], dy - c_s[1])
        dist_e = np.hypot(dx - c_e[0], dy - c_e[1])
        inside_s = (s >= 0) & (s <= 1)
        m_in = inside_s & (d_out > 0) & (d_out <= amp)
        m_cap = (~inside_s) & (d_out > 0) & ((s < 0) & (dist_s <= amp * 0.55) | (s > 1) & (dist_e <= amp * 0.55))
        region |= m_in | m_cap
    region &= ~CELL_MASK            # 只画在自身菱形之外（身后邻格区域）
    region &= (_yy >= 1) & (_yy < CELL_H - 1) & (_xx >= 1) & (_xx < CELL_W - 1)
    rgb = td[FV, FU]
    cv[region, :3] = rgb[region]
    cv[region, 3] = 255
    # 溢出边缘 1px 压暗描边（只与透明相邻的一侧）
    opaque = cv[..., 3] > 0
    op_pad = np.pad(opaque, 1, constant_values=False)
    near_t = (~op_pad[:-2, 1:-1]) | (~op_pad[2:, 1:-1]) | (~op_pad[1:-1, :-2]) | (~op_pad[1:-1, 2:])
    outline = region & near_t
    cv[outline, :3] = (cv[outline, :3].astype(np.float32) * 0.78).astype(np.uint8)
    return cv


# ----------------------------------------------------------------------------
# v4 覆盖层 A：覆雪 snowcover_<MAT>_f<fringe> / snowcover_<MAT>_h<L>（GRASS / DIRT / ROCK）
#   轮廓 / fringe / 峭壁与 base 材质完全一致，只是顶面覆盖不规则斑块积雪：
#   · 雪斑场 = 周期 fBm 噪声 + 迎风偏置（N/W 后缘 u,v 小 → 更密，S 前缘更稀），与 SNOW 俯视纹理同坐标同周期
#   · 斑块边缘用高频抖动过渡（软边）；雪斑外沿偏冷提亮，非雪侧受雪投影压暗（冷调）
#   · 柱体峭壁保留基材质，仅顶缘一段换成雪檐（前缘有雪处厚）/ 结霜唇（无雪处薄）；SE 暗面 shade 0.74 不变
# ----------------------------------------------------------------------------
_SNOW_FIELDS = {}


def _snow_field(seed, w_noise=0.60, w_back=0.40, thr=0.0):
    """64×64 周期雪斑场（缓存）。返回 (score − thr, dither)。
    score = w_noise*(2n−1) + w_back*bias(u,v)；bias 在后角 (u,v)→0 最大 → 迎风 N/W 后缘更密、前缘更稀。"""
    key = (seed, w_noise, w_back, thr)
    if key in _SNOW_FIELDS:
        return _SNOW_FIELDS[key]
    n = fbm([seed, seed + 1, seed + 2], [(4, 0.46), (8, 0.36), (16, 0.18)])   # v4: 低高频权重 → 雪面连片、少麻点
    ii = np.arange(64)
    u = (ii[None, :] + 0.5) / 64.0
    v = (ii[:, None] + 0.5) / 64.0
    t = np.clip((u + v) / 2.0, 0.0, 1.0)          # 0 = 后角(N) .. 1 = 前角(S)
    back = 1.0 - t
    side = 1.0 - 2.0 * np.minimum(u, v)           # 靠 NE/NW 两条后边 = 1，前角 = −1
    bias = 1.25 * back + 0.25 * side - 0.40
    score = w_noise * (n - 0.5) * 2.0 + w_back * bias - thr
    dith = pnoise(seed + 41, 32)
    _SNOW_FIELDS[key] = (score, dith)
    return _SNOW_FIELDS[key]


def _snow_mask(score, dith, valid):
    """score > 0 的像素为雪；0..SNOWCOVER_EDGE 之间按 dither 抖动 → 自然软边。"""
    e = SNOWCOVER_EDGE
    return valid & (score > 0.0) & ((score >= e) | (dith < score / e))


def _shift(m, dy, dx):
    """out[y, x] = m[y + dy, x + dx]（越界补 False）。dy=-1 取上方邻格，dy=+1 取下方邻格。"""
    out = np.zeros_like(m)
    h, w = m.shape[:2]
    ys = slice(max(dy, 0), h + min(dy, 0)); yd = slice(max(-dy, 0), h + min(-dy, 0))
    xs = slice(max(dx, 0), w + min(dx, 0)); xd = slice(max(-dx, 0), w + min(-dx, 0))
    out[yd, xd] = m[ys, xs]
    return out


def _snow_edge_fx(rgb, smask, valid):
    """就地修改 float rgb (h,w,3)：雪斑边缘偏冷提亮；非雪侧受雪投影压暗（冷调）。valid = 参与区域（不透明区/顶面）。"""
    up = _shift(smask, -1, 0); dn = _shift(smask, 1, 0); lf = _shift(smask, 0, -1); rt = _shift(smask, 0, 1)
    edge = valid & smask & ~(up & dn & lf & rt)
    rgb[edge] = np.clip(rgb[edge] * 1.03 + np.array([6.0, 8.0, 10.0]), 0, 255)
    cast = valid & ~smask & up                       # 雪斑正下方（朝相机前缘）→ 冷调投影
    rgb[cast] = rgb[cast] * np.array([0.72, 0.76, 0.82])
    near = valid & ~smask & (lf | rt | dn) & ~cast   # 侧 / 上方一圈轻微压暗
    rgb[near] = rgb[near] * 0.90


def make_snowcover_flat(mat, fmask):
    """覆雪平地：轮廓/fringe 与 make_flat(mat, fmask) 完全一致（同一张底图），菱形 + fringe 溢出区叠加斑块积雪。"""
    assert mat in COVER_SNOW_MATS and fmask in (0, 1, 2, 3)
    cv = make_flat(mat, fmask)
    opaque = cv[..., 3] > 0
    seed = 5100 + 97 * COVER_SNOW_MATS.index(mat) + 13 * fmask
    score, dith = _snow_field(seed, w_noise=0.58, w_back=0.42, thr=-0.07)   # v4: 雪盖为主（约 3/4），基底主要从前缘/背阴露出
    row = slice(DY0, DY0 + H)
    std = np.zeros((CELL_H, CELL_W), np.float32)
    dtd = np.zeros((CELL_H, CELL_W), np.float32)
    std[row][DIAMOND] = score[SV, SU][DIAMOND]
    dtd[row][DIAMOND] = dith[SV, SU][DIAMOND]
    fringe = opaque & ~CELL_MASK
    std[fringe] = score[FV, FU][fringe]
    dtd[fringe] = dith[FV, FU][fringe]
    smask = _snow_mask(std, dtd, opaque)
    td_s = MAT_BY_KEY["SNOW"]["td"]
    srgb = np.zeros((CELL_H, CELL_W, 3), np.float32)
    srgb[row][DIAMOND] = td_s[SV, SU][DIAMOND]
    srgb[fringe] = td_s[FV, FU][fringe]
    rgb = cv[..., :3].astype(np.float32)
    rgb[smask] = np.clip(srgb[smask] * 1.02, 0, 255)
    _snow_edge_fx(rgb, smask, opaque)
    cv[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return cv


# ----------------------------------------------------------------------------
# v4 地块积水状态 pond_<MAT>_s<state>_f<fringe>（GRASS / DIRT / SAND，仅 LV0 平地非坡）
#   地块级“积水状态”维度（不是装饰水洼）：同材质 flat 的轮廓 / fringe 完全一致（同一张底图），水只画在菱形轮廓内
#     s1 潮湿   ：整格地表被浸湿压暗（斑块状湿痕），保留原地表材质，零星湿泥/水光反光，无成片水体
#     s2 浅积水 ：菱形内 1–3 个连通浅水洼（约占菱形 55%–70%），薄水层半透明透出浅底，湿泥湿边、背缘天空反光、高光点
#     s3 积水   ：水面基本铺满整格（约 90%–97%），只留一圈湿润压暗的岸沿/材质唇边；水色比湖 WATER 略浅略浑并带材质色相
# ----------------------------------------------------------------------------
POND_DEEP = "#1d5271"
POND_MID = "#2f7492"
POND_SHAL = "#4f97b2"
POND_SKY = "#a9d8e8"
POND_GLINT = "#eaf7fc"
# 略浑 + 保留材质色相：水色向该色混合（比例）
POND_TINT = {"GRASS": ("#3d8f63", 0.28), "DIRT": ("#7a6a45", 0.36), "SAND": ("#a2b8a2", 0.26)}
POND_STATE_COL = {1: "#cfe9c8", 2: "#7fc6dd", 3: "#4fa8cc"}
POND_STATE_NAME = {1: "damp", 2: "shallow", 3: "flooded"}


def _pond_blobs(a, b, params):
    m = np.zeros(a.shape, bool)
    for (ca, cb, ra, rb, ph1, ph2, wg) in params:
        da = a - ca; db = b - cb
        th = np.arctan2(db, da)
        w = 1.0 + wg * np.sin(3 * th + ph1) + wg * 0.6 * np.sin(5 * th + ph2) + wg * 0.35 * np.sin(2 * th + ph1 * 0.7)
        m |= ((da / (ra * w)) ** 2 + (db / (rb * w)) ** 2) < 1.0
    return m


def _pond_murk(wcol, mat):
    """水色略浑：按材质向 POND_TINT 混合（保留材质色相，能看出水下是草/泥/沙）。"""
    tc, tt = POND_TINT[mat]
    return wcol * (1.0 - tt * 0.55) + np.array(C(tc), np.float32) * (tt * 0.55)


def make_pond(mat, state, fmask):
    assert mat in POND_MATS and state in POND_STATES and fmask in (0, 1, 2, 3), (mat, state, fmask)
    cv = make_flat(mat, fmask)
    seed = 7100 + 131 * POND_MATS.index(mat) + 47 * state + 11 * fmask
    rng = np.random.default_rng(seed)
    rgb = cv[..., :3].astype(np.float32)
    dia = np.zeros((CELL_H, CELL_W), bool); dia[DY0:DY0 + H, :] = DIAMOND
    a = FXC / 32.0; b = FYC / 16.0
    extra = np.abs(a) + np.abs(b)                # < 1 → 菱形内；=1 为菱形边
    yy = np.arange(CELL_H)[:, None] % 64
    xx = np.arange(CELL_W)[None, :] % 64
    nlow = fbm([seed, seed + 1], [(4, 0.55), (8, 0.45)])[yy, xx]     # 湿润度 / 水底起伏
    nmid = fbm([seed + 2, seed + 3], [(8, 0.55), (16, 0.45)])[yy, xx]
    g1 = pnoise(seed + 5, 16)[yy, xx]            # 高光
    g2 = pnoise(seed + 7, 32)[yy, xx]            # 细节抖动
    rp = pnoise(seed + 11, 8)[yy, xx]            # 水色起伏
    c_shal, c_mid, c_deep = (np.array(C(POND_SHAL), np.float32), np.array(C(POND_MID), np.float32),
                             np.array(C(POND_DEEP), np.float32))

    if state == 1:
        # ---------- s1 潮湿：浸湿压暗 + 湿痕斑块 + 零星水光（无成片水体） ----------
        w = np.clip((nlow - 0.28) / 0.44, 0.0, 1.0)
        w = w * w * (3.0 - 2.0 * w)              # 湿润度 0..1（整格含 fringe 连续 → 邻格同场无缝）
        fac = 0.90 - 0.30 * w                    # 越湿越暗（×0.60–0.90）
        cool = np.array([0.955, 0.990, 1.040], np.float32)
        rgb = rgb * fac[..., None] * (1.0 + (cool - 1.0) * w[..., None])
        mud = dia & (nmid > 0.58) & (w > 0.45)   # 更深色的湿泥斑
        rgb[mud] = rgb[mud] * np.array([0.80, 0.82, 0.86], np.float32)
        # 最湿处一层极薄水膜（偏蓝、半透明，仍透出原地表）
        wf = np.clip((w - 0.58) / 0.42, 0.0, 1.0)[..., None] * 0.20
        film_c = c_shal * 0.88 + c_mid * 0.12
        rgb = rgb * (1 - wf) + film_c * wf
        # 零星水光 / 湿泥反光（菱形内）：短条状镜面高光 + 更小的亮点
        sheen = dia & (g1 > 0.885) & (g2 > 0.28) & (w > 0.40)
        rgb[sheen] = rgb[sheen] * 0.32 + np.array(C(POND_SKY), np.float32) * 0.68
        glint = dia & (g1 > 0.955) & (w > 0.28)
        rgb[glint] = rgb[glint] * 0.18 + np.array(C(POND_GLINT), np.float32) * 0.82
    elif state == 2:
        # ---------- s2 浅积水：菱形内 1–3 个连通浅水洼（约 55%–70% 面积），半透明薄水层 ----------
        rl = fbm([seed + 31, seed + 32], [(8, 0.5), (16, 0.5)])[SV, SU]
        rlf = np.zeros((CELL_H, CELL_W), np.float32); rlf[DY0:DY0 + H, :] = rl
        lim = dia & (extra < 0.875 + 0.065 * rlf)     # 水洼不贴边（离菱形边约 1–4 px），边界随噪声起伏 → 无直线裁切
        dia_area = int(dia.sum())
        r1 = rng.random(14)
        target = 0.60 + 0.08 * rng.random()      # 菱形面积的 60%–68%
        wob = 0.14 + 0.06 * rng.random()      # v4: 角向起伏略增 → 水洼轮廓更自然不规则
        nb = 1 if r1[0] < 0.40 else (2 if r1[0] < 0.80 else 3)
        if nb == 1:
            base_params = [(0.02 + 0.08 * (r1[1] - 0.5), 0.02 + 0.08 * (r1[2] - 0.5), 0.56, 0.52,
                            r1[3] * 6.2832, r1[4] * 6.2832, wob)]
        elif nb == 2:
            base_params = [(-0.12 + 0.08 * (r1[1] - 0.5), -0.08 + 0.08 * (r1[2] - 0.5), 0.42, 0.38,
                            r1[3] * 6.2832, r1[4] * 6.2832, wob),
                           (0.34 + 0.06 * (r1[5] - 0.5), 0.26 + 0.06 * (r1[6] - 0.5), 0.26, 0.24,
                            r1[7] * 6.2832, r1[8] * 6.2832, wob * 1.2)]
        else:
            base_params = [(-0.18 + 0.08 * (r1[1] - 0.5), -0.10 + 0.08 * (r1[2] - 0.5), 0.38, 0.34,
                            r1[3] * 6.2832, r1[4] * 6.2832, wob),
                           (0.36 + 0.06 * (r1[5] - 0.5), 0.28 + 0.06 * (r1[6] - 0.5), 0.24, 0.22,
                            r1[7] * 6.2832, r1[8] * 6.2832, wob * 1.2),
                           (-0.36 + 0.06 * (r1[9] - 0.5), 0.30 + 0.06 * (r1[10] - 0.5), 0.18, 0.17,
                            r1[11] * 6.2832, r1[12] * 6.2832, wob * 1.3)]
        target_px = target * dia_area
        scale = 1.0
        P = None
        for _ in range(16):
            ps = [(ca, cb, ra * scale, rb * scale, p1, p2, wg) for (ca, cb, ra, rb, p1, p2, wg) in base_params]
            P = _pond_blobs(a, b, ps) & lim
            cnt = int(P.sum())
            if abs(cnt - target_px) <= 0.010 * dia_area:
                break
            scale *= math.sqrt(target_px / max(cnt, 1))
        P &= dia
        # 1) 湿边：P 向外 3 圈（越远越淡并抖动）
        d1 = _shift(P, 1, 0) | _shift(P, -1, 0) | _shift(P, 0, 1) | _shift(P, 0, -1)
        d2 = _shift(d1, 1, 0) | _shift(d1, -1, 0) | _shift(d1, 0, 1) | _shift(d1, 0, -1)
        d3 = _shift(d2, 1, 0) | _shift(d2, -1, 0) | _shift(d2, 0, 1) | _shift(d2, 0, -1)
        wet1 = dia & ~P & d1
        wet2 = dia & ~P & ~d1 & d2
        wet3 = dia & ~P & ~d1 & ~d2 & d3
        rgb[wet1] = rgb[wet1] * np.array([0.54, 0.60, 0.66], np.float32)
        m2 = wet2 & (g2 < 0.86)
        rgb[m2] = rgb[m2] * np.array([0.70, 0.74, 0.79], np.float32)
        m3 = wet3 & (g2 < 0.55)
        rgb[m3] = rgb[m3] * np.array([0.85, 0.87, 0.90], np.float32)
        # 2) 薄水层：离岸深度（腐蚀层数）→ 岸边更透、中心略深
        depth = np.zeros((CELL_H, CELL_W), np.int32)
        cur = P.copy()
        for k in range(1, 6):
            cur = cur & _shift(cur, 1, 0) & _shift(cur, -1, 0) & _shift(cur, 0, 1) & _shift(cur, 0, -1)
            depth[cur] = k
        d01 = np.clip(depth / 4.0, 0.0, 1.0)
        t1 = np.clip(d01 / 0.5, 0.0, 1.0)[..., None]
        t2 = np.clip((d01 - 0.5) / 0.5, 0.0, 1.0)[..., None]
        wcol = c_shal * (1 - t1) + c_mid * t1
        wcol = wcol * (1 - t2) + c_deep * t2
        wcol = _pond_murk(wcol, mat) * (0.93 + 0.14 * rp[..., None])
        alpha = (0.34 + 0.36 * d01)[..., None]            # 半透明：透出浅底与原地表
        rgb[P] = np.clip((rgb * (1 - alpha) + wcol * alpha)[P], 0, 255)
        # 3) 背缘天空反光带 + 高光点 + 前缘压暗
        out2 = ~(_shift(P, -1, 0) & _shift(P, -2, 0))
        refl = P & out2 & (depth <= 1) & (nlow > 0.30)
        rgb[refl] = rgb[refl] * 0.62 + np.array(C(POND_SKY), np.float32) * 0.38   # v4: 背缘反光柔化，不做连续亮圈
        gl = P & (depth >= 1) & (g1 > 0.90) & (g2 > 0.30)
        rgb[gl] = rgb[gl] * 0.28 + np.array(C(POND_GLINT), np.float32) * 0.72
        front = P & ~_shift(P, 1, 0)
        rgb[front] = rgb[front] * 0.82
    else:
        # ---------- s3 积水（淹没）：水面铺满整格，只留一圈湿润岸沿/材质唇边 ----------
        rf = fbm([seed + 21, seed + 22], [(6, 0.5), (12, 0.5)])
        rf2 = pnoise(seed + 23, 32)[yy, xx]
        rff = np.zeros((CELL_H, CELL_W), np.float32)
        rff[DY0:DY0 + H, :] = rf[SV, SU]                          # 俯视坐标（与相邻格无缝）
        rth = 0.030 + 0.080 * rff + 0.012 * (rf2 - 0.5)          # 岸沿宽（归一化）：约 0.5–5 逻辑 px
        P = dia & ((1.0 - extra) > rth)
        lip = dia & ~P
        rgb[lip] = rgb[lip] * np.array([0.50, 0.54, 0.58], np.float32)          # 湿润压暗的岸沿（仍见原地表材质）
        d1 = _shift(P, 1, 0) | _shift(P, -1, 0) | _shift(P, 0, 1) | _shift(P, 0, -1)
        lip1 = lip & d1
        rgb[lip1] = np.clip(rgb[lip1] * 0.44 + np.array(C(POND_SKY), np.float32) * 0.14, 0, 255)   # 岸沿贴水一圈微亮
        depth = np.zeros((CELL_H, CELL_W), np.int32)
        cur = P.copy()
        for k in range(1, 7):
            cur = cur & _shift(cur, 1, 0) & _shift(cur, -1, 0) & _shift(cur, 0, 1) & _shift(cur, 0, -1)
            depth[cur] = k
        d01 = np.clip(depth / 5.0, 0.0, 1.0)
        t1 = np.clip(d01 / 0.45, 0.0, 1.0)[..., None]
        t2 = np.clip((d01 - 0.45) / 0.55, 0.0, 1.0)[..., None]
        wcol = c_shal * (1 - t1) + c_mid * t1
        wcol = wcol * (1 - t2) + c_deep * t2
        wcol = _pond_murk(wcol, mat) * (1.07 if mat == "DIRT" else 1.0) * (0.92 + 0.14 * rp[..., None]) * (0.97 + 0.08 * (nlow[..., None] - 0.5))   # v4: DIRT 单独提亮 → s3 更符合“略浅略浑”
        alpha = (0.80 + 0.17 * d01)[..., None]            # 基本铺满：仅留 ~4%–20% 基底透出 → 可辨认原地表材质
        rgb[P] = np.clip((rgb * (1 - alpha) + wcol * alpha)[P], 0, 255)
        out2 = ~(_shift(P, -1, 0) & _shift(P, -2, 0))
        refl = P & out2 & (depth <= 1) & (nlow > 0.20)
        rgb[refl] = rgb[refl] * 0.50 + np.array(C(POND_SKY), np.float32) * 0.50
        gl = P & (depth >= 1) & (g1 > 0.905) & (g2 > 0.30)
        rgb[gl] = rgb[gl] * 0.30 + np.array(C(POND_GLINT), np.float32) * 0.70
        front = P & ~_shift(P, 1, 0)
        rgb[front] = rgb[front] * 0.84
    cv[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return cv


# ----------------------------------------------------------------------------
# 抬升台地柱体（高度 level = 1..5）：顶面 + SE/SW 两面峭壁
# ----------------------------------------------------------------------------
_WALLS = {}


def _wall_noise(mat):
    if mat not in _WALLS:
        mi = MAT_BY_KEY[mat]["id"]
        _WALLS[mat] = (pnoise(700 + mi, 8), pnoise(720 + mi, 16), pnoise(740 + mi, 16), pnoise(760 + mi, 32))
    return _WALLS[mat]


def make_column(mat, level, snow=False):
    """抬升台地柱体。snow=True 时生成覆雪版本：顶面斑块积雪（同 make_snowcover_flat 的场），峭壁保留基材质、顶缘换雪檐/结霜唇。"""
    lift = LIFT_PER_LEVEL * level
    cv = new_canvas()
    td = MAT_BY_KEY[mat]["td"]
    warp(td, cv, dy=DY0 - lift)
    wp = [C(c) for c in WALL_PAL[mat]]
    lp = [C(c) for c in LIP_PAL[mat]]
    strata, detail, lipn, fine = _wall_noise(mat)
    lip_d = LIP_DEPTH[mat]
    top_cy = CY - lift
    snow_mask = None
    front_snow = None
    slp = [C(c) for c in LIP_PAL["SNOW"]]
    if snow:
        assert mat in COVER_SNOW_MATS and 1 <= level <= MAX_LEVEL
        seed = 5200 + 97 * COVER_SNOW_MATS.index(mat) + 11 * level
        score, dith = _snow_field(seed, w_noise=0.58, w_back=0.42, thr=-0.10)
        snow_mask = _snow_mask(score[SV, SU], dith[SV, SU], DIAMOND)
        td_s = MAT_BY_KEY["SNOW"]["td"]
        ty0 = DY0 - lift
        rgb = cv[ty0:ty0 + H, :, :3].astype(np.float32)
        srgb = td_s[SV, SU].astype(np.float32) * 1.02
        rgb[snow_mask] = np.clip(srgb[snow_mask], 0, 255)
        _snow_edge_fx(rgb, snow_mask, DIAMOND)
        cv[ty0:ty0 + H, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        # 每列顶面前缘（靠相机一侧）是否有雪 → 峭壁顶上画厚雪檐 / 薄结霜唇
        front_snow = np.zeros(CELL_W, bool)
        for x in range(CELL_W):
            xc = x + 0.5
            y_edge = ((CY + 16 - lift) - (xc - 32) * 0.5) if xc >= 32 else ((CY - lift) + xc * 0.5)
            dl = int(math.ceil(y_edge - ty0 - 0.5)) - 1
            a0 = max(0, dl - 2)
            front_snow[x] = bool(snow_mask[a0:dl + 1, x].sum() >= 2) if dl >= a0 else False

    # 顶面靠前两条边内侧压一圈暗边（唇部厚度感）
    top = cv[DY0 - lift:DY0 - lift + H]
    for y in range(DY0 - lift, DY0 - lift + H):
        for x in range(CELL_W):
            if not top[y - (DY0 - lift), x, 3]:
                continue
            xc = x + 0.5
            if xc >= 32:
                y_edge = (CY + 16 - lift) - (xc - 32) * 0.5
            else:
                y_edge = (CY - lift) + xc * 0.5
            dist = y_edge - (y + 0.5)
            if 0.0 <= dist < 1.6:
                top[y - (DY0 - lift), x, :3] = (top[y - (DY0 - lift), x, :3] * 0.84).astype(np.uint8)

    for side in ("SE", "SW"):
        shade = 0.74 if side == "SE" else 1.0
        x0, x1 = (32, 64) if side == "SE" else (0, 32)
        xoff = 0 if side == "SE" else 13
        for x in range(x0, x1):
            xc = x + 0.5
            if side == "SE":
                y_top = (CY + 16 - lift) - (xc - 32) * 0.5
            else:
                y_top = (CY - lift) + xc * 0.5
            y_start = int(math.ceil(y_top - 0.5))
            for y in range(y_start, y_start + lift):
                yc = y + 0.5
                d = yc - y_top
                if d < 0 or d >= lift:
                    continue
                if not (0 <= y < CELL_H):
                    continue
                di = int(d) % 64
                xi = (x + xoff) % 64
                s = 0.62 * strata[di, xi] + 0.38 * detail[(di * 3) % 64, (xi * 2) % 64]
                vi = int(s > 0.30) + int(s > 0.52) + int(s > 0.72) + int(s > 0.88)
                col = wp[vi]
                # 顶缘唇（草唇/砂唇/岩唇）：厚度随噪声起伏；覆雪时换成雪檐（前缘有雪 → 厚）/ 结霜唇（无雪 → 薄）
                if snow_mask is not None:
                    lp_use = slp
                    lj = (2.8 + 2.2 * lipn[(di * 2) % 64, xi]) if front_snow[x] else (0.9 + 1.0 * lipn[(di * 2) % 64, xi])
                else:
                    lp_use = lp
                    lj = lip_d + (lipn[(di * 2) % 64, xi] - 0.5) * 2.2 + 0.6
                if d < lj:
                    ls = 0.55 * detail[(di * 2) % 64, (xi + 7) % 64] + 0.45 * fine[di, (xi * 3) % 64]
                    li = int(ls > 0.32) + int(ls > 0.58) + int(ls > 0.80) + int(ls > 0.92)
                    col = lp_use[li]
                    if d >= lj - 1.0:
                        col = mix(col, wp[0], 0.35)
                # 竖向明暗：越靠下越暗（环境遮蔽）
                f = shade * (1.0 - 0.15 * (d / lift))
                if d > lift - 2:
                    f *= 0.84
                # 岩石偶尔露竖裂纹
                if mat == "ROCK" and fine[di, (xi + 21) % 64] < 0.07:
                    f *= 0.80
                cv[y, x, :3] = tuple(int(min(255, c * f)) for c in col)
                cv[y, x, 3] = 255
    # 顶面按高度级提亮（只作用于顶面菱形，不含峭壁）
    if level > 0:
        ty0 = DY0 - lift
        tmask = np.zeros((CELL_H, CELL_W), bool)
        tmask[ty0:ty0 + H, :] = DIAMOND
        tf = HEIGHT_TINT[level]
        cv[tmask, :3] = np.clip(cv[tmask, :3].astype(np.float32) * tf, 0, 255).astype(np.uint8)
    return cv


def make_snowcover_column(mat, level):
    """覆雪柱体 snowcover_<MAT>_h<L>：顶面斑块积雪 + 峭壁顶缘雪檐/结霜唇（墙体其余保留基材质）。"""
    assert mat in COVER_SNOW_MATS and 1 <= level <= MAX_LEVEL
    return make_column(mat, level, snow=True)



# ----------------------------------------------------------------------------
# 坡 slope_<MAT>_<dir>_b<L>（GRASS/ROCK/SNOW × N/E/S/W × L=0..4）
#   坡格数据 lvl=L（低边高度）、slope=dir；坡面从高度 L 线性升到 L+1（每级 16 逻辑 px）
#   几何（相对锚点的屏幕偏移，k=16 逻辑 px）：
#     high_edge: N->(N,E), E->(E,S), S->(S,W), W->(W,N)
#     四角: N=(0,-16-k*(L+highN)) E=(32,0-k*(L+highE)) S=(0,16-k*(L+highS)) W=(-32,0-k*(L+highW))
#   世界坐标下顶面是 qx,qz∈[-0.5,0.5] 的方形，高度 h=L+t（t 为沿抬升方向的线性比例 0..1）：
#     t = 0.5 - qz (N) / 0.5 + qx (E) / 0.5 + qz (S) / 0.5 - qx (W)
#     投影 dx = 32*(qx-qz), dy = 16*(qx+qz) - k*h —— 仿射，逐像素反解 (qx,qz) 取样俯视纹理
#   墙体：SE(x∈[32,64)) 从地面画到 S→E 顶边；SW(x∈[0,32)) 从地面画到 W→S 顶边（自带完整峭壁，
#         低边侧即柱体同高墙，抬升侧补齐楔形/矩形墙）。
# ----------------------------------------------------------------------------
SLOPE_HIGH = {"N": ("N", "E"), "E": ("E", "S"), "S": ("S", "W"), "W": ("W", "N")}
SLOPE_T = {"N": (0.0, -1.0), "E": (1.0, 0.0), "S": (0.0, 1.0), "W": (-1.0, 0.0)}


def slope_corners(dir_, L, k=LIFT_PER_LEVEL):
    """坡顶面四角相对锚点 (CX,CY) 的屏幕偏移 (dx,dy)，逻辑 px。"""
    hi = SLOPE_HIGH[dir_]
    lift = lambda name: k * (L + (1 if name in hi else 0))
    return {
        "N": (0.0, -16.0 - lift("N")),
        "E": (32.0, 0.0 - lift("E")),
        "S": (0.0, 16.0 - lift("S")),
        "W": (-32.0, 0.0 - lift("W")),
    }


def slope_corner_abs(dir_, L, k=LIFT_PER_LEVEL):
    c = slope_corners(dir_, L, k)
    return {name: (CX + dx, CY + dy) for name, (dx, dy) in c.items()}


def make_slope(mat, dir_, L):
    """斜顶面 + 自带完整峭壁的坡精灵。mat ∈ SLOPE_MATS, dir_ ∈ N/E/S/W, L ∈ 0..4。"""
    assert mat in SLOPE_MATS and dir_ in SLOPE_DIRS and 0 <= L < MAX_LEVEL
    k = LIFT_PER_LEVEL
    cv = new_canvas()
    td = MAT_BY_KEY[mat]["td"]
    ax_, az_ = SLOPE_T[dir_]
    # ---- 1) 斜顶面：屏幕 (dx,dy) → 世界 (qx,qz) 的仿射反解 ----
    m11, m12 = 32.0, -32.0
    m21 = 16.0 - k * ax_
    m22 = 16.0 - k * az_
    det = m11 * m22 - m12 * m21
    yy, xx = np.mgrid[0:CELL_H, 0:CELL_W]
    dxs = (xx + 0.5) - CX
    dys = (yy + 0.5) - CY
    dyl = dys + k * (L + 0.5)          # dy 去掉常数项 -k*(L+0.5) 后的线性部分
    qx = (dxs * m22 - m12 * dyl) / det
    qz = (m11 * dyl - m21 * dxs) / det
    eps = 1e-9
    top_mask = (np.abs(qx) <= 0.5 + eps) & (np.abs(qz) <= 0.5 + eps)
    t_top = np.clip(0.5 + ax_ * qx + az_ * qz, 0.0, 1.0)
    ui = np.clip(((qx + 0.5) * W).astype(int), 0, W - 1)
    vi = np.clip(((qz + 0.5) * W).astype(int), 0, W - 1)
    rgb = td[vi, ui].astype(np.float32)
    t0, t1 = HEIGHT_TINT[L], HEIGHT_TINT[L + 1]
    fac = t0 + (t1 - t0) * t_top
    out = np.clip(rgb * fac[..., None], 0, 255).astype(np.uint8)
    cv[top_mask, :3] = out[top_mask]
    cv[top_mask, 3] = 255

    abs_c = slope_corner_abs(dir_, L, k)
    S_abs, E_abs, W_abs = abs_c["S"], abs_c["E"], abs_c["W"]
    # 顶面靠前两条边（S→E、W→S）内侧压一圈暗边（与柱体顶面的“唇部厚度感”一致）
    for y in range(CELL_H):
        for x in range(CELL_W):
            if not top_mask[y, x]:
                continue
            xc = x + 0.5
            if xc >= 32:
                y_edge = S_abs[1] + (E_abs[1] - S_abs[1]) * (xc - 32) / 32.0
            else:
                y_edge = W_abs[1] + (S_abs[1] - W_abs[1]) * xc / 32.0
            dist = y_edge - (y + 0.5)
            if 0.0 <= dist < 1.6:
                cv[y, x, :3] = (cv[y, x, :3].astype(np.float32) * 0.84).astype(np.uint8)

    # ---- 2) 可见峭壁：SE(+x 暗面 0.74) / SW(+z 亮面 1.0)，从地面满高画到斜顶边界 ----
    wp = [C(c) for c in WALL_PAL[mat]]
    lp = [C(c) for c in LIP_PAL[mat]]
    strata, detail, lipn, fine = _wall_noise(mat)
    lip_d = LIP_DEPTH[mat]
    Sx, Sy = S_abs
    Ex, Ey = E_abs
    Wx, Wy = W_abs
    for side in ("SE", "SW"):
        shade = 0.74 if side == "SE" else 1.0
        x0, x1 = (32, 64) if side == "SE" else (0, 32)
        xoff = 0 if side == "SE" else 13
        for x in range(x0, x1):
            xc = x + 0.5
            if side == "SE":
                y_top = Sy + (Ey - Sy) * (xc - 32.0) / 32.0
                y_ground = (CY + 16.0) - (xc - 32.0) * 0.5
            else:
                y_top = Wy + (Sy - Wy) * (xc / 32.0)
                y_ground = CY + xc * 0.5
            hcol = y_ground - y_top
            if hcol <= 0.05:
                continue
            y_start = int(math.ceil(y_top - 0.5))
            y_end = int(math.ceil(y_ground - 0.5))
            for y in range(y_start, y_end):
                yc = y + 0.5
                d = yc - y_top
                if d < 0 or yc >= y_ground or not (0 <= y < CELL_H):
                    continue
                di = int(d) % 64
                xi = (x + xoff) % 64
                s = 0.62 * strata[di, xi] + 0.38 * detail[(di * 3) % 64, (xi * 2) % 64]
                vi = int(s > 0.30) + int(s > 0.52) + int(s > 0.72) + int(s > 0.88)
                col = wp[vi]
                # 顶缘材质唇 / 雪檐唇：厚度随噪声起伏
                lj = lip_d + (lipn[(di * 2) % 64, xi] - 0.5) * 2.2 + 0.6
                if d < lj:
                    ls = 0.55 * detail[(di * 2) % 64, (xi + 7) % 64] + 0.45 * fine[di, (xi * 3) % 64]
                    li = int(ls > 0.32) + int(ls > 0.58) + int(ls > 0.80) + int(ls > 0.92)
                    col = lp[li]
                    if d >= lj - 1.0:
                        col = mix(col, wp[0], 0.35)
                # 竖向明暗：越靠下越暗（环境遮蔽）；底缘 2px 压暗
                f = shade * (1.0 - 0.15 * (d / hcol))
                if d > hcol - 2:
                    f *= 0.84
                if mat == "ROCK" and fine[di, (xi + 21) % 64] < 0.07:
                    f *= 0.80
                cv[y, x, :3] = tuple(int(min(255, c * f)) for c in col)
                cv[y, x, 3] = 255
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
        phase_n = pnoise(seed_base + 7, 4)
        phase = 2 * np.pi * ((xx + yy) / 64.0 * 5.0 + phase_n * 1.25 + f / frames)
        wave = np.sin(phase)
        glint = pnoise(seed_base + 9, 8)
        glint = np.roll(glint, f * 2, axis=1)
        crest = (wave > 0.80) & (glint > 0.42)
        crest2 = (wave > 0.93) & (glint > 0.56)
        cols[crest] = (cols[crest] * 0.35 + np.array(C(WATER[4])) * 0.65).astype(np.int16)
        cols[crest2] = np.array(C(WATER[5]))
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


def make_road(mask, seed=400):
    half = 15
    lo, hi = 32 - half, 32 + half - 1
    sv = fbm([seed, seed + 1, seed + 2], [(4, 0.4), (8, 0.35), (16, 0.25)])
    shoulder = ramp(sv, ROAD_SHOULDER[:4], [0.34, 0.66, 0.87]).astype(np.int16)
    asphalt = np.zeros((64, 64), bool)
    asphalt[lo:hi + 1, lo:hi + 1] = True
    if mask & 1:
        asphalt[0:lo + 1, lo:hi + 1] = True
    if mask & 2:
        asphalt[lo:hi + 1, hi + 1:64] = True
    if mask & 4:
        asphalt[hi + 1:64, lo:hi + 1] = True
    if mask & 8:
        asphalt[lo:hi + 1, 0:lo + 1] = True
    if mask == 0:
        yy, xx = np.mgrid[0:64, 0:64]
        asphalt = ((np.abs(xx + 0.5 - 32) ** 2 + np.abs(yy + 0.5 - 32) ** 2) <= 15.5 ** 2)
    av = fbm([seed + 20, seed + 21], [(8, 0.55), (16, 0.45)])
    acols = ramp(av, ROAD_ASPHALT, [0.36, 0.72, 0.92]).astype(np.int16)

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
    pi = pad_open(inner)
    inner2 = inner & pi[:-2, 1:-1] & pi[2:, 1:-1] & pi[1:-1, :-2] & pi[1:-1, 2:]
    wear = inner & ~inner2
    cols[wear] = (cols[wear] * 0.72 + np.array(C(ROAD_ASPHALT[0])) * 0.28).astype(np.int16)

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
    cols[line] = np.array(C(ROAD_LINE))
    cv = new_canvas()
    warp(cols.astype(np.uint8), cv)
    return cv


# ----------------------------------------------------------------------------
# 物件层（树 / 灌木 / 巨石）：独立建筑式精灵，锚点 = (32,128) 脚下中心（逻辑 px）
# ----------------------------------------------------------------------------
PINE = ["#16301f", "#224430", "#315a3c", "#437248", "#5c8c58"]
LEAF = ["#1c3824", "#2b5331", "#3c6c3c", "#548a4c", "#74a865"]
TRUNK = ["#2e2318", "#493726", "#644c35"]
ROCKC = ["#3a3f47", "#4d535c", "#626973", "#7b828d", "#9aa1ac"]


def stamp_pine(cv, bx, by, height=22, half_w=6, seed=0, snow=False):
    """松树：三层针叶冠。snow=True → 覆雪松（各层针叶上表面覆雪，下摆保留针叶绿）。"""
    rng = np.random.default_rng(seed)
    trunk_h = 4
    canopy_h = height - trunk_h
    top_y = by - height + 1
    for k in range(trunk_h + 1):
        y = by - k
        put(cv, bx, y, C(TRUNK[1]))
        put(cv, bx + 1, y, C(TRUNK[0]))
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
            wcur = max(1, int(round(hw * t)))
            if r == rows - 1 and ti < 2:
                wcur = max(1, int(round(hw * 0.88)))
            for dx in range(-wcur, wcur + 1):
                x = bx + dx
                rel = (dx + wcur) / (2 * wcur) if wcur > 0 else 0.5
                if rel < 0.26:
                    col = PINE[4]
                elif rel < 0.5:
                    col = PINE[3]
                elif rel < 0.76:
                    col = PINE[2]
                else:
                    col = PINE[1]
                if r == rows - 1:
                    col = PINE[0] if rel > 0.45 else PINE[2]
                if col == PINE[3] and rng.random() < 0.10:
                    col = PINE[4]
                if snow:
                    sr = r / max(1, rows - 1)                      # 0 = 本层顶 .. 1 = 本层下摆
                    wave = 0.34 + 0.10 * math.sin(dx * 1.9 + ti * 2.3 + seed) + 0.06 * math.sin(dx * 0.8 + r * 1.3)
                    cap = (sr < wave) or (rel < 0.30 and sr < wave + 0.30 + 0.08 * math.sin(r * 0.9 + dx * 1.1))
                    if r == rows - 1 and ti == 2 and rel > 0.45:
                        cap = False                                # 最下层右侧下摆保留针叶暗边
                    if cap:
                        si = 4 if rel < 0.22 else 3 if rel < 0.52 else 2 if rel < 0.80 else 1
                        if sr > wave - 0.12 and rel > 0.45:
                            si = max(1, si - 1)                    # 雪线过渡：右侧/下缘偏蓝灰
                        col = SNOW_OBJ[si]
                put(cv, x, y, C(col))
    put(cv, bx, top_y, C(SNOW_OBJ[4] if snow else PINE[4]))
    put(cv, bx - 1, top_y + 1, C(SNOW_OBJ[4] if snow else PINE[4]))


def stamp_round_tree(cv, bx, by, radius=6, trunk_h=5, seed=0, snow=False):
    """圆形树冠 / 灌木。snow=True → 覆雪（受光的上半部与树冠顶盖雪，下缘保留叶色 + 零星雪尘）。"""
    rng = np.random.default_rng(seed + 5)
    rsn = np.random.default_rng(seed + 778) if snow else None     # 覆雪判断用独立随机流 → 不改动基材质的 rng 序列
    for k in range(trunk_h + 1):
        y = by - k
        put(cv, bx, y, C(TRUNK[2]))
        put(cv, bx + 1, y, C(TRUNK[0]))
    cy = by - trunk_h - radius + 2
    rx = radius + 0.6
    ry = radius
    for dy in range(-radius - 1, radius + 2):
        for dx in range(-radius - 2, radius + 3):
            ang = math.atan2(dy, dx)
            wob = 1.0 + 0.10 * math.sin(ang * 5 + seed) + 0.06 * math.sin(ang * 3 + seed * 2)
            q = (dx / (rx * wob)) ** 2 + (dy / (ry * wob)) ** 2
            if q > 1.0:
                continue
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
            if snow:
                sl = 0.10 + 0.10 * math.sin(dx * 1.3 + dy * 0.9 + seed) - 0.05 * (dy / radius)
                if l > sl:
                    si = 4 if l > 0.58 else 3 if l > 0.34 else 2
                    col = SNOW_OBJ[si]
                elif l > sl - 0.16 and rsn.random() < 0.45:
                    col = SNOW_OBJ[2]                              # 雪线过渡：抖动雪尘
            put(cv, bx + dx, cy + dy, C(col))


def draw_boulder(cv, bx, by, rx, ry, seed, clip=False, pal=None, snow=False):
    """椭圆巨石：左上受光、右下暗、底部 1px 接触阴影。snow=True → 顶部覆雪（受光上半部盖雪，下缘保留岩色）。"""
    pal = pal or ROCKC
    rng = np.random.default_rng(seed)
    rsn = np.random.default_rng(seed + 777) if snow else None      # 覆雪判断用独立随机流 → 轮廓与基材质逐像素一致
    # 接触阴影
    for dx in range(-rx - 1, rx + 3):
        x, y = bx + dx, by + int(ry * 0.55)
        if 0 <= x < CELL_W and 0 <= y < CELL_H and cv[y, x, 3]:
            cv[y, x, :3] = (cv[y, x, :3] * 0.68).astype(np.uint8)
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            q = (dx / (rx + 0.35)) ** 2 + (dy / (ry + 0.35)) ** 2
            if q > 1.0:
                continue
            if rng.random() < 0.05:
                continue
            l = (-dx * 0.55 - dy * 0.85) / (ry + rx) * 2 + (0.35 - q * 0.35)
            if l > 0.45:
                col = pal[4]
            elif l > 0.12:
                col = pal[3]
            elif l > -0.22:
                col = pal[2]
            elif l > -0.55:
                col = pal[1]
            else:
                col = pal[0]
            if rng.random() < 0.05:
                col = pal[0] if l > 0 else pal[2]
            if snow:
                sl = 0.16 + 0.10 * math.sin(dx * 1.1 + seed) - 0.04 * (dy / max(1, ry))
                rd = rsn.random()
                if l > sl:
                    col = SNOW_OBJ[4 if l > 0.56 else 3 if l > 0.34 else 2]
                elif l > sl - 0.14 and rd < 0.4:
                    col = SNOW_OBJ[2]
            put(cv, bx + dx, by + dy, C(col))


def make_object(name):
    """返回 (canvas, kind)。锚点 (32,128) = 脚下菱形中心。"""
    cv = new_canvas()
    ax, ay = CX, CY
    if name == "pine_s":
        stamp_pine(cv, ax, ay, height=19, half_w=5, seed=11)
        return cv, "tree", "pine"
    if name == "pine_m":
        stamp_pine(cv, ax, ay, height=27, half_w=8, seed=23)
        return cv, "tree", "pine"
    if name == "pine_l":
        stamp_pine(cv, ax, ay, height=36, half_w=10, seed=37)
        return cv, "tree", "pine"
    if name == "oak_a":
        stamp_round_tree(cv, ax, ay, radius=8, trunk_h=6, seed=41)
        return cv, "tree", "oak"
    if name == "oak_b":
        stamp_round_tree(cv, ax, ay, radius=6, trunk_h=5, seed=53)
        return cv, "tree", "oak"
    if name == "oak_s":
        stamp_round_tree(cv, ax, ay, radius=5, trunk_h=4, seed=61)
        return cv, "tree", "oak"
    if name == "bush_a":
        stamp_round_tree(cv, ax, ay + 1, radius=4, trunk_h=1, seed=71)
        return cv, "bush", "bush"
    if name == "bush_b":
        stamp_round_tree(cv, ax - 3, ay + 1, radius=3, trunk_h=1, seed=83)
        stamp_round_tree(cv, ax + 3, ay + 2, radius=3, trunk_h=0, seed=97)
        return cv, "bush", "bush"
    if name == "boulder_a":
        draw_boulder(cv, ax, ay - 1, 8, 5, 101)
        return cv, "rock", "boulder"
    if name == "boulder_b":
        draw_boulder(cv, ax, ay, 5, 3, 103)
        return cv, "rock", "boulder"
    if name == "pebbles":
        draw_boulder(cv, ax - 4, ay, 3, 2, 107)
        draw_boulder(cv, ax + 3, ay + 2, 2, 2, 109)
        draw_boulder(cv, ax + 1, ay - 3, 2, 1, 113)
        return cv, "rock", "pebbles"
    # ---- v4 覆雪物件：与对应原物件同几何/同 seed/同锚点，仅顶部覆雪 ----
    if name == "pine_snow_s":
        stamp_pine(cv, ax, ay, height=19, half_w=5, seed=11, snow=True)
        return cv, "tree", "pine"
    if name == "pine_snow_m":
        stamp_pine(cv, ax, ay, height=27, half_w=8, seed=23, snow=True)
        return cv, "tree", "pine"
    if name == "pine_snow_l":
        stamp_pine(cv, ax, ay, height=36, half_w=10, seed=37, snow=True)
        return cv, "tree", "pine"
    if name == "bush_snow_a":
        stamp_round_tree(cv, ax, ay + 1, radius=4, trunk_h=1, seed=71, snow=True)
        return cv, "bush", "bush"
    if name == "boulder_snow_a":
        draw_boulder(cv, ax, ay - 1, 8, 5, 101, snow=True)
        return cv, "rock", "boulder"
    if name == "boulder_snow_b":
        draw_boulder(cv, ax, ay, 5, 3, 103, snow=True)
        return cv, "rock", "boulder"
    raise KeyError(name)


# ----------------------------------------------------------------------------
# 汇总 / 布局
# ----------------------------------------------------------------------------
def build_sprites():
    sp = {}

    def add(name, cv, **kw):
        d = {"name": name, "canvas": cv}
        d.update(kw)
        sp[name] = d

    add("void", make_void(), layer="terrain", material="VOID", kind="flat", heightLevel=0, elevation=0)
    for mat in STRATA_MATS:
        for fm in range(4):
            add(f"{mat.lower()}_f{fm}", make_flat(mat, fm), layer="terrain", material=mat, kind="flat",
                heightLevel=0, fringeMask=fm, elevation=0)
        for lv in range(1, MAX_LEVEL + 1):
            add(f"{mat.lower()}_h{lv}", make_column(mat, lv), layer="terrain", material=mat, kind="column",
                heightLevel=lv, elevation=LIFT_PER_LEVEL * lv)
    for mat in SLOPE_MATS:
        for dir_ in SLOPE_DIRS:
            for L in SLOPE_BASE_LEVELS:
                add(f"slope_{mat}_{dir_}_b{L}", make_slope(mat, dir_, L), layer="terrain", kind="slope",
                    material=mat, heightLevel=L, baseLevel=L, riseDir=dir_, elevation=LIFT_PER_LEVEL * L)
    for f, cv in enumerate(make_water()):
        add(f"water_{f}", cv, layer="terrain", material="WATER", kind="flat", heightLevel=0, frame=f, elevation=0)
    for mask in range(16):
        conns = [n for bit, n in ((1, "N"), (2, "E"), (4, "S"), (8, "W")) if mask & bit]
        add(f"road_{mask}", make_road(mask), layer="terrain", material="ROAD", kind="flat", heightLevel=0,
            connectMask=mask, connects=conns, elevation=0)
    for name in BASE_OBJECTS:
        cv, kind, cat = make_object(name)
        add(name, cv, layer="object", kind=kind, category=cat, elevation=0)
    # ---- v4 覆盖层 ----
    # 覆雪平地 12：snowcover_<MAT>_f0..f3（GRASS/DIRT/ROCK）
    for mat in COVER_SNOW_MATS:
        k = mat.lower()
        for fm in range(4):
            add(f"snowcover_{k}_f{fm}", make_snowcover_flat(mat, fm), layer="terrain", kind="flat", material=mat,
                cover="snow", heightLevel=0, fringeMask=fm, elevation=0)
    # 覆雪柱体 15：snowcover_<MAT>_h1..h5
    for mat in COVER_SNOW_MATS:
        k = mat.lower()
        for lv in range(1, MAX_LEVEL + 1):
            add(f"snowcover_{k}_h{lv}", make_snowcover_column(mat, lv), layer="terrain", kind="column", material=mat,
                cover="snow", heightLevel=lv, elevation=LIFT_PER_LEVEL * lv)
    # 积水状态 36：pond_<MAT>_s<1..3>_f0..f3（GRASS/DIRT/SAND，仅 LV0 平地非坡；地块级状态而非装饰）
    for mat in POND_MATS:
        k = mat.lower()
        for st in POND_STATES:
            for fm in range(4):
                add(f"pond_{k}_s{st}_f{fm}", make_pond(mat, st, fm), layer="terrain", kind="pond", material=mat,
                    pondState=st, stateName=POND_STATE_NAME[st], heightLevel=0, fringeMask=fm, elevation=0)
    # 覆雪物件 6
    for name, base in SNOW_OBJECTS:
        cv, kind, cat = make_object(name)
        add(name, cv, layer="object", kind=kind, category=cat, elevation=0, snow=True, cover="snow", base=base)
    return sp


def build_layout_names():
    """按逻辑分组生成精灵名序列，8 列自动排行（206 个 → 26 行，末 2 格空）。"""
    names = ["void"]
    for mat in STRATA_MATS:
        names += [f"{mat.lower()}_f{i}" for i in range(4)]
    for mat in STRATA_MATS:
        names += [f"{mat.lower()}_h{lv}" for lv in range(1, MAX_LEVEL + 1)]
    for mat in SLOPE_MATS:
        for dir_ in SLOPE_DIRS:
            for L in SLOPE_BASE_LEVELS:
                names.append(f"slope_{mat}_{dir_}_b{L}")
    names += [f"water_{f}" for f in range(4)]
    names += [f"road_{i}" for i in range(16)]
    names += BASE_OBJECTS
    # v4 覆盖层：覆雪平地 12 → 覆雪柱体 15 → 积水 12 → 覆雪物件 6
    for mat in COVER_SNOW_MATS:
        names += [f"snowcover_{mat.lower()}_f{i}" for i in range(4)]
    for mat in COVER_SNOW_MATS:
        names += [f"snowcover_{mat.lower()}_h{lv}" for lv in range(1, MAX_LEVEL + 1)]
    for mat in POND_MATS:
        for st in POND_STATES:
            names += [f"pond_{mat.lower()}_s{st}_f{i}" for i in range(4)]
    names += [n for n, _ in SNOW_OBJECTS]
    return names


SPRITE_TOTAL = 206          # v4：v3 137 + 覆雪 27 + 积水状态 36 + 覆雪物件 6
LAYOUT_NAMES = build_layout_names()
assert len(LAYOUT_NAMES) == SPRITE_TOTAL, len(LAYOUT_NAMES)
for _i in range(len(LAYOUT_NAMES), COLS * ROWS):
    LAYOUT_NAMES.append(None)
LAYOUT = [LAYOUT_NAMES[r * COLS:(r + 1) * COLS] for r in range(ROWS)]
assert LAYOUT[-1][0] is not None and LAYOUT[-1][6:] == [None] * 2 and len(LAYOUT[-1]) == 8   # 末 2 格空


def layout():
    sp = build_sprites()
    grid = []
    for r, row in enumerate(LAYOUT):
        for c, name in enumerate(row):
            if name is None:
                continue
            assert name in sp, name
            s = dict(sp[name]); s["col"] = c; s["row"] = r
            grid.append(s)
    used = {s["name"] for s in grid}
    assert used == set(sp), (set(sp) - used)
    assert len(grid) == len(sp) == SPRITE_TOTAL and len(LAYOUT) == ROWS == 26
    return grid


def export_atlas(grid):
    atlas = np.zeros((ROWS * CELL_H, COLS * CELL_W, 4), np.uint8)
    for s in grid:
        c, r = s["col"], s["row"]
        atlas[r * CELL_H:(r + 1) * CELL_H, c * CELL_W:(c + 1) * CELL_W] = s["canvas"]
    big = np.repeat(np.repeat(atlas, SCALE, axis=0), SCALE, axis=1)
    Image.fromarray(big, "RGBA").save(os.path.join(BUILD, "terrain_atlas.png"))
    return big


def export_json(grid, big):
    entries = []
    for s in grid:
        c, r = s["col"], s["row"]
        e = {
            "name": s["name"], "layer": s["layer"],
            "col": c, "row": r,
            "x": c * CELL_W * SCALE, "y": r * CELL_H * SCALE,
            "w": CELL_W * SCALE, "h": CELL_H * SCALE,
            "footprint": {"x": c * CELL_W * SCALE, "y": r * CELL_H * SCALE + DY0 * SCALE,
                          "w": W * SCALE, "h": H * SCALE},
            "anchor": {"x": CX * SCALE, "y": CY * SCALE},
            "elevation": s.get("elevation", 0) * SCALE,
        }
        if s["layer"] == "terrain":
            e["material"] = s["material"]
            e["kind"] = s.get("kind", "flat")
            e["heightLevel"] = s.get("heightLevel", 0)
            if "cover" in s:
                e["cover"] = s["cover"]
            if "pondState" in s:
                e["pondState"] = s["pondState"]
                e["stateName"] = POND_STATE_NAME[s["pondState"]]
        if s.get("kind") == "slope":
            e["baseLevel"] = s["baseLevel"]
            e["topLevel"] = s["baseLevel"] + 1
            e["riseDir"] = s["riseDir"]
        if "fringeMask" in s:
            e["fringeMask"] = s["fringeMask"]
            e["fringe"] = [n for bit, n in ((1, "N"), (2, "W")) if s["fringeMask"] & bit]
        if "frame" in s:
            e["frame"] = s["frame"]
        if "connectMask" in s:
            e["connectMask"] = s["connectMask"]; e["connects"] = s["connects"]
        if s["layer"] == "object":
            e["kind"] = s["kind"]; e["category"] = s["category"]
            if s.get("snow"):
                e["snow"] = True; e["cover"] = "snow"; e["base"] = s["base"]
        entries.append(e)

    mats_out = []
    for m in MATERIALS:
        item = {k: m[k] for k in ("key", "id", "name", "color", "walkable")}
        item["elevatable"] = m["key"] in STRATA_MATS
        if m["key"] == "VOID":
            item["sprites"] = {"any": "void"}
        elif m["key"] == "WATER":
            item["sprites"] = {"flat": [f"water_{f}" for f in range(4)]}
            item["frames"] = 4; item["fps"] = 4
        elif m["key"] == "ROAD":
            item["sprites"] = {"flat": [f"road_{i}" for i in range(16)]}
            item["autotile"] = "4-bit connect mask: bit0=N bit1=E bit2=S bit3=W (flat, heightLevel 0 only)"
        else:
            k = m["key"].lower()
            item["sprites"] = {"flat": [f"{k}_f{i}" for i in range(4)]}
            for lv in range(1, MAX_LEVEL + 1):
                item["sprites"][f"h{lv}"] = f"{k}_h{lv}"
            item["flatRule"] = "fringeMask = (N diff ? 1 : 0) | (W diff ? 2 : 0)；N=(col,row-1) 在身后右上，W=(col-1,row) 在身后左上"
            cov = []
            if m["key"] in COVER_SNOW_MATS:
                sc = {"flat": [f"snowcover_{k}_f{i}" for i in range(4)]}
                for lv in range(1, MAX_LEVEL + 1):
                    sc[f"h{lv}"] = f"snowcover_{k}_h{lv}"
                item["sprites"]["snowcover"] = sc
                cov.append("snow")
            if m["key"] in POND_MATS:
                item["sprites"]["pond"] = {f"s{st}": [f"pond_{k}_s{st}_f{i}" for i in range(4)] for st in POND_STATES}
                cov.append("pond")
            item["covers"] = cov
            if m["key"] in SLOPE_MATS:
                item["slopes"] = {
                    "pattern": f"slope_{m['key']}_{{dir}}_b{{L}}",
                    "dirs": SLOPE_DIRS, "baseLevels": SLOPE_BASE_LEVELS,
                    "sprites": {d: [f"slope_{m['key']}_{d}_b{L}" for L in SLOPE_BASE_LEVELS] for d in SLOPE_DIRS},
                }
        item["covers"] = ([] if m["key"] in ("VOID", "WATER", "ROAD") else
                          [c for c in ("snow", "pond")
                           if (c == "snow" and m["key"] in COVER_SNOW_MATS) or (c == "pond" and m["key"] in POND_MATS)])
        mats_out.append(item)

    objs_out = []
    for e in entries:
        if e["layer"] == "object":
            o = {"name": e["name"], "kind": e["kind"], "category": e["category"],
                 "col": e["col"], "row": e["row"], "anchor": e["anchor"], "footprint": e["footprint"]}
            if e.get("snow"):
                o["snow"] = True; o["base"] = e["base"]
            objs_out.append(o)

    meta = {
        "name": "TACTICAL GRID terrain atlas",
        "version": "4.0.0",
        "model": "terrain = material x heightLevel (0..5; column: top face + SE/SW cliff walls) + slope ramps "
                 "(GRASS/ROCK/SNOW, dirs N/E/S/W, baseLevel 0..4) + snow cover state (0 none / 1 snow: "
                 "snowcover_<MAT>_f<fm>|_h<L>) + per-tile pond state (0 dry / 1 damp / 2 shallow / 3 flooded: "
                 "pond_<MAT>_s<state>_f<fm>, LV0 flat GRASS/DIRT/SAND only); same geometry, sprite swapped only; "
                 "SNOW material; trees/bushes/boulders = separate objects layer (+6 snow-capped variants)",
        "image": "terrain_atlas.png",
        "size": {"w": int(big.shape[1]), "h": int(big.shape[0])},
        "columns": COLS, "rows": ROWS, "exportScale": SCALE,
        "spriteCount": len(entries), "emptyCells": COLS * ROWS - len(entries),
        "cell": {"w": CELL_W * SCALE, "h": CELL_H * SCALE, "logicalW": CELL_W, "logicalH": CELL_H},
        "tile": {"w": W * SCALE, "h": H * SCALE, "logicalW": W, "logicalH": H, "ratio": "2:1"},
        "footprintInCell": {"x": 0, "y": DY0 * SCALE, "w": W * SCALE, "h": H * SCALE},
        "anchorInCell": {"x": CX * SCALE, "y": CY * SCALE,
                         "desc": "脚下菱形中心（对应地块世界中心投影点）；单元格坐标，绘制时把该点对齐到地块屏幕位置"},
        "projection": "ISO 2:1 — 对应 three.js OrthographicCamera pitch=30° yaw=45°，PX_PER_UNIT=73.2",
        "worldUnitsPerLogicalPx": round(math.sqrt(2) / 64, 6),
        "heightStepWorld": HEIGHT_STEP_WORLD,
        "heightLevels": [
            {"level": lv, "liftLogicalPx": LIFT_PER_LEVEL * lv, "liftPx": LIFT_PER_LEVEL * lv * SCALE,
             "elevationWorld": round(HEIGHT_STEP_WORLD * lv, 4)}
            for lv in range(0, MAX_LEVEL + 1)
        ],
        "heightTint": [HEIGHT_TINT[lv] for lv in range(0, MAX_LEVEL + 1)],
        "slope": {
            "naming": "slope_<MAT>_<dir>_b<L>",
            "materials": SLOPE_MATS, "dirs": SLOPE_DIRS, "baseLevels": SLOPE_BASE_LEVELS,
            "dirOffsetsLogicalPx": {"N": [32, -16], "E": [32, 16], "S": [-32, 16], "W": [-32, -16]},
            "riseStepLogicalPx": LIFT_PER_LEVEL,
            "cornerFormula": "四角相对锚点(CX,CY)：(dx,dy)  N=(0,-16-k*(L+hiN)) E=(32,-k*(L+hiE)) S=(0,16-k*(L+hiS)) W=(-32,-k*(L+hiW))；高边 hi: N->N,E  E->E,S  S->S,W  W->W,N；k=16",
        },
        "cover": {
            "field": "地形格的两个正交附加状态（不改材质/高度/坡/锚点/几何/拾取，只换精灵；仍用同一个地形 InstancedMesh，不新增图层或 draw call）：① 覆雪 MAP.cover（Uint8Array；0=无，1=覆雪）② 地块积水状态 MAP.pond（Uint8Array；0=干燥，1=潮湿，2=浅积水，3=积水/淹没）。同一格不能既覆雪又积水（互斥）",
            "states": {"cover": {"none": 0, "snow": 1}, "pond": {"dry": 0, "damp": 1, "shallow": 2, "flooded": 3}},
            "snow": {
                "naming": ["snowcover_<MAT>_f<fringeMask>", "snowcover_<MAT>_h<L>"],
                "materials": COVER_SNOW_MATS, "flatLevels": [0], "columnLevels": list(range(1, MAX_LEVEL + 1)),
                "valid": "material ∈ GRASS/DIRT/ROCK && slope == 0 && 0 <= heightLevel <= 5 && pond == 0",
                "sprites": {
                    "flat": [f"snowcover_{m.lower()}_f{i}" for m in COVER_SNOW_MATS for i in range(4)],
                    "columns": [f"snowcover_{m.lower()}_h{lv}" for m in COVER_SNOW_MATS for lv in range(1, MAX_LEVEL + 1)],
                },
            },
            "pond": {
                "naming": "pond_<MAT>_s<state>_f<fringeMask>",
                "materials": POND_MATS, "levels": [0], "stateValues": POND_STATES,
                "states": {
                    "s1": {"value": 1, "name": "damp", "cn": "潮湿",
                           "look": "无成片水体：整格地表被浸湿压暗（斑块状湿痕，保留原地表材质），更深色的湿泥斑，菱形内零星短条水光/湿泥反光"},
                    "s2": {"value": 2, "name": "shallow", "cn": "浅积水",
                           "look": "菱形内 1–3 个连通浅水洼（约 55%–70% 面积）：半透明薄水层透出浅底与原地表、3 圈湿泥湿边、背缘天空反光带、高光点、前缘压暗"},
                    "s3": {"value": 3, "name": "flooded", "cn": "积水（淹没）",
                           "look": "水面基本铺满整格（约 90%–97% 面积），只留一圈湿润压暗的岸沿/材质唇边；水色比湖 WATER 略浅略浑并带材质色相（草偏绿 / 泥偏褐 / 沙偏青灰），可辨认下方地表材质"},
                },
                "valid": "material ∈ GRASS/DIRT/SAND && slope == 0 && heightLevel == 0 && cover == 0（WATER/ROAD/ROCK/SNOW/VOID/坡格不可有积水）",
                "sprites": {f"s{st}": [f"pond_{m.lower()}_s{st}_f{i}" for m in POND_MATS for i in range(4)] for st in POND_STATES},
            },
            "snowObjects": {
                "pattern": "覆雪物件（layer=object, snow=true, cover=snow, base=对应原物件；几何/锚点/footprint 与原物件一致）",
                "map": {b: n for n, b in SNOW_OBJECTS}, "sprites": [n for n, _ in SNOW_OBJECTS],
            },
            "cellRule": "pond = MAP.pond[i] ∈ 1..3（仅 L==0 平地）→ pond_<mat>_s<state>_f<fringeMask>；否则 cover = MAP.cover[i] == 1：heightLevel==0 → snowcover_<mat>_f<fringeMask>，heightLevel>0 → snowcover_<mat>_h<L>。fringeMask 仍按 base 材质/等级计算：(N 邻 (col,row-1) 材质或高度不同 ? 1 : 0) | (W 邻 (col-1,row) 不同 ? 2 : 0)。pond 精灵的轮廓/fringe 与同材质 flat 完全一致，水只画在菱形轮廓内、不溢出",
            "autoClear": "setTile / setSlope 使状态不再合法时自动清 0：覆雪非法（水/路/雪地/沙地/虚空/坡，或材质变为非 GRASS/DIRT/ROCK）；积水非法（水/路/岩/雪/虚空/坡，或 L>0，或材质非 GRASS/DIRT/SAND）。WATER/ROAD/VOID 固定 L=0",
            "mutex": "覆雪与积水互斥：coverValidAt(col,row,1) 在 pond>0 的格返回 false；pondValidAt(col,row,st) 在 cover==1 的格返回 false；setCover / setPond 不合法时返回 false 且不改变原状态",
            "snowCoverLook": "雪斑 = 周期 fBm 噪声 + 迎风偏置（N/W 后缘 u,v 小 → 更密；S 前缘更稀），与 SNOW 俯视纹理同坐标同周期（相邻覆雪格/雪地无缝），斑块边缘 0.15 带宽高频抖动软边，雪斑外沿偏冷提亮、非雪侧受雪投影压暗；f0..f3 雪斑布局随 fringeMask 变体不同；柱体峭壁保留基材质，顶缘换雪檐（前缘有雪处约 2.8–5px）/ 结霜唇（无雪处约 0.9–1.9px），SE 暗面 0.74 / SW 亮面 1.0 口径不变",
            "pondLook": "pond_state_1 潮湿：整格（含 fringe 不透明区）按周期 fBm 湿润场压暗 ×0.68–0.95 并轻微冷调，湿泥斑 ×0.82–0.88，菱形内 g1>0.905 的稀疏短条水光（POND_SKY 0.66）/ g1>0.965 亮点（POND_GLINT 0.80）；pond_state_2 浅积水：菱形内（离边 ≥0.07）1–3 个角向摆动椭圆并集取面积 60%–68%，3 圈湿边（×0.54 / ×0.70 / ×0.85 抖动），薄水层 alpha 0.34→0.70（腐蚀层数 0..5 定深度），水色 SHAL→MID→DEEP 并向材质色混合（GRASS 16% / DIRT 24% / SAND 16%），背缘 2px 天空反光带（0.52），高光点 g1>0.90（0.72），前缘 1px ×0.82；pond_state_3 积水：水面 = 菱形内 (1−(|a|+|b|)) > 岸沿宽（0.02–0.10 归一化，按角向 fBm 摆动 → 0.8–5 逻辑 px 岸沿唇边），岸沿 ×0.50 湿润压暗、贴水一圈微亮，水体 alpha 0.83→0.975，其余同 s2 的反光/高光/前缘；fringe 溢出区与菱形外轮廓保持基材质，不溢出",
            "snowObjectRule": "在 SNOW 材质高海拔格或 cover==1 格生成松/灌木/巨石物件时，按噪声+海拔概率替换为 pine_snow_s/m/l、bush_snow_a、boulder_snow_a/b；坡格仍不放物件；锚点规则不变",
        },
        "notes": [
            "地形 = 材质 × 高度等级（0..5），可抬升材质 GRASS/DIRT/ROCK/SAND/SNOW（SNOW id=7）。高度 0 = 平铺菱形 + 可选自然搭接边缘；高度 1..5 = 抬升台地柱体（顶面 + 朝前 SE/SW 两面峭壁），每级抬升 16 逻辑 px（32 atlas px = 0.4082 世界单位），LV5 抬升 80 逻辑 px = 2.041 世界单位；相邻高低差由前格遮挡自然形成崖壁",
            "平铺材质的 fringeMask：bit0=1 表示 N 邻（col,row-1，画在身后右上）材质或高度不同 → 沿 NE 上右边缘向身后溢出约 0.2~5.1px（中位约 1.6px；各材质幅值公式范围 1.1~5.6px，草最大、雪次之）不规则搭接；bit1=1 表示 W 邻（col-1,row，身后左上）不同 → 沿 NW 上左边缘溢出。E/S 邻格天然画在本格之后，边界由它们自己的 fringe 负责",
            "抬升台地（h1..h5）画在自身单元格内：抬升顶面 + 向下延伸到基底的完整峭壁；前方更高或同高的邻格（E/S 方向，后绘制）会自动遮住多出的墙体，因此同一套精灵可拼出任意高度场",
            "SNOW 雪：flat f0..f3（浅雪白 + 蓝灰阴影 + 细颗粒/冰晶亮点，带 N/W fringe）+ 柱体 h1..h5（顶面雪颗粒/微起伏，峭壁为压实雪/冰壁的蓝灰分层，顶缘带白色雪檐唇，檐厚约 3px）；坡支持 GRASS / ROCK / SNOW 三种材质",
            "坡命名 slope_<MAT>_<dir>_b<L>：MAT∈GRASS/ROCK/SNOW；dir∈N/E/S/W 为坡的抬升方向（N=身后右上(+32,-16)、E=右(+32,+16)、S=前左下(-32,+16)、W=左(-32,-16) 逻辑 px，同时是抬升邻格的方位）；L=0..4 为低边高度级。坡面从高度 L 线性升到 L+1；精灵画满到地面（自带 SE +x 暗面 0.74 / SW +z 亮面 1.0 完整峭壁与顶缘材质唇）；斜顶面用同一周期俯视纹理按斜面仿射映射取样，明度在 HEIGHT_TINT[L]..HEIGHT_TINT[L+1] 间按局部高度插值",
            "坡的拼接约定：坡格数据 lvl=L（低边高度）、slope=dir；要求抬升方向邻格（col+dc,row+dr，N=(0,-1) E=(1,0) S=(0,1) W=(-1,0)）的 lvl=L+1、非水/非路/非虚空/非坡，且材质与坡同材质（或雪线处 ROCK↔SNOW 互通）。行优先（row 升序，col 升序）绘制下：N/W 抬升的坡顶紧贴后方高邻格（其高边与高邻格前缘在屏幕/高度上精确重合），S/E 抬升的坡前面自带可见墙（低边侧墙与柱体同高，抬升侧补齐楔形/矩形墙至 L+1）。同材质同等级同方向的相邻坡可并排成宽带；相邻坡方向/等级/材质不同视为冲突。JSON 中每个坡：layer=terrain, kind=slope, material, baseLevel=L, topLevel=L+1, riseDir=dir, heightLevel=L",
            "道路 road_NN 仅用于高度 0：NN 为 4 位连接掩码 bit0=N bit1=E bit2=S bit3=W；16 向无缝、无横向路缘；坡只出现在 GRASS/ROCK/SNOW 上，水/路/沙/泥/虚空无坡",
            "water_0..3 为 4 帧循环动画（约 4fps）",
            "物件层（layer=object）不烘进地形：松树/阔叶树/灌木/巨石/碎石，锚点=脚下菱形中心，单元格内 (64,256) atlas / (32,128) 逻辑；可直接像建筑一样摆在任意地块上。渲染建议：实例位置 = 地面中心 + 世界竖直高度（普通格 L×heightStepWorld，坡格 (L+0.5)×heightStepWorld）+ 相机上向 × ANCHOR_LIFT（= 56 逻辑 px = 0.875√2 ≈ 1.2374 世界单位，脚底到 128×288 精灵中心的距离），再沿朝相机方向偏移 0.03 世界单位左右（同格第 2 件更深）；高度或坡状态变化时需同步重锚",
            "排序绘制：对地形按 row 升序、col 升序（或 (col+row) 升序）即可得到正确等距遮挡；每个物件同格内按摆放顺序依次靠近相机",
            "高度明度：抬升台地顶面随高度级略微提亮（HEIGHT_TINT ×1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26），俯视时高度级一眼可辨；峭壁与坡的墙体不参与提亮",
            "平铺材质边缘：顶面菱形外沿 1px 压暗（×0.78）作轮廓；fringe 向身后溢出的部分用周期俯视图在菱形外续采样（同一纹理延续，无接缝色差）；坡的斜顶面在抬升高边处的纹理坐标与高邻格共享边连续（同一周期纹理首尾相接）",
            "sprites[].anchor 为格内坐标 (64,256)，footprint/x/y 为图集绝对坐标；elevation 单位为图集物理 px（2×），坡的 elevation 为低边高度",
            "v4 附加状态是地形格状态而非新图层（共 206 精灵 = v3 137 + 覆雪 27 + 积水状态 36 + 覆雪物件 6；8 列 × 26 行 = 1024×7488，末 2 格透明）：材质/等级/坡不变，只换精灵，同一 InstancedMesh 不新增 draw call。① 覆雪 MAP.cover=1：snowcover_<MAT>_f0..f3（LV0，fringe 变体）与 snowcover_<MAT>_h1..h5（LV1..5），MAT∈GRASS/DIRT/ROCK（27 个）；② 地块积水状态 MAP.pond=1..3：pond_<MAT>_s<1|2|3>_f0..f3（仅 LV0 平地非坡），MAT∈GRASS/DIRT/SAND（36 个）；③ 覆雪物件 6 个（layer=object, snow=true, cover=snow, base=原物件名）。每个新精灵自洽字段：layer=terrain, kind=flat|column|pond, material, heightLevel, fringeMask（平地/pond）、cover=snow 或 pondState=1|2|3 + stateName=damp|shallow|flooded",
            "合法性与互斥：覆雪 需 mat∈{GRASS,DIRT,ROCK} 且 slope==0 且 L∈0..5；积水（pond）需 mat∈{GRASS,DIRT,SAND} 且 slope==0 且 L==0。水/路/雪地/虚空/坡不可覆雪；水/路/岩/雪/虚空/坡不可积水；沙地不可覆雪、可积水；覆雪与积水互斥（同一格不能同时为 1）。setTile / setSlope 导致非法时自动清 cover / pond 为 0。悬停读数追加 “· 覆雪 / · 潮湿 / · 浅积水 / · 积水”，小地图覆雪格向雪白混合、积水格按状态混合（s1 微暗、s2 偏水蓝、s3 近水蓝但保留材质色相）",
            "覆雪物件 pine_snow_s / pine_snow_m / pine_snow_l / bush_snow_a / boulder_snow_a / boulder_snow_b：与 pine_s / pine_m / pine_l / bush_a / boulder_a / boulder_b 同几何同锚点，仅各层针叶/树冠/巨石顶部覆雪；用于 SNOW 高海拔格或 cover==1 格上按概率替换原物件",
        ],
        "materials": mats_out,
        "objects": objs_out,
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
    S = 3
    cw, ch = CELL_W * S, CELL_H * S
    pad_x, pad_y = 14, 14
    label_h = 46
    header_h = 64
    Wt = COLS * (cw + pad_x) + pad_x
    Ht = header_h + ROWS * (ch + label_h + pad_y) + pad_y
    img = Image.new("RGB", (Wt, Ht), "#040c12")
    d = ImageDraw.Draw(img)
    f_title = font(24)
    f_sub = font(13)
    f_name = font(15)
    f_small = font(11, cjk=True)
    d.text((pad_x + 4, 14), "TACTICAL GRID // TERRAIN ATLAS v4  —  material x height(0..5) + slope + snow cover + pond state + objects", font=f_title, fill="#00e5ff")
    d.text((pad_x + 4, 42),
           f"cells {COLS}x{ROWS} ({len(grid)} sprites)  |  logical 64x32 iso-2:1 diamond, cell 64x144  |  export {SCALE}x  |  height step 16px (= {HEIGHT_STEP_WORLD} world)  |  anchor (32,128)  |  cover: snowcover x27 + pond x36 (s1 damp / s2 shallow / s3 flooded) + snow objs x6",
           font=f_sub, fill=(120, 170, 185))
    for s in grid:
        c, r = s["col"], s["row"]
        x0 = pad_x + c * (cw + pad_x)
        y0 = header_h + r * (ch + label_h + pad_y)
        d.rectangle([x0 - 2, y0 - 2, x0 + cw + 1, y0 + ch + 1], fill="#07151d", outline=(0, 90, 110))
        cx0 = x0 + CX * S
        cy0 = y0 + CY * S
        d.line([cx0 - 6, cy0, cx0 + 6, cy0], fill=(0, 110, 130))
        d.line([cx0, cy0 - 6, cx0, cy0 + 6], fill=(0, 110, 130))
        up = np.repeat(np.repeat(s["canvas"], S, axis=0), S, axis=1)
        pim = Image.fromarray(up, "RGBA")
        img.paste(pim, (x0, y0), pim)
        ty = y0 + ch + 6
        is_obj = s["layer"] == "object"
        is_slope = s.get("kind") == "slope"
        is_cover = bool(s.get("cover"))
        is_pond = "pondState" in s
        name_col = ("#bfe3ff" if is_cover else "#9fe8f5")
        if is_pond:
            name_col = POND_STATE_COL[s["pondState"]]
        d.text((x0 + 2, ty), s["name"], font=f_name,
               fill=("#eaf4ff" if s.get("snow") else "#ffd98a") if is_obj else ("#9ff5c8" if is_slope else name_col))
        if is_obj:
            sub = f'OBJECT · {"SNOW · " if s.get("snow") else ""}{s["kind"]} · {s["category"]}' + (f'  ({s["base"]})' if s.get("base") else "")
        elif is_slope:
            m = MAT_BY_KEY[s["material"]]
            sub = f'{m["name"]} {s["material"]}  SLOPE {s["riseDir"]}  L{s["baseLevel"]}→{s["baseLevel"] + 1}'
        else:
            m = MAT_BY_KEY[s["material"]]
            tag = {"snow": "  SNOWCOVER"}.get(s.get("cover"), "")
            if "pondState" in s:
                tag = f'  POND s{s["pondState"]} {s["stateName"].upper()}'
            sub = f'{m["name"]} {s["material"]}{tag}  H_LV={s.get("heightLevel", 0)}'
            if "fringeMask" in s:
                sub += f'  fringe={s["fringeMask"]}'
            if "frame" in s:
                sub += f'  f{s["frame"]}'
            if "connectMask" in s:
                sub += f'  mask={s["connectMask"]}'
        d.text((x0 + 2, ty + 21), sub, font=f_small, fill=(110, 160, 175) if not is_obj else (170, 150, 100))
    img.save(os.path.join(BUILD, "terrain_atlas_labeled.png"), optimize=True)


def blit_scene(cells, objects, lut, scale=3, bg="#040c12", pad=48):
    """cells: 2D list of sprite names (terrain, 按 row-major 绘制)；objects: list of (c, r, name, dx, lift_logical_px)。"""
    rows = len(cells); cols = len(cells[0])
    w = (cols + rows) * (W // 2) + pad * 2
    h = (cols + rows) * (H // 2) + CELL_H * 2 + pad * 2
    canvas = Image.new("RGB", (w, h), bg)
    ox = pad + (rows - 1) * (W // 2) + 24
    oy = pad + 80

    def pos(c, r):
        return ox + (c - r) * (W // 2), oy + (c + r) * (H // 2) - DY0

    objs_at = {}
    for tup in objects:
        c, r, name, dx = tup[0], tup[1], tup[2], tup[3]
        lift = tup[4] if len(tup) > 4 else 0
        objs_at.setdefault((c, r), []).append((name, dx, lift))
    for r in range(rows):
        for c in range(cols):
            nm = cells[r][c]
            if nm:
                spr = lut[nm]
                x, y = pos(c, r)
                pim = Image.fromarray(spr, "RGBA")
                canvas.paste(pim, (x, y), pim)
            for (name, dx, lift) in objs_at.get((c, r), []):
                spr = lut[name]
                x, y = pos(c, r)
                pim = Image.fromarray(spr, "RGBA")
                canvas.paste(pim, (x + dx, y - lift), pim)
    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.NEAREST)
    return canvas


def sample_scene():
    """16×12 示例场景：湖/沙滩、低地草地与泥土、带坡的台地、LV4–LV5 雪山、道路、树木/巨石物件；
    v4 追加：雪线附近覆雪（snowcover_*）、低地积水状态渐变 潮湿→浅积水→积水→湖水（pond_*_s1/s2/s3）、覆雪物件（pine_snow_* / boulder_snow_*）。
    坡按与演示页一致的规则挑选（lvl=L，唯一上坡邻格 lvl=L+1 且材质兼容、非水/路/坡）。返回 (cells, objects)。"""
    Cc, Rr = 16, 12
    mat = [["GRASS"] * Cc for _ in range(Rr)]
    lv = [[0] * Cc for _ in range(Rr)]
    sl = [[0] * Cc for _ in range(Rr)]
    DIRS = [("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0)]
    SL_KEYS = ("GRASS", "ROCK", "SNOW")

    # 湖 + 沙滩（左下）
    for (c, r) in [(1, 7), (2, 7), (2, 8), (3, 8), (1, 8), (3, 9), (2, 9)]:
        mat[r][c] = "WATER"
    for r in range(Rr):
        for c in range(Cc):
            if mat[r][c] == "WATER":
                continue
            near = any(0 <= c + dx < Cc and 0 <= r + dy < Rr and mat[r + dy][c + dx] == "WATER"
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx or dy))
            if near:
                mat[r][c] = "SAND"
    # 泥土（低地中部）
    for (c, r) in [(6, 10), (7, 10), (7, 11), (8, 10), (5, 11), (6, 11)]:
        if mat[r][c] not in ("WATER", "SAND"):
            mat[r][c] = "DIRT"

    def in_hill(c, r):
        d = math.hypot((c - 11.3) * 0.80, (r - 3.2) * 1.0)
        L = 0
        if d < 5.4: L = 1
        if d < 4.3: L = 2
        if d < 3.25: L = 3
        if d < 2.2: L = 4
        if d < 1.2: L = 5
        return d, L

    for r in range(Rr):
        for c in range(Cc):
            if mat[r][c] in ("WATER", "SAND", "DIRT"):
                continue
            d, L = in_hill(c, r)
            lv[r][c] = L
    # 材质：低地草/泥点缀；LV2 岩石渐多；LV3 岩石；LV4 雪为主（岩石露头）；LV5 全雪；雪线下方全岩
    for r in range(Rr):
        for c in range(Cc):
            if mat[r][c] in ("WATER", "SAND", "DIRT"):
                continue
            L = lv[r][c]
            h = ((c * 37 + r * 91 + 17) ^ (c * 13 + r * 7)) % 100
            if L == 0:
                if h < 20 and 5 <= c <= 8 and 4 <= r <= 6:
                    mat[r][c] = "DIRT"
            elif L == 1:
                if h < 18:
                    mat[r][c] = "ROCK"
            elif L == 2:
                mat[r][c] = "ROCK" if h < 55 else "GRASS"
            elif L == 3:
                mat[r][c] = "ROCK"
            elif L == 4:
                mat[r][c] = "ROCK" if h < 20 else "SNOW"
            else:
                mat[r][c] = "SNOW"
    # LV3 紧邻 LV4/5 的一律岩石（雪线坡 ROCK→SNOW 更自然）
    for r in range(Rr):
        for c in range(Cc):
            if lv[r][c] == 3:
                for _, dc, dr in DIRS:
                    nc, nr = c + dc, r + dr
                    if 0 <= nc < Cc and 0 <= nr < Rr and lv[nr][nc] >= 4:
                        mat[r][c] = "ROCK"

    # 道路：低地横向 r=6（c=0..8）+ 竖向 c=4（r=6..11）
    road = set()
    for c in range(0, 9):
        road.add((c, 6))
    for r in range(6, Rr):
        road.add((4, r))
    road = {p for p in road if lv[p[1]][p[0]] == 0 and mat[p[1]][p[0]] not in ("WATER", "SAND")}
    for (c, r) in road:
        mat[r][c] = "ROAD"; lv[r][c] = 0

    # ---- 坡：唯一上坡方向邻格 lvl=L+1、材质兼容、非水/路/坡，避免相邻坡冲突 ----
    def compat(m1, m2):
        return m1 == m2 or {m1, m2} == {"ROCK", "SNOW"}

    for r in range(Rr):
        for c in range(Cc):
            m = mat[r][c]; L = lv[r][c]
            if m not in SL_KEYS or L >= MAX_LEVEL:
                continue
            ups = []
            for di, (dn, dc, dr) in enumerate(DIRS):
                nc, nr = c + dc, r + dr
                if 0 <= nc < Cc and 0 <= nr < Rr and lv[nr][nc] > L:
                    ups.append((di, nc, nr))
            if len(ups) != 1:
                continue
            di, nc, nr = ups[0]
            if lv[nr][nc] != L + 1 or mat[nr][nc] not in SL_KEYS or not compat(m, mat[nr][nc]) or sl[nr][nc] != 0:
                continue
            conflict = False
            for _, dc, dr in DIRS:
                cc2, rr2 = c + dc, r + dr
                if 0 <= cc2 < Cc and 0 <= rr2 < Rr and sl[rr2][cc2]:
                    if not (sl[rr2][cc2] == di + 1 and lv[rr2][cc2] == L and mat[rr2][cc2] == m):
                        conflict = True
            if conflict:
                continue
            sl[r][c] = di + 1

    def is_road(c, r):
        return 0 <= c < Cc and 0 <= r < Rr and (c, r) in road

    # ---- v4 覆盖层 cover：0 无 / 1 覆雪 / 2 积水（材质/等级/坡不变，只换精灵）----
    cov = [[0] * Cc for _ in range(Rr)]

    def near_snow(c, r):
        return any(0 <= c + dx < Cc and 0 <= r + dy < Rr and mat[r + dy][c + dx] == "SNOW"
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    for r in range(Rr):
        for c in range(Cc):
            m = mat[r][c]; L = lv[r][c]
            if sl[r][c] or m not in ("GRASS", "DIRT", "ROCK"):
                continue
            hcov = ((c * 37 + r * 91 + 17) ^ (c * 13 + r * 7)) % 100
            if m == "ROCK" and L == 4 and hcov >= 25:
                cov[r][c] = 1                      # 雪线岩石（LV4）：大面积覆雪
            elif m == "ROCK" and L == 3 and near_snow(c, r) and hcov >= 30:
                cov[r][c] = 1                      # 紧邻雪地的 LV3 岩石：雪线下方覆雪
            elif m == "ROCK" and L == 2 and near_snow(c, r) and hcov >= 70:
                cov[r][c] = 1
            elif m == "GRASS" and L == 3 and hcov >= 65:
                cov[r][c] = 1
            elif m == "DIRT" and L in (1, 2) and hcov >= 80:
                cov[r][c] = 1
    # ---- v4 地块积水状态 pond：0 干燥 / 1 潮湿 / 2 浅积水 / 3 积水（按 到湖水距离 + 噪声 分层；与覆雪互斥）----
    pnd = [[0] * Cc for _ in range(Rr)]
    INF = 99
    dist = [[INF] * Cc for _ in range(Rr)]
    for r in range(Rr):
        for c in range(Cc):
            if mat[r][c] == "WATER":
                dist[r][c] = 0
    for _ in range(6):                                   # 4 邻 BFS 距离场
        for r in range(Rr):
            for c in range(Cc):
                d0 = dist[r][c]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nc, nr = c + dx, r + dy
                    if 0 <= nc < Cc and 0 <= nr < Rr and dist[nr][nc] + 1 < d0:
                        d0 = dist[nr][nc] + 1
                dist[r][c] = d0
    for r in range(Rr):
        for c in range(Cc):
            m = mat[r][c]; L = lv[r][c]
            if sl[r][c] or L != 0 or m not in ("GRASS", "DIRT", "SAND") or cov[r][c] != 0:
                continue
            hp = ((c * 53 + r * 97 + 11) ^ (c * r * 5 + c)) % 100
            d = dist[r][c]
            if d == 1:                                    # 紧邻湖水：积水（沙滩留浅积水/积水唇边）
                st = (3 if hp < 48 else 2) if m != "SAND" else (3 if hp < 34 else 2)
            elif d == 2:                                  # 第二圈：浅积水为主，外缘潮湿
                st = 3 if hp < 24 else (2 if hp < 78 else 1)
            elif d == 3:                                  # 第三圈：浅积水 / 潮湿
                st = 2 if hp < 30 else (1 if hp < 82 else 0)
            elif d == 4:                                  # 第四圈：潮湿斑块
                st = 1 if hp < 52 else 0
            else:                                         # 远离湖水：独立低洼积水/潮湿斑（噪声）
                hq = ((c * 29 + r * 61 + 7) ^ (c * 11 + r * r * 3 + 1)) % 100
                st = 3 if hq < 4 else 2 if hq < 9 else 1 if hq < 22 else 0
                if m == "DIRT" and st == 0 and hp < 30:
                    st = 1                                # 泥地更易潮湿
            pnd[r][c] = st

    cells = [["" for _ in range(Cc)] for _ in range(Rr)]
    for r in range(Rr):
        for c in range(Cc):
            m = mat[r][c]; L = lv[r][c]; sd = sl[r][c]; cv_ = cov[r][c]  # noqa: E501
            def sig(cc, rr):
                if not (0 <= cc < Cc and 0 <= rr < Rr):
                    return (m, 0)
                return (mat[rr][cc], lv[rr][cc])
            fm = (1 if sig(c, r - 1) != (m, 0) else 0) | (2 if sig(c - 1, r) != (m, 0) else 0)
            if m == "ROAD":
                mask = (1 if is_road(c, r - 1) else 0) | (2 if is_road(c + 1, r) else 0) | \
                       (4 if is_road(c, r + 1) else 0) | (8 if is_road(c - 1, r) else 0)
                cells[r][c] = f"road_{mask}"
            elif m == "WATER":
                cells[r][c] = "water_0"
            elif sd:
                cells[r][c] = f"slope_{m}_{DIRS[sd - 1][0]}_b{L}"
            elif cv_ == 1 and m in ("GRASS", "DIRT", "ROCK"):
                # 覆雪：L==0 → snowcover_<mat>_f<fringe>；L>0 → snowcover_<mat>_h<L>
                cells[r][c] = f"snowcover_{m.lower()}_h{L}" if L > 0 else f"snowcover_{m.lower()}_f{fm}"
            elif pnd[r][c] and m in ("GRASS", "DIRT", "SAND") and L == 0:
                # 地块积水状态：L==0、非坡、GRASS/DIRT/SAND；fringe 按 base 材质/等级
                cells[r][c] = f"pond_{m.lower()}_s{pnd[r][c]}_f{fm}"
            elif L > 0:
                cells[r][c] = f"{m.lower()}_h{L}"
            else:
                cells[r][c] = f"{m.lower()}_f{fm}"

    # ---- 物件（按海拔分带；跳过坡格/路/水，抬到所在格顶面高度）----
    objects = []
    for r in range(1, Rr - 1):
        for c in range(1, Cc - 1):
            m = mat[r][c]; L = lv[r][c]
            if sl[r][c] or m in ("ROAD", "WATER"):
                continue
            h = ((c * 131 + r * 197 + 29) ^ (c * r * 7 + c * 3)) % 1000
            lift = LIFT_PER_LEVEL * L
            name = None
            if m == "GRASS" and L == 0:
                if h < 150:
                    name = "pine_l" if h < 26 else "pine_m" if h < 74 else "oak_a" if h < 100 else "pine_s" if h < 124 else "oak_b"
                elif h < 190:
                    name = "bush_a" if h % 2 else "bush_b"
            elif m == "GRASS" and L == 1:
                if h < 170:
                    name = "pine_m" if h < 55 else "pine_s" if h < 110 else "oak_b" if h < 130 else "oak_s"
                elif h < 205:
                    name = "bush_a"
                elif h < 225:
                    name = "pebbles"
            elif m == "ROCK":
                if h < 150:
                    name = "boulder_a" if h < 50 else "boulder_b" if h < 105 else "pebbles"
            elif m == "SNOW":
                if h < 55:
                    name = "pebbles" if h < 34 else "boulder_b" if h < 48 else "boulder_a"
            elif m == "DIRT" and L == 0:
                if h < 40:
                    name = "pebbles"
            elif m == "SAND":
                if h < 18:
                    name = "boulder_b"
            # 覆雪替换：SNOW 高海拔格或 cover==1 格上，松 / 灌木 / 巨石按噪声+海拔概率换成带雪变体
            SNOW_MAP = {"pine_s": "pine_snow_s", "pine_m": "pine_snow_m", "pine_l": "pine_snow_l",
                        "bush_a": "bush_snow_a", "boulder_a": "boulder_snow_a", "boulder_b": "boulder_snow_b"}
            if name in SNOW_MAP and (m == "SNOW" or cov[r][c] == 1):  # cover==1（与 pond 互斥）
                psnow = 0.90 if m == "SNOW" else 0.45 + 0.11 * L
                if (((c * 7 + r * 13 + 5) ^ (c * r + 3)) % 100) < int(psnow * 100):
                    name = SNOW_MAP[name]
            if name:
                objects.append((c, r, name, 0, lift))
    return cells, objects


def export_map_preview(grid):
    lut = {s["name"]: s["canvas"] for s in grid}
    cells, objects = sample_scene()
    img = blit_scene(cells, objects, lut, scale=3)
    if img.width * img.height > 9_000_000:
        img = blit_scene(cells, objects, lut, scale=2)
    p1 = os.path.join(BUILD, "terrain_map_preview.png")
    img.save(p1, optimize=True)
    img1 = blit_scene(cells, objects, lut, scale=1)
    img1 = img1.resize((img1.width * 2, img1.height * 2), Image.NEAREST)
    img1.save(os.path.join(BUILD, "terrain_map_preview_2x.png"), optimize=True)


def main():
    grid = layout()
    big = export_atlas(grid)
    meta = export_json(grid, big)
    export_labeled(grid)
    export_map_preview(grid)
    print("atlas:", big.shape, "sprites:", len(grid), "rows:", ROWS, "height step world:", HEIGHT_STEP_WORLD)
    print("written to", BUILD)


if __name__ == "__main__":
    main()
