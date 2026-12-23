#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // SMOOTH v2 — 「稍微平滑」共享管线（聚变 v2 + 12 类建筑 v2 共用）

设计目标（对应用户「将这两种发电站的画风改为稍微平滑的，其它建筑全部仿这个风格」）：
  1) 去抖动 / 去噪：体素模型按“区域 + 高度”重新配色（干净色带），不再使用 (x+y)%2 棋盘抖动、
     随机杂色、abs(sin) 碎点冰纹；大面变成 3–4 级连续色带。几何（体素集合 / 损坏变形 / 轮廓）原样不动。
  2) 柔化边缘（1px 级轻 AA）：先把几何按整数倍超采样光栅化（ss=4 轻 / ss=6 中），再用
     「预乘 alpha 的精确盒式下采样」缩回 atlas 分辨率（2×logical）。斜边出现 1 atlas px 的半透明过渡，
     但水平/竖直/整数对齐的像素细节（3×5 点阵字、窗框、1px 线）仍保持硬边清晰 —— 不糊、不做全图模糊。
  3) 阴影 / 高光连续：接触阴影改为解析式径向衰减（椭圆 / 菱形 smoothstep 梯度，无分层硬边）；
     冰蓝发光从「2×2 硬亮点」改为连续渐变光晕（screen 叠加的径向衰减 bloom）。
  4) 明度校准：金属调色板整体压暗一档（不再是近白 #eef5fb 大片过曝），三面明暗略收（顶 / SW / SE）。
  5) 建筑与聚变共用同一套：同一超采样倍数、同一下采样器、同一解析阴影公式、同一径向光晕叠加。

不修改任何 v1 文件：本模块只新建函数；v1 生成器（gen_building_atlas.py / gen_fusion_atlas.py）只被 import。
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import gen_building_atlas as GB  # noqa: E402  (v1 生成器，只读复用)
import gen_fusion_atlas as GF    # noqa: E402

SMOOTH_VERSION = "2.0.0"

# ----------------------------------------------------------------------------
# 平滑档位（「轻」/「中」两档候选，盲评选定后统一应用）
#   ss   : 相对逻辑 1× 的超采样倍数（ss=4 → hi 2×atlas，2×2 盒式下采样；ss=6 → hi 3×atlas，3×3 盒式下采样）
#   face : 体素三面明暗（顶 / SW / SE）；v1 = (1.13, 0.84, 0.60)，v2 收窄对比度
#   glow : em（发光体素顶面 bloom）/ flow（环顶能量流 bloom）的 (半径 px, 强度)
#   shadow: (中心 alpha, 内平台比例 inner, 衰减 gamma)
# ----------------------------------------------------------------------------
LEVELS = {
    "light": dict(
        ss=4, face=(1.11, 0.85, 0.62),
        glow_em=(5.0, 0.26), glow_flow=(3.2, 0.50), glow_fire=(8.0, 0.18),
        shadow=(132, 0.56, 1.30),
        rib_thr=0.93,
    ),
    "medium": dict(
        ss=6, face=(1.09, 0.86, 0.655),
        glow_em=(6.0, 0.34), glow_flow=(3.8, 0.60), glow_fire=(9.0, 0.24),
        shadow=(124, 0.52, 1.45),
        rib_thr=0.90,
    ),
}
DEFAULT_LEVEL = "light"   # 盲评（s_000o5BaKUeX）选定 A 档 = light：保留更清晰的体素台阶与轻度 AA，符合「稍微平滑」


