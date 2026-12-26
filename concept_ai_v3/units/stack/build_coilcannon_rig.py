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
W, L, H = 240, 96, 146
W0 = 96                     # L1/L2/L4/L5 仍在 96×96 坐标里建，导出时整体 x+72 居中到 240 画布（基座中心 120）
XOFF = 72
CX = 47.5
TR = 30.0                     # 耳轴中心 (48, 48, 32)
PIVX, PIVZ = 120.0, 60.0
ELEV = 36.0                   # 炮身预置仰角（度）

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
# L2_mount：回转炮座（齿圈转盘 + 炮架底座 + A 形双颊板 + 齿弧 + 后配重箱）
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
    v.cyl_z(CX, CX, 20.5, 11, 14, AL_B, material=MAT_SATIN)
    v.cyl_z(CX, CX, 17.0, 14, 15, AL_BL, material=MAT_SATIN)
    # 装甲炮架底座
    v.rrect_prism(33, 63, 33, 63, 14, 22, 5.0, AL_B, taper_top=2.0, material=MAT_SATIN)
    # A 形双颊板（x 37..60, z 20..46；上窄下宽）+ 耳轴毂 + 齿弧
    for sgn in (-1, 1):
        ya, yb = (int(CX + 10), int(CX + 16)) if sgn > 0 else (int(CX - 16), int(CX - 10))
        v.rrect_prism(37, 60, ya, yb, 20, 66, 2.4, AL_BL, taper_top=7.0, taper_bottom=2.0, material=MAT_SATIN)
        face = yb if sgn > 0 else ya
        if sgn > 0:
            v.cyl_y(48, 60, 5.2, yb - 1, yb + 1, STEEL_D, material=MAT_SATIN)
            v.cyl_y(48, 60, 2.8, yb + 1, yb + 1, STEEL_L, material=MAT_CHROME)
        else:
            v.cyl_y(48, 60, 5.2, ya - 1, ya + 1, STEEL_D, material=MAT_SATIN)
            v.cyl_y(48, 60, 2.8, ya - 1, ya - 1, STEEL_L, material=MAT_CHROME)
        face_rect(v, face, 39, 58, 24, 29, BL, emi=False, mat=MAT_SATIN)
        face_rect(v, face, 39, 58, 30, 30, BL_L, emi=False, mat=MAT_SATIN)
        for xs_ in range(39, 59, 7):
            face_rect(v, face, xs_, xs_ + 1, 24, 29, BL_D, emi=False, mat=MAT_SATIN)
        # 俯仰弧形齿弧（耳轴下方 r 12..14.5, 角 205..275°）
        for deg in range(205, 276, 3):
            r0 = 13.0
            xx_ = int(round(48 + r0 * math.cos(math.radians(deg))))
            zz_ = int(round(60 + r0 * math.sin(math.radians(deg))))
            v.box(xx_, xx_ + 1, ya if sgn < 0 else ya, yb, zz_, zz_, STEEL_D, material=MAT_SATIN)
    # 后配重 / 发电箱（右后侧 x 18..36, y 52..72, z 12..30）+ 竖向散热格栅 + 青灯条
    v.rrect_prism(18, 36, 52, 72, 12, 22, 4.0, AL_D, taper_top=1.0, material=MAT_SATIN)
    for zz_ in range(14, 21, 2):
        face_rect(v, 72, 21, 34, zz_, zz_, CHAR, emi=False, mat=MAT_MATTE)
        face_rect(v, 52, 21, 34, zz_, zz_, CHAR, emi=False, mat=MAT_MATTE)
    face_rect(v, 72, 20, 35, 20, 21, COIL_E, emi=True, mat=MAT_GLASS)
    v.box(19, 35, 54, 70, 22, 23, AL_BL, material=MAT_SATIN)
    # 后部电气柜（x 30..44, y 56..70, z 22..32）+ 琥珀信标
    v.rrect_prism(30, 44, 56, 70, 12, 21, 3.0, AL_B, taper_top=1.0, material=MAT_SATIN)
    v.box(32, 42, 58, 68, 21, 22, AL_D, material=MAT_SATIN)
    v.box(35, 39, 61, 65, 22, 23, COIL_E, emissive=True, material=MAT_GLASS)
    v.box(48, 50, 36, 38, 66, 67, AL_D, material=MAT_SATIN)
    v.box(48, 50, 36, 38, 67, 68, AMBER, emissive=True, material=MAT_GLASS)
    return v


