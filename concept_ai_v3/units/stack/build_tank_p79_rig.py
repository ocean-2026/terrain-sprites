#!/usr/bin/env python3
"""产品 79「雪暴」聚变导弹车（苏联风格·玻璃大炮型）→ 精灵切片 sprite-stacking rig（亮色铝蓝版 · v3 重制）。

v3 重制（2026-12-25，按用户反馈）：
  ① 导弹改简单 —— 只保留**白色弹体 + 朱红阵营色弹头（ogive 逐段收尖）+ 弹体两侧各一颗红星**，去掉发射筒
     的加强肋 / 钢箍 / 警示环 / 电缆槽 / 「为了祖国」「79」字样；仅尾部保留钢制尾段与耳轴架。
  ② 导弹整体下沉 —— 轴线由 z62 降到 **z47.5**（导弹 y24..39 / z40..55）。车头驾驶室顶中线切出
     **18 宽 × 8 深的鞍形凹槽**（x113..142, y23..40, z39..46）让弹头躺进去；聚变舱中部同样下凹成导弹槽、
     两侧升成铜管肩台；散热器拆成左右两列侧置百叶堆夹住导弹 —— 「导弹躺在车体中线里」而不是架在高托架上。
  ③ 起竖耳轴随之下沉到 **(16, 31.5, 47.5)**；车尾起竖架 / 液压缸整体矮化；发射仍绕 y 负向抬到 -28°。

车体：10×10 重型轮式底盘（五轴十轮）；前部焊接驾驶室（中央导弹槽 + 两肩探照灯/舱盖/机枪/天线 + 窄观察窗百叶）；
中部铆接聚变舱（下沉导弹槽 + 两侧铜管肩台 + 波纹管 + 黄黑警示条 + 俄文「ОПАСНО / ГОРЯЧО」）；车尾起竖架
（基座 + 两侧轴承颊板 + 耳轴端盖 + 起竖液压缸）+ 大红「79」设备柜 + 立式油桶 + 电缆卷盘 + 大型液压驻锄。
亮色铝蓝 SB 系 + 朱红 FACTION 只做阵营标记；白色冬季识别条在挡泥板前缘。

车头朝 +x，y=CY(31.5)。画布 148×64×128。
零件（12）：hull · wheel_l1..5 · wheel_r1..5 · launcher(父 hull, 绕 y 俯仰 -28..0°，初始 0° 平躺)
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
W, L, H = 148, 64, 128
CY = 31.5
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# 导弹（平躺）轴线与耳轴 —— v3 整体下沉到 z47.5，车头 / 聚变舱中线都开槽让它躺进去
TCZ = 47.5          # 弹轴高度（v2 为 62.0）
TR = 8.4            # 弹体半径
PIVX, PIVZ = 16.0, 47.5
ELEV = -28.0        # 极限仰角（绕 y 负向 = 弹头抬起）

# 导弹槽（车头 / 聚变舱共用的中线凹槽）：y 23..40 宽 18，槽底 z=38（顶面），z39..46 挖空
TROUGH_Y0, TROUGH_Y1 = 23, 40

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


def cradle(v, xa, xb, z0, col=SB_D):
    """后甲板矮托架（静态）：U 形鞍座托住平躺导弹尾部，横梁顶 z39（弹底 z40）。z0 = 所坐甲板高度。"""
    v.box(xa, xb, 26, 37, z0, 36, col, material=MAT_SATIN)          # 立柱
    v.box(xa - 1, xb + 1, 21, 42, 37, 39, SB, material=MAT_SATIN)   # 鞍座横梁
    v.box(xa - 1, xb + 1, 22, 24, 40, 42, col, material=MAT_SATIN)  # 左颊
    v.box(xa - 1, xb + 1, 39, 41, 40, 42, col, material=MAT_SATIN)  # 右颊
    for xx_ in (xa, xb):
        v.rgb[39, 21, xx_] = STEEL_D
        v.rgb[39, 42, xx_] = STEEL_D
        v.rgb[33, 26, xx_] = STEEL_D
        v.rgb[33, 37, xx_] = STEEL_D


def saddle(v, xa, xb, floor_z, col=SB_D):
    """导弹槽内的鞍座垫块 + 左右导向颊（垫块顶=floor_z+1，弹底 z40；导颊 z39..41 贴槽壁）。"""
    v.box(xa, xb, 25, 38, floor_z, floor_z + 1, col, material=MAT_SATIN)
    v.box(xa, xb, 22, 24, floor_z + 1, floor_z + 3, col, material=MAT_SATIN)
    v.box(xa, xb, 39, 41, floor_z + 1, floor_z + 3, col, material=MAT_SATIN)
    v.box(xa, xb, 25, 38, floor_z, floor_z, SB, material=MAT_SATIN)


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
    # 侧裙板朱红冬季识别条 + 侧面工具箱
    for side, ysl in (("l", 11), ("r", 53)):
        paint_side_region(h, side, 32, 62, 22, 24, FACTION, mat=MAT_MATTE)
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
    # 车顶两肩（中间让给导弹槽）：右肩探照灯 + 舱盖，左肩机枪座 + 信号灯，两肩各一根短波天线 + 扶手
    h.cyl_x(CY + 12.0, 47.0, 2.3, 122, 129, STEEL_D, material=MAT_SATIN)   # 探照灯
    h.cyl_x(CY + 12.0, 47.0, 1.8, 130, 130, LAMP, emissive=True, material=MAT_GLASS)
    h.box(131, 137, 43, 49, 44, 45, SB_D, material=MAT_SATIN)              # 右肩舱盖
    h.box(132, 136, 44, 48, 44, 44, SB_DD, material=MAT_SATIN)
    h.box(133, 135, 45, 47, 45, 46, GLASS_D, material=MAT_GLASS)
    h.cyl_z(130, CY - 15.0, 2.2, 44, 45, SB_DD, material=MAT_SATIN)        # 左肩机枪座圈
    h.box(128, 132, int(CY) - 17, int(CY) - 13, 45, 47, SB_DD, material=MAT_SATIN)
    h.cyl_x(CY - 15.0, 46.5, 0.9, 131, 139, STEEL_D, material=MAT_SATIN)
    h.cyl_z(122, CY - 15.0, 1.3, 44, 45, SB_D, material=MAT_SATIN)         # 左肩通风帽
    for (ya_, yb_, tip_) in ((17.0, 15.5, 52), (46.0, 47.5, 52)):          # 短波天线 ×2
        h.tube((119, ya_, 44), (116, yb_, tip_), 0.55, STEEL_D, material=MAT_CHROME)
    for yy_ in (17.0, 46.0):                                               # 顶肩扶手
        h.tube((121, yy_, 44.7), (128, yy_, 44.7), 0.5, STEEL_D, material=MAT_CHROME)

    # 检修梯（左侧 x 133）
    for zl in range(24, 42, 4):
        h.box(131, 132, 12, 12, zl, zl, STEEL_D, material=MAT_SATIN)
    h.box(131, 131, 12, 12, 22, 42, STEEL_D, material=MAT_CHROME)

    # --- 聚变舱 x 64..112：中部下凹成导弹槽（顶 z38），两侧升起成管排肩台（y14..22 / 41..49, z39..45）---
    h.rrect_prism(64, 112, 13, 51, 29, 38, 2.5, RB, taper_top=1.2, bevel_z=0.8, material=MAT_SATIN)
    hazard(h, 64, 112, 0, L - 1, 30, 31, AMBER, DARK, MAT_SATIN, period=4)
    rivet_row(h, 66, 110, 36, STEEL_D, 4)
    rivet_row(h, 66, 110, 33, STEEL_D, 4)
    for xc in range(68, 111, 8):                                   # 槽底检修盖盖缝 + 螺栓
        h.rgb[38, 24:40, xc] = RB_D
    for xc in range(70, 110, 8):
        for yy_ in (26, 37):
            h.rgb[38, yy_, xc] = STEEL_D
    for (ya, yb) in ((14, 22), (41, 49)):                          # 两侧升高的铜管肩台
        h.box(66, 110, ya, yb, 39, 44, SB_D, material=MAT_SATIN)
        h.box(67, 109, ya + 1, yb - 1, 45, 45, SB, material=MAT_SATIN)
        for xc in range(70, 109, 8):                               # 肩台检修盖螺栓
            h.rgb[45, ya + 2, xc] = STEEL_D
            h.rgb[45, yb - 2, xc] = STEEL_D
            h.rgb[45, (ya + yb) // 2, xc + 4] = SB_L
        ypip = CY - 15.0 if ya < CY else CY + 15.0                # 冷却铜管沿肩台顶走（在导弹两侧）
        h.cyl_x(ypip, 46.4, 1.3, 68, 108, COPPER, material=MAT_SATIN)
        for xc in (72, 88, 104):
            h.cyl_x(ypip, 46.4, 1.7, xc, xc, STEEL_D, material=MAT_SATIN)
    # 竖向波纹管（两侧后段 4 列）
    for yy0, sg_ in ((12.3, -1), (50.7, 1)):
        for xh in (67, 70, 73, 76):
            for zz_ in range(33, 43):
                r = 1.9 if zz_ % 2 == 0 else 1.35
                h.cyl_z(xh, yy0, r, zz_, zz_, COPPER_D if zz_ % 4 < 2 else STEEL_D, material=MAT_SATIN)
        h.cyl_x(yy0, 35.5, 1.5, 66, 80, COPPER, material=MAT_SATIN)
    # 黄底黑字俄文警示牌「ОПАСНО / ГОРЯЧО」（两侧）
    for yy_ in (12, 51):
        h.box(82, 112, yy_, yy_, 31, 42, AMBER, material=MAT_SATIN)

    # --- 尾部起竖架支座（随导弹下沉到耳轴 z47.5）：基座 + 两侧轴承颊板 + 托座 + 起竖液压缸 ---
    h.rrect_prism(9, 26, 15, 48, 29, 38, 2.0, SB_D, taper_top=1.2, bevel_z=0.8, material=MAT_SATIN)
    h.box(10, 25, 16, 47, 38, 38, SB, material=MAT_SATIN)
    rivet_row(h, 11, 24, 36, STEEL_D, 4)
    for (ya, yb) in ((12, 17), (46, 51)):                          # 轴承颊板（夹住耳轴）
        h.box(11, 21, ya, yb, 38, 50, SB, material=MAT_SATIN)
        h.box(12, 20, ya, yb, 50, 51, SB, material=MAT_SATIN)
        h.box(14, 18, ya, yb, 52, 53, SB_L, material=MAT_SATIN)
    for ycap in (11, 52):                                          # 轴承端盖 + 中心钢帽
        h.cyl_y(PIVX, PIVZ, 3.8, ycap, ycap, STEEL_D, material=MAT_SATIN)
        h.cyl_y(PIVX, PIVZ, 1.7, ycap, ycap, STEEL_L, material=MAT_CHROME)
    h.box(11, 23, 22, 41, 38, 39, SB, material=MAT_SATIN)          # 基座顶部托座（托住弹尾）
    for yy_ in (CY - 4.5, CY + 4.5):                               # 起竖液压缸 + 活塞杆
        h.tube((29, yy_, 31), (23, yy_, 38), 1.6, STEEL_D, material=MAT_SATIN)
        h.tube((25, yy_, 35), (22, yy_, 40), 0.9, STEEL_L, material=MAT_CHROME)

    # --- 车尾立式油桶 ×2（挪到后甲板两侧，给起竖架让位）---
    for yy_ in (CY - 15.5, CY + 15.5):
        h.cyl_z(31, yy_, 4.3, 29, 43, SB_D, material=MAT_SATIN)
        h.cyl_z(31, yy_, 4.5, 33, 34, STEEL_D, material=MAT_SATIN)
        h.cyl_z(31, yy_, 4.5, 39, 40, STEEL_D, material=MAT_SATIN)
        h.cyl_z(31, yy_, 2.2, 43, 43, STEEL_L, material=MAT_CHROME)
    # 液压控制箱（带压力表）
    h.rrect_prism(36, 45, 12, 18, 29, 38, 1.2, SB_D, material=MAT_SATIN)
    h.box(37, 44, 12, 12, 35, 37, SB_L, material=MAT_SATIN)
    h.rgb[36, 12, 39] = LAMP
    h.rgb[36, 12, 42] = RED_EM
    # 中段甲板检修盖
    h.box(37, 44, 22, 41, 29, 30, SB_D, material=MAT_SATIN)
    for (bx, by) in ((38, 23), (43, 23), (38, 40), (43, 40)):
        h.rgb[30, by, bx] = STEEL_D
    # 电缆卷盘（x=34 两侧，挡泥板上方）
    for (y0, y1) in ((5, 9), (54, 58)):
        h.cyl_y(34, 24.5, 3.2, y0, y1, COPPER_D, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 4.0, y0, y0 + 1, SB_DD, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 4.0, y1 - 1, y1, SB_DD, material=MAT_SATIN)
        h.cyl_y(34, 24.5, 1.5, y0, y1, STEEL_L, material=MAT_CHROME)

    # --- 百叶散热器 x 54..61：拆成左右两列侧置百叶堆（y 7..22 / 41..56, z 26..50），中间让出导弹槽 ---
    for ya, yb, y_out, y_in in ((7, 22, (7, 9), (20, 22)), (41, 56, (54, 56), (41, 43))):
        h.box(54, 61, y_out[0], y_out[1], 26, 50, SB_D, material=MAT_SATIN)
        h.box(54, 61, y_in[0], y_in[1], 26, 50, SB_D, material=MAT_SATIN)
        h.box(54, 61, ya, yb, 26, 28, SB_DD, material=MAT_SATIN)
        h.box(54, 61, ya, yb, 49, 50, SB, material=MAT_SATIN)
        ly0, ly1 = y_out[1] + 1, y_in[0] - 1
        for zz_ in range(29, 49):
            if zz_ % 4 == 1:                                       # 每 4 行留 1 行热辉光缝隙
                h.box(54, 60, ly0, ly1, zz_, zz_, GLOW, emissive=True, material=MAT_SATIN)
            else:
                h.box(54, 60, ly0, ly1, zz_, zz_, STEEL_D if (zz_ // 3) % 2 else SB_D, material=MAT_SATIN)
        h.box(55, 61, ly0, ly1, 44, 45, SB_DD, material=MAT_SATIN)
        for zc in (35, 46):
            h.box(54, 61, y_out[0], y_out[1], zc, zc, STEEL_D, material=MAT_SATIN)
            h.box(54, 61, y_in[0], y_in[1], zc, zc, STEEL_D, material=MAT_SATIN)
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

    # --- 车头中央下凹导弹槽：驾驶室顶中线切出 18 宽 × 8 深的鞍形凹槽（x113..142, y23..40, z39..46）---
    h.occ[39:47, TROUGH_Y0:TROUGH_Y1 + 1, 113:143] = False
    h.emi[39:47, TROUGH_Y0:TROUGH_Y1 + 1, 113:143] = False
    h.mat[39:47, TROUGH_Y0:TROUGH_Y1 + 1, 113:143] = 0
    for xa_, xb_ in ((117, 120), (129, 132)):                      # 驾驶室槽底两只鞍座垫块（顶 z39 托弹底）
        saddle(h, xa_, xb_, 38)
    for xa_ in range(116, 139, 4):                                 # 槽沿包边铆点
        h.rgb[44, 22, xa_] = STEEL_D
        h.rgb[44, 41, xa_] = STEEL_D
    # --- 三处支撑：后甲板矮托架（U 形）+ 聚变舱槽底鞍座 + 驾驶室槽底鞍座 ---
    cradle(h, 46, 49, 29)       # 后托架（后甲板 z29，横梁顶 z39）
    saddle(h, 83, 88, 38)       # 中鞍座（聚变舱槽底 z38）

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
    # C. launcher：简化导弹 —— 白色弹体 + 阵营色弹头（ogive 收尖）+ 弹体两侧各一颗红星；
    #    平躺在车体中线导弹槽里（轴心 z47.5，y24..39 / z40..55）；仅弹尾保留钢制尾段 / 耳轴架；
    #    父 hull，绕 y 俯仰 -28..0°（负向 = 弹头 +x 端上仰），初始 0°
    # =====================================================================
    l = VoxelVolume(W, L, H)
    l.cyl_x(CY, TCZ, TR, 18, 124, TUBE_W, material=MAT_SATIN)                # 白色弹体
    l.cyl_x(CY, TCZ, TR + 0.25, 124, 125, STEEL_D, material=MAT_SATIN)       # 弹体 / 弹头分界钢箍
    l.cyl_x(CY, TCZ, TR, 126, 131, FACTION, material=MAT_MATTE)              # 阵营色弹头（等径段）
    l.cyl_x(CY, TCZ, 7.2, 132, 135, FACTION, material=MAT_MATTE)             # 逐段收尖（ogive）
    l.cyl_x(CY, TCZ, 5.6, 136, 138, FACTION, material=MAT_MATTE)
    l.cyl_x(CY, TCZ, 4.0, 139, 141, FACTION, material=MAT_MATTE)
    l.cyl_x(CY, TCZ, 2.6, 142, 143, FACTION, material=MAT_MATTE)
    l.cyl_x(CY, TCZ, 1.6, 144, 145, FACTION, material=MAT_MATTE)
    l.cyl_x(CY, TCZ, 0.8, 146, 146, STEEL_L, material=MAT_CHROME)            # 引信尖端
    # 尾部钢制尾段 + 尾板
    l.cyl_x(CY, TCZ, 8.7, 14, 17, STEEL_D, material=MAT_SATIN)
    l.cyl_x(CY, TCZ, 7.4, 14, 14, SB_DD, material=MAT_MATTE)
    l.cyl_x(CY, TCZ, 8.9, 17, 17, STEEL_L, material=MAT_CHROME)
    # 耳轴架（贴在弹尾两侧，连到耳轴）+ 尾部托梁 + 起竖缸耳座
    for (ya, yb) in ((18, 22), (41, 45)):
        l.box(11, 22, ya, yb, 43, 52, SB_D, material=MAT_SATIN)
        yv = ya if ya < 32 else yb
        for (xx_, zz_) in ((13, 45), (20, 45), (13, 50), (20, 50)):
            l.rgb[zz_, yv, xx_] = STEEL_D
    l.box(12, 21, 23, 40, 40, 43, SB_D, material=MAT_SATIN)
    for yy_ in (CY - 4.5, CY + 4.5):
        l.box(20, 24, int(yy_) - 1, int(yy_) + 1, 39, 41, SB_D, material=MAT_SATIN)
    l.cyl_y(PIVX, PIVZ, 2.5, 12, 18, STEEL_L, material=MAT_CHROME)
    l.cyl_y(PIVX, PIVZ, 2.5, 45, 51, STEEL_L, material=MAT_CHROME)
    l.cyl_y(PIVX, PIVZ, 3.4, 17, 18, STEEL_D, material=MAT_SATIN)
    l.cyl_y(PIVX, PIVZ, 3.4, 45, 46, STEEL_D, material=MAT_SATIN)
    finish(l, wt=1.12, cs=0.85)
    # —— 弹体涂装：全弹只有一颗星（左右两侧对称各一颗）——
    for side in ("l", "r"):
        paint_side(l, side, 92, 44, STAR7_MASK, FACTION, mat=MAT_MATTE, chip=FACTION_LO, seed=1)
    parts.append(export_part(l, OUT, "launcher", parent="hull", axis="y", limits=(ELEV, 0.0),
                             initial_angle=0.0, pivot=(PIVX, CY, PIVZ)))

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