# ----------------------------------------------------------------------------
# v2 金属调色板（比 v1 压暗一档、偏冷灰蓝；发光 / 火焰 / 报警色保持源色）
# ----------------------------------------------------------------------------
PAL2 = {
    "silver": "#a7b9cc", "silverL": "#c4d3e2", "silverD": "#7f95ab",
    "steel": "#465c6e", "steelD": "#2c3c4a", "ice": "#3fb3e6",
    "iceB": "#8ddcf8", "iceD": "#2a7ea8", "core": "#70d6f4", "white": "#e2eef7",
    "grid": "#5a7285",
    "dead": "#37434d", "deadD": "#232c34",
    "warnOn": "#ffc24a", "warnOff": "#7a4a12",
    "alarmOn": "#ff5a45", "alarmOff": "#7a1810",
    "f0": "#fff2c4", "f1": "#ffc24a", "f2": "#ff7a1a",
    "f3": "#f0330e", "f4": "#b01408", "f5": "#6e0c06",
}


def hex_rgb(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _shade(hexcol, f):
    r, g, b = hex_rgb(PAL2[hexcol] if hexcol in PAL2 else hexcol)
    c = lambda v: max(0, min(255, int(math.floor(v * f + 0.5))))
    return (c(r), c(g), c(b))


def face_table(level):
    top, sw, se = LEVELS[level]["face"]
    return {k: (_shade(k, top), _shade(k, sw), _shade(k, se)) for k in PAL2}


# ----------------------------------------------------------------------------
# 1) 预乘 alpha 的精确盒式下采样（factor = ss / SCALE，整数）
# ----------------------------------------------------------------------------
def premul_box_downsample(arr_rgba, f):
    """arr_rgba: (H,W,4) uint8 ndarray；f: 整数降采样倍数。返回 PIL RGBA Image (H/f, W/f)。
    在每个 f×f 块内对预乘颜色与 alpha 求算术平均，再反预乘 → 边缘得到正确的半透明过渡、内部纯色不被污染。"""
    assert arr_rgba.ndim == 3 and arr_rgba.shape[2] == 4
    H, W = arr_rgba.shape[:2]
    assert H % f == 0 and W % f == 0, (H, W, f)
    a = arr_rgba.astype(np.float64) / 255.0
    al = a[..., 3:4]
    pm = a[..., :3] * al

    def blk(x):
        return x.reshape(H // f, f, W // f, f, x.shape[2]).mean(axis=(1, 3))

    pm_b, al_b = blk(pm), blk(al)
    rgb = np.where(al_b > 1e-6, pm_b / np.maximum(al_b, 1e-6), 0.0)
    out = np.concatenate([rgb, al_b], axis=-1)
    out8 = np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)
    return Image.fromarray(out8, "RGBA")


# ----------------------------------------------------------------------------
# 2) 解析式径向衰减接触阴影
# ----------------------------------------------------------------------------
def make_ellipse_shadow(W, H, ax, ay, hw, hh, alpha_max=124, inner=0.52, gamma=1.45, color=(5, 10, 12)):
    """椭圆版（聚变电站）：smoothstep 式径向衰减，无分层硬边；椭圆外缘 = footprint，不溢出。"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - ax) / float(hw)) ** 2 + ((yy - ay) / float(hh)) ** 2)
    s = np.clip((1.0 - r) / max(1e-6, 1.0 - inner), 0.0, 1.0)
    a = alpha_max * (s ** gamma)
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = color
    out[..., 3] = a
    return Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8), "RGBA")


def make_diamond_shadow(W, H, ax, ay, hw, hh, alpha_max=122, inner=0.52, gamma=1.4, color=(5, 10, 12)):
    """菱形版（建筑，与底菱形 footprint 对齐）：L1 距离 = |dx|/hw + |dy|/hh 的径向衰减梯度。"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.abs(xx - ax) / float(hw) + np.abs(yy - ay) / float(hh)
    s = np.clip((1.0 - r) / max(1e-6, 1.0 - inner), 0.0, 1.0)
    a = alpha_max * (s ** gamma)
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = color
    out[..., 3] = a
    return Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8), "RGBA")


