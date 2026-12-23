#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID v3 // 建筑造型注册表 + 共享特效 helper。

每个建筑 builder 签名：draw_<type>(a: IsoArt, st: St)
  st.accent : 'blue' | 'red'（灯带/发光体主色；red 只用于 intact_red 精灵）
  st.dmg    : 0=完好；1/2/3=受损等级（普通建筑只用 0/1；聚变与反物质等 4 档用 0..3）
  st.seq    : None=静帧（完整精灵；t 固定按 0 处理）| 'idle' | 'active' | 'action' | 'dmg'
  st.t      : 序列内相位 0..1（仅 seq 非 None 时由动画帧生成器传入）
"""
import math

from v3_lib import *  # noqa
import v3_lib as L

BUILDERS = {}


def reg(type_id):
    def deco(fn):
        BUILDERS[type_id] = fn
        return fn
    return deco


class St:
    def __init__(self, accent="blue", dmg=0, seq=None, t=0.0):
        self.accent = accent
        self.dmg = int(dmg)
        self.seq = seq
        self.t = float(t)

    @property
    def d(self):
        return self.dmg > 0

    @property
    def live(self):
        """聚变 4 档强度：0=完好（1.0）…3=熄灭（0.04）。普通建筑 dmg=1 → 0。"""
        return {0: 1.0, 1: 0.56, 2: 0.26, 3: 0.05}.get(self.dmg, 0.05)


def lp(st):
    if st.accent == "red":
        return dict(m=C_RED, hi=C_RED_HI, dk=C_RED_DK)
    return dict(m=C_CYAN, hi=C_CYAN_HI, dk=C_CYAN_DK)


def beat(t, lo=0.0, hi=1.0, ph=0.0, sharp=1.0):
    """0..1 周期脉动。"""
    v = 0.5 - 0.5 * math.cos(2 * math.pi * (t + ph))
    return lo + (hi - lo) * (v ** sharp)


def one(t, a0, a1, b0, b1):
    """action 序列分段：t∈[a0,a1) → 0..1 上升；t∈[a1,b0) → 1 保持（平台期）；t∈[b0,b1) → 1..0 回落；其余 0。
    注：v3.1 修复——旧实现把 [a1,b0) 平台期误返回 0，导致 silo 开井/导弹升起、激光塔开火保持、天钩弹射等
    「先升到 1 并保持一段时间再回落」的动作在中段全部消失（只剩首尾淡入淡出）。a1==b0 的调用（如 charge）行为不变。"""
    if a0 <= t < a1:
        return (t - a0) / max(1e-6, a1 - a0)
    if a1 <= t < b0:
        return 1.0
    if b0 <= t < b1:
        return 1.0 - (t - b0) / max(1e-6, b1 - b0)
    return 0.0


# ---------------------------------------------------------------------------
# 共享特效
# ---------------------------------------------------------------------------
def plasma_disc(a, x, y, r, ry, pl, col_hi=(200, 238, 255), col_m=(70, 160, 255), col_d=(22, 78, 172),
                col_core=(240, 250, 255), glow_r=None, strength=0.62):
    """等离子/能量发光窗口（球体表面）。pl=0..1 强度。"""
    if pl <= 0.02:
        a.ell(x, y, r, ry, (15, 21, 29))
        return
    a.ell(x, y, r, ry, mix(col_d, (15, 21, 29), 1.0 - pl))
    a.ell(x, y, r * 0.82, ry * 0.82, mix(col_m, (18, 30, 52), 1.0 - pl * 0.92))
    a.ell(x - r * 0.06, y - ry * 0.10, r * 0.52, ry * 0.52, mix(col_hi, col_m, 0.45), a=int(110 + 120 * pl))
    a.ell(x - r * 0.15, y - ry * 0.20, r * 0.27, ry * 0.27, col_core, a=int(110 + 135 * pl))
    a.glow(x, y, glow_r or r * 2.3, col_hi, strength * pl)


def dmg_hole(a, x, y, r, seed=0, smoke_n=4, smoke_col=(70, 74, 82), ember=True, scorch=True):
    """受损：焦痕 + 破口 + 余烬 + 烟柱。屏幕坐标。"""
    rnd = Rnd(seed)
    if scorch:
        a.scorch(x, y, r * 1.25, r * 0.62, a=130)
    # 破口（不规则暗多边形）
    pts = []
    n = 8
    for i in range(n):
        th = 2 * math.pi * i / n
        rr = r * (0.55 + 0.35 * rnd.f())
        pts.append((x + rr * 1.15 * math.cos(th), y + rr * 0.62 * math.sin(th)))
    a.poly(pts, (16, 15, 17, 235))
    pts2 = []
    for i in range(n):
        th = 2 * math.pi * i / n
        rr = r * (0.26 + 0.18 * rnd.f())
        pts2.append((x + rr * 1.0 * math.cos(th) + 1.5, y + rr * 0.5 * math.sin(th) - 0.5))
    a.poly(pts2, (32, 24, 20, 235))
    if ember:
        for i in range(5):
            a.dot(x + rnd.r(-r, r) * 0.75, y + rnd.r(-r * 0.42, r * 0.28), rnd.r(0.9, 2.1), (255, 118 + int(rnd.f() * 60), 38), a=235)
        a.glow(x, y, r * 1.9, (255, 120, 40), 0.30)
    if smoke_n:
        a.smoke(x + rnd.r(-r * 0.2, r * 0.2), y - r * 0.15, r * 0.72, n=smoke_n, seed=seed + 7, a=132, col=smoke_col)


def sparks(a, x, y, r, seed=0, n=5, col=(220, 245, 255)):
    rnd = Rnd(seed)
    for i in range(n):
        ang = rnd.r(0, 2 * math.pi)
        L1 = r * rnd.r(0.45, 1.0)
        p0 = (x + rnd.r(-r * 0.2, r * 0.2), y + rnd.r(-r * 0.2, r * 0.2))
        p1 = (p0[0] + math.cos(ang) * L1, p0[1] + math.sin(ang) * L1 * 0.6)
        a.line([p0, p1], col, w=1.0, a=225)
        a.dot(p1[0], p1[1], 1.0, (255, 240, 190), a=235)


def dmg_flicker(a, t, seq, lo=0.15, hi=1.0):
    """受损态的闪烁系数（dmg 序列里随 t 抖动；静帧=0.75）。"""
    if seq == "dmg":
        v = 0.5 + 0.5 * math.sin(2 * math.pi * (t * 3.0))
        v2 = 0.5 + 0.5 * math.sin(2 * math.pi * (t * 1.0 + 0.3))
        return lo + (hi - lo) * (0.35 + 0.65 * v * v2)
    return 0.75


def strip_lights(a, p0, p1, n, col, a_=255, r=1.1):
    """沿线段布置一串灯珠。"""
    for i in range(n):
        u = (i + 0.5) / n
        a.dot(p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u, r, col, a=a_)


def hazard_strip(a, cx0, cx1, cy, z, col_y=C_YEL, col_k=(24, 26, 28)):
    """在 +cy 面上画黄黑警示斜纹条（沿 cx 方向）。"""
    n = max(2, int(round((cx1 - cx0) * 12)))
    for i in range(n):
        u0 = i / float(n); u1 = (i + 1) / float(n)
        c = col_y if i % 2 == 0 else col_k
        a.face_cy(cx0 + (cx1 - cx0) * u0, cx0 + (cx1 - cx0) * u1, cy, z[0], z[1], c)


def hazard_disc(a, cx, cy, z, r, n=14, col_y=C_YEL, col_k=(26, 28, 30)):
    """俯视圆盘上的黄黑警示扇形（等距平面）。"""
    x, y = a.iso(cx, cy, z)
    for i in range(n):
        t0 = 180.0 * i / n
        t1 = 180.0 * (i + 1) / n
        c = col_y if i % 2 == 0 else col_k
        pts = [(x, y)]
        for tt in (t0, t0 + (t1 - t0) * 0.0, t1):
            ta = math.radians(tt)
            pts.append((x + r * math.cos(ta), y + r * 0.5 * math.sin(ta)))
        pts = [pts[0], pts[1], pts[2]]
        a.poly(pts, rgba(c), outline=None, ow=0)


# ---------------------------------------------------------------------------
# 常见构件
# ---------------------------------------------------------------------------
def radiator_tower(a, cx, cy, r, z0, z1, col="#c2ccd4", bands=5, top_col="#8d99a5", pl=1.0,
                   steam_col=(205, 232, 250), steam_a=112, steam_n=4, seed=0, steam_r=None, accent=None):
    """散热/冷却塔：分节圆柱 + 顶部排口 + 淡蓝热雾。"""
    x, y0 = a.iso(cx, cy, z0)
    _, y1 = a.iso(cx, cy, z1)
    a.cyl(cx, cy, r, z0, z1, col, top="#aab6c0", hi=0.28, n=12, lo=0.52, hi_sh=1.12, top_sh=1.16)
    # 散热鳍环
    for i in range(bands):
        zz = z0 + (z1 - z0) * (i + 0.8) / (bands + 0.6)
        _, yy = a.iso(cx, cy, zz)
        a.ell(x, yy, r * 0.99, r * 0.5, "#6f7b87", a=150)
        a.arc_line(x, yy, r * 0.99, r * 0.5, 10, 170, "#3e4853", w=1.2, a=170)
    # 排口
    a.ell(x, y1, r * 0.62, r * 0.31, "#27303a")
    if pl > 0.25:
        a.ell(x, y1, r * 0.5, r * 0.25, mix((90, 170, 235), (20, 30, 44), 1 - pl), a=220)
        a.glow(x, y1, r * 2.0, (120, 200, 255), 0.30 * pl)
        if steam_n:
            a.steam(x, y1 - r * 0.25, steam_r or r * 0.95, n=steam_n, seed=seed + 11, a=int(steam_a * pl), col=steam_col)
    return x, y1