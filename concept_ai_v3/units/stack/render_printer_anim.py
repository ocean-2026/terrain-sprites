#!/usr/bin/env python3
"""3D 激光打印工厂 · 逐层打印动画渲染器（units 计划）。

用 printer_factory_rig 的静态层（L1 基座 / L2 立柱 / L3 玻璃幕墙 / L4 桁架+扫描网格 / L6 卷轴机械臂控制台）
+ 动态重建的 L5（横梁沿 y 平移 / 滑座沿 x 平移 / 升降滑枕伸缩 / 打印头升降 + 喷嘴）
+ 逐个体素生长出来的「打印件」（一辆 2×2 格内的小坦克：履带 + 车体 + 炮塔 + 炮管）
合成逐帧 RGBA 序列。

动作时间线（12 fps）：
  待机 → 归零校准（横梁/滑座移到首层起点，打印头下降，扫描网格脉冲）→ 逐层打印（蛇形扫描：横梁走 y、滑座走 x，
  喷嘴经过处体素逐个出现，最新打印的一圈呈炽热琥珀→冷却为成品色）→ 完成（打印头升起 + 横梁回位 + 青色固化扫描线自下而上扫过）
用法：
  python3 render_printer_anim.py --test DIR        # 只渲染 4 张关键帧目检
  python3 render_printer_anim.py --frames DIR      # 全帧序列
"""
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
from unit_render import load_rig, render_scene, camera_extent  # noqa: E402
from articulate import VoxelVolume, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS  # noqa: E402
from views_to_slices import compute_normals  # noqa: E402
import print_jobs as PJ  # noqa: E402
from print_jobs import TARGETS, build_target, build_tank  # noqa: E402

RIG = HERE.parent / "rigs" / "printer_factory_rig" / "rig.json"
W, L, H = 96, 96, 72

# ---- 色板（与 build_printer_factory_rig.py 一致）----
G0, G1, G2, G3 = (28, 33, 38), (37, 43, 49), (43, 49, 56), (61, 69, 78)
S0, S1, S2, S3 = (95, 104, 112), (111, 120, 128), (125, 134, 142), (139, 148, 156)
A0, A1, A2 = (170, 178, 184), (201, 208, 212), (223, 227, 230)
CY, CY_D, CY_L = (79, 216, 232), (31, 144, 168), (216, 248, 252)
AM, AM_D, AM_L = (232, 163, 58), (196, 132, 42), (255, 226, 168)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)

BEAM_Y0, BEAM_Y1 = 44, 51
SLIDER_X0, SLIDER_X1 = 55, 65
NOZ_X, NOZ_Y, NOZ_Z = 60.5, 47.5, 20.0     # 喷嘴尖中心（rig 静止姿态）
YAW, PITCH = 16.0, 28.0
FPS = 12

# 打印件（坦克）垂直范围
TZ0, TZ1 = 6, 19
RIG_CENTER = np.array([47.5, 47.5, 0.0])


# ============================================================
# 体素小工具
# ============================================================
def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    m &= occ
    # 底面也算暴露（薄壳保留完整外表面）
    m[0] |= occ[0]
    return m


def paint(vol, mask, col, emi=False, mat=None):
    m = mask & vol.occ
    vol.rgb[m] = col
    vol.emi[m] = emi
    if mat is not None:
        vol.mat[m] = mat


