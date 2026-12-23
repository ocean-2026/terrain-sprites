#!/usr/bin/env python3
"""独立载具单位 · 六轮重型装甲运输车（放大版）→ 精灵切片 sprite-stacking rig。

相比基地版（64×28×36，车长 64 体素）整体放大到 96×42×54（车长 96 体素，1.5×），并补足细节：
加高驾驶室 + 倾斜前脸 + 车顶设备箱/天线 + 行李架，货柜加长（44 体素）带 5 道加强筋、侧面灯带与把手，
三桥六轮（半径 8.5，宽 6），每只车轮是独立零件（axis=y，可绕车轴旋转滚动），胎纹 7 组、轮毂 4 辐 + 青色轴心灯。
车头朝 +x（rig 空间），左右关于 y=20 镜像。
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "vehicle_unit_rig"
W, L, H = 96, 42, 54
CY = 20

DARK = (26, 32, 40)
GRAPH = (43, 49, 56)
STEEL_D = (74, 86, 100)
STEEL = (110, 122, 136)
STEEL_L = (150, 159, 168)
ALLOY = (201, 208, 212)
SEAM = (22, 27, 34)
CYAN = (79, 216, 232)
AMBER = (232, 163, 58)
HAZ_Y = (230, 168, 46)
HAZ_K = (28, 30, 34)
GLASS = (46, 86, 110)
RUBBER = (24, 27, 33)
RUBBER_HI = (52, 58, 68)
TREAD_HI = (96, 104, 116)


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    return m & occ


def hazard(vol, x0, x1, y0=None, y1=None, z0=None, z1=None, period=4):
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]
    band = (xx >= x0) & (xx <= x1)
    if y0 is not None:
        band &= (yy >= y0) & (yy <= y1)
    if z0 is not None:
        band &= (zz >= z0) & (zz <= z1)
    ex = exposed(vol)
    stripe = (((xx + yy + zz) // 2) % (period // 2)) == 0
    m = band & ex
    vol.rgb[m & stripe] = HAZ_Y
    vol.rgb[m & ~stripe] = HAZ_K
    vol.emi[m] = False
    vol.mat[m] = MAT_SATIN


def wheel_vol(cx, cz, r, y0, y1, w=W, l=L, h=H):
    """沿 y 轴的车轮：胎纹（随转角变化）+ 外侧轮毂合金辐条 + 青色轴心灯。"""
    v = VoxelVolume(w, l, h)
    zz, yy, xx = np.mgrid[0:h, 0:l, 0:w]
    dx = xx - cx
    dz = zz - cz
    dist = np.hypot(dx, dz)
    theta = np.arctan2(dz, dx)
    cyl = (dist <= r + 0.2) & (yy >= y0) & (yy <= y1)
    tread = cyl & (dist > r - 2.0)
    groove = np.cos(theta * 7.0) > 0.15
    v.occ[tread] = True
    v.rgb[tread & groove] = TREAD_HI
    v.rgb[tread & ~groove] = RUBBER
    v.mat[tread] = MAT_MATTE
    inner = cyl & ~tread
    outer_face = inner & ((yy == y0) | (yy == y1))
    core = inner & ~outer_face
    v.occ[core] = True
    v.rgb[core] = (32, 35, 42)
    v.mat[core] = MAT_MATTE
    v.occ[outer_face] = True
    v.rgb[outer_face] = STEEL_D
    v.mat[outer_face] = MAT_SATIN
    hub = outer_face & (dist <= r * 0.60)
    spoke = hub & (np.cos(theta * 4.0 + 0.35) > 0.05)
    v.rgb[hub] = STEEL_D
    v.rgb[hub & spoke] = ALLOY
    v.mat[hub] = MAT_CHROME
    ring = outer_face & (dist > r * 0.60) & (dist <= r * 0.68)
    v.rgb[ring] = GRAPH
    v.rgb[hub & (dist < r * 0.30) & (dist > r * 0.20)] = STEEL_L
    v.mat[hub] = MAT_CHROME
    cap = outer_face & (dist <= 2.0)
    v.rgb[cap] = CYAN
    v.emi[cap] = True
    v.mat[cap] = MAT_MATTE
    # 胎肩高光小点
    lug = tread & (dist > r - 0.9) & (np.cos(theta * 7.0) > 0.55)
    v.rgb[lug] = RUBBER_HI
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = VoxelVolume(W, L, H)
    # ---------- 底盘 ----------
    b.box(12, 87, 13, 27, 12, 15, GRAPH, material=MAT_SATIN)          # 大梁
    b.box(16, 82, 14, 26, 10, 11, DARK, material=MAT_MATTE)           # 腹部护板
    b.box(13, 87, 13, 13, 15, 15, STEEL_D, material=MAT_SATIN)        # 大梁侧沿亮线
    b.box(13, 87, 27, 27, 15, 15, STEEL_D, material=MAT_SATIN)

    # ---------- 后部装甲货柜 x 12..56 ----------
    b.box(12, 56, 8, 32, 16, 38, STEEL, material=MAT_SATIN)
    b.box(12, 56, 9, 31, 39, 39, STEEL_L, material=MAT_SATIN)         # 顶板
    b.box(12, 56, 8, 8, 38, 38, STEEL_D, material=MAT_SATIN)          # 顶沿暗边
    b.box(12, 56, 32, 32, 38, 38, STEEL_D, material=MAT_SATIN)
    for xs in (20, 28, 36, 44, 52):                                   # 顶面加强筋
        b.box(xs, xs + 1, 9, 31, 40, 40, STEEL_D, material=MAT_SATIN)
    for xs in (21, 30, 39, 48):                                       # 侧面竖缝
        b.box(xs, xs, 8, 8, 17, 37, SEAM, material=MAT_MATTE)
        b.box(xs, xs, 32, 32, 17, 37, SEAM, material=MAT_MATTE)
    # 侧面青色灯带（上下压条 + 灯带）
    b.box(15, 53, 8, 8, 26, 26, GRAPH, material=MAT_SATIN)
    b.box(15, 53, 8, 8, 30, 30, GRAPH, material=MAT_SATIN)
    b.box(16, 52, 8, 8, 27, 29, CYAN, emissive=True, material=MAT_MATTE)
    b.box(15, 53, 32, 32, 26, 26, GRAPH, material=MAT_SATIN)
    b.box(15, 53, 32, 32, 30, 30, GRAPH, material=MAT_SATIN)
    b.box(16, 52, 32, 32, 27, 29, CYAN, emissive=True, material=MAT_MATTE)
    # 侧腰线
    b.box(13, 55, 8, 8, 21, 21, STEEL_D, material=MAT_SATIN)
    b.box(13, 55, 32, 32, 21, 21, STEEL_D, material=MAT_SATIN)
    # 尾门框 + 尾门把手
    b.box(12, 15, 9, 31, 17, 37, GRAPH, material=MAT_SATIN)
    b.box(15, 15, 12, 28, 20, 34, STEEL_D, material=MAT_SATIN)
    b.box(15, 15, 17, 23, 26, 27, ALLOY, material=MAT_CHROME)          # 尾门把手
    b.box(15, 15, 12, 13, 28, 30, AMBER, emissive=True, material=MAT_MATTE)   # 尾门指示灯
    b.box(15, 15, 27, 28, 28, 30, AMBER, emissive=True, material=MAT_MATTE)
    # 货柜前加强箍 + 顶部后段通风格栅
    b.box(46, 48, 8, 32, 16, 39, STEEL_D, material=MAT_SATIN)
    for ys in (12, 16, 20, 24, 28):
        b.box(51, 54, ys, ys + 1, 40, 41, GRAPH, material=MAT_SATIN)
    # 顶部尾部设备箱
    b.box(14, 21, 11, 20, 40, 42, STEEL_D, material=MAT_SATIN)
    b.box(15, 20, 12, 19, 43, 43, GRAPH, material=MAT_SATIN)
    b.box(16, 19, 14, 17, 43, 43, CYAN, emissive=True, material=MAT_MATTE)
    # 货柜侧抓杆
    b.box(49, 53, 8, 8, 33, 34, ALLOY, material=MAT_CHROME)
    b.box(49, 53, 32, 32, 33, 34, ALLOY, material=MAT_CHROME)

    # ---------- 驾驶室 x 57..84 ----------
    b.box(57, 84, 9, 31, 14, 33, STEEL, material=MAT_SATIN)
    b.box(57, 59, 9, 31, 14, 33, GRAPH, material=MAT_SATIN)           # 驾驶室后壁暗框
    b.box(62, 83, 10, 30, 34, 34, STEEL_L, material=MAT_SATIN)        # 车顶亮板
    b.box(62, 63, 10, 30, 34, 34, STEEL_D, material=MAT_SATIN)
    b.box(82, 83, 10, 30, 34, 34, STEEL_D, material=MAT_SATIN)
    # 前挡风玻璃（x=84 前脸 z 24..33）+ 上沿 / A 柱
    b.box(84, 85, 10, 30, 24, 33, GRAPH, material=MAT_GLASS)
    b.box(85, 85, 11, 29, 25, 32, GLASS, material=MAT_GLASS)
    b.box(85, 85, 11, 12, 24, 33, STEEL_D, material=MAT_SATIN)        # 左 A 柱
    b.box(85, 85, 28, 29, 24, 33, STEEL_D, material=MAT_SATIN)        # 右 A 柱
    b.box(85, 85, 13, 27, 28, 28, STEEL_D, material=MAT_SATIN)        # 挡风中横梁
    # 侧窗（左右两侧 y=9 / y=31）
    for ys in (9, 31):
        b.box(63, 78, ys, ys, 24, 32, GLASS, material=MAT_GLASS)
        b.box(63, 64, ys, ys, 24, 32, SEAM, material=MAT_MATTE)
        b.box(77, 78, ys, ys, 24, 32, SEAM, material=MAT_MATTE)
        b.box(69, 70, ys, ys, 24, 32, STEEL_D, material=MAT_SATIN)    # 侧窗中柱
    # 车门缝 + 门把手 + 侧板
    for ys in (9, 31):
        b.box(61, 61, ys, ys, 15, 33, SEAM, material=MAT_MATTE)
        b.box(65, 68, ys, ys, 20, 21, ALLOY, material=MAT_CHROME)
        b.box(60, 83, ys, ys, 16, 17, STEEL_D, material=MAT_SATIN)    # 侧腰线
        b.box(60, 83, ys, ys, 22, 23, CYAN, emissive=True, material=MAT_MATTE)  # 侧裙青色示廓灯（细）
    # 车顶琥珀灯条（4 段）
    for xs in (65, 70, 75, 80):
        b.box(xs, xs + 3, 17, 23, 35, 35, AMBER, emissive=True, material=MAT_MATTE)
    # 车顶行李架（行李杆 + 设备箱）+ 天线
    b.box(66, 79, 12, 13, 35, 36, GRAPH, material=MAT_SATIN)
    b.box(66, 79, 27, 28, 35, 36, GRAPH, material=MAT_SATIN)
    b.box(67, 73, 14, 26, 35, 37, STEEL_D, material=MAT_SATIN)        # 行李设备箱
    b.box(68, 72, 15, 25, 38, 38, STEEL, material=MAT_SATIN)
    b.box(69, 71, 17, 23, 38, 38, STEEL_D, material=MAT_SATIN)
    b.box(75, 79, 15, 25, 35, 36, STEEL, material=MAT_SATIN)          # 第二件行李
    b.box(75, 79, 15, 25, 37, 37, STEEL_L, material=MAT_SATIN)
    b.box(81, 82, 12, 12, 35, 44, GRAPH, material=MAT_SATIN)          # 天线杆
    b.box(81, 82, 12, 12, 45, 46, AMBER, emissive=True, material=MAT_MATTE)
    b.box(81, 82, 28, 28, 35, 40, GRAPH, material=MAT_SATIN)
    # 前脸：保险杠 + 格栅 + 青色前灯 + 雾灯
    b.box(85, 88, 9, 31, 12, 16, GRAPH, material=MAT_SATIN)
    b.box(85, 85, 15, 25, 18, 23, SEAM, material=MAT_MATTE)           # 格栅
    for zs in (18, 20, 22):
        b.box(85, 85, 16, 24, zs + 1, zs + 1, GRAPH, material=MAT_MATTE)
    b.box(85, 86, 10, 14, 18, 21, CYAN, emissive=True, material=MAT_MATTE)    # 左前灯
    b.box(85, 86, 26, 30, 18, 21, CYAN, emissive=True, material=MAT_MATTE)    # 右前灯
    b.box(85, 86, 12, 13, 14, 15, AMBER, emissive=True, material=MAT_MATTE)   # 雾灯
    b.box(85, 86, 27, 28, 14, 15, AMBER, emissive=True, material=MAT_MATTE)
    b.box(84, 84, 11, 29, 34, 35, STEEL_D, material=MAT_SATIN)        # 车顶前遮阳沿
    # 尾灯
    b.box(11, 12, 9, 12, 22, 25, AMBER, emissive=True, material=MAT_MATTE)
    b.box(11, 12, 28, 31, 22, 25, AMBER, emissive=True, material=MAT_MATTE)
    # 轮眉（翼子板）
    axles = {"front": 70.0, "mid": 47.0, "rear": 24.0}
    for ax in axles.values():
        b.box(ax - 11, ax + 11, 4, 9, 17, 19, STEEL_D, material=MAT_SATIN)
        b.box(ax - 11, ax + 11, 31, 36, 17, 19, STEEL_D, material=MAT_SATIN)
        b.box(ax - 9, ax + 9, 4, 9, 20, 20, STEEL, material=MAT_SATIN)
        b.box(ax - 9, ax + 9, 31, 36, 20, 20, STEEL, material=MAT_SATIN)
        # 挡泥板
        b.box(ax - 13, ax - 12, 4, 9, 8, 20, DARK, material=MAT_MATTE)
        b.box(ax - 13, ax - 12, 31, 36, 8, 20, DARK, material=MAT_MATTE)
    # 侧裙（轴间踏板）
    for y0, y1 in ((11, 12), (28, 29)):
        b.box(33, 39, y0, y1, 11, 15, GRAPH, material=MAT_SATIN)
        b.box(56, 62, y0, y1, 11, 15, GRAPH, material=MAT_SATIN)
    # 黄黑警示条：前保险杠、尾部底边、货柜尾框
    hazard(b, 86, 88, 9, 31, 12, 14)
    hazard(b, 12, 14, 8, 32, 16, 17)
    hazard(b, 12, 15, 8, 8, 18, 37)
    hazard(b, 12, 15, 32, 32, 18, 37)

    b.compute_cavity_ao(0.14)
    b.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.94)
    b.bevel_edges(1)

    # ---------- 六轮 ----------
    R = 8.5
    sides = {"l": (5, 10), "r": (30, 35)}   # 各 6 格宽，中心 7.5 / 32.5（关于 20 对称）
    parts = [export_part(b, OUT, "body", pivot=(48.0, float(CY), 0.0), axis=None)]
    for an, ax in axles.items():
        for sn, (y0, y1) in sides.items():
            wv = wheel_vol(ax, R, R, y0, y1)
            yc = (y0 + y1) / 2.0
            meta = export_part(wv, OUT, f"wheel_{an}_{sn}", pivot=(ax, yc, R), axis="y", limits=(-180.0, 180.0))
            parts.append(meta)
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("vehicle unit rig:", rig)
    for p in parts:
        print("  %-14s off %s size %s pivot %s vox %d" % (p["name"], p["offset"], (p["w"], p["l"], p["h"]), p["pivot"], p["voxels"]))


if __name__ == "__main__":
    main()