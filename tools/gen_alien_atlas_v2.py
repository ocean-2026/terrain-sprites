#!/usr/bin/env python3
"""异星地表图集生成器 v2（XENO TERRAIN v2）。

在 v1（gen_alien_atlas.py）基础上扩充：
  + 冰层地形 `xice`（蓝白冰盖 / 冰壁柱体 / 冰锥簇 / 覆雪冰岩 / 冻棘丛）
  + 荒芜异星主题 5 材质：xrock 风蚀岩漠 / xdust 尘漠 / xrust 锈壤 / xbone 骨原 / xslag 熔渣地
      （各 4 平地 + LV1..5 柱体 + 物件：风蚀石柱/尖岩/巨兽肋骨/角兽颅骨/枯树/风滚枯灌/坠毁残骸/碎骨堆）
  + 水体 `xwater`（4 帧循环）+ 保留 `xacid`
  + 地块↔水交界过渡（岸线叠加层）：
      * 每种陆地材质 × 4 方向（nw/ne/sw/se）：`<mat>_sh_<edge>` —— 湿岸带 + 浪沫线 + 材质专属碎屑
        （xice 的岸带 = 碎冰屑 + 冰裂；xsand = 湿沙 + 砾石；xrock = 卵石滩 ……）
      * 水侧 × 4 方向：`xwater_foam_<edge>`（浪沫线）、`xwater_ice_<edge>`（贴着冰岸的浮冰块/碎冰）
  投影契约与 v1 相同：逻辑菱形 64×32 → 图集 128×64；单元格 64×144 → 128×288；
  锚点逻辑 (32,128) / 图集 (64,256)；LV 抬升 16 逻辑 px = 32 图集 px。

岸线叠加层的方向约定（与等距网格一致）：cellAnchor(c,r) = [PAD+(c-r)*64, PAD+224+(c+r)*32]
  邻居 (c, r-1) = 右上 → 边 "ne"（纹理空间 V=0 侧）
  邻居 (c+1, r) = 右下 → 边 "se"（纹理空间 U=64 侧）
  邻居 (c, r+1) = 左下 → 边 "sw"（纹理空间 V=64 侧）
  邻居 (c-1, r) = 左上 → 边 "nw"（纹理空间 U=0 侧）
叠放规则：陆地方块若某方向邻居是液体 → 先画陆地 tile，再叠 `<mat>_sh_<edge>`；
          液体方块若某方向邻居是陆地 → 先画液面，再叠 `xwater_ice_<edge>`（邻居是 xice）或 `xwater_foam_<edge>`。

用法：python3 gen_alien_atlas_v2.py    输出到 build/alien/（覆盖 v1 产物）
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_alien_atlas as V1  # noqa: E402
from gen_alien_atlas import (  # noqa: E402
    C, pnoise, fbm, ramp, mix, new_canvas, warp, emit_h, pdisc, A,
    _shard, _shadow, _stamp, _disc, _line, FLAT_DEFS, OBJECTS, make_flat, mat_td,
    W, H, CELL_W, CELL_H, DY0, CX, CY, SCALE, MAX_LEVEL, LIFT, HEIGHT_TINT,
    DIAMOND, SU, SV, COLS, OUT,
)

# ================================================================
# 1) 新材质俯视纹理
# ================================================================
ICE_BASE = ["#46748f", "#5f93b2", "#7eafc9", "#a0c9dd", "#c2dfee"]


def td_xice(variant=0):
    s = 6000 + 157 * variant
    base = fbm([s, s + 1, s + 2], [(4, 0.5), (9, 0.3), (18, 0.2)])
    td = ramp(base, ICE_BASE, [0.26, 0.46, 0.66, 0.84])
    em = np.zeros((64, 64), bool)
    # 冰裂：等值线（深缝 + 亮口）
    r1 = np.abs(fbm([s + 3, s + 4], [(5, 0.6), (11, 0.4)]) - 0.5)
    r2 = np.abs(fbm([s + 5, s + 6], [(9, 0.55), (19, 0.45)]) - 0.5)
    thr = [0.026, 0.034, 0.020, 0.030][variant % 4]
    crack = r1 < thr
    td[crack] = C("#35648a")
    td[r1 < thr * 0.42] = C("#244a6c")
    hi = (r1 >= thr) & (r1 < thr * 1.55)
    td[hi] = C("#d8f4ff")
    thin = (r2 < 0.016) & ~crack
    td[thin] = C("#4a7ea6")
    # 雪斑
    thr_s = [0.62, 0.68, 0.56, 0.66][variant % 4]
    snown = fbm([s + 7, s + 8], [(6, 0.6), (14, 0.4)])
    snow = (snown > thr_s) & ~crack
    td[snow] = C("#e6f6ff")
    soft = (snown > thr_s - 0.045) & (snown <= thr_s) & ~crack
    td[soft] = np.clip(td[soft].astype(np.float32) * 0.55 + 255 * 0.45, 0, 255).astype(np.uint8)
    rng = np.random.default_rng(s + 40)
    # 冰下气泡（环 + 亮芯）
    for _ in range([8, 12, 6, 10][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        r = rng.uniform(1.0, 2.2)
        m = pdisc(u, v, r)
        td[m] = C("#cdeaf8")
        m2 = pdisc(u, v, r * 0.55)
        td[m2] = C("#f2fcff")
        em |= pdisc(u - r * 0.3, v - r * 0.3, 0.6) & m2
    # 晶面高光点
    for _ in range([4, 6, 3, 5][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        m = pdisc(u, v, 0.8)
        td[m] = (235, 252, 255)
        em |= m
    return td, em


ROCK_BASE = ["#403a32", "#514a3f", "#665b4d", "#7c6f5d", "#928470"]


def td_xrock(variant=0):
    s = 7000 + 163 * variant
    yy, xx = np.mgrid[0:64, 0:64]
    lay = fbm([s, s + 1, s + 2], [(4, 0.5), (8, 0.3), (16, 0.2)])
    band = lay + 0.05 * np.sin((yy + xx * 0.35) * 0.9 + variant)
    td = ramp(band, ROCK_BASE, [0.28, 0.46, 0.64, 0.82])
    # 风蚀沟槽（斜向平行细纹）
    groove = np.sin((xx * 0.62 + yy * 0.38) * 2.0 + fbm([s + 3], [(6, 1.0)]) * 9.0)
    gm = groove < -0.82
    td[gm] = (td[gm].astype(np.float32) * 0.72).astype(np.uint8)
    gh = groove > 0.86
    td[gh] = np.clip(td[gh].astype(np.float32) * 1.12 + 6, 0, 255).astype(np.uint8)
    # 裂缝
    r = np.abs(fbm([s + 4, s + 5], [(6, 0.6), (12, 0.4)]) - 0.5)
    td[r < 0.020] = C("#2a231d")
    # 砾石
    rng = np.random.default_rng(s + 50)
    for _ in range([7, 10, 5, 9][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        rr = rng.uniform(1.0, 2.3)
        td[pdisc(u, v, rr)] = C("#51463b")
        td[pdisc(u - 0.6, v - 0.6, rr * 0.55)] = C("#8c7f69")
        td[pdisc(u + rr * 0.5, v + rr * 0.5, rr * 0.5)] = C("#2e2721")
    return td, np.zeros((64, 64), bool)


DUST_BASE = ["#726a57", "#897f68", "#a0947a", "#b6aa8d", "#cbbf9f"]


def td_xdust(variant=0):
    s = 8000 + 167 * variant
    yy, xx = np.mgrid[0:64, 0:64]
    wob = fbm([s, s + 1], [(4, 0.6), (8, 0.4)])
    k = [0.26, 0.38, 0.20, 0.32][variant % 4]
    band = np.sin((yy * k + xx * 0.09) + wob * 6.5 + [0.4, 1.7, 2.6, 0.9][variant % 4]) * 0.5 + 0.5
    band = band + (fbm([s + 2, s + 3], [(10, 0.5), (24, 0.5)]) - 0.5) * 0.30
    td = ramp(band, DUST_BASE, [0.26, 0.46, 0.64, 0.80])
    rng = np.random.default_rng(s + 30)
    for _ in range([10, 14, 7, 12][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        rr = rng.uniform(0.8, 1.7)
        td[pdisc(u, v, rr)] = C("#5b5243")
        td[pdisc(u - 0.4, v - 0.4, rr * 0.5)] = C("#9c917a")
    for _ in range([7, 4, 9, 6][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        td[pdisc(u, v, 0.9) | pdisc(u + 1.4, v, 0.7)] = (232, 224, 200)
    r = np.abs(fbm([s + 4, s + 5], [(7, 0.6), (14, 0.4)]) - 0.5)
    td[r < 0.012] = C("#4c4335")
    return td, np.zeros((64, 64), bool)


RUST_BASE = ["#3a1a12", "#512418", "#6a3120", "#833f27", "#974c30"]


def td_xrust(variant=0):
    s = 9000 + 173 * variant
    base = fbm([s, s + 1, s + 2], [(4, 0.5), (9, 0.3), (18, 0.2)])
    td = ramp(base, RUST_BASE, [0.26, 0.46, 0.66, 0.84])
    qq = fbm([s + 3, s + 4], [(5, 0.6), (11, 0.4)])
    q = np.floor(qq * 7).astype(int)
    edge = (q != np.roll(q, 1, 0)) | (q != np.roll(q, 1, 1))
    td[edge] = C("#1c0c08")
    # 裂块受光边（向下/向右偏移一格的边界）
    e2 = (q != np.roll(q, -1, 0)) | (q != np.roll(q, -1, 1))
    td[e2 & ~edge & (base > 0.58)] = C("#8a4a2c")
    # 锈斑亮块
    rn = fbm([s + 5, s + 6], [(8, 0.55), (18, 0.45)])
    td[rn > [0.78, 0.72, 0.82, 0.74][variant % 4]] = C("#b0603a")
    td[rn > 0.90] = C("#cc7a44")
    rng = np.random.default_rng(s + 60)
    for _ in range([9, 6, 12, 8][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        rr = rng.uniform(0.9, 2.0)
        td[pdisc(u, v, rr)] = C("#2a1410")
        td[pdisc(u - 0.5, v - 0.5, rr * 0.45)] = C("#5a3a30")
    return td, np.zeros((64, 64), bool)


BONE_BASE = ["#5f5848", "#7a715e", "#968c75", "#b0a68d", "#c8bda1"]


def td_xbone(variant=0):
    s = 10000 + 179 * variant
    yy, xx = np.mgrid[0:64, 0:64]
    base = fbm([s, s + 1, s + 2], [(4, 0.5), (9, 0.3), (18, 0.2)])
    td = ramp(base, BONE_BASE, [0.26, 0.46, 0.66, 0.84])
    r = np.abs(fbm([s + 3, s + 4], [(5, 0.55), (11, 0.45)]) - 0.5)
    td[r < [0.022, 0.030, 0.018, 0.026][variant % 4]] = C("#3e382c")
    rng = np.random.default_rng(s + 40)
    # 骨片（周期包裹的小长条）
    for _ in range([10, 14, 7, 12][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(2.2, 4.6)
        wd = rng.uniform(0.7, 1.1)
        c, sn = math.cos(ang), math.sin(ang)
        dx = xx + 0.5 - u
        dy = yy + 0.5 - v
        dx = np.minimum(np.abs(dx), 64 - np.abs(dx)) * np.sign(dx)
        dy = np.minimum(np.abs(dy), 64 - np.abs(dy)) * np.sign(dy)
        a = dx * c + dy * sn
        b = -dx * sn + dy * c
        m = (np.abs(a) <= ln) & (np.abs(b) <= wd)
        td[m] = C("#e4d9bb")
        td[m & (b > 0.15)] = C("#f4ecd4")
        td[(np.abs(a) <= ln) & (np.abs(b) > wd) & (np.abs(b) <= wd + 0.8)] = C("#6b6250")
    for _ in range([5, 8, 3, 6][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        td[pdisc(u, v, rng.uniform(0.8, 1.4))] = C("#4a4335")
    return td, np.zeros((64, 64), bool)


SLAG_BASE = ["#15161c", "#20222a", "#2b2e37", "#3a3e4a", "#4d525f"]


def td_xslag(variant=0):
    s = 11000 + 181 * variant
    base = fbm([s, s + 1, s + 2], [(5, 0.5), (10, 0.3), (20, 0.2)])
    q = np.floor(base * 6).astype(int)
    td = ramp(base, SLAG_BASE, [0.28, 0.48, 0.68, 0.86])
    edge_dark = (q != np.roll(q, 1, 0)) | (q != np.roll(q, 1, 1))
    edge_hi = (q != np.roll(q, -1, 0)) | (q != np.roll(q, -1, 1))
    td[edge_dark] = C("#0a0b0f")
    td[edge_hi & ~edge_dark] = C("#6a7080")
    r = np.abs(fbm([s + 3, s + 4], [(5, 0.6), (11, 0.4)]) - 0.5)
    thr = [0.020, 0.028, 0.014, 0.024][variant % 4]
    crack = r < thr
    td[crack] = C("#a83e14")
    td[r < thr * 0.55] = C("#ff8a2a")
    em = np.zeros((64, 64), bool)
    hotp = r < thr * 0.35
    td[hotp] = C("#ffd27a")
    em |= hotp
    rng = np.random.default_rng(s + 70)
    for _ in range([10, 14, 6, 12][variant % 4]):
        u, v = rng.uniform(0, 64), rng.uniform(0, 64)
        td[pdisc(u, v, rng.uniform(0.7, 1.3))] = C("#5c6274")
        td[pdisc(u - 0.4, v - 0.4, 0.5)] = C("#9aa2b4")
    return td, em


NEW_FLATS = {
    "xice": dict(td=td_xice, zh="冰层", en="GLACIER ICE", wall=["#173650", "#235273", "#347296", "#4f97b8", "#74bcd8"],
                 lip=["#8cc4e0", "#b3dff2", "#d6f1fc", "#eefbff", "#ffffff"], lip_d=3.2,
                 desc="蓝白冰盖：冰裂纹与雪斑 + 冰下气泡 + 晶面反光（夜间弱荧光）"),
    "xrock": dict(td=td_xrock, zh="风蚀岩漠", en="WIND-CUT ROCK", wall=["#2a241d", "#3b3229", "#50443a", "#69594a", "#84735d"],
                  lip=["#6b5e4d", "#84755f", "#9c8c72", "#b5a488", "#cdbc9e"], lip_d=2.2,
                  desc="风蚀岩漠：层状砂岩 + 斜向风蚀沟槽 + 裂缝与砾石"),
    "xdust": dict(td=td_xdust, zh="尘漠", en="DUST FLAT", wall=["#4a4434", "#5e5642", "#766c53", "#8f8366", "#a99c7b"],
                  lip=["#a1957a", "#bdb192", "#d0c4a2", "#e0d5b4", "#eee5c8"], lip_d=3.0,
                  desc="尘漠：浅赭色粉尘波纹 + 砾石 + 碎骨屑 + 干裂细纹"),
    "xrust": dict(td=td_xrust, zh="锈壤", en="RUST SOIL", wall=["#2a110c", "#3e1a11", "#562517", "#73321d", "#8f4126"],
                  lip=["#7a3a22", "#9a4a2a", "#b85c34", "#d07a3c", "#e4984e"], lip_d=2.4,
                  desc="锈壤：暗红锈土干裂网格 + 亮锈斑 + 暗铁粒"),
    "xbone": dict(td=td_xbone, zh="骨原", en="BONE BARRENS", wall=["#3c372b", "#544d3d", "#6e6450", "#8a7e66", "#a6997e"],
                  lip=["#9c9179", "#b8ac92", "#d0c5a8", "#e2d8bc", "#f2ead2"], lip_d=2.6,
                  desc="骨原：钙质骨白硬壳 + 骨片碎屑 + 干裂与小孔洞"),
    "xslag": dict(td=td_xslag, zh="熔渣地", en="SLAG GLASS", wall=["#0b0c10", "#14161c", "#20232c", "#2f333e", "#424856"],
                  lip=["#343846", "#474d5c", "#5d6474", "#7a8294", "#9aa2b4"], lip_d=2.0,
                  desc="熔渣地：黑玻璃质棱面 + 余烬裂纹（发光）+ 玻璃渣亮点"),
}

# 把新材质登记进 v1 的全局表（v1 的 make_flat / mat_td / make_column 即可直接使用）
FLAT_DEFS.update(NEW_FLATS)
V1.MATS.extend(["xice", "xrock", "xdust", "xrust", "xbone", "xslag"])
V1.COL_MATS.extend(["xice", "xrock", "xdust", "xrust", "xbone", "xslag"])
MATS = list(V1.MATS)
COL_MATS = list(V1.COL_MATS)


# ================================================================
# 2) 柱体（v1 拷贝 + 新材质峭壁细节分支）
# ================================================================
def make_column_v2(mat, level, variant=0):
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

    # 顶面靠前两条边内侧压一圈暗边（唇厚感）
    for y in range(DY0 - lift, DY0 - lift + H):
        for x in range(CELL_W):
            if not cv[y, x, 3]:
                continue
            xc = x + 0.5
            y_edge = ((CY + 16 - lift) - (xc - 32) * 0.5) if xc >= 32 else ((CY - lift) + xc * 0.5)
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
                if mat == "xash":
                    cr = abs(detail[(di + xi * 2) % 64, (xi + 5) % 64] - 0.5)
                    if cr < 0.030 and dd > lip_d + 1:
                        col = mix(C("#ff8a2a"), C("#ffd27a"), 0.7 if cr < 0.012 else 0.0)
                        glow = cr < 0.014
                    elif cr < 0.045 and dd > lip_d + 1:
                        col = C("#5c2318")
                elif mat == "xcrys":
                    cr = abs(detail[(di * 2 + xi) % 64, (xi * 3 + 7) % 64] - 0.5)
                    if cr < 0.035 and dd > lip_d + 1:
                        col = (86, 196, 224) if cr > 0.016 else (170, 244, 255)
                        glow = cr <= 0.020
                elif mat == "xbio":
                    rib = math.sin((dd * 1.15 + 0.6 * lipn[di, xi] * 3) * 1.6)
                    if rib < -0.55 and dd > lip_d:
                        col = mix(col, C("#0a1822"), 0.55)
                    elif rib > 0.80 and dd > lip_d + 1 and (xi % 9 in (0, 1)):
                        col = (120, 232, 205)
                        glow = True
                # ---- v2 新材质峭壁 ----
                elif mat == "xice":
                    # 冰棱垂纹：竖向明暗条 + 斜向冰裂
                    vs = detail[(xi * 5) % 64, (di + 3) % 64]
                    if vs > 0.66 and dd > lip_d:
                        col = mix(col, C("#c6ecfa"), 0.55)
                    elif vs < 0.30 and dd > lip_d:
                        col = mix(col, C("#12304a"), 0.42)
                    cr = abs(detail[(di * 2 + xi) % 64, (xi * 2 + 11) % 64] - 0.5)
                    if cr < 0.024 and dd > lip_d + 1:
                        col = (196, 236, 250)
                        glow = cr < 0.010
                elif mat == "xrock":
                    # 水平层理（明暗带）+ 竖向节理裂缝
                    bandv = math.sin(dd * 0.95 + strata[di, xi] * 4.0)
                    if bandv > 0.55:
                        col = mix(col, C("#a99a82"), 0.30)
                    elif bandv < -0.55:
                        col = mix(col, C("#2a231c"), 0.40)
                    if detail[di, (xi * 4) % 64] < 0.20 and dd > lip_d + 1 and (xi % 3 == 0):
                        col = C("#221c16")
                elif mat == "xdust":
                    # 风蚀沙帘（软竖向流纹）
                    fs = fine[di, (xi * 2) % 64]
                    if fs > 0.62 and dd > lip_d:
                        col = mix(col, C("#d8cca9"), 0.36)
                    elif fs < 0.30 and dd > lip_d:
                        col = mix(col, C("#514a39"), 0.28)
                elif mat == "xrust":
                    # 锈水垂痕 + 暗层带
                    st = detail[(xi * 4) % 64, di]
                    if st > 0.70 and dd > lip_d:
                        col = (192, 100, 52) if (xi % 5 != 0) else (226, 142, 72)
                    elif strata[di, xi] < 0.28 and dd > lip_d:
                        col = mix(col, C("#1c0c08"), 0.45)
                elif mat == "xbone":
                    # 骨柱竖棱（细长沟槽）+ 横向骨节
                    if (xi % 4 == 1) and dd > lip_d:
                        col = mix(col, C("#4e4738"), 0.45)
                    elif (xi % 4 == 2) and dd > lip_d:
                        col = mix(col, C("#ecdfc0"), 0.35)
                    if abs(math.sin(dd * 0.42 + strata[di, xi] * 2.0)) < 0.12 and dd > lip_d + 2:
                        col = mix(col, C("#5a5240"), 0.40)
                elif mat == "xslag":
                    # 玻璃棱面高光 + 余烬缝
                    if fine[(di * 2) % 64, (xi * 3) % 64] > 0.70 and dd > lip_d:
                        col = mix(col, C("#6e7688"), 0.45)
                    cr = abs(detail[(di + xi * 3) % 64, (xi * 2 + 9) % 64] - 0.5)
                    if cr < 0.016 and dd > lip_d + 2 and (xi % 2 == 0):
                        col = (255, 138, 42) if cr > 0.008 else (255, 210, 122)
                        glow = cr <= 0.008
                # 顶缘唇
                lj = lip_d + (lipn[(di * 2) % 64, xi] - 0.5) * 2.4 + 0.6
                if dd < lj:
                    ls = 0.55 * detail[(di * 2) % 64, (xi + 7) % 64] + 0.45 * fine[di, (xi * 3) % 64]
                    li = int(ls > 0.32) + int(ls > 0.58) + int(ls > 0.80) + int(ls > 0.92)
                    col = lp[li]
                    glow = False
                    if mat == "xmoss":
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
    if level > 0:
        ty0 = DY0 - lift
        tmask = np.zeros((CELL_H, CELL_W), bool)
        tmask[ty0:ty0 + H, :] = DIAMOND
        cv[tmask, :3] = np.clip(cv[tmask, :3].astype(np.float32) * HEIGHT_TINT[level], 0, 255).astype(np.uint8)
    return cv, em


# ================================================================
# 3) 水体 xwater（4 帧）
# ================================================================
WATER = ["#07202f", "#0c3048", "#123f60", "#1a5378", "#2470a0", "#3a94c0", "#8ed8ee", "#dff6ff"]


def make_water(frame):
    cv = new_canvas()
    em = np.zeros((CELL_H, CELL_W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    u = (((xx + 0.5 - CX) / (W / 2)) + ((yy + 0.5 - (DY0 + H / 2)) / (H / 2))) / 2 * W % 64
    v = (((yy + 0.5 - (DY0 + H / 2)) / (H / 2)) - ((xx + 0.5 - CX) / (W / 2))) / 2 * W % 64
    ph = frame / 4.0 * 2 * math.pi
    sw = fbm([6300, 6301, 6302], [(3, 0.5), (6, 0.3), (12, 0.2)])
    sw_r = np.roll(np.roll(sw, frame * 3, axis=1), frame * 2, axis=0)
    sw2 = sw_r[SV, SU]
    wave = np.sin((u * 0.20 - v * 0.14) * 2 + ph + sw2 * 6.5) * 0.5 + 0.5
    val = 0.52 * sw2 + 0.48 * wave
    td = ramp(val, WATER, [0.18, 0.34, 0.48, 0.60, 0.72, 0.82, 0.92])
    edge = np.clip(np.abs(xx + 0.5 - CX) / (W / 2) + np.abs(yy + 0.5 - (DY0 + H / 2)) / (H / 2), 0, 1.2)
    td = np.clip(td.astype(np.float32) * (1.06 - 0.38 * edge[..., None] ** 1.5), 0, 255).astype(np.uint8)
    # 浪尖亮纹
    crest = (val > 0.90) & (edge < 0.88)
    td[crest] = (214, 244, 255)
    quad = np.zeros((H, W), bool)
    quad[crest] = True
    # 涟漪环（细椭圆，随帧移动）
    rng = np.random.default_rng(6400)
    for i in range(6):
        bu, bv = rng.uniform(0.18, 0.82), rng.uniform(0.18, 0.82)
        bx = CX + (bu - bv) * (W / 2)
        by = (DY0 + H / 2) + (bu + bv - 1.0) * (H / 2)
        cyc = ((frame + i * 1.31) % 4.0) / 4.0
        rad = (1.6 + cyc * 5.0)
        dx = (xx + 0.5 - bx)
        dy = (yy + 0.5 - by) * 2.0
        dist = np.sqrt(dx * dx + dy * dy)
        ring = (np.abs(dist - rad) < 0.8) & (edge < 0.93)
        td[ring] = (150, 214, 240)
        quad[ring & (cyc < 0.55)] = True
    region = cv[DY0:DY0 + H, CX - 32:CX + 32]
    region[DIAMOND, :3] = np.clip(td[DIAMOND], 0, 255).astype(np.uint8)
    region[DIAMOND, 3] = 255
    reg = em[DY0:DY0 + H, CX - 32:CX + 32]
    reg[DIAMOND] = quad[DIAMOND]
    return cv, em


# ================================================================
# 4) 岸线过渡叠加层（纹理空间 64×64 RGBA → 菱形 warp）
# ================================================================
EDGE_NAMES = ["nw", "ne", "sw", "se"]
_ty, _tx = np.mgrid[0:64, 0:64]
_TU = _tx + 0.5
_TV = _ty + 0.5
EDGE_DIST = {"nw": _TU / 64.0, "se": (64.0 - _TU) / 64.0, "ne": _TV / 64.0, "sw": (64.0 - _TV) / 64.0}

SHORE = {
    "xmoss": dict(band=0.30, pal=["#12262e", "#1a3a42", "#245258", "#34706c"], rim=["#3f9e94", "#7ee0cc", "#d8fff4"], kind="moss", rim_w=2),
    "xash": dict(band=0.28, pal=["#1a1c24", "#262933", "#333744", "#454a58"], rim=["#5c6678", "#9aa6ba", "#e4ecf8"], kind="ash", rim_w=1),
    "xcrys": dict(band=0.28, pal=["#1a1630", "#262048", "#342c60", "#4a3e80"], rim=["#3f8ea8", "#7ad2e4", "#e0fbff"], kind="crys", rim_w=2),
    "xsand": dict(band=0.32, pal=["#3a1a14", "#50241a", "#6a3020", "#86402a"], rim=["#a88874", "#d8c0ac", "#fff4e6"], kind="sand", rim_w=2),
    "xbio": dict(band=0.30, pal=["#0e2028", "#163440", "#204a56", "#2e6470"], rim=["#2c9484", "#6ee0c8", "#c8fff0"], kind="bio", rim_w=2),
    "xice": dict(band=0.30, pal=["#8cc2de", "#6aa4c8", "#4682ac", "#2c6088"], rim=["#a8d8ec", "#dcf4ff", "#ffffff"], kind="ice", rim_w=3),
    "xrock": dict(band=0.28, pal=["#2a2620", "#3a352c", "#4e4739", "#625948"], rim=["#6e7c8c", "#a8b6c6", "#ecf4ff"], kind="pebble", rim_w=2),
    "xdust": dict(band=0.32, pal=["#544e3e", "#6a6250", "#80775f", "#9a9076"], rim=["#9c947c", "#c4bc9e", "#f2ecd8"], kind="dust", rim_w=2),
    "xrust": dict(band=0.28, pal=["#26120c", "#38201a", "#4a2a20", "#5e3628"], rim=["#9a6444", "#c89068", "#f2d4b4"], kind="rust", rim_w=1),
    "xbone": dict(band=0.28, pal=["#4a4436", "#605846", "#786e56", "#908468"], rim=["#a89e86", "#d0c6ac", "#f8f0dc"], kind="bone", rim_w=2),
    "xslag": dict(band=0.26, pal=["#14161c", "#20232c", "#2e323e", "#40465a"], rim=["#454c5c", "#6e778a", "#aab4c6"], kind="slag", rim_w=1),
}
SHORE_ORDER = ["xmoss", "xash", "xcrys", "xsand", "xbio", "xice", "xrock", "xdust", "xrust", "xbone", "xslag"]

WEDGE = {
    "foam": dict(band=0.17, pal=["#1a5378", "#2470a0", "#2f82ae", "#44a0c4"], rim=["#7cc4e0", "#c4ecfa", "#f4fbff"], rim_w=2),
    "ice": dict(band=0.17, pal=["#3c82a8", "#54a0c4", "#74bcdc", "#98d0e8"], rim=["#a8d8ec", "#dcf4ff", "#ffffff"], rim_w=3),
}


def _edge_pos(edge, s, t):
    """沿边坐标 s∈[0,1] × 离边距离 t∈[0,1] → 纹理空间 (u, v)。"""
    if edge == "nw":
        return (t * 64.0, s * 64.0)
    if edge == "se":
        return ((1.0 - t) * 64.0, s * 64.0)
    if edge == "ne":
        return (s * 64.0, t * 64.0)
    return (s * 64.0, (1.0 - t) * 64.0)   # sw


def _wrap(dr_fn, u, v, r):
    for dx in (-64, 0, 64):
        for dy in (-64, 0, 64):
            if -r <= u + dx <= 64 + r and -r <= v + dy <= 64 + r:
                dr_fn(u + dx, v + dy)


def _poly_wrap(dr, pts, fill, outline=None):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    r = max(max(xs) - min(xs), max(ys) - min(ys)) + 2
    for dx in (-64, 0, 64):
        for dy in (-64, 0, 64):
            if r + max(xs) + dx < 0 or min(xs) + dx - r > 64 or r + max(ys) + dy < 0 or min(ys) + dy - r > 64:
                continue
            dr.polygon([(p[0] + dx, p[1] + dy) for p in pts], fill=fill, outline=outline)


def _line_wrap(dr, pts, fill, width=1, joint="curve"):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for dx in (-64, 0, 64):
        for dy in (-64, 0, 64):
            if max(xs) + dx < -6 or min(xs) + dx > 70 or max(ys) + dy < -6 or min(ys) + dy > 70:
                continue
            dr.line([(p[0] + dx, p[1] + dy) for p in pts], fill=fill, width=width, joint=joint)


def _debris(kind, dr, d2, u, v, rng, rim):
    """在 (u,v) 处画一块材质专属的岸带碎屑；d2 为自发光掩码画布。"""
    if kind == "ice":
        r = rng.uniform(2.6, 5.6)
        n = int(rng.integers(4, 7))
        a0 = rng.uniform(0, math.pi)
        pts = [(u + math.cos(a0 + i * 2 * math.pi / n) * r * rng.uniform(0.56, 1.15),
                v + math.sin(a0 + i * 2 * math.pi / n) * r * rng.uniform(0.56, 1.15)) for i in range(n)]
        _poly_wrap(dr, [(p[0] + 1.0, p[1] + 1.3) for p in pts], A((22, 60, 88)))           # 暗影
        _poly_wrap(dr, pts, A(rim[0]), outline=A((30, 78, 110)))                             # 冰屑侧壁
        hi = [(u + (p[0] - u) * 0.66 - 0.7, v + (p[1] - v) * 0.66 - 0.8) for p in pts]
        _poly_wrap(dr, hi, A((244, 252, 255)))                                               # 顶面
        _poly_wrap(dr, [(u + (p[0] - u) * 0.30 - 0.3, v + (p[1] - v) * 0.30 - 0.4) for p in pts], A((255, 255, 255)))
        if rng.random() < 0.5:
            _disc(dr, d2, u - r * 0.3, v - r * 0.35, 0.7, (240, 252, 255), True)
    elif kind == "floe":
        # 水侧浮冰（较大）：暗蓝水影 + 冰体 + 亮顶
        r = rng.uniform(3.4, 7.6)
        n = int(rng.integers(5, 8))
        a0 = rng.uniform(0, math.pi)
        pts = [(u + math.cos(a0 + i * 2 * math.pi / n) * r * rng.uniform(0.60, 1.18),
                v + math.sin(a0 + i * 2 * math.pi / n) * r * rng.uniform(0.60, 1.18)) for i in range(n)]
        _poly_wrap(dr, [(p[0] + 1.6, p[1] + 2.0) for p in pts], A((8, 38, 62)))          # 水下投影
        _poly_wrap(dr, pts, A((176, 222, 240)), outline=A((18, 60, 92)))                 # 冰体（深水描边）
        hi = [(u + (p[0] - u) * 0.62 - 0.6, v + (p[1] - v) * 0.62 - 0.7) for p in pts]
        _poly_wrap(dr, hi, A((238, 251, 255)))                                           # 顶面雪白
        if rng.random() < 0.7:
            _disc(dr, d2, u - r * 0.2, v - r * 0.25, 0.7, (240, 252, 255), True)
    elif kind == "pebble":
        rx, ry = rng.uniform(1.3, 3.0), rng.uniform(1.0, 2.2)
        def f(x, y):
            dr.ellipse([x - rx, y - ry, x + rx, y + ry], fill=A((58, 56, 52)))
            dr.ellipse([x - rx + 0.5, y - ry + 0.4, x + rx * 0.5, y + ry * 0.3], fill=A((122, 120, 112)))
            dr.ellipse([x - rx * 0.5, y - ry * 0.6, x - rx * 0.05, y - ry * 0.15], fill=A((176, 176, 168)))
        _wrap(f, u, v, 4)
    elif kind == "moss":
        rr = rng.uniform(1.6, 2.8)
        def f(x, y):
            for (ox, oy, k) in ((0, 0, 1.0), (-rr * 0.7, rr * 0.3, 0.72), (rr * 0.75, rr * 0.25, 0.66)):
                dr.ellipse([x + ox - rr * k, y + oy - rr * k * 0.7, x + ox + rr * k, y + oy + rr * k * 0.7], fill=A((38, 110, 104)))
            dr.ellipse([x - rr * 0.6, y - rr * 0.55, x + rr * 0.1, y - rr * 0.05], fill=A((92, 200, 176)))
        _wrap(f, u, v, 5)
        if rng.random() < 0.45:
            _disc(dr, d2, u - 0.4, v - 0.4, 0.75, (150, 250, 230), True)
    elif kind == "bio":
        rr = rng.uniform(1.6, 2.6)
        def f(x, y):
            dr.ellipse([x - rr, y - rr * 0.8, x + rr, y + rr * 0.8], fill=A((26, 86, 92)))
            dr.ellipse([x - rr * 0.55, y - rr * 0.45, x + rr * 0.55, y + rr * 0.35], fill=A((70, 176, 164)))
            dr.ellipse([x - rr * 0.25, y - rr * 0.25, x + rr * 0.15, y + rr * 0.05], fill=A((190, 250, 232)))
        _wrap(f, u, v, 4)
        if rng.random() < 0.6:
            _disc(dr, d2, u, v, 0.8, (120, 240, 224), True)
    elif kind == "crys":
        r = rng.uniform(1.4, 2.6)
        def f(x, y):
            dr.polygon([(x, y - r), (x + r * 0.75, y), (x, y + r * 0.8), (x - r * 0.75, y)], fill=A((70, 150, 190)) if rng.random() < 0.5 else A((110, 86, 180)))
            dr.polygon([(x, y - r), (x + r * 0.2, y), (x - r * 0.3, y + r * 0.1)], fill=A((190, 240, 250)))
        _wrap(f, u, v, 4)
        _disc(dr, d2, u - 0.3, v - 0.3, 0.65, (190, 250, 255), True)
    elif kind == "sand":
        rr = rng.uniform(0.9, 1.8)
        def f(x, y):
            dr.ellipse([x - rr, y - rr * 0.75, x + rr, y + rr * 0.75], fill=A((52, 32, 26)))
            dr.ellipse([x - rr * 0.6, y - rr * 0.5, x + rr * 0.2, y + rr * 0.1], fill=A((128, 84, 62)))
        _wrap(f, u, v, 3)
    elif kind == "dust":
        rr = rng.uniform(0.9, 1.7)
        def f(x, y):
            dr.ellipse([x - rr, y - rr * 0.7, x + rr, y + rr * 0.7], fill=A((84, 78, 62)))
            dr.ellipse([x - rr * 0.5, y - rr * 0.45, x + rr * 0.3, y + rr * 0.2], fill=A((170, 162, 136)))
        _wrap(f, u, v, 3)
    elif kind == "ash":
        r = rng.uniform(1.0, 2.2)
        pts = [(u + math.cos(a) * r * rng.uniform(0.7, 1.1), v + math.sin(a) * r * 0.8 * rng.uniform(0.7, 1.1)) for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)]
        _poly_wrap(dr, pts, A((36, 40, 50)))
        _poly_wrap(dr, [(u + (p[0] - u) * 0.6 - 0.3, v + (p[1] - v) * 0.6 - 0.4) for p in pts], A((86, 94, 110)))
    elif kind == "rust":
        r = rng.uniform(1.2, 2.6)
        pts = [(u - r, v - r * 0.6), (u + r * 0.5, v - r), (u + r, v + r * 0.5), (u - r * 0.4, v + r)]
        _poly_wrap(dr, pts, A((118, 62, 34)))
        _poly_wrap(dr, [(u - r * 0.4, v - r * 0.2), (u + r * 0.3, v - r * 0.5), (u + r * 0.2, v + r * 0.2), (u - r * 0.3, v + r * 0.4)], A((208, 124, 62)))
    elif kind == "bone":
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(2.0, 4.2)
        c, sn = math.cos(ang), math.sin(ang)
        pts = [(u - c * ln - sn * 1.2, v - sn * ln + c * 1.2), (u + c * ln - sn * 1.2, v + sn * ln + c * 1.2),
               (u + c * ln + sn * 1.2, v + sn * ln - c * 1.2), (u - c * ln + sn * 1.2, v - sn * ln - c * 1.2)]
        _poly_wrap(dr, [(p[0] + 0.5, p[1] + 0.6) for p in pts], A((70, 62, 48)))
        _poly_wrap(dr, pts, A((236, 226, 200)))
        _poly_wrap(dr, [(u - c * ln * 0.8 - sn * 0.4 - 0.2, v - sn * ln * 0.8 + c * 0.4 - 0.3), (u + c * ln * 0.5 - sn * 0.4 - 0.2, v + sn * ln * 0.5 + c * 0.4 - 0.3),
                        (u + c * ln * 0.5 + sn * 0.2 - 0.2, v + sn * ln * 0.5 - c * 0.2 - 0.3), (u - c * ln * 0.8 + sn * 0.2 - 0.2, v - sn * ln * 0.8 - c * 0.2 - 0.3)], A((255, 250, 236)))
    elif kind == "slag":
        r = rng.uniform(1.4, 2.8)
        ang = rng.uniform(0, 2 * math.pi)
        p1 = (u + math.cos(ang) * r, v + math.sin(ang) * r)
        p2 = (u + math.cos(ang + 2.2) * r, v + math.sin(ang + 2.2) * r)
        p3 = (u + math.cos(ang + 4.1) * r * 0.8, v + math.sin(ang + 4.1) * r * 0.8)
        _poly_wrap(dr, [p1, p2, p3], A((18, 20, 26)))
        _poly_wrap(dr, [(u + (p1[0] - u) * 0.55, v + (p1[1] - v) * 0.55), (u + (p2[0] - u) * 0.55, v + (p2[1] - v) * 0.55),
                        (u + (p3[0] - u) * 0.4, v + (p3[1] - v) * 0.4)], A((80, 88, 104)))
    elif kind == "bubble":
        rr = rng.uniform(0.7, 1.5)
        dr.ellipse([u - rr, v - rr, u + rr, v + rr], outline=A(rim[2]), width=1)
        _disc(dr, d2, u - rr * 0.3, v - rr * 0.3, max(0.5, rr * 0.35), (240, 252, 255), True)


def make_shore_tex(mat, edge):
    """陆地一侧的岸线过渡（RGBA 64×64 纹理空间 + 自发光掩码）。"""
    sp = SHORE[mat]
    seed = 20000 + 97 * SHORE_ORDER.index(mat) + 13 * EDGE_NAMES.index(edge)
    t0 = EDGE_DIST[edge]
    wob = (pnoise(seed, 5) - 0.5) * 0.11 + (pnoise(seed + 1, 13) - 0.5) * 0.045
    t = t0 + wob
    band_w = sp["band"]
    inside = t < band_w
    pal = np.array([C(c) for c in sp["pal"]], np.uint8)
    vv = np.clip((band_w - t) / band_w, 0.0, 1.0)
    idx = (vv > 0.30).astype(int) + (vv > 0.55).astype(int) + (vv > 0.80).astype(int)
    rgb = pal[idx].astype(np.float32) * (0.88 + 0.24 * pnoise(seed + 2, 32))[..., None]
    td = np.zeros((64, 64, 4), np.uint8)
    td[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    inner_px = (band_w - t) * 64.0
    td[..., 3] = np.where(inside, np.clip(inner_px / 2.0, 0, 1) * 255, 0).astype(np.uint8)
    im = Image.fromarray(td, "RGBA")
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (64, 64), 0)
    d2 = ImageDraw.Draw(dm)
    rim = [C(c) for c in sp["rim"]]
    rng = np.random.default_rng(seed + 5)
    kind = sp["kind"]

    # 1) 岸边亮线（浪沫 / 碎冰渣线）：沿边一条起伏的亮带
    ns = 36
    wline = pnoise(seed + 3, 16)
    pts_a, pts_b = [], []
    for k in range(ns + 1):
        s = k / ns
        tt = 0.060 + 0.022 * math.sin(s * 6.283 * 3 + seed) + (wline[int((s * 63) % 64), 3] - 0.5) * 0.030
        pts_a.append(_edge_pos(edge, s, tt))
        pts_b.append(_edge_pos(edge, s, tt + 0.022))
    if kind in ("ice", "crys"):
        # 冰/晶：亮线做成断续的碎渣（短划）
        for k in range(0, ns, 2):
            if rng.random() < 0.80:
                _line_wrap(dr, [pts_a[k], pts_a[k + 1]], A(rim[0]), sp["rim_w"])
                _line_wrap(dr, [(pts_a[k][0] + 0.3, pts_a[k][1] + 0.3), (pts_a[k + 1][0] + 0.3, pts_a[k + 1][1] + 0.3)], A(rim[2]), 1)
                if rng.random() < 0.4:
                    d2.line([tuple(pts_a[k]), tuple(pts_a[k + 1])], fill=110, width=1)
    else:
        _line_wrap(dr, pts_a, A(rim[1]), sp["rim_w"])
        _line_wrap(dr, [(p[0], p[1] - 0.6) for p in pts_a], A(rim[2]), 1)
        if kind in ("moss", "bio"):
            for k in range(0, ns + 1, 3):
                if rng.random() < 0.5:
                    d2.line([tuple(pts_a[k]), tuple(pts_a[min(k + 1, ns)])], fill=140, width=1)
        else:
            # 碎沫：亮线外侧点几颗
            for k in range(0, ns + 1, 4):
                if rng.random() < 0.55:
                    x, y = pts_b[k]
                    dr.ellipse([x - 0.8, y - 0.8, x + 0.8, y + 0.8], fill=A(rim[2]))

    # 2) 碎屑
    n_deb = {"ice": 15, "pebble": 9, "moss": 8, "bio": 8, "crys": 8, "sand": 7, "dust": 8, "ash": 6, "rust": 7, "bone": 6, "slag": 8}[kind]
    for _ in range(n_deb):
        s = rng.uniform(0.0, 1.0)
        tt = rng.uniform(0.075, band_w - 0.035)
        u, v = _edge_pos(edge, s, tt)
        _debris(kind, dr, d2, u, v, rng, rim)
    # 微小碎粒
    for _ in range(n_deb):
        s = rng.uniform(0.0, 1.0)
        tt = rng.uniform(0.05, band_w - 0.02)
        u, v = _edge_pos(edge, s, tt)
        rr = rng.uniform(0.5, 1.0)
        c = rim[0] if rng.random() < 0.5 else rim[2]
        dr.ellipse([u - rr, v - rr, u + rr, v + rr], fill=A(c))
    return np.array(im, dtype=np.uint8), np.array(dm, dtype=np.uint8) > 0


def make_wedge_tex(kind, edge):
    """水侧的过渡叠加层：foam（浪沫）/ ice（碎冰浮块）。"""
    sp = WEDGE[kind]
    seed = 30000 + (71 if kind == "ice" else 37) + 17 * EDGE_NAMES.index(edge)
    t0 = EDGE_DIST[edge]
    wob = (pnoise(seed, 6) - 0.5) * 0.10 + (pnoise(seed + 1, 14) - 0.5) * 0.05
    t = t0 + wob
    band_w = sp["band"]
    inside = t < band_w
    pal = np.array([C(c) for c in sp["pal"]], np.uint8)
    vv = np.clip((band_w - t) / band_w, 0.0, 1.0)
    idx = (vv > 0.30).astype(int) + (vv > 0.55).astype(int) + (vv > 0.80).astype(int)
    rgb = pal[idx].astype(np.float32) * (0.90 + 0.20 * pnoise(seed + 2, 32))[..., None]
    td = np.zeros((64, 64, 4), np.uint8)
    td[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    inner_px = (band_w - t) * 64.0
    td[..., 3] = np.where(inside, np.clip(inner_px / 2.5, 0, 1) * 255, 0).astype(np.uint8)
    im = Image.fromarray(td, "RGBA")
    dr = ImageDraw.Draw(im)
    dm = Image.new("L", (64, 64), 0)
    d2 = ImageDraw.Draw(dm)
    rim = [C(c) for c in sp["rim"]]
    rng = np.random.default_rng(seed + 4)
    ns = 36
    wline = pnoise(seed + 3, 16)
    pts_a = []
    for k in range(ns + 1):
        s = k / ns
        tt = 0.050 + 0.020 * math.sin(s * 6.283 * 3 + seed) + (wline[int((s * 63) % 64), 5] - 0.5) * 0.028
        pts_a.append(_edge_pos(edge, s, tt))
    _line_wrap(dr, pts_a, A(rim[1]), sp["rim_w"])
    _line_wrap(dr, [(p[0], p[1] - 0.6) for p in pts_a], A(rim[2]), 1)
    for k in range(0, ns + 1, 3):
        if rng.random() < 0.5:
            d2.line([tuple(pts_a[k]), tuple(pts_a[min(k + 1, ns)])], fill=150, width=1)
    if kind == "foam":
        for _ in range(16):
            s, tt = rng.uniform(0, 1), rng.uniform(0.03, 0.15)
            u, v = _edge_pos(edge, s, tt)
            _debris("bubble", dr, d2, u, v, rng, rim)
        for _ in range(8):   # 碎沫白点
            s, tt = rng.uniform(0, 1), rng.uniform(0.02, 0.10)
            u, v = _edge_pos(edge, s, tt)
            rr = rng.uniform(0.6, 1.2)
            dr.ellipse([u - rr, v - rr, u + rr, v + rr], fill=A((232, 248, 255)))
    else:   # ice：浮冰 + 碎冰渣
        for _ in range(9):
            s, tt = rng.uniform(0.02, 0.98), rng.uniform(0.10, 0.36)
            u, v = _edge_pos(edge, s, tt)
            _debris("floe", dr, d2, u, v, rng, rim)
        for _ in range(30):
            s, tt = rng.uniform(0, 1), rng.uniform(0.03, 0.42)
            u, v = _edge_pos(edge, s, tt)
            rr = rng.uniform(0.9, 2.6)
            n = int(rng.integers(3, 6))
            a0 = rng.uniform(0, math.pi)
            pts = [(u + math.cos(a0 + i * 6.283 / n) * rr * rng.uniform(0.7, 1.1), v + math.sin(a0 + i * 6.283 / n) * rr * rng.uniform(0.7, 1.1)) for i in range(n)]
            _poly_wrap(dr, [(p[0] + 0.8, p[1] + 1.0) for p in pts], A((10, 44, 70)))
            _poly_wrap(dr, pts, A((176, 222, 240)) if rng.random() < 0.6 else A((222, 244, 252)), outline=A((22, 66, 98)))
            if rr > 1.5:
                _poly_wrap(dr, [(u + (p[0] - u) * 0.5 - 0.3, v + (p[1] - v) * 0.5 - 0.3) for p in pts], A((250, 254, 255)))
    return np.array(im, dtype=np.uint8), np.array(dm, dtype=np.uint8) > 0


def warp_rgba(td, dy=DY0):
    """RGBA 纹理 → 菱形叠加层（保留 alpha）。"""
    cv = new_canvas()
    sub = td[SV, SU]
    region = cv[dy:dy + H, CX - 32:CX + 32]
    a = DIAMOND & (sub[..., 3] > 0)
    region[a] = sub[a]
    return cv


# ================================================================
# 5) 荒芜异星 + 冰层物件（PIL 矢量手绘）
# ================================================================
def _new_obj():
    im = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 0))
    dm = Image.new("L", (CELL_W, CELL_H), 0)
    return im, ImageDraw.Draw(im), dm, ImageDraw.Draw(dm)


def _rock_spike(dr, bx, by, w, h, lean, cl, cd, chi):
    tip = (bx + lean, by - h)
    ls = (bx - w * 0.5 + lean * 0.45, by - h * 0.36)
    rs = (bx + w * 0.5 + lean * 0.5, by - h * 0.30)
    dr.polygon([tip, rs, (bx + w * 0.34, by), (bx - w * 0.05, by)], fill=A(cd))
    dr.polygon([tip, ls, (bx - w * 0.34, by), (bx - w * 0.05, by)], fill=A(cl))
    dr.line([ls, tip], fill=A(chi))
    dr.line([tip, (bx + lean * 0.3, by - h * 0.4)], fill=A(mix(cl, chi, 0.55)))


def obj_hoodoo():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 34, 131, 18, 5, a=104)
    for pts, c in [([(16, 131), (20, 127), (27, 129), (25, 133), (17, 134)], (58, 50, 40)),
                   ([(38, 132), (43, 126), (52, 129), (50, 133)], (48, 42, 34)),
                   ([(24, 132), (29, 128), (35, 130), (32, 134)], (68, 58, 46))]:
        dr.polygon(pts, fill=A(c))
    layers = [(119, 131, 10.0, (74, 64, 50), (44, 37, 28), (104, 92, 72)),
              (105, 120, 8.0, (86, 74, 56), (52, 44, 32), (118, 104, 80)),
              (93, 106, 6.5, (78, 68, 52), (46, 40, 30), (108, 96, 74)),
              (80, 94, 10.0, (92, 80, 62), (54, 46, 34), (128, 112, 86))]
    for (y0, y1, hw, cl, cd, chi) in layers:
        pts = [(32 - hw, y1), (32 - hw + 2, y0 + 2), (32 - hw * 0.55, y0), (32 + hw * 0.6, y0), (32 + hw, y0 + 3), (32 + hw - 2, y1)]
        dr.polygon(pts, fill=A(cd))
        dr.polygon([(32 - hw, y1 + 1), (32 - hw + 2, y0 + 2), (32 - hw * 0.55, y0), (32 - 1, y0), (32 - 2, y1 + 1)], fill=A(cl))
        dr.line([(32 - hw + 3, y0 + 3), (32 - 2, y0 + 2)], fill=A(chi))
        dr.line([(32 + 1, (y0 + y1) / 2), (32 + hw - 3, (y0 + y1) / 2 + 1)], fill=A(mix(cd, (0, 0, 0), 0.35)))
        dr.line([(32 - 2, y1 - 1), (32 + hw - 3, y1 - 1)], fill=A((30, 25, 19)))
    return im, dm


def obj_spire():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 130, 17, 5, a=110)
    dr.polygon([(14, 131), (20, 126), (30, 129), (26, 134), (16, 134)], fill=A((56, 48, 40)))
    dr.polygon([(38, 132), (44, 127), (52, 130), (50, 134)], fill=A((44, 38, 32)))
    _rock_spike(dr, 18, 129, 8, 30, -3, (96, 84, 68), (48, 40, 32), (156, 140, 116))
    _rock_spike(dr, 46, 129, 9, 36, 4, (88, 76, 62), (42, 36, 28), (148, 132, 108))
    _rock_spike(dr, 25, 125, 7, 42, -1, (78, 68, 54), (38, 32, 26), (134, 120, 98))
    _rock_spike(dr, 33, 130, 12, 74, 2, (104, 92, 74), (50, 42, 34), (170, 154, 128))
    dr.line([(33, 132), (31, 110), (34, 88), (35, 58)], fill=A((60, 50, 40)))
    return im, dm


def obj_ribcage():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 132, 25, 6, a=110)
    # 脊柱骨节
    for i in range(7):
        x = 12 + i * 6.8
        y = 131 - i * 0.5
        dr.ellipse([x - 3.2, y - 2.8, x + 3.2, y + 1.4], fill=A((110, 100, 82)))
        dr.ellipse([x - 2.6, y - 2.6, x + 2.2, y + 0.4], fill=A((212, 200, 170)))
        dr.ellipse([x - 1.0, y - 2.2, x + 0.8, y - 0.9], fill=A((246, 238, 214)))
    ribs = [(13, 9, 20), (22, 12, 27), (32, 14, 31), (42, 12, 27), (51, 9, 21)]
    for (rx, rw, rh) in ribs:
        pts = [(rx + math.cos(th) * rw, 131 - 3 - math.sin(th) * rh) for th in np.linspace(math.pi, 0, 17)]
        dr.line(pts, fill=A((104, 92, 72)), width=5, joint="curve")
        dr.line([(p[0], p[1] + 0.7) for p in pts], fill=A((196, 184, 152)), width=3, joint="curve")
        dr.line([(p[0] - 0.4, p[1] - 0.7) for p in pts], fill=A((242, 234, 210)), width=1, joint="curve")
        # 肋骨裂纹
        for k in (5, 9, 12):
            dr.line([pts[k], (pts[k][0] + 1.2, pts[k][1] + 1.4)], fill=A((110, 98, 78)), width=1)
    # 地面碎骨
    for (x, y) in [(8, 131), (56, 130), (60, 132)]:
        dr.line([(x, y), (x + 3, y - 2)], fill=A((222, 212, 186)), width=1)
    return im, dm


def obj_skull():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 131, 18, 5, a=110)
    # 角（先画，被颅骨盖住根部）
    for sgn in (-1, 1):
        bx, by = 32 + sgn * 13, 102
        pts = []
        for k in range(17):
            t = k / 16.0
            pts.append((bx + sgn * (11 * t + 5 * t * t), by - 24 * t + 12 * t * t))
        for k in range(16):
            t = k / 16.0
            w = max(1, int(round(4.4 * (1 - t) + 0.8)))
            c = mix((88, 76, 58), (216, 202, 170), t * 0.85)
            dr.line([pts[k], pts[k + 1]], fill=A(c), width=w)
            if k in (3, 7, 11):
                dr.line([pts[k], pts[k + 1]], fill=A((126, 110, 84)), width=max(1, w - 1))
    # 后颅 + 颅顶
    dr.ellipse([14, 95, 50, 127], fill=A((150, 138, 112)))
    dr.ellipse([16, 97, 48, 125], fill=A((214, 202, 172)))
    dr.ellipse([20, 99, 44, 118], fill=A((240, 232, 208)))
    # 吻部
    dr.polygon([(24, 117), (40, 117), (45, 127), (37, 132), (27, 132), (19, 127)], fill=A((198, 186, 156)))
    dr.polygon([(32, 118), (40, 118), (45, 127), (37, 132), (32, 132)], fill=A((160, 148, 122)))
    # 眼窝 + 反光
    dr.ellipse([21, 108, 31, 119], fill=A((24, 18, 16)))
    dr.ellipse([33, 108, 43, 119], fill=A((24, 18, 16)))
    dr.ellipse([23, 110, 26, 113], fill=A((86, 76, 66)))
    dr.ellipse([35, 110, 38, 113], fill=A((86, 76, 66)))
    # 鼻孔
    dr.polygon([(30, 121), (34, 121), (32, 126)], fill=A((30, 24, 20)))
    # 牙
    for tx in range(24, 41, 3):
        dr.polygon([(tx, 128), (tx + 2, 128), (tx + 1, 133)], fill=A((242, 234, 212)))
    # 裂纹
    dr.line([(27, 100), (29, 106), (27, 109)], fill=A((150, 138, 112)))
    dr.line([(38, 120), (36, 124)], fill=A((120, 108, 86)))
    return im, dm


def obj_deadtree():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 132, 15, 4.5, a=104)
    trunk = [(25, 133), (24, 118), (26, 102), (28, 88), (26, 76), (28, 64), (33, 64), (34, 78), (34, 92), (33, 108), (36, 120), (37, 133)]
    dr.polygon(trunk, fill=A((44, 36, 30)))
    dr.polygon([(25, 133), (24, 118), (26, 102), (28, 88), (26, 76), (28, 64), (31, 65), (30, 78), (31, 92), (30, 108), (31, 120), (31, 133)], fill=A((80, 68, 56)))
    dr.line([(27, 128), (27.5, 104), (30, 84), (29, 68)], fill=A((116, 100, 82)))
    dr.line([(33, 126), (32, 104), (32, 86), (32, 70)], fill=A((26, 20, 16)))
    for (pts, w) in [([(30, 76), (20, 66), (12, 62)], 2), ([(31, 82), (23, 73), (16, 76)], 2),
                     ([(33, 74), (42, 62), (50, 56)], 3), ([(33, 88), (42, 80), (50, 80)], 2),
                     ([(29, 70), (24, 54), (28, 45)], 2), ([(34, 72), (40, 48), (36, 38)], 2),
                     ([(46, 60), (55, 52), (58, 42)], 1), ([(25, 57), (18, 47), (20, 38)], 1),
                     ([(37, 45), (31, 34), (36, 26)], 1), ([(49, 80), (56, 86)], 1)]:
        dr.line(pts, fill=A((52, 42, 34)), width=w + 1, joint="curve")
        dr.line([(p[0] - 0.6, p[1] - 0.6) for p in pts], fill=A((90, 76, 60)), width=max(1, w - 1), joint="curve")
    # 根部碎石
    for (x, y, r) in [(22, 132, 2.4), (39, 133, 2.0), (30, 134, 3.0)]:
        dr.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.5], fill=A((56, 46, 36)))
    return im, dm


def obj_drybush():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 130, 14, 4.5, a=84)
    rng = np.random.default_rng(4242)
    cx, cy = 32, 117
    pts = [(cx + math.cos(a) * 13.5 * (0.35 + 0.65 * rng.random()), cy + math.sin(a) * 12.5 * (0.35 + 0.65 * rng.random()))
           for a in np.linspace(0, 2 * math.pi, 22, endpoint=False)]
    for i in range(len(pts)):
        for j in (i + 1, i + 4, i + 9):
            p, q = pts[i], pts[j % len(pts)]
            if abs(p[0] - q[0]) + abs(p[1] - q[1]) < 36:
                c = (110, 92, 58) if (i + j) % 3 else (152, 128, 82)
                dr.line([p, q], fill=A(c), width=1)
    for a in (0.3, 1.4, 2.5, 3.8, 5.0):
        px, py = cx + math.cos(a) * 14.0, cy + math.sin(a) * 13.0
        dr.line([(cx + math.cos(a) * 6, cy + math.sin(a) * 6), (px, py)], fill=A((176, 152, 100)), width=1)
    dr.ellipse([cx - 4, cy - 3, cx + 4, cy + 4], fill=A((70, 58, 38, 150)))
    for (x, y) in [(20, 131), (26, 130), (39, 130), (45, 131)]:
        dr.line([(x - 2, y + 1), (x + 2, y - 1)], fill=A((96, 80, 52)), width=1)
    return im, dm


def obj_wreck():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 131, 25, 5.5, a=110)
    hull = [(10, 132), (14, 104), (26, 92), (44, 94), (54, 110), (52, 132)]
    dr.polygon(hull, fill=A((52, 58, 68)))
    dr.polygon([(14, 104), (26, 92), (44, 94), (46, 104), (28, 102), (20, 112), (16, 132), (10, 132)], fill=A((86, 94, 106)))
    dr.polygon([(44, 94), (54, 110), (52, 132), (44, 132), (46, 112), (40, 102)], fill=A((34, 38, 46)))
    dr.polygon([(18, 116), (48, 108), (50, 115), (20, 123)], fill=A((214, 126, 44)))
    dr.line([(18, 116), (48, 108)], fill=A((252, 190, 98)))
    dr.line([(20, 123), (50, 115)], fill=A((126, 70, 26)))
    for (x, y) in [(24, 100), (32, 97), (40, 99), (22, 126), (40, 128)]:
        dr.rectangle([x, y, x + 1, y + 1], fill=A((152, 160, 172)))
    # 破口（露出内部）
    dr.polygon([(34, 104), (42, 103), (41, 110), (35, 111)], fill=A((18, 20, 24)))
    dr.polygon([(36, 105), (40, 104), (39, 107)], fill=A((120, 84, 44)))
    # 断裂支架
    dr.line([(50, 100), (58, 86), (61, 80)], fill=A((60, 66, 76)), width=3, joint="curve")
    dr.line([(49, 99), (57, 85)], fill=A((118, 126, 138)), width=1)
    # 碎块
    dr.polygon([(6, 133), (10, 126), (16, 129), (14, 134)], fill=A((44, 48, 56)))
    dr.polygon([(54, 132), (58, 124), (63, 128), (60, 134)], fill=A((38, 42, 50)))
    dr.polygon([(28, 133), (32, 128), (37, 131), (33, 135)], fill=A((70, 78, 90)))
    return im, dm


def obj_boneheap():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 130, 19, 5, a=92)

    def bone(x0, y0, x1, y1, w, c):
        dr.line([(x0, y0), (x1, y1)], fill=A(c), width=w)
        dr.line([(x0, y0 - 0.5), (x1, y1 - 0.5)], fill=A(mix(c, (255, 255, 230), 0.35)), width=max(1, w - 2))
        for (x, y) in ((x0, y0), (x1, y1)):
            dr.ellipse([x - w * 0.62, y - w * 0.62, x + w * 0.62, y + w * 0.62], fill=A(mix(c, (0, 0, 0), 0.28)))
            dr.ellipse([x - w * 0.42, y - w * 0.5, x + w * 0.3, y + w * 0.2], fill=A(c))
    # 半埋肋骨弧（在后）
    for (rx, rw, rh) in [(20, 7, 13), (30, 9, 17), (41, 8, 14)]:
        pts = [(rx + math.cos(th) * rw, 131 - math.sin(th) * rh) for th in np.linspace(math.pi, 0, 14)]
        dr.line(pts, fill=A((132, 120, 96)), width=4, joint="curve")
        dr.line([(p[0] - 0.4, p[1] - 0.8) for p in pts], fill=A((224, 212, 182)), width=2, joint="curve")
    bone(14, 128, 46, 117, 4, (168, 156, 128))
    bone(18, 113, 48, 130, 4, (196, 184, 154))
    bone(25, 125, 44, 112, 3, (148, 136, 110))
    bone(30, 131, 56, 124, 3, (180, 168, 140))
    for (x, y) in [(10, 132), (52, 129), (57, 132), (22, 134), (36, 135)]:
        dr.line([(x, y), (x + 3, y - 2)], fill=A((226, 216, 192)), width=1)
    return im, dm


def obj_ice_spike():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 131, 16, 5, a=90)
    _shard(dr, d2, (12, 132), 6, 12, -2, (160, 218, 238), (84, 148, 184), (228, 250, 255))
    _shard(dr, d2, (52, 132), 6, 14, 2, (168, 222, 240), (88, 152, 188), (232, 251, 255))
    _shard(dr, d2, (20, 131), 9, 20, -3, (150, 214, 236), (74, 138, 176), (236, 252, 255))
    _shard(dr, d2, (44, 131), 9, 24, 4, (176, 228, 244), (92, 156, 192), (244, 253, 255))
    _shard(dr, d2, (32, 132), 13, 42, 1, (190, 234, 248), (98, 166, 204), (255, 255, 255))
    for (x, y, r) in [(28, 98, 0.9), (36, 112, 0.8), (24, 118, 0.8), (41, 122, 0.7), (16, 126, 0.7)]:
        _disc(dr, d2, x, y, r, (255, 255, 255), True)
    return im, dm


def obj_ice_boulder():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 131, 21, 6, a=100)
    dr.polygon([(12, 132), (10, 118), (16, 104), (24, 96), (36, 94), (46, 102), (53, 116), (52, 132)], fill=A((44, 74, 98)))
    dr.polygon([(10, 118), (16, 104), (24, 96), (30, 94), (24, 106), (20, 120), (16, 132), (12, 132)], fill=A((84, 122, 150)))
    dr.polygon([(46, 102), (53, 116), (52, 132), (42, 132), (44, 114), (38, 102)], fill=A((26, 48, 70)))
    dr.polygon([(28, 102), (38, 100), (46, 104), (40, 112), (32, 116)], fill=A((52, 86, 112)))
    # 雪帽
    dr.polygon([(16, 104), (24, 96), (36, 94), (46, 102), (42, 104), (34, 100), (24, 104), (18, 108)], fill=A((232, 246, 254)))
    dr.line([(20, 100), (30, 96), (40, 98)], fill=A((255, 255, 255)))
    # 冰锥
    for (x, y, h) in [(22, 108, 8), (31, 106, 11), (40, 110, 7), (47, 116, 6)]:
        dr.polygon([(x - 1.5, y), (x + 1.5, y), (x + 0.5, y + h)], fill=A((196, 232, 248)))
        dr.line([(x - 1.5, y), (x + 0.5, y + h)], fill=A((128, 186, 218)))
    return im, dm


def obj_frozen_shrub():
    im, dr, dm, d2 = _new_obj()
    _shadow(dr, 32, 131, 13, 4, a=80)
    branches = [([(32, 131), (31, 116)], 3), ([(31, 118), (20, 104)], 2), ([(31, 116), (42, 102)], 2),
                ([(31, 120), (24, 110)], 2), ([(31, 122), (40, 114)], 2), ([(26, 112), (22, 94)], 2),
                ([(27, 110), (16, 96)], 1), ([(36, 108), (40, 90)], 2), ([(37, 106), (46, 94)], 1),
                ([(30, 112), (30, 92)], 2), ([(33, 110), (34, 88)], 1)]
    for (pts, w) in branches:
        dr.line(pts, fill=A((60, 74, 88)), width=w + 1, joint="curve")
        dr.line([(p[0], p[1] - 0.8) for p in pts], fill=A((214, 240, 252)), width=max(1, w - 1), joint="curve")
    for (x, y, r) in [(22, 94, 1.6), (16, 96, 1.2), (40, 90, 1.5), (46, 94, 1.2), (30, 92, 1.4), (34, 88, 1.2), (20, 104, 1.2), (42, 102, 1.2)]:
        _disc(dr, d2, x, y, r, (232, 248, 255))
        _disc(dr, d2, x - 0.3, y - 0.4, r * 0.5, (255, 255, 255))
    dr.ellipse([22, 127, 44, 133], fill=A((228, 244, 252)))
    dr.ellipse([25, 126, 40, 130], fill=A((248, 253, 255)))
    return im, dm


NEW_OBJECTS = [
    ("hoodoo", obj_hoodoo, "rock", "风蚀石柱", "层理帽岩石柱（蘑菇岩）+ 风蚀底座碎石"),
    ("spire", obj_spire, "rock", "尖岩", "四根斜刺尖岩簇（装饰尺寸，约 30px）"),
    ("ribcage", obj_ribcage, "ruin", "巨兽肋骨", "半埋巨兽骨架：脊柱骨节 + 五对肋骨弧"),
    ("skull", obj_skull, "ruin", "角兽颅骨", "带双弯角的巨兽颅骨，黑眼窝与牙列"),
    ("deadtree", obj_deadtree, "tree", "枯树", "扭曲枯树，九支裸枝分叉"),
    ("drybush", obj_drybush, "plant", "风滚枯灌", "枯黄枝团（风滚草）+ 散落枯枝"),
    ("wreck", obj_wreck, "ruin", "坠毁残骸", "斜插船壳板（橙警示条）+ 破口 + 断支架与碎块"),
    ("boneheap", obj_boneheap, "ruin", "碎骨堆", "交叉长骨 + 半埋肋骨弧 + 骨片"),
    ("ice_spike", obj_ice_spike, "rock", "冰锥簇", "五根蓝白冰锥（尖端亮点）"),
    ("ice_boulder", obj_ice_boulder, "rock", "覆雪冰岩", "深蓝冰岩 + 雪帽 + 冰锥"),
    ("frozen_shrub", obj_frozen_shrub, "plant", "冻棘丛", "冰裹枯枝 + 枝梢冰珠 + 雪堆"),
]

# 物件=次要装饰：一律绕地面接触点缩成超小道具，把体量让给地形/台地（原高 30–74px → 约 10–28px）
OBJ_SHRINK = {
    "crystal_s": 0.44, "crystal_l": 0.46, "shroom_a": 0.42, "shroom_b": 0.42,
    "tendril": 0.34, "pod": 0.38, "obelisk": 0.38, "spore_grass": 0.34,
    "hoodoo": 0.38, "spire": 0.40, "ribcage": 0.34, "skull": 0.28, "deadtree": 0.38,
    "drybush": 0.32, "wreck": 0.36, "boneheap": 0.34, "ice_spike": 0.38,
    "ice_boulder": 0.34, "frozen_shrub": 0.34,
}
OBJ_PIVOT = (32.0, 131.0)


def _shrink_obj(arr, em, s, pivot=OBJ_PIVOT):
    """把物件贴图绕地面接触点 (32,131) 缩成 s 倍（LANCZOS 重采样，alpha 与发光蒙版同步缩）。"""
    a = arr[..., 3] > 0
    ys, xs = np.where(a)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    nw = max(1, int(round((x1 - x0) * s))); nh = max(1, int(round((y1 - y0) * s)))
    nx0 = int(round(pivot[0] + (x0 - pivot[0]) * s)); ny0 = int(round(pivot[1] + (y0 - pivot[1]) * s))
    im = Image.fromarray(arr[y0:y1, x0:x1], "RGBA").resize((nw, nh), Image.LANCZOS)
    out = np.zeros((CELL_H, CELL_W, 4), np.uint8)
    out[ny0:ny0 + nh, nx0:nx0 + nw] = np.array(im, np.uint8)
    ems = Image.fromarray((em[y0:y1, x0:x1].astype(np.uint8) * 255), "L").resize((nw, nh), Image.LANCZOS)
    out_em = np.zeros((CELL_H, CELL_W), bool)
    out_em[ny0:ny0 + nh, nx0:nx0 + nw] = np.array(ems, np.uint8) > 110
    out_em &= out[..., 3] > 0
    return out, out_em


THEMES = {
    "alien": {"zh": "异星 · 生物荧光", "mats": ["xmoss", "xash", "xcrys", "xsand", "xbio", "xice"]},
    "barren": {"zh": "荒芜异星", "mats": ["xrock", "xdust", "xrust", "xbone", "xslag", "xice"]},
}
LIQUIDS = {
    "xacid": {"zh": "酸液池", "frames": [f"xacid_f{k}" for k in range(4)], "fps": 6},
    "xwater": {"zh": "异星水体", "frames": [f"xwater_f{k}" for k in range(4)], "fps": 6},
}


# ================================================================
# 6) 汇总 / 导出
# ================================================================
def build_sprites():
    out = []
    def flat4(mat, section):
        for v in range(4):
            cv, em = make_flat(mat, v)
            out.append(dict(name=f"{mat}_v{v}", kind="flat", mat=mat, level=0, variant=v, cv=cv, em=em, section=section,
                            zh=FLAT_DEFS[mat]["zh"], desc=f"{FLAT_DEFS[mat]['zh']} · {['纹样 A', '纹样 B', '纹样 C', '纹样 D'][v]}"))
    def col5(mat, section):
        for lv in range(1, MAX_LEVEL + 1):
            cv, em = make_column_v2(mat, lv, 0)
            out.append(dict(name=f"{mat}_h{lv}", kind="column", mat=mat, level=lv, variant=0, cv=cv, em=em, section=section,
                            zh=FLAT_DEFS[mat]["zh"], desc=f"{FLAT_DEFS[mat]['zh']}台地 LV{lv}"))
    for m in ("xmoss", "xash", "xcrys", "xsand", "xbio"):
        flat4(m, "异星平地")
    for m in ("xmoss", "xash", "xcrys", "xbio"):
        col5(m, "异星柱体")
    for m in ("xrock", "xdust", "xrust", "xbone", "xslag"):
        flat4(m, "荒芜平地")
    for m in ("xrock", "xdust", "xrust", "xbone", "xslag"):
        col5(m, "荒芜柱体")
    flat4("xice", "冰层")
    col5("xice", "冰层")
    for f in range(4):
        cv, em = V1.make_acid(f)
        out.append(dict(name=f"xacid_f{f}", kind="liquid", mat="xacid", level=0, variant=f, cv=cv, em=em, section="水体", zh="酸液池",
                        desc=f"酸液池 · 第 {f + 1}/4 帧"))
    for f in range(4):
        cv, em = make_water(f)
        out.append(dict(name=f"xwater_f{f}", kind="liquid", mat="xwater", level=0, variant=f, cv=cv, em=em, section="水体", zh="异星水体",
                        desc=f"异星水体（冷蓝）· 第 {f + 1}/4 帧"))
    for (nm, fn, kind, zh, desc) in list(OBJECTS) + NEW_OBJECTS:
        im, dm = fn()
        arr = np.array(im, dtype=np.uint8)
        em = np.array(dm, dtype=np.uint8) > 0
        arr, em = _shrink_obj(arr, em, OBJ_SHRINK.get(nm, 0.4))
        theme = "荒芜物件" if fn in [o[1] for o in NEW_OBJECTS[:8]] else ("冰层物件" if fn in [o[1] for o in NEW_OBJECTS[8:]] else "异星物件")
        out.append(dict(name=nm, kind="object", objkind=kind, mat="obj", level=0, variant=0, cv=arr, em=em, section=theme,
                        zh=zh, desc=desc))
    # 岸线过渡（陆地侧）
    for mat in SHORE_ORDER:
        for edge in EDGE_NAMES:
            td, dm = make_shore_tex(mat, edge)
            cv = warp_rgba(td)
            em = emit_h(dm)
            out.append(dict(name=f"{mat}_sh_{edge}", kind="shore", mat=mat, level=0, variant=0, cv=cv, em=em, section="岸线过渡",
                            edge=edge, zh=f"{FLAT_DEFS[mat]['zh']}·岸线", desc=f"{FLAT_DEFS[mat]['zh']} 与水的交界（{edge.upper()} 边，陆地侧叠加层）"))
    # 水侧过渡
    for kind in ("foam", "ice"):
        for edge in EDGE_NAMES:
            td, dm = make_wedge_tex(kind, edge)
            cv = warp_rgba(td)
            em = emit_h(dm)
            nm = f"xwater_{kind}_{edge}"
            out.append(dict(name=nm, kind="wateredge", mat="xwater", level=0, variant=0, cv=cv, em=em, section="岸线过渡", edge=edge,
                            zh=("浪沫边" if kind == "foam" else "碎冰边"),
                            desc=("水侧浪沫线 + 气泡（" if kind == "foam" else "水侧浮冰/碎冰 + 冰渣线（") + f"{edge.upper()} 边，水侧叠加层）"))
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
        t = dict(name=sp["name"], kind=sp["kind"], material=sp["mat"], level=sp["level"], variant=sp["variant"],
                 zh=sp.get("zh"), desc=sp["desc"], section=sp["section"], col=c, row=r,
                 cell=[x, y, CELL_W * SCALE, CELL_H * SCALE],
                 anchor=[x + CX * SCALE, y + CY * SCALE],
                 footprint=[x, y + DY0 * SCALE, W * SCALE, H * SCALE])
        if "edge" in sp:
            t["edge"] = sp["edge"]
        tiles.append(t)
    Image.fromarray(atlas, "RGBA").save(os.path.join(OUT, "alien_atlas.png"))
    Image.fromarray(glow, "RGBA").save(os.path.join(OUT, "alien_atlas_glow.png"))
    meta = {
        "name": "XENO TERRAIN atlas", "version": "2.0.0", "themes": THEMES,
        "model": "平地(材质×4变体) + 柱体(材质×LV1..5) + 水体(xacid/xwater 各4帧) + 物件 + 岸线过渡(11材质×4边 陆地侧 / 水侧 foam+ice ×4边)；"
                 "v6 投影契约：菱形 64×32 逻辑 / 128×64 图集，单元格 64×144 / 128×288，锚点 (64,256)，LV 抬升 32 图集 px",
        "size": [AW, AH], "cell": [CELL_W * SCALE, CELL_H * SCALE], "anchor": [CX * SCALE, CY * SCALE],
        "diamond": [W * SCALE, H * SCALE], "cols": COLS, "rows": rows, "count": n,
        "liftPerLevel": [LIFT * SCALE * k for k in range(MAX_LEVEL + 1)],
        "heightTint": [HEIGHT_TINT[k] for k in range(MAX_LEVEL + 1)],
        "image": "alien_atlas.png", "glowImage": "alien_atlas_glow.png",
        "materials": {m: {"zh": FLAT_DEFS[m]["zh"], "en": FLAT_DEFS[m]["en"], "desc": FLAT_DEFS[m]["desc"],
                          "flats": [f"{m}_v{v}" for v in range(4)],
                          "columns": [f"{m}_h{k}" for k in range(1, MAX_LEVEL + 1)]}
                      for m in MATS},
        "liquid": LIQUIDS,
        "objects": [{"name": nm, "zh": zh, "kind": kind, "desc": desc} for (nm, fn, kind, zh, desc) in list(OBJECTS) + NEW_OBJECTS],
        "shores": {m: {"zh": FLAT_DEFS[m]["zh"] + "岸线", "kind": SHORE[m]["kind"], "edges": {e: f"{m}_sh_{e}" for e in EDGE_NAMES}} for m in SHORE_ORDER},
        "waterEdges": {"foam": {e: f"xwater_foam_{e}" for e in EDGE_NAMES}, "ice": {e: f"xwater_ice_{e}" for e in EDGE_NAMES}},
        "edgeNames": EDGE_NAMES,
        "sections": list(dict.fromkeys(sp["section"] for sp in sprites)),
        "tiles": tiles,
    }
    with open(os.path.join(OUT, "alien_atlas.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print("atlas", AW, AH, "tiles", n, "sections", meta["sections"])
    labeled(atlas, tiles)


def labeled(atlas, tiles):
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
        d.text((x0 + 6, y0 + ch + 24), f"{t['kind']} · {t['zh'] or ''}", font=f2, fill=(150, 170, 190))
    img.save(os.path.join(OUT, "alien_labeled.png"))
    print("labeled", img.size)


if __name__ == "__main__":
    main()