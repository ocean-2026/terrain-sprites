#!/usr/bin/env python3
"""3D 打印厂（War Factory · 全新全封闭厂房）rig · 分层拆解版（5 层）。

红警盟军风格（不照抄参考图）：整体近似立方体、4 长 × 3 宽占地，全封闭墙体 + 平屋顶
（可开合层 L3）+ 前部大卷帘门（独立可动层 L4）。钢灰钢板墙 + 阵营蓝腰线 + 高位青色
高窗带 + 侧置滤风筒 + 角楼桅杆黑旗 + 板条 / 油桶细部。

分层（每层一个独立 part，viewer 里可 Explode 竖直拆层 / 复选显隐）：
  L1_base    基座地台（混凝土板 + 拼缝 + 蓝裙边 + 前缘琥珀警示条 + 四角柱脚墩）
  L2_walls   三面厂房墙 + 前墙两段（门洞留出）+ 下部混凝土带 + 钢板竖肋 + 蓝腰线 + 高位高窗带
  L3_roof    平屋顶（屋面板 + 女儿墙 + 蓝檐带 + 中央天窗 + 滤风筒 ×2 + 空调箱 + 角灯 + 天线）—— 可开合层
  L4_door    正面卷帘大门（拱形门洞 + 钢帘片 + 底缘黄黑警示条 + 卷轴箱）—— 独立可动层
  L5_details 侧置滤风筒 ×2 + 沿墙管路 + 角楼桅杆 + 黑旗 + 板条箱 + 油桶 + 前场警示柱
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, pack_rig_atlas, build_rig_viewer,
    MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "war_factory_rig"
W, L, H = 128, 96, 76

# ---- 统一色板（同 printer / vehicle 既有画风）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (230, 168, 46), (28, 30, 34)
GLASS, GLASS_L, GLASS_HI, GLASS_D = (26, 64, 84), (40, 92, 116), (150, 214, 228), (18, 44, 58)

# 外墙范围：外皮 x ∈ [10..117]，y ∈ [10..85]，墙厚 4
WX0, WX1, WY0, WY1 = 10, 117, 10, 85
WZ0, WZ1 = 6, 50
# 门洞：x 46..82，z 6..44（卷帘门在 L4）
DX0, DX1, DZ0, DZ1 = 46, 82, 6, 44
# 四角角楼中心
TOWERS = [(14, 14), (113, 14), (14, 81), (113, 81)]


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
# L1 基座地台  z 0..6
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    v.box(2, 125, 2, 93, 0, 5, G1, material=MAT_SATIN)
    v.box(4, 123, 4, 91, 2, 4, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 7) & (xx <= 120) & (yy >= 7) & (yy <= 88)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    seams = top & inner & (((xx - 7) % 13 == 0) | ((yy - 7) % 13 == 0))
    paint(v, seams, C1)
    # 蓝裙边（板侧面 z 2..4）
    side = ex & (zz >= 2) & (zz <= 4) & ~top
    paint(v, side & (zz == 4), BL)
    paint(v, side & (zz == 3), BL_D)
    paint(v, side & (zz == 2), G2)
    # 前缘琥珀警示短条（+y 前沿）
    dash = top & (yy >= 88) & (xx >= 20) & (xx <= 108) & (((xx // 4) % 2) == 0)
    paint(v, dash, HY, mat=MAT_SATIN)
    # 四角柱脚墩（角楼基座，10×10，z 4..9）
    for (cx, cy) in TOWERS:
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 8, G2, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 4, G3, material=MAT_SATIN)
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, 8, 9, S1, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 5, 6, G3, material=MAT_SATIN)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 三面墙 + 前墙两段  z 6..52
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 后墙 y 10..13
    v.box(WX0, WX1 - 1, WY0, WY0 + 3, WZ0, WZ1, S1, material=MAT_SATIN)
    # 左墙 x 10..13 / 右墙 x 114..117
    v.box(WX0, WX0 + 3, WY0, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)
    v.box(WX1 - 4, WX1 - 1, WY0, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)
    # 前墙两段（门洞 x 46..82 留出）
    v.box(16, DX0 - 1, WY1 - 3, WY1, WZ0, WZ1, S1, material=MAT_SATIN)
    v.box(DX1 + 1, 111, WY1 - 3, WY1, WZ0, WZ1, S1, material=MAT_SATIN)

    ex = exposed(v)
    wall = v.occ & (zz >= WZ0) & (zz <= WZ1) & (
        (yy <= WY0 + 3) | (xx <= WX0 + 3) | (xx >= WX1 - 4) | (yy >= WY1 - 3))
    along_x = (yy <= WY0 + 3) | (yy >= WY1 - 3)
    coord = np.where(along_x, xx, yy)

    # 下部混凝土带 z 6..13
    base = wall & (zz <= 13)
    paint(v, base, C0, mat=MAT_MATTE)
    paint(v, base & (zz == 13), G3, mat=MAT_SATIN)
    paint(v, base & (zz == 7), C1, mat=MAT_MATTE)
    # 钢板墙 z 14..25：竖向压筋
    pan = wall & (zz >= 14) & (zz <= 25)
    rib_d = (coord % 6) == 0
    rib_l = (coord % 6) == 1
    paint(v, pan, S1, mat=MAT_SATIN)
    paint(v, pan & rib_d, S0, mat=MAT_SATIN)
    paint(v, pan & rib_l, S2, mat=MAT_SATIN)
    # 阵营蓝腰线 z 26..28
    band = wall & (zz >= 26) & (zz <= 28)
    paint(v, band, BL, mat=MAT_SATIN)
    paint(v, band & (zz == 26), BL_D, mat=MAT_SATIN)
    paint(v, band & (zz == 28), BL_L, mat=MAT_SATIN)
    seg = wall & (zz == 27) & (((coord % 12) >= 4) & ((coord % 12) <= 7))
    paint(v, seg, AM, mat=MAT_SATIN)
    # 上部钢板 z 29..38
    up = wall & (zz >= 29) & (zz <= 38)
    paint(v, up, S1, mat=MAT_SATIN)
    paint(v, up & rib_d, S0, mat=MAT_SATIN)
    paint(v, up & rib_l, S2, mat=MAT_SATIN)
    # 高位高窗玻璃带 z 41..47：每 14 格一樘窗
    win = wall & (zz >= 41) & (zz <= 47)
    blk = coord % 14
    is_win = (blk >= 2) & (blk <= 10)
    paint(v, win & ~is_win, S2, mat=MAT_SATIN)
    paint(v, win & is_win, GLASS, mat=MAT_GLASS)
    paint(v, win & is_win & (zz == 41), GLASS_D, mat=MAT_GLASS)
    paint(v, win & is_win & (zz == 47), GLASS_D, mat=MAT_GLASS)
    hl = win & is_win & ((((coord * 2 + zz * 3) % 17) < 2))
    paint(v, hl, GLASS_HI, emi=True, mat=MAT_GLASS)
    paint(v, win & is_win & (blk == 6), S0, mat=MAT_SATIN)
    # 檐口 z 48..52
    cor = wall & (zz >= 48) & (zz <= 52)
    paint(v, cor, S2, mat=MAT_SATIN)
    paint(v, cor & (zz == 48), G3, mat=MAT_SATIN)
    paint(v, cor & (zz == 49), S1, mat=MAT_SATIN)
    paint(v, cor & (zz == 52), A0, mat=MAT_SATIN)
    # 檐口下沿青色灯带（外皮 z=48，每 4 格亮 3）
    strip = ex & (zz == 48) & wall & (((coord % 4) != 0) & (coord >= 14) & (coord <= 112))
    paint(v, strip, CY_D, emi=True)
    # 四角角楼 z 6..56
    for (cx, cy) in TOWERS:
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 9, 54, G3, material=MAT_SATIN)
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, 10, 52, S1, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 26, 28, BL, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 53, 55, S2, material=MAT_SATIN)
        v.box(cx - 6, cx + 6, cy - 6, cy + 6, 55, 56, G3, material=MAT_SATIN)
    ex = exposed(v)
    for (cx, cy) in TOWERS:
        near = (np.abs(xx - cx) <= 6) & (np.abs(yy - cy) <= 6)
        paint(v, ex & near & (zz == 56), A0, mat=MAT_SATIN)
        paint(v, ex & near & (zz == 27), BL_L, mat=MAT_SATIN)
        paint(v, ex & near & (zz == 26), BL_D, mat=MAT_SATIN)
        v.box(cx - 5, cx - 4, cy - 1, cy, 57, 57, AM, emissive=True)
        v.box(cx + 4, cx + 5, cy - 1, cy, 57, 57, AM, emissive=True)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.10, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L3 平屋顶（可开合层）  z 52..70
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 屋面板（覆盖外墙顶）
    v.box(8, 119, 8, 87, 52, 53, G2, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == 53)
    paint(v, top, S1, mat=MAT_SATIN)
    seams = top & (((xx - 8) % 11 == 0) | ((yy - 8) % 11 == 0))
    paint(v, seams, S0, mat=MAT_SATIN)
    # 女儿墙 z 54..58（四周，厚 4）
    v.box(8, 119, 8, 11, 54, 58, S2, material=MAT_SATIN)
    v.box(8, 119, 84, 87, 54, 58, S2, material=MAT_SATIN)
    v.box(8, 11, 8, 87, 54, 58, S2, material=MAT_SATIN)
    v.box(116, 119, 8, 87, 54, 58, S2, material=MAT_SATIN)
    ex = exposed(v)
    par = v.occ & (zz >= 54) & (zz <= 58)
    paint(v, par, S2, mat=MAT_SATIN)
    outer = ex & par
    paint(v, outer & (zz == 55), BL_D, mat=MAT_SATIN)
    paint(v, outer & (zz == 56), BL, mat=MAT_SATIN)
    paint(v, outer & (zz == 57), BL_L, mat=MAT_SATIN)
    paint(v, outer & (zz == 58), A0, mat=MAT_SATIN)
    # 中央天窗 x 36..92, y 26..68, z 54..58
    v.box(36, 92, 26, 68, 53, 54, S1, material=MAT_SATIN)
    v.box(38, 90, 28, 66, 54, 56, GLASS, material=MAT_GLASS)
    gl = ex & (zz >= 54) & (zz <= 56) & (xx >= 38) & (xx <= 90) & (yy >= 28) & (yy <= 66)
    paint(v, gl, GLASS, mat=MAT_GLASS)
    paint(v, gl & (((xx * 3 + yy * 2) % 23) < 3), GLASS_HI, emi=True, mat=MAT_GLASS)
    paint(v, gl & (((xx * 3 + yy * 2) % 23) == 5), GLASS_L, mat=MAT_GLASS)
    for fx in range(38, 91, 8):
        v.box(fx, fx + 1, 27, 67, 54, 57, S1, material=MAT_SATIN)
    v.box(37, 91, 27, 28, 54, 57, S1, material=MAT_SATIN)
    v.box(37, 91, 66, 67, 54, 57, S1, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 57) & (xx >= 37) & (xx <= 91) & (yy >= 27) & (yy <= 67), A0, mat=MAT_SATIN)
    # 滤风筒 ×2（(30,70) 与 (98,26)，r 7，z 54..64）
    for (cx, cy) in ((30, 70), (98, 26)):
        v.cyl_z(cx, cy, 7, 53, 61, S1, material=MAT_SATIN)
        v.cyl_z(cx, cy, 8, 61, 62, S3, material=MAT_SATIN)
        v.cyl_z(cx, cy, 6, 62, 62, G2, material=MAT_SATIN)
        v.cyl_z(cx, cy, 1.6, 62, 64, S0, material=MAT_SATIN)
        v.cyl_z(cx, cy, 2.6, 64, 64, S2, material=MAT_SATIN)
    ex = exposed(v)
    for (cx, cy) in ((30, 70), (98, 26)):
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        ang = np.arctan2(yy - cy, xx - cx)
        paint(v, ex & (rr <= 6.6) & (rr >= 5.4) & (zz >= 54) & (zz <= 60) &
              ((np.round(ang * 5) % 2) == 0), S2, mat=MAT_SATIN)
        paint(v, ex & (zz == 61) & (rr <= 5.4) & (rr >= 1.6) & ((np.round(ang * 2) % 2) == 0), S0, mat=MAT_SATIN)
        paint(v, ex & (rr <= 6.6) & (zz == 53), BL_D, mat=MAT_SATIN)
    # 空调箱 ×2（后左 / 前右）
    for (ax0, ax1, ay0, ay1) in ((14, 30, 16, 30), (98, 114, 66, 80)):
        v.box(ax0, ax1, ay0, ay1, 53, 58, S1, material=MAT_SATIN)
        v.box(ax0 + 1, ax1 - 1, ay0 + 1, ay1 - 1, 59, 59, S3, material=MAT_SATIN)
        v.box(ax0 + 2, ax1 - 2, ay0 + 2, ay1 - 2, 59, 59, G2, material=MAT_SATIN)
    ex = exposed(v)
    for (ax0, ax1, ay0, ay1) in ((14, 30, 16, 30), (98, 114, 66, 80)):
        side = ex & (xx >= ax0) & (xx <= ax1) & (yy >= ay0) & (yy <= ay1) & (zz >= 54) & (zz <= 57)
        paint(v, side & ~((yy == ay0) | (yy == ay1)) & ((zz == 55) | (zz == 56)), G3, mat=MAT_SATIN)
        topf = ex & (zz == 59) & (xx >= ax0 + 1) & (xx <= ax1 - 1) & (yy >= ay0 + 1) & (yy <= ay1 - 1)
        paint(v, topf & (((xx + yy) % 3) == 0), S0, mat=MAT_SATIN)
    # 四角琥珀航标灯
    for (cx, cy) in TOWERS:
        v.box(cx - 1, cx + 1, cy - 1, cy + 1, 56, 58, G3, material=MAT_SATIN)
        v.box(cx - 1, cx + 1, cy - 1, cy + 1, 59, 59, AM, emissive=True)
    # 天线桅（前右角 x 110, y 78，z 56..72）
    v.box(110, 110, 78, 78, 56, 71, S2, material=MAT_SATIN)
    v.box(108, 112, 78, 78, 66, 66, S1, material=MAT_SATIN)
    v.box(109, 111, 78, 78, 70, 70, S1, material=MAT_SATIN)
    v.box(110, 110, 78, 78, 72, 72, AM, emissive=True)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L4 正面卷帘大门（拱形门洞 + 钢帘片）  z 5..46
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    y0, y1 = WY1 - 3, WY1 - 1
    half = (DX1 - DX0) / 2.0
    cx = (DX0 + DX1) / 2.0
    # 11 片帘板：每片高 3.5，z 5..43；拱形顶部随 x 收窄
    for s in range(11):
        zt = DZ0 + s * 3.5
        zb = zt + 3
        col_body = S2 if s % 2 == 0 else S1
        # 拱形：随层高减小 x 区间（拱心 z≈40）
        arch = 0.0
        if zt > 34:
            arch = (zt - 34) / 9.0 * 3.0
        v.box(DX0 + int(arch), DX1 - int(arch), y0 + 1, y1, zt, zb, col_body, material=MAT_SATIN)
        v.box(DX0 + int(arch) + 1, DX1 - int(arch) - 1, y1 + 1, y1 + 1, zt + 1, zt + 2,
              S3 if s % 2 == 0 else S2, material=MAT_SATIN)
    ex = exposed(v)
    door = v.occ
    paint(v, ex & ((zz - DZ0) % 4 == 3), S3, mat=MAT_SATIN)
    paint(v, ex & ((zz - DZ0) % 4 == 0) & (zz > DZ0), G3, mat=MAT_SATIN)
    # 最底一片：黄黑斜纹警示带
    hz = door & (zz >= DZ0) & (zz <= DZ0 + 3) & (((xx + zz * 2) % 6) < 3)
    paint(v, hz & (yy >= y0), HY, mat=MAT_SATIN)
    paint(v, door & (zz >= DZ0) & (zz <= DZ0 + 3) & ~hz & (yy >= y0), HK, mat=MAT_SATIN)
    # 底缘胶条
    v.box(DX0, DX1 - 1, y0 + 1, y1, 3, 4, G2, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 4) & (yy == y1 + 1), G3, mat=MAT_SATIN)
    # 门面中央蓝色厂徽条
    band = door & (yy >= y0) & (zz >= 20) & (zz <= 26) & (xx >= 52) & (xx <= 76)
    paint(v, band & (((xx + zz) % 5) != 0), BL, mat=MAT_SATIN)
    paint(v, band & (((xx + zz) % 5) == 0), BL_L, mat=MAT_SATIN)
    # 卷轴箱（门楣内，x 48..80, y 81..84, z 44..48）
    v.box(DX0 + 2, DX1 - 2, 81, 84, 44, 47, G3, material=MAT_SATIN)
    v.box(DX0 + 4, DX1 - 4, 81, 83, 45, 46, S0, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L5 细部：滤风筒 / 管路 / 桅杆黑旗 / 板条箱 / 油桶 / 警示柱
# ============================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 侧置滤风筒 ×2（右墙外侧，x 120..124, y 26 / 66）
    for cy in (26, 66):
        v.cyl_z(121, cy, 5, 12, 34, S1, material=MAT_SATIN)
        v.cyl_z(121, cy, 6, 34, 35, S3, material=MAT_SATIN)
        v.cyl_z(121, cy, 4, 35, 35, G2, material=MAT_SATIN)
    # 沿墙管路（后侧墙顶沿 y 12，两根 x 20..108）
    v.box(20, 108, 11, 12, 36, 37, S0, material=MAT_SATIN)
    v.box(20, 108, 11, 12, 39, 39, S2, material=MAT_SATIN)
    # 角楼桅杆（前左 x 14, y 81，z 56..70）+ 黑旗
    v.box(14, 14, 81, 81, 56, 68, S2, material=MAT_SATIN)
    v.box(12, 16, 81, 81, 64, 64, S1, material=MAT_SATIN)
    # 旗帜（深色旗面，自杆向 +x 展开）
    v.box(15, 24, 80, 82, 63, 67, HK, material=MAT_MATTE)
    v.box(15, 24, 80, 82, 65, 65, G1, material=MAT_MATTE)
    # 板条箱 ×3（前右空地 x 92..108, y 76..88）
    v.box(94, 104, 78, 87, 5, 11, C1, material=MAT_MATTE)
    v.box(96, 103, 80, 86, 12, 16, C2, material=MAT_MATTE)
    v.box(106, 112, 80, 86, 5, 10, C0, material=MAT_MATTE)
    ex = exposed(v)
    cr = ex & (xx >= 94) & (xx <= 112) & (yy >= 78) & (yy <= 87) & (zz >= 5) & (zz <= 16)
    paint(v, cr & (zz == 11), S0, mat=MAT_SATIN)
    # 油桶 ×3（后左空地 x 20..30, y 76..86）
    for (bx, by) in ((22, 80), (28, 82), (22, 86)):
        v.cyl_z(bx, by, 4, 5, 12, G3, material=MAT_SATIN)
        v.cyl_z(bx, by, 4, 12, 12, S2, material=MAT_SATIN)
        v.cyl_z(bx, by, 2, 12, 12, S0, material=MAT_CHROME)
    # 前场警示短柱 ×2（门两侧）
    for (sx, sy) in ((38, 82), (90, 82)):
        for k in range(5):
            v.box(sx, sx + 1, sy, sy + 1, 5 + k, 5 + k, HY if k % 2 == 0 else HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy, sy + 1, 10, 10, AM, emissive=True)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


PARTS = [("L1_base", build_l1), ("L2_walls", build_l2), ("L3_roof", build_l3),
         ("L4_door", build_l4), ("L5_details", build_l5)]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*"):
        if f.suffix == ".png":
            f.unlink()
    parts = []
    for name, fn in PARTS:
        v = fn()
        p = export_part(v, OUT, name)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    meta = pack_rig_atlas(rig, OUT)
    print("atlas", meta["width"], meta["height"], "rows", {k: v["y"] for k, v in meta["parts"].items()})
    html = build_rig_viewer(rig, OUT / "war_factory_viewer.html", "War Factory — Rig Viewer")
    print("viewer", html, html.stat().st_size)


if __name__ == "__main__":
    main()