def vol_to_loaded(vol, name, flat_normal=None):
    """内存 VoxelVolume → render_scene 兼容 loaded（裁到紧包围盒；flat_normal 给定则法线统一取该方向）。"""
    occ = vol.occ
    zs, ys, xs = np.nonzero(occ)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    z0, z1 = int(zs.min()), int(zs.max()) + 1
    occ_s = occ[z0:z1, y0:y1, x0:x1].copy()
    rgb_s = vol.rgb[z0:z1, y0:y1, x0:x1].copy()
    emi_s = (occ_s & vol.emi[z0:z1, y0:y1, x0:x1])
    mat_s = vol.mat[z0:z1, y0:y1, x0:x1].copy()
    h, l, w = occ_s.shape
    if flat_normal is None:
        rgba = np.zeros((h, l, w, 4), dtype=np.uint8)
        rgba[occ_s, :3] = rgb_s[occ_s]
        rgba[occ_s, 3] = 255
        nrm = compute_normals(rgba)[..., :3].astype(np.float32) / 127.5 - 1.0
    else:
        nrm = np.zeros((h, l, w, 3), dtype=np.float32)
        nrm[occ_s] = np.asarray(flat_normal, dtype=np.float32)
    part = {"name": name, "w": w, "l": l, "h": h, "offset": [float(x0), float(y0), float(z0)],
            "pivot": [0.0, 0.0, 0.0], "axis": None}
    return {"bounds": {"w": w, "l": l, "h": h}, "center": RIG_CENTER, "parts": [part],
            "vols": {name: {"occ": occ_s, "rgb": rgb_s, "norm": nrm, "mat": mat_s, "emi": emi_s}}}


# 打印件（小坦克 / 运输车 / 补给货箱）的体素建模与切片见 print_jobs.py


# ============================================================
# 动态 L5 子部件
# ============================================================
def make_beam_vol():
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    v.box(12, 83, BEAM_Y0, BEAM_Y1, 47, 51, BL, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (zz == 51), BL_L)
    paint(v, ex & (zz == 47), BL_D)
    paint(v, ex & ((yy == BEAM_Y0) | (yy == BEAM_Y1)) & (zz == 50), BL_L)
    for (x0, x1) in ((11, 18), (77, 84)):
        v.box(x0, x1, BEAM_Y0 - 2, BEAM_Y1 + 2, 46, 53, G3, material=MAT_SATIN)
        v.box(x0 + 1, x1 - 1, BEAM_Y0 - 1, BEAM_Y1 + 1, 53, 53, S2, material=MAT_SATIN)
        v.box(x0 + 2, x1 - 2, BEAM_Y1 + 2, BEAM_Y1 + 2, 49, 50, AM, emissive=True)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def make_slider_vol():
    v = VoxelVolume(W, L, H)
    v.box(SLIDER_X0 - 1, SLIDER_X1 + 1, BEAM_Y0 - 3, BEAM_Y1 + 3, 45, 53, G3, material=MAT_SATIN)
    v.box(SLIDER_X0, SLIDER_X1, BEAM_Y0 - 2, BEAM_Y1 + 2, 53, 54, S2, material=MAT_SATIN)
    v.box(SLIDER_X0 + 1, SLIDER_X1 - 1, BEAM_Y1 + 3, BEAM_Y1 + 3, 48, 50, CY, emissive=True)
    v.box(SLIDER_X0, SLIDER_X1, 41, 42, 46, 52, S1, material=MAT_SATIN)      # 前侧铭牌条（面向 +y）
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