# ----------------------------------------------------------------------------
# 3) 连续渐变光晕（screen 叠加，径向 (1-d)^2 衰减）
# ----------------------------------------------------------------------------
def apply_glows(img, glows, mask_alpha_thr=0.30):
    """img: PIL RGBA（atlas 分辨率）。glows: [(cx, cy, r, (R,G,B) 0..1, strength)]。
    只在已有像素上叠加（不改 alpha、不向透明区扩散成“光斑外溢”），用 screen 混合累加：T *= (1 - c*w)。"""
    if not glows:
        return img
    arr = np.asarray(img).astype(np.float32) / 255.0
    H, W = arr.shape[:2]
    rgb = arr[..., :3]
    al = arr[..., 3:4]
    T = np.ones((H, W, 3), np.float32)
    for (cx, cy, r, col, strength) in glows:
        x0, x1 = max(0, int(math.floor(cx - r))), min(W, int(math.ceil(cx + r)) + 1)
        y0, y1 = max(0, int(math.floor(cy - r))), min(H, int(math.ceil(cy + r)) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / float(r)
        w = np.clip(1.0 - d, 0.0, 1.0) ** 2 * strength
        for k in range(3):
            T[y0:y1, x0:x1, k] *= (1.0 - col[k] * w)
    lit = 1.0 - (1.0 - rgb) * T
    if mask_alpha_thr and mask_alpha_thr > 0:
        m = np.clip((al - mask_alpha_thr) / max(1e-6, 1.0 - mask_alpha_thr), 0.0, 1.0)
        lit = rgb * (1.0 - m) + lit * m
    out = np.concatenate([np.clip(lit, 0.0, 1.0), al], axis=-1)
    return Image.fromarray(np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8), "RGBA")


# ----------------------------------------------------------------------------
# 4) 聚变体素模型：干净配色（几何 / deform / 火焰完全沿用 v1）
# ----------------------------------------------------------------------------
RING_BANDS = {2: "steelD", 3: "steel", 4: "silverD", 5: "silver", 6: "silver", 7: "silverL"}
RIB_BANDS = {3: "iceD", 4: "ice", 5: "ice", 6: "iceB"}
COOLER_BANDS = {1: "steelD", 2: "steel", 3: "silverD", 4: "silver", 5: "silverL", 6: "ice"}


def _core_grad(z):
    if z <= 4:
        return "iceD"
    if z <= 7:
        return "ice"
    if z <= 9:
        return "iceB"
    return "core"


def _tower_band(z, top):
    if z >= top - 1:
        return "ice"
    if z <= 2:
        return "steelD"
    if z <= 7:
        return "steel"
    if z <= 13:
        return "silverD"
    if z <= 17:
        return "silver"
    return "silverL"


def fill_base_floor(model):
    """把源模型里 (x+y)%2 隔行镂空的「格栅地板」补齐为实体地板（只补 z=0、半径内的缺失体素；轮廓/外径不变）。
    原因：v1 的基座棋盘观感一半来自镂空体素露出的透明缝（即使改色也仍是格纹）；补平后大面才能成为干净连贯的色带。
    补入的体素沿用 kind="base"、原始 hash_dr 与角度，损坏变形（块级破洞）对它们一视同仁。"""
    R = 16.0 if model["kind"] == "ring" else 24.0
    G, CX, CY = model["GRID"], model["CX"], model["CY"]
    have = {(v.x, v.y) for v in model["vox"] if v.z == 0}
    k = 0
    for y in range(G):
        for x in range(G):
            if (x, y) in have or math.hypot(x - CX, y - CY) > R:
                continue
            ang = (math.atan2(y - CY, x - CX) + math.pi) / (2 * math.pi)
            model["vox"].append(GF.Vox(x, y, 0, "silverD", False, GF.hash_dr(x, y, 0), ang, "base", -1, 40000 + k))
            k += 1
    return k


