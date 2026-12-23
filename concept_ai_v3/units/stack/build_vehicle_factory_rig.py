#!/usr/bin/env python3
"""载具装配厂 · 车厂（Vehicle Assembly Plant）rig · 分层拆解版（6 层）。

沿用 units 平滑画风（VoxelVolume 程序化雕塑）+ 游戏统一色板（石墨/钢灰/合金白 + 青 + 琥珀 + 阵营蓝）。
造型：一座 96×96 的方形总装厂房 ——
  三面钢板墙（下部混凝土基座带 + 竖向压筋 + 阵营蓝腰线 + 上部高窗玻璃带 + 檐口灯带）
  + 四角角楼柱 + 正面大开口（门枕墙 + 门楣横梁 + 两侧门导轨）
  + 平屋顶（女儿墙 + 蓝色檐带 + 中央天窗 + 通风筒 ×2 + 空调箱 ×2 + 角灯 + 天线）
  + 正面卷帘门（10 片钢帘 + 底缘黄黑警示条）
  + 室内天车（两条行车轨 + 工字钢主梁 + 小车 + 吊索吊钩）
  + 装配线细节（中央升降装配台 + 焊装机械臂 ×2 + 轮胎架 / 工具柜 + 控制台 + 警示柱）。

分层（每层一个独立 part，viewer 里可 Explode 竖直拆层 / 复选显隐）：
  L1_base    基座地台（混凝土板 + 拼缝 + 蓝裙边 + 行车引导虚线 + 装配台虚线圈 + 警示短条 + 四角柱脚墩）
  L2_walls   三面厂房墙 + 前墙两段 + 角楼 + 门楣横梁 + 门导轨
  L3_roof    平屋顶（屋面 + 女儿墙 + 蓝檐带 + 天窗 + 通风筒 + 空调箱 + 角灯 + 天线）
  L4_door    正面卷帘门（钢帘 10 片 + 底缘警示条 + 卷轴箱）
  L5_crane   室内天车（行车轨 ×2 + 工字主梁 + 走行小车 + 吊索吊钩）
  L6_details 装配台 / 焊装机械臂 ×2 / 轮胎架 / 工具柜 / 控制台 / 警示柱 ×2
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

OUT = HERE.parent / "rigs" / "vehicle_factory_rig"
W, L, H = 96, 96, 80

# ---- 统一色板（同 printer / yard）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (230, 168, 46), (28, 30, 34)
GLASS, GLASS_L, GLASS_HI, GLASS_D = (26, 64, 84), (40, 92, 116), (150, 214, 228), (18, 44, 58)

# 墙体范围：外皮 x,y ∈ [8..88)，墙厚 4；屋顶顶面 z=52
WX0, WX1, WY0, WY1 = 8, 88, 8, 88
WZ0, WZ1 = 4, 52
# 门洞：x 22..74，z 5..46（卷帘门在 L4）
DX0, DX1, DZ0, DZ1 = 22, 74, 5, 46
# 四角角楼中心
TOWERS = [(11, 11), (85, 11), (11, 85), (85, 85)]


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
# L1 基座地台  z 0..9
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    v.rrect_prism(2, 94, 2, 94, 0, 1, 8, G1, material=MAT_SATIN)
    v.rrect_prism(4, 92, 4, 92, 2, 4, 6, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 9) & (xx <= 86) & (yy >= 9) & (yy <= 86)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    seams = top & inner & (((xx - 9) % 13 == 0) | ((yy - 9) % 13 == 0))
    paint(v, seams, C1)
    # 青色引导方框（内缩一圈，2 格宽）
    guide = top & inner & ((((xx >= 13) & (xx <= 14)) | ((xx >= 81) & (xx <= 82))) & (yy >= 13) & (yy <= 82) |
                           (((yy >= 13) & (yy <= 14)) | ((yy >= 81) & (yy <= 82))) & (xx >= 13) & (xx <= 82))
    paint(v, guide, CY_D)
    # 行车引导虚线：两条车道线 x=35..36 / x=59..60（车宽 18，居中 x=39..57）
    lane = top & (((xx == 35) | (xx == 36) | (xx == 59) | (xx == 60)) & (yy >= 16) & (yy <= 82)) & (((yy // 5) % 2) == 0)
    paint(v, lane, CY_D)
    # 装配台虚线圈（中心 (48,46)，半径 17 / 8，四段虚线）
    rr = np.sqrt((xx - 48.0) ** 2 + (yy - 46.0) ** 2)
    ring = top & (np.abs(rr - 17.0) < 1.2) & (((xx + yy) // 3) % 4 < 3)
    paint(v, ring, CY_D)
    inner_ring = top & (np.abs(rr - 8.0) < 1.1) & (((xx - yy) // 3) % 3 < 2)
    paint(v, inner_ring, CY_D)
    # 板侧面：蓝裙边
    side = ex & (zz >= 2) & (zz <= 4) & ~top
    paint(v, side & (zz == 4), BL)
    paint(v, side & (zz == 3), BL_D)
    paint(v, side & (zz == 2), G2)
    # 前缘琥珀警示短条（+y / +x 两条可见前沿）
    dash_y = top & (yy >= 85) & (yy <= 87) & (xx >= 26) & (xx <= 70) & (((xx // 4) % 2) == 0)
    dash_x = top & (xx >= 85) & (xx <= 87) & (yy >= 26) & (yy <= 70) & (((yy // 4) % 2) == 0)
    paint(v, dash_y | dash_x, HY, mat=MAT_SATIN)
    # 四角小灯
    for lx, ly in [(6, 6), (89, 6), (6, 89), (89, 89)]:
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 3, 4, AM, emissive=True)
    # 四角柱脚墩（角楼基座，10×10，z 4..9）
    for (cx, cy) in TOWERS:
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 8, G2, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 4, G3, material=MAT_SATIN)
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, 8, 9, S1, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 5, 6, G3, material=MAT_SATIN)
    ex = exposed(v)
    for (cx, cy) in TOWERS:
        m = ex & (zz == 9) & (xx >= cx - 4) & (xx <= cx + 4) & (yy >= cy - 4) & (yy <= cy + 4) & \
            (((xx - cx) % 2 == 0) & ((yy - cy) % 2 == 0))
        paint(v, m, A0, mat=MAT_CHROME)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 三面厂房墙 + 前墙两段 + 角楼 + 门楣 + 门导轨  z 4..56
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 墙体毛坯（厚 4）
    v.box(WX0, WX1 - 1, WY0, WY0 + 3, WZ0, WZ1, S1, material=MAT_SATIN)          # 后墙 y 8..11
    v.box(WX0, WX0 + 3, WY0, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)          # 左墙 x 8..11
    v.box(WX1 - 4, WX1 - 1, WY0, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)      # 右墙 x 84..87? (88-4=84..87)
    v.box(16, DX0 - 1, WY1 - 4, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)       # 前墙左段 x 16..21
    v.box(DX1 + 1, 80, WY1 - 4, WY1 - 1, WZ0, WZ1, S1, material=MAT_SATIN)       # 前墙右段 x 75..80
    ex = exposed(v)
    # 墙面域：外侧四面（不含角楼区）
    wall = v.occ & (zz >= WZ0) & (zz <= WZ1) & (
        (yy <= WY0 + 3) | (xx <= WX0 + 3) | (xx >= WX1 - 4) | (yy >= WY1 - 4))
    along_x = (yy <= WY0 + 3) | (yy >= WY1 - 4)          # 后墙 / 前墙：沿墙坐标 = x
    coord = np.where(along_x, xx, yy)                    # 左右墙：沿墙坐标 = y
    # 下部混凝土基座带 z 4..8
    base = wall & (zz <= 8)
    paint(v, base, C0, mat=MAT_MATTE)
    paint(v, base & (zz == 8), G3, mat=MAT_SATIN)
    paint(v, base & (zz == 5), C1, mat=MAT_MATTE)
    # 钢板墙 z 9..29：竖向压筋（每 6 格一条暗缝 + 亮棱）
    pan = wall & (zz >= 9) & (zz <= 29)
    rib_d = (coord % 6) == 0
    rib_l = (coord % 6) == 1
    paint(v, pan, S1, mat=MAT_SATIN)
    paint(v, pan & rib_d, S0, mat=MAT_SATIN)
    paint(v, pan & rib_l, S2, mat=MAT_SATIN)
    paint(v, pan & (((coord // 6) % 4) == 2) & ~rib_d & ~rib_l, (118, 127, 135), mat=MAT_SATIN)
    # 阵营蓝腰线 z 30..32
    band = wall & (zz >= 30) & (zz <= 32)
    paint(v, band, BL, mat=MAT_SATIN)
    paint(v, band & (zz == 30), BL_D, mat=MAT_SATIN)
    paint(v, band & (zz == 32), BL_L, mat=MAT_SATIN)
    # 腰线上的琥珀/白短划（每 12 格一段）
    seg = wall & (zz == 31) & (((coord % 12) >= 4) & ((coord % 12) <= 7))
    paint(v, seg, AM, emi=False, mat=MAT_SATIN)
    # 上部钢板 z 33..39
    up = wall & (zz >= 33) & (zz <= 39)
    paint(v, up, S1, mat=MAT_SATIN)
    paint(v, up & rib_d, S0, mat=MAT_SATIN)
    paint(v, up & rib_l, S2, mat=MAT_SATIN)
    # 高窗玻璃带 z 40..46：每 14 格一樘窗（窗宽 9，窗间墙 5）
    win = wall & (zz >= 40) & (zz <= 46)
    blk = coord % 14
    is_win = (blk >= 2) & (blk <= 10)
    paint(v, win & ~is_win, S2, mat=MAT_SATIN)                       # 窗间墙
    paint(v, win & is_win, GLASS, mat=MAT_GLASS)                      # 窗玻璃
    paint(v, win & is_win & (zz == 40), GLASS_D, mat=MAT_GLASS)       # 下缘暗
    paint(v, win & is_win & (zz == 46), GLASS_D, mat=MAT_GLASS)
    hl = win & is_win & ((((coord * 2 + zz * 3) % 17) < 2))
    paint(v, hl, GLASS_HI, emi=True, mat=MAT_GLASS)                   # 斜向高光
    paint(v, win & is_win & (blk == 6), S0, mat=MAT_SATIN)            # 竖中梃
    paint(v, win & is_win & (zz == 43) & (blk == 4) | win & is_win & (zz == 43) & (blk == 8), CY_D, emi=False, mat=MAT_GLASS)
    # 檐口 z 47..52
    cor = wall & (zz >= 47) & (zz <= 52)
    paint(v, cor, S2, mat=MAT_SATIN)
    paint(v, cor & (zz == 47), G3, mat=MAT_SATIN)
    paint(v, cor & (zz == 48), S1, mat=MAT_SATIN)
    paint(v, cor & (zz == 52), A0, mat=MAT_SATIN)
    # 檐口下沿青色灯带（外皮 z=47，每 4 格亮 3）
    ex = exposed(v)
    strip = ex & (zz == 47) & wall & (((coord % 4) != 0) & (coord >= 14) & (coord <= 82))
    paint(v, strip, CY_D, emi=True)
    # ---- 四角角楼 z 4..58 ----
    for (cx, cy) in TOWERS:
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 9, 56, G3, material=MAT_SATIN)
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, 10, 54, S1, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 30, 32, BL, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 55, 57, S2, material=MAT_SATIN)
        v.box(cx - 6, cx + 6, cy - 6, cy + 6, 57, 58, G3, material=MAT_SATIN)
    ex = exposed(v)
    for (cx, cy) in TOWERS:
        near = (np.abs(xx - cx) <= 6) & (np.abs(yy - cy) <= 6)
        paint(v, ex & near & (zz == 58), A0, mat=MAT_SATIN)
        paint(v, ex & near & (zz == 32), BL_L, mat=MAT_SATIN)
        paint(v, ex & near & (zz == 30), BL_D, mat=MAT_SATIN)
        # 角楼顶部四角琥珀灯
        v.box(cx - 5, cx - 4, cy - 1, cy, 59, 59, AM, emissive=True)
        v.box(cx + 4, cx + 5, cy - 1, cy, 59, 59, AM, emissive=True)
        # 角楼竖缝：每 7 格一道深槽（外皮）
        paint(v, ex & near & (zz >= 12) & (zz <= 28) & (((xx - cx + 7) % 7 == 0) | ((yy - cy + 7) % 7 == 0)), S0, mat=MAT_SATIN)
        paint(v, ex & near & (zz >= 34) & (zz <= 52) & (((xx - cx + 7) % 7 == 0) | ((yy - cy + 7) % 7 == 0)), S0, mat=MAT_SATIN)
    # ---- 正面门楣横梁（x 20..76, y 84..89, z 46..53）----
    v.box(DX0 - 2, DX1 + 2, WY1 - 4, WY1 + 1, DZ1, WZ1 + 1, S2, material=MAT_SATIN)
    v.box(DX0 - 1, DX1 + 1, WY1 + 2, WY1 + 2, DZ1, DZ1 + 2, G3, material=MAT_SATIN)   # 门楣前沿凸条
    ex = exposed(v)
    paint(v, ex & (zz == WZ1 + 1) & (yy >= WY1 - 4) & (yy <= WY1 + 1) & (xx >= DX0 - 2) & (xx <= DX1 + 2), A0, mat=MAT_SATIN)
    paint(v, ex & (yy == WY1 + 1) & (zz == 50) & (xx >= DX0 - 2) & (xx <= DX1 + 2), BL, mat=MAT_SATIN)
    paint(v, ex & (yy == WY1 + 1) & (zz == 49) & (xx >= DX0 - 2) & (xx <= DX1 + 2), BL_D, mat=MAT_SATIN)
    paint(v, ex & (yy == WY1 + 1) & (zz == 51) & (xx >= DX0 - 2) & (xx <= DX1 + 2), BL_L, mat=MAT_SATIN)
    # 门楣两盏琥珀警示灯 + 中间状态灯条（青）
    for lx in (DX0 + 2, DX1 - 4):
        v.box(lx, lx + 2, WY1 + 2, WY1 + 2, DZ1 + 4, DZ1 + 5, AM, emissive=True)
    st = ex & (yy == WY1 + 1) & (zz == 48) & (xx >= DX0 + 8) & (xx <= DX1 - 8) & (((xx // 3) % 2) == 0)
    paint(v, st, CY, emi=True)
    # 状态字块："车厂" 铭牌位（浅色 3 段）
    for k, x0 in enumerate((DX0 + 20, DX0 + 27, DX0 + 30)):
        pass
    # ---- 门导轨（两侧竖轨 x 21..23 / 73..75, y 82..87, z 4..48）----
    for gx0 in (DX0 - 1, DX1 - 1):
        v.box(gx0, gx0 + 2, WY1 - 5, WY1 - 1, DZ0 - 1, DZ1, G3, material=MAT_SATIN)
        v.box(gx0 + 1, gx0 + 1, WY1 - 5, WY1 - 5, DZ0 - 1, DZ1, S2, material=MAT_SATIN)
    # 门洞内顶：卷轴箱（y 80..85, x 24..72, z 44..48 深色）
    v.box(DX0 + 1, DX1 - 1, 80, 84, 44, 47, G2, material=MAT_SATIN)
    v.box(DX0 + 3, DX1 - 3, 80, 84, 45, 46, G1, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.10, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L3 平屋顶 + 女儿墙 + 天窗 + 通风筒 + 空调箱 + 天线  z 52..74
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 屋面板（覆盖外墙顶）
    v.box(WX0 - 1, WX1, WY0 - 1, WY1, WZ1 + 1, WZ1 + 2, G2, material=MAT_SATIN)
    # 屋面拼缝格（顶面 z=53）
    ex = exposed(v)
    top = ex & (zz == WZ1 + 2)
    paint(v, top, S1, mat=MAT_SATIN)
    seams = top & (((xx - 8) % 11 == 0) | ((yy - 8) % 11 == 0))
    paint(v, seams, S0, mat=MAT_SATIN)
    paint(v, top & (((xx - 8) % 11 == 1) | ((yy - 8) % 11 == 1)) & ~seams, S2, mat=MAT_SATIN)
    # 女儿墙 z 54..58（四周，厚 4）
    v.box(WX0 - 1, WX1, WY0 - 1, WY0 + 2, WZ1 + 2, WZ1 + 7, S2, material=MAT_SATIN)
    v.box(WX0 - 1, WX1, WY1 - 3, WY1, WZ1 + 2, WZ1 + 7, S2, material=MAT_SATIN)
    v.box(WX0 - 1, WX0 + 2, WY0 - 1, WY1, WZ1 + 2, WZ1 + 7, S2, material=MAT_SATIN)
    v.box(WX1 - 3, WX1, WY0 - 1, WY1, WZ1 + 2, WZ1 + 7, S2, material=MAT_SATIN)
    ex = exposed(v)
    par = v.occ & (zz >= WZ1 + 2) & (zz <= WZ1 + 7)
    paint(v, par, S2, mat=MAT_SATIN)
    # 蓝檐带 z 55..57（外皮）
    outer = ex & par
    paint(v, outer & (zz == 55), BL_D, mat=MAT_SATIN)
    paint(v, outer & (zz == 56), BL, mat=MAT_SATIN)
    paint(v, outer & (zz == 57), BL_L, mat=MAT_SATIN)
    paint(v, outer & (zz == 58), A0, mat=MAT_SATIN)
    # 女儿墙顶青色灯边（每 4 格）
    paint(v, ex & par & (zz == WZ1 + 7) & ((((xx + yy) // 4) % 2) == 0) & ((xx < 14) | (xx > 82) | (yy < 14) | (yy > 82)) & ~(ex & par & (zz == WZ1 + 7) & ((xx < 14) & (yy < 14) | (xx > 82) & (yy < 14) | (xx < 14) & (yy > 82) | (xx > 82) & (yy > 82))), CY_D, emi=True)
    # ---- 中央天窗 x 30..66, y 24..62, z 54..58 ----
    v.box(30, 66, 24, 62, WZ1 + 2, WZ1 + 3, S1, material=MAT_SATIN)            # 窗台
    v.box(32, 64, 26, 60, WZ1 + 3, WZ1 + 5, GLASS, material=MAT_GLASS)         # 玻璃
    ex = exposed(v)
    gl = ex & (zz >= WZ1 + 3) & (zz <= WZ1 + 5) & (xx >= 32) & (xx <= 64) & (yy >= 26) & (yy <= 60)
    paint(v, gl, GLASS, mat=MAT_GLASS)
    paint(v, gl & (((xx * 3 + yy * 2) % 23) < 3), GLASS_HI, emi=True, mat=MAT_GLASS)
    paint(v, gl & (((xx * 3 + yy * 2) % 23) == 5), GLASS_L, mat=MAT_GLASS)
    paint(v, gl & (zz == WZ1 + 3), GLASS_D, mat=MAT_GLASS)
    # 天窗框条（每 8 格沿 x 一根）
    for fx in range(32, 65, 8):
        v.box(fx, fx + 1, 25, 61, WZ1 + 3, WZ1 + 6, S1, material=MAT_SATIN)
    v.box(31, 65, 25, 26, WZ1 + 3, WZ1 + 6, S1, material=MAT_SATIN)
    v.box(31, 65, 60, 61, WZ1 + 3, WZ1 + 6, S1, material=MAT_SATIN)
    v.box(31, 32, 25, 61, WZ1 + 3, WZ1 + 6, S1, material=MAT_SATIN)
    v.box(64, 65, 25, 61, WZ1 + 3, WZ1 + 6, S1, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == WZ1 + 6) & (xx >= 31) & (xx <= 65) & (yy >= 25) & (yy <= 61), A0, mat=MAT_SATIN)
    # ---- 通风筒 ×2（(22,70) 与 (74,22)，r=6，z 54..64）----
    for (cx, cy) in ((22, 68), (74, 24)):
        v.cyl_z(cx, cy, 6.2, WZ1 + 2, WZ1 + 8, S1, material=MAT_SATIN)
        v.cyl_z(cx, cy, 7.2, WZ1 + 8, WZ1 + 9, S3, material=MAT_SATIN)
        v.cyl_z(cx, cy, 5.2, WZ1 + 9, WZ1 + 9, G2, material=MAT_SATIN)
        v.cyl_z(cx, cy, 1.4, WZ1 + 9, WZ1 + 11, S0, material=MAT_SATIN)
        v.cyl_z(cx, cy, 2.4, WZ1 + 11, WZ1 + 11, S2, material=MAT_SATIN)
    ex = exposed(v)
    for (cx, cy) in ((22, 68), (74, 24)):
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        ang = np.arctan2(yy - cy, xx - cx)
        # 筒身竖肋
        paint(v, ex & (rr <= 6.6) & (rr >= 5.4) & (zz >= WZ1 + 3) & (zz <= WZ1 + 7) & ((np.round(ang * 5) % 2) == 0), S2, mat=MAT_SATIN)
        # 筒顶扇叶（4 片）
        paint(v, ex & (zz == WZ1 + 9) & (rr <= 5.4) & (rr >= 1.6) & ((np.round(ang * 2) % 2) == 0), S0, mat=MAT_SATIN)
        # 筒底蓝带
        paint(v, ex & (rr <= 6.6) & (zz == WZ1 + 2), BL_D, mat=MAT_SATIN)
    # ---- 空调箱 ×2（x 66..82,y 62..76 与 x 12..26,y 22..32，z 54..60）----
    for (ax0, ax1, ay0, ay1) in ((66, 82, 62, 76), (14, 28, 22, 32)):
        v.box(ax0, ax1, ay0, ay1, WZ1 + 2, WZ1 + 7, S1, material=MAT_SATIN)
        v.box(ax0 + 1, ax1 - 1, ay0 + 1, ay1 - 1, WZ1 + 8, WZ1 + 8, S3, material=MAT_SATIN)
        v.box(ax0 + 2, ax1 - 2, ay0 + 2, ay1 - 2, WZ1 + 8, WZ1 + 8, G2, material=MAT_SATIN)
    ex = exposed(v)
    for (ax0, ax1, ay0, ay1) in ((66, 82, 62, 76), (14, 28, 22, 32)):
        # 侧面百叶
        side = ex & (xx >= ax0) & (xx <= ax1) & (yy >= ay0) & (yy <= ay1) & (zz >= WZ1 + 3) & (zz <= WZ1 + 6)
        paint(v, side & ~((yy == ay0) | (yy == ay1)) & ((zz == WZ1 + 4) | (zz == WZ1 + 5)), G3, mat=MAT_SATIN)
        # 顶部风扇格栅（斜纹）
        topf = ex & (zz == WZ1 + 8) & (xx >= ax0 + 1) & (xx <= ax1 - 1) & (yy >= ay0 + 1) & (yy <= ay1 - 1)
        paint(v, topf & (((xx + yy) % 3) == 0), S0, mat=MAT_SATIN)
    # ---- 四角琥珀航标灯（角楼顶 z 58..62）----
    for (cx, cy) in TOWERS:
        v.box(cx - 1, cx + 1, cy - 1, cy + 1, 59, 61, G3, material=MAT_SATIN)
        v.box(cx - 1, cx + 1, cy - 1, cy + 1, 62, 62, AM, emissive=True)
    # ---- 天线桅（右上角 x 82, y 82，z 58..76）----
    v.box(82, 82, 82, 82, 58, 75, S2, material=MAT_SATIN)
    v.box(80, 84, 82, 82, 69, 69, S1, material=MAT_SATIN)
    v.box(81, 83, 82, 82, 73, 73, S1, material=MAT_SATIN)
    v.box(82, 82, 82, 82, 76, 76, AM, emissive=True)
    v.box(74, 81, 84, 85, 54, 55, G3, material=MAT_SATIN)      # 屋顶电缆槽
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L4 正面卷帘门  z 3..50（帘板 10 片）
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    y0, y1 = WY1 - 3, WY1 - 1          # 门面 y 85..87
    # 10 片帘板：每片高 4（z 5..44），板间 1 格深槽
    for s in range(10):
        zt = DZ0 + s * 4
        zb = zt + 3
        col_body = S2 if s % 2 == 0 else S1
        v.box(DX0, DX1 - 1, y0 + 1, y1, zt, zb, col_body, material=MAT_SATIN)
        # 板面中部凸棱（朝外 +y 多凸 1 格）
        v.box(DX0 + 1, DX1 - 2, y1 + 1, y1 + 1, zt + 1, zt + 2, S3 if s % 2 == 0 else S2, material=MAT_SATIN)
    ex = exposed(v)
    door = v.occ
    # 每片：顶棱提亮 / 底槽压暗
    paint(v, ex & ((zz - DZ0) % 4 == 3), S3 if True else S2, mat=MAT_SATIN)
    paint(v, ex & ((zz - DZ0) % 4 == 0) & (zz > DZ0), G3, mat=MAT_SATIN)
    # 最底一片（s=0, z 5..8）：黄黑斜纹警示带
    hz = door & (zz >= DZ0) & (zz <= DZ0 + 3) & (((xx + zz * 2) % 6) < 3)
    paint(v, hz & (yy >= y0), HY, mat=MAT_SATIN)
    paint(v, door & (zz >= DZ0) & (zz <= DZ0 + 3) & ~hz & (yy >= y0), HK, mat=MAT_SATIN)
    # 底缘胶条（z 3..4）
    v.box(DX0, DX1 - 1, y0 + 1, y1, 3, 4, G2, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 4) & (yy == y1 + 1), G3, mat=MAT_SATIN)
    # 门面中央蓝色徽线条（z 24..26 附近的三片上的蓝条，构成厂徽）
    band = door & (yy >= y0) & (zz >= 21) & (zz <= 27) & (xx >= 34) & (xx <= 61) & \
        (((zz >= 23) & (zz <= 25)) | ((xx >= 42) & (xx <= 53) & (zz >= 22) & (zz <= 26)))
    paint(v, band & (((xx + zz) % 5) != 0), BL, mat=MAT_SATIN)
    paint(v, band & (((xx + zz) % 5) == 0), BL_L, mat=MAT_SATIN)
    # 卷轴箱（门楣内，x 24..72, y 81..84, z 47..51）
    v.box(DX0 + 1, DX1 - 1, 80, 84, 47, 51, G3, material=MAT_SATIN)
    v.box(DX0 + 3, DX1 - 3, 81, 83, 48, 50, S0, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L5 室内天车：行车轨 ×2 + 工字主梁 + 小车 + 吊索吊钩  z 24..46
# ============================================================
BR_Y0, BR_Y1 = 55, 62            # 主梁（沿 x）占 y 55..62（静止停放位）
TR_X0, TR_X1 = 42, 54            # 小车 x 区间（居中 x=48）
HOOK_X, HOOK_Y = 48, 58


def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 行车轨（沿 y，贴左右墙内侧）
    for rx0 in (13, 79):
        v.box(rx0, rx0 + 3, 13, 82, 36, 37, S0, material=MAT_SATIN)
        v.box(rx0, rx0 + 3, 13, 82, 38, 38, S2, material=MAT_SATIN)
        # 牛腿托架（每 12 格）
        for by in range(18, 80, 12):
            v.box(rx0, rx0 + 3, by, by + 1, 31, 35, G3, material=MAT_SATIN)
    # 主梁（沿 x，x 16..80）：下翼缘 z37 / 腹板 z38..41 / 上翼缘 z42..43
    v.box(16, 80, BR_Y0, BR_Y1, 37, 37, S1, material=MAT_SATIN)
    v.box(16, 80, BR_Y0 + 2, BR_Y1 - 2, 38, 41, BL, material=MAT_SATIN)
    v.box(16, 80, BR_Y0 - 1, BR_Y1 + 1, 42, 43, S2, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 43), A0, mat=MAT_SATIN)
    paint(v, ex & (zz == 42) & ((yy == BR_Y0 - 1) | (yy == BR_Y1 + 1)), S3, mat=MAT_SATIN)
    paint(v, ex & (zz == 37), G3, mat=MAT_SATIN)
    # 腹板：深蓝斜撑纹（每 4 格）+ 上缘亮蓝
    web = v.occ & (zz >= 38) & (zz <= 41) & (yy >= BR_Y0 + 2) & (yy <= BR_Y1 - 2) & (xx >= 16) & (xx <= 80)
    paint(v, web & (zz == 41), BL_L, mat=MAT_SATIN)
    paint(v, web & (zz == 38), BL_D, mat=MAT_SATIN)
    paint(v, web & (((xx + zz) % 4 == 0)), BL_D, mat=MAT_SATIN)
    # 端梁（两端走行台车，骑在轨道上）
    for (x0, x1) in ((14, 20), (76, 82)):
        v.box(x0, x1, BR_Y0 - 4, BR_Y1 + 4, 35, 45, G3, material=MAT_SATIN)
        v.box(x0 + 1, x1 - 1, BR_Y0 - 3, BR_Y1 + 3, 45, 45, S2, material=MAT_SATIN)
        v.box(x0 + 1, x1 - 1, BR_Y0 - 5, BR_Y0 - 5, 39, 40, AM, emissive=True)
        v.box(x0 + 1, x1 - 1, BR_Y1 + 5, BR_Y1 + 5, 39, 40, AM, emissive=True)
    # 小车（x 42..54, y 54..63, z 44..49）
    v.box(TR_X0, TR_X1, BR_Y0 - 1, BR_Y1 + 1, 44, 47, G3, material=MAT_SATIN)
    v.box(TR_X0 + 1, TR_X1 - 1, BR_Y0, BR_Y1, 48, 49, S2, material=MAT_SATIN)
    v.box(TR_X0 + 2, TR_X1 - 2, BR_Y0 + 1, BR_Y1 - 1, 49, 49, S1, material=MAT_SATIN)
    ex = exposed(v)
    # 小车侧灯（+y 面与 -x/+x 面）：青条 + 琥珀
    paint(v, ex & (yy == BR_Y1 + 1) & (zz == 46) & (xx >= TR_X0 + 2) & (xx <= TR_X1 - 2) & (((xx // 2) % 2) == 0), CY, emi=True)
    v.box(TR_X0 + 1, TR_X0 + 3, BR_Y1 + 1, BR_Y1 + 1, 44, 44, AM, emissive=True)
    v.box(TR_X1 - 3, TR_X1 - 1, BR_Y1 + 1, BR_Y1 + 1, 44, 44, AM, emissive=True)
    # 卷筒（x 45..51, z 44..46 凸出）
    v.box(HOOK_X - 3, HOOK_X + 3, BR_Y1 - 4, BR_Y1 - 1, 43, 46, S0, material=MAT_SATIN)
    # 吊索 ×2（x 46 / x 50, y 58, z 34..44）
    for rx in (HOOK_X - 2, HOOK_X + 2):
        v.box(rx, rx, HOOK_Y, HOOK_Y, 33, 43, S3, material=MAT_CHROME)
    # 吊钩滑轮块（x 44..52, y 56..60, z 29..33）
    v.box(HOOK_X - 4, HOOK_X + 4, HOOK_Y - 2, HOOK_Y + 2, 29, 32, G3, material=MAT_SATIN)
    v.box(HOOK_X - 3, HOOK_X + 3, HOOK_Y - 1, HOOK_Y + 1, 33, 33, S2, material=MAT_SATIN)
    v.box(HOOK_X - 4, HOOK_X + 4, HOOK_Y + 2, HOOK_Y + 2, 30, 31, HY, material=MAT_SATIN)     # 黄黑警示条
    v.box(HOOK_X - 4, HOOK_X + 4, HOOK_Y + 2, HOOK_Y + 2, 30, 30, HK, material=MAT_SATIN)
    # 吊钩（钩柄 + 弯钩）
    v.box(HOOK_X, HOOK_X, HOOK_Y, HOOK_Y, 26, 28, A0, material=MAT_CHROME)
    v.box(HOOK_X - 2, HOOK_X + 1, HOOK_Y, HOOK_Y, 24, 25, A0, material=MAT_CHROME)
    v.box(HOOK_X - 2, HOOK_X - 2, HOOK_Y, HOOK_Y, 25, 27, A0, material=MAT_CHROME)
    v.box(HOOK_X - 1, HOOK_X + 1, HOOK_Y, HOOK_Y, 23, 23, AM, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L6 装配线细节：装配台 / 焊装机械臂 ×2 / 轮胎架 / 工具柜 / 控制台 / 警示柱
# ============================================================
PAD_X0, PAD_X1, PAD_Y0, PAD_Y1 = 35, 61, 25, 67      # 中央装配台（26×42）


def build_l6():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # ---- 中央装配台（z 5..6，滚筒面）----
    v.box(PAD_X0, PAD_X1, PAD_Y0, PAD_Y1, 5, 6, S0, material=MAT_SATIN)
    ex = exposed(v)
    pad_top = ex & (zz == 6) & (xx >= PAD_X0) & (xx <= PAD_X1) & (yy >= PAD_Y0) & (yy <= PAD_Y1)
    paint(v, pad_top, S1, mat=MAT_SATIN)
    # 滚筒（沿 x 的横条，每 3 格）
    paint(v, pad_top & (((yy - PAD_Y0) % 3) == 0), S2, mat=MAT_SATIN)
    paint(v, pad_top & (((yy - PAD_Y0) % 3) == 1), G3, mat=MAT_SATIN)
    # 台边蓝条 + 琥珀导向角
    paint(v, pad_top & ((xx == PAD_X0) | (xx == PAD_X1) | (yy == PAD_Y0) | (yy == PAD_Y1)), BL, mat=MAT_SATIN)
    for (ax, ay) in ((PAD_X0, PAD_Y0), (PAD_X1, PAD_Y0), (PAD_X0, PAD_Y1), (PAD_X1, PAD_Y1)):
        v.box(ax - 1, ax + 1, ay - 1, ay + 1, 5, 7, HY, material=MAT_SATIN)
    paint(v, ex & (zz == 5) & ((xx == PAD_X0) | (xx == PAD_X1)), BL_D, mat=MAT_SATIN)
    # ---- 焊装机械臂 ×2（底座在台两侧）----
    def weld_arm(bx, by, ang_deg, reach=13.0, h1=12.0, fore=10.0):
        a = math.radians(ang_deg)
        v.cyl_z(bx, by, 3.6, 5, 8, G3, material=MAT_SATIN)
        v.cyl_z(bx, by, 2.8, 9, 11, S1, material=MAT_SATIN)
        v.box(bx - 3, bx + 3, by - 3, by + 3, 12, 12, BL_D, material=MAT_SATIN)
        p0 = np.array([bx, by, 13.5])
        p1 = p0 + np.array([math.cos(a) * reach * 0.62, math.sin(a) * reach * 0.62, h1])    # 肘
        a2 = a + math.radians(-22 if bx < 48 else 22) * 0 + (math.radians(18) if bx < 48 else math.radians(-18))
        # 腕：朝台面中心下探
        cxw, cyw = 48 - bx, 46 - by
        n = math.hypot(cxw, cyw)
        p2 = p1 + np.array([cxw / n * fore * 0.62, cyw / n * fore * 0.62, -4.5])
        v.ellipsoid(bx, by, 13.5, 3.0, 3.0, 3.0, BL, material=MAT_SATIN)                    # 肩关节
        v.tube(p0, p1, 2.0, S2, material=MAT_SATIN)                                        # 大臂
        v.tube(p0, p1, 0.8, BL, material=MAT_SATIN)                                        # 臂侧蓝线
        v.ellipsoid(p1[0], p1[1], p1[2], 2.4, 2.4, 2.4, BL, material=MAT_SATIN)            # 肘关节
        v.tube(p1, p2, 1.6, S1, material=MAT_SATIN)                                        # 小臂
        v.ellipsoid(p2[0], p2[1], p2[2], 1.8, 1.8, 1.8, G3, material=MAT_SATIN)            # 腕
        # 焊枪（短锥 + 尖端发光）
        d = p2 - p1
        d = d / max(1e-6, np.linalg.norm(d))
        p3 = p2 + d * 3.4
        v.tube(p2, p3, 0.9, A0, material=MAT_CHROME)
        v.box(p3[0] - 1, p3[0] + 1, p3[1] - 1, p3[1] + 1, p3[2] - 1, p3[2] + 1, AM, emissive=True)
        # 腕部指示灯
        v.box(p2[0], p2[0] + 1, p2[1], p2[1] + 1, p2[2] + 2, p2[2] + 2, CY, emissive=True)

    weld_arm(30, 46, 0)      # 左侧焊臂（底座 x=30, y=46）
    weld_arm(66, 46, 180)    # 右侧焊臂（底座 x=66, y=46）
    # ---- 轮胎架 ×1（左后角内侧 x 15..25, y 70..80）----
    v.box(15, 25, 70, 80, 5, 6, G3, material=MAT_SATIN)
    for k, ty in enumerate((72, 76)):
        for tx in (17, 21):
            v.cyl_z(tx, ty, 2.4, 6, 10, (34, 36, 40), material=MAT_MATTE)
            v.cyl_z(tx, ty, 1.2, 10, 10, S2, material=MAT_SATIN)
            v.cyl_z(tx, ty, 2.4, 9, 9, G3, material=MAT_MATTE)
    # 第二层轮胎（叠放两只）
    v.cyl_z(19, 74, 2.4, 11, 14, (34, 36, 40), material=MAT_MATTE)
    v.cyl_z(19, 74, 1.2, 14, 14, S2, material=MAT_SATIN)
    # ---- 工具柜 ×1（右后角内侧 x 70..80, y 16..23）----
    v.box(70, 80, 16, 23, 5, 13, G3, material=MAT_SATIN)
    v.box(70, 80, 16, 23, 13, 14, S2, material=MAT_SATIN)
    ex = exposed(v)
    cab = ex & (zz >= 6) & (zz <= 12) & (xx >= 70) & (xx <= 80) & (yy >= 16) & (yy <= 23)
    paint(v, cab & (yy == 23) & ((zz - 6) % 3 == 0), S1, mat=MAT_SATIN)
    paint(v, cab & (yy == 23) & ((zz - 6) % 3 == 0) & ((xx - 70) % 5 == 2), A0, mat=MAT_CHROME)   # 把手
    paint(v, cab & (yy == 23) & (zz == 12) & (xx >= 72) & (xx <= 78), CY_D, mat=MAT_GLASS)       # 顶部小屏条
    # ---- 前场控制台（x 42..54, y 76..79, z 5..12）----
    v.box(42, 54, 75, 79, 5, 10, G3, material=MAT_SATIN)
    v.box(43, 53, 75, 78, 11, 12, S2, material=MAT_SATIN)
    v.box(43, 53, 79, 79, 6, 10, G1, material=MAT_GLASS)
    ex = exposed(v)
    scr = ex & (yy == 79) & (xx >= 43) & (xx <= 53) & (zz >= 6) & (zz <= 10)
    paint(v, scr & (((xx + zz) % 3) != 0), CY_D, mat=MAT_GLASS)
    paint(v, scr & ((((xx - 43) % 3) == 0) & (zz >= 7) & (zz <= 9)), CY, emi=True, mat=MAT_GLASS)
    v.box(44, 46, 79, 79, 5, 5, AM, emissive=True)
    v.box(49, 51, 79, 79, 5, 5, A0, material=MAT_CHROME)
    for lx in (45, 48, 51):
        v.box(lx, lx + 1, 76, 77, 13, 13, CY if lx != 48 else AM, emissive=True)
    # ---- 警示短柱 ×2（门前两侧）----
    for (sx, sy) in ((28, 80), (68, 80)):
        for k in range(5):
            v.box(sx, sx + 1, sy, sy + 1, 5 + k, 5 + k, HY if k % 2 == 0 else HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy, sy + 1, 10, 10, AM, emissive=True)
    # ---- 地面线槽（控制台 → 装配台）----
    v.box(47, 49, 67, 75, 4, 4, G2, material=MAT_SATIN)
    for ly in range(68, 75, 3):
        v.box(47, 49, ly, ly, 4, 4, CY_D)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


PARTS = [("L1_base", build_l1), ("L2_walls", build_l2), ("L3_roof", build_l3),
         ("L4_door", build_l4), ("L5_crane", build_l5), ("L6_details", build_l6)]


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
    html = build_rig_viewer(rig, OUT / "vehicle_factory_viewer.html", "Vehicle Assembly Plant — Rig Viewer")
    print("viewer", html, html.stat().st_size)


if __name__ == "__main__":
    main()