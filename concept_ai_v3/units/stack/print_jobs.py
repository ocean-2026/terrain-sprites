#!/usr/bin/env python3
"""打印工厂 · 打印内容（精灵切片）任务构建。

「按精灵切片逐层打印」：任何打印内容都先被切成**逐层切片**（每层是一张 2D 掩码 + 颜色），
打印头按切片的层序、逐层按蛇形顺序把切片上的体素一颗颗吐出来。

内容来源有两类：
  1) 体素建模（tank）：build_tank() 直接产出体素卷；
  2) 单位精灵 rig 的切片栈（vehicle ← vehicle_unit_rig / crate ← crate_rig）：
     把 rig 的各零件精灵切片按 rest 姿态合成一体素卷 → 重采样到打印床尺寸 → 置中到打印床。

对外接口：
  TARGETS[name]["build"]() -> (VoxelVolume[96,96,32], info dict)
  slice_cells(vol)         -> (cells, shell)；cells 为按层 z 升序、每层行蛇形的 [(x,y,z), ...]
  export_slice_sheet(name, vol, cells, out_png) -> 切片联系表 PNG（每层一格切片预览）
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
from articulate import VoxelVolume, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS, _compose_rig_transforms  # noqa: E402
import unit_render as U  # noqa: E402

RIGS = HERE.parent / "rigs"
W, L, H = 96, 96, 32          # 打印床工作区（与机器同坐标）
BED_CX, BED_CY = 46.5, 45.5   # 打印床中心（与 v1 小坦克落点一致）
Z0 = 6                        # 第一层高度（打印床床面 z=5 之上）

# ---- 色板（与 build_printer_factory_rig.py / render_printer_anim.py 一致）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    m &= occ
    m[0] |= occ[0]
    return m


def paint(vol, mask, col, emi=False, mat=None):
    m = mask & vol.occ
    vol.rgb[m] = col
    vol.emi[m] = emi
    if mat is not None:
        vol.mat[m] = mat


# ============================================================
# 1) 体素建模目标：小坦克
# ============================================================
def build_tank():
    v = VoxelVolume(W, L, 32)
    zz, yy, xx = np.mgrid[0:32, 0:L, 0:W]

    # ---- 履带 ×2 ----
    for (ty0, ty1) in ((37, 41), (53, 57)):
        v.box(30, 64, ty0, ty1, 6, 10, G2, material=MAT_SATIN)
        ex = exposed(v)
        top = ex & (zz == 10) & (yy >= ty0) & (yy <= ty1)
        paint(v, top & (((xx // 2) % 2) == 0), G3)
        paint(v, top & (((xx // 2) % 2) == 1), S0)
        side = ex & ((yy == ty0) | (yy == ty1)) & (zz >= 6) & (zz <= 10)
        for wx in (34.0, 39.0, 44.0, 49.0, 54.0, 59.0):
            rr = np.sqrt((xx - wx) ** 2 + (zz - 8.2) ** 2)
            paint(v, side & (rr < 2.3), G1)
            paint(v, side & (rr < 1.7), S1)
            paint(v, side & (rr < 0.8), A1)
        for wx in (31.2, 62.8):
            rr = np.sqrt((xx - wx) ** 2 + (zz - 8.2) ** 2)
            paint(v, side & (rr < 2.6), G1)
            paint(v, side & (rr < 2.1), S2)
            paint(v, side & (rr < 0.9), A0)
        paint(v, ex & ((xx == 30) | (xx == 64)) & (zz >= 6) & (zz <= 10) & (yy >= ty0) & (yy <= ty1), G1)

    # ---- 下车体（两履带之间）----
    v.box(33, 62, 42, 52, 7, 10, BL_D, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (yy == 42) & (zz == 8), G3)

    # ---- 主车体 ----
    v.box(31, 62, 40, 54, 11, 14, BL, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == 14)
    paint(v, top, BL_L)
    paint(v, top & (((xx - 31) % 7 == 0) | ((yy - 40) % 7 == 0)), BL)
    paint(v, ex & (zz == 11), BL_D)
    # 侧裙板
    v.box(32, 62, 55, 55, 11, 13, BL_D, material=MAT_SATIN)
    v.box(32, 62, 39, 39, 11, 13, BL_D, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & ((yy == 55) | (yy == 39)) & (zz == 13), BL)
    paint(v, ex & ((yy == 55) | (yy == 39)) & (((xx - 32) % 6 == 0)), BL_L)
    # 前斜甲板
    v.box(63, 64, 41, 53, 11, 13, BL, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 13) & (xx == 63), BL_L)
    paint(v, ex & (zz == 13) & (xx == 64), BL_L)
    paint(v, ex & (zz == 11) & (xx >= 63), BL_D)
    # 前灯
    v.box(65, 65, 42, 43, 12, 12, AM, emissive=True)
    v.box(65, 65, 51, 52, 12, 12, AM, emissive=True)
    v.box(65, 65, 46, 48, 12, 12, CY, emissive=True)
    # 尾部发动机格栅
    v.box(32, 40, 42, 52, 14, 15, G3, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 15) & (((yy - 42) % 2) == 0), S1)
    paint(v, ex & (zz == 15) & (((yy - 42) % 2) == 1), G2)
    v.box(30, 30, 43, 45, 12, 13, AM_D, material=MAT_SATIN)
    v.box(30, 30, 49, 51, 12, 13, AM_D, material=MAT_SATIN)

    # ---- 炮塔 ----
    v.rrect_prism(41, 55, 43, 52, 15, 18, 3.0, BL, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 18), BL_L)
    paint(v, ex & (zz == 15), BL_D)
    paint(v, ex & (zz == 16) & ((xx == 55) | (yy == 43) | (yy == 52)), BL)
    v.box(39, 41, 45, 50, 15, 17, BL_D, material=MAT_SATIN)
    v.cyl_z(46, 47, 2.6, 18, 18, G3, material=MAT_SATIN)
    v.cyl_z(46, 47, 2.0, 19, 19, S2, material=MAT_SATIN)
    v.cyl_z(46, 47, 1.0, 19, 19, G3, material=MAT_SATIN)
    v.box(46, 47, 47, 47, 19, 19, CY, emissive=True)
    v.box(51, 53, 44, 46, 18, 19, G3, material=MAT_SATIN)
    v.box(52, 53, 45, 46, 19, 19, CY, emissive=True)
    v.box(42, 42, 51, 51, 18, 19, G3, material=MAT_SATIN)
    v.box(42, 42, 51, 51, 20 - 1, 19, S2, material=MAT_CHROME)
    paint(v, ex & (zz == 17) & ((yy == 43) | (yy == 52)) & (xx >= 44) & (xx <= 52), BL_L)

    # ---- 主炮 ----
    v.box(55, 57, 45, 50, 15, 18, G3, material=MAT_SATIN)
    v.box(57, 68, 46, 48, 16, 17, S2, material=MAT_CHROME)
    v.box(61, 63, 45, 49, 15, 18, S1, material=MAT_SATIN)
    v.box(67, 69, 46, 48, 15, 18, A0, material=MAT_CHROME)
    ex = exposed(v)
    paint(v, ex & (xx == 69) & (yy >= 47) & (yy <= 48) & (zz >= 16) & (zz <= 17), G0)
    paint(v, ex & (zz == 17) & (xx >= 57) & (xx <= 68) & (yy >= 46) & (yy <= 48), S3)
    paint(v, ex & ((xx == 65) | (xx == 66)) & (yy >= 45) & (yy <= 49) & (zz >= 15) & (zz <= 18), BL)
    paint(v, ex & (xx == 59) & (yy >= 45) & (yy <= 49) & (zz >= 15) & (zz <= 18), BL_L)

    # 整体平移 (−3, −2)：给前排右侧立柱让出炮口，仍落在打印床引导环内
    for attr in ("occ", "rgb", "emi", "mat"):
        arr = getattr(v, attr)
        arr = np.roll(np.roll(arr, -2, axis=1), -3, axis=2)
        setattr(v, attr, arr)
    return v


# ============================================================
# 2) 精灵切片 rig → 单一体素卷（rest 姿态），缩放并摆上打印床
# ============================================================
def compose_rig_volume(rig_dir):
    """把 rig 的所有零件切片（occ/rgb/emi/mat）按 rest 姿态合成到一个 rig 局部体素卷（裁紧）。"""
    rig = U.load_rig(Path(rig_dir) / "rig.json")
    xforms = _compose_rig_transforms(rig["parts"], rig["center"], angles_deg=None)
    pts, cols, emis, mats = [], [], [], []
    for f in xforms:
        p = f["part"]
        pv = rig["vols"][p["name"]]
        occ = pv["occ"]
        zs, ys, xs = np.nonzero(occ)
        if len(zs) == 0:
            continue
        local = np.stack([xs, ys, zs], axis=1).astype(np.float64)
        world = local @ f["R"].T + np.asarray(f["base"], dtype=np.float64)[None, :]
        pts.append(np.rint(world).astype(np.int32))
        cols.append(pv["rgb"][occ])
        emis.append(pv["emi"][occ])
        mats.append(pv["mat"][occ])
    P = np.concatenate(pts, 0); Cc = np.concatenate(cols, 0); Em = np.concatenate(emis, 0); Mm = np.concatenate(mats, 0)
    mn = P.min(0); mx = P.max(0)
    dims = mx - mn + 1
    v = VoxelVolume(int(dims[0]), int(dims[1]), int(dims[2]))
    q = P - mn
    v.occ[q[:, 2], q[:, 1], q[:, 0]] = True
    v.rgb[q[:, 2], q[:, 1], q[:, 0]] = Cc
    v.emi[q[:, 2], q[:, 1], q[:, 0]] = Em
    v.mat[q[:, 2], q[:, 1], q[:, 0]] = Mm
    return v


def resample_volume(v, k):
    """整数倍重采样：k>1 放大（每体素复制 k×k×k）；k<1 缩小 1/|k|（块内任意占据 → 保留，颜色取块内首个占据体素）。"""
    if k >= 1:
        k = int(k)
        if k == 1:
            return v
        out = VoxelVolume(v.W * k, v.L * k, v.H * k)
        out.occ = np.repeat(np.repeat(np.repeat(v.occ, k, axis=0), k, axis=1), k, axis=2)
        out.rgb = np.repeat(np.repeat(np.repeat(v.rgb, k, axis=0), k, axis=1), k, axis=2)
        out.emi = np.repeat(np.repeat(np.repeat(v.emi, k, axis=0), k, axis=1), k, axis=2)
        out.mat = np.repeat(np.repeat(np.repeat(v.mat, k, axis=0), k, axis=1), k, axis=2)
        return out
    d = int(abs(k))   # k=-N：缩小 1/N（k 为整数倍）
    Hc, Lc, Wc = v.H // d, v.L // d, v.W // d
    out = VoxelVolume(Wc, Lc, Hc)
    for cz in range(Hc):
        for cy in range(Lc):
            for cx in range(Wc):
                blk = v.occ[cz * d:(cz + 1) * d, cy * d:(cy + 1) * d, cx * d:(cx + 1) * d]
                if not blk.any():
                    continue
                dz, dy, dx = (int(t) for t in np.argwhere(blk)[0])
                sz, sy, sx = cz * d + dz, cy * d + dy, cx * d + dx
                out.occ[cz, cy, cx] = True
                out.rgb[cz, cy, cx] = v.rgb[sz, sy, sx]
                out.emi[cz, cy, cx] = v.emi[sz, sy, sx]
                out.mat[cz, cy, cx] = v.mat[sz, sy, sx]
    return out


def place_on_bed(v, cx=BED_CX, cy=BED_CY, z0=Z0):
    """把体素卷居中摆到打印床 (cx, cy) 上，底面落在 z0。返回 96×96×32 的打印床体素卷。"""
    zs, ys, xs = np.nonzero(v.occ)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    z0v = int(zs.min())
    bw, bd = x1 - x0 + 1, y1 - y0 + 1
    ox = int(round(cx - bw / 2.0)) - x0
    oy = int(round(cy - bd / 2.0)) - y0
    oz = z0 - z0v
    out = VoxelVolume(W, L, H)
    for attr in ("occ", "rgb", "emi", "mat"):
        src = getattr(v, attr)
        dst = np.zeros_like(getattr(out, attr))
        h, l, w = src.shape[:3]
        # 目标区间（裁到画布内）
        tx0, ty0, tz0 = max(0, ox), max(0, oy), max(0, oz)
        tx1, ty1, tz1 = min(W, ox + w), min(L, oy + l), min(H, oz + h)
        if tx1 <= tx0 or ty1 <= ty0 or tz1 <= tz0:
            continue
        dst[tz0:tz1, ty0:ty1, tx0:tx1] = src[tz0 - oz:tz1 - oz, ty0 - oy:ty1 - oy, tx0 - ox:tx1 - ox]
        setattr(out, attr, dst)
    out.occ &= out.occ   # no-op
    return out


class _Resaved:
    pass


def make_rig_target(rig_name, k=1, cx=BED_CX, cy=BED_CY, z0=Z0, **kw):
    v = compose_rig_volume(RIGS / rig_name)
    v = resample_volume(v, k)
    v = place_on_bed(v, cx=cx, cy=cy, z0=z0)
    return v


# ============================================================
# 3) 切片：按层 z 升序；每层蛇形（行 y 升序，隔行反向 x）——只取外壳体素
# ============================================================
def slice_cells(vol):
    occ = vol.occ.copy()
    p = np.pad(occ, 1, constant_values=False)
    nbr = (p[:-2, 1:-1, 1:-1].astype(np.uint8) + p[2:, 1:-1, 1:-1] + p[1:-1, :-2, 1:-1] + p[1:-1, 2:, 1:-1] +
           p[1:-1, 1:-1, :-2] + p[1:-1, 1:-1, 2:])
    shell = occ & (nbr < 6)
    cells = []
    zs = np.nonzero(shell.any(axis=(1, 2)))[0]
    for z in zs:
        ys, xs = np.nonzero(shell[z])
        order = []
        for y in sorted(set(ys.tolist())):
            row = sorted(xs[ys == y].tolist())
            if (y - int(min(ys))) % 2 == 1:
                row = row[::-1]
            order.extend((int(x), int(y), int(z)) for x in row)
        cells.extend(order)
    return cells, shell


def target_info(vol, cells, shell):
    zs = sorted(set(c[2] for c in cells))
    per = [sum(1 for c in cells if c[2] == z) for z in zs]
    xs = [c[0] for c in cells]; ys = [c[1] for c in cells]
    return {"layers": zs, "per_layer": per, "cells": len(cells),
            "bbox": [min(xs), min(ys), max(xs), max(ys)]}


TARGETS = {
    "tank": {
        "zh": "小坦克", "en": "LIGHT TANK",
        "desc": "体素建模的小坦克：履带 + 车体 + 炮塔 + 主炮，39×20×14 vx，2,199 外壳体素 / 14 层（z=6..19）",
        "build": lambda: build_tank(),
    },
    "vehicle": {
        "zh": "运输车", "en": "SUPPLY TRUCK",
        "desc": "由 vehicle_unit_rig 精灵切片栈合成：车身 + 六轮，按 1/2 重采样到 40×18×24 vx 以放进打印床，22 层（z=6..27）",
        "build": lambda: make_rig_target("vehicle_unit_rig", k=-2),
    },
    "crate": {
        "zh": "补给货箱", "en": "SUPPLY CRATE",
        "desc": "由 crate_rig 精灵切片栈合成：13×11×12 vx，12 层（z=6..17）",
        "build": lambda: make_rig_target("crate_rig", k=1),
    },
}


def build_target(name):
    vol = TARGETS[name]["build"]()
    cells, shell = slice_cells(vol)
    info = target_info(vol, cells, shell)
    info["name"] = name
    info["zh"] = TARGETS[name]["zh"]
    return vol, cells, shell, info


# ============================================================
# 4) 切片联系表 PNG：每层一格（俯视切片：亮色 = 本层外壳体素，暗色 = 体量内部）
# ============================================================
def export_slice_sheet(name, vol, cells, out_png, px=8):
    zs = sorted(set(c[2] for c in cells))
    zmin = zs[0]
    zs_, ys, xs = np.nonzero(vol.occ)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    gw, gh = x1 - x0, y1 - y0
    cols = min(8, len(zs))
    rows = (len(zs) + cols - 1) // cols
    cw, ch = gw * px + 16, gh * px + 40
    Wd, Hd = cols * cw + 12, rows * ch + 12
    img = Image.new("RGB", (Wd, Hd), (10, 14, 22))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 15)
    except Exception:
        f = ImageFont.load_default()
    for i, z in enumerate(zs):
        r, c = divmod(i, cols)
        ox, oy = 12 + c * cw, 12 + r * ch
        d.rectangle([ox, oy, ox + cw - 8, oy + ch - 6], fill=(14, 20, 30), outline=(28, 50, 68))
        cnt = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                if not vol.occ[z, y, x]:
                    continue
                is_shell = False
                # 与 cells 的 shell 一致：6 邻域是否暴露
                for dz, dy, dx in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    zz2, yy2, xx2 = z + dz, y + dy, x + dx
                    if zz2 < 0 or zz2 >= vol.H or yy2 < 0 or yy2 >= vol.L or xx2 < 0 or xx2 >= vol.W or not vol.occ[zz2, yy2, xx2]:
                        is_shell = True
                        break
                rgb = tuple(int(v) for v in vol.rgb[z, y, x])
                if not is_shell:
                    rgb = tuple(int(v * 0.35) for v in rgb)
                else:
                    cnt += 1
                px0, py0 = ox + 4 + (x - x0) * px, oy + 26 + (y - y0) * px
                d.rectangle([px0, py0, px0 + px - 1, py0 + px - 1], fill=rgb)
        d.text((ox + 4, oy + 4), f"z={z:02d} · {cnt} cells", font=f, fill=(150, 236, 250))
    img.save(out_png)
    return img.size


if __name__ == "__main__":
    import json
    for nm in TARGETS:
        vol, cells, shell, info = build_target(nm)
        print(nm, info["cells"], "cells", len(info["layers"]), "layers z", info["layers"][0], "..", info["layers"][-1],
              "bbox", info["bbox"], "per_layer", info["per_layer"])