# =============================================================================
# L3_coilgun：古斯塔夫式「前后穿出」超长电磁线圈巨炮（240 宽画布，水平建在 z=60，绕耳轴 (120,60) 仰起 36°）
#   身管一体横贯炮架：x 66..228 = 162 体素长（≈ 基座直径 77 的 2.1 倍；其中炮尾向后穿出 54、炮口向前伸出 108）
#   炮尾(x70..108, r12.5) 从双颊板后方穿出、悬在降低后的后箱上方；穿颊滑筒(x106..136, r9.2) 从颊板间隙通过；
#   炮架前方粗大复进套筒(x134..156, r13.5 + 青色发光环) → 中段(x152..192, r9.2, 3 道线圈箍) →
#   前段细身管(x188..220, r4.8, 3 道线圈箍 + 分段钢箍) → 炮口制退器(x218..228)
# =============================================================================
def build_l3():
    g = VoxelVolume(W, L, H)
    AZ, yc = 60.0, 48
    # ---- 炮尾（后穿出段）x 66..108 ----
    g.rrect_prism(72, 108, yc - 12, yc + 12, AZ - 12, AZ + 12, 9.5, AL_B, taper_top=3.0, taper_bottom=2.4, material=MAT_SATIN)
    g.box(68, 73, yc - 9, yc + 9, AZ - 9, AZ + 9, CHAR, material=MAT_SATIN)
    g.box(66, 69, yc - 6, yc + 6, AZ - 6, AZ + 6, STEEL_D, material=MAT_SATIN)
    for yy in (yc - 4, yc + 3):
        g.box(65, 66, yy, yy + 1, AZ - 3, AZ + 3, AMBER, emissive=True, material=MAT_GLASS)
    # 顶部装填/耦合桥 + 青灯条
    g.box(78, 104, yc - 4, yc + 4, AZ + 12, AZ + 15, AL_D, material=MAT_SATIN)
    g.box(80, 102, yc - 2, yc + 2, AZ + 16, AZ + 16, COIL_E, emissive=True, material=MAT_GLASS)
    # 炮尾侧面铜绕组带 + 危险条
    for face in (yc - 12, yc + 12):
        face_rect(g, face, 76, 106, AZ - 8, AZ + 8, GOLD, emi=False, mat=MAT_SATIN)
        for x in range(76, 107, 3):
            face_rect(g, face, x, x, AZ - 8, AZ + 8, GOLD_D, emi=False, mat=MAT_SATIN)
        face_rect(g, face, 76, 106, AZ + 7, AZ + 8, GOLD_L, emi=False, mat=MAT_CHROME)
    hazard(g, 70, 72, yc - 12, yc - 10, AZ - 9, AZ + 9)
    hazard(g, 70, 72, yc + 10, yc + 12, AZ - 9, AZ + 9)
    # ---- 穿颊板滑筒 x 106..136（r 9.2，从双颊间隙 38..56 穿过）----
    g.cyl_x(yc, AZ, 9.2, 106, 136, AL_BL, r_in=5.8, material=MAT_SATIN)
    for xr in (106, 134):
        g.cyl_x(yc, AZ, 10.4, xr, xr, STEEL_D, r_in=6.4, material=MAT_SATIN)
    # ---- 炮架前方粗大复进套筒 x 134..156（r 13.5）+ 钢箍 + 青色发光环 ----
    g.cyl_x(yc, AZ, 13.5, 134, 156, AL_D, r_in=9.4, material=MAT_SATIN)
    for xr in (135, 139, 151, 155):
        g.cyl_x(yc, AZ, 14.1, xr, xr, STEEL_D, r_in=9.4, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 13.2, 145, 146, COIL_E, r_in=9.4, emissive=True, material=MAT_GLASS)
    g.box(144, 147, yc - 2, yc + 2, int(AZ + 12), int(AZ + 14), AL_D, material=MAT_SATIN)
    g.box(144, 147, yc - 1, yc + 1, int(AZ + 14), int(AZ + 14), COIL_E, emissive=True, material=MAT_GLASS)
    # ---- 中段身管 x 152..192（r 9.2）----
    g.cyl_x(yc, AZ, 9.2, 152, 192, AL_BL, r_in=5.6, material=MAT_SATIN)
    # ---- 前段细身管 x 188..220（r 4.8）----
    g.cyl_x(yc, AZ, 4.8, 188, 220, AL_BL, r_in=2.8, material=MAT_SATIN)
    # 线圈箍：中段 3 道（x160/170/180 r11.0），前段 3 道（x197/205/212 r7.2），青/紫交替
    collars = ((160, 11.0), (170, 11.0), (180, 11.0), (197, 7.2), (205, 7.2), (212, 7.2))
    for k, (x0, r_out) in enumerate(collars):
        r_in = r_out - 1.8
        glow = COIL_E if k % 2 == 0 else COIL_V
        g.cyl_x(yc, AZ, r_out, x0, x0 + 2, AL_L if k % 2 == 0 else AL_B, r_in=r_in, material=MAT_SATIN)
        g.cyl_x(yc, AZ, r_in, x0, x0 + 2, glow, r_in=max(2.0, r_in - 1.4), emissive=True, material=MAT_GLASS)
        g.box(x0, x0 + 2, yc - 1, yc + 1, int(AZ + r_out), int(AZ + r_out + 1), STEEL_D, material=MAT_SATIN)
        g.box(x0, x0 + 2, yc - 1, yc + 1, int(AZ - r_out - 1), int(AZ - r_out), STEEL_D, material=MAT_SATIN)
    # 分段钢箍（非发光）x 191 / 216
    for xr, rr_ in ((191, 9.8), (216, 6.4)):
        g.cyl_x(yc, AZ, rr_, xr, xr + 1, STEEL_D, r_in=rr_ - 1.8, material=MAT_SATIN)
    # ---- 炮口制退器 x 218..228：双室 + 侧排气暗槽 + 炮口紫电充能环 + 黑膛 ----
    g.cyl_x(yc, AZ, 7.2, 218, 228, AL_D, r_in=4.6, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 7.6, 218, 218, AL_L, r_in=4.6, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 7.6, 222, 223, AL_BL, r_in=4.6, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 7.6, 228, 228, STEEL_D, r_in=4.6, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 4.6, 227, 228, COIL_V, r_in=2.2, emissive=True, material=MAT_GLASS)
    g.cyl_x(yc, AZ, 2.2, 226, 228, (14, 18, 22), material=MAT_MATTE)
    for xs_ in (219, 225):
        g.box(xs_, xs_, yc - 3, yc + 3, int(AZ + 5), int(AZ + 7), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc - 3, yc + 3, int(AZ - 7), int(AZ - 5), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc - 7, yc - 6, int(AZ - 3), int(AZ + 3), CHAR, material=MAT_MATTE)
        g.box(xs_, xs_, yc + 6, yc + 7, int(AZ - 3), int(AZ + 3), CHAR, material=MAT_MATTE)
    # 身管顶亮线（中段 + 前段）
    for x in list(range(154, 190)) + list(range(190, 218)):
        zs = np.nonzero(g.occ[:, yc, x])[0]
        if len(zs):
            g.rgb[zs[-1], yc, x] = AL_L if x % 2 == 0 else STEEL
    finish(g, wt=1.13, cs=0.82, ao=0.15, za=0.94)
    g = rot_y(g, PIVX, PIVZ, ELEV)
    return g


