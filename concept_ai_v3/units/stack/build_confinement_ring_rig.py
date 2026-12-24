#!/usr/bin/env python3
"""约束环装置（Confinement Ring）rig · 分层拆解版（5 层）· 全新设计（2026-12-24）。

造型设定：一台露天放置的巨型超导磁体环（2×2 格地块，96×96 基座）：
  · 水平悬浮的「分段超导磁体环」（12 段，段间深缝；外缘铜绕组 + 青色冷却管 + 4 个银色电流引线盒）；
  · 由 4 根低温杜瓦立柱（石墨柱身 + 钢箍 + 阵营蓝环带 + 合金冷头 / 青灯）托住环体；
  · 中央：阶梯底座 → 下磁镜极靴 → 竖直「约束磁通芯」（自发光青白细柱）→ 上磁镜极靴（由 4 根细吊杆从环内侧吊起）+ 顶部小信标；
  · 地面：圆形刻度地台（钢制垫盘 + 同心刻线 + 青引导环）、低温管路（液氦蓝管 + 法兰）；
  · 细节：2 只液氦杜瓦罐（后角）、控制柜、警示短柱、地面琥珀标志灯。
  · 阵营色位置：基座裙边蓝带、每根立柱的蓝环带、中央阶梯底座蓝带、环上 4 个段间蓝扣、控制柜面板蓝条。

分层：
  L1_base    圆形刻度地台（混凝土板 + 蓝裙边 + 钢垫盘 + 刻线 + 青引导环 + 转角警示）
  L2_pillars 4 根低温杜瓦立柱 + 冷头 + 环托（蓝夹座）
  L3_ring    分段超导磁体环（12 段）+ 外缘铜绕组 + 冷却管 + 电流引线盒
  L4_core    中央阶梯底座 + 下/上磁镜极靴 + 约束磁通芯 + 4 根吊杆 + 顶信标
  L5_details 液氦杜瓦罐 ×2 + 地面低温管路 + 控制柜 + 警示柱 + 标志灯
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "confinement_ring_rig"
W, L, H = 96, 96, 76
KX, KY = 47.5, 47.5          # 环心（注意 CY 是色板常量）
R_RING = 35.0                # 磁体环大半径
Z_RING = 44.0                # 磁体环中心高度
R_TUBE = 6.4                 # 磁体环管半径

# ---- 统一色板 ----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)      # 阵营色
HY, HK = (230, 168, 46), (28, 30, 34)
CU, CU_D, CU_L = (178, 112, 66), (128, 78, 44), (224, 162, 106)
PL, PL_L = (228, 252, 255), (150, 236, 248)

# 4 根立柱位置（方位 45/135/225/315°，半径 25.5）
PIL = [(KX + 25.5 * math.cos(math.radians(a)), KY + 25.5 * math.sin(math.radians(a)), a) for a in (45, 135, 225, 315)]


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


def clean(vol, mask):
    vol.occ[mask] = False
    vol.emi[mask] = False
    vol.mat[mask] = MAT_MATTE


# ============================================================
# L1 基座地台（96×96 方板 + 圆形刻度垫盘）
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    ang = np.degrees(np.arctan2(yy - KY, xx - KX)) % 360
    # 裙边 + 混凝土板
    v.rrect_prism(2, 93, 2, 93, 0, 2, 10, G2, material=MAT_SATIN)
    v.rrect_prism(4, 91, 4, 91, 2, 4, 8, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 8) & (xx <= 87) & (yy >= 8) & (yy <= 87)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    # 拼缝
    paint(v, top & (((xx - 4) % 12 == 0) | ((yy - 4) % 12 == 0)) & inner & (rr > 44.5), C1)
    # 钢制圆形垫盘（r ≤ 43）+ 刻度环
    pad = top & (rr <= 43.5)
    paint(v, pad, S1, mat=MAT_SATIN)
    paint(v, pad & ((np.abs(rr - 30.0) < 0.7) | (np.abs(rr - 38.0) < 0.7)), G3, mat=MAT_SATIN)
    paint(v, pad & (np.abs(rr - 30.0) >= 0.7) & (np.abs(rr - 38.0) >= 0.7) & (np.abs(np.sin(np.radians(ang * 12))) < 0.10) & (rr > 38) & (rr <= 43), G3, mat=MAT_SATIN)   # 外圈刻度
    paint(v, pad & (np.abs(rr - 22.0) < 0.6) & (ang % 30 < 20), G3, mat=MAT_SATIN)
    paint(v, top & (rr > 43.8) & (rr <= 45.2) & ((ang % 12) < 8), CY_D)                                   # 青引导环
    paint(v, pad & (np.abs(rr - 12.0) < 0.8), G3, mat=MAT_SATIN)
    # 十字基准线（暗槽）
    cross = top & (((np.abs(xx - KX) <= 1.2) | (np.abs(yy - KY) <= 1.2)) & (rr >= 13) & (rr <= 43))
    paint(v, cross, G2, mat=MAT_SATIN)
    # 四角警示条
    corner = top & ((xx <= 14) | (xx >= 81)) & ((yy <= 14) | (yy >= 81))
    stripe = ((xx + yy) // 2) % 2 == 0
    paint(v, corner & stripe, HY, mat=MAT_SATIN)
    paint(v, corner & ~stripe, HK, mat=MAT_SATIN)
    # 裙边侧面：分块竖缝 + 蓝带（阵营色位置 #1）+ 琥珀小灯
    side = ex & (zz <= 2) & ((xx < 6) | (xx > 89) | (yy < 6) | (yy > 89))
    paint(v, side & (zz == 1) & (((xx % 8) >= 2) & ((xx % 8) <= 6)), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 1) & (((yy % 8) >= 2) & ((yy % 8) <= 6)), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 2) & ((((xx % 8) >= 2) & ((xx % 8) <= 6)) | ((yy % 8) >= 2) & ((yy % 8) <= 6)), BL_L, mat=MAT_SATIN)
    paint(v, side & ((xx % 8 == 0) | (yy % 8 == 0)), G1)
    for lx, ly in [(8, 3), (87, 3), (8, 92), (87, 92), (48, 3), (48, 92), (3, 48), (92, 48)]:
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 0, 1, AM, emissive=True)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 4 根低温杜瓦立柱 + 冷头 + 环托（阵营蓝夹座）
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    for (px, py, a) in PIL:
        ix, iy = int(round(px)), int(round(py))
        # 底座块（10×10，z 4..8）
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 4, 7, G2, material=MAT_SATIN)
        v.box(ix - 6, ix + 6, iy - 6, iy + 6, 4, 5, G3, material=MAT_SATIN)
        v.box(ix - 4, ix + 4, iy - 4, iy + 4, 8, 8, S1, material=MAT_SATIN)
        # 柱身 8×8，z 8..31（石墨 + 竖槽）
        v.box(ix - 4, ix + 4, iy - 4, iy + 4, 8, 31, G3, material=MAT_SATIN)
        # 竖向凹槽（四条棱面中段）
        for s in (-2, 2):
            v.box(ix + s, ix + s, iy - 4, iy - 4, 10, 29, G1, material=MAT_SATIN)
            v.box(ix + s, ix + s, iy + 4, iy + 4, 10, 29, G1, material=MAT_SATIN)
            v.box(ix - 4, ix - 4, iy + s, iy + s, 10, 29, G1, material=MAT_SATIN)
            v.box(ix + 4, ix + 4, iy + s, iy + s, 10, 29, G1, material=MAT_SATIN)
        # 钢箍 ×2（合金白）+ 铆钉感暗点
        for zb in (11, 23):
            v.box(ix - 5, ix + 5, iy - 5, iy + 5, zb, zb + 1, S1, material=MAT_SATIN)
            v.box(ix - 5, ix + 5, iy - 5, iy + 5, zb + 1, zb + 1, A0, material=MAT_SATIN)
        # 阵营蓝环带（z 16..21）（阵营色位置 #2）
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 16, 20, BL, material=MAT_SATIN)
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 21, 21, BL_L, material=MAT_SATIN)
        v.box(ix - 5, ix + 5, iy - 5, iy + 5, 15, 15, BL_D, material=MAT_SATIN)
        # 冷头：合金白圆柱 + 青色灯环 + 铜卡箍
        v.cyl_z(px, py, 4.6, 31, 35, A0, material=MAT_SATIN)
        v.cyl_z(px, py, 4.9, 32, 32, CU_D, material=MAT_CHROME)
        v.cyl_z(px, py, 4.9, 34, 34, S3, material=MAT_SATIN)
        v.cyl_z(px, py, 3.4, 35, 36, G3, material=MAT_SATIN)
        # 冷头上的青色灯（四向小条，发光）
        ex = exposed(v)
        paint(v, ex & (zz == 33) & (rr > 38.0) & (np.abs(xx - px) + np.abs(yy - py - 3.2) < 2.2), CY, emi=True)
        # 环托（夹座：从冷头顶部托到磁体环下缘 z 37..39）—— 阵营蓝
        v.box(ix - 3, ix + 3, iy - 3, iy + 3, 36, 37, BL_D, material=MAT_SATIN)
        v.box(ix - 2.5, ix + 2.5, iy - 2.5, iy + 2.5, 37, 38, BL, material=MAT_SATIN)
        v.box(ix - 1.5, ix + 1.5, iy - 1.5, iy + 1.5, 38, 39, BL_L, material=MAT_SATIN)
        # 冷头侧面的两根细冷却管（下到地面）
        v.tube((px + 4.6 * math.cos(math.radians(a + 100)), py + 4.6 * math.sin(math.radians(a + 100)), 31.5),
               (px + 5.4 * math.cos(math.radians(a + 15)), py + 5.4 * math.sin(math.radians(a + 15)), 12.0), 1.3, S2, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L3 分段超导磁体环（12 段）+ 外缘铜绕组 + 冷却管 + 电流引线盒
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    ang = np.degrees(np.arctan2(yy - KY, xx - KX)) % 360
    dt = np.sqrt((rr - R_RING) ** 2 + (zz - Z_RING) ** 2)          # 到环管中心线的距离
    # 主管：沿圆环铺管子
    N = 72
    pts = [(KX + R_RING * math.cos(2 * math.pi * i / N), KY + R_RING * math.sin(2 * math.pi * i / N), Z_RING) for i in range(N + 1)]
    for i in range(N):
        v.tube(pts[i], pts[i + 1], R_TUBE, S1, material=MAT_SATIN)
    ex = exposed(v)
    # 12 段分段缝（每 30°，缝中点在 15°+k·30 → 缝宽 2°）
    seg_pos = ((ang - 15.0) % 30.0)          # 距离段中心的角距（0 = 段中心）
    gap = (seg_pos > 14.0) & (dt > R_TUBE - 2.2)
    clean(v, gap & v.occ & (zz > 36))
    ex = exposed(v)
    tor = ex & (dt >= R_TUBE - 1.6) & (dt <= R_TUBE + 0.6)
    # 段交替明暗（段号奇偶）
    seg_id = np.floor(((ang - 15.0) % 360.0) / 30.0).astype(int)
    paint(v, tor & ((seg_id % 2) == 0), S2, mat=MAT_SATIN)
    paint(v, tor & ((seg_id % 2) == 1), S1, mat=MAT_SATIN)
    # 外缘铜绕组（环外侧赤道带：rr > R_RING，z 在环心附近 ±3）
    wind = tor & (rr > R_RING + 1.0) & (np.abs(zz - Z_RING) <= 3.4) & (dt >= R_TUBE - 1.2)
    paint(v, wind & (np.abs(zz - Z_RING) <= 2.2), CU_D, mat=MAT_SATIN)
    paint(v, wind & (np.abs(zz - Z_RING) <= 0.9), CU, mat=MAT_CHROME)
    # 上/下缘合金白压边（内外两侧的上下面）
    paint(v, tor & (np.abs(np.abs(zz - Z_RING) - (R_TUBE - 0.8)) < 1.1), A0, mat=MAT_SATIN)
    # 内缘暗钢
    paint(v, tor & (rr < R_RING - 1.0) & (np.abs(zz - Z_RING) <= 3.6), G3, mat=MAT_SATIN)
    # 每段顶部青色状态条（段中心 ±4°，顶面 z≈50）
    topm = tor & (zz >= Z_RING + R_TUBE - 1.6) & (seg_pos <= 4.2)
    paint(v, topm, CY_D, mat=MAT_SATIN)
    paint(v, tor & (zz >= Z_RING + R_TUBE - 1.0) & (seg_pos <= 2.6), CY, emi=True)
    # 外缘环向冷却管（r = R_RING + R_TUBE + 1.1，z = Z_RING - 2.2，青）
    RCP = R_RING + R_TUBE + 1.2
    ZCP = Z_RING - 2.6
    cp = [(KX + RCP * math.cos(2 * math.pi * i / N), KY + RCP * math.sin(2 * math.pi * i / N), ZCP) for i in range(N + 1)]
    for i in range(N):
        v.tube(cp[i], cp[i + 1], 1.25, CY_D, material=MAT_SATIN)
    # 4 个电流引线盒（段中心方位 15/105/195/285°，骑在环外缘顶部）
    for k in range(4):
        a = math.radians(15 + k * 90)
        dx, dy = math.cos(a), math.sin(a)
        bx, by = KX + (R_RING + 2.0) * dx, KY + (R_RING + 2.0) * dy
        v.box(bx - 4.5, bx + 4.5, by - 4.5, by + 4.5, 46, 51, S0, material=MAT_SATIN)
        v.box(bx - 4.5, bx + 4.5, by - 4.5, by + 4.5, 51, 52, A0, material=MAT_SATIN)
        v.box(bx - 3.2, bx + 3.2, by - 3.2, by + 3.2, 52, 53, CU, material=MAT_CHROME)
        v.box(bx - 1.6, bx + 1.6, by - 1.6, by + 1.6, 53, 55, CU_D, material=MAT_CHROME)
        v.box(bx - 0.8, bx + 0.8, by - 0.8, by + 0.8, 55, 55, AM, emissive=True)
        # 引线盒外侧蓝色安装脚（阵营色位置 #3）
        v.box(bx + 4 * dx - 1.5, bx + 4 * dx + 1.5, by + 4 * dy - 1.5, by + 4 * dy + 1.5, 44, 46, BL, material=MAT_SATIN)
    # 环底 4 个蓝扣（与立柱夹座对接处，z 37..38）
    for (px, py, a) in PIL:
        v.box(px - 2.4, px + 2.4, py - 2.4, py + 2.4, 37, 38, BL_D, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L4 中央阶梯底座 + 下/上磁镜极靴 + 约束磁通芯 + 4 根吊杆 + 顶信标
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - KX) ** 2 + (yy - KY) ** 2)
    ang = np.degrees(np.arctan2(yy - KY, xx - KX)) % 360
    # ---- 阶梯底座（r 14 → 10 → 8）----
    v.cyl_z(KX, KY, 14.0, 4, 8, G2, material=MAT_SATIN)
    v.cyl_z(KX, KY, 14.6, 4, 5, G3, material=MAT_SATIN)
    v.cyl_z(KX, KY, 13.0, 8, 9, S1, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz >= 6) & (zz <= 7) & (rr > 13.2) & (((ang + 13) % 30) < 18), BL, mat=MAT_SATIN)     # 底座蓝带（阵营色 #4）
    v.cyl_z(KX, KY, 10.0, 9, 24, G3, material=MAT_SATIN)
    v.cyl_z(KX, KY, 10.4, 12, 13, S1, material=MAT_SATIN)
    v.cyl_z(KX, KY, 10.4, 19, 20, S1, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (rr >= 9.4) & (rr <= 10.6) & (zz >= 15) & (zz <= 17) & ((ang % 90) > 10) & ((ang % 90) < 80), BL, mat=MAT_SATIN)
    paint(v, ex & (rr >= 9.4) & (rr <= 10.6) & (zz == 22) & ((ang % 90) > 6) & ((ang % 90) < 84), CY, emi=True)
    v.cyl_z(KX, KY, 8.0, 24, 26, S2, material=MAT_SATIN)

    # ---- 下磁镜极靴（r 11.5，z 26..30）----
    v.cyl_z(KX, KY, 11.5, 26, 29, S1, material=MAT_SATIN)
    v.cyl_z(KX, KY, 11.5, 29, 30, A0, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (rr >= 8.6) & (rr <= 10.6) & (zz >= 27) & (zz <= 29) & ((ang % 20) < 12), CU_D, mat=MAT_SATIN)
    paint(v, ex & (rr >= 8.6) & (rr <= 10.6) & (zz == 28) & ((ang % 20) < 6), CU, mat=MAT_CHROME)
    paint(v, ex & (zz == 30) & (rr <= 8.0), G3)
    paint(v, ex & (zz == 30) & (rr >= 9.6) & (rr <= 11.5), S3)
    paint(v, ex & (zz == 30) & (rr <= 4.4), CY, emi=True)

    # ---- 约束磁通芯（自发光细柱，z 31..60）----
    for z in range(31, 61):
        t = (z - 31) / 29.0
        r_here = 1.5 + 0.9 * math.sin(math.pi * t)            # 中间略粗、两端收尖
        v.cyl_z(KX, KY, r_here, z, z, CY, emissive=True, material=MAT_SATIN)
    for z in range(38, 54):
        v.cyl_z(KX, KY, 0.9, z, z, PL, emissive=True, material=MAT_SATIN)

    # ---- 上磁镜极靴（r 11.5，z 60..63）+ 吊杆 ×4 + 顶信标 ----
    v.cyl_z(KX, KY, 11.5, 61, 63, S1, material=MAT_SATIN)
    v.cyl_z(KX, KY, 11.5, 60, 61, CU_D, material=MAT_SATIN)
    v.cyl_z(KX, KY, 11.5, 63, 64, A0, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (rr >= 8.6) & (rr <= 10.6) & (zz == 61) & ((ang % 20) < 12), CU, mat=MAT_CHROME)
    paint(v, ex & (zz == 60) & (rr <= 4.4), CY, emi=True)
    paint(v, ex & (zz == 64) & (rr <= 11.5) & (rr >= 9.6), S3)
    paint(v, ex & (zz == 64) & (rr <= 4.0), G3)
    # 顶部小信标（阶梯 + 青灯）
    v.cyl_z(KX, KY, 4.2, 64, 66, G3, material=MAT_SATIN)
    v.cyl_z(KX, KY, 3.0, 66, 67, S2, material=MAT_SATIN)
    v.cyl_z(KX, KY, 2.0, 67, 69, CY, emissive=True)
    v.cyl_z(KX, KY, 1.0, 69, 71, CY_L, emissive=True)
    # 4 根吊杆：从磁体环内侧上缘 (r 29.5, z 50.0) → 上极靴外缘 (r 10.6, z 62.5)，方位 45/135/225/315
    for a in (45, 135, 225, 315):
        ra = math.radians(a)
        p0 = (KX + 29.6 * math.cos(ra), KY + 29.6 * math.sin(ra), 50.2)
        p1 = (KX + 10.4 * math.cos(ra), KY + 10.4 * math.sin(ra), 62.6)
        v.tube(p0, p1, 1.35, S3, material=MAT_SATIN)
        v.box(p0[0] - 1.8, p0[0] + 1.8, p0[1] - 1.8, p0[1] + 1.8, 49, 51, BL_D, material=MAT_SATIN)   # 吊点蓝扣
        v.tube((p1[0], p1[1], p1[2]), (p1[0] * 0.96 + KX * 0.04, p1[1] * 0.96 + KY * 0.04, 63.4), 1.35, S3, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L5 细节：液氦杜瓦罐 ×2 + 地面低温管路 + 控制柜 + 警示柱 + 标志灯
# ============================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # ---- 液氦杜瓦罐 ×2（后角 14,13 与 82,13）----
    for (tx, ty) in [(14, 13), (82, 13)]:
        v.cyl_z(tx, ty, 6.6, 4, 5, G2, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.8, 5, 22, S0, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.2, 22, 24, S2, material=MAT_SATIN)
        v.cyl_z(tx, ty, 2.2, 24, 26, G3, material=MAT_SATIN)
        v.cyl_z(tx, ty, 6.1, 11, 15, BL, material=MAT_SATIN)          # 蓝环带
        v.cyl_z(tx, ty, 6.1, 15, 16, BL_L, material=MAT_SATIN)
        v.cyl_z(tx, ty, 6.1, 10, 11, BL_D, material=MAT_SATIN)
        v.cyl_z(tx, ty, 6.1, 6, 7, S2, material=MAT_SATIN)
        v.cyl_z(tx, ty, 2.6, 26, 27, CY, emissive=True)
        v.box(tx - 2.4, tx + 2.4, ty - 6.2, ty - 6.0, 17, 20, A1, material=MAT_SATIN)   # 铭牌
        v.box(tx - 0.8, tx + 0.8, ty - 6.4, ty - 6.1, 18, 19, HY, material=MAT_SATIN)
    # ---- 地面低温管路（z 5.5 圆管 + 法兰 + 弯头）：杜瓦罐 → 立柱底座 ----
    runs = [
        [(14, 13, 5.5), (14, 24, 5.5), (22, 30, 5.5), (25, 29, 5.5)],
        [(82, 13, 5.5), (82, 24, 5.5), (74, 30, 5.5), (70, 29, 5.5)],
    ]
    for run in runs:
        for i in range(len(run) - 1):
            v.tube(run[i], run[i + 1], 1.9, S2, material=MAT_SATIN)
        for p in run[1:-1]:
            v.tube((p[0] - 0.5, p[1] - 0.5, p[2] - 0.5), (p[0] + 0.5, p[1] + 0.5, p[2] + 0.5), 2.5, G3, material=MAT_SATIN)
            v.tube((p[0], p[1], p[2] + 0.6), (p[0], p[1], p[2] + 1.2), 1.6, CY_D, material=MAT_SATIN)
    # 环形液氦总管（地面 r=16，z 5.5，绕中央底座一圈）
    N = 40
    for i in range(N):
        a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        v.tube((KX + 16.5 * math.cos(a0), KY + 16.5 * math.sin(a0), 5.6), (KX + 16.5 * math.cos(a1), KY + 16.5 * math.sin(a1), 5.6), 1.4, S2, material=MAT_SATIN)
    # ---- 控制柜（前右 76..84, 82..87）----
    v.box(74, 81, 82, 86, 4, 15, G3, material=MAT_SATIN)
    v.box(74, 81, 82, 86, 15, 16, S2, material=MAT_SATIN)
    v.box(75, 80, 86, 86, 9, 13, G1, material=MAT_GLASS)
    for k in range(3):
        v.box(75 + k * 2, 75 + k * 2, 86, 86, 11 + (k % 2), 11 + (k % 2), CY if k != 1 else AM, emissive=True)
    v.box(75, 80, 86, 86, 14, 14, BL, material=MAT_SATIN)       # 面板蓝条
    v.box(74, 81, 82, 86, 6, 7, BL_D, material=MAT_SATIN)
    # ---- 警示短柱 ×4 + 标志灯 ----
    for (sx, sy) in [(10, 84), (36, 88), (88, 70), (88, 26)]:
        v.box(sx, sx + 1, sy - 1, sy + 1, 4, 8, HY, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 6, 6, HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 9, 9, AM, emissive=True)
    for (lx, ly) in [(24, 86), (64, 88), (88, 48)]:
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 4, 5, G3, material=MAT_SATIN)
        v.box(lx - 0.6, lx + 0.6, ly - 0.6, ly + 0.6, 5, 6, AM, emissive=True)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_pillars", build_l2), ("L3_ring", build_l3),
                     ("L4_core", build_l4), ("L5_details", build_l5)]:
        v = fn()
        p = export_part(v, OUT, name)
        p["team"] = __import__("team_color").write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()