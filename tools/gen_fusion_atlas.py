#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // FUSION v1 — 聚变电站体素模型 → 建筑图集精灵（离线导出）

输入（只读，原样归档于 source/）：
  source/fusion-reactor-ring.html   用户原创体素 聚变电站·环   （GRID=44, R=16, 环形核心 z2..7 + 核心柱）
  source/fusion-reactor-titan.html  用户原创体素 聚变电站·泰坦 （GRID=60, R=24, 环形核心 + 10 冷却组 + 4 超高超冷却塔）

做法：
  1. 逐行把两份 HTML 的 buildModel()/deformation()/inBlockHash/rotXY/project/drawVoxel 移植为 Python
     （保持体素集合、损坏变形（含倾斜旋转/断塔/缺口/破洞/熄灭核心）、哈希与 FACE 明暗公式完全一致）。
  2. 以 2:1 等距投影重新光栅化到我们的建筑图集契约：
       - size [1,1] → 底菱形 128×64 atlas px；size [2,2] → 256×128 atlas px
       - anchor = 底菱形中心 (W/2, H-32*rows)，ground center 对齐 anchor
       - 体素立方体沿用源比例 HW : HH : ZH = 1 : 1/2 : 1，按模型在 4 个损坏等级下的最大外廓自动求 HW
       - FACE 明暗 = 源公式 shade(1.13 / 0.84 / 0.60)：顶面最亮，SW 左下 0.84，SE 右下 0.60
       - 底菱形接触阴影沿用 building v1 三层同心菱形（α 72/96/122）
  3. 状态静态化：源里的动态粒子/火焰/能量流/报警闪烁改为确定性静态像素：
       - 完好态：发光体素顶点点亮 2×2 高光 + 环顶能量流光点（跳过缺口）
       - L1/L2/L3：报警体素改为常亮 warnOn/alarmOn；断口/塔顶/核心的确定性方块火焰（f0..f5）
  4. 导出：build/fusion_atlas.png + fusion_atlas.json（与 building_atlas.json 1.0.0 同契约）
     + fusion_atlas_labeled.png + fusion_preview_1x.png / fusion_preview_2x.png
  5. 同时导出 ply2d 兼容的切片条 + stack.json 到 build/ply2d/（可选加分项）。

