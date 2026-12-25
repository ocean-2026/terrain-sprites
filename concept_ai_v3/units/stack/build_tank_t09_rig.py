#!/usr/bin/env python3
"""09 式聚变电磁攻城自行炮「铁砧」（东亚风格·玻璃大炮型）→ 精灵切片 sprite-stacking rig（v3 后置炮台再后移）。

v3 重制（2026-12-25，按用户反馈「炮基放到车后部，现在太前了」）：
  炮台组（炮架 turret + 超长电磁炮 gun + 顶部机枪 aa_*）坐标保持不变，**整个车体（hull / 集装箱聚变舱 /
  履带 / 主动轮）相对炮台前移 SHIFT=14 vx** —— 等价于炮台整体再向后移 14：炮架 x0..64 整体探出车尾
  （车尾在 x≈16，炮架后悬 16 vx，炮架回转中心 x=32 在车尾之后、火炮耳轴 x=66 落到车长后 1/3 处）。
  车尾新加一块**炮架支承平台**（x3..19, y17..58, z21..26）承托后探的炮架，车尾驻锄 / 液压撑杆随车体前移。
  其余造型沿用 v2：炮架回到最后、集装箱聚变舱在车体中部（x90..108）、驾驶舱在中前（x110..147）、车首大倾角
  装甲到 x158；超长电磁炮管 x76..252 直伸到 x258 的炮口制退框架，接近车体两倍长。
东亚量产工业件：亮色浅灰绿 + 白色模板字「09」；朱红 FACTION 只做阵营标记（车首识别带、集装箱红带、
炮塔星徽、炮管两道环带、侧裙前段小红块）。

车头朝 +x，左右关于 y=CY(37.5) 镜像，画布 260×76×58（SHIFT 后仍 260 宽：炮口到 x258）。
零件（12）：hull · power_module · track_l/r · sprocket_front/rear_l/r · turret(z, 后置) ·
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
W, L, H = 260, 76, 58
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

# 新布局关键坐标：后置炮台 pivot / 集装箱 / 驾驶舱
TPIV = (32.0, CY, 27.0)      # 炮架回转中心（后置；v3 起车体前移 SHIFT，本坐标=整车绝对坐标）
GPIV = (66.0, CY, 48.0)      # 火炮耳轴（抬高到集装箱顶之上，炮管从箱顶越过）
SHIFT = 14                   # v3：车体（含聚变舱/履带/轮）整体 +x 平移量 = 炮台相对再后移 14 vx


def shifted_x(v, dx):
    """把整块体素沿 +x 平移 dx 格（非环形），返回新 VoxelVolume（车体前移、炮台留在原位）。"""
    nv = VoxelVolume(v.W, v.L, v.H)
    nv.occ[:, :, dx:] = v.occ[:, :, :v.W - dx]
    nv.rgb[:, :, dx:, :] = v.rgb[:, :, :v.W - dx, :]
    nv.emi[:, :, dx:] = v.emi[:, :, :v.W - dx]
    nv.mat[:, :, dx:] = v.mat[:, :, :v.W - dx]
    return nv


def finish(v):
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    v.bevel_edges(1)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. hull：加长方正低矮车体 + 车首大倾角装甲 + 前部焊接驾驶舱 + 分段侧裙 + 车尾驻锄
    # =====================================================================
    h = VoxelVolume(W, L, H)
    h.rrect_prism(2, 141, 16, 59, 8, 19, 2.5, G_D, taper_bottom=1.2, material=MAT_MATTE)
    h.rrect_prism(2, 139, 14, 61, 18, 26, 2.0, G, taper_top=0.6, material=MAT_SATIN)
    h.box(4, 138, 16, 59, 26, 26, G, material=MAT_SATIN)
    for xc in range(8, 139, 14):                                  # 顶甲板检修盖缝
        h.rgb[26, 17:59, xc] = G_D
    for (ya, yb) in ((1, 14), (61, 74)):                          # 挡泥板
        h.box(6, 145, ya, yb, 18, 20, G_D, material=MAT_SATIN)
        h.box(143, 145, ya, yb, 12, 20, G_DD, material=MAT_MATTE)
    segs = [(12, 25), (27, 40), (42, 55), (57, 70), (72, 85), (87, 100), (102, 115), (117, 130)]
    for si, (xa, xb) in enumerate(segs):                          # 分段侧裙（加长到第 8 段）
        for side, ys in (("l", (0, 1)), ("r", (73, 74))):
            h.box(xa, xb, ys[0], ys[1], 10, 21, G if si % 2 == 0 else G_D, material=MAT_SATIN)
            h.box(xa, xb, ys[0], ys[1], 21, 21, G_L, material=MAT_SATIN)
            for xx_ in (xa + 1, xb - 1):
                h.rgb[19, ys[1] if side == "l" else ys[0], xx_] = STEEL_D
            if si in (2, 5, 7):                                   # 外挂工具箱
                yface = 0 if side == "l" else 75
                h.box(xa + 3, xb - 3, ys[0], ys[1], 12, 18, G_D, material=MAT_SATIN)
                h.box(xa + 3, xb - 3, yface, yface, 12, 18, G_D, material=MAT_SATIN)
                h.rgb[16, yface, xa + 5] = STEEL_L
                h.rgb[16, yface, xb - 5] = STEEL_L
    for side in ("l", "r"):
        paint_side_region(h, side, 13, 16, 11, 20, FACTION, mat=MAT_MATTE)
    for zz_ in range(20, 26):                                     # 车首大倾角装甲（上收式倾斜）
        xx_ = 144 - (zz_ - 20)
        h.box(137, xx_, 18, 57, zz_, zz_, G_D if zz_ == 20 else G, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 拖曳钩 + 前照灯
        h.box(144, 147, int(CY + sgn * 12), int(CY + sgn * 12) + 1, 15, 17, STEEL_D, material=MAT_SATIN)
        h.box(141, 143, int(CY + sgn * 17), int(CY + sgn * 17) + 2, 21, 23, G_DD, material=MAT_SATIN)
        h.box(143, 144, int(CY + sgn * 17), int(CY + sgn * 17) + 1, 22, 23, LAMP, emissive=True, material=MAT_GLASS)
    paint_front(h, int(CY) - 18, 22, np.ones((2, 36), dtype=bool), FACTION, mat=MAT_MATTE)
    for sgn in (-1, 1):                                            # 尾灯
        h.box(1, 2, int(CY + sgn * 17), int(CY + sgn * 17) + 1, 22, 23, RED_EM, emissive=True, material=MAT_GLASS)

    # --- 前部扁平焊接驾驶/控制舱 x 96..133, z 26..37（比 v1 前移 6）---
    h.rrect_prism(96, 133, 16, 59, 26, 36, 2.2, G, taper_top=1.2, bevel_z=0.8)
    h.rrect_prism(98, 131, 18, 57, 36, 37, 1.8, G_L, taper_top=0.6)
    h.box(108, 118, int(CY) - 6, int(CY) + 6, 37, 38, G_D, material=MAT_SATIN)     # 舱盖
    h.box(116, 119, int(CY) - 4, int(CY) + 4, 37, 38, GLASS_D, material=MAT_GLASS)
    h.box(122, 122, int(CY) - 3, int(CY) + 3, 37, 37, GLASS_D, material=MAT_GLASS)
    for sgn in (-1, 1):
        for xh in (100, 124):
            h.box(xh, xh + 1, int(CY + sgn * 19), int(CY + sgn * 19), 37, 39, STEEL_D, material=MAT_SATIN)
        h.tube((102, CY + sgn * 20.0, 37.6), (112, CY + sgn * 20.0, 37.6), 0.55, STEEL_D, material=MAT_CHROME)
    sl = np.zeros((6, 16), dtype=bool)                             # 观察窗百叶
    sl[1, :] = sl[3, :] = sl[5, :] = True
    paint_front(h, int(CY) - 8, 29, sl, GLASS_D, mat=MAT_GLASS)
    for side in ("l", "r"):
        seam = np.zeros((10, 14), dtype=bool)
        seam[:, 0] = seam[:, 13] = True
        seam[0, :] = True
        paint_side(h, side, 98, 27, seam, G_D, mat=MAT_SATIN)
        paint_side(h, side, 104, 31, np.ones((2, 4), dtype=bool), STEEL_D, mat=MAT_CHROME)
        paint_side_region(h, side, 99, 129, 27, 27, FACTION, mat=MAT_MATTE)
        paint_side(h, side, 120, 28, digits_mask("09", scale=1), WHITE_ST, mat=MAT_MATTE)
    for xx0 in (132, 136, 140):                                    # 左前挡泥板上的备用履带板
        h.box(xx0, xx0 + 2, 3, 11, 21, 22, STEEL_D, material=MAT_SATIN)
        for yy_ in (5, 9):
            h.rgb[22, yy_, xx0] = DARK

    for sgn in (-1, 1):                                            # 车体中部两侧外露冷却管（集装箱两侧）
        yy_ = int(round(CY + sgn * 25))
        h.cyl_x(yy_, 24.5, 1.5, 68, 100, STEEL, material=MAT_SATIN)
        for xc in (72, 82, 92, 98):
            h.cyl_x(yy_, 24.5, 1.9, xc, xc, STEEL_D, material=MAT_SATIN)
        h.cyl_x(yy_ - sgn * 2, 24.0, 1.0, 70, 96, COPPER, material=MAT_SATIN)

    for zz_ in range(0, 16):                                       # 车尾大型液压驻锄
        xsh = 1 + int(round(zz_ * 0.24))
        h.box(xsh, xsh + 2, 14, 61, zz_, zz_, G_D if zz_ % 3 else G, material=MAT_SATIN)
    h.box(1, 3, 14, 61, 0, 1, STEEL_D, material=MAT_SATIN)
    for yy_ in range(17, 60, 7):
        h.box(2 + (1 if yy_ % 2 else 2), 3, yy_, yy_, 2, 14, STEEL_D, material=MAT_SATIN)
    for yy_ in (20, 55):
        h.tube((20, yy_, 24), (5, yy_, 10), 1.5, STEEL_D, material=MAT_SATIN)
        h.tube((11, yy_, 16.5), (4, yy_, 10), 0.9, STEEL_L, material=MAT_CHROME)

    # --- v3：车体整体前移 SHIFT → 炮台相对后移；车尾补一块炮架支承平台（承托后悬的炮架 x0..16 段）---
    h = shifted_x(h, SHIFT)
    h.rrect_prism(3, 19, 17, 58, 21, 26, 3.0, G_D, taper_bottom=1.6, material=MAT_MATTE)
    h.box(4, 18, 19, 56, 26, 26, G, material=MAT_SATIN)
    for yy_ in range(22, 56, 6):                                   # 平台加强肋 + 螺栓
        h.box(5, 18, yy_, yy_, 24, 25, G_DD, material=MAT_SATIN)
        h.rgb[26, yy_, 9] = STEEL_D
        h.rgb[26, yy_, 14] = STEEL_D
    h.box(2, 4, 24, 51, 23, 25, STEEL_D, material=MAT_CHROME)      # 后缘牵引梁
    finish(h)
    parts.append(export_part(h, OUT, "hull", pivot=(70.0 + SHIFT, CY, 0.0), axis=None))

    # =====================================================================
    # B. power_module：集装箱式聚变动力舱（移到车体中部 x 76..94, z 27..40，独立可拆）
    # =====================================================================
    pm = VoxelVolume(W, L, H)
    pm.rrect_prism(76, 94, 18, 57, 27, 39, 1.8, MOD_D, bevel_z=0.8)
    pm.rrect_prism(77, 93, 19, 56, 39, 40, 1.5, MOD, taper_top=0.5)
    for yy_ in range(21, 55, 2):                                   # 顶面扁平散热格栅
        pm.rgb[40, yy_, 79:91] = MOD_D if (yy_ // 2) % 2 else G_L
    for xx_ in (80, 85, 90):
        for yy_ in range(20, 56):
            pm.rgb[39, yy_, xx_] = MOD_DD
    for side, ysk in (("l", 17), ("r", 58)):
        for xc in (81, 90):                                        # 快速接口
            pm.cyl_y(xc, 32.5, 2.7, ysk, ysk, STEEL_D, material=MAT_SATIN)
            pm.cyl_y(xc, 32.5, 1.5, ysk, ysk, STEEL_L, material=MAT_CHROME)
        pm.box(83, 88, ysk, ysk, 32, 37, MOD, material=MAT_SATIN)
        pm.rgb[36, ysk, 85] = STEEL_D
        for xr in range(77, 95, 4):
            pm.rgb[28, ysk, xr] = STEEL_D
    hazard(pm, 77, 93, 0, L - 1, 27, 28, AMBER, DARK, MAT_SATIN, period=4)
    for side in ("l", "r"):
        paint_side_region(pm, side, 78, 92, 29, 30, FACTION, mat=MAT_MATTE)
    paint_top(pm, 83, 20, np.ones((16, 3), dtype=bool), FACTION, mat=MAT_MATTE)
    for (lx, ly) in ((78, 20), (78, 55), (92, 20), (92, 55)):       # 吊装环
        pm.box(lx, lx + 1, ly, ly + 1, 40, 41, STEEL_D, material=MAT_CHROME)
    pm.cyl_z(90, CY, 1.4, 40, 42, AMBER_EM, emissive=True, material=MAT_GLASS)
    finish(pm)
    pm = shifted_x(pm, SHIFT)
    parts.append(export_part(pm, OUT, "power_module", pivot=(85.0 + SHIFT, CY, 27.0), axis=None))

    # =====================================================================
    # C. 双履带（加长）+ 8 对负重轮 + 4 个主动/诱导轮
    # =====================================================================
    wheels_x = (22.0, 36.0, 50.0, 64.0, 78.0, 92.0, 106.0, 120.0)
    for nm, (y0, y1) in (("track_l", (2, 13)), ("track_r", (62, 73))):
        tv = track_vol(W, L, H, y0, y1, x0=6, x1=132, zc=9.0, r_out=8.2, r_in=5.4,
                       wheels=wheels_x, wheel_r=4.2, colors=TRACK_COL)
        parts.append(export_part(shifted_x(tv, SHIFT), OUT, nm, pivot=(69.0 + SHIFT, (y0 + y1) / 2.0, 9.0), axis=None))
    spk = {
        "sprocket_front_l": (126.0, 2, 13), "sprocket_rear_l": (12.0, 2, 13),
        "sprocket_front_r": (126.0, 62, 73), "sprocket_rear_r": (12.0, 62, 73),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=9.0, r_tip=5.2, r_root=4.0, colors=TRACK_COL, n_teeth=8)
        parts.append(export_part(shifted_x(sv, SHIFT), OUT, nm, pivot=(cx + SHIFT, (y0 + y1) / 2.0, 9.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. turret：后置大型低矮炮架 x 0..66（超导储能环 + 加厚电容机柜 + 薄防盾 + 顶部设备）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(0, 64, 18, 57, 27, 37, 3.0, G, taper_top=2.2, bevel_z=0.8)
    t.rrect_prism(18, 62, 21, 54, 37, 41, 2.5, G_L, taper_top=1.4)
    for side, yc in (("l", (16, 17)), ("r", (57, 58))):            # 加厚电容机柜排（4 组）
        for k, (xa, xb) in enumerate(((2, 13), (15, 26), (28, 39), (41, 52))):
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
        t.cyl_x(cyc, 41.0, 4.0, 4, 20, STEEL_D, material=MAT_SATIN)
        for xc in (6, 10, 14, 18):
            t.cyl_x(cyc, 41.0, 4.3, xc, xc, COPPER, material=MAT_SATIN)
        t.cyl_x(cyc, 41.0, 1.6, 3, 3, CYAN_D, material=MAT_GLASS)
    t.box(22, 32, int(CY) - 12, int(CY) + 12, 38, 41, G_D, material=MAT_SATIN)
    for yy_ in range(int(CY) - 10, int(CY) + 11, 3):
        t.box(22, 22, yy_, yy_, 39, 40, G_DD, material=MAT_MATTE)
    for zz_ in range(34, 49):                                      # 薄防盾（炮架前端 x 64..66，随高置火炮加高）
        t.box(64, 65, 20, 55, zz_, zz_, G_D, material=MAT_SATIN)
        cut = max(0, zz_ - 46)
        if cut:
            for yy_ in range(20, 20 + cut * 2):
                t.occ[zz_, yy_, 64:66] = False
            for yy_ in range(56 - cut * 2, 56):
                t.occ[zz_, yy_, 64:66] = False
    t.box(65, 66, 21, 54, 34, 34, STEEL_D, material=MAT_SATIN)
    for yy_ in (22, 53):
        t.box(65, 66, yy_, yy_, 35, 48, STEEL_D, material=MAT_SATIN)
    t.box(62, 74, int(CY) - 12, int(CY) + 12, 41, 54, G_D, material=MAT_SATIN)    # 耳轴护套
    t.cyl_z(36, CY - 13, 2.4, 37, 43, G_D, material=MAT_SATIN)    # 车长周视镜
    t.cyl_z(36, CY - 13, 2.0, 43, 46, GLASS_D, material=MAT_GLASS)
    t.cyl_z(36, CY - 13, 2.4, 46, 47, G_D, material=MAT_SATIN)
    t.rgb[45, int(CY) - 15, 36] = CYAN_D
    t.box(46, 54, int(CY) - 15, int(CY) - 11, 41, 44, G_D, material=MAT_SATIN)     # 激光测距仪
    t.box(54, 55, int(CY) - 14, int(CY) - 12, 42, 43, GLASS_D, material=MAT_GLASS)
    for sgn in (-1, 1):                                            # 短天线 + 烟幕发射器
        t.tube((58, CY + sgn * 12, 41), (56, CY + sgn * 14, 52), 0.55, STEEL_D, material=MAT_CHROME)
        t.box(48, 52, int(CY + sgn * 13), int(CY + sgn * 15), 41, 43, G_DD, material=MAT_SATIN)
    finish(t)
    for side in ("l", "r"):
        paint_side(t, side, 53, 28, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=4)
    parts.append(export_part(t, OUT, "turret", pivot=TPIV, axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. gun：超长矩形双轨电磁攻城炮（炮架套筒 x 56..76，双轨炮管 x 76..252，炮口制退 252..258；父 turret，pivot 66 → 绕 y 俯仰）
    # =====================================================================
    g = VoxelVolume(W, L, H)
    g.rrect_prism(56, 76, int(CY) - 12, int(CY) + 12, 41, 55, 5.5, G, bevel_z=1.2)
    g.box(60, 72, int(CY) - 11, int(CY) + 11, 55, 55, G_L, material=MAT_SATIN)
    for xc in range(58, 76, 5):                                  # 套筒加强肋
        g.box(xc, xc + 1, int(CY) - 13, int(CY) + 13, 42, 54, G_D, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 后坐液压筒
        g.cyl_x(CY + sgn * 9, 43.0, 2.0, 52, 68, STEEL_D, material=MAT_SATIN)
        g.cyl_x(CY + sgn * 9, 43.0, 1.1, 50, 54, STEEL_L, material=MAT_CHROME)
    g.box(58, 70, int(CY) - 6, int(CY) + 6, 55, 56, G_D, material=MAT_SATIN)
    for sgn in (-1, 1):                                            # 矩形双轨 x 76..252（从炮架前端直伸炮口）
        ylo = int(CY + sgn * 6) if sgn > 0 else int(CY - 6)
        yhi = ylo + 2
        g.box(76, 252, ylo, yhi, 45, 50, G_D, material=MAT_SATIN)
        g.box(76, 252, ylo if sgn < 0 else yhi, ylo if sgn < 0 else yhi, 48, 50, G_L, material=MAT_SATIN)
        for xc in range(80, 252, 12):                              # 分段冷却套
            g.box(xc, xc + 3, ylo - 1, yhi + 1, 43, 52, G if (xc // 12) % 2 else STEEL_D, material=MAT_SATIN)
            g.rgb[52, (ylo + yhi) // 2, xc + 1] = STEEL_L
        yin = yhi if sgn < 0 else ylo
        g.box(78, 250, yin, yin, 46, 49, COPPER, material=MAT_SATIN)
    g.box(76, 250, int(CY) - 1, int(CY) + 1, 46, 48, G_DD, material=MAT_SATIN)
    for xc in range(84, 252, 24):                                  # 强化连接箍
        g.box(xc, xc + 2, int(CY) - 8, int(CY) + 8, 43, 52, G_D, material=MAT_SATIN)
        g.rgb[52, int(CY), xc + 1] = STEEL_L
    for (xa, xb) in ((118, 119), (234, 235)):                      # 朱红环带
        for sgn in (-1, 1):
            ylo = int(CY + sgn * 6) if sgn > 0 else int(CY - 6)
            g.box(xa, xb, ylo - 1, ylo + 3, 43, 52, FACTION, material=MAT_MATTE)
        g.box(xa, xb, int(CY) - 9, int(CY) + 9, 43, 44, FACTION, material=MAT_MATTE)
        g.box(xa, xb, int(CY) - 9, int(CY) + 9, 52, 52, FACTION, material=MAT_MATTE)
    g.box(252, 258, int(CY) - 8, int(CY) - 7, 43, 53, G_D, material=MAT_SATIN)     # 炮口制退框架
    g.box(252, 258, int(CY) + 7, int(CY) + 8, 43, 53, G_D, material=MAT_SATIN)
    g.box(252, 258, int(CY) - 7, int(CY) + 7, 52, 53, G_D, material=MAT_SATIN)
    g.box(252, 258, int(CY) - 7, int(CY) + 7, 43, 44, G_D, material=MAT_SATIN)
    for xc in (254, 257):
        g.box(xc, xc, int(CY) - 3, int(CY) + 3, 51, 51, STEEL_L, material=MAT_CHROME)
        g.box(xc, xc, int(CY) - 3, int(CY) + 3, 45, 45, STEEL_L, material=MAT_CHROME)
    g.box(258, 258, int(CY) - 8, int(CY) - 7, 52, 53, STEEL_L, material=MAT_CHROME)
    g.box(258, 258, int(CY) + 7, int(CY) + 8, 52, 53, STEEL_L, material=MAT_CHROME)
    d09 = digits_mask("09", scale=2)
    finish(g)
    for side in ("l", "r"):
        paint_side(g, side, 61, 42, d09, WHITE_ST, mat=MAT_MATTE, chip=(196, 200, 190))
    parts.append(export_part(g, OUT, "gun", parent="turret", pivot=GPIV, axis="y", limits=(-16.0, 4.0)))

    # =====================================================================
    # F. 顶部机枪架（aa_mount + aa_barrel，随炮架后置）
    # =====================================================================
    am = VoxelVolume(W, L, H)
    ax0, ay0 = 42.0, CY + 11.0
    am.cyl_z(ax0, ay0, 2.4, 41, 43, G_DD, material=MAT_SATIN)
    am.box(int(ax0) - 2, int(ax0) + 2, int(ay0) - 2, int(ay0) + 2, 43, 46, G_D, material=MAT_SATIN)
    am.box(int(ax0) - 3, int(ax0) - 1, int(ay0) - 4, int(ay0) - 2, 43, 46, G_DD, material=MAT_SATIN)
    am.cyl_y(ax0, 47.0, 1.4, int(ay0 - 3), int(ay0 + 3), STEEL_D, material=MAT_SATIN)
    finish(am)
    parts.append(export_part(am, OUT, "aa_mount", parent="turret", pivot=(ax0, ay0, 42.0), axis="z", limits=(-150.0, 150.0)))

    ab = VoxelVolume(W, L, H)
    bz = 47.0
    ab.box(int(ax0) - 5, int(ax0) + 5, int(ay0 - 2), int(ay0) + 2, 45, 48, STEEL_D, material=MAT_SATIN)
    ab.box(int(ax0) - 5, int(ax0) - 3, int(ay0 - 2), int(ay0) + 2, 46, 48, G_DD, material=MAT_SATIN)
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