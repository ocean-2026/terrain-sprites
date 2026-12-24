#!/usr/bin/env python3
"""反物质发电站（Antimatter Power Plant）rig · 分层拆解版（6 层）· 全新设计（2026-12-24）。

不复用任何旧反物质资产。造型设定：彭宁阱（Penning trap）式反物质核心大厅（4×4 格地块，136×136 基座）。
气质：阴冷、克制、危险 —— 不是发光球：
  · 六边形厚重屏蔽墙（钨灰 / 铅黑 + 冷紫高光，压顶石 + 板缝 + 扶壁），围合成六边形大厅；
  · 大厅中央下沉「彭宁阱」井口：同心电极环 ×3，一口磁悬浮轨道环（品红细线）；
  · 井心只悬浮一颗极小的「反物质芯」：品红小亮核 + 一圈细环（自发光，体积刻意做小，不抢主体）；
  · 墙顶 6 组六边形超导线圈环（铜绕组 + 青色冷却管）+ 顶面环向冷却主管；
  · 4 座角塔（基座四角外）：冷紫环带 + 顶部排气帽 + 细长放电针（品红尖端灯）；
  · 厅内 6 根圆柱电容（储能环）+ 铜排接到彭宁阱；
  · 地台：黑色装甲板（板缝 / 铆钉）+ 磁悬浮轨道环 + 品红引导线 + 品红/琥珀双色危险警示条。
  · 阵营色位置：基座裙边蓝带、屏蔽墙外壁腰部蓝带、4 座角塔蓝环、电容壳体蓝环、彭宁阱井沿蓝扣。

分层：
  L1_base    黑色装甲基座 + 磁悬浮轨道环 + 品红引导线 + 角落警示条
  L2_shield  六边形屏蔽墙（基脚 / 墙身 / 内衬 / 压顶石 / 扶壁 / 冷紫腰线）
  L3_coils   墙顶 6 组六边形超导线圈环 + 环向冷却主管
  L4_trap    彭宁阱：圆形台座 + 井沿 + 同心电极环 + 悬浮反物质芯（品红，极小）
  L5_towers  4 座角塔（排气帽 + 放电针 + 品红灯）
  L6_details 厅内电容柱 ×6 + 铜排 + 控制柜 + 地面标志灯
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "antimatter_plant_rig"
W, L, H = 136, 136, 88
KX, KY = 67.5, 67.5
S3Q = math.sqrt(3.0)

# ---- 色板：钨 / 铅黑 + 冷紫 + 品红 ----
T0, T1, T2, T3 = (20, 22, 28), (30, 33, 42), (42, 46, 58), (58, 63, 78)       # 钨黑四档
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)      # 旧石墨（仅做过渡）
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1 = (170, 178, 184), (201, 208, 212)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)      # 阵营色
HY, HK = (230, 168, 46), (28, 30, 34)
CU, CU_D, CU_L = (178, 112, 66), (128, 78, 44), (224, 162, 106)
VI, VI_D, VI_L = (126, 108, 196), (72, 62, 128), (176, 160, 232)              # 冷紫
MG, MG_L, MG_D = (255, 72, 200), (255, 156, 236), (156, 36, 120)              # 品红

# 六边形屏蔽墙参数（顶点沿 ±x；外顶点半径 A，内顶点半径 A-12）
A_OUT, A_IN = 52.0, 39.0


def hexd(xx, yy):
    dx = xx - KX
    dy = yy - KY
    return np.maximum(np.abs(dx), np.maximum(np.abs(0.5 * dx + 0.5 * S3Q * dy), np.abs(0.5 * dx - 0.5 * S3Q * dy)))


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


def fill_mask(vol, mask, col, emi=False, mat=MAT_MATTE):
    vol.occ[mask] = True
    vol.rgb[mask] = col
    vol.emi[mask] = emi
    vol.mat[mask] = int(mat) & 3


def clean(vol, mask):
    vol.occ[mask] = False
    vol.emi[mask] = False
    vol.mat[mask] = MAT_MATTE


# ============================================================
# L1 黑色装甲基座 + 磁悬浮轨道环 + 品红引导线 + 警示条
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    # 裙边（钨黑）+ 装甲板
    v.rrect_prism(2, 133, 2, 133, 0, 2, 10, T0, material=MAT_SATIN)
    v.rrect_prism(5, 130, 5, 130, 2, 4, 8, T2, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 10) & (xx <= 125) & (yy >= 10) & (yy <= 125)
    paint(v, top & inner, T3)
    paint(v, top & ~inner, T2)
    # 装甲板缝（每 13）+ 铆钉点
    seams = top & (((xx - 10) % 13 == 0) | ((yy - 10) % 13 == 0))
    paint(v, seams & inner, T1)
    rivet = top & (((xx - 10) % 13 == 3) | ((xx - 10) % 13 == 10)) & (((yy - 10) % 13 == 3) | ((yy - 10) % 13 == 10))
    paint(v, rivet & inner, S0, mat=MAT_SATIN)
    # 品红引导线（方形内缩一圈）
    guide = top & (((xx == 14) | (xx == 121)) & (yy >= 14) & (yy <= 121) | ((yy == 14) | (yy == 121)) & (xx >= 14) & (xx <= 121))
    paint(v, guide & (((xx + yy) % 4) < 3), MG_D)
    # 磁悬浮轨道环（钢环 r 55..59 + 品红发光细线 r 57）
    track = top & (rr >= 54.0) & (rr <= 59.0)
    paint(v, track, S0, mat=MAT_SATIN)
    paint(v, track & (np.abs(rr - 59.0) < 0.8), T1)
    paint(v, track & (np.abs(rr - 54.0) < 0.8), T1)
    paint(v, top & (np.abs(rr - 56.5) < 0.75) & ((xx + yy) % 5 < 4), MG, emi=True)
    # 轨道环外圈刻度 + 琥珀小标志
    for k in range(12):
        a = math.radians(k * 30 + 15)
        px, py = KX + 60.6 * math.cos(a), KY + 60.6 * math.sin(a)
        if 6 < px < 129 and 6 < py < 129:
            v.box(px - 1, px + 1, py - 1, py + 1, 4, 5, HY if k % 2 else G3, material=MAT_SATIN)
    # 四角品红 / 琥珀双色危险警示条
    corner = top & ((xx <= 22) | (xx >= 113)) & ((yy <= 22) | (yy >= 113))
    stripe = ((xx + yy) // 2) % 2 == 0
    paint(v, corner & stripe, HK, mat=MAT_SATIN)
    paint(v, corner & ~stripe, HY, mat=MAT_SATIN)
    paint(v, corner & (rr > 96) & stripe, MG_D, mat=MAT_SATIN)
    # 裙边侧面：分块竖缝 + 蓝带（阵营色位置 #1）+ 品红/琥珀小灯
    side = ex & (zz <= 2) & ((xx < 7) | (xx > 128) | (yy < 7) | (yy > 128))
    paint(v, side & (zz == 1) & (((xx % 10) >= 2) & ((xx % 10) <= 7)), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 1) & (((yy % 10) >= 2) & ((yy % 10) <= 7)), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 2) & ((((xx % 10) >= 2) & ((xx % 10) <= 7)) | ((yy % 10) >= 2) & ((yy % 10) <= 7)), BL_L, mat=MAT_SATIN)
    paint(v, side & ((xx % 10 == 0) | (yy % 10 == 0)), T0)
    for i, (lx, ly) in enumerate([(10, 3), (67, 3), (125, 3), (10, 132), (67, 132), (125, 132), (3, 30), (3, 67), (3, 105), (132, 30), (132, 67), (132, 105)]):
        v.box(lx - 1, lx + 1, ly, ly, 0, 1, MG if i % 3 == 0 else AM, emissive=True)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.10, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L2 六边形屏蔽墙（基脚 / 墙身 / 内衬 / 压顶石 / 扶壁 / 冷紫腰线 / 蓝带）
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    h = hexd(xx, yy)
    # 基脚（外扩的六边形环，z 4..8 —— 只做环，不铺满厅内，避免与 L4 彭宁阱重叠）
    fill_mask(v, (h <= A_OUT + 2.5) & (h >= A_IN - 2.5) & (zz >= 4) & (zz <= 7), T1, mat=MAT_SATIN)
    fill_mask(v, (h <= A_OUT + 3.5) & (h >= A_IN - 3.5) & (zz >= 4) & (zz <= 5), T0, mat=MAT_SATIN)
    # 墙身（z 8..31）
    fill_mask(v, (h <= A_OUT) & (h >= A_IN) & (zz >= 8) & (zz <= 31), T2, mat=MAT_SATIN)
    # 压顶石（z 32..36，内外各挑出 2）
    fill_mask(v, (h <= A_OUT + 2.0) & (h >= A_IN - 2.0) & (zz >= 32) & (zz <= 36), T1, mat=MAT_SATIN)
    fill_mask(v, (h <= A_OUT + 2.0) & (h >= A_IN - 2.0) & (zz == 36), T3, mat=MAT_SATIN)
    # 压顶石接缝（顶面每 9 格一道，按 x+y 模式）
    ex = exposed(v)
    top = ex & (zz == 36)
    paint(v, top & (((xx + yy) % 9 == 0)), T1)
    paint(v, top & (((xx - yy) % 9 == 0)), T1)
    paint(v, top & ((h <= A_OUT - 1.0) & (h >= A_IN + 1.0)), T0)
    ex = exposed(v)
    # 外壁：横向钢箍（z 18..20 冷紫）+ 腰部蓝带（z 24..27）+ 竖向板缝 + 底部暗
    outer = ex & (h >= A_OUT - 1.2) & (h <= A_OUT + 0.6) & (zz >= 8) & (zz <= 31)
    paint(v, outer & (zz >= 18) & (zz <= 19), VI_D, mat=MAT_SATIN)
    paint(v, outer & (zz == 20), VI, mat=MAT_SATIN)
    paint(v, outer & (zz >= 24) & (zz <= 26), BL, mat=MAT_SATIN)
    paint(v, outer & (zz == 27), BL_L, mat=MAT_SATIN)
    paint(v, outer & (zz == 23), BL_D, mat=MAT_SATIN)
    paint(v, outer & (zz >= 8) & (zz <= 10), T1)
    # 外壁竖向板缝：按 x、y 每 7 格
    paint(v, outer & ((((xx % 7 == 0) & (np.abs(xx - KX) > 20)) | ((yy % 7 == 0) & (np.abs(yy - KY) > 20)))), T1)
    # 外壁上部品红细缝（断续，克制）
    paint(v, outer & (zz == 29) & ((xx + yy) % 6 < 3), MG_D)
    # 内壁衬层（更黑）+ 内壁底缘青色灯带
    inner = ex & (h <= A_IN + 1.2) & (h >= A_IN - 0.4) & (zz >= 8) & (zz <= 31)
    paint(v, inner, T0)
    paint(v, inner & (zz == 12) & ((xx + yy) % 7 < 4), CY_D)
    # 6 个顶点扶壁（竖向凸柱）
    for k in range(6):
        a = math.radians(k * 60.0)
        dx, dy = math.cos(a), math.sin(a)
        proj = (xx - KX) * dx + (yy - KY) * dy
        perp = np.abs(-(xx - KX) * dy + (yy - KY) * dx)
        butt = (perp <= 5.0) & (proj >= A_OUT - 2.0) & (proj <= A_OUT + 4.5) & (zz >= 4) & (zz <= 35)
        fill_mask(v, butt & ~v.occ, T2, mat=MAT_SATIN)
        paint(v, butt & v.occ & (zz >= 24) & (zz <= 26) & (perp <= 5.0) & (proj >= A_OUT + 1.0), BL, mat=MAT_SATIN)
        paint(v, butt & v.occ & (zz == 27) & (proj >= A_OUT + 1.0), BL_L, mat=MAT_SATIN)
        paint(v, v.occ & butt & (zz >= 32) & (zz <= 36) & (proj >= A_OUT - 2.0), T1, mat=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L3 墙顶 6 组六边形超导线圈环 + 环向冷却主管
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 环向冷却主管（沿墙顶中线，六边形 r=45.5，z 37.5，青）
    N = 72
    for i in range(N):
        a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        p0 = (KX + 45.5 * math.cos(a0), KY + 45.5 * math.sin(a0), 37.6)
        p1 = (KX + 45.5 * math.cos(a1), KY + 45.5 * math.sin(a1), 37.6)
        v.tube(p0, p1, 1.3, CY_D, material=MAT_SATIN)
    # 6 组六边形超导线圈环（坐在 6 个顶点扶壁 / 压顶石上）
    for k in range(6):
        a = math.radians(k * 60.0)
        cx, cy = KX + 47.0 * math.cos(a), KY + 47.0 * math.sin(a)
        hd = np.maximum(np.abs(xx - cx), np.maximum(np.abs(0.5 * (xx - cx) + 0.5 * S3Q * (yy - cy)), np.abs(0.5 * (xx - cx) - 0.5 * S3Q * (yy - cy))))
        body = (hd <= 8.0) & (hd >= 4.4) & (zz >= 36) & (zz <= 39)
        fill_mask(v, body, CU_D, mat=MAT_SATIN)
        ex = exposed(v)
        # 绕组亮铜顶面 + 外侧亮边
        paint(v, ex & (zz == 39) & (hd <= 8.0) & (hd >= 4.4), CU, mat=MAT_CHROME)
        paint(v, ex & (hd >= 7.0) & (hd <= 8.0) & (zz == 38), CU_L, mat=MAT_CHROME)
        paint(v, ex & (hd <= 5.2) & (hd >= 4.4) & (zz == 36), S3, mat=MAT_SATIN)
        # 环心冷头（钢柱 + 青灯 + 蓝扣）
        v.cyl_z(cx, cy, 2.6, 36, 42, T3, material=MAT_SATIN)
        v.cyl_z(cx, cy, 3.0, 40, 41, BL, material=MAT_SATIN)
        v.cyl_z(cx, cy, 2.2, 42, 43, CY, emissive=True)
        v.cyl_z(cx, cy, 1.2, 43, 44, CY_L, emissive=True)
        # 接线耳（线圈 → 冷却主管）
        v.tube((cx - 6.5 * math.cos(a), cy - 6.5 * math.sin(a), 38.5), (KX + 45.5 * math.cos(a), KY + 45.5 * math.sin(a), 37.8), 1.2, CU_D, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L4 彭宁阱：圆形台座 + 井沿 + 同心电极环 + 悬浮反物质芯（极小）
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    ang = np.degrees(np.arctan2(yy - KY, xx - KX)) % 360
    # 圆形台座（r 27，z 4..9）+ 台阶（r 23，z 9..11）
    v.cyl_z(KX, KY, 27.0, 4, 8, T2, r_in=0.0, material=MAT_SATIN)
    v.cyl_z(KX, KY, 27.6, 4, 5, T1, material=MAT_SATIN)
    v.cyl_z(KX, KY, 23.0, 9, 11, T3, material=MAT_SATIN)
    ex = exposed(v)
    # 台座顶面放射刻线 + 品红细环 + 外沿琥珀警示短条
    topd = ex & (zz == 8) & (rr >= 23.5) & (rr <= 27.0)
    paint(v, topd & ((ang % 15) < 2.2), T1)
    paint(v, topd & (np.abs(rr - 25.2) < 0.7) & ((ang % 30) < 22), MG_D)
    paint(v, topd & (rr >= 26.2) & ((ang % 30) < 8), HY, mat=MAT_SATIN)
    # 井沿（r 19..23，z 11..15）：钢环 + 青灯 + 4 个蓝扣（阵营色 #5）
    v.cyl_z(KX, KY, 23.0, 11, 14, T3, r_in=19.0, material=MAT_SATIN)
    v.cyl_z(KX, KY, 23.4, 14, 15, S1, r_in=18.6, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (rr >= 22.2) & (rr <= 23.6) & (zz >= 12) & (zz <= 13) & (((ang + 22) % 90) < 34), CY, emi=True)
    for a in (45, 135, 225, 315):
        bx, by = KX + 21.0 * math.cos(math.radians(a)), KY + 21.0 * math.sin(math.radians(a))
        v.box(bx - 2.5, bx + 2.5, by - 2.5, by + 2.5, 14, 16, BL, material=MAT_SATIN)
        v.box(bx - 2.5, bx + 2.5, by - 2.5, by + 2.5, 16, 17, BL_L, material=MAT_SATIN)
    # 井底（r < 19 的可见底面 = 基座顶 z 4 已画 T1；这里铺一层暗井底 + 同心刻线）
    v.cyl_z(KX, KY, 18.8, 4, 5, T0, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 5) & (rr >= 6.0) & (np.abs(rr - 12.0) < 0.7), T2)
    paint(v, ex & (zz == 5) & (np.abs(rr - 15.0) < 0.5) & ((ang % 12) < 7), MG_D)
    # ---- 同心电极环 ×3（悬在阱内的环，由 4 根支柱撑起？→ 用基座上的短支柱）----
    # 电极环 A（r 15.5，z 10..12）钢 + 铜边
    v.cyl_z(KX, KY, 16.2, 10, 11, CU_D, r_in=14.8, material=MAT_SATIN)
    v.cyl_z(KX, KY, 16.2, 11, 12, S2, r_in=14.8, material=MAT_SATIN)
    # 电极环 B（r 11.0，z 13..15），铜绕组 + 冷紫
    v.cyl_z(KX, KY, 11.6, 13, 14, CU_D, r_in=10.4, material=MAT_SATIN)
    v.cyl_z(KX, KY, 11.6, 14, 15, CU, r_in=10.4, material=MAT_CHROME)
    # 电极环 C（r 6.5，z 16..17）
    v.cyl_z(KX, KY, 7.0, 16, 17, VI, r_in=6.0, material=MAT_SATIN)
    v.cyl_z(KX, KY, 7.0, 17, 18, VI_L, r_in=6.0, material=MAT_SATIN)
    # 支撑立柱（4 根细柱从井底到电极环 C，方位 45/135/225/315）
    for a in (45, 135, 225, 315):
        ra = math.radians(a)
        px, py = KX + 6.5 * math.cos(ra), KY + 6.5 * math.sin(ra)
        v.tube((px, py, 5.0), (px, py, 16.2), 1.2, S1, material=MAT_SATIN)
        v.tube((KX + 11.0 * math.cos(ra), KY + 11.0 * math.sin(ra), 14.0), (KX + 15.4 * math.cos(ra), KY + 15.4 * math.sin(ra), 11.2), 0.9, T3, material=MAT_SATIN)
    # 井心基座（r 3.2，z 5..9）+ 端电极盘（r 4.0，z 9..10）
    v.cyl_z(KX, KY, 3.4, 5, 8, T3, material=MAT_SATIN)
    v.cyl_z(KX, KY, 4.4, 8, 9, S2, material=MAT_SATIN)
    v.cyl_z(KX, KY, 4.4, 9, 10, CU, material=MAT_CHROME)
    v.cyl_z(KX, KY, 2.0, 10, 11, VI, material=MAT_SATIN)

    # ---- 悬浮反物质芯（极小、克制）：一朵品红小亮核 + 一圈细环 ----
    ZC = 23.0
    v.ellipsoid(KX, KY, ZC, 1.9, 1.9, 1.9, MG_D, emissive=True, material=MAT_SATIN)
    v.ellipsoid(KX, KY, ZC, 1.4, 1.4, 1.4, MG, emissive=True, material=MAT_SATIN)
    v.ellipsoid(KX, KY, ZC, 0.8, 0.8, 0.8, MG_L, emissive=True, material=MAT_SATIN)
    # 细环（半径 5.2，管半径 1.05；沿水平面略有倾斜：环上 voxel 高度随 y 微变）
    NR = 40
    for i in range(NR):
        a0, a1 = 2 * math.pi * i / NR, 2 * math.pi * (i + 1) / NR
        p0 = (KX + 5.4 * math.cos(a0), KY + 5.4 * math.sin(a0), ZC + 0.8 * math.sin(a0))
        p1 = (KX + 5.4 * math.cos(a1), KY + 5.4 * math.sin(a1), ZC + 0.8 * math.sin(a1))
        v.tube(p0, p1, 1.05, MG, emissive=True, material=MAT_SATIN)
    # 上下磁轴微光（2 段极细短芯，z 19..20.6 与 25.4..27；克制）
    v.cyl_z(KX, KY, 0.9, 18, 21, MG_D, emissive=True, material=MAT_SATIN)
    v.cyl_z(KX, KY, 0.9, 25, 28, MG_D, emissive=True, material=MAT_SATIN)

    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L5 4 座角塔（基座四角外：冷紫带 + 排气帽 + 放电针 + 品红灯）
# ============================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    for (cx, cy) in [(18, 18), (117, 18), (18, 117), (117, 117)]:
        ix, iy = int(cx), int(cy)
        # 底座（14×14）+ 塔身（11×11）
        v.box(ix - 7, ix + 7, iy - 7, iy + 7, 4, 9, T1, material=MAT_SATIN)
        v.box(ix - 7, ix + 7, iy - 7, iy + 7, 4, 5, T0, material=MAT_SATIN)
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 9, 38, T2, material=MAT_SATIN)
        # 竖向凹槽（四面）
        for s in (-3, 3):
            v.box(ix + s, ix + s, iy - 5, iy - 5, 12, 36, T0, material=MAT_SATIN)
            v.box(ix + s, ix + s, iy + 5, iy + 5, 12, 36, T0, material=MAT_SATIN)
            v.box(ix - 5, ix - 5, iy + s, iy + s, 12, 36, T0, material=MAT_SATIN)
            v.box(ix + 5, ix + 5, iy + s, iy + s, 12, 36, T0, material=MAT_SATIN)
        # 冷紫环带（z 22..26）+ 蓝环（阵营色位置 #3，z 30..33）
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 22, 25, VI_D, material=MAT_SATIN)
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 26, 27, VI, material=MAT_SATIN)
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 30, 32, BL, material=MAT_SATIN)
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 33, 34, BL_L, material=MAT_SATIN)
        # 顶部钢箍 + 排气帽（z 38..42 外扩 -> 收口）
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 37, 39, T1, material=MAT_SATIN)
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 39, 41, T3, material=MAT_SATIN)
        v.box(ix - 3, ix + 3, iy - 3, iy + 3, 41, 43, S1, material=MAT_SATIN)
        v.cyl_z(ix, iy, 2.6, 43, 46, T3, material=MAT_SATIN)
        v.cyl_z(ix, iy, 3.0, 45, 46, VI, material=MAT_SATIN)
        # 品红排气口微光
        v.cyl_z(ix, iy, 1.8, 46, 47, MG_D, emissive=True)
        # 放电针：3 节瓷瓶（铜）+ 细钢针 + 品红尖端
        v.cyl_z(ix + 4.2, iy + 4.2, 1.4, 43, 46, CU, material=MAT_CHROME)
        v.cyl_z(ix + 4.2, iy + 4.2, 1.9, 45, 45, S3, material=MAT_SATIN)
        for z in range(46, 58):
            v.cyl_z(ix + 4.2, iy + 4.2, 1.35, z, z, S3, material=MAT_CHROME)
        v.cyl_z(ix + 4.2, iy + 4.2, 1.8, 58, 60, MG, emissive=True)
        v.cyl_z(ix + 4.2, iy + 4.2, 1.8, 60, 60, MG_L, emissive=True)
        v.cyl_z(ix + 4.2, iy + 4.2, 1.35, 61, 64, S3, material=MAT_CHROME)
        # 塔身外壁竖向品红细缝（z 14..20，断续）
        for s in (-2, 1):
            v.box(ix + s, ix + s, max(0, iy - 5), min(L - 1, iy + 5), 14, 19, MG_D, emissive=False)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L6 细节：厅内电容柱 ×6（储能环）+ 铜排 + 控制柜 + 地面标志灯
# ============================================================
def build_l6():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # ---- 6 根圆柱电容（厅内 r=32.5，方位 30/90/150/210/270/330）----
    for k in range(6):
        a = math.radians(30 + k * 60)
        cx, cy = KX + 32.5 * math.cos(a), KY + 32.5 * math.sin(a)
        hd = hexd(np.array(cx), np.array(cy))
        if hd > A_IN - 4.0:      # 别贴到墙
            continue
        v.cyl_z(cx, cy, 4.0, 4, 6, T3, material=MAT_SATIN)
        v.cyl_z(cx, cy, 3.2, 6, 20, S0, material=MAT_SATIN)
        v.cyl_z(cx, cy, 3.5, 11, 14, BL, material=MAT_SATIN)            # 蓝环（阵营色位置 #4）
        v.cyl_z(cx, cy, 3.5, 14, 15, BL_L, material=MAT_SATIN)
        v.cyl_z(cx, cy, 3.5, 10, 11, BL_D, material=MAT_SATIN)
        v.cyl_z(cx, cy, 2.4, 20, 22, CU_D, material=MAT_SATIN)
        v.cyl_z(cx, cy, 1.6, 22, 24, CU, material=MAT_CHROME)
        v.cyl_z(cx, cy, 1.2, 24, 25, MG, emissive=True)
        # 铜排：电容 → 彭宁阱井沿（z 14）
        p0 = (cx - 3.2 * math.cos(a), cy - 3.2 * math.sin(a), 14.5)
        p1 = (KX + 23.4 * math.cos(a), KY + 23.4 * math.sin(a), 13.5)
        v.tube(p0, p1, 1.1, CU_D, material=MAT_CHROME)
        # 竖向接地细管
        v.tube((cx + 3.4 * math.cos(a + 0.6), cy + 3.4 * math.sin(a + 0.6), 19), (cx + 3.4 * math.cos(a + 0.6), cy + 3.4 * math.sin(a + 0.6), 5.0), 0.9, T3, material=MAT_SATIN)
    # ---- 控制柜 ×2（厅内，靠近前侧，x 84..92 / y 80..88 附近但要在六边形内）----
    for (gx, gy) in [(80, 84), (88, 78)]:
        if hexd(np.array(gx + 3.0), np.array(gy + 2.0)) > A_IN - 6:
            continue
        v.box(gx, gx + 6, gy, gy + 4, 4, 14, T3, material=MAT_SATIN)
        v.box(gx, gx + 6, gy, gy + 4, 14, 15, T2, material=MAT_SATIN)
        v.box(gx + 1, gx + 5, gy + 4, gy + 4, 9, 12, T0, material=MAT_GLASS)
        v.box(gx + 1, gx + 5, gy + 4, gy + 4, 13, 13, BL, material=MAT_SATIN)
        for k in range(3):
            v.box(gx + 1 + k * 2, gx + 1 + k * 2, gy + 4, gy + 4, 10 + (k % 2), 10 + (k % 2), MG if k == 1 else CY, emissive=True)
    # ---- 地面品红标志灯（厅内 4 向）----
    for k in range(4):
        a = math.radians(45 + k * 90)
        lx, ly = KX + 33.0 * math.cos(a), KY + 33.0 * math.sin(a)
        v.box(lx - 1.2, lx + 1.2, ly - 1.2, ly + 1.2, 4, 5, T3, material=MAT_SATIN)
        v.box(lx - 0.6, lx + 0.6, ly - 0.6, ly + 0.6, 5, 6, MG, emissive=True)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_shield", build_l2), ("L3_coils", build_l3),
                     ("L4_trap", build_l4), ("L5_towers", build_l5), ("L6_details", build_l6)]:
        v = fn()
        p = export_part(v, OUT, name)
        p["team"] = __import__("team_color").write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()