运行：python3 tools/gen_fusion_atlas.py       （约数秒，确定性；无随机数/无时间依赖）
"""
import hashlib
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
ATLAS_PNG = os.path.join(BUILD, "fusion_atlas.png")
ATLAS_JSON = os.path.join(BUILD, "fusion_atlas.json")
LABELED_PNG = os.path.join(BUILD, "fusion_atlas_labeled.png")
PREVIEW_1X = os.path.join(BUILD, "fusion_preview_1x.png")
PREVIEW_2X = os.path.join(BUILD, "fusion_preview_2x.png")
PLY_DIR = os.path.join(BUILD, "ply2d")

VERSION = "1.0.0"
SCALE = 2
LOGICAL_CELL_W, LOGICAL_CELL_H = 64, 32
ATLAS_MAX_W = 1040              # 8 精灵：ring 4×128 一行 + titan 4×256 一行
PAD = 4
TOP_MARGIN = 4                  # 顶部留白（atlas px）
SIDE_MARGIN = 0.6               # 左右离画布边缘的安全距离（atlas px）

# ----------------------------------------------------------------------------
# 源调色板（与两份 HTML 的 PAL 完全一致）
# ----------------------------------------------------------------------------
PAL = {
    "silver": "#c9d6e2", "silverL": "#eef5fb", "silverD": "#93a9ba",
    "steel": "#4a6072", "steelD": "#2b3b49", "ice": "#4fc3f7",
    "iceB": "#a8ecff", "iceD": "#2a86b8", "core": "#7ce8ff", "white": "#f2f9ff",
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


def js_round(x):
    """JS Math.round：.5 向 +∞ 取整（区别于 Python 的银行家舍入）。"""
    return int(math.floor(x + 0.5))


def js_shade(hexcol, f):
    r, g, b = hex_rgb(PAL[hexcol] if hexcol in PAL else hexcol)
    c = lambda v: max(0, min(255, js_round(v * f)))
    return (c(r), c(g), c(b))


# FACE[k] = [顶面 1.13, 左下/SW 0.84, 右下/SE 0.60] —— 源 HTML 明暗公式
FACE = {k: (js_shade(k, 1.13), js_shade(k, 0.84), js_shade(k, 0.60)) for k in PAL}


# ----------------------------------------------------------------------------
# JS 数值语义（32 位位运算 / 浮点乘法 → >>>0）
# ----------------------------------------------------------------------------
def to_u32(v):
    return int(v) & 0xFFFFFFFF


def hash_init(x, y, z):
    """源 add(): let h=(x*374761393+y*668265263+z*2147483647)>>>0; h=(h^(h>>>13))*1274126177>>>0;"""
    h = to_u32(x * 374761393 + y * 668265263 + z * 2147483647)
    h = to_u32(h ^ (h >> 13))
    h = to_u32(int(float(h) * 1274126177.0))
    return h


def hash_dr(x, y, z):
    return hash_init(x, y, z) / 4294967296.0


def block_hash(bx, by):
    """源 blockHash(): (bx*73856093 ^ by*19349663 ^ 0x5f3a7c1d)>>>0; 再同款混合。"""
    h = to_u32(bx * 73856093) ^ to_u32(by * 19349663) ^ 0x5F3A7C1D
    h &= 0xFFFFFFFF
    h = to_u32(h ^ (h >> 13))
    h = to_u32(int(float(h) * 1274126177.0))
    return h / 4294967296.0


def dist(x, y, cx, cy):
    dx = x - cx
    dy = y - cy
    return math.sqrt(dx * dx + dy * dy)


def rot_xy(x, y, d, grid):
    if d == 0:
        return (x, y)
    if d == 1:
        return (grid - 1 - y, x)
    if d == 2:
        return (grid - 1 - x, grid - 1 - y)
    return (y, grid - 1 - x)


class Vox:
    __slots__ = ("x", "y", "z", "color", "em", "dr", "ang", "kind", "partId", "di",
                 "wx", "wy", "wz", "gone", "colorNow")

    def __init__(self, x, y, z, color, em, dr, ang, kind, partId, di):
        self.x, self.y, self.z, self.color = x, y, z, color
        self.em, self.dr, self.ang, self.kind, self.partId, self.di = em, dr, ang, kind, partId, di
        self.wx, self.wy, self.wz = x, y, z
        self.gone, self.colorNow = False, color

    def pos(self):
        # 源 bakeProjection(): wz = v.wz===undefined ? v.z : v.wz；wx/wy 默认使用 v.x/v.y
        return self.wx


# ----------------------------------------------------------------------------
# 模型 1：聚变电站·环（source/fusion-reactor-ring.html）
# ----------------------------------------------------------------------------
RING = dict(GRID=44, CX=22, CY=22, HW=4, HH=2, ZH=4, R_BASE=16.0)
RING_THRESH = [1.20, 0.86, 0.62, 0.36]
RING_HOLE_DENSITY = [0, 0.05, 0.14, 0.28]
RING_GAPS = [[], [], [2, 10], [2, 5, 10, 13]]
# 导出层 L1 可读化（审美评审 M2）：源 L1 只在基座外圈有块级破洞，基地视角下易被读成"完好"；
# 在不改源配色/剪影的前提下，L1 在环的前右段叠加 1 处窄缺口（宽 0.6 段，比 L2 的两整段缺口轻）+ 焦黑下沿壁板。
RING_L1_NOTCH = 6.5          # 段中心（ang*16），前右段
RING_L1_NOTCH_HALF = 0.30    # 半宽（段）


def build_ring():
    G = RING["GRID"]
    CX, CY = RING["CX"], RING["CY"]
    vox = []

    def add(x, y, z, color, em=False, kind="base", ang=0.0):
        if x < 0 or y < 0 or x >= G or y >= G:
            return
        vox.append(Vox(x, y, z, color, bool(em), hash_dr(x, y, z), float(ang), kind, -1, len(vox)))

    # 银白格栅基座 + 冷灰外圈
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 16:
                if d > 14.6:
                    a = math.atan2(y - CY, x - CX)
                    seg = math.floor((a + math.pi) / (math.pi / 16))
                    col = "silver" if (seg % 2 == 0) else "ice"
                    add(x, y, 0, col, False, "base", 0.0)
                elif (x + y) % 2 == 0:
                    add(x, y, 0, "iceD" if (x % 5 == 0) else "silverD", False, "base", 0.0)
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 6:
                add(x, y, 1, "steel", False, "base", 0.0)
    # 巨型环形核心
    IN, OUT = 12.9, 15.2
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if IN <= d <= OUT:
                a = math.atan2(y - CY, x - CX)
                ang = (a + math.pi) / (2 * math.pi)
                for z in range(2, 8):
                    col = "silver"
                    if z == 7:
                        col = "silverL"
                    elif z == 2:
                        col = "steelD"
                    elif d < IN + 0.9 or d > OUT - 0.9:
                        col = "silverD"
                    if abs(math.sin(a * 6)) > 0.98 and 3 <= z <= 6:
                        col = "ice"
                    add(x, y, z, col, col == "ice", "ring", ang)
    # 环内发光核心柱
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 3.2:
                h = js_round(3.2 * math.sqrt(1 - (d / 3.2) * (d / 3.2)))
                for z in range(2, 2 + h + 7 + 1):
                    col = "ice"
                    if z <= 4:
                        col = "iceD"
                    elif (x + y + z) % 4 == 0:
                        col = "iceB"
                    if z > 9:
                        col = "core" if (z % 2 == 0) else "iceB"
                    add(x, y, z, col, True, "core", 0.0)
    return vox


def deform_ring(v, dmg):
    """返回 (gone, color, wx, wy, wz)——与源 deformation() 一致。"""
    if dmg == 0:
        return False, v.color, v.x, v.y, v.z
    gone, col, wx, wy, wz = False, v.color, v.x, v.y, v.z
    if v.kind == "base":
        bx = math.floor(v.x / 4)
        by = math.floor(v.y / 4)
        bv = min(1.0, dist(bx * 4 + 2, by * 4 + 2, RING["CX"], RING["CY"]) / 16.0)
        if bv > RING_THRESH[dmg] and block_hash(bx, by) < RING_HOLE_DENSITY[dmg]:
            gone = True
    if v.kind == "ring":
        seg = math.floor(v.ang * 16)
        if seg in RING_GAPS[dmg]:
            gone = True
        if dmg == 1:
            a16 = v.ang * 16.0
            dn = abs(a16 - RING_L1_NOTCH)
            if dn < RING_L1_NOTCH_HALF and v.z >= 5:
                gone = True                                   # 缺口：削掉围栏上半层
            elif dn < RING_L1_NOTCH_HALF + 0.22 and 3 <= v.z <= 5:
                col = "steelD" if v.dr < 0.55 else "dead"     # 缺口下沿：焦黑/开裂壁板
    if v.kind == "core" and dmg == 3:
        col = "dead" if v.dr < 0.5 else "deadD"
    return gone, col, wx, wy, wz


def ring_alarm_targets():
    CX, CY = RING["CX"], RING["CY"]
    return [(CX - 14, CY, 7), (CX + 14, CY, 7), (CX, CY - 14, 7), (CX, CY + 14, 7), (CX, CY, 11)]


def ring_fire_sources(dmg):
    out = []
    if dmg < 2:
        return out
    CX, CY = RING["CX"], RING["CY"]
    for seg in RING_GAPS[dmg]:
        a = (seg + 0.5) / 16 * math.pi * 2
        out.append((js_round(CX + math.cos(a) * 14), js_round(CY + math.sin(a) * 14), 7, 1.0, 2.0))
    if dmg >= 3:
        out.append((CX, CY, 8, 1.4, 3.0))
    return out


# ----------------------------------------------------------------------------
# 模型 2：聚变电站·泰坦（source/fusion-reactor-titan.html）
# ----------------------------------------------------------------------------
TITAN = dict(GRID=60, CX=30, CY=30, HW=4, HH=2, ZH=4, R_BASE=24.0)
TITAN_THRESH = [1.20, 0.84, 0.60, 0.34]
TITAN_HOLE_DENSITY = [0, 0.05, 0.13, 0.26]
TITAN_GAPS = [[], [], [2, 11], [2, 5, 11, 14]]
TITAN_TOWER_DIR = [(0.7, 0.7), (-0.7, 0.7), (-0.7, -0.7), (0.7, -0.7)]
TITAN_TOWER_FATE = [
    ["ok", "ok", "chip1", "broken"],      # 塔0（前）：仅 L2 缺顶
    ["lean", "lean", "lean", "leanChip"], # 塔1（左，次要）：L1 起轻微倾斜(0.13 rad) → L2 0.24 → L3 0.36 倾斜残缺
    ["ok", "ok", "chip2", "stub"],        # 塔2（后，主塔）：仅 L2 起缺顶 → L3 只剩地基短柱
    ["ok", "chip1", "chip3", "broken"],   # 塔3（右，次要）：L1 轻微削顶 → L2 重削(chip3) → L3 拦腰断
]
# 导出层 L1 可读化（审美评审 M2）：源 L1 四塔全 "ok"，导出层让次要塔 1（左）轻倾 0.13 rad、次要塔 3（右）轻微削顶(chip1)，
# 主塔 2（后）与塔 0（前）保持完整；配合基座破洞/冷却单元削顶/报警灯，使 L0→L1 在基地视角下可直接分档，L1 仍明显轻于 L2。
TITAN_COOLER_WEAR = [0.12, 0.62, 0.30, 0.80, 0.18, 0.55, 0.40, 0.72, 0.25, 0.90]
TITAN_TOP = 21


def titan_tower_tops():
    CX, CY = TITAN["CX"], TITAN["CY"]
    out = []
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        out.append((js_round(CX + math.cos(a) * 23), js_round(CY + math.sin(a) * 23)))
    return out


def build_titan():
    G = TITAN["GRID"]
    CX, CY = TITAN["CX"], TITAN["CY"]
    vox = []

    def add(x, y, z, color, em=False, kind="base", partId=-1):
        if x < 0 or y < 0 or x >= G or y >= G:
            return
        ang = (math.atan2(y - CY, x - CX) + math.pi) / (2 * math.pi)
        vox.append(Vox(x, y, z, color, bool(em), hash_dr(x, y, z), ang, kind, partId, len(vox)))

    # 基地：银白格栅地板 + 冷灰外圈
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 24:
                if d > 22.4:
                    a = math.atan2(y - CY, x - CX)
                    seg = math.floor((a + math.pi) / (math.pi / 18))
                    col = "silver" if (seg % 2 == 0) else "ice"
                    add(x, y, 0, col, False, "base")
                elif (x + y) % 2 == 0:
                    add(x, y, 0, "iceD" if (x % 6 == 0) else "silverD", False, "base")
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 9:
                add(x, y, 1, "steel", False, "base")
    # 巨型环形核心
    RIN, ROUT = 13.2, 17.0
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if RIN <= d <= ROUT:
                a = math.atan2(y - CY, x - CX)
                ang = (a + math.pi) / (2 * math.pi)
                for z in range(2, 8):
                    col = "silver"
                    if z == 7:
                        col = "silverL"
                    elif z == 2:
                        col = "steelD"
                    elif d < RIN + 0.9 or d > ROUT - 0.9:
                        col = "silverD"
                    if abs(math.sin(a * 6)) > 0.985 and 3 <= z <= 6:
                        col = "ice"
                    add(x, y, z, col, col == "ice", "ring")
    # 环内发光核心柱
    for y in range(G):
        for x in range(G):
            d = dist(x, y, CX, CY)
            if d <= 4.5:
                h = js_round(4.5 * math.sqrt(1 - (d / 4.5) * (d / 4.5)))
                for z in range(2, 2 + h + 8 + 1):
                    col = "ice"
                    if z <= 4:
                        col = "iceD"
                    elif (x + y + z) % 4 == 0:
                        col = "iceB"
                    if z > 10:
                        col = "core" if (z % 2 == 0) else "iceB"
                    add(x, y, z, col, True, "core")
    # 一圈冷却装置：10 组
    N = 10
    for i in range(N):
        a = i * 2 * math.pi / N
        tx = js_round(CX + math.cos(a) * 21)
        ty = js_round(CY + math.sin(a) * 21)
        for y in range(G):
            for x in range(G):
                d = dist(x, y, tx, ty)
                if d <= 2.3:
                    for z in range(1, 7):
                        col = "silver"
                        if z == 6:
                            col = "ice"
                        elif d > 1.6 and z % 2 == 0:
                            col = "steel"
                        elif z <= 2:
                            col = "steelD"
                        add(x, y, z, col, z == 6, "cooler", i)
    # 四根超高冷却塔：双曲线
    tops = titan_tower_tops()
    TOP = TITAN_TOP
    for i, (tx, ty) in enumerate(tops):
        for y in range(G):
            for x in range(G):
                d = dist(x, y, tx, ty)
                for z in range(1, TOP + 1):
                    t = (z - 1) / (TOP - 1)
                    r = 3.6 - 1.6 * math.sin(math.pi * t) + 0.9 * t
                    if r - 1.5 <= d <= r:
                        col = "silver"
                        if z >= TOP - 1:
                            col = "ice"
                        elif z % 5 == 0:
                            col = "silverD"
                        elif d > r - 0.7:
                            col = "silverL"
                        add(x, y, z, col, z >= TOP - 1, "tower", i)
    return vox


def deform_titan(v, dmg, tower_tops):
    if dmg == 0:
        return False, v.color, v.x, v.y, v.z
    gone, col, wx, wy, wz = False, v.color, v.x, v.y, v.z
    CX, CY = TITAN["CX"], TITAN["CY"]
    # 基座：块级成片破洞
    if v.kind == "base":
        bx = math.floor(v.x / 4)
        by = math.floor(v.y / 4)
        bv = min(1.0, dist(bx * 4 + 2, by * 4 + 2, CX, CY) / 24.0)
        if bv > TITAN_THRESH[dmg] and block_hash(bx, by) < TITAN_HOLE_DENSITY[dmg]:
            gone = True
    # 冷却装置：按组易损阈值 + 组内逐体素扰动，削顶参差
    if v.kind == "cooler":
        pid = v.partId if v.partId >= 0 else 0
        wear = TITAN_COOLER_WEAR[pid] + (v.dr - 0.5) * 0.34
        hit = max(0.0, min(1.0, (dmg * 0.34 + 0.18 - wear) / 0.5))
        hn = (v.z - 1) / 5.0
        if hn > 1 - hit:
            gone = True
    # 环：整段缺口
    if v.kind == "ring":
        seg = math.floor(v.ang * 18)
        if seg in TITAN_GAPS[dmg]:
            gone = True
    # 核心：仅 L3 熄灭
    if v.kind == "core" and dmg == 3:
        col = "dead" if v.dr < 0.5 else "deadD"
    # 冷却塔：按命运表
    if v.kind == "tower":
        pid = v.partId if v.partId >= 0 else 0
        fate = TITAN_TOWER_FATE[pid][dmg]
        hn = (v.z - 1) / 20.0
        tx, ty = tower_tops[pid]
        dx0, dy0 = TITAN_TOWER_DIR[pid]
        ln = math.hypot(dx0, dy0) or 1.0
        dx, dy = dx0 / ln, dy0 / ln
        if fate in ("lean", "leanChip"):
            theta = 0.13 if dmg == 1 else (0.24 if dmg == 2 else 0.36)
            c, s = math.cos(theta), math.sin(theta)
            px, py, pz = v.x - tx, v.y - ty, v.z
            along = -dy * px + dx * py
            nx = px * c + dx * pz * s + (-dy) * along * (1 - c)
            ny = py * c + dy * pz * s + dx * along * (1 - c)
            nz = pz * c + (-dy * py - dx * px) * s
            wx = js_round(tx + nx)
            wy = js_round(ty + ny)
            wz = max(0, js_round(nz))
        ang = math.atan2(v.y - ty, v.x - tx)
        edge = 0.11 * math.sin(ang * 3 + pid * 1.7) + (v.dr - 0.5) * 0.16
        if fate == "chip1" and hn > 0.88 + edge and v.dr < 0.75:
            gone = True
        elif fate == "chip2" and hn > 0.74 + edge and v.dr < 0.85:
            gone = True
        elif fate == "chip3" and (hn > 0.55 + edge or (hn > 0.3 and v.dr < 0.45)):
            gone = True
        elif fate == "leanChip" and (hn > 0.60 + edge or (hn > 0.35 and v.dr < 0.5)):
            gone = True
        elif fate == "broken" and hn > 0.62 + edge:
            gone = True
        elif fate == "stub" and hn > 0.14 + edge * 0.6:
            gone = True
    return gone, col, wx, wy, wz


def titan_alarm_targets(tower_tops):
    CX, CY = TITAN["CX"], TITAN["CY"]
    out = [(x, y, 19) for x, y in tower_tops]
    out += [(CX - 16, CY, 7), (CX + 16, CY, 7), (CX, CY - 16, 7), (CX, CY + 16, 7)]
    return out


def titan_fire_sources(dmg, tower_tops):
    out = []
    if dmg < 2:
        return out
    CX, CY = TITAN["CX"], TITAN["CY"]
    for i in range(4):
        fate = TITAN_TOWER_FATE[i][dmg]
        if fate in ("ok", "chip1", "chip2"):
            continue
        tx, ty = tower_tops[i]
        z = 4 if fate == "stub" else (15 if fate == "chip3" else 13)
        out.append((tx, ty, z, 1.0, 2.2))
    for seg in TITAN_GAPS[dmg]:
        a = (seg + 0.5) / 18 * math.pi * 2
        out.append((js_round(CX + math.cos(a) * 15), js_round(CY + math.sin(a) * 15), 7, 0.8, 2.0))
    if dmg >= 3:
        out.append((CX, CY, 9, 1.4, 3.0))
    return out


# ----------------------------------------------------------------------------
# 损坏变形 + 报警锚点
# ----------------------------------------------------------------------------
def make_state(model, dmg, cam_dir):
    """返回 (alive vox 列表含 wx/wy/wz/colorNow/alarm, alarm_set_ids)。"""
    vox = model["vox"]
    alive = []
    for v in vox:
        gone, col, wx, wy, wz = model["deform"](v, dmg)
        v.gone, v.colorNow, v.wx, v.wy, v.wz = gone, col, wx, wy, wz
        if not gone:
            alive.append(v)
    # 报警灯：锚点到第一个仍存活的候选体素
    alarm = set()
    if dmg > 0:
        for (tx, ty, tz) in model["alarm_targets"]:
            cand = [v for v in vox if abs(v.x - tx) + abs(v.y - ty) <= 2 and abs(v.z - tz) <= 3]
            cand.sort(key=lambda v: abs(v.z - tz) + abs(v.x - tx) + abs(v.y - ty))
            for v in cand:
                if not v.gone:
                    alarm.add(id(v))
                    break
    return alive, alarm


# ----------------------------------------------------------------------------
# 确定性火焰 / 高光 / 能量流
# ----------------------------------------------------------------------------
def build_flames(model, dmg, fire_sources, seed):
    """静态方块火焰：返回 [(gx,gy,gz,colorKey,order)]，确定性（哈希驱动，无 RNG）。"""
    out = []
    if dmg < 2:
        return out
    n_per = 5 if dmg == 3 else 2
    max_h = 4 if dmg == 3 else 2
    for si, (sx, sy, sz, w, spread) in enumerate(fire_sources):
        for k in range(n_per):
            h1 = hash_dr(seed + si * 17 + k, 7, 11)
            h2 = hash_dr(seed + si * 17 + k, 13, 5)
            h3 = hash_dr(seed + si * 17 + k, 3, 19)
            h4 = hash_dr(seed + si * 17 + k, 23, 29)
            gx = int(sx + js_round((h1 - 0.5) * spread))
            gy = int(sy + js_round((h2 - 0.5) * spread))
            gz0 = int(sz + (1 if h3 > 0.72 else 0))
            hh = 2 + (1 if h4 > 0.45 else 0) + (1 if (max_h >= 4 and h4 > 0.8) else 0)
            if dmg == 3 and k == 0:
                hh = min(max_h + 1, hh + 1)
            for j in range(hh):
                t = j / max(1, hh - 1)
                if t < 0.30:
                    ck = "f3" if h3 < 0.5 else "f4"
                elif t < 0.62:
                    ck = "f2"
                elif t < 0.90:
                    ck = "f1"
                else:
                    ck = "f0"
                if j == hh - 1 and h1 < 0.3:
                    ck = "f5" if j > 0 else "f4"
                out.append((gx, gy, gz0 + j, ck, 50000 + si * 100 + k * 8 + j))
    return out


def build_glow_points(model, dmg, alive, cam_dir):
    """高光 2×2 像素（发光体素顶面暴露点）与环顶能量流光点（静态）。返回 [(sx,sy,color,size)]，单位 atlas px。"""
    pts = []
    HW, HH, ZH = model["HW"], model["HH"], model["ZH"]
    G, CX, CY = model["GRID"], model["CX"], model["CY"]
    ax, ay = model["ax"], model["ay"]
    rx0, ry0 = rot_xy(CX, CY, cam_dir, G)

    def proj(x, y, z):
        rx, ry = rot_xy(x, y, cam_dir, G)
        px = ((rx - ry) - (rx0 - ry0)) * HW + ax
        py = ((rx + ry) - (rx0 + ry0)) * HH - z * ZH + ay
        return px, py

    occ = {(v.wx, v.wy, v.wz) for v in alive}
    for v in alive:
        if not v.em or v.colorNow != v.color:
            continue
        if (v.wx, v.wy, v.wz + 1) in occ:
            continue
        px, py = proj(v.wx, v.wy, v.wz)
        pts.append((js_round(px), js_round(py) - ZH, PAL["core"] if v.color in ("core", "iceB") else PAL["iceB"], 2))
    # 环顶能量流（源 drawEnergyFlow(t=0) 的静态化；l>=3 熄灭）
    if dmg < 3:
        n = model["flow_n"]
        R = model["flow_R"]
        active = n if dmg == 0 else (14 if dmg == 1 else 9) if model["flow_n"] == 18 else (n if dmg == 0 else (18 if dmg == 1 else 11))
        for i in range(active):
            a = (i / n) * math.pi * 2
            ang = ((a % (2 * math.pi)) + 2 * math.pi) % (2 * math.pi) / (2 * math.pi)
            segs = model["gaps"][dmg]
            if segs:
                nseg = model["gap_n"]
                if math.floor(ang * nseg) in segs:
                    continue
            if model["kind"] == "ring" and dmg == 1 and abs(ang * 16.0 - RING_L1_NOTCH) < RING_L1_NOTCH_HALF + 0.12:
                continue   # L1 窄缺口上方不悬空光点
            wxw = CX + math.cos(a) * R
            wyw = CY + math.sin(a) * R
            rx = wxw
            ry = wyw
            rxx, ryy = rot_xy_f(rx, ry, cam_dir, G)
            px = ((rxx - ryy) - (rx0 - ry0)) * HW + ax
            py = ((rxx + ryy) - (rx0 + ry0)) * HH - 7 * ZH + ay
            ck = "core" if dmg == 0 else ("warnOn" if dmg == 1 else "f2")
            pts.append((js_round(px), js_round(py) - ZH, PAL[ck], 2))
    return pts


def rot_xy_f(x, y, d, grid):
    """rotXY 的浮点输入版本（能量流光点）。"""
    if d == 0:
        return (x, y)
    if d == 1:
        return (grid - 1 - y, x)
    if d == 2:
        return (grid - 1 - x, grid - 1 - y)
    return (y, grid - 1 - x)


# ----------------------------------------------------------------------------
# 光栅化
# ----------------------------------------------------------------------------
def draw_voxel(d, px, py, col, HW, HH, ZH):
    """与源 drawVoxel() 同构的三面立方体（顶面/左下 SW/右下 SE），无抗锯齿硬边像素。"""
    top = py - ZH
    cT, cL, cR = FACE[col]
    d.polygon([(px, top - HH), (px + HW, top), (px, top + HH), (px - HW, top)], fill=cT, outline=cT)
    d.polygon([(px - HW, top), (px, top + HH), (px, top + HH + ZH), (px - HW, top + ZH)], fill=cL, outline=cL)
    d.polygon([(px, top + HH), (px + HW, top), (px + HW, top + ZH), (px, top + HH + ZH)], fill=cR, outline=cR)


def add_shadow(img, ax, ay, cols, rows, hw=None, hh=None):
    """五层同心椭圆接触阴影（外淡内深，α 44/53/62/71/80）。
    聚变电站基座是圆形（等距投影为椭圆），阴影用贴合基座的 5 层同心椭圆（更平滑的渐淡边缘）而非菱形——
    菱形四角会在圆形基座外露出“黑三角”；椭圆外缘仍严格落在 footprint 底菱形（hw≤64·cols, hh≤32·rows）之内。"""
    max_hw, max_hh = 64 * cols, 32 * rows
    if hw is None:
        hw = max_hw
    if hh is None:
        hh = max_hh
    hw = min(hw, max_hw)
    hh = min(hh, max_hh)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for s, col in ((1.0, (6, 12, 10, 44)), (0.94, (5, 11, 9, 53)), (0.87, (4, 9, 8, 62)), (0.79, (4, 8, 7, 71)), (0.70, (3, 6, 6, 80))):
        d.ellipse([ax - hw * s, ay - hh * s, ax + hw * s, ay + hh * s], fill=col)
    img.alpha_composite(layer)


def render_state(model, dmg, cam_dir):
    """渲染单个状态，返回 PIL RGBA 图像 (W×H)。"""
    W, H, ax, ay = model["W"], model["H"], model["ax"], model["ay"]
    HW, HH, ZH = model["HW"], model["HH"], model["ZH"]
    G, CX, CY = model["GRID"], model["CX"], model["CY"]
    rx0, ry0 = rot_xy(CX, CY, cam_dir, G)
    alive, alarm = make_state(model, dmg, cam_dir)
    color_alarm = "alarmOn" if dmg == 3 else "warnOn"

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    add_shadow(img, ax, ay, model["cols"], model["rows"],
               hw=(model["max_du"] + 1.0) * HW, hh=(model["max_dv"] + 1.0) * HH)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    items = []  # (depth, di, px, py, color)

    def add_item(x, y, z, col, di, wx=None, wy=None, wz=None):
        rx, ry = rot_xy(x if wx is None else wx, y if wy is None else wy, cam_dir, G)
        zz = z if wz is None else wz
        px = ((rx - ry) - (rx0 - ry0)) * HW + ax
        py = ((rx + ry) - (rx0 + ry0)) * HH - zz * ZH + ay
        items.append(((rx + ry) * 100 + zz, di, px, py, col))

    for v in alive:
        col = color_alarm if id(v) in alarm else v.colorNow
        add_item(v.x, v.y, v.z, col, v.di, wx=v.wx, wy=v.wy, wz=v.wz)
    # 火焰（确定性静态方块）
    for (gx, gy, gz, ck, di) in model["flames"][dmg]:
        add_item(gx, gy, gz, ck, di)
    items.sort(key=lambda t: (t[0], t[1]))
    for (_, _, px, py, col) in items:
        draw_voxel(d, px, py, col, HW, HH, ZH)
    img.alpha_composite(layer)

    # 高光 / 能量流光点（2×2 亮像素）
    gp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gp)
    for (sx, sy, c, sz) in build_glow_points(model, dmg, alive, cam_dir):
        x, y = int(sx) - sz // 2, int(sy) - sz // 2
        col = hex_rgb(c)
        gd.rectangle([x, y, x + sz - 1, y + sz - 1], fill=(col[0], col[1], col[2], 235))
    img.alpha_composite(gp)

    # 损坏态：额外零星余烬（小亮点，增强“燃烧”观感；确定性）
    if dmg >= 2:
        em = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ed = ImageDraw.Draw(em)
        srcs = model["fire_sources"][dmg]
        for si, (sx, sy, sz, w, spread) in enumerate(srcs):
            for k in range(6 if dmg == 3 else 2):
                h1 = hash_dr(si * 31 + k, 41, 3)
                h2 = hash_dr(si * 31 + k, 5, 47)
                h3 = hash_dr(si * 31 + k, 17, 23)
                gx = sx + js_round((h1 - 0.5) * (spread + 1.5))
                gy = sy + js_round((h2 - 0.5) * (spread + 1.5))
                gz = sz + 3 + js_round(h3 * (5 if dmg == 3 else 2))
                rx, ry = rot_xy(gx, gy, cam_dir, G)
                px = ((rx - ry) - (rx0 - ry0)) * HW + ax + (h1 - 0.5) * 3
                py = ((rx + ry) - (rx0 + ry0)) * HH - gz * ZH + ay
                ck = ("f0", "f1", "f2")[k % 3]
                col = hex_rgb(PAL[ck])
                x, y = js_round(px), js_round(py)
                ed.rectangle([x, y, x + 1, y + 1], fill=(col[0], col[1], col[2], 230))
        img.alpha_composite(em)
    return img


# ----------------------------------------------------------------------------
# 类型定义 / 尺寸求解
# ----------------------------------------------------------------------------
def make_model(kind, cam_dir=0):
    if kind == "ring":
        vox = build_ring()
        tops = None
        m = dict(
            kind="ring", vox=vox, GRID=RING["GRID"], CX=RING["CX"], CY=RING["CY"],
            cols=1, rows=1, HW_src=RING["HW"], HH_src=RING["HH"], ZH_src=RING["ZH"],
            deform=deform_ring, alarm_targets=ring_alarm_targets(),
            gaps=RING_GAPS, gap_n=16, flow_n=18, flow_R=14.0,
            fire_sources={d: ring_fire_sources(d) for d in range(4)},
            names=dict(intact="L0", damaged_l1="L1", damaged_l2="L2", damaged="L3"),
            state_dmg={"intact": 0, "damaged_l1": 1, "damaged_l2": 2, "damaged": 3},
            name="Fusion Ring Reactor", nameZh="聚变电站·环",
            sheet="fusion_ring", tags=["1x1", "fusion", "reactor", "power"],
            src_file="source/fusion-reactor-ring.html",
            src_title="聚变电站 · 运行态与结构损坏演示（ring, GRID=44, R=16）",
        )
    else:
        vox = build_titan()
        tops = titan_tower_tops()
        m = dict(
            kind="titan", vox=vox, GRID=TITAN["GRID"], CX=TITAN["CX"], CY=TITAN["CY"],
            cols=2, rows=2, HW_src=TITAN["HW"], HH_src=TITAN["HH"], ZH_src=TITAN["ZH"],
            deform=lambda v, dmg: deform_titan(v, dmg, tops),
            alarm_targets=titan_alarm_targets(tops),
            gaps=TITAN_GAPS, gap_n=18, flow_n=26, flow_R=15.0,
            fire_sources={d: titan_fire_sources(d, tops) for d in range(4)},
            names=dict(intact="L0", damaged_l1="L1", damaged_l2="L2", damaged="L3"),
            state_dmg={"intact": 0, "damaged_l1": 1, "damaged_l2": 2, "damaged": 3},
            name="Fusion Titan Reactor", nameZh="聚变电站·泰坦",
            sheet="fusion_titan", tags=["2x2", "fusion", "reactor", "power"],
            src_file="source/fusion-reactor-titan.html",
            src_title="聚变电站 · 运行态与结构损坏演示（titan, GRID=60, R=24, 4×冷却塔 TOP=21）",
        )
    m["cam_dir"] = cam_dir
    # 预计算所有状态的网格范围（决定 HW）
    G, CX, CY = m["GRID"], m["CX"], m["CY"]
    rx0, ry0 = rot_xy(CX, CY, cam_dir, G)
    max_du = 0.0
    max_dv = 0.0
    top_units = 0.0   # topPx / HW
    for dmg in range(4):
        vox = m["vox"]
        for v in vox:
            gone, col, wx, wy, wz = m["deform"](v, dmg)
            if gone:
                continue
            rx, ry = rot_xy(wx, wy, cam_dir, G)
            du = (rx - ry) - (rx0 - ry0)
            dv = (rx + ry) - (rx0 + ry0)
            max_du = max(max_du, abs(du))
            max_dv = max(max_dv, dv)
            # 顶面最高点：(dv)*HH - (wz+1)*ZH - HH，HH=HW/2, ZH=HW → HW * ((wz+2) - dv/2)
            top_units = max(top_units, (wz + 2) - dv / 2.0)
    m["max_du"], m["max_dv"], m["top_units"] = max_du, max_dv, top_units
    return m


def finalize_geometry(m):
    W = 128 * m["cols"]
    hh_row = 32 * m["rows"]
    # 水平：HW*(max_du+1) ≤ W/2 - margin；底边：HW*(max_dv+1)/2 ≤ hh_row - margin
    hw_x = (W / 2.0 - SIDE_MARGIN) / (m["max_du"] + 1.0)
    hw_y = (2.0 * hh_row - 2 * SIDE_MARGIN) / (m["max_dv"] + 1.0)
    HW = math.floor(min(hw_x, hw_y) * 1000) / 1000.0
    m["HW"] = HW
    m["HH"] = HW / 2.0
    m["ZH"] = HW
    m["W"] = W
    m["ax"] = W // 2
    top_units = m["top_units"]
    m["ay"] = int(math.ceil(top_units * HW)) + TOP_MARGIN + 2  # +2：余量给高光点顶部
    m["H"] = m["ay"] + hh_row
    # 静态火焰 / 预计算
    m["flames"] = {d: build_flames(m, d, m["fire_sources"][d], seed=9000 + (0 if m["kind"] == "ring" else 131)) for d in range(4)}
    return m


# ----------------------------------------------------------------------------
# 图集打包 / JSON / 标注图 / 预览
# ----------------------------------------------------------------------------
def shelf_pack(items, max_w=ATLAS_MAX_W, pad=PAD):
    x, y, row_h = pad, pad, 0
    pos = {}
    for key, w, h in items:
        if x + w + pad > max_w and x > pad:
            x = pad
            y += row_h + pad
            row_h = 0
        pos[key] = (x, y)
        x += w + pad
        row_h = max(row_h, h)
    H = ((y + row_h + pad + 3) // 4) * 4
    return pos, max_w, H


def main():
    os.makedirs(BUILD, exist_ok=True)
    cam_dir = 0
    if "--cam" in sys.argv:
        cam_dir = int(sys.argv[sys.argv.index("--cam") + 1])
    models = [make_model("ring", cam_dir), make_model("titan", cam_dir)]
    for m in models:
        finalize_geometry(m)

    sprites = []
    for m in models:
        for state in ("intact", "damaged_l1", "damaged_l2", "damaged"):
            dmg = m["state_dmg"][state]
            img = render_state(m, dmg, cam_dir)
            sprites.append({
                "id": f'{m["sheet"]}_{state}', "type": m["sheet"], "model": m, "state": state, "dmg": dmg, "img": img,
            })

    # 1) 图集
    order = {s["id"]: i for i, s in enumerate(sprites)}
    items = [(s["id"], s["img"].size[0], s["img"].size[1]) for s in sprites]
    pos, AW, AH = shelf_pack(items)
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for s in sprites:
        s["pos"] = pos[s["id"]]
        atlas.paste(s["img"], s["pos"])
    assert AW <= 8192 and AH <= 8192, (AW, AH)
    atlas.save(ATLAS_PNG, optimize=True)

    # 2) JSON
    world_per_atlas_px = round(math.sqrt(2) / 128.0, 8)
    entries = []
    for s in sprites:
        m = s["model"]
        W, H = s["img"].size
        x, y = s["pos"]
        ax, ay = m["ax"], m["ay"]
        arr = s["img"]
        bbox_px = arr.split()[3].point(lambda a: 255 if a > 0 else 0).getbbox()
        bbox = list(bbox_px) if bbox_px else [0, 0, 0, 0]
        top_px = int(ay - bbox[1])
        hw, hh = 64 * m["cols"], 32 * m["rows"]
        footprint = {
            "cols": m["cols"], "rows": m["rows"], "w": 2 * hw, "h": 2 * hh,
            "top": [ax, ay - hh], "right": [ax + hw, ay], "bottom": [ax, ay + hh], "left": [ax - hw, ay],
            "center": [ax, ay],
        }
        tags = m["tags"] + [s["state"] if s["state"] == "intact" else "damaged", "blue-accent",
                            "L%d" % s["dmg"], "camDir-%d" % cam_dir]
        entries.append({
            "id": s["id"], "type": s["type"], "name": m["name"], "nameZh": m["nameZh"], "category": "power",
            "size": [m["cols"], m["rows"]], "state": s["state"], "accent": "blue", "tags": tags,
            "damageLevel": s["dmg"],
            "atlasRect": [x, y, W, H],
            "anchor": [ax, ay], "footprint": footprint,
            "topPx": top_px, "height": round(top_px / SCALE, 1),
            "worldHeight": round(top_px * world_per_atlas_px, 4),
            "localBBox": bbox,
        })
    types_meta = []
    for m in models:
        sub = [e for e in entries if e["type"] == m["sheet"]]
        types_meta.append({
            "type": m["sheet"], "name": m["name"], "nameZh": m["nameZh"], "category": "power",
            "size": [m["cols"], m["rows"]], "tags": m["tags"],
            "sprites": {e["state"]: e["id"] for e in sub},
            "damageLevels": {"intact": 0, "damaged_l1": 1, "damaged_l2": 2, "damaged": 3},
            "source": {"file": m["src_file"], "title": m["src_title"], "grid": m["GRID"], "voxel": m["HW_src"]},
        })
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // FUSION",
        "generator": "tools/gen_fusion_atlas.py",
        "atlas": {
            "image": "fusion_atlas.png", "width": AW, "height": AH, "scale": SCALE,
            "packing": "shelf", "padPx": PAD, "spriteCount": len(entries),
            "md5": hashlib.md5(open(ATLAS_PNG, "rb").read()).hexdigest(),
        },
        "projection": {
            "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
            "logicalCell": [LOGICAL_CELL_W, LOGICAL_CELL_H], "atlasScale": SCALE,
            "atlasCell": [LOGICAL_CELL_W * SCALE, LOGICAL_CELL_H * SCALE],
            "terrainAnchorLiftPx": 112 * SCALE, "worldPerAtlasPx": world_per_atlas_px,
            "voxelScale": {"ring": {"HW": models[0]["HW"], "HH": models[0]["HH"], "ZH": models[0]["ZH"], "camDir": cam_dir},
                           "titan": {"HW": models[1]["HW"], "HH": models[1]["HH"], "ZH": models[1]["ZH"], "camDir": cam_dir}},
            "note": "与 building_atlas.json 1.0.0 完全同契约：anchor = 底菱形中心（1×1=地形格中心；2×2=四格公共节点）；体素 2:1 等距投影沿源 HTML 的 HW:HH:ZH=1:0.5:1，按 4 个损坏等级最大外廓自动求 HW 后居中落到 anchor。",
        },
        "shading": {
            "topLuma": 1.13, "wallSW": 0.84, "wallSE": 0.60, "contactShadow": True,
            "note": "体素三面明暗 = 源 HTML FACE 公式 shade(base, 1.13 / 0.84 / 0.60)（顶面/左下 SW/右下 SE 乘 0.84 / 0.60 相对 1.13 即 1.0 / 0.74）；圆形基座下用贴合基座的 5 层同心椭圆接触阴影（scale 1.0/0.94/0.87/0.79/0.70，alpha 44/53/62/71/80），外缘严格落在 footprint 底菱形内。",
        },
        "augment": {
            "l1Readability": "导出层在源 L1 基础上叠加的可读化轻度损伤（不改源配色/整体剪影）：环 L1 前右段 1 处窄缺口(宽 0.6 段，削掉围栏 z≥5)+下沿焦黑壁板；泰坦 L1 左侧次要塔轻微倾斜(0.13 rad)、右侧次要塔轻微削顶(chip1)（主塔保持完整）。L2/L3 与源 deformation() 逐式一致。",
            "staticFx": "确定性静态火焰（L2 每源 2 柱 / L3 每源 5 柱，源 f0..f5 调色板）、发光体素顶面 2×2 高光、环顶能量流光点（源 drawEnergyFlow(t=0)）、L3/L2 零星余烬、报警体素常亮（L1/L2=warnOn，L3=alarmOn）。",
        },
        "categories": ["power"],
        "types": types_meta,
        "sprites": entries,
    }
    with open(ATLAS_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # 3) 标注图（2 列 × 4 行；与 building v1 标注同风格）
    # 版面（审美评审 M1 修订）：每格 = 完整面板框(4px 间隔) + 顶部 8px 内边距 + 精灵区 + 底部 56px 文字带；
    # 两行注释固定落在文字带内（距下边框 ≥ 16px），字号按格宽自适应防越格；底菱形参考框在精灵之上
    # 以统一半透明青色虚线叠画，环/泰坦画法一致且不被精灵本体遮住。
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
        font_b = font

    def _fit_font(draw, text, max_w, start=13, floor=10):
        for sz in range(start, floor - 1, -1):
            try:
                f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", sz)
            except Exception:
                return font
            if draw.textlength(text, font=f) <= max_w:
                return f
        return f

    cols_n = 2
    cell_w = 460
    PANEL_PAD = 4            # 面板框距格边
    SPR_PAD_TOP = 10         # 精灵区距面板顶
    TEXT_BAND = 64           # 底部文字带高度（两行 13px 字 + 行距 + 上下留白）
    TEXT_MAXW = cell_w - 2 * PANEL_PAD - 16
    cell_h = max(max(s["img"].size[1] for s in sprites) + SPR_PAD_TOP + TEXT_BAND + 2 * PANEL_PAD + 6, 300)
    rows_n = (len(sprites) + cols_n - 1) // cols_n
    margin = 24
    LW = margin * 2 + cols_n * cell_w
    LH = 64 + rows_n * cell_h + margin
    lab = Image.new("RGBA", (LW, LH), (7, 15, 20, 255))
    ld = ImageDraw.Draw(lab)
    ld.text((margin, 16), "TACTICAL GRID // FUSION v1 — ATLAS LABELED  ·  voxel 2:1 export (camDir ISO-%d)" % cam_dir, font=font_b, fill=(0, 229, 255))
    for i, s in enumerate(sprites):
        cx = margin + (i % cols_n) * cell_w
        cy = 64 + (i // cols_n) * cell_h
        W, H = s["img"].size
        e = entries[i]
        m = s["model"]
        ax, ay = e["anchor"]
        hw, hh = 64 * m["cols"], 32 * m["rows"]
        box_l, box_t = cx + PANEL_PAD, cy + PANEL_PAD
        box_r, box_b = cx + cell_w - PANEL_PAD - 1, cy + cell_h - PANEL_PAD - 1
        ld.rectangle([box_l, box_t, box_r, box_b], fill=(12, 24, 31, 255), outline=(24, 60, 72, 255))
        # 精灵区：面板顶 + SPR_PAD_TOP .. 文字带上沿；精灵在其中居中（不进入文字带）
        area_t = box_t + SPR_PAD_TOP
        area_b = box_b - TEXT_BAND
        ox = cx + (cell_w - W) // 2
        oy = area_t + max(0, (area_b - area_t - H) // 2)
        # 底菱形参考（先画一层在精灵下，精灵合成后在叠层上再画虚线，确保环/泰坦都清晰可见）
        lab.alpha_composite(s["img"], (ox, oy))
        ref = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ref)
        pts = [(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay), (ox + ax, oy + ay - hh)]
        rd.line(pts, fill=(0, 229, 255, 150), width=1)
        # 底菱形中心点（anchor）
        rd.rectangle([ox + ax - 1, oy + ay - 1, ox + ax + 1, oy + ay + 1], fill=(255, 179, 71, 210))
        lab.alpha_composite(ref)
        col = (0, 229, 255) if s["state"] == "intact" else (255, 179, 71)
        t1 = f'{e["id"]}  {e["size"][0]}×{e["size"][1]}  {e["state"]}  (L{s["dmg"]})'
        t2 = f'top {e["topPx"]}px  anchor ({ax},{ay})  {W}×{H}  {e["name"]}'
        f1, f2 = _fit_font(ld, t1, TEXT_MAXW), _fit_font(ld, t2, TEXT_MAXW)
        # 文字带：box_b - TEXT_BAND .. box_b；两行基线分别距 box_b 44 / 22（字高 ≈13）
        ld.text((cx + PANEL_PAD + 8, box_b - TEXT_BAND + 10), t1, font=f1, fill=col)
        ld.text((cx + PANEL_PAD + 8, box_b - TEXT_BAND + 30), t2, font=f2, fill=(150, 170, 178, 255))
    lab.convert("RGB").save(LABELED_PNG, optimize=True)

    # 4) 1× / 2× 预览（深色底）
    def on_bg(img, bg=(9, 19, 25, 255)):
        b = Image.new("RGBA", img.size, bg)
        b.alpha_composite(img)
        return b.convert("RGB")
    on_bg(atlas).save(PREVIEW_1X, optimize=True)
    on_bg(atlas.resize((AW * 2, AH * 2), Image.NEAREST)).save(PREVIEW_2X, optimize=True)

    # 5) 可选加分：ply2d 兼容切片条（每个状态一条：底层 z0 → 顶层，每切片 = 该层所有体素按深度排序的 2D 切片图）
    export_ply2d(models, cam_dir)

    print(f"wrote {ATLAS_PNG} {AW}x{AH} ({os.path.getsize(ATLAS_PNG)} B) sprites={len(entries)}")
    print(f"wrote {ATLAS_JSON} ({os.path.getsize(ATLAS_JSON)} B) md5={meta['atlas']['md5']}")
    print(f"wrote {LABELED_PNG} {LW}x{LH}; {PREVIEW_1X} {AW}x{AH}; {PREVIEW_2X} {AW*2}x{AH*2}")
    for m in models:
        print(f'  model {m["kind"]}: vox={len(m["vox"])} HW={m["HW"]:.3f} HH={m["HH"]:.3f} ZH={m["ZH"]:.3f} W={m["W"]} H={m["H"]} anchor=({m["ax"]},{m["ay"]}) max_du={m["max_du"]} max_dv={m["max_dv"]}')
    for e in entries:
        print(f'  {e["id"]:26s} state={e["state"]:11s} rect={e["atlasRect"]} anchor={e["anchor"]} topPx={e["topPx"]} bbox={e["localBBox"]}')


def export_ply2d(models, cam_dir):
    """可选加分：ply2d（sprite stacking）兼容切片条。
    输出 build/ply2d/<kind>_<state>.stack.png（竖直条，每片一个 z 层的体素切片，底→顶）
        + build/ply2d/<kind>_<state>.stack.json（切片尺寸、Z 轴顺序、帧数、体素统计）。
    ply2d 的约定：每个切片是同一水平层（z 固定）的投影图像，按 z 从底到顶逐片堆叠。
    这里每片 = 该 z 层所有存活体素的立方体投影，按该层 painter 深度排序光栅化到统一切片画布（W×sliceH）。
    """
    os.makedirs(PLY_DIR, exist_ok=True)
    entries = []
    for m in models:
        W, H, ax, ay = m["W"], m["H"], m["ax"], m["ay"]
        HW, HH, ZH = m["HW"], m["HH"], m["ZH"]
        G, CX, CY = m["GRID"], m["CX"], m["CY"]
        rx0, ry0 = rot_xy(CX, CY, cam_dir, G)
        for state in ("intact", "damaged_l1", "damaged_l2", "damaged"):
            dmg = m["state_dmg"][state]
            alive, alarm = make_state(m, dmg, cam_dir)
            # 存活体素按 z 分组（只取原始模型层；火焰/高光不进 ply2d 层，保持可旋转体素模型纯净）
            zs = sorted({v.wz for v in alive})
            slices = []
            for z in zs:
                layer = [v for v in alive if v.wz == z]
                # 该层在切片画布内的投影：x 相对中心，y 相对该层底部
                imgs = []
                ymin, ymax = 0, 0
                proj = []
                for v in layer:
                    rx, ry = rot_xy(v.wx, v.wy, cam_dir, G)
                    px = ((rx - ry) - (rx0 - ry0)) * HW
                    py = ((rx + ry) - (rx0 + ry0)) * HH
                    rx_, ry_ = rx, ry
                    proj.append(((rx + ry) * 100, v.di, px, py, "alarmOn" if (id(v) in alarm and dmg > 0) else v.colorNow))
                proj.sort(key=lambda t: (t[0], t[1]))
                # 切片高度：单个立方体 = HH*2 + ZH；由于同层 py 有起伏，切片画布取该层 py 范围 + cube
                ys = [p[3] for p in proj]
                top = min(ys) - 2 * ZH - 4
                bot = max(ys) + ZH + 4
                sh = int(math.ceil(bot - top))
                slice_img = Image.new("RGBA", (W, sh), (0, 0, 0, 0))
                sd = ImageDraw.Draw(slice_img)
                for (_, _, px, py, col) in proj:
                    draw_voxel(sd, px + ax, py - top, col, HW, HH, ZH)
                slices.append((int(round(top)), sh, slice_img))
            # 竖直条：宽 W，高 = 各片高之和（底→顶），每片完整不裁切
            strip_h = sum(s[1] for s in slices)
            strip = Image.new("RGBA", (W, strip_h), (0, 0, 0, 0))
            y = 0
            frames = []
            for (top, sh, simg) in slices:
                strip.alpha_composite(simg, (0, y))
                frames.append({"y": y, "h": sh, "topOffset": top})
                y += sh
            fpng = os.path.join(PLY_DIR, f'{m["sheet"]}_{state}.stack.png')
            fjson = os.path.join(PLY_DIR, f'{m["sheet"]}_{state}.stack.json')
            strip.save(fpng, optimize=True)
            meta = {
                "format": "tactical-grid-ply2d-stack/1.0",
                "note": "ply2d (danielwh2/sprite-stacking) 兼容切片条：竖直排列的单层切片（底→顶），按 stack.json 的 frames 逐片叠放即可还原该状态；坐标单位 = fusion_atlas.png 的 atlas px。",
                "type": m["sheet"], "state": state, "damageLevel": dmg, "camDir": cam_dir,
                "image": os.path.basename(fpng), "sheetWidth": W, "sheetHeight": strip_h,
                "frameWidth": W, "order": "bottom-to-top", "zLevels": [int(z) for z in zs],
                "voxel": {"HW": HW, "HH": HH, "ZH": ZH}, "anchorX": ax,
                "frames": frames,
            }
            with open(fjson, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=1)
            entries.append({"file": os.path.relpath(fpng, ROOT).replace(os.sep, "/"), "json": os.path.relpath(fjson, ROOT).replace(os.sep, "/"),
                            "image": os.path.basename(fpng), "frames": len(slices), "w": W, "h": strip_h})
    with open(os.path.join(PLY_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"format": "tactical-grid-ply2d-stack/1.0", "generator": "tools/gen_fusion_atlas.py", "stacks": entries}, f, ensure_ascii=False, indent=1)
    print(f"wrote ply2d stacks: {len(entries)} → {PLY_DIR}")


if __name__ == "__main__":
    main()