#!/usr/bin/env python3
"""盟军建造场（Construction Yard）rig · 分层拆解版（6 层）。

沿用 units 的平滑 v2 画风（VoxelVolume 程序化雕塑）与我们游戏的统一色板：
石墨 / 钢灰 / 合金白 三档中性金属 + 青色能量灯 + 琥珀警示 / 阵营蓝。
造型取自 RA2 盟军建造场：大跨度圆拱机库（棱肋屋面 + 卷帘大门 + 翼徽）+ 侧后方蓝色竖鳍
+ 左侧回旋吊机塔（格构吊臂 + 抓斗 + 配重块）+ 混凝土基座 / 警示导轨 / 油桶 / 箱体 / 灯杆。

分层（每层一个独立 part，viewer 里可用 Explode 竖直拆开 / 复选显隐）：
  L1_base    基座地台（圆角混凝土板 + 警示导轨 + 嵌线 + 青色引导线）
  L2_body    机库墙体 / 卷帘门 / 门楣翼徽 / 蓝色竖鳍 / 侧墙青色灯带
  L3_roof    圆拱屋面（棱肋 + 蓝边拱 + 屋脊通风箱）
  L4_tower   回旋吊机塔（底座筒 + 回转盘 + 驾驶舱窗带 + 配重块）
  L5_boom    格构吊臂 + 缆绳 + 抓斗
  L6_details 油桶 / 货箱 / 灯杆 / 天线 / 台阶警示
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "construction_yard_rig"
W, L, H = 136, 136, 64   # 136×136 正方形基座 = 游戏内 4×4 格地块
SHIFT_Y = 20             # 主体图层（L2..L6）在方地台上沿 +y 居中

# ---- 统一色板 ----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)      # 混凝土三档
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (230, 168, 46), (28, 30, 34)
GLASS = (22, 56, 74)


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    m &= occ
    return m


def paint(vol, mask, col, emi=False, mat=None):
    m = mask & vol.occ
    vol.rgb[m] = col
    vol.emi[m] = emi
    if mat is not None:
        vol.mat[m] = mat


# ============================================================
# L1 基座地台  z 0..5
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    # 底部裙边（深石墨）—— 4×4 格正方形地台
    v.rrect_prism(3, 132, 3, 132, 0, 2, 12, G2, material=MAT_SATIN)
    # 主体混凝土板
    v.rrect_prism(6, 129, 6, 129, 2, 4, 10, C1, material=MAT_MATTE)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    ex = exposed(v)
    top = ex & (zz == 4)
    # 顶面：中央浅色，外圈深一档
    inner = (xx >= 11) & (xx <= 124) & (yy >= 11) & (yy <= 124)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    # 顶面接缝网格
    seams = top & (((xx - 6) % 14 == 0) | ((yy - 6) % 14 == 0))
    paint(v, seams & inner, C1)
    # 青色引导线（内缩一圈，正方形）
    guide = top & inner & (((xx == 15) | (xx == 120)) | ((yy == 15) | (yy == 120)))
    paint(v, guide, CY_D, emi=False)
    # 机库门前警示导轨：两条警示带 + 中间踏板带（门洞迁移到 y 66..90 之后的前场）
    lane = top & (xx >= 100) & (xx <= 128) & (yy >= 60) & (yy <= 100)
    rail = lane & (((yy >= 62) & (yy <= 66)) | ((yy >= 70) & (yy <= 74)) | ((yy >= 78) & (yy <= 82)) | ((yy >= 86) & (yy <= 90)))
    stripe = (((xx + yy) // 2) % 2) == 0
    haz = ((yy >= 62) & (yy <= 66)) | ((yy >= 86) & (yy <= 90))
    paint(v, rail & stripe & haz, HY, mat=MAT_SATIN)
    paint(v, rail & ~stripe & haz, HK, mat=MAT_SATIN)
    paint(v, rail & ~haz, S1, mat=MAT_SATIN)
    # 钢板接缝（导轨区每 7 道）
    paint(v, rail & ((xx - 100) % 7 == 0), G2)
    # 裙边侧面：分块竖缝 + 琥珀小灯
    side = ex & (zz >= 0) & (zz <= 2) & ((xx < 8) | (xx > 126) | (yy < 8) | (yy > 126))
    paint(v, side & ((xx % 8 == 0) | (yy % 8 == 0)), G1)
    for lx, ly in [(10, 4), (126, 4), (10, 130), (126, 130), (68, 4), (68, 130), (4, 68), (132, 68)]:
        v.box(lx - 1, lx + 1, ly, ly, 0, 1, AM, emissive=True)
    # 四角警示条（裙边转角处）
    corner = ex & (zz <= 2) & ((xx <= 14) | (xx >= 121) | (yy <= 14) | (yy >= 121))
    paint(v, corner & stripe, HY, mat=MAT_SATIN)
    paint(v, corner & ~stripe, HK, mat=MAT_SATIN)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 机库墙体 / 卷帘门 / 门楣翼徽 / 蓝色竖鳍 / 侧墙灯带  z 5..24 (+鳍到 46)
# ============================================================
HX0, HX1, HY0, HY1 = 34, 98, 28, 88       # 机库外框
WZ0, WZ1 = 5, 24                          # 墙体 z 区间
RIDGE_Y = 58


def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 混凝土勒脚（比墙体宽 2）
    v.rrect_prism(HX0 - 3, HX1 + 2, HY0 - 3, HY1 + 3, WZ0, 8, 8, C0, material=MAT_MATTE)
    v.rrect_prism(HX0 - 1, HX1 + 1, HY0 - 1, HY1 + 1, 9, WZ1, 6, C1, material=MAT_MATTE)
    # 抽空内腔
    v.rrect_prism(HX0 + 4, HX1 - 3, HY0 + 4, HY1 - 4, WZ0, WZ1 + 1, 4, fill=False)
    ex = exposed(v)
    # 墙面色带：下部勒脚深、上部浅、顶部压顶深
    wall_side = ex & (zz >= 9) & (zz <= WZ1) & ((yy <= HY0 + 5) | (yy >= HY1 - 5)) & (xx >= HX0) & (xx <= HX1)
    paint(v, wall_side & (zz == WZ1), S2)
    paint(v, wall_side & (zz >= WZ1 - 3) & (zz <= WZ1 - 1) & (((xx - HX0) % 12 >= 2) & ((xx - HX0) % 12 <= 4)), BL_D)
    # 侧墙：蓝色壁柱 + 铆钉 + 青色灯带
    for px in list(range(HX0 + 6, HX1 - 2, 13)):
        pil = (xx >= px) & (xx <= px + 2) & ((yy <= HY0 + 5) | (yy >= HY1 - 5)) & (zz >= 9) & (zz <= WZ1) & ex
        paint(v, pil, BL)
        paint(v, pil & (zz == WZ1 - 1), BL_L)
        for rz in (11, 15, 19, 23):
            for ry in (HY0 + 1, HY1 - 1):
                ok = pil & (zz == rz) & (yy == ry)
                paint(v, ok, A0)
    strip = ex & (zz == WZ1 - 2) & ((yy == HY0) | (yy == HY1)) & (xx >= HX0 + 4) & (xx <= HX1 - 6)
    paint(v, strip, CY, emi=True)
    # 后墙（x=HX0 一侧）：通风百叶
    back = ex & (xx <= HX0 + 4) & (yy >= HY0 + 8) & (yy <= HY1 - 8) & (zz >= 13) & (zz <= 21)
    slat = back & ((zz % 2) == 0) & ((yy % 10) >= 1) & ((yy % 10) <= 7)
    paint(v, slat, G3)
    paint(v, back & ~slat & (zz >= 13) & (zz <= 21) & ((yy % 10) >= 1) & ((yy % 10) <= 7), G1)
    # 正面（x=HX1 一侧，面向 +x）
    front = ex & (xx >= HX1 - 4) & (xx <= HX1)
    # 门洞：开凿 x 92..98, y 46..70, z 5..20
    v.box(HX1 - 4, HX1 + 3, 46, 70, WZ0, 20, fill=False)
    # 门槛台阶（2 格高）
    v.box(HX1 - 3, HX1 + 2, 46, 70, WZ0, WZ0 + 1, S1, material=MAT_SATIN)
    # 卷帘门（内凹 2 格，x 91..92）：横向棱条 + 竖缝
    for z in range(WZ0, 21):
        col = A1 if (z % 2 == 0) else A0
        v.box(93, 94, 46, 70, z, z, col, material=MAT_SATIN)
    ex = exposed(v)
    shutter = ex & (xx >= 93) & (xx <= 94) & (yy >= 46) & (yy <= 70) & (zz >= 5) & (zz <= 20)
    paint(v, shutter & ((yy - 46) % 8 == 4), G2)
    paint(v, shutter & (zz == 5), G2)
    # 卷帘门左右门柱（蓝色）+ 琥珀警示柱脚
    for yr0, yr1 in [(43, 46), (70, 73)]:
        v.box(HX1 - 4, HX1 + 1, yr0, yr1 - 1, WZ0, 22, BL, material=MAT_SATIN)
        paint(v, ex & (xx >= HX1 - 4) & (yy >= yr0) & (yy < yr1) & (zz <= 7) & ((((yy + zz) // 1) % 2) == 0), HY, mat=MAT_SATIN)
        paint(v, ex & (xx >= HX1 - 4) & (yy >= yr0) & (yy < yr1) & (zz <= 7) & ((((yy + zz) // 1) % 2) != 0), HK, mat=MAT_SATIN)
    # 门楣（z 21..24）蓝底 + 合金翼徽
    v.box(HX1 - 4, HX1 + 1, 42, 74, 21, WZ1, BL_D, material=MAT_SATIN)
    v.box(HX1 - 4, HX1 + 1, 44, 72, 21, 21, G1, material=MAT_SATIN)   # 门下阴影条
    ex = exposed(v)
    fm = ex & (xx == HX1 + 1)
    cy = 58
    wing = np.zeros_like(fm)
    wing |= (zz == 24) & (yy >= cy - 2) & (yy <= cy + 2)
    wing |= (zz == 23) & (((yy >= cy - 6) & (yy <= cy - 3)) | ((yy >= cy + 3) & (yy <= cy + 6)))
    wing |= (zz == 22) & (((yy >= cy - 10) & (yy <= cy - 7)) | ((yy >= cy + 7) & (yy <= cy + 10)))
    wing |= (zz == 21) & (((yy >= cy - 14) & (yy <= cy - 11)) | ((yy >= cy + 11) & (yy <= cy + 14)))
    paint(v, fm & wing, A1, mat=MAT_CHROME)
    # 门楣中央青色灯条（门下沿照明）
    paint(v, fm & (zz == 21) & (yy >= 50) & (yy <= 66), CY, emi=True)
    # 门楣两端琥珀小灯
    v.box(HX1 - 1, HX1 + 1, 43, 43, 22, 22, AM, emissive=True)
    v.box(HX1 - 1, HX1 + 1, 73, 73, 22, 22, AM, emissive=True)
    # 门楣上方檐口线
    v.box(HX1 - 3, HX1 + 1, HY0 - 1, HY1 + 1, WZ1 - 1, WZ1, S2, material=MAT_SATIN)

    # ---- 蓝色竖鳍（机库后部三片，越靠中越高）----
    fin_x0, fin_x1 = 28, 33
    for k, (fy0, fy1, ftop) in enumerate([(34, 42, 40), (52, 64, 47), (74, 82, 40)]):
        n = ftop - 18
        for i in range(n):
            z = 18 + i
            t = i / max(1, n - 1)
            w = max(1, int(round((fy1 - fy0) * (1.0 - 0.55 * t))))
            c0 = (fy0 + fy1) // 2
            y0 = c0 - w // 2
            y1 = y0 + w - 1
            col = BL if (i % 5) not in (0, 1) else BL_D
            if i >= n - 2:
                col = BL_L
            v.box(fin_x0 + (2 if t > 0.45 else 0), fin_x1 - (2 if t > 0.45 else 0), y0, y1, z, z, col, material=MAT_SATIN)
            # 前缘亮边
            v.box(fin_x0, fin_x0, y0, y1, z, z, A0 if i % 5 else S2, material=MAT_CHROME)
    # 鳍基座压块
    v.box(27, 33, 32, 84, 17, 19, G2, material=MAT_SATIN)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L3 圆拱屋面  z 24..42 （半椭圆拱，沿 x 方向；棱肋 + 蓝边拱 + 通风箱）
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    half = 30.0
    hgt = 16.0
    X0, X1 = HX0, HX1
    for x in range(X0, X1 + 1):
        rel = (x - X0) % 8
        rib = rel in (0, 1)
        panel = (x - X0) // 8
        for y in range(int(RIDGE_Y - half), int(RIDGE_Y + half) + 1):
            d = (y - RIDGE_Y) / half
            if abs(d) >= 1.0:
                continue
            zt = WZ1 + hgt * math.sqrt(1.0 - d * d)
            top = int(round(zt)) + (1 if rib else 0)
            for z in range(top - 2, top + 1):
                if rib:
                    col = A0 if (z == top) else S3
                else:
                    if panel % 2 == 0:
                        col = S2 if z == top else S1
                    else:
                        col = S1 if z == top else S0
                v.set(x, y, z, col, material=MAT_SATIN)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    ex = exposed(v)
    # 拱前缘（x 96..98）蓝色包边
    front_edge = ex & (xx >= X1 - 1) & (xx <= X1)
    paint(v, front_edge, BL)
    paint(v, front_edge & (zz >= WZ1 + 13), BL_L)
    # 拱后缘深色
    paint(v, ex & (xx >= X0) & (xx <= X0 + 1), G3)
    # 屋脊青色虚线灯
    ridge = ex & (yy >= RIDGE_Y - 1) & (yy <= RIDGE_Y + 1) & (zz >= WZ1 + 14) & (((xx - X0) % 6) < 3)
    paint(v, ridge, CY_D)
    # 屋脊通风箱 ×2（合金壳 + 深色百叶 + 琥珀灯）
    for vx in (46, 72):
        v.box(vx, vx + 10, RIDGE_Y - 4, RIDGE_Y + 4, WZ1 + 15, WZ1 + 18, A0, material=MAT_SATIN)
        v.box(vx + 1, vx + 9, RIDGE_Y - 3, RIDGE_Y + 3, WZ1 + 19, WZ1 + 19, S2, material=MAT_SATIN)
        ex = exposed(v)
        sl = ex & (xx >= vx + 2) & (xx <= vx + 8) & (zz == WZ1 + 18) & ((xx % 2) == 0)
        paint(v, sl, G2)
        v.box(vx + 4, vx + 6, RIDGE_Y - 1, RIDGE_Y + 1, WZ1 + 20, WZ1 + 20, AM, emissive=True)
    # 屋面检修走道（左坡）：深色防滑条 + 扶手柱
    walk = (zz >= WZ1 + 9) & (zz <= WZ1 + 10) & (xx >= X0 + 4) & (xx <= X1 - 4) & (yy >= HY0 + 3) & (yy <= HY0 + 6)
    for yy0 in range(HY0 + 3, HY0 + 7):
        d = (yy0 - RIDGE_Y) / half
        zt = int(round(WZ1 + hgt * math.sqrt(max(0.0, 1.0 - d * d))))
        v.box(X0 + 6, X1 - 6, yy0, yy0, zt, zt, G3, material=MAT_SATIN)
    ex = exposed(v)
    for px in range(X0 + 8, X1 - 6, 10):
        v.box(px, px, HY0 + 3, HY0 + 3, WZ1 + 12, WZ1 + 15, S3, material=MAT_SATIN)
        v.box(px, px, HY0 + 3, HY0 + 6, WZ1 + 15, WZ1 + 15, S3, material=MAT_SATIN)
    # 两端山墙封口（半椭圆薄盖的背面保持空心即可，不封闭以免穿帮）
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.14, cool_shadow=0.78, z_ao_min=0.90)
    return v


# ============================================================
# L4 回旋吊机塔  center (22,16)  z 5..34
# ============================================================
TC = (22.0, 16.0)


def build_l4():
    v = VoxelVolume(W, L, H)
    cx, cy = TC
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    # 底座筒（蓝色，竖肋 + 螺栓圈）
    v.cyl_z(cx, cy, 11.0, 5, 14, BL_D, material=MAT_SATIN)
    v.cyl_z(cx, cy, 12.0, 5, 7, G2, material=MAT_SATIN)
    v.cyl_z(cx, cy, 11.5, 12, 14, S1, material=MAT_SATIN)
    ex = exposed(v)
    ribs = ex & (zz >= 8) & (zz <= 12) & (((xx - cx).astype(int) % 5 == 0) | ((yy - cy).astype(int) % 5 == 0))
    paint(v, ribs & (rr >= 10.2), BL)
    bolts = ex & (zz == 7) & (((xx + yy * 3).astype(int) % 6 == 0)) & (rr >= 11.0)
    paint(v, bolts, A0, mat=MAT_CHROME)
    # 回转盘（深色 + 青色环灯）
    v.cyl_z(cx, cy, 13.0, 14, 16, G2, material=MAT_SATIN)
    v.cyl_z(cx, cy, 12.0, 15, 16, G3, material=MAT_SATIN)
    ex = exposed(v)
    ring = ex & (zz == 16) & (rr >= 10.5) & (rr <= 12.5)
    paint(v, ring, CY, emi=True)
    # 驾驶舱：下部蓝壳 + 中部玻璃窗带 + 上部合金壳
    v.cyl_z(cx, cy, 9.0, 17, 20, BL, material=MAT_SATIN)
    v.cyl_z(cx, cy, 8.4, 21, 24, GLASS, material=MAT_GLASS)
    # 窗带竖棂
    ex = exposed(v)
    mull = ex & (zz >= 21) & (zz <= 24) & ((((xx - cx) + (yy - cy)).astype(int) % 4 == 0) | (rr < 5)) & (rr >= 5)
    paint(v, mull, BL_D, mat=MAT_SATIN)
    # 窗带青色亮条（朝前 +x 一侧更亮）
    frontwin = ex & (zz >= 22) & (zz <= 23) & (rr >= 7.0) & (xx - cx > 2) & ((((yy - cy) * 2).astype(int) % 4) != 0)
    paint(v, frontwin, CY, emi=True)
    v.cyl_z(cx, cy, 9.5, 25, 27, S2, material=MAT_SATIN)
    v.cyl_z(cx, cy, 8.0, 28, 28, BL_D, material=MAT_SATIN)
    v.cyl_z(cx, cy, 3.0, 29, 30, G3, material=MAT_SATIN)
    # 配重块（塔后 −x 方向，石墨 + 后缘警示条 + 琥珀灯）
    v.rrect_prism(3, 17, 8, 24, 20, 28, 3.0, G3, material=MAT_SATIN, bevel_z=1.0)
    ex = exposed(v)
    backf = ex & (xx <= 4) & (zz >= 20) & (zz <= 28)
    stripe = ((zz // 1) % 2) == 0
    paint(v, backf & stripe, HY, mat=MAT_SATIN)
    paint(v, backf & ~stripe, HK, mat=MAT_SATIN)
    paint(v, ex & (zz == 28) & (xx <= 17) & (yy >= 8) & (yy <= 24), S1)
    v.box(3, 4, 14, 16, 24, 25, AM, emissive=True)
    # 吊臂根部铰座（叉形耳板）
    for yy0 in (11, 18):
        v.box(19, 25, yy0, yy0 + 2, 30, 34, G3, material=MAT_SATIN)
    v.box(20, 24, 11, 20, 31, 33, G2, material=MAT_SATIN)
    # 塔顶状态灯（青）
    v.box(21, 23, 15, 17, 29, 29, CY, emissive=True)
    # 塔身警示贴
    ex = exposed(v)
    warm = ex & (zz >= 17) & (zz <= 19) & (rr >= 8.4) & (((xx.astype(int) + zz) % 4) < 2) & ((yy - cy) > 6)
    paint(v, warm, AM, mat=MAT_SATIN)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L5 格构吊臂 + 缆绳 + 抓斗（hub (22,16,32) → tip (86,16,54)）
# ============================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    hub = np.array([22.0, 16.0, 32.0])
    tip = np.array([86.0, 16.0, 54.0])
    axis = tip - hub
    n = int(np.linalg.norm(axis))
    u = axis / n
    # 格构：4 根弦杆（y ±3, z ±2 偏移）+ 斜腹杆
    side_y = 3.0
    half_h = 2.3
    for i in range(n + 1):
        p = hub + u * i
        for sy in (-side_y, side_y):
            for sz in (-half_h, half_h):
                v.set(p[0], p[1] + sy, p[2] + sz, AM if sz > 0 else AM_D, material=MAT_SATIN)
        # 竖杆 every 5
        if i % 5 == 0:
            for sy in (-side_y, side_y):
                for k in range(int(-half_h), int(half_h) + 1):
                    v.set(p[0], p[1] + sy, p[2] + k, AM_D, material=MAT_SATIN)
            for sz in (-half_h, half_h):
                for k in range(-3, 4):
                    v.set(p[0], p[1] + k, p[2] + sz, AM_D, material=MAT_SATIN)
        # 斜腹杆：每侧交替方向
        if i % 10 < 5 and i % 5 != 0:
            t = (i % 10) / 5.0
            zz_ = -half_h + (2 * half_h) * t
            for sy in (-side_y, side_y):
                v.set(p[0], p[1] + sy, p[2] + zz_, AM_D, material=MAT_SATIN)
            for sz in (-half_h, half_h):
                yy_ = -3.0 + 6.0 * t
                v.set(p[0], p[1] + yy_, p[2] + sz, AM_D, material=MAT_SATIN)
        elif i % 5 != 0:
            t = 1.0 - (i % 10 - 5) / 5.0
            zz_ = -half_h + (2 * half_h) * t
            for sy in (-side_y, side_y):
                v.set(p[0], p[1] + sy, p[2] + zz_, AM_D, material=MAT_SATIN)
            for sz in (-half_h, half_h):
                yy_ = -3.0 + 6.0 * t
                v.set(p[0], p[1] + yy_, p[2] + sz, AM_D, material=MAT_SATIN)
    # 臂根护套（石墨）
    for i in range(0, 7):
        p = hub + u * i
        v.box(p[0] - 0.6, p[0] + 0.6, p[1] - 4, p[1] + 4, p[2] - 3, p[2] + 3, G3, material=MAT_SATIN)
    # 臂尖滑轮头
    v.box(84, 89, 12, 20, 52, 58, G3, material=MAT_SATIN)
    v.box(85, 88, 13, 19, 56, 58, S1, material=MAT_SATIN)
    v.cyl_y(86.0, 54.0, 3.0, 13, 19, S3, material=MAT_CHROME)
    v.box(86, 86, 15, 17, 50, 52, AM, emissive=True)
    # 缆绳：从臂尖垂到 z=17
    for z in range(18, 51):
        v.set(86, 16, z, S3, material=MAT_SATIN)
        if z % 3 == 0:
            v.set(86, 17, z, S1, material=MAT_SATIN)
    # 抓斗：滑块 + 三爪（琥珀）
    v.box(84, 88, 14, 18, 15, 17, G3, material=MAT_SATIN)
    v.box(85, 87, 15, 17, 12, 14, AM_D, material=MAT_SATIN)
    # 左右爪
    for sy in (-1, 1):
        for k in range(5):
            yy_ = 16 + sy * (2 + k // 2)
            zz_ = 12 - k
            v.box(85, 87, yy_ - 1, yy_ + 1, zz_, zz_, AM if k < 4 else AM_L, material=MAT_SATIN)
    # 前爪（朝 +x）
    for k in range(5):
        xx_ = 88 + k // 2
        zz_ = 12 - k
        v.box(xx_, xx_ + 1, 15, 17, zz_, zz_, AM if k < 4 else AM_L, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L6 细节层：油桶 / 货箱 / 灯杆 / 天线 / 前场护栏
# ============================================================
def build_l6():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # --- 油桶群（前左侧，y 8..28, x 104..126）---
    for (dx, dy, hh) in [(108, 12, 7), (114, 17, 8), (120, 11, 7), (125, 19, 6), (118, 24, 8), (110, 23, 6)]:
        v.cyl_z(dx, dy, 2.6, 5, 5 + hh, S0, material=MAT_SATIN)
        v.cyl_z(dx, dy, 2.2, 5 + hh, 5 + hh, S2, material=MAT_SATIN)
        v.cyl_z(dx, dy, 2.6, 5 + hh // 2, 5 + hh // 2, BL_D, material=MAT_SATIN)
        v.cyl_z(dx, dy, 2.6, 5, 5, G2, material=MAT_SATIN)
    # --- 货箱（前右侧，y 70..86）---
    for (x0, y0, s, z0, col) in [(104, 76, 8, 5, S0), (114, 80, 7, 5, BL_D), (108, 72, 6, 13, G3)]:
        v.box(x0, x0 + s, y0, y0 + s, z0, z0 + s - 1, col, material=MAT_SATIN)
        v.box(x0, x0 + s, y0, y0 + s, z0 + s - 1, z0 + s - 1, S2, material=MAT_SATIN)
        v.box(x0 + 1, x0 + s - 1, y0 + 1, y0 + s - 1, z0 + s, z0 + s, A0 if col == S0 else AM_D, material=MAT_SATIN) if col != S0 else None
    ex = exposed(v)
    paint(v, ex & (((xx - 104) % 3 == 0) & (zz >= 5) & (zz <= 12)), G2)
    paint(v, ex & ((yy == 76) | (yy == 84)) & (xx >= 105) & (xx <= 112) & (zz == 9), HY, mat=MAT_SATIN)
    # --- 前场灯杆 ×2 ---
    for (lx, ly) in [(102, 9), (102, 87)]:
        v.box(lx, lx + 1, ly, ly + 1, 5, 20, G3, material=MAT_SATIN)
        v.box(lx - 2, lx + 3, ly, ly + 1, 21, 22, G2, material=MAT_SATIN)
        v.box(lx - 2, lx + 3, ly, ly + 1, 20, 20, AM, emissive=True)
        v.box(lx, lx + 1, ly - 1, ly + 2, 5, 6, S1, material=MAT_SATIN)
    # --- 屋顶天线（后部两根，带琥珀航灯）---
    for (ax, ay, top, col) in [(44, 70, 60, A0), (44, 46, 56, S3)]:
        for z in range(41, top + 1):
            v.set(ax, ay, z, col if z < top else AM, emissive=(z >= top - 1), material=MAT_SATIN)
        for hz in range(46, top - 2, 5):
            w = 2 if (top - hz) < 8 else 1
            v.box(ax - w, ax + w, ay, ay, hz, hz, S2, material=MAT_SATIN)
            v.box(ax, ax, ay - w, ay + w, hz, hz, S2, material=MAT_SATIN)
        v.box(ax - 1, ax + 1, ay - 1, ay + 1, 41, 42, G3, material=MAT_SATIN)
    # --- 门侧警示短柱 ---
    for (sx, sy) in [(99, 42), (99, 74)]:
        v.box(sx, sx + 1, sy - 1, sy + 1, 5, 9, HY, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 7, 7, HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 10, 10, AM, emissive=True)
    # --- 吊机塔旁工具车箱 ---
    v.box(12, 19, 30, 36, 5, 10, G3, material=MAT_SATIN)
    v.box(12, 19, 30, 36, 10, 10, S2, material=MAT_SATIN)
    paint(v, exposed(v) & (xx >= 12) & (xx <= 19) & (yy >= 30) & (yy <= 36) & (zz == 8), BL)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 清理旧零件图
    for f in OUT.glob("*"):
        if f.suffix == ".png":
            f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_body", build_l2), ("L3_roof", build_l3),
                     ("L4_tower", build_l4), ("L5_boom", build_l5), ("L6_details", build_l6)]:
        v = fn()
        org = (0.0, 0.0, 0.0) if name == "L1_base" else (0.0, float(SHIFT_Y), 0.0)
        p = export_part(v, OUT, name, origin=org)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()