def make_head_vol():
    """打印头机头 + 收拢喷嘴 cluster（静止姿态 z 20..37；逐帧整体平移 dz）。"""
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    v.rrect_prism(54, 66, 43, 52, 28, 36, 2.5, G3, material=MAT_SATIN)
    v.box(55, 65, 44, 51, 36, 37, S1, material=MAT_SATIN)
    v.box(57, 63, 46, 49, 37, 37, S2, material=MAT_SATIN)
    ex = exposed(v)
    win = ex & (zz >= 31) & (zz <= 33) & (xx >= 55) & (xx <= 65) & (yy >= 43) & (yy <= 52)
    paint(v, win & (((xx + zz) % 3) != 0), CY_D)
    paint(v, win & (((xx + zz) % 3) == 0), CY, emi=True)
    v.box(55, 65, 44, 51, 28, 28, G2, material=MAT_SATIN)
    for fx in range(56, 65, 2):
        v.box(fx, fx, 43, 51, 29, 30, S3, material=MAT_SATIN)
    for lx in (56, 58, 60):
        v.box(lx, lx + 1, 52, 52, 34, 34, CY, emissive=True)
    v.box(63, 64, 52, 52, 34, 34, AM, emissive=True)
    v.box(66, 66, 45, 46, 34, 34, CY, emissive=True)
    ex = exposed(v)
    paint(v, ex & (yy == 52) & (zz == 30) & (xx >= 57) & (xx <= 63), BL)
    # 喷嘴 cluster
    v.box(57, 64, 45, 50, 25, 27, S2, material=MAT_SATIN)
    v.box(58, 63, 46, 49, 24, 24, A0, material=MAT_CHROME)
    v.box(59, 62, 46, 49, 23, 23, S3, material=MAT_SATIN)
    v.box(60, 61, 47, 48, 21, 22, G3, material=MAT_SATIN)
    v.box(60, 61, 47, 48, 20, 20, AM_L, emissive=True)       # 喷嘴尖（加热状态，发光）
    for (nx, ny) in ((56, 47), (64, 47)):
        v.box(nx, nx, ny, ny + 1, 23, 25, S3, material=MAT_SATIN)
        v.box(nx, nx, ny, ny + 1, 22, 22, AM_D, material=MAT_SATIN)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    # 喷嘴尖保持发光（shade 不影响 emi 通道）
    return v


def make_ram_vol(dz_top):
    """伸缩滑枕：静止时 z 37..45（由 head 顶部 37 连到滑座底 45）；head 下降 dz 后滑枕拉长到 45+dz..45。"""
    v = VoxelVolume(W, L, H)
    z0 = int(math.floor(45 + dz_top))
    if z0 >= 45:
        return None
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    v.box(SLIDER_X0 + 2, SLIDER_X1 - 2, 46, 49, z0, 45, S2, material=MAT_SATIN)
    v.box(SLIDER_X0 + 3, SLIDER_X1 - 3, 47, 48, z0, 45, S1, material=MAT_SATIN)
    ex = exposed(v)
    paint(v, ex & (((yy == 46) | (yy == 49)) & (((xx - SLIDER_X0) % 3) == 0)), BL_D)
    paint(v, ex & (zz == 45), G2)
    return v


def make_chain_vol(x_left):
    """拖链：从滑座右缘 x_left 拱到右端小车 x=77；y 42..43。"""
    v = VoxelVolume(W, L, H)
    x0, x1 = int(round(x_left)), 77
    if x1 - x0 < 3:
        return None
    for x in range(x0, x1):
        t = (x - x0) / max(1.0, x1 - x0)
        zc = 54 + 3.0 * math.sin(math.pi * t) ** 1.0 * (0.55 + 0.45 * t)
        zi = int(round(zc))
        v.box(x, x, 42, 43, zi - 1, zi, G2, material=MAT_SATIN)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    return v


# ============================================================
# 打印件逐帧体积
# ============================================================
HOT_WHITE = (255, 232, 190)
HOT_AMBER = (255, 168, 72)
HOT_WARM = (196, 128, 70)


def make_object_loaded(tank, cells, n_solid, hot_tail=44, scan_z=None, cool=0):
    """按已打印体素数 n_solid 生成打印件体积；最近 hot_tail 个为炽热色，scan_z 为固化扫描高度带。"""
    v = VoxelVolume(W, L, 32)
    occ = v.occ
    rgb = v.rgb
    emi = v.emi
    for i in range(min(n_solid, len(cells))):
        x, y, z = cells[i]
        occ[z, y, x] = True
        age = n_solid - 1 - i + cool
        if age < 8:
            rgb[z, y, x] = HOT_WHITE
            emi[z, y, x] = True
        elif age < 22:
            rgb[z, y, x] = HOT_AMBER
            emi[z, y, x] = True
        elif age < hot_tail:
            rgb[z, y, x] = HOT_WARM
        else:
            rgb[z, y, x] = tank.rgb[z, y, x]
            emi[z, y, x] = tank.emi[z, y, x]
    if scan_z is not None:
        zz = np.arange(32)[:, None, None]
        band = occ & (np.abs(zz - scan_z) <= 0.75)
        rgb[band] = CY_L
        emi[band] = True
    if not occ.any():
        return None
    v.mat[:] = tank.mat[:] if tank.mat.shape == v.mat.shape else 0
    v.mat[occ & ~emi] = tank.mat[occ & ~emi]
    return vol_to_loaded(v, "printed")