# =============================================================================
# L4_power：左右侧储能电源舱（箱体 + 百叶 + 横置电容罐 + 青灯 + 电缆）
# =============================================================================
def build_l4():
    v = VoxelVolume(W, L, H)
    for side in (0, 1):
        x0, x1 = (6, 22) if side == 0 else (74, 90)
        v.rrect_prism(x0, x1, 30, 66, 8, 22, 3.0, AL_B, taper_top=1.4, material=MAT_SATIN)
        v.box(x0 + 3, x1 - 3, 34, 62, 22, 23, AL_BL, material=MAT_SATIN)
        for xc_ in (x0 + 4, x0 + 10):                              # 2 支横置电容罐
            v.cyl_y(xc_, 22.5, 3.4, 33, 63, AL_BL, material=MAT_SATIN)
            for yr in (36, 48, 60):
                lit = yr == 48
                v.cyl_y(xc_, 22.5, 3.7, yr, yr + 1, COIL_E if lit else (40, 110, 156), emissive=lit, material=MAT_GLASS)
        for zz_ in range(11, 21, 2):                               # 外侧散热百叶
            face = x0 if side == 0 else x1
            face_rect(v, face, 32, 64, zz_, zz_, CHAR, emi=False, mat=MAT_MATTE)
        v.box(x0 + 1, x1 - 1, 32, 64, 8, 9, BL, material=MAT_SATIN)   # 底部阵营蓝带
        v.box(x0 + 1, x1 - 1, 32, 34, 24, 24, COIL_V, emissive=True, material=MAT_GLASS)
        # 电缆：储能舱 → 炮座底座
        xx0 = x1 + 1 if side == 0 else x0 - 1
        v.tube((xx0, 48, 11), (36 if side == 0 else 60, 48, 15), 1.6, RUBBER_HI, material=MAT_MATTE)
    return v


