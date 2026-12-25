#!/usr/bin/env python3
"""K-90「雷枷」电磁线圈巨炮（COIL SIEGE GUN）→ 精灵切片 sprite-stacking rig。

设计（父代理亲自设计，2026-12-25）：
  定位  超远程攻城自行线圈炮（玻璃大炮）：9 级同轴驱动线圈把电枢逐级加速到高超音速，
        一发入魂、射速极慢；车体是「会走的脉冲发电站 + 巨炮」。
  造型理论（coilgun / 多级同步感应线圈加速器）：
    · 炮身 = 炮尾脉冲耦合块（Marx 脉冲形成网络）→ 后段复进套筒 → 10 级驱动线圈（每级：亮铝外护环 +
      内嵌发光衬环 + 级间铜绕组 + 钢卡箍）→ 炮口聚能环 → 四叉放电爪（上下左右四爪，尖端紫电）。
    · 长径比极大（身管 ≈ 车长 65%）,炮口伸出车首 26 体素，一眼即可辨认「电磁线圈巨炮」。
    · 炮架 = 回转座圈 + 双耳轴颊板（A 形炮架）+ 耳轴毂；俯仰 −2°..+30°。
    · 车尾 = 脉冲电源舱：6 根横置超级电容罐（青色分段环带）+ 汇流母线 + 百叶散热，
      侧板涂黄黑 hazard；车尾两角液压驻锄（开火时放下吸后坐）。
    · 车体亮铝蓝主装甲 AL_B(166,180,196)，炭黑只做格栅/腔体/数字迷彩小块；阵营色位 = 侧裙中段
      朱红识别条（FACTION）+ 炮塔颊板识别条，可整体换色；白字模板「K-90」。
  零件（9）：hull · turret(z, ±180°) · gun(y, −2..+30°) · track_l · track_r ·
            sprocket_front_l / sprocket_rear_l / sprocket_front_r / sprocket_rear_r (y, ±180°)
  车头朝 +x；画布 208×112×92；炮管中心 z=62，耳轴 (106, CY, 62)，回转中心 (112, CY, 46)。
"""
import math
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
    exposed, hazard, paint_side, paint_front, dot_top, text_mask, track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_coilgun_rig"
W, L, H = 212, 112, 92
CY = (L - 1) / 2.0              # 55.5
TRK_X0, TRK_X1, TRK_ZC = 12, 170, 10.5
TRK_RO, TRK_RI = 10.0, 7.0
WHEELS = (28, 44, 60, 76, 92, 108, 124, 140, 156)

# ---------------- 亮铝蓝主装甲家族（比 C-67 更亮一档，苏联/通用重工） ----------------
AL_B = (148, 164, 182)
AL_BL = (176, 190, 206)
AL_L = (204, 214, 226)
AL_D = (114, 130, 150)
AL_DD = (80, 94, 112)
CHAR = (56, 62, 72)
CHAR_L = (82, 90, 102)
SLATE = (104, 120, 138)
STEEL = (180, 188, 196)
STEEL_L = (226, 232, 238)
STEEL_D = (120, 128, 140)
GLASS = (22, 30, 40)
DARK = (14, 18, 22)
RUBBER = (34, 36, 42)
RUBBER_HI = (70, 74, 84)
LINK = (62, 66, 74)
GOLD = (178, 134, 70)            # 铜绕组
GOLD_D = (122, 90, 48)
GOLD_L = (226, 184, 104)
COIL_E = (64, 196, 244)          # 驱动线圈辉光（青）
COIL_E2 = (40, 110, 156)         # 未点亮段
COIL_V = (152, 104, 252)         # 脉冲紫电（偶数级 / 炮口爪尖）
PLASMA = (196, 138, 255)
AMBER = (250, 182, 66)
CYAN = (98, 212, 240)
LAMP = (252, 244, 220)
WHITE_PAINT = (222, 230, 236)
FACTION = (206, 72, 60)          # 阵营色位（侧裙 / 炮架识别条，朱红）
FACTION_D = (150, 46, 40)
TARP = (94, 106, 100)
TARP_D = (64, 76, 72)
WOOD = (122, 100, 72)
WOOD_D = (84, 68, 50)
JERRY = (96, 108, 92)
JERRY_D = (66, 76, 64)

TCOL = {
    "link": LINK, "rubber": RUBBER, "rubber_hi": RUBBER_HI,
    "steel_d": STEEL_D, "steel_l": STEEL_L, "edge": (88, 94, 102),
    "dark_wheel": (40, 44, 50), "ring": (110, 118, 128), "cap": CYAN,
    "MAT_MATTE": MAT_MATTE, "MAT_SATIN": MAT_SATIN, "MAT_CHROME": MAT_CHROME,
}

# 线圈徽（3 环 + 中心电枢点）：11×11
COIL_MASK = np.array([[c == "#" for c in r] for r in [
    ".....#.....",
    "...#####...",
    "..#..#..#..",
    ".#...#...#.",
    ".#..#.#..#.",
    "##..#.#..##",
    ".#..#.#..#.",
    ".#...#...#.",
    "..#..#..#..",
    "...#####...",
    ".....#.....",
]], dtype=bool)