# ============================================================
# 时间线
# ============================================================
HOME_BY = -12.0
HOME_SX = -24.0


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def build_timeline(cells):
    """返回帧状态列表：dict(by, sx, dz, n_solid, scan_z, phase, layer, nozzle_on)"""
    tank_layers = {}
    for i, (x, y, z) in enumerate(cells):
        tank_layers.setdefault(z, []).append(i)
    zs = sorted(tank_layers)
    frames = []

    def add(n=1, **kw):
        for _ in range(n):
            frames.append(dict(kw))

    # 1) 待机（grid 呼吸）
    add(8, by=HOME_BY, sx=HOME_SX, dz=0.0, n_solid=0, scan_z=None, phase="idle", layer=0, beam=0.0, cool=0, grid=0.0)
    # 2) 归零：横梁移到第 1 层首行 y，滑座移到首列 x；打印头下降到首层高度
    first = cells[0]
    z0 = first[2]
    dz0 = z0 - 18.4
    by0 = first[1] - 47.5
    sx0 = first[0] - 60.5
    for k in range(1, 9):
        u = ease(k / 8.0)
        frames.append(dict(by=lerp(HOME_BY, by0, u), sx=lerp(HOME_SX, sx0, u), dz=lerp(0.0, dz0, ease(max(0.0, (k - 3) / 5.0))),
                           n_solid=0, scan_z=None, phase="calib", layer=0, beam=0.35 + 0.65 * u, cool=0, grid=1.0 if k >= 4 else 0.0))
    # 3) 逐层打印
    n_solid = 0
    cell_total = len(cells)
    for li, z in enumerate(zs):
        idxs = tank_layers[z]
        dz = z - 18.4
        nf = max(3, int(math.ceil(len(idxs) / 52.0)))
        for k in range(1, nf + 1):
            cnt = int(round(len(idxs) * k / nf))
            cur_i = idxs[min(cnt, len(idxs)) - 1]
            cx, cy, _ = cells[cur_i]
            frames.append(dict(by=cy - 47.5, sx=cx - 60.5, dz=dz, n_solid=n_solid + cnt, scan_z=None,
                               phase="print", layer=z, beam=1.0, cool=0, grid=1.0))
        n_solid += len(idxs)
        # 层间过渡：抬 1.2 格飞回下一层首点
        if li + 1 < len(zs):
            nx_, ny_, nz_ = cells[tank_layers[zs[li + 1]][0]]
            px_, py_, _ = cells[idxs[-1]]
            for k in range(1, 3):
                u = ease(k / 2.0)
                frames.append(dict(by=lerp(py_ - 47.5, ny_ - 47.5, u), sx=lerp(px_ - 60.5, nx_ - 60.5, u),
                                   dz=lerp(dz, zs[li + 1] - 18.4, u) + 1.4 * math.sin(math.pi * u),
                                   n_solid=n_solid, scan_z=None, phase="hop", layer=z, beam=0.45, cool=4 * k, grid=0.9))
    # 4) 完成：打印头抬升、横梁/滑座回原位 + 青色固化扫描线自下而上
    end = cells[-1]
    scan_frames = 14
    for k in range(1, scan_frames + 1):
        u = ease(k / scan_frames)
        sz = lerp(zs[0] - 0.5, zs[-1] + 1.6, k / scan_frames)
        frames.append(dict(by=lerp(end[1] - 47.5, HOME_BY, u), sx=lerp(end[0] - 60.5, HOME_SX, u),
                           dz=lerp(zs[-1] - 18.4, 0.0, u), n_solid=n_solid, scan_z=sz,
                           phase="finish", layer=zs[-1], beam=0.25 * (1 - u), cool=int(k * 5), grid=0.0))
    # 5) 成品定格
    add(10, by=HOME_BY, sx=HOME_SX, dz=0.0, n_solid=n_solid, scan_z=None, phase="done", layer=zs[-1], beam=0.0, cool=999, grid=0.0)
    return frames, zs


