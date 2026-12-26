#!/usr/bin/env python3
"""电磁线圈巨炮（COIL CANNON）· 2×2 格防御建筑 rig · 分层拆解版（5 层）· 全新设计（2026-12-26，父代理亲自设计）。

造型设定：2×2 格（96×96 基座）阵地上的一座「电磁线圈巨炮」固定炮台 —— 把线圈加速器的原理件直接立成防御工事：
  · L1_base    圆形刻度风格装甲基座：rrect 混凝土/钢板地台 + 钢板甲板 + 阵营蓝裙带 + 四角 hazard 挡块 + 四角琥珀地灯；
  · L2_mount   回转炮座：座圈转盘 + 装甲炮架壳体（后配重/冷凝箱）+ 双耳轴颊板（阵营蓝识别条）+ 耳轴毂铬帽 + 俯仰弧形齿弧；
  · L3_coilgun 电磁线圈炮身（绕耳轴仰起 30°）：炮尾脉冲耦合块（Marx/PFN）→ 复进套筒 → 5 级同轴驱动线圈
               （亮铝外护环 + 内嵌青/紫发光衬环 + 级间铜绕组 + 钢卡箍）→ 炮口聚能环 → 四叉放电爪（紫电爪尖）；
  · L4_power   脉冲电源舱：车尾式 3 联横置超级电容罐（青色环带）+ 顶部汇流母线（紫电缝）+ 铜排 + 冷却管路；
  · L5_details 控制柜（前右，蓝色面板条 + 青/琥珀指示灯）、警示短柱 ×4、备用「电枢」弹箱（铜柱）×2、电缆沟、地面标志灯。
  · 亮铝蓝主装甲 AL_B(148,164,182) 与 K-90「雷枷」同族；阵营色 = 建筑蓝 BL/BL_L/BL_D（team_color.capture）；
    发光 = 驱动线圈青 COIL_E / 紫电 COIL_V 隔级交替、电容罐青色环带、琥珀警示。
  · 零件（5 层，fold_unfold SPECS 名 "coilcannon"）：L1_base · L2_mount · L3_coilgun · L4_power · L5_details。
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
import team_color  # noqa: E402

OUT = HERE.parent / "rigs" / "coilcannon_rig"
W, L, H = 344, 96, 176
W0 = 96                     # L1/L2/L4/L5 仍在 96×96 坐标里建，导出时整体 x+124 居中到 344 画布（基座中心 172）
XOFF = 124
CX = 47.5
TR = 30.0                     # 耳轴中心 (48, 48, 32)
PIVX, PIVZ = 172.0, 60.0
ELEV = 22.0                   # 炮身预置仰角（度）：放平一点，便于大幅俯角

# ---- 色板（与 K-90 同族）----
AL_B = (148, 164, 182)
AL_BL = (176, 190, 206)
AL_L = (204, 214, 226)
AL_D = (114, 130, 150)
AL_DD = (80, 94, 112)
CHAR = (56, 62, 72)
CHAR_L = (82, 90, 102)
STEEL = (180, 188, 196)
STEEL_L = (226, 232, 238)
STEEL_D = (120, 128, 140)
GLASS = (22, 30, 40)
GOLD = (178, 134, 70)
GOLD_D = (122, 90, 48)
GOLD_L = (226, 184, 104)
COIL_E = (64, 196, 244)
COIL_V = (152, 104, 252)
AMBER = (250, 182, 66)
CYAN = (98, 212, 240)
LAMP = (252, 244, 220)
CONC = (88, 96, 104)          # 混凝土基座
CONC_L = (112, 120, 128)
CONC_D = (62, 70, 78)
DECK = (128, 136, 146)        # 防滑钢板甲板
DECK_D = (92, 100, 110)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)      # 阵营色（team_color 三档）
HY, HK = (232, 176, 48), (28, 30, 34)
RUBBER = (34, 36, 42)
RUBBER_HI = (70, 74, 84)


def finish(v, wt=1.12, cs=0.80, ao=0.16, za=0.92):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    return v


def hazard(v, x0, x1, y0, y1, z0, z1, period=4):
    x0, x1, y0, y1, z0, z1 = int(x0), int(x1), int(y0), int(y1), int(z0), int(z1)
    for x in range(x0, x1 + 1):
        c = HY if ((x // (period // 2)) % 2 == 0) else HK
        for z in range(z0, z1 + 1):
            for y in (y0, y1):
                if 0 <= z < v.H and 0 <= x < v.W and 0 <= y < v.L and v.occ[z, y, x]:
                    v.rgb[z, y, x] = c
                    v.mat[z, y, x] = MAT_SATIN


def face_rect(v, face, x0, x1, z0, z1, col, emi=None, mat=None):
    x0, x1, z0, z1 = int(x0), int(x1), int(z0), int(z1)
    for z in range(z0, z1 + 1):
        for x in range(x0, x1 + 1):
            if 0 <= z < v.H and 0 <= x < v.W and 0 <= face < v.L and v.occ[z, face, x]:
                v.rgb[z, face, x] = col
                if emi is not None:
                    v.emi[z, face, x] = bool(emi)
                if mat is not None:
                    v.mat[z, face, x] = mat


def rot_y(v, px, pz, deg):
    """把体积中 (x,z) 绕 (px,pz) 旋转 deg 度（x 正端抬高为 +deg）：逆映射最近邻取样，无空洞。"""
    out = VoxelVolume(v.W, v.L, v.H)
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    for x in range(v.W):
        for z in range(v.H):
            dx, dz = x - px, z - pz
            sx = int(round(px + dx * ca + dz * sa))
            sz = int(round(pz - dx * sa + dz * ca))
            if 0 <= sx < v.W and 0 <= sz < v.H:
                col = v.occ[sz, :, sx]
                if col.any():
                    out.occ[z, :, x] = col
                    out.rgb[z, col, x] = v.rgb[sz, col, sx]
                    out.emi[z, col, x] = v.emi[sz, col, sx]
                    out.mat[z, col, x] = v.mat[sz, col, sx]
    return out


# =============================================================================
# L1_base：十字四足基座（中心圆盘 + 4 条 45° 斜支腿 + 驻锄脚盘）
# =============================================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")     # [y,x]
    dx, dy = xs - 48.0, ys - 48.0
    rr = np.hypot(dx, dy)
    # 中心圆盘：混凝土底层 + 钢板甲板盘 + 外缘蓝裙带 + 刻度环
    for z in range(0, 6):
        m = rr <= 30.0
        v.occ[z][m] = True; v.rgb[z][m] = CONC if z >= 2 else CONC_D; v.mat[z][m] = MAT_MATTE
    for z in range(6, 9):
        m = rr <= 26.5
        v.occ[z][m] = True; v.rgb[z][m] = DECK if z == 8 else DECK_D; v.mat[z][m] = MAT_SATIN
    band = (rr > 28.2) & (rr <= 30.0) & (np.cos(np.arctan2(dy, dx) * 24) > -0.45)
    for z in range(2, 5):
        m = (rr > 28.2) & (rr <= 30.0)
        v.rgb[z][m] = BL if z == 3 else (BL_L if z == 4 else BL_D)
    ring = (rr > 21.0) & (rr <= 22.2)
    for z in range(8, 9):
        m = ring & (np.cos(np.arctan2(dy, dx) * 36) > 0.2)
        v.rgb[z][m] = AL_D
    # 4 条 45° 斜支腿（a 沿腿长 24..47，b 侧向 ±w）
    for ang in (45, 135, 225, 315):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        a = dx * ux + dy * uy
        b = -dx * uy + dy * ux
        halfw = 6.5 - np.clip((a - 30.0) / 17.0, 0.0, 1.0) * 2.5
        leg = (a >= 22.0) & (a <= 40.0) & (np.abs(b) <= halfw) & (rr > 27.0)
        toped = leg & (np.abs(b) > halfw - 1.6)
        for z in range(0, 7):
            v.occ[z][leg] = True; v.mat[z][leg] = MAT_SATIN
            v.rgb[z][leg] = DECK if z >= 4 else CONC
        v.rgb[5][toped & leg] = AL_D; v.rgb[6][leg] = AL_D
        v.rgb[6][leg & (np.abs(b) <= halfw - 1.6)] = DECK
        v.rgb[4][leg] = CONC_L
        # 液压筒 + 活塞杆（沿腿面）+ 驻锄脚盘（a 41..47）
        for t in range(28, 41):
            cx_, cy_ = 48 + ux * t, 48 + uy * t
            v.box(cx_ - 2, cx_ + 2, cy_ - 2, cy_ + 2, 6, 8, STEEL_D, material=MAT_SATIN)
        pad = (a >= 40.5) & (a <= 47.0) & (np.abs(b) <= 8.0)
        for z in range(0, 4):
            v.occ[z][pad] = True
            v.rgb[z][pad] = CONC_L if z >= 2 else CONC_D
            v.mat[z][pad] = MAT_SATIN
        v.rgb[3][pad] = AL_BL
        hz = pad & (a >= 43.0)
        v.rgb[3][hz & ((np.floor(b / 1.5).astype(int) % 2) == 0)] = HY
        v.rgb[3][hz & ((np.floor(b / 1.5).astype(int) % 2) == 1)] = HK
        # 脚盘中心琥珀地灯
        lx = int(round(48 + ux * 43.5)); ly = int(round(48 + uy * 43.5))
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 4, 4, AMBER, emissive=True, material=MAT_GLASS)
        # 腿根加强肋
        v.box(48 + ux * 30 - 4, 48 + ux * 30 + 4, 48 + uy * 30 - 4, 48 + uy * 30 + 4, 0, 9, AL_D, material=MAT_SATIN)
    return v


# =============================================================================
# L2_mount：红警「法国巨炮」式庞大方形装甲炮塔（72×72，≈基座 77；z 18..48）
#   + 耳轴两侧扇形护甲（mantlet fan，r 10..30）+ 齿圈转盘 + 后部后坐凹槽（给后穿出的炮尾让位）
#   绕 z 轴回转（pivot (140,47.5,12) ±180°）
# =============================================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - 48.0, ys - 48.0
    rr = np.hypot(dx, dy)
    aa = np.arctan2(dy, dx)
    # 齿圈转盘（外缘 36 齿）+ 转盘上盖
    v.cyl_z(CX, CX, 25.0, 8, 11, AL_D, material=MAT_SATIN)
    teeth = (rr > 24.0) & (rr <= 27.0) & (np.cos(aa * 36.0) > 0.35)
    for z in range(8, 11):
        v.occ[z] |= teeth; v.rgb[z][teeth] = STEEL_D; v.mat[z][teeth] = MAT_SATIN
    v.cyl_z(CX, CX, 20.5, 11, 17, AL_B, material=MAT_SATIN)
    # ---- 方形装甲炮塔主体 72×72（x/y 12..84），z 18..46 ----
    v.rrect_prism(12, 84, 12, 84, 18, 46, 9.0, AL_B, taper_bottom=3.0, taper_top=3.0, material=MAT_SATIN)
    v.rrect_prism(17, 79, 17, 79, 46, 48, 7.0, AL_D, taper_top=2.0, material=MAT_SATIN)       # 顶甲板
    # 表面装饰：阵营蓝腰带 + 竖向装甲缝 + 铆钉（只改 AL_B 面）
    def is_base(c):
        return tuple(int(x) for x in c) == AL_B
    for z in range(18, 47):
        for y in range(12, 85):
            for x in range(12, 85):
                if not v.occ[z, y, x] or not is_base(v.rgb[z, y, x]):
                    continue
                exposed_y = (y == 12 or not v.occ[z, y - 1, x]) or (y == 84 or not v.occ[z, y + 1, x])
                exposed_x = (x == 12 or not v.occ[z, y, x - 1]) or (x == 84 or not v.occ[z, y, x + 1])
                if not (exposed_y or exposed_x):
                    continue
                if 21 <= z <= 24:                      # 阵营蓝腰带
                    v.rgb[z, y, x] = BL if z != 23 else BL_L; v.mat[z, y, x] = MAT_SATIN
                elif z == 45:                           # 顶缘亮边 + 铆钉
                    v.rgb[z, y, x] = STEEL_L if ((x + y) % 8 == 0) else AL_L
                elif (x % 10 == 0) or (y % 10 == 0):    # 竖向装甲缝
                    v.rgb[z, y, x] = CHAR_L; v.mat[z, y, x] = MAT_MATTE
                elif z == 27 and ((x + y) % 5 == 0):    # 下排铆钉
                    v.rgb[z, y, x] = STEEL_L; v.mat[z, y, x] = MAT_CHROME
                elif z == 44 and ((x + y) % 5 == 0):    # 上排铆钉
                    v.rgb[z, y, x] = STEEL_L; v.mat[z, y, x] = MAT_CHROME
    # 顶甲板分块缝 + 角部铆钉
    for y in range(17, 80):
        for x in range(17, 80):
            if v.occ[47, y, x] and not v.occ[48, y, x]:
                if (x % 10 == 0) or (y % 10 == 0):
                    v.rgb[47, y, x] = CHAR_L; v.mat[47, y, x] = MAT_MATTE
                elif (x % 5 == 0) and (y % 5 == 0):
                    v.rgb[47, y, x] = STEEL_L
    # ---- 后部后坐凹槽（x 6..46, y 30..66, z 31..48 挖空；槽底 z 29..31 装甲底板）----
    for z in range(31, 49):
        v.occ[z, 30:66, 6:47] = False; v.emi[z, 30:66, 6:47] = False
    for z in (29, 30):
        v.occ[z, 30:66, 6:47] = True
        v.rgb[z, 30:66, 6:47] = AL_D if z == 30 else AL_DD
        v.mat[z, 30:66, 6:47] = MAT_SATIN
    # ---- 耳轴两侧扇形护甲（mantlet fan，r 10..30，角 -65°..+40°）----
    zz_, xx_ = np.meshgrid(np.arange(H), np.arange(W0), indexing="ij")
    fr = np.hypot(xx_ - 48.0, zz_ - 60.0)
    fang = np.degrees(np.arctan2(zz_ - 60.0, xx_ - 48.0))
    fan = (fr >= 10.0) & (fr <= 30.0) & (fang >= -65.0) & (fang <= 40.0)
    rim = fan & (fr >= 27.4)
    inner = fan & (fr <= 13.0)
    seam = fan & (np.abs(np.mod(fang + 65.0, 15.0)) < 0.9)
    rivet = fan & (fr >= 25.0) & (fr < 27.4) & (np.abs(np.mod(fang + 57.5, 15.0)) < 1.4)
    fan18, rim18, inner18, seam18, rivet18 = fan[18:], rim[18:], inner[18:], seam[18:], rivet[18:]
    for y in list(range(20, 30)) + list(range(66, 76)):
        v.occ[18:H, y, :W0] |= fan18
        col = v.rgb[18:H, y, :W0]
        col[fan18] = AL_BL; col[rim18] = AL_L; col[inner18] = AL_D; col[seam18] = AL_DD; col[rivet18] = STEEL_L
        mat = v.mat[18:H, y, :W0]; mat[fan18] = MAT_SATIN; mat[rivet18] = MAT_CHROME
    # 耳轴毂（两侧外盖 + 贯穿耳轴，兼作 L3 仰角 pivot 的父体支撑）
    v.cyl_y(48, 60, 7.5, 19, 29, STEEL_D, material=MAT_SATIN)
    v.cyl_y(48, 60, 7.5, 66, 76, STEEL_D, material=MAT_SATIN)
    v.cyl_y(48, 60, 5.0, 18, 19, STEEL_L, material=MAT_CHROME)
    v.cyl_y(48, 60, 5.0, 76, 77, STEEL_L, material=MAT_CHROME)
    v.cyl_y(48, 60, 4.5, 29, 67, STEEL_D, material=MAT_SATIN)
    # 炮塔前脸装甲板 + 蓝条 + 观察窗 + 顶面琥珀信标
    face_rect(v, 84, 52, 78, 26, 42, AL_BL, emi=False, mat=MAT_SATIN)
    face_rect(v, 84, 54, 76, 34, 36, BL_L, emi=False, mat=MAT_SATIN)
    for zz2 in (29, 32, 38):
        face_rect(v, 84, 56, 74, zz2, zz2, CHAR, emi=False, mat=MAT_MATTE)
    v.box(68, 72, 76, 80, 48, 50, AL_D, material=MAT_SATIN)
    v.box(69, 71, 77, 79, 50, 51, AMBER, emissive=True, material=MAT_GLASS)
    v.box(68, 72, 20, 24, 48, 50, AL_D, material=MAT_SATIN)
    v.box(69, 71, 21, 23, 50, 51, COIL_E, emissive=True, material=MAT_GLASS)
    return v


# =============================================================================
# L3_coilgun：细长「巴黎大炮 × 古斯塔夫」式超长电磁线圈身管（344 宽画布，水平建在 z=60，绕耳轴 (172,60) 仰 36°）
#   身管 x 124..342 = 218 体素长（≈ 基座直径 77 的 2.84 倍；炮尾后穿 48、炮口前伸 170）——细长夸张
#   炮尾(r11) → 穿颚滑筒(r10.5) → 复进套筒(r12) → 中段(r7.2, 3 道线圈箍) → 前段细身管(r3.8, 4 道线圈箍) → 制退器(r6.2)
#   两根液压俯仰缸（炮塔顶前部 → 中段身管两侧耳）
# =============================================================================
def build_l3():
    g = VoxelVolume(W, L, H)
    AZ, yc = 60.0, 48
    # ---- 炮尾（后穿出段）x 122..168 ----
    g.rrect_prism(128, 168, yc - 11, yc + 11, AZ - 11, AZ + 11, 9.0, AL_B, taper_top=2.6, taper_bottom=2.0, material=MAT_SATIN)
    g.box(124, 129, yc - 8, yc + 8, AZ - 8, AZ + 8, CHAR, material=MAT_SATIN)
    g.box(122, 125, yc - 5, yc + 5, AZ - 5, AZ + 5, STEEL_D, material=MAT_SATIN)
    for yy in (yc - 3, yc + 2):
        g.box(121, 122, yy, yy + 1, AZ - 2, AZ + 2, AMBER, emissive=True, material=MAT_GLASS)
    g.box(132, 162, yc - 3, yc + 3, AZ + 11, AZ + 14, AL_D, material=MAT_SATIN)
    g.box(134, 160, yc - 1, yc + 1, AZ + 15, AZ + 15, COIL_E, emissive=True, material=MAT_GLASS)
    for face in (yc - 11, yc + 11):
        face_rect(g, face, 130, 166, AZ - 7, AZ + 7, GOLD, emi=False, mat=MAT_SATIN)
        for x in range(130, 167, 3):
            face_rect(g, face, x, x, AZ - 7, AZ + 7, GOLD_D, emi=False, mat=MAT_SATIN)
        face_rect(g, face, 130, 166, AZ + 6, AZ + 7, GOLD_L, emi=False, mat=MAT_CHROME)
    hazard(g, 126, 128, yc - 11, yc - 9, AZ - 8, AZ + 8)
    hazard(g, 126, 128, yc + 9, yc + 11, AZ - 8, AZ + 8)
    # ---- 穿颚滑筒 x 164..196（r 10.5）+ 芯轴 ----
    g.cyl_x(yc, AZ, 10.5, 164, 196, AL_BL, r_in=7.2, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 4.5, 164, 196, STEEL_D, material=MAT_SATIN)
    for xr in (164, 194):
        g.cyl_x(yc, AZ, 11.4, xr, xr, STEEL_D, r_in=7.2, material=MAT_SATIN)
    # ---- 炮塔前方复进套筒 x 194..218（r 12.0）+ 钢箍 + 青色发光环 ----
    g.cyl_x(yc, AZ, 12.0, 194, 218, AL_D, r_in=8.2, material=MAT_SATIN)
    for xr in (195, 199, 214, 217):
        g.cyl_x(yc, AZ, 12.6, xr, xr, STEEL_D, r_in=8.2, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 11.6, 206, 207, COIL_E, r_in=8.2, emissive=True, material=MAT_GLASS)
    g.box(205, 208, yc - 2, yc + 2, int(AZ + 11), int(AZ + 13), AL_D, material=MAT_SATIN)
    g.box(205, 208, yc - 1, yc + 1, int(AZ + 13), int(AZ + 13), COIL_E, emissive=True, material=MAT_GLASS)
    # ---- 中段身管 x 216..276（r 7.2）----
    g.cyl_x(yc, AZ, 7.2, 216, 276, AL_BL, r_in=4.4, material=MAT_SATIN)
    # ---- 前段细身管 x 272..326（r 3.8）----
    g.cyl_x(yc, AZ, 3.8, 272, 326, AL_BL, r_in=2.2, material=MAT_SATIN)
    # 线圈箍：中段 x230/246/264（r 8.8），前段 x284/296/308/318（r 5.4），青/紫交替
    collars = ((230, 8.8), (246, 8.8), (264, 8.8), (284, 5.4), (296, 5.4), (308, 5.4), (318, 5.4))
    for k, (x0, r_out) in enumerate(collars):
        r_in = r_out - 1.6
        glow = COIL_E if k % 2 == 0 else COIL_V
        g.cyl_x(yc, AZ, r_out, x0, x0 + 2, AL_L if k % 2 == 0 else AL_B, r_in=r_in, material=MAT_SATIN)
        g.cyl_x(yc, AZ, r_in, x0, x0 + 2, glow, r_in=max(1.8, r_in - 1.2), emissive=True, material=MAT_GLASS)
        g.box(x0, x0 + 2, yc - 1, yc + 1, int(AZ + r_out), int(AZ + r_out + 1), STEEL_D, material=MAT_SATIN)
        g.box(x0, x0 + 2, yc - 1, yc + 1, int(AZ - r_out - 1), int(AZ - r_out), STEEL_D, material=MAT_SATIN)
    # 分段钢箍 x 274 / 330
    for xr, rr_ in ((274, 8.0), (330, 5.0)):
        g.cyl_x(yc, AZ, rr_, xr, xr + 1, STEEL_D, r_in=rr_ - 1.6, material=MAT_SATIN)
    # ---- 炮口制退器 x 326..342：双室 + 侧排气暗槽 + 炮口紫电充能环 + 黑膛 ----
    g.cyl_x(yc, AZ, 6.2, 326, 342, AL_D, r_in=3.8, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 6.6, 326, 326, AL_L, r_in=3.8, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 6.6, 332, 333, AL_BL, r_in=3.8, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 6.6, 342, 342, STEEL_D, r_in=3.8, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 3.8, 341, 342, COIL_V, r_in=1.8, emissive=True, material=MAT_GLASS)
    g.cyl_x(yc, AZ, 1.8, 340, 342, (14, 18, 22), material=MAT_MATTE)
    for xs_ in (328, 338):
        g.box(xs_, xs_, yc - 2, yc + 2, int(AZ + 4), int(AZ + 6), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc - 2, yc + 2, int(AZ - 6), int(AZ - 4), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc - 6, yc - 5, int(AZ - 2), int(AZ + 2), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc + 5, yc + 6, int(AZ - 2), int(AZ + 2), CHAR, material=MAT_MATTE)
    # 身管顶亮线（中段 + 前段）
    for x in list(range(218, 272)) + list(range(276, 326)):
        zs = np.nonzero(g.occ[:, yc, x])[0]
        if len(zs):
            g.rgb[zs[-1], yc, x] = AL_L if x % 2 == 0 else STEEL
    g = rot_y(g, PIVX, PIVZ, ELEV)
    # ---- 双液压俯仰缸：炮塔顶前部 → 中段身管两侧耳（随炮身同转）----
    A_s = 52.0
    bx = PIVX + A_s * math.cos(math.radians(ELEV))
    bz = PIVZ + A_s * math.sin(math.radians(ELEV))
    fz = 46.0
    fx = 196.0
    for yy in (27, 69):
        F = np.array([fx, float(yy), fz]); B = np.array([bx, float(yy), bz])
        g.tube(F, F + 0.55 * (B - F), 4.2, AL_D, material=MAT_SATIN)
        g.tube(F + 0.50 * (B - F), B, 2.6, STEEL_L, material=MAT_CHROME)
        g.tube(F + np.array([0.0, 0.0, 4.0]), F + np.array([0.0, 0.0, 7.0]), 4.6, HY, material=MAT_SATIN)
        g.box(fx - 4, fx + 4, yy - 3, yy + 3, int(fz) - 1, int(fz) + 3, AL_D, material=MAT_SATIN)
        ya_, yb_ = (yy - 4, 43) if yy < 48 else (53, yy + 4)
        g.box(int(bx) - 3, int(bx) + 4, ya_, yb_, int(bz) - 4, int(bz) + 4, AL_D, material=MAT_SATIN)
        g.box(int(bx) - 2, int(bx) + 3, yy - 3, yy + 3, int(bz) - 1, int(bz) + 1, GOLD, material=MAT_SATIN)
    finish(g, wt=1.13, cs=0.82, ao=0.15, za=0.94)
    return g


# =============================================================================
# L4_power：基座圆盘东西南北 4 个电容储能舱（斜支腿之间，z 6..17，不随炮塔转）
# =============================================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    pods = ((58, 92, 36, 60), (4, 38, 36, 60), (36, 60, 6, 34), (36, 60, 62, 86))   # E, W, N, S
    for (x0, x1, y0, y1) in pods:
        v.rrect_prism(x0, x1, y0, y1, 6, 16, 3.0, AL_B, taper_top=1.6, material=MAT_SATIN)
        v.box(x0 + 2, x1 - 2, y0 + 2, y1 - 2, 16, 17, AL_BL, material=MAT_SATIN)
        if x1 - x0 > y1 - y0:                      # 东西向：电容罐沿 y
            for yc2 in (y0 + 5, y1 - 6):
                v.cyl_z((x0 + x1) // 2, yc2, 3.0, 17, 21, AL_BL, material=MAT_SATIN)
                v.cyl_z((x0 + x1) // 2, yc2, 3.3, 19, 20, COIL_E, emissive=True, material=MAT_GLASS)
            for xx2 in range(x0 + 3, x1 - 2, 5):
                face_rect(v, y1, xx2, xx2 + 1, 9, 14, CHAR, emi=False, mat=MAT_MATTE)
                face_rect(v, y0, xx2, xx2 + 1, 9, 14, CHAR, emi=False, mat=MAT_MATTE)
        else:                                      # 南北向：电容罐沿 x
            for xc2 in (x0 + 5, x1 - 6):
                v.cyl_z(xc2, (y0 + y1) // 2, 3.0, 17, 21, AL_BL, material=MAT_SATIN)
                v.cyl_z(xc2, (y0 + y1) // 2, 3.3, 19, 20, COIL_E, emissive=True, material=MAT_GLASS)
            for yy2 in range(y0 + 3, y1 - 2, 5):
                face_rect(v, x1, yy2, yy2 + 1, 9, 14, CHAR, emi=False, mat=MAT_MATTE)
                face_rect(v, x0, yy2, yy2 + 1, 9, 14, CHAR, emi=False, mat=MAT_MATTE)
        v.box(x0 + 1, x1 - 1, y0 + 1, y0 + 2, 9, 10, BL, material=MAT_SATIN)        # 阵营蓝带
    return v


# =============================================================================
# L5_details：控制柜 + 电枢弹箱 ×2（南侧 y 87..95）+ 储能舱顶琥珀灯 ×4 + 线缆
# =============================================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    # 控制柜 x 12..26, y 87..95
    v.box(12, 26, 87, 95, 8, 22, CHAR_L, material=MAT_SATIN)
    v.box(12, 26, 95, 95, 10, 21, GLASS, material=MAT_GLASS)
    for k in range(4):
        v.box(14 + k * 3, 14 + k * 3, 95, 95, 13 + (k % 2) * 2, 14 + (k % 2) * 2, COIL_E if k != 2 else AMBER, emissive=True, material=MAT_GLASS)
    v.box(13, 25, 87, 95, 22, 23, AL_BL, material=MAT_SATIN)
    v.box(12, 26, 95, 95, 18, 19, BL, material=MAT_SATIN)
    # 电枢弹箱 ×2（x 40..54 与 60..74, y 87..95）
    for (x0, x1) in ((40, 54), (60, 74)):
        v.box(x0, x1, 87, 95, 8, 16, AL_D, material=MAT_SATIN)
        v.box(x0, x1, 87, 95, 16, 17, AL_BL, material=MAT_SATIN)
        v.box(x0, x0, 87, 95, 8, 17, AL_B, material=MAT_SATIN)
        for xc2 in (x0 + 3, x0 + 8, x0 + 12):
            v.cyl_z(xc2, 91, 1.8, 17, 20, GOLD, material=MAT_SATIN)
            v.cyl_z(xc2, 91, 1.0, 20, 21, COIL_V, emissive=True, material=MAT_GLASS)
        hazard(v, x0 + 2, x1 - 2, 95, 95, 11, 13)
    # 储能舱顶琥珀灯 ×4
    for (lx, ly) in ((75, 48), (21, 48), (48, 20), (48, 74), (90, 48), (6, 48), (48, 6), (48, 90)):
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 17, 18, CHAR, material=MAT_SATIN)
        v.box(lx, lx, ly, ly, 18, 18, AMBER, emissive=True, material=MAT_GLASS)
    # 线缆：控制柜 → 转盘底座
    v.tube((20, 87, 10), (36, 70, 10), 1.8, RUBBER_HI, material=MAT_MATTE)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    HINGE = {
        "L2_mount": dict(pivot=(float(PIVX), 47.5, 12.0), axis="z", limits=(-180.0, 180.0)),
        "L3_coilgun": dict(pivot=(float(PIVX), 48.0, float(PIVZ)), axis="y", parent="L2_mount", limits=(-14.0, 32.0)),
    }
    for name, fn in [("L1_base", build_l1), ("L2_mount", build_l2), ("L3_coilgun", build_l3),
                     ("L4_power", build_l4), ("L5_details", build_l5)]:
        v = fn()
        if name != "L3_coilgun":
            if name in ("L1_base", "L4_power", "L5_details"):
                finish(v, wt=1.12, cs=0.80, ao=0.16, za=0.92)
            v2 = VoxelVolume(W, L, H)                    # 96 宽坐标 → 280 宽画布（x+92 居中）
            v2.occ[:, :, XOFF:XOFF + W0] = v.occ[:, :, :W0]
            v2.rgb[:, :, XOFF:XOFF + W0] = v.rgb[:, :, :W0]
            v2.emi[:, :, XOFF:XOFF + W0] = v.emi[:, :, :W0]
            v2.mat[:, :, XOFF:XOFF + W0] = v.mat[:, :, :W0]
            v = v2
        v._team = team_color.capture(v)
        p = export_part(v, OUT, name, **HINGE.get(name, {}))
        p["team"] = team_color.write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    # 后坐行程（整根炮身沿炮轴向后滑 22 体素）+ 开炮特效锚点（炮口/线圈套筒）
    import json as _json
    rj = _json.loads(rig.read_text())
    ca, sa = math.cos(math.radians(ELEV)), math.sin(math.radians(ELEV))
    REC = 22.0
    tip_t = 341.0 - PIVX
    muz = [PIVX + tip_t * ca, 48.0, PIVZ + tip_t * sa]
    coil_x = 206.0
    coil = [PIVX + (coil_x - PIVX) * ca, 48.0, PIVZ + (coil_x - PIVX) * sa]
    for p in rj["parts"]:
        if p["name"] == "L3_coilgun":
            p["slide"] = [-REC * ca, 0.0, -REC * sa]
    rj["fx"] = {"axis": "slide", "recoil": REC, "dir": [ca, 0.0, sa], "muzzle": muz, "coil": coil,
                "recoilMs": 70, "returnMs": 830}
    print("ELEV", ELEV, "limits", [-14.0, 32.0], "-> 俯仰范围 %.0f°..+%.0f°" % (-ELEV + 32.0, -ELEV - (-14.0)))
    rig.write_text(_json.dumps(rj, indent=2) + "\n", encoding="utf-8")
    print("rig ->", rig)


if __name__ == "__main__":
    main()