#!/usr/bin/env python3
"""载具装配厂 · 车厂下线动画渲染器（Vehicle Assembly Plant roll-out animation）。

静态层（来自 vehicle_factory_rig）：L1 基座 / L2 墙体 + 角楼 + 门楣 / L3 屋顶 / L6 装配线细节（去掉装配台与焊臂）
动态层（逐帧重建）：
  L4 卷帘门  —— 钢帘逐片向上卷起（裁剪在门洞顶 z=45）
  L5 天车    —— 整台沿 y 滑到门前位（让出车辆升起区），吊钩保持收起
  L6 装配台  —— 升降台载着运输车从地坑里升起（平板行数 zt 6→12）
  L6 焊臂 ×2 —— 两段式焊装机械臂按关节角重建，焊枪尖端叠辉光 + 火花
  运输车     —— vehicle_unit_rig 体素卷（转置 90°，车长沿 y）随台升降 → 焊装 → 沿引导线驶出厂门

动作时间线（12 fps）：
  待机(10) → 卷帘门开启(14) → 装配台载车升起 + 天车让位(16) → 双焊臂焊装(30)
  → 收臂(8) → 车辆驶出厂门(30，装配台回落) → 完成定格(16)  ≈ 124 帧 ≈ 10.3 s
用法：
  python3 render_vf_anim.py --test DIR
  python3 render_vf_anim.py --frames DIR [--only 0,1,2]
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
from unit_render import load_rig, render_scene, camera_extent  # noqa: E402
from articulate import VoxelVolume, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS  # noqa: E402
from views_to_slices import compute_normals  # noqa: E402
from print_jobs import compose_rig_volume, resample_volume  # noqa: E402
import build_vehicle_factory_rig as VF  # noqa: E402

RIG = HERE.parent / "rigs" / "vehicle_factory_rig" / "rig.json"
VEH_RIG = HERE.parent / "rigs" / "vehicle_unit_rig"
W, L, H = 96, 96, 80
YAW, PITCH = 16.0, 23.0
FPS = 12
RIG_CENTER = np.array([47.5, 47.5, 0.0])

# 色板
G0, G1, G2, G3 = VF.G0, VF.G1, VF.G2, VF.G3
S0, S1, S2, S3 = VF.S0, VF.S1, VF.S2, VF.S3
A0, A1, A2 = VF.A0, VF.A1, VF.A2
C0, C1, C2 = VF.C0, VF.C1, VF.C2
CY, CY_D, CY_L = VF.CY, VF.CY_D, VF.CY_L
AM, AM_D, AM_L = VF.AM, VF.AM_D, VF.AM_L
BL, BL_L, BL_D = VF.BL, VF.BL_L, VF.BL_D
HY, HK = VF.HY, VF.HK

PAD_X0, PAD_X1, PAD_Y0, PAD_Y1 = VF.PAD_X0, VF.PAD_X1, VF.PAD_Y0, VF.PAD_Y1
# 运输车落位：x 居中 48（车宽 18 → x 39..57），y 26..66（车长 40），在装配台上静止时 base z=13（升到位）
VEH_X0, VEH_Y0 = 39.0, 26.0
# 焊臂肩关节（x, z），y=46
SHOULDER_L, SHOULDER_R, ARM_Y = (30.0, 14.0), (66.0, 14.0), 46.0
L1_ARM, L2_ARM, L3_ARM = 10.0, 9.0, 3.6


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    m &= occ
    return m


def paint(vol, mask, col, emi=False, mat=None):
    m = mask & vol.occ
    vol.rgb[m] = col
    vol.emi[m] = emi
    if mat is not None:
        vol.mat[m] = mat


def vol_to_loaded(vol, name, flat_normal=None, center=None):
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
    return {"bounds": {"w": w, "l": l, "h": h}, "center": (RIG_CENTER if center is None else np.asarray(center, np.float64)),
            "parts": [part], "vols": {name: {"occ": occ_s, "rgb": rgb_s, "norm": nrm, "mat": mat_s, "emi": emi_s}}}


# ============================================================
# 动态件：卷帘门
# ============================================================
_DOOR_BASE = None


def _door_base():
    global _DOOR_BASE
    if _DOOR_BASE is None:
        v = VoxelVolume(W, L, H)
        zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
        y0, y1 = VF.WY1 - 3, VF.WY1 - 1
        for s in range(10):
            zt = VF.DZ0 + s * 4
            zb = zt + 3
            col_body = S2 if s % 2 == 0 else S1
            v.box(VF.DX0, VF.DX1 - 1, y0 + 1, y1, zt, zb, col_body, material=MAT_SATIN)
            v.box(VF.DX0 + 1, VF.DX1 - 2, y1 + 1, y1 + 1, zt + 1, zt + 2, S3 if s % 2 == 0 else S2, material=MAT_SATIN)
        ex = exposed(v)
        paint(v, ex & ((zz - VF.DZ0) % 4 == 3), S3, mat=MAT_SATIN)
        paint(v, ex & ((zz - VF.DZ0) % 4 == 0) & (zz > VF.DZ0), G3, mat=MAT_SATIN)
        hz = v.occ & (zz >= VF.DZ0) & (zz <= VF.DZ0 + 3) & (((xx + zz * 2) % 6) < 3)
        paint(v, hz & (yy >= y0), HY, mat=MAT_SATIN)
        paint(v, v.occ & (zz >= VF.DZ0) & (zz <= VF.DZ0 + 3) & ~hz & (yy >= y0), HK, mat=MAT_SATIN)
        band = v.occ & (yy >= y0) & (zz >= 21) & (zz <= 27) & (xx >= 34) & (xx <= 61) & \
            (((zz >= 23) & (zz <= 25)) | ((xx >= 42) & (xx <= 53) & (zz >= 22) & (zz <= 26)))
        paint(v, band & (((xx + zz) % 5) != 0), BL, mat=MAT_SATIN)
        paint(v, band & (((xx + zz) % 5) == 0), BL_L, mat=MAT_SATIN)
        v.compute_cavity_ao(0.14)
        v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
        _DOOR_BASE = v
    return _DOOR_BASE


def make_door_vol(shift):
    """钢帘向上卷起 shift 行（超出 z=45 的部分收进卷轴箱 → 裁掉）。"""
    if shift >= 40:
        return None
    base = _door_base()
    out = VoxelVolume(W, L, H)
    z0, z1 = VF.DZ0 - 1, 44
    src = slice(z0, z1 + 1 - shift)
    dst = slice(z0 + shift, z1 + 1)
    for key in ("occ", "rgb", "emi", "mat"):
        getattr(out, key)[dst] = getattr(base, key)[src]
    out.occ[dst] &= base.occ[src]
    return out


# ============================================================
# 动态件：天车（整台沿 y 平移 dy）
# ============================================================
_CRANE_CACHE = {}


def crane_at(dy):
    dy = int(round(dy))
    if dy in _CRANE_CACHE:
        return _CRANE_CACHE[dy]
    base = VF.build_l5()
    if dy != 0:
        out = VoxelVolume(W, L, H)
        if dy > 0:
            for key in ("occ", "rgb", "emi", "mat"):
                getattr(out, key)[:, dy:] = getattr(base, key)[:, :-dy]
        else:
            for key in ("occ", "rgb", "emi", "mat"):
                getattr(out, key)[:, :dy] = getattr(base, key)[:, -dy:]
        out.occ &= (out.rgb.sum(axis=-1) > 0)
        ld = vol_to_loaded(out, "crane")
    else:
        ld = vol_to_loaded(base, "crane")
    _CRANE_CACHE[dy] = ld
    return ld


# ============================================================
# 动态件：升降装配台（行 zt-1..zt）+ 焊装机械臂
# ============================================================
_PAD_CACHE = {}


def pad_at(zt):
    zt = int(zt)
    if zt in _PAD_CACHE:
        return _PAD_CACHE[zt]
    v = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    # 伸缩升降柱（装配台升起时露出的内缩踏步柱）
    if zt > 7:
        v.box(PAD_X0 + 4, PAD_X1 - 4, PAD_Y0 + 5, PAD_Y1 - 5, 5, zt - 2, G2, material=MAT_SATIN)
        v.box(PAD_X0 + 8, PAD_X1 - 8, PAD_Y0 + 10, PAD_Y1 - 10, 5, zt - 2, G3, material=MAT_SATIN)
    v.box(PAD_X0, PAD_X1, PAD_Y0, PAD_Y1, zt - 1, zt, S0, material=MAT_SATIN)
    ex = exposed(v)
    top = ex & (zz == zt)
    paint(v, top, S1, mat=MAT_SATIN)
    paint(v, top & (((yy - PAD_Y0) % 3) == 0), S2, mat=MAT_SATIN)
    paint(v, top & (((yy - PAD_Y0) % 3) == 1), G3, mat=MAT_SATIN)
    paint(v, top & ((xx == PAD_X0) | (xx == PAD_X1) | (yy == PAD_Y0) | (yy == PAD_Y1)), BL, mat=MAT_SATIN)
    paint(v, ex & (zz == zt - 1) & ((xx == PAD_X0) | (xx == PAD_X1)), BL_D, mat=MAT_SATIN)
    paint(v, ex & (zz == zt - 1) & ((yy == PAD_Y0) | (yy == PAD_Y1)), G3, mat=MAT_SATIN)
    v.shade_surface(warm_top=1.12, cool_shadow=0.82, z_ao_min=0.90)
    ld = vol_to_loaded(v, "pad")
    _PAD_CACHE[zt] = ld
    return ld


def arm_pose(side, a1, a2):
    """两段式焊臂正解（x-z 平面，y=46）。返回 (shoulder, elbow, wrist, tip)。"""
    sx, sz = SHOULDER_L if side < 0 else SHOULDER_R
    sg = 1.0 if side < 0 else -1.0
    t1, t2 = math.radians(a1), math.radians(a1 + a2)
    t3 = math.radians(a1 + a2 + 22.0)
    p0 = np.array([sx, ARM_Y, sz])
    p1 = p0 + np.array([sg * math.sin(t1), 0.0, math.cos(t1)]) * L1_ARM
    p2 = p1 + np.array([sg * math.sin(t2), 0.0, math.cos(t2)]) * L2_ARM
    p3 = p2 + np.array([sg * math.sin(t3), 0.0, math.cos(t3)]) * L3_ARM
    return p0, p1, p2, p3


_ARM_CACHE = {}


def arm_vol(side, a1, a2):
    q1, q2 = int(round(a1 / 3.0)) * 3, int(round(a2 / 3.0)) * 3
    key = (side, q1, q2)
    if key in _ARM_CACHE:
        return _ARM_CACHE[key]
    p0, p1, p2, p3 = arm_pose(side, q1, q2)
    v = VoxelVolume(W, L, H)
    bx, by = p0[0], p0[1]
    # 底座
    v.cyl_z(bx, by, 3.6, 5, 7, G3, material=MAT_SATIN)
    v.cyl_z(bx, by, 2.8, 8, 10, S1, material=MAT_SATIN)
    v.box(bx - 3, bx + 3, by - 3, by + 3, 11, 12, BL_D, material=MAT_SATIN)
    # 肩 / 大臂 / 肘 / 小臂 / 腕
    v.ellipsoid(p0[0], p0[1], p0[2], 3.0, 3.0, 3.0, BL, material=MAT_SATIN)
    v.tube(p0, p1, 2.1, S2, material=MAT_SATIN)
    v.tube(p0 + np.array([0, -2.1, 0]), p1 + np.array([0, -2.1, 0]), 0.8, BL, material=MAT_SATIN)
    v.ellipsoid(p1[0], p1[1], p1[2], 2.5, 2.5, 2.5, BL, material=MAT_SATIN)
    v.tube(p1, p2, 1.7, S1, material=MAT_SATIN)
    v.ellipsoid(p2[0], p2[1], p2[2], 2.0, 2.0, 2.0, G3, material=MAT_SATIN)
    # 焊枪
    v.tube(p2, p3, 0.95, A0, material=MAT_CHROME)
    nx, ny, nz = int(round(p3[0])), int(round(p3[1])), int(round(p3[2]))
    v.box(nx - 0.6, nx + 0.6, ny - 1, ny, nz - 1, nz, AM, emissive=True)
    # 腕灯
    v.box(p2[0], p2[0] + 1, p2[1] - 1, p2[1], p2[2] + 2, p2[2] + 2, CY, emissive=True)
    v.compute_cavity_ao(0.14)
    v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.90)
    ld = vol_to_loaded(v, "arm%d" % side)
    _ARM_CACHE[key] = ld
    return ld


# ============================================================
# 静态：底座 + 墙体 + 屋顶 + L6（去装配台/焊臂）+ 门外引道
# ============================================================
def make_apron_vol():
    v = VoxelVolume(W, L + 40, H)       # 引道画在 y 92..132 → 需要加长 L？不：改用同一 96 坐标，超出部分另建
    return v


def make_apron():
    """门外引道：y 92..130（画在一个 L=136 的独立卷里，再平移回世界 y）。"""
    LL = 136
    v = VoxelVolume(W, LL, H)
    zz, yy, xx = np.mgrid[0:H, 0:LL, 0:W]
    v.box(32, 64, 92, 130, 0, 4, C1, material=MAT_MATTE)
    ex = exposed(v)
    top = ex & (zz == 4)
    paint(v, top, C2, mat=MAT_MATTE)
    # 车道线（与厂房内引导线同 x）
    lane = top & (((xx == 35) | (xx == 36) | (xx == 59) | (xx == 60)) & (yy >= 96) & (yy <= 128)) & (((yy // 5) % 2) == 0)
    paint(v, lane, CY_D, mat=MAT_SATIN)
    # 边裙蓝条
    side = ex & (zz >= 1) & (zz <= 4) & ~top
    paint(v, side & (zz == 4), BL, mat=MAT_SATIN)
    paint(v, side & (zz == 3), BL_D, mat=MAT_SATIN)
    # 前端琥珀警示短条
    dash = top & (yy >= 126) & (yy <= 128) & (xx >= 34) & (xx <= 62) & (((xx // 4) % 2) == 0)
    paint(v, dash, HY, mat=MAT_SATIN)
    v.compute_cavity_ao(0.12)
    v.shade_surface(warm_top=1.08, cool_shadow=0.84, z_ao_min=0.90)
    return v


def load_static():
    rig = load_rig(RIG)
    keep = {"L1_base", "L2_walls", "L3_roof", "L6_details"}
    parts = [p for p in rig["parts"] if p["name"] in keep]
    vols = {k: v for k, v in rig["vols"].items() if k in keep}
    # L6：去掉装配台（z<=6, x 34..62, y 24..68）与焊臂（z>=8, x 23..42 / 54..73, y 40..52）
    p6 = [p for p in parts if p["name"] == "L6_details"][0]
    v6 = vols["L6_details"]
    ox, oy, oz = int(p6["offset"][0]), int(p6["offset"][1]), int(p6["offset"][2])
    hh, ll, ww = v6["occ"].shape
    zz, yy, xx = np.mgrid[0:hh, 0:ll, 0:ww]
    gx, gy, gz = xx + ox, yy + oy, zz + oz
    rm_pad = (gz <= 6) & (gx >= 34) & (gx <= 62) & (gy >= 24) & (gy <= 68)
    rm_arm = (gz >= 8) & (gy >= 40) & (gy <= 52) & (((gx >= 23) & (gx <= 42)) | ((gx >= 54) & (gx <= 73)))
    rm = rm_pad | rm_arm
    v6["occ"][rm] = False
    v6["emi"][rm] = False
    return {"bounds": rig["bounds"], "center": rig["center"], "parts": parts, "vols": vols}


def load_vehicle():
    """vehicle_unit_rig → 体素卷（÷2）→ 转置使车长沿 y（40 长 × 18 宽 × 24 高），base z=0，x 居中 48、y0=26。"""
    v = compose_rig_volume(VEH_RIG)
    v = resample_volume(v, -2)
    occ = v.occ.transpose(0, 2, 1).copy()
    rgb = v.rgb.transpose(0, 2, 1, 3).copy()
    emi = v.emi.transpose(0, 2, 1).copy()
    mat = v.mat.transpose(0, 2, 1).copy()
    hz, ly, wx = occ.shape
    out = VoxelVolume(wx, ly, hz)
    out.occ, out.rgb, out.emi, out.mat = occ, rgb, emi, mat
    ld = vol_to_loaded(out, "vehicle")
    p = ld["parts"][0]
    p["offset"] = [48.0 - p["w"] / 2.0, VEH_Y0, 0.0]
    ld["vcfg"] = {"w": p["w"], "l": p["l"], "h": p["h"]}
    return ld


# ============================================================
# 时间线
# ============================================================
REST = dict(a1=-15.0, a2=-10.0)          # 焊臂待机：直立收起（焊枪朝天）
WELD_A1, WELD_A2 = -15.0, 106.0          # 焊装基准：小臂横跨过来，焊枪尖落在车体近侧翼子板 (≈39.7, 22.2)


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


DOOR_MAX = 42
ROLL_DY = 54.0


def build_timeline():
    fr = []

    def add(n=1, **kw):
        for _ in range(n):
            d = dict(phase="idle", k=0.0, door=0, lift=0.0, zt=6, dy=0.0, zveh=-19.0, crane=0.0,
                     a1=REST["a1"], a2=REST["a2"], weld=0.0, vis=True)
            d.update(kw)
            fr.append(d)

    # 1) 待机 10：门关着、灯呼吸（车辆藏在坑里）
    add(10, phase="idle", k=0.0, door=0, zt=6, zveh=-19.0, crane=0.0, vis=False)
    # 2) 卷帘门开启 14
    for i in range(1, 15):
        k = i / 14.0
        add(1, phase="open", k=k, door=int(round(DOOR_MAX * ease(k))), zt=6, zveh=-19.0, crane=0.0, vis=False)
    # 3) 装配台载车升起 + 天车让位到门前 16
    for i in range(1, 17):
        u = i / 16.0
        zt = 6 + int(round(6 * ease(u)))
        zveh = zt + 1.0
        add(1, phase="lift", k=u, door=DOOR_MAX, lift=u, zt=zt, zveh=zveh, crane=16.0 * ease(u), vis=True)
    # 4) 双焊臂焊装 30
    for i in range(30):
        t = i / 29.0
        w = min(1.0, t / 0.12) * min(1.0, (1.0 - t) / 0.10)
        osc = math.sin(2 * math.pi * (t * 2.5))
        osc2 = math.sin(2 * math.pi * (t * 2.5) + 1.1)
        a1 = lerp(REST["a1"], WELD_A1, ease(w)) + 2.5 * osc * w
        a2 = lerp(REST["a2"], WELD_A2, ease(w)) + 9.0 * osc2 * w
        add(1, phase="weld", k=t, door=DOOR_MAX, lift=1.0, zt=12, zveh=13.0, crane=16.0, a1=a1, a2=a2, weld=w * (0.55 + 0.45 * abs(math.sin(2 * math.pi * t * 2.5))))
    # 5) 收臂 8
    for i in range(1, 9):
        k = i / 8.0
        add(1, phase="retract", k=k, door=DOOR_MAX, lift=1.0, zt=12, zveh=13.0, crane=16.0,
            a1=lerp(WELD_A1, REST["a1"], ease(k)), a2=lerp(WELD_A2, REST["a2"], ease(k)), weld=0.0)
    # 6) 车辆驶出厂门 30（装配台同步回落）
    NROLL = 30
    for i in range(1, NROLL + 1):
        k = i / NROLL
        dy = ROLL_DY * ease(k)
        zt = 12 - int(round(6 * ease(min(1.0, i / 8.0))))
        zveh = lerp(zt + 1.0, 5.0, max(0.0, min(1.0, dy / 12.0)))
        add(1, phase="rollout", k=k, door=DOOR_MAX, lift=0.0, zt=zt, dy=dy, zveh=zveh, crane=16.0, vis=True)
    # 7) 完成定格 16
    add(16, phase="done", k=1.0, door=DOOR_MAX, lift=0.0, zt=6, dy=ROLL_DY, zveh=5.0, crane=16.0, vis=True)
    # 进度（整体）
    n = len(fr)
    for i, f in enumerate(fr):
        f["prog"] = round(i / (n - 1), 4)
    return fr


PHASE_ZH = {"idle": "待机", "open": "卷帘门开启", "lift": "装配台升起", "weld": "焊装", "retract": "收臂",
            "rollout": "驶出厂门", "done": "下线完成"}
PHASE_C = {"idle": (110, 140, 160), "open": (255, 190, 90), "lift": (91, 224, 234), "weld": (255, 150, 70),
           "retract": (120, 170, 190), "rollout": (120, 240, 170), "done": (255, 120, 190)}


# ============================================================
# 渲染
# ============================================================
def glow_overlay(buf, mapper, st, fi):
    ah, aw = buf.shape[:2]
    yy, xx = np.mgrid[0:ah, 0:aw].astype(np.float32)
    glow = np.zeros((ah, aw, 3), dtype=np.float32)
    rng = np.random.default_rng(7700 + fi)
    any_g = False

    def blob(wx, wy, wz, core_s, halo_s, col_core, col_halo, k=1.0):
        nonlocal any_g
        cx, cy = mapper((wx - RIG_CENTER[0], wy - RIG_CENTER[1], wz))
        r2 = (xx - cx) ** 2 + (yy - cy) ** 2
        glow[...] += (np.exp(-r2 / (2 * core_s ** 2))[..., None] * np.array(col_core, np.float32) +
                      np.exp(-r2 / (2 * halo_s ** 2))[..., None] * np.array(col_halo, np.float32)) * k
        any_g = True
        return cx, cy

    # 焊装：焊枪尖端炽亮 + 火花飞溅
    if st.get("weld", 0.0) > 0.03:
        k = st["weld"]
        for side in (-1,):          # 远侧（+x）焊臂被车体与右门垛遮挡，不叠辉光
            p0, p1, p2, p3 = arm_pose(side, st["a1"], st["a2"])
            cx, cy = blob(p3[0], p3[1], p3[2], 4.5, 24.0, (255, 252, 235), (255, 150, 56), k)
            for _ in range(11):
                ang = rng.uniform(0, 2 * math.pi)
                dist = rng.uniform(5, 26) * (0.4 + rng.uniform(0, 1))
                sxp, syp = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.72 - rng.uniform(0, 12)
                rr = (xx - sxp) ** 2 + (yy - syp) ** 2
                glow += np.exp(-rr / (2 * 1.5 ** 2))[..., None] * np.array([255, 210, 130], np.float32) * (rng.uniform(0.45, 1.0) * k)
    # 驶出：车头两盏青色前灯
    if st["phase"] in ("rollout",):
        k = min(1.0, st["k"] * 3.0)
        zf = st["zveh"] + 9.0
        for ox in (-5.0, 5.0):
            blob(VEH_X0 + 0.5 * VEH_WIDTH + ox, VEH_Y0 + st["dy"] + VEH_LEN - 1.5, zf, 3.2, 14.0, (190, 240, 255), (90, 190, 240), 0.85 * k)
    if not any_g:
        return
    solid = buf[..., 3] > 0
    add = np.clip(glow, 0, 255).astype(np.uint8)
    out = buf[..., :3].astype(np.float32) + add.astype(np.float32) * (1.0 - 0.15 * solid[..., None].astype(np.float32))
    buf[..., :3] = np.clip(out, 0, 255).astype(np.uint8)


VEH_WIDTH, VEH_LEN = 18.0, 40.0


class VfRenderer:
    def __init__(self):
        self.static = load_static()
        self.apron = vol_to_loaded(make_apron(), "apron")
        self.veh = load_vehicle()
        vc = self.veh["vcfg"]
        VEH_W, VEH_L = vc["w"], vc["l"]
        self.veh["parts"][0]["offset"][0] = 48.0 - VEH_W / 2.0
        # 画幅：静态 + 引道 + 车辆终点
        full = load_rig(RIG)
        items = [{"loaded": full}, {"loaded": self.apron, "pos": (0, 0, 0)},
                 {"loaded": self.veh, "pos": (0.0, ROLL_DY, 5.0)}]
        mnx, mxx, mny, mxy = camera_extent(items, YAW, PITCH)
        self.fit = (mnx - 2.0, mxx + 2.0, mny - 2.0, mxy + 2.0)
        self.S = 1080.0 / (mxx - mnx + 4.0)
        self.frame_wh = None

    def render(self, st, fi=0):
        items = [{"loaded": self.static, "pos": (0, 0, 0)},
                 {"loaded": self.apron, "pos": (0, 0, 0)},
                 {"loaded": crane_at(st["crane"]), "pos": (0, 0, 0)}]
        dv = make_door_vol(st["door"])
        if dv is not None:
            items.append({"loaded": vol_to_loaded(dv, "door"), "pos": (0, 0, 0)})
        items.append({"loaded": pad_at(st["zt"]), "pos": (0, 0, 0)})
        if st["vis"]:
            items.append({"loaded": self.veh, "pos": (0.0, st["dy"], st["zveh"])})
        items.append({"loaded": arm_vol(-1, st["a1"], st["a2"]), "pos": (0, 0, 0)})
        items.append({"loaded": arm_vol(1, st["a1"], st["a2"]), "pos": (0, 0, 0)})
        emi_gain = 1.0 + 0.08 * math.sin(fi * 0.45) + 0.35 * st.get("weld", 0.0)
        buf, mapper = render_scene(items, YAW, PITCH, self.S, pad=20, fit=self.fit, emi_gain=emi_gain)
        glow_overlay(buf, mapper, st, fi)
        return buf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default=None)
    ap.add_argument("--frames", default=None)
    ap.add_argument("--only", default=None)
    ap.add_argument("--meta-only", action="store_true")
    args = ap.parse_args()
    R = VfRenderer()
    frames = build_timeline()
    print("frames", len(frames), "S", round(R.S, 3), "fit", [round(v, 1) for v in R.fit])
    meta = [dict(i=i, **st) for i, st in enumerate(frames)]
    if args.test:
        d = Path(args.test); d.mkdir(parents=True, exist_ok=True)
        idx = {}
        for i, f in enumerate(frames):
            idx.setdefault(f["phase"], []).append(i)
        picks = {"idle": idx["idle"][2], "open": idx["open"][7], "lift": idx["lift"][9],
                 "weld": idx["weld"][14], "rollout": idx["rollout"][16], "done": idx["done"][6]}
        for nm, fi in picks.items():
            t = time.time()
            buf = R.render(frames[fi], fi)
            R.frame_wh = (buf.shape[1], buf.shape[0])
            Image.fromarray(buf, "RGBA").save(d / f"test_{nm}.png")
            print("test", nm, fi, buf.shape, round(time.time() - t, 2), "s", flush=True)
        return
    if args.frames:
        d = Path(args.frames); d.mkdir(parents=True, exist_ok=True)
        only = None
        if args.only:
            o = args.only
            only = set()
            for part in o.split(","):
                if ".." in part:
                    a, b = part.split(".."); only.update(range(int(a), int(b) + 1))
                else:
                    only.add(int(part))
        if args.meta_only:
            buf = R.render(frames[0], 0)
            (d / "frames_meta.json").write_text(json.dumps({
                "fps": FPS, "n": len(frames), "fw": buf.shape[1], "fh": buf.shape[0],
                "phase_zh": PHASE_ZH, "phase_c": PHASE_C, "frames": meta}, ensure_ascii=False), encoding="utf-8")
            print("meta-only", buf.shape)
            return
        t0 = time.time()
        for fi, st in enumerate(frames):
            if only is not None and fi not in only:
                continue
            buf = R.render(st, fi)
            Image.fromarray(buf, "RGBA").save(d / f"f_{fi:03d}.png")
            if fi % 10 == 0:
                print(f"frame {fi}/{len(frames)}  {time.time() - t0:.1f}s", flush=True)
        if only is None:
            (d / "frames_meta.json").write_text(json.dumps({
                "fps": FPS, "n": len(frames), "fw": buf.shape[1], "fh": buf.shape[0],
                "phase_zh": PHASE_ZH, "phase_c": PHASE_C, "frames": meta}, ensure_ascii=False), encoding="utf-8")
        print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()