def clean_model_inplace(model, rib_thr=0.90):
    """把 v1 体素模型里的棋盘抖动 / 杂色 / 碎点冰纹替换为干净分区色带（只改 v.color / v.em，不动几何）。"""
    kind = model["kind"]
    CX, CY = model["CX"], model["CY"]
    TOP = GF.TITAN_TOP
    for v in model["vox"]:
        d = math.sqrt((v.x - CX) ** 2 + (v.y - CY) ** 2)
        a = math.atan2(v.y - CY, v.x - CX)
        em = False
        if v.kind == "base":
            if v.z != 0:
                c = "steel"                       # z=1 内平台圆盘
            elif kind == "ring":
                if d > 15.72:
                    c = "steel"
                elif 9.9 < d <= 11.7:
                    c = "steel"                   # 环内地面沉降槽带
                else:
                    c = "silverD"
            else:  # titan
                if d > 23.4:
                    c = "steel"
                elif 17.6 < d <= 19.6:
                    c = "silver"                  # 反应环外一圈浅色台面（连续光圈感）
                elif 10.6 < d <= 12.3:
                    c = "steel"                   # 内环地面沉降槽带
                else:
                    c = "silverD"
        elif v.kind == "ring":
            c = RING_BANDS[v.z]
            rib = abs(math.sin(a * 6.0)) > rib_thr and 3 <= v.z <= 6
            if rib:
                c = RIB_BANDS[v.z]
                em = True
            # 外/内缘不再单独变暗（v1 的 d<IN+0.9 边缘带 → 去掉，改由 z 色带表达）
        elif v.kind == "core":
            c = _core_grad(v.z)
            em = True
        elif v.kind == "cooler":
            c = COOLER_BANDS.get(v.z, "silver")
            em = (v.z == 6)
        elif v.kind == "tower":
            c = _tower_band(v.z, TOP)
            em = (v.z >= TOP - 1)
        else:
            c = v.color
        v.color = c
        v.em = bool(em)
        v.colorNow = c
    return model


def collect_glow_points(model, dmg, alive, cam_dir):
    """v2 连续光晕源：返回 [(sx, sy, kind, colorkey)]，kind ∈ {'em','flow'}。
    位置沿用 v1 build_glow_points 的确定性投影（发光体素顶面暴露点 + 环顶能量流），但不再画 2×2 方块。"""
    pts = []
    HW, HH, ZH = model["HW"], model["HH"], model["ZH"]
    G, CX, CY = model["GRID"], model["CX"], model["CY"]
    ax, ay = model["ax"], model["ay"]
    rx0, ry0 = GF.rot_xy(CX, CY, cam_dir, G)
    occ = {(v.wx, v.wy, v.wz) for v in alive}
    for v in alive:
        if not v.em or v.colorNow != v.color:
            continue
        if (v.wx, v.wy, v.wz + 1) in occ:
            continue
        rx, ry = GF.rot_xy(v.wx, v.wy, cam_dir, G)
        px = ((rx - ry) - (rx0 - ry0)) * HW + ax
        py = ((rx + ry) - (rx0 + ry0)) * HH - v.wz * ZH + ay
        ck = "core" if v.color in ("core", "iceB") else "iceB"
        pts.append((px, py - ZH - HH * 0.6, "em", ck))
    if dmg < 3:
        n = model["flow_n"]
        R = model["flow_R"]
        active = n if dmg == 0 else (14 if dmg == 1 else 9) if model["flow_n"] == 18 else (n if dmg == 0 else (18 if dmg == 1 else 11))
        for i in range(active):
            ang = (i / n)
            segs = model["gaps"][dmg]
            if segs:
                nseg = model["gap_n"]
                if math.floor(ang * nseg) in segs:
                    continue
            if model["kind"] == "ring" and dmg == 1 and abs(ang * 16.0 - GF.RING_L1_NOTCH) < GF.RING_L1_NOTCH_HALF + 0.12:
                continue
            a = ang * math.pi * 2
            rxx, ryy = GF.rot_xy_f(CX + math.cos(a) * R, CY + math.sin(a) * R, cam_dir, G)
            px = ((rxx - ryy) - (rx0 - ry0)) * HW + ax
            py = ((rxx + ryy) - (rx0 + ry0)) * HH - 7 * ZH + ay
            ck = "core" if dmg == 0 else ("warnOn" if dmg == 1 else "f2")
            pts.append((px, py - ZH, "flow", ck))
    return pts