# ============================================================
# 渲染
# ============================================================
def glow_overlay(buf, mapper, sx, by, dz, layer, phase, rng):
    """在 RGBA 缓冲上叠激光/炽热点辉光（屏幕空间径向渐变 + 火花）。"""
    ah, aw = buf.shape[:2]
    if phase in ("print", "hop", "calib"):
        px, py = mapper((NOZ_X + sx - RIG_CENTER[0], NOZ_Y + by - RIG_CENTER[1], NOZ_Z + dz))
    else:
        return
    yy, xx = np.mgrid[0:ah, 0:aw].astype(np.float32)
    # 1) 喷嘴正下方接触点辉光（打印时）
    if phase == "print":
        cx, cy = mapper((NOZ_X + sx - RIG_CENTER[0], NOZ_Y + by - RIG_CENTER[1], layer + 1.0))
        r2 = (xx - cx) ** 2 + (yy - cy) ** 2
        core = np.exp(-r2 / (2 * 5.0 ** 2))
        halo = np.exp(-r2 / (2 * 26.0 ** 2))
        glow = np.zeros((ah, aw, 3), dtype=np.float32)
        glow += core[..., None] * np.array([255, 250, 225], dtype=np.float32)
        glow += halo[..., None] * np.array([255, 150, 50], dtype=np.float32) * 0.85
        # 2) 火花（确定性伪随机：每帧 10 颗）
        for _ in range(12):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(4, 30) * (0.5 + rng.uniform(0, 1))
            sxp, syp = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.7 - rng.uniform(0, 14)
            rr = (xx - sxp) ** 2 + (yy - syp) ** 2
            glow += np.exp(-rr / (2 * 1.6 ** 2))[..., None] * np.array([255, 205, 120], dtype=np.float32) * rng.uniform(0.5, 1.0)
    else:  # calib：喷嘴尖小光点
        r2 = (xx - px) ** 2 + (yy - py) ** 2
        glow = np.exp(-r2 / (2 * 4.0 ** 2))[..., None] * np.array([190, 240, 255], dtype=np.float32) * 0.8
    solid = buf[..., 3] > 0
    add = np.clip(glow, 0, 255).astype(np.uint8)
    out = buf[..., :3].astype(np.float32) + add.astype(np.float32) * (1.0 - 0.15 * solid[..., None].astype(np.float32))
    buf[..., :3] = np.clip(out, 0, 255).astype(np.uint8)


