#!/usr/bin/env python3
"""核聚变发电站（Fusion Power Plant）rig · 分层拆解版（6 层）· 全新设计（2026-12-24）。

不复用任何旧聚变资产。造型设定：把托卡马克做成一座重工业车间 ——
  · 主体 = 厚壁钢壳「环形真空室」（环形截面 D 形，外径 ~94 vox），朝相机的 1/4 象限上半剖开，
    切口内露出青白色自发光「等离子体环带」+ 暗色内壁衬层；
  · 8 组「环向场线圈」（D 形抱箍，铜色 + 钢灰）沿环均布，罩住真空室；
  · 中央为低温恒温器立柱（竖肋 + 青色灯带 + 法兰 + 顶部宝顶灯），柱外一圈检修平台；
  · 后场 3 组散热翅片塔（含顶部集管）、两侧各 1 座双曲线冷却塔（塔口白色蒸汽团）；
  · 前场右侧：变压器列 ×3（琥珀绝缘子 + 散热片）+ 铜母线桥跨到环体 + 支撑塔 + 控制柜 ×2；
  · 前场左侧：低温冷却液罐 ×2 + 管汇（管道接至环体）；
  · 地台沿用游戏地台语言（混凝土板 + 蓝裙边 + 青引导线 + 琥珀警示条 + 圆角），
    并留出「阵营色」位置：基座裙边侧面蓝带、真空室外壁中段蓝环带、恒温器立柱法兰 /
    竖肋灯槽、线圈磁体夹座、变压器顶盖 —— 渲染红方 / placeholder 时由 recolor 统一替换。

分层：
  L1_base    基座地台（混凝土板 + 蓝裙边 + 青引导线 + 琥珀警示条 + 环体基础垫圈 + 转角警示）
  L2_vessel  真空室（托架 + D 截面环壳 + 剖开切口 + 内壁衬层 + 青色等离子体环带 + 诊断窗口）
  L3_coils   8 组 D 形环向场线圈抱箍 + 磁体夹座（阵营蓝）+ 冷却管
  L4_core    中央低温恒温器立柱 + 检修平台环 + 顶部宝顶灯
  L5_cooling 散热翅片塔 ×3 + 双曲线冷却塔 ×2（蒸汽团）+ 管路
  L6_details 变压器列 ×3 + 铜母线桥 + 支撑塔 + 控制柜 ×2 + 低温罐 ×2 + 管汇 + 灯杆
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "fusion_plant_rig"
W, L, H = 136, 136, 88
CCX, CCY = 67.5, 67.5        # 环心（注意：CY 是青色色板常量，环心用 CCX/CCY）

# ---- 统一色板（与建造场 / 打印厂同源）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)      # 混凝土三档
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)  # 阵营色（红方 / placeholder 由 recolor 替换）
HY, HK = (230, 168, 46), (28, 30, 34)
CU, CU_D, CU_L = (178, 112, 66), (128, 78, 44), (224, 162, 106)   # 铜：线圈 / 母线 / 绝缘子座
PL, PL_L = (228, 252, 255), (150, 236, 248)                     # 等离子体（白青 → 青）
STEAM, STEAM_L = (214, 222, 228), (238, 243, 246)

R_VES_IN, R_VES_OUT = 29.0, 47.0     # 真空室径向范围
R_COIL = 38.0                        # 线圈截面中心半径
R_PLASMA = 36.5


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
# L1 基座地台  z 0..4
# ============================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - CCX) ** 2 + (yy - CCY) ** 2)
    # 底部裙边（深石墨）
    v.rrect_prism(3, 132, 3, 132, 0, 2, 12, G2, material=MAT_SATIN)
    # 主体混凝土板
    v.rrect_prism(6, 129, 6, 129, 2, 4, 10, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    inner = (xx >= 11) & (xx <= 124) & (yy >= 11) & (yy <= 124)
    paint(v, top & inner, C2)
    paint(v, top & ~inner, C1)
    # 拼缝网格
    seams = top & (((xx - 6) % 14 == 0) | ((yy - 6) % 14 == 0))
    paint(v, seams & inner, C1)
    # 青色方形引导线
    guide = top & inner & ((xx == 15) | (xx == 120) | (yy == 15) | (yy == 120))
    paint(v, guide, CY_D)
    # 环体基础垫圈（钢制环 + 外圈青引导环 + 内圈暗槽）
    pad = top & (rr >= 45.5) & (rr <= 55.5)
    paint(v, pad, S1, mat=MAT_SATIN)
    paint(v, pad & ((np.round(rr) == 51) | (np.round(rr) == 52)), G3, mat=MAT_SATIN)
    paint(v, top & (rr >= 56.2) & (rr <= 57.4) & (((xx + yy) % 6) < 4), CY_D)
    paint(v, top & (rr >= 24.5) & (rr <= 26.5), G3, mat=MAT_SATIN)
    # 从垫圈向四角放射的电缆沟（暗槽）
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        dx, dy = math.cos(a), math.sin(a)
        proj = (xx - CCX) * dx + (yy - CCY) * dy
        perp = np.abs(-(xx - CCX) * dy + (yy - CCY) * dx)
        paint(v, top & (perp <= 1.2) & (proj >= 56) & (proj <= 74), G2, mat=MAT_SATIN)
    # 四角黄黑警示条
    corner = top & ((xx <= 16) | (xx >= 119)) & ((yy <= 16) | (yy >= 119))
    stripe = ((xx + yy) // 2) % 2 == 0
    paint(v, corner & stripe, HY, mat=MAT_SATIN)
    paint(v, corner & ~stripe, HK, mat=MAT_SATIN)
    # 裙边侧面：分块竖缝 + 蓝带（阵营色位置 #1）+ 琥珀小灯
    side = ex & (zz <= 2) & ((xx < 8) | (xx > 126) | (yy < 8) | (yy > 126))
    paint(v, side & (zz == 1) & ((xx % 10) >= 2) & ((xx % 10) <= 7), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 1) & (yy % 10 >= 2) & (yy % 10 <= 7) & ((xx < 8) | (xx > 126)), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 2) & ((xx % 10 >= 2) & (xx % 10 <= 7) | (yy % 10 >= 2) & (yy % 10 <= 7)), BL_L, mat=MAT_SATIN)
    paint(v, side & ((xx % 10 == 0) | (yy % 10 == 0)), G1)
    for lx, ly in [(10, 4), (126, 4), (10, 130), (126, 130), (68, 4), (68, 130), (4, 68), (132, 68)]:
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 0, 1, AM, emissive=True)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


# ============================================================
# L2 真空室：托架 + D 截面环壳 + 剖开切口 + 内衬 + 等离子体环带 + 诊断窗口
# ============================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - CCX) ** 2 + (yy - CCY) ** 2)
    ang = np.degrees(np.arctan2(yy - CCY, xx - CCX)) % 360

    # ---- 托架（环形钢墩 + 12 条扶壁肋）----
    v.cyl_z(CCX, CCY, 52.0, 4, 15, G2, r_in=45.5, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 52.6, 13, 16, G3, r_in=45.0, material=MAT_SATIN)
    for k in range(12):
        a = math.radians(k * 30 + 15)
        dx, dy = math.cos(a), math.sin(a)
        proj = (xx - CCX) * dx + (yy - CCY) * dy
        perp = np.abs(-(xx - CCX) * dy + (yy - CCY) * dx)
        rib = (perp <= 1.6) & (proj >= 47.5) & (proj <= 52.6) & (zz >= 4) & (zz <= 15)
        paint(v, rib, S1, mat=MAT_SATIN)

    # ---- D 截面环壳（z 19..54，顶部收圆）----
    for z in range(19, 55):
        if z <= 23:
            d = (23 - z) / 4.0
            r_lo, r_hi = R_VES_IN + 3.0 * d * d, R_VES_OUT - 1.0 * d * d
        elif z <= 45:
            r_lo, r_hi = R_VES_IN, R_VES_OUT
        else:
            d = (z - 45) / 9.0
            r_lo, r_hi = R_VES_IN + 5.0 * d * d, R_VES_OUT - 6.0 * d * d
        v.cyl_z(CCX, CCY, r_hi, z, z, S1, r_in=r_lo, material=MAT_SATIN)
    # 环壳外壁板缝（每 15° 一道竖缝，稍暗）
    ex = exposed(v)
    outer = ex & (rr >= 46.0) & (rr <= 47.6) & (zz >= 20) & (zz <= 53)
    seam = (np.round(ang / 15.0) == ang / 15.0) & (np.abs(ang / 15.0 - np.round(ang / 15.0)) < 0.06)
    paint(v, outer & (((ang % 15) < 0.9) | ((ang % 15) > 14.1)), G2)
    # 外壁色带：中段阵营蓝环带（阵营色位置 #2）
    band = outer & (zz >= 30) & (zz <= 35)
    paint(v, band & (zz == 35), BL_L, mat=MAT_SATIN)
    paint(v, band & (zz >= 31) & (zz <= 34), BL, mat=MAT_SATIN)
    paint(v, band & (zz == 30), BL_D, mat=MAT_SATIN)
    # 顶部钢盖亮环
    paint(v, ex & (zz >= 51) & (rr >= 30) & (rr <= 47), A1)
    paint(v, ex & (zz >= 45) & (zz <= 50) & (rr >= 29) & (rr <= 47) & (rr > 33), A0)
    # 环壳底部阴影带
    paint(v, ex & (zz <= 21) & (rr >= 29) & (rr <= 47), G2)

    # ---- 剖开 1/4 象限上半（朝相机 +x/+y）：z ≥ 34 的壳 + 内部衬层一并切开 ----
    cut = (xx - CCX > 0.5) & (yy - CCY > 0.5) & (zz >= 34) & (rr >= R_VES_IN - 0.5) & (rr <= R_VES_OUT + 2.0)
    clean(v, cut)
    # 切口断面涂亮钢（露出壳壁厚度）+ 切底平台钢板
    ex = exposed(v)
    sect = ex & ((xx - CCX > 0.5) | (yy - CCY > 0.5)) & (zz >= 34) & (rr >= R_VES_IN - 1.5) & (rr <= R_VES_OUT + 0.5) & (zz <= 46) & (xx - CCX > -1) & (yy - CCY > -1)
    paint(v, sect & (zz <= 36), S3)
    floor = ex & (zz == 33) & (xx - CCX > 0.5) & (yy - CCY > 0.5) & (rr >= R_VES_IN - 0.5) & (rr <= R_VES_OUT)
    paint(v, floor, G3)
    # 内壁衬层（暗石墨）+ 内壁中段一圈青灯带
    inner = ex & (rr >= R_VES_IN - 2.4) & (rr <= R_VES_IN + 0.6) & (zz >= 20) & (zz <= 53)
    paint(v, inner, G1)
    paint(v, inner & (zz >= 37) & (zz <= 38) & ((ang % 30) < 24), CY_D)
    # 内底环（腔底反光面）
    paint(v, ex & (zz == 19) & (rr >= R_VES_IN - 0.5) & (rr <= R_VES_OUT), G2)

    # ---- 诊断窗口（4 个径向短管 + 法兰，避开切掉的象限）----
    for adeg in (125, 180, 235, 290, 340):
        a = math.radians(adeg)
        dx, dy = math.cos(a), math.sin(a)
        p0 = (CCX + dx * 44, CCY + dy * 44, 41.0)
        p1 = (CCX + dx * 53, CCY + dy * 53, 41.0)
        v.tube(p0, p1, 4.2, S2, material=MAT_SATIN)
        v.tube((CCX + dx * 53, CCY + dy * 53, 41.0), (CCX + dx * 55, CCY + dy * 55, 41.0), 5.0, G3, material=MAT_SATIN)
        v.tube((CCX + dx * 55.2, CCY + dy * 55.2, 41.0), (CCX + dx * 55.8, CCY + dy * 55.8, 41.0), 3.2, CY, emissive=True)
        # 窗口加强环（在壳面上环绕短管根部）
        ringm = (np.abs((xx - CCX) * dx + (yy - CCY) * dy - 46.8) <= 1.2) & (np.abs(-(xx - CCX) * dy + (yy - CCY) * dx) <= 6.4) & (np.abs(zz - 41) <= 6.4) & v.occ
        paint(v, ringm & ex, A1, mat=MAT_SATIN)

    # ---- 等离子体环带（自发光）：主环 + 内亮芯 ----
    N = 72
    pts = [(CCX + R_PLASMA * math.cos(2 * math.pi * i / N), CCY + R_PLASMA * math.sin(2 * math.pi * i / N), 38.0) for i in range(N + 1)]
    for i in range(N):
        v.tube(pts[i], pts[i + 1], 4.0, PL_L, emissive=True, material=MAT_SATIN)
    pts2 = [(CCX + R_PLASMA * math.cos(2 * math.pi * i / N), CCY + R_PLASMA * math.sin(2 * math.pi * i / N), 38.0) for i in range(N + 1)]
    for i in range(N):
        v.tube(pts2[i], pts2[i + 1], 2.0, PL, emissive=True, material=MAT_SATIN)
    # 等离子体环上的 4 段高亮块（分段脉冲感）
    for k in range(8):
        a = math.radians(k * 45 + 11)
        px, py = CCX + R_PLASMA * math.cos(a), CCY + R_PLASMA * math.sin(a)
        v.ellipsoid(px, py, 38.0, 5.4, 5.4, 4.6, PL, emissive=True)

    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.10, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L3 8 组 D 形环向场线圈抱箍 + 磁体夹座（阵营蓝）+ 冷却管
# ============================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    ZC = 37.0
    for k in range(8):
        a = math.radians(k * 45.0)
        dx, dy = math.cos(a), math.sin(a)
        # D 形截面：径向半宽 11.5、竖向半高 19（上宽下窄）
        M = 30
        pts = []
        for i in range(M + 1):
            t = 2 * math.pi * i / M
            dr = 11.6 * math.cos(t)
            dz = 19.0 * math.sin(t)
            if dz > 0:                       # 上半稍收一点 → D 形
                dr *= (1.0 - 0.18 * (dz / 19.0))
            else:                            # 底部略平
                dz *= 0.93
            r = R_COIL + dr
            pts.append((CCX + dx * r, CCY + dy * r, ZC + dz))
        for i in range(M):
            v.tube(pts[i], pts[i + 1], 2.6, G3, material=MAT_SATIN)
        # 线圈正面亮铜带（沿同路径再铺一层略细的亮铜，读作扁铜排）
        for i in range(M):
            v.tube(pts[i], pts[i + 1], 1.5, S3, material=MAT_CHROME)
        # 顶部铜接头 + 冷却管接口（青）
        top = (CCX + dx * (R_COIL - 2.0), CCY + dy * (R_COIL - 2.0), ZC + 18.2)
        v.box(top[0] - 2, top[0] + 2, top[1] - 2, top[1] + 2, top[2] - 1, top[2] + 2, CU, material=MAT_CHROME)
        v.box(top[0] - 1, top[0] + 1, top[1] - 1, top[1] + 1, top[2] + 2, top[2] + 3, CU_L, material=MAT_CHROME)
        # 磁体夹座（坐在托架上，阵营蓝）
        bx, by = CCX + dx * 51.0, CCY + dy * 51.0
        v.box(bx - 3, bx + 3, by - 3, by + 3, 15, 19, BL, material=MAT_SATIN)
        v.box(bx - 3, bx + 3, by - 3, by + 3, 19, 20, BL_L, material=MAT_SATIN)
        v.box(bx - 2, bx + 2, by - 2, by + 2, 13, 15, BL_D, material=MAT_SATIN)
        # 夹座上的琥珀锁紧灯
        v.box(bx - 0.5, bx + 0.5, by - 0.5, by + 0.5, 21, 21, AM, emissive=True)
    # 线圈之间的外侧环向冷却管（赤道面 z=24，r=51.5，青）
    N = 72
    for i in range(N):
        a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        p0 = (CCX + 51.5 * math.cos(a0), CCY + 51.5 * math.sin(a0), 24.5)
        p1 = (CCX + 51.5 * math.cos(a1), CCY + 51.5 * math.sin(a1), 24.5)
        v.tube(p0, p1, 1.5, CY_D, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.10, cool_shadow=0.82, z_ao_min=0.90)
    return v


# ============================================================
# L4 中央低温恒温器立柱 + 检修平台环 + 宝顶灯
# ============================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    rr = np.sqrt((xx - CCX) ** 2 + (yy - CCY) ** 2)
    ang = np.degrees(np.arctan2(yy - CCY, xx - CCX)) % 360
    # 底部大鼓（坐在基础上）
    v.cyl_z(CCX, CCY, 19.0, 4, 16, G2, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 19.6, 5, 7, G3, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 19.6, 14, 16, S1, material=MAT_SATIN)
    # 主柱
    v.cyl_z(CCX, CCY, 14.5, 16, 60, A0, material=MAT_SATIN)
    # 竖向蓝色肋条（阵营色位置 #3）：8 条
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        dx, dy = math.cos(a), math.sin(a)
        proj = (xx - CCX) * dx + (yy - CCY) * dy
        perp = np.abs(-(xx - CCX) * dy + (yy - CCY) * dx)
        rib = (perp <= 1.6) & (proj >= 12.0) & (proj <= 15.6) & (zz >= 17) & (zz <= 57) & v.occ
        paint(v, rib, BL, mat=MAT_SATIN)
        paint(v, rib & (zz >= 56), BL_L, mat=MAT_SATIN)
    # 法兰环 ×2（阵营蓝）+ 青色灯带
    for zf in (30, 48):
        v.cyl_z(CCX, CCY, 16.8, zf, zf + 2, BL_D, r_in=14.0, material=MAT_SATIN)
        v.cyl_z(CCX, CCY, 16.8, zf + 2, zf + 3, BL_L, r_in=14.0, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (rr >= 13.8) & (rr <= 15.4) & (((zz >= 20) & (zz <= 21)) | ((zz >= 38) & (zz <= 39)) | ((zz >= 54) & (zz <= 55))) & ((ang % 90) > 12) & ((ang % 90) < 78), CY, emi=True)
    # 顶部封头（阶梯收圆）+ 宝顶灯
    v.cyl_z(CCX, CCY, 15.6, 58, 60, S2, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 12.0, 60, 62, G3, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 8.0, 62, 64, S2, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 4.0, 64, 66, G3, material=MAT_SATIN)
    v.cyl_z(CCX, CCY, 2.6, 66, 68, CY, emissive=True)
    v.cyl_z(CCX, CCY, 1.4, 68, 70, CY_L, emissive=True)
    # 检修平台环（r 19..26，z 54..56）+ 栏杆立柱 + 警示黄边
    v.cyl_z(CCX, CCY, 26.5, 54, 56, S1, r_in=18.0, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == 56) & (rr >= 18) & (rr <= 26.5)
    paint(v, top & ((rr >= 24.6) & (rr <= 26.2)), HY, mat=MAT_SATIN)
    paint(v, top & ((rr >= 18.6) & (rr <= 19.6)), G3)
    paint(v, top & ((np.round(rr) == 22) & ((ang % 30) < 20)), G3)
    for k in range(12):
        a = math.radians(k * 30.0)
        px, py = CCX + 26.0 * math.cos(a), CCY + 26.0 * math.sin(a)
        v.box(px - 0.8, px + 0.8, py - 0.8, py + 0.8, 57, 61, A0, material=MAT_SATIN)
    for i in range(96):
        a0, a1 = 2 * math.pi * i / 96, 2 * math.pi * (i + 1) / 96
        v.tube((CCX + 26.0 * math.cos(a0), CCY + 26.0 * math.sin(a0), 61.0), (CCX + 26.0 * math.cos(a1), CCY + 26.0 * math.sin(a1), 61.0), 0.9, S3, material=MAT_SATIN)
    # 平台与立柱之间的 4 根斜撑
    for k in range(4):
        a = math.radians(k * 90 + 45)
        dx, dy = math.cos(a), math.sin(a)
        v.tube((CCX + dx * 14, CCY + dy * 14, 50), (CCX + dx * 20, CCY + dy * 20, 54), 1.4, G3, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L5 散热翅片塔 ×3（后场）+ 双曲线冷却塔 ×2（两翼，带蒸汽团）+ 管路
# ============================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # ---- 3 组散热翅片塔（y 9..21 后场条带）----
    for tx in (24, 54, 84):
        x0, x1 = tx, tx + 24
        v.box(x0, x1, 10, 20, 5, 34, S1, material=MAT_SATIN)
        # 竖向翅片（每 3 格一道亮/暗）
        for fx in range(x0 + 1, x1, 3):
            v.box(fx, fx, 9, 21, 7, 32, S2, material=MAT_SATIN)
            v.box(fx, fx, 8, 8, 9, 30, A0, material=MAT_SATIN)
        # 顶 / 底集管
        v.cyl_x(15.0, 36.0, 3.0, x0 - 1, x1 + 1, A0, material=MAT_SATIN)
        v.cyl_x(15.0, 35.0, 1.4, x0, x1, CU, material=MAT_CHROME)
        v.box(x0 - 1, x1 + 1, 11, 19, 4, 6, G2, material=MAT_SATIN)
        v.box(x0, x1, 10, 20, 33, 35, G3, material=MAT_SATIN)
        # 两端立柱与蓝箍（阵营色）
        for ex_ in (x0, x1):
            v.box(ex_ - 1, ex_ + 1, 11, 19, 5, 34, G3, material=MAT_SATIN)
            v.box(ex_ - 1, ex_ + 1, 11, 19, 27, 29, BL, material=MAT_SATIN)
        # 塔间连接管（去往环体后侧）
        v.tube((x1, 15, 30), (x1 + 3, 15, 30), 2.2, S3, material=MAT_SATIN)
    # 主管路：从散热塔群右侧接到环体后缘
    v.tube((108, 15, 34), (116, 24, 30), 2.6, S2, material=MAT_SATIN)
    v.tube((116, 24, 30), (114, 34, 26), 2.6, S2, material=MAT_SATIN)
    v.tube((114, 34, 26), (105, 44, 24), 2.6, S2, material=MAT_SATIN)

    # ---- 2 座双曲线冷却塔（两翼）----
    for (tcx, tcy) in [(116, 40), (20, 40)]:
        prof = [(6, 7.6), (7, 7.2), (9, 6.4), (12, 5.6), (16, 5.0), (20, 4.6), (26, 4.4), (32, 4.8), (36, 5.4), (40, 5.8), (42, 6.0)]
        for z, r in prof:
            v.cyl_z(tcx, tcy, r, z, z + 1, S1 if z < 38 else G3, material=MAT_SATIN)
        # 底部基座环
        v.cyl_z(tcx, tcy, 8.6, 5, 6, G3, r_in=6.6, material=MAT_SATIN)
        # 塔身竖向水渍 / 加强肋（每 30°）
        for k in range(12):
            a = math.radians(k * 30.0)
            px, py = tcx + 7.4 * math.cos(a), tcy + 7.4 * math.sin(a)
            for z in range(8, 40):
                t = (z - 8) / 32.0
                r_here = 7.4 - 3.2 * math.sin(math.pi * min(1.0, t * 1.05)) + 0.9 * t * t
                v.set(tcx + r_here * math.cos(a), tcy + r_here * math.sin(a), z, S0 if k % 2 else G3, material=MAT_SATIN)
        # 顶部内壁（挖空）与蒸汽团
        v.cyl_z(tcx, tcy, 5.0, 39, 42, S0, r_in=3.0, material=MAT_SATIN)
        v.cyl_z(tcx, tcy, 3.0, 40, 43, STEAM, material=MAT_MATTE)
        for (ox, oy, oz, r) in [(0, 0, 45, 3.6), (-2, 1, 47, 3.0), (2, -1, 46, 2.8), (0, 2, 48, 2.2), (1, -2, 44, 2.4)]:
            v.ellipsoid(tcx + ox, tcy + oy, oz, r, r, r * 0.85, STEAM_L if oz >= 46 else STEAM)
        # 蓝带（阵营色）
        v.cyl_z(tcx, tcy, 8.0, 6, 7, BL_D, r_in=5.2, material=MAT_SATIN)
        # 塔底接管
        dxs = 1 if tcx > CCX else -1
        v.tube((tcx - dxs * 7, tcy, 7), (tcx - dxs * 13, tcy, 6.5), 2.0, S2, material=MAT_SATIN)
    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# L6 细节：变压器列 ×3 + 铜母线桥 + 支撑塔 + 控制柜 ×2 + 低温罐 ×2 + 管汇 + 灯杆
# ============================================================
def build_l6():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # ---- 变压器列 ×3（前右 x 96..128, y 98..126）----
    for i, (tx, ty) in enumerate([(108, 102), (108, 114), (122, 108)]):
        x0, x1, y0, y1 = tx - 6, tx + 5, ty - 5, ty + 4
        v.box(x0, x1, y0, y1, 5, 17, S1, material=MAT_SATIN)
        v.box(x0 - 1, x1 + 1, y0 - 1, y1 + 1, 4, 6, G2, material=MAT_SATIN)
        # 侧面散热片
        for fx in range(x0 + 1, x1, 2):
            v.box(fx, fx, y0 - 2, y0 - 1, 8, 15, G3, material=MAT_SATIN)
            v.box(fx, fx, y1 + 1, y1 + 2, 8, 15, G3, material=MAT_SATIN)
        # 顶盖（阵营蓝）
        v.box(x0, x1, y0, y1, 17, 19, BL_D, material=MAT_SATIN)
        v.box(x0, x1, y0, y1, 19, 20, BL, material=MAT_SATIN)
        # 绝缘子套管 ×3（琥珀瓷瓶 + 钢帽）
        for k in (-3, 0, 3):
            v.cyl_z(tx + k, ty, 1.6, 20, 26, AM, material=MAT_SATIN)
            v.cyl_z(tx + k, ty, 2.0, 22, 22, AM_L, material=MAT_SATIN)
            v.cyl_z(tx + k, ty, 2.0, 24, 24, AM_D, material=MAT_SATIN)
            v.cyl_z(tx + k, ty, 1.8, 26, 27, S3, material=MAT_CHROME)
            v.cyl_z(tx + k, ty, 1.1, 27, 29, CU, material=MAT_CHROME)
        # 铭牌 + 琥珀指示灯
        v.box(tx - 3, tx + 2, y0 - 3, y0 - 3, 12, 14, A1, material=MAT_SATIN)
        v.box(tx + 3, tx + 4, y1 + 3, y1 + 3, 15, 16, AM, emissive=True)
    # ---- 铜母线桥（从变压器绝缘子顶 → 环体外壁象限切边附近）----
    # 三根并列铜排：沿折线 (110,104,29) → (104,98,38) → (96,90,44)
    for off in (-2.4, 0.0, 2.4):
        for seg in [((110 + off, 104 + off, 29), (106 + off, 100 + off, 36)), ((106 + off, 100 + off, 36), (100 + off, 94 + off, 41)), ((100 + off, 94 + off, 41), (94 + off, 88 + off, 43))]:
            v.tube(seg[0], seg[1], 1.25, CU if off == 0 else CU_D, material=MAT_CHROME)
    # 母线支撑塔（门型架）
    for (px, py, h) in [(104, 98, 36), (98, 92, 40)]:
        v.box(px - 1, px + 1, py - 1, py + 1, 5, h, G3, material=MAT_SATIN)
        v.box(px - 4, px + 4, py - 1, py + 1, h, h + 1, BL, material=MAT_SATIN)
        v.box(px - 4, px + 4, py - 1, py + 1, h - 3, h - 2, G2, material=MAT_SATIN)
    # 母线入户法兰（贴在环壳上）
    v.tube((96, 90, 43), (92, 86, 43.5), 3.6, G3, material=MAT_SATIN)
    v.tube((92, 86, 43.5), (89, 83, 44), 2.4, CY, emissive=True)

    # ---- 控制柜 ×2（前场中部，x 84..96, y 114..124）----
    for (cx0, cy0) in [(80, 116), (88, 119)]:
        v.box(cx0, cx0 + 6, cy0, cy0 + 4, 5, 15, G3, material=MAT_SATIN)
        v.box(cx0, cx0 + 6, cy0, cy0 + 4, 15, 16, S2, material=MAT_SATIN)
        v.box(cx0 + 1, cx0 + 5, cy0 - 1, cy0 - 1, 10, 13, G1, material=MAT_GLASS)       # 面板
        for k in range(3):
            v.box(cx0 + 1 + k * 2, cx0 + 1 + k * 2, cy0 - 1, cy0 - 1, 11 + (k % 2), 11 + (k % 2), CY if k != 1 else AM, emissive=True)
        v.box(cx0 + 1, cx0 + 5, cy0 - 1, cy0 - 1, 14, 14, BL, material=MAT_SATIN)

    # ---- 低温冷却液罐 ×2（前左 x 10..30, y 100..126）+ 管汇 ----
    for (tx, ty) in [(16, 108), (16, 122)]:
        v.cyl_z(tx, ty, 5.6, 5, 22, S0, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.0, 22, 24, S2, material=MAT_SATIN)
        v.cyl_z(tx, ty, 2.2, 24, 26, G3, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.9, 12, 15, BL, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.9, 15, 16, BL_L, material=MAT_SATIN)
        v.cyl_z(tx, ty, 5.9, 11, 12, BL_D, material=MAT_SATIN)
        v.cyl_z(tx, ty, 2.4, 26, 27, CY, emissive=True)
        v.box(tx - 2, tx + 2, ty - 6, ty - 6, 7, 10, A1, material=MAT_SATIN)   # 铭牌
        v.box(tx - 6, tx + 6, ty - 5, ty + 5, 4, 5, G2, material=MAT_SATIN)    # 底座
    # 罐顶连通管 + 去环体的低温管（弯头 + 法兰）
    v.tube((16, 108, 25), (16, 122, 25), 1.6, S3, material=MAT_SATIN)
    path = [(22, 108, 14), (30, 108, 12), (36, 102, 12), (40, 96, 16), (42, 92, 22), (44, 90, 26)]
    for i in range(len(path) - 1):
        v.tube(path[i], path[i + 1], 2.6, S2, material=MAT_SATIN)
    for p in path[1:-1]:
        v.tube((p[0] - 0.8, p[1] - 0.8, p[2] - 0.8), (p[0] + 0.8, p[1] + 0.8, p[2] + 0.8), 3.2, G3, material=MAT_SATIN)
    v.tube((44, 90, 26), (47, 89, 26), 3.4, CY_D, material=MAT_SATIN)

    # ---- 前场灯杆 ×2 + 警示短柱 ----
    for (lx, ly) in [(34, 126), (124, 94)]:
        v.box(lx, lx + 1, ly, ly + 1, 5, 20, G3, material=MAT_SATIN)
        v.box(lx - 2, lx + 3, ly, ly + 1, 21, 22, G2, material=MAT_SATIN)
        v.box(lx - 2, lx + 3, ly, ly + 1, 20, 20, AM, emissive=True)
        v.box(lx, lx + 1, ly - 1, ly + 2, 5, 6, S1, material=MAT_SATIN)
    for (sx, sy) in [(56, 124), (72, 126), (128, 76), (128, 58)]:
        v.box(sx, sx + 1, sy - 1, sy + 1, 5, 9, HY, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 7, 7, HK, material=MAT_SATIN)
        v.box(sx, sx + 1, sy - 1, sy + 1, 10, 10, AM, emissive=True)

    v._team = __import__("team_color").capture(v)
    v.compute_cavity_ao(0.16)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_vessel", build_l2), ("L3_coils", build_l3),
                     ("L4_core", build_l4), ("L5_cooling", build_l5), ("L6_details", build_l6)]:
        v = fn()
        p = export_part(v, OUT, name)
        p["team"] = __import__("team_color").write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()