def _draw_voxel_hi(d, px, py, col, HW, HH, ZH, ss, face):
    """超采样立方体（三面：顶 / 左下 SW / 右下 SE）。px/py/HW/HH/ZH 为 atlas 坐标，内部 ×ss。"""
    top = py - ZH
    cT, cL, cR = face[col]
    S = ss
    x = px * S
    t = top * S
    hw, hh, zh = HW * S, HH * S, ZH * S
    w = S  # 轮廓加粗与 v1 的 1px outline 等价（避免相邻体素在 hi 分辨率下露缝）
    d.polygon([(x, t - hh), (x + hw, t), (x, t + hh), (x - hw, t)], fill=cT, outline=cT, width=w)
    d.polygon([(x - hw, t), (x, t + hh), (x, t + hh + zh), (x - hw, t + zh)], fill=cL, outline=cL, width=w)
    d.polygon([(x, t + hh), (x + hw, t), (x + hw, t + zh), (x, t + hh + zh)], fill=cR, outline=cR, width=w)


def render_fusion_state_v2(model, dmg, cam_dir, level=DEFAULT_LEVEL):
    """渲染聚变单个状态（atlas 分辨率 RGBA，尺寸 = v1 同模型 W×H，anchor 不变）。"""
    lv = LEVELS[level]
    ss = lv["ss"]
    face = face_table(level)
    W, H, ax, ay = model["W"], model["H"], model["ax"], model["ay"]
    HW, HH, ZH = model["HW"], model["HH"], model["ZH"]
    G, CX, CY = model["GRID"], model["CX"], model["CY"]
    rx0, ry0 = GF.rot_xy(CX, CY, cam_dir, G)
    alive, alarm = GF.make_state(model, dmg, cam_dir)
    color_alarm = "alarmOn" if dmg == 3 else "warnOn"

    layer = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    items = []

    def add_item(x, y, z, col, di, wx=None, wy=None, wz=None):
        rx, ry = GF.rot_xy(x if wx is None else wx, y if wy is None else wy, cam_dir, G)
        zz = z if wz is None else wz
        px = ((rx - ry) - (rx0 - ry0)) * HW + ax
        py = ((rx + ry) - (rx0 + ry0)) * HH - zz * ZH + ay
        items.append(((rx + ry) * 100 + zz, di, px, py, col))

    for v in alive:
        col = color_alarm if id(v) in alarm else v.colorNow
        add_item(v.x, v.y, v.z, col, v.di, wx=v.wx, wy=v.wy, wz=v.wz)
    for (gx, gy, gz, ck, di) in model["flames"][dmg]:
        add_item(gx, gy, gz, ck, di)
    items.sort(key=lambda t: (t[0], t[1]))
    for (_, _, px, py, col) in items:
        _draw_voxel_hi(d, px, py, col, HW, HH, ZH, ss, face)

    arr_hi = np.asarray(layer)
    f = ss  # 画布已是 atlas 分辨率 × ss → 直接降 ss 倍回到 atlas 分辨率
    model_img = premul_box_downsample(arr_hi, f)

    # 损坏态零星余烬（沿用 v1 的确定性位置/配色；改为超采样小方点 + 柔光 → 不再碎）
    ember_pts = []
    if dmg >= 2:
        em_layer = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
        ed = ImageDraw.Draw(em_layer)
        for si, (sx, sy, sz, w, spread) in enumerate(model["fire_sources"][dmg]):
            for k in range(6 if dmg == 3 else 2):
                h1 = GF.hash_dr(si * 31 + k, 41, 3)
                h2 = GF.hash_dr(si * 31 + k, 5, 47)
                h3 = GF.hash_dr(si * 31 + k, 17, 23)
                gx = sx + GF.js_round((h1 - 0.5) * (spread + 1.5))
                gy = sy + GF.js_round((h2 - 0.5) * (spread + 1.5))
                gz = sz + 3 + GF.js_round(h3 * (5 if dmg == 3 else 2))
                rx, ry = GF.rot_xy(gx, gy, cam_dir, G)
                px = ((rx - ry) - (rx0 - ry0)) * HW + ax + (h1 - 0.5) * 3
                py = ((rx + ry) - (rx0 + ry0)) * HH - gz * ZH + ay
                ck = ("f0", "f1", "f2")[k % 3]
                col = hex_rgb(PAL2[ck])
                x0, y0 = px * ss, py * ss
                ed.rectangle([x0, y0, x0 + 2 * ss - 1, y0 + 2 * ss - 1], fill=(col[0], col[1], col[2], 230))
                ember_pts.append((px + 1, py + 1, col))
        em_img = premul_box_downsample(np.asarray(em_layer), f)
    else:
        em_img = None

    # 接触阴影（解析径向衰减椭圆）+ 合成
    s_alpha, s_inner, s_gamma = lv["shadow"]
    sh = make_ellipse_shadow(W, H, ax, ay, (model["max_du"] + 1.0) * HW, (model["max_dv"] + 1.0) * HH,
                             alpha_max=s_alpha, inner=s_inner, gamma=s_gamma)
    out = sh
    out.alpha_composite(model_img)
    if em_img is not None:
        out.alpha_composite(em_img)

    # 连续光晕
    glows = []
    for (px, py, kind, ck) in collect_glow_points(model, dmg, alive, cam_dir):
        if kind == "em":
            r, st = lv["glow_em"]
        else:
            r, st = lv["glow_flow"]
        glows.append((px, py, r, tuple(c / 255.0 for c in hex_rgb(PAL2[ck])), st))
    if dmg >= 2:
        r, st = lv["glow_fire"]
        for (sx, sy, sz, w, spread) in model["fire_sources"][dmg]:
            rx, ry = GF.rot_xy(sx, sy, cam_dir, G)
            px = ((rx - ry) - (rx0 - ry0)) * HW + ax
            py = ((rx + ry) - (rx0 + ry0)) * HH - sz * ZH + ay
            glows.append((px, py - ZH * 1.5, r, tuple(c / 255.0 for c in hex_rgb(PAL2["f1"])), st))
        for (ex, ey, col) in ember_pts:
            glows.append((ex, ey, 2.2, tuple(c / 255.0 for c in col), 0.55))
    out = apply_glows(out, glows)
    return out


