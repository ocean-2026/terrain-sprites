#!/usr/bin/env python3
"""异星地表图集生成器（XENO TERRAIN v1）—— 外星主题新地块。

与 v6 地形图集同一套投影契约（可直接替换 v6 的地块层）：
  · 逻辑菱形 64×32（2:1）；单元格 64×144；2× 导出 → 图集格 128×288、菱形 128×64
  · 菱形贴齐单元格底部：DY0 = 112（逻辑 px）；锚点（脚下菱形中心）= 逻辑 (32,128) / 图集 (64,256)
  · 高度级 LV0..LV5 每级抬升 16 逻辑 px = 32 图集 px（顶面菱形上移，左右两侧画峭壁）

图集内容（8 列 × 7 行 = 56 格，52 个精灵）：
  平地 ×20：xmoss（紫苔原）/ xash（灰烬壳）/ xcrys（晶岩地）/ xsand（赤砂）/ xbio（菌毯），各 4 变体
  柱体 ×20：xmoss / xash / xcrys / xbio，各 LV1..LV5
  液面 ×4 ：xacid_f0..f3（酸液池 4 帧循环动画）
  物件 ×8 ：crystal_s 小晶簇 / crystal_l 晶柱群 / shroom_a 发光菇 / shroom_b 巨菇树 / tendril 卷须 /
             pod 孢子荚 / obelisk 异星碑 / spore_grass 孢草簇
额外输出一张「自发光层」图集 alien_atlas_glow.png（黑底，只保留生物荧光/余烬/晶体辉光像素），
供演示页在「夜间」模式下用加色混合叠出生物荧光。

用法：python3 gen_alien_atlas.py   （约 15 s，固定种子可复现）
输出：build/alien/alien_atlas.png / alien_atlas_glow.png / alien_atlas.json / alien_labeled.png
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "alien")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 几何常量
W, H = 64, 32
CELL_W, CELL_H = 64, 144
DY0 = CELL_H - H          # 112
CX, CY = 32, 128
SCALE = 2
MAX_LEVEL = 5
LIFT = 16                 # 每级抬升（逻辑 px）
HEIGHT_TINT = {0: 1.0, 1: 1.03, 2: 1.06, 3: 1.09, 4: 1.12, 5: 1.16}
COLS, ROWS = 8, 7

_ay, _ax = np.mgrid[0:H, 0:W]
_adx = _ax + 0.5 - W / 2
_ady = _ay + 0.5 - H / 2
DIAMOND = (np.abs(_adx) / (W / 2) + np.abs(_ady) / (H / 2)) < 1.0
_U = (((_adx / (W / 2)) + (_ady / (H / 2))) / 2 + 0.5) * W
_V = (((_ady / (H / 2)) - (_adx / (W / 2))) / 2 + 0.5) * W
SU = np.clip(_U.astype(int), 0, W - 1)
SV = np.clip(_V.astype(int), 0, W - 1)

_yy, _xx = np.mgrid[0:CELL_H, 0:CELL_W]
_fdx = _xx + 0.5 - CX
_fdy = _yy + 0.5 - CY
FU = np.mod((((_fdx / (W / 2)) + (_fdy / (H / 2))) / 2 + 0.5) * W, W).astype(int) % 64
FV = np.mod((((_fdy / (H / 2)) - (_fdx / (W / 2))) / 2 + 0.5) * W, W).astype(int) % 64
FXC = _xx + 0.5 - CX
FYC = _yy + 0.5 - CY
CELL_MASK = np.zeros((CELL_H, CELL_W), bool)
CELL_MASK[DY0:DY0 + H, :] = DIAMOND


# ---------------------------------------------------------------- 基础工具
def C(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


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


def mix(c1, c2, t):
    a = np.array(c1, float)
    b = np.array(c2, float)
    return tuple(int(v) for v in (a * (1 - t) + b * t))


def new_canvas():
    return np.zeros((CELL_H, CELL_W, 4), np.uint8)


def warp(td, dy=DY0, cv=None):
    if cv is None:
        cv = new_canvas()
    sub = np.asarray(td)[SV, SU]
    region = cv[dy:dy + H, CX - 32:CX + 32]
    region[DIAMOND, :3] = np.clip(sub[DIAMOND], 0, 255).astype(np.uint8)
    region[DIAMOND, 3] = 255
    return cv


def emit_h(td_emit, dy=DY0, em=None):
    """把 64×64 自发光掩码经菱形采样写进单元格 em 数组（64×144 bool）。"""
    if em is None:
        em = np.zeros((CELL_H, CELL_W), bool)
    sub = np.asarray(td_emit)[SV, SU] & DIAMOND
    reg = em[dy:dy + H, CX - 32:CX + 32]
    reg[DIAMOND] = sub[DIAMOND]
    return em


# ---------------------------------------------------------------- 贴图花纹小件
def stamp_dot(td, em, u, v, r, col, glow=False):
    yy, xx = np.mgrid[0:64, 0:64]
    d2 = (xx + 0.5 - u) ** 2 + (yy + 0.5 - v) ** 2
    m = d2 <= r * r
    td[m] = col
    if glow is not None:
        em[m] = True
    return td


PERIOD = 64


def pdisc(u0, v0, r):
    """周期 64 的圆盘掩码（用于无缝贴图）。"""
    yy, xx = np.mgrid[0:64, 0:64]
    dx = np.abs(xx + 0.5 - u0)
    dx = np.minimum(dx, 64 - dx)
    dy = np.abs(yy + 0.5 - v0)
    dy = np.minimum(dy, 64 - dy)
    return (dx * dx + dy * dy) <= r * r


# ================================================================
# 五种材质的俯视周期纹理（返回 td[64,64,3] uint8, em[64,64] bool）
# ================================================================
MOSS_BASE = ["#1d183d", "#262050", "#312860", "#3d3172"]
MOSS_TEAL = ["#1c6a72", "#2a8580", "#3dab9c", "#63d2bd", "#9fe6d8"]
EM_CYAN = (110, 228, 218)
EM_PINK = (232, 124, 178)
EM_AMBER = (232, 180, 104)


def td_xmoss(variant=0):
    s = 1000 + 131 * variant
    base = fbm([s, s + 1, s + 2], [(4, 0.55), (8, 0.30), (16, 0.15)])
    td = ramp(base, MOSS_BASE, [0.30, 0.52, 0.74])
    # 深色裂缝（地表阴影沟）
    ridge = np.abs(fbm([s + 3, s + 4], [(6, 0.6), (12, 0.4)]) - 0.5)
    td[ridge < 0.022] = C("#141030")
    # 苔藓斑块
    thr = [0.50, 0.46, 0.53, 0.44][variant % 4]
    patch = fbm([s + 5, s + 6], [(5, 0.6), (10, 0.4)]) > thr
    clump = fbm([s + 7, s + 8], [(24, 0.6), (32, 0.4)])
    teal = ramp(clump, MOSS_TEAL, [0.30, 0.50, 0.68, 0.84])
    td[patch] = teal[patch]
    # 苔藓结块暗边（体量感）：clump 低值处压暗
    dark = patch & (clump < 0.34)
    td[dark] = (td[dark].astype(np.float32) * 0.72).astype(np.uint8)
    em = np.zeros((64, 64), bool)
    # 发光苔簇：clump 峰值点 + 稀疏
    glow = patch & (clump > (0.86 if variant in (0, 3) else 0.80))
    td[glow] = EM_CYAN
    em |= glow
    # 粉色孢子花簇
    rng = np.random.default_rng(s + 90)
    nfl = [2, 4, 6, 3][variant % 4]
    for _ in range(nfl):
        u, v = rng.uniform(6, 58), rng.uniform(6, 58)
        m = pdisc(u, v, 1.7)
        td[m] = C("#cf4490")
        m2 = pdisc(u, v, 0.9)
        td[m2] = (232, 170, 206)
        em |= m2
        for k in range(3):
            a = k * 2.094 + rng.uniform(0, 1)
            m3 = pdisc(u + math.cos(a) * 2.4, v + math.sin(a) * 2.4, 1.0)
            td[m3] = C("#ef7cb4")
    if variant in (1, 3):
        # 淡紫色细小发光孢子点
        for _ in range(26 if variant == 1 else 14):
            u, v = rng.uniform(0, 64), rng.uniform(0, 64)
            m = pdisc(u, v, 0.75)
            td[m] = (190, 230, 255)
            em |= m
    return td, em


ASH_BASE = ["#181920", "#21232b", "#2b2e38", "#373b47", "#464a57"]


def td_xash(variant=0):
    s = 2000 + 137 * variant
    base = fbm([s, s + 1, s + 2], [(5, 0.5), (10, 0.3), (20, 0.2)])
    td = ramp(base, ASH_BASE, [0.28, 0.48, 0.68, 0.86])
    em = np.zeros((64, 64), bool)
    # 熔岩裂纹：噪声等值线
    thr = [0.028, 0.036, 0.022, 0.030][variant % 4]
    r1 = np.abs(fbm([s + 3, s + 4], [(4, 0.6), (8, 0.4)]) - 0.5)
    r2 = np.abs(fbm([s + 5, s + 6], [(8, 0.55), (16, 0.45)]) - 0.5)
    crack = r1 < thr
    hot = r1 < thr * 0.45
    td[crack] = C("#b0411d")
    td[r1 < thr * 0.78] = C("#e67a28")
    td[hot] = C("#eabf6e")
    em |= hot
    # 细裂纹（冷，暗红）
    thin = (r2 < 0.016) & ~crack
    td[thin] = C("#5c2318")
    # 灰烬粉尘 / 浮石亮点
    rng = np.random.default_rng(s + 70)
    dust = fbm([s + 7], [(32, 1.0)]) > 0.80
    td[dust & ~crack] = np.where(np.array(variant % 2 == 0), td[dust & ~crack], td[dust & ~crack])
    td[dust & ~crack] = (np.clip(td[dust & ~crack].astype(np.float32) * 1.32 + 10, 0, 255)).astype(np.uint8)
    for _ in range([5, 9, 3, 12][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, rng.uniform(0.8, 1.6))
        td[m] = C("#5a5f70")
    # 小余烬点
    for _ in range([4, 8, 2, 6][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, 0.8)
        td[m] = (232, 186, 104)
        em |= m
    return td, em


CRYS_BASE = ["#1a1526", "#231d36", "#2e2546", "#3b2f58", "#4a3d6c"]


def td_xcrys(variant=0):
    s = 3000 + 139 * variant
    base = fbm([s, s + 1, s + 2], [(4, 0.5), (9, 0.3), (18, 0.2)])
    # 量化成棱面（晶岩碎裂地块）
    q = np.floor(base * 6).astype(int)
    lv = np.clip(q, 0, 4)
    pal = np.array([C(c) for c in CRYS_BASE], np.uint8)
    td = pal[lv]
    # 棱面交界暗线
    edge = np.zeros((64, 64), bool)
    edge |= q != np.roll(q, 1, 0)
    edge |= q != np.roll(q, 1, 1)
    td[edge] = (td[edge].astype(np.float32) * 0.62).astype(np.uint8)
    em = np.zeros((64, 64), bool)
    rng = np.random.default_rng(s + 50)
    # 晶簇碎屑：菱形小晶片（亮面 + 暗面 + 高光点）
    n = [10, 16, 7, 13][variant % 4]
    for i in range(n):
        u0, v0 = rng.uniform(0, 64), rng.uniform(0, 64)
        r = rng.uniform(1.6, 3.4)
        ln = rng.uniform(0.8, 1.6)
        ang = rng.uniform(0, math.pi)
        yy, xx = np.mgrid[0:64, 0:64]
        dx = np.abs(xx + 0.5 - u0)
        dx = np.minimum(dx, 64 - dx)
        dy = np.abs(yy + 0.5 - v0)
        dy = np.minimum(dy, 64 - dy)
        # 旋转坐标下的菱形
        ca, sa = math.cos(ang), math.sin(ang)
        a = dx * ca + dy * sa
        b = -dx * sa + dy * ca
        m = (a >= 0) & (b >= 0) & ((a / (r * ln) + b / r) <= 1.0)
        light = rng.random() < 0.55
        c_hi = (150, 244, 255) if light else (208, 170, 255)
        c_lo = (56, 160, 196) if light else (124, 86, 206)
        td[m] = c_lo
        half = m & (a - b > -0.1 * r)
        td[half] = c_hi
        core = m & ((a / (r * ln) + b / r) < 0.45)
        td[core] = (236, 255, 255) if light else (244, 230, 255)
        em |= core
    # 细微亮点（反光晶粒）
    for _ in range(14):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, 0.7)
        td[m] = (170, 240, 250)
        em |= m
    return td, em


SAND_BASE = ["#55261c", "#713223", "#8d412b", "#a64f33", "#bc5e3e"]


def td_xsand(variant=0):
    s = 4000 + 149 * variant
    yy, xx = np.mgrid[0:64, 0:64]
    wob = fbm([s, s + 1], [(4, 0.6), (8, 0.4)])
    k = [0.30, 0.45, 0.24, 0.38][variant % 4]
    ph = [0.0, 1.3, 2.4, 0.7][variant % 4]
    band = np.sin((yy * k + xx * 0.10) + wob * 7.0 + ph) * 0.5 + 0.5
    band = band + (fbm([s + 2, s + 3], [(10, 0.5), (24, 0.5)]) - 0.5) * 0.45
    td = ramp(band, SAND_BASE, [0.25, 0.45, 0.65, 0.82])
    em = np.zeros((64, 64), bool)
    rng = np.random.default_rng(s + 30)
    # 青绿矿砂粒
    for _ in range([22, 14, 30, 18][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, 0.75)
        td[m] = (86, 214, 196) if rng.random() < 0.6 else (150, 240, 220)
        if rng.random() < 0.35:
            em |= m
    # 深色砾石
    for _ in range([8, 12, 5, 9][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        r = rng.uniform(0.9, 1.9)
        m = pdisc(u, v, r)
        td[m] = C("#3a1a16")
        m2 = pdisc(u - 0.5, v - 0.5, r * 0.5)
        td[m2] = C("#6a3a2c")
    # 玻璃珠反光
    for _ in range([3, 5, 2, 4][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, 1.0)
        td[m] = (255, 214, 170)
        em |= pdisc(u - 0.3, v - 0.3, 0.5)
    return td, em


BIO_BASE = ["#162834", "#1f3845", "#294a57", "#35616e", "#447b84"]


def td_xbio(variant=0):
    s = 5000 + 151 * variant
    yy, xx = np.mgrid[0:64, 0:64]
    # 膜胞格：量化噪声 → 深色隔膜边
    f1 = fbm([s, s + 1], [(5, 0.6), (10, 0.4)])
    q = np.floor(f1 * 7).astype(int)
    pal = np.array([C(c) for c in BIO_BASE], np.uint8)
    td = pal[np.clip(q, 0, 4)]
    memb = (q != np.roll(q, 1, 0)) | (q != np.roll(q, 1, 1))
    td[memb] = C("#0c1a24")
    em = np.zeros((64, 64), bool)
    # 发光脉络：等值线
    r = np.abs(fbm([s + 2, s + 3, s + 4], [(4, 0.5), (8, 0.3), (16, 0.2)]) - 0.5)
    vein = r < [0.030, 0.024, 0.036, 0.020][variant % 4]
    td[vein] = C("#3fb8a8")
    vcore = r < 0.012
    td[vcore] = (150, 244, 220)
    em |= vcore
    # 荧光节点（脉络交汇处的亮节）
    rng = np.random.default_rng(s + 20)
    for _ in range([6, 9, 4, 7][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        if r[int(v) % 64, int(u) % 64] > 0.06:
            # 不在脉络上也允许，做成独立荧光囊
            pass
        c = [(255, 120, 200), (255, 196, 100), (120, 240, 230)][(variant + _) % 3]
        m = pdisc(u, v, 2.0)
        td[m] = tuple(int(x * 0.62) for x in c)
        m2 = pdisc(u, v, 1.1)
        td[m2] = c
        em |= m2
    # 淡色斑点（菌丝绒毛）
    spk = pnoise(s + 9, 32) > 0.78
    td[spk & ~memb] = np.clip(td[spk & ~memb].astype(np.float32) * 1.25 + 8, 0, 255).astype(np.uint8)
    return td, em


FLAT_DEFS = {
    "xmoss": dict(td=td_xmoss, zh="紫苔原", en="XENO MOSS", wall=["#120e26", "#1d1740", "#2a225a", "#3a2f76", "#4d3f92"],
                  lip=["#1a6a68", "#2a938f", "#44c4b2", "#7cf0d8", "#b0f6e4"], lip_d=4.0,
                  desc="紫靛色异星苔原：发光青苔簇 + 粉色孢子花 + 淡紫浮游孢子点"),
    "xash": dict(td=td_xash, zh="灰烬壳", en="ASH CRUST", wall=["#0e0f14", "#181a22", "#23262f", "#30333f", "#404452"],
                 lip=["#3a3d4a", "#4a4e5d", "#5c6172", "#747a8c", "#8e94a6"], lip_d=2.4,
                 desc="火山灰结壳：冷灰玄武岩壳夹熔岩裂纹（余烬发光）+ 浮石粉尘"),
    "xcrys": dict(td=td_xcrys, zh="晶岩地", en="CRYSTAL BED", wall=["#100c1c", "#191430", "#251d44", "#33285e", "#43367a"],
                  lip=["#1f4e70", "#2f7a9a", "#48b0c4", "#7ee0ec", "#c6f8ff"], lip_d=2.4,
                  desc="暗紫晶岩基岩：棱面碎块 + 青/紫晶簇碎屑（晶芯发光）"),
    "xsand": dict(td=td_xsand, zh="赤砂", en="RUST SAND", wall=["#2c130e", "#421a12", "#5a2418", "#74301f", "#8e3e28"],
                  lip=["#8c3e28", "#a94e30", "#c2603a", "#d67a4a", "#e89862"], lip_d=2.6,
                  desc="赭红赤砂：风成波纹 + 青绿矿砂粒 + 深色砾石与玻璃珠反光"),
    "xbio": dict(td=td_xbio, zh="菌毯", en="MYCO MAT", wall=["#0a1620", "#12242f", "#1c3644", "#284c5a", "#376572"],
                 lip=["#1e5e5c", "#2a8a80", "#3fb8a8", "#6ee0c8", "#b4f8e6"], lip_d=3.4,
                 desc="青蓝色菌毯：膜胞格纹 + 发光脉络与荧光囊（粉/琥珀/青）"),
}
MATS = ["xmoss", "xash", "xcrys", "xsand", "xbio"]
COL_MATS = ["xmoss", "xash", "xcrys", "xbio"]

_TD_CACHE = {}


def mat_td(mat, variant=0):
    key = (mat, variant)
    if key not in _TD_CACHE:
        _TD_CACHE[key] = FLAT_DEFS[mat]["td"](variant)
    return _TD_CACHE[key]


# ================================================================
# 平地
# ================================================================
def make_flat(mat, variant=0):
    td, tde = mat_td(mat, variant)
    cv = warp(td)
    em = emit_h(tde)
    return cv, em


# ================================================================
# 柱体（LV1..LV5）
# ================================================================
def make_column(mat, level, variant=0):
    lift = LIFT * level
    cv = new_canvas()
    em = np.zeros((CELL_H, CELL_W), bool)
    td, tde = mat_td(mat, 0)
    warp(td, dy=DY0 - lift, cv=cv)
    emit_h(tde, dy=DY0 - lift, em=em)
    d = FLAT_DEFS[mat]
    wp = [C(c) for c in d["wall"]]
    lp = [C(c) for c in d["lip"]]
    mi = MATS.index(mat)
    strata = pnoise(710 + mi, 8)
    detail = pnoise(730 + mi, 16)
    lipn = pnoise(750 + mi, 16)
    fine = pnoise(770 + mi, 32)
    lip_d = d["lip_d"]
    top_cy = CY - lift

    # 顶面靠前两条边内侧压一圈暗边（唇厚感）
    for y in range(DY0 - lift, DY0 - lift + H):
        for x in range(CELL_W):
            if not cv[y, x, 3]:
                continue
            xc = x + 0.5
            if xc >= 32:
                y_edge = (CY + 16 - lift) - (xc - 32) * 0.5
            else:
                y_edge = (CY - lift) + xc * 0.5
            dist = y_edge - (y + 0.5)
            if 0.0 <= dist < 1.8:
                cv[y, x, :3] = (cv[y, x, :3] * 0.80).astype(np.uint8)

    for side in ("SE", "SW"):
        shade = 0.72 if side == "SE" else 1.0
        x0, x1 = (32, 64) if side == "SE" else (0, 32)
        xoff = 0 if side == "SE" else 13
        for x in range(x0, x1):
            xc = x + 0.5
            y_top = (CY + 16 - lift) - (xc - 32) * 0.5 if side == "SE" else (CY - lift) + xc * 0.5
            y_start = int(math.ceil(y_top - 0.5))
            for y in range(y_start, y_start + lift):
                yc = y + 0.5
                dd = yc - y_top
                if dd < 0 or dd >= lift:
                    continue
                if not (0 <= y < CELL_H):
                    continue
                di = int(dd) % 64
                xi = (x + xoff + 7 * variant) % 64
                s = 0.62 * strata[di, xi] + 0.38 * detail[(di * 3) % 64, (xi * 2) % 64]
                vi = int(s > 0.30) + int(s > 0.52) + int(s > 0.72) + int(s > 0.88)
                col = wp[vi]
                glow = False
                # 材质专属峭壁细节
                if mat == "xash":
                    # 余烬裂纹：斜向等值线
                    cr = abs(detail[(di + xi * 2) % 64, (xi + 5) % 64] - 0.5)
                    if cr < 0.030 and dd > lip_d + 1:
                        col = mix(C("#ff8a2a"), C("#ffd27a"), 0.7 if cr < 0.012 else 0.0)
                        glow = cr < 0.014
                    elif cr < 0.045 and dd > lip_d + 1:
                        col = C("#5c2318")
                elif mat == "xcrys":
                    # 嵌在岩壁里的发光晶脉
                    cr = abs(detail[(di * 2 + xi) % 64, (xi * 3 + 7) % 64] - 0.5)
                    if cr < 0.035 and dd > lip_d + 1:
                        col = (86, 196, 224) if cr > 0.016 else (170, 244, 255)
                        glow = cr <= 0.020
                elif mat == "xbio":
                    # 横向软组织肋纹
                    rib = math.sin((dd * 1.15 + 0.6 * lipn[di, xi] * 3) * 1.6)
                    if rib < -0.55 and dd > lip_d:
                        col = mix(col, C("#0a1822"), 0.55)
                    elif rib > 0.80 and dd > lip_d + 1 and (xi % 9 in (0, 1)):
                        col = (120, 232, 205)
                        glow = True
                # 顶缘唇
                lj = lip_d + (lipn[(di * 2) % 64, xi] - 0.5) * 2.4 + 0.6
                if dd < lj:
                    ls = 0.55 * detail[(di * 2) % 64, (xi + 7) % 64] + 0.45 * fine[di, (xi * 3) % 64]
                    li = int(ls > 0.32) + int(ls > 0.58) + int(ls > 0.80) + int(ls > 0.92)
                    col = lp[li]
                    glow = False
                    if mat == "xmoss":
                        # 苔唇下垂的发光苔丝
                        if dd > lj - 1.6 and fine[di, (xi + 3) % 64] > 0.80:
                            col = (124, 240, 216)
                            glow = True
                    if dd >= lj - 1.0:
                        col = mix(col, wp[0], 0.35)
                f = shade * (1.0 - 0.15 * (dd / lift))
                if dd > lift - 2:
                    f *= 0.84
                cv[y, x, :3] = tuple(int(min(255, c * f)) for c in col)
                cv[y, x, 3] = 255
                if glow:
                    em[y, x] = True
    # 顶面按高度级提亮
    if level > 0:
        ty0 = DY0 - lift
        tmask = np.zeros((CELL_H, CELL_W), bool)
        tmask[ty0:ty0 + H, :] = DIAMOND
        cv[tmask, :3] = np.clip(cv[tmask, :3].astype(np.float32) * HEIGHT_TINT[level], 0, 255).astype(np.uint8)
    return cv, em


# ================================================================
# 酸液池（4 帧）
# ================================================================
ACID = ["#0a2f2c", "#0f4a3e", "#176a52", "#249066", "#3ab87a", "#6fe09a", "#c4ffb4"]


def make_acid(frame):
    cv = new_canvas()
    em = np.zeros((CELL_H, CELL_W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    # 映射到周期 u,v（沿菱形两条边）
    u = (((xx + 0.5 - CX) / (W / 2)) + ((yy + 0.5 - (DY0 + H / 2)) / (H / 2))) / 2 * W % 64
    v = (((yy + 0.5 - (DY0 + H / 2)) / (H / 2)) - ((xx + 0.5 - CX) / (W / 2))) / 2 * W % 64
    ph = frame / 4.0 * 2 * math.pi
    # 缓慢旋转的涡流
    sw = fbm([6100, 6101, 6102], [(3, 0.5), (6, 0.3), (12, 0.2)])
    # 在周期域里平移噪声来模拟流动，再按菱形采样到 32×64
    sw_r = np.roll(np.roll(sw, frame * 4, axis=1), -frame * 2, axis=0)
    sw2 = sw_r[SV, SU]
    wave = np.sin((u * 0.22 + v * 0.12) * 2 + ph * 1.0 + sw2 * 6.0) * 0.5 + 0.5
    val = 0.55 * sw2 + 0.45 * wave
    td = ramp(val, ACID, [0.22, 0.40, 0.56, 0.70, 0.83, 0.93])
    # 中心亮、边缘深（池深）
    edge = np.clip(np.abs(xx + 0.5 - CX) / (W / 2) + np.abs(yy + 0.5 - (DY0 + H / 2)) / (H / 2), 0, 1.2)
    td = np.clip(td.astype(np.float32) * (1.08 - 0.42 * edge[..., None] ** 1.5), 0, 255).astype(np.uint8)
    # 高亮纹（发光能量纹）
    glowline = (val > 0.90) & (edge < 0.92)
    td[glowline] = (206, 255, 180)
    quad = np.zeros((H, W), bool)
    quad[glowline] = True
    # 气泡：每帧 6~8 个，随帧上浮/破裂
    rng = np.random.default_rng(6200)
    for i in range(9):
        bu, bv = rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85)
        r0 = rng.uniform(1.2, 2.6)
        # 菱形内坐标
        bx = CX + (bu - bv) * (W / 2)
        by = (DY0 + H / 2) + (bu + bv - 1.0) * (H / 2)
        cyc = (frame + i * 1.37) % 4.0
        rad = r0 * (0.55 + 0.20 * cyc)
        if cyc > 3.0:
            rad *= (4.0 - cyc) * 1.4  # 破裂收缩
        bx2 = bx + math.sin(ph + i) * 1.2
        by2 = by - cyc * 1.4
        dx = np.abs(xx + 0.5 - bx2)
        dy = np.abs(yy + 0.5 - by2)
        dist = np.sqrt(dx * dx + dy * dy)
        ringm = (dist <= rad) & (dist >= rad - 1.0)
        corem = dist < rad * 0.45
        quad[ringm & (edge < 0.98)] = False
        td[ringm & (edge < 0.98)] = (226, 255, 205)
        td[corem & (edge < 0.98)] = (120, 232, 150)
        quad[corem & (edge < 0.98)] = True
    region = cv[DY0:DY0 + H, CX - 32:CX + 32]
    region[DIAMOND, :3] = np.clip(td[DIAMOND], 0, 255).astype(np.uint8)
    region[DIAMOND, 3] = 255
    reg = em[DY0:DY0 + H, CX - 32:CX + 32]
    reg[DIAMOND] = quad[DIAMOND]
    return cv, em


# ================================================================
# 物件（PIL 矢量手绘 → 逻辑像素；返回 cv, em）
# ================================================================
def A(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), int(a))


def _shard(dr, dm, base, w, h, lean, c_light, c_dark, c_core, glow_w=2):
    """一根菱形截面晶柱：底中心 base=(x,y)，宽 w，高 h，顶端偏移 lean。"""
    bx, by = base
    tip = (bx + lean, by - h)
    rs = (bx + w * 0.5 + lean * 0.55, by - h * 0.58)
    ls = (bx - w * 0.5 + lean * 0.55, by - h * 0.58)
    dr.polygon([tip, rs, (bx, by), ls], fill=A(c_light))
    dr.polygon([tip, rs, (bx, by)], fill=A(c_dark))
    dr.line([ls, tip, rs], fill=A(c_core), width=1)
    dr.line([(bx, by), tip], fill=A(mix(c_light, c_core, 0.5)))
    # 发光内芯
    cx0 = bx + lean * 0.5
    cw = max(1.0, w * 0.22)
    dr.polygon([(cx0 + lean * 0.42, by - h * 0.92), (cx0 + cw, by - h * 0.5), (cx0, by - h * 0.12), (cx0 - cw, by - h * 0.5)],
               fill=A(c_core))
    dm.polygon([(cx0 + lean * 0.42, by - h * 0.92), (cx0 + cw, by - h * 0.5), (cx0, by - h * 0.12), (cx0 - cw, by - h * 0.5)],
               fill=255)


def _shadow(dr, x, y, rx, ry, a=92):
    dr.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(6, 5, 16, a))


def _stamp(dr, dm, pts, c, glow=False):
    dr.polygon(pts, fill=A(c))
    if glow:
        dm.polygon(pts, fill=255)


def _disc(dr, dm, x, y, r, c, glow=False):
    dr.ellipse([x - r, y - r, x + r, y + r], fill=A(c))
    if glow:
        dm.ellipse([x - r, y - r, x + r, y + r], fill=255)


def _line(dr, dm, pts, c, w=1, glow=False):
    dr.line(pts, fill=A(c), width=w)
    if glow:
        dm.line(pts, fill=255, width=w)


def obj_crystal_s():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 12, 4)
    _shard(dr, d2, (24, 129), 8, 15, -4, (70, 176, 214), (40, 118, 168), (150, 246, 255))
    _shard(dr, d2, (40, 129), 8, 18, 5, (150, 120, 232), (94, 70, 180), (232, 210, 255))
    _shard(dr, d2, (32, 130), 11, 25, 1, (96, 220, 234), (52, 152, 196), (214, 255, 255))
    _disc(dr, d2, 26, 122, 0.9, (220, 255, 255), True)
    _disc(dr, d2, 41, 120, 0.8, (240, 225, 255), True)
    return im, dm


def obj_crystal_l():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 20, 6, a=104)
    # 后排小晶柱
    _shard(dr, d2, (13, 128), 8, 22, -4, (70, 170, 208), (40, 116, 164), (140, 240, 255))
    _shard(dr, d2, (52, 128), 8, 26, 6, (142, 114, 224), (88, 64, 172), (228, 204, 255))
    _shard(dr, d2, (23, 130), 11, 40, -5, (74, 188, 224), (44, 128, 178), (160, 248, 255))
    _shard(dr, d2, (43, 130), 11, 46, 5, (156, 126, 236), (96, 72, 186), (236, 216, 255))
    _shard(dr, d2, (32, 131), 15, 64, 1, (104, 226, 240), (54, 156, 200), (226, 255, 255))
    # 碎晶与辉光点
    _shard(dr, d2, (10, 131), 5, 10, -2, (60, 150, 190), (36, 100, 146), (120, 230, 250))
    _shard(dr, d2, (55, 131), 5, 12, 2, (130, 104, 210), (80, 58, 160), (220, 200, 255))
    for (x, y, r) in [(28, 96, 1.0), (36, 80, 1.0), (22, 112, 0.8), (45, 104, 0.9), (38, 118, 0.8)]:
        _disc(dr, d2, x, y, r, (230, 255, 255), True)
    return im, dm


def obj_shroom_a():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 13, 4)
    shrooms = [(24, 129, 15, 6.5, (44, 196, 184), (24, 128, 132)), (38, 130, 12, 5.0, (150, 110, 230), (90, 64, 170)),
               (31, 130, 20, 8.0, (56, 214, 196), (28, 142, 142))]
    for (x, y, h, r, capc, capd) in shrooms:
        # 菌柄
        dr.rounded_rectangle([x - r * 0.30, y - h, x + r * 0.30, y + 1], radius=1.4, fill=A((206, 214, 232)))
        dr.line([(x + r * 0.30, y - h + 1), (x + r * 0.30, y + 1)], fill=A((150, 158, 186)))
        # 菌盖（半球）
        dr.pieslice([x - r, y - h - r * 0.95, x + r, y - h + r * 0.80], 180, 360, fill=A(capd))
        dr.pieslice([x - r, y - h - r * 0.95, x + r, y - h + r * 0.26], 180, 360, fill=A(capc))
        dr.ellipse([x - r, y - h - r * 0.62, x + r, y - h + r * 0.30], fill=A(mix(capd, (10, 24, 30), 0.35)))
        dr.line([(x - r, y - h + r * 0.26), (x - r * 0.4, y - h - r * 0.42), (x + r * 0.5, y - h - r * 0.50)], fill=A(mix(capc, (255, 255, 255), 0.35)))
        # 发光斑点
        for (fx, fy, rr) in [(-0.42, -0.42, 1.1), (0.18, -0.58, 0.9), (0.46, -0.30, 0.8)]:
            _disc(dr, d2, x + fx * r, y - h + fy * r, rr, (240, 255, 225), True)
        d2.pieslice([x - r, y - h - r * 0.95, x + r, y - h + r * 0.26], 180, 360, fill=40)
    return im, dm


def obj_shroom_b():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 130, 21, 6, a=110)
    # 弯曲粗菌柄
    stem = [(26, 130), (24, 118), (25, 104), (28, 94), (35, 94), (37, 104), (38, 118), (36, 130)]
    dr.polygon(stem, fill=A((198, 196, 228)))
    dr.polygon([(28, 94), (35, 94), (37, 104), (38, 118), (36, 130), (33, 130), (34, 118), (33, 104)], fill=A((146, 138, 186)))
    dr.line([(27, 124), (27, 108), (29, 97)], fill=A((232, 228, 248)))
    # 菌环
    dr.ellipse([21, 102, 43, 110], fill=A((120, 110, 170)))
    dr.ellipse([22, 101, 42, 107], fill=A((176, 168, 220)))
    # 大菌盖：深紫底 + 洋红亮面 + 青色发光斑
    dr.pieslice([8, 66, 58, 118], 180, 360, fill=A((86, 44, 146)))
    dr.pieslice([9, 67, 57, 104], 180, 360, fill=A((152, 78, 220)))
    dr.pieslice([14, 68, 52, 96], 190, 320, fill=A((196, 120, 248)))
    # 菌盖底（菌褶）
    dr.ellipse([10, 90, 56, 104], fill=A((54, 26, 96)))
    for gx in range(14, 54, 4):
        dr.line([(gx, 94), (32 + (gx - 32) * 0.3, 101)], fill=A((98, 56, 156)))
    dr.arc([9, 66, 57, 104], 0, 180, fill=A((226, 170, 255)))
    # 发光斑点
    for (x, y, r, c) in [(22, 78, 2.4, (140, 250, 238)), (33, 73, 2.0, (160, 252, 244)), (43, 80, 2.2, (255, 150, 214)),
                         (28, 86, 1.5, (255, 214, 130)), (48, 88, 1.4, (140, 250, 238)), (16, 88, 1.3, (255, 150, 214))]:
        _disc(dr, d2, x, y, r, c, True)
        _disc(dr, d2, x - 0.4, y - 0.4, r * 0.45, (255, 255, 240), True)
    d2.pieslice([10, 67, 56, 100], 180, 360, fill=52)
    # 飘落的孢子光点
    for (x, y) in [(12, 104), (50, 108), (44, 116), (18, 118), (30, 62)]:
        _disc(dr, d2, x, y, 0.8, (180, 255, 235), True)
    return im, dm


def obj_tendril():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 13, 4)
    # 三根卷须：底部从土里钻出，向上螺旋
    specs = [(26, 129, 1.00, 0), (36, 130, 0.80, 1.8), (31, 130, 1.18, 3.2)]
    for (bx, by, sc, ph) in specs:
        pts = []
        n = 46
        for i in range(n):
            t = i / (n - 1)
            ang = ph + t * 3.4
            rad = (1 - t) * (9.5 * sc) + 1.2
            px = bx + math.cos(ang) * rad * 0.55 + 2.5 * sc * t
            py = by - t * 40 * sc - 3 * sc
            pts.append((px, py))
        for i in range(len(pts) - 1):
            t = i / (len(pts) - 1)
            w = max(1, int(round((3.4 - 2.4 * t) * sc)))
            c = mix((18, 70, 78), (64, 196, 172), t ** 0.8)
            if t > 0.8:
                c = mix((64, 196, 172), (170, 250, 226), (t - 0.8) / 0.2)
            dr.line([pts[i], pts[i + 1]], fill=A(c), width=w)
            if t > 0.72:
                d2.line([pts[i], pts[i + 1]], fill=255, width=max(1, w - 1))
        # 吸盘发光点
        for i in range(6, len(pts) - 2, 6):
            t = i / (len(pts) - 1)
            if t < 0.85:
                _disc(dr, d2, pts[i][0], pts[i][1], 0.9, (255, 150, 210), True)
        # 顶端发光球
        tx, ty = pts[-1]
        _disc(dr, d2, tx, ty, 2.4 * sc, (120, 240, 224), True)
        _disc(dr, d2, tx - 0.4, ty - 0.5, 1.2 * sc, (240, 255, 250), True)
    return im, dm


def obj_pod():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 17, 5)
    # 根须
    for i in range(7):
        ang = -2.6 + i * 0.5
        x1 = 32 + math.cos(ang) * 15
        y1 = 128 + math.sin(ang) * 4.5 + 2
        dr.line([(32 + math.cos(ang) * 6, 126), (x1, y1)], fill=A((40, 76, 70)), width=1)
    pods = [(21, 126, 6.5, 10.0, (255, 178, 74), (120, 70, 26)), (43, 126, 6.0, 9.2, (110, 224, 170), (30, 110, 92)),
            (32, 127, 8.0, 12.6, (255, 214, 96), (130, 80, 26))]
    for (x, y, rx, ry, c, cd) in pods:
        # 蛋形荚体
        dr.ellipse([x - rx, y - ry, x + rx, y], fill=A(cd))
        dr.ellipse([x - rx + 0.6, y - ry + 0.6, x + rx - 2.2, y - 1.2], fill=A(c))
        dr.ellipse([x - rx + 1.6, y - ry + 1.6, x - 0.5, y - ry * 0.52], fill=A(mix(c, (255, 255, 255), 0.55)))
        # 发光裂缝
        _line(dr, d2, [(x - rx * 0.35, y - ry * 0.62), (x, y - ry * 0.36), (x + rx * 0.32, y - ry * 0.56)], (255, 250, 220), 1, True)
        _line(dr, d2, [(x, y - ry * 0.36), (x + 0.5, y - ry * 0.12)], (255, 244, 200), 1, True)
        d2.ellipse([x - rx + 2, y - ry + 2, x + rx - 2.5, y - 2.5], fill=30)
    # 底部藓团
    for (x, y, r) in [(18, 128, 2.0), (46, 128, 2.2), (32, 129, 2.6)]:
        _disc(dr, d2, x, y, r, (26, 84, 82))
    return im, dm


def obj_obelisk():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 130, 19, 6, a=110)
    # 基座碎石
    for (pts, c) in [([(16, 130), (22, 126), (27, 128), (25, 131), (17, 132)], (40, 36, 66)),
                     ([(38, 131), (42, 126), (50, 128), (50, 131), (42, 133)], (34, 30, 58)),
                     ([(26, 131), (30, 128), (37, 129), (36, 132)], (50, 46, 80))]:
        dr.polygon(pts, fill=A(c))
    # 主碑体（向左微倾的梯形石板）
    front = [(24, 130), (22, 104), (28, 76), (36, 74), (42, 100), (42, 130)]
    dr.polygon(front, fill=A((39, 34, 70)))
    # 受光左面
    dr.polygon([(24, 130), (22, 104), (28, 76), (33, 76), (28, 104), (30, 130)], fill=A((62, 56, 104)))
    # 右侧暗面
    dr.polygon([(36, 74), (42, 100), (42, 130), (37, 130), (36, 102), (34, 78)], fill=A((24, 20, 46)))
    # 碑顶缺口
    dr.polygon([(28, 76), (30, 70), (34, 74), (33, 78)], fill=A((50, 44, 88)))
    # 发光符文（两列短划）
    for i, yy0 in enumerate((82, 90, 98, 106, 114)):
        w = 3 if i % 2 == 0 else 2
        _line(dr, d2, [(28.5, yy0), (28.5 + w, yy0)], (120, 244, 238), 1, True)
        _line(dr, d2, [(28.5, yy0), (28.5, yy0 + 2)], (120, 244, 238), 1, True)
        _line(dr, d2, [(35.5 - (i % 2), yy0 + 1.5), (38.0 - (i % 2), yy0 + 1.5)], (255, 140, 210), 1, True)
    # 斜向发光裂纹
    _line(dr, d2, [(36, 76), (34, 88), (38, 96), (36, 110)], (140, 250, 240), 1, True)
    # 碑顶光晕
    _disc(dr, d2, 33, 68, 1.6, (170, 250, 250), True)
    # 地面辉光点
    for (x, y) in [(20, 126), (46, 129), (30.5, 128)]:
        _disc(dr, d2, x, y, 0.9, (120, 240, 238), True)
    return im, dm


def obj_spore_grass():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    d2 = ImageDraw.Draw(dm)
    _shadow(dr, 32, 129, 10, 3, a=74)
    rng = np.random.default_rng(777)
    stalks = [(-9, 12, 1), (-5, 17, 0), (-1, 21, 1), (3, 15, 2), (7, 18, 0), (10, 11, 2), (1, 10, 2), (-3, 8, 0)]
    for (dx, h, ci) in stalks:
        bx = 32 + dx
        by = 130
        tipx = bx + dx * 0.22
        tipy = by - h
        col = mix((22, 84, 84), (56, 170, 156), 0.4 + 0.3 * rng.random())
        dr.line([(bx, by), (tipx, tipy)], fill=A(col), width=1)
        bulb = [(255, 170, 220), (150, 246, 230), (255, 208, 110)][ci]
        _disc(dr, d2, tipx, tipy, 1.6, bulb, True)
        _disc(dr, d2, tipx - 0.4, tipy - 0.4, 0.7, (255, 255, 245), True)
        # 叶
        dr.line([(bx, by - h * 0.4), (bx + (2 if dx > 0 else -2), by - h * 0.55)], fill=A((40, 130, 122)), width=1)
    return im, dm


OBJECTS = [
    ("crystal_s", obj_crystal_s, "rock", "小晶簇", "3 根青/紫小晶柱，晶芯发光"),
    ("crystal_l", obj_crystal_l, "rock", "晶柱群", "5 根高晶柱簇（最高 64px），晶芯发光 + 浮空辉点"),
    ("shroom_a", obj_shroom_a, "tree", "发光菇", "3 朵青/紫发光小蘑菇，菌盖斑点发光"),
    ("shroom_b", obj_shroom_b, "tree", "巨菇树", "粗菌柄 + 洋红大菌盖的巨菇，青色发光斑"),
    ("tendril", obj_tendril, "plant", "卷须", "3 根螺旋卷须，吸盘与顶端发光球"),
    ("pod", obj_pod, "plant", "孢子荚", "3 枚半埋孢子荚（琥珀/青绿），发光裂缝"),
    ("obelisk", obj_obelisk, "ruin", "异星碑", "斜立黑曜石碑，青/粉发光符文与裂纹"),
    ("spore_grass", obj_spore_grass, "plant", "孢草簇", "8 根细茎 + 发光孢球（粉/青/琥珀）"),
]


# ================================================================
# 汇总 / 布局 / 导出
# ================================================================
def build_sprites():
    """返回 list of dict(name, kind, mat, level, variant, cv, em, desc)"""
    out = []
    for mat in MATS:
        for v in range(4):
            cv, em = make_flat(mat, v)
            out.append(dict(name=f"{mat}_v{v}", kind="flat", mat=mat, level=0, variant=v, cv=cv, em=em,
                            desc=f"{FLAT_DEFS[mat]['zh']} · {['纹样 A', '纹样 B', '纹样 C', '纹样 D'][v]}"))
    for mat in COL_MATS:
        for lv in range(1, MAX_LEVEL + 1):
            cv, em = make_column(mat, lv, 0)
            out.append(dict(name=f"{mat}_h{lv}", kind="column", mat=mat, level=lv, variant=0, cv=cv, em=em,
                            desc=f"{FLAT_DEFS[mat]['zh']}台地 LV{lv}"))
    for f in range(4):
        cv, em = make_acid(f)
        out.append(dict(name=f"xacid_f{f}", kind="liquid", mat="xacid", level=0, variant=f, cv=cv, em=em,
                        desc=f"酸液池 · 第 {f + 1}/4 帧"))
    for (nm, fn, kind, zh, desc) in OBJECTS:
        im, dm = fn()
        arr = np.array(im, dtype=np.uint8)
        em = np.array(dm, dtype=np.uint8) > 0
        out.append(dict(name=nm, kind="object", objkind=kind, mat="obj", level=0, variant=0, cv=arr, em=em,
                        zh=zh, desc=desc))
    return out


def main():
    sprites = build_sprites()
    n = len(sprites)
    rows = (n + COLS - 1) // COLS
    AW, AH = COLS * CELL_W * SCALE, rows * CELL_H * SCALE
    atlas = np.zeros((AH, AW, 4), np.uint8)
    glow = np.zeros((AH, AW, 4), np.uint8)
    tiles = []
    for i, sp in enumerate(sprites):
        r, c = divmod(i, COLS)
        x, y = c * CELL_W * SCALE, r * CELL_H * SCALE
        big = np.repeat(np.repeat(sp["cv"], SCALE, axis=0), SCALE, axis=1)
        atlas[y:y + CELL_H * SCALE, x:x + CELL_W * SCALE] = big
        em = np.repeat(np.repeat(sp["em"], SCALE, axis=0), SCALE, axis=1) & (big[..., 3] > 0)
        g = np.zeros_like(big)
        g[..., :3] = big[..., :3]
        g[..., 3] = np.where(em, 255, 0)
        glow[y:y + CELL_H * SCALE, x:x + CELL_W * SCALE] = g
        tiles.append(dict(name=sp["name"], kind=sp["kind"], material=sp["mat"], level=sp["level"], variant=sp["variant"],
                          zh=sp.get("zh"), desc=sp["desc"], col=c, row=r,
                          cell=[x, y, CELL_W * SCALE, CELL_H * SCALE],
                          anchor=[x + CX * SCALE, y + CY * SCALE],
                          footprint=[x, y + DY0 * SCALE, W * SCALE, H * SCALE]))
    Image.fromarray(atlas, "RGBA").save(os.path.join(OUT, "alien_atlas.png"))
    Image.fromarray(glow, "RGBA").save(os.path.join(OUT, "alien_atlas_glow.png"))

    meta = {
        "name": "XENO TERRAIN atlas", "version": "1.0.0", "theme": "alien",
        "model": "平地(材质×4变体) + 柱体(材质×LV1..5) + 酸液池(4帧) + 物件；沿用 v6 投影契约：菱形 64×32 逻辑 / 128×64 图集，单元格 64×144 / 128×288，锚点 (64,256)，LV 抬升 32 图集 px",
        "size": [AW, AH], "cell": [CELL_W * SCALE, CELL_H * SCALE], "anchor": [CX * SCALE, CY * SCALE],
        "diamond": [W * SCALE, H * SCALE], "cols": COLS, "rows": rows, "count": n,
        "liftPerLevel": [LIFT * SCALE * k for k in range(MAX_LEVEL + 1)],
        "heightTint": [HEIGHT_TINT[k] for k in range(MAX_LEVEL + 1)],
        "image": "alien_atlas.png", "glowImage": "alien_atlas_glow.png",
        "materials": {m: {"zh": FLAT_DEFS[m]["zh"], "en": FLAT_DEFS[m]["en"], "desc": FLAT_DEFS[m]["desc"],
                          "flats": [f"{m}_v{v}" for v in range(4)],
                          "columns": ([f"{m}_h{k}" for k in range(1, MAX_LEVEL + 1)] if m in COL_MATS else [])}
                      for m in MATS},
        "liquid": {"zh": "酸液池", "frames": [f"xacid_f{k}" for k in range(4)], "fps": 6},
        "objects": [{"name": nm, "zh": zh, "kind": kind, "desc": desc} for (nm, fn, kind, zh, desc) in OBJECTS],
        "tiles": tiles,
    }
    with open(os.path.join(OUT, "alien_atlas.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print("atlas", AW, AH, "tiles", n)
    labeled(atlas, tiles)


def labeled(atlas, tiles):
    """联系表：深色底 + 每格名称/中文名。"""
    sc = 2
    cw, ch = CELL_W * SCALE, CELL_H * SCALE
    lab_h = 46
    cols = COLS
    rows = (len(tiles) + cols - 1) // cols
    pad = 10
    img = Image.new("RGB", (cols * (cw + pad) + pad, rows * (ch + lab_h + pad) + pad), (8, 12, 20))
    d = ImageDraw.Draw(img)
    try:
        f1 = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 20)
        f2 = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 15)
    except Exception:
        f1 = f2 = ImageFont.load_default()
    for t in tiles:
        x0 = pad + t["col"] * (cw + pad)
        y0 = pad + t["row"] * (ch + lab_h + pad)
        cell = atlas[t["cell"][1]:t["cell"][1] + ch, t["cell"][0]:t["cell"][0] + cw]
        tile_im = Image.fromarray(cell, "RGBA")
        img.paste(tile_im, (x0, y0), tile_im)
        d.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], outline=(26, 44, 60))
        d.text((x0 + 6, y0 + ch + 2), t["name"], font=f1, fill=(200, 246, 255))
        zh = t["zh"] or (FLAT_DEFS[t["material"]]["zh"] if t["kind"] != "liquid" else "酸液池")
        d.text((x0 + 6, y0 + ch + 24), f"{t['kind']} · {zh}", font=f2, fill=(150, 170, 190))
    img.save(os.path.join(OUT, "alien_labeled.png"))
    print("labeled", img.size)


if __name__ == "__main__":
    main()