# =============================================================================
# L5_details：控制柜 + 电枢弹箱 ×2 + 警示短柱 + 地灯 + 检修盖 + 电缆
# =============================================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    # 控制柜（前右 x 62..76, y 76..88, z 9..22）
    v.box(62, 76, 78, 88, 9, 19, CHAR_L, material=MAT_SATIN)
    v.box(62, 76, 78, 88, 19, 21, AL_D, material=MAT_SATIN)
    v.box(64, 69, 88, 88, 12, 18, GLASS, material=MAT_GLASS)
    for k in range(3):
        v.box(65 + k * 2, 65 + k * 2, 88, 88, 14 + (k % 2), 14 + (k % 2), COIL_E if k != 1 else AMBER, emissive=True, material=MAT_GLASS)
    v.box(63, 75, 88, 88, 21, 21, BL, material=MAT_SATIN)
    v.box(63, 75, 88, 88, 10, 11, BL_D, material=MAT_SATIN)
    v.box(71, 75, 88, 88, 13, 18, GLASS, material=MAT_GLASS)
    v.box(72, 74, 88, 88, 15, 15, BL_L, emissive=True, material=MAT_GLASS)
    v.box(62, 76, 78, 88, 22, 23, AL_BL, material=MAT_SATIN)
    # 电枢弹箱 ×2（前左 x 14..28, y 72..88）
    for y0 in (72, 82):
        v.box(14, 28, y0, y0 + 8, 9, 16, AL_D, material=MAT_SATIN)
        v.box(14, 28, y0, y0 + 8, 16, 17, AL_BL, material=MAT_SATIN)
        v.box(14, 14, y0, y0 + 8, 9, 17, AL_B, material=MAT_SATIN)
        v.box(15, 27, y0 + 4, y0 + 4, 17, 17, AL_D, material=MAT_SATIN)
        for xc_ in (17, 21, 25):
            v.cyl_z(xc_, y0 + 4, 1.8, 17, 22, GOLD, material=MAT_SATIN)
            v.cyl_z(xc_, y0 + 4, 1.0, 22, 23, COIL_V, emissive=True, material=MAT_GLASS)
        hazard(v, 15, 27, y0, y0, 12, 14)
    # 警示短柱 ×4（腿根旁）+ 地灯 ×4（圆盘边缘）
    for (sx, sy) in ((30, 12), (66, 12), (30, 84), (66, 84)):
        v.box(sx - 1, sx + 1, sy - 1, sy + 1, 6, 12, STEEL_D, material=MAT_SATIN)
        hazard(v, sx - 1, sx + 1, sy - 1, sy + 1, 8, 9, period=2)
        v.box(sx - 1, sx + 1, sy - 1, sy + 1, 13, 13, AMBER, emissive=True, material=MAT_GLASS)
    for (lx, ly) in ((48, 16), (48, 80), (16, 48), (80, 48)):
        v.box(lx - 2, lx + 2, ly - 2, ly + 2, 8, 9, CHAR, material=MAT_SATIN)
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 9, 10, AMBER, emissive=True, material=MAT_GLASS)
    # 电缆：控制柜 → 储能舱
    v.tube((62, 82, 11), (48, 78, 10), 1.6, RUBBER_HI, material=MAT_MATTE)
    # 甲板检修盖 ×2（圆盘上）
    for (x0, y0) in ((56, 26), (26, 56)):
        v.box(x0, x0 + 7, y0, y0 + 5, 8, 8, AL_D, material=MAT_SATIN)
        for c in ((x0 + 1, y0 + 1), (x0 + 6, y0 + 1), (x0 + 1, y0 + 4), (x0 + 6, y0 + 4)):
            v.box(c[0], c[0], c[1], c[1], 8, 8, STEEL_L, material=MAT_CHROME)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_mount", build_l2), ("L3_coilgun", build_l3),
                     ("L4_power", build_l4), ("L5_details", build_l5)]:
        v = fn()
        if name != "L3_coilgun":
            finish(v, wt=1.12, cs=0.80, ao=0.16, za=0.92)
            v2 = VoxelVolume(W, L, H)                    # 96 宽坐标 → 128 宽画布（x+16 居中）
            v2.occ[:, :, XOFF:XOFF + W0] = v.occ[:, :, :W0]
            v2.rgb[:, :, XOFF:XOFF + W0] = v.rgb[:, :, :W0]
            v2.emi[:, :, XOFF:XOFF + W0] = v.emi[:, :, :W0]
            v2.mat[:, :, XOFF:XOFF + W0] = v.mat[:, :, :W0]
            v = v2
        v._team = team_color.capture(v)
        p = export_part(v, OUT, name)
        p["team"] = team_color.write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("rig ->", rig)


if __name__ == "__main__":
    main()