def finish(v, wt=1.13, cs=0.82, ao=0.15, za=0.95):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    v.bevel_edges(1)
    return v


def chamfer_plan(v, x0, x1, y0, y1, R):
    """把四角竖直棱按平面圆角半径 R 砍掉。"""
    _, L_, W_ = v.occ.shape
    xs = np.arange(W_, dtype=np.float32)
    ys = np.arange(L_, dtype=np.float32)
    dx = np.maximum(np.maximum(x0 + R - xs, xs - (x1 - R)), 0.0)
    dy = np.maximum(np.maximum(y0 + R - ys, ys - (y1 - R)), 0.0)
    cut = ((dx[None, :] ** 2 + dy[:, None] ** 2) > (R * R + 0.5)) & (dx[None, :] > 0) & (dy[:, None] > 0)
    m = cut[None, :, :] & v.occ
    v.occ[m] = False
    v.emi[m] = False
    v.mat[m] = MAT_MATTE


def face_rect(h, face, x0, x1, z0, z1, col, emi=None, mat=None):
    for z in range(z0, z1 + 1):
        for x in range(x0, x1 + 1):
            if 0 <= z < h.H and 0 <= x < h.W and h.occ[z, face, x]:
                h.rgb[z, face, x] = col
                if emi is not None:
                    h.emi[z, face, x] = bool(emi)
                if mat is not None:
                    h.mat[z, face, x] = mat


def top_rect(v, x0, x1, y0, y1, col, emi=None, mat=None):
    """给 (x,y) 列的顶面（最高体素）刷色：甲板板缝 / 格栅 / 标线。"""
    for x in range(max(0, x0), min(v.W, x1 + 1)):
        for y in range(max(0, y0), min(v.L, y1 + 1)):
            zs = np.nonzero(v.occ[:, y, x])[0]
            if len(zs):
                z = zs[-1]
                v.rgb[z, y, x] = col
                if emi is not None:
                    v.emi[z, y, x] = bool(emi)
                if mat is not None:
                    v.mat[z, y, x] = mat


