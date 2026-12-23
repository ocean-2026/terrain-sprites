#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID v3 // 自包含等距绘图库（建筑全置换版）

与 v2 的共享关系：
  - 复用 tools/smooth_v2.py 的「平滑」原语：premul_box_downsample / make_diamond_shadow /
    make_ellipse_shadow / apply_glows / LEVELS（light: ss=4）。
  - 不复用 gen_building_atlas_v2 / gen_fusion_atlas_v2 的造型（v3 是全新 16 条设定的重画）。

坐标系（逻辑 1×，atlas 2×）：
  iso(cx, cy, z) = (ax + (cx - cols/2) * 64 - (cy - rows/2) * 64,
                    ay + (cx - cols/2) * 32 + (cy - rows/2) * 32 - z)
  ax = 64*cols, ay = top_alloc + 32*rows → anchor 即底菱形中心。
  cx, cy ∈ [0, cols]×[0, rows]（格内连续坐标）；z 为向上像素高度。
全部绘制经 4× 超采样 + 预乘盒式下采样回 2× atlas。
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw

import smooth_v2 as S

SS = 4                 # 超采样倍数（light 档）
LEVEL = "light"

# ---------------------------------------------------------------------------
# 颜色工具
# ---------------------------------------------------------------------------
def hx(c):
    if isinstance(c, str):
        return S.hex_rgb(c)
    return (int(c[0]), int(c[1]), int(c[2]))


def sh(c, f):
    r, g, b = hx(c)
    cl = lambda v: 0 if v < 0 else (255 if v > 255 else int(v + 0.5))
    return (cl(r * f), cl(g * f), cl(b * f))


def mix(c1, c2, t):
    a = hx(c1); b = hx(c2)
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


def rgba(c, a=255):
    r, g, b = hx(c)
    return (r, g, b, int(max(0, min(255, a))))


C_CYAN = (0, 229, 255)
C_CYAN_HI = (150, 245, 255)
C_CYAN_DK = (0, 130, 170)
C_RED = (255, 90, 68)
C_RED_HI = (255, 190, 170)
C_RED_DK = (150, 40, 30)
C_PLUE = (120, 200, 255)   # plasma blue
C_PLUE_CORE = (225, 246, 255)
C_PLUE_DK = (30, 100, 190)
C_PUR = (176, 110, 255)
C_PUR_CORE = (240, 224, 255)
C_PUR_DK = (84, 40, 150)
C_AMBER = (255, 179, 71)
C_ORANGE = (255, 122, 34)
C_FIRE = (255, 160, 60)
C_GREEN = (70, 230, 140)
C_GREEN_HI = (170, 255, 205)
C_YEL = (255, 210, 63)

# ---------------------------------------------------------------------------
# 带偏移的缩放绘制代理
# ---------------------------------------------------------------------------
class SD:
    def __init__(self, draw, s, ox=0, oy=0):
        self._d = draw
        self.s = s
        self.ox = ox
        self.oy = oy

    def T(self, pts):
        s, ox, oy = self.s, self.ox, self.oy
        return [((p[0] * s - ox), (p[1] * s - oy)) for p in pts]

    def _w(self, w):
        return max(1, int(round((1 if w is None else w) * self.s)))

    def polygon(self, pts, fill=None, outline=None, width=1):
        return self._d.polygon(self.T(pts), fill=fill, outline=outline, width=self._w(width))

    def line(self, pts, fill=None, width=1):
        return self._d.line(self.T(pts), fill=fill, width=self._w(width))

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=1):
        s, ox, oy = self.s, self.ox, self.oy
        box = [cx * s - rx * s - ox, cy * s - ry * s - oy, cx * s + rx * s - ox, cy * s + ry * s - oy]
        return self._d.ellipse(box, fill=fill, outline=outline, width=self._w(width))

    def arc(self, cx, cy, rx, ry, start, end, fill=None, width=1):
        s, ox, oy = self.s, self.ox, self.oy
        box = [cx * s - rx * s - ox, cy * s - ry * s - oy, cx * s + rx * s - ox, cy * s + ry * s - oy]
        return self._d.arc(box, start, end, fill=fill, width=self._w(width))

    def chord(self, cx, cy, rx, ry, start, end, fill=None, outline=None, width=1):
        s, ox, oy = self.s, self.ox, self.oy
        box = [cx * s - rx * s - ox, cy * s - ry * s - oy, cx * s + rx * s - ox, cy * s + ry * s - oy]
        return self._d.chord(box, start, end, fill=fill, outline=outline, width=self._w(width))


