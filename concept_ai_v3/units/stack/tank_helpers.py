#!/usr/bin/env python3
"""精灵切片坦克 rig 共用工具（从 tank_p130 脚本抽取，供 100 式 / 长矛-X 复用）。

提供：暴露面检测、警告条、侧面/正面/顶面涂装、模板字点阵、简化 5×7/7 行字体、
体育场履带与主动轮生成器。所有函数只依赖传入的 VoxelVolume，不依赖全局画布常量。
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    return m & occ


def hazard(vol, x0, x1, y0, y1, z0, z1, c_amber, c_dark, mat_satin, period=4):
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]
    band = (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1) & (zz >= z0) & (zz <= z1)
    ex = exposed(vol)
    stripe = (((xx + zz) // 2) % max(2, period // 2)) == 0
    m = band & ex
    vol.rgb[m & stripe] = c_amber
    vol.rgb[m & ~stripe] = c_dark
    vol.emi[m] = False
    vol.mat[m] = mat_satin


def paint_side(vol, side, x0, z0, mask, col, mat=None, chip=None, seed=0, emi_off=True):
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
            if emi_off:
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


def paint_side_region(vol, side, x0, x1, z0, z1, col, mat=None, emi_off=True):
    hh, ww = z1 - z0 + 1, x1 - x0 + 1
    paint_side(vol, side, x0, z0, np.ones((hh, ww), dtype=bool), col, mat=mat, emi_off=emi_off)


def dot_top(vol, x, y, col, mat=None):
    zs = np.nonzero(vol.occ[:, int(y), int(x)])[0]
    if len(zs):
        z = zs[-1]
        vol.rgb[z, int(y), int(x)] = col
        if mat is not None:
            vol.mat[z, int(y), int(x)] = mat


def ribbed_hose(vol, x0, x1, cy, cz, r0, r1, col_a, col_b, mat=0):
    """沿 x 轴的波纹管：奇偶环半径 r0/r1，交替着色。"""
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


# 5×7 模板字（stencil）：数字 0-9 + X + 短横；用 1px 断缝模拟喷漆模板
_GLYPH = {
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
}


def digits_mask(s, scale=2, gap=1, stencil=True):
    cols = []
    for ch in s:
        g = np.array([[c == "#" for c in row] for row in _GLYPH[ch]], dtype=bool)
        if stencil and ch in "08":
            # 模板字：字形中段打 1px 断桥（0/8 的环在上下各断一列）
            pass
        g = np.kron(g, np.ones((scale, scale), dtype=bool))
        cols.append(g)
        cols.append(np.zeros((g.shape[0], gap * scale), dtype=bool))
    return np.concatenate(cols[:-1], axis=1)


STAR7 = [
    "...#...",
    "..###..",
    "#######",
    ".#####.",
    "..###..",
    ".##.##.",
    "#.....#",
]
STAR7_MASK = np.array([[c == "#" for c in r] for r in STAR7], dtype=bool)

DIAMOND7 = [
    "...#...",
    "..#.#..",
    ".#...#.",
    "#..#..#",
    ".#...#.",
    "..#.#..",
    "...#...",
]
DIAMOND7_MASK = np.array([[c == "#" for c in r] for r in DIAMOND7], dtype=bool)


def track_vol(W, L, H, y0, y1, *, x0=5, x1=131, zc=9.0, r_out=8.2, r_in=5.4,
              wheels=(), wheel_r=4.3, colors=None):
    """单条履带：体育场环带 + 链节明暗 + 抓地齿；wheels 给静态负重轮 x 中心列表。"""
    v = __import__("articulate").VoxelVolume(W, L, H)
    c = colors
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    cxs = np.clip(xx.astype(np.float32), x0 + 8.0, x1 - 8.0)
    d = np.sqrt((xx - cxs) ** 2 + (zz - zc) ** 2)
    band = (d <= r_out) & (d >= r_in) & (yy >= y0) & (yy <= y1) & (xx >= x0) & (xx <= x1 + 1)
    lug = (d > r_out) & (d <= r_out + 1.0) & (yy >= y0) & (yy <= y1) & (xx >= x0 - 1) & (xx <= x1 + 2)
    link = ((xx + (zz // 3)) // 3) % 2 == 0
    m = band | lug
    v.occ[m] = True
    v.rgb[band & link] = c["link"]
    v.rgb[band & ~link] = c["rubber"]
    v.rgb[lug] = c["rubber_hi"]
    v.mat[m] = c["MAT_MATTE"]
    pin = band & ((xx % 6) == 3) & ((zz <= 2) | (zz >= int(zc * 2) - 2))
    v.rgb[pin] = c["steel_d"]
    edge = band & (d > r_out - 0.8) & link
    v.rgb[edge] = c["edge"]
    for cx in wheels:
        dx_ = xx - cx
        dz_ = zz - zc
        dist = np.hypot(dx_, dz_)
        th = np.arctan2(dz_, dx_)
        disc = (dist <= wheel_r) & (yy >= y0) & (yy <= y1)
        v.occ[disc] = True
        v.rgb[disc] = c["steel_d"]
        v.mat[disc] = c["MAT_SATIN"]
        hub = disc & (dist <= wheel_r * 0.36)
        v.rgb[hub] = c["steel_l"]
        v.mat[hub] = c["MAT_CHROME"]
        spoke = disc & (dist > wheel_r * 0.36) & (np.sin(th * 2.0 + 0.5) > 0.35)
        v.rgb[spoke] = c["dark_wheel"]
    return v


def sprocket_vol(W, L, H, cx, y0, y1, cz=9.0, r_tip=5.2, r_root=4.0, colors=None, n_teeth=8):
    """带齿主动轮 / 诱导轮，绕 y 轴旋转。"""
    c = colors
    v = __import__("articulate").VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    dx = xx - cx
    dz = zz - cz
    dist = np.hypot(dx, dz)
    th = np.arctan2(dz, dx)
    tooth = np.cos(th * n_teeth) > 0.05
    rad = np.where(tooth, r_tip, r_root)
    disc = (dist <= rad) & (yy >= y0) & (yy <= y1)
    v.occ[disc] = True
    v.rgb[disc] = c["steel_d"]
    v.mat[disc] = c["MAT_SATIN"]
    hub = disc & (dist <= 1.7)
    v.rgb[hub] = c["steel_l"]
    v.mat[hub] = c["MAT_CHROME"]
    spoke = disc & (dist > 1.7) & (dist <= r_root) & (np.abs(np.sin(th * 2.0 + 0.4)) < 0.32)
    v.rgb[spoke] = c["dark_wheel"]
    ring = disc & (dist > r_root - 0.9) & (yy == y0)
    v.rgb[ring] = c["ring"]
    cap = disc & (dist <= 1.0) & ((yy == y0) | (yy == y1))
    v.rgb[cap] = c["cap"]
    v.emi[cap] = True
    return v