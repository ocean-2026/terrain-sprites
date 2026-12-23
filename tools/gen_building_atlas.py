#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // BUILDINGS v1 — 等距建筑图集生成器（纯程序化像素画，确定性可复现）

输出（build/）:
  building_atlas.png          图集（2× 导出；逻辑 1× 绘制后最近邻放大 2×）
  building_atlas.json         元数据 1.0.0（每个精灵的 id/name/中文名/category/size/atlasRect/anchor/footprint/topPx/state…）
  building_atlas_labeled.png  标注图（每个精灵的 id / 尺寸 / 状态 / 顶部高度）
  building_preview_1x.png     1×（逻辑分辨率）预览
  building_preview_2x.png     2× 预览（图集 2× 再次最近邻放大）

投影与地形 v6 完全一致：正交 ISO 2:1，PITCH 30°、YAW 45°，逻辑格 64×32，图集 2×（128×64 底菱形）。
  · 1×1 建筑：逻辑画布 64×H，底菱形 64×32，锚点 (32, H-16)；图集 128×2H，锚点 (64, 2H-32)。
  · 2×2 建筑：逻辑画布 128×H，底菱形 128×64，锚点 (64, H-32)；图集 256×2H，锚点 (128, 2H-64)。
  · 精灵画布可向上生长（顶部高出锚点 topPx 像素），anchor 始终是底菱形中心（= 地形格中心/节点）。