# ----------------------------------------------------------------------------
# 5) 建筑：超采样 HiPainter（父类全部方法保持“逻辑 1× 坐标系”，仅绘制后端 ×ss）
# ----------------------------------------------------------------------------
class _ScaledDraw:
    """ImageDraw 代理：把所有坐标 / 线宽 / 半径乘以 s（逻辑 1× 坐标 → 超采样画布）。"""

    def __init__(self, draw, s):
        self._d = draw
        self.s = s

    def _xy(self, xy):
        s = self.s
        if len(xy) and isinstance(xy[0], (tuple, list)):
            return [(p[0] * s, p[1] * s) for p in xy]
        return [v * s for v in xy]

    def _w(self, w):
        if w is None:
            return 1
        return max(1, int(round(w * self.s)))

    def polygon(self, xy, fill=None, outline=None, width=1, **kw):
        return self._d.polygon(self._xy(xy), fill=fill, outline=outline, width=self._w(width), **kw)

    def line(self, xy, fill=None, width=1, **kw):
        return self._d.line(self._xy(xy), fill=fill, width=self._w(width), **kw)

    def rectangle(self, xy, fill=None, outline=None, width=1, **kw):
        return self._d.rectangle(self._xy(xy), fill=fill, outline=outline, width=self._w(width), **kw)

    def rounded_rectangle(self, xy, radius=0, fill=None, outline=None, width=1, **kw):
        return self._d.rounded_rectangle(self._xy(xy), radius=radius * self.s, fill=fill, outline=outline,
                                         width=self._w(width), **kw)

    def ellipse(self, xy, fill=None, outline=None, width=1, **kw):
        return self._d.ellipse(self._xy(xy), fill=fill, outline=outline, width=self._w(width), **kw)

    def arc(self, xy, start, end, fill=None, width=1, **kw):
        return self._d.arc(self._xy(xy), start, end, fill=fill, width=self._w(width), **kw)

    def pieslice(self, xy, start, end, fill=None, outline=None, width=1, **kw):
        return self._d.pieslice(self._xy(xy), start, end, fill=fill, outline=outline, width=self._w(width), **kw)

    def chord(self, xy, start, end, fill=None, outline=None, width=1, **kw):
        return self._d.chord(self._xy(xy), start, end, fill=fill, outline=outline, width=self._w(width), **kw)

    def point(self, xy, fill=None, **kw):
        return self._d.point(self._xy(xy), fill=fill, **kw)


