#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组 5：经济/电力类 —— 资源处理厂、3D 激光打印工厂、分子裂解站、反物质反应堆。"""
import math

from v3_art import *  # noqa
from v3_b_support import _tring as _tilt_ring2, _dome
from v3_b_core import _tilt_ring
from v3_b_core import _tilt_ring as _tring2

C_FRAME = (30, 38, 46)
C_PUR_HI = (236, 214, 255)
C_PUR_M = (178, 116, 255)
C_PUR_D = (86, 46, 160)
C_ORE = (255, 190, 90)
C_ORE_D = (196, 120, 52)
C_BLUE_SCAN = (120, 210, 255)


def _wire_box(a, x0, x1, y0, y1, z0, z1, col, w=1.2, a_=235, dash=0):
    """等距线框立方体（蓝色线框成型用）。dash>0 时交错短划。"""
    P = {}
    for ix, xx in enumerate((x0, x1)):
        for iy, yy in enumerate((y0, y1)):
            for iz, zz in enumerate((z0, z1)):
                P[(ix, iy, iz)] = a.iso(xx, yy, zz)
    edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    for (e0, e1) in edges:
        p0 = P[e0]; p1 = P[e1]
        if dash:
            segs = dash
            for k in range(segs):
                if k % 2 == 0:
                    q0 = (p0[0] + (p1[0] - p0[0]) * k / segs, p0[1] + (p1[1] - p0[1]) * k / segs)
                    q1 = (p0[0] + (p1[0] - p0[0]) * (k + 1) / segs, p0[1] + (p1[1] - p0[1]) * (k + 1) / segs)
                    a.line([q0, q1], col, w=w, a=a_, cap=False)
        else:
            a.line([p0, p1], col, w=w, a=a_, cap=False)
    return P


def _wire_tank(a, cx, cy, z0, z1, hw, col, w=1.2, a_=235, frac=1.0, dash=0):
    """线框战车轮廓（渐变成型：frac 控制成型高度比例）。"""
    zt = z0 + (z1 - z0) * frac
    _wire_box(a, cx - hw, cx + hw, cy - hw, cy + hw, z0, zt, col, w=w, a_=a_, dash=dash)
    if frac > 0.45:
        # 上部炮塔线框
        h2 = hw * 0.55
        _wire_box(a, cx - h2, cx + h2, cy - h2, cy + h2, zt, min(z1 + 12, zt + 10 * frac), col, w=w, a_=a_, dash=dash)
    if frac > 0.8:
        # 炮管线
        p0 = a.iso(cx, cy, z1 + 6); p1 = a.iso(cx + 0.55, cy - 0.55, z1 + 10)
        a.line([p0, p1], col, w=w + 0.3, a=a_)