明暗约定与 gen_terrain_atlas.py 的柱体完全一致：顶面最亮；SW 侧墙（画面左下墙面）shade 1.0；SE 侧墙（画面右下墙面）shade 0.74。
"""
import os
import sys
import json
import math
import hashlib
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
ATLAS_PNG = os.path.join(BUILD, "building_atlas.png")
ATLAS_JSON = os.path.join(BUILD, "building_atlas.json")
LABELED_PNG = os.path.join(BUILD, "building_atlas_labeled.png")
PREVIEW_1X = os.path.join(BUILD, "building_preview_1x.png")
PREVIEW_2X = os.path.join(BUILD, "building_preview_2x.png")

VERSION = "1.0.0"
LEGACY = "TACTICALGRID-BUILDINGS-V1"
SCALE = 2                      # 导出倍率（与地形一致）
LOGICAL_CELL_W, LOGICAL_CELL_H = 64, 32
WALL_SE_SHADE = 0.74           # SE 侧墙（画面右下） 与地形柱体一致
WALL_SW_SHADE = 1.00           # SW 侧墙（画面左下）
TOP_SHADE = 1.18               # 顶面相对基色的提亮（仅生成时取色参考）
ATLAS_MAX_W = 2048             # 图集排布最大宽度（atlas px）
PAD = 4                        # 精灵间透明留白（atlas px）


# ----------------------------------------------------------------------------
# 颜色工具 & 调色板（橄榄绿 / 水泥灰 / 枪灰 + 青色 FUI 点缀）
# ----------------------------------------------------------------------------
def C(h):
    if isinstance(h, tuple):
        return h
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def sh(c, k):
    c = C(c)
    return (max(0, min(255, int(round(c[0] * k)))), max(0, min(255, int(round(c[1] * k)))), max(0, min(255, int(round(c[2] * k)))))


def mixc(a, b, t):
    a, b = C(a), C(b)
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))


OLIVE_D, OLIVE_S, OLIVE, OLIVE_L, OLIVE_H = "#2a3327", "#394634", "#4d5e43", "#637659", "#869a70"
CEM_D, CEM_S, CEM, CEM_L, CEM_H = "#3a3f43", "#50555a", "#676d72", "#81888b", "#a4acad"
GUN_D, GUN_S, GUN, GUN_L, GUN_H = "#1a1f25", "#282f37", "#3a444e", "#53606d", "#7b8894"
STEEL, STEEL_H = "#98a4ad", "#c6cfd2"
GLASS_D, GLASS, GLASS_H = "#081c26", "#104257", "#2aa2bb"
CHAR, CHAR2, SOOT = "#0f1114", "#1b1a1b", "#2b2726"
RUST, EMBER, EMBER_H = "#753a2a", "#ff7a2e", "#ffd25c"
SMOKE_D, SMOKE, SMOKE_L = "#3b3e42", "#5d6166", "#85888c"
SAND, SAND_D, SAND_L = "#b09c6e", "#82724f", "#d4c08f"
AMBER, ORANGE, RED, RED_D = "#ffb347", "#ff8a3d", "#e04a36", "#7e2a24"
WHITE = "#e8eef0"

ACCENTS = {
    "blue": {"d": "#00788e", "b": "#00c8dc", "h": "#7df5ff", "line": "#00e5ff"},
    "red": {"d": "#8a231d", "b": "#e04a36", "h": "#ffb199", "line": "#ff5a44"},
}

# 3×5 像素字体（屋顶/停机坪标记）
FONT_3X5 = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "C": ["111", "100", "100", "100", "111"], "D": ["110", "101", "101", "101", "110"],
    "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
    "G": ["111", "100", "101", "101", "111"], "H": ["101", "101", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"], "K": ["101", "101", "110", "101", "101"],
    "L": ["100", "100", "100", "100", "111"], "M": ["101", "111", "111", "101", "101"],
    "N": ["101", "111", "111", "111", "101"], "O": ["111", "101", "101", "101", "111"],
    "P": ["111", "101", "111", "100", "100"], "Q": ["111", "101", "101", "111", "001"],
    "R": ["111", "101", "110", "101", "101"], "S": ["111", "100", "111", "001", "111"],
    "T": ["111", "010", "010", "010", "010"], "U": ["101", "101", "101", "101", "111"],
    "V": ["101", "101", "101", "101", "010"], "W": ["101", "101", "111", "111", "101"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "Z": ["111", "001", "010", "100", "111"], "-": ["000", "000", "111", "000", "000"],
    ".": ["000", "000", "000", "000", "010"], " ": ["000", "000", "000", "000", "000"],
}


# ----------------------------------------------------------------------------
# 等距像素画笔
# ----------------------------------------------------------------------------
class Painter:
    """在逻辑 1× 画布上绘制一座建筑。锚点 = 底菱形中心；(x,z) 为相对建筑中心的格坐标，h 为离地像素高度。"""

    def __init__(self, cols, rows, top_alloc, accent="blue", damaged=False, seed=1):
        self.cols, self.rows = cols, rows
        self.W = LOGICAL_CELL_W * cols
        self.H = 16 * rows + top_alloc + 6
        self.ax = self.W // 2
        self.ay = self.H - 16 * rows
        self.dmg = damaged
        self.accent = accent
        self.A = ACCENTS[accent]
        self.seed = seed
        self.rng = random.Random(seed)
        self.img = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self._shadow()

    # ---- 投影 ----
    def P(self, x, z, h=0):
        return (int(round(self.ax + 32.0 * (x - z))), int(round(self.ay + 16.0 * (x + z) - h)))

    # ---- 接触阴影：贴着底菱形铺一层半透明暗色（脚下压暗） ----
    def _shadow(self):
        # 三层同心菱形接触阴影（外淡内深，边缘更柔和；避免硬边“黑坑”观感）
        hw, hh = 32 * self.cols, 16 * self.rows
        for s, col in ((1.0, (6, 12, 10, 72)), (0.9, (4, 9, 8, 96)), (0.78, (3, 6, 6, 122))):
            pts = [(self.ax, self.ay - int(hh * s)), (self.ax + int(hw * s), self.ay), (self.ax, self.ay + int(hh * s)), (self.ax - int(hw * s), self.ay)]
            self.d.polygon(pts, fill=col)

    def layer(self):
        return Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))

    def composite(self, layer):
        self.img.alpha_composite(layer)
        self.d = ImageDraw.Draw(self.img)

    # ---- 基本体 ----
    def poly(self, pts, fill, outline=None):
        self.d.polygon(pts, fill=C(fill))
        if outline:
            self.d.line(list(pts) + [pts[0]], fill=C(outline), width=1)

    def line(self, pts, fill, width=1):
        self.d.line(pts, fill=C(fill), width=width)

    def dot(self, x, y, col, w=1, h=1):
        x, y = int(round(x)), int(round(y))
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C(col))

    def prism(self, x0, x1, z0, z1, h0, h1, top, sw, se, outline=None, edge_hi=True):
        """立方体：顶面 top（最亮），SW 墙面（画面左下）sw（≈1.0），SE 墙面（画面右下）se（≈0.74）。"""
        self.poly([self.P(x1, z0, h1), self.P(x1, z1, h1), self.P(x1, z1, h0), self.P(x1, z0, h0)], se)
        self.poly([self.P(x0, z1, h1), self.P(x1, z1, h1), self.P(x1, z1, h0), self.P(x0, z1, h0)], sw)
        self.poly([self.P(x0, z0, h1), self.P(x1, z0, h1), self.P(x1, z1, h1), self.P(x0, z1, h1)], top)
        if outline:
            self.d.line([self.P(x0, z0, h1), self.P(x1, z0, h1), self.P(x1, z1, h1), self.P(x0, z1, h1), self.P(x0, z0, h1)], fill=C(outline), width=1)
            self.line([self.P(x1, z0, h1), self.P(x1, z0, h0)], outline)
            self.line([self.P(x1, z1, h1), self.P(x1, z1, h0)], outline)
            self.line([self.P(x0, z1, h1), self.P(x0, z1, h0)], outline)
        if edge_hi:
            self.line([self.P(x0, z0, h1), self.P(x1, z0, h1), self.P(x1, z1, h1)], sh(top, 1.16), 1)

    def slab(self, x0, x1, z0, z1, h0, h1, top, sw, se, outline=None):
        self.prism(x0, x1, z0, z1, h0, h1, top, sw, se, outline=outline, edge_hi=False)
        self.line([self.P(x0, z1, h1), self.P(x1, z1, h1)], sh(top, 1.2))

    def seam_sw(self, x, z1, h0, h1, col):
        self.line([self.P(x, z1, h1), self.P(x, z1, h0)], col, 1)

    def seam_se(self, z, x1, h0, h1, col):
        self.line([self.P(x1, z, h1), self.P(x1, z, h0)], col, 1)

    def band_sw(self, x0, x1, z1, h, col, thick=1):
        a, b = self.P(x0, z1, h), self.P(x1, z1, h)
        self.line([a, b], col, thick)

    def band_se(self, z0, z1, x1, h, col, thick=1):
        a, b = self.P(x1, z0, h), self.P(x1, z1, h)
        self.line([a, b], col, thick)

    def wall_rect_sw(self, xa, xb, z1, ya, yb, col):
        self.poly([self.P(xa, z1, yb), self.P(xb, z1, yb), self.P(xb, z1, ya), self.P(xa, z1, ya)], col)

    def wall_rect_se(self, za, zb, x1, ya, yb, col):
        self.poly([self.P(x1, za, yb), self.P(x1, zb, yb), self.P(x1, zb, ya), self.P(x1, za, ya)], col)

    def window_sw(self, xa, xb, z1, ya, yb, lit=True, frame=GUN_D):
        """SW 墙上的窗/发光带（亮框 + 玻璃 + 高光）。"""
        self.wall_rect_sw(xa - 0.025, xb + 0.025, z1, ya - 1, yb + 1, frame)
        if lit:
            self.wall_rect_sw(xa, xb, z1, ya, yb, GLASS)
            self.wall_rect_sw(xa, xb, z1, yb - 2.5, yb - 1, GLASS_H)
            self.wall_rect_sw(xa + (xb - xa) * 0.45, xa + (xb - xa) * 0.62, z1, ya + 1, yb - 2, GLASS_H)
        else:
            self.wall_rect_sw(xa, xb, z1, ya, yb, GLASS_D)
            self.wall_rect_sw(xa + 0.01, xa + (xb - xa) * 0.45, z1, ya + 1, yb - 1, CHAR2)

    def window_se(self, za, zb, x1, ya, yb, lit=True, frame=GUN_D):
        self.wall_rect_se(za - 0.025, zb + 0.025, x1, ya - 1, yb + 1, frame)
        if lit:
            self.wall_rect_se(za, zb, x1, ya, yb, GLASS)
            self.wall_rect_se(za, zb, x1, yb - 2.5, yb - 1, GLASS_H)
        else:
            self.wall_rect_se(za, zb, x1, ya, yb, GLASS_D)
            self.wall_rect_se(za + 0.02, za + (zb - za) * 0.45, x1, ya + 1, yb - 1, CHAR2)

    # ---- 圆柱（储罐 / 烟囱 / 井口） ----
    def cyl(self, cx, cz, r, h0, h1, base, top, se_k=0.70, outline=None, rings=()):
        ex, ey_top = self.P(cx, cz, h1)
        _, ey_bot = self.P(cx, cz, h0)
        rx = int(round(45.25 * r * SCALE / 2))   # 逻辑 px（导出 2× 前）
        ry = int(round(22.63 * r * SCALE / 2))
        rx = max(2, int(round(32.0 * math.sqrt(2) * r)))
        ry = max(1, int(round(16.0 * math.sqrt(2) * r)))
        hgt = ey_bot - ey_top
        # 侧面：左亮右暗（光从 SW 来）
        self.d.rectangle([ex - rx, ey_top, ex + rx, ey_bot], fill=C(base))
        self.d.rectangle([ex, ey_top, ex + rx, ey_bot], fill=sh(base, se_k))
        self.d.rectangle([ex - rx, ey_top - ry, ex + rx, ey_top + ry], fill=C(base))
        self.d.pieslice([ex - rx, ey_bot - ry, ex + rx, ey_bot + ry], 0, 180, fill=C(base))
        self.d.pieslice([ex, ey_bot - ry, ex + 2 * rx, ey_bot + ry], 0, 180, fill=sh(base, se_k))
        self.d.rectangle([ex, ey_top - ry, ex + rx, ey_bot + ry], fill=sh(base, se_k))
        self.d.pieslice([ex - rx, ey_top - ry, ex + rx, ey_top + ry], 0, 180, fill=C(base))
        # 侧壁高光条
        self.d.line([(ex - rx + 1, ey_top), (ex - rx + 1, ey_bot)], fill=sh(base, 1.14), width=1)
        # 环带（罐体加强圈/警戒环）
        for frac, col, th in rings:
            yy = int(round(ey_top + hgt * frac))
            self.d.arc([ex - rx, yy - ry, ex + rx, yy + ry], 0, 180, fill=C(col), width=th)
        # 顶盖
        self.d.ellipse([ex - rx, ey_top - ry, ex + rx, ey_top + ry], fill=C(top))
        self.d.arc([ex - rx, ey_top - ry, ex + rx, ey_top + ry], 180, 360, fill=sh(top, 1.18), width=1)
        if outline:
            self.d.arc([ex - rx, ey_top - ry, ex + rx, ey_top + ry], 0, 360, fill=C(outline), width=1)
            self.line([(ex - rx, ey_top), (ex - rx, ey_bot)], outline, 1)
            self.line([(ex + rx, ey_top), (ex + rx, ey_bot)], outline, 1)
        return ex, ey_top, rx, ry, ey_bot

    # ---- 屋顶平铺文字（等距顶面：沿 x/z 方向排布） ----
    def text_top(self, x, z, h, text, col, sx=0.022, sz=0.034, gap=0.018):
        """把 3×5 点阵字画在顶面 (x,z,h) 平面上：字宽沿 +x、行高沿 +z（等距斜置）。"""
        cx = x
        for ch in text.upper():
            g = FONT_3X5.get(ch, FONT_3X5[" "])
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "1":
                        px = cx + c * sx
                        pz = z + r * sz
                        p0 = self.P(px, pz, h)
                        p1 = self.P(px + sx * 0.92, pz + sz * 0.92, h)
                        x0, x1 = sorted((p0[0], p1[0]))
                        y0, y1 = sorted((p0[1], p1[1]))
                        self.d.rectangle([x0, y0, max(x0, x1), max(y0, y1)], fill=C(col))
            cx += 3 * sx + gap

    def text_flat(self, x, y, text, col, s=1, spacing=1):
        """屏幕水平文字（3×5 点阵，s 倍像素）——用于墙面标牌/编号。"""
        cx = x
        for ch in text.upper():
            g = FONT_3X5.get(ch, FONT_3X5[" "])
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "1":
                        self.d.rectangle([cx + c * s, y + r * s, cx + c * s + s - 1, y + r * s + s - 1], fill=C(col))
            cx += (3 + spacing) * s

    # ---- 灯光 / 辉光 ----
    def glow(self, x, y, col, r=2, alpha=90):
        layer = self.layer()
        ld = ImageDraw.Draw(layer)
        c = C(col)
        ld.ellipse([x - r, y - r, x + r, y + r], fill=(c[0], c[1], c[2], alpha))
        self.composite(layer)

    def lamp(self, x, y, col, r=1):
        if r >= 2:
            self.glow(x, y, col, r + 1, 80)
        self.dot(x - r, y - r, col, 2 * r + 1, 2 * r + 1)
        self.dot(x, y, sh(col, 0.78), max(1, r), max(1, r))

    # ---- 天线 ----
    def antenna(self, x, z, h, mast, col=GUN_L, light=AMBER, thick=1, cross=True, dead=False):
        bx, by = self.P(x, z, h)
        ty = by - mast
        self.line([(bx, by), (bx, ty)], GUN_D, thick + 1)
        self.line([(bx, by), (bx, ty)], col, thick)
        if cross and mast >= 14:
            for k in (0.35, 0.62):
                yy = int(round(ty + mast * k))
                self.line([(bx - 3, yy), (bx + 3, yy)], GUN_L, 1)
        if dead:
            self.dot(bx - 1, ty, CHAR2, 2, 2)
        else:
            self.lamp(bx, ty, light, 1)
        return bx, ty

    # ---- 抛物面雷达/卫星天线（可旋转椭圆 + 馈源） ----
    def dish(self, cx, cy, rx, ry, ang, face=STEEL_H, back=CEM_S, accent=None, broken=False):
        accent = accent or self.A["b"]
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

        def rot(px, py):
            return (cx + px * ca - py * sa, cy + px * sa + py * ca)

        outer = [rot(rx * math.cos(t), ry * math.sin(t)) for t in [i * math.pi / 12 for i in range(24)]]
        self.poly(outer, face, outline=CEM_D)
        inner = [rot(rx * 0.62 * math.cos(t) + 2, ry * 0.62 * math.sin(t) + 1.5) for t in [i * math.pi / 12 for i in range(24)]]
        self.poly(inner, sh(face, 0.82))
        inner2 = [rot(rx * 0.32 * math.cos(t) + 3.4, ry * 0.32 * math.sin(t) + 2.4) for t in [i * math.pi / 12 for i in range(24)]]
        self.poly(inner2, sh(face, 0.64))
        # 反射面边缘高光（左上受光）
        hi = [rot(rx * 1.0 * math.cos(t), ry * 1.0 * math.sin(t)) for t in [math.radians(a) for a in range(180, 330, 15)]]
        self.line(hi, WHITE, 1)
        # 背面支架
        self.poly([rot(-rx * 0.9, 4), rot(-rx * 0.5, 4), rot(-rx * 0.5, 9), rot(-rx * 0.9, 9)], back)
        if broken:
            # 破口：右半撕开 + 下垂
            tear = [rot(rx * 0.2 * math.cos(t), ry * 0.2 * math.sin(t)) for t in [i * math.pi / 12 for i in range(24)]]
            self.poly([(cx + rx * 0.1, cy - 1), (cx + rx * 0.9, cy + 2), (cx + rx * 0.55, cy + 8), (cx + rx * 0.18, cy + 5)], CHAR)
            self.line([(cx + rx * 0.18, cy + 5), (cx + rx * 0.55, cy + 13)], GUN_L, 2)
            self.dot(cx + rx * 0.55, cy + 13, EMBER, 2, 2)
        # 馈源杆 + 馈源
        fx, fy = rot(rx * 0.55, -ry * 0.1 - 7)
        self.line([(cx, cy - ry * 0.4), (fx, fy)], GUN_S, 1)
        self.line([rot(rx * 0.4, ry * 0.45), (fx, fy)], GUN_S, 1)
        if not broken:
            self.lamp(int(fx), int(fy), accent, 1)
        else:
            self.dot(int(fx) - 1, int(fy) - 1, CHAR2, 2, 2)

    # ---- 烟雾 / 火焰 / 焦痕 ----
    def smoke(self, x, y, h=26, n=5, r0=4, alpha=120, seed=0, wind=1.1):
        rng = random.Random(seed + 7)
        layer = self.layer()
        ld = ImageDraw.Draw(layer)
        for i in range(n):
            t = i / max(1, n - 1)
            rr = r0 * (0.55 + 0.9 * t)
            xx = x + wind * t * h * 0.25 + rng.uniform(-1.5, 1.5)
            yy = y - t * h
            # 烟团始终完整留在画布内（含半径 + 1px 余量），避免右/上边缘被裁成硬边
            xx = min(max(xx, rr + 1.5), self.W - rr - 1.5)
            yy = min(max(yy, rr + 1.5), self.H - rr - 1.5)
            col = C(SMOKE_D if t < 0.3 else (SMOKE if t < 0.68 else SMOKE_L))
            a = int(alpha * (1.0 - 0.55 * t))
            ld.ellipse([xx - rr, yy - rr, xx + rr, yy + rr], fill=(col[0], col[1], col[2], a))
        self.composite(layer)

    def flame(self, x, y, s=1):
        for i, (dx, dy, col, w) in enumerate([(0, 0, ORANGE, 3), (0, -2, EMBER, 2), (0, -4, EMBER_H, 1), (1, -1, EMBER_H, 1), (-1, -2, EMBER, 1)]):
            self.dot(x + dx * s - w // 2, y + dy * s, col, w, max(1, w))

    def embers(self, cx, cy, rx, ry, n=10, seed=0):
        rng = random.Random(seed + 31)
        for _ in range(n):
            a = rng.uniform(0, 2 * math.pi)
            rr = math.sqrt(rng.random())
            x = int(cx + math.cos(a) * rx * rr)
            y = int(cy + math.sin(a) * ry * rr)
            self.dot(x, y, rng.choice([EMBER, EMBER_H, ORANGE]), 1 + (rng.random() < 0.3), 1)

    def scorch(self, pts, seed=0, alpha=165):
        layer = self.layer()
        ld = ImageDraw.Draw(layer)
        ld.polygon(pts, fill=(10, 9, 10, alpha))
        self.composite(layer)

    def hole(self, cx, cy, w, h, seed=0):
        """不规则破口：焦黑内核 + 碎裂边长 + 露筋。"""
        rng = random.Random(seed + 17)
        pts = []
        k = 10
        for i in range(k):
            a = 2 * math.pi * i / k
            rr = 0.72 + 0.35 * rng.random()
            pts.append((cx + math.cos(a) * w * 0.5 * rr, cy + math.sin(a) * h * 0.5 * rr))
        self.poly(pts, CHAR2, outline=SOOT)
        pts2 = [(cx + (px - cx) * 0.62 + rng.uniform(-1, 1), cy + (py - cy) * 0.62 + rng.uniform(-1, 1)) for px, py in pts]
        self.poly(pts2, CHAR)
        # 露出的钢筋
        self.line([(cx - w * 0.28, cy - 1), (cx - w * 0.05, cy + 2)], RUST, 1)
        self.line([(cx + w * 0.06, cy + 1), (cx + w * 0.3, cy - 2)], RUST, 1)
        self.dot(cx - w * 0.05, cy + 2, EMBER, 1, 1)

    def crack(self, pts, col=SOOT):
        self.line(pts, col, 1)
        for i in range(1, len(pts) - 1):
            x, y = pts[i]
            self.line([(x, y), (x + self.rng.randint(-3, 3), y + self.rng.randint(1, 4))], col, 1)

    # ---- 沙袋 / 木箱 ----
    def crate(self, x, z, h, s=0.16, col=SAND, label=True):
        self.prism(x, x + s, z, z + s, h, h + s * 30, sh(col, 1.12), col, sh(col, 0.74), outline=sh(col, 0.55), edge_hi=False)
        if label:
            self.band_sw(x, x + s, z + s, h + s * 15, sh(col, 0.62))

    def sandbags(self, pts, h, col=SAND):
        """沿折线堆一排沙袋（每个 3×2 px 椭圆堆叠感）。"""
        for (x, z) in pts:
            px, py = self.P(x, z, h)
            self.d.rounded_rectangle([px - 4, py - 3, px + 4, py + 2], radius=2, fill=C(col))
            self.d.arc([px - 4, py - 3, px + 4, py + 2], 180, 360, fill=sh(col, 1.2), width=1)
            self.d.line([(px - 4, py + 2), (px + 4, py + 2)], sh(col, 0.66), 1)

    # ---- 受光/受损统一后处理 ----
    def finish(self):
        arr = np.array(self.img)
        alpha = arr[..., 3] > 0
        rows = np.where(alpha.any(axis=1))[0]
        top = int(rows.min()) if len(rows) else 0
        arr = arr[top:, :, :]
        Hn = arr.shape[0]
        ay = self.ay - top
        return arr, ay, top


# ----------------------------------------------------------------------------
# 通用状态配色
# ----------------------------------------------------------------------------
def cols_for(p, base="olive"):
    A = p.A
    if base == "olive":
        top, sw, se = OLIVE_L, OLIVE, sh(OLIVE, 0.74)
    elif base == "olive_d":
        top, sw, se = OLIVE, OLIVE_S, sh(OLIVE_S, 0.74)
    elif base == "cem":
        top, sw, se = CEM_H, CEM_L, sh(CEM_L, 0.74)
    elif base == "cem_m":
        top, sw, se = CEM_L, CEM, sh(CEM, 0.74)
    elif base == "cem_d":
        top, sw, se = CEM, CEM_S, sh(CEM_S, 0.74)
    elif base == "gun":
        top, sw, se = GUN_L, GUN, sh(GUN, 0.74)
    elif base == "gun_d":
        top, sw, se = GUN, GUN_S, sh(GUN_S, 0.74)
    else:
        top = sw = se = C(base)
    if p.dmg:
        # 受损态：整体轻微去饱和压暗（偏烟熏）
        k = 0.93
        top, sw, se = sh(top, k), sh(sw, k), sh(se, k * 0.94)
    return top, sw, se


def camo_top(p, x0, x1, z0, z1, h, cols=(OLIVE_S, "#6f6a4e", GUN_S), n=5, alpha=255, seed=0):
    """顶面迷彩斑块（等距顶面内的小多边形）。"""
    rng = random.Random(p.seed * 13 + seed + 5)
    for i in range(n):
        cx = rng.uniform(x0, x1)
        cz = rng.uniform(z0, z1)
        w = rng.uniform((x1 - x0) * 0.14, (x1 - x0) * 0.34)
        d = rng.uniform((z1 - z0) * 0.14, (z1 - z0) * 0.3)
        pts = [p.P(cx - w, cz - d * 0.3, h), p.P(cx - w * 0.2, cz - d, h), p.P(cx + w, cz - d * 0.5, h),
               p.P(cx + w * 0.6, cz + d, h), p.P(cx - w * 0.5, cz + d * 0.6, h)]
        p.d.polygon(pts, fill=C(rng.choice(cols)))


def hazard_sw(p, x0, x1, z1, y, width=3, c1=AMBER, c2=GUN_D):
    """SW 墙上的黄黑警示条。"""
    n = max(2, int(abs(x1 - x0) / 0.045))
    for i in range(n):
        xa = x0 + (x1 - x0) * i / n
        xb = x0 + (x1 - x0) * (i + 1) / n
        if i % 2 == 0:
            p.wall_rect_sw(xa, xb, z1, y, y + width, c1)
        else:
            p.wall_rect_sw(xa, xb, z1, y, y + width, c2)


def hazard_se(p, z0, z1, x1, y, width=3, c1=AMBER, c2=GUN_D):
    n = max(2, int(abs(z1 - z0) / 0.045))
    for i in range(n):
        za = z0 + (z1 - z0) * i / n
        zb = z0 + (z1 - z0) * (i + 1) / n
        if i % 2 == 0:
            p.wall_rect_se(za, zb, x1, y, y + width, c1)
        else:
            p.wall_rect_se(za, zb, x1, y, y + width, c2)


def roof_vents(p, items, h, col=GUN_L):
    """屋顶小设备：items = [(x,z,w,d,hh)]。"""
    for (x, z, w, d, hh) in items:
        p.prism(x, x + w, z, z + d, h, h + hh, sh(col, 1.18), col, sh(col, 0.74), outline=sh(col, 0.5), edge_hi=False)
        p.line([p.P(x + w * 0.15, z + d * 0.5, h + hh), p.P(x + w * 0.85, z + d * 0.5, h + hh)], sh(col, 0.55), 1)


def damage_wall_sw(p, xa, xb, z1, ya, yb, seed=0):
    """SW 墙面上的焦痕 + 弹孔。"""
    rng = random.Random(seed + 3)
    pts = [p.P(xa, z1, yb), p.P(xb, z1, yb), p.P(xb, z1, ya), p.P(xa, z1, ya)]
    p.scorch(pts, seed=seed, alpha=150)
    for k in range(3):
        xx = rng.uniform(xa * 0.8 + xb * 0.2, xa * 0.2 + xb * 0.8)
        yy = rng.uniform(ya + (yb - ya) * 0.25, ya + (yb - ya) * 0.8)
        cx, cy = p.P(xx, z1, yy)
        p.dot(cx, cy, CHAR, 3, 3)
        p.dot(cx, cy, CHAR2, 2, 2)


# ============================================================================
#  1×1 建筑（8 种）
# ============================================================================
def b_turret(p):
    """机枪塔 — 混凝土基座 + 橄榄绿装甲炮塔 + 双联机枪 + 传感器。"""
    A = p.A
    # 基座（八角感：主块 + 四角切角沙袋）
    p.prism(-0.46, 0.46, -0.46, 0.46, 0, 8, *cols_for(p, "cem_m"), outline=CEM_D)
    p.line([p.P(-0.46, 0.46, 8), p.P(0.46, 0.46, 8)], sh(CEM_H, 1.1))
    hazard_sw(p, -0.46, -0.2, 0.46, 1, 3)
    hazard_se(p, 0.2, 0.46, 0.46, 1, 3)
    # 基座面板缝
    p.seam_sw(0.0, 0.46, 0, 7, CEM_S); p.seam_sw(0.24, 0.46, 0, 7, CEM_S)
    p.seam_se(0.0, 0.46, 0, 7, CEM_S); p.seam_se(-0.24, 0.46, 0, 7, CEM_S)
    # 沙袋环（前角）
    p.sandbags([(-0.36, 0.38), (-0.26, 0.42), (0.34, 0.38), (0.42, 0.28)], 10)
    # 回转座
    p.prism(-0.30, 0.30, -0.30, 0.30, 8, 13, *cols_for(p, "gun"), outline=GUN_D)
    # 炮塔壳体
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.27, 0.27, -0.34, 0.16, 13, 34, top, sw, se, outline=OLIVE_D)
    # 前部附加装甲（楔形）
    p.prism(-0.21, 0.21, 0.16, 0.32, 13, 26, sh(OLIVE_L, 1.04), OLIVE_L, sh(OLIVE_L, 0.74), outline=OLIVE_D, edge_hi=False)
    # 装甲分块缝 + 铆钉
    p.line([p.P(-0.27, 0.16, 24), p.P(-0.21, 0.32, 24)], OLIVE_S, 1)
    p.line([p.P(0.27, 0.16, 24), p.P(0.21, 0.32, 24)], OLIVE_S, 1)
    for x in (-0.2, -0.1, 0.0, 0.1, 0.2):
        p.dot(*p.P(x, 0.16, 31), sh(OLIVE_H, 1.0), 1, 1)
    # 顶盖分缝 + 舱盖 + 迷彩
    camo_top(p, -0.24, 0.24, -0.31, 0.12, 34, cols=(OLIVE_S, "#6d694e"), n=4, seed=1)
    p.d.ellipse([p.P(-0.08, -0.12, 34)[0] - 5, p.P(-0.08, -0.12, 34)[1] - 3, p.P(-0.08, -0.12, 34)[0] + 5, p.P(-0.08, -0.12, 34)[1] + 2], fill=sh(OLIVE_L, 1.08), outline=OLIVE_D)
    p.line([p.P(-0.06, -0.05, 34), p.P(0.06, -0.2, 34)], OLIVE_D, 1)
    # 双联机枪管（指向 +z / 画面左下）
    for bx in (-0.115, 0.115):
        a = p.P(bx, 0.32, 23); b = p.P(bx, 0.76, 20)
        p.line([a, b], GUN_D, 5)
        p.line([(a[0], a[1] - 1), (b[0], b[1] - 1)], GUN_L, 2)
        p.line([(a[0], a[1] + 1), (b[0], b[1] + 1)], GUN_S, 1)
        # 制退器
        p.dot(b[0] - 1, b[1] - 1, GUN_D, 4, 4)
        p.dot(b[0], b[1] - 1, GUN_S, 2, 2)
    # 供弹箱（右侧）
    p.prism(0.27, 0.38, -0.06, 0.14, 14, 24, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    p.band_se(-0.06, 0.14, 0.38, 20, sh(GUN_H, 0.8))
    # 传感器 / 警示灯
    sx, sy = p.P(0.05, 0.33, 26)
    p.glow(sx, sy, A["b"], 4, 70)
    p.dot(sx - 1, sy - 1, A["h"], 3, 3); p.dot(sx, sy, A["b"], 2, 2)
    p.antenna(-0.18, -0.26, 34, 12, GUN_L, A["b"], dead=p.dmg)
    # 侧壁细节：检修门 + 散热槽
    p.wall_rect_sw(-0.2, -0.1, 0.16, 15, 23, GUN_S)
    p.wall_rect_sw(-0.245, -0.22, 0.16, 15, 23, GUN_D)
    p.wall_rect_sw(0.1, 0.2, 0.16, 26, 29, GUN_D)
    for i in range(3):
        p.band_sw(0.11, 0.19, 0.16, 27 + i * 0.6, GUN_S)
    # 正面白/青色识别条
    p.wall_rect_sw(-0.15, 0.15, 0.32, 21, 23, A["b"] if not p.dmg else GUN_S)
    if p.dmg:
        p.hole(*p.P(0.05, -0.08, 34), 11, 7, seed=2)
        p.hole(*p.P(-0.12, 0.16, 24), 9, 8, seed=4)
        damage_wall_sw(p, -0.27, 0.27, 0.16, 13, 30, seed=5)
        # 弯曲的枪管
        a = p.P(-0.115, 0.32, 23); m = p.P(-0.06, 0.55, 20); b = p.P(0.03, 0.68, 8)
        p.line([a, m], GUN_D, 5); p.line([m, b], GUN_D, 4)
        p.line([(a[0], a[1] - 1), (m[0], m[1] - 1)], GUN_L, 2)
        p.flame(b[0], b[1] - 4, 1)
        p.hole(*p.P(-0.18, -0.26, 46), 3, 3, seed=7)  # 天线折断
        p.smoke(p.P(-0.02, -0.05, 36)[0], p.P(-0.02, -0.05, 36)[1], 22, 5, 4, 125, seed=1)
        p.embers(*p.P(0.02, 0.1, 24), 13, 9, 9, seed=3)


def b_missile_turret(p):
    """防空导弹阵地 — 四联装倾斜发射筒 + 跟踪雷达 + 沙袋工事。"""
    A = p.A
    # 沙袋/混凝土发射坪
    p.prism(-0.46, 0.46, -0.46, 0.46, 0, 6, *cols_for(p, "cem_m"), outline=CEM_D)
    p.prism(-0.36, 0.36, -0.38, 0.36, 6, 9, *cols_for(p, "cem"), outline=CEM_D, edge_hi=False)
    p.sandbags([(-0.42, -0.1), (-0.42, 0.04), (-0.42, 0.18), (-0.42, 0.32), (0.4, 0.3), (0.34, 0.4), (-0.3, 0.4)], 8)
    # 回转发射架底座
    p.prism(-0.22, 0.22, -0.2, 0.2, 9, 15, *cols_for(p, "gun"), outline=GUN_D)
    hazard_sw(p, -0.36, -0.1, 0.36, 6, 2); hazard_se(p, 0.1, 0.36, 0.36, 6, 2)
    # 俯仰臂
    p.prism(-0.08, 0.08, -0.12, 0.14, 15, 24, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    # 发射箱体（后部）
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.34, 0.32, -0.42, -0.02, 15, 31, top, sw, se, outline=OLIVE_D)
    camo_top(p, -0.3, 0.28, -0.39, -0.06, 31, cols=(OLIVE_S, "#6d694e"), n=4, seed=2)
    # 箱体顶加强筋 + 编号
    for xx in (-0.24, 0.0, 0.22):
        p.line([p.P(xx, -0.42, 31), p.P(xx, -0.02, 31)], OLIVE_S, 1)
    p.text_top(-0.14, -0.3, 31, "A-7", sh(OLIVE_H, 1.02), sx=0.022, sz=0.03)
    # 四联装导弹发射筒：朝画面左上仰起（+z 前伸 + 抬升）
    base_pts = [(-0.26, 0.02, 20), (-0.04, 0.02, 20), (0.12, 0.02, 20), (0.24, 0.02, 20)]
    # 两排：后排先画（较高）
    tubes = [(-0.24, -0.02, 18, 27), (-0.03, -0.02, 18, 27), (0.16, -0.02, 18, 27),
             (-0.24, 0.10, 15, 22), (-0.03, 0.10, 15, 22), (0.16, 0.10, 15, 22)]
    # 4 个筒：2×2 排布（x 两列，z 两排），每个画成倾斜圆柱体（屏幕段）
    tubes = [(-0.14, -0.06, 19, 25), (0.12, -0.06, 19, 25), (-0.14, 0.12, 15, 22), (0.12, 0.12, 15, 22)]
    for i, (tx, tz, hh, ln) in enumerate(tubes):
        sx0, sy0 = p.P(tx, tz, hh)            # 尾端（靠近发射架）
        ex, ey = sx0 - int(round(ln * 0.58)), sy0 - int(round(ln * 0.84))   # 筒口（左上、抬高；倾角收窄，弹头完整留在 128px 画布内）
        # 尾焰区
        p.dot(sx0 + 2, sy0 - 1, GUN_D, 4, 4)
        p.line([(sx0, sy0), (ex, ey)], GUN_D, 9)
        p.line([(sx0, sy0 - 1), (ex, ey - 1)], OLIVE if i < 2 else OLIVE_S, 6)
        p.line([(sx0 - 1, sy0 - 3), (ex - 1, ey - 3)], OLIVE_L, 2)
        p.line([(sx0 + 1, sy0 + 2), (ex + 1, ey + 2)], OLIVE_D, 1)
        # 筒口
        p.d.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=C(GUN_S), outline=C(GUN_D))
        p.d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill=C(GUN_D))
        # 弹头（红/白尖锥）
        if not (p.dmg and i in (1, 3)):
            p.line([(ex - 2, ey - 2), (ex - 8, ey - 8)], GUN_D, 5)
            p.line([(ex - 2, ey - 3), (ex - 7, ey - 8)], RED if not p.dmg else RUST, 3)
            p.line([(ex - 3, ey - 6), (ex - 6, ey - 9)], WHITE, 1)
            p.dot(ex - 9, ey - 10, RED_D, 2, 2)
        else:
            p.line([(ex - 2, ey - 2), (ex - 6, ey - 4)], CHAR, 4)
            p.flame(ex - 7, ey - 5, 1)
        # 箍带
        for f in (0.3, 0.65):
            mx = int(sx0 + (ex - sx0) * f); my = int(sy0 + (ey - sy0) * f)
            p.line([(mx - 3, my + 3), (mx + 3, my - 2)], GUN_S, 1)
    # 尾部支撑架
    p.line([p.P(-0.08, 0.0, 24), p.P(-0.08, 0.12, 16)], GUN_L, 2)
    p.line([p.P(0.08, 0.0, 24), p.P(0.08, 0.12, 16)], GUN_L, 2)
    # 跟踪雷达（右侧后方小天线）
    p.prism(0.2, 0.36, -0.42, -0.26, 6, 14, *cols_for(p, "gun_d"), outline=GUN_D, edge_hi=False)
    rx, ry = p.P(0.27, -0.34, 26)
    p.line([p.P(0.27, -0.34, 14), (rx, ry)], GUN_S, 2)
    p.dish(rx, ry, 10, 7, -18, face=CEM_H, accent=A["b"], broken=p.dmg)
    # 基座侧警示灯
    lx, ly = p.P(-0.36, 0.36, 12)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    p.wall_rect_sw(-0.34, -0.12, 0.36, 8, 14, GUN_S); p.wall_rect_sw(-0.31, -0.15, 0.36, 10, 13, GUN_D)
    if p.dmg:
        p.hole(*p.P(-0.12, -0.22, 31), 13, 8, seed=3)
        p.hole(*p.P(0.2, -0.1, 32), 6, 5, seed=6)
        damage_wall_sw(p, -0.34, 0.3, -0.02, 15, 29, seed=8)
        p.hole(*p.P(0.27, -0.34, 26), 6, 5, seed=9)
        p.smoke(p.P(-0.1, -0.15, 32)[0], p.P(-0.1, -0.15, 32)[1], 26, 6, 4.5, 130, seed=2, wind=4)
        p.smoke(p.P(0.05, 0.1, 24)[0], p.P(0.05, 0.1, 24)[1], 16, 4, 3, 90, seed=5, wind=2)
        p.embers(*p.P(-0.05, -0.1, 30), 16, 9, 10, seed=4)


def b_radar(p):
    """雷达站 — 高塔桁架 + 大型抛物面天线 + 设备机柜。"""
    A = p.A
    # 基座 + 机柜
    p.prism(-0.44, 0.44, -0.44, 0.44, 0, 7, *cols_for(p, "cem_m"), outline=CEM_D)
    p.prism(-0.44, -0.04, 0.1, 0.44, 7, 24, *cols_for(p, "olive"), outline=OLIVE_D)
    p.wall_rect_sw(-0.4, -0.32, 0.44, 10, 21, GUN_D)
    for i in range(3):
        p.dot(*p.P(-0.37, 0.44, 19 - i * 3), A["b"] if not p.dmg else CHAR, 2, 2)
    p.wall_rect_se(0.16, 0.36, -0.04, 12, 17, GUN_D)
    for i in range(2):
        p.band_se(0.18, 0.34, -0.04, 16 - i * 2.5, GUN_L)
    hazard_sw(p, -0.44, -0.04, 0.44, 7, 2)
    p.sandbags([(0.05, 0.36), (0.18, 0.4), (0.3, 0.36), (0.4, 0.28)], 8)
    # 塔基平台
    p.prism(0.02, 0.28, -0.42, -0.2, 7, 11, *cols_for(p, "cem_d"), outline=CEM_D, edge_hi=False)
    # 桁架塔：两可见主腿（前面 bottom 顶点区域左右两根） + 斜撑
    leg0 = (0.12, 0.12)   # 前腿（画面最下）
    legL = (-0.16, 0.12)
    legR = (0.12, -0.16)
    base_h, top_h = 10, 62
    # 后腿（细、暗）也画一根
    p.line([p.P(leg0[0], leg0[1], base_h), p.P(0.0, 0.0, top_h)], GUN_D, 3)
    # 左右主腿（透视收分到中心塔顶）
    for (lx, lz), col in ((legL, GUN_L), (legR, GUN_S)):
        a = p.P(lx, lz, base_h); b = p.P(0.0, 0.0, top_h)
        p.line([a, b], GUN_D, 4)
        p.line([a, b], col, 2)
    # 交叉斜撑（上下两段）
    tiers = 4
    for i in range(tiers):
        f0, f1 = i / tiers, (i + 1) / tiers
        def lerp(pair, f):
            x = pair[0][0] + (0.0 - pair[0][0]) * f
            z = pair[0][1] + (0.0 - pair[0][1]) * f
            h = base_h + (top_h - base_h) * f
            return p.P(x, z, h)
        a0, a1 = lerp((legL, legR), f0), lerp((legL, legR), f1)
        p.line([a0, a1], GUN_L, 1)
        b0 = lerp((legL, legR), f0); b1 = lerp((legR, legL), f1)
        p.line([b0, b1], GUN_S, 1)
        c0 = lerp((legL, legR), f0); c1 = lerp((leg0, legR), f1)
        p.line([lerp((leg0, legR), f0), lerp((legL, legR), f1)], GUN_S, 1)
    # 顶端平台 + 回转台
    p.prism(-0.16, 0.16, -0.16, 0.16, top_h, top_h + 5, *cols_for(p, "cem_m"), outline=CEM_D)
    p.prism(-0.09, 0.09, -0.09, 0.09, top_h + 5, top_h + 12, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    # 大抛物面天线（朝左上）
    dx, dy = p.P(0, 0, top_h + 36)
    p.line([p.P(0, 0, top_h + 12), (dx, dy + 8)], GUN_L, 3)
    p.dish(dx, dy, 23, 17, -26, face=CEM_H, accent=A["b"], broken=p.dmg)
    # 馈源光 + 信号弧
    if not p.dmg:
        for rr, a in ((27, 90), (34, 55)):
            p.d.arc([dx - rr, dy - rr, dx + rr, dy + rr], 300, 350, fill=(0, 200, 220, a), width=1)
    # 塔顶警示灯/避雷针
    p.antenna(0.1, -0.12, top_h + 5, 22, GUN_L, RED if not p.dmg else GUN_S, dead=p.dmg)
    # 塔身线缆
    p.line([p.P(-0.04, 0.1, 16), p.P(-0.02, 0.03, top_h + 2)], GUN_D, 1)
    p.line([p.P(-0.04, 0.1, 16), p.P(-0.02, 0.03, top_h + 2)], GUN_S, 1)
    # 基座前小灯
    lx, ly = p.P(0.36, 0.36, 9)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    if p.dmg:
        # 天线破口 + 塔架弯折 + 断电缆 + 烟
        p.hole(*p.P(-0.04, 0.04, top_h - 24), 8, 10, seed=3)
        p.line([p.P(-0.16, 0.1, 22), p.P(-0.1, 0.08, 36), p.P(-0.02, 0.04, 48)], GUN_D, 4)
        p.line([p.P(-0.16, 0.1, 22), p.P(-0.1, 0.08, 36)], GUN_S, 1)
        p.line([p.P(0.02, 0.02, 40), p.P(0.1, 0.2, 28), p.P(0.16, 0.3, 22)], GUN_D, 1)
        p.flame(*p.P(0.1, 0.2, 28), 1)
        p.hole(*p.P(-0.24, 0.3, 24), 8, 8, seed=4)
        p.scorch([p.P(-0.44, 0.44, 22), p.P(-0.06, 0.44, 22), p.P(-0.06, 0.44, 7), p.P(-0.44, 0.44, 7)], seed=2, alpha=110)
        p.smoke(dx - 4, dy - 6, 30, 6, 5, 130, seed=3, wind=5)
        p.smoke(*p.P(-0.24, 0.3, 24), 18, 4, 3.2, 95, seed=7, wind=3)
        p.embers(dx, dy, 15, 12, 9, seed=6)


def b_power_plant(p):
    """发电厂 — 涡轮机房 + 双冷却烟囱 + 青色能量导管 + 变压器。"""
    A = p.A
    p.prism(-0.46, 0.46, -0.44, 0.4, 0, 5, *cols_for(p, "cem_d"), outline=CEM_D)
    # 后部主机房
    top, sw, se = cols_for(p, "cem_m")
    p.prism(-0.4, 0.4, -0.4, 0.1, 5, 31, top, sw, se, outline=CEM_D)
    # 屋顶绿色压条 + 涡轮通风带
    p.slab(-0.34, 0.34, -0.34, 0.04, 31, 34, *cols_for(p, "olive"), outline=OLIVE_D)
    camo_top(p, -0.32, 0.32, -0.32, 0.02, 34, cols=(OLIVE_S, OLIVE), n=3, seed=2)
    roof_vents(p, [(-0.26, -0.18, 0.16, 0.12, 5), (0.06, -0.2, 0.16, 0.12, 5)], 34, GUN_L)
    # 侧墙分块 + 高窗
    for xx in (-0.4, -0.2, 0.0, 0.2):
        p.seam_sw(xx, 0.1, 5, 31, CEM_S)
    for i, xx in enumerate((-0.34, -0.13, 0.08, 0.27)):
        p.window_sw(xx, xx + 0.1, 0.1, 20, 26, lit=(not p.dmg and i in (0, 2, 3)))
    p.band_sw(-0.4, 0.4, 0.1, 15, A["d"] if not p.dmg else GUN_S, 2)
    p.band_sw(-0.4, 0.4, 0.1, 13, A["b"] if not p.dmg else GUN_S, 1)
    # 前部发电机房（较低）
    top2, sw2, se2 = cols_for(p, "olive")
    p.prism(-0.36, 0.36, 0.1, 0.34, 5, 21, top2, sw2, se2, outline=OLIVE_D)
    # 门 + 散热格栅
    p.wall_rect_sw(-0.22, -0.08, 0.34, 6, 18, GUN_D)
    p.wall_rect_sw(-0.19, -0.11, 0.34, 8, 17, GUN_S)
    for i in range(4):
        p.band_sw(-0.16, -0.14, 0.34, 15 - i * 2.2, GUN_L)
    p.wall_rect_sw(0.02, 0.28, 0.34, 11, 18, CEM_S)
    for i in range(5):
        p.band_sw(0.04, 0.26, 0.34, 17 - i * 1.6, GUN_D)
    hazard_sw(p, -0.36, 0.36, 0.34, 5, 2)
    # 变压器组（右前角）
    p.prism(0.26, 0.42, 0.26, 0.42, 5, 14, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    for zz in (0.29, 0.35, 0.39):
        p.line([p.P(0.28, zz, 14), p.P(0.28, zz, 19)], GUN_L, 1)
        p.line([p.P(0.31, zz, 14), p.P(0.31, zz, 19)], GUN_S, 1)
    # 双冷却烟囱（后排）
    for i, (cx, cz) in enumerate(((-0.26, -0.3), (0.24, -0.3))):
        if p.dmg and i == 0:
            ex, eyt, rx, ry, eyb = p.cyl(cx, cz, 0.095, 34, 44, CEM, CEM_L, outline=CEM_D)
            # 断口锯齿
            p.poly([(ex - rx, eyt), (ex - rx * 0.5, eyt - 3), (ex, eyt + 1), (ex + rx * 0.5, eyt - 2), (ex + rx, eyt + 1), (ex + rx, eyt + 6), (ex - rx, eyt + 6)], CHAR2, outline=CHAR)
            p.d.ellipse([ex - rx + 2, eyt + 1, ex + rx - 2, eyt + 7], fill=CHAR)
            p.flame(ex - 2, eyt - 1, 1)
        else:
            ex, eyt, rx, ry, eyb = p.cyl(cx, cz, 0.095, 34, 53, CEM, CEM_H, outline=CEM_D, rings=[(0.28, A["b"] if not p.dmg else GUN_S, 1), (0.72, CEM_S, 1)])
            p.d.ellipse([ex - rx + 2, eyt - ry + 1, ex + rx - 2, eyt + ry - 1], fill=C(CHAR2))
            if not p.dmg:
                p.d.ellipse([ex - rx + 4, eyt - 1, ex + rx - 4, eyt + ry - 2], fill=C(A["d"]))
    # 烟囱间连接管
    p.line([p.P(-0.16, -0.3, 46), p.P(0.14, -0.3, 46)], GUN_L, 2)
    p.line([p.P(-0.16, -0.3, 44), p.P(0.14, -0.3, 44)], GUN_D, 1)
    # 能量塔/电塔
    p.antenna(0.33, -0.34, 30, 18, GUN_L, A["b"], dead=p.dmg)
    lx, ly = p.P(0.2, 0.34, 24)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    if not p.dmg:
        p.glow(*p.P(0.16, 0.34, 15), A["b"], 5, 55)
        p.dot(*p.P(0.16, 0.34, 15), A["h"], 2, 2)
    if p.dmg:
        p.hole(*p.P(0.02, -0.08, 34), 20, 10, seed=2)
        p.hole(*p.P(-0.2, -0.22, 34), 12, 7, seed=5)
        p.hole(*p.P(-0.12, 0.1, 26), 22, 14, seed=3)   # 机房破口
        p.hole(*p.P(0.16, 0.34, 16), 9, 9, seed=6)
        damage_wall_sw(p, -0.4, 0.4, 0.1, 5, 30, seed=7)
        p.smoke(p.P(-0.1, -0.06, 30)[0], p.P(-0.1, -0.06, 30)[1], 34, 7, 5.5, 135, seed=4, wind=5)
        p.smoke(p.P(-0.26, -0.3, 44)[0], p.P(-0.26, -0.3, 44)[1], 20, 4, 3.5, 100, seed=8, wind=2)
        p.embers(*p.P(-0.08, 0.12, 22), 18, 10, 12, seed=5)


def b_barracks(p):
    """兵营 — 长条营房 + 坡屋顶 + 门窗 + 旗杆 + 沙袋。"""
    A = p.A
    p.prism(-0.46, 0.46, -0.4, 0.34, 0, 4, *cols_for(p, "cem_d"), outline=CEM_D)
    # 主墙
    top, sw, se = cols_for(p, "cem")
    p.prism(-0.42, 0.42, -0.36, 0.2, 4, 20, top, sw, se, outline=CEM_D)
    # 屋顶（双层：下檐 + 屋脊）
    t2, s2, e2 = cols_for(p, "olive")
    p.prism(-0.46, 0.46, -0.4, 0.24, 20, 24, t2, s2, e2, outline=OLIVE_D)
    p.prism(-0.4, 0.4, -0.22, 0.04, 24, 30, sh(t2, 1.06), s2, e2, outline=OLIVE_S, edge_hi=False)
    camo_top(p, -0.36, 0.36, -0.2, 0.02, 30, cols=(OLIVE_S, "#6d694e"), n=3, seed=1)
    # 屋顶通风器 + 空调外机
    p.prism(-0.05, 0.1, -0.14, -0.04, 30, 35, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    p.line([p.P(0.01, -0.09, 35), p.P(0.04, -0.09, 35)], GUN_L, 1)
    # 墙面分块缝 + 砖缝
    for xx in (-0.42, -0.21, 0.0, 0.21):
        p.seam_sw(xx, 0.2, 4, 20, CEM_S)
    p.band_sw(-0.42, 0.42, 0.2, 9, CEM_S)
    # 窗（3 扇，青色暖光）
    for i, xx in enumerate((-0.35, -0.16, 0.03)):
        p.window_sw(xx, xx + 0.11, 0.2, 12, 17, lit=(not p.dmg or i == 0))
    # 右侧入口门 + 雨棚
    p.wall_rect_sw(0.24, 0.36, 0.2, 4, 15, GUN_D)
    p.wall_rect_sw(0.26, 0.34, 0.2, 5, 14, GUN_S)
    p.dot(*p.P(0.32, 0.2, 11), A["h"] if not p.dmg else GUN_L, 1, 1)
    p.prism(0.2, 0.4, 0.2, 0.32, 15, 17, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    lx, ly = p.P(0.3, 0.32, 15)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    # SE 墙：小窗 + 管槽
    p.window_se(-0.26, -0.14, 0.42, 12, 17, lit=not p.dmg)
    p.window_se(-0.06, 0.06, 0.42, 12, 17, lit=not p.dmg)
    p.wall_rect_se(0.06, 0.14, 0.42, 4, 20, GUN_S)
    # 旗杆（右后）：青蓝/红方旗
    fx, fy = p.P(-0.34, -0.3, 24)
    topy = fy - 30
    p.line([(fx, fy), (fx, topy)], GUN_L, 2)
    p.poly([(fx + 1, topy + 2), (fx + 14, topy + 5), (fx + 10, topy + 9), (fx + 14, topy + 13), (fx + 1, topy + 13)], A["b"] if not p.dmg else RUST, outline=A["d"])
    if not p.dmg:
        p.line([(fx + 4, topy + 6), (fx + 9, topy + 7)], A["h"], 1)
    # 沙袋 + 军箱
    p.sandbags([(-0.42, 0.3), (-0.3, 0.36), (-0.18, 0.36), (0.08, 0.36), (0.14, 0.26)], 9)
    p.crate(0.26, 0.34, 4, 0.12, SAND_D, label=False)
    # 门牌 "B-02"
    p.text_flat(p.P(-0.36, 0.2, 18)[0] + 2, p.P(-0.36, 0.2, 18)[1] - 2, "B-02", A["h"] if not p.dmg else CEM_S, s=1)
    if p.dmg:
        p.hole(*p.P(-0.14, -0.06, 30), 20, 11, seed=2)
        p.hole(*p.P(-0.05, 0.2, 15), 12, 9, seed=4)
        p.hole(*p.P(0.25, 0.2, 10), 10, 9, seed=6)
        damage_wall_sw(p, -0.42, 0.12, 0.2, 4, 20, seed=7)
        p.scorch([p.P(-0.46, 0.24, 24), p.P(-0.06, 0.24, 24), p.P(-0.06, -0.4, 24), p.P(-0.46, -0.4, 24)], seed=2, alpha=140)
        # 烧焦垂落的旗
        p.line([(fx, topy + 6), (fx + 5, topy + 12), (fx + 2, topy + 18)], RUST, 2)
        p.crate(0.3, 0.3, 4, 0.1, SAND_D, label=False)
        p.smoke(p.P(-0.12, -0.04, 28)[0], p.P(-0.12, -0.04, 28)[1], 24, 5, 4.2, 125, seed=3, wind=4)
        p.embers(*p.P(0.02, 0.12, 16), 16, 9, 9, seed=8)


def b_depot(p):
    """补给仓库 — 大仓库 + 卷帘门 + 天窗 + 货箱堆 + 吊轨。"""
    A = p.A
    p.prism(-0.46, 0.46, -0.44, 0.4, 0, 4, *cols_for(p, "cem_d"), outline=CEM_D)
    # 后部主仓
    top, sw, se = cols_for(p, "cem_m")
    p.prism(-0.42, 0.42, -0.4, 0.1, 4, 28, top, sw, se, outline=CEM_D)
    # 屋顶：橄榄绿波纹 + 天窗
    p.slab(-0.44, 0.44, -0.42, 0.12, 28, 31, *cols_for(p, "olive"), outline=OLIVE_D)
    for i, xx in enumerate((-0.38, -0.28, -0.18, 0.3, 0.38)):
        p.line([p.P(xx, -0.4, 31), p.P(xx, 0.1, 31)], OLIVE_S, 1)
    for i, (xa, za) in enumerate(((-0.12, -0.28), (0.06, -0.28), (-0.12, -0.12), (0.06, -0.12))):
        lit = (not p.dmg) or i == 0
        col = GLASS if lit else GLASS_D
        p.poly([p.P(xa, za, 31.2), p.P(xa + 0.14, za, 31.2), p.P(xa + 0.14, za + 0.12, 31.2), p.P(xa, za + 0.12, 31.2)], col, outline=GUN_D)
        if lit:
            p.line([p.P(xa + 0.03, za + 0.03, 31.2), p.P(xa + 0.11, za + 0.03, 31.2)], GLASS_H)
    # 前部装卸棚（低）
    top2, sw2, se2 = cols_for(p, "olive")
    p.prism(-0.4, 0.4, 0.1, 0.32, 4, 19, top2, sw2, se2, outline=OLIVE_D)
    p.slab(-0.42, 0.42, 0.08, 0.36, 19, 21, sh(OLIVE_L, 1.04), OLIVE_L, sh(OLIVE_L, 0.74), outline=OLIVE_D)
    # 卷帘门（SW 面 z=0.36）
    p.wall_rect_sw(-0.28, 0.18, 0.36, 4, 18, GUN_D)
    p.wall_rect_sw(-0.25, 0.15, 0.36, 5, 17, GUN_L)
    for i in range(6):
        p.band_sw(-0.25, 0.15, 0.36, 6 + i * 2, GUN_S)
    hazard_sw(p, -0.4, -0.3, 0.36, 4, 5)
    hazard_sw(p, 0.2, 0.4, 0.36, 4, 5)
    # 提升机导轨 + 吊钩
    p.line([p.P(-0.28, 0.36, 22), p.P(0.18, 0.36, 22)], GUN_D, 3)
    p.line([p.P(-0.28, 0.36, 22), p.P(0.18, 0.36, 22)], GUN_L, 1)
    p.line([p.P(-0.05, 0.36, 22), p.P(-0.05, 0.36, 12)], GUN_D, 2)
    p.dot(*p.P(-0.05, 0.36, 11), GUN_L, 3, 2)
    # 屋顶编号 "D-04" + 信标
    p.text_top(-0.3, -0.34, 31.3, "D-04", A["h"] if not p.dmg else CEM_S, sx=0.028, sz=0.038)
    p.antenna(0.34, -0.34, 31, 16, GUN_L, A["b"], dead=p.dmg)
    # 货箱堆（前右）+ 油桶
    p.crate(0.24, 0.26, 4, 0.16, SAND, label=True)
    p.crate(0.24, 0.26, 4 + 0.16 * 30, 0.13, OLIVE_L, label=False)
    p.crate(0.36, 0.18, 4, 0.12, OLIVE, label=False)
    p.cyl(0.36, 0.37, 0.05, 4, 15, GUN, GUN_L, outline=GUN_D, rings=[(0.5, A["b"] if not p.dmg else GUN_S, 1)])
    if not p.dmg:
        lx, ly = p.P(0.36, 0.36, 20)
        p.lamp(lx, ly, A["b"], 1)
    if p.dmg:
        p.hole(*p.P(0.12, -0.16, 31), 20, 9, seed=2)
        p.hole(*p.P(-0.22, -0.16, 31), 10, 6, seed=5)
        p.hole(*p.P(-0.16, 0.1, 22), 18, 12, seed=3)
        damage_wall_sw(p, -0.4, 0.4, 0.1, 4, 26, seed=4)
        # 倒坍门
        p.poly([p.P(-0.25, 0.36, 15), p.P(0.15, 0.36, 15), p.P(0.1, 0.36, 5), p.P(-0.18, 0.36, 5)], CHAR)
        p.poly([p.P(-0.2, 0.36, 14), p.P(-0.1, 0.36, 14), p.P(-0.14, 0.36, 8), p.P(-0.24, 0.36, 8)], GUN_S)
        # 散落货箱
        p.crate(0.18, 0.34, 4, 0.13, SAND_D, label=False)
        p.line([p.P(0.37, 0.3, 10), p.P(0.42, 0.34, 5)], GUN_L, 2)
        p.smoke(p.P(0.0, -0.12, 30)[0], p.P(0.0, -0.12, 30)[1], 30, 6, 5, 130, seed=2, wind=5)
        p.smoke(p.P(-0.2, 0.05, 22)[0], p.P(-0.2, 0.05, 22)[1], 16, 4, 3.2, 90, seed=6, wind=3)
        p.embers(*p.P(-0.1, 0.0, 24), 18, 9, 11, seed=7)


def b_repair_bay(p):
    """维修站 — 维修车间 + 敞开式服务舱 + 龙门吊 + 警示条纹。"""
    A = p.A
    p.prism(-0.46, 0.46, -0.44, 0.4, 0, 4, *cols_for(p, "cem_d"), outline=CEM_D)
    # 主车间（左后）
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.42, 0.12, -0.4, 0.18, 4, 26, top, sw, se, outline=OLIVE_D)
    # 顶棚设备 + 迷彩 + 标志
    camo_top(p, -0.38, 0.08, -0.36, 0.14, 26, cols=(OLIVE_S, "#6d694e"), n=4, seed=2)
    roof_vents(p, [(-0.34, -0.32, 0.16, 0.1, 4), (-0.1, -0.32, 0.14, 0.1, 4)], 26, GUN_L)
    p.text_top(-0.32, -0.14, 26, "R-03", A["h"] if not p.dmg else CEM_S, sx=0.026, sz=0.036)
    # 服务舱（右前，敞开）：立柱 + 顶梁 + 内部暗舱 + 青色工作灯
    # 舱内暗背景
    p.poly([p.P(0.14, 0.18, 24), p.P(0.42, 0.18, 24), p.P(0.42, 0.18, 4), p.P(0.14, 0.18, 4)], "#0c1418")
    p.poly([p.P(0.14, -0.36, 24), p.P(0.14, 0.18, 24), p.P(0.14, 0.18, 4), p.P(0.14, -0.36, 4)], "#0c1418")
    # 舱内待修设备（引擎/车体）
    p.prism(0.18, 0.34, -0.14, 0.04, 5, 14, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    p.line([p.P(0.2, 0.0, 14), p.P(0.32, -0.1, 14)], GUN_L, 2)
    p.dot(*p.P(0.26, -0.04, 14), A["h"], 2, 1)
    # 服务舱立柱
    for (xx, zz) in ((0.42, -0.38), (0.42, 0.18), (0.14, 0.2)):
        p.prism(xx - 0.025, xx + 0.025, zz - 0.025, zz + 0.025, 4, 24, CEM_L, CEM, sh(CEM, 0.74), outline=CEM_D, edge_hi=False)
    # 舱顶
    p.slab(0.1, 0.46, -0.42, 0.22, 24, 28, *cols_for(p, "cem"), outline=CEM_D)
    hazard_sw(p, 0.1, 0.46, 0.22, 24, 3)
    hazard_se(p, -0.42, 0.22, 0.46, 24, 3)
    # 舱顶条纹 + 灯
    for i in range(3):
        p.line([p.P(0.16 + i * 0.09, 0.2, 28), p.P(0.2 + i * 0.09, 0.0, 28)], GUN_S, 1)
    lx, ly = p.P(0.3, 0.2, 25)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    if not p.dmg:
        p.glow(*p.P(0.3, 0.18, 23), A["b"], 4, 70)
    # 龙门吊：立柱 + 横梁 + 吊钩（跨过服务舱前）
    for (xx, zz) in ((0.44, 0.34), (-0.4, 0.3)):
        p.prism(xx - 0.03, xx + 0.03, zz - 0.03, zz + 0.03, 4, 34, GUN_L, GUN, sh(GUN, 0.74), outline=GUN_D, edge_hi=False)
    p.prism(-0.42, 0.46, 0.3, 0.37, 34, 38, GUN_H, GUN_L, sh(GUN_L, 0.74), outline=GUN_D, edge_hi=False)
    for i in range(7):
        xx = -0.36 + i * 0.11
        p.dot(*p.P(xx, 0.335, 36), AMBER if not p.dmg else GUN_S, 2, 2)
    # 吊索 + 吊钩
    p.line([p.P(0.2, 0.335, 34), p.P(0.2, 0.335, 21)], GUN_D, 1)
    p.line([p.P(0.2, 0.335, 21), p.P(0.17, 0.335, 18)], GUN_L, 2)
    p.dot(*p.P(0.16, 0.335, 17), GUN_L, 3, 2)
    # 前线缆 + 气瓶 + 工具板
    p.line([p.P(-0.36, 0.18, 20), p.P(-0.36, 0.32, 17), p.P(-0.3, 0.38, 6)], A["b"] if not p.dmg else GUN_S, 1)
    p.cyl(0.42, 0.34, 0.04, 4, 16, A["d"] if not p.dmg else GUN_S, A["b"] if not p.dmg else GUN_L, outline=GUN_D)
    # 主墙窗 + 卷帘小门
    p.window_sw(-0.32, -0.2, 0.18, 14, 20, lit=not p.dmg)
    p.window_sw(-0.14, -0.02, 0.18, 14, 20, lit=(not p.dmg))
    p.wall_rect_se(-0.3, -0.16, 0.12, 6, 14, GUN_S)
    for i in range(4):
        p.band_se(-0.3, -0.16, 0.12, 13 - i * 2, GUN_D)
    if p.dmg:
        # 龙门吊倾覆：横梁右端塌落
        p.line([p.P(-0.42, 0.34, 36), p.P(-0.05, 0.34, 38), p.P(0.3, 0.34, 22)], GUN_D, 4)
        p.line([p.P(-0.42, 0.34, 37), p.P(-0.05, 0.34, 39)], GUN_L, 1)
        p.line([p.P(0.3, 0.34, 22), p.P(0.46, 0.34, 6)], GUN_D, 3)
        p.flame(0.46, 0.34, 0) if False else p.flame(*p.P(0.44, 0.34, 7), 1)
        p.hole(*p.P(-0.16, -0.12, 26), 22, 12, seed=2)
        p.hole(*p.P(0.28, -0.1, 28), 12, 7, seed=4)
        p.hole(*p.P(0.14, 0.18, 16), 12, 15, seed=5)
        damage_wall_sw(p, -0.42, 0.1, 0.18, 4, 24, seed=6)
        p.scorch([p.P(0.14, 0.22, 26), p.P(0.44, 0.22, 26), p.P(0.44, 0.22, 4), p.P(0.14, 0.22, 4)], seed=3, alpha=150)
        p.smoke(p.P(0.0, -0.1, 26)[0], p.P(0.0, -0.1, 26)[1], 28, 6, 4.8, 130, seed=2, wind=4)
        p.smoke(p.P(0.28, 0.12, 20)[0], p.P(0.28, 0.12, 20)[1], 18, 4, 3.4, 95, seed=5, wind=3)
        p.embers(*p.P(0.26, 0.1, 18), 16, 10, 10, seed=9)


def b_extractor(p):
    """能量采集井 — 圆形钻井平台 + 青色能量井口 + 井架 + 储罐。"""
    A = p.A
    # 圆形平台（用八边形近似）
    pts = []
    for i in range(8):
        a = math.pi / 8 + i * math.pi / 4
        pts.append(p.P(0.44 * math.cos(a), 0.44 * math.sin(a), 0))
    top = []
    for i in range(8):
        a = math.pi / 8 + i * math.pi / 4
        top.append(p.P(0.44 * math.cos(a), 0.44 * math.sin(a), 7))
    # 侧壁（只画下半圈可见部分）：简单按多边形侧面填充
    p.poly([top[0], top[1], pts[1], pts[0]], CEM_S)
    p.poly([top[1], top[2], pts[2], pts[1]], CEM)
    p.poly([top[2], top[3], pts[3], pts[2]], CEM_L)
    p.poly([top[3], top[4], pts[4], pts[3]], CEM_L)
    p.poly([top[4], top[5], pts[5], pts[4]], CEM)
    p.poly([top[5], top[6], pts[6], pts[5]], CEM_S)
    p.poly([top[6], top[7], pts[7], pts[6]], CEM_S)
    p.poly(top, CEM_L, outline=CEM_D)
    # 平台环形警示圈
    ring = [p.P(0.36 * math.cos(a), 0.36 * math.sin(a), 7.2) for a in [i * math.pi / 8 for i in range(16)]]
    p.line(ring + [ring[0]], CEM_H, 1)
    # 中央井口：金属环 + 发光能量核心
    ex, ey = p.P(0, 0, 7.4)
    for rr, col in ((15, GUN_D), (12, GUN_L), (9, CHAR2)):
        p.d.ellipse([ex - rr, ey - rr // 2, ex + rr, ey + rr // 2], fill=C(col))
    if not p.dmg:
        for rr, col in ((7, "#0a5d74"), (5, "#12b6d4"), (3, "#8ff6ff"), (1, WHITE)):
            p.d.ellipse([ex - rr, ey - rr // 2, ex + rr, ey + rr // 2], fill=C(col))
        p.glow(ex, ey, A["b"], 14, 70)
        p.glow(ex, ey, A["h"], 8, 90)
    else:
        for rr, col in ((7, "#2a1f1c"), (5, "#4a2a1e"), (3, EMBER), (1, EMBER_H)):
            p.d.ellipse([ex - rr, ey - rr // 2, ex + rr, ey + rr // 2], fill=C(col))
        p.glow(ex, ey, EMBER, 12, 70)
    # 井架（四腿收分塔）
    apex_h = 64
    legs = [(-0.3, 0.26, GUN_L), (0.3, 0.16, GUN_S), (0.06, 0.3, GUN_L), (0.3, -0.3, GUN_D)]
    # 后腿先画
    p.line([p.P(0.3, -0.3, 7), p.P(0.02, -0.04, apex_h)], GUN_D, 2)
    for (lx, lz, col) in ((-0.3, 0.26, GUN_S), (0.3, 0.16, GUN_L), (0.06, 0.3, GUN_L)):
        a = p.P(lx, lz, 7); b = p.P(0.02, -0.04, apex_h)
        p.line([a, b], GUN_D, 3)
        p.line([a, b], col, 1)
    # 横撑（3 层）
    for i in range(1, 4):
        f = i / 4.0
        def legp(lx, lz, f=f):
            return p.P(lx + (0.02 - lx) * f, lz + (-0.04 - lz) * f, 7 + (apex_h - 7) * f)
        p.line([legp(-0.3, 0.26), legp(0.06, 0.3)], GUN_L, 1)
        p.line([legp(0.06, 0.3), legp(0.3, 0.16)], GUN_S, 1)
        p.line([legp(-0.3, 0.26), legp(0.3, 0.16)], GUN_S, 1)
    # 天车滑轮 + 钻杆/能量缆
    axp, ayp = p.P(0.02, -0.04, apex_h)
    p.d.ellipse([axp - 4, ayp - 4, axp + 4, ayp + 4], fill=C(GUN_S), outline=C(GUN_D))
    p.d.ellipse([axp - 2, ayp - 2, axp + 2, ayp + 2], fill=C(A["b"] if not p.dmg else EMBER))
    p.line([(axp, ayp + 3), p.P(0.02, 0.0, 16)], A["b"] if not p.dmg else RUST, 2)
    p.line([p.P(0.02, 0.0, 34), p.P(0.02, 0.02, 24)], GUN_D, 3)
    # 顶部警示灯
    p.antenna(0.06, -0.08, apex_h + 2, 10, GUN_L, A["b"], dead=p.dmg)
    # 右侧储罐
    ex2, eyt2, rx2, ry2, eyb2 = p.cyl(0.34, 0.28, 0.075, 7, 26, CEM, CEM_H, outline=CEM_D, rings=[(0.45, A["b"] if not p.dmg else GUN_S, 1)])
    p.wall_rect_sw(0.36, 0.44, 0.4, 8, 14, GUN_S) if False else None
    # 管道：井口 -> 储罐
    p.line([p.P(0.1, 0.1, 11), p.P(0.24, 0.22, 14), p.P(0.3, 0.27, 16)], GUN_D, 3)
    p.line([p.P(0.1, 0.1, 11), p.P(0.24, 0.22, 14)], GUN_L, 1)
    if not p.dmg:
        p.dot(*p.P(0.2, 0.18, 13), A["h"], 2, 1)
    # 平台前角警示灯
    lx, ly = p.P(-0.3, 0.3, 9)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    if p.dmg:
        # 井架断裂倾斜：右半段倒向一侧
        p.line([p.P(0.02, -0.04, 36), p.P(0.16, 0.08, 44), p.P(0.38, 0.3, 30), p.P(0.46, 0.4, 12)], GUN_D, 4)
        p.line([p.P(0.16, 0.08, 45), p.P(0.38, 0.3, 31)], GUN_L, 1)
        p.line([p.P(0.38, 0.3, 30), p.P(0.46, 0.4, 12)], GUN_D, 4)
        p.flame(*p.P(0.44, 0.38, 13), 1)
        # 储罐破口
        p.hole(*p.P(0.34, 0.28, 20), 10, 8, seed=4)
        p.scorch([p.P(-0.3, 0.34, 8), p.P(0.3, 0.34, 8), p.P(0.3, -0.1, 8), p.P(-0.3, -0.1, 8)], seed=2, alpha=120)
        p.crack([p.P(-0.24, 0.28, 7.4), p.P(-0.12, 0.18, 7.4), p.P(-0.06, 0.22, 7.4), p.P(0.02, 0.14, 7.4)], CHAR)
        p.smoke(ex + 2, ey - 10, 34, 7, 5.5, 135, seed=3, wind=4)
        p.embers(ex, ey, 16, 10, 12, seed=8)
        p.smoke(*p.P(0.3, 0.34, 24), 18, 4, 3.2, 95, seed=6, wind=3)


ONE_TYPES = [
    # id, name, nameZh, category, draw, top_alloc, tags
    ("turret", "MG Turret", "机枪塔", "defense", b_turret, 62, ["1x1", "anti-infantry", "defense"]),
    ("missile_turret", "SAM Site", "防空导弹阵地", "defense", b_missile_turret, 76, ["1x1", "anti-air", "defense"]),
    ("radar", "Radar Station", "雷达站", "support", b_radar, 102, ["1x1", "recon", "support"]),
    ("power_plant", "Power Plant", "发电厂", "support", b_power_plant, 74, ["1x1", "power", "support"]),
    ("barracks", "Barracks", "兵营", "infrastructure", b_barracks, 64, ["1x1", "infantry", "infrastructure"]),
    ("depot", "Supply Depot", "补给仓库", "logistics", b_depot, 60, ["1x1", "logistics", "storage"]),
    ("repair_bay", "Repair Bay", "维修站", "logistics", b_repair_bay, 66, ["1x1", "repair", "logistics"]),
    ("extractor", "Energy Extractor", "能量采集井", "economy", b_extractor, 92, ["1x1", "resource", "economy"]),
]


# ============================================================================
#  2×2 建筑（4 种）
# ============================================================================
def b_hq(p):
    """指挥中心 — 混凝土基座 + 主楼 + 入口门廊 + 指挥塔（玻璃控制室 + 卫通天线）。"""
    A = p.A
    # 大基座 + 台阶
    p.prism(-0.96, 0.96, -0.94, 0.94, 0, 10, *cols_for(p, "cem"), outline=CEM_D)
    p.line([p.P(-0.96, 0.94, 10), p.P(0.96, 0.94, 10)], CEM_H, 1)
    hazard_sw(p, -0.96, -0.55, 0.94, 1, 3); hazard_sw(p, 0.55, 0.96, 0.94, 1, 3)
    hazard_se(p, 0.55, 0.94, 0.96, 1, 3)
    # 基座分块缝 + 通风格栅
    for xx in (-0.7, -0.4, 0.4, 0.7):
        p.seam_sw(xx, 0.94, 0, 9, CEM_S)
    for zz in (-0.6, -0.2, 0.2, 0.6):
        p.seam_se(zz, 0.96, 0, 9, CEM_S)
    # 主楼（宽体，后缩）
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.76, 0.76, -0.8, 0.24, 10, 46, top, sw, se, outline=OLIVE_D)
    # 主楼立面：混凝土竖向壁柱 + 连续玻璃窗带（SW 面）
    for xx in (-0.76, -0.46, -0.16, 0.14, 0.44, 0.76):
        p.wall_rect_sw(xx - 0.035, xx + 0.035, 0.24, 10, 45, CEM_L if xx in (-0.76, 0.76) else cols_for(p, "cem")[0])
    p.window_sw(-0.42, 0.4, 0.24, 28, 38, lit=not p.dmg)
    # 窗带细分隔
    for xx in (-0.31, -0.2, -0.09, 0.02, 0.13, 0.24, 0.35):
        p.wall_rect_sw(xx - 0.012, xx + 0.012, 0.24, 28, 38, GUN_D)
    # 下层窗（小、暖光）
    for i, xx in enumerate((-0.68, 0.52)):
        p.window_sw(xx, xx + 0.13, 0.24, 17, 23, lit=(not p.dmg and i == 0))
    # SE 侧墙：通风格栅 + 管道
    for i in range(3):
        p.wall_rect_se(-0.62 + i * 0.26, -0.48 + i * 0.26, 0.76, 16, 26, GUN_S)
        for k in range(3):
            p.band_se(-0.61 + i * 0.26, -0.49 + i * 0.26, 0.76, 24 - k * 3, GUN_D)
    p.wall_rect_se(-0.74, -0.66, 0.76, 10, 44, CEM_S)
    # 屋顶：橄榄绿 + 迷彩 + 设备
    camo_top(p, -0.7, 0.7, -0.76, 0.2, 46, cols=(OLIVE_S, "#6f6a4e", OLIVE_H), n=7, seed=3)
    roof_vents(p, [(-0.66, -0.72, 0.2, 0.16, 6), (-0.4, -0.72, 0.2, 0.16, 6), (0.44, -0.72, 0.2, 0.16, 6), (0.44, -0.5, 0.16, 0.12, 4)], 46, GUN_L)
    # 屋顶围栏/护墙边
    for xx in (-0.72, -0.4, -0.08, 0.24, 0.56):
        p.dot(*p.P(xx, 0.2, 46.5), OLIVE_H, 1, 1)
    # 中央指挥塔（升高）
    tt, ts, te = cols_for(p, "cem_m")
    p.prism(-0.36, 0.36, -0.56, -0.04, 46, 72, tt, ts, te, outline=CEM_D)
    # 塔身玻璃控制室环带（SW + SE）
    p.window_sw(-0.32, 0.32, -0.04, 56, 66, lit=not p.dmg)
    for xx in (-0.21, -0.1, 0.01, 0.12, 0.23):
        p.wall_rect_sw(xx - 0.014, xx + 0.014, -0.04, 56, 66, GUN_D)
    p.window_se(-0.52, -0.08, 0.36, 56, 66, lit=not p.dmg)
    for zz in (-0.42, -0.32, -0.22, -0.12):
        p.wall_rect_se(zz - 0.014, zz + 0.014, 0.36, 56, 66, GUN_D)
    # 塔顶：装甲檐 + 设备 + 卫通天线 + 避雷桅杆 + 旗帜
    p.slab(-0.4, 0.4, -0.6, 0.0, 72, 75, *cols_for(p, "olive"), outline=OLIVE_D)
    p.prism(-0.16, 0.02, -0.4, -0.24, 75, 82, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    p.prism(0.1, 0.26, -0.36, -0.2, 75, 80, *cols_for(p, "gun_d"), outline=GUN_D, edge_hi=False)
    # 大卫星天线
    dx, dy = p.P(-0.24, -0.46, 86)
    p.line([p.P(-0.24, -0.46, 75), (dx, dy + 6)], GUN_L, 2)
    p.dish(dx, dy, 14, 10, -30, face=CEM_H, accent=A["b"], broken=p.dmg)
    # 主桅杆 + 灯
    p.antenna(0.2, -0.46, 75, 30, GUN_L, RED if not p.dmg else GUN_S, dead=p.dmg)
    # 旗杆（左后）
    fx, fy = p.P(-0.62, -0.6, 46)
    p.line([(fx, fy), (fx, fy - 34)], GUN_L, 2)
    p.poly([(fx + 1, fy - 32), (fx + 15, fy - 29), (fx + 11, fy - 25), (fx + 15, fy - 21), (fx + 1, fy - 21)], A["b"] if not p.dmg else RUST, outline=A["d"])
    # 入口门廊（前部，z=0.24..0.6）
    p.prism(-0.3, 0.3, 0.24, 0.58, 10, 28, *cols_for(p, "cem_m"), outline=CEM_D)
    p.wall_rect_sw(-0.14, 0.14, 0.58, 10, 24, GUN_D)
    p.wall_rect_sw(-0.1, 0.04, 0.58, 11, 23, GLASS if not p.dmg else GLASS_D)
    p.wall_rect_sw(0.05, 0.1, 0.58, 11, 23, GUN_S)
    p.line([p.P(0.0, 0.58, 11), p.P(0.0, 0.58, 23)], GUN_D, 1)
    # 门廊雨棚 + 亮条
    p.slab(-0.34, 0.34, 0.56, 0.7, 28, 31, sh(CEM_H, 1.04), CEM_L, sh(CEM_L, 0.74), outline=CEM_D)
    p.line([p.P(-0.3, 0.7, 31), p.P(0.3, 0.7, 31)], A["b"] if not p.dmg else GUN_S, 2)
    # "HQ" 标牌
    p.wall_rect_sw(-0.24, 0.24, 0.24, 39, 45, GUN_D)
    p.text_flat(*p.P(-0.2, 0.24, 45)[:1], 0) if False else None
    lx, ly = p.P(0.26, 0.58, 33)
    p.lamp(lx, ly, A["b"] if not p.dmg else CHAR2, 1)
    # 门廊台阶
    p.slab(-0.26, 0.26, 0.58, 0.68, 10, 8, CEM_L, CEM, sh(CEM, 0.74), outline=CEM_D)
    p.slab(-0.22, 0.22, 0.68, 0.78, 8, 6, CEM_L, CEM, sh(CEM, 0.74), outline=CEM_D)
    # 两侧沙袋工事（前角）
    p.sandbags([(-0.88, 0.84), (-0.74, 0.88), (-0.6, 0.88), (0.62, 0.86), (0.76, 0.86), (0.88, 0.78)], 11)
    # 基座角灯
    for (lx, lz) in ((-0.86, 0.86), (0.86, 0.86), (-0.86, 0.6)):
        if not p.dmg:
            p.lamp(*p.P(lx, lz, 11), A["b"], 1)
    if p.dmg:
        p.hole(*p.P(-0.14, -0.1, 75), 26, 10, seed=2)
        p.hole(*p.P(0.12, 0.24, 34), 26, 16, seed=3)
        p.hole(*p.P(-0.5, 0.24, 30), 18, 12, seed=5)
        damage_wall_sw(p, -0.76, 0.76, 0.24, 10, 45, seed=6)
        p.scorch([p.P(-0.36, -0.04, 72), p.P(0.36, -0.04, 72), p.P(0.26, -0.2, 72), p.P(-0.2, -0.2, 72)], seed=4, alpha=160)
        p.line([p.P(0.2, -0.46, 100), p.P(0.34, -0.4, 88), p.P(0.44, -0.3, 78)], GUN_D, 2)
        p.flame(*p.P(0.44, -0.3, 79), 1)
        p.line([(fx, fy), (fx, fy - 22)], GUN_D, 2)
        p.line([(fx, fy - 22), (fx + 6, fy - 8)], RUST, 2)
        # 门廊坍塌
        p.poly([p.P(-0.3, 0.7, 31), p.P(0.12, 0.7, 31), p.P(0.05, 0.62, 22), p.P(-0.2, 0.62, 24)], CHAR2)
        p.line([p.P(0.12, 0.7, 31), p.P(0.3, 0.6, 22), p.P(0.36, 0.56, 12)], CEM_L, 3)
        p.smoke(p.P(-0.1, -0.05, 76)[0], p.P(-0.1, -0.05, 76)[1], 42, 8, 6.5, 135, seed=2, wind=6)
        p.smoke(p.P(0.1, 0.14, 42)[0], p.P(0.1, 0.14, 42)[1], 26, 5, 4.5, 110, seed=4, wind=5)
        p.smoke(p.P(-0.5, 0.2, 30)[0], p.P(-0.5, 0.2, 30)[1], 18, 4, 3.4, 90, seed=7, wind=3)
        p.embers(*p.P(-0.1, 0.05, 38), 34, 14, 18, seed=8)
        p.embers(*p.P(0.1, -0.1, 70), 18, 8, 10, seed=9)


def b_factory(p):
    """战车工厂 — 大跨度拱顶厂房 + 巨型卷帘门 + 屋顶通风 + 前部停机坪（坦克剪影）。"""
    A = p.A
    # 混凝土坪
    p.prism(-0.96, 0.96, -0.94, 0.94, 0, 7, *cols_for(p, "cem"), outline=CEM_D)
    hazard_sw(p, -0.96, -0.8, 0.94, 1, 3); hazard_sw(p, 0.72, 0.96, 0.94, 1, 3); hazard_se(p, 0.7, 0.94, 0.96, 1, 3)
    for zz in (-0.7, -0.35, 0.0, 0.35, 0.7):
        p.seam_sw(zz, 0.94, 0, 6, CEM_S)
    # 主厂房
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.88, 0.88, -0.88, 0.24, 7, 54, top, sw, se, outline=OLIVE_D)
    # 拱顶：顶面分段肋条（沿 z 方向若干拱肋）
    for i in range(9):
        xx = -0.88 + i * 0.22
        p.line([p.P(xx, -0.88, 54.2), p.P(xx, 0.24, 54.2)], OLIVE_S, 2)
        p.line([p.P(xx + 0.03, -0.88, 54.2), p.P(xx + 0.03, 0.24, 54.2)], sh(OLIVE_L, 1.1), 1)
    # 拱顶纵向脊 + 通风天窗带
    for zz in (-0.7, -0.34, 0.02):
        p.poly([p.P(-0.72, zz, 54.4), p.P(0.72, zz, 54.4), p.P(0.72, zz + 0.14, 54.4), p.P(-0.72, zz + 0.14, 54.4)], GLASS if not p.dmg else GLASS_D, outline=GUN_D)
        p.line([p.P(-0.68, zz + 0.03, 54.5), p.P(-0.3, zz + 0.03, 54.5)], GLASS_H if not p.dmg else GUN_S, 1)
    camo_top(p, -0.84, 0.84, -0.86, 0.2, 54.5, cols=(OLIVE_S, "#6f6a4e"), n=5, seed=2, alpha=255)
    # 屋顶排气机（两个圆筒）
    for cx in (-0.56, 0.56):
        p.cyl(cx, -0.62, 0.11, 54, 68, CEM, CEM_H, outline=CEM_D, rings=[(0.5, A["b"] if not p.dmg else GUN_S, 1)])
        p.d.ellipse([p.P(cx, -0.62, 68)[0] - 4, p.P(cx, -0.62, 68)[1] - 3, p.P(cx, -0.62, 68)[0] + 4, p.P(cx, -0.62, 68)[1] + 2], fill=C(CHAR2))
    # 屋顶吊轨 + 编号
    p.line([p.P(-0.82, 0.1, 55), p.P(0.82, 0.1, 55)], GUN_D, 2)
    p.text_top(-0.24, -0.14, 55, "F-01", A["h"] if not p.dmg else CEM_S, sx=0.036, sz=0.05)
    # 正面巨墙（z=0.24）：卷帘门 + 警示 + 侧肋
    for xx in (-0.88, -0.6, 0.6, 0.88):
        p.wall_rect_sw(xx - 0.045, xx + 0.045, 0.24, 7, 53, cols_for(p, "cem")[0])
    # 巨门（宽 0.9，高 7..42）
    p.wall_rect_sw(-0.46, 0.46, 0.24, 7, 42, GUN_D)
    p.wall_rect_sw(-0.42, 0.42, 0.24, 7, 39, GUN_L if not p.dmg else GUN)
    for i in range(11):
        p.band_sw(-0.42, 0.42, 0.24, 9 + i * 2.8, GUN_S)
    for i in range(5):
        p.band_sw(-0.42, 0.42, 0.24, 36 + i * 1.0, sh(GUN_L, 1.12))
    # 门楣警示条 + 青色灯带
    hazard_sw(p, -0.46, 0.46, 0.24, 42, 3)
    p.line([p.P(-0.46, 0.24, 46), p.P(0.46, 0.24, 46)], A["b"] if not p.dmg else GUN_S, 2)
    # 侧窗（SW 左侧）
    p.window_sw(-0.82, -0.62, 0.24, 30, 42, lit=not p.dmg)
    p.wall_rect_sw(-0.82, -0.62, 0.24, 30, 42, "#0c1418")
    p.line([p.P(-0.72, 0.24, 30), p.P(-0.72, 0.24, 42)], GUN_D, 1)
    # SE 侧墙（x=0.88）：高窗带 + 臂板
    p.window_se(-0.74, -0.44, 0.88, 28, 42, lit=not p.dmg)
    p.window_se(-0.36, -0.06, 0.88, 28, 42, lit=not p.dmg)
    for zz in (-0.8, -0.5, -0.2, 0.1):
        p.seam_se(zz, 0.88, 7, 53, OLIVE_S)
    p.wall_rect_se(-0.5, -0.3, 0.88, 10, 20, GUN_S)
    for i in range(3):
        p.band_se(-0.48, -0.32, 0.88, 18 - i * 2.5, GUN_D)
    # 门前停机坪细节（前半 z 0.24..0.9）：履带车剪影（小坦克，车头朝 SW）
    # 车位线
    for xx in (-0.5, 0.5):
        p.line([p.P(xx, 0.34, 7.3), p.P(xx, 0.86, 7.3)], AMBER if not p.dmg else GUN_S, 1)
    p.line([p.P(-0.5, 0.86, 7.3), p.P(0.5, 0.86, 7.3)], AMBER if not p.dmg else GUN_S, 1)
    # 小坦克（停放）
    if not p.dmg:
        p.prism(-0.2, 0.2, 0.5, 0.74, 8, 15, *cols_for(p, "olive"), outline=OLIVE_D, edge_hi=False)
        p.prism(-0.14, 0.14, 0.52, 0.66, 15, 21, *cols_for(p, "olive"), outline=OLIVE_D)
        p.line([p.P(0.0, 0.66, 19), p.P(0.0, 0.92, 18)], GUN_D, 3)
        p.line([p.P(0.0, 0.66, 20), p.P(0.0, 0.9, 19)], GUN_L, 1)
        for zz in (0.53, 0.6, 0.67, 0.71):
            p.dot(*p.P(-0.2, zz, 10), GUN_D, 2, 2)
    else:
        # 烧毁的残骸
        p.prism(-0.2, 0.2, 0.5, 0.74, 8, 13, CHAR2, SOOT, CHAR, outline=CHAR, edge_hi=False)
        p.line([p.P(0.0, 0.64, 14), p.P(0.06, 0.86, 10)], CHAR, 3)
        p.flame(*p.P(0.0, 0.62, 15), 1)
    # 门右前小控制室 + 灯
    p.prism(0.66, 0.88, 0.5, 0.74, 7, 19, *cols_for(p, "cem"), outline=CEM_D)
    p.window_sw(0.7, 0.84, 0.74, 12, 17, lit=not p.dmg)
    p.antenna(0.78, 0.56, 19, 16, GUN_L, A["b"], dead=p.dmg)
    p.lamp(*p.P(0.0, 0.24, 44), A["h"] if not p.dmg else CHAR2, 1)
    if p.dmg:
        p.hole(*p.P(-0.1, -0.34, 54.5), 54, 16, seed=2)
        p.hole(*p.P(0.36, -0.1, 54.5), 26, 12, seed=4)
        # 屋顶被掀开露出的内部暗区 + 弯肋
        p.poly([p.P(-0.5, -0.5, 54.6), p.P(0.2, -0.5, 54.6), p.P(0.26, -0.14, 54.6), p.P(-0.44, -0.1, 54.6)], CHAR2, outline=CHAR)
        for i in range(4):
            p.line([p.P(-0.42 + i * 0.16, -0.46, 56), p.P(-0.38 + i * 0.16, -0.2, 59 - i), p.P(-0.32 + i * 0.16, -0.12, 55)], GUN_L, 1)
        # 卷帘门炸开
        p.poly([p.P(-0.3, 0.24, 38), p.P(0.12, 0.24, 38), p.P(0.06, 0.24, 12), p.P(-0.24, 0.24, 9)], CHAR)
        p.line([p.P(0.12, 0.24, 38), p.P(0.28, 0.28, 26), p.P(0.32, 0.3, 14)], GUN_L, 3)
        p.line([p.P(-0.36, 0.24, 30), p.P(-0.5, 0.26, 18), p.P(-0.52, 0.28, 8)], GUN_L, 2)
        p.hole(*p.P(0.1, 0.24, 24), 20, 18, seed=5)
        damage_wall_sw(p, 0.44, 0.88, 0.24, 7, 50, seed=6)
        p.scorch([p.P(0.6, 0.24, 50), p.P(0.88, 0.24, 50), p.P(0.88, 0.24, 7), p.P(0.6, 0.24, 7)], seed=7, alpha=140)
        p.smoke(p.P(-0.2, -0.3, 56)[0], p.P(-0.2, -0.3, 56)[1], 46, 9, 7, 135, seed=2, wind=7)
        p.smoke(p.P(0.3, -0.08, 54)[0], p.P(0.3, -0.08, 54)[1], 32, 6, 5, 110, seed=4, wind=6)
        p.smoke(p.P(0.0, 0.24, 34)[0], p.P(0.0, 0.24, 34)[1], 24, 5, 4.5, 105, seed=6, wind=4)
        p.embers(*p.P(0.0, 0.3, 30), 26, 12, 16, seed=8)
        p.embers(*p.P(-0.1, -0.3, 52), 36, 12, 18, seed=9)


def _heli(p, cx, cy, scale=1.0, burnt=False):
    """小型运输直升机（停在停机坪上）：机身 + 座舱玻璃 + 主旋翼 + 尾梁 + 起落橇。"""
    col = CHAR2 if burnt else OLIVE
    col_l = SOOT if burnt else OLIVE_L
    col_d = CHAR if burnt else OLIVE_D
    glass = CHAR2 if burnt else GLASS
    glass_h = SOOT if burnt else GLASS_H
    s = scale
    def pt(x, y):
        return (int(round(cx + x * s)), int(round(cy + y * s)))
    # 起落橇
    p.line([pt(-16, 7), pt(14, 7)], GUN_D, 2)
    p.line([pt(-10, 4), pt(-12, 7)], GUN_D, 1); p.line([pt(8, 4), pt(10, 7)], GUN_D, 1)
    # 尾梁（向右后上方伸）
    p.poly([pt(10, -6), pt(30, -12), pt(32, -9), pt(14, -1)], col)
    p.line([pt(12, -4), pt(30, -10)], col_l, 1)
    # 尾翼 + 尾桨
    p.poly([pt(28, -13), pt(34, -19), pt(36, -17), pt(31, -10)], col_d)
    p.d.ellipse([pt(33, -16)[0] - 4 * s, pt(33, -16)[1] - 4 * s, pt(33, -16)[0] + 4 * s, pt(33, -16)[1] + 4 * s], outline=C(GUN_L), width=1)
    # 机身（左侧舱体椭圆多边形，机头朝左前）
    body = [pt(-18, 0), pt(-17, -6), pt(-10, -11), pt(4, -11), pt(12, -7), pt(15, -2), pt(12, 3), pt(2, 6), pt(-10, 6), pt(-16, 4)]
    p.poly(body, col, outline=col_d)
    # 顶部受光
    p.poly([pt(-12, -9), pt(-4, -11), pt(4, -10), pt(0, -7), pt(-9, -6)], col_l)
    # 座舱玻璃（机头左上）
    p.poly([pt(-16, -2), pt(-13, -8), pt(-5, -10), pt(-4, -4), pt(-10, 0)], glass, outline=col_d)
    p.line([pt(-13, -6), pt(-7, -8)], glass_h, 1)
    p.line([pt(-10, -2), pt(-6, -3)], glass_h, 1)
    # 侧窗 + 舱门
    p.poly([pt(0, -8), pt(5, -7), pt(5, -2), pt(0, -3)], glass)
    p.line([pt(8, -6), pt(8, 2)], col_d, 1)
    # 旋翼轴 + 主旋翼（长桨叶）
    p.line([pt(-4, -10), pt(-4, -15)], GUN_D, 2)
    p.line([pt(-36, -20), pt(26, -12)], GUN_D, 3)
    p.line([pt(-36, -21), pt(26, -13)], GUN_L, 1)
    p.line([pt(-6, -19), pt(10, -13)], GUN_D, 2)
    if burnt:
        p.line([pt(-30, -18), pt(-18, -24)], CHAR, 2)
        p.line([pt(10, -12), pt(26, -8)], CHAR, 2)


def b_helipad(p):
    """停机坪 — 八边形混凝土起降台 + H 标 + 环形灯 + 塔台 + 风袋 + 待命直升机。"""
    A = p.A
    # 八边形台体（低矮，带斜坡感）
    def octp(r, h):
        return [p.P(r * math.cos(math.pi / 8 + i * math.pi / 4), r * math.sin(math.pi / 8 + i * math.pi / 4), h) for i in range(8)]
    b0, b1 = octp(0.95, 0), octp(0.95, 10)
    # 侧壁（可见下半圈）
    cols_side = [CEM_S, CEM, CEM_L, CEM_L, CEM, CEM_S, CEM_S, CEM_S]
    for i in range(8):
        p.poly([b1[i], b1[(i + 1) % 8], b0[(i + 1) % 8], b0[i]], cols_side[i])
    p.poly(b1, CEM_L, outline=CEM_D)
    # 台面内圈（深一档水泥）+ 边线
    t0 = octp(0.9, 10.2); p.line(t0 + [t0[0]], CEM_H, 1)
    # 着陆圆环（黄/白）+ H 标记（沿地面平面）
    ring = [p.P(0.6 * math.cos(a), 0.6 * math.sin(a), 10.3) for a in [i * 2 * math.pi / 32 for i in range(32)]]
    p.line(ring + [ring[0]], AMBER if not p.dmg else RUST, 2)
    ring2 = [p.P(0.52 * math.cos(a), 0.52 * math.sin(a), 10.3) for a in [i * 2 * math.pi / 32 for i in range(32)]]
    p.line(ring2 + [ring2[0]], WHITE if not p.dmg else CEM, 1)
    for (xa, za, xb, zb) in ((-0.18, -0.26, -0.18, 0.26), (0.18, -0.26, 0.18, 0.26), (-0.18, 0.0, 0.18, 0.0)):
        p.line([p.P(xa, za, 10.4), p.P(xb, zb, 10.4)], WHITE if not p.dmg else CEM, 3)
    # 外圈起降灯（8 颗，青色）
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        lx, ly = p.P(0.81 * math.cos(a), 0.81 * math.sin(a), 10.6)
        if not p.dmg:
            p.lamp(lx, ly, A["b"] if i % 2 == 0 else AMBER, 1)
        else:
            p.dot(lx, ly, CHAR2, 2, 2)
    # 停机标记 "H1"（前右）
    p.text_top(0.42, 0.42, 10.4, "H1", A["b"] if not p.dmg else GUN_S, sx=0.035, sz=0.045)
    # 待命直升机（台中央）
    if not p.dmg:
        hx, hy = p.P(0.0, -0.02, 15)
        _heli(p, hx, hy, 1.0, burnt=False)
    else:
        hx, hy = p.P(0.0, 0.0, 13)
        _heli(p, hx + 2, hy + 2, 1.0, burnt=True)
    # 塔台（左后角）：小指挥亭 + 玻璃 + 天线 + 风袋
    p.prism(-0.92, -0.56, -0.9, -0.54, 10, 36, *cols_for(p, "olive"), outline=OLIVE_D)
    p.window_sw(-0.9, -0.58, -0.54, 26, 34, lit=not p.dmg)
    for xx in (-0.82, -0.74, -0.66):
        p.wall_rect_sw(xx - 0.012, xx + 0.012, -0.54, 26, 34, GUN_D)
    p.window_se(-0.86, -0.58, -0.56, 26, 34, lit=not p.dmg)
    # 塔台顶檐 + 顶灯 + 天线
    p.slab(-0.96, -0.52, -0.94, -0.5, 36, 39, *cols_for(p, "olive_d"), outline=OLIVE_S)
    p.lamp(*p.P(-0.74, -0.72, 41), A["b"] if not p.dmg else CHAR2, 1)
    p.antenna(-0.6, -0.86, 38, 22, GUN_L, RED if not p.dmg else GUN_S, dead=p.dmg)
    # 风向袋（右后角杆）
    wx, wy = p.P(0.74, -0.76, 10)
    p.line([(wx, wy), (wx, wy - 36)], GUN_L, 2)
    if not p.dmg:
        p.poly([(wx + 1, wy - 35), (wx + 13, wy - 32), (wx + 11, wy - 28), (wx + 1, wy - 29)], ORANGE, outline=RED_D)
        p.line([(wx + 5, wy - 34), (wx + 5, wy - 29)], WHITE, 1)
    else:
        p.line([(wx + 1, wy - 35), (wx + 8, wy - 20), (wx + 6, wy - 10)], RUST, 2)
    # 边缘防撞栏杆（后侧两段，细）
    for (ax, az, bx, bz) in ((-0.86, -0.62, -0.62, -0.88), (0.64, -0.9, 0.86, -0.7)):
        p.line([p.P(ax, az, 10), p.P(ax, az, 15), p.P(bx, bz, 15), p.P(bx, bz, 10)], GUN_L, 1)
    # 氢燃料罐（右前角）
    ex, eyt, rx, ry, eyb = p.cyl(0.56, 0.66, 0.08, 10, 24, GUN, GUN_L, outline=GUN_D, rings=[(0.45, A["b"] if not p.dmg else GUN_S, 1)])
    # 台面编号
    p.text_top(-0.5, 0.5, 10.4, "PAD-2", AMBER if not p.dmg else GUN_S, sx=0.02, sz=0.028)
    if p.dmg:
        # 台面大裂纹 + 焦黑 + 残骸火焰 + 烟
        p.crack([p.P(-0.5, 0.1, 10.4), p.P(-0.24, 0.16, 10.4), p.P(-0.1, 0.34, 10.4), p.P(0.1, 0.4, 10.4), p.P(0.26, 0.6, 10.4), p.P(0.46, 0.66, 10.4)], CHAR)
        p.crack([p.P(-0.24, 0.16, 10.4), p.P(-0.3, -0.1, 10.4), p.P(-0.18, -0.3, 10.4)], CHAR)
        p.scorch([p.P(-0.26, -0.2, 10.5), p.P(0.3, -0.06, 10.5), p.P(0.34, 0.2, 10.5), p.P(-0.14, 0.24, 10.5)], seed=2, alpha=170)
        # 塔台破口
        p.hole(*p.P(-0.74, -0.54, 30), 14, 10, seed=3)
        p.hole(*p.P(-0.56, -0.74, 38), 10, 7, seed=5)
        damage_wall_sw(p, -0.92, -0.56, -0.54, 10, 35, seed=6)
        p.scorch([p.P(-0.56, 0.74, 10.5), p.P(0.56, 0.74, 10.5), p.P(0.56, 0.4, 10.5), p.P(-0.56, 0.4, 10.5)], seed=3, alpha=120)
        p.smoke(hx + 4, hy - 6, 38, 8, 6, 135, seed=4, wind=6)
        p.smoke(*p.P(-0.7, -0.7, 38), 26, 5, 4.5, 110, seed=7, wind=4)
        p.flame(hx - 6, hy + 2, 1); p.flame(hx + 10, hy - 1, 1)
        p.embers(hx, hy, 26, 10, 16, seed=8)


def b_refinery(p):
    """精炼厂 — 双储罐 + 精馏塔 + 反应器 + 火炬 + 管网（青色能量管线）。"""
    A = p.A
    # 工业地坪
    p.prism(-0.96, 0.96, -0.94, 0.94, 0, 6, *cols_for(p, "cem_d"), outline=CEM_D)
    hazard_sw(p, -0.96, -0.62, 0.94, 1, 3); hazard_se(p, 0.62, 0.94, 0.96, 1, 3)
    for xx in (-0.72, -0.36, 0.0, 0.36, 0.72):
        p.seam_sw(xx, 0.94, 0, 5, GUN_D)
    # 后排左：大储罐 1
    t1 = p.cyl(-0.62, -0.56, 0.27, 6, 40, CEM, CEM_H, outline=CEM_D, rings=[(0.32, CEM_S, 1), (0.68, CEM_S, 1)])
    # 储罐青色液位计 + 编号
    ex, eyt, rx, ry, eyb = t1
    p.line([(ex - rx + 4, eyt + 4), (ex - rx + 4, eyb - 8)], A["b"] if not p.dmg else GUN_S, 2)
    p.line([(ex - rx + 5, eyt + 6), (ex - rx + 5, eyb - 10)], A["h"] if not p.dmg else GUN_S, 1)
    p.line([(ex - rx - 1, eyt), (ex - rx - 1, eyb)], GUN_D, 1)
    # 罐顶护栏 + 人孔
    p.line([(ex - rx + 3, eyt - ry + 2), (ex + rx - 3, eyt - ry + 2)], GUN_L, 1)
    p.d.ellipse([ex - 4, eyt - 3, ex + 4, eyt + 1], fill=C(CEM_S), outline=C(CEM_D))
    # 后排右：大储罐 2（略小）
    t2 = p.cyl(0.64, -0.62, 0.23, 6, 36, CEM, CEM_H, outline=CEM_D, rings=[(0.35, CEM_S, 1), (0.7, A["d"] if not p.dmg else GUN_S, 1)])
    ex2, eyt2, rx2, ry2, eyb2 = t2
    p.d.ellipse([ex2 - 3, eyt2 - 2, ex2 + 3, eyt2 + 1], fill=C(CEM_S), outline=C(CEM_D))
    # 储罐2 破口（受损）
    # 中央精馏塔（高塔）
    tx, ty, trx, try_, tyb = p.cyl(-0.06, -0.12, 0.13, 6, 66, CEM, CEM_H, outline=CEM_D, rings=[(0.18, CEM_S, 2), (0.4, CEM_S, 2), (0.62, CEM_S, 2), (0.82, A["d"] if not p.dmg else GUN_S, 1)])
    # 塔身平台环
    for frac in (0.3, 0.55, 0.78):
        yy = int(round(ty + (tyb - ty) * frac))
        p.line([(tx - trx - 5, yy), (tx + trx + 5, yy)], GUN_L, 2)
        p.line([(tx - trx - 5, yy - 1), (tx + trx + 5, yy - 1)], GUN_D, 1)
        p.line([(tx - trx - 5, yy), (tx - trx - 5, yy - 5)], GUN_L, 1)
        p.line([(tx + trx + 5, yy), (tx + trx + 5, yy - 5)], GUN_L, 1)
    # 塔顶放空帽 + 青色灯
    p.prism(-0.06 - 0.13, -0.06 + 0.13, -0.12 - 0.13, -0.12 + 0.13, 66, 69, *cols_for(p, "gun"), outline=GUN_D, edge_hi=False)
    p.antenna(-0.06, -0.12, 69, 12, GUN_L, A["b"], dead=p.dmg)
    # 塔侧爬梯
    p.line([p.P(0.06, -0.02, 8), p.P(0.06, -0.02, 64)], GUN_D, 2)
    for i in range(10):
        hh = 12 + i * 5
        p.line([p.P(0.03, -0.02, hh), p.P(0.09, -0.02, hh)], GUN_L, 1)
    # 前部中央：加工车间（橄榄绿设备块）
    top, sw, se = cols_for(p, "olive")
    p.prism(-0.38, 0.3, 0.16, 0.56, 6, 28, top, sw, se, outline=OLIVE_D)
    camo_top(p, -0.34, 0.26, 0.2, 0.52, 28, cols=(OLIVE_S, "#6d694e"), n=3, seed=2)
    roof_vents(p, [(-0.32, 0.24, 0.14, 0.1, 4), (0.06, 0.3, 0.16, 0.12, 5)], 28, GUN_L)
    # 车间窗 + 警示 + 管线
    p.window_sw(-0.3, -0.16, 0.56, 16, 23, lit=not p.dmg)
    p.window_sw(-0.12, 0.02, 0.56, 16, 23, lit=not p.dmg)
    p.wall_rect_sw(0.06, 0.24, 0.56, 8, 24, GUN_S)
    for i in range(5):
        p.band_sw(0.08, 0.22, 0.56, 22 - i * 3, GUN_D)
    hazard_sw(p, -0.38, 0.3, 0.56, 6, 2)
    p.text_top(-0.26, 0.24, 28.3, "R-07", A["h"] if not p.dmg else CEM_S, sx=0.03, sz=0.038)
    # 反应器球/罐（左前）：小圆柱 + 穹顶
    r3 = p.cyl(-0.62, 0.52, 0.19, 6, 24, GUN, GUN_L, outline=GUN_D, rings=[(0.35, A["b"] if not p.dmg else GUN_S, 2)])
    rx3, ryt3, _, rry3, _ = r3
    p.d.ellipse([rx3 - 12, ryt3 - 9, rx3 + 12, ryt3 + 5], fill=C(GUN_L), outline=C(GUN_D))
    p.d.ellipse([rx3 - 7, ryt3 - 6, rx3 + 2, ryt3], fill=C(A["b"] if not p.dmg else GUN_S))
    p.line([(rx3 - 11, ryt3 - 2), (rx3 + 11, ryt3 - 2)], GUN_D, 1)
    # 反应器顶部竖管到储罐1
    p.line([p.P(-0.62, 0.33, 26), p.P(-0.62, -0.3, 30)], GUN_D, 4)
    p.line([p.P(-0.62, 0.33, 27), p.P(-0.62, -0.3, 31)], GUN_L, 1)
    # 地面管网：青色能量导管
    for pts in ([(-0.4, 0.34), (-0.1, 0.34), (0.3, 0.7), (0.52, 0.78)],
                [(0.3, 0.42), (0.44, 0.42), (0.52, 0.3), (0.52, 0.1)],
                [(-0.06, 0.16), (-0.06, -0.04)]):
        scr = [p.P(x, z, 7.2) for (x, z) in pts]
        p.line(scr, GUN_D, 4)
        p.line(scr, GUN_L, 2)
        p.line(scr, A["b"] if not p.dmg else GUN_S, 1)
    # 阀门轮
    for (vx, vz) in ((0.28, 0.7), (0.52, 0.34), (-0.3, 0.34)):
        cx, cy = p.P(vx, vz, 8)
        p.d.ellipse([cx - 5, cy - 3, cx + 5, cy + 3], outline=C(AMBER if not p.dmg else RUST), width=1)
        p.line([(cx - 4, cy), (cx + 4, cy)], AMBER if not p.dmg else RUST, 1)
        p.line([(cx, cy - 2), (cx, cy + 2)], AMBER if not p.dmg else RUST, 1)
    # 火炬塔（右后，高）
    fx, fy = p.P(0.82, -0.28, 6)
    p.line([(fx, fy), (fx, fy - 54)], GUN_D, 4)
    p.line([(fx, fy), (fx, fy - 54)], GUN_L, 2)
    for k in (0.3, 0.55, 0.8):
        yy = int(fy - 54 * k)
        p.line([(fx - 3, yy), (fx + 3, yy)], GUN_S, 1)
    p.line([(fx - 4, fy - 54), (fx + 4, fy - 54)], GUN_D, 2)
    if not p.dmg:
        p.glow(fx, fy - 60, ORANGE, 7, 80)
        p.flame(fx, fy - 58, 1); p.flame(fx, fy - 62, 1)
    else:
        p.line([(fx, fy - 40), (fx + 5, fy - 50), (fx + 9, fy - 56)], GUN_D, 3)
        p.flame(fx + 9, fy - 58, 1)
    # 火炬连接管
    p.line([p.P(0.5, -0.5, 12), p.P(0.82, -0.28, 14), (fx, fy - 8)], GUN_D, 3)
    p.line([p.P(0.5, -0.5, 12), p.P(0.82, -0.28, 14)], GUN_L, 1)
    # 前角警示灯 + 油桶
    p.lamp(*p.P(0.86, 0.84, 8), A["b"] if not p.dmg else CHAR2, 1)
    p.cyl(0.8, 0.76, 0.055, 6, 17, GUN, GUN_L, outline=GUN_D, rings=[(0.5, A["d"] if not p.dmg else GUN_S, 1)])
    if p.dmg:
        # 储罐1破口
        p.hole(ex - rx * 0.3, int(eyt + (eyb - eyt) * 0.45), 26, 20, seed=2)
        p.poly([(ex - rx * 0.3 - 10, int(eyt + (eyb - eyt) * 0.6)), (ex - rx * 0.3 + 8, int(eyt + (eyb - eyt) * 0.58)), (ex - rx * 0.3 + 4, eyb - 2), (ex - rx * 0.3 - 6, eyb - 2)], CHAR2)
        # 储罐2破口 + 液流
        p.hole(ex2, int(eyt2 + (eyb2 - eyt2) * 0.42), 20, 16, seed=4)
        p.poly([(ex2 - 5, int(eyt2 + (eyb2 - eyt2) * 0.55)), (ex2 + 5, int(eyt2 + (eyb2 - eyt2) * 0.55)), (ex2 + 8, eyb2), (ex2 + 1, eyb2)], CHAR2)
        p.flame(ex2 + 4, eyb2 - 2, 1)
        # 精馏塔弯折/破口
        p.hole(tx, ty - 18, 14, 10, seed=3)
        p.line([(tx - 4, ty - 10), (tx - 8, ty + 14), (tx - 2, ty + 28)], GUN_D, 3)
        p.flame(tx - 4, ty - 12, 1)
        # 车间炸开
        p.hole(*p.P(-0.12, 0.1, 28), 36, 14, seed=5)
        p.poly([p.P(-0.06, 0.16, 27), p.P(0.12, 0.16, 27), p.P(0.08, 0.16, 10), p.P(-0.02, 0.16, 8)], CHAR)
        damage_wall_sw(p, 0.3, 0.6, 0.56, 6, 26, seed=6) if False else None
        damage_wall_sw(p, -0.38, 0.3, 0.56, 6, 26, seed=6)
        p.scorch([p.P(-0.9, 0.8, 6.4), p.P(0.5, 0.8, 6.4), p.P(0.5, 0.1, 6.4), p.P(-0.9, 0.1, 6.4)], seed=3, alpha=130)
        p.smoke(ex, eyt + 2, 44, 8, 6.5, 135, seed=2, wind=6)
        p.smoke(ex2 + 2, eyt2 + 4, 34, 6, 5, 115, seed=4, wind=5)
        p.smoke(tx, ty + 2, 32, 6, 4.5, 110, seed=6, wind=4)
        p.smoke(*p.P(-0.1, 0.1, 28), 22, 5, 4, 100, seed=8, wind=4)
        p.embers(ex - 6, eyb - 6, 24, 8, 14, seed=7)
        p.embers(*p.P(-0.1, 0.3, 16), 24, 10, 14, seed=9)


TWO_TYPES = [
    ("hq", "Command HQ", "指挥中心", "command", b_hq, 132, ["2x2", "headquarters", "command"]),
    ("factory", "War Factory", "战车工厂", "production", b_factory, 112, ["2x2", "vehicle", "production"]),
    ("helipad", "Helipad", "停机坪", "aviation", b_helipad, 92, ["2x2", "air", "aviation"]),
    ("refinery", "Refinery", "精炼厂", "economy", b_refinery, 118, ["2x2", "resource", "economy"]),
]

ALL_TYPES = ONE_TYPES + TWO_TYPES


# ----------------------------------------------------------------------------
# 渲染单个精灵
# ----------------------------------------------------------------------------
def render_sprite(type_id, spec, state, accent, seed):
    name, name_zh, category, draw, top_alloc, tags = spec[1:]
    cols = 2 if "2x2" in tags else 1
    rows = cols
    top_alloc = top_alloc + (52 if state == "intact" else 86)
    p = Painter(cols, rows, top_alloc, accent=accent, damaged=(state == "damaged"), seed=seed)
    draw(p)
    arr, ay, top = p.finish()
    if top <= 0:
        print(f"WARN possible top clipping: {type_id} {state} {accent}", file=sys.stderr)
    img = Image.fromarray(arr, "RGBA").resize((arr.shape[1] * SCALE, arr.shape[0] * SCALE), Image.NEAREST)
    return img, ay * SCALE


def shelf_pack(items, max_w=ATLAS_MAX_W, pad=PAD):
    """货架排布：items = [(key, w, h)]，返回 {key: (x, y)} 与整图宽高。"""
    x = pad
    y = pad
    row_h = 0
    pos = {}
    for key, w, h in items:
        if x + w + pad > max_w and x > pad:
            x = pad
            y += row_h + pad
            row_h = 0
        pos[key] = (x, y)
        x += w + pad
        row_h = max(row_h, h)
    W = max_w
    H = ((y + row_h + pad + 3) // 4) * 4
    return pos, W, H


def main():
    os.makedirs(BUILD, exist_ok=True)
    # 1) 渲染全部精灵（确定性顺序）
    sprites = []   # list of dict with img + meta
    for ti, spec in enumerate(ALL_TYPES):
        name, name_zh, category, draw, top_alloc, tags = spec[1:]
        size = [2, 2] if "2x2" in tags else [1, 1]
        type_id = spec[0]
        for state, accent in (("intact", "blue"), ("damaged", "blue"), ("intact", "red")):
            suffix = "intact" if (state == "intact" and accent == "blue") else ("damaged" if state == "damaged" else "intact_red")
            sid = f"{type_id}_{suffix}"
            img, ay = render_sprite(type_id, spec, state, accent, seed=1000 + ti * 37 + (0 if state == "intact" else 11) + (0 if accent == "blue" else 5))
            W, H = img.size
            sprites.append({
                "id": sid, "type": type_id, "name": name, "nameZh": name_zh, "category": category,
                "size": size, "state": state, "accent": accent, "img": img, "anchorY": ay,
                "tags": tags + (["damaged"] if state == "damaged" else ["intact"]) + (["red-accent"] if accent == "red" else ["blue-accent"]),
            })
    # 2) 货架排布
    order = {s["id"]: i for i, s in enumerate(sprites)}
    items = [(s["id"], s["img"].size[0], s["img"].size[1]) for s in sprites]
    pos, AW, AH = shelf_pack(items)
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for s in sprites:
        x, y = pos[s["id"]]
        atlas.paste(s["img"], (x, y))
    assert AW <= 8192 and AH <= 8192, (AW, AH)
    atlas.save(ATLAS_PNG, optimize=True)

    # 3) JSON 元数据
    world_per_atlas_px = round(math.sqrt(2) / 128.0, 8)
    entries = []
    for s in sprites:
        W, H = s["img"].size
        x, y = pos[s["id"]]
        ax, ay = W // 2, s["anchorY"]
        arr = np.array(s["img"])
        ys, xs = np.where(arr[..., 3] > 0)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        top_px = int(ay - bbox[1])
        hw, hh = 64 * s["size"][0], 32 * s["size"][1]
        footprint = {
            "cols": s["size"][0], "rows": s["size"][1], "w": 2 * hw, "h": 2 * hh,
            "top": [ax, ay - hh], "right": [ax + hw, ay], "bottom": [ax, ay + hh], "left": [ax - hw, ay],
            "center": [ax, ay],
        }
        e = {
            "id": s["id"], "type": s["type"], "name": s["name"], "nameZh": s["nameZh"], "category": s["category"],
            "size": s["size"], "state": s["state"], "accent": s["accent"], "tags": s["tags"],
            "atlasRect": [x, y, W, H],
            "anchor": [ax, ay], "footprint": footprint,
            "topPx": top_px, "height": round(top_px / SCALE, 1), "worldHeight": round(top_px * world_per_atlas_px, 4),
            "localBBox": bbox,
        }
        entries.append(e)
    types_meta = []
    for spec in ALL_TYPES:
        name, name_zh, category, draw, top_alloc, tags = spec[1:]
        size = [2, 2] if "2x2" in tags else [1, 1]
        type_id = spec[0]
        sub = [s for s in sprites if s["type"] == type_id]
        types_meta.append({
            "type": type_id, "name": name, "nameZh": name_zh, "category": category, "size": size, "tags": tags,
            "sprites": {("intact" if s["state"] == "intact" and s["accent"] == "blue" else ("damaged" if s["state"] == "damaged" else "intact_red")): s["id"] for s in sub},
        })
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // BUILDINGS",
        "generator": "tools/gen_building_atlas.py",
        "atlas": {
            "image": "building_atlas.png", "width": AW, "height": AH, "scale": SCALE,
            "packing": "shelf", "padPx": PAD, "spriteCount": len(entries),
            "md5": hashlib.md5(open(ATLAS_PNG, "rb").read()).hexdigest(),
        },
        "projection": {
            "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
            "logicalCell": [LOGICAL_CELL_W, LOGICAL_CELL_H], "atlasScale": SCALE, "atlasCell": [LOGICAL_CELL_W * SCALE, LOGICAL_CELL_H * SCALE],
            "terrainAnchorLiftPx": 112 * SCALE, "worldPerAtlasPx": world_per_atlas_px,
            "note": "与 terrain v6 完全同投影；anchor = 底菱形中心（1×1 中心=地形格中心；2×2 中心=四格公共节点 offset(col+1,row+1)）。",
        },
        "shading": {
            "topLuma": 1.0, "wallSW": WALL_SW_SHADE, "wallSE": WALL_SE_SHADE, "contactShadow": True,
            "note": "顶面最亮；SW 侧墙（画面左下）shade 1.0；SE 侧墙（画面右下）shade 0.74 —— 与 terrain 柱体一致。底菱形内铺三层同心半透明接触阴影（scale 1.0/0.9/0.78，alpha 72/96/122，合成后约 72/150/197）。",
        },
        "categories": sorted({s["category"] for s in entries}),
        "types": types_meta,
        "sprites": entries,
    }
    with open(ATLAS_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # 4) 标注图
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default(); font_b = font
    cols_n = 3
    cell_w = 460          # 足够放下 id / top px / anchor / 尺寸 / 名称 两行注释，不与邻格重叠
    cell_h = max(max(s["img"].size[1] for s in sprites) + 64, 300)
    rows_n = (len(sprites) + cols_n - 1) // cols_n
    margin = 24
    LW = margin * 2 + cols_n * cell_w
    LH = 64 + rows_n * cell_h + margin
    lab = Image.new("RGBA", (LW, LH), (7, 15, 20, 255))
    ld = ImageDraw.Draw(lab)
    ld.text((margin, 16), "TACTICAL GRID // BUILDINGS v1 — ATLAS LABELED  ·  2× export (logical 1× → 2× nearest)", font=font_b, fill=C("#00e5ff"))
    for i, s in enumerate(sprites):
        cx = margin + (i % cols_n) * cell_w
        cy = 64 + (i // cols_n) * cell_h
        W, H = s["img"].size
        # 底格菱形参考（虚淡描边）
        ax, ay = W // 2, s["anchorY"]
        hw, hh = 64 * s["size"][0], 32 * s["size"][1]
        ld.rectangle([cx + 4, cy + 4, cx + cell_w - 8, cy + cell_h - 28], fill=(12, 24, 31, 255), outline=(24, 60, 72, 255))
        ox = cx + (cell_w - 8 - W) // 2
        oy = cy + 8 + (cell_h - 36 - H) // 2
        ld.polygon([(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay)], outline=(0, 120, 140, 255))
        lab.alpha_composite(s["img"], (ox, oy))
        e = entries[i]
        col = C("#00e5ff") if s["state"] == "intact" else C("#ffb347")
        ld.text((cx + 8, cy + cell_h - 52), f'{e["id"]}  {e["size"][0]}×{e["size"][1]}  {e["state"]}', font=font, fill=col)
        ld.text((cx + 8, cy + cell_h - 34), f'top {e["topPx"]}px  anchor ({e["anchor"][0]},{e["anchor"][1]})  {W}×{H}  {e["name"]}', font=font, fill=(150, 170, 178, 255))
    lab.convert("RGB").save(LABELED_PNG, optimize=True)

    # 5) 1× / 2× 预览（深色底）
    def on_bg(img, bg=(9, 19, 25, 255)):
        b = Image.new("RGBA", img.size, bg)
        b.alpha_composite(img)
        return b.convert("RGB")
    on_bg(atlas).save(PREVIEW_1X, optimize=True)
    on_bg(atlas.resize((AW * 2, AH * 2), Image.NEAREST)).save(PREVIEW_2X, optimize=True)

    print(f"wrote {ATLAS_PNG} {AW}x{AH} ({os.path.getsize(ATLAS_PNG)} B) sprites={len(entries)}")
    print(f"wrote {ATLAS_JSON} ({os.path.getsize(ATLAS_JSON)} B) md5={meta['atlas']['md5']}")
    print(f"wrote {LABELED_PNG} {LW}x{LH}; {PREVIEW_1X} {AW}x{AH}; {PREVIEW_2X} {AW*2}x{AH*2}")
    for e in entries:
        print(f'  {e["id"]:28s} size={e["size"]} state={e["state"]:7s} accent={e["accent"]:4s} rect={e["atlasRect"]} anchor={e["anchor"]} topPx={e["topPx"]}')


if __name__ == "__main__":
    main()