class AnimRenderer:
    def __init__(self, target="tank"):
        self.target = target
        self.static = self._load_static()
        self.full = load_rig(RIG)
        self.beam = vol_to_loaded(make_beam_vol(), "beam")
        self.slider = vol_to_loaded(make_slider_vol(), "slider")
        self.head = vol_to_loaded(make_head_vol(), "head")
        mnx, mxx, mny, mxy = camera_extent([{"loaded": self.full}], YAW, PITCH)
        self.fit = (mnx - 2.0, mxx + 2.0, mny - 2.0, mxy + 2.0)
        self.S = 1080.0 / (mxx - mnx + 4.0)
        self.tank, self.cells, self.shell, self.info = build_target(target)
        self.ram_cache, self.chain_cache, self.obj_cache, self.hl_cache = {}, {}, {}, {}

    def _load_static(self):
        rig = load_rig(RIG)
        parts = [p for p in rig["parts"] if p["name"] != "L5_bridge"]
        vols = {k: v for k, v in rig["vols"].items() if k != "L5_bridge"}
        # L4 的青色扫描网格：静态调暗（蓝图格），逐帧由 make_grid_hl 在打印头附近点亮
        p4 = [p for p in parts if p["name"] == "L4_gantry"][0]
        v4 = vols["L4_gantry"]
        ox, oy, oz = int(p4["offset"][0]), int(p4["offset"][1]), int(p4["offset"][2])
        hh, ll, ww = v4["occ"].shape
        zz, yy, xx = np.mgrid[0:hh, 0:ll, 0:ww]
        gx, gy, gz = xx + ox, yy + oy, zz + oz
        grid = v4["occ"] & (gz == 51) & (gx >= 13) & (gx <= 82) & (gy >= 13) & (gy <= 82)
        major = grid & (((gx - 13) % 21) <= 1) | grid & (((gy - 13) % 21) <= 1)
        minor = grid & ~major
        v4["rgb"][major] = (34, 106, 122)
        v4["emi"][major] = False
        v4["rgb"][minor] = (22, 70, 86)
        v4["emi"][minor] = False
        self.grid_xy = np.stack([gx[grid], gy[grid]], axis=1).astype(np.float32)
        return {"bounds": rig["bounds"], "center": rig["center"], "parts": parts, "vols": vols}

    def make_grid_hl(self, hx, hy, mode=1.0):
        """扫描网格在打印头附近点亮：十字线（沿 x / 沿 y 各 ±3 格）+ 半径 15 内的格子。"""
        key = (round(hx * 2), round(hy * 2))
        if key in self.hl_cache:
            return self.hl_cache[key]
        arr = self.grid_xy
        dx = np.abs(arr[:, 0] - hx)
        dy = np.abs(arr[:, 1] - hy)
        cross = (dx <= 3.0) | (dy <= 3.0)
        near = (dx * dx + dy * dy) <= 10.0 ** 2
        v = VoxelVolume(W, L, H)
        a = arr[cross]
        if len(a):
            v.occ[51, a[:, 1].astype(int), a[:, 0].astype(int)] = True
            v.rgb[51, a[:, 1].astype(int), a[:, 0].astype(int)] = (104, 214, 232)
            v.emi[51, a[:, 1].astype(int), a[:, 0].astype(int)] = True
        b = arr[near & ~cross]
        if len(b):
            v.occ[51, b[:, 1].astype(int), b[:, 0].astype(int)] = True
            v.rgb[51, b[:, 1].astype(int), b[:, 0].astype(int)] = (40, 150, 172)
            v.emi[51, b[:, 1].astype(int), b[:, 0].astype(int)] = True
        ld = vol_to_loaded(v, "grid_hl", flat_normal=(0.0, 0.0, 1.0)) if v.occ.any() else None
        self.hl_cache[key] = ld
        return ld

    def ram(self, dz):
        key = int(math.floor(45 + dz))
        if key not in self.ram_cache:
            v = make_ram_vol(dz)
            self.ram_cache[key] = None if v is None else vol_to_loaded(v, "ram")
        return self.ram_cache[key]

    def chain(self, x_left):
        key = int(round(x_left))
        if key not in self.chain_cache:
            v = make_chain_vol(x_left)
            self.chain_cache[key] = None if v is None else vol_to_loaded(v, "chain")
        return self.chain_cache[key]

    def obj(self, st):
        key = (st["n_solid"], None if st["scan_z"] is None else round(st["scan_z"], 2), min(st.get("cool", 0), 999))
        if key not in self.obj_cache:
            self.obj_cache[key] = make_object_loaded(self.tank, self.cells, st["n_solid"], scan_z=st["scan_z"], cool=min(st.get("cool", 0), 999))
        return self.obj_cache[key]

    def render(self, st, fi=0):
        items = [{"loaded": self.static, "pos": (0, 0, 0)},
                 {"loaded": self.beam, "pos": (0.0, st["by"], -1.0)},
                 {"loaded": self.slider, "pos": (st["sx"], st["by"], 0.0)},
                 {"loaded": self.head, "pos": (st["sx"], st["by"], st["dz"])}]
        r = self.ram(st["dz"])
        if r is not None:
            items.append({"loaded": r, "pos": (st["sx"], st["by"], 0.0)})
        c = self.chain(SLIDER_X1 + 1 + st["sx"])
        if c is not None:
            items.append({"loaded": c, "pos": (0.0, st["by"], 0.0)})
        o = self.obj(st)
        if o is not None:
            items.append({"loaded": o, "pos": (0, 0, 0)})
        w = st.get("grid", 0.0)
        if w > 0.02:
            hl = self.make_grid_hl(NOZ_X + st["sx"], NOZ_Y + st["by"])
            if hl is not None:
                items.append({"loaded": hl, "pos": (0, 0, 0.45)})
        # 灯光呼吸 / 打印时增亮
        emi_gain = 1.0 + 0.10 * math.sin(fi * 0.5) + 0.35 * st.get("beam", 0.0)
        buf, mapper = render_scene(items, YAW, PITCH, self.S, pad=20, fit=self.fit, emi_gain=emi_gain)
        rng = np.random.default_rng(9000 + fi)
        glow_overlay(buf, mapper, st["sx"], st["by"], st["dz"], st["layer"], st["phase"], rng)
        return buf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default=None)
    ap.add_argument("--frames", default=None)
    ap.add_argument("--only", default=None, help="comma list of frame indices for --frames")
    ap.add_argument("--target", default="tank", choices=list(TARGETS.keys()), help="打印内容（精灵切片的来源）")
    ap.add_argument("--meta-only", action="store_true", help="只写 frames_meta.json，不渲染")
    args = ap.parse_args()
    R = AnimRenderer(args.target)
    frames, zs = build_timeline(R.cells)
    print("target", args.target, "cells", len(R.cells), "layers", len(zs), "frames", len(frames), "S", round(R.S, 3))
    meta = [dict(i=i, **st) for i, st in enumerate(frames)]
    if args.test:
        d = Path(args.test); d.mkdir(parents=True, exist_ok=True)
        picks = {"idle": 2, "calib": 12, "print_mid": None, "done": len(frames) - 3}
        # 找一个打印中段帧
        pr = [i for i, f in enumerate(frames) if f["phase"] == "print" and f["layer"] == zs[len(zs) // 2]]
        picks["print_mid"] = pr[len(pr) // 2] if pr else 30
        for nm, fi in picks.items():
            t = time.time()
            buf = R.render(frames[fi], fi)
            Image.fromarray(buf, "RGBA").save(d / f"test_{nm}.png")
            print("test", nm, fi, buf.shape, round(time.time() - t, 2), "s")
        return
    if args.frames:
        d = Path(args.frames); d.mkdir(parents=True, exist_ok=True)
        only = set(int(x) for x in args.only.split(",")) if args.only else None
        if args.meta_only:
            (d / "frames_meta.json").write_text(json.dumps({"target": args.target, "zh": TARGETS[args.target]["zh"],
                                                             "fps": FPS, "n": len(frames), "layers": zs,
                                                             "cell_total": len(R.cells), "per_layer": R.info["per_layer"],
                                                             "frames": meta}, ensure_ascii=False), encoding="utf-8")
            return
        t0 = time.time()
        for fi, st in enumerate(frames):
            if only is not None and fi not in only:
                continue
            buf = R.render(st, fi)
            Image.fromarray(buf, "RGBA").save(d / f"f_{fi:03d}.png")
            if fi % 10 == 0:
                print(f"frame {fi}/{len(frames)}  {time.time() - t0:.1f}s", flush=True)
        (d / "frames_meta.json").write_text(json.dumps({"target": args.target, "zh": TARGETS[args.target]["zh"],
                                                         "fps": FPS, "n": len(frames), "layers": zs,
                                                         "cell_total": len(R.cells), "per_layer": R.info["per_layer"],
                                                         "frames": meta}, ensure_ascii=False), encoding="utf-8")
        print("done", len(frames), round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()