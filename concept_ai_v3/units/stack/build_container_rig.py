#!/usr/bin/env python3
"""折叠集装箱 rig ×2（盟军建造场折叠箱 ALLIED FOLD-OUT CY / 3D 打印厂折叠箱 FAB-PRINT BOX）。

标准「折叠集装箱房」造型：一个小于运输车（vehicle_unit_rig 视觉 78×33×54 vx）的方箱
（28×52×28 vx），长边两壁与顶盖双扇带铰链 → viewer 里可直接拖 Hinge 滑块，把箱体展开成平板。
  10 个可动部件（rig 里是真实铰接件，pivot/axis/parent/limits 全部声明）：
    base            底架：滑橇 + 底板 + 底角件 + 铰链座（静态）
    lock0..3        四角扭转锁（轴 z，0→75° 解锁）
    wall_l / wall_r 长边两壁（轴 y，底边铰链，外翻 90°）
    lid_l / lid_r   顶盖两扇（轴 y，长边铰链，parent=wall_l / wall_r，随壁外翻并继续下折 100°）
    wall_f / wall_b 两端壁（轴 x，底边铰链，外翻 90°）
涂装：yard = 盟军蓝箱体 + 顶面白色/青色翼徽 + 黄黑警示端；printer = 石墨箱体 + 青色激光格 + 蓝框线。
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

RIGS = HERE.parent / "rigs"
CW, CL, CH = 48, 72, 48
CCX, CCY = 23.5, 35.5   # 箱体中心（注意别和色板 CY 重名）
BX0, BX1 = 10, 37          # 含瓦楞凸棱后的外沿（26 宽箱体 + 两侧各 1 格凸棱）
BY0, BY1 = 10, 61          # 52 长
Z_DECK0, Z_DECK1 = 2, 4    # 底板
Z_W0, Z_W1 = 5, 24         # 四壁（20 高）
Z_L0, Z_L1 = 25, 27        # 顶盖（3 厚）

# ---- 统一色板（与建造场 / 打印工厂一致）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
C0, C1, C2 = (74, 80, 86), (98, 104, 110), (120, 126, 131)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (230, 168, 46), (28, 30, 34)

KINDS = {
    "yard": dict(rig="yard_container_rig", viewer="yard_container_viewer.html",
                 title="盟军建造场 · 折叠集装箱（展开前）· ALLIED FOLD-OUT CONTAINER",
                 body_bl=BL, rib=BL_L, groove=BL_D, frame=A0, lid_bl=BL, lid_rib=BL_L, accent=CY_L),
    "printer": dict(rig="printer_container_rig", viewer="printer_container_viewer.html",
                    title="3D 打印厂 · 折叠集装箱（展开前）· FAB-PRINT FOLD-OUT CONTAINER",
                    body_bl=S1, rib=S2, groove=G3, frame=A0, lid_bl=S1, lid_rib=S2, accent=CY),
}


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


def finish(v, ao=0.14, wt=1.12, cs=0.80):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=0.90)
    return v


def hazard(v, mask):
    zz, yy, xx = np.mgrid[0:v.H, 0:v.L, 0:v.W]
    st = ((xx + yy + zz) // 2) % 2 == 0
    paint(v, mask & st, HY, mat=MAT_SATIN)
    paint(v, mask & ~st, HK, mat=MAT_SATIN)


def _is_rib(t):
    return (t % 5) in (0, 1)


# ============================================================
# 底架 base（静态）
# ============================================================
def build_base(K):
    v = VoxelVolume(CW, CL, CH)
    zz, yy, xx = np.mgrid[0:CH, 0:CL, 0:CW]
    # 滑橇 ×2
    for xa, xb in ((13, 16), (31, 34)):
        v.box(xa, xb, 12, 59, 0, 1, G1, material=MAT_SATIN)
        v.box(xa + 1, xb - 1, 12, 59, 1, 1, G2, material=MAT_SATIN)
    # 底板（z 2..4）
    v.box(11, 36, 11, 60, Z_DECK0, Z_DECK1, G2, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == Z_DECK1)
    paint(v, top, C1, mat=MAT_MATTE)
    paint(v, top & (((xx - 11) % 6 == 0) | ((yy - 11) % 6 == 0)), C0, mat=MAT_MATTE)
    ring = top & ((((xx == 15) | (xx == 32)) & (yy >= 15) & (yy <= 56)) | (((yy == 15) | (yy == 56)) & (xx >= 15) & (xx <= 32)))
    paint(v, ring, CY_D, mat=MAT_SATIN)
    # 底板侧面：底梁 + 叉车孔
    side = ex & (zz >= 2) & (zz <= 4) & ~top
    paint(v, side, G3, mat=MAT_SATIN)
    fork = side & (zz <= 3) & (((yy >= 20) & (yy <= 24)) | ((yy >= 47) & (yy <= 51))) & ((xx <= 11) | (xx >= 36))
    paint(v, fork, G0, mat=MAT_MATTE)
    # 四个底角件
    for (xa, ya) in ((10, 10), (34, 59), (10, 59), (34, 10)):
        v.box(xa, xa + 3, ya, ya + 3, Z_DECK0, Z_W0 + 1, K["frame"], material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == Z_W0 + 1) & (xx >= 10) & (xx <= 37) & (yy >= 10) & (yy <= 61), S2, mat=MAT_SATIN)
    for (px, py) in ((11, 11), (36, 59), (11, 59), (36, 11)):
        paint(v, (zz == Z_W0 + 1) & (xx == px) & (yy == py), AM, emi=True, mat=MAT_SATIN)
    # 铰链座（四壁底边每 8 格一个）
    for yk in range(14, 59, 8):
        v.box(9, 9, yk - 1, yk + 1, Z_W0, Z_W0 + 1, G3, material=MAT_SATIN)
        v.box(38, 38, yk - 1, yk + 1, Z_W0, Z_W0 + 1, G3, material=MAT_SATIN)
    for xk in range(16, 34, 8):
        v.box(xk - 1, xk + 1, 9, 9, Z_W0, Z_W0 + 1, G3, material=MAT_SATIN)
        v.box(xk - 1, xk + 1, 62, 62, Z_W0, Z_W0 + 1, G3, material=MAT_SATIN)
    return finish(v)


# ============================================================
# 四角扭转锁 lock0..3
# ============================================================
LOCK_POS = [(6, 10), (38, 10), (6, 58), (38, 58)]   # 4×4×4 夹爪块（贴在角柱外侧）


def build_lock(K, i):
    lx, ly = LOCK_POS[i]
    v = VoxelVolume(CW, CL, CH)
    zz, yy, xx = np.mgrid[0:CH, 0:CL, 0:CW]
    v.box(lx, lx + 3, ly, ly + 3, Z_W0, Z_W0 + 2, G3, material=MAT_SATIN)
    v.box(lx, lx + 3, ly, ly + 3, Z_W0 + 3, Z_W0 + 3, A0, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == Z_W0 + 3) & (xx >= lx + 1) & (xx <= lx + 2) & (yy >= ly + 1) & (yy <= ly + 2), AM, emi=True, mat=MAT_SATIN)
    v.box(lx + 1, lx + 2, ly + 1, ly + 2, Z_W0 + 4, Z_W0 + 4, S2, material=MAT_SATIN)
    return finish(v, ao=0.10)


# ============================================================
# 长边壁 wall_l / wall_r（x 外侧瓦楞，全长 52）
# ============================================================
def build_wall_side(K, side):
    v = VoxelVolume(CW, CL, CH)
    zz, yy, xx = np.mgrid[0:CH, 0:CL, 0:CW]
    if side < 0:
        xb0, xb1, xr, px0, px1, face = 11, 12, 10, 10, 13, 11
    else:
        xb0, xb1, xr, px0, px1, face = 35, 36, 37, 34, 37, 36
    ribY = np.array([_is_rib(y - 11) for y in range(CL)])
    # 壁板 + 瓦楞凸棱
    v.box(xb0, xb1, 11, 60, Z_W0, Z_W1, K["body_bl"], material=MAT_SATIN)
    for y in range(11, 61):
        if ribY[y]:
            v.box(xr, xr, y, y, Z_W0 + 1, Z_W1 - 1, K["rib"], material=MAT_SATIN)
    # 上下梁
    v.box(min(xr, xb0), max(xr, xb1), 11, 60, Z_W1 - 1, Z_W1, K["frame"], material=MAT_SATIN)
    v.box(min(xr, xb0), max(xr, xb1), 11, 60, Z_W0, Z_W0, G3, material=MAT_SATIN)
    # 四个角柱（比壁厚 1 格）
    for (ya, yb) in ((10, 13), (58, 61)):
        v.box(px0, px1, ya, yb, Z_W0, Z_W1 + 1, K["frame"], material=MAT_SATIN)
    ex = exposed(v)
    ribmask = ribY[yy]
    # 板面凹槽（凸棱之间的平板面深一档）
    notch = ex & (((xx == face)) | (xx == xr - 1 if side < 0 else xx == xr + 1)) & ~ribmask
    paint(v, notch & (zz > Z_W0) & (zz < Z_W1 - 1), K["groove"], mat=MAT_SATIN)
    # 角柱细节
    posts = ex & (zz >= Z_W0) & (zz <= Z_W1 + 1) & (((yy >= 10) & (yy <= 13)) | ((yy >= 58) & (yy <= 61)))
    paint(v, posts & (zz == 15) & ((xx == px0) | (xx == px1) | (yy == 10) | (yy == 13) | (yy == 58) | (yy == 61)), K["groove"], mat=MAT_SATIN)
    paint(v, posts & (zz == Z_W1) & (xx >= px0) & (xx <= px1) & (yy >= 10) & (yy <= 61), AM, emi=True, mat=MAT_SATIN)
    paint(v, posts & (zz == 20) & ((xx == px0) | (xx == px1)), CY, emi=True, mat=MAT_SATIN)
    # 端部黄黑警示底带
    hz = ex & (zz >= Z_W0 + 1) & (zz <= Z_W0 + 3) & (((yy >= 14) & (yy <= 17)) | ((yy >= 54) & (yy <= 57)))
    hazard(v, hz & ((xx == xr) | (xx == face)))
    band = ex & ((xx == xr) | (xx == face)) & (yy >= 20) & (yy <= 51)
    if K is KINDS["yard"]:
        # 盟军白条：上横带（虚线段）+ 中部编号块（白框蓝底白字）
        paint(v, band & (zz >= 21) & (zz <= 22) & (((yy // 3) % 2) == 0), A2, mat=MAT_SATIN)
        blk = band & (zz >= 11) & (zz <= 18) & (yy >= 29) & (yy <= 42)
        paint(v, blk, A2, mat=MAT_SATIN)
        paint(v, blk & (zz >= 12) & (zz <= 17) & (yy >= 30) & (yy <= 41), BL_D, mat=MAT_SATIN)
        paint(v, blk & (zz >= 14) & (zz <= 15) & (((yy >= 32) & (yy <= 34)) | ((yy >= 37) & (yy <= 39))), A2, mat=MAT_SATIN)
    else:
        # 打印厂：青色虚线光带 + 蓝白铭牌
        paint(v, band & (zz == 16) & (((yy - 20) % 3) != 0), CY, emi=True, mat=MAT_SATIN)
        blk = band & (zz >= 20) & (zz <= 22) & (yy >= 24) & (yy <= 47)
        paint(v, blk & (((yy - 24) % 4) < 2), A1, mat=MAT_SATIN)
        paint(v, blk & (((yy - 24) % 4) >= 2), BL_D, mat=MAT_SATIN)
    return finish(v)


def build_wall_end(K, back):
    v = VoxelVolume(CW, CL, CH)
    zz, yy, xx = np.mgrid[0:CH, 0:CL, 0:CW]
    if not back:
        yb0, yb1, yr = 11, 13, 10
    else:
        yb0, yb1, yr = 58, 60, 61
    ribX = np.array([_is_rib(x - 14) for x in range(CW)])
    v.box(14, 33, yb0, yb1, Z_W0, Z_W1, K["body_bl"], material=MAT_SATIN)
    for x in range(14, 34):
        if ribX[x]:
            v.box(x, x, yr, yr, Z_W0 + 1, Z_W1 - 1, K["rib"], material=MAT_SATIN)
    v.box(14, 33, min(yr, yb0), max(yr, yb1), Z_W1 - 1, Z_W1, K["frame"], material=MAT_SATIN)
    v.box(14, 33, min(yr, yb0), max(yr, yb1), Z_W0, Z_W0, G3, material=MAT_SATIN)
    ex = exposed(v)
    outer = ex & (yy >= 10) & (yy <= 61) & (zz >= Z_W0) & (zz <= Z_W1) & (xx >= 14) & (xx <= 33)
    notch = outer & ~ribX[xx] & (zz > Z_W0) & (zz < Z_W1 - 1)
    paint(v, notch, K["groove"], mat=MAT_SATIN)
    if not back:
        # 竖向锁杆 ×4 + 固定座 + 把手 + 门缝
        for xr_ in (17, 22, 25, 30):
            v.box(xr_, xr_, 8, 9, Z_W0 + 2, Z_W1 - 2, S3, material=MAT_CHROME)
            for zc in (Z_W0 + 4, Z_W1 - 4):
                v.box(xr_ - 1, xr_ + 1, 10, 10, zc, zc + 1, G3, material=MAT_SATIN)
        for xh in (19, 27):
            v.box(xh, xh + 1, 7, 8, 12, 13, AM, material=MAT_SATIN)
        paint(v, (xx == 23) | (xx == 24), G1, mat=MAT_MATTE)
        ex = exposed(v)
        surf = ex & (yy <= 12) & (zz >= Z_W0) & (zz <= Z_W1)
        hazard(v, surf & (zz >= Z_W0 + 1) & (zz <= Z_W0 + 3))
        sign = surf & (zz >= 20) & (zz <= 22) & (xx >= 15) & (xx <= 32)
        paint(v, sign & (((xx - 15) % 4) < 2), A2, mat=MAT_SATIN)
        paint(v, sign & (((xx - 15) % 4) >= 2), BL_D if K is KINDS["yard"] else BL, mat=MAT_SATIN)
    else:
        ex = exposed(v)
        surf = ex & (yy >= 60) & (zz >= Z_W0) & (zz <= Z_W1)
        hazard(v, surf & (zz >= Z_W0 + 1) & (zz <= Z_W0 + 3) & ((xx <= 15) | (xx >= 32)))
        for xa in (16, 26):
            vent = surf & (xx >= xa) & (xx <= xa + 5) & (zz >= 12) & (zz <= 19)
            paint(v, vent & ((zz % 2) == 0), G1, mat=MAT_SATIN)
            paint(v, vent & ((zz % 2) == 1), K["groove"], mat=MAT_SATIN)
        strip = surf & (zz == 21) & (xx >= 17) & (xx <= 30)
        paint(v, strip, K["accent"] if K is KINDS["yard"] else CY, emi=(K is KINDS["printer"]), mat=MAT_SATIN)
    return finish(v)


# ============================================================
# 顶盖 lid_l / lid_r（x 10..23 / 24..37，z 25..27）
# ============================================================
def build_lid(K, side):
    v = VoxelVolume(CW, CL, CH)
    zz, yy, xx = np.mgrid[0:CH, 0:CL, 0:CW]
    xa, xb = (10, 23) if side < 0 else (24, 37)
    v.box(xa, xb, 10, 61, Z_L0, Z_L1 - 1, K["lid_bl"], material=MAT_SATIN)
    ribY = np.array([_is_rib(y - 10) for y in range(CL)])
    for y in range(10, 62):
        if ribY[y]:
            v.box(xa + 1, xb - 1, y, y, Z_L1, Z_L1, K["lid_rib"], material=MAT_SATIN)
    ex = exposed(v)
    edge = ex & (((xx == xa) | (xx == xb)) | ((yy == 10) | (yy == 61) | (yy == 11) | (yy == 12) | (yy == 59) | (yy == 60)))
    edge2 = ex & (((xx == xa) | (xx == xb)) | ((yy <= 12) | (yy >= 59)))
    paint(v, edge2 & (zz >= Z_L0) & (zz <= Z_L1), K["frame"], mat=MAT_SATIN)
    seam = (xx == xb) if side < 0 else (xx == xa)
    paint(v, ex & seam & (zz == Z_L0 + 1) & (((yy // 4) % 2) == 0), CY_L if K is KINDS["yard"] else CY, emi=True, mat=MAT_SATIN)
    paint(v, ex & (zz == Z_L0) & (xx == xa) & (yy >= 13) & (yy <= 58) & (((yy // 4) % 2) == 0), CY, emi=True, mat=MAT_SATIN)
    # 平板面（z = Z_L1-1，且不被 z=Z_L1 的凸棱覆盖）
    flat = np.zeros_like(v.occ, dtype=bool)
    flat[Z_L1 - 1] = v.occ[Z_L1 - 1] & ~v.occ[Z_L1]
    ribtop = (zz == Z_L1) & v.occ & (xx > xa) & (xx < xb) & (yy > 10) & (yy < 61)
    # 左盖局部坐标 lx：左盖 = x，右盖 = 47 - x（镜像对称）
    lx = xx if side < 0 else (47 - xx)
    dy0 = yy - 35.5
    ady = np.abs(dy0)
    if K is KINDS["yard"]:
        # —— 背面白蓝双翼：4 层羽条（逐层缩短），靠内侧羽尖为青色星条
        for (d0, d1, x0, x1) in ((1.5, 3.5, 11, 18), (6.5, 8.5, 13, 18), (11.5, 13.5, 15, 18), (16.5, 18.5, 17, 18)):
            band = flat & (ady >= d0) & (ady <= d1) & (lx >= x0) & (lx <= x1)
            paint(v, band, A2, mat=MAT_SATIN)
            tip = flat & (ady >= d0) & (ady <= d1) & (lx >= 17) & (lx <= 18) & (d1 > 3)
            paint(v, tip, CY_L, emi=True, mat=MAT_SATIN)
        # 羽条之间的蓝色分隔（lx = 19）
        paint(v, flat & (lx == 19) & (ady <= 19.5), BL_D, mat=MAT_SATIN)
        # —— 盾徽（跨两扇顶盖拼合的 8×8 盾）：白边 + 蓝底 + 中间横贯白条与青色星心
        sh = flat & (lx >= 20) & (lx <= 23) & (ady <= 4.0)
        paint(v, sh, A2, mat=MAT_SATIN)
        inner = flat & (lx >= 20) & (lx <= 22) & (ady <= 3.0)
        paint(v, inner, BL_D, mat=MAT_SATIN)
        paint(v, flat & (lx >= 20) & (lx <= 22) & (ady <= 3.0) & ((yy == 35) | (yy == 36)), CY_L, emi=True, mat=MAT_SATIN)
    else:
        # —— 打印厂：青色激光格 + 蓝框线 + 琥珀打印床圈 + 四角琥珀标
        cols = flat & ((((lx - 13) % 6) == 0))
        paint(v, cols, CY_D, mat=MAT_SATIN)
        paint(v, ribtop & ((((lx - 13) % 6) == 0)), CY_D, mat=MAT_SATIN)   # 沿 y 的竖线连过凸棱
        rows = flat & (ady <= 17) & ((ady <= 0.5) | ((ady >= 11.0) & (ady <= 12.0)))
        paint(v, rows, CY_D, mat=MAT_SATIN)
        paint(v, flat & (ady <= 0.5) & (lx == 16) | (ribtop & (ady <= 0.5) & (lx == 16)), CY, emi=True, mat=MAT_SATIN)
        # 蓝框线
        paint(v, flat & (((lx == 12) | (lx == 22)) & (yy >= 15) & (yy <= 56)) & (~v.emi), BL, mat=MAT_SATIN)
        # 琥珀打印床圈（矩形）
        r = flat & (((lx >= 17) & (lx <= 21) & ((yy == 32) | (yy == 39))) | ((ady <= 3.5) & ((lx == 17) | (lx == 21))))
        paint(v, r, AM, emi=True, mat=MAT_SATIN)
        paint(v, flat & (lx >= 18) & (lx <= 20) & (yy >= 34) & (yy <= 37) & (ady <= 1.5), AM_D, mat=MAT_SATIN)
        # 四角琥珀标
        for (px, py) in ((12, 17), (12, 54), (22, 17), (22, 54)):
            paint(v, flat & (np.abs(lx - px) <= 1) & (np.abs(yy - py) <= 1), AM, emi=True, mat=MAT_SATIN)
    # 顶面角件
    for (cx_, cy_) in (((11, 11), (11, 59)) if side < 0 else ((36, 11), (36, 59))):
        v.box(cx_ - 1, cx_ + 1, cy_ - 1, cy_ + 1, Z_L1, Z_L1 + 1, K["frame"], material=MAT_SATIN)
        paint(v, (zz == Z_L1 + 1) & (xx == cx_) & (yy == cy_), AM, emi=True, mat=MAT_SATIN)
    # 铰链筒
    for yk in range(14, 59, 8):
        xh = 9 if side < 0 else 38
        v.box(xh, xh, yk - 1, yk + 1, Z_L0 + 1, Z_L0 + 1, G3, material=MAT_SATIN)
    return finish(v)


# ============================================================
# 组装 rig
# ============================================================
def build(kind):
    K = KINDS[kind]
    out = RIGS / K["rig"]
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*"):
        if f.suffix == ".png":
            f.unlink()
    parts = []

    def add(v, name, **kw):
        p = export_part(v, out, name, **kw)
        parts.append(p)
        print(f"  {name}: vox {p['voxels']} {p['w']}x{p['l']}x{p['h']} off {p['offset']}")

    add(build_base(K), "base")
    for i in range(4):
        lx, ly = LOCK_POS[i]
        add(build_lock(K, i), f"lock{i}", pivot=(lx + 1.5, ly + 1.5, Z_W0 + 2.0), axis="z", limits=(0, 75))
    add(build_wall_side(K, -1), "wall_l", pivot=(BX0, CCY, Z_W0), axis="y", limits=(-90, 0))
    add(build_lid(K, -1), "lid_l", pivot=(9.5, CCY, 26.5), axis="y", limits=(0, 100), parent="wall_l")
    add(build_wall_side(K, 1), "wall_r", pivot=(BX1, CCY, Z_W0), axis="y", limits=(0, 90))
    add(build_lid(K, 1), "lid_r", pivot=(37.5, CCY, 26.5), axis="y", limits=(-100, 0), parent="wall_r")
    add(build_wall_end(K, back=False), "wall_f", pivot=(CCX, BY0, Z_W0), axis="x", limits=(0, 90))
    add(build_wall_end(K, back=True), "wall_b", pivot=(CCX, BY1, Z_W0), axis="x", limits=(-90, 0))
    rig = write_rig_manifest(out, parts, (CW, CL, CH))
    print("rig ->", rig, "parts", len(parts), "vox", sum(p["voxels"] for p in parts))


if __name__ == "__main__":
    kinds = sys.argv[1:] or ["yard", "printer"]
    for k in kinds:
        print("==", k)
        build(k)