def rot_x(vol, yc, zc, deg):
    """把 (x,y,z) 体积上 2D 点 (y,z) 绕 (yc,zc) 旋转 deg 度（整数体素逆映射）。"""
    out = VoxelVolume(vol.W, vol.L, vol.H)
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    ys, zs = np.nonzero(vol.occ.any(axis=2))            # (L,H) 掩码
    for (y, z) in zip(ys, zs):
        dy, dz = y - yc, z - zc
        yn = int(round(yc + dy * ca - dz * sa))
        zn = int(round(zc + dy * sa + dz * ca))
        if 0 <= yn < vol.L and 0 <= zn < vol.H:
            out.occ[zn, yn, :] = vol.occ[z, y, :]
            out.rgb[zn, yn, :] = vol.rgb[z, y, :]
            out.emi[zn, yn, :] = vol.emi[z, y, :]
            out.mat[zn, yn, :] = vol.mat[z, y, :]
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    yc_i = int(round(CY))

    # =====================================================================
    # A. 车体 hull
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # A1 车腹托带舱
    h.box(20, 162, 34, 77, 8, 19, AL_DD, material=MAT_MATTE)
    h.rrect_prism(16, 166, 32, 79, 10, 21, 5.0, AL_D, taper_bottom=2.0, material=MAT_SATIN)
    h.rrect_prism(12, 170, 9, 101, 11, 18, 9.0, AL_D, taper_bottom=2.0, material=MAT_SATIN)

    # A2 主壳体（x 10..176, y 5..106, z 22..43）
    h.rrect_prism(10, 176, 5, 106, 22, 43, 15.0, AL_B, taper_bottom=3.0, taper_top=2.4, material=MAT_SATIN)
    for side_y in (5, 106):
        for x in range(12, 175):
            if h.occ[43, side_y, x]:
                h.rgb[43, side_y, x] = AL_BL
            if h.occ[22, side_y, x]:
                h.rgb[22, side_y, x] = AL_D

    # A3 车首：下首板 + 首上大倾角箭簇
    h.rrect_prism(164, 179, 12, 99, 17, 29, 14.0, AL_D, taper_bottom=2.8, material=MAT_SATIN)
    h.rrect_prism(162, 177, 13, 98, 5, 18, 14.0, AL_D, taper_bottom=4.0, material=MAT_SATIN)
    for yy_ in range(18, 94, 8):
        h.box(178, 179, yy_, yy_ + 1, 17, 29, AL_BL, material=MAT_SATIN)
    h.box(172, 179, yc_i - 3, yc_i + 3, 17, 30, AL_B, material=MAT_SATIN)     # 牵引梁
    h.box(179, 180, yc_i - 4, yc_i + 4, 20, 26, STEEL_D, material=MAT_SATIN)  # 拖钩座
    h.box(180, 181, yc_i - 1, yc_i + 1, 22, 24, STEEL_L, material=MAT_CHROME)
    for yl0 in (32, 68):                                                      # 车首备用履带板 ×2 组
        for k in range(4):
            h.box(179, 181, yl0 + k * 2 + 0, yl0 + k * 2 + 1, 16, 28, RUBBER_HI if k % 2 == 0 else RUBBER, material=MAT_MATTE)
        for zp in (18, 26):
            h.box(182, 182, yl0, yl0 + 7, zp, zp, STEEL, material=MAT_CHROME)
        h.box(178, 179, yl0 - 1, yl0 + 8, 17, 17, AL_D, material=MAT_SATIN)
        h.box(178, 179, yl0 - 1, yl0 + 8, 27, 27, AL_D, material=MAT_SATIN)
    for z in range(30, 44):
        t = (z - 30) / 13.0
        xf = 181.0 - 1.0 * (z - 30)
        hw = 49.0 - 4.0 * t
        h.rrect_prism(150, xf, CY - hw, CY + hw, z, z, 7.0, AL_BL if z >= 37 else AL_B, material=MAT_SATIN)
    for z in range(31, 44):                                   # 首上中脊亮线 + 两侧折棱
        xf = min(W - 1, int(round(181.0 - 1.0 * (z - 30))))
        for yy_ in (yc_i - 1, yc_i + 1):
            if h.occ[z, yy_, xf]:
                h.rgb[z, yy_, xf] = AL_L
        for yy_ in (yc_i - 22, yc_i + 22):
            if h.occ[z, yy_, xf]:
                h.rgb[z, yy_, xf] = AL_D
    # 首上两侧数字迷彩小块（炭黑）
    for zz_, xx_, ww_, hh_ in ((33, 154, 6, 3), (37, 148, 5, 3), (40, 153, 4, 2), (35, 165, 4, 2)):
        for z in range(zz_, zz_ + hh_ + 1):
            for x in range(xx_, xx_ + ww_ + 1):
                xs = np.nonzero(h.occ[z, :, x])[0]
                if len(xs) and z >= 30 and x < (181 - (z - 30)):
                    h.rgb[z, xs[-1] if xs[-1] < 60 else xs[0], x] = CHAR if (x + z) % 2 else CHAR_L

    # A4 车首异形前照灯 ×2（护栅琥珀灯）
    for sgn in (-1, 1):
        yl = yc_i + sgn * 34
        h.box(176, 180, yl - 4, yl + 4, 36, 40, AL_D, material=MAT_SATIN)
        h.box(179, 181, yl - 3, yl + 3, 37, 39, LAMP, emissive=True, material=MAT_GLASS)
        for yy_ in range(yl - 3, yl + 4, 2):
            h.box(181, 181, yy_, yy_, 37, 39, CHAR, material=MAT_SATIN)
        h.box(176, 180, yl - 5, yl + 5, 41, 41, AL_BL, material=MAT_SATIN)

    # A5 尾部隆起：脉冲电源舱底板 + 6 根超级电容罐
    h.rrect_prism(8, 64, 14, 97, 43, 52, 8.0, AL_B, taper_top=1.6, material=MAT_SATIN)
    h.box(64, 67, 20, 91, 43, 49, AL_D, material=MAT_SATIN)                     # 前过渡台阶
    CAP_Y = (27, 39, 50, 61, 72, 84)
    for i, yc_ in enumerate(CAP_Y):
        cy_ = int(round(yc_))
        h.cyl_x(cy_, 56.0, 4.6, 14, 58, AL_BL if i % 2 == 0 else AL_B, material=MAT_SATIN)   # 罐体
        for xr in (22, 32, 42, 52):                                          # 青色分段环带（亮/暗相间）
            lit = xr in (32, 52)
            h.cyl_x(cy_, 56.0, 4.9, xr, xr + 1, COIL_E if lit else COIL_E2,
                    emissive=lit, material=MAT_GLASS)
        h.cyl_x(cy_, 56.0, 3.8, 11, 14, STEEL_D, material=MAT_SATIN)         # 后端盖
        h.cyl_x(cy_, 56.0, 3.8, 58, 61, STEEL, material=MAT_CHROME)          # 前端汇流帽
        h.cyl_x(cy_, 56.0, 1.4, 61, 62, GOLD, material=MAT_CHROME)           # 汇流铜柱
        h.box(15, 57, cy_ - 1, cy_ + 1, 60, 60, STEEL_D, material=MAT_SATIN)  # 顶部压条
    h.box(24, 34, 22, 90, 60, 61, STEEL_D, material=MAT_SATIN)               # 横向汇流母线 ×2
    h.box(40, 48, 22, 90, 60, 61, STEEL_D, material=MAT_SATIN)
    for yb in range(24, 90, 6):
        h.box(29, 29, yb, yb + 1, 62, 62, COIL_V, emissive=True, material=MAT_GLASS)
        h.box(44, 44, yb, yb + 1, 62, 62, COIL_V, emissive=True, material=MAT_GLASS)
    # 电源舱后缘百叶散热
    for xl in range(9, 15, 2):
        h.box(xl, xl, 16, 95, 44, 51, AL_D, material=MAT_SATIN)
    # 尾部两侧：hazard 黄黑条（x 8..13）
    hazard(h, 8, 13, 15, 96, 22, 26, AMBER, DARK, MAT_SATIN)
    hazard(h, 8, 13, 15, 96, 39, 42, AMBER, DARK, MAT_SATIN)

    # A6 车尾两角液压驻锄（驻锄板 + 液压斜撑，静态）
    for sgn in (-1, 1):
        yc_ = yc_i + sgn * 36
        h.box(4, 14, yc_ - 7, yc_ + 7, 16, 28, AL_D, material=MAT_SATIN)          # 铰座
        h.cyl_x(yc_, 24.0, 2.4, 4, 15, STEEL_D, material=MAT_SATIN)               # 铰轴
        for z in range(3, 26):                                                    # 后斜驻锄板
            xs = int(round(10 - (26 - z) * 0.30))
            h.box(xs, xs + 2, yc_ - 10, yc_ + 10, z, z, AL_BL if z % 6 else AL_B, material=MAT_SATIN)
        h.box(3, 5, yc_ - 11, yc_ + 11, 3, 4, STEEL_D, material=MAT_SATIN)        # 犁刃
        h.tube((16, yc_ + sgn * 3, 34), (5, yc_ + sgn * 3, 18), 1.4, STEEL_D, material=MAT_CHROME)
        h.box(14, 18, yc_ - 3, yc_ + 3, 30, 34, AL_D, material=MAT_SATIN)

    # A7 全包裹侧裙：12 段（x 10..176, z 4..41），外侧 y 1..4 / 107..110
    for side in (0, 1):
        y0, y1 = (1, 4) if side == 0 else (107, 110)
        face = 1 if side == 0 else 110
        for seg in range(12):
            xa = 10 + seg * 14
            xb = min(xa + 12, 176)
            h.box(xa, xb, y0, y1, 4, 41, AL_B if seg % 2 == 0 else (150, 166, 184), material=MAT_SATIN)
            h.box(xa, xb, y0, y1, 41, 41, AL_BL, material=MAT_SATIN)
            h.box(xa, xb, y0, y1, 4, 5, AL_D, material=MAT_SATIN)
            for xs_ in (xa, xb):
                for zz_ in range(6, 41):
                    if h.occ[zz_, face, xs_]:
                        h.rgb[zz_, face, xs_] = STEEL_D
            # 数字迷彩小块
            for (dx, dz, ww, hh, c) in ((2, 10, 4, 3, CHAR), (8, 13, 3, 2, CHAR_L), (3, 20, 3, 3, SLATE),
                                         (9, 8, 2, 3, AL_D), (5, 36, 3, 2, CHAR)):
                if xa + dx + ww <= xb and dz + hh <= 40:
                    face_rect(h, face, xa + dx, xa + dx + ww - 1, dz, dz + hh - 1, c, emi=False, mat=MAT_MATTE)
            # 下缘 hazard 段（seg 2/8）
            if seg in (2, 8):
                hazard(h, xa + 1, xb - 1 - 6, y0, y1, 5, 7, AMBER, DARK, MAT_SATIN)
            # 检修盖（seg 1/5/9）
            if seg in (1, 5, 9):
                face_rect(h, face, xa + 3, xa + 9, 16, 30, AL_D, emi=False, mat=MAT_SATIN)
                face_rect(h, face, xa + 4, xa + 8, 17, 29, AL_BL, emi=False, mat=MAT_SATIN)
                face_rect(h, face, xa + 5, xa + 7, 27, 27, STEEL_D, emi=False, mat=MAT_CHROME)
                for zc_ in (16, 30):
                    h.rgb[zc_, face, xa + 3] = STEEL_L
                    h.rgb[zc_, face, xa + 9] = STEEL_L
            if seg in (0, 4, 7, 11):                                              # 吊装环
                hx = xa + 6
                h.box(hx, hx + 1, y0 if side == 0 else 108, 2 if side == 0 else 110, 42, 43, STEEL, material=MAT_CHROME)
                h.rgb[43, face, hx] = DARK
            if seg in (3, 10):                                                    # 传感器窗（青色细缝）
                face_rect(h, face, xa + 4, xa + 8, 34, 35, CYAN, emi=True, mat=MAT_GLASS)
    # 侧裙中段阵营色识别条（x 40..66 & 108..134, z 30..34）——可整体换色
    for face in (1, 110):
        for (xa, xb) in ((42, 66), (108, 132)):
            face_rect(h, face, xa, xb, 30, 34, FACTION, emi=False, mat=MAT_SATIN)
            for x in range(xa, xb + 1, 6):
                face_rect(h, face, x + 5, x + 5, 30, 34, FACTION_D, emi=False, mat=MAT_SATIN)
            face_rect(h, face, xa, xb, 35, 35, AL_L, emi=False, mat=MAT_SATIN)
    # 侧裙喷字：线圈徽 + 「K-90」（seg 6, x 98..104 / 106.. / seg 3 左面 ）
    for face in (1, 110):
        paint_side(h, face, 100, 26, COIL_MASK, WHITE_PAINT, MAT_MATTE, 0.18, 31, emi_off=True)
        m = text_mask("K-90", 26)
        paint_side(h, face, 113, 25, m, WHITE_PAINT, MAT_MATTE, 0.18, 33, emi_off=True)

    # A8 车顶甲板：防滑脊 + 检修盖 + 纵队油箱 + 备用线圈卷 + 工具箱 + 冷却剂罐
    for sgn in (-1, 1):                                                       # 两侧防滑走道（炭黑条）
        for x in range(68, 148, 4):
            yb = yc_i + sgn * 24
            h.box(x, x + 1, yb - 7, yb + 7, 43, 43, CHAR, material=MAT_MATTE)
    for (xc, yc2, w_, l_) in ((72, 22, 12, 9), (70, 82, 10, 10), (140, 20, 10, 8), (142, 84, 9, 9)):
        h.box(xc, xc + w_, yc2, yc2 + l_, 43, 44, AL_D, material=MAT_SATIN)
        h.box(xc + 1, xc + w_ - 1, yc2 + 1, yc2 + l_ - 1, 44, 44, AL_BL, material=MAT_SATIN)
    # 备用线圈卷（车尾左甲板，x 60..74 / y 16..30）：铜绕组 + 钢架
    h.box(60, 76, 15, 31, 43, 44, AL_D, material=MAT_SATIN)
    h.cyl_y(68, 48.0, 4.6, 17, 29, GOLD, material=MAT_SATIN)
    for yb in range(19, 29, 3):
        h.cyl_y(68, 48.0, 5.0, yb, yb, GOLD_D if yb % 2 else GOLD_L, material=MAT_SATIN)
    h.cyl_y(68, 48.0, 5.4, 15, 17, STEEL_D, material=MAT_SATIN)
    h.cyl_y(68, 48.0, 5.4, 29, 31, STEEL_D, material=MAT_SATIN)
    h.box(64, 72, 15, 31, 43, 45, STEEL_D, fill=False)
    # 冷却剂罐 ×2（车尾右甲板）：亮白罐体 + 琥珀压环
    for yc2 in (76, 86):
        h.cyl_x(yc2, 47.5, 3.2, 62, 76, (226, 232, 236), material=MAT_SATIN)
        for xr in (66, 72):
            h.cyl_x(yc2, 47.5, 3.5, xr, xr + 1, AMBER, material=MAT_SATIN)
        h.box(60, 78, yc2 - 4, yc2 + 4, 43, 44, AL_D, material=MAT_SATIN)
    # 帆布卷 + 木箱 + 油桶（杂件，克制的量）
    h.cyl_x(20.0, 47.0, 3.6, 70, 80, TARP, material=MAT_MATTE)
    for xb in (71, 78):
        h.cyl_x(20.0, 47.0, 3.9, xb, xb + 1, TARP_D, material=MAT_MATTE)
    h.box(84, 92, 14, 24, 43, 50, WOOD, material=MAT_MATTE)
    h.box(84, 92, 14, 24, 47, 47, WOOD_D, material=MAT_MATTE)
    h.box(84, 84, 14, 24, 43, 50, WOOD_D, material=MAT_MATTE)
    for yc2 in (80, 86):
        h.cyl_z(88, yc2, 2.8, 43, 50, JERRY, material=MAT_SATIN)
        h.cyl_z(88, yc2, 1.0, 50, 51, JERRY_D, material=MAT_SATIN)
        h.box(87, 89, yc2 - 1, yc2 + 1, 51, 51, STEEL_D, material=MAT_SATIN)

    # A8b 甲板板缝 / 检修格栅 / 扶手线（打破大片装甲的空白，增强尺度感）
    for x in (66, 76, 80, 148, 152, 172):
        top_rect(h, x, x, 8, 103, AL_D, emi=False, mat=MAT_SATIN)
    for y in (yc_i - 20, yc_i + 20):
        top_rect(h, 68, 150, y, y + 1, AL_D, emi=False, mat=MAT_SATIN)
    for sgn in (-1, 1):                                                        # 前甲板两侧散热格栅
        y0 = (yc_i - 19) if sgn < 0 else (yc_i + 13)
        top_rect(h, 143, 153, y0, y0 + 6, CHAR, emi=False, mat=MAT_MATTE)
        for xg in range(144, 153, 2):
            top_rect(h, xg, xg, y0 + 1, y0 + 5, CHAR_L, emi=False, mat=MAT_MATTE)
        top_rect(h, 143, 153, y0, y0, STEEL_D, emi=False, mat=MAT_SATIN)
        top_rect(h, 143, 153, y0 + 6, y0 + 6, STEEL_D, emi=False, mat=MAT_SATIN)
    for sgn in (-1, 1):                                                        # 甲板两侧扶手杆（钢）
        yb = yc_i + sgn * 30
        for xa in range(70, 148, 26):
            h.box(xa, xa + 1, yb, yb, 44, 46, STEEL, material=MAT_CHROME)
            h.box(xa + 14, xa + 15, yb, yb, 44, 46, STEEL, material=MAT_CHROME)
            h.box(xa, xa + 15, yb, yb, 46, 46, STEEL_D, material=MAT_CHROME)
    # 前甲板中央：白字吨位标 / 警示三角
    for x in range(150, 176, 6):
        top_rect(h, x, x + 2, yc_i - 2, yc_i + 2, AL_D, emi=False, mat=MAT_SATIN)

    # A8c 鞭状天线 ×2（车尾两角，拉高轮廓尺度感）+ 小传感器灯
    h.box(12, 13, 98, 99, 52, 80, STEEL_D, material=MAT_CHROME)
    h.box(12, 13, 98, 99, 50, 52, AL_D, material=MAT_SATIN)
    h.box(12, 13, 98, 99, 81, 82, AMBER, emissive=True, material=MAT_GLASS)
    h.box(64, 65, 15, 16, 46, 70, STEEL_D, material=MAT_CHROME)
    h.box(64, 65, 15, 16, 71, 72, LAMP, emissive=True, material=MAT_GLASS)
    h.box(62, 67, 13, 18, 43, 45, AL_D, material=MAT_SATIN)

    # A9 车顶回转平台 + 座圈压环 + 炮口行军托架（鞍座）
    h.rrect_prism(92, 136, 25, 86, 43, 46, 9.0, AL_B, taper_top=1.2, material=MAT_SATIN)
    h.cyl_z(112, CY, 22.5, 45, 46, AL_D, material=MAT_SATIN)
    for a0 in range(0, 360, 30):                                              # 座圈压环螺栓
        yy_ = int(round(CY + 20.6 * math.cos(math.radians(a0))))
        xx_ = int(round(112 + 20.6 * math.sin(math.radians(a0))))
        if 0 <= yy_ < L and 0 <= xx_ < W and h.occ[46, yy_, xx_]:
            h.rgb[46, yy_, xx_] = STEEL_L
    # 行军托架（x 156..168, z 44..49，炮管水平时底面在 z=52 → 留 3 体素间隙；−2°仍不碰）
    h.box(158, 170, yc_i - 12, yc_i + 12, 43, 45, AL_D, material=MAT_SATIN)
    for sgn in (-1, 1):
        h.box(159, 169, yc_i + sgn * 11 - 1, yc_i + sgn * 11 + 1, 45, 49, AL_BL, material=MAT_SATIN)
    h.box(160, 168, yc_i - 3, yc_i + 3, 45, 46, STEEL_D, material=MAT_SATIN)
    hazard(h, 159, 169, yc_i - 12, yc_i + 12, 43, 43, AMBER, DARK, MAT_SATIN)

    finish(h, wt=1.13, cs=0.82, ao=0.15, za=0.95)
    chamfer_plan(h, 10, 176, 5, 106, 22)
    parts.append(export_part(h, OUT, "hull", pivot=(96.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 回转炮架 turret（座圈转盘 + 炮架壳体 + 双耳轴颊板）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.cyl_z(112, CY, 21.5, 46, 48, AL_D, material=MAT_SATIN)                  # 座圈转盘
    t.cyl_z(112, CY, 19.5, 48, 49, AL_BL, material=MAT_SATIN)
    t.rrect_prism(90, 134, CY - 18, CY + 18, 49, 57, 6.0, AL_B, taper_top=1.8, material=MAT_SATIN)   # 炮架壳体
    t.box(134, 138, yc_i - 5, yc_i + 5, 50, 55, AL_D, material=MAT_SATIN)     # 前置光电盒
    t.box(138, 139, yc_i - 4, yc_i + 4, 51, 54, GLASS, material=MAT_GLASS)
    t.box(139, 139, yc_i - 3, yc_i + 3, 52, 52, CYAN, emissive=True, material=MAT_GLASS)
    # 双颊板（耳臂）
    for sgn in (-1, 1):
        ya, yb = (yc_i + 12, yc_i + 17) if sgn > 0 else (yc_i - 17, yc_i - 12)
        t.rrect_prism(95, 123, ya, yb, 56, 71, 2.2, AL_BL, taper_top=4.5, taper_bottom=1.5, material=MAT_SATIN)
        # 耳轴毂 + 铬帽
        if sgn > 0:
            t.cyl_y(106, 62.0, 4.0, yb - 1, yb + 1, STEEL_D, material=MAT_SATIN)
            t.cyl_y(106, 62.0, 2.2, yb + 1, yb + 1, STEEL_L, material=MAT_CHROME)
        else:
            t.cyl_y(106, 62.0, 4.0, ya - 1, ya + 1, STEEL_D, material=MAT_SATIN)
            t.cyl_y(106, 62.0, 2.2, ya - 1, ya - 1, STEEL_L, material=MAT_CHROME)
        # 颊板识别条（阵营色）
        face = yb if sgn > 0 else ya
        face_rect(t, face, 100, 118, 59, 62, FACTION, emi=False, mat=MAT_SATIN)
        face_rect(t, face, 100, 118, 63, 63, AL_L, emi=False, mat=MAT_SATIN)
        for xs_ in range(100, 119, 6):
            face_rect(t, face, xs_ + 4, xs_ + 4, 59, 62, FACTION_D, emi=False, mat=MAT_SATIN)
    # 炮架后部配重/弹药箱 + 顶部琥珀警示灯
    t.rrect_prism(90, 100, CY - 13, CY + 13, 51, 57, 3.0, AL_D, taper_top=1.2, material=MAT_SATIN)
    for yy_ in range(yc_i - 9, yc_i + 10, 6):
        t.box(90, 90, yy_, yy_ + 1, 53, 55, COIL_E2, material=MAT_SATIN)
    t.box(93, 96, yc_i - 2, yc_i + 2, 58, 59, AL_D, material=MAT_SATIN)
    t.box(94, 95, yc_i - 1, yc_i + 1, 59, 60, AMBER, emissive=True, material=MAT_GLASS)
    # 炮架侧面缆线槽 / 散热格栅
    for face in (yc_i - 18, yc_i + 18):
        face_rect(t, face, 94, 106, 51, 55, AL_D, emi=False, mat=MAT_SATIN)
        for xg in range(95, 106, 2):
            face_rect(t, face, xg, xg, 52, 54, CHAR, emi=False, mat=MAT_MATTE)
    finish(t, wt=1.13, cs=0.82, ao=0.15, za=0.95)
    parts.append(export_part(t, OUT, "turret", pivot=(112.0, CY, 46.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # C. 电磁线圈炮身 gun（炮尾耦合块 → 复进套筒 → 9 级线圈 → 聚能环 → 四叉放电爪）
    #    轴线 z=62，绕耳轴 (106, CY, 62) 俯仰 y：−2..+30°
    # =====================================================================
    g = VoxelVolume(W, L, H)
    AZ = 62.0
    # C1 炮尾（脉冲耦合块）rrect_prism x 80..108, z 52..72
    g.rrect_prism(84, 110, CY - 9, CY + 9, 52, 70, 5.0, AL_B, taper_top=4.0, taper_bottom=2.0, material=MAT_SATIN)
    g.box(81, 85, yc_i - 7, yc_i + 7, 55, 68, CHAR, material=MAT_SATIN)       # 后耦合端面
    g.box(79, 82, yc_i - 5, yc_i + 5, 58, 65, STEEL_D, material=MAT_SATIN)    # 后耦合插头
    for yy_ in (yc_i - 4, yc_i + 3):
        g.box(78, 79, yy_, yy_ + 1, 60, 63, AMBER, emissive=True, material=MAT_GLASS)
    # 顶部充电母线盒 + 电量条
    g.box(88, 106, yc_i - 4, yc_i + 4, 70, 72, AL_D, material=MAT_SATIN)
    g.box(90, 104, yc_i - 2, yc_i + 1, 73, 73, COIL_E, emissive=True, material=MAT_GLASS)
    # 侧面铜绕组带（breech coil）
    for face in (yc_i - 9, yc_i + 9):
        face_rect(g, face, 88, 108, 56, 66, GOLD, emi=False, mat=MAT_SATIN)
        for x in range(88, 109, 3):
            face_rect(g, face, x, x, 56, 66, GOLD_D, emi=False, mat=MAT_SATIN)
        face_rect(g, face, 88, 108, 56, 57, GOLD_L, emi=False, mat=MAT_CHROME)
        hazard(g, 85, 87, face - 1 if face < 60 else face, face if face < 60 else face + 1, 57, 66, AMBER, DARK, MAT_SATIN)
    # 炮尾底部：与炮架连接的摇架耳
    g.box(96, 110, yc_i - 6, yc_i + 6, 50, 52, AL_D, material=MAT_SATIN)

    # C2 复进套筒（x 104..116）
    g.cyl_x(CY, AZ, 9.2, 104, 116, AL_D, r_in=6.0, material=MAT_SATIN)
    for xr in (105, 110, 114):
        g.cyl_x(CY, AZ, 9.8, xr, xr, STEEL_D, r_in=6.0, material=MAT_SATIN)
    g.cyl_x(CY, AZ, 9.6, 115, 115, STEEL_L, r_in=6.0, material=MAT_CHROME)

    # C3 炮管基体（内膛管 + 顶/底亮线）x 104..200
    g.cyl_x(CY, AZ, 5.6, 104, 206, CHAR, r_in=2.0, material=MAT_SATIN)
    for x in range(104, 207):
        col = g.occ[:, yc_i, x]
        zs = np.nonzero(col)[0]
        if len(zs):
            top = zs[-1]
            g.rgb[top, yc_i, x] = STEEL_D if (x % 2 == 0) else STEEL
            if g.occ[top - 1, yc_i, x]:
                g.rgb[top - 1, yc_i, x] = CHAR_L

    # C4 9 级驱动线圈：x0 = 116 + 8k（116..180），每级 3 体素厚外护环 + 发光衬环 + 铜绕组 + 钢卡箍
    for k in range(10):
        x0 = 114 + 8 * k          # 114..186，末级 186..189 + 绕组 190..191 + 卡箍 192..193
        glow = COIL_E if k % 2 == 0 else COIL_V
        g.cyl_x(CY, AZ, 9.8, x0, x0 + 3, AL_BL if k % 2 == 0 else AL_B, r_in=8.0, material=MAT_SATIN)    # 外护环（4 体素厚）
        g.cyl_x(CY, AZ, 8.0, x0, x0 + 3, glow, r_in=6.2, emissive=True, material=MAT_GLASS)               # 发光衬环
        g.cyl_x(CY, AZ, 10.0, x0, x0 + 1, AL_L, r_in=9.6, material=MAT_SATIN)                             # 外缘亮折边
        g.cyl_x(CY, AZ, 10.0, x0 + 2, x0 + 3, AL_D, r_in=9.6, material=MAT_SATIN)                         # 外缘暗折边
        g.box(x0 + 1, x0 + 3, yc_i - 1, yc_i + 2, 72, 74, STEEL_D, material=MAT_SATIN)                    # 顶部接线耳
        g.box(x0 + 1, x0 + 3, yc_i - 1, yc_i + 2, 49, 50, STEEL_D, material=MAT_SATIN)                    # 底部接线耳
        # 级间：铜绕组（x0+4..x0+5，窄带）+ 钢卡箍（x0+6..x0+7）
        g.cyl_x(CY, AZ, 7.4, x0 + 4, x0 + 5, GOLD, r_in=5.6, material=MAT_SATIN)
        g.cyl_x(CY, AZ, 7.6, x0 + 4, x0 + 4, GOLD_L, r_in=5.6, material=MAT_CHROME)
        g.cyl_x(CY, AZ, 7.6, x0 + 5, x0 + 5, GOLD_D, r_in=5.6, material=MAT_SATIN)
        g.cyl_x(CY, AZ, 6.8, x0 + 6, x0 + 7, STEEL_D, r_in=5.2, material=MAT_SATIN)
        g.cyl_x(CY, AZ, 7.0, x0 + 6, x0 + 6, STEEL, r_in=5.2, material=MAT_SATIN)

    # C5 炮口聚能环（x 188..196）+ 四叉放电爪（x 194..204）
    g.cyl_x(CY, AZ, 10.0, 194, 202, AL_B, r_in=7.6, material=MAT_SATIN)
    g.cyl_x(CY, AZ, 7.6, 195, 201, COIL_V, r_in=6.0, emissive=True, material=MAT_GLASS)
    g.cyl_x(CY, AZ, 10.2, 194, 194, AL_L, r_in=7.8, material=MAT_SATIN)
    g.cyl_x(CY, AZ, 10.2, 202, 202, STEEL_D, r_in=7.6, material=MAT_SATIN)
    # 上下爪（z 方向）+ 左右爪（y 方向）：渐变收尖，爪尖紫电 emissive（8 体素长，x 196..203）
    for i in range(8):
        x = 202 + i
        w = 3 if i < 4 else (2 if i < 6 else 1)
        if i >= 6:
            col_, emi_, mt_ = COIL_V, True, MAT_GLASS
        elif i >= 3:
            col_, emi_, mt_ = STEEL, False, MAT_SATIN
        else:
            col_, emi_, mt_ = AL_BL, False, MAT_SATIN
        R0 = 10
        ya = yc_i - (w - 1) // 2
        zb = int(round(AZ)) - (w - 1) // 2
        # 上爪 / 下爪（横截面 y=w, z=w）
        g.box(x, x, ya, ya + w - 1, int(round(AZ)) + R0, int(round(AZ)) + R0 + w - 1, col_, emissive=emi_, material=mt_)
        g.box(x, x, ya, ya + w - 1, int(round(AZ)) - R0 - w + 1, int(round(AZ)) - R0, col_, emissive=emi_, material=mt_)
        # 右爪 / 左爪（横截面 y=w, z=w）
        g.box(x, x, yc_i + R0, yc_i + R0 + w - 1, zb, zb + w - 1, col_, emissive=emi_, material=mt_)
        g.box(x, x, yc_i - R0 - w + 1, yc_i - R0, zb, zb + w - 1, col_, emissive=emi_, material=mt_)
    # 爪根护环
    g.cyl_x(CY, AZ, 13.0, 199, 201, AL_D, r_in=10.6, material=MAT_SATIN)
    finish(g, wt=1.14, cs=0.84, ao=0.14, za=0.95)
    parts.append(export_part(g, OUT, "gun", pivot=(106.0, CY, AZ), axis="y", limits=(-2.0, 30.0)))

    # =====================================================================
    # D. 履带 track_l / track_r + 主动/诱导轮 sprocket ×4
    # =====================================================================
    for nm, (y0, y1) in {"track_l": (11, 33), "track_r": (78, 100)}.items():
        tk = track_vol(W, L, H, y0, y1, x0=TRK_X0, x1=TRK_X1, zc=TRK_ZC, r_out=TRK_RO, r_in=TRK_RI,
                       wheels=WHEELS, wheel_r=5.6, colors=TCOL)
        finish(tk, ao=0.14)
        parts.append(export_part(tk, OUT, nm, pivot=((TRK_X0 + TRK_X1) / 2.0, (y0 + y1) / 2.0, 0.0), axis=None))

    sprockets = {
        "sprocket_front_l": (156, 11, 18), "sprocket_rear_l": (24, 11, 18),
        "sprocket_front_r": (156, 93, 100), "sprocket_rear_r": (24, 93, 100),
    }
    for nm, (cx, y0, y1) in sprockets.items():
        sp = sprocket_vol(W, L, H, cx, y0, y1, cz=TRK_ZC, r_tip=6.6, r_root=5.2, colors=TCOL, n_teeth=8)
        finish(sp, ao=0.14)
        parts.append(export_part(sp, OUT, nm, pivot=(float(cx), (y0 + y1) / 2.0, TRK_ZC), axis="y", limits=(-180.0, 180.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank K-90 coilgun rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()