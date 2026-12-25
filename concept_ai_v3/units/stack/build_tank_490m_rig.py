#!/usr/bin/env python3
"""产品 490M「铁幕-天启」聚变超重型特种坦克（苏联风格 · 天启式厚重感）→ 精灵切片 sprite-stacking rig。

按用户 2026-12-25 收敛要求：只保留「碾压 + 双炮 + 厚甲 + 防空」四件事，去掉雷达 / 探照灯 / 测距仪 /
近防拦截箱 / 烟幕弹 / 电子战天线 / 超导储能环等花哨功能件：
  ① 碾压：四履带超重型底盘 + 车首大倾角箭簇装甲 + 车首低置**推土式破障碾铲**（z5..20 斜刃 + 三条竖向加强肋 +
     钢制切刃）+ 车首下方横贯**撞城梁**（x163..169, z20..23）；履带上方挂**装甲裙墙** + 外挂 ERA。
  ② 双炮：**两根粗短并列的聚变电磁炮**（不是细长轨道炮）—— 矩形双轨短炮管（x128..164，13×11 截面）+
     每 8 一格的重型加强肋 + 上方一对复进液压筒 + **巨大炮口制退框架**（x164..176，17 宽 × 19 高）；
     两门各自独立俯仰（gun_l / gun_r，绕耳轴 y 轴 −14..+6°）。
  ③ 厚甲：车体铝蓝「飞碟式」宽体装甲（92 宽）+ 炮塔正面**三块式铁砧复合装甲**（左右翼 + 中夹块）+ 顶檐厚板 +
     翼面 ERA 砖 + 分段侧裙墙 + 炮塔铸造厚体（52 宽）。
  ④ 防空：炮塔顶**双管高射机关炮**（aa_mount 绕 z 旋转 ±170°，aa_barrel 双管可抬到 −70° 对空）。
另保有：尾部两台**装甲锅炉式聚变舱**（散热百叶热辉光 + 铜冷却管 + 烟囱 + 磁屏蔽箍）、尾部弹药/散热尾舱、
备用履带板、油桶、工具箱、拖曳钩、扶手、铆钉、手写「490M」、褪色红星、格言「为了祖国」、车首冬季识别条（朱红）。

亮色铝蓝 SB 系为主装甲；朱红 FACTION 只做阵营标记（识别条 / 红星 / 编号 / 炮管环 / 轮毂点 / 尾灯）。
车头朝 +x，y=CY(49.5) 镜像。画布 180×100×76。
零件（13）：hull · track_l_outer / track_l_inner / track_r_inner / track_r_outer ·
sprocket_front/rear_l/r · turret(z, ±180°) · gun_l / gun_r(y, 父 turret, −14..+6°) ·
aa_mount(z, 父 turret) · aa_barrel(y, 父 aa_mount, −70..+15°)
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
    exposed, hazard, paint_side, paint_front, paint_top, paint_side_region, dot_top,
    text_mask, STAR7_MASK, ribbed_hose, track_vol, sprocket_vol, _GLYPH,
)

OUT = HERE.parent / "rigs" / "tank_490m_rig"
W, L, H = 180, 100, 76
CY = 49.5

# ---------------- 亮色铝蓝色板（与 P79 / P130 同一「苏联钢蓝」家族） ----------------
SB = (118, 148, 172)        # 铝蓝主装甲
SB_L = (148, 176, 198)      # 受光铝蓝
SB_D = (86, 112, 136)       # 暗铝蓝
SB_DD = (58, 82, 102)       # 阴影腔体
RB = (104, 128, 150)        # 锅炉钢（略深的蓝灰）
RB_D = (76, 98, 118)
STEEL = (150, 158, 166)
STEEL_D = (100, 108, 116)
STEEL_L = (202, 208, 214)
BRASS = (190, 164, 98)
COPPER = (176, 110, 62)
COPPER_D = (116, 68, 40)
FACTION = (206, 66, 50)     # 朱红阵营标记色
FACTION_HI = (232, 112, 88)
FACTION_LO = (150, 46, 36)
RED_EM = (240, 72, 52)
AMBER = (234, 178, 56)
AMBER_EM = (246, 180, 60)
LAMP = (250, 238, 200)
GLOW = (250, 150, 64)       # 锅炉散热百叶热辉光
CYAN = (92, 214, 236)       # 电磁导轨辉光（仅炮管导轨缝）
GLASS_D = (26, 34, 42)
DARK = (22, 26, 28)
RUBBER = (32, 34, 38)
RUBBER_HI = (64, 68, 74)
RUST = (122, 68, 44)

TCOL = {
    "link": (56, 60, 66), "rubber": RUBBER, "rubber_hi": RUBBER_HI,
    "steel_d": STEEL_D, "steel_l": STEEL_L, "edge": (78, 82, 86),
    "dark_wheel": (36, 40, 44), "ring": (92, 98, 104), "cap": RED_EM,
    "MAT_MATTE": MAT_MATTE, "MAT_SATIN": MAT_SATIN, "MAT_CHROME": MAT_CHROME,
}

STAR11 = [
    ".....#.....",
    "....###....",
    "....###....",
    "###########",
    ".#########.",
    "..#######..",
    "...#####...",
    "..#######..",
    "..##...##..",
    ".##.....##.",
    "#.........#",
]
STAR11_MASK = np.array([[c == "#" for c in r] for r in STAR11], dtype=bool)


def mask490(s="490M", scale=2, gap=1):
    """模板字（支持 490M 的 M：_GLYPH 的副本里补一个 M 字形）。"""
    gl = dict(_GLYPH)
    gl["M"] = ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"]
    cols = []
    for ch in s:
        g = np.array([[c == "#" for c in row] for row in gl[ch]], dtype=bool)
        g = np.kron(g, np.ones((scale, scale), dtype=bool))
        cols.append(g)
        cols.append(np.zeros((g.shape[0], gap * scale), dtype=bool))
    return np.concatenate(cols[:-1], axis=1)


def finish(v, wt=1.13, cs=0.82, ao=0.15, za=0.95):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    v.bevel_edges(1)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    TRK_X0, TRK_X1, TRK_ZC = 8, 160, 10.5
    TRK_RO, TRK_RI = 9.2, 6.3

    # =====================================================================
    # A. 车体 hull
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # 车腹托带舱（夹在两对内侧履带之间）
    h.rrect_prism(6, 162, 26, 73, 10, 23, 5.0, SB_D, taper_bottom=2.0)
    h.box(14, 154, 30, 69, 9, 10, SB_DD, material=MAT_MATTE)

    # 宽体「飞碟式」上装甲壳体（92 宽，盖住四条履带上方）
    h.rrect_prism(4, 156, 3, 96, 22, 36, 16.0, SB, taper_bottom=4.2, taper_top=2.6)

    # 首上大倾角箭簇首（IS-7 / 天启混合放大：逐层后收）
    for z in range(23, 37):
        t = (z - 23) / 12.0
        xf = 167.0 - 1.05 * (z - 23)
        hw = 35.0 - 5.0 * t
        h.rrect_prism(124, xf, CY - hw, CY + hw, z, z, 5.0, SB_L if z >= 28 else SB, material=MAT_SATIN)
    for z in range(25, 37):                                    # 首上中脊亮线
        xf = min(W - 1, int(round(167.0 - 1.05 * (z - 23))))
        for yy_ in (49, 50):
            if h.occ[z, yy_, xf]:
                h.rgb[z, yy_, xf] = (172, 200, 222)

    # ---------- 碾压件 ①：车首低置推土式破障碾铲（斜刃 + 三竖向加强肋 + 钢切刃） ----------
    for z in range(5, 21):
        xf = int(round(170.0 - 0.93 * (z - 5)))
        h.box(xf - 3, xf, 6, 93, z, z, SB_D if z < 14 else SB_DD, material=MAT_SATIN)
    h.box(166, 170, 6, 93, 5, 5, STEEL_L, material=MAT_CHROME)  # 切刃
    for ry_ in (24, 49, 75):                                    # 三条竖向加强肋（凸出刃面 1 vx）
        ya, yb = int(ry_ - 1), int(ry_ + 1)
        for z in range(5, 21):
            xf = int(round(170.0 - 0.93 * (z - 5)))
            h.box(xf, xf + 1, ya, yb, z, z, STEEL_D, material=MAT_SATIN)
        h.box(165, 170, ya, yb, 5, 5, STEEL_D, material=MAT_SATIN)
    # ---------- 碾压件 ②：车首下横贯撞城梁 ----------
    h.box(162, 169, 14, 85, 20, 23, STEEL_D, material=MAT_SATIN)
    for yb_ in range(18, 84, 6):
        h.rgb[22, yb_, 169] = STEEL_L
        h.rgb[20, yb_, 169] = STEEL_L
    h.box(168, 170, 20, 23, 20, 23, STEEL_D, material=MAT_SATIN)  # 撞角中块
    h.rgb[22, 22, 170] = STEEL_L
    h.rgb[22, 76, 170] = STEEL_L

    # ---------- 厚甲件 ①：分段重型侧裙墙（装甲裙墙）+ 检视孔 + 排泥口 ----------
    for side in (0, 1):
        yw0, yw1 = (0, 2) if side == 0 else (97, 99)
        face = yw0 if side == 0 else yw1
        for seg in range(11):
            xa = 10 + seg * 14
            xb = min(xa + 13, 160)
            h.box(xa, xb, yw0, yw1, 11, 26, SB_D, material=MAT_SATIN)
            h.box(xa, xb, yw0, yw1, 25, 26, SB, material=MAT_SATIN)        # 上缘折边
            if seg % 2 == 0:                                                 # 检修孔
                h.box(xa + 5, xa + 8, yw0, yw1, 15, 18, SB_DD, material=MAT_MATTE)
                h.rgb[16, face, xa + 6] = DARK
                h.rgb[17, face, xa + 6] = DARK
            for xs_ in (xa + 2, xa + 10):                                    # 排泥口
                h.box(xs_, xs_, yw0, yw1, 11, 13, DARK, material=MAT_MATTE)
            for bx in (xa + 1, xb - 1):                                      # 螺栓
                h.rgb[22, face, bx] = BRASS
                h.rgb[12, face, bx] = BRASS
        # 履带上方翼子板（两对履带间连成整片）
        if side == 0:
            h.box(8, 160, 0, 25, 21, 21, SB_D, material=MAT_SATIN)
        else:
            h.box(8, 160, 74, 99, 21, 21, SB_D, material=MAT_SATIN)
    # 厚甲件 ①b：车体两侧上部外挂侧护甲板（z 27..35）+ 竖向加强肋 + 螺栓
    for side in (0, 1):
        ya_, yb_ = (1, 2) if side == 0 else (97, 98)
        face_ = ya_ if side == 0 else yb_
        for seg in range(6):
            xa = 50 + seg * 12
            xb = xa + 11
            h.box(xa, xb, ya_, yb_, 27, 35, SB_D, material=MAT_SATIN)
            h.box(xa, xb, ya_, yb_, 34, 35, SB, material=MAT_SATIN)
            for bx in (xa + 4, xb - 4):
                h.rgb[31, face_, bx] = STEEL_D
            h.rgb[29, face_, xa + 1] = BRASS
            h.rgb[29, face_, xb - 1] = BRASS
    # 前挡泥板（履带前端斜切挡板）
    for (ya, yb) in ((2, 25), (74, 97)):
        h.box(158, 160, ya, yb, 14, 21, SB_DD, material=MAT_SATIN)

    # ---------- 厚甲件 ②：车体前肩外挂 ERA 反应装甲砖（装在首上斜面两侧翼） ----------
    for k in range(7):
        xa = 127 + k * 4
        xb = xa + 2
        if xb > 155:
            break
        for sgn in (-1, 1):
            z_lo = 23 if k < 5 else 24
            for zz_ in range(z_lo, 33, 4):
                for yy_ in range(int(CY + sgn * 28) - 3, int(CY + sgn * 28) + 4):
                    xs = np.nonzero(h.occ[zz_, yy_, 120:157])[0]
                    if len(xs) >= 5:
                        xo = 120 + xs[-1]
                        h.box(xo, xo + 1, yy_, yy_, zz_ + 1, zz_ + 2, SB_D if (k + zz_) % 2 else (74, 100, 124),
                              material=MAT_SATIN)
                # 砖面螺栓点
                for yy_ in (int(CY + sgn * 28) - 2, int(CY + sgn * 28) + 2):
                    xs = np.nonzero(h.occ[zz_ + 2, yy_, 120:160])[0]
                    if len(xs):
                        h.rgb[zz_ + 2, yy_, 120 + xs[-1]] = STEEL_L

    # ---------- 车首驾驶员舱（窄观察窗 + 防弹百叶 + 厚重舱盖） ----------
    h.rrect_prism(130, 143, CY - 9, CY + 9, 36, 40, 3.4, SB, taper_top=1.4)
    h.box(143, 144, CY - 5, CY + 5, 37, 39, GLASS_D, material=MAT_GLASS)
    h.box(145, 145, CY - 6, CY + 6, 37, 37, STEEL_D, material=MAT_SATIN)
    h.box(145, 145, CY - 6, CY + 6, 39, 39, STEEL_D, material=MAT_SATIN)
    h.box(132, 141, CY - 6, CY + 6, 40, 41, SB_D, material=MAT_SATIN)     # 舱盖
    h.box(132, 133, CY - 4, CY + 4, 41, 41, STEEL_D, material=MAT_SATIN)  # 铰链
    h.box(139, 140, CY - 1, CY + 1, 41, 42, BRASS, material=MAT_CHROME)   # 把手

    # ---------- 尾部两台装甲锅炉式聚变舱（x 9..41） ----------
    for sgn, cyb in ((-1, 28.0), (1, 71.0)):
        h.rrect_prism(9, 41, cyb - 13, cyb + 13, 36, 51, 9.0, RB, taper_top=3.0, material=MAT_SATIN)
        for xh in (12, 20, 28, 36):                                      # 磁屏蔽箍
            h.rrect_prism(xh, xh + 1, cyb - 13.6, cyb + 13.6, 36, 52, 9.4, SB_D, material=MAT_SATIN)
        h.box(13, 38, int(cyb) - 8, int(cyb) + 8, 51, 51, RB_D, material=MAT_MATTE)
        for xl in range(15, 37, 3):                                      # 顶面厚重散热百叶 + 热辉光
            h.box(xl, xl + 1, int(cyb) - 8, int(cyb) + 8, 52, 54, SB_D, material=MAT_SATIN)
            h.box(xl + 2, xl + 2, int(cyb) - 7, int(cyb) + 7, 52, 53, GLOW, emissive=True, material=MAT_MATTE)
        ypipe = cyb + sgn * 14.3                                         # 外侧铜冷却管 + 卡箍
        h.cyl_x(ypipe, 47.0, 1.5, 12, 39, COPPER, material=MAT_SATIN)
        for xc in (16, 24, 32, 38):
            h.box(xc, xc + 1, int(round(ypipe)) - 2, int(round(ypipe)) + 2, 45, 49, SB_DD, material=MAT_SATIN)
        # 烟囱（带锈色热变色段与黑口）
        ys_ = cyb + sgn * 7.0
        h.cyl_z(12.5, ys_, 2.0, 36, 58, SB_DD, material=MAT_SATIN)
        h.cyl_z(12.5, ys_, 2.1, 52, 54, RUST, material=MAT_SATIN)
        h.cyl_z(12.5, ys_, 1.4, 58, 59, (16, 16, 16), material=MAT_MATTE)
        # 锅炉前端黄色反应堆警示灯
        h.box(41, 42, int(cyb) - 1, int(cyb) + 1, 48, 49, AMBER_EM, emissive=True, material=MAT_GLASS)
    hazard(h, 8, 10, 18, 38, 39, 44, AMBER, DARK, MAT_SATIN)
    hazard(h, 8, 10, 61, 81, 39, 44, AMBER, DARK, MAT_SATIN)

    # 炮塔座圈护环（静态）
    h.cyl_z(82, CY, 31.0, 36, 37, SB_D, material=MAT_SATIN)
    for ang in range(0, 360, 20):
        bx_ = int(round(82 + 29.4 * math.cos(math.radians(ang))))
        by_ = int(round(CY + 29.4 * math.sin(math.radians(ang))))
        if 0 <= bx_ < W and 0 <= by_ < L and h.occ[37, by_, bx_]:
            h.rgb[37, by_, bx_] = STEEL_L

    # ---------- 甲板属具：油桶 / 工具箱 / 备用履带板 / 扶手 / 铆钉 ----------
    for sgn in (-1, 1):
        yd = int(round(CY + sgn * 38.5))                                 # 11 / 88
        for (xa, xb) in ((44, 57), (60, 73)):                            # 外挂油桶 ×2 / 侧
            h.cyl_x(yd, 39.2, 3.0, xa, xb, SB_D, material=MAT_SATIN)
            for xc in (xa + 3, xb - 2):
                h.cyl_x(yd, 39.2, 3.2, xc, xc, STEEL_D, material=MAT_SATIN)
        yt = int(round(CY + sgn * 33))                                   # 前肩工具箱
        h.box(118, 130, yt - 3, yt + 3, 36, 39, SB_D, material=MAT_SATIN)
        h.box(118, 130, yt - 3, yt + 3, 39, 39, SB, material=MAT_SATIN)
        h.box(121, 127, yt - 3, yt - 3, 38, 38, STEEL_D, material=MAT_SATIN)
        ys2 = int(round(CY + sgn * 30))                                  # 前肩备用履带板
        h.box(136, 148, ys2 - 4, ys2 + 4, 36, 37, STEEL_D, material=MAT_SATIN)
        for xc in range(137, 148, 3):
            h.rgb[37, ys2, xc] = DARK
            h.rgb[37, ys2 - 3, xc] = DARK
        hy = CY + sgn * 21.0                                             # 前肩扶手
        h.tube((118, hy, 37.2), (142, hy, 37.2), 0.6, STEEL_D, material=MAT_CHROME)
        for hx in (120, 130, 140):
            h.box(hx, hx, int(hy), int(hy), 36, 37, STEEL_D, material=MAT_SATIN)
    for xc in range(50, 150, 6):                                         # 顶甲板边缘铆钉
        for yy_ in (7, 92):
            dot_top(h, xc, yy_, BRASS)

    # ---------- 车尾拖曳钩 + 尾灯 + 车首大灯 ----------
    for ty in (20, 78):
        h.box(1, 5, ty - 2, ty + 2, 17, 21, STEEL_D, material=MAT_SATIN)
        h.box(0, 2, ty - 1, ty + 1, 16, 20, (14, 14, 14), material=MAT_MATTE)
    for ly in (10, 88):
        h.box(4, 5, ly, ly + 2, 28, 30, RED_EM, emissive=True, material=MAT_GLASS)
    for ly in (16, 80):
        h.box(161, 164, ly, ly + 4, 26, 30, SB_DD, material=MAT_SATIN)
        h.box(164, 165, ly + 1, ly + 3, 27, 29, LAMP, emissive=True, material=MAT_GLASS)

    # ---------- 车体涂装（朱红只做标记） ----------
    for side in ("l", "r"):                                              # 侧裙三道冬季识别条
        for x0_ in (98, 104, 110):
            paint_side(h, side, x0_, 12, np.ones((13, 3), dtype=bool), FACTION, mat=MAT_MATTE,
                       chip=FACTION_LO, seed=x0_)
    slogan = text_mask("为了祖国", 12)
    print("slogan mask", slogan.shape)
    for side in ("l", "r"):
        paint_side(h, side, 16, 14, slogan, FACTION, mat=MAT_MATTE, chip=FACTION_LO)
    d490 = mask490("490M", 2)
    print("490M mask", d490.shape)
    for side in ("l", "r"):
        paint_side(h, side, 74, 12, d490, FACTION_HI, mat=MAT_MATTE, chip=FACTION, seed=2)
        paint_side(h, side, 130, 14, STAR11_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=3)
    paint_front(h, int(CY) - 5, 26, STAR11_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO)     # 车首红星
    paint_front(h, 20, 8, np.ones((11, 4), dtype=bool), FACTION, mat=MAT_MATTE, chip=FACTION_LO)  # 碾铲识别条
    paint_front(h, 75, 8, np.ones((11, 4), dtype=bool), FACTION, mat=MAT_MATTE, chip=FACTION_LO)

    finish(h)
    parts.append(export_part(h, OUT, "hull", pivot=(84.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 四条履带 + 四个主动/诱导轮
    # =====================================================================
    tracks = {
        "track_l_outer": (2, 11), "track_l_inner": (14, 23),
        "track_r_inner": (76, 85), "track_r_outer": (88, 97),
    }
    WHEELS = (22, 36, 50, 64, 78, 92, 106, 120, 134, 146)
    for nm, (y0, y1) in tracks.items():
        tv = track_vol(W, L, H, y0, y1, x0=TRK_X0, x1=TRK_X1, zc=TRK_ZC, r_out=TRK_RO, r_in=TRK_RI,
                       wheels=(WHEELS if "inner" in nm else ()), wheel_r=4.7, colors=TCOL)
        parts.append(export_part(tv, OUT, nm, pivot=(84.0, (y0 + y1) / 2.0, TRK_ZC), axis=None))
    spk = {
        "sprocket_front_l": (151.0, 3, 10), "sprocket_rear_l": (17.0, 3, 10),
        "sprocket_front_r": (151.0, 89, 96), "sprocket_rear_r": (17.0, 89, 96),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=TRK_ZC, r_tip=5.8, r_root=4.5, colors=TCOL, n_teeth=8)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, TRK_ZC), axis="y", limits=(-180.0, 180.0)))

# =====================================================================
    # C. 巨炮塔 turret（z 轴旋转，pivot = 座圈中心 (82, CY, 36)）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    t.rrect_prism(44, 116, CY - 29, CY + 29, 36, 55, 16.0, SB, taper_top=3.6, taper_bottom=1.4)   # 铸造厚体
    t.rrect_prism(24, 52, CY - 23, CY + 23, 36, 51, 9.0, SB, taper_top=2.4)                       # 尾部装甲尾舱

    # ---------- 厚甲件 ③：正面三块式铁砧复合装甲（左翼 / 中夹块 / 右翼，中间留双炮口） ----------
    for (ya, yb) in ((CY - 29.5, 34.0), (65.0, CY + 29.5)):
        t.rrect_prism(106, 121, ya, yb, 37, 58, 3.4, SB_D, taper_top=1.2, material=MAT_SATIN)
        for zr in (39, 44, 49, 54):                                      # 翼面 ERA 砖（4 行 × 3 列）+ 螺栓点
            for k in range(3):
                c0 = (21 if ya < CY else 66) + k * 5
                t.box(121, 122, c0, c0 + 3, zr, zr + 3, SB_L if (k + zr) % 3 else SB, material=MAT_SATIN)
                t.rgb[zr + 3, c0 + 1, 122] = STEEL_L
                t.rgb[zr, c0 + 2, 122] = STEEL_L
    t.box(106, 121, 48, 50, 37, 58, SB_D, material=MAT_SATIN)                     # 中夹块（双炮之间）
    t.box(121, 122, 48, 50, 46, 53, SB, material=MAT_SATIN)
    for i_, zz_ in enumerate(range(58, 62)):                                      # 楔形铁砧眉（逐层前收的厚檐）
        xf_ = 126 - i_ * 2
        t.rrect_prism(104, xf_, CY - 25, CY + 25, zz_, zz_, 2.6, SB if i_ < 2 else SB_L, material=MAT_SATIN)
    for yb_ in range(int(CY - 23), int(CY + 24), 6):
        t.rgb[60, yb_, 116] = BRASS
        t.rgb[58, yb_, 126] = STEEL_L
        t.rgb[59, yb_, 124] = STEEL_L
    # 顶檐下铸造铆钉带（炮塔侧上缘）
    for xc in range(46, 114, 4):
        for yy_ in (20, 79):
            if t.occ[54, yy_, xc]:
                t.rgb[54, yy_, xc] = BRASS

    # ---------- 炮塔顶：车长指挥塔 + 装填手舱盖 + 扶手 + 鞭状天线 ×2 ----------
    t.rrect_prism(56, 70, CY - 22, CY - 6, 55, 59, 4.2, SB, taper_top=1.6)
    t.box(58, 68, CY - 20, CY - 8, 59, 60, SB_D, material=MAT_SATIN)              # 指挥塔舱盖
    t.box(58, 59, CY - 15, CY - 13, 60, 60, STEEL_D, material=MAT_SATIN)
    t.box(66, 67, CY - 15, CY - 13, 60, 61, BRASS, material=MAT_CHROME)
    for py_ in (CY - 20, CY - 15, CY - 10):
        t.box(70, 71, int(py_), int(py_) + 1, 56, 57, GLASS_D, material=MAT_GLASS)
    t.rrect_prism(72, 84, CY + 2, CY + 14, 55, 58, 3.4, SB_D, taper_top=1.2)      # 装填手舱盖
    t.box(74, 82, CY + 4, CY + 12, 58, 59, SB, material=MAT_SATIN)
    t.box(80, 81, CY + 7, CY + 9, 59, 59, STEEL_D, material=MAT_SATIN)
    t.tube((48, CY + 17, 55), (46, CY + 18, 68), 0.5, STEEL_D, material=MAT_SATIN)    # 短波天线
    t.box(46, 46, int(CY + 18), int(CY + 18), 68, 69, RED_EM, emissive=True, material=MAT_MATTE)
    t.tube((30, CY - 17, 51), (28, CY - 18, 61), 0.5, STEEL_D, material=MAT_SATIN)
    t.box(28, 28, int(CY - 18), int(CY - 18), 61, 62, RED_EM, emissive=True, material=MAT_MATTE)
    for (xa, xb, hy) in ((68, 84, CY - 23.0), (72, 88, CY + 23.0)):
        t.tube((xa, hy, 55.4), (xb, hy, 55.4), 0.6, STEEL_D, material=MAT_CHROME)
        for hx in (xa, xb):
            t.box(hx, hx, int(hy), int(hy), 51, 56, STEEL_D, material=MAT_SATIN)

    # ---------- 尾部：装甲尾舱百叶 + 挂架备用履带板 ----------
    for sgn in (-1, 1):
        cyv = int(round(CY + sgn * 12))
        t.box(28, 50, cyv - 4, cyv + 4, 51, 52, SB_D, material=MAT_SATIN)
        for xv in range(29, 50, 2):
            t.box(xv, xv, cyv - 4, cyv + 4, 52, 52, SB_DD, material=MAT_MATTE)
    t.box(22, 24, CY - 19, CY + 19, 42, 50, SB_DD, material=MAT_SATIN)            # 尾部挂架横梁
    for yc_ in (CY - 13, CY, CY + 13):
        t.box(20, 22, int(yc_) - 4, int(yc_) + 4, 43, 50, STEEL_D, material=MAT_SATIN)
        for zz_ in (45, 48):
            t.rgb[zz_, int(yc_) - 3, 20] = DARK
            t.rgb[zz_, int(yc_) + 3, 20] = DARK
            t.rgb[zz_, int(yc_), 20] = DARK

    # ---------- 炮塔侧面手写编号「490M」+ 褪色红星 ----------
    for side in ("l", "r"):
        paint_side(t, side, 54, 43, STAR11_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=3)
        paint_side(t, side, 70, 41, d490, FACTION_HI, mat=MAT_MATTE, chip=FACTION, seed=5)

    finish(t, wt=1.14, cs=0.80, ao=0.15, za=0.94)
    parts.append(export_part(t, OUT, "turret", pivot=(82.0, CY, 36.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. 双联粗短电磁主炮 gun_l / gun_r（父 turret；绕耳轴 (116, yc, 50) 俯仰 −12..+5°）
    # =====================================================================
    for nm, yc, sgn in (("gun_l", 41.0, -1), ("gun_r", 58.0, 1)):
        g = VoxelVolume(W, L, H)
        yi = int(round(yc))
        # 炮尾摇架（大部分藏进炮塔铁砧里）
        g.rrect_prism(94, 116, yc - 6.2, yc + 6.2, 45, 56, 2.5, SB_D, taper_top=1.0, material=MAT_SATIN)
        # 耳轴端盖（外侧）
        g.cyl_y(116.0, 50.0, 2.6, min(yi + sgn * 9, yi + sgn * 7), max(yi + sgn * 9, yi + sgn * 7),
                STEEL_D, material=MAT_SATIN)
        # 复进/后坐液压筒（炮管上方一对，压在炮衣与炮管顶面）
        for dy in (-4, 4):
            g.tube((116, yc + dy, 56.3), (146, yc + dy, 56.3), 1.3, STEEL_D, material=MAT_SATIN)
            g.tube((134, yc + dy, 56.3), (146, yc + dy, 56.3), 0.8, STEEL_L, material=MAT_CHROME)
            for xh in (120, 140):
                g.box(xh, xh + 1, int(yc + dy) - 2, int(yc + dy) + 2, 54, 58, SB_DD, material=MAT_SATIN)
        # 炮衣（粗装甲套筒）
        g.rrect_prism(114, 130, yc - 6.8, yc + 6.8, 44, 55, 3.2, SB_D, taper_top=1.0, material=MAT_SATIN)
        for s2 in (-1, 1):
            g.box(116, 128, yi + s2 * 7, yi + s2 * 7, 46, 53, SB, material=MAT_SATIN)
            for xc in (118, 122, 126):
                g.rgb[52, yi + s2 * 7, xc] = STEEL_L
                g.rgb[47, yi + s2 * 7, xc] = STEEL_L
        # 短粗矩形双轨炮管（x 128..164；截面 13 宽 × 11 高）
        X0, X1 = 128, 164
        for (ylo, yhi, yout) in ((yi - 6, yi - 2, yi - 6), (yi + 2, yi + 6, yi + 6)):
            g.box(X0, X1, ylo, yhi, 45, 55, SB_D, material=MAT_SATIN)
            g.box(X0, X1, yout, yout, 47, 53, SB, material=MAT_SATIN)
        g.box(X0, X1, yi - 1, yi + 1, 45, 46, DARK, material=MAT_MATTE)            # 导轨槽底
        g.box(X0, X1, yi - 1, yi - 1, 46, 54, COPPER, material=MAT_CHROME)        # 铜导轨
        g.box(X0, X1, yi + 1, yi + 1, 46, 54, COPPER, material=MAT_CHROME)
        for xc in range(X0, X1 + 1):                                              # 导轨辉光（分段）
            if (xc // 3) % 3 != 2:
                for zz_ in (49, 50):
                    g.rgb[zz_, yi - 1, xc] = CYAN
                    g.rgb[zz_, yi + 1, xc] = CYAN
                g.emi[49, yi - 1, xc] = g.emi[49, yi + 1, xc] = True
        # 重型加强肋（每 8 一格，环绕炮管）
        for xr in (134, 142, 150, 158):
            g.box(xr, xr + 1, yi - 7, yi + 7, 44, 56, SB_D, material=MAT_SATIN)
            for s2 in (-1, 1):
                g.rgb[56, yi + s2 * 7, xr] = STEEL_L
                g.rgb[56, yi + s2 * 7, xr + 1] = STEEL_L
                g.rgb[44, yi + s2 * 7, xr] = SB_DD
        # 朱红阵营识别环（x 154..155）
        for xr in (154, 155):
            for zz_ in range(44, 57):
                for yy_ in range(yi - 7, yi + 8):
                    if g.occ[zz_, yy_, xr]:
                        g.rgb[zz_, yy_, xr] = FACTION
                        g.emi[zz_, yy_, xr] = False
                        g.mat[zz_, yy_, xr] = MAT_MATTE
        # 巨大炮口制退 / 消焰框架（x 164..176；17 宽 × 19 高）
        BX0, BX1 = 164, 176
        g.box(BX0, BX1, yi - 8, yi - 6, 41, 59, SB_D, material=MAT_SATIN)
        g.box(BX0, BX1, yi + 6, yi + 8, 41, 59, SB_D, material=MAT_SATIN)
        g.box(BX0, BX1, yi - 8, yi + 8, 41, 43, SB_D, material=MAT_SATIN)
        g.box(BX0, BX1, yi - 8, yi + 8, 57, 59, SB_D, material=MAT_SATIN)
        for yy_ in range(yi - 8, yi + 9):                                         # 前缘亮面
            for zz_ in list(range(41, 44)) + list(range(57, 60)):
                if g.occ[zz_, yy_, BX1]:
                    g.rgb[zz_, yy_, BX1] = SB_L
        for zz_ in range(44, 57):                                                 # 立柱前缘
            for yy_ in (yi - 8, yi + 8):
                if g.occ[zz_, yy_, BX1]:
                    g.rgb[zz_, yy_, BX1] = SB_L
        for xr in (167, 170, 173):                                                # 内侧消焰齿
            g.box(xr, xr, yi - 5, yi + 5, 44, 44, STEEL_D, material=MAT_SATIN)
            g.box(xr, xr, yi - 5, yi + 5, 56, 56, STEEL_D, material=MAT_SATIN)
        for xr in range(166, 175, 2):                                             # 两侧散热竖槽
            for yy_ in (yi - 8, yi + 8):
                g.rgb[49, yy_, xr] = DARK
                g.rgb[50, yy_, xr] = DARK
        g.box(166, 174, yi - 2, yi + 2, 59, 60, SB, material=MAT_SATIN)           # 顶梁加强脊
        g.rgb[60, yi, 168] = STEEL_L
        g.rgb[60, yi, 172] = STEEL_L
        g.box(166, 174, yi - 3, yi + 3, 40, 41, SB_DD, material=MAT_SATIN)        # 底梁滑撬
        finish(g, wt=1.13, cs=0.80, ao=0.15, za=0.95)
        parts.append(export_part(g, OUT, nm, parent="turret", pivot=(116.0, yc, 50.0), axis="y",
                                 limits=(-12.0, 5.0)))

    # =====================================================================
    # E. 防空：双管高射机关炮 —— aa_mount（z 旋转 ±170°）+ aa_barrel（y 俯仰 −70..+15°）
    # =====================================================================
    ax0, ay = 94.0, 60.5
    yi_a = int(round(ay))
    am = VoxelVolume(W, L, H)
    am.cyl_z(ax0, ay, 3.4, 50, 57, SB_DD, material=MAT_SATIN)                 # 回转座
    am.box(int(ax0) - 3, int(ax0) + 3, yi_a - 2, yi_a + 2, 57, 61, SB_D, material=MAT_SATIN)  # 立柱
    am.box(int(ax0) - 4, int(ax0) + 4, yi_a - 5, yi_a + 5, 61, 65, SB_D, material=MAT_SATIN)  # 摇架
    for s2 in (-1, 1):                                                        # 两侧弹箱 + 弹链盖
        am.box(int(ax0) - 5, int(ax0) + 2, yi_a + s2 * 6 - 1, yi_a + s2 * 6 + 1, 59, 63, SB_DD, material=MAT_SATIN)
        am.box(int(ax0) - 4, int(ax0) + 1, yi_a + s2 * 6 - 1, yi_a + s2 * 6 + 1, 63, 63, STEEL_D, material=MAT_SATIN)
        am.box(int(ax0) - 5, int(ax0) - 4, yi_a + s2 * 6 - 1, yi_a + s2 * 6 + 1, 60, 62, BRASS, material=MAT_CHROME)
    am.cyl_y(ax0, 63.5, 1.8, yi_a - 5, yi_a + 5, STEEL_D, material=MAT_SATIN)  # 耳轴
    finish(am, ao=0.14)
    parts.append(export_part(am, OUT, "aa_mount", parent="turret", pivot=(ax0, ay, 59.0), axis="z",
                             limits=(-170.0, 170.0)))

    ab = VoxelVolume(W, L, H)
    ab.box(int(ax0) - 5, int(ax0) + 3, yi_a - 4, yi_a + 4, 61, 66, SB_D, material=MAT_SATIN)   # 双管炮匣
    ab.box(int(ax0) - 5, int(ax0) - 3, yi_a - 4, yi_a + 4, 62, 66, SB_DD, material=MAT_SATIN)  # 炮尾
    ab.box(int(ax0) + 3, int(ax0) + 4, yi_a - 6, yi_a + 6, 58, 68, SB_D, material=MAT_SATIN)   # 防盾
    for s2 in (-1, 1):                                                        # 双管：散热套筒 + 枪管 + 喇叭消焰器
        yb = yi_a + s2 * 2.3
        ab.cyl_x(yb, 63.5, 1.5, 98, 110, STEEL_D, material=MAT_SATIN)
        for xc in range(100, 110, 2):
            ab.cyl_x(yb, 63.5, 1.5, xc, xc, (28, 30, 32), r_in=0.9, material=MAT_MATTE)
        ab.cyl_x(yb, 63.5, 0.9, 110, 130, STEEL_L, material=MAT_CHROME)
        ab.cyl_x(yb, 63.5, 1.6, 130, 133, STEEL_D, material=MAT_SATIN)
        ab.cyl_x(yb, 63.5, 1.1, 133, 134, (20, 20, 20), material=MAT_MATTE)
    ab.box(105, 106, yi_a - 1, yi_a + 1, 65, 66, STEEL_D, material=MAT_SATIN)  # 准星
    ab.box(91, 93, yi_a - 1, yi_a + 1, 66, 67, STEEL_D, material=MAT_SATIN)    # 照门
    finish(ab, ao=0.14)
    parts.append(export_part(ab, OUT, "aa_barrel", parent="aa_mount", pivot=(ax0, ay, 63.5), axis="y",
                             limits=(-70.0, 15.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank 490M rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()