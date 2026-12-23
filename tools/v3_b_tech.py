#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组 4：科技/战略类 —— 约束环反应场、天钩航天基地、地基核弹井。"""
import math

from v3_art import *  # noqa
from v3_b_core import _tilt_ring

C_FRAME = (30, 38, 46)
C_PUR_HI = (236, 214, 255)
C_PUR_M = (178, 116, 255)
C_PUR_D = (86, 46, 160)


def _iso_ring(a, cx, cy, z, r, w, col, back, lights=0, light_col=None, glow=0.0, dot_r=1.8, ribs=0, rib_col=(38, 46, 56),
              phase=0.0, light_n=8, hl=1.42):
    """等距平面水平圆环（椭圆环），前后半分开绘制。"""
    x, y = a.iso(cx, cy, z)
    ry = r * 0.5
    seg = 34
    s0, s1 = (180, 360) if back else (0, 180)
    for i in range(seg):
        t0 = math.radians(s0 + (s1 - s0) * i / seg); t1 = math.radians(s0 + (s1 - s0) * (i + 1) / seg)
        tm = 0.5 * (t0 + t1)
        f = 0.60 if back else (0.90 + 0.24 * math.sin(tm))
        c_ = sh(col, f)
        a.poly([(x + r * math.cos(t0), y + ry * math.sin(t0)), (x + r * math.cos(t1), y + ry * math.sin(t1)),
                (x + (r + w) * math.cos(t1), y + (ry + w * 0.5) * math.sin(t1)), (x + (r + w) * math.cos(t0), y + (ry + w * 0.5) * math.sin(t0))], rgba(c_))
    if back:
        return
    # 顶面内侧（环形顶面，稍微亮）
    inner = []
    for i in range(18):
        th = math.radians(180.0 * i / 17.0)
        inner.append((x + r * math.cos(th), y + ry * math.sin(th)))
    inner2 = [(x + (r + w * 0.62) * math.cos(th), y + (ry + w * 0.31) * math.sin(th)) for th in [math.radians(180.0 * i / 17.0) for i in range(18)]]
    a.poly(inner + inner2[::-1], rgba(sh(col, 1.18)))
    hl_pts = [(x + (r + w * 0.62) * math.cos(math.radians(180.0 * i / 30.0)), y + (ry + w * 0.31) * math.sin(math.radians(180.0 * i / 30.0))) for i in range(31)]
    a.line(hl_pts, sh(col, hl), w=1.0, a=215)
    a.arc_line(x, y, r + w, ry + w * 0.5, 0, 180, sh(col, 0.40), w=1.1, a=230)
    a.arc_line(x, y, r, ry, 0, 180, sh(col, 0.55), w=1.0, a=215)
    for k in range(ribs):
        th = math.radians(8 + 164.0 * (k + 0.5) / ribs)
        a.line([(x + r * math.cos(th), y + ry * math.sin(th)), (x + (r + w) * math.cos(th), y + (ry + w * 0.5) * math.sin(th))], rib_col, w=1.1, a=215)
    if light_col is not None and lights:
        for k in range(lights):
            th = math.radians(180.0 * ((k + phase) % 1.0) / lights + 8.0)
            if not (0.0 < th < math.pi):
                th = th % math.pi
            px_ = x + (r + w * 0.5) * math.cos(th); py_ = y + (ry + w * 0.25) * math.sin(th)
            a.dot(px_, py_, dot_r, light_col)
            if glow:
                a.glow(px_, py_, glow, light_col, 0.36)


