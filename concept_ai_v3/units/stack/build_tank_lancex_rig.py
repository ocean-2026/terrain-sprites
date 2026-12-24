#!/usr/bin/env python3
"""长矛-X 隐身电磁狙击坦克（精锐体系作战平台）→ 精灵切片 sprite-stacking rig。

概念：高成本精锐装备。低矮楔形车体 + 多面体隐身装甲（边缘锐利、外露管线极少）；聚变舱紧凑藏在车体后部，
外部只有扁平液冷散热板与磁屏蔽格栅；无人多面体小炮塔集成相控阵雷达面板、光电桅杆（可旋转）、
激光告警器、主动防护拦截弹发射器、嵌入式传感器窗口、模块化装甲块；细长电磁轨道炮（分段冷却套 +
磁屏蔽层 + 低信号炮口制退/消焰结构，炮根与炮塔高度融合）；宽履带 + 全包覆侧裙 + 轻量化悬挂；
车体四周近距防卫传感器与小型拦截装置；低对比度灰蓝/炭黑数码迷彩；标识小而克制（淡灰「X-01」），
车首与炮塔有精锐部队徽记（阵营标记色：朱红 FACTION 菱形矛徽，仅此两处）。

车头朝 +x，画布 152×78×52，关于 y=38.5 镜像。
零件（11）：hull · track_l/r · sprocket_front/rear_l/r · turret(z) · gun(y, 父 turret) · eo_mast(z, 父 turret)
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
    exposed, paint_side, paint_front, paint_top, paint_side_region, dot_top,
    digits_mask, track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_lancex_rig"
W, L, H = 152, 78, 52
CY = 38.5

# ---------------- 色板：亮色铝蓝 / 柔和石板蓝数码迷彩 + 朱红阵营标记色 ----------------
CB = (126, 148, 170)            # 铝蓝主色（亮色系）
CB_L = (156, 176, 196)          # 浅铝蓝
CB_D = (98, 116, 138)           # 深铝蓝
CHAR = (70, 84, 100)            # 柔和石板蓝（原炭黑提亮）
CHAR_L = (92, 106, 122)
CHAR_D = (52, 64, 78)
CB_DD = (40, 50, 62)
STEEL = (150, 160, 172)
STEEL_D = (98, 108, 122)
STEEL_L = (204, 212, 222)
COPPER = (168, 112, 70)         # 内轨铜面（极少露出）
WHITE_ST = (236, 240, 244)      # 浅白小号识别字（低可视度）
FACTION = (206, 66, 50)         # 阵营标记色：朱红（仅精锐徽记）
FACTION_HI = (232, 112, 88)
FACTION_LO = (150, 46, 36)
CYAN_D = (52, 118, 132)         # 传感器暗青光
CYAN = (104, 208, 228)          # 少量传感器/光学镜头发光
AMBER = (230, 170, 60)
RED_EM = (236, 70, 52)
GLASS_D = (18, 26, 34)
GLASS_B = (40, 74, 96)
RUBBER = (26, 28, 32)
RUBBER_HI = (58, 62, 68)
LINK = (50, 54, 60)
DARK = (16, 18, 22)
TRACK_COL = dict(link=LINK, rubber=RUBBER, rubber_hi=RUBBER_HI, steel_d=STEEL_D, steel_l=STEEL_L,
                 edge=(76, 82, 90), dark_wheel=(30, 34, 40), ring=(88, 94, 102), cap=(70, 96, 112),
                 MAT_MATTE=MAT_MATTE, MAT_SATIN=MAT_SATIN, MAT_CHROME=MAT_CHROME)

# 精锐部队徽记：菱形矛徽 9×9（朱红）
ELITE9 = [
    "....#....",
    "...###...",
    "..#.#.#..",
    ".#..#..#.",
    "#...#...#",
    ".#..#..#.",
    "..#.#.#..",
    "...###...",
    "....#....",
]
ELITE_MASK = np.array([[c == "#" for c in r] for r in ELITE9], dtype=bool)
ELITE7 = [
    "...#...",
    "..###..",
    ".##.##.",
    "###.###",
    ".##.##.",
    "..###..",
    "...#...",
]
ELITE7_MASK = np.array([[c == "#" for c in r] for r in ELITE7], dtype=bool)


def digital_camo(vol, seed=1):
    """低对比度灰蓝/炭黑数码迷彩：只在盔甲底色 voxel 上按 2vx 块替换，不改金属/玻璃/发光。"""
    ex = exposed(vol)
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W].astype(np.uint32)
    h = ((xx // 2) * np.uint32(73856093)) ^ ((yy // 2) * np.uint32(19349663)) ^ ((zz // 2) * np.uint32(83492791)) ^ np.uint32(seed * 2654435)
    h = (h * np.uint32(2654435761)) & np.uint32(0xFFFFFFFF)
    r = (h >> np.uint32(16)) % np.uint32(100)
    rgb = vol.rgb
    is_base = np.all(rgb == np.array(CB, dtype=np.uint8), axis=-1) & ex
    is_light = np.all(rgb == np.array(CB_L, dtype=np.uint8), axis=-1) & ex
    is_dark = np.all(rgb == np.array(CB_D, dtype=np.uint8), axis=-1) & ex
    # 主色：55% 保持 / 15% 浅 / 25% 深 / 5% 炭黑
    rgb[is_base & (r >= 52) & (r < 66)] = CB_L
    rgb[is_base & (r >= 66) & (r < 90)] = CB_D
    rgb[is_base & (r >= 90)] = CHAR
    # 浅色：40% 保持 / 35% 变主色 / 20% 深 / 5% 炭黑
    rgb[is_light & (r < 16)] = CHAR
    rgb[is_light & (r >= 16) & (r < 34)] = CB_D
    rgb[is_light & (r >= 34) & (r < 68)] = CB
    rgb[is_light & (r >= 68) & (r < 82)] = CB_L
    # 深色：55% 保持 / 20% 主色 / 20% 炭黑 / 5% 浅
    rgb[is_dark & (r < 22)] = CB
    rgb[is_dark & (r >= 22) & (r < 44)] = CHAR
    rgb[is_dark & (r >= 44) & (r < 50)] = CB_L
    return vol


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. 车体 hull（低矮楔形 + 多面体隐身装甲）
    # =====================================================================
    h = VoxelVolume(W, L, H)
    h.rrect_prism(4, 130, 10, 68, 7, 17, 4.5, CHAR, taper_bottom=1.2)                    # 低矮车腹
    h.box(8, 124, 24, 54, 7, 7, CB_DD, material=MAT_MATTE)
    h.rrect_prism(3, 134, 8, 70, 14, 20, 5.0, CB_D, taper_bottom=2.5, taper_top=1.2)     # 车体中层（侧面外扩）
    # 楔形上装甲：z 19..28 逐层前收，削角大（141 → 98），层间色带模拟多面体折面
    for z in range(19, 29):
        xf = 141.0 - 4.8 * (z - 19)
        hw = 30.0 - 0.6 * (z - 19)
        band = CB_L if z >= 25 else (CB if z >= 22 else CB_D)
        h.rrect_prism(8, xf, CY - hw, CY + hw, z, z, 6.0, band, material=MAT_SATIN)
    # 楔形鼻棱亮线（隐身折线）
    for z in range(19, 29):
        xf = int(round(141.0 - 4.8 * (z - 19)))
        h.rgb[z, int(round(CY)), xf] = CB_L
        for sgn in (-1, 1):
            h.rgb[z, int(round(CY + sgn * (30.0 - 0.6 * (z - 19)))), xf] = CHAR_D
    # 首部两侧折面（多面体边线）
    for sgn in (-1, 1):
        for k, x0_ in enumerate((112, 122)):
            for z in range(20, 28):
                xf = 141.0 - 4.8 * (z - 19)
                if x0_ <= xf:
                    yy_ = int(round(CY + sgn * (30.0 - 0.6 * (z - 19) - 3.0)))
                    h.rgb[z, yy_, min(x0_, int(xf))] = CB_L if sgn > 0 else CB_D

    # 后部紧凑聚变舱：扁平液冷散热板（顶面）+ 磁屏蔽格栅（低调、齐平）
    for (px0, px1) in ((10, 22), (24, 36)):
        h.box(px0, px1, 14, 63, 29, 29, CB_D, material=MAT_SATIN)
        for yy_ in range(15, 63, 2):
            h.box(px0, px1, yy_, yy_, 29, 29, CB_L if yy_ % 4 == 1 else CB, material=MAT_SATIN)
    h.box(12, 34, 30, 62, 29, 30, CB_DD, material=MAT_SATIN)                             # 磁屏蔽格栅底
    for xx_ in range(13, 34, 3):
        h.box(xx_, xx_, 31, 61, 30, 30, CB, material=MAT_SATIN)
    for yy_ in range(31, 62, 3):
        h.box(13, 33, yy_, yy_, 30, 30, CB, material=MAT_SATIN)
    h.box(14, 32, 32, 60, 30, 30, CHAR_D, material=MAT_SATIN)                            # 格栅内腔（上一步格线重新压回）
    for xx_ in range(14, 33, 3):
        h.box(xx_, xx_, 32, 60, 30, 30, CB_L if xx_ % 2 == 0 else CB, material=MAT_SATIN)
    for yy_ in range(32, 61, 3):
        h.box(14, 32, yy_, yy_, 30, 30, CB, material=MAT_SATIN)

    # 车首近距防卫传感器 ×4（两角小玻璃窗 + 暗青发光点）
    for sgn in (-1, 1):
        h.box(128, 131, int(CY + sgn * 24), int(CY + sgn * 24) + 2, 20, 22, GLASS_D, material=MAT_GLASS)
        h.rgb[21, int(CY + sgn * 24) + 1, 131] = CYAN
        h.emi[21, int(CY + sgn * 24) + 1, 131] = True
    # 车体四周近距防卫传感器（全包覆侧裙上的嵌入式小窗，每侧 4 个）+ 小型拦截装置（车尾两角）
    for sgn, ysk in ((-1, 1), (1, 76)):
        for sx_ in (30, 64, 98, 122):
            yy_ = ysk - 1 if sgn < 0 else ysk + 1
            h.box(sx_, sx_ + 3, yy_, yy_, 17, 18, GLASS_D, material=MAT_GLASS)
            h.rgb[18, yy_, sx_ + 1] = CYAN_D
            h.rgb[17, yy_, sx_ + 2] = CYAN_D
    for sgn, (ya, yb) in ((-1, (2, 8)), (1, (69, 75))):
        h.rrect_prism(8, 18, ya, yb, 18, 24, 2.0, CHAR_L, taper_top=1.4)                 # 拦截弹发射箱（车尾两角）
        for xx_ in (10, 13, 16):
            h.box(xx_, xx_, ya + 2, ya + 4, 24, 24, DARK, material=MAT_MATTE)
            h.box(xx_, xx_, yb - 4, yb - 2, 24, 24, DARK, material=MAT_MATTE)

    # 拖曳钩（车尾隐藏式）+ 尾部低信号排气口 + 尾灯
    for sgn in (-1, 1):
        h.box(1, 3, int(CY + sgn * 12), int(CY + sgn * 12) + 1, 9, 11, STEEL_D, material=MAT_SATIN)
        h.box(2, 4, int(CY + sgn * 22), int(CY + sgn * 22) + 3, 18, 20, CHAR_D, material=MAT_SATIN)
        h.box(1, 2, int(CY + sgn * 27), int(CY + sgn * 27) + 1, 22, 23, RED_EM, emissive=True, material=MAT_GLASS)

    # 全包覆侧裙（多面体折板分段：上缘斜切 + 面板折线；底部留出履带下缘）
    segs = [(10, 29), (31, 50), (52, 71), (73, 92), (94, 113), (115, 134)]
    for si, (xa, xb) in enumerate(segs):
        for side, ys, zt in (("l", (0, 1), 24), ("r", (76, 77), 24)):
            h.box(xa, xb, ys[0], ys[1], 9, zt, CB if si % 2 == 0 else CB_D, material=MAT_SATIN)
            h.box(xa, xb, ys[0], ys[1], zt, zt, CB_L, material=MAT_SATIN)                # 上折边
            # 斜切上角（前后端各收 2 层，形成折面）
            for k in range(3):
                if side == "l":
                    for yy_ in (0, 1):
                        h.occ[zt - k, yy_, xa + k] = False
                        h.occ[zt - k, yy_, xb - k] = False
                else:
                    for yy_ in (76, 77):
                        h.occ[zt - k, yy_, xa + k] = False
                        h.occ[zt - k, yy_, xb - k] = False
            # 面板折线（斜向亮线）
            for xx_ in range(xa + 2, xb - 1):
                zz_ = 12 + ((xx_ - xa) * 8) // max(1, (xb - xa))
                h.rgb[zz_, ys[1] if side == "l" else ys[0], xx_] = CB_L if si % 2 else CB_D
                h.rgb[zz_ + 1, ys[1] if side == "l" else ys[0], xx_] = CB_D if si % 2 else CB

    # 车首近防卫传感器（楔形鼻上的小方形阵列）
    for sgn in (-1, 1):
        h.box(132, 134, int(CY + sgn * 12), int(CY + sgn * 12) + 2, 20, 21, GLASS_D, material=MAT_GLASS)
        h.rgb[20, int(CY + sgn * 12) + 1, 134] = CYAN
        h.emi[20, int(CY + sgn * 12) + 1, 134] = True

    digital_camo(h, seed=3)
    h.compute_cavity_ao(0.15)
    h.shade_surface(warm_top=1.14, cool_shadow=0.82, z_ao_min=0.94)
    h.bevel_edges(1)
    # 车首精锐部队徽记（朱红菱形矛徽，平贴在首上斜甲顶部，小而克制）
    paint_top(h, 128, int(CY) - 4, ELITE_MASK, FACTION, mat=MAT_MATTE)
    # 低可视度淡灰小编号「X-01」（贴在第三块全包覆侧裙上）
    dx = digits_mask("X-01", scale=1, gap=1)
    for side in ("l", "r"):
        paint_side(h, side, 96, 13, dx, WHITE_ST, mat=MAT_MATTE)
    parts.append(export_part(h, OUT, "hull", pivot=(70.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 宽履带 + 4 个轻量化主动/诱导轮
    # =====================================================================
    wheels_x = (18.0, 39.0, 60.0, 81.0, 102.0, 120.0)
    for nm, (y0, y1) in (("track_l", (2, 11)), ("track_r", (66, 75))):
        tv = track_vol(W, L, H, y0, y1, x0=5, x1=131, zc=9.0, r_out=8.2, r_in=5.6,
                       wheels=wheels_x, wheel_r=3.8, colors=TRACK_COL)
        parts.append(export_part(tv, OUT, nm, pivot=(68.0, (y0 + y1) / 2.0, 9.0), axis=None))
    spk = {
        "sprocket_front_l": (123.0, 3, 10), "sprocket_rear_l": (13.0, 3, 10),
        "sprocket_front_r": (123.0, 67, 74), "sprocket_rear_r": (13.0, 67, 74),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=9.0, r_tip=5.0, r_root=3.8, colors=TRACK_COL)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, 9.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # C. 无人多面体小炮塔 turret（z 轴旋转，pivot = 座圈中心）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(54, 96, CY - 13, CY + 13, 28, 35, 5.0, CB, taper_top=2.8, taper_bottom=0.8)   # 低矮多面体主体
    t.rrect_prism(88, 102, CY - 8, CY + 8, 28, 34, 2.5, CB_D, taper_top=1.8)                    # 炮根融合段（与炮塔高度融合）
    for sgn in (-1, 1):
        y0, y1 = (CY + sgn * 13, CY + sgn * 14)
        ylo, yhi = int(round(min(y0, y1))), int(round(max(y0, y1)))
        # 模块化装甲块 ×3（炮塔两侧，贴身外挂）
        for k, (xa, xb) in enumerate(((57, 66), (68, 77), (79, 88))):
            t.box(xa, xb, ylo, yhi, 29, 35, CB_D if k % 2 == 0 else CHAR_L, material=MAT_SATIN)
            t.rgb[35, yhi if sgn > 0 else ylo, xa + 1] = CB_L
            t.rgb[35, yhi if sgn > 0 else ylo, xb - 1] = CB_L
            t.rgb[31, yhi if sgn > 0 else ylo, xa + 3] = STEEL_D                      # 固定螺栓
            t.rgb[31, yhi if sgn > 0 else ylo, xb - 3] = STEEL_D
        # 嵌入式传感器窗口（侧面，暗青青光）
        yy_ = yhi + 1 if sgn > 0 else ylo - 1
        t.box(69, 76, yy_, yy_, 31, 32, GLASS_D, material=MAT_GLASS)
        t.rgb[31, yy_, 70] = CYAN_D
        t.rgb[32, yy_, 74] = CYAN_D
        t.emi[31, yy_, 70] = True
    # 顶部削角与折面线
    for xc in range(58, 94, 4):
        for yy_ in (int(CY - 10), int(CY + 10)):
            if t.occ[35, yy_, xc]:
                t.rgb[35, yy_, xc] = CB_L if xc % 8 else CB_D
    # 相控阵雷达面板（顶面后段：八角扁平板 + 阵元点阵）
    t.rrect_prism(57, 75, CY - 9, CY + 9, 35, 37, 3.6, CB_D, taper_top=1.0)
    for xx_ in range(60, 73, 2):
        for yy_ in range(int(CY - 6), int(CY + 7), 2):
            if t.occ[37, yy_, xx_]:
                t.rgb[37, yy_, xx_] = CB_L if (xx_ + yy_) % 4 == 0 else CB
    # 激光告警器 ×4（顶面四角的小黑穹顶）
    for (lx, ly) in ((60, CY - 11), (60, CY + 11), (86, CY - 11), (86, CY + 11)):
        t.cyl_z(lx, ly, 1.3, 35, 36, GLASS_D, material=MAT_GLASS)
        t.rgb[36, int(round(ly)), int(lx)] = CYAN_D
    # 主动防护拦截弹发射器 ×4（炮塔后部两侧，各 2 组 2×2 发射筒，筒口朝后上）
    for sgn in (-1, 1):
        ya, yb = (CY + sgn * 6, CY + sgn * 12)
        ylo, yhi = int(round(min(ya, yb))), int(round(max(ya, yb)))
        t.rrect_prism(46, 55, ylo, yhi, 30, 37, 1.8, CHAR_L, taper_top=1.2)
        for yy_ in (ylo + 1, yhi - 1):
            for zz_ in (32, 35):
                t.box(45, 46, yy_, yy_, zz_, zz_, CHAR_D, material=MAT_MATTE)          # 筒口
                t.rgb[34 if zz_ == 32 else 35, yy_, 45] = STEEL_D
    # 尾部低矮通信天线 ×2（短刀形）
    for (ax_, ay_) in ((52, CY - 9), (52, CY + 9)):
        t.box(ax_, ax_ + 1, int(ay_), int(ay_), 35, 42, STEEL_D, material=MAT_SATIN)
    digital_camo(t, seed=11)
    t.compute_cavity_ao(0.14)
    t.shade_surface(warm_top=1.14, cool_shadow=0.82, z_ao_min=0.94)
    t.bevel_edges(1)
    # 数码迷彩之后再画精锐部队徽记（朱红菱形矛徽 7×7，居中贴在第三块模块化装甲块平面，保持克制清晰）
    for side in ("l", "r"):
        paint_side(t, side, 80, 29, ELITE7_MASK, FACTION, mat=MAT_MATTE)
    parts.append(export_part(t, OUT, "turret", pivot=(70.0, CY, 28.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. 光电桅杆 eo_mast（父 turret；z 轴可旋转：伸缩杆 + 球形光电头 + 镜头）
    # =====================================================================
    em = VoxelVolume(W, L, H)
    ex_, ey_ = 64.0, CY + 5.0
    em.cyl_z(ex_, ey_, 1.6, 35, 37, CB_DD, material=MAT_SATIN)                        # 底座环
    em.cyl_z(ex_, ey_, 1.0, 37, 41, STEEL_D, material=MAT_SATIN)                      # 伸缩杆
    em.cyl_z(ex_, ey_, 2.4, 41, 46, GLASS_D, material=MAT_GLASS)                      # 光电头球罩（下半玻璃）
    em.cyl_z(ex_, ey_, 2.4, 46, 47, CB_D, material=MAT_SATIN)                         # 顶盖
    em.cyl_z(ex_, ey_, 1.2, 47, 47, STEEL_L, material=MAT_CHROME)
    # 前向光学窗口（朝 +x）
    em.box(int(ex_) + 2, int(ex_) + 3, int(ey_) - 1, int(ey_) + 1, 43, 45, GLASS_B, material=MAT_GLASS)
    em.rgb[44, int(ey_), int(ex_) + 3] = CYAN
    em.emi[44, int(ey_), int(ex_) + 3] = True
    em.rgb[43, int(ey_), int(ex_) + 3] = CYAN_D
    em.rgb[45, int(ey_), int(ex_) + 3] = CYAN_D
    # 侧向激光测距小窗
    em.box(int(ex_) - 1, int(ex_) + 1, int(ey_) - 3, int(ey_) - 3, 44, 44, GLASS_D, material=MAT_GLASS)
    em.compute_cavity_ao(0.12)
    em.shade_surface(warm_top=1.14, cool_shadow=0.82, z_ao_min=0.95)
    parts.append(export_part(em, OUT, "eo_mast", parent="turret", pivot=(ex_, ey_, 35.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. 细长电磁轨道炮 gun（父 turret；y 轴俯仰，负角 = 抬起）
    # =====================================================================
    g = VoxelVolume(W, L, H)
    # 炮根融合段（流线楔形套，与炮盾无缝衔接）
    g.rrect_prism(94, 112, CY - 4.5, CY + 4.5, 29, 36, 2.2, CB_D, taper_top=1.4)
    g.box(98, 110, int(CY - 4), int(CY - 4), 31, 34, CB, material=MAT_SATIN)
    g.box(98, 110, int(CY + 4), int(CY + 4), 31, 34, CB, material=MAT_SATIN)
    for xc in (100, 106, 111):
        g.box(xc, xc + 1, int(CY - 5), int(CY + 5), 30, 36, CHAR_L, material=MAT_SATIN)
    # 细长双轨（y 36..37 与 40..41，中央 2 间隙，x 110..144）
    X0, X1 = 110, 144
    for sgn in (-1, 1):
        ya, yb = CY + sgn * 1.5, CY + sgn * 3.5
        ylo, yhi = int(round(min(ya, yb))), int(round(max(ya, yb)))
        g.box(X0, X1, ylo, yhi, 31, 34, STEEL_D, material=MAT_SATIN)
        g.box(X0, X1, ylo, yhi, 35, 35, CHAR, material=MAT_SATIN)                   # 顶部磁屏蔽层（炭黑）
        g.box(X0, X1, ylo, ylo, 35, 35, CHAR_L, material=MAT_SATIN)
        g.box(X0, X1, yhi, yhi, 35, 35, CHAR_L, material=MAT_SATIN)
        g.box(X0, X1, ylo, yhi, 30, 30, CHAR_D, material=MAT_SATIN)                 # 底部磁屏蔽层
        # 分段冷却套（每 8 一格，略粗的浅灰蓝套环）
        for xc in range(112, 142, 8):
            g.box(xc, xc + 2, ylo - 1, yhi + 1, 30, 35, CB, material=MAT_SATIN)
            g.rgb[35, yhi if sgn > 0 else ylo, xc] = CB_L
            g.rgb[31, ylo - 1 if sgn < 0 else yhi + 1, xc + 1] = CB_D
        # 内侧加速轨（铜面，只露一线）
        yin = yhi if sgn < 0 else ylo
        g.box(X0, X1, yin, yin, 32, 33, COPPER, material=MAT_CHROME)
        for xc in range(112, 144, 3):
            g.rgb[32, yin, xc] = CYAN_D
            g.rgb[33, yin, xc] = CYAN_D
    # 中央间隙：暗色芯梁 + 连接箍
    g.box(108, 144, int(CY - 1), int(CY + 1), 32, 33, CHAR_D, material=MAT_SATIN)
    for xc in (120, 132):
        g.box(xc, xc + 1, int(CY - 2), int(CY + 2), 31, 34, CHAR_L, material=MAT_SATIN)
    # 与炮塔融合的根部加强肋（前后渐收）
    for xc in (104, 108):
        g.box(xc, xc + 1, int(CY - 5), int(CY + 5), 29, 36, CB_D, material=MAT_SATIN)
    # 炮口：低信号特征消焰/制退结构（锥形收敛 + 侧向小排气孔，无大框架）
    g.box(144, 150, int(CY - 4), int(CY + 4), 30, 35, CHAR, material=MAT_SATIN)     # 消焰器本体
    g.box(144, 146, int(CY - 5), int(CY + 5), 30, 35, CB_D, material=MAT_SATIN)     # 根部过渡环
    g.box(148, 150, int(CY - 3), int(CY + 3), 31, 34, CHAR_D, material=MAT_SATIN)   # 收敛段
    g.box(150, 151, int(CY - 2), int(CY + 2), 32, 33, DARK, material=MAT_MATTE)     # 炮口内膛
    for xc in (146, 148):
        for sgn in (-1, 1):
            g.box(xc, xc, int(CY + sgn * 4), int(CY + sgn * 5), 32, 33, DARK, material=MAT_MATTE)  # 侧向排气孔
            g.box(xc, xc, int(CY + sgn * 4), int(CY + sgn * 5), 32, 33, DARK, material=MAT_MATTE)

    digital_camo(g, seed=5)
    g.compute_cavity_ao(0.14)
    g.shade_surface(warm_top=1.14, cool_shadow=0.82, z_ao_min=0.95)
    g.bevel_edges(1)
    parts.append(export_part(g, OUT, "gun", parent="turret", pivot=(99.0, CY, 33.0), axis="y", limits=(-14.0, 6.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank lancex rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()