# ===========================================================================
# 5) 资源处理厂 resource_plant —— 2×2 · 矿斗 + 倾斜传送带 + 两个精炼罐 + 粗短排气塔 + 卸矿口 + 管道接口
# ===========================================================================
@reg("resource_plant")
def b_resource_plant(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    flow = 0.4; scan = 0.5; dump = 0.0; steam_k = 0.7; lift = 0.0
    if seq == "idle":
        flow = 0.45 + 0.3 * beat(t, 0, 1); scan = (t * 1.0) % 1.0; steam_k = 0.65 + 0.2 * beat(t, 0, 1, 0.3)
    elif seq == "active":
        flow = 0.9; scan = (t * 2.0) % 1.0; steam_k = 1.0; lift = 0.5 + 0.5 * math.sin(2 * math.pi * t)
    elif seq == "action":
        dump = one(t, 0.04, 0.36, 0.62, 0.95)
        flow = 0.5 + 0.5 * dump; scan = (t * 3.0) % 1.0; steam_k = 0.7 + 0.6 * dump; lift = one(t, 0.0, 0.25, 0.6, 1.0)
    IND = "#8b97a3"; IND_L = "#a8b4c0"; TANK = "#aebab5"; TANK_D = "#8a978f"

    # ---- 地坪 ----
    a.box(0.14, 1.86, 0.14, 1.86, 0, 5, "#6d7986", top="#828e9b", outline=C_FRAME)
    # ---- 主厂房（工业灰）----
    HX0, HX1, HY0, HY1, HZ = 0.34, 1.16, 0.58, 1.40, 36.0
    a.box(HX0, HX1, HY0, HY1, 5, HZ, IND, top=IND_L, sw=sh(IND, 0.86), se=sh(IND, 0.62), outline=C_FRAME)
    # 屋顶设备（通风箱 + 管道 + 天窗条）
    a.box(0.44, 0.70, 0.66, 0.92, HZ, HZ + 8, "#6f7c89", top="#8b98a5", outline=C_FRAME)
    a.box(0.86, 1.08, 0.98, 1.22, HZ, HZ + 6, "#77848f", top="#97a4b1", outline=C_FRAME)
    for k in range(3):
        a.line([a.iso(0.42 + k * 0.14, 0.72, HZ + 2.2), a.iso(0.50 + k * 0.14, 0.72, HZ + 2.2)], P["m"] if not dmg else (80, 86, 92), w=2.2, a=235, cap=False)
    # 厂房墙面细节：加强筋 + 窗带
    for k in range(4):
        a.line([a.iso(HX0 + 0.06 + k * 0.2, HY1, 6), a.iso(HX0 + 0.06 + k * 0.2, HY1, HZ - 2)], sh(IND, 0.62), w=1.4, a=220, cap=False)
    a.face_cy(0.84, 1.12, HY1, 24, 30, (20, 32, 42))
    for k in range(3):
        a.line([a.iso(0.86 + k * 0.08, HY1, 27), a.iso(0.90 + k * 0.08, HY1, 27)], mix(P["m"], (20, 32, 42), 0.3 if not dmg else 0.85), w=2.4, a=240, cap=False)

    # ---- 粗短排气塔（厂房左后）----
    ex, ey = 0.50, 0.44
    radiator_tower(a, ex, ey, 9.5, HZ, 66, col="#727f8c", bands=3, pl=0.6 if not dmg else 0.0, steam_n=0, seed=1)
    sx_, sy_ = a.iso(ex, ey, 66)
    a.ell(sx_, sy_, 6.2, 3.2, "#232c35")
    # 排气（浅灰蒸汽，不是黑烟）
    if not dmg:
        a.steam(sx_, sy_ - 3, 7.5 + 2.5 * dump, n=4 if seq != "active" else 5, seed=7 + int(t * 3 if seq == "action" else 0), a=int(120 * steam_k), col=(205, 214, 222), rise=1.6, drift=0.5)
        if seq in ("active", "action"):
            a.steam(sx_ + 3, sy_ - 10, 8.5 + 3 * dump, n=3, seed=17 + int(t * 4), a=int(70 + 60 * dump), col=(214, 222, 230), rise=1.5, drift=0.6)

    # ---- 大型矿斗（后左，倒锥台）+ 矿石 ----
    HPX, HPY = 0.60, 0.34
    rt_, rb_ = 0.21, 0.085
    zt_, zb_ = 62.0 - 4.0 * lift, 34.0
    # 支柱
    for (ox, oy) in [(-1, 1), (1, 1), (1, -1)]:
        a.line([a.iso(HPX + ox * rb_ * 0.9, HPY + oy * rb_ * 0.9, 5), a.iso(HPX + ox * rb_ * 0.95, HPY + oy * rb_ * 0.95, zb_)], "#4a5662", w=3.4)
        a.line([a.iso(HPX + ox * rb_ * 0.9, HPY + oy * rb_ * 0.9, 5), a.iso(HPX + ox * rb_ * 0.95, HPY + oy * rb_ * 0.95, zb_)], "#96a3b0", w=1.4)
    # 斗体（SW / SE 面）
    a.poly([a.iso(HPX - rb_, HPY + rb_, zb_), a.iso(HPX + rb_, HPY + rb_, zb_), a.iso(HPX + rt_, HPY + rt_, zt_), a.iso(HPX - rt_, HPY + rt_, zt_)], rgba(sh("#a5764d", 0.92)), outline=C_FRAME, ow=1.0)
    a.poly([a.iso(HPX + rb_, HPY - rb_, zb_), a.iso(HPX + rb_, HPY + rb_, zb_), a.iso(HPX + rt_, HPY + rt_, zt_), a.iso(HPX + rt_, HPY - rt_, zt_)], rgba(sh("#a5764d", 0.66)), outline=C_FRAME, ow=1.0)
    # 加强箍
    for u in (0.25, 0.62):
        zz = zb_ + (zt_ - zb_) * u; rr = rb_ + (rt_ - rb_) * u
        a.line([a.iso(HPX - rr, HPY + rr, zz), a.iso(HPX + rr, HPY + rr, zz)], "#5d4630", w=1.6, a=230, cap=False)
        a.line([a.iso(HPX + rr, HPY - rr, zz), a.iso(HPX + rr, HPY + rr, zz)], "#4a3826", w=1.6, a=230, cap=False)
    # 斗口 + 矿石
    a.poly([a.iso(HPX - rt_, HPY - rt_, zt_), a.iso(HPX + rt_, HPY - rt_, zt_), a.iso(HPX + rt_, HPY + rt_, zt_), a.iso(HPX - rt_, HPY + rt_, zt_)], rgba("#2c3138"), outline=C_FRAME, ow=1.0)
    rnd = Rnd(11)
    lvl = 0.55 + 0.25 * lift
    for k in range(9):
        ox = rnd.r(-0.72, 0.72) * rt_; oy = rnd.r(-0.72, 0.72) * rt_
        px_, py_ = a.iso(HPX + ox, HPY + oy, zt_ - 1 + rnd.r(0, 3) * lvl)
        c_ = C_ORE if k % 3 else (150, 205, 255)
        a.dot(px_, py_, rnd.r(2.0, 3.4), c_, a=245)
        a.dot(px_ - 0.7, py_ - 0.7, 1.0, (255, 240, 210), a=220)
    if not dmg:
        a.glow(*a.iso(HPX, HPY, zt_), 15, C_ORE, 0.26)

    # ---- 倾斜传送带（矿斗底部 → 厂房顶/精炼罐）----
    ca = a.iso(HPX + 0.05, HPY + 0.10, 33.0)
    cb = a.iso(1.30, 0.66, 50.0)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    Ln = math.hypot(dx, dy) or 1.0
    ux, uy = dx / Ln, dy / Ln
    nx, ny = -uy, ux
    wb = 5.2
    # 皮带（深色）+ 金属边梁
    a.poly([(ca[0] - nx * wb, ca[1] - ny * wb), (cb[0] - nx * wb, cb[1] - ny * wb), (cb[0] + nx * wb, cb[1] + ny * wb), (ca[0] + nx * wb, ca[1] + ny * wb)], rgba("#2c3640"), outline=C_FRAME, ow=1.0)
    for sgn in (-1, 1):
        a.line([(ca[0] + sgn * nx * wb, ca[1] + sgn * ny * wb), (cb[0] + sgn * nx * wb, cb[1] + sgn * ny * wb)], "#c0ccd7", w=1.5, a=235, cap=False)
    # 支腿
    for u in (0.3, 0.62):
        px_ = ca[0] + dx * u; py_ = ca[1] + dy * u
        a.line([(px_, py_ + 3), (px_, py_ + 20 + 6 * u)], "#4e5a66", w=2.6); a.line([(px_ , py_ + 3), (px_, py_ + 20 + 6 * u)], "#8b98a5", w=1.2)
    # 皮带上的矿石（沿带移动）
    for k in range(6):
        u = ((k / 6.0 + (t * flow * 1.2 if seq else 0.0) % 1.0) % 1.0) if seq else (k / 6.0)
        if dmg and 0.35 < u < 0.55:
            continue
        px_ = ca[0] + dx * u; py_ = ca[1] + dy * u - 2.0
        c_ = C_ORE if k % 2 == 0 else (150, 205, 255) if k % 3 == 0 else C_ORE_D
        a.dot(px_, py_, 2.6, c_, a=245); a.dot(px_ - 0.6, py_ - 0.8, 1.0, (255, 244, 214), a=225)
    # 蓝色扫描光（沿传送带扫过的亮线）
    su = scan
    spx, spy = ca[0] + dx * su, ca[1] + dy * su
    c_scan = (C_BLUE_SCAN if not dmg else (100, 110, 120))
    a.line([(spx - nx * (wb + 1.5), spy - ny * (wb + 1.5)), (spx + nx * (wb + 1.5), spy + ny * (wb + 1.5))], c_scan, w=1.8, a=245, cap=False)
    if not dmg:
        a.glow(spx, spy, 16, C_BLUE_SCAN, 0.42)
        # 扫描光幕（扇形薄片）
        q0 = (spx - nx * wb, spy - ny * wb); q1 = (spx + nx * wb, spy + ny * wb)
        a.poly([q0, q1, (q1[0] - ux * 9, q1[1] - uy * 9), (q0[0] - ux * 9, q0[1] - uy * 9)], rgba(C_BLUE_SCAN, 70))

    # ---- 精炼罐 ×2（右侧，带拱顶 + 热气）----
    for k, (tx_, ty_, rr_, hh_, sd) in enumerate([(1.42, 0.58, 17.0, 44.0, 3), (1.68, 1.02, 14.0, 36.0, 5)]):
        a.cyl(tx_, ty_, rr_, 5, 5 + hh_, TANK, top=TANK_D, hi=0.30, n=16, lo=0.56)
        # 拱顶
        hx_, hy_ = a.iso(tx_, ty_, 5 + hh_)
        _dome(a, hx_, hy_, rr_ * 1.0, rr_ * 0.62, TANK_LIGHT if False else "#b9c5c1", lit=1.22, dark=0.55, steps=7)
        # 箍带
        for u in (0.28, 0.62):
            zz = 5 + hh_ * u
            a.arc_line(hx_, hy_ + hh_ * (1 - u), rr_ + 0.2, rr_ * 0.5 + 0.1, 10, 170, "#6c7872", w=1.5, a=225)
        # 压力表/灯
        a.dot(hx_ + rr_ * 0.45, hy_ - hh_ * 0.55, 1.5, P["m"] if not dmg else (90, 88, 86))
        # 热气
        if not dmg:
            a.steam(hx_, hy_ - rr_ * 0.55, 5.5 + 1.5 * dump, n=3, seed=21 + sd + (int(t * 3) if seq in ("active", "action") else 0), a=int((100 if k == 0 else 80) * steam_k), col=(220, 228, 234), rise=1.5, drift=0.35)
        # 罐底管道
        q0 = a.iso(tx_ - 0.15, ty_ + 0.17, 5); q1 = a.iso(1.10 + k * 0.14, 1.32, 5)
        a.line([q0, q1], "#4f5b67", w=3.4); a.line([q0, q1], "#93a0ad", w=1.4)
        a.dot(q1[0], q1[1], 2.2, "#3c4854")

    # ---- 正面卸矿口（SW 面）+ 坡道 + 警示纹 ----
    a.face_cy(0.44, 0.76, HY1, 7, 25, (20, 26, 34))
    a.face_cy(0.46, 0.74, HY1, 9, 23, (36, 46, 58))
    # 卸矿口橙黄框
    for zz in (7.0, 25.0):
        a.line([a.iso(0.42, HY1, zz), a.iso(0.78, HY1, zz)], C_ORE if not dmg else (110, 96, 70), w=1.9, a=240, cap=False)
    for xx in (0.42, 0.78):
        a.line([a.iso(xx, HY1, 7), a.iso(xx, HY1, 25)], C_ORE if not dmg else (110, 96, 70), w=1.9, a=240, cap=False)
    hazard_strip(a, 0.40, 0.80, HY1, (26.2, 29.0))
    # 卸矿坡道（地面到门口）
    a.poly([a.iso(0.44, HY1, 6), a.iso(0.76, HY1, 6), a.iso(0.80, HY1 + 0.26, 0.5), a.iso(0.40, HY1 + 0.26, 0.5)], rgba("#77838f"), outline=C_FRAME, ow=0.9)
    for k in range(4):
        a.line([a.iso(0.48 + k * 0.07, HY1 + 0.02, 5.0 - k * 0.4), a.iso(0.48 + k * 0.07, HY1 + 0.22, 0.9 - k * 0.1)], "#4e5a66", w=1.3, a=220, cap=False)
    # 卸矿时的矿石流（action）
    if not dmg and dump > 0.05:
        rnd = Rnd(41 + int(t * 6))
        for k in range(7):
            ox = rnd.r(-0.12, 0.12); oy = rnd.r(0.0, 0.24); oz = rnd.r(1, 9)
            px_, py_ = a.iso(0.60 + ox, HY1 + oy, oz)
            a.dot(px_, py_, rnd.r(1.8, 2.8), C_ORE, a=int(240 * dump))
        a.glow(*a.iso(0.60, HY1 + 0.1, 6), 18, C_ORE, 0.40 * dump)

    # ---- 侧面资源管道接口（SE 面右）----
    for k, zz in enumerate((14.0, 22.0)):
        p0 = a.iso(HX1, 0.74 + k * 0.16, zz); p1 = (p0[0] + 26, p0[1] + 0.0)
        a.line([p0, p1], "#3c4854", w=5.0); a.line([p0, p1], "#93a0ad", w=2.4)
        a.dot(p1[0], p1[1], 3.4, "#4e5a66"); a.dot(p1[0], p1[1], 1.8, P["m"] if not dmg else (96, 96, 96))
        if not dmg:
            a.glow(p1[0], p1[1], 8, P["m"], 0.30)
    # 管道上的流动光点
    if not dmg and seq:
        for k in range(2):
            u = (t * (1.5 + k * 0.3) + k * 0.5) % 1.0
            p0 = a.iso(HX1, 0.74, 14.0)
            a.dot(p0[0] + 26 * u, p0[1], 1.6, P["hi"], a=220)

    # ---- 受损 ----
    if dmg:
        # 屋顶破口 + 烟 + 余烬
        dmg_hole(a, *a.iso(0.78, 1.02, HZ + 2), 11, seed=35, smoke_n=5 if seq != "dmg" else 4, smoke_col=(64, 66, 72))
        # 传送带断口 + 掉落的矿石
        mx_, my_ = (ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2
        a.poly([(mx_ - 4, my_ - 8), (mx_ + 5, my_ - 4), (mx_ + 2, my_ + 3)], rgba((16, 18, 22), 235))
        for k in range(3):
            a.dot(mx_ - 12 + k * 8, my_ + 22 + k * 3, 2.2, C_ORE_D)
        # 厂房墙面焦痕与污渍
        a.ell(*a.iso(0.62, HY1, 16), 16, 9, (28, 26, 26), a=150)
        a.ell(*a.iso(1.14, 0.98, 20), 10, 12, (40, 34, 30), a=130)
        # 精炼罐焦黑
        a.scorch(*a.iso(1.42, 0.58, 28), 9, 11, a=95)
        a.scorch(*a.iso(1.37, 0.62, 40), 5, 6, a=90)
        # 断裂管道
        px_, py_ = a.iso(HX1, 0.90, 22.0)
        a.line([(px_ + 10, py_ + 6), (px_ + 16, py_ + 12)] if False else [(px_ + 12, py_ + 0.5), (px_ + 15, py_ + 6)], "#5a6672", w=2.6)
        sparks(a, px_ + 12, py_, 9, seed=57, n=3 if seq != "dmg" else 4)
        if seq == "dmg":
            # 抖动的小火苗（余烬）
            a.flame(*a.iso(0.78, 1.0, HZ + 6), 9 + 2 * math.sin(t * 9), seed=90 + int(t * 6), inten=0.8)


TANK_LIGHT = "#b9c5c1"


# ===========================================================================
# 6) 3D 激光打印工厂 printer_factory —— 2×2 · 龙门架 + 打印头 + 材料卷轴 + 机械臂 + 激光网格 + 线框成型
# ===========================================================================
@reg("printer_factory")
def b_printer_factory(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    hxw = 1.0; scanz = 0.45; prog = 0.62; laser = 0.7; burst = 0.0; spin = 0.0
    if seq == "idle":
        hxw = 1.0 + 0.42 * math.sin(2 * math.pi * t); laser = 0.55 + 0.35 * beat(t, 0, 1); spin = t
    elif seq == "active":
        hxw = 1.0 + 0.42 * math.sin(4 * math.pi * t); laser = 0.95; scanz = 0.45 + 0.10 * math.sin(2 * math.pi * t); prog = 0.78; spin = t * 2
    elif seq == "action":
        hxw = 1.0 + 0.44 * math.sin(2 * math.pi * t * 2.0) if t < 0.42 else 1.0
        scanz = 0.25 + 0.62 * one(t, 0.0, 0.42, 0.46, 0.52)
        prog = min(1.0, 0.50 + 0.52 * one(t, 0.0, 0.44, 0.46, 0.52))
        burst = one(t, 0.42, 0.52, 0.66, 0.96)
        laser = 0.8 + 0.3 * (1.0 if t < 0.5 else 0.0); spin = t * 2
    WALL = (196, 216, 232); FR = "#c5d0da"; Z0 = 9.0; ZTOP = 70.0
    LAS_C = (150, 232, 255); LAS_HI = (238, 252, 255)

    # ---- 地坪 ----
    a.box(0.18, 1.82, 0.18, 1.82, 0, Z0, "#7c8895", top="#93a0ad", outline=C_FRAME)
    # 内部打印平台
    a.box(0.56, 1.44, 0.56, 1.44, Z0, Z0 + 3, "#4e5a67", top="#687585", outline=C_FRAME)

    # ---- 后墙（半透明，先画）----
    # 后左墙（cy = 0.22 后侧，由 -cx 面…简化：用两面后墙：世界 cy=0.22 的墙（朝 SW）与 cx=0.22? 后墙位于 iso 上方两侧）
    a.poly([a.iso(0.22, 0.22, Z0), a.iso(1.78, 0.22, Z0), a.iso(1.78, 0.22, ZTOP), a.iso(0.22, 0.22, ZTOP)], rgba(WALL, 60))
    a.poly([a.iso(0.22, 0.22, Z0), a.iso(0.22, 1.78, Z0), a.iso(0.22, 1.78, ZTOP), a.iso(0.22, 0.22, ZTOP)], rgba(WALL, 78))
    # 后墙网格线
    for k in range(5):
        zz = Z0 + (ZTOP - Z0) * (k + 0.5) / 5.0
        a.line([a.iso(0.24, 0.24, zz), a.iso(1.76, 0.24, zz)], (200, 225, 240), w=0.9, a=95, cap=False)
        a.line([a.iso(0.24, 0.24, zz), a.iso(0.24, 1.76, zz)], (200, 225, 240), w=0.9, a=95, cap=False)

    # ---- 材料卷轴（后左两只大线轴，立式）----
    for k, (wx, wy, rr, hh) in enumerate([(0.44, 0.42, 10.0, 30.0), (0.44, 0.70, 8.0, 24.0)]):
        if dmg and k == 1:
            continue
        a.cyl(wx, wy, rr, Z0, Z0 + hh, "#9aa7b3", top="#c0ccd7", hi=0.3, n=12)
        # 缠绕的线材层（多条横向暗线）
        for j in range(5):
            zz = Z0 + 4 + j * (hh - 8) / 4.0
            px_, py_ = a.iso(wx, wy, zz)
            a.arc_line(px_, py_, rr + 0.2, rr * 0.5 + 0.1, 10, 170, (70, 130, 170), w=1.5, a=220)
        # 卷轴端面旋转辐条
        px_, py_ = a.iso(wx, wy, Z0 + hh)
        for j in range(3):
            th = spin * 120.0 + j * 60.0 + k * 30
            a.line([(px_ + 6.5 * math.cos(math.radians(th)), py_ + 3.2 * math.sin(math.radians(th))),
                    (px_ - 6.5 * math.cos(math.radians(th)), py_ - 3.2 * math.sin(math.radians(th)))], "#5f6c79", w=1.2, a=225)
        a.dot(px_, py_, 2.0, P["m"] if not dmg else (90, 90, 90))

    # ---- 内部：线框成型中的单位（蓝色线框，被打印中）----
    if not dmg:
        wcol = mix(LAS_C, (60, 110, 150), 1.0 - 0.55 * prog)
        _wire_tank(a, 1.0, 1.0, Z0 + 3.5, Z0 + 30.0, 0.30, wcol, w=1.2, a_=int(150 + 90 * min(1.0, prog)), frac=prog, dash=0)
        # 线框内部蓝色体积光
        a.poly([a.iso(0.74, 0.74, Z0 + 4), a.iso(1.26, 0.74, Z0 + 4), a.iso(1.26, 0.74, Z0 + 4 + 24 * prog), a.iso(0.74, 0.74, Z0 + 4 + 24 * prog)], rgba(LAS_C, 46))
        a.poly([a.iso(1.26, 0.74, Z0 + 4), a.iso(1.26, 1.26, Z0 + 4), a.iso(1.26, 1.26, Z0 + 4 + 24 * prog), a.iso(1.26, 0.74, Z0 + 4 + 24 * prog)], rgba(LAS_C, 34))
    # ---- 内部机械臂 ×2（左右各一，伸向打印平台）----
    if not dmg:
        for k, (bx, by, sgn) in enumerate([(0.40, 0.92, 1), (1.56, 0.98, -1)]):
            b0 = a.iso(bx, by, Z0 + 4)
            wig = math.sin(2 * math.pi * t + k * 2.1) * (4.0 if seq else 0.0)
            el = (b0[0] + sgn * 12, b0[1] - 24)
            wr = (el[0] + sgn * 16, el[1] - 6 + wig * 0.5)
            tip = (wr[0] + sgn * 9, wr[1] + 5 + wig)
            a.line([b0, el], "#596673", w=5.4); a.line([b0, el], "#d7e0e8", w=2.6)
            a.line([el, wr], "#596673", w=4.4); a.line([el, wr], "#c2ccd7", w=2.0)
            a.line([wr, tip], "#596673", w=3.2); a.line([wr, tip], "#aebac6", w=1.4)
            for p_ in (b0, el, wr):
                a.dot(p_[0], p_[1], 2.6, "#3c4854"); a.dot(p_[0], p_[1], 1.2, P["m"])
            a.dot(tip[0], tip[1], 1.8, LAS_HI); a.glow(tip[0], tip[1], 7, LAS_C, 0.4 * laser)

    # ---- 四角立柱 + 顶部龙门梁 ----
    for (px_, py_) in [(0.22, 0.22), (1.78, 0.22), (0.22, 1.78), (1.78, 1.78)]:
        if dmg and (px_ > 1.5 and py_ > 1.5):
            a.box(px_ - 0.05, px_ + 0.05, py_ - 0.05, py_ + 0.05, Z0, 30, "#9aa7b4", top="#b9c5d1", outline=C_FRAME)
            continue
        a.box(px_ - 0.05, px_ + 0.05, py_ - 0.05, py_ + 0.05, Z0, ZTOP, FR, top=sh(FR, 1.1), sw=sh(FR, 0.84), se=sh(FR, 0.62), outline=C_FRAME)
        # 立柱上的灯带（accent）
        a.line([a.iso(px_, py_ + (0.05 if py_ < 1 else 0.05), Z0 + 4), a.iso(px_, py_ + 0.05, ZTOP - 4)], mix(P["m"], sh(FR, 0.9), 0.35 if not dmg else 0.85), w=1.4, a=230, cap=False)
    # 顶部 X/Y 龙门梁（交叉成网格边框）
    for (wy0, wy1) in [(0.18, 0.28), (1.72, 1.82)]:
        a.box(0.18, 1.82, wy0, wy1, ZTOP, ZTOP + 6, "#b3bfcb", top="#d2dbe2", outline=C_FRAME)
    for (wx0, wx1) in [(0.18, 0.28), (1.72, 1.82)]:
        a.box(wx0, wx1, 0.28, 1.72, ZTOP, ZTOP + 6, "#a9b5c1", top="#c8d2da", outline=C_FRAME)
    # 顶部激光扫描网格（发光网格线，铺在龙门框平面 z=ZTOP+6）
    gz = ZTOP + 6.3
    for k in range(7):
        u = 0.30 + 1.40 * k / 6.0
        c_ = mix(LAS_C, (70, 86, 100), 1.0 - (0.45 + 0.45 * laser)) if not dmg else (88, 94, 102)
        a.line([a.iso(u, 0.30, gz), a.iso(u, 1.70, gz)], c_, w=1.1, a=210, cap=False)
        a.line([a.iso(0.30, u, gz), a.iso(1.70, u, gz)], c_, w=1.1, a=210, cap=False)
    if not dmg:
        a.glow(*a.iso(1.0, 1.0, gz), 46, LAS_C, 0.20 + 0.22 * laser)
        # 网格上的扫描游标（沿对角移动的高亮点）
        cu = 0.30 + 1.40 * ((t * 1.0) % 1.0 if seq in ("idle", "active", "action") else 0.5)
        for k in range(7):
            u = 0.30 + 1.40 * k / 6.0
            a.dot(*a.iso(u, cu, gz), 1.5, LAS_HI, a=235)
            a.dot(*a.iso(cu, u, gz), 1.5, LAS_HI, a=235)

    # ---- 打印头（沿 X 往复扫描，挂于前侧龙门梁下）----
    hxcur = hxw
    # 滑车横梁（Y 向横跨在 x = hxcur 处，z=ZTOP-6）
    a.box(hxcur - 0.045, hxcur + 0.045, 0.30, 1.70, ZTOP - 5, ZTOP - 1, "#6f7c89", top="#93a0ad", outline=C_FRAME)
    # 打印头本体（位于平台上方，y=1.0）
    hd_drop = 0.0
    if dmg:
        hd_drop = 34.0     # 受损：打印头坠落
    zhead = ZTOP - 14 - hd_drop
    a.box(hxcur - 0.085, hxcur + 0.085, 0.92, 1.08, zhead - 16, zhead, "#4d5966", top="#6b7885", sw=sh("#5d6a77", 0.88), se=sh("#5d6a77", 0.62), outline=C_FRAME)
    # 打印头下垂横杆 → 滑车
    a.line([a.iso(hxcur, 1.0, ZTOP - 5), a.iso(hxcur, 1.0, zhead)], "#596673", w=3.4); a.line([a.iso(hxcur, 1.0, ZTOP - 5), a.iso(hxcur, 1.0, zhead)], "#aab7c3", w=1.4)
    # 喷嘴（倒锥）
    nz = a.iso(hxcur, 1.0, zhead - 16)
    a.poly([(nz[0] - 7, nz[1]), (nz[0] + 7, nz[1]), (nz[0] + 2.5, nz[1] + 9), (nz[0] - 2.5, nz[1] + 9)], rgba("#2f3a45"), outline=C_FRAME, ow=0.9)
    a.dot(nz[0], nz[1] + 9.5, 2.6, LAS_HI if not dmg else (90, 80, 70))
    # 激光束 + 扫描光平面
    if not dmg:
        top_z = Z0 + 3.5 + 27.0 * prog
        bz = a.iso(hxcur, 1.0, top_z)
        a.line([(nz[0], nz[1] + 9), (bz[0], bz[1])], LAS_C, w=2.2 + 1.2 * laser, a=235, cap=False)
        a.line([(nz[0], nz[1] + 9), (bz[0], bz[1])], LAS_HI, w=1.0 + 0.6 * laser, a=250, cap=False)
        a.dot(bz[0], bz[1], 2.8, LAS_HI); a.glow(bz[0], bz[1], 13, LAS_C, 0.45 * laser)
        a.glow(nz[0], nz[1] + 9, 16, LAS_C, 0.50 * laser)
        # 当前打印层的扫描光平面（半透明菱形薄片面）
        zs = Z0 + 3.5 + 25.0 * scanz
        a.poly([a.iso(0.72, 0.72, zs), a.iso(1.28, 0.72, zs), a.iso(1.28, 1.28, zs), a.iso(0.72, 1.28, zs)], rgba(LAS_C, 46 + 30 * laser))
        a.poly([a.iso(0.72, 0.72, zs), a.iso(1.28, 0.72, zs), a.iso(1.28, 1.28, zs), a.iso(0.72, 1.28, zs)], None, outline=rgba(LAS_HI, 170), ow=1.0)
        # 成型完成闪光（burst）
        if burst > 0.03:
            c0 = a.iso(1.0, 1.0, Z0 + 18)
            rr = 6 + 26 * burst
            a.arc_line(c0[0], c0[1], rr, rr * 0.5, 0, 360, LAS_HI, w=2.6 - 1.2 * burst, a=int(235 * burst + 20))
            a.glow(c0[0], c0[1], rr * 0.9 + 14, LAS_C, 0.55 * burst)
            for k in range(7):
                th = k * 0.9 + 0.3
                a.line([(c0[0] + rr * 0.35 * math.cos(th), c0[1] + rr * 0.35 * 0.6 * math.sin(th)),
                        (c0[0] + rr * 1.0 * math.cos(th), c0[1] + rr * 1.0 * 0.6 * math.sin(th))], LAS_HI, w=1.6, a=int(220 * burst))

    # ---- 前墙（半透明玻璃幕墙：画在最上层，可透见内部）----
    if not (dmg and True):
        a.poly([a.iso(0.22, 1.78, Z0), a.iso(1.78, 1.78, Z0), a.iso(1.78, 1.78, ZTOP), a.iso(0.22, 1.78, ZTOP)], rgba(WALL, 40 if not dmg else 30))
        a.poly([a.iso(1.78, 0.22, Z0), a.iso(1.78, 1.78, Z0), a.iso(1.78, 1.78, ZTOP), a.iso(1.78, 0.22, ZTOP)], rgba(WALL, 32 if not dmg else 24))
    # 前墙框格（窗棂）
    for k in range(4):
        u = 0.22 + 1.56 * (k + 0.5) / 4.0
        c_ = (208, 230, 244) if not dmg else (140, 150, 160)
        if dmg and k == 2:
            continue
        a.line([a.iso(u, 1.78, Z0), a.iso(u, 1.78, ZTOP)], c_, w=1.2, a=140, cap=False)
        a.line([a.iso(1.78, u, Z0), a.iso(1.78, u, ZTOP)], c_, w=1.2, a=130, cap=False)
    for zz in (Z0 + 20, Z0 + 40, Z0 + 58):
        a.line([a.iso(0.22, 1.78, zz), a.iso(1.78, 1.78, zz)], (208, 230, 244), w=1.0, a=120, cap=False)
        a.line([a.iso(1.78, 0.22, zz), a.iso(1.78, 1.78, zz)], (208, 230, 244), w=1.0, a=110, cap=False)
    # 前墙高光反光条
    a.poly([a.iso(0.36, 1.78, Z0 + 6), a.iso(0.70, 1.78, Z0 + 6), a.iso(0.62, 1.78, ZTOP - 4), a.iso(0.28, 1.78, ZTOP - 4)], (255, 255, 255, 26))

    # ---- 受损 ----
    if dmg:
        # 前墙破洞（露出内部）
        hxp, hyp = a.iso(1.18, 1.78, 36)
        a.poly([(hxp - 22, hyp - 14), (hxp - 6, hyp - 20), (hxp + 10, hyp - 10), (hxp + 22, hyp + 2), (hxp + 8, hyp + 16), (hxp - 12, hyp + 10), (hxp - 24, hyp)], rgba((14, 18, 22), 225))
        a.line([(hxp - 22, hyp - 14), (hxp - 6, hyp - 20), (hxp + 10, hyp - 10)], (220, 235, 245), w=1.3, a=220)
        # 崩落的龙门梁
        _bp = a.iso(hxcur, 1.0, ZTOP - 2)
        _bend = (_bp[0] + 18, _bp[1] + 22)
        a.line([_bp, _bend], "#8d9aa7", w=4.2); a.line([_bp, _bend], "#c9d4de", w=1.8)
        a.poly([(_bp[0] - 3, _bp[1]), (_bp[0] + 4, _bp[1] + 2), (_bp[0] + 1, _bp[1] + 6)], rgba("#2a333d"))
        a.smoke(a.iso(0.9, 1.05, 44)[0], a.iso(0.9, 1.05, 44)[1], 11, n=5 if seq != "dmg" else 4, seed=61, a=138, col=(60, 64, 72))
        dmg_hole(a, *a.iso(0.60, 1.0, 20), 10, seed=63, smoke_n=0, ember=True, scorch=False)
        if seq == "dmg" and (t % 0.5) < 0.3:
            sparks(a, a.iso(1.2, 1.1, 44)[0], a.iso(1.2, 1.1, 44)[1], 12, seed=67, n=4)
            a.flame(a.iso(0.60, 1.0, 22)[0], a.iso(0.60, 1.0, 22)[1], 9 + 2 * math.sin(t * 9), seed=92 + int(t * 6), inten=0.8)


# ===========================================================================
# 15) 分子裂解站 molecular_cracker —— 1×1 · 双裂解炉 + 球形反应釜 + 斜向输送管 + 废墟入口
# ===========================================================================
@reg("molecular_cracker")
def b_molecular_cracker(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    pulse = 0.65; feed = 0.35; surge = 0.0; purple = 0.0; rad = 0.0
    if seq == "idle":
        pulse = beat(t, 0.45, 1.0, 0.0, 1.1); feed = (t) % 1.0
    elif seq == "active":
        purple = 1.0; pulse = beat(t, 0.55, 1.15, 0, 0.9); feed = (t * 1.6) % 1.0; rad = 1.0
    elif seq == "action":
        surge = one(t, 0.0, 0.34, 0.64, 0.95); pulse = 0.7 + 0.5 * surge; feed = (t * 2.4) % 1.0
        purple = 1.0 if 0.15 < t < 0.80 else 0.0; rad = purple
    FURNC = "#7f8fa0"; FURNC_D = "#687888"
    HEAT = mix((255, 138, 42), C_PUR_M, purple * 0.85)
    HEAT_HI = mix((255, 226, 180), C_PUR_HI, purple * 0.8)
    heat_k = (0.45 + 0.55 * pulse) if not dmg else 0.18 * flick

    # ---- 地坪 ----
    a.box(0.12, 0.88, 0.12, 0.88, 0, 7, "#6b7886", top="#83909d", outline=C_FRAME)
    # ---- 额外散热器（反物质催化模式下展开；active 状态）----
    if rad > 0.3 and not dmg:
        for k in range(3):
            px_, py_ = a.iso(0.86 + 0.02 * k, 0.46 + 0.03 * k, 8 + k * 2)
            a.poly([(px_ - 2, py_), (px_ + 16 + k * 2, py_ - 6), (px_ + 16 + k * 2, py_ + 8), (px_ - 2, py_ + 12)], rgba(sh("#8e9cab", 0.85 + 0.07 * k)), outline=C_FRAME, ow=0.9)
            a.line([(px_ + 2, py_ + 2), (px_ + 13 + k * 2, py_ - 2)], HEAT, w=1.3, a=int(150 + 80 * pulse))

    # ---- 两个高耸裂解炉（左高右矮，灰蓝）----
    for k, (fx, fy, rr, hh, sd) in enumerate([(0.31, 0.30, 13.5, 64.0, 2), (0.70, 0.28, 11.5, 50.0, 4)]):
        if dmg and k == 0:
            # 受损：左炉倾斜断顶（只画残段）
            a.cyl(fx, fy, rr, 7, 7 + hh * 0.55, FURNC, top="#3a444e", hi=0.30, n=14, lo=0.50)
            cx_, cy_ = a.iso(fx, fy, 7 + hh * 0.55)
            a.smoke(cx_, cy_ - 4, 8, n=4 + (1 if seq == "dmg" else 0), seed=sd + 50, a=135, col=(56, 58, 64))
            continue
        a.cyl(fx, fy, rr, 7, 7 + hh, FURNC, top="#9dade0".replace("e0", "bc"), hi=0.30, n=14, lo=0.50, hi_sh=1.14)
        # 顶部法兰环 + 排气小帽
        tx_, ty_ = a.iso(fx, fy, 7 + hh)
        a.ell(tx_, ty_, rr + 1.2, rr * 0.5 + 0.6, "#55626f")
        a.ell(tx_, ty_, rr * 0.72, rr * 0.36, "#2c3640")
        a.ell(tx_, ty_ - 2.5, rr * 0.5, rr * 0.25, "#8e9cab")
        # 炉体上的横向箍带
        for u in (0.22, 0.48, 0.74):
            zz = 7 + hh * u
            px_, py_ = a.iso(fx, fy, zz)
            a.arc_line(px_, py_, rr + 0.2, rr * 0.5 + 0.1, 8, 172, "#4a5764", w=1.5, a=220)
        # 橙色加热缝（3 条竖向亮缝，脉动）
        for j in range(3):
            th = math.radians(52 + 38 * j)
            sx_ = tx_[0] + (rr + 0.2) * math.cos(th) * 0.99 if False else 0
        pxc, pyc = a.iso(fx, fy, 0)
        for j in range(3):
            th = math.radians(48 + 42 * j)
            x_off = rr * math.cos(th); y_mid = rr * 0.5 * math.sin(th)
            p0 = (pxc + x_off, pyc - (7 + hh * 0.86) + y_mid)
            p1 = (pxc + x_off, pyc - (7 + hh * 0.14) + y_mid)
            a.line([p0, p1], mix(HEAT, FURNC, 1.0 - 0.25 - 0.75 * heat_k), w=2.6, a=240, cap=False)
            a.line([p0, p1], HEAT_HI, w=1.1, a=int(90 + 150 * heat_k), cap=False)
            if heat_k > 0.35:
                a.glow((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, rr * 1.25, HEAT, 0.30 * heat_k)
        # 炉顶蒸汽
        if not dmg:
            a.steam(tx_, ty_ - 2, 4.5 + 1.5 * surge, n=3, seed=sd + (int(t * 3) if seq in ("active", "action") else 0), a=int(80 + 50 * heat_k), col=(mute_col(mix((218, 226, 234), C_PUR_HI, purple * 0.7))), rise=1.5, drift=0.3)
    # 左右炉之间的连通管
    a.line([a.iso(0.31, 0.36, 42), a.iso(0.66, 0.36, 40)], "#3f4c58", w=4.2); a.line([a.iso(0.31, 0.36, 42), a.iso(0.66, 0.36, 40)], "#93a1ae", w=1.8)

    # ---- 球形反应釜（前中）----
    RX, RY = a.iso(0.42, 0.66, 26.0)
    if not dmg:
        a.sphere(RX, RY, 19.5, "#8fa1b3", lit=1.30, dark=0.42)
        # 赤道/经线法兰箍
        a.arc_line(RX, RY, 19.8, 19.8, 0, 360, "#5c6b7a", w=1.3, a=190)
        a.arc_line(RX, RY, 19.6, 6.2, 0, 180, "#6f7e8d", w=1.6, a=215)
        # 反应釜观察窗（脉冲光）
        pl_ = max(0.0, heat_k)
        plasma_disc(a, RX - 1.0, RY - 1.5, 9.5, 9.2, 0.35 + 0.75 * pl_, col_hi=HEAT_HI, col_m=HEAT, col_d=mix((140, 60, 20), C_PUR_D, purple), col_core=(255, 252, 246), glow_r=34, strength=0.40 + 0.25 * surge)
        a.ell(RX - 8, RY - 10, 3.4, 1.6, (255, 255, 255), a=120)
    else:
        a.sphere(RX, RY, 19.5, "#5d6672", lit=1.0, dark=0.36)
        a.line([(RX - 8, RY - 8), (RX - 1, RY - 1), (RX - 8, RY + 8)], (16, 18, 22), w=1.5, a=230)
        a.line([(RX + 6, RY - 10), (RX + 1, RY - 1), (RX + 9, RY + 5)], (16, 18, 22), w=1.4, a=225)
        a.ell(RX - 2, RY, 5.2, 4.2, (30, 22, 18), a=235)
        if flick > 0.4:
            a.dot(RX - 2, RY + 1, 1.8, (255, 150, 60), a=235)

    # ---- 废墟入口（前右，地面斜槽）+ 斜向输送管（入口 → 反应釜顶）----
    ix_, iy_ = a.iso(0.80, 0.80, 3.0)
    # 入口暗口（椭圆）+ 格栅
    a.ell(ix_, iy_ + 3, 13, 6.5, (12, 16, 20), outline=(96, 110, 122, 235), ow=1.4)
    for j in range(4):
        a.line([(ix_ - 9 + j * 6, iy_ + 0.5), (ix_ - 7 + j * 6, iy_ + 6)], "#4c5966", w=1.3, a=225)
    # 输送管：从入口口沿斜向上到反应釜顶部
    p_a = (ix_ - 2, iy_ - 1)
    p_b = (RX + 6, RY - 17)
    a.line([p_a, ((p_a[0] + p_b[0]) / 2 + 3, (p_a[1] + p_b[1]) / 2 + 3), p_b], "#3c4956", w=6.0)
    a.line([p_a, ((p_a[0] + p_b[0]) / 2 + 3, (p_a[1] + p_b[1]) / 2 + 3), p_b], "#8d9cab", w=2.8)
    # 管上的法兰环
    for u in (0.25, 0.5, 0.75):
        qx = p_a[0] + (p_b[0] - p_a[0]) * u; qy = p_a[1] + (p_b[1] - p_a[1]) * u
        a.line([(qx - 3, qy + 2), (qx + 3, qy - 2)], "#2f3b47", w=2.4, a=235)
    # 废墟料块沿管道上升（由远及近流动）
    if seq and not dmg:
        for k in range(4):
            u = (feed + k * 0.25) % 1.0
            qx = p_a[0] + (p_b[0] - p_a[0]) * u; qy = p_a[1] + (p_b[1] - p_a[1]) * u + 3.0 * (1 - abs(2 * u - 1)) - 2
            sz = 2.0 + 1.0 * surge
            a.poly([(qx - sz, qy), (qx, qy - sz), (qx + sz, qy), (qx, qy + sz)], rgba(mix((168, 128, 88), C_ORE, 0.35)), outline=(40, 32, 24, 220), ow=0.7)
    # 入口处的碎屑堆（地面小堆）
    rnd = Rnd(5)
    for k in range(4):
        a.dot(ix_ - 16 + k * 4.5 + rnd.r(-1, 1), iy_ + 8 + rnd.r(-1, 1), 2.2, (146, 116, 84), a=235)

    # ---- 控制箱 + 阀门 ----
    a.box(0.70, 0.86, 0.56, 0.72, 7, 22, "#5d6b79", top="#7f8d9b", outline=C_FRAME)
    a.dot(*a.iso(0.78, 0.72, 17), 1.6, HEAT if not dmg else (100, 90, 80))
    if not dmg:
        a.glow(*a.iso(0.78, 0.72, 17), 6, HEAT, 0.34 * heat_k)
    a.dot(*a.iso(0.74, 0.72, 12.5), 1.3, P["m"] if seq != "idle" or not seq else (60, 140, 170))

    # ---- 污染警示环（反物质催化模式 / action 泛紫时）----
    if rad > 0.3 and not dmg:
        gx_, gy_ = a.iso(0.5, 0.5, 2.0)
        for k in range(12):
            a0 = math.radians(k * 30 + t * 60); a1 = a0 + math.radians(16)
            rr = 44.0
            a.line([(gx_ + rr * math.cos(a0), gy_ + rr * 0.5 * math.sin(a0)), (gx_ + rr * math.cos(a1), gy_ + rr * 0.5 * math.sin(a1))], C_PUR_HI, w=1.8, a=int(190 * rad))
        a.glow(gx_, gy_, 30, C_PUR_M, 0.26 * rad)

    # ---- action：处理脉冲（反应釜向外扩散的脉冲环）----
    if seq == "action" and surge > 0.05 and not dmg:
        rr = 22 + 26 * (1 - abs(2 * surge - 1))
        a.arc_line(RX, RY, rr, rr * 0.95, 0, 360, HEAT_HI, w=2.2, a=int(200 * surge))
        a.glow(RX, RY, rr + 10, HEAT, 0.40 * surge)

    # ---- 受损 ----
    if dmg:
        # 右侧断管 / 裂缝 / 下落碎屑 / 烟
        dmg_hole(a, *a.iso(0.60, 0.74, 12), 8, seed=37, smoke_n=4 if seq != "dmg" else 3, smoke_col=(58, 60, 68))
        a.crack(ix_ - 14, iy_, 18, seed=41, col=(16, 18, 22), w=1.4, ang=160, spread=0.6)
        a.poly([(p_a[0] - 6, p_a[1] + 1), (p_a[0] - 1, p_a[1] - 2), (p_a[0] - 2, p_a[1] + 4)], rgba((14, 16, 20), 235))
        for k in range(3):
            a.dot(ix_ - 2 + k * 5, iy_ - 14 - k * 6, 2.4, (150, 120, 88), a=235)
        if seq == "dmg" and (t % 0.5) < 0.3:
            sparks(a, RX + 10, RY - 4, 10, seed=73, n=4)


def mute_col(c, k=0.92):
    return sh(c, k)


# ===========================================================================
# 16) 反物质反应堆 antimatter_reactor —— 2×2 · 悬浮紫白反物质球 + 环形磁约束笼 + 多重隔离环 + 巨型散热塔 + 防爆堤/隔离沟
# ===========================================================================
@reg("antimatter_reactor")
def b_antimatter_reactor(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    pl = 0.80; spin = 0.0; arcp = 0.42; flow_u = 0.0; over = 0.0; vent = 0.7
    if seq == "idle":
        pl = beat(t, 0.72, 1.0); spin = 16.0 * math.sin(2 * math.pi * t); flow_u = t
    elif seq == "active":
        pl = beat(t, 0.78, 1.22, sharp=0.6); spin = 38.0 * math.sin(2 * math.pi * t); arcp = 0.95; flow_u = t * 2.2; vent = 1.0
    elif seq == "action":
        over = one(t, 0.04, 0.42, 0.56, 0.95); pl = 0.85 + 0.45 * over; arcp = 0.6 + 0.4 * over; flow_u = t * 3.2; vent = 0.8 + 0.5 * over; spin = 30.0 * math.sin(2 * math.pi * t)
    PUR_HI = (240, 226, 255); PUR_M = (186, 124, 255); PUR_D = (88, 48, 164); PUR_CORE = (255, 252, 255)

    # ---- 隔离沟（暗色环） + 混凝土基座圆台 ----
    gx, gy = a.iso(1.0, 1.0, 0.0)
    a.ell(gx, gy, 112, 56, "#0d1418", a=235)
    a.ell(gx, gy, 107, 53.5, None, outline=(46, 60, 70, 232), ow=1.6)
    # 基座（八边形厚台）
    a.cyl(1.0, 1.0, 66, 0, 10, "#7f8c99", top="#9aa7b4", hi=0.30, n=24, lo=0.52)
    a.cyl(1.0, 1.0, 52, 10, 15, "#98a5b2", top="#b3bfcb", hi=0.30, n=22, lo=0.56)
    # 基座环形警示灯（紫色）+ 黄黑警示条
    for k in range(12):
        th = math.radians(4 + 15.5 * k)
        px_ = gx + 65.5 * math.cos(th); py_ = gy - 5 + 32.7 * math.sin(th)
        c_ = C_YEL if k % 2 == 0 else (28, 32, 36)
        a.dot(px_, py_, 1.9, c_)
    for k in range(9):
        th = math.radians(10 + 20 * k)
        px_ = gx + 57 * math.cos(th); py_ = gy - 12 + 28.5 * math.sin(th)
        if not dmg:
            a.dot(px_, py_, 1.7, PUR_M)
            a.glow(px_, py_, 7, PUR_M, 0.34 + 0.22 * pl)
        else:
            a.dot(px_, py_, 1.7, mix(PUR_M, (80, 80, 86), 0.7 * (1 - flick)) if flick > 0.5 else (70, 70, 76))

    # ---- 紧急停机井（前方两侧：暗色圆井 + 紫色边圈 + 栅格）----
    for (wx, wy) in [(0.44, 1.74), (1.60, 1.70)]:
        px_, py_ = a.iso(wx, wy, 0.6)
        a.ell(px_, py_, 12, 6, (14, 18, 22), outline=rgba(PUR_M if not dmg else (96, 96, 102), 235), ow=1.5)
        for j in range(3):
            a.line([(px_ - 7 + j * 6, py_ - 3), (px_ - 5 + j * 6, py_ + 3)], "#4a5662", w=1.4, a=225)
        if not dmg:
            a.glow(px_, py_, 10, PUR_M, 0.25 * pl)

    # ---- 防爆堤（前方弧形低墙，带黄黑警示与紫灯）----
    for (s_deg, e_deg) in [(0, 40), (40, 80), (100, 140), (140, 180)]:
        n = 5
        prev = None
        for i in range(n + 1):
            th = math.radians(s_deg + (e_deg - s_deg) * i / n)
            cur = (gx + 101 * math.cos(th), gy + 50.5 * math.sin(th))
            if prev is not None:
                f = 0.66 if (s_deg + e_deg) / 2 < 60 else 0.86
                a.poly([prev, cur, (cur[0], cur[1] - 17), (prev[0], prev[1] - 17)], rgba(sh("#69767f", f)), outline=(26, 32, 38, 222), ow=0.8)
                a.line([(prev[0], prev[1] - 17), (cur[0], cur[1] - 17)], sh("#8b99a6", f), w=1.6, a=230)
                a.line([(prev[0], prev[1] - 16.4), (cur[0], cur[1] - 16.4)], C_YEL if i % 2 == 0 else (28, 32, 36), w=1.5, a=235)
            prev = cur

    # ---- 巨型散热塔（后左 + 右后）----
    txw, tyw, tr_, th_ = 0.34, 0.36, 13.0, 86.0
    pl_t = 0.55 if not dmg else 0.0
    if not (dmg and True):
        radiator_tower(a, txw, tyw, tr_, 10, th_, col="#a9b6c3", bands=6, pl=pl_t, steam_n=4 if seq != "active" else 5,
                       steam_r=tr_ * 1.0 + (2.0 if seq == "active" else 0) + (3.5 * (t % 0.5) if seq in ("active", "action") else 0),
                       steam_col=(226, 214, 252) if not dmg else (200, 200, 205), steam_a=118, seed=9)
        # 塔身紫色能量槽
        thx, thy = a.iso(txw, tyw, 0)
        for j in range(3):
            ang_ = math.radians(56 + 36 * j)
            xoff = tr_ * math.cos(ang_); ymid = tr_ * 0.5 * math.sin(ang_)
            p0 = (thx + xoff, thy - th_ + 10 + ymid); p1 = (thx + xoff, thy - 16 + ymid)
            a.line([p0, p1], mix(PUR_M, (60, 70, 82), 1.0 - (0.45 + 0.5 * pl) if not dmg else 0.88), w=2.2, a=238, cap=False)
            a.line([p0, p1], PUR_HI, w=0.9, a=int((80 + 140 * pl) if not dmg else 20), cap=False)
        if not dmg:
            a.glow(thx, thy - th_ * 0.5, 26, PUR_M, 0.22 * pl)
    else:
        # 受损：塔折断倒塌
        a.cyl(txw, tyw, tr_, 10, 42, "#9aa7b4", top="#3a444e", hi=0.3, n=14)
        a.smoke(*a.iso(txw, tyw, 44), 10, n=5, seed=21, a=138, col=(56, 58, 66))
    # 右侧副散热塔
    if not dmg:
        radiator_tower(a, 1.68, 0.44, 9.0, 10, 56, col="#9fadb9", bands=4, pl=pl_t, steam_n=3, steam_r=9.5 + (1.5 if seq == "active" else 0), steam_col=(226, 214, 252), steam_a=104, seed=13)
        a.dot(*a.iso(1.68, 0.44, 58), 1.8, PUR_M); a.glow(*a.iso(1.68, 0.44, 58), 8, PUR_M, 0.36 * pl)
    else:
        a.cyl(1.68, 0.44, 9.0, 10, 30, "#8794a1", top="#3a444e", hi=0.3, n=12)

    # ---- 紫色能量管线（散热塔 → 中央磁约束笼；充满紫色能量）----
    def pipe(p0, p1, mid_off=0.0, w_=6.0):
        mx_ = ((p0[0] + p1[0]) / 2 + mid_off, (p0[1] + p1[1]) / 2 + 5.0)
        pts = [p0, mx_, p1]
        a.line(pts, "#39434f", w=w_ + 1.6)
        a.line(pts, "#7d8a97", w=w_ * 0.62)
        # 能量芯（紫色发光）
        if not dmg:
            a.line(pts, mix(PUR_M, (90, 96, 106), 1.0 - (0.55 + 0.45 * pl)), w=max(1.6, w_ * 0.34), a=240, cap=False)
            a.line(pts, PUR_HI, w=0.9, a=int(120 + 110 * pl), cap=False)
        return pts

    pA = pipe(a.iso(txw, tyw, 12), a.iso(0.80, 0.90, 30), mid_off=4)
    if not dmg:
        pB = pipe(a.iso(1.68, 0.44, 12), a.iso(1.20, 0.90, 30), mid_off=4)
    # 管线上流动的紫色能量光点
    if not dmg and seq:
        for (pts, sd) in [(pA, 0), (pipe(a.iso(1.68, 0.44, 12), a.iso(1.20, 0.90, 30), mid_off=4), 1)]:
            for k in range(3):
                u = ((flow_u * 1.2 + k / 3.0 + sd * 0.17) % 1.0)
                if u < 0.5:
                    qx = pts[0][0] + (pts[1][0] - pts[0][0]) * u * 2; qy = pts[0][1] + (pts[1][1] - pts[0][1]) * u * 2
                else:
                    qx = pts[1][0] + (pts[2][0] - pts[1][0]) * (u - 0.5) * 2; qy = pts[1][1] + (pts[2][1] - pts[1][1]) * (u - 0.5) * 2
                a.dot(qx, qy, 2.2, PUR_HI); a.glow(qx, qy, 9, PUR_M, 0.45)

    # ---- 磁约束笼：立式支撑柱（后侧两根）----
    SCX, SCY = a.iso(1.0, 1.0, 66.0)
    col_c = "#a7b4c1" if not dmg else "#6c7682"
    for (wx, wy) in [(0.52, 0.52), (1.48, 0.52)]:
        a.box(wx - 0.035, wx + 0.035, wy - 0.035, wy + 0.035, 15, 106, "#a3b0bc", top="#c3cfd9", sw=sh("#b3bfcb", 0.86), se=sh("#b3bfcb", 0.62), outline=C_FRAME)
        a.line([a.iso(wx, wy + 0.035, 22), a.iso(wx, wy + 0.035, 100)], mix(PUR_M, (70, 80, 92), 0.35 if not dmg else 0.85), w=1.5, a=232, cap=False)
    # 大环 1（z=36, r=58, w=9）后弧
    R1, W1 = 58.0, 9.0
    if dmg:
        R1 = 56.0
    def ring(cxw, z, r, w, back, lights=0, ph=0.0, n=0):
        x_, y_ = a.iso(cxw, cxw, z)
        ry = r * 0.5
        s0, s1 = (180, 360) if back else (0, 180)
        seg = 34
        for i in range(seg):
            t0 = math.radians(s0 + (s1 - s0) * i / seg); t1 = math.radians(s0 + (s1 - s0) * (i + 1) / seg)
            tm = 0.5 * (t0 + t1)
            f = 0.60 if back else (0.90 + 0.24 * math.sin(tm))
            a.poly([(x_ + r * math.cos(t0), y_ + ry * math.sin(t0)), (x_ + r * math.cos(t1), y_ + ry * math.sin(t1)),
                    (x_ + (r + w) * math.cos(t1), y_ + (ry + w * 0.5) * math.sin(t1)), (x_ + (r + w) * math.cos(t0), y_ + (ry + w * 0.5) * math.sin(t0))], rgba(sh(col_c, f)))
        if back:
            return
        hl = [(x_ + (r + w * 0.62) * math.cos(math.radians(180.0 * i / 30.0)), y_ + (ry + w * 0.31) * math.sin(math.radians(180.0 * i / 30.0))) for i in range(31)]
        a.line(hl, sh(col_c, 1.42), w=1.2, a=220)
        a.arc_line(x_, y_, r + w, ry + w * 0.5, 0, 180, sh(col_c, 0.40), w=1.2, a=230)
        for k in range(8):
            th = math.radians(10 + 160.0 * k / 7.0)
            a.line([(x_ + r * math.cos(th), y_ + ry * math.sin(th)), (x_ + (r + w) * math.cos(th), y_ + (ry + w * 0.5) * math.sin(th))], (40, 48, 58), w=1.1, a=215)
        for k in range(lights):
            th = math.radians(180.0 * ((k / float(lights) + ph) % 1.0))
            px_ = x_ + (r + w * 0.5) * math.cos(th); py_ = y_ + (ry + w * 0.25) * math.sin(th)
            c_ = PUR_M
            a.dot(px_, py_, 2.2, c_); a.glow(px_, py_, 9, c_, 0.42)

    ring(1.0, 36.0, R1, W1, True)
    # 倾斜隔离环（2 道，绕球）
    if not dmg:
        _tilt_ring(a, (SCX, SCY), 56.0, 17.0, 32 + spin, 5.5, "#9aa8b6", front=False)
        _tilt_ring(a, (SCX, SCY), 56.0, 17.0, -32 - spin, 5.5, "#9aa8b6", front=False)

    # ---- 反物质球（紫白，悬浮）----
    if not dmg:
        rr = 26.0
        if over > 0:
            rr = 26.0 + 4.0 * over
        a.sphere(SCX, SCY, rr, "#d9c9f4", lit=1.40, dark=0.42)
        plasma_disc(a, SCX - 1.5, SCY - 2.0, rr * 0.70, rr * 0.68, min(1.25, 0.45 + 0.75 * pl), col_hi=PUR_HI, col_m=PUR_M, col_d=PUR_D, col_core=PUR_CORE, glow_r=rr * 2.6, strength=0.60)
        a.ell(SCX - rr * 0.44, SCY - rr * 0.52, rr * 0.16, rr * 0.085, (255, 255, 255), a=155)
        if over > 0.02:
            # 过载：外圈紫白爆闪
            a.arc_line(SCX, SCY, rr + 4 + 6 * over, rr + 4 + 6 * over, 0, 360, PUR_HI, w=2.4, a=int(230 * over))
            a.glow(SCX, SCY, rr * 3.2, PUR_HI, 0.5 * over)
    else:
        # 受损：球体坍缩成暗核
        a.sphere(SCX, SCY, 16.0, "#59586e", lit=1.0, dark=0.34)
        a.ell(SCX - 3, SCY - 2, 6.5, 5.2, (28, 22, 36), a=235)
        a.line([(SCX - 8, SCY - 6), (SCX - 1, SCY), (SCX - 8, SCY + 8)], (16, 16, 22), w=1.5, a=230)
        a.line([(SCX + 7, SCY - 8), (SCX + 1, SCY), (SCX + 9, SCY + 6)], (16, 16, 22), w=1.4, a=225)
        if flick > 0.5:
            a.dot(SCX - 1, SCY + 1, 2.4, PUR_HI, a=235); a.glow(SCX, SCY, 14, PUR_M, 0.3 * flick)

    # ---- 环间电弧（完好）----
    if not dmg:
        for k in range(2 if arcp < 0.8 else 3):
            th0 = 2 * math.pi * ((t * (1 + k * 0.4) + k * 0.37) % 1.0)
            rx0, ry0 = a.iso(1.0, 1.0, 36.0)
            p0 = (rx0 + R1 * math.cos(th0) * 0.92, ry0 + R1 * 0.5 * math.sin(th0))
            p1 = (SCX + 20 * math.cos(th0 + 1.1), SCY + 20 * math.sin(th0 + 1.1))
            a.arc(p0, p1, col=PUR_HI, amp=6.5, jag=5, w=1.3, seed=900 + k * 13 + int(t * 10), a=int(110 + 130 * arcp), glow=0.42 * arcp, glow_r=16)
        if seq == "active":
            for k in range(3):
                u = (t * 2 + k * 0.33) % 1.0
                rr_ = 30 + 66 * u
                a.arc_line(SCX, SCY, rr_, rr_ * 0.5, 0, 360, PUR_M, w=1.8 - 1.0 * u, a=int(130 * (1 - u)))
        # 过载（action）：笼 → 球 能量束
        if over > 0.05:
            for k in range(5):
                th = k * 1.257 + 0.4
                p0 = (rx0 + R1 * 0.9 * math.cos(th), ry0 + R1 * 0.45 * math.sin(th))
                p1 = (SCX + 22 * math.cos(th), SCY + 22 * math.sin(th))
                a.line([p0, p1], PUR_HI, w=2.0 + 1.0 * over, a=int(180 * over))
                a.line([p0, p1], (255, 255, 255), w=1.0, a=int(160 * over))
            for k in range(3):
                u = (t * 2.4 + k * 0.33) % 1.0
                rr_ = 26 + 70 * u
                a.arc_line(SCX, SCY, rr_, rr_ * 0.5, 0, 360, PUR_HI, w=2.4 - 1.4 * u, a=int(200 * (1 - u) * over))
            a.glow(SCX, SCY, 60, PUR_M, 0.42 * over)

    # ---- 大环 1 前弧 + 灯 + 大环 2（z=86, r=42, w=6）----
    ring(1.0, 36.0, R1, W1, False, lights=8 if not dmg else 0, ph=flow_u * 1.0)
    ring(1.0, 92.0, 42.0, 6.0, True)
    ring(1.0, 92.0, 42.0, 6.0, False, lights=6 if not dmg else 0, ph=-flow_u * 1.0)
    # 顶部短桅 + 警示灯
    a.box(0.94, 1.06, 0.94, 1.06, 95, 112, "#9aa7b4", top="#c0ccd7", outline=C_FRAME)
    a.line([a.iso(1.0, 1.0, 112), a.iso(1.0, 1.0, 120)], "#8794a1", w=2.2)
    a.dot(*a.iso(1.0, 1.0, 121), 2.3, PUR_M if not dmg else (100, 96, 100))
    if not dmg:
        a.glow(*a.iso(1.0, 1.0, 121), 9, PUR_M, 0.45 * pl)

    # ---- 倾斜隔离环（前弧）----
    if not dmg:
        _tilt_ring(a, (SCX, SCY), 56.0, 17.0, 32 + spin, 5.5, "#a6b3c0", front=True)
        _tilt_ring(a, (SCX, SCY), 56.0, 17.0, -32 - spin, 5.5, "#a6b3c0", front=True)
    else:
        # 受损：倾斜环断裂（只画前弧的两段 + 一片掉落的环块）
        _tilt_ring(a, (SCX, SCY), 56.0, 17.0, 32 + 14, 5.5, "#8b97a4", front=True)
        a.poly([(SCX - 46, SCY + 34), (SCX - 26, SCY + 40), (SCX - 24, SCY + 32), (SCX - 44, SCY + 27)], rgba("#96a3b0"), outline=C_FRAME, ow=0.9)

    # ---- 前侧支撑柱（在球下方两侧）----
    for (wx, wy) in [(0.52, 1.48), (1.48, 1.48)]:
        if dmg and wx > 1.4:
            a.box(wx - 0.035, wx + 0.035, wy - 0.035, wy + 0.035, 15, 46, "#8a97a4", top="#5a636e", outline=C_FRAME)
            continue
        a.box(wx - 0.035, wx + 0.035, wy - 0.035, wy + 0.035, 15, 92, "#a3b0bc", top="#c3cfd9", sw=sh("#b3bfcb", 0.86), se=sh("#b3bfcb", 0.62), outline=C_FRAME)
        a.line([a.iso(wx, wy + 0.035, 22), a.iso(wx, wy + 0.035, 86)], mix(PUR_M, (70, 80, 92), 0.35 if not dmg else 0.85), w=1.5, a=232, cap=False)
        a.dot(*a.iso(wx, wy, 94), 2.0, PUR_M if not dmg else (96, 92, 98))
        if not dmg:
            a.glow(*a.iso(wx, wy, 94), 8, PUR_M, 0.36 * pl)

    # ---- 受损：崩解 + 污染 + 烟 ----
    if dmg:
        dmg_hole(a, SCX + 8, SCY + 6, 12, seed=39, smoke_n=0, ember=True, scorch=False)
        a.smoke(SCX - 4, SCY - 20, 8.5, n=4 if seq != "dmg" else 3, seed=57, a=132, col=(56, 58, 66))
        # 紫色污染积液（基座上）
        for (px_, py_, rx_, ry_) in [(gx + 44, gy + 22, 20, 8), (gx - 30, gy + 30, 14, 6), (gx + 20, gy - 40, 12, 5)]:
            a.ell(px_, py_, rx_, ry_, (120, 70, 210), a=150 + 60 * (flick if seq == "dmg" else 0.5))
            a.ell(px_ - 3, py_ - 1, rx_ * 0.42, ry_ * 0.36, PUR_HI, a=150)
            a.glow(px_, py_, rx_ * 1.6, PUR_M, 0.25 * (0.5 + 0.5 * flick))
        # 环上电弧乱窜
        a.arc((gx - 56, gy - 12), (gx + 40, gy - 16), col=PUR_HI, amp=10, jag=7, w=1.4, seed=940 + (int(t * 9) if seq == "dmg" else 0), a=235 if seq == "dmg" else 175, glow=0.5, glow_r=20)
        sparks(a, SCX + 16, SCY - 2, 14, seed=77, n=5 if seq != "dmg" else 6)
        if seq == "dmg" and (t % 0.5) < 0.3:
            a.flame(gx - 10 + 6 * math.sin(t * 7), gy + 6, 13 + 3 * math.sin(t * 9), seed=95 + int(t * 6), inten=0.85)