# ===========================================================================
# 12) 约束环反应场 containment_ring —— 2×2 · 粒子对撞环 + 悬浮真空球 + 多层约束环 + 隔离沟/防爆墙
# ===========================================================================
@reg("containment_ring")
def b_containment_ring(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    spin = 0.0; pl = 0.75; arc_p = 0.4; burst = 0.0; collapse = 0.0; spin_ph = 0.0
    if seq == "idle":
        spin = 14.0 * math.sin(2 * math.pi * t); pl = beat(t, 0.7, 1.0); spin_ph = t
    elif seq == "active":
        spin = 40.0 * math.sin(2 * math.pi * t); pl = beat(t, 0.75, 1.25, sharp=0.6); arc_p = 0.95; spin_ph = t * 2
    elif seq == "action":
        collapse = one(t, 0.0, 0.42, 0.42, 0.62)
        burst = one(t, 0.42, 0.52, 0.68, 1.0)
        spin = 0.0; pl = 0.75 + 0.45 * collapse + 0.6 * burst; arc_p = 0.5 + 0.5 * collapse + 0.4 * burst; spin_ph = t * 3
    K0 = (0.62, 0.60); R1, W1 = 52.0, 9.0
    if collapse > 0:
        R1 *= (1.0 - 0.06 * collapse)

    # ---- 隔离沟（地面暗色环沟）+ 防爆墙 ----
    gx, gy = a.iso(1.0, 1.0, 0.0)
    a.ell(gx, gy, 112, 56, "#0d1418", a=235)
    a.ell(gx, gy, 108, 54, None, outline=(44, 58, 66, 230), ow=1.6)
    a.ell(gx, gy, 100, 50, "#22303a", a=150)
    # 污染标记（三个紫色三角标记，地面）
    for (mx, my) in [(0.36, 1.62), (1.60, 1.64), (1.68, 0.42)]:
        px_, py_ = a.iso(mx, my, 1.0)
        for k in range(3):
            th = math.radians(90 + 120 * k)
            p0 = (px_ + 6 * math.cos(th), py_ + 3 * math.sin(th))
            th2 = math.radians(90 + 120 * (k + 1)); th3 = math.radians(90 + 120 * (k + 2))
            a.line([(px_, py_), (px_ + 6 * math.cos(th), py_ + 3 * math.sin(th))], C_PUR_M, w=1.3, a=220)
        a.ell(px_, py_, 4.4, 2.2, C_PUR_HI, a=235)
        a.ell(px_, py_, 6.4, 3.2, None, outline=rgba(C_PUR_M, 235), ow=1.2)

    # ---- 防爆墙（外圈低墙段：4 个可见段 + 立柱警示灯）----
    wall_r = 104.0
    wall_h = 15.0
    segs = [(150, 180), (0, 30), (30, 60), (60, 90), (90, 120), (120, 150)] if False else [(0, 30), (30, 60), (60, 90), (90, 120), (120, 150), (150, 180)]
    for (s_deg, e_deg) in segs:
        n = 6
        prev = None
        for i in range(n + 1):
            th = math.radians(s_deg + (e_deg - s_deg) * i / n)
            px_ = gx + wall_r * math.cos(th); py_ = gy + wall_r * 0.5 * math.sin(th)
            cur = (px_, py_)
            if prev is not None:
                f = 0.60 if math.sin(math.radians((s_deg + e_deg) / 2)) < 0.5 else 0.84
                a.poly([(prev[0], prev[1]), (cur[0], cur[1]), (cur[0], cur[1] - wall_h), (prev[0], prev[1] - wall_h)], rgba(sh("#6c7a86", f)), outline=(26, 32, 38, 220), ow=0.8)
                a.line([(prev[0], prev[1] - wall_h), (cur[0], cur[1] - wall_h)], sh("#8b99a6", f), w=1.6, a=230)
                # 墙顶黄黑警示
                if i % 2 == 0:
                    a.line([(prev[0], prev[1] - wall_h + 0.6), (cur[0], cur[1] - wall_h + 0.6)], C_YEL if not dmg else (130, 110, 50), w=1.4, a=235)
                else:
                    a.line([(prev[0], prev[1] - wall_h + 0.6), (cur[0], cur[1] - wall_h + 0.6)], (28, 32, 36), w=1.4, a=235)
            prev = cur

    # ---- 主对撞环（后弧）----
    ring_c = "#7d8a97" if not dmg else "#5d6874"
    _iso_ring(a, 1.0, 1.0, 20.0, R1, W1, ring_c, True, ribs=0)

    # ---- 中央底座 + 悬浮真空球 ----
    a.cyl(1.0, 1.0, 22, 4, 16, "#7c8895", top="#98a4b1", hi=0.30, n=16)
    a.cyl(1.0, 1.0, 15, 16, 26, "#98a5b2", top="#b6c1cd", hi=0.30, n=14)
    SX, SY = a.iso(1.0, 1.0, 62.0)
    if not dmg:
        a.sphere(SX, SY, 19.0, "#d3d9ec", lit=1.34, dark=0.44)
        plasma_disc(a, SX - 1, SY - 1.5, 12.5, 12.0, min(1.2, pl), col_hi=C_PUR_HI, col_m=C_PUR_M, col_d=C_PUR_D, col_core=(252, 248, 255), glow_r=46, strength=0.58)
        a.ell(SX - 7.5, SY - 9.5, 3.0, 1.6, (255, 255, 255), a=150)
    elif not (seq == "action" and burst > 0.0):
        # 受损（静帧）：坍缩的暗球
        a.sphere(SX, SY, 14.0, "#5a5f74", lit=1.0, dark=0.35)
        a.ell(SX - 3, SY - 3, 6.0, 4.6, (26, 22, 34), a=235)
        a.line([(SX - 8, SY - 5), (SX - 2, SY + 1), (SX - 7, SY + 8)], (16, 16, 22), w=1.5, a=230)
        a.line([(SX + 6, SY - 7), (SX + 1, SY + 0), (SX + 8, SY + 6)], (16, 16, 22), w=1.4, a=225)

    # ---- 倾斜约束环（绕球，2 道，前后半分开）----
    ring_c2 = "#a4b0bc" if not dmg else "#6f7a86"
    if dmg and seq != "action":
        # 受损：倾环断开成两截（只画前弧的 60%）
        _tilt_ring(a, (SX, SY), 37.0, 12.0, 30 + spin, 4.4, ring_c2, front=True)
        _tilt_ring(a, (SX, SY), 37.0, 12.0, -30 - spin, 4.4, ring_c2, front=True)
    else:
        _tilt_ring(a, (SX, SY), 37.0, 12.0, 30 + spin, 4.4, ring_c2, front=False)
        _tilt_ring(a, (SX, SY), 37.0, 12.0, -30 - spin, 4.4, ring_c2, front=False)
        _tilt_ring(a, (SX, SY), 37.0, 12.0, 30 + spin, 4.4, ring_c2, front=True)
        _tilt_ring(a, (SX, SY), 37.0, 12.0, -30 - spin, 4.4, ring_c2, front=True)
    # 上层小约束环（水平，z=82，r=34，后弧画在球后……此处画前弧 + 后弧）
    _iso_ring(a, 1.0, 1.0, 78.0, 32.0, 4.0, ring_c2, True)
    _iso_ring(a, 1.0, 1.0, 78.0, 32.0, 4.0, ring_c2, False, lights=5 if not dmg else 0, light_col=C_PUR_M if not dmg else (90, 90, 96), glow=7.0 if not dmg else 0.0, dot_r=1.6, phase=spin_ph)

    # ---- 主环前弧 + 紫色反物质警示灯 + 黄黑警示块 ----
    if dmg and seq != "action":
        # 受损：主环前弧缺两段（留断口）
        for (s_deg, e_deg) in [(0, 34), (58, 122), (146, 180)]:
            n = 8
            prev_t = None
            for i in range(n + 1):
                th = math.radians(s_deg + (e_deg - s_deg) * i / n)
                if i > 0:
                    p0 = (a.iso(1.0, 1.0, 20.0)[0] + R1 * math.cos(math.radians(s_deg + (e_deg - s_deg) * (i - 1) / n)), a.iso(1.0, 1.0, 20.0)[1] + R1 * 0.5 * math.sin(math.radians(s_deg + (e_deg - s_deg) * (i - 1) / n)))
                    p1 = (a.iso(1.0, 1.0, 20.0)[0] + R1 * math.cos(th), a.iso(1.0, 1.0, 20.0)[1] + R1 * 0.5 * math.sin(th))
                    a.poly([p0, p1, (p1[0], p1[1] - W1), (p0[0], p0[1] - W1)], rgba(sh(ring_c, 0.82)), outline=(30, 38, 46, 220), ow=0.8)
                    a.line([(p0[0], p0[1] - W1), (p1[0], p1[1] - W1)], sh(ring_c, 1.25), w=1.4, a=225)
    else:
        _iso_ring(a, 1.0, 1.0, 20.0, R1, W1, ring_c, False, lights=7 if not dmg else 0, light_col=C_PUR_M if not dmg else None,
                  glow=8.5 if not dmg else 0.0, dot_r=2.1, ribs=14, phase=spin_ph, light_n=7)
        # 环上黄黑警示块（前弧 5 处）
        rx0, ry0 = a.iso(1.0, 1.0, 20.0)
        for k in range(5):
            th = math.radians(22 + 34 * k)
            px_ = rx0 + (R1 + W1 * 0.5) * math.cos(th); py_ = ry0 + (R1 + W1 * 0.5) * 0.5 * math.sin(th)
            a.dot(px_, py_, 2.6, C_YEL if k % 2 == 0 else (26, 30, 34), a=235)
            if k % 2 == 0:
                a.dot(px_, py_, 1.1, (26, 30, 34), a=235)

    # ---- 厚重的隔离装甲块（四角 + 前置两座）----
    armor_pts = [(0.24, 0.24, 26), (1.60, 0.24, 26), (1.60, 1.60, 30), (0.24, 1.60, 30)]
    for (wx, wy, hh) in armor_pts:
        if dmg and (wx > 1.5 and wy > 1.5):
            # 受损：一块装甲被炸翻
            a.box(wx, wx + 0.16, wy, wy + 0.16, 0, hh * 0.4, "#55616e", top="#6d7986", outline=C_FRAME)
            rx_, ry_ = a.iso(wx + 0.1, wy + 0.1, hh * 0.5)
            lp_ = L._rot([(0, 0), (20, -6), (21, 4), (1, 6)], 0.0, 0.0, 24)
            a.poly([(rx_ + p_[0], ry_ + p_[1]) for p_ in lp_], rgba("#7d8a97"), outline=C_FRAME, ow=0.9)
            continue
        a.box(wx, wx + 0.16, wy, wy + 0.16, 0, hh, "#5b6774", top="#7f8c99", sw=sh("#6e7b88", 0.86), se=sh("#6e7b88", 0.62), outline=C_FRAME)
        # 装甲上的黄黑警示 + 紫色灯
        a.face_cy(wx, wx + 0.16, wy + 0.16, hh * 0.48, hh * 0.72, C_YEL if not dmg else (120, 104, 50))
        for k in range(3):
            a.line([a.iso(wx + 0.02 + k * 0.05, wy + 0.16, hh * 0.48), a.iso(wx + 0.05 + k * 0.05, wy + 0.16, hh * 0.72)], (26, 30, 34), w=2.0, a=235)
        px_, py_ = a.iso(wx + 0.08, wy + 0.08, hh + 2.5)
        a.dot(px_, py_, 2.2, C_PUR_M if not dmg else (100, 96, 100))
        if not dmg:
            a.glow(px_, py_, 9, C_PUR_M, 0.36 + 0.2 * pl)

    # ---- 环间电弧 / 爆发（完好的 idle/active/action）----
    if not dmg:
        for k in range(2 if arc_p < 0.8 else 3):
            th0 = 2 * math.pi * ((t * (1 + k * 0.4) + k * 0.37) % 1.0)
            p0 = (gx + R1 * math.cos(th0) * 0.94, a.iso(1.0, 1.0, 20.0)[1] + R1 * 0.5 * math.sin(th0))
            p1 = (SX + 15 * math.cos(th0 + 1.2), SY + 15 * math.sin(th0 + 1.2))
            a.arc(p0, p1, col=C_PUR_HI, amp=6, jag=5, w=1.3, seed=800 + k * 17 + int(t * 10), a=int(110 + 130 * arc_p), glow=0.40 * arc_p, glow_r=16)
        if seq == "active":
            for k in range(3):
                u = (t * 2 + k * 0.33) % 1.0
                rr = 24 + 70 * u
                a.arc_line(SX, SY, rr, rr * 0.5, 0, 360, C_PUR_M, w=1.8 - 1.0 * u, a=int(130 * (1 - u)))
        # 坍缩（action 前半）：球体收缩 + 强弧
        if seq == "action" and collapse > 0.05 and burst <= 0.0:
            rr = 22 - 12 * collapse
            a.ell(SX, SY, rr, rr, None, outline=rgba(C_PUR_HI, int(140 + 100 * collapse)), ow=1.6)
            a.glow(SX, SY, 34, C_PUR_M, 0.40 + 0.35 * collapse)
            for k in range(4):
                th = k * 1.6 + t * 8
                a.arc((gx + R1 * math.cos(th) * 0.9, a.iso(1.0, 1.0, 20.0)[1] + R1 * 0.5 * math.sin(th)), (SX, SY), col=C_PUR_HI, amp=7, jag=5, w=1.4, seed=850 + k + int(t * 10), a=235, glow=0.45, glow_r=16)
        # 紫色湮灭爆发（action 后半）
        if seq == "action" and burst > 0.02:
            rb = 8 + 40 * burst
            a.sphere(SX, SY, rb * 0.62, C_PUR_HI, lit=1.5, dark=0.75)
            a.ell(SX, SY, rb, rb, mix(C_PUR_M, C_PUR_HI, 0.4), a=int(120 * (1 - 0.5 * burst)))
            for k in range(2):
                rr = rb * (1.15 + k * 0.45)
                a.arc_line(SX, SY, rr, rr * 0.5, 0, 360, C_PUR_HI, w=2.4 - k * 0.8, a=int(235 * (1 - 0.4 * burst)))
            a.glow(SX, SY, rb * 2.2, C_PUR_M, 0.62)
            for k in range(6):
                th = k * 1.05 + 0.4
                a.line([(SX + rb * 0.5 * math.cos(th), SY + rb * 0.5 * math.sin(th)), (SX + rb * 1.7 * math.cos(th), SY + rb * 1.7 * math.sin(th))], C_PUR_HI, w=2.0, a=int(210 * (1 - burst * 0.5)))

    # ---- 受损 ----
    if dmg and seq != "action":
        dmg_hole(a, SX + 2, SY + 4, 10, seed=31, smoke_n=0, ember=True, scorch=False)
        a.smoke(SX - 4, SY - 14, 11, n=5 if seq != "dmg" else 4, seed=37, a=135, col=(58, 60, 68))
        # 环断裂处的电弧乱窜
        a.arc((gx + R1 * math.cos(math.radians(40)), a.iso(1.0, 1.0, 22.0)[1] + R1 * 0.5 * math.sin(math.radians(40))),
              (gx + R1 * math.cos(math.radians(132)), a.iso(1.0, 1.0, 22.0)[1] + R1 * 0.5 * math.sin(math.radians(132))),
              col=C_PUR_HI, amp=8, jag=6, w=1.3, seed=64 + int(t * 9) if seq == "dmg" else 64, a=230 if seq == "dmg" else 170, glow=0.45, glow_r=18)
        sparks(a, SX - 12, SY - 2, 12, seed=71, n=4 if seq != "dmg" else 5)
        dmg_hole(a, gx + 18, gy - 12, 12, seed=33, smoke_n=3, smoke_col=(60, 62, 70))


# ===========================================================================
# 13) 天钩航天基地 skyhook —— 2×2 · 高塔式磁轨弹射器 + 顶部对接环 + 磁悬浮发射轨 + 空投舱
# ===========================================================================
def _pod(a, x, y, s=1.0, hot=0.0, glow_c=(0, 229, 255)):
    """空投舱（竖直胶囊）：y 为舱底中心。hot>0 防热盾灼热。"""
    w_ = 6.5 * s; h_ = 18.0 * s
    a.poly([(x - w_, y), (x + w_, y), (x + w_, y - h_ * 0.62), (x - w_, y - h_ * 0.62)], rgba("#8c99a6"), outline=(26, 32, 38, 235), ow=0.9)
    a.poly([(x - w_, y), (x - w_ * 0.1, y), (x - w_ * 0.1, y - h_ * 0.62), (x - w_, y - h_ * 0.62)], rgba("#b6c2ce"))
    a.ell(x, y - h_ * 0.70, w_, h_ * 0.30, "#c3ced9", outline=(26, 32, 38, 235), ow=0.9)
    a.line([(x - w_, y - h_ * 0.38), (x + w_, y - h_ * 0.38)], glow_c, w=1.4, a=235, cap=False)
    a.dot(x, y - h_ * 0.74, 1.6 * s, glow_c)
    a.poly([(x - w_ - 1.5 * s, y), (x - w_ + 1 * s, y), (x - w_ + 1 * s, y - h_ * 0.20), (x - w_ - 1.5 * s, y - h_ * 0.14)], "#6f7c89")
    a.poly([(x + w_ + 1.5 * s, y), (x + w_ - 1 * s, y), (x + w_ - 1 * s, y - h_ * 0.20), (x + w_ + 1.5 * s, y - h_ * 0.14)], "#5d6a77")
    if hot > 0.02:
        # 防热盾灼热
        a.ell(x, y + 1, w_ * 1.15, h_ * 0.18, (255, 170, 70), a=int(220 * hot))
        a.ell(x, y + 0.5, w_ * 0.7, h_ * 0.10, (255, 244, 200), a=int(235 * hot))
        a.poly([(x - w_ * 0.8, y + 1), (x + w_ * 0.8, y + 1), (x, y + 6 + 16 * hot)], rgba((255, 140, 50), int(190 * hot)))
        a.glow(x, y + 4, 16, (255, 150, 60), 0.5 * hot)


@reg("skyhook")
def b_skyhook(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    lift = 0.45; pod_p = None; released = 0.0; ring_spin = 0.0
    if seq == "idle":
        lift = 0.4 + 0.5 * beat(t, 0, 1); ring_spin = t
    elif seq == "active":
        lift = 0.6 + 0.4 * beat(t, 0, 1); pod_p = (t % 1.0); ring_spin = t * 2
    elif seq == "action":
        lift = 1.0; ring_spin = t * 2
        if t < 0.20:
            pod_p = 0.0
        elif t < 0.58:
            u = (t - 0.20) / 0.38
            pod_p = u ** 1.5
        else:
            pod_p = 1.0
            released = (t - 0.58) / 0.42
    SILVER = "#d3dbe2"; SILVER_D = "#a9b5c0"

    # ---- 平台基座 ----
    a.box(0.26, 1.74, 0.26, 1.74, 0, 10, "#9aa7b4", top="#b3bfcb", sw=sh("#a8b4c0", 0.86), se=sh("#a8b4c0", 0.62), outline=C_FRAME)
    a.box(0.40, 1.60, 0.40, 1.60, 10, 15, "#7f8c99", top="#97a4b1", outline=C_FRAME)
    # 平台青色灯带（前沿）
    strip_lights(a, a.iso(0.44, 1.60, 15.6), a.iso(1.56, 1.60, 15.6), 9, P["m"] if not dmg else (84, 90, 96), a_=238, r=1.5)
    strip_lights(a, a.iso(1.60, 0.44, 15.6), a.iso(1.60, 1.56, 15.6), 9, P["m"] if not dmg else (84, 90, 96), a_=238, r=1.5)
    if not dmg:
        for u in (0.25, 0.75):
            px_, py_ = a.iso(0.44 + 1.12 * u, 1.60, 15.6); a.glow(px_, py_, 18, P["m"], 0.32 * lift)
            px2, py2 = a.iso(1.60, 0.44 + 1.12 * u, 15.6); a.glow(px2, py2, 18, P["m"], 0.28 * lift)
    # 地面回收坪（右前）
    hx_, hy_ = a.iso(1.34, 1.34, 10.6)
    a.ell(hx_, hy_, 20, 10, "#232d36", outline=rgba(mix(P["m"], (60, 70, 80), 0.3), 235), ow=1.4)
    a.ell(hx_, hy_, 12, 6, None, outline=rgba(sh(P["m"], 0.8), 210), ow=1.0)
    a.line([(hx_ - 4, hy_ - 2), (hx_ - 4, hy_ + 2)], "#d7ebf2", w=1.4); a.line([(hx_ + 4, hy_ - 2), (hx_ + 4, hy_ + 2)], "#d7ebf2", w=1.4)
    a.line([(hx_ - 4, hy_), (hx_ + 4, hy_)], "#d7ebf2", w=1.4)

    # ---- 细长塔架（银白，自 z=15 升至 z=168）----
    TX, TY = 0.98, 0.98
    t0 = a.iso(TX, TY, 15.0)
    t1x, t1y = a.iso(TX, TY, 168.0)
    # 塔身（三棱/四棱细柱：正面 + 侧面两条）
    w0 = 8.5; w1 = 4.0
    # 左面（受光）
    a.poly([(t0[0] - w0, t0[1]), (t0[0], t0[1] + w0 * 0.5), (t1x, t1y + w1 * 0.5), (t1x - w1, t1y)], rgba(sh(SILVER, 0.92)), outline=(44, 54, 64, 230), ow=0.8)
    # 右面（背光）
    a.poly([(t0[0], t0[1] + w0 * 0.5), (t0[0] + w0, t0[1]), (t1x + w1, t1y), (t1x, t1y + w1 * 0.5)], rgba(sh(SILVER, 0.64)), outline=(44, 54, 64, 230), ow=0.8)
    # 塔身横向桁架节点
    for k in range(12):
        u = (k + 0.5) / 12.0
        zz = 15 + (168 - 15) * u
        ww = w0 + (w1 - w0) * u
        p_ = a.iso(TX, TY, zz)
        a.line([(p_[0] - ww, p_[1]), (p_[0], p_[1] + ww * 0.5), (p_[0] + ww, p_[1])], "#6f7c89", w=1.2, a=220)
        if k < 11:
            zz2 = 15 + (168 - 15) * (k + 1.0) / 12.0
            ww2 = w0 + (w1 - w0) * ((k + 1.0) / 12.0)
            q_ = a.iso(TX, TY, zz2)
            a.line([(p_[0] - ww, p_[1]), (q_[0], q_[1] + ww2 * 0.5)], "#8794a1", w=1.1, a=205)
            a.line([(p_[0], p_[1] + ww * 0.5), (q_[0] - ww2, q_[1])], "#72808d", w=1.1, a=205)
            a.line([(p_[0], p_[1] + ww * 0.5), (q_[0] + ww2, q_[1])], "#64717e", w=1.1, a=200)
    # 塔身青色升降光带（正面左棱，随时间上行脉冲）
    for k in range(16):
        u0 = k / 16.0; u1 = (k + 1) / 16.0
        um = (u0 + u1) / 2.0
        zz0 = 15 + (160) * u0; zz1 = 15 + (160) * u1
        ww = w0 + (w1 - w0) * um
        p0 = a.iso(TX, TY, zz0); p1 = a.iso(TX, TY, zz1)
        if dmg and k in (5, 6):
            continue
        # 上行光脉冲：亮段位置 = (t - lift*k/16) 循环
        ph = ((um - (t if seq in ("idle", "active", "action") else 0.0)) % 1.0)
        br = 0.35 + 0.65 * math.exp(-((ph - 0.5) / 0.16) ** 2) * (0.65 + 0.35 * lift)
        if seq == "active":
            br = 0.45 + 0.55 * math.exp(-((((um * 2 - t * 2) % 1.0) - 0.5) / 0.22) ** 2)
        c_ = mix(P["m"], (60, 70, 80), 1.0 - (br if not dmg else 0.15))
        a.line([(p0[0] - ww * 0.72, p0[1] + ww * 0.10), (p1[0] - ww * 0.72, p1[1] + ww * 0.10)], c_, w=1.9, a=245, cap=False)
    if not dmg:
        gg = a.iso(TX, TY, 15 + 160 * ((0.5 + (t if seq in ("idle", "active") else 0.0)) % 1.0))
        a.glow(gg[0] - 6, gg[1], 14, P["m"], 0.36 * lifting(lift))

    # ---- 侧面磁轨弹射架（塔左侧的斜向发射导轨）----
    rb = a.iso(0.44, 1.24, 15.0)        # 轨底
    rt = a.iso(0.80, 0.98, 152.0)       # 轨顶
    def rail_pt(u, off=0.0):
        x = rb[0] + (rt[0] - rb[0]) * u + off; y = rb[1] + (rt[1] - rb[1]) * u + off * 0.45
        return (x, y)
    # 主轨梁
    a.line([rail_pt(0), rail_pt(1)], (58, 68, 78), w=8.0)
    a.line([rail_pt(0), rail_pt(1)], SILVER, w=5.2)
    a.line([rail_pt(0, -2.4), rail_pt(1, -2.4)], sh(SILVER, 1.1), w=1.4, a=235)
    a.line([rail_pt(0, 2.2), rail_pt(1, 2.2)], sh(SILVER, 0.55), w=1.6, a=235)
    # 磁悬浮发光槽
    a.line([rail_pt(0.02, -0.6), rail_pt(0.98, -0.6)], mix(P["m"], SILVER, 1.0 - (0.35 + 0.55 * lift) if not dmg else 0.85), w=1.9, a=240)
    # 轨枕（横档）
    for k in range(10):
        u = 0.06 + k * 0.095
        p0 = rail_pt(u, -5.5); p1 = rail_pt(u, 5.5)
        a.line([p0, p1], "#5d6a77", w=1.6, a=235)
        a.line([(p0[0], p0[1] - 0.8), (p1[0], p1[1] - 0.8)], "#b9c5d0", w=0.9, a=220)
    # 斜撑（塔身 → 轨道）
    for u in (0.22, 0.5, 0.78):
        pr = rail_pt(u); tt = a.iso(TX, TY, 15 + (168 - 15) * ((pr[0] - rb[0]) / (rt[0] - rb[0])) * 0.96)
        a.line([pr, tt], "#7f8c99", w=2.2); a.line([pr, tt], "#b9c5d0", w=1.0)

    # ---- 空投舱挂架（塔右侧 3 个挂舱）----
    for k in range(3):
        zz = 66 + k * 17
        px_, py_ = a.iso(TX + 0.12, TY, zz)
        if dmg and k == 1:
            # 挂架损坏：空舱脱落
            continue
        a.line([(px_ - 3, py_), (px_ + 11, py_)], "#55616d", w=2.2)
        _pod(a, px_ + 11, py_ + 9, 0.72, hot=0.0, glow_c=P["m"] if not dmg else (100, 110, 118))

    # ---- 顶部太空对接环 + 信标 ----
    _cxr = a.iso(TX, TY, 168.0)
    CXr = CYr = _cxr
    rr = 27.0; wr = 5.0
    # 环后半
    for k in range(24):
        th0 = math.radians(180 + 180.0 * k / 24.0); th1 = math.radians(180 + 180.0 * (k + 1) / 24.0)
        f = 0.62
        a.poly([(CXr[0] + rr * math.cos(th0), CYr[1] + rr * 0.5 * math.sin(th0)), (CXr[0] + rr * math.cos(th1), CYr[1] + rr * 0.5 * math.sin(th1)),
                (CXr[0] + (rr + wr) * math.cos(th1), CYr[1] + (rr + wr) * 0.5 * math.sin(th1)), (CXr[0] + (rr + wr) * math.cos(th0), CYr[1] + (rr + wr) * 0.5 * math.sin(th0))], rgba(sh(SILVER, f)))
    # 环前+顶面
    for k in range(24):
        th0 = math.radians(0 + 180.0 * k / 24.0); th1 = math.radians(0 + 180.0 * (k + 1) / 24.0)
        f = 0.90 + 0.22 * math.sin(th0)
        a.poly([(CXr[0] + rr * math.cos(th0), CYr[1] + rr * 0.5 * math.sin(th0)), (CXr[0] + rr * math.cos(th1), CYr[1] + rr * 0.5 * math.sin(th1)),
                (CXr[0] + (rr + wr) * math.cos(th1), CYr[1] + (rr + wr) * 0.5 * math.sin(th1)), (CXr[0] + (rr + wr) * math.cos(th0), CYr[1] + (rr + wr) * 0.5 * math.sin(th0))], rgba(sh(SILVER, f)))
    for i in range(19):
        th = math.radians(180.0 * i / 18.0)
        pass
    top_pts = [(CXr[0] + (rr + wr * 0.6) * math.cos(math.radians(180.0 * i / 16.0)), CYr[1] + (rr + wr * 0.6) * 0.5 * math.sin(math.radians(180.0 * i / 16.0))) for i in range(17)]
    a.line(top_pts, sh(SILVER, 1.2), w=1.2, a=225)
    # 对接环内圈发光（旋转灯点）
    for k in range(6):
        th = math.radians(180.0 * ((k / 6.0 + ring_spin) % 1.0))
        px_ = CXr[0] + (rr + wr * 0.5) * math.cos(th); py_ = CYr[1] + (rr + wr * 0.5) * 0.5 * math.sin(th)
        c_ = P["m"] if not dmg else (100, 104, 110)
        a.dot(px_, py_, 2.0, c_)
        if not dmg:
            a.glow(px_, py_, 8, P["m"], 0.4)
    # 中心桅杆 + 塔顶天线
    a.line([(CXr[0], CYr[1]), (CXr[0], CYr[1] - 22)], "#8794a1", w=2.6)
    a.line([(CXr[0] - 6, CYr[1] - 12), (CXr[0] + 6, CYr[1] - 12)], "#b9c5d0", w=1.4)
    a.dot(CXr[0], CYr[1] - 24, 2.6, P["m"] if not dmg else (110, 110, 114))
    if not dmg:
        blink = seq in ("idle", "active", "action") and (t % 0.5) < 0.3
        a.glow(CXr[0], CYr[1] - 24, 10, P["m"], 0.5 if blink else 0.2)

    # ---- 空投舱沿轨运动 / 释放 ----
    if pod_p is not None and not dmg:
        u = pod_p
        bp = rail_pt(u, 2.0)
        if seq == "action" and u >= 0.999 and released > 0.0:
            pass
        else:
            # 沿轨上行的尾焰/光迹
            for j in range(1, 5):
                uj = max(0.0, u - j * 0.035)
                pp = rail_pt(uj, 2.0)
                a.dot(pp[0], pp[1] - 4, 3.6 - j * 0.6, P["m"], a=int(190 - j * 40))
            _pod(a, bp[0], bp[1] - 2, 1.05, hot=0.35 if u > 0.35 else 0.0, glow_c=P["m"])
            a.glow(bp[0], bp[1] - 10, 20, P["m"], 0.36 + 0.3 * u)
            # 弹出瞬间冲击环
            if seq == "action" and 0.56 <= t < 0.70:
                k = (t - 0.56) / 0.14
                a.arc_line(bp[0], bp[1] - 8, 10 + 26 * k, (10 + 26 * k) * 0.5, 0, 360, P["hi"], w=2.2 - 1.2 * k, a=int(220 * (1 - k)))
    if seq == "action" and released > 0.0 and not dmg:
        u0 = 1.0
        bp = rail_pt(u0, 2.0)
        r = released
        x = bp[0] + 34 * r + 3 * math.sin(r * 7); y = bp[1] - 10 - 30 * r - 8 * r * r
        # 尾迹
        for j in range(1, 6):
            rr_ = max(0.0, r - j * 0.06)
            xx = bp[0] + 34 * rr_ + 3 * math.sin(rr_ * 7); yy = bp[1] - 10 - 30 * rr_ - 8 * rr_ * rr_
            a.dot(xx, yy, 3.2 - j * 0.4, P["m"], a=int(180 - j * 28))
            a.dot(xx, yy, 1.6 - j * 0.2, (255, 240, 200), a=int(160 - j * 26))
        _pod(a, x, y, 1.05, hot=0.8, glow_c=(255, 220, 170))
        # 减速伞（后段）
        if r > 0.45:
            ch = min(1.0, (r - 0.45) / 0.25)
            cy_ = y - 22 * ch
            a.poly([(x - 14 * ch, cy_ + 4), (x + 14 * ch, cy_ + 4), (x + 10 * ch, cy_ - 4 * ch), (x - 10 * ch, cy_ - 4 * ch)], rgba((236, 242, 248), int(210 * ch)), outline=(80, 92, 104, 220), ow=0.9)
            a.line([(x - 8 * ch, cy_ + 3), (x, y - 14)], "#d5dde4", w=1.0, a=int(220 * ch))
            a.line([(x + 8 * ch, cy_ + 3), (x, y - 14)], "#d5dde4", w=1.0, a=int(220 * ch))
            a.line([(x, cy_ + 4), (x, y - 14)], "#d5dde4", w=1.0, a=int(220 * ch))
        a.glow(x, y - 4, 22, P["m"], 0.45)

    # ---- 受损 ----
    if dmg:
        # 塔身中段断裂/扭曲 + 烟 + 电弧
        mx_, my_ = a.iso(TX, TY, 96.0)
        a.smoke(mx_, my_ - 8, 11, n=5 if seq != "dmg" else 4, seed=47, a=135, col=(60, 64, 72))
        dmg_hole(a, mx_, my_, 9, seed=43, smoke_n=0, ember=True, scorch=False)
        A_ = a.iso(0.44, 1.24, 15); B_ = rail_pt(0.42)
        sparks(a, A_[0] + 10, A_[1] - 30, 12, seed=49, n=4 if seq != "dmg" else 5)
        if seq == "dmg" and (t % 0.5) < 0.3:
            a.arc((mx_ - 18, my_ + 6), (mx_ + 14, my_ - 12), col=(190, 230, 255), amp=9, jag=5, w=1.3, seed=911 + int(t * 9), a=240, glow=0.5, glow_r=18)
        # 顶部对接环缺一块
        a.poly([(CXr[0] - 26, CYr[1] - 4), (CXr[0] - 8, CYr[1] - 12), (CXr[0] - 4, CYr[1] - 2), (CXr[0] - 22, CYr[1] + 6)], rgba((20, 26, 32), 240))


def lifting(v):
    return 0.5 + 0.5 * v


# ===========================================================================
# 14) 地基核弹井 silo —— 1×1 · 混凝土圆堡 + 黄黑条纹圆井盖 + 紫色反物质导弹标记 + 警戒塔
# ===========================================================================
@reg("silo")
def b_silo(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    lid_open = 0.0; m_rise = 0.0; m_flame = 0.0; warn = 0.55
    if seq == "idle":
        warn = 0.35 + 0.35 * beat(t, 0, 1)
    elif seq == "active":
        warn = 0.55 + 0.45 * beat(t, 0, 1, sharp=0.6) + 0.12 * math.sin(2 * math.pi * t * 4)
    elif seq == "action":
        lid_open = one(t, 0.0, 0.30, 0.94, 1.0)
        m_rise = one(t, 0.28, 0.74, 0.94, 1.0)
        m_flame = one(t, 0.68, 0.80, 0.90, 1.0)
        warn = 1.0
    CONC = "#9fa5a5"; CONC_L = "#b9bebe"
    SX, SY = a.iso(0.5, 0.5, 0)

    # ---- 混凝土圆堡基座 ----
    a.cyl(0.5, 0.5, 45, 0, 8, "#8f9696", top=CONC, hi=0.30, n=22, lo=0.56, hi_sh=1.12)
    a.cyl(0.5, 0.5, 39, 8, 14, "#a2a8a8", top=CONC_L, hi=0.30, n=20, lo=0.60)
    # 圆堡侧壁射击孔
    for k in range(7):
        th = math.radians(14 + 25 * k)
        px_ = SX + 39.2 * math.cos(th); py_ = SY - 10 + 19.6 * math.sin(th)
        a.ell(px_, py_, 2.6, 1.3, (22, 26, 30), a=235)

    # ---- 圆形发射井口（井盖开时露出的暗井）----
    lx, ly = a.iso(0.5, 0.5, 14.4)
    a.ell(lx, ly, 31, 15.5, "#0c1114")
    a.ell(lx, ly, 31, 15.5, None, outline=rgba("#5c6266", 235), ow=1.6)
    if dmg:
        # 受损：井口殉爆火球
        a.ell(lx, ly, 24, 12, (255, 120, 30), a=235)
        a.ell(lx, ly - 3, 14, 8, (255, 220, 130), a=240)
        for k in range(4):
            a.flame(lx - 12 + k * 8, ly - 2, 13 + 3 * math.sin(t * 6 + k) if seq == "dmg" else 12, seed=300 + k + int(t * 5 if seq == "dmg" else 0), inten=0.9)
        a.smoke(lx + 2, ly - 16, 12, n=5 if seq != "dmg" else 4, seed=53, a=142, col=(52, 52, 56))
        a.glow(lx, ly - 4, 34, (255, 130, 40), 0.45 * (flick if seq == "dmg" else 0.7))

    # ---- 导弹（开井 / 升空时可见）----
    if not dmg and lid_open > 0.02:
        # 导弹中心 x = lx + 2；底部随 m_rise 上升：从井下 (ly+6) 升到 ly-38
        base_y = ly + 8 - (8 + 46) * m_rise
        mx_ = lx + 1
        top_y = base_y - 44
        # 尾焰（m_flame>0 或上升时的小火焰）
        fl = max(m_flame, 0.25 * m_rise if m_rise > 0.05 else 0.0)
        if fl > 0.02:
            a.poly([(mx_ - 5, base_y), (mx_ + 5, base_y), (mx_ + 1.5, base_y + 16 + 20 * m_flame), (mx_ - 1.5, base_y + 16 + 20 * m_flame)], rgba((255, 230, 160), int(235 * fl)))
            a.poly([(mx_ - 8, base_y), (mx_ + 8, base_y), (mx_ + 2, base_y + 22 + 30 * m_flame), (mx_ - 2, base_y + 22 + 30 * m_flame)], rgba((255, 150, 50), int(150 * fl)))
            a.glow(mx_, base_y + 10 + 12 * m_flame, 34 + 18 * m_flame, (255, 150, 60), 0.55 * fl)
        # 弹体
        a.poly([(mx_ - 4.6, base_y), (mx_ + 4.6, base_y), (mx_ + 4.6, top_y + 9), (mx_ - 4.6, top_y + 9)], rgba("#dfe5ea"), outline=(36, 44, 52, 235), ow=0.9)
        a.poly([(mx_ + 1.2, base_y), (mx_ + 4.6, base_y), (mx_ + 4.6, top_y + 9), (mx_ + 1.2, top_y + 9)], rgba("#a9b4be"))
        # 紫色反物质带
        a.poly([(mx_ - 4.6, top_y + 17), (mx_ + 4.6, top_y + 17), (mx_ + 4.6, top_y + 22), (mx_ - 4.6, top_y + 22)], rgba(C_PUR_M))
        a.poly([(mx_ - 4.6, base_y - 10), (mx_ + 4.6, base_y - 10), (mx_ + 4.6, base_y - 6), (mx_ - 4.6, base_y - 6)], rgba(C_PUR_M))
        # 弹头（紫尖锥）
        a.poly([(mx_ - 4.6, top_y + 9), (mx_ + 4.6, top_y + 9), (mx_, top_y)], rgba(C_PUR_HI), outline=(70, 44, 130, 235), ow=0.9)
        # 尾翼
        a.poly([(mx_ - 4.6, base_y), (mx_ - 8.5, base_y + 2), (mx_ - 8.5, base_y - 6), (mx_ - 4.6, base_y - 7)], rgba("#8d99a5"), outline=(36, 44, 52, 235), ow=0.8)
        a.poly([(mx_ + 4.6, base_y), (mx_ + 8.5, base_y + 2), (mx_ + 8.5, base_y - 6), (mx_ + 4.6, base_y - 7)], rgba("#6c7884"), outline=(36, 44, 52, 235), ow=0.8)
        a.glow(mx_, top_y + 6, 16, C_PUR_M, 0.40)
        # 发射光柱（全图可见尾焰 → 底座光晕）
        if m_flame > 0.05:
            a.poly([(mx_ - 9, ly + 2), (mx_ + 9, ly + 2), (mx_ + 3, ly - 44), (mx_ - 3, ly - 44)], rgba((255, 220, 150), int(110 * m_flame)))

    # ---- 厚重圆形井盖（滑动开启）----
    if not dmg and lid_open < 0.98:
        # 井盖向右（+x）滑开：用椭圆叠放表现圆盘平移（极简：画成椭圆盖，x 偏移）
        offx = 17.0 * lid_open
        cx_ = lx + offx; cy_ = ly + 2.0 * lid_open
        rx_ = 31.5; ry_ = 16.0
        # 盖侧面厚度
        a.ell(cx_, cy_ + 3.2, rx_, ry_, "#5c6367")
        # 盖面：混凝土 + 黄黑警示环
        a.ell(cx_, cy_, rx_, ry_, "#b4b9b9", outline=(44, 50, 54, 235), ow=1.3)
        n = 16
        for k in range(n):
            th0 = math.radians(360.0 * k / n); th1 = math.radians(360.0 * (k + 1) / n)
            c_ = C_YEL if k % 2 == 0 else (30, 32, 34)
            pts = [(cx_ + 30.5 * math.cos(th0), cy_ + 15.5 * math.sin(th0)), (cx_ + 30.5 * math.cos(th1), cy_ + 15.5 * math.sin(th1)),
                   (cx_ + 25.5 * math.cos(th1), cy_ + 13.0 * math.sin(th1)), (cx_ + 25.5 * math.cos(th0), cy_ + 13.0 * math.sin(th0))]
            a.poly(pts, rgba(c_ if not dmg else sh(c_, 0.8)))
        a.ell(cx_, cy_, 24.0, 12.2, "#a6abab", outline=(52, 58, 62, 235), ow=1.1)
        a.ell(cx_, cy_, 17.0, 8.6, "#8e9494", outline=(60, 66, 70, 230), ow=1.0)
        # 中心：紫色反物质导弹标记（圆徽 + 紫色导弹符号）
        a.ell(cx_, cy_, 12.5, 6.4, "#2a2f3a", outline=rgba(C_PUR_M, 240), ow=1.3)
        # 导弹图标（小火箭：尖锥 + 身 + 尾翼）
        a.poly([(cx_, cy_ - 5.4), (cx_ + 2.4, cy_ - 0.6), (cx_ - 2.4, cy_ - 0.6)], rgba(C_PUR_HI))
        a.poly([(cx_ - 2.4, cy_ - 0.6), (cx_ + 2.4, cy_ - 0.6), (cx_ + 2.4, cy_ + 3.2), (cx_ - 2.4, cy_ + 3.2)], rgba(C_PUR_M))
        a.poly([(cx_ - 2.4, cy_ + 1.2), (cx_ - 4.6, cy_ + 4.2), (cx_ - 2.4, cy_ + 3.6)], rgba(C_PUR_HI))
        a.poly([(cx_ + 2.4, cy_ + 1.2), (cx_ + 4.6, cy_ + 4.2), (cx_ + 2.4, cy_ + 3.6)], rgba(C_PUR_HI))
        if not dmg:
            a.glow(cx_, cy_ + 0.5, 10, C_PUR_M, 0.22 + 0.20 * warn)
        # 盖面螺栓
        for k in range(8):
            th = math.radians(22.5 + 45 * k)
            a.dot(cx_ + 21 * math.cos(th), cy_ + 10.7 * math.sin(th), 1.1, (54, 60, 64))
        # 开启时的滑轨灰尘/震动线
        if lid_open > 0.15:
            a.line([(lx - 32, ly + 15), (lx - 38 - 4 * lid_open, ly + 17)], "#8b9191", w=1.4, a=int(180 * lid_open))

    # ---- 发射井架（后左 A 形钢架）+ 顶部警示灯 ----
    g0 = a.iso(0.24, 0.72, 8)
    g1 = a.iso(0.24, 0.72, 52)
    a.line([g0, g1], "#4a5561", w=4.6); a.line([g0, g1], "#96a3b0", w=2.2)
    h0 = a.iso(0.24, 0.22, 8); h1 = a.iso(0.24, 0.52, 52)
    a.line([h0, h1], "#4a5561", w=4.6); a.line([h0, h1], "#96a3b0", w=2.2)
    a.line([g1, h1], "#3f4a56", w=5.0); a.line([g1, h1], "#8d9aa7", w=2.4)
    # 横梁夹具（部分遮挡导弹上方，保持"井架"感）
    mid = a.iso(0.24, 0.5, 52.5)
    if not dmg:
        a.line([(g1[0], g1[1] - 4), (g1[0] + 22, g1[1] - 9)], "#59657280".replace("80", ""), w=3.0)
        a.line([(g1[0], g1[1] - 5), (g1[0] + 22, g1[1] - 10)], "#aab6c2", w=1.4)
    # 警示灯（顶部）
    blink = 0.35 + 0.65 * warn
    a.line([(g1[0], g1[1]), (g1[0], g1[1] - 8)], "#3f4a56", w=2.2)
    a.dot(g1[0], g1[1] - 10, 2.4, mix((255, 190, 80), (255, 70, 50), 0.5 + 0.5 * math.sin(t * 6.28)) if not dmg else (120, 90, 60))
    if not dmg:
        a.glow(g1[0], g1[1] - 10, 10, (255, 120, 60), 0.5 * blink)

    # ---- 警戒塔（右后角小塔）----
    bx0, by0 = 0.80, 0.22
    a.box(bx0, bx0 + 0.07, by0, by0 + 0.07, 0, 30, "#8b98a5", top="#b0bcc8", sw=sh("#9aa7b4", 0.86), se=sh("#9aa7b4", 0.62), outline=C_FRAME)
    a.box(bx0 - 0.05, bx0 + 0.12, by0 - 0.05, by0 + 0.12, 30, 40, "#a3b0bc", top="#c6d1db", outline=C_FRAME)
    a.face_cy(bx0 - 0.02, bx0 + 0.09, by0 + 0.12, 33, 37.5, (18, 30, 40) if not dmg else (16, 16, 18))
    # 探照灯（塔顶小灯）
    px_, py_ = a.iso(bx0 + 0.035, by0 + 0.035, 42.5)
    a.dot(px_, py_, 2.0, (255, 236, 170) if not dmg else (90, 90, 90))
    if not dmg:
        a.glow(px_, py_, 8, (255, 230, 150), 0.35)
        if seq == "active" or seq == "action":
            sw = math.radians(-90 + 70 * math.sin(2 * math.pi * t))
            sp_ = a.iso(bx0 + 0.03, by0 + 0.03, 40)
            a.poly([sp_, (sp_[0] + math.cos(sw - 0.18) * 26, sp_[1] + math.sin(sw - 0.18) * 18), (sp_[0] + math.cos(sw + 0.18) * 26, sp_[1] + math.sin(sw + 0.18) * 18)], rgba((255, 240, 180), 46))
    if not dmg and seq == "action" and m_rise > 0.3:
        # 发射瞬间全图可见光柱（井口向上）
        k_ = m_rise
        a.poly([(lx - 7, ly - 2), (lx + 7, ly - 2), (lx + 13, ly - 60 * k_), (lx - 13, ly - 60 * k_)], rgba((255, 236, 190), int(70 * m_flame + 20)))
        a.glow(lx, ly - 20 * k_, 40, (255, 190, 110), 0.40 * m_flame)

    # ---- 受损 ----
    if dmg:
        # 井盖炸裂掀开一角（斜着的残片）
        rx_, ry_ = lx + 22, ly + 2
        lp_ = L._rot([(0, 0), (26, -6), (24, 8), (2, 12)], 0.0, 0.0, 22)
        a.poly([(rx_ + p_[0], ry_ + p_[1]) for p_ in lp_], rgba("#a3a8a8"), outline=(44, 50, 54, 235), ow=1.1)
        a.line([(rx_ + 3, ry_ + 1), (rx_ + 20, ry_ - 2)], C_YEL, w=1.6, a=225)
        a.crack(lx - 20, ly + 2, 16, seed=71, col=(30, 32, 36), w=1.2, ang=15)
        # 断掉的井架横梁
        try:
            pass
        except Exception:
            pass