def _rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def ell_pts(cx, cy, rx, ry, ang=0.0, n=28):
    """屏幕坐标椭圆采样点（可选旋转 ang 度）。"""
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        out.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    if ang:
        out = _rot(out, cx, cy, ang)
    return out


class Rnd:
    """确定性伪随机（不依赖 random 模块全局状态）。"""

    def __init__(self, seed):
        self.s = (int(seed) * 2654435761 + 1013904223) & 0xFFFFFFFF

    def f(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return (self.s >> 8) / float(1 << 24)

    def r(self, a, b):
        return a + (b - a) * self.f()


# ---------------------------------------------------------------------------
# IsoArt：逻辑 1× 坐标的等距绘制器
# ---------------------------------------------------------------------------
class IsoArt:
    def __init__(self, cols, rows, top_alloc, seed=1, ss=SS):
        self.cols, self.rows = cols, rows
        self.ax = 64 * cols
        self.ay = top_alloc + 32 * rows
        self.W = 128 * cols
        self.H = self.ay + 32 * rows
        self.ss = ss
        self.img = Image.new("RGBA", (self.W * ss, self.H * ss), (0, 0, 0, 0))
        self.glows = []
        self.rnd = Rnd(seed)
        self.top_alloc = top_alloc

    # ---- 坐标 ----
    def iso(self, cx, cy, z=0.0):
        return (self.ax + (cx - self.cols / 2.0) * 64 - (cy - self.rows / 2.0) * 64,
                self.ay + (cx - self.cols / 2.0) * 32 + (cy - self.rows / 2.0) * 32 - z)

    # ---- 底层绘制（自动处理半透明 → 局部图层合成） ----
    def _bbox(self, pts, m=3):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        x0 = int(math.floor(min(xs) - m)); y0 = int(math.floor(min(ys) - m))
        x1 = int(math.ceil(max(xs) + m)) + 1; y1 = int(math.ceil(max(ys) + m)) + 1
        x0 = max(0, min(self.W, x0)); y0 = max(0, min(self.H, y0))
        x1 = max(0, min(self.W, x1)); y1 = max(0, min(self.H, y1))
        return x0, y0, x1, y1

    def _new_layer(self, bbox):
        x0, y0, x1, y1 = bbox
        w = (x1 - x0) * self.ss; h = (y1 - y0) * self.ss
        if w <= 0 or h <= 0:
            return None, None, None
        L = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = SD(ImageDraw.Draw(L), self.ss, x0 * self.ss, y0 * self.ss)
        return L, d, (x0 * self.ss, y0 * self.ss)

    def _flush(self, L, org):
        if L is None:
            return
        self.img.alpha_composite(L, dest=org)

    def _opaque(self, fill, outline=None, ow=1.0):
        a = fill[3] if (fill is not None and len(fill) == 4) else 255
        if a >= 250 and (outline is None or (len(outline) == 4 and outline[3] >= 250)):
            return True
        if a >= 250 and outline is None:
            return True
        return False

    # ---- 基本图元 ----
    def poly(self, pts, fill, outline=None, ow=0.8, m=2.5):
        if self._opaque(fill, outline):
            d = SD(ImageDraw.Draw(self.img), self.ss)
            d.polygon(pts, fill=fill, outline=outline, width=ow if outline is not None else 1)
            return
        L, d, org = self._new_layer(self._bbox(pts, m))
        if L is None:
            return
        d.polygon(pts, fill=fill, outline=outline, width=ow if outline is not None else 1)
        self._flush(L, org)

    def line(self, pts, col, w=1.0, a=255, cap=True):
        col4 = rgba(col, a)
        bb = self._bbox(pts, w + 3)
        if col4[3] >= 250:
            d = SD(ImageDraw.Draw(self.img), self.ss)
            d.line(pts, fill=col4, width=w)
            if cap:
                if isinstance(col, tuple):
                    c = col
                    for p in (pts[0], pts[-1]):
                        d.ellipse(p[0], p[1], w / 2.0, w / 2.0, fill=col4)
            return
        L, d, org = self._new_layer(bb)
        if L is None:
            return
        d.line(pts, fill=col4, width=w)
        if cap:
            for p in (pts[0], pts[-1]):
                d.ellipse(p[0], p[1], w / 2.0, w / 2.0, fill=col4)
        self._flush(L, org)

    def dot(self, x, y, r, col, a=255):
        col4 = rgba(col, a)
        bb = self._bbox([(x - r, y - r), (x + r, y + r)], 2)
        if col4[3] >= 250:
            SD(ImageDraw.Draw(self.img), self.ss).ellipse(x, y, r, r, fill=col4)
            return
        L, d, org = self._new_layer(bb)
        if L is None:
            return
        d.ellipse(x, y, r, r, fill=col4)
        self._flush(L, org)

    def ell(self, x, y, rx, ry, col, a=255, outline=None, ow=1.0):
        col4 = rgba(col, a) if col is not None else None
        bb = self._bbox([(x - rx - ow, y - ry - ow), (x + rx + ow, y + ry + ow)], 2)
        L, d, org = self._new_layer(bb)
        if L is None:
            return
        d.ellipse(x, y, rx, ry, fill=col4, outline=outline, width=ow if outline is not None else 1)
        self._flush(L, org)

    def arc_line(self, x, y, rx, ry, s, e, col, w=1.0, a=255):
        col4 = rgba(col, a)
        bb = self._bbox([(x - rx - w, y - ry - w), (x + rx + w, y + ry + w)], 2)
        L, d, org = self._new_layer(bb)
        if L is None:
            return
        d.arc(x, y, rx, ry, s, e, fill=col4, width=w)
        self._flush(L, org)

    def glow(self, x, y, r, col, strength=0.55):
        """记录径向柔光（apply_glows 后处理；只作用于已有像素，不向透明区溢出）。"""
        r_, g_, b_ = hx(col)
        self.glows.append((float(x), float(y), float(r), (r_ / 255.0, g_ / 255.0, b_ / 255.0), float(strength)))

    # ---- 面片快捷 ----
    def face_cy(self, cx0, cx1, cy, z0, z1, col, outline=None, ow=0.7, a=255):
        """+cy 朝向（屏幕左下 = SW 面）的竖直面片。"""
        self.poly([self.iso(cx0, cy, z0), self.iso(cx1, cy, z0), self.iso(cx1, cy, z1), self.iso(cx0, cy, z1)], rgba(col, a), outline=outline, ow=ow)

    def face_cx(self, cx, cy0, cy1, z0, z1, col, outline=None, ow=0.7, a=255):
        """+cx 朝向（屏幕右下 = SE 面）的竖直面片。"""
        self.poly([self.iso(cx, cy0, z0), self.iso(cx, cy1, z0), self.iso(cx, cy1, z1), self.iso(cx, cy0, z1)], rgba(col, a), outline=outline, ow=ow)

    def top_rect(self, cx0, cx1, cy0, cy1, z, col, outline=None, ow=0.7, a=255):
        self.poly([self.iso(cx0, cy0, z), self.iso(cx1, cy0, z), self.iso(cx1, cy1, z), self.iso(cx0, cy1, z)], rgba(col, a), outline=outline, ow=ow)

    # ---- 等距几何 ----
    def face_quad(self, pts, col, outline=None, ow=0.9):
        self.poly(pts, rgba(col), outline=outline, ow=ow)

    def box(self, cx0, cx1, cy0, cy1, z0, z1, col, top=None, sw=None, se=None, outline=None, ow=0.9, top_outline=None):
        """轴对齐立方体：先画 SW(+cy) 与 SE(+cx) 两面再顶面。col 基准色。"""
        if cx1 <= cx0 or cy1 <= cy0 or z1 <= z0:
            return
        swc = sw if sw is not None else sh(col, 0.86)
        sec = se if se is not None else sh(col, 0.62)
        pt0 = self.iso(cx0, cy1, z0); pt1 = self.iso(cx1, cy1, z0); pt2 = self.iso(cx1, cy1, z1); pt3 = self.iso(cx0, cy1, z1)
        self.face_quad([pt0, pt1, pt2, pt3], swc, outline, ow)
        pt0 = self.iso(cx1, cy0, z0); pt1 = self.iso(cx1, cy1, z0); pt2 = self.iso(cx1, cy1, z1); pt3 = self.iso(cx1, cy0, z1)
        self.face_quad([pt0, pt1, pt2, pt3], sec, outline, ow)
        if top is not False:
            pt0 = self.iso(cx0, cy0, z1); pt1 = self.iso(cx1, cy0, z1); pt2 = self.iso(cx1, cy1, z1); pt3 = self.iso(cx0, cy1, z1)
            tc = top if top is not None else sh(col, 1.13)
            self.face_quad([pt0, pt1, pt2, pt3], tc, top_outline if top_outline is not None else outline, ow)

    def box_top(self, cx0, cx1, cy0, cy1, z, col, outline=None, ow=0.8):
        pt0 = self.iso(cx0, cy0, z); pt1 = self.iso(cx1, cy0, z); pt2 = self.iso(cx1, cy1, z); pt3 = self.iso(cx0, cy1, z)
        self.face_quad([pt0, pt1, pt2, pt3], col, outline, ow)

    def plate(self, cx0, cx1, cy0, cy1, z, col, thick=1.5, outline=None):
        """薄板（顶面 + 前沿厚度）。"""
        pt0 = self.iso(cx0, cy1, z - thick); pt1 = self.iso(cx1, cy1, z - thick); pt2 = self.iso(cx1, cy1, z); pt3 = self.iso(cx0, cy1, z)
        self.face_quad([pt0, pt1, pt2, pt3], sh(col, 0.72), outline)
        pt0 = self.iso(cx1, cy0, z - thick); pt1 = self.iso(cx1, cy1, z - thick); pt2 = self.iso(cx1, cy1, z); pt3 = self.iso(cx1, cy0, z)
        self.face_quad([pt0, pt1, pt2, pt3], sh(col, 0.55), outline)
        self.box_top(cx0, cx1, cy0, cy1, z, col, outline)

    def cyl(self, cx, cy, r, z0, z1, col, top=None, hi=0.30, n=16, ry_ratio=0.5, base=True, cap=True,
            lo=0.50, hi_sh=1.16, top_sh=1.14, outline=None, top_in=None):
        """竖直圆柱：cx,cy 为格内坐标（连续），r 为水平半径（px），z0..z1 为高度。"""
        x, y0 = self.iso(cx, cy, z0)
        _, y1 = self.iso(cx, cy, z1)
        rx = r; ry = r * ry_ratio
        if base:
            self.ell(x, y0, rx, ry, sh(col, lo * 0.78))
        m = max(6, n)
        for i in range(m):
            t0 = i / m; t1 = (i + 1) / m
            tm = 0.5 * (t0 + t1)
            x0 = -rx + 2 * rx * t0; x1 = -rx + 2 * rx * t1
            h0 = ry * math.sqrt(max(0.0, 1.0 - (2 * t0 - 1) ** 2))
            h1 = ry * math.sqrt(max(0.0, 1.0 - (2 * t1 - 1) ** 2))
            hm = ry * math.sqrt(max(0.0, 1.0 - (2 * tm - 1) ** 2))
            f = lo + (hi_sh - lo) * math.exp(-((tm - hi) / 0.30) ** 2)
            # 边缘略收一点，圆柱体感更强
            f *= 0.90 + 0.10 * math.sin(math.pi * tm) ** 0.5
            c = sh(col, f)
            pts = [(x + x0, y1 - h0), (x + x1, y1 - h1), (x + x1, y0 + h1), (x + x0, y0 + h0)]
            self.poly(pts, rgba(c), outline=None, ow=0)
            if hm <= 0.05:
                pass
        if cap:
            tc = top if top is not None else sh(col, top_sh)
            self.ell(x, y1, rx, ry, sh(col, lo * 0.9))
            self.ell(x, y1, rx - 0.3, ry - 0.2, tc)
            if top_in is not None:
                self.ell(x, y1, rx * 0.62, ry * 0.62, top_in)
            elif outline is not None:
                pass

    def sphere(self, x, y, r, col, ry=None, lit=1.42, dark=0.40, hx_=None, hy_=None, steps=11, a0=110):
        """屏幕坐标球体：暗底 + 向高光点收敛的同心椭圆渐变（alpha 叠加 → 平滑）。"""
        ry = r if ry is None else ry
        hx_ = (-0.30 * r) if hx_ is None else hx_
        hy_ = (-0.34 * ry) if hy_ is None else hy_
        bb = self._bbox([(x - r - 2, y - ry - 2), (x + r + 2, y + ry + 2)], 2)
        L, d, org = self._new_layer(bb)
        if L is None:
            return
        d.ellipse(x, y, r, ry, fill=rgba(sh(col, dark)))
        for k in range(1, steps + 1):
            t = k / float(steps)
            cx = x + hx_ * t; cy = y + hy_ * t
            rr = r * (1.0 - 0.80 * t); rry = ry * (1.0 - 0.80 * t)
            f = dark + (lit - dark) * (t ** 1.15)
            d.ellipse(cx, cy, rr, rry, fill=rgba(sh(col, f), a0))
        self._flush(L, org)

    def sphere_outline_px(self, x, y, r, ry=None):
        return (x - r, y - (ry or r), x + r, y + (ry or r))

    def ring3d(self, cx, cy, z, r, w, col, a=255, ry_ratio=0.5, start=0, end=360, hi=None):
        """等距平面上的圆环（椭圆弧）。"""
        x, y = self.iso(cx, cy, z)
        rx, ry = r, r * ry_ratio
        seg = 22
        for i in range(seg):
            t0 = start + (end - start) * i / seg
            t1 = start + (end - start) * (i + 1) / seg
            tm = math.radians((t0 + t1) / 2.0)
            # 椭圆下半（y 大）更靠前 → 稍亮；上半更暗
            f = 0.86 + 0.26 * math.sin(tm) if hi is None else hi
            pts = []
            for tt in (t0, t1):
                ta = math.radians(tt)
                pts.append((x + rx * math.cos(ta), y + ry * math.sin(ta)))
            self.poly(pts, rgba(sh(col, f), a), outline=None, ow=0)
            # 线宽：向外侧扩展
            lw = w
            rxo, ryo = rx + lw, ry + lw * ry_ratio
            pts2 = []
            for tt in (t0, t1):
                ta = math.radians(tt)
                pts2.append((x + rxo * math.cos(ta), y + ryo * math.sin(ta)))
            quad = pts + [pts2[1], pts2[0]]
            c = sh(col, f)
            self.poly(quad, rgba(c, a), outline=None, ow=0)

    def ground_diamond(self, col, z=0.0, inset=0.0, a=255):
        pts = [self.iso(inset, inset, z), self.iso(self.cols - inset, inset, z),
               self.iso(self.cols - inset, self.rows - inset, z), self.iso(inset, self.rows - inset, z)]
        self.poly(pts, rgba(col, a))

    # ---- 特效 ----
    def steam(self, x, y, r, n=4, seed=0, a=115, col=(205, 228, 245), rise=1.5, drift=0.45, alpha_decay=0.78):
        """上升蒸汽/热雾：一串向上偏移、逐渐变淡变大的圆（半透明）。"""
        rnd = Rnd(seed)
        for i in range(n):
            t = i / float(max(1, n - 1))
            px = x + rnd.r(-r * 0.25, r * 0.25) + drift * r * t * 1.3
            py = y - r * rise * (0.35 + 0.85 * t)
            rr = r * (0.55 + 0.75 * t) * rnd.r(0.85, 1.1)
            aa = a * (alpha_decay ** i)
            self.ell(px, py, rr, rr * 0.9, col, a=aa)

    def smoke(self, x, y, r, n=4, seed=0, a=135, col=(86, 92, 100), rise=1.6, drift=0.5, dark_bottom=True):
        rnd = Rnd(seed)
        for i in range(n):
            t = i / float(max(1, n - 1))
            px = x + rnd.r(-r * 0.2, r * 0.2) + drift * r * t * 1.4
            py = y - r * rise * (0.30 + 0.95 * t)
            rr = r * (0.50 + 0.70 * t) * rnd.r(0.85, 1.1)
            f = 1.0 if dark_bottom else 1.0 + 0.35 * t
            aa = a * (0.86 ** i)
            self.ell(px, py, rr, rr * 0.88, sh(col, f), a=aa)

    def flame(self, x, y, s=10.0, seed=0, inten=1.0, col_out=None):
        """火焰：y 为火焰根部中心（屏幕坐标），向上窜 s px。"""
        rnd = Rnd(seed)
        r_ = s * 0.48
        h_ = s * (0.95 + 0.25 * rnd.f())
        # 外焰（橙红半透明）
        self.ell(x + rnd.r(-0.12, 0.12) * s, y - h_ * 0.45, r_, h_ * 0.62, (255, 96, 24), a=int(150 * inten))
        # 中焰
        self.ell(x + rnd.r(-0.10, 0.10) * s, y - h_ * 0.38, r_ * 0.72, h_ * 0.50, (255, 170, 50), a=int(210 * inten))
        # 内焰
        self.ell(x, y - h_ * 0.28, r_ * 0.42, h_ * 0.30, (255, 246, 200), a=int(240 * inten))
        # 顶部尖舌
        tx = x + rnd.r(-0.3, 0.3) * r_
        self.poly([(x - r_ * 0.5, y - h_ * 0.55), (tx, y - h_ * 1.05), (x + r_ * 0.5, y - h_ * 0.55)],
                  rgba((255, 130, 36), int(170 * inten)))
        self.glow(x, y - h_ * 0.35, s * 2.2, (255, 140, 50), strength=0.45 * inten)

    def arc(self, p0, p1, col=(190, 235, 255), amp=5.0, jag=5, w=1.1, seed=0, a=235, glow=0.5, glow_r=None):
        """抖动电弧：p0→p1 的折线。"""
        rnd = Rnd(seed)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        pts = [p0]
        for i in range(1, jag):
            t = i / float(jag)
            o = rnd.r(-1, 1) * amp * math.sin(math.pi * t)
            pts.append((p0[0] + dx * t + nx * o, p0[1] + dy * t + ny * o))
        pts.append(p1)
        self.line(pts, col, w=max(w, 1.6), a=int(a * 0.55))
        self.line(pts, (250, 252, 255), w=max(w * 0.55, 0.9), a=a)
        if glow:
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            self.glow(mx, my, glow_r or (L * 0.5 + 8), col, glow)
        return pts

    def scorch(self, x, y, rx, ry, a=150, col=(14, 12, 10)):
        self.ell(x, y, rx, ry, col, a=a)

    def crack(self, x, y, L, seed=0, col=(12, 12, 14), w=1.0, ang=90, spread=0.9):
        rnd = Rnd(seed)
        pts = [(x, y)]
        ca = math.cos(math.radians(ang)); sa = math.sin(math.radians(ang))
        px, py = x, y
        n = 4
        for i in range(n):
            t = (i + 1) / float(n)
            da = rnd.r(-spread, spread) * 0.5
            px += ca * (L / n) * rnd.r(0.6, 1.1) - sa * rnd.r(-1, 1) * L * 0.28 * (1 - t * 0.3)
            py += sa * (L / n) * rnd.r(0.6, 1.1) + da * 4.0
            pts.append((px, py))
        self.line(pts, col, w=w, a=230)

    # ---- 收尾 ----
    def finish(self, shadow="diamond", shadow_alpha=1.0, glows=True, shadow_inner=None):
        arr = np.array(self.img)
        small = S.premul_box_downsample(arr, self.ss)
        lv = S.LEVELS[LEVEL]
        am, inner, gamma = lv["shadow"]
        if shadow_inner is not None:
            inner = shadow_inner
        hw, hh = 64 * self.cols, 32 * self.rows
        if shadow == "diamond":
            shp = S.make_diamond_shadow(self.W, self.H, self.ax, self.ay, hw, hh, alpha_max=int(am * shadow_alpha), inner=inner, gamma=gamma)
        elif shadow == "ellipse":
            shp = S.make_ellipse_shadow(self.W, self.H, self.ax, self.ay, hw * 0.98, hh * 0.98, alpha_max=int(am * shadow_alpha), inner=inner, gamma=gamma)
        else:
            shp = None
        base = Image.alpha_composite(shp, small) if shp is not None else small
        if glows and self.glows:
            base = S.apply_glows(base, self.glows)
        return base

    def finish_overlay(self):
        """动画叠加帧：仅下采样，无阴影、无 glow 后处理。"""
        return S.premul_box_downsample(np.array(self.img), self.ss)