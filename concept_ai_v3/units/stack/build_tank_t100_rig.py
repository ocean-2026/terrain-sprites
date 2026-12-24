#!/usr/bin/env python3
"""100 式主战坦克（量产型聚变电磁 MBT）→ 精灵切片 sprite-stacking rig。

概念：远看就是普通主战坦克 + 一根加长炮管；方正低矮车体 + 大倾角首上；焊接多面体保守炮塔；
聚变动力舱做成车体后部的标准化厚装甲集装箱模块（顶面只有低调散热格栅和检修盖，便于批量生产/快换）；
矩形双轨电磁炮（加强套 + 散热肋 + 简单制退框架）；炮塔顶只有车长周视镜、激光测距仪、机枪、短天线；
常规双履带 + 分段侧裙（反应装甲砖 + 工具箱）；低可视度灰绿 + 白色模板字「100」；车体布满扶手、
备用履带板、拖曳钩、标准接口。阵营标记色（朱红 FACTION）只用于：动力模块识别带、炮塔两侧小星徽、
车首识别条。

车头朝 +x，画布 152×76×56，关于 y=37.5 镜像。
零件（13）：hull · power_module · track_l/r · sprocket_front/rear_l/r · turret(z) ·
gun(y, 父 turret) · aa_mount(z, 父 turret) · aa_barrel(y, 父 aa_mount)
"""
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
sys.path.insert(0, str(HERE))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)
from tank_helpers import (  # noqa: E402
    exposed, hazard, paint_side, paint_front, paint_top, paint_side_region, dot_top,
    digits_mask, STAR7_MASK, track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_t100_rig"
W, L, H = 152, 76, 56
CY = 37.5

# ---------------- 色板：亮色浅灰绿 + 白色模板字 + 朱红阵营标记色 ----------------
G = (122, 134, 118)             # 亮色浅灰绿主装甲
G_L = (152, 162, 146)           # 受光浅灰绿
G_D = (92, 102, 88)             # 暗浅灰绿
G_DD = (62, 70, 60)             # 阴影腔体
MOD = (134, 146, 130)           # 标准化动力模块（略浅一档，面板感）
MOD_D = (100, 110, 96)
MOD_DD = (74, 82, 72)
STEEL = (150, 156, 150)
STEEL_D = (98, 104, 100)
STEEL_L = (198, 202, 196)
BRASS = (176, 154, 98)
RUST = (112, 64, 42)
WHITE_ST = (238, 240, 232)      # 白色模板字（编号 100，亮色底上提高一档）
FACTION = (206, 66, 50)         # 阵营标记色：朱红（仅识别带 / 星徽 / 车首识别条）
FACTION_HI = (232, 112, 88)
FACTION_LO = (150, 46, 36)
RED_EM = (240, 72, 52)
AMBER = (230, 170, 54)
LAMP = (250, 236, 196)
CYAN_D = (46, 104, 112)
GLASS_D = (26, 34, 40)
RUBBER = (28, 30, 34)
RUBBER_HI = (62, 66, 72)
LINK = (54, 58, 64)
DARK = (20, 24, 26)
TRACK_COL = dict(link=LINK, rubber=RUBBER, rubber_hi=RUBBER_HI, steel_d=STEEL_D, steel_l=STEEL_L, edge=(80, 86, 88),
                 dark_wheel=(38, 42, 46), ring=(88, 94, 96), cap=(150, 62, 50),
                 MAT_MATTE=MAT_MATTE, MAT_SATIN=MAT_SATIN, MAT_CHROME=MAT_CHROME)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. 车体 hull（方正低矮 + 大倾角首上）
    # =====================================================================
    h = VoxelVolume(W, L, H)
    h.rrect_prism(4, 138, 10, 66, 8, 20, 5.0, G_D, taper_bottom=2.0)                 # 车腹
    h.box(8, 132, 24, 52, 8, 8, G_DD, material=MAT_MATTE)
    h.rrect_prism(4, 130, 7, 68, 20, 29, 3.5, G, taper_top=1.2)                      # 方正车体主箱
    # 大倾角首上：z 21..30 逐层后收（141 → 114）
    for z in range(21, 31):
        xf = 141.0 - 3.0 * (z - 21)
        hw = 28.0 - 0.4 * (z - 21)
        h.rrect_prism(102, xf, CY - hw, CY + hw, z, z, 3.5, G_L if z >= 26 else G, material=MAT_SATIN)
    # 首上鼻脊亮线 + 两侧折棱
    for z in range(22, 31):
        xf = int(round(141.0 - 3.0 * (z - 21)))
        h.rgb[z, int(round(CY)), xf] = (152, 160, 142)
        for sgn in (-1, 1):
            yy_ = int(round(CY + sgn * (28.0 - 0.4 * (z - 21))))
            h.rgb[z, yy_, xf] = G_D
    h.rrect_prism(6, 106, CY - 24, CY + 24, 29, 30, 3.0, G, taper_top=1.0)           # 顶甲板
    # 首上备用履带板 ×3（横放在斜面上）
    for k, x0_ in enumerate((118, 123, 128)):
        zz0 = int(round(21 + (141 - x0_) / 3.0))
        h.box(x0_ - 1, x0_ + 2, int(CY - 13), int(CY + 13), zz0, zz0 + 1, STEEL_D, material=MAT_SATIN)
        for yy_ in range(int(CY - 11), int(CY + 12), 4):
            h.rgb[zz0 + 1, yy_, x0_ - 1] = DARK
            h.rgb[zz0 + 1, yy_, x0_ + 2] = DARK

    # 驾驶员舱（首上后部中央：潜望镜 ×3 + 舱盖）
    h.rrect_prism(88, 100, CY - 8, CY + 8, 30, 32, 3.0, G, taper_top=1.0)
    for yy_ in (CY - 4, CY, CY + 4):
        h.box(100, 100, int(yy_) - 1, int(yy_) + 1, 31, 32, GLASS_D, material=MAT_GLASS)
    h.box(90, 96, int(CY) - 5, int(CY) + 5, 32, 33, G_D, material=MAT_SATIN)        # 舱盖
    h.box(98, 99, int(CY) - 1, int(CY) + 1, 33, 34, BRASS, material=MAT_CHROME)     # 提手

    # 车首识别条（阵营朱红，两条横带在首上斜面）+ 两侧小识别块
    for z, th in ((24, 1), (25, 1)):
        xf = int(round(141.0 - 3.0 * (z - 21)))
        for yy_ in range(int(CY - 27), int(CY + 28)):
            if abs(yy_ - CY) > 15 and abs(yy_ - CY) < 22:
                xs = np.nonzero(h.occ[z, yy_, 104:])[0]
                if len(xs):
                    h.rgb[z, yy_, 104 + xs[-1]] = FACTION
                    h.mat[z, yy_, 104 + xs[-1]] = MAT_MATTE
    # 车首两角小示廓灯 + 车尾灯
    for sgn in (-1, 1):
        h.box(132, 133, int(CY + sgn * 26), int(CY + sgn * 26) + 0, 26, 27, LAMP, emissive=True, material=MAT_GLASS)
        h.box(1, 3, int(CY + sgn * 24), int(CY + sgn * 24) + 2, 24, 25, RED_EM, emissive=True, material=MAT_GLASS)

    # 扶手（车体顶甲板两侧）
    for sgn in (-1, 1):
        for x0_ in (52, 72):
            h.tube((x0_, CY + sgn * 23.0, 30.2), (x0_ + 12, CY + sgn * 23.0, 30.2), 0.55, STEEL_D, material=MAT_CHROME)
    # 拖曳钩（车首下 & 车尾下）
    for sgn in (-1, 1):
        h.box(134, 138, int(CY + sgn * 14), int(CY + sgn * 14) + 1, 10, 12, STEEL_D, material=MAT_SATIN)
        h.box(1, 4, int(CY + sgn * 14), int(CY + sgn * 14) + 1, 10, 12, STEEL_D, material=MAT_SATIN)
    # 侧裙安装梁 + 前挡泥板
    for sgn, sy in ((0, 1), (1, 73)):
        h.box(34, 128, sy, sy, 21, 22, G_D, material=MAT_SATIN)
    for sgn, yy0 in ((-1, 1), (1, 72)):
        h.box(126, 136, yy0, yy0 + 2, 18, 19, G_D, material=MAT_SATIN)

    # 分段侧裙（7 段：反应装甲砖 / 工具箱交替）+ 侧面红色细识别带
    segs = [(34, 45), (47, 58), (60, 71), (73, 84), (86, 97), (99, 110), (112, 123)]
    for si, (xa, xb) in enumerate(segs):
        for side, ysk, yb0 in (("l", 1, 0), ("r", 74, 75)):
            h.box(xa, xb, ysk, ysk, 11, 22, G_D if si % 2 == 0 else G, material=MAT_SATIN)   # 裙板
            h.box(xa, xb, ysk, ysk, 22, 22, G_L, material=MAT_SATIN)                         # 上缘折边
            for xx_ in (xa + 1, xb - 1):
                h.rgb[20, ysk, xx_] = STEEL_D
            if si in (1, 3, 5):                                                              # ERA 砖
                for (ex0, ex1) in ((xa + 1, xa + 4), (xa + 6, xb - 1)):
                    h.box(ex0, ex1, yb0, yb0, 13, 20, G_L if side == "r" else G, material=MAT_SATIN)
                    h.rgb[17, yb0, ex0 + 1] = STEEL_D
                    h.rgb[17, yb0, ex1 - 1] = STEEL_D
            elif si in (2, 4):                                                               # 工具箱
                h.box(xa + 2, xb - 2, yb0, yb0, 13, 18, STEEL_D, material=MAT_SATIN)
                h.rgb[16, yb0, xa + 4] = BRASS
                h.rgb[18, yb0, xa + 2: xb - 1] = STEEL_L
            else:
                h.box(xa + 3, xa + 8, yb0, yb0, 15, 16, STEEL_D, material=MAT_SATIN)         # 备用履带挂点
            if si == 0:                                                                      # 车首方向红色识别带
                h.box(xa + 1, xa + 2, ysk, ysk, 12, 21, FACTION, material=MAT_MATTE)
    # 车尾格栅
    for yy_ in range(16, 60, 3):
        h.box(2, 4, yy_, yy_, 24, 28, G_DD, material=MAT_SATIN)

    h.compute_cavity_ao(0.16)
    h.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    h.bevel_edges(1)
    parts.append(export_part(h, OUT, "hull", pivot=(68.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 标准化聚变动力模块 power_module（厚装甲集装箱，坐落在车体后甲板上）
    # =====================================================================
    pm = VoxelVolume(W, L, H)
    pm.rrect_prism(6, 44, 11, 64, 29, 39, 2.4, MOD, taper_top=1.0)                      # 模块箱体
    # 集装箱式竖向加强筋（两侧 + 顶面横筋）
    for xc in range(10, 44, 6):
        for (yy0, yy1) in ((10, 10), (65, 65)):
            pm.box(xc, xc + 1, yy0, yy1, 31, 38, MOD_D, material=MAT_SATIN)
    for xc in (9, 15, 27, 33, 40, 43):
        pm.box(xc, xc, 13, 62, 39, 39, MOD_D, material=MAT_SATIN)
    # 低调散热格栅（顶面 x 12..30 两段，明暗交替叶片）
    for (gx0, gx1) in ((12, 20), (22, 30)):
        pm.box(gx0, gx1, 16, 60, 39, 39, MOD_DD, material=MAT_SATIN)
        for yy_ in range(17, 60, 2):
            pm.box(gx0, gx1, yy_, yy_, 39, 39, MOD, material=MAT_SATIN)
    # 检修盖 ×2（顶面后段）
    for (cx0, cx1, cy0, cy1) in ((33, 43, 15, 35), (33, 43, 41, 61)):
        pm.rrect_prism(cx0, cx1, cy0, cy1, 39, 40, 1.6, MOD_D, taper_top=0.8)
        pm.box(cx0 + 2, cx1 - 2, cy0 + 3, cy1 - 3, 40, 40, MOD, material=MAT_SATIN)
        pm.box(cx0 + 1, cx0 + 2, (cy0 + cy1) // 2 - 1, (cy0 + cy1) // 2 + 1, 40, 41, BRASS, material=MAT_CHROME)
    # 角件（集装箱四个上角 + 下角）
    for (cx_, cy_) in ((7, 12), (7, 62), (43, 12), (43, 62)):
        pm.box(cx_ - 1, cx_ + 1, cy_ - 1, cy_ + 1, 37, 39, STEEL_D, material=MAT_SATIN)
        pm.box(cx_ - 1, cx_ + 1, cy_ - 1, cy_ + 1, 30, 32, STEEL_D, material=MAT_SATIN)
    # 起吊耳（四角上方的耳环）
    for (cx_, cy_) in ((9, 16), (9, 58), (41, 16), (41, 58)):
        pm.box(cx_, cx_ + 1, cy_, cy_ + 1, 39, 40, STEEL_L, material=MAT_CHROME)
    # 侧面拉紧锁扣（4 个/侧）
    for xc in (12, 20, 28, 36):
        for yy0 in (10, 65):
            pm.box(xc, xc + 1, yy0, yy0, 33, 36, STEEL_D, material=MAT_SATIN)
            pm.rgb[34, yy0, xc] = BRASS
    # 标准化快换接口（模块后壁 + 两侧圆形接口）
    for sgn in (-1, 1):
        yy_ = int(round(CY + sgn * 8))
        pm.cyl_x(yy_, 33.0, 2.4, 3, 5, MOD_DD, r_in=1.7, material=MAT_SATIN)            # 尾部冷却快插
        pm.cyl_x(yy_, 37.0, 1.8, 3, 5, MOD_DD, r_in=1.2, material=MAT_SATIN)            # 尾部电气快插
    for yy0, sgn in ((10, -1), (65, 1)):
        pm.cyl_y(39.5, 36.0, 2.0, yy0 - 1 if sgn < 0 else yy0, yy0 if sgn < 0 else yy0 + 1, STEEL_D, material=MAT_SATIN)
    # 阵营标记带：模块两侧 + 顶面一圈朱红识别带（唯一大面积阵营色）
    for side in ("l", "r"):
        paint_side_region(pm, side, 12, 14, 31, 37, FACTION, mat=MAT_MATTE)
    mt = np.ones((54, 3), dtype=bool)
    paint_top(pm, 15, 10, mt, FACTION, mat=MAT_MATTE)
    # 黄黑警示小条（模块后下缘）
    hazard(pm, 4, 5, 20, 55, 30, 31, AMBER, DARK, MAT_SATIN)

    pm.compute_cavity_ao(0.15)
    pm.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    pm.bevel_edges(1)
    parts.append(export_part(pm, OUT, "power_module", pivot=(25.0, CY, 29.0), axis=None))

    # =====================================================================
    # C. 常规双履带 + 4 个主动/诱导轮
    # =====================================================================
    wheels_x = (16.0, 38.0, 60.0, 82.0, 104.0, 120.0)
    for nm, (y0, y1) in (("track_l", (2, 11)), ("track_r", (64, 73))):
        tv = track_vol(W, L, H, y0, y1, x0=6, x1=130, zc=9.0, r_out=8.0, r_in=5.2,
                       wheels=wheels_x, wheel_r=4.2, colors=TRACK_COL)
        parts.append(export_part(tv, OUT, nm, pivot=(68.0, (y0 + y1) / 2.0, 9.0), axis=None))
    spk = {
        "sprocket_front_l": (122.0, 3, 10), "sprocket_rear_l": (14.0, 3, 10),
        "sprocket_front_r": (122.0, 65, 72), "sprocket_rear_r": (14.0, 65, 72),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=9.0, r_tip=5.0, r_root=3.9, colors=TRACK_COL)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, 9.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. 炮塔 turret（焊接多面体、棱角保守；z 轴旋转）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(46, 96, CY - 19, CY + 19, 29, 40, 7.0, G, taper_top=2.2, taper_bottom=1.0)
    # 前部两侧倾斜颊甲（保守多面体感）
    for sgn in (-1, 1):
        y0 = CY + sgn * 6
        y1 = CY + sgn * 18
        t.rrect_prism(86, 100, min(y0, y1), max(y0, y1), 30, 39, 3.0, G_L if sgn > 0 else G, taper_top=1.6)
    # 炮盾座（矩形焊接座）
    t.rrect_prism(94, 104, CY - 7, CY + 7, 30, 40, 2.5, G_D, taper_top=1.2)
    # 后部尾舱（保守方盒：储物箱 + APU）
    t.rrect_prism(34, 48, CY - 14, CY + 14, 29, 37, 3.5, G_D, taper_top=1.6)
    t.box(36, 46, int(CY - 12), int(CY - 1), 37, 38, G, material=MAT_SATIN)            # 尾舱左侧储物盖
    t.box(36, 46, int(CY + 2), int(CY + 12), 37, 38, G, material=MAT_SATIN)            # 右侧 APU 盖
    for yy_ in (CY - 12, CY - 6, CY, CY + 6, CY + 12):
        t.rgb[38, int(yy_), 36] = STEEL_D
    # 顶部焊接棱线 / 铆点（吊装耳 + 焊接纹）
    for xc in range(50, 96, 4):
        for yy_ in (int(CY - 17), int(CY + 17)):
            if t.occ[40, yy_, xc]:
                t.rgb[40, yy_, xc] = G_L if xc % 8 else G_D
    for (xc, yc) in ((52, CY - 14), (52, CY + 14), (84, CY - 14), (84, CY + 14)):
        dot_top(t, int(xc), int(yc), STEEL_L)
    # 炮塔顶部装甲板接缝（细线）
    for xc in (56, 70, 82):
        for yy_ in range(int(CY - 16), int(CY + 17)):
            if t.occ[40, yy_, xc]:
                t.rgb[40, yy_, xc] = G_D

    # 车长周视镜（炮塔左后：底座 + 玻璃鼓 + 顶盖）
    t.cyl_z(64, CY - 9, 3.0, 40, 42, G_D, material=MAT_SATIN)
    t.cyl_z(64, CY - 9, 2.6, 42, 46, GLASS_D, material=MAT_GLASS)
    t.cyl_z(64, CY - 9, 2.8, 46, 47, G, material=MAT_SATIN)
    t.cyl_z(64, CY - 9, 1.0, 47, 47, STEEL_L, material=MAT_CHROME)
    t.box(65, 66, int(CY - 10), int(CY - 9), 43, 45, CYAN_D, emissive=True, material=MAT_GLASS)  # 周视镜小窗
    # 装填手舱盖（右侧）
    t.rrect_prism(68, 80, CY + 3, CY + 14, 40, 41, 3.0, G_D, taper_top=1.0)
    t.box(70, 78, int(CY + 5), int(CY + 12), 41, 42, G, material=MAT_SATIN)
    t.box(78, 79, int(CY + 7), int(CY + 10), 42, 42, STEEL_D, material=MAT_SATIN)
    # 顶置激光测距仪（炮塔右前：双镜头）
    t.rrect_prism(80, 92, CY - 15, CY - 9, 40, 43, 2.0, G_D, taper_top=0.8)
    t.cyl_x(CY - 13.4, 41.6, 1.5, 92, 94, G_DD, material=MAT_SATIN)
    t.cyl_x(CY - 10.6, 41.6, 1.5, 92, 94, G_DD, material=MAT_SATIN)
    t.cyl_x(CY - 13.4, 41.6, 0.9, 94, 94, GLASS_D, material=MAT_GLASS, emissive=True)
    t.cyl_x(CY - 10.6, 41.6, 0.9, 94, 94, GLASS_D, material=MAT_GLASS, emissive=True)
    # 短天线 ×2（尾舱两角）
    t.box(38, 40, int(CY - 12), int(CY - 10), 38, 39, G_DD, material=MAT_SATIN)
    t.tube((39, CY - 11, 39), (39, CY - 11, 49), 0.55, STEEL_D, material=MAT_SATIN)
    t.tube((39, CY + 11, 39), (39, CY + 11, 46), 0.55, STEEL_D, material=MAT_SATIN)
    # 炮塔两侧：白色模板字「100」 + 朱红小星徽 + 扶手/烟幕发射器（保守 2×3）
    d100 = digits_mask("100", scale=2, gap=1)
    for side in ("l", "r"):
        paint_side(t, side, 52, 30, d100, WHITE_ST, mat=MAT_MATTE, chip=(146, 150, 138))
        paint_side(t, side, 84, 32, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=3)
        for k, (xc, zz_) in enumerate(((88, 37), (88, 35), (88, 33))):
            pass
    # 烟幕弹发射器（每侧 3 管，保守布置在炮塔前侧）
    for sgn in (-1, 1):
        for k, zz_ in enumerate((37.5, 35.5, 33.5)):
            yy_ = CY + sgn * (20.0 + 0.2 * k)
            t.cyl_x(yy_, zz_, 0.9, 90, 95, G_DD, material=MAT_SATIN)
            t.cyl_x(yy_, zz_, 0.6, 95, 96, DARK, material=MAT_MATTE)
    # 侧面扶手
    for sgn in (-1, 1):
        t.tube((54, CY + sgn * 19.4, 38.2), (70, CY + sgn * 19.4, 38.2), 0.55, STEEL_D, material=MAT_CHROME)

    t.compute_cavity_ao(0.15)
    t.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.94)
    t.bevel_edges(1)
    parts.append(export_part(t, OUT, "turret", pivot=(70.0, CY, 29.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. 矩形双轨电磁炮 gun（父 turret；y 轴俯仰，负角 = 抬起）
    # =====================================================================
    g = VoxelVolume(W, L, H)
    # 炮根套筒（矩形加强套，与炮盾衔接）
    g.rrect_prism(96, 112, CY - 6, CY + 6, 30, 38, 2.5, G_D, taper_top=1.0)
    g.box(98, 110, int(CY - 6), int(CY - 6), 32, 36, G, material=MAT_SATIN)
    g.box(98, 110, int(CY + 6), int(CY + 6), 32, 36, G, material=MAT_SATIN)
    for xc in (100, 105, 110):
        g.box(xc, xc + 1, int(CY - 7), int(CY + 7), 31, 37, G_L, material=MAT_SATIN)
        g.rgb[37, int(CY - 7), xc] = STEEL_D
        g.rgb[37, int(CY + 7), xc] = STEEL_D
    # 矩形双轨（两根矩形轨梁 + 中央间隙，x 110..146）
    X0, X1 = 110, 146
    for sgn in (-1, 1):
        ya, yb = CY + sgn * 2.4, CY + sgn * 5.4
        ylo, yhi = int(round(min(ya, yb))), int(round(max(ya, yb)))
        g.box(X0, X1, ylo, yhi, 31, 36, STEEL_D, material=MAT_SATIN)
        g.box(X0, X1, ylo, ylo, 35, 35, G_L, material=MAT_SATIN)          # 上棱受光
        g.box(X0, X1, yhi, yhi, 35, 35, G_L, material=MAT_SATIN)
        # 普通加强套（每 9 一格，灰绿套环）
        for xc in range(112, 144, 9):
            g.box(xc, xc + 2, ylo - 1, yhi + 1, 30, 37, G, material=MAT_SATIN)
            g.rgb[37, ylo, xc] = G_L
            g.rgb[37, yhi, xc + 2] = G_D
        # 顶部散热肋（每 4 一格短肋）
        for xc in range(114, 144, 4):
            g.box(xc, xc, ylo, yhi, 37, 37, G_D, material=MAT_SATIN)
            g.rgb[37, yhi, xc] = G_L
        # 内侧轨道面（暗钢 + 细导流槽）
        yin = yhi if sgn < 0 else ylo
        g.box(X0, X1, yin, yin, 32, 35, STEEL, material=MAT_CHROME)
        for xc in range(112, 146, 2):
            g.rgb[33, yin, xc] = CYAN_D
    # 中央间隙：低矮芯梁 + 强化连接箍
    g.box(108, 144, int(CY - 1), int(CY + 1), 32, 33, G_DD, material=MAT_SATIN)
    for xc in (120, 132):
        g.box(xc, xc + 1, int(CY - 2), int(CY + 2), 31, 35, G_D, material=MAT_SATIN)
    # 炮口简单制退框架（方框式，不夸张）
    g.box(146, 150, int(CY - 7), int(CY - 6), 29, 38, G_D, material=MAT_SATIN)
    g.box(146, 150, int(CY + 6), int(CY + 7), 29, 38, G_D, material=MAT_SATIN)
    g.box(146, 150, int(CY - 6), int(CY + 6), 37, 38, G_D, material=MAT_SATIN)
    g.box(146, 150, int(CY - 6), int(CY + 6), 29, 30, G_D, material=MAT_SATIN)
    for xc in (147, 149):
        g.box(xc, xc, int(CY - 2), int(CY + 2), 36, 36, STEEL_D, material=MAT_SATIN)
        g.box(xc, xc, int(CY - 2), int(CY + 2), 31, 31, STEEL_D, material=MAT_SATIN)
    g.box(150, 150, int(CY - 7), int(CY - 6), 37, 38, STEEL_L, material=MAT_CHROME)
    g.box(150, 150, int(CY + 6), int(CY + 7), 37, 38, STEEL_L, material=MAT_CHROME)

    g.compute_cavity_ao(0.14)
    g.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    g.bevel_edges(1)
    parts.append(export_part(g, OUT, "gun", parent="turret", pivot=(98.0, CY, 34.0), axis="y", limits=(-18.0, 8.0)))

    # =====================================================================
    # F. 机枪（aa_mount + aa_barrel，简化保守的重机枪）
    # =====================================================================
    am = VoxelVolume(W, L, H)
    ax0, ay0 = 76.0, CY + 10.0
    am.cyl_z(ax0, ay0, 2.4, 40, 42, G_DD, material=MAT_SATIN)
    am.box(int(ax0) - 2, int(ax0) + 2, int(ay0) - 2, int(ay0) + 2, 42, 45, G_D, material=MAT_SATIN)
    am.box(int(ax0) - 3, int(ax0) - 1, int(ay0) - 4, int(ay0) - 2, 42, 45, G_DD, material=MAT_SATIN)  # 弹药箱
    am.cyl_y(ax0, 46.0, 1.4, int(ay0 - 3), int(ay0 + 3), STEEL_D, material=MAT_SATIN)
    am.compute_cavity_ao(0.14)
    am.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    am.bevel_edges(1)
    parts.append(export_part(am, OUT, "aa_mount", parent="turret", pivot=(ax0, ay0, 41.0), axis="z", limits=(-150.0, 150.0)))

    ab = VoxelVolume(W, L, H)
    bz = 46.0
    ab.box(int(ax0) - 5, int(ax0) + 5, int(ay0 - 2), int(ay0 + 2), 44, 47, STEEL_D, material=MAT_SATIN)
    ab.box(int(ax0) - 5, int(ax0) - 3, int(ay0 - 2), int(ay0 + 2), 45, 47, G_DD, material=MAT_SATIN)
    ab.cyl_x(ay0, bz, 1.5, int(ax0) + 5, int(ax0) + 15, STEEL_D, material=MAT_SATIN)
    for xc in range(int(ax0) + 6, int(ax0) + 14, 3):
        ab.cyl_x(ay0, bz, 1.5, xc, xc, DARK, r_in=1.0, material=MAT_MATTE)
    ab.cyl_x(ay0, bz, 0.8, int(ax0) + 15, int(ax0) + 25, STEEL_L, material=MAT_CHROME)
    ab.cyl_x(ay0, bz, 1.2, int(ax0) + 24, int(ax0) + 27, STEEL_D, material=MAT_SATIN)
    ab.box(int(ax0) + 20, int(ax0) + 21, int(ay0 - 1), int(ay0 + 1), 47, 47, STEEL_D, material=MAT_SATIN)
    ab.compute_cavity_ao(0.14)
    ab.shade_surface(warm_top=1.12, cool_shadow=0.84, z_ao_min=0.95)
    ab.bevel_edges(1)
    parts.append(export_part(ab, OUT, "aa_barrel", parent="aa_mount", pivot=(ax0, ay0, bz), axis="y", limits=(-30.0, 25.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank t100 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()