#!/usr/bin/env python3
"""阿基米德-7 聚变激光攻城车（欧洲风格·玻璃大炮型）→ 精灵切片 sprite-stacking rig（亮色铝蓝数码迷彩）。

一台像「移动天文台」的履带平台：低矮干净多面体隐身底盘（防破片 / 机枪级：薄复合装甲、模块化陶瓷块、
少量 APS 拦截弹 + 激光告警，管线全内藏、无外挂油桶）；后部扁平聚变舱（顶面液冷散热条纹 + 磁屏蔽格栅）；
中前部低矮多面体光学炮塔 + 可升降光电桅杆 + 正面巨大圆形光学窗口（发光浅青镜芯 + 可开合装甲百叶）；
作战时两侧巨型液冷散热翼板张开（翼尖朱红识别条 + 青色冷却流道 + 翼尖端灯，像张翼的精密机械鸟）。
涂装：亮色铝蓝 / 石板蓝低对比数码迷彩；标识小而克制（车首精锐菱形徽、侧裙白色模板字「A-7」、炮塔双侧菱形徽）。

车头朝 +x，y=CY(47.5)。画布 148×96×60。
零件（12）：hull · track_l/r · sprocket_front/rear_l/r · wing_l · wing_r ·
turret(z, 父 hull) · eo_mast(z, 父 turret) · optic(y, 父 turret)
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
sys.path.insert(0, str(HERE))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)
from tank_helpers import (  # noqa: E402
    exposed, paint_side, paint_front, paint_top, paint_side_region, digits_mask, track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_a7_rig"
W, L, H = 148, 96, 60
CY = 47.5

# ---------------- 亮色数码迷彩色板（与长矛-X 同款） ----------------
CB = (126, 148, 170)
CB_L = (156, 176, 196)
CB_D = (98, 116, 138)
CB_DD = (40, 50, 62)
CHAR = (70, 84, 100)
CHAR_L = (92, 106, 122)
CHAR_D = (52, 64, 78)
STEEL = (150, 158, 168)
STEEL_D = (100, 108, 120)
STEEL_L = (200, 208, 218)
COPPER = (178, 112, 64)
CYAN = (96, 214, 224)
CYAN_D = (60, 130, 140)
LENS = (168, 228, 250)
LENS_HOT = (232, 250, 255)
FACTION = (206, 66, 50)
FACTION_LO = (150, 46, 36)
RED_EM = (240, 72, 52)
WHITE_ST = (238, 240, 232)
GLASS_D = (26, 34, 42)
LAMP = (250, 238, 200)
DARK = (22, 26, 28)
RUBBER = (32, 34, 38)
TRACK_COL = dict(link=(58, 64, 74), rubber=RUBBER, rubber_hi=(66, 72, 82), steel_d=STEEL_D, steel_l=STEEL_L,
                 edge=(84, 92, 102), dark_wheel=(42, 48, 56), ring=(92, 100, 112), cap=(160, 66, 52),
                 MAT_MATTE=MAT_MATTE, MAT_SATIN=MAT_SATIN, MAT_CHROME=MAT_CHROME)

# 9×9 精锐菱形徽（菱形环 + 中心斜杠 7）
ELITE9_MASK = np.zeros((9, 9), dtype=bool)
for r in range(9):
    for c in range(9):
        d = abs(r - 4) + abs(c - 4)
        if 2 <= d <= 4:
            ELITE9_MASK[r, c] = True
for (r, c) in ((3, 5), (4, 4), (4, 5), (5, 4)):
    ELITE9_MASK[r, c] = True


def finish(v, wt=1.13, cs=0.83, ao=0.14, za=0.95):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    v.bevel_edges(1)
    return v


def digital_camo(v, seed=7, cell=2):
    """把暴露体素按 2×2 体素块替换为低对比铝蓝 / 石板蓝数码迷彩；不动发光体素。"""
    rng = np.random.RandomState(seed)
    pal = np.array([CB, CB_L, CB_D, CHAR, CHAR_D, CHAR_L], dtype=np.uint8)
    w = np.array([0.40, 0.15, 0.22, 0.13, 0.06, 0.04])
    cum = np.cumsum(w)
    gx, gy, gz = v.H // cell + 2, v.L // cell + 2, v.W // cell + 2   # nonzero 返回 (z, y, x) 序
    grid = rng.rand(gx, gy, gz)
    ex = exposed(v)
    zz, yy, xx = np.nonzero(ex)                      # 数组按 [z, y, x] 索引
    r = grid[zz // cell, yy // cell, xx // cell]
    idx = np.clip(np.searchsorted(cum, r), 0, len(pal) - 1)
    keep = ~v.emi[zz, yy, xx]
    v.rgb[zz[keep], yy[keep], xx[keep]] = pal[idx[keep]]
    return v


def top_z(v, y, x):
    zs = np.nonzero(v.occ[:, y, x])[0]
    return (int(zs[0]), int(zs[-1])) if len(zs) else None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. hull：低矮多面体履带底盘 + 全包覆侧裙 + 聚变舱 + APS + 前传感器
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # 车腹 z5..16 / 中层 z13..19 / 楔形上甲 z19..26 逐层前收 / 甲板 z27
    h.rrect_prism(6, 124, 13, 82, 5, 16, 3.0, CB_D, taper_bottom=2.0, bevel_z=1.0, material=MAT_MATTE)
    h.rrect_prism(4, 126, 12, 83, 13, 19, 2.5, CB, taper_top=1.2, bevel_z=0.8, material=MAT_SATIN)
    for z in range(19, 27):
        dz = z - 18
        xf = int(round(128 - dz * 2.6))
        y0 = 12 + dz // 2
        y1 = 83 - dz // 2
        h.box(4, xf, y0, y1, z, z, CB, material=MAT_SATIN)
    h.box(6, 106, 15, 80, 27, 27, CB_L, material=MAT_SATIN)

    # 全包覆 6 段斜切侧裙 + 锁扣 + 螺栓
    for i in range(6):
        xa = 8 + i * 20
        xb = xa + 17
        for (ya, yb) in ((2, 3), (92, 93)):
            col = CB_D if i % 2 else CB
            h.box(xa, xb, ya, yb, 8, 23, col, material=MAT_SATIN)
            for k in range(3):                                       # 斜切下角
                h.box(xa, xa + k, ya, yb, 8 + k, 8 + k, col, fill=False)
                h.box(xb - k, xb, ya, yb, 8 + k, 8 + k, col, fill=False)
            h.box(xa, xa + 1, ya, yb, 23, 23, col, fill=False)       # 斜切上角
            h.box(xb - 1, xb, ya, yb, 23, 23, col, fill=False)
            h.box(xa + 2, xb - 2, ya, yb, 23, 23, CB_L, material=MAT_SATIN)
            ylock = 1 if ya < 47 else 94
            h.box(xa, xa + 1, ylock, ylock, 13, 15, STEEL_D, material=MAT_SATIN)
            yv = ya if ya < 47 else yb
            for xx_ in (xa + 3, (xa + xb) // 2, xb - 3):
                h.rgb[21, yv, xx_] = STEEL_D

    # 车首近距传感器 + 青色发光点
    for yc in (28, 67):
        h.box(124, 128, yc - 3, yc + 3, 16, 21, CHAR, material=MAT_SATIN)
        h.box(128, 129, yc - 1, yc + 1, 18, 20, CYAN, emissive=True, material=MAT_GLASS)
    # 车尾 APS 拦截弹箱 ×2（带弹管口）
    for (ya, yb) in ((19, 35), (60, 76)):
        h.rrect_prism(2, 12, ya, yb, 13, 23, 1.5, CHAR_D, material=MAT_SATIN)
        for yy_ in range(ya + 3, yb - 1, 4):
            for zz_ in (16, 20):
                h.box(1, 2, yy_, yy_ + 1, zz_, zz_ + 1, DARK, material=MAT_MATTE)
    # 后甲板无人机数据链接口（青色点）
    h.box(4, 9, 38, 57, 27, 29, CHAR, material=MAT_SATIN)
    for yy_ in (41, 52):
        h.box(6, 8, yy_, yy_ + 2, 29, 29, CYAN, emissive=True, material=MAT_GLASS)
    # 后部扁平聚变舱 x10..44, y22..73, z27..33
    h.rrect_prism(10, 44, 22,73, 27, 33, 2.2, CB_D, taper_top=1.2, bevel_z=0.6, material=MAT_SATIN)
    for yy_ in range(25, 72, 3):                                       # 顶面液冷散热条纹
        h.box(12, 42, yy_, yy_, 33, 33, CYAN_D if (yy_ // 3) % 3 == 0 else STEEL_D, material=MAT_SATIN)
    h.box(14, 40, 50, 70, 34, 34, CHAR_D, material=MAT_SATIN)          # 磁屏蔽格栅
    for yy_ in range(50, 71, 3):
        h.box(14, 40, yy_, yy_, 34, 34, STEEL_D, material=MAT_SATIN)
    for side_ys in ((21, 22), (73, 74)):
        for xc in (16, 38):
            h.cyl_y(xc, 30, 1.6, side_ys[0], side_ys[1], STEEL_D, material=MAT_SATIN)
    # 翼板肩部支座（左右各 3 组）
    for xh in (30, 46, 62):
        for (ya, yb) in ((76, 82), (13, 19)):
            h.box(xh - 2, xh + 2, ya, yb, 27, 31, CHAR_D, material=MAT_SATIN)
            h.rgb[31, (ya + yb) // 2, xh] = STEEL_D

    # ---- 数码迷彩（施加于全部车体表面）----
    digital_camo(h, seed=7, cell=2)
    # ---- 漆面标识 ----
    paint_front(h, int(CY) - 14, 13, np.ones((2, 28), dtype=bool), FACTION, mat=MAT_MATTE)   # 首下红条
    for side in ("l", "r"):
        paint_side_region(h, side, 12, 42, 29, 30, FACTION, mat=MAT_MATTE)                  # 聚变舱细红带
        paint_side_region(h, side, 30, 45, 10, 20, CHAR_D, mat=MAT_MATTE)   # 深色名牌底板
        paint_side(h, side, 31, 12, digits_mask("A-7", scale=1, gap=0), WHITE_ST, mat=MAT_MATTE)
    paint_top(h, 90, int(CY) - 4, ELITE9_MASK, FACTION, mat=MAT_MATTE)                      # 车首精锐菱形徽
    finish(h)
    parts.append(export_part(h, OUT, "hull", pivot=(66.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 履带 ×2 + 主动/诱导轮 ×4
    # =====================================================================
    spk = {
        "sprocket_front_l": (124.0, 4, 13), "sprocket_rear_l": (12.0, 4, 13),
        "sprocket_front_r": (124.0, 82, 91), "sprocket_rear_r": (12.0, 82, 91),
    }
    for nm, (y0, y1) in (("track_l", (4, 13)), ("track_r", (82, 91))):
        tv = track_vol(W, L, H, y0, y1, x0=6, x1=130, zc=6.0, r_out=5.6, r_in=3.8,
                       wheels=(22.0, 36.0, 50.0, 64.0, 78.0, 92.0, 106.0, 116.0), wheel_r=3.0, colors=TRACK_COL)
        parts.append(export_part(tv, OUT, nm, pivot=(68.0, (y0 + y1) / 2.0, 6.0), axis=None))
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=6.0, r_tip=4.4, r_root=3.2, colors=TRACK_COL, n_teeth=8)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, 6.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # C. 液冷散热翼板 ×2（wing_r 造型后沿 y 镜像得 wing_l）
    # =====================================================================
    wr = VoxelVolume(W, L, H)
    for y in range(68, 95):
        t = (y - 68) / 26.0
        le = int(round(24 + 46 * t))
        for x in range(le, 96):
            if x <= le + 1 or x >= 94:
                z0, z1 = 32, 33
            elif t > 0.85:
                z0, z1 = 32, 33
            else:
                z0, z1 = 31, 34
            wr.box(x, x, y, y, z0, z1, CB, material=MAT_SATIN)
    # 铰链耳 + 铰链轴
    for xh in (30, 46, 62):
        wr.box(xh - 1, xh + 1, 68, 72, 31, 34, STEEL_D, material=MAT_SATIN)
        wr.cyl_x(69.0, 32.5, 1.5, xh - 1, xh + 1, STEEL_D, material=MAT_SATIN)
    digital_camo(wr, seed=21, cell=2)
    # 顶面冷却流道（青色 / 钢交替 + 卡箍），重画以盖过迷彩
    for dy in (5, 9, 13, 17, 21, 24):
        y = 68 + dy
        t = (y - 68) / 26.0
        le = int(round(24 + 46 * t)) + 3
        c = CYAN_D if (dy // 4) % 2 else STEEL
        for x in range(le, 94):
            zz = top_z(wr, y, x)
            if zz is None:
                continue
            wr.rgb[zz[1], y, x] = c
            if x % 9 == 0:
                wr.rgb[zz[1], y, x] = STEEL_D
    # 翼尖朱红识别条（y 90..91）+ 青色端灯（y 92..93）
    for y in (90, 91):
        for x in range(60, 96):
            zz = top_z(wr, y, x)
            if zz is None:
                continue
            wr.rgb[zz[1], y, x] = FACTION
            wr.rgb[zz[0], y, x] = FACTION
    for y in (92, 93):
        t = (y - 68) / 26.0
        le = int(round(24 + 46 * t))
        for x in (le + 3, le + 4):
            zz = top_z(wr, y, x)
            if zz is None:
                continue
            wr.rgb[zz[1], y, x] = CYAN
            wr.emi[zz[1], y, x] = True
            wr.mat[zz[1], y, x] = MAT_GLASS
    finish(wr, wt=1.14, cs=0.84)
    wl = VoxelVolume(W, L, H)
    wl.occ = wr.occ[:, ::-1, :].copy()
    wl.rgb = wr.rgb[:, ::-1, :].copy()
    wl.emi = wr.emi[:, ::-1, :].copy()
    wl.mat = wr.mat[:, ::-1, :].copy()
    parts.append(export_part(wl, OUT, "wing_l", parent="hull", axis="x", limits=(-78.0, 6.0),
                             initial_angle=-16.0, pivot=(58.0, 27.0, 32.5)))
    parts.append(export_part(wr, OUT, "wing_r", parent="hull", axis="x", limits=(-6.0, 78.0),
                             initial_angle=16.0, pivot=(58.0, 68.0, 32.5)))

    # =====================================================================
    # D. turret：低矮多面体炮塔（超导储能环 / 相控阵雷达 / 激光增益箱 / 告警穹顶）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(58, 104, 30, 65, 27, 35, 3.0, CB, taper_top=2.2, bevel_z=0.8, material=MAT_SATIN)
    t.rrect_prism(64, 98, 33, 62, 35, 37, 2.2, CB_D, taper_top=1.2, material=MAT_SATIN)
    digital_camo(t, seed=33, cell=2)
    # 炮塔两侧：冷却剂接口 + 电容检修盖（嵌在 y 28..30 / 65..67）
    for (y0, y1) in ((28, 30), (65, 67)):
        yv = y0 if y0 < 47 else y1
        t.cyl_y(66, 30.5, 2.0, y0, y1, STEEL_D, material=MAT_SATIN)
        t.cyl_y(66, 30.5, 1.2, y0, y1, STEEL_L, material=MAT_CHROME)
        t.cyl_y(72, 30.5, 1.4, y0, y1, STEEL_D, material=MAT_SATIN)
        t.box(78, 92, y0, y1, 28, 33, CB_D, material=MAT_SATIN)
        for xx_ in (79, 85, 91):
            t.rgb[32, yv, xx_] = STEEL_D
            t.rgb[29, yv, xx_] = STEEL_D
    # 后部超导储能环 2 组（横置线圈筒 + 铜环 + 青色发光端面）+ 中央激光增益箱
    for sgn in (-1, 1):
        cyr = CY + sgn * 9.0
        t.cyl_x(cyr, 36.2, 3.0, 59, 72, STEEL_D, material=MAT_SATIN)
        for xc in (61, 65, 69):
            t.cyl_x(cyr, 36.2, 3.25, xc, xc, COPPER, material=MAT_SATIN)
        t.cyl_x(cyr, 36.2, 1.5, 58, 58, CYAN, emissive=True, material=MAT_GLASS)
    t.box(60, 72, int(CY) - 4, int(CY) + 4, 35, 38, CHAR, material=MAT_SATIN)
    for xc in range(61, 72, 2):
        t.box(xc, xc, int(CY) - 4, int(CY) + 4, 38, 38, STEEL_D, material=MAT_SATIN)
    # 顶部相控阵雷达面板（阵元点阵）
    t.box(74, 83, 35, 60, 35, 37, CHAR_D, material=MAT_SATIN)
    for yy_ in range(36, 60, 2):
        for xx_ in range(75, 83, 2):
            if (yy_ // 2 + xx_) % 4 == 0:
                t.rgb[37, yy_, xx_] = CYAN_D
            else:
                t.rgb[37, yy_, xx_] = STEEL_L
    # 激光告警穹顶 ×4
    for (xd, yd) in ((62, 32), (62, 63), (85, 32), (85, 63)):
        t.cyl_z(xd, yd, 1.5, 35, 36, STEEL_D, material=MAT_SATIN)
        t.rgb[36, yd, xd] = GLASS_D
    # 卫通平板 + 刀形天线 ×2
    t.box(61, 72, 53, 62, 35, 36, CB_L, material=MAT_SATIN)
    t.box(62, 71, 54, 61, 36, 36, CYAN_D, material=MAT_SATIN)
    t.tube((82, 34, 37), (80, 33, 46), 0.55, STEEL_D, material=MAT_CHROME)
    t.tube((82, 61, 37), (80, 62, 44), 0.55, STEEL_D, material=MAT_CHROME)
    finish(t)
    for side in ("l", "r"):
        paint_side(t, side, 82, 27, ELITE9_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=5)
    parts.append(export_part(t, OUT, "turret", pivot=(82.0, CY, 27.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. eo_mast：升降式光电桅杆（底座 + 杆 + 玻璃球 + 青色前窗 + 顶盖）
    # =====================================================================
    em = VoxelVolume(W, L, H)
    em.cyl_z(86, CY, 2.8, 35, 37, CB_D, material=MAT_SATIN)
    em.cyl_z(86, CY, 1.3, 37, 43, STEEL_D, material=MAT_SATIN)
    em.cyl_z(86, CY, 2.5, 43, 45, GLASS_D, material=MAT_GLASS)
    em.box(88, 88, int(CY) - 1, int(CY) + 1, 43, 44, CYAN, emissive=True, material=MAT_GLASS)
    em.cyl_z(86, CY, 2.0, 45, 46, STEEL_D, material=MAT_SATIN)
    em.cyl_z(86, CY, 1.6, 46, 47, CB_D, material=MAT_SATIN)
    finish(em)
    parts.append(export_part(em, OUT, "eo_mast", parent="turret", axis="z", limits=(-160.0, 160.0),
                             pivot=(86.0, CY, 35.0)))

    # =====================================================================
    # F. optic：巨大光学炮塔（发光镜芯 + 可开合装甲百叶 + 指向环 + 侧散热肋）
    # =====================================================================
    o = VoxelVolume(W, L, H)
    o.rrect_prism(96, 112, 30, 65, 32, 49, 3.0, CB, taper_top=2.5, bevel_z=1.0, material=MAT_SATIN)
    o.rrect_prism(112, 116, 32, 63, 33, 48, 3.0, CB_D, taper_top=1.5, material=MAT_SATIN)
    digital_camo(o, seed=41, cell=2)
    # 正面巨大圆形光学窗口：金属镜框环 + 发光浅青镜芯 + 高亮内核
    o.cyl_x(CY, 40.6, 8.4, 114, 116, STEEL_D, r_in=7.0, material=MAT_SATIN)
    o.cyl_x(CY, 40.6, 7.0, 112, 117, LENS, emissive=True, material=MAT_GLASS)
    o.cyl_x(CY, 40.6, 3.6, 114, 117, LENS_HOT, emissive=True, material=MAT_GLASS)
    # 上下收拢的装甲百叶 z 45..46 / 34..35 + 铰链
    o.box(112, 117, 32, 63, 45, 46, CB_D, material=MAT_SATIN)
    o.box(112, 117, 32, 63, 34, 35, CB_D, material=MAT_SATIN)
    o.box(112, 117, 32, 63, 46, 46, CB_L, material=MAT_SATIN)
    for yy_ in (36, 59):
        o.cyl_y(113, 45.5, 1.3, yy_ - 1, yy_ + 1, STEEL_D, material=MAT_SATIN)
        o.cyl_y(113, 34.5, 1.3, yy_ - 1, yy_ + 1, STEEL_D, material=MAT_SATIN)
    # 顶部：指向环 + 测距 / 气象传感器
    o.rrect_prism(98, 110, 34, 61, 49, 50, 2.0, CB_L, taper_top=0.8, material=MAT_SATIN)
    o.cyl_z(101, CY, 6.6, 49, 51, STEEL_D, r_in=5.4, material=MAT_SATIN)
    o.cyl_z(101, CY, 4.4, 49, 50, CB, material=MAT_SATIN)
    o.cyl_z(103, CY - 10.0, 1.8, 50, 52, STEEL_D, material=MAT_SATIN)
    o.rgb[52, int(CY) - 10, 103] = CYAN
    o.emi[52, int(CY) - 10, 103] = True
    o.mat[52, int(CY) - 10, 103] = MAT_GLASS
    o.box(100, 108, int(CY) + 5, int(CY) + 9, 50, 51, STEEL_D, material=MAT_SATIN)
    for yy_ in range(int(CY) + 5, int(CY) + 10):
        o.rgb[51, yy_, 104] = CHAR_D
    # 侧面散热肋 + 冷却快换接口（y 27..30 / 65..68）
    for (y0, y1, yport0, yport1, ydot) in ((27, 30, 25, 30, 25), (65, 68, 65, 70, 70)):
        o.box(100, 111, y0, y1, 36, 45, STEEL_D, material=MAT_SATIN)
        for zz_ in range(37, 45, 2):
            o.box(100, 111, y0, y1, zz_, zz_, STEEL_L, material=MAT_SATIN)
        o.cyl_y(105, 40.5, 2.2, yport0, yport1, STEEL_L, material=MAT_CHROME)
        o.cyl_y(105, 40.5, 1.1, ydot, ydot, CYAN_D, material=MAT_GLASS)
    finish(o, wt=1.12, cs=0.84)
    parts.append(export_part(o, OUT, "optic", parent="turret", axis="y", limits=(-20.0, 32.0),
                             pivot=(100.0, CY, 40.5)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank a7 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()