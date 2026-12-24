#!/usr/bin/env python3
"""产品 130「红色雷暴」聚变电磁突击坦克（苏联风格）→ 精灵切片 sprite-stacking rig。

苏联超重型四履带铸铁堡垒：扁平飞碟式装甲壳体 + 四履带（每侧双履带并列）+ 外挂 ERA / 格栅装甲，
深橄榄绿涂装，车首斜面白色冬季识别条 + 红星 + 近卫军徽；车体中部聚变动力舱（一排铆接检修盖、
散热百叶、磁流体冷却管道、波纹管阀门、黄黑警示条）；大型铸造低矮炮塔后部加长（超导线圈 /
电容组 / 两组后置散热器）；超长方形双轨电磁轨道炮 + 粗壮耳轴 + 巨大炮口制退框架；
炮塔顶老式高射机枪、红外探照灯、激光测距仪、通信天线；车侧手写白漆「130」与「为了祖国」标语。

车头朝 +x（rig 空间），左右关于 y=CY 镜像。画布 148×88×58。
零件（17）：hull · track_l_outer/inner · track_r_inner/outer · sprocket_front/rear_l/r ·
turret(z) · gun(y, 父 turret) · aa_mount(z, 父 turret) · aa_barrel(y, 父 aa_mount) ·
searchlight(z, 父 turret) · fan_l/fan_r(x, 父 turret)
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "tank_p130_rig"
W, L, H = 148, 88, 58
CY = 43.5                       # 对称轴（镜像 y' = 87 - y）
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

# ---------------- 色板（亮色铝蓝装甲 + 朱红阵营标记色） ----------------
# 主装甲一律走亮色铝蓝（冷色浅银蓝）；朱红 FACTION 只留给阵营标记（识别条 / 红星 / 近卫军徽 / 编号 / 标语），
# 不参与任何装甲底色或机械件，保证远看「钢蓝车身 + 一道朱红阵营标」。
SB = (118, 148, 172)            # 铝蓝主装甲（亮色系）
SB_L = (148, 176, 198)          # 受光铝蓝
SB_D = (86, 112, 136)           # 暗铝蓝
SB_DD = (58, 82, 102)           # 阴影腔体
STEEL = (148, 156, 164)
STEEL_D = (98, 106, 114)
STEEL_L = (202, 208, 214)
BRASS = (186, 158, 92)
RUST = (116, 64, 40)
COPPER = (170, 104, 58)
COPPER_D = (112, 66, 40)
FACTION = (206, 66, 50)         # 阵营标记色：褪色朱红（识别条 / 车首条带 / 炮管环带）
FACTION_HI = (232, 112, 88)     # 朱红高光（红星掉漆/磨损）
FACTION_LO = (150, 46, 36)      # 朱红暗部（涂装磨损露底）
WHITE = FACTION                 # 兼容旧引用：原白色涂装全部改用阵营朱红
RED = FACTION                   # 褪色红星 = 阵营色
RED_L = FACTION_HI
RED_EM = (244, 54, 38)          # 红色示廓灯
AMBER = (236, 172, 52)          # 黄色反应堆警示灯
CYAN = (84, 214, 238)           # 超导线圈辉光
CYAN_D = (44, 128, 150)
GLASS_D = (24, 32, 38)
RUBBER = (28, 30, 34)
RUBBER_HI = (60, 64, 70)
LINK = (52, 56, 62)
DARK = (20, 24, 28)


def mirror_y(y):
    return L - 1 - y


# ---------------- 通用工具 ----------------
def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    return m & occ


def hazard(vol, x0, x1, y0, y1, z0, z1, period=4):
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]
    band = (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1) & (zz >= z0) & (zz <= z1)
    ex = exposed(vol)
    stripe = (((xx + zz) // 2) % (period // 2)) == 0
    m = band & ex
    vol.rgb[m & stripe] = AMBER
    vol.rgb[m & ~stripe] = DARK
    vol.emi[m] = False
    vol.mat[m] = MAT_SATIN


def paint_side(vol, side, x0, z0, mask, col, mat=None, chip=None, seed=0):
    """把 2D 像素图（行 0 = 顶部、列 0 = 左）贴到侧面最外层 voxel。
    side='r'（+y 侧，yaw≈0 可见）列随 +x 自然左→右；side='l'（-y 侧）列反向以保持可读。"""
    hh, ww = mask.shape
    for j in range(hh):
        z = z0 + (hh - 1 - j)
        if z < 0 or z >= vol.H:
            continue
        row = mask[j][::-1] if side == "l" else mask[j]
        for i in range(ww):
            if not row[i]:
                continue
            x = x0 + i
            if x < 0 or x >= vol.W:
                continue
            ys = np.nonzero(vol.occ[z, :, x])[0]
            if len(ys) == 0:
                continue
            y = ys[0] if side == "l" else ys[-1]
            c = col
            if chip is not None and ((x * 7 + z * 13 + seed * 5) % 17) < 2:
                c = chip
            vol.rgb[z, y, x] = c
            vol.emi[z, y, x] = False
            if mat is not None:
                vol.mat[z, y, x] = mat


def paint_front(vol, y0, z0, mask, col, mat=None, chip=None):
    """把 2D 像素图（行 0 = 顶部、列 0 = 左）贴到正面最外层 voxel（最大 x）。"""
    hh, ww = mask.shape
    for j in range(hh):
        z = z0 + (hh - 1 - j)
        if z < 0 or z >= vol.H:
            continue
        for i in range(ww):
            if not mask[j, i]:
                continue
            y = y0 + i
            if y < 0 or y >= vol.L:
                continue
            xs = np.nonzero(vol.occ[z, y, :])[0]
            if len(xs) == 0:
                continue
            x = xs[-1]
            c = col
            if chip is not None and ((x + y * 3 + z * 5) % 19) < 3:
                c = chip
            vol.rgb[z, y, x] = c
            vol.emi[z, y, x] = False
            if mat is not None:
                vol.mat[z, y, x] = mat


def paint_top(vol, x0, y0, mask, col, mat=None):
    """把 2D 像素图（行=y、列=x）贴到顶面最外层 voxel（最大 z）。"""
    hh, ww = mask.shape
    for j in range(hh):
        y = y0 + j
        if y < 0 or y >= vol.L:
            continue
        for i in range(ww):
            if not mask[j, i]:
                continue
            x = x0 + i
            if x < 0 or x >= vol.W:
                continue
            zs = np.nonzero(vol.occ[:, y, x])[0]
            if len(zs) == 0:
                continue
            z = zs[-1]
            vol.rgb[z, y, x] = col
            vol.emi[z, y, x] = False
            if mat is not None:
                vol.mat[z, y, x] = mat


def dot_top(vol, x, y, col):
    zs = np.nonzero(vol.occ[:, int(y), int(x)])[0]
    if len(zs):
        vol.rgb[zs[-1], int(y), int(x)] = col


def ribbed_hose(vol, x0, x1, cy, cz, r0, r1, col_a, col_b, mat=MAT_MATTE):
    """沿 x 轴的波纹管：奇数环半径 r0、偶数环半径 r1，交替着色。"""
    zz, yy = np.mgrid[0:vol.H, 0:vol.L]
    for x in range(int(x0), int(x1) + 1):
        r = r0 if (x % 2 == 0) else r1
        m = ((yy - cy) ** 2 + (zz - cz) ** 2) <= r * r
        vol.occ[:, :, x] |= m
        vol.rgb[:, :, x][m] = col_a if (x % 4 < 2) else col_b
        vol.mat[:, :, x][m] = mat
        vol.emi[:, :, x][m] = False


def text_mask(s, size, font_path=FONT_BOLD):
    f = ImageFont.truetype(font_path, size)
    tmp = Image.new("L", (int(size * len(s) * 1.4) + 24, size * 2 + 12), 0)
    d = ImageDraw.Draw(tmp)
    d.text((4, 2), s, font=f, fill=255)
    a = np.array(tmp) > 110
    ys, xs = np.nonzero(a)
    return a[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]


DIGITS = {
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
}


def digits_mask(s, scale=2, gap=1):
    cols = []
    for ch in s:
        g = np.array([[c == "#" for c in row] for row in DIGITS[ch]], dtype=bool)
        g = np.kron(g, np.ones((scale, scale), dtype=bool))
        cols.append(g)
        cols.append(np.zeros((g.shape[0], gap * scale), dtype=bool))
    return np.concatenate(cols[:-1], axis=1)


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
STAR_MASK = np.array([[c == "#" for c in r] for r in STAR11], dtype=bool)

# 近卫军徽（简化：金边盾 + 橙黑圣乔治绶带 + 金星）
GUARD9 = [
    "..#...#..",
    ".#######.",
    "##.###.##",
    "#.#...#.#",
    "#.#####.#",
    "#.#...#.#",
    "##.###.##",
    ".#######.",
    "..#...#..",
]


def guard_mask():
    m = np.zeros((9, 9), dtype=bool)
    pal = {}
    for j, row in enumerate(GUARD9):
        for i, c in enumerate(row):
            if c == "#":
                m[j, i] = True
    return m


# ---------------- 履带 / 主动轮 ----------------
def track_vol(y0, y1, *, x0=5, x1=133, zc=9.0, r_out=8.2, r_in=5.4, wheels=False):
    """单条履带：体育场环带 + 履带板花纹 + 外缘抓地齿；wheels=True 时在内腔补静态负重轮盘。"""
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    cxs = np.clip(xx.astype(np.float32), 13.0, 125.0)
    d = np.sqrt((xx - cxs) ** 2 + (zz - zc) ** 2)
    band = (d <= r_out) & (d >= r_in) & (yy >= y0) & (yy <= y1) & (xx >= x0) & (xx <= x1 + 1)
    lug = (d > r_out) & (d <= r_out + 1.0) & (yy >= y0) & (yy <= y1) & (xx >= x0 - 1) & (xx <= x1 + 2)
    link = ((xx + (zz // 3)) // 3) % 2 == 0
    m = band | lug
    v.occ[m] = True
    v.rgb[band & link] = LINK
    v.rgb[band & ~link] = RUBBER
    v.rgb[lug] = RUBBER_HI
    v.mat[m] = MAT_MATTE
    # 履带板销孔点 + 侧缘磨损亮线
    pin = band & ((xx % 6) == 3) & ((zz == 2) | (zz == 16))
    v.rgb[pin] = STEEL_D
    edge = band & (d > r_out - 0.8) & link
    v.rgb[edge] = (76, 80, 84)
    if wheels:
        for cx in (13.0, 125.0):
            dx_ = xx - cx
            dz_ = zz - zc
            dist = np.hypot(dx_, dz_)
            th = np.arctan2(dz_, dx_)
            disc = (dist <= 4.3) & (yy >= y0) & (yy <= y1)
            v.occ[disc] = True
            v.rgb[disc] = STEEL_D
            v.mat[disc] = MAT_SATIN
            hub = disc & (dist <= 1.5)
            v.rgb[hub] = STEEL_L
            v.mat[hub] = MAT_CHROME
            spoke = disc & (dist > 1.5) & (np.sin(th * 2.0 + 0.5) > 0.35)
            v.rgb[spoke] = (36, 40, 44)
    return v


def sprocket_vol(cx, y0, y1, cz=9.0, r_tip=5.2, r_root=4.0):
    """带 8 齿的主动轮 / 诱导轮，绕 y 轴旋转。"""
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    dx = xx - cx
    dz = zz - cz
    dist = np.hypot(dx, dz)
    th = np.arctan2(dz, dx)
    tooth = np.cos(th * 8.0) > 0.05
    rad = np.where(tooth, r_tip, r_root)
    disc = (dist <= rad) & (yy >= y0) & (yy <= y1)
    v.occ[disc] = True
    v.rgb[disc] = STEEL_D
    v.mat[disc] = MAT_SATIN
    hub = disc & (dist <= 1.7)
    v.rgb[hub] = STEEL_L
    v.mat[hub] = MAT_CHROME
    # 4 辐镂空（暗色凹槽）
    spoke = disc & (dist > 1.7) & (dist <= r_root) & (np.abs(np.sin(th * 2.0 + 0.4)) < 0.32)
    v.rgb[spoke] = (38, 42, 46)
    # 外侧面轮缘亮点
    ring = disc & (dist > r_root - 0.9) & (yy == y0)
    v.rgb[ring] = (86, 92, 96)
    cap = disc & (dist <= 1.0) & ((yy == y0) | (yy == y1))
    v.rgb[cap] = RED_EM
    v.emi[cap] = True
    return v


# ---------------- 主装配 ----------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []

    # =====================================================================
    # A. 车体 hull
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # 底部托带舱 / 车腹
    h.rrect_prism(5, 133, 21, 66, 9, 21, 6.0, SB_D, taper_bottom=2.0)
    h.box(10, 128, 26, 61, 8, 9, SB_DD, material=MAT_MATTE)
    for xs in (22, 40, 58, 76, 94, 112, 126):                       # 车腹加强肋
        h.box(xs, xs + 1, 23, 64, 8, 8, DARK, material=MAT_MATTE)

    # 扁平飞碟式上装甲壳体（外扩盖住履带上方）
    h.rrect_prism(3, 135, 3, 84, 19, 33, 14.0, SB, taper_bottom=4.2, taper_top=2.2)
    # 首上大倾角楔形鼻（IS-7 / 279 混合）：逐层后收的箭簇首
    for z in range(21, 34):
        t = (z - 21) / 12.0
        xf = 141.0 - 1.30 * (z - 21)
        hw = 29.0 - 4.6 * t
        h.rrect_prism(108, xf, CY - hw, CY + hw, z, z, 4.5, SB_L if z >= 26 else SB, material=MAT_SATIN)
    # 首上鼻脊亮线
    for z in range(24, 34):
        t = (z - 21) / 12.0
        xf = int(141.0 - 1.30 * (z - 21))
        for dy in (-1, 0, 1):
            h.rgb[z, int(round(CY + dy)), xf] = (170, 198, 220)

    # ---------- 驾驶员舱（车体前部中央，窄小观察窗 + 防弹百叶） ----------
    h.rrect_prism(112, 123, CY - 8, CY + 8, 33, 37, 3.6, SB, taper_top=1.6)
    h.box(124, 124, CY - 5, CY + 5, 34, 36, GLASS_D, material=MAT_GLASS)      # 观察窗
    for zz in (34, 36):                                                       # 厚重防弹百叶
        h.box(124, 125, CY - 6, CY + 6, zz, zz, STEEL_D, material=MAT_SATIN)
    h.box(124, 125, CY - 6, CY - 5, 35, 35, STEEL_D, material=MAT_SATIN)
    h.box(124, 125, CY + 5, CY + 6, 35, 35, STEEL_D, material=MAT_SATIN)
    h.box(114, 121, CY - 5, CY + 5, 37, 38, SB_D, material=MAT_SATIN)         # 舱盖
    h.box(114, 115, CY - 4, CY + 4, 38, 38, STEEL_D, material=MAT_SATIN)      # 铰链
    h.box(120, 121, CY - 1, CY + 1, 38, 39, BRASS, material=MAT_CHROME)       # 把手

    # ---------- 聚变动力舱（车体中部）：检修盖 / 散热百叶 / MHD 冷却管 / 波纹管 / 阀门 / 警示条 ----------
    h.rrect_prism(85, 113, CY - 20, CY + 20, 33, 34, 5.0, SB_D, taper_top=1.8)
    covers = [90.0, 95.2, 100.4, 105.6, 110.4]
    for ci, xc in enumerate(covers):
        h.rrect_prism(xc - 2.2, xc + 2.2, CY - 14, CY + 14, 34, 36, 1.6, SB_L, taper_top=0.9)
        # 铆钉（两端 + 中段）
        for ry in (CY - 13, CY - 7, CY, CY + 7, CY + 13):
            for rx in (xc - 1, xc + 1):
                dot_top(h, int(round(rx)), int(round(ry)), BRASS)
        # 检修盖铰链 & 提手
        h.box(int(xc) - 1, int(xc) + 1, int(CY + 15), int(CY + 16), 34, 35, STEEL_D, material=MAT_SATIN)
        dot_top(h, int(round(xc)), int(CY - 10), CYAN if ci in (1, 3) else STEEL_L)
    for xc in (88.6, 93.8, 99.0, 104.2):
        h.box(int(xc * 10) // 10, int(xc) + 1, CY - 3, CY + 3, 36, 36, STEEL_D, material=MAT_SATIN)  # 盖间加强箍

    # 散热百叶（两侧翼板 x 88..112）：横向叶片明暗交替
    ex = exposed(h)
    zz_g, yy_g, xx_g = np.mgrid[0:H, 0:L, 0:W]
    louver_reg = (xx_g >= 88) & (xx_g <= 112) & (zz_g >= 22) & (zz_g <= 31) & ((yy_g <= 8) | (yy_g >= 79)) & ex
    slat = (zz_g % 2 == 0)
    h.rgb[louver_reg & slat] = SB_DD
    h.rgb[louver_reg & ~slat] = SB_L
    h.mat[louver_reg] = MAT_SATIN

    # 黄黑警示条：动力舱前后两侧翼
    for ys in ((0, 1), (86, 87)):
        pass
    hazard(h, 83, 87, 4, 7, 21, 30)
    hazard(h, 83, 87, 80, 83, 21, 30)
    hazard(h, 112, 115, 4, 7, 21, 30)
    hazard(h, 112, 115, 80, 83, 21, 30)
    hazard(h, 4, 7, 22, 65, 12, 16)

    # 磁流体冷却管道（沿两侧翼 x 86..114 的粗管 + 卡箍）
    for cy_p in (2.6, 85.4):
        h.tube((86, cy_p, 27.6), (114, cy_p, 27.6), 1.9, STEEL_D, material=MAT_SATIN)
        h.tube((88, cy_p, 27.6), (112, cy_p, 27.6), 1.2, COPPER, material=MAT_SATIN)
        for xc in (90, 97, 104, 111):
            h.box(xc, xc + 1, int(cy_p) - 2, int(cy_p) + 2, 25, 30, SB_DD, material=MAT_SATIN)
    # 粗大波纹管（动力舱后侧 → 发动机舱）
    ribbed_hose(h, 68, 86, 2.4, 23.5, 2.9, 2.1, SB_DD, (74, 100, 124))
    ribbed_hose(h, 68, 86, 85.6, 23.5, 2.9, 2.1, SB_DD, (74, 100, 124))
    # 阀门 + 红色手轮
    for vy in (1.8, 86.2):
        h.box(92, 95, int(vy) - 1, int(vy) + 2, 30, 33, STEEL_D, material=MAT_SATIN)
        h.cyl_y(23.5, 32, 2.4, int(vy) - 2, int(vy) + 1, (150, 44, 36), r_in=1.5, material=MAT_SATIN)
    # 黄色反应堆警示灯（两侧 & 顶面小灯）
    for side in (0, 1):
        yy0 = 6 if side == 0 else 80
        for xc in (89, 110):
            h.box(xc, xc + 1, yy0, yy0 + 1, 31, 32, AMBER, emissive=True, material=MAT_MATTE)
    for (lx, ly) in ((92, CY - 16), (108, CY - 16), (92, CY + 16), (108, CY + 16)):
        h.box(int(lx), int(lx), int(ly), int(ly), 36, 37, AMBER, emissive=True, material=MAT_MATTE)

    # ---------- 发动机舱（车尾）：大散热风扇 / 排气管 / 拖曳钩 ----------
    fx, fy = 15.0, CY
    h.cyl_z(fx, fy, 12.0, 33, 35, SB_D, r_in=10.2, material=MAT_SATIN)          # 风扇护圈
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    dist = np.hypot(xx - fx, yy - fy)
    hole = (dist <= 10.2) & (zz == 33) & h.occ[33]
    h.occ[hole] = True
    h.rgb[hole] = (18, 20, 16)
    th = np.arctan2(yy - fy, xx - fx)
    blade = hole & (dist > 2.6) & (dist <= 9.8) & (np.cos(th * 7.0 + dist * 0.25) > -0.1)
    h.rgb[blade] = (68, 94, 118)
    h.occ[hole & (dist <= 2.6) & (zz == 33)] = True
    h.rgb[hole & (dist <= 2.6) & (zz == 33)] = STEEL_D
    h.cyl_z(fx, fy, 2.8, 33, 36, STEEL, material=MAT_SATIN)                     # 风扇轴毂
    for bar_x in (7, 10, 13, 16, 19, 22, 25):                                   # 护栅横条
        h.box(bar_x, bar_x, int(CY - 11), int(CY + 11), 35, 36, STEEL_D, material=MAT_SATIN)
    for bar_y in (int(CY - 11), int(CY), int(CY + 11)):
        h.box(4, 26, bar_y, bar_y, 35, 36, STEEL_D, material=MAT_SATIN)

    # 排气管（两侧纵置大管 + 尾部黑口 + 隔热锈色）
    for ey in (10, 77):
        h.cyl_x(ey, 33.6, 2.7, 4, 28, STEEL_D, material=MAT_SATIN)
        h.cyl_x(ey, 33.6, 1.6, 2, 4, (12, 12, 12), material=MAT_MATTE)         # 管口
        h.box(20, 28, ey - 2, ey + 2, 34, 35, RUST, material=MAT_SATIN)         # 热变色段
        for xc in (9, 16, 23):
            h.box(xc, xc + 1, ey - 3, ey + 3, 31, 33, SB_DD, material=MAT_SATIN)  # 卡箍座
    h.box(4, 29, CY - 5, CY + 5, 33, 34, SB_D, material=MAT_SATIN)              # 尾甲板凹槽框
    h.box(6, 27, CY - 3, CY + 3, 34, 34, SB_DD, material=MAT_MATTE)

    # 尾拖曳钩（两支）+ 尾灯
    for ty in (22, 65):
        h.box(1, 5, ty - 1, ty + 3, 17, 21, STEEL_D, material=MAT_SATIN)
        h.box(0, 2, ty, ty + 2, 16, 20, (12, 12, 12), material=MAT_MATTE)
        h.box(2, 3, ty + 1, ty + 1, 15, 15, STEEL_L, material=MAT_CHROME)
    # 示廓灯：尾红 / 头红
    for (lx, ly, lz) in ((5, 9, 27), (5, 78, 27), (132, 8, 29), (132, 79, 29)):
        h.box(lx, lx + 1, ly, ly + 1, lz, lz + 1, RED_EM, emissive=True, material=MAT_MATTE)
    # 车首大灯（带防弹栅）+ 车尾灯
    for ly in (13, 72):
        h.box(133, 136, ly, ly + 3, 24, 27, SB_DD, material=MAT_SATIN)
        h.box(136, 137, ly + 1, ly + 2, 25, 26, AMBER, emissive=True, material=MAT_MATTE)
        for zz_ in (25, 26):
            h.box(137, 137, ly, ly + 3, zz_, zz_, STEEL_D, material=MAT_SATIN)

    # ---------- 侧裙板（厚重，带检修孔 / 排泥口）+ ERA 反应装甲 + 备用履带板 + 格栅装甲 ----------
    for side in (0, 1):
        if side == 0:
            sy0, sy1 = 2, 4
            ey0 = 0                     # ERA 外表面 y 0..1
            out = -1
        else:
            sy0, sy1 = 83, 85
            ey0 = 86
            out = 1
        # 分段侧裙：每段 13 长，段间 1 缝
        for seg in range(9):
            xa = 17 + seg * 13
            xb = xa + 12
            if xb > 133:
                xb = 133
            h.box(xa, xb, sy0, sy1, 12, 23, SB_D, material=MAT_SATIN)
            h.box(xa, xb, sy0, sy0, 22, 23, SB, material=MAT_SATIN)             # 上缘折边
            # 检修孔（深色圆角方孔）
            if seg % 2 == 0:
                h.box(xa + 4, xa + 7, sy0, sy1, 15, 18, SB_DD, material=MAT_MATTE)
                h.box(xa + 5, xa + 6, sy0 if side == 0 else sy1, sy0 if side == 0 else sy1, 16, 17, DARK, material=MAT_MATTE)
            # 排泥口（底部竖槽）
            for xs_ in (xa + 2, xa + 9):
                h.box(xs_, xs_, sy0, sy1, 12, 14, DARK, material=MAT_MATTE)
            # 螺栓
            for bx in (xa + 1, xb - 1):
                h.rgb[21, sy0 if side == 0 else sy1, bx] = BRASS
        # ERA 爆炸反应装甲砖：x 33..129 每 6 一块（5×2×6）
        for k in range(16):
            xa = 33 + k * 6
            xb = xa + 4
            if xb > 130:
                break
            col = SB_D if k % 3 else (72, 98, 122)
            h.box(xa, xb, ey0, ey0 + 1 if side == 0 else ey0 + 1, 14, 19, col, material=MAT_SATIN)
            if side == 1:
                pass
            # 砖面螺栓与中缝
            cy_face = ey0 if side == 0 else ey0 + 1
            h.rgb[19, cy_face, xa + 1] = STEEL_L
            h.rgb[19, cy_face, xb - 1] = STEEL_L
            h.rgb[16, cy_face, xa + 2] = (36, 56, 74)
        # 备用履带板 ×2（挂在侧裙前段）
        for k in range(2):
            xa = 19 + k * 5
            cy_a = (0 if side == 0 else 86)
            h.box(xa, xa + 3, cy_a, cy_a + 1 if side == 0 else cy_a + 1, 13, 21, STEEL_D, material=MAT_SATIN)
            for zz_ in (14, 17, 20):
                h.rgb[zz_, cy_a if side == 0 else cy_a + 1, xa + 1] = DARK
            h.rgb[17, cy_a if side == 0 else cy_a + 1, xa] = RUBBER_HI
        # 格栅装甲（车尾两侧翼栏栅）：竖条 + 上下横梁
        gy = 1 if side == 0 else 86
        for bar in range(6, 29, 2):
            pass
        for k in range(11):
            xa = 6 + k * 2
            h.box(xa, xa, gy, gy, 24, 31, STEEL_D, material=MAT_SATIN)
        h.box(5, 29, gy, gy, 31, 31, SB_D, material=MAT_SATIN)
        h.box(5, 29, gy, gy, 24, 24, SB_D, material=MAT_SATIN)
        h.box(5, 29, gy, gy, 27, 27, STEEL_D, material=MAT_SATIN)

    # ---------- 车体顶面细节：扶手 / 铆钉 / 焊缝 / 铆接盖板 ----------
    for hy in (14, 73):
        h.tube((30, hy, 34.2), (62, hy, 34.2), 0.65, BRASS, material=MAT_CHROME)
        for hx in (32, 46, 60):
            h.box(hx, hx, hy, hy, 33, 34, STEEL_D, material=MAT_SATIN)
    for hy in (20, 67):
        h.tube((114, hy, 34.2), (124, hy, 34.2), 0.65, BRASS, material=MAT_CHROME)
    # 车顶焊缝（深色铆接线）
    for yy_ in (10, 77):
        for xc in range(34, 118, 2):
            if h.occ[33, yy_, xc]:
                h.rgb[33, yy_, xc] = SB_DD if xc % 4 == 0 else SB
    # 车顶铆钉（左右两条）
    for xc in range(58, 82, 4):
        dot_top(h, xc, 9, BRASS)
        dot_top(h, xc, 78, BRASS)
    # 车体侧上沿焊缝深线
    ex = exposed(h)
    reg = (np.abs(zz_g - 22) == 0) & (xx_g >= 34) & (xx_g <= 84) & ((yy_g <= 6) | (yy_g >= 81)) & ex
    h.rgb[reg] = SB_DD

    # ---------- 涂装：车首白色冬季识别条 / 红星 / 近卫军徽 ----------
    for z in range(23, 34):
        for y in list(range(18, 33)) + list(range(62, 72)):
            if True:
                xs = np.nonzero(h.occ[z, y, 108:])[0]
                if len(xs):
                    x = 108 + xs[-1]
                    h.rgb[z, y, x] = WHITE
                    h.mat[z, y, x] = MAT_MATTE
    # 红星（车首）
    paint_front(h, int(CY) - 5, 24, STAR_MASK, RED, mat=MAT_MATTE, chip=RED_L)
    # 近卫军徽（红星右侧）
    gmask = guard_mask()
    for j in range(9):
        for i in range(9):
            if GUARD9[j][i] == "#":
                y = int(CY + 10) + i
                z = 24 + (8 - j)
                xs = np.nonzero(h.occ[z, y, 108:])[0]
                if len(xs):
                    x = 108 + xs[-1]
                    c = AMBER if (i in (0, 8) or j in (0, 8)) else (RED if j == 4 else (214, 128, 40))
                    h.rgb[z, y, x] = c
                    h.mat[z, y, x] = MAT_MATTE
    # 车首两侧近卫军徽（左右小徽，同样画在斜面上）
    # 侧面标语「为了祖国」
    slogan = text_mask("为了祖国", 11)
    for side, x0 in (("l", 46), ("r", 46)):
        paint_side(h, side, x0, 24, slogan, FACTION, mat=MAT_MATTE, chip=FACTION_LO)
    # 侧面白色冬季识别条（动力舱前段一条粗白带 + 车尾一条）：画在侧裙上
    for side in ("l", "r"):
        for x0_, w_ in ((113, 4), (66, 3)):
            m = np.ones((6, w_), dtype=bool)
            paint_side(h, side, x0_, 17, m, FACTION, mat=MAT_MATTE, chip=FACTION_LO)

    h.compute_cavity_ao(0.16)
    h.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.95)
    h.bevel_edges(1)
    parts.append(export_part(h, OUT, "hull", pivot=(67.0, CY, 0.0), axis=None))

    # =====================================================================
    # B. 四条履带 + 四个主动/诱导轮
    # =====================================================================
    tracks = {
        "track_l_outer": (5, 12), "track_l_inner": (16, 23),
        "track_r_inner": (64, 71), "track_r_outer": (75, 82),
    }
    for nm, (y0, y1) in tracks.items():
        tv = track_vol(y0, y1, wheels=("inner" in nm))
        parts.append(export_part(tv, OUT, nm, pivot=(69.0, (y0 + y1) / 2.0, 9.0), axis=None))

    spk = {
        "sprocket_front_l": (125.0, 6, 11), "sprocket_rear_l": (13.0, 6, 11),
        "sprocket_front_r": (125.0, 76, 81), "sprocket_rear_r": (13.0, 76, 81),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(cx, y0, y1)
        parts.append(export_part(sv, OUT, nm, pivot=(cx, (y0 + y1) / 2.0, 9.0), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # C. 炮塔 turret（z 轴旋转，pivot = 座圈中心）
    # =====================================================================
    t = VoxelVolume(W, L, H)
    # 大型铸造低矮炮塔主体（略前窄后宽）
    t.rrect_prism(42, 88, CY - 18, CY + 18, 33, 46, 10.0, SB, taper_top=3.0, taper_bottom=1.2)
    # 后部加长尾舱（超导储能线圈 / 电容组）
    t.rrect_prism(28, 52, CY - 14, CY + 14, 33, 44, 6.0, SB, taper_top=2.2)
    # 炮塔前部防盾座（粗壮耳轴座）
    t.rrect_prism(82, 95, CY - 8, CY + 8, 34, 49, 4.0, SB_D, taper_top=1.8)
    t.cyl_y(41.5, 44.5, 4.6, int(CY - 10), int(CY + 10), STEEL_D, material=MAT_SATIN)  # 耳轴横销
    for sy_ in (int(CY - 10), int(CY + 10)):
        t.cyl_y(41.5, 44.5, 3.0, sy_, sy_ + 1, STEEL_L, material=MAT_CHROME)

    # 炮塔顶部铸造焊缝 / 铆钉带
    for xc in range(46, 86, 3):
        for yy_ in (int(CY - 15), int(CY + 15)):
            if t.occ[45, yy_, xc]:
                t.rgb[45, yy_, xc] = SB_DD if xc % 6 == 0 else SB_L
    # 铸造炮塔顶面铆钉（边缘）
    for xc in range(48, 66, 4):
        dot_top(t, xc, int(CY - 13), BRASS)
        dot_top(t, xc, int(CY + 13), BRASS)

    # 指挥塔（车长舱盖）+ 潜望镜
    t.rrect_prism(58, 70, CY - 16, CY - 5, 46, 49, 4.0, SB, taper_top=1.6)
    t.box(60, 68, CY - 14, CY - 7, 49, 50, SB, material=MAT_SATIN)            # 舱盖
    t.box(60, 61, CY - 13, CY - 8, 50, 50, STEEL_D, material=MAT_SATIN)         # 铰链
    t.box(66, 67, CY - 12, CY - 9, 50, 51, BRASS, material=MAT_CHROME)          # 把手
    for py_ in (CY - 15, CY - 13, CY - 11):
        t.box(70, 71, int(py_), int(py_), 47, 48, GLASS_D, material=MAT_GLASS)  # 潜望镜缝
    # 装填手舱盖
    t.rrect_prism(72, 80, CY + 4, CY + 13, 46, 48, 3.2, SB_D, taper_top=1.2)
    t.box(73, 79, CY + 6, CY + 11, 48, 49, SB, material=MAT_SATIN)
    t.box(78, 79, CY + 7, CY + 10, 49, 49, STEEL_D, material=MAT_SATIN)
    # 顶置激光测距仪（双镜头，炮塔左前）
    t.rrect_prism(72, 84, CY - 15, CY - 8, 46, 50, 2.0, SB_D, taper_top=0.8)
    t.cyl_x(CY - 12.8, 48.2, 1.8, 84, 86, SB_DD, material=MAT_SATIN)
    t.cyl_x(CY - 10.2, 48.2, 1.8, 84, 86, SB_DD, material=MAT_SATIN)
    t.cyl_x(CY - 12.8, 48.2, 1.2, 86, 87, CYAN, emissive=True, material=MAT_GLASS)
    t.cyl_x(CY - 10.2, 48.2, 1.2, 86, 87, CYAN, emissive=True, material=MAT_GLASS)

    # 炮塔后部：超导储能线圈 + 电容组（尾舱顶）
    t.rrect_prism(31, 49, CY - 11, CY + 2, 44, 45, 2.5, SB_D, material=MAT_SATIN)
    for xc in (33.5, 38.5, 43.5, 47.5):
        t.cyl_z(xc, CY - 5.5, 3.0, 45, 49, COPPER_D, material=MAT_SATIN)        # 超导线圈筒
        for zz_ in (46, 48):
            t.cyl_z(xc, CY - 5.5, 3.0, zz_, zz_, CYAN, material=MAT_MATTE)      # 发光超导环
        t.cyl_z(xc, CY - 5.5, 3.0, 46, 46, COPPER, material=MAT_SATIN)
        t.cyl_z(xc, CY - 5.5, 1.2, 49, 49, STEEL_L, material=MAT_CHROME)
    # 电容组（右侧，带铜排）
    t.rrect_prism(31, 48, CY + 4, CY + 11, 45, 48, 2.0, SB_D, taper_top=0.8)
    for xc in range(32, 48, 2):
        t.box(xc, xc, int(CY + 5), int(CY + 10), 48, 48, COPPER if (xc % 4 == 0) else STEEL_D, material=MAT_SATIN)
    t.box(32, 47, int(CY + 5), int(CY + 5), 49, 49, CYAN, emissive=True, material=MAT_MATTE)  # 电容状态灯带
    # 电缆（线圈 → 炮塔前部）
    t.tube((34, CY - 2.6, 45.5), (56, CY - 6, 47.6), 1.0, DARK, material=MAT_MATTE)
    t.tube((34, CY + 1.5, 45.5), (58, CY + 7, 47.6), 1.0, DARK, material=MAT_MATTE)

    # 两侧烟雾弹发射器（3 管 ×2）
    for sgn in (-1, 1):
        for k, zz_ in enumerate((41.5, 39.0, 36.5)):
            yy_ = CY + sgn * (19.5 + 0.35 * k)
            t.cyl_x(yy_, zz_, 1.1, 86, 92, SB_DD, material=MAT_SATIN)
            t.cyl_x(yy_, zz_, 0.7, 92, 93, DARK, material=MAT_MATTE)
    # 炮塔尾部两组大型散热器（壳体 + 后置风扇）
    for sgn in (-1, 1):
        cy_f = int(round(CY + sgn * 7.5))
        t.rrect_prism(26, 32, cy_f - 6, cy_f + 6, 35, 46, 3.0, SB_D, taper_top=1.0)
        t.cyl_x(cy_f, 40.5, 4.6, 25, 26, SB_DD, r_in=3.9, material=MAT_SATIN)   # 散热器圆框
        t.cyl_x(cy_f, 40.5, 3.9, 26, 26, (16, 18, 14), material=MAT_MATTE)       # 内腔暗底
        for zz_ in (37, 40, 43):
            t.box(26, 26, cy_f - 4, cy_f + 4, zz_, zz_, SB_D, material=MAT_SATIN)  # 散热片
    # 通信天线（尾舱右后，鞭状）
    t.box(35, 37, int(CY + 11), int(CY + 13), 44, 46, SB_DD, material=MAT_SATIN)
    t.tube((36, CY + 12, 46), (36, CY + 12, 56), 0.6, STEEL_D, material=MAT_SATIN)
    t.box(36, 36, int(CY + 12), int(CY + 12), 56, 57, RED_EM, emissive=True, material=MAT_MATTE)
    # 扶手（炮塔顶面两侧）
    t.tube((54, CY + 16.0, 47.6), (70, CY + 16.0, 47.6), 0.6, BRASS, material=MAT_CHROME)
    t.tube((66, CY - 17.2, 47.6), (80, CY - 17.2, 47.6), 0.6, BRASS, material=MAT_CHROME)

    # 炮塔侧面涂装：白漆手写「130」+ 褪色红星
    d130 = digits_mask("130", scale=2, gap=1)
    for side in ("l", "r"):
        paint_side(t, side, 45, 33, d130, FACTION_HI, mat=MAT_MATTE, chip=FACTION)
    for side in ("l", "r"):
        paint_side(t, side, 78, 34, STAR_MASK, RED, mat=MAT_MATTE, chip=RED_L, seed=3)

    t.compute_cavity_ao(0.15)
    t.shade_surface(warm_top=1.13, cool_shadow=0.80, z_ao_min=0.94)
    t.bevel_edges(1)
    parts.append(export_part(t, OUT, "turret", pivot=(64.0, CY, 33.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # D. 电磁轨道炮 gun（父 turret；绕耳轴 y 轴俯仰，负角 = 抬起）
    # =====================================================================
    g = VoxelVolume(W, L, H)
    # 炮根粗壮装甲套筒
    g.rrect_prism(92, 106, CY - 6, CY + 6, 37, 47, 3.5, SB_D, taper_top=1.2)
    g.box(93, 105, int(CY - 6), int(CY - 6), 40, 44, SB, material=MAT_SATIN)    # 套筒侧亮板
    g.box(93, 105, int(CY + 6), int(CY + 6), 40, 44, SB, material=MAT_SATIN)
    for xc in (95, 99, 103):
        g.box(xc, xc + 1, int(CY - 7), int(CY - 6), 39, 45, STEEL_D, material=MAT_SATIN)
        g.box(xc, xc + 1, int(CY + 6), int(CY + 7), 39, 45, STEEL_D, material=MAT_SATIN)
        g.rgb[45, int(CY - 7), xc] = BRASS
        g.rgb[45, int(CY + 7), xc] = BRASS
    # 液压俯仰机构（套筒两侧，粗壮液压杆）
    for sy_ in (int(CY - 9), int(CY + 9)):
        g.tube((94, sy_, 46.5), (108, sy_, 46.5), 1.3, STEEL_D, material=MAT_SATIN)
        g.tube((98, sy_, 46.5), (108, sy_, 46.5), 0.8, STEEL_L, material=MAT_CHROME)
    # 回旋储能/冷却套筒上方粗管
    g.tube((100, CY, 48.2), (118, CY, 48.2), 1.5, STEEL_D, material=MAT_SATIN)
    for xc in (104, 112):
        g.box(xc, xc + 1, int(CY - 2), int(CY + 2), 47, 50, SB_D, material=MAT_SATIN)

    # 超长方口双轨（两根平行导轨 + 中央电磁间隙 + 冷却套环 + 加强肋）
    X0, X1 = 104, 146
    for sgn in (-1, 1):
        ya = CY + sgn * 3.2          # 内边
        yb = CY + sgn * 6.6          # 外边
        ylo, yhi = int(round(min(ya, yb))), int(round(max(ya, yb)))
        g.box(X0, X1, ylo, yhi, 38, 43, STEEL_D, material=MAT_SATIN)            # 方形导轨体
        g.box(X0, X1, ylo, ylo, 42, 42, STEEL_L if sgn < 0 else STEEL, material=MAT_CHROME)  # 顶棱高光
        g.box(X0, X1, yhi, yhi, 42, 42, STEEL if sgn < 0 else STEEL_L, material=MAT_CHROME)
        # 外侧冷却套（青色冷却环，每 7 一格）
        for xc in range(108, 140, 7):
            g.box(xc, xc + 1, ylo - 1, yhi + 1, 37, 44, SB_D, material=MAT_SATIN)
            g.box(xc, xc + 1, ylo - 1, yhi + 1, 40, 41, CYAN_D, material=MAT_MATTE)
            if sgn < 0:
                g.rgb[40, ylo - 1, xc] = CYAN
                g.rgb[41, ylo - 1, xc] = CYAN
            else:
                g.rgb[40, yhi + 1, xc] = CYAN
                g.rgb[41, yhi + 1, xc] = CYAN
        # 加强肋（顶部桁架状肋条，每 5 一格）
        for xc in range(110, 142, 5):
            g.box(xc, xc + 1, ylo, yhi, 44, 45, SB_D, material=MAT_SATIN)
            g.box(xc, xc + 1, ylo, ylo, 43, 44, SB_D, material=MAT_SATIN)
            g.box(xc, xc + 1, yhi, yhi, 44, 45, SB_D, material=MAT_SATIN)
        # 内侧电磁加速轨（铜色导轨面 + 青色辉光条，朝向间隙）
        y_in = ylo if sgn > 0 else yhi
        g.box(X0, X1, y_in, y_in, 39, 42, COPPER, material=MAT_CHROME)
        gl = np.zeros((H, W), dtype=bool)
        for xc in range(106, 143):
            if (xc // 2) % 3 != 0:
                g.rgb[40, y_in, xc] = CYAN
                g.rgb[41, y_in, xc] = CYAN
    # 中央间隙里的横向磁通隔环（每 9 一个）
    for xc in range(114, 142, 9):
        g.box(xc, xc + 1, int(CY - 3), int(CY + 3), 39, 42, SB_DD, material=MAT_SATIN)
        g.box(xc, xc, int(CY - 1), int(CY + 1), 40, 41, CYAN, emissive=True, material=MAT_MATTE)
    # 炮口巨大制退 / 消焰框架（方框 + 四角斜切 + 加强块）
    g.box(142, 146, int(CY - 9), int(CY - 8), 35, 45, SB_D, material=MAT_SATIN)
    g.box(142, 146, int(CY + 8), int(CY + 9), 35, 45, SB_D, material=MAT_SATIN)
    g.box(142, 146, int(CY - 8), int(CY + 8), 44, 45, SB_D, material=MAT_SATIN)
    g.box(142, 146, int(CY - 8), int(CY + 8), 35, 36, SB_D, material=MAT_SATIN)
    # 框架前缘亮线 + 角块
    for (yy_, zz_) in ((CY - 8.5, 45), (CY + 8.5, 45), (CY - 8.5, 35), (CY + 8.5, 35)):
        g.box(147, 147, int(round(yy_)), int(round(yy_)), int(zz_), int(zz_), STEEL_L, material=MAT_CHROME)
    g.box(142, 143, int(CY - 9), int(CY - 8), 44, 45, SB_L, material=MAT_SATIN)
    g.box(142, 143, int(CY + 8), int(CY + 9), 44, 45, SB_L, material=MAT_SATIN)
    # 炮口内侧消焰齿（上下各 3 齿）
    for xc in (143, 145):
        g.box(xc, xc, int(CY - 2), int(CY + 2), 43, 43, STEEL_D, material=MAT_SATIN)
        g.box(xc, xc, int(CY - 2), int(CY + 2), 37, 37, STEEL_D, material=MAT_SATIN)
    # 炮管顶部白色识别带（冬季涂装）
    for xc in (122, 123, 124):
        for sgn in (-1, 1):
            yy_ = int(round(CY + sgn * 4.9))
            g.rgb[44, yy_, xc] = WHITE if g.occ[43, yy_, xc] else g.rgb[44, yy_, xc]
            g.rgb[42, yy_, xc] = WHITE
            g.rgb[43, yy_, xc] = WHITE

    g.compute_cavity_ao(0.14)
    g.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.95)
    g.bevel_edges(1)
    parts.append(export_part(g, OUT, "gun", parent="turret", pivot=(88.0, CY, 41.0), axis="y", limits=(-22.0, 6.0)))

    # =====================================================================
    # E. 高射机枪（老式重机枪）：aa_mount（z 旋转）+ aa_barrel（y 俯仰）
    # =====================================================================
    am = VoxelVolume(W, L, H)
    ax0, ay0 = 66.0, CY - 9.0
    am.cyl_z(ax0, ay0, 2.8, 46, 48, SB_DD, material=MAT_SATIN)                  # 底座
    am.box(int(ax0) - 3, int(ax0) + 3, int(ay0) - 1, int(ay0) + 1, 48, 51, SB_D, material=MAT_SATIN)  # 立柱
    am.box(int(ax0) - 2, int(ax0) + 2, int(ay0) - 2, int(ay0) + 2, 51, 52, STEEL_D, material=MAT_SATIN)  # 枪座
    am.cyl_y(ax0, 52.5, 1.6, int(ay0 - 4), int(ay0 + 4), STEEL_D, material=MAT_SATIN)  # 耳轴
    am.box(int(ax0) - 6, int(ax0) - 3, int(ay0) - 3, int(ay0) - 2, 50, 53, SB_DD, material=MAT_SATIN)  # 弹药箱
    am.box(int(ax0) - 6, int(ax0) - 3, int(ay0) - 2, int(ay0) + 3, 51, 52, SB_D, material=MAT_SATIN)   # 弹链
    am.compute_cavity_ao(0.14)
    am.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.95)
    am.bevel_edges(1)
    parts.append(export_part(am, OUT, "aa_mount", parent="turret", pivot=(ax0, ay0, 46.0), axis="z", limits=(-150.0, 150.0)))

    ab = VoxelVolume(W, L, H)
    bz = 52.5
    ab.box(int(ax0) - 7, int(ax0) + 5, int(ay0 - 2), int(ay0 + 2), 51, 54, STEEL_D, material=MAT_SATIN)  # 机匣
    ab.box(int(ax0) - 7, int(ax0) - 5, int(ay0 - 2), int(ay0 + 2), 52, 54, SB_DD, material=MAT_SATIN)   # 枪尾
    ab.box(int(ax0) - 3, int(ax0) - 1, int(ay0 - 3), int(ay0 - 3), 53, 54, STEEL_L, material=MAT_CHROME)  # 拉机柄
    ab.box(int(ax0) + 1, int(ax0) + 3, int(ay0 + 2), int(ay0 + 3), 52, 53, BRASS, material=MAT_CHROME)    # 抛壳/供弹
    # 穿孔散热套筒 + 细长枪管 + 喇叭消焰器
    ab.cyl_x(ay0, bz, 1.7, int(ax0) + 5, int(ax0) + 17, STEEL_D, material=MAT_SATIN)
    for xc in range(int(ax0) + 6, int(ax0) + 17, 2):
        ab.cyl_x(ay0, bz, 1.7, xc, xc, (30, 32, 34), r_in=1.0, material=MAT_MATTE)
    ab.cyl_x(ay0, bz, 0.9, int(ax0) + 17, int(ax0) + 29, STEEL_L, material=MAT_CHROME)
    ab.cyl_x(ay0, bz, 1.4, int(ax0) + 28, int(ax0) + 31, STEEL_D, material=MAT_SATIN)   # 消焰器
    ab.box(int(ax0) - 7, int(ax0) - 6, int(ay0 - 3), int(ay0 + 3), 51, 55, SB_D, material=MAT_SATIN)     # 护盾小挡板
    ab.box(int(ax0) + 2, int(ax0) + 4, int(ay0 - 1), int(ay0 + 1), 54, 55, STEEL_D, material=MAT_SATIN) # 照门
    ab.box(int(ax0) + 24, int(ax0) + 25, int(ay0 - 1), int(ay0 + 1), 54, 54, STEEL_D, material=MAT_SATIN)  # 准星
    ab.compute_cavity_ao(0.14)
    ab.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.95)
    ab.bevel_edges(1)
    parts.append(export_part(ab, OUT, "aa_barrel", parent="aa_mount", pivot=(ax0, ay0, bz), axis="y", limits=(-35.0, 20.0)))

    # =====================================================================
    # F. 红外探照灯 searchlight（父 turret，z 轴小范围转动）
    # =====================================================================
    sl = VoxelVolume(W, L, H)
    sx0, sy0 = 84.0, CY + 12.0
    sl.cyl_z(sx0, sy0, 2.4, 46, 48, SB_DD, material=MAT_SATIN)                 # 底座
    sl.box(int(sx0) - 1, int(sx0) + 1, int(sy0) - 1, int(sy0) + 1, 48, 50, STEEL_D, material=MAT_SATIN)
    sl.cyl_x(sy0, 51.5, 3.8, 80, 89, SB_D, material=MAT_SATIN)                  # 灯筒
    sl.cyl_x(sy0, 51.5, 3.2, 89, 90, GLASS_D, material=MAT_GLASS)               # 镜面座
    sl.cyl_x(sy0, 51.5, 2.4, 89, 91, (255, 224, 160), emissive=True, material=MAT_GLASS)  # 红外滤光镜
    sl.box(79, 81, int(sy0) - 2, int(sy0) + 2, 53, 55, SB_D, material=MAT_SATIN)   # 遮光罩
    sl.box(82, 88, int(sy0) - 2, int(sy0) + 2, 55, 55, SB_D, material=MAT_SATIN)
    sl.cyl_y(84.0, 51.5, 2.0, int(sy0 - 5), int(sy0 - 4), STEEL_D, material=MAT_SATIN)  # 俯仰支臂
    sl.cyl_y(84.0, 51.5, 2.0, int(sy0 + 4), int(sy0 + 5), STEEL_D, material=MAT_SATIN)
    sl.compute_cavity_ao(0.14)
    sl.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.95)
    parts.append(export_part(sl, OUT, "searchlight", parent="turret", pivot=(sx0, sy0, 46.0), axis="z", limits=(-65.0, 65.0)))

    # =====================================================================
    # G. 炮塔尾部散热器风扇 ×2（父 turret，绕 x 轴旋转）
    # =====================================================================
    for nm, sgn in (("fan_l", -1), ("fan_r", 1)):
        fv = VoxelVolume(W, L, H)
        cy_f = CY + sgn * 7.5
        cz_f = 40.5
        zz, yy = np.mgrid[0:H, 0:L]
        dy = yy - cy_f
        dz = zz - cz_f
        dist = np.hypot(dy, dz)
        th = np.arctan2(dz, dy)
        m = (dist <= 4.4) & (np.cos(th * 5.0) > 0.12)
        rim = (dist <= 4.4) & (dist >= 3.7)
        hub = dist <= 1.3
        for x in (27, 28):
            mm = m | rim | hub
            fv.occ[:, :, x] |= mm
            fv.rgb[:, :, x][mm] = STEEL_D
            fv.mat[:, :, x][mm] = MAT_SATIN
            fv.rgb[:, :, x][rim & (x == 27)] = STEEL
            fv.rgb[:, :, x][hub & (x == 27)] = STEEL_L
            fv.mat[:, :, x][hub] = MAT_CHROME
        fv.compute_cavity_ao(0.12)
        fv.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.95)
        parts.append(export_part(fv, OUT, nm, parent="turret", pivot=(27.5, cy_f, cz_f), axis="x", limits=(-180.0, 180.0)))

    rig = write_rig_manifest(OUT, parts, (W, L, H))
    print("tank p130 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()