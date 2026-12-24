#!/usr/bin/env python3
"""产品 79「雪暴」聚变导弹车（苏联风格·玻璃大炮型）→ 精灵切片 sprite-stacking rig（亮色铝蓝版）。

一台把「聚变电站」和「战略导弹发射架」硬塞上 10×10 重型轮式底盘的移动发射车：瘦高、头重脚轻。
前部扁平装甲驾驶室（窄窗 + 百叶 + 探照灯 / 短波天线 / 机枪架）；中部外露铆接聚变舱（铜管、冷却管、
竖向波纹管、黄黑警示条、俄文「ОПАСНО / ГОРЯЧО」警示牌）+ 竖立百叶散热器（橙色热辉光）；后部回转支承
上的白漆导弹发射筒（朱红警示环、四道对角加强肋、竖排「为了祖国」+ 红星）；车尾两侧设备柜大红「79」、
油桶、电缆卷盘、检修梯，以及撑地液压支腿 + 大型驻锄。防护仅「能跑、能发射、别被打中」。
亮色铝蓝 SB 系 + 朱红 FACTION 只做阵营标记；白色冬季识别条在挡泥板前缘。

车头朝 +x，y=CY(31.5)。画布 148×64×98。
零件（12）：hull · wheel_l1..5 · wheel_r1..5 · launcher(父 hull, 绕 y 俯仰 0..38°)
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
    exposed, hazard, paint_side, paint_front, paint_top, paint_side_region,
    text_mask, digits_mask, STAR7_MASK, ribbed_hose,
)

OUT = HERE.parent / "rigs" / "tank_p79_rig"
W, L, H = 148, 64, 98
CY = 31.5
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ---------------- 亮色铝蓝色板 ----------------
SB = (118, 148, 172)
SB_L = (148, 176, 198)
SB_D = (86, 112, 136)
SB_DD = (58, 82, 102)
RB = (100, 124, 146)
RB_D = (72, 94, 114)
STEEL = (150, 158, 166)
STEEL_D = (100, 108, 116)
STEEL_L = (202, 208, 214)
COPPER = (178, 112, 64)
COPPER_D = (118, 70, 42)
TUBE_W = (228, 230, 226)
TUBE_G = (196, 202, 200)
WHITE_ST = (238, 240, 232)
FACTION = (206, 66, 50)
FACTION_HI = (232, 112, 88)
FACTION_LO = (150, 46, 36)
RED_EM = (240, 72, 52)
AMBER = (234, 178, 56)
AMBER_EM = (246, 180, 60)
LAMP = (250, 238, 200)
GLASS_D = (26, 34, 42)
GLOW = (250, 150, 64)
DARK = (22, 26, 28)
RUBBER = (32, 34, 38)
RUBBER_HI = (64, 68, 74)


def finish(v, wt=1.13, cs=0.83, ao=0.14, za=0.95):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    v.bevel_edges(1)
    return v


def rivet_row(v, x0, x1, z, col=STEEL_D, step=4):
    for x in range(x0, x1 + 1, step):
        ys = np.nonzero(v.occ[z, :, x])[0]
        if len(ys):
            v.rgb[z, ys[0], x] = col
            v.rgb[z, ys[-1], x] = col


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    WXS = (20.0, 41.0, 62.0, 86.0, 112.0)
    WZC, W_R = 10.0, 9.4
    YL = (1, 9)
    YR = (54, 62)

    # =====================================================================
    # A. hull
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # 底盘主箱（低矮宽大）+ 顶甲板
    h.rrect_prism(5, 141, 11, 53, 12, 29, 2.5, SB, taper_bottom=2.5, bevel_z=1.0, material=MAT_SATIN)
    h.box(8, 140, 12, 52, 29, 29, SB, material=MAT_SATIN)
    # 挡泥板（前后轮罩）+ 前泥挡 + 白色冬季识别条
    for (ya, yb) in ((0, 11), (52, 63)):
        h.box(8, 142, ya, yb, 20, 21, SB_D, material=MAT_SATIN)
        h.box(139, 142, ya, yb, 13, 21, SB_DD, material=MAT_MATTE)
        h.rgb[21, ya:yb + 1, 8:142] = SB_D
    paint_top(h, 131, 0, np.ones((12, 3), dtype=bool), WHITE_ST, mat=MAT_MATTE)
    paint_top(h, 131, 52, np.ones((12, 3), dtype=bool), WHITE_ST, mat=MAT_MATTE)
    # 侧裙板朱红冬季识别条 + 侧面工具箱 + 扶手
    for side, ysl in (("l", 11), ("r", 53)):
        paint_side_region(h, side, 32, 62, 22, 24, FACTION, mat=MAT_MATTE)
        ys = np.nonzero(h.occ[23, :, 46])[0]
    for (xa, xb) in ((36, 50), (70, 86)):
        for ybox in ((9, 10), (54, 55)):
            h.box(xa, xb, ybox[0], ybox[1], 15, 25, SB_D, material=MAT_SATIN)
            h.box(xa, xb, ybox[0], ybox[1], 25, 25, SB_L, material=MAT_SATIN)
            for xx_ in (xa + 2, xb - 2):
                h.rgb[20, ybox[0] if ybox[0] < 32 else ybox[1], xx_] = STEEL_D
    # 备用履带板（左前挡泥板上方）
    for k, yy0 in enumerate((2, 6)):
        h.box(118, 128, yy0, yy0 + 3, 22, 23, STEEL_D, material=MAT_SATIN)
        for xx_ in range(119, 128, 3):
            h.rgb[23, yy0 + 1, xx_] = DARK
    # 车尾装甲板 + 拖曳钩
    h.box(2, 6, 12, 52, 13, 28, SB_DD, material=MAT_SATIN)
    for yt in (14, 48):
        h.box(0, 3, yt, yt + 2, 16, 18, STEEL_D, material=MAT_SATIN)
    # 车尾两侧设备柜（大红「79」）
    for yc0, yc1 in ((9, 10), (53, 54)):
        h.box(5, 30, yc0, yc1, 24, 40, RB, material=MAT_SATIN)
        h.box(5, 30, yc0, yc1, 40, 40, SB_L, material=MAT_SATIN)
        for xx_ in (7, 14, 21, 28):
            yv = yc0 if yc0 < 32 else yc1
            h.rgb[26, yv, xx_] = STEEL_D
            h.rgb[38, yv, xx_] = STEEL_D

    # --- 驾驶室 x 113..140, z 29..42 + 车顶 42..44 ---
    h.rrect_prism(113, 140, 13, 51, 29, 42, 2.2, SB, taper_top=1.6, bevel_z=0.8, material=MAT_SATIN)
    h.rrect_prism(116, 138, 15, 49, 42, 44, 2.0, SB_L, taper_top=0.8, material=MAT_SATIN)
    h.box(140, 142, 15, 49, 31, 40, SB_D, material=MAT_SATIN)     # 首上附加装甲
    sl = np.zeros((5, 14), dtype=bool)                            # 窄小观察窗（三道防弹百叶缝）
    sl[0, :] = sl[2, :] = sl[4, :] = True
    paint_front(h, int(CY) - 7, 34, sl, GLASS_D, mat=MAT_GLASS)
    for sgn in (-1, 1):                                            # 前照灯 + 示廓灯
        h.box(141, 142, int(CY + sgn * 16), int(CY + sgn * 16) + 1, 32, 34, LAMP, emissive=True, material=MAT_GLASS)
        h.box(140, 141, int(CY + sgn * 17), int(CY + sgn * 17) + 2, 35, 36, STEEL_D, material=MAT_SATIN)
        h.box(142, 142, int(CY + sgn * 19), int(CY + sgn * 19) + 1, 37, 38, RED_EM, emissive=True, material=MAT_GLASS)
    paint_front(h, int(CY) + 12, 32, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO)
    for side in ("l", "r"):
        seam = np.zeros((12, 14), dtype=bool)                     # 车门缝 + 把手 + 侧窗
        seam[:, 0] = seam[:, 13] = True
        seam[0, :] = seam[11, :] = True
        paint_side(h, side, 117, 30, seam, SB_D, mat=MAT_SATIN)
        paint_side(h, side, 122, 35, np.ones((2, 2), dtype=bool), STEEL_D, mat=MAT_CHROME)
        paint_side(h, side, 123, 37, np.ones((3, 6), dtype=bool), GLASS_D, mat=MAT_GLASS)
        paint_side(h, side, 118, 32, digits_mask("79", scale=1), FACTION, mat=MAT_MATTE, chip=FACTION_LO)
    # 车顶：探照灯（cyl_x + 发光镜面）、短波天线 ×2、机枪架、舱盖、扶手
    h.cyl_x(CY + 9.0, 47.0, 2.6, 121, 128, STEEL_D, material=MAT_SATIN)
    h.cyl_x(CY + 9.0, 47.0, 2.0, 129, 129, LAMP, emissive=True, material=MAT_GLASS)
    h.box(123, 126, 39, 42, 44, 45, SB_DD, material=MAT_SATIN)
    h.tube((118, 19.0, 44), (115, 17.0, 62), 0.55, STEEL_D, material=MAT_CHROME)
    h.tube((118, 44.0, 44), (115, 46.0, 62), 0.55, STEEL_D, material=MAT_CHROME)
    h.cyl_z(128, CY - 8.0, 2.2, 44, 45, SB_DD, material=MAT_SATIN)
    h.box(127, 129, int(CY) - 10, int(CY) - 6, 45, 47, SB_DD, material=MAT_SATIN)
    h.cyl_x(CY - 8.0, 46.5, 0.9, 129, 140, STEEL_D, material=MAT_SATIN)
    h.box(125, 128, int(CY) - 5, int(CY) - 3, 45, 47, SB_DD, material=MAT_SATIN)
    h.box(130, 136, int(CY) - 5, int(CY) + 5, 44, 45, SB_D, material=MAT_SATIN)
    h.box(131, 134, int(CY) - 1, int(CY) + 1, 44, 46, GLASS_D, material=MAT_GLASS)
    # 检修梯（左侧 x 133）
    for zl in range(24, 42, 4):
        h.box(131, 132, 12, 12, zl, zl, STEEL_D, material=MAT_SATIN)
    h.box(131, 131, 12, 12, 22, 42, STEEL_D, material=MAT_CHROME)

    # --- 聚变舱 x 64..112, z 29..45 ---
    h.rrect_prism(64, 112, 13, 51, 29, 44, 2.5, RB, taper_top=1.5, bevel_z=0.8, material=MAT_SATIN)
    hazard(h, 64, 112, 0, L - 1, 30, 31, AMBER, DARK, MAT_SATIN, period=4)
    rivet_row(h, 66, 110, 42, STEEL_D, 4)
    rivet_row(h, 66, 110, 34, STEEL_D, 4)
    # 顶部隆起的一排铆接检修盖
    for k in range(5):
        xa = 68 + k * 8
        h.box(xa, xa + 6, 20, 43, 44, 45, SB_D, material=MAT_SATIN)
        h.box(xa, xa + 6, 20, 20, 45, 45, SB_L, material=MAT_SATIN)
        for (bx, by) in ((xa + 1, 21), (xa + 5, 21), (xa + 1, 42), (xa + 5, 42)):
            h.rgb[45, by, bx] = STEEL_D
    h.box(66, 110, 30, 33, 44, 45, SB_DD, material=MAT_SATIN)
    # 冷却铜管（顶部两侧 + 后段侧面）+ 中央歧管
    for yy_ in (CY - 15.0, CY + 15.0):
        h.cyl_x(yy_, 45.6, 1.3, 66, 110, COPPER, material=MAT_SATIN)
        for xc in (70, 86, 102):
            h.cyl_x(yy_, 45.6, 1.7, xc, xc, STEEL_D, material=MAT_SATIN)
    h.cyl_x(CY, 46.6, 1.7, 66, 110, COPPER, material=MAT_SATIN)
    for xc in (68, 82, 96, 108):
        h.cyl_x(CY, 46.6, 2.2, xc, xc, STEEL_D, material=MAT_SATIN)
    # 竖向波纹管（两侧后段 4 列）
    for yy0, sg_ in ((12.3, -1), (50.7, 1)):
        for xh in (67, 70, 73, 76):
            for zz_ in range(33, 44):
                r = 1.9 if zz_ % 2 == 0 else 1.35
                h.cyl_z(xh, yy0, r, zz_, zz_, COPPER_D if zz_ % 4 < 2 else STEEL_D, material=MAT_SATIN)
        # 侧面水平粗铜管
        h.cyl_x(yy0, 35.5, 1.5, 66, 80, COPPER, material=MAT_SATIN)
    # 黄底黑字俄文警示牌「ОПАСНО / ГОРЯЧО」（两侧）
    for yy_ in (12, 51):
        h.box(82, 112, yy_, yy_, 31, 43, AMBER, material=MAT_SATIN)
    # 车尾油桶 ×2（立式）
    for yy_ in (CY - 9.5, CY + 9.5):
        h.cyl_z(10, yy_, 4.3, 29, 43, SB_D, material=MAT_SATIN)
        h.cyl_z(10, yy_, 4.5, 33, 34, STEEL_D, material=MAT_SATIN)
        h.cyl_z(10, yy_, 4.5, 39, 40, STEEL_D, material=MAT_SATIN)
        h.cyl_z(10, yy_, 2.2, 43, 43, STEEL_L, material=MAT_CHROME)
    # 液压控制箱（带压力表）
    h.rrect_prism(15, 26, 12, 18, 29, 38, 1.2, SB_D, material=MAT_SATIN)
    h.box(16, 25, 12, 12, 35, 37, SB_L, material=MAT_SATIN)
    h.rgb[36, 12, 19] = LAMP
    h.rgb[36, 12, 22] = RED_EM
    # 电缆卷盘（x=34 两侧，挡泥板上方）
    for (y0, y1) in ((5, 9), (54, 58)):
        h.cyl_y(34, 24.5, 3.2, y0, y1, COPPER_D, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 4.0, y0, y0 + 1, SB_DD, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 4.0, y1 - 1, y1, SB_DD, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 1.5, y0, y1, STEEL_L, material=MAT_CHROME)

    # --- 发射架基座 x 20..52, z 29..36 + 回转支承 ---
    h.rrect_prism(20, 52, 18, 45, 29, 36, 2.2, SB_D, taper_top=1.6, bevel_z=0.8, material=MAT_SATIN)
    h.cyl_z(36, CY, 6.6, 35, 37, STEEL_D, material=MAT_SATIN)
    for ang in range(0, 360, 45):
        br = math.radians(ang)
        h.rgb[37, int(round(CY + 5.4 * math.sin(br))), int(round(36 + 5.4 * math.cos(br)))] = STEEL_L
    for xx_ in (23, 49):
        for yy_ in (21, 42):
            h.rgb[36, yy_, xx_] = STEEL_D
    h.box(20, 52, 30, 33, 36, 36, SB, material=MAT_SATIN)

    # --- 竖立百叶散热器 x 54..61, y 7..56, z 26..64 ---
    h.box(54, 61, 7, 9, 26, 64, SB_D, material=MAT_SATIN)
    h.box(54, 61, 54, 56, 26, 64, SB_D, material=MAT_SATIN)
    h.box(54, 61, 7, 56, 26, 28, SB_DD, material=MAT_SATIN)
    h.box(54, 61, 7, 56, 62, 64, SB, material=MAT_SATIN)
    h.box(54, 61, 7, 56, 64, 64, SB_L, material=MAT_SATIN)
    h.box(55, 55, 9, 54, 29, 62, GLOW, emissive=True, material=MAT_SATIN)
    for zz_ in range(29, 62):
        if zz_ % 4 == 1:                                           # 每 4 行留 1 行热辉光缝隙
            continue
        h.box(56, 60, 9, 54, zz_, zz_, STEEL_D if (zz_ // 3) % 2 else SB_D, material=MAT_SATIN)
    h.box(54, 61, 31, 33, 26, 64, SB_D, material=MAT_SATIN)
    h.box(55, 61, 9, 54, 44, 45, SB_DD, material=MAT_SATIN)
    for zc in (35, 50):
        h.box(54, 61, 7, 9, zc, zc, STEEL_D, material=MAT_SATIN)
        h.box(54, 61, 54, 56, zc, zc, STEEL_D, material=MAT_SATIN)
    ribbed_hose(h, 60, 65, 15.0, 31.0, 1.5, 2.0, COPPER_D, STEEL_D, MAT_SATIN)
    ribbed_hose(h, 60, 65, 48.0, 31.0, 1.5, 2.0, COPPER_D, STEEL_D, MAT_SATIN)

    # --- 车尾大型液压驻锄（斜插板 z 0..15）+ 两支液压支腿 ---
    for zz_ in range(0, 16):
        xsh = int(round(zz_ * 0.22))
        h.box(xsh, xsh + 2, 1, 62, zz_, zz_, SB_D if zz_ % 3 else SB, material=MAT_SATIN)
    h.box(0, 2, 1, 62, 0, 1, STEEL_D, material=MAT_SATIN)
    for yy_ in range(4, 62, 7):
        h.box(1 + (1 if (yy_ // 7) % 2 else 0), 2, yy_, yy_, 2, 14, STEEL_D, material=MAT_SATIN)
    for yy_ in (7.0, 56.0):
        h.tube((22, yy_, 28), (6, yy_, 11), 1.5, STEEL_D, material=MAT_SATIN)
        h.tube((13, yy_, 18.5), (4, yy_, 10), 0.9, STEEL_L, material=MAT_CHROME)

    # 侧面扶手（车体中段上沿）
    for yy_ in (12.0, 15.0, 48.0, 51.0):
        pass
    finish(h)
    # —— 漆面标记（finish 之后） ——
    for side in ("l", "r"):
        paint_side(h, side, 6, 25, digits_mask("79", scale=2), FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=3)
    m1 = text_mask("ОПАСНО", 6, FB)
    m2 = text_mask("ГОРЯЧО", 6, FB)
    for side in ("l", "r"):
        paint_side(h, side, 83, 37, m1, DARK, mat=MAT_MATTE)
        paint_side(h, side, 83, 32, m2, DARK, mat=MAT_MATTE)
    parts.append(export_part(h, OUT, "hull", pivot=(70.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 10 个车轮（wheel_l1..5 / wheel_r1..5，parent hull，绕 y 滚动）
    # =====================================================================
    for i, cx in enumerate(WXS):
        for side, (y0, y1) in (("l", YL), ("r", YR)):
            wv = VoxelVolume(W, L, H)
            wv.cyl_y(cx, WZC, W_R, y0, y1, RUBBER, material=MAT_MATTE)            # 轮胎
            for ang in range(0, 360, 24):                                          # 胎面块
                br = math.radians(ang)
                bx = int(round(cx + (W_R - 0.15) * math.cos(br)))
                bz = int(round(WZC + (W_R - 0.15) * math.sin(br)))
                wv.box(bx - 1, bx + 1, y0, y1, bz - 1, bz + 1, RUBBER_HI, material=MAT_MATTE)
            wv.cyl_y(cx, WZC, 6.7, y0, y1, SB_D, material=MAT_SATIN)               # 轮辋外圈
            wv.cyl_y(cx, WZC, 6.1, y0, y1, SB, material=MAT_SATIN)                 # 亮铝蓝轮盘
            wv.cyl_y(cx, WZC, 3.1, y0, y1, STEEL_D, material=MAT_SATIN)            # 轮毂
            wv.cyl_y(cx, WZC, 1.7, y0, y1, STEEL_L, material=MAT_CHROME)           # 中心盖
            for ang in range(0, 360, 60):                                          # 5 颗轮毂螺栓
                br = math.radians(ang + 12)
                bv = (int(round(cx + 4.5 * math.cos(br))), int(round(WZC + 4.5 * math.sin(br))))
                wv.cyl_y(bv[0], bv[1], 0.85, y0, y1, STEEL_L, material=MAT_CHROME)
            for ang in range(0, 360, 40):                                          # 轮盘通风孔
                br = math.radians(ang + 5)
                wv.cyl_y(int(round(cx + 3.9 * math.cos(br))), int(round(WZC + 3.9 * math.sin(br))), 0.55, y0, y1, SB_DD, material=MAT_MATTE)
            finish(wv, wt=1.10, cs=0.86)
            parts.append(export_part(wv, OUT, "%s%d" % ("wheel_l" if side == "l" else "wheel_r", i + 1),
                                     parent="hull", axis="y", limits=(-180.0, 180.0),
                                     pivot=(cx, (y0 + y1) / 2.0, WZC)))

    # =====================================================================
    # C. launcher：白漆导弹发射筒（x 27..44, z 36..96，父 hull，绕 y 俯仰 0..38°）
    # =====================================================================
    l = VoxelVolume(W, L, H)
    l.cyl_z(36, CY, 8.8, 36, 88, TUBE_W, material=MAT_SATIN)                       # 筒体
    for zz_ in (37, 60, 84):                                                       # 钢箍
        l.cyl_z(36, CY, 9.3, zz_, zz_ + 1, STEEL_D, material=MAT_SATIN)
    for zz_ in (40, 86):                                                           # 朱红警示环
        l.cyl_z(36, CY, 9.2, zz_, zz_ + 1, FACTION, material=MAT_MATTE)
    l.cyl_z(36, CY, 7.5, 89, 92, TUBE_W, material=MAT_SATIN)                       # 头部整流罩
    l.cyl_z(36, CY, 7.8, 90, 90, FACTION, material=MAT_MATTE)
    l.cyl_z(36, CY, 5.4, 92, 94, TUBE_W, material=MAT_SATIN)
    l.cyl_z(36, CY, 3.0, 94, 96, TUBE_W, material=MAT_SATIN)
    l.cyl_z(36, CY, 1.4, 96, 96, STEEL_L, material=MAT_CHROME)
    for ang in (45, 135, 225, 315):                                                # 四条对角纵向加强肋
        br = math.radians(ang)
        xx = 36 + 7.2 * math.cos(br)
        yy = CY + 7.2 * math.sin(br)
        l.tube((xx, yy, 38), (xx, yy, 88), 1.0, STEEL_D, material=MAT_SATIN)
        l.cyl_z(xx, yy, 1.5, 38, 39, STEEL_D, material=MAT_CHROME)
        l.cyl_z(xx, yy, 1.5, 87, 88, STEEL_D, material=MAT_CHROME)
    l.box(26, 28, 30, 33, 40, 86, STEEL_D, material=MAT_SATIN)                     # 背面电缆槽
    for zz_ in (46, 60, 74):
        l.box(26, 29, 29, 34, zz_, zz_ + 1, SB_DD, material=MAT_SATIN)
    for (ya, yb) in ((18, 20), (43, 45)):                                          # 侧臂（连耳轴）
        l.box(33, 43, ya, yb, 33, 42, SB_D, material=MAT_SATIN)
        for xx_ in (35, 41):
            l.rgb[35, ya if ya < 32 else yb, xx_] = STEEL_D
    l.cyl_y(36, 39.5, 2.6, 16, 19, STEEL_L, material=MAT_CHROME)                   # 耳轴
    l.cyl_y(36, 39.5, 2.6, 44, 47, STEEL_L, material=MAT_CHROME)
    l.cyl_y(36, 39.5, 3.2, 17, 18, STEEL_D, material=MAT_SATIN)
    l.cyl_y(36, 39.5, 3.2, 45, 46, STEEL_D, material=MAT_SATIN)
    for yy_ in (CY - 10.0, CY + 10.0):                                             # 液压俯仰缸 + 活塞杆
        l.tube((24, yy_, 35), (33, yy_, 41), 1.4, STEEL_D, material=MAT_SATIN)
        l.tube((30, yy_, 38.5), (36, yy_, 42), 0.9, STEEL_L, material=MAT_CHROME)
    l.box(30, 42, 17, 46, 34, 36, SB_DD, material=MAT_SATIN)                       # 基座横梁
    l.cyl_z(36, CY, 9.5, 44, 45, SB_D, material=MAT_SATIN)                         # 卡箍
    for ang in range(0, 360, 45):
        br = math.radians(ang)
        l.rgb[45, int(round(CY + 8.8 * math.sin(br))), int(round(36 + 8.8 * math.cos(br)))] = STEEL_D
    # 薄防盾（两侧）
    for (ya, yb) in ((15, 16), (47, 48)):
        l.box(28, 46, ya, yb, 31, 40, SB_D, material=MAT_SATIN)
        for xx_ in (30, 37, 44):
            l.rgb[39, ya if ya < 32 else yb, xx_] = STEEL_D
            l.rgb[32, ya if ya < 32 else yb, xx_] = STEEL_D
    finish(l, wt=1.12, cs=0.85)
    # —— 筒体涂装：竖排「为了祖国」+ 红星（两侧） ——
    for side in ("l", "r"):
        for ch, zb in zip("为了祖国", (71, 62, 53, 44)):
            m = text_mask(ch, 8)
            paint_side(l, side, 36 - m.shape[1] // 2, zb, m, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=zb)
        paint_side(l, side, 33, 79, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=1)
    parts.append(export_part(l, OUT, "launcher", parent="hull", axis="y", limits=(0.0, 38.0),
                             initial_angle=5.0, pivot=(36.0, CY, 36.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank p79 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-12s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()