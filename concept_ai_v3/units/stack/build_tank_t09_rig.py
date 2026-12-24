#!/usr/bin/env python3
"""09 式聚变电磁攻城自行炮「铁砧」（东亚风格·玻璃大炮型）→ 精灵切片 sprite-stacking rig。

「一门被装上履带的标准化自行攻城炮」：方正低矮车体 + 前部扁平焊接驾驶/控制舱 + 后部大型低矮炮架，
超长矩形双轨电磁攻城炮管向前伸出（x 88..258，接近车体两倍长），炮架内集成超导储能环与加厚电容机柜；
后部集装箱式聚变动力舱（顶面扁平散热格栅、侧面快换接口 / 检修盖 / 吊装环）；车体中部外露电容箱与冷却管；
常规双履带 + 分段侧裙（工具箱 / 备用履带板 / 标准接口）；炮架正面薄防盾；车尾大型液压驻锄。
东亚量产工业件：亮色浅灰绿 + 白色模板字「09」；朱红 FACTION 只做阵营标记（车首识别条、集装箱红带、
炮塔星徽、炮管两道环带、侧裙前段小红块）。

车头朝 +x，左右关于 y=CY(37.5) 镜像，画布 260×76×54。
零件（12）：hull · power_module · track_l/r · sprocket_front/rear_l/r · turret(z) ·
gun(y, 父 turret) · aa_mount(z, 父 turret) · aa_barrel(y, 父 aa_mount)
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
    hazard, paint_side, paint_front, paint_top, paint_side_region, digits_mask, STAR7_MASK,
    track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_t09_rig"
W, L, H = 260, 76, 54
CY = 37.5

G = (122, 134, 118)
G_L = (152, 162, 146)
G_D = (92, 102, 88)
G_DD = (62, 70, 60)
MOD = (134, 146, 130)
MOD_D = (100, 110, 96)
MOD_DD = (74, 82, 72)
STEEL = (150, 156, 150)
STEEL_D = (98, 104, 100)
STEEL_L = (198, 202, 196)
COPPER = (172, 106, 60)
WHITE_ST = (238, 240, 232)
FACTION = (206, 66, 50)
FACTION_LO = (150, 46, 36)
RED_EM = (240, 72, 52)
AMBER = (230, 170, 54)
AMBER_EM = (244, 178, 58)
CYAN_D = (60, 130, 140)
LAMP = (250, 236, 196)
GLASS_D = (26, 34, 40)
DARK = (22, 26, 28)
TRACK_COL = dict(link=(56, 60, 66), rubber=(30, 32, 36), rubber_hi=(62, 66, 72), steel_d=STEEL_D, steel_l=STEEL_L,
                 edge=(82, 88, 90), dark_wheel=(42, 46, 50), ring=(92, 98, 100), cap=(158, 64, 52),
                 MAT_MATTE=MAT_MATTE, MAT_SATIN=MAT_SATIN, MAT_CHROME=MAT_CHROME)


def finish(v):
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    v.bevel_edges(1)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. hull：方正低矮车体 + 焊接驾驶舱 + 分段侧裙 + 车尾驻锄 + 外露冷却管
    # =====================================================================
    h = VoxelVolume(W, L, H)
    h.rrect_prism(2, 126, 16, 59, 8, 19, 2.5, G_D, taper_bottom=1.2, material=MAT_MATTE)
    h.rrect_prism(2, 127, 14, 61, 18, 26, 2.0, G, taper_top=0.6, material=MAT_SATIN)
    h.box(4, 125, 16, 59, 26, 26, G, material=MAT_SATIN)
    for xc in range(8, 126, 14):                                  # 顶甲板检修盖缝
        h.rgb[26, 17:59, xc] = G_D
    for (ya, yb) in ((1, 14), (61, 74)):                          # 挡泥板
        h.box(6, 130, ya, yb, 18, 20, G_D, material=MAT_SATIN)
        h.box(128, 130, ya, yb, 12, 20, G_DD, material=MAT_MATTE)
    segs = [(12, 25), (27, 40), (42, 55), (57, 70), (72, 85), (87, 100), (102, 115)]
    for si, (xa, xb) in enumerate(segs):                          # 分段侧裙
        for side, ys in (("l", (0, 1)), ("r", (73, 74))):
            h.box(xa, xb, ys[0], ys[1], 10, 21, G if si % 2 == 0 else G_D, material=MAT_SATIN)
            h.box(xa, xb, ys[0], ys[1], 21, 21, G_L, material=MAT_SATIN)
            for xx_ in (xa + 1, xb - 1):
                h.rgb[19, ys[1] if side == "l" else ys[0], xx_] = STEEL_D
            if si in (2, 5):                                       # 外挂工具箱
                yface = 0 if side == "l" else 75
                h.box(xa + 3, xb - 3, ys[0], ys[1], 12, 18, G_D, material=MAT_SATIN)
                h.box(xa + 3, xb - 3, yface, yface, 12, 18, G_D, material=MAT_SATIN)
                h.rgb[16, yface, xa + 5] = STEEL_L
                h.rgb[16, yface, xb - 5] = STEEL_L
    for side in ("l", "r"):
        paint_side_region(h, side, 13, 16, 11, 20, FACTION, mat=MAT_MATTE)
    for zz_ in range(20, 26):                                      # 车首下装甲（倾斜）
        xx_ = 128 + (zz_ - 20) // 2
        h.box(126, xx_, 18, 57, zz_, zz_, G_D if zz_ == 20 else G, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 拖曳钩 + 前照灯
        h.box(132, 135, int(CY + sgn * 12), int(CY + sgn * 12) + 1, 15, 17, STEEL_D, material=MAT_SATIN)
        h.box(128, 130, int(CY + sgn * 17), int(CY + sgn * 17) + 2, 22, 24, G_DD, material=MAT_SATIN)
        h.box(130, 131, int(CY + sgn * 16), int(CY + sgn * 16) + 1, 23, 24, LAMP, emissive=True, material=MAT_GLASS)
    paint_front(h, int(CY) - 18, 22, np.ones((2, 36), dtype=bool), FACTION, mat=MAT_MATTE)
    for sgn in (-1, 1):                                            # 尾灯
        h.box(1, 2, int(CY + sgn * 17), int(CY + sgn * 17) + 1, 22, 23, RED_EM, emissive=True, material=MAT_GLASS)

    # --- 前部扁平焊接驾驶/控制舱 x 90..127, z 26..37 ---
    h.rrect_prism(90, 127, 16, 59, 26, 36, 2.2, G, taper_top=1.2, bevel_z=0.8)
    h.rrect_prism(92, 125, 18, 57, 36, 37, 1.8, G_L, taper_top=0.6)
    h.box(102, 112, int(CY) - 6, int(CY) + 6, 37, 38, G_D, material=MAT_SATIN)     # 舱盖
    h.box(110, 113, int(CY) - 4, int(CY) + 4, 37, 38, GLASS_D, material=MAT_GLASS)
    h.box(116, 116, int(CY) - 3, int(CY) + 3, 37, 37, GLASS_D, material=MAT_GLASS)
    for sgn in (-1, 1):
        for xh in (94, 118):
            h.box(xh, xh + 1, int(CY + sgn * 19), int(CY + sgn * 19), 37, 39, STEEL_D, material=MAT_SATIN)
        h.tube((96, CY + sgn * 20.0, 37.6), (106, CY + sgn * 20.0, 37.6), 0.55, STEEL_D, material=MAT_CHROME)
    sl = np.zeros((6, 16), dtype=bool)                             # 观察窗百叶
    sl[1, :] = sl[3, :] = sl[5, :] = True
    paint_front(h, int(CY) - 8, 29, sl, GLASS_D, mat=MAT_GLASS)
    for side in ("l", "r"):
        seam = np.zeros((10, 14), dtype=bool)
        seam[:, 0] = seam[:, 13] = True
        seam[0, :] = True
        paint_side(h, side, 92, 27, seam, G_D, mat=MAT_SATIN)
        paint_side(h, side, 98, 31, np.ones((2, 4), dtype=bool), STEEL_D, mat=MAT_CHROME)
        paint_side_region(h, side, 94, 123, 27, 27, FACTION, mat=MAT_MATTE)
        paint_side(h, side, 114, 28, digits_mask("09", scale=1), WHITE_ST, mat=MAT_MATTE)
    for xx0 in (122, 125, 128):                                    # 首上备用履带板
        h.box(xx0, xx0 + 2, int(CY) - 14, int(CY) + 14, 20, 22, STEEL_D, material=MAT_SATIN)
        for yy_ in range(int(CY) - 12, int(CY) + 13, 4):
            h.rgb[22, yy_, xx0] = DARK

    for sgn in (-1, 1):                                            # 车体两侧外露冷却管
        yy_ = int(round(CY + sgn * 25))
        h.cyl_x(yy_, 24.5, 1.5, 38, 88, STEEL, material=MAT_SATIN)
        for xc in (44, 56, 68, 80):
            h.cyl_x(yy_, 24.5, 1.9, xc, xc, STEEL_D, material=MAT_SATIN)
        h.cyl_x(yy_ - sgn * 2, 24.0, 1.0, 42, 86, COPPER, material=MAT_SATIN)

    for zz_ in range(0, 16):                                       # 车尾大型液压驻锄
        xsh = 1 + int(round(zz_ * 0.24))
        h.box(xsh, xsh + 2, 14, 61, zz_, zz_, G_D if zz_ % 3 else G, material=MAT_SATIN)
    h.box(1, 3, 14, 61, 0, 1, STEEL_D, material=MAT_SATIN)
    for yy_ in range(17, 60, 7):
        h.box(2 + (1 if yy_ % 2 else 2), 3, yy_, yy_, 2, 14, STEEL_D, material=MAT_SATIN)
    for yy_ in (20, 55):
        h.tube((20, yy_, 24), (5, yy_, 10), 1.5, STEEL_D, material=MAT_SATIN)
        h.tube((11, yy_, 16.5), (4, yy_, 10), 0.9, STEEL_L, material=MAT_CHROME)

    finish(h)
    parts.append(export_part(h, OUT, "hull", pivot=(66.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. power_module：集装箱式聚变动力舱（x 3..24, z 27..40，独立可拆）
    # =====================================================================
    pm = VoxelVolume(W, L, H)
    pm.rrect_prism(3, 24, 18, 57, 27, 39, 1.8, MOD_D, bevel_z=0.8)
    pm.rrect_prism(4, 23, 19, 56, 39, 40, 1.5, MOD, taper_top=0.5)
    for yy_ in range(21, 55, 2):                                   # 顶面扁平散热格栅
        pm.rgb[40, yy_, 6:21] = MOD_D if (yy_ // 2) % 2 else G_L
    for xx_ in (8, 13, 18):
        for yy_ in range(20, 56):
            pm.rgb[39, yy_, xx_] = MOD_DD
    for side, ysk in (("l", 17), ("r", 58)):
        for xc in (8, 18):                                         # 快速接口
            pm.cyl_y(xc, 32.5, 2.7, ysk, ysk, STEEL_D, material=MAT_SATIN)
            pm.cyl_y(xc, 32.5, 1.5, ysk, ysk, STEEL_L, material=MAT_CHROME)
        pm.box(10, 16, ysk, ysk, 32, 37, MOD, material=MAT_SATIN)
        pm.rgb[36, ysk, 13] = STEEL_D
        for xr in range(4, 24, 5):
            pm.rgb[28, ysk, xr] = STEEL_D
    hazard(pm, 4, 23, 0, L - 1, 27, 28, AMBER, DARK, MAT_SATIN, period=4)
    for side in ("l", "r"):
        paint_side_region(pm, side, 5, 22, 29, 30, FACTION, mat=MAT_MATTE)
    paint_top(pm, 10, 20, np.ones((16, 3), dtype=bool), FACTION, mat=MAT_MATTE)
    for (lx, ly) in ((5, 20), (5, 55), (22, 20), (22, 55)):        # 吊装环
        pm.box(lx, lx + 1, ly, ly + 1, 40, 41, STEEL_D, material=MAT_CHROME)
    pm.cyl_z(20, CY, 1.4, 40, 42, AMBER_EM, emissive=True, material=MAT_GLASS)
    finish(pm)
    parts.append(export_part(pm, OUT, "power_module", pivot=(13.0, CY, 27.0), axis=None))

    # =====================================================================
    # C. 双履带 + 4 个主动/诱导轮
    # =====================================================================
    wheels_x = (22.0, 36.0, 50.0, 64.0, 78.0, 92.0, 106.0)
    for nm, (y0, y1) in (("track_l", (2, 13)), ("track_r", (62, 73))):
        tv = track_vol(W, L, H, y0, y1, x0=6, x1=118, zc=9.0, r_out=8.2, r_in=5.4,
                       wheels=wheels_x, wheel_r=4.2, colors=TRACK_COL)
        parts.append(export_part(tv, OUT, nm, pivot=(64.0, (y0 + y1) / 2.0, 9.0), axis=None))
    spk = {
        "sprocket_front_l": (112.0, 2, 13), "sprocket_rear_l": (12.0, 2, 13),
        "sprocket_front_r": (112.0, 62, 73), "sprocket_rear_r": (12.0, 62, 73),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=9.0, r_tip=5.2, r_root=4.0, colors=TRACK_COL, n_teeth=8)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, 9.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. turret：大型低矮炮架（超导储能环 + 加厚电容机柜 + 薄防盾 + 顶部设备）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(28, 90, 18, 57, 27, 37, 3.0, G, taper_top=2.2, bevel_z=0.8)
    t.rrect_prism(46, 88, 21, 54, 37, 41, 2.5, G_L, taper_top=1.4)
    for side, yc in (("l", (16, 17)), ("r", (57, 58))):            # 加厚电容机柜排
        for k, (xa, xb) in enumerate(((30, 41), (43, 54), (56, 67), (69, 80))):
            t.box(xa, xb, yc[0], yc[1], 28, 35, G_D if k % 2 == 0 else G, material=MAT_SATIN)
            yv = yc[0] if side == "l" else yc[1]
            for zz_ in range(29, 34, 2):
                t.box(xa + 1, xb - 1, yv, yv, zz_, zz_, G_DD, material=MAT_MATTE)
            for xx_ in (xa + 1, xb - 1):
                for zz_ in (28, 35):
                    t.rgb[zz_, yv, xx_] = STEEL_D
            t.rgb[34, yv, xa + 4] = AMBER if k % 2 else CYAN_D
            if k % 2 == 0:
                t.rgb[34, yv, xa + 7] = CYAN_D
    for sgn in (-1, 1):                                            # 后部超导储能环
        cyc = CY + sgn * 11
        t.cyl_x(cyc, 41.0, 4.0, 30, 46, STEEL_D, material=MAT_SATIN)
        for xc in (32, 36, 40, 44):
            t.cyl_x(cyc, 41.0, 4.3, xc, xc, COPPER, material=MAT_SATIN)
        t.cyl_x(cyc, 41.0, 1.6, 29, 29, CYAN_D, material=MAT_GLASS)
    t.box(48, 58, int(CY) - 12, int(CY) + 12, 38, 41, G_D, material=MAT_SATIN)
    for yy_ in range(int(CY) - 10, int(CY) + 11, 3):
        t.box(48, 48, yy_, yy_, 39, 40, G_DD, material=MAT_MATTE)
    for zz_ in range(28, 43):                                      # 薄防盾
        t.box(90, 91, 20, 55, zz_, zz_, G_D, material=MAT_SATIN)
        cut = max(0, zz_ - 40)
        if cut:
            for yy_ in range(20, 20 + cut * 2):
                t.occ[zz_, yy_, 90:92] = False
            for yy_ in range(56 - cut * 2, 56):
                t.occ[zz_, yy_, 90:92] = False
    t.box(91, 92, 21, 54, 28, 28, STEEL_D, material=MAT_SATIN)
    for yy_ in (22, 53):
        t.box(91, 92, yy_, yy_, 29, 41, STEEL_D, material=MAT_SATIN)
    t.box(88, 100, int(CY) - 12, int(CY) + 12, 33, 46, G_D, material=MAT_SATIN)    # 耳轴护套
    t.cyl_z(62, CY - 13, 2.4, 37, 43, G_D, material=MAT_SATIN)    # 车长周视镜
    t.cyl_z(62, CY - 13, 2.0, 43, 46, GLASS_D, material=MAT_GLASS)
    t.cyl_z(62, CY - 13, 2.4, 46, 47, G_D, material=MAT_SATIN)
    t.rgb[45, int(CY) - 15, 62] = CYAN_D
    t.box(72, 80, int(CY) - 15, int(CY) - 11, 41, 44, G_D, material=MAT_SATIN)     # 激光测距仪
    t.box(80, 81, int(CY) - 14, int(CY) - 12, 42, 43, GLASS_D, material=MAT_GLASS)
    for sgn in (-1, 1):                                            # 短天线 + 烟幕发射器
        t.tube((84, CY + sgn * 12, 41), (82, CY + sgn * 14, 52), 0.55, STEEL_D, material=MAT_CHROME)
        t.box(74, 78, int(CY + sgn * 13), int(CY + sgn * 15), 41, 43, G_DD, material=MAT_SATIN)
    finish(t)
    for side in ("l", "r"):
        paint_side(t, side, 82, 28, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=4)
    parts.append(export_part(t, OUT, "turret", pivot=(60.0, CY, 27.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. gun：超长矩形双轨电磁攻城炮（x 88..258，父 turret，绕 y 轴俯仰）
    # =====================================================================
    g = VoxelVolume(W, L, H)
    g.rrect_prism(88, 122, int(CY) - 12, int(CY) + 12, 33, 47, 5.5, G, bevel_z=1.2)
    g.box(90, 120, int(CY) - 11, int(CY) + 11, 47, 47, G_L, material=MAT_SATIN)
    for xc in range(92, 122, 6):                                  # 套筒加强肋
        g.box(xc, xc + 1, int(CY) - 13, int(CY) + 13, 34, 46, G_D, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 后坐液压筒
        g.cyl_x(CY + sgn * 9, 35.0, 2.0, 78, 94, STEEL_D, material=MAT_SATIN)
        g.cyl_x(CY + sgn * 9, 35.0, 1.1, 76, 80, STEEL_L, material=MAT_CHROME)
    g.box(100, 112, int(CY) - 6, int(CY) + 6, 47, 48, G_D, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 矩形双轨 x 122..252
        ylo = int(CY + sgn * 6) if sgn > 0 else int(CY - 6)
        yhi = ylo + 2
        g.box(122, 252, ylo, yhi, 37, 42, G_D, material=MAT_SATIN)
        g.box(122, 252, ylo if sgn < 0 else yhi, ylo if sgn < 0 else yhi, 40, 42, G_L, material=MAT_SATIN)
        for xc in range(126, 250, 12):                             # 分段冷却套
            g.box(xc, xc + 3, ylo - 1, yhi + 1, 35, 44, G if (xc // 12) % 2 else STEEL_D, material=MAT_SATIN)
            g.rgb[44, (ylo + yhi) // 2, xc + 1] = STEEL_L
        yin = yhi if sgn < 0 else ylo
        g.box(124, 250, yin, yin, 38, 41, COPPER, material=MAT_SATIN)
    g.box(122, 250, int(CY) - 1, int(CY) + 1, 38, 40, G_DD, material=MAT_SATIN)
    for xc in range(134, 250, 24):                                 # 强化连接箍
        g.box(xc, xc + 2, int(CY) - 8, int(CY) + 8, 35, 44, G_D, material=MAT_SATIN)
        g.rgb[44, int(CY), xc + 1] = STEEL_L
    for (xa, xb) in ((140, 141), (236, 237)):                      # 朱红环带
        for sgn in (-1, 1):
            ylo = int(CY + sgn * 6) if sgn > 0 else int(CY - 6)
            g.box(xa, xb, ylo - 1, ylo + 3, 35, 44, FACTION, material=MAT_MATTE)
        g.box(xa, xb, int(CY) - 9, int(CY) + 9, 35, 36, FACTION, material=MAT_MATTE)
        g.box(xa, xb, int(CY) - 9, int(CY) + 9, 44, 44, FACTION, material=MAT_MATTE)
    g.box(252, 258, int(CY) - 8, int(CY) - 7, 35, 45, G_D, material=MAT_SATIN)     # 炮口制退框架
    g.box(252, 258, int(CY) + 7, int(CY) + 8, 35, 45, G_D, material=MAT_SATIN)
    g.box(252, 258, int(CY) - 7, int(CY) + 7, 44, 45, G_D, material=MAT_SATIN)
    g.box(252, 258, int(CY) - 7, int(CY) + 7, 35, 36, G_D, material=MAT_SATIN)
    for xc in (254, 257):
        g.box(xc, xc, int(CY) - 3, int(CY) + 3, 43, 43, STEEL_L, material=MAT_CHROME)
        g.box(xc, xc, int(CY) - 3, int(CY) + 3, 37, 37, STEEL_L, material=MAT_CHROME)
    g.box(258, 258, int(CY) - 8, int(CY) - 7, 44, 45, STEEL_L, material=MAT_CHROME)
    g.box(258, 258, int(CY) + 7, int(CY) + 8, 44, 45, STEEL_L, material=MAT_CHROME)
    d09 = digits_mask("09", scale=2)
    finish(g)
    for side in ("l", "r"):
        paint_side(g, side, 94, 34, d09, WHITE_ST, mat=MAT_MATTE, chip=(196, 200, 190))
    parts.append(export_part(g, OUT, "gun", parent="turret", pivot=(92.0, CY, 40.0), axis="y", limits=(-16.0, 10.0)))

    # =====================================================================
    # F. 顶部机枪架（aa_mount + aa_barrel）
    # =====================================================================
    am = VoxelVolume(W, L, H)
    ax0, ay0 = 68.0, CY + 11.0
    am.cyl_z(ax0, ay0, 2.4, 41, 43, G_DD, material=MAT_SATIN)
    am.box(int(ax0) - 2, int(ax0) + 2, int(ay0) - 2, int(ay0) + 2, 43, 46, G_D, material=MAT_SATIN)
    am.box(int(ax0) - 3, int(ax0) - 1, int(ay0) - 4, int(ay0) - 2, 43, 46, G_DD, material=MAT_SATIN)
    am.cyl_y(ax0, 47.0, 1.4, int(ay0 - 3), int(ay0 + 3), STEEL_D, material=MAT_SATIN)
    finish(am)
    parts.append(export_part(am, OUT, "aa_mount", parent="turret", pivot=(ax0, ay0, 42.0), axis="z", limits=(-150.0, 150.0)))

    ab = VoxelVolume(W, L, H)
    bz = 47.0
    ab.box(int(ax0) - 5, int(ax0) + 5, int(ay0 - 2), int(ay0 + 2), 45, 48, STEEL_D, material=MAT_SATIN)
    ab.box(int(ax0) - 5, int(ax0) - 3, int(ay0 - 2), int(ay0 + 2), 46, 48, G_DD, material=MAT_SATIN)
    ab.cyl_x(ay0, bz, 1.5, int(ax0) + 5, int(ax0) + 16, STEEL_D, material=MAT_SATIN)
    for xc in range(int(ax0) + 6, int(ax0) + 14, 3):
        ab.cyl_x(ay0, bz, 1.5, xc, xc, DARK, r_in=1.0, material=MAT_MATTE)
    ab.cyl_x(ay0, bz, 0.8, int(ax0) + 16, int(ax0) + 28, STEEL_L, material=MAT_CHROME)
    ab.cyl_x(ay0, bz, 1.2, int(ax0) + 27, int(ax0) + 30, STEEL_D, material=MAT_SATIN)
    finish(ab)
    parts.append(export_part(ab, OUT, "aa_barrel", parent="aa_mount", pivot=(ax0, ay0, bz), axis="y", limits=(-30.0, 25.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank t09 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()