class HiPainter(GB.Painter):
    """与 GB.Painter 完全同坐标系（逻辑 1×），但画布为 (W*ss, H*ss)，所有绘制经 _ScaledDraw 放大。
    另覆写：_shadow（平滑菱形渐变阴影）、layer/composite（超采样层）、smoke/glow/scorch（自带 ImageDraw 的方法）。"""

    def __init__(self, cols, rows, top_alloc, accent="blue", damaged=False, seed=1, ss=6, shadow=None):
        self.ss = ss
        self.cols, self.rows = cols, rows
        self.W = GB.LOGICAL_CELL_W * cols          # 逻辑坐标（与 v1 一致）
        self.H = 16 * rows + top_alloc + 6
        self.ax = self.W // 2
        self.ay = self.H - 16 * rows
        self.dmg = damaged
        self.accent = accent
        self.A = GB.ACCENTS[accent]
        self.seed = seed
        self.rng = __import__("random").Random(seed)
        self.img = Image.new("RGBA", (self.W * ss, self.H * ss), (0, 0, 0, 0))
        self.d = _ScaledDraw(ImageDraw.Draw(self.img), ss)
        self._shadow_cfg = shadow or LEVELS[DEFAULT_LEVEL]["shadow"]
        self._shadow()

    # ---- 平滑菱形接触阴影 ----
    def _shadow(self):
        a_max, inner, gamma = self._shadow_cfg
        hw, hh = 32 * self.cols, 16 * self.rows
        sh = make_diamond_shadow(self.W * self.ss, self.H * self.ss, self.ax * self.ss, self.ay * self.ss,
                                 hw * self.ss, hh * self.ss, alpha_max=a_max, inner=inner, gamma=gamma)
        self.img.alpha_composite(sh)

    def layer(self):
        return Image.new("RGBA", (self.W * self.ss, self.H * self.ss), (0, 0, 0, 0))

    def composite(self, layer):
        self.img.alpha_composite(layer)
        self.d = _ScaledDraw(ImageDraw.Draw(self.img), self.ss)

    # ---- 自带 ImageDraw 的三个方法：改用缩放代理 ----
    def glow(self, x, y, col, r=2, alpha=90):
        """径向渐变柔光（替代 v1 的硬边半透明圆）。"""
        s = self.ss
        rad = (r + 1) * s
        cx, cy = x * s, y * s
        W, H = self.img.size
        x0, x1 = max(0, int(cx - rad)), min(W, int(cx + rad) + 1)
        y0, y1 = max(0, int(cy - rad)), min(H, int(cy + rad) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / float(rad)
        w = np.clip(1.0 - d, 0.0, 1.0) ** 2 * float(alpha)
        c = GB.C(col)
        lay = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        lay[..., 0], lay[..., 1], lay[..., 2] = c[0], c[1], c[2]
        lay[..., 3] = w
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        layer.paste(Image.fromarray(np.clip(np.round(lay), 0, 255).astype(np.uint8), "RGBA"), (x0, y0))
        self.composite(layer)

    def smoke(self, x, y, h=26, n=5, r0=4, alpha=120, seed=0, wind=1.1):
        rng = __import__("random").Random(seed + 7)
        layer = self.layer()
        ld = _ScaledDraw(ImageDraw.Draw(layer), self.ss)
        for i in range(n):
            t = i / max(1, n - 1)
            rr = r0 * (0.55 + 0.9 * t)
            xx = x + wind * t * h * 0.25 + rng.uniform(-1.5, 1.5)
            yy = y - t * h
            xx = min(max(xx, rr + 1.5), self.W - rr - 1.5)
            yy = min(max(yy, rr + 1.5), self.H - rr - 1.5)
            col = GB.C(GB.SMOKE_D if t < 0.3 else (GB.SMOKE if t < 0.68 else GB.SMOKE_L))
            a = int(alpha * (1.0 - 0.55 * t))
            ld.ellipse([xx - rr, yy - rr, xx + rr, yy + rr], fill=(col[0], col[1], col[2], a))
        self.composite(layer)

    def scorch(self, pts, seed=0, alpha=165):
        layer = self.layer()
        ld = _ScaledDraw(ImageDraw.Draw(layer), self.ss)
        ld.polygon(pts, fill=(10, 9, 10, alpha))
        self.composite(layer)

    # ---- 收尾：裁剪顶端空白并返回超采样数组 ----
    def finish(self):
        arr = np.array(self.img)
        alpha = arr[..., 3] > 0
        rows = np.where(alpha.any(axis=1))[0]
        top = int(rows.min()) if len(rows) else 0
        arr = arr[top:, :, :]
        ay = self.ay * self.ss - top
        return arr, ay, top


def render_building_sprite(type_id, spec, state, accent, seed, level=DEFAULT_LEVEL):
    """渲染单个建筑精灵 → (PIL RGBA atlas 分辨率图, anchorY)。与 v1 render_sprite 同参同序，仅走平滑管线。"""
    lv = LEVELS[level]
    ss = lv["ss"]
    name, name_zh, category, draw, top_alloc, tags = spec[1:]
    cols = 2 if "2x2" in tags else 1
    rows = cols
    top_alloc = top_alloc + (52 if state == "intact" else 86)
    p = HiPainter(cols, rows, top_alloc, accent=accent, damaged=(state == "damaged"), seed=seed, ss=ss, shadow=lv["shadow"])
    draw(p)
    arr_hi, ay_hi, top_hi = p.finish()
    f = ss // GB.SCALE
    # 顶端裁剪量向下对齐到 f 的整数倍（在顶部补回至多 f-1 行透明像素），保证 H 可整除 f、anchor 为整数
    top_adj = (top_hi // f) * f
    pad_top = top_hi - top_adj
    if pad_top:
        arr_c = np.concatenate([np.zeros((pad_top, arr_hi.shape[1], 4), arr_hi.dtype), arr_hi], axis=0)
    else:
        arr_c = arr_hi
    img = premul_box_downsample(arr_c, f)
    ay_atlas = (ay_hi - pad_top) // f
    return img, int(ay_atlas)


if __name__ == "__main__":
    # 自检：渲染 ring intact / titan intact 到临时目录
    out = os.path.join(os.path.dirname(_HERE), "build", "smooth_v2", "_selftest")
    os.makedirs(out, exist_ok=True)
    for lvl in LEVELS:
        for kind in ("ring", "titan"):
            m = GF.make_model(kind, 0)
            GF.finalize_geometry(m)
            fill_base_floor(m)
            clean_model_inplace(m, rib_thr=LEVELS[lvl]["rib_thr"])
            img = render_fusion_state_v2(m, 0, 0, lvl)
            img.save(os.path.join(out, f"{kind}_{lvl}.png"))
            print("ok", kind, lvl, img.size)