#!/usr/bin/env python3
"""3D 激光打印工厂（3D Laser Printing Factory）rig · 分层拆解版（6 层）。

沿用 units 的平滑画风（VoxelVolume 程序化雕塑）+ 游戏统一色板（石墨/钢灰/合金白 + 青 + 琥珀 + 阵营蓝）。
造型对齐 game v3 的 printer_factory（2×2 格）设定：
  开放式方形龙门架工厂：四角格构立柱 + 顶部桁架梁框 + 框内平贴青色激光扫描网格（振镜扫描平面）
  + 中置阵营蓝横梁 / 滑座 / 悬吊打印头（喷嘴关闭、仅指示灯）+ 后侧两面半透明玻璃幕墙
  + 材料卷轴 ×5 + 待命机械臂 ×3 + 方形厚基座平台（地板拼缝 + 蓝裙边 + 前缘琥珀警示短条）。
内部中空留待成型件（不放车辆 / 线框 / 打印光束）。

分层（每层一个独立 part，viewer 里可 Explode 竖直拆层 / 复选显隐）：
  L1_base    基座地台（混凝土板 + 拼缝 + 蓝裙边 + 琥珀警示条 + 四角柱脚墩 + 引导环）
  L2_frame   四角格构立柱（4 根弦杆 + 每 8 格交叉斜撑 + 上下柱箍）
  L3_glass   后侧两面玻璃幕墙（玻璃 + 斜向高光 + 竖框 + 上下压条）
  L4_gantry  顶部桁架梁框（4 根箱梁 + 锯齿腹杆 + 角块）+ 框内青色激光扫描网格
  L5_bridge  中置横梁（阵营蓝）+ 滑座 + 悬吊打印头（机头 / 散热片 / 收拢喷嘴 / 指示灯）
  L6_details 材料卷轴 ×5 + 待命机械臂 ×3 + 前场控制台 + 警示短柱
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "printer_factory_rig"
W, L, H = 96, 96, 72

# ---- 统一色板 ----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)      # 混凝土三档
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (230, 168, 46), (28, 30, 34)
GLASS, GLASS_L, GLASS_HI = (26, 64, 84), (40, 92, 116), (150, 214, 228)
GLASS_D = (18, 44, 58)

# 四角立柱中心（2×2 格方基座）
COL = [(15, 15), (80, 15), (15, 80), (80, 80)]
ZC0, ZC1 = 9, 49          # 立柱 z 区间（柱脚墩顶 z9 → 桁架梁底 z50）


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
# L1 基座地台  z 0..9（含四角柱脚墩）
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 底部裙边（深石墨）
    v.rrect_prism(2, 93, 2, 93, 0, 1, 8, G1, material=MAT_SATIN)
    # 主体混凝土板（z 2..4）
    v.rrect_prism(4, 91, 4, 91, 2, 4, 6, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 9) & (xx <= 86) & (yy >= 9) & (yy <= 86)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    # 地板拼缝网格（每 13 格）
    seams = top & inner & (((xx - 9) % 13 == 0) | ((yy - 9) % 13 == 0))
    paint(v, seams, C1)
    # 青色引导线（内缩一圈方框，2 格宽以便连续）
    guide = top & inner & ((((xx >= 13) & (xx <= 14)) | ((xx >= 81) & (xx <= 82))) & (yy >= 13) & (yy <= 82) |
                           (((yy >= 13) & (yy <= 14)) | ((yy >= 81) & (yy <= 82))) & (xx >= 13) & (xx <= 82))
    paint(v, guide, CY_D)
    # 打印床引导环（中心 (47.5,47.5)，半径 20.5 / 9.5，2 格宽、四段虚线圈）
    rr = np.sqrt((xx - 47.5) ** 2 + (yy - 47.5) ** 2)
    ring = top & (np.abs(rr - 20.5) < 1.3) & (((xx + yy) // 3) % 4 < 3)
    paint(v, ring, CY_D)
    inner_ring = top & (np.abs(rr - 9.5) < 1.2) & (((xx - yy) // 3) % 3 < 2)
    paint(v, inner_ring, CY_D)
    # 板上十字基准线（穿过打印床中心）
    cxline = top & (((xx == 47) | (xx == 48)) & (yy >= 16) & (yy <= 79) |
                    ((yy == 47) | (yy == 48)) & (xx >= 16) & (xx <= 79)) & ~ring
    paint(v, cxline, C1)
    # 板侧面：蓝裙边
    side = ex & (zz >= 2) & (zz <= 4) & ~top
    paint(v, side & (zz == 4), BL)
    paint(v, side & (zz == 3), BL_D)
    paint(v, side & (zz == 2), G2)
    # 前缘琥珀警示短条（+y 边 & +x 边，对应屏幕上两条可见前沿）
    dash_y = top & (yy >= 85) & (yy <= 87) & (xx >= 24) & (xx <= 72) & (((xx // 4) % 2) == 0)
    dash_x = top & (xx >= 85) & (xx <= 87) & (yy >= 24) & (yy <= 72) & (((yy // 4) % 2) == 0)
    paint(v, dash_y | dash_x, HY, mat=MAT_SATIN)
    # 四角琥珀小灯（贴在板边）
    for lx, ly in [(6, 6), (89, 6), (6, 89), (89, 89)]:
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 3, 4, AM, emissive=True)
    # 四角柱脚墩（10×10，z 4..9）
    for (cx, cy) in COL:
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 8, G2, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 4, 4, G3, material=MAT_SATIN)
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, 8, 9, S1, material=MAT_SATIN)
        # 柱脚蓝色包角
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, 5, 6, G3, material=MAT_SATIN)
    ex = exposed(v)
    # 柱脚墩顶面螺栓
    for (cx, cy) in COL:
        m = ex & (zz == 9) & (xx >= cx - 4) & (xx <= cx + 4) & (yy >= cy - 4) & (yy <= cy + 4) & \
            (((xx - cx) % 2 == 0) & ((yy - cy) % 2 == 0))
        paint(v, m, A0, mat=MAT_CHROME)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 四角格构立柱  z 9..49
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    for (cx, cy) in COL:
        # 4 根弦杆（3×3 截面，位于 ±3）
        for sx in (-3, 3):
            for sy in (-3, 3):
                v.box(cx + sx - 1, cx + sx + 1, cy + sy - 1, cy + sy + 1, ZC0, ZC1, S2, material=MAT_SATIN)
        # 下柱箍 / 上柱箍（深石墨）
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, ZC0, ZC0 + 1, G3, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, ZC1 - 1, ZC1, G3, material=MAT_SATIN)
        # 每 8 格一段的交叉斜撑（X 形，蓝 / 深蓝交替，2 格粗以免闪烁）
        seg = 8
        z = ZC0 + 2
        while z + seg <= ZC1 - 1:
            for k in range(2 * seg + 1):
                t = k / (2.0 * seg)
                off = -3.0 + 6.0 * t
                zz_ = z + k / 2.0
                for sx in (-4, 4):
                    c1 = BL if sx > 0 else BL_D
                    c2 = BL_D if sx > 0 else BL
                    v.set(cx + sx, cy + off, zz_, c1, material=MAT_SATIN)
                    v.set(cx + sx, cy - off, zz_, c2, material=MAT_SATIN)
                for sy in (-4, 4):
                    c1 = BL if sy > 0 else BL_D
                    c2 = BL_D if sy > 0 else BL
                    v.set(cx + off, cy + sy, zz_, c1, material=MAT_SATIN)
                    v.set(cx - off, cy + sy, zz_, c2, material=MAT_SATIN)
            z += seg
        # 柱顶承托块（顶到 z 50 与桁架梁相接）
        v.box(cx - 4, cx + 4, cy - 4, cy + 4, ZC1 + 1, ZC1 + 1, S1, material=MAT_SATIN)
        v.box(cx - 5, cx + 5, cy - 5, cy + 5, ZC1 + 2, ZC1 + 2, G3, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.10, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L3 后侧两面玻璃幕墙  z 6..48（y=8..9 后墙 + x=8..9 后墙）
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    GZ0, GZ1 = 6, 47
    # 后墙 A：y = 8..9, x 20..75
    for y in (8, 9):
        for x in range(20, 76):
            for z in range(GZ0, GZ1 + 1):
                d = (x * 3 + z * 2) % 23
                c = GLASS_HI if d in (0, 1) else (GLASS_L if d in (2, 3, 4) else GLASS)
                if z == GZ0:
                    c = GLASS_D
                v.set(x, y, z, c, material=MAT_GLASS)
    # 后墙 B：x = 8..9, y 20..75
    for x in (8, 9):
        for y in range(20, 76):
            for z in range(GZ0, GZ1 + 1):
                d = (y * 3 + z * 2) % 23
                c = GLASS_HI if d in (0, 1) else (GLASS_L if d in (2, 3, 4) else GLASS)
                if z == GZ0:
                    c = GLASS_D
                v.set(x, y, z, c, material=MAT_GLASS)
    # 竖框（每 11 格）+ 端柱
    for px in list(range(20, 76, 11)) + [75]:
        v.box(px, px + 1, 7, 9, GZ0 - 1, GZ1 + 1, S2, material=MAT_SATIN)
        v.box(px, px + 1, 7, 9, GZ0 - 1, GZ0, G3, material=MAT_SATIN)
    for py in list(range(20, 76, 11)) + [75]:
        v.box(7, 9, py, py + 1, GZ0 - 1, GZ1 + 1, S2, material=MAT_SATIN)
        v.box(7, 9, py, py + 1, GZ0 - 1, GZ0, G3, material=MAT_SATIN)
    # 上压条 / 下压条
    v.box(20, 76, 7, 9, GZ1 + 1, GZ1 + 1, S1, material=MAT_SATIN)
    v.box(7, 9, 20, 76, GZ1 + 1, GZ1 + 1, S1, material=MAT_SATIN)
    v.box(20, 76, 7, 9, GZ0 - 1, GZ0 - 1, G2, material=MAT_SATIN)
    v.box(7, 9, 20, 76, GZ0 - 1, GZ0 - 1, G2, material=MAT_SATIN)
    # 青灯条（上压条下沿，虚线）
    v.box(24, 72, 7, 7, GZ1, GZ1, S1)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    ex = exposed(v)
    paint(v, ex & (yy == 8) & (xx >= 22) & (xx <= 74) & (zz == GZ1 - 1) & (((xx // 3) % 2) == 0), CY_D)
    v.compute_cavity_ao(0.10)
    v.shade_surface(warm_top=1.06, cool_shadow=0.86, z_ao_min=0.92)
    return v


# ============================================================
# L4 顶部桁架梁框 + 青色激光扫描网格  z 50..57
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    ZT0, ZT1 = 50, 54
    # 4 根箱梁（截面 4 宽 × 5 高）：沿 x 两根在 y 8..11 / 84..87；沿 y 两根在 x 8..11 / 84..87
    v.box(8, 87, 8, 11, ZT0, ZT1, S1, material=MAT_SATIN)
    v.box(8, 87, 84, 87, ZT0, ZT1, S1, material=MAT_SATIN)
    v.box(8, 11, 8, 87, ZT0, ZT1, S1, material=MAT_SATIN)
    v.box(84, 87, 8, 87, ZT0, ZT1, S1, material=MAT_SATIN)
    # 四角节点块
    for ax in (7, 84):
        for ay in (7, 84):
            v.box(ax, ax + 4, ay, ay + 4, ZT0 - 1, ZT1 + 1, G3, material=MAT_SATIN)
    ex = exposed(v)
    # 箱梁顶面亮带、底面暗带
    topf = ex & (zz == ZT1) & (((yy >= 8) & (yy <= 11)) | ((yy >= 84) & (yy <= 87)) | ((xx >= 8) & (xx <= 11)) | ((xx >= 84) & (xx <= 87)))
    paint(v, topf, A0, mat=MAT_SATIN)
    # 外侧锯齿腹杆（每 6 格三角斜撑，蓝 / 深蓝）：立面用 (x 相位, z) 画单向斜线
    for x in range(13, 83):
        ph = (x - 12) % 6
        zlo, zhi = ZT0 + 1, ZT1 - 1
        if ph <= 3:
            zline = zlo + int(round((zhi - zlo) * (ph / 3.0)))
        else:
            zline = zlo + int(round((zhi - zlo) * ((6 - ph) / 3.0)))
        col = BL if ((x - 12) // 6) % 2 == 0 else BL_D
        # 前梁外立面（y = 87）与后梁外立面（y = 8）
        v.set(x, 87, zline, col, material=MAT_SATIN)
        v.set(x, 8, zline, col, material=MAT_SATIN)
        v.set(87, x, zline, col, material=MAT_SATIN)
        v.set(8, x, zline, col, material=MAT_SATIN)
    ex = exposed(v)
    # 内侧青色灯条（梁内沿，z = ZT0）
    inner_strip = ex & (zz == ZT0) & (
        ((yy == 11) & (xx >= 14) & (xx <= 81)) | ((yy == 84) & (xx >= 14) & (xx <= 81)) |
        ((xx == 11) & (yy >= 14) & (yy <= 81)) | ((xx == 84) & (yy >= 14) & (yy <= 81)))
    paint(v, inner_strip & (((xx + yy) // 2) % 3 != 0), CY_D)
    # ---- 框内：青色激光扫描网格（振镜扫描平面，z = ZT0 + 1 = 51）----
    ZG = ZT0 + 1
    for x in range(13, 83):
        for y in range(13, 83):
            gx = ((x - 13) % 7) in (0, 1)          # 2 格宽线：相邻体素连成连续网格线
            gy = ((y - 13) % 7) in (0, 1)
            if gx or gy:
                major = ((x - 13) % 21) in (0, 1) or ((y - 13) % 21) in (0, 1)
                if major:
                    v.set(x, y, ZG, CY, emissive=True, material=MAT_SATIN)
                else:
                    v.set(x, y, ZG, CY_D, emissive=False, material=MAT_SATIN)
    # 四角振镜扫描头（挂在框内角，向下照射）
    for (gx, gy) in [(14, 14), (76, 14), (14, 76), (76, 76)]:
        v.box(gx, gx + 5, gy, gy + 5, ZT0 - 5, ZT0 - 1, G3, material=MAT_SATIN)
        v.box(gx + 1, gx + 4, gy + 1, gy + 4, ZT0 - 6, ZT0 - 6, S1, material=MAT_SATIN)
        v.box(gx + 2, gx + 3, gy + 2, gy + 3, ZT0 - 7, ZT0 - 7, CY, emissive=True)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L5 中置横梁 + 滑座 + 悬吊打印头  z 21..53
# ============================================================
BEAM_Y0, BEAM_Y1 = 44, 51          # 横梁 y 区间（沿 x 方向）
SLIDER_X0, SLIDER_X1 = 55, 65      # 滑座 x 区间（打印头在 x≈60）


def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 横梁（阵营蓝宽带）：x 12..83, y 44..51, z 47..51
    v.box(12, 83, BEAM_Y0, BEAM_Y1, 47, 51, BL, material=MAT_SATIN)
    ex = exposed(v)
    # 顶面亮蓝棱、底面深蓝
    paint(v, ex & (zz == 51), BL_L)
    paint(v, ex & (zz == 47), BL_D)
    paint(v, ex & ((yy == BEAM_Y0) | (yy == BEAM_Y1)) & (zz == 50), BL_L)
    # 横梁两端行走小车（压在梁框上）
    for (x0, x1) in ((11, 18), (77, 84)):
        v.box(x0, x1, BEAM_Y0 - 2, BEAM_Y1 + 2, 46, 53, G3, material=MAT_SATIN)
        v.box(x0 + 1, x1 - 1, BEAM_Y0 - 1, BEAM_Y1 + 1, 53, 53, S2, material=MAT_SATIN)
        v.box(x0 + 2, x1 - 2, BEAM_Y1 + 2, BEAM_Y1 + 2, 49, 50, AM, emissive=True)
    # 滑座（蓝色梁上的深色滑车）
    v.box(SLIDER_X0 - 1, SLIDER_X1 + 1, BEAM_Y0 - 3, BEAM_Y1 + 3, 45, 53, G3, material=MAT_SATIN)
    v.box(SLIDER_X0, SLIDER_X1, BEAM_Y0 - 2, BEAM_Y1 + 2, 53, 54, S2, material=MAT_SATIN)
    v.box(SLIDER_X0 + 1, SLIDER_X1 - 1, BEAM_Y1 + 3, BEAM_Y1 + 3, 48, 50, CY, emissive=True)
    # 垂直升降滑枕（z 37..45）
    v.box(SLIDER_X0 + 2, SLIDER_X1 - 2, 46, 49, 37, 45, S2, material=MAT_SATIN)
    v.box(SLIDER_X0 + 3, SLIDER_X1 - 3, 47, 48, 37, 45, S1, material=MAT_SATIN)
    paint(v, exposed(v) & (zz >= 38) & (zz <= 44) & (((yy == 46) | (yy == 49)) & (((xx - SLIDER_X0) % 3) == 0)), BL_D)
    # ---- 打印头机头（x 54..66, y 43..52, z 28..36）----
    v.rrect_prism(54, 66, 43, 52, 28, 36, 2.5, G3, material=MAT_SATIN)
    # 顶部压环
    v.box(55, 65, 44, 51, 36, 37, S1, material=MAT_SATIN)
    v.box(57, 63, 46, 49, 37, 37, S2, material=MAT_SATIN)
    # 机头侧面：青色视窗带（虚线）
    ex = exposed(v)
    win = ex & (zz >= 31) & (zz <= 33) & (xx >= 55) & (xx <= 65) & (yy >= 43) & (yy <= 52)
    paint(v, win & (((xx + zz) % 3) != 0), CY_D)
    paint(v, win & (((xx + zz) % 3) == 0), CY, emi=True)
    # 机头底缘合金压条 + 散热鳍片
    v.box(55, 65, 44, 51, 28, 28, G2, material=MAT_SATIN)
    for fx in range(56, 65, 2):
        v.box(fx, fx, 43, 51, 29, 30, S3, material=MAT_SATIN)
    # 指示灯：前面（+y=52）3 青 + 1 琥珀；右侧面（x=66）1 青
    for k, lx in enumerate((56, 58, 60)):
        v.box(lx, lx + 1, 52, 52, 34, 34, CY, emissive=True)
    v.box(63, 64, 52, 52, 34, 34, AM, emissive=True)
    v.box(66, 66, 45, 46, 34, 34, CY, emissive=True)
    # 机头侧铭牌（蓝条）
    paint(v, ex & (yy == 52) & (zz == 30) & (xx >= 57) & (xx <= 63), BL)
    # ---- 收拢喷嘴 cluster（z 22..28）----
    v.box(57, 64, 45, 50, 25, 27, S2, material=MAT_SATIN)
    v.box(58, 63, 46, 49, 24, 24, A0, material=MAT_CHROME)
    v.box(59, 62, 46, 49, 23, 23, S3, material=MAT_SATIN)
    v.box(60, 61, 47, 48, 21, 22, G3, material=MAT_SATIN)     # 收拢的喷嘴尖
    v.box(60, 61, 47, 48, 20, 20, A0, material=MAT_CHROME)
    # 侧向辅助小喷嘴 ×2
    for (nx, ny) in ((56, 47), (64, 47)):
        v.box(nx, nx, ny, ny + 1, 23, 25, S3, material=MAT_SATIN)
        v.box(nx, nx, ny, ny + 1, 22, 22, AM_D, material=MAT_SATIN)
    # 拖链线缆（滑座 → 右端小车，细蓝链）
    for x in range(SLIDER_X1 - 1, 78):
        t = (x - SLIDER_X1) / max(1.0, 78 - SLIDER_X1)
        zc = 54 + int(round(3.0 * math.sin(math.pi * t)))
        v.box(x, x, 42, 43, zc - 1, zc, G2, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L6 细节：材料卷轴 ×5 + 待命机械臂 ×3 + 控制台 + 警示短柱
# ============================================================
def spool(v, cx, cy, fil_col, h=8, r=4.0):
    # 底法兰
    v.cyl_z(cx, cy, r + 1.3, 5, 6, S0, material=MAT_SATIN)
    # 线材卷（主体）
    v.cyl_z(cx, cy, r, 6, 5 + h, fil_col, material=MAT_SATIN)
    # 顶部法兰
    v.cyl_z(cx, cy, r + 1.3, 5 + h, 5 + h + 1, S2, material=MAT_SATIN)
    v.cyl_z(cx, cy, r + 0.4, 5 + h + 1, 5 + h + 1, S1, material=MAT_SATIN)
    # 轴孔
    v.cyl_z(cx, cy, 1.4, 5 + h + 1, 5 + h + 1, G1, material=MAT_SATIN)
    # 侧面绕线纹（按角度画竖条）
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ang = np.arctan2(yy - cy, xx - cx)
    ex = exposed(v)
    rib = ex & (rr <= r + 0.6) & (rr >= r - 1.2) & (zz >= 6) & (zz <= 5 + h) & ((np.round(ang * 6) % 2) == 0)
    paint(v, rib, S3 if fil_col == S1 else fil_col)


def arm(v, bx, by, ang_deg, reach=8.0, elbow_h=7.0, fore=6.5):
    a = math.radians(ang_deg)
    # 底座
    v.cyl_z(bx, by, 3.2, 5, 7, G3, material=MAT_SATIN)
    v.cyl_z(bx, by, 2.6, 8, 9, S1, material=MAT_SATIN)
    # 肩关节
    p0 = np.array([bx, by, 11.5])
    p1 = p0 + np.array([math.cos(a) * reach, math.sin(a) * reach, elbow_h])   # 肘
    a2 = a + math.radians(-25)
    p2 = p1 + np.array([math.cos(a2) * fore, math.sin(a2) * fore, -3.0])      # 腕
    v.ellipsoid(bx, by, 11.5, 2.6, 2.6, 2.6, BL_D, material=MAT_SATIN)
    v.tube(p0, p1, 1.7, S2, material=MAT_SATIN)
    v.ellipsoid(p1[0], p1[1], p1[2], 2.1, 2.1, 2.1, BL, material=MAT_SATIN)
    v.tube(p1, p2, 1.4, S1, material=MAT_SATIN)
    v.ellipsoid(p2[0], p2[1], p2[2], 1.6, 1.6, 1.6, G3, material=MAT_SATIN)
    # 夹爪（两指微张）
    d = np.array([math.cos(a2), math.sin(a2), 0.0])
    side = np.array([-d[1], d[0], 0.0])
    tip = p2 + np.array([d[0] * 2.6, d[1] * 2.6, -1.6])
    for s in (-1.4, 1.4):
        f0 = p2 + side * s * 0.7 + np.array([0, 0, -0.2])
        f1 = tip + side * s
        v.tube(f0, f1, 0.9, A0, material=MAT_CHROME)
    v.box(p2[0] - 0.5, p2[0] + 0.5, p2[1] - 0.5, p2[1] + 0.5, p2[2] + 1.5, p2[2] + 2, AM, emissive=True)


def build_l6():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # --- 材料卷轴 ×5（沿板边摆放，留出中央打印区）---
    spool(v, 20, 42, S1)
    spool(v, 20, 58, BL)
    spool(v, 38, 79, S0)
    spool(v, 62, 79, AM_D)
    spool(v, 79, 34, BL_D)
    # --- 待命机械臂 ×3 ---
    arm(v, 30, 68, 38)      # 朝右前卷轴 (38,79)
    arm(v, 70, 68, 142)     # 朝 (60,79)
    arm(v, 71, 43, -8)      # 朝 (79,34)
    # --- 前场控制台（x 41..51, y 82..88, z 4..12）---
    v.box(41, 51, 82, 88, 4, 11, G3, material=MAT_SATIN)
    v.box(42, 50, 82, 87, 11, 12, S2, material=MAT_SATIN)
    # 斜面屏（前立面 y=88 的青色屏，带像素字样）
    ex = exposed(v)
    v.box(42, 50, 88, 88, 6, 10, G1, material=MAT_GLASS)
    scr = ex & (yy == 88) & (xx >= 42) & (xx <= 50) & (zz >= 6) & (zz <= 10)
    paint(v, scr & (((xx + zz) % 3) != 0), CY_D)
    paint(v, scr & ((((xx - 42) % 3) == 0) & (zz >= 7) & (zz <= 9)), CY, emi=True)
    v.box(43, 45, 88, 88, 5, 5, AM, emissive=True)
    v.box(47, 49, 88, 88, 5, 5, A0, material=MAT_CHROME)
    # 控制台顶部小灯排
    for lx in (43, 46, 49):
        v.box(lx, lx + 1, 85, 86, 13, 13, CY if lx != 46 else AM, emissive=True)
    # --- 前场警示短柱 ×2 ---
    for (sx, sy) in ((26, 85), (74, 85)):
        for k in range(5):
            v.box(sx, sx + 1, sy, sy + 1, 5 + k, 5 + k, HY if k % 2 == 0 else HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy, sy + 1, 10, 10, AM, emissive=True)
    # --- 地板线槽（控制台 → 左柱脚，深色细槽 + 青色节点）---
    v.box(20, 41, 84, 85, 4, 4, G2, material=MAT_SATIN)
    for lx in range(22, 40, 6):
        v.box(lx, lx, 84, 85, 4, 4, CY_D)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*"):
        if f.suffix == ".png":
            f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_frame", build_l2), ("L3_glass", build_l3),
                     ("L4_gantry", build_l4), ("L5_bridge", build_l5), ("L6_details", build_l6)]:
        v = fn()
        p = export_part(v, OUT, name)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()