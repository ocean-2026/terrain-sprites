#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组 1：机动基地（主核心）+ 核聚变电站（环 / 泰坦，球形托卡马克）。"""
import math

from v3_art import *  # noqa

HEX_COL = "#97a3af"
ARMOR = "#c2ccd4"


def _tilt_ring(a, c, rx, ry, ang_deg, w, col, front=None, seg=40, a_=255, hi_side=True):
    """屏幕平面内的倾斜椭圆环（用于缠绕球体的纵磁约束线圈）。front=True 只画前半（屏幕下半）。"""
    ang = math.radians(ang_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def pt(th):
        x = rx * math.cos(th); y = ry * math.sin(th)
        return (c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)

    for i in range(seg):
        th0 = 2 * math.pi * i / seg; th1 = 2 * math.pi * (i + 1) / seg
        p0 = pt(th0); p1 = pt(th1)
        is_front = ((p0[1] + p1[1]) * 0.5) > c[1]
        if front is not None and is_front != front:
            continue
        # 线宽：沿法向加宽
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        Ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / Ln * (w * 0.5), dx / Ln * (w * 0.5)
        f = 0.92 if hi_side else 0.72
        if front is True:
            f = 0.78 + 0.34 * (0.5 + 0.5 * math.sin(th0))
        elif front is False:
            f = 0.62
        c_ = sh(col, f)
        a.poly([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)],
               rgba(c_, a_))


def _coil_ring(a, cx, cy, z, r, w, col, front, ribs=0, rib_col="#39424c", lights=None, light_col=None, glow=None, t=0.0, dot_r=1.7):
    """等距平面上的水平磁约束环（椭圆环），可按前后半分别绘制，带肋条与灯珠。"""
    x, y = a.iso(cx, cy, z)
    ry = r * 0.5
    seg = 30
    s0, s1 = (0, 180) if front else (180, 360)
    for i in range(seg):
        t0 = math.radians(s0 + (s1 - s0) * i / seg); t1 = math.radians(s0 + (s1 - s0) * (i + 1) / seg)
        tm = 0.5 * (t0 + t1)
        f = 0.90 + 0.24 * math.sin(tm) if front else 0.62
        c_ = sh(col, f)
        pts = [(x + r * math.cos(t0), y + ry * math.sin(t0)), (x + r * math.cos(t1), y + ry * math.sin(t1)),
               (x + (r + w) * math.cos(t1), y + (ry + w * 0.5) * math.sin(t1)), (x + (r + w) * math.cos(t0), y + (ry + w * 0.5) * math.sin(t0))]
        a.poly(pts, rgba(c_))
    # 高光细线
    hl = [(x + (r + w * 0.30) * math.cos(math.radians(s0 + (s1 - s0) * i / seg)),
           y + (ry + w * 0.15) * math.sin(math.radians(s0 + (s1 - s0) * i / seg))) for i in range(seg + 1)]
    a.line(hl, sh(col, 1.45 if front else 1.0), w=1.0, a=190)
    # 外缘暗线
    a.arc_line(x, y, r + w, ry + w * 0.5, s0, s1, sh(col, 0.42), w=1.0, a=220)
    # 肋条
    for k in range(ribs):
        th = math.radians(s0 + (s1 - s0) * (k + 0.5) / ribs)
        p0 = (x + (r - 0.5) * math.cos(th), y + (ry - 0.25) * math.sin(th))
        p1 = (x + (r + w + 0.5) * math.cos(th), y + (ry + w * 0.5 + 0.25) * math.sin(th))
        a.line([p0, p1], rib_col, w=1.1, a=215)
    if lights and light_col is not None:
        for k in range(lights):
            th = math.radians(s0 + (s1 - s0) * (k + 0.5) / lights)
            px_ = x + (r + w * 0.45) * math.cos(th); py_ = y + (ry + w * 0.22) * math.sin(th)
            a.dot(px_, py_, dot_r, light_col, a=255)
            if glow:
                a.glow(px_, py_, glow, light_col, 0.38)
    return x, y


# ===========================================================================
# 1) 机动基地 mobile_base —— 2×2 · 六边形展开平台 + 指挥塔 + 折叠建造臂 + 磁悬浮基座
# ===========================================================================
@reg("mobile_base")
def b_mobile_base(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    act = seq == "action"
    unfold = one(t, 0.02, 0.50, 0.86, 1.0) if act else 0.0
    ext = 1.0 + 0.62 * unfold
    sway = math.sin(2 * math.pi * t) * (1.0 if seq in ("idle", "active") else 0.0) if not act else 0.0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    pulse = beat(t, 0.55, 1.0) if seq in ("idle", "active") else (0.7 + 0.3 * unfold if act else 0.85)
    ZT = 15.0
    C0 = (1.0, 1.0)
    R_HEX = 0.90

    # ---- 磁悬浮基座（平台角下的悬浮垫）----
    for (wx, wy, rr) in [(0.30, 1.66, 15), (1.68, 1.60, 15), (1.72, 0.34, 13), (0.34, 0.30, 11)]:
        x, y = a.iso(wx, wy, 2.5)
        a.ell(x, y + 3, rr, rr * 0.5, (20, 26, 32), a=238)
        ringc = mix(P["m"], (30, 40, 50), 1.0 - (0.95 if not dmg else 0.22 * flick))
        a.ell(x, y + 3, rr, rr * 0.5, (0, 0, 0, 0), outline=rgba(ringc, 235), ow=1.8)
        if not dmg or flick > 0.4:
            a.glow(x, y + 3, rr * 1.5, P["m"], 0.34 * (0.6 + 0.4 * pulse))

    def hxpts(R, z):
        return [a.iso(C0[0] + R * math.cos(math.radians(60 * i + 30)), C0[1] + R * math.sin(math.radians(60 * i + 30)), z) for i in range(6)]

    # ---- 六边形平台裙边 + 顶面 ----
    top_pts = hxpts(R_HEX, ZT); bot_pts = hxpts(R_HEX, 4.0)
    cs = a.iso(C0[0], C0[1], ZT)
    for i in range(6):
        j = (i + 1) % 6
        mx = (top_pts[i][0] + top_pts[j][0]) / 2.0; my = (top_pts[i][1] + top_pts[j][1]) / 2.0
        if my <= cs[1] + 0.5:
            continue
        colr = sh(HEX_COL, 0.88 if mx < cs[0] else 0.60)
        a.poly([top_pts[i], top_pts[j], bot_pts[j], bot_pts[i]], rgba(colr), outline=(28, 36, 44, 215), ow=0.9)
        # 裙边装甲缝
        k0 = (top_pts[i][0] * 0.72 + bot_pts[i][0] * 0.28, top_pts[i][1] * 0.72 + bot_pts[i][1] * 0.28)
        k1 = (top_pts[j][0] * 0.72 + bot_pts[j][0] * 0.28, top_pts[j][1] * 0.72 + bot_pts[j][1] * 0.28)
        a.line([k0, k1], (40, 50, 60), w=1.0, a=200)
    a.poly(top_pts, rgba("#9daab6"), outline=(30, 38, 46, 230), ow=1.0)
    # 内层深色甲板
    deck = hxpts(0.70, ZT + 0.4)
    a.poly(deck, rgba("#5e6b78"), outline=(28, 36, 44, 220), ow=0.9)
    # 顶部六边形灯带（青色指挥灯带外环）
    for i in range(6):
        j = (i + 1) % 6
        br = (0.55 + 0.45 * pulse) * (1.0 if (i % 2 == 0 or seq != "active") else 0.45)
        c_ = mix(P["m"], (36, 46, 56), 1.0 - (br if not dmg else 0.25 * flick))
        p0 = (top_pts[i][0] * 0.9 + cs[0] * 0.1, top_pts[i][1] * 0.9 + cs[1] * 0.1)
        p1 = (top_pts[j][0] * 0.9 + cs[0] * 0.1, top_pts[j][1] * 0.9 + cs[1] * 0.1)
        a.line([p0, p1], c_, w=1.6, a=255)
    for i in (0, 1, 2):
        a.glow(top_pts[i][0] * 0.9 + cs[0] * 0.1, top_pts[i][1] * 0.9 + cs[1] * 0.1, 14, P["m"], 0.30 * pulse)

    # ---- 展开花瓣装甲板（6 片，绕中心放射；action 时如机械花外翻）----
    def petal(wx, wy, ang, colr, z, r_in=0.24, r_out=0.62, half=0.19, out_shift=0.0, hi=1.0):
        ca, sa = math.cos(ang), math.sin(ang)
        # 切向方向
        ta, tb = -sa, ca
        pts_w = [(wx + ca * r_in + ta * half * 0.55, wy + sa * r_in + tb * half * 0.55),
                 (wx + ca * (r_out + out_shift) + ta * half, wy + sa * (r_out + out_shift) + tb * half),
                 (wx + ca * (r_out + out_shift + 0.05) - ta * half, wy + sa * (r_out + out_shift + 0.05) - tb * half),
                 (wx + ca * r_in - ta * half * 0.55, wy + sa * r_in - tb * half * 0.55)]
        pts = [a.iso(px_, py_, z) for px_, py_ in pts_w]
        a.poly(pts, rgba(sh(colr, hi)), outline=(30, 38, 46, 225), ow=0.9)

    for i, angd in enumerate((30, 90, 150, 210, 270, 330)):
        ang = math.radians(angd)
        wx = C0[0] + math.cos(ang) * 0.56; wy = C0[1] + math.sin(ang) * 0.56   # 板中心半径 0.56 处指向外
        # 背面两片（210/270/330 中靠上者）矮一点，前部三片完整
        is_front = angd in (30, 90, 330)
        colr = "#b6c1cb" if not is_front else "#c6d0d8"
        if dmg and i == 4:
            continue   # 受损：右后甲板被掀飞
        petal(wx, wy, ang, colr, ZT + 2.2 + (2.6 * unfold if is_front else 1.2 * unfold),
              r_in=0.20, r_out=0.44 if not unfold else 0.46, half=0.20, out_shift=0.14 * unfold, hi=(1.0 + 0.10 * unfold))
        # 板面灯条
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = a.iso(wx + ca * 0.22 - sa * 0.0, wy + sa * 0.22, ZT + 2.6 + (2.6 * unfold if is_front else 1.2 * unfold))
        p1 = a.iso(wx + ca * (0.40 + 0.14 * unfold), wy + sa * (0.40 + 0.14 * unfold), ZT + 2.8 + (2.6 * unfold if is_front else 1.2 * unfold))
        a.line([p0, p1], mix(P["m"], colr, 0.35 if (dmg and not dmg_flicker(a, t, seq) > 0.5) else 0.1), w=1.1, a=235)

    # ---- 正面大型舱门舱体（SW 面）----
    bx = (0.40, 0.94); by = (1.28, 1.58); bz = 25.0
    # 地面坡道
    a.poly([a.iso(0.46, 1.58, 0), a.iso(0.88, 1.58, 0), a.iso(0.88, 1.56, 1.0), a.iso(0.46, 1.56, 1.0)], rgba("#7f8b97"))
    a.box(bx[0], bx[1], by[0], by[1], 0, bz, "#b3bec8", top="#c9d3db", sw=sh(ARMOR, 0.84), se=sh(ARMOR, 0.60), outline=(32, 40, 48, 230))
    # 舱门：深色凹槽 + 青色门框 + 中缝
    door_c = (26, 36, 46) if not dmg else (16, 18, 22)
    a.face_cy(0.46, 0.88, by[1], 3.0, 20.0, door_c, outline=rgba(mix(P["m"], (40, 50, 60), 1 - 0.85 * (pulse if not dmg else 0.25 * flick)), 245), ow=1.4)
    a.line([a.iso(0.67, by[1], 3.0), a.iso(0.67, by[1], 20.0)], (60, 76, 90), w=1.2, a=230)
    for zz in (8.5, 15.0):
        a.line([a.iso(0.47, by[1], zz), a.iso(0.87, by[1], zz)], (52, 66, 78), w=1.0, a=220)
    # 门上方灯带
    a.line([a.iso(0.47, by[1], 22.3), a.iso(0.87, by[1], 22.3)], mix(P["m"], (50, 60, 70), 1 - 0.9 * pulse) if not dmg else (90, 70, 50), w=1.6, a=250)
    a.glow(*a.iso(0.67, by[1], 22.0), 14, P["m"], 0.30 * pulse if not dmg else 0.05)
    # 底缘警示斜纹
    hazard_strip(a, 0.46, 0.88, by[1], (0.8, 2.6))
    # 舱体顶小灯
    a.dot(*a.iso(0.46, by[1] - 0.02, bz - 2), 1.3, P["m"] if not dmg else (255, 150, 60), a=240)

    # ---- 资源接口（SE 侧面）----
    px_s, py_s = a.iso(1.60, 1.30, 0)
    a.cyl(1.60, 1.30, 6.5, 0, 15, "#7d8a96", top="#9aa7b3", hi=0.3)
    a.ell(px_s, py_s - 15, 6.5, 3.25, "#4a5560")
    a.ell(px_s, py_s - 15, 4.2, 2.1, (255, 138, 42) if not dmg else (120, 70, 40))
    a.line([(px_s - 5, py_s - 8), (px_s + 5, py_s - 8)], (42, 50, 58), w=1.3)

    # ---- 无人机停机坪（甲板右侧）----
    dx, dy = a.iso(1.44, 0.92, ZT + 0.9)
    a.ell(dx, dy, 17, 8.5, "#242d36", outline=rgba(mix(P["m"], (40, 50, 60), 0.25), 240), ow=1.3)
    a.ell(dx, dy, 11, 5.5, None, outline=rgba(sh(P["m"], 0.8), 200), ow=1.0)
    a.line([(dx - 3.5, dy - 2.2), (dx - 3.5, dy + 2.2)], "#cfe9f2", w=1.4)
    a.line([(dx + 3.5, dy - 2.2), (dx + 3.5, dy + 2.2)], "#cfe9f2", w=1.4)
    a.line([(dx - 3.5, dy), (dx + 3.5, dy)], "#cfe9f2", w=1.4)

    # ---- 中央指挥塔 ----
    tx, ty = 1.0, 1.0
    a.box(0.82, 1.18, 0.82, 1.18, ZT, 46, "#b9c4ce", top=False, sw=sh("#c9d3dc", 0.82), se=sh("#c9d3dc", 0.60), outline=(30, 38, 46, 235))
    # 下塔窗带
    wcol = (18, 34, 46)
    for face, fn in (("cy", lambda u0, u1, z0, z1, c: a.face_cy(u0, u1, 1.18, z0, z1, c)), ("cx", lambda u0, u1, z0, z1, c: a.face_cx(1.18, u0, u1, z0, z1, c))):
        fn(0.84, 1.16, 30.0, 38.0, wcol)
        for k in range(4):
            u0 = 0.86 + k * 0.075
            lit = (not dmg) and ((k + (0 if face == "cy" else 2)) % 2 == 0 or pulse > 0.85)
            a.line([a.iso(u0, 1.18, 32.0) if face == "cy" else a.iso(1.18, u0, 32.0),
                    a.iso(u0 + 0.035, 1.18, 32.0) if face == "cy" else a.iso(1.18, u0 + 0.035, 32.0)],
                   (mix(P["m"], (30, 46, 58), 0.25) if lit else (36, 58, 74)), w=2.6, a=245, cap=False)
    a.box_top(0.82, 1.18, 0.82, 1.18, 46, "#8f9ba7")
    # 上塔
    a.box(0.89, 1.11, 0.89, 1.11, 46, 70, "#cfd8df", top=False, sw=sh("#dbe2e8", 0.82), se=sh("#dbe2e8", 0.60), outline=(30, 38, 46, 235))
    a.face_cy(0.91, 1.09, 1.11, 54, 62, (18, 34, 46))
    a.face_cx(1.11, 0.91, 1.09, 54, 62, (18, 34, 46))
    a.line([a.iso(0.92, 1.11, 58), a.iso(1.08, 1.11, 58)], mix(P["m"], (30, 46, 58), 0.2) if not dmg else (120, 70, 40), w=2.2, a=245, cap=False)
    # 顶部青色指挥灯带
    band_br = (0.60 + 0.40 * pulse) if not dmg else 0.25 * flick
    band_c = mix(P["m"], (30, 42, 52), 1 - band_br)
    a.box(0.85, 1.15, 0.85, 1.15, 70, 75, band_c, top=sh(P["m"], 1.0) if not dmg else (70, 80, 90), sw=sh(mix(P["m"], "#ffffff", 0.15), 0.80) if not dmg else band_c,
          se=sh(P["m"], 0.62) if not dmg else sh(band_c, 0.7), outline=(24, 40, 52, 230))
    a.glow(*a.iso(1.0, 1.0, 72), 22, P["m"], 0.42 * band_br)
    # 通讯桅杆 + 信标
    a.cyl(1.0, 1.0, 2.3, 75, 99, "#8e9aa6", top="#b9c4ce", hi=0.3, n=8)
    a.line([a.iso(1.0, 1.0, 86), a.iso(1.16, 1.0, 88)], "#7c8894", w=1.4)
    a.line([a.iso(1.0, 1.0, 92), a.iso(0.86, 1.0, 94)], "#7c8894", w=1.2)
    bx_, by_ = a.iso(1.0, 1.0, 101)
    blink = (seq in ("idle", "active", "action") and (t % 0.5) < 0.30) or seq == "dmg"
    bc = (mix(P["hi"], P["m"], 0.3) if (blink and not dmg) else (232, 90, 60) if not dmg else mix((255, 120, 50), (80, 80, 80), 1 - flick))
    a.dot(bx_, by_, 2.7, bc); a.dot(bx_, by_, 1.2, (255, 255, 255), a=220)
    if not dmg:
        a.glow(bx_, by_, 9, P["m"], 0.45 if blink else 0.14)

    # ---- 折叠式建造臂（3 条可见，action 时展开成机械花）----
    arms = [(90, -1, 0.0), (30, +1, 0.15), (330, +1, -0.1)]
    for k, (angd, dirx, extra_sway) in enumerate(arms):
        if dmg and k == 1:
            # 断臂：只剩根部
            wx = C0[0] + 0.82 * math.cos(math.radians(angd)); wy = C0[1] + 0.82 * math.sin(math.radians(angd))
            s0 = a.iso(wx, wy, ZT + 3)
            a.line([s0, (s0[0] + dirx * 6, s0[1] - 5)], "#5b6673", w=5.0)
            sparks(a, s0[0] + dirx * 6, s0[1] - 6, 5, seed=31, n=3)
            continue
        wx = C0[0] + 0.80 * math.cos(math.radians(angd)); wy = C0[1] + 0.80 * math.sin(math.radians(angd))
        s0 = a.iso(wx, wy, ZT + 4)
        sw_ = sway * 3.0 + extra_sway * (1.0 if seq in ("idle", "active", "action") else 0.0) * 3.0 + sway * (1.0 if act else 0.0)
        e = (s0[0] + dirx * (9 * ext + sw_), s0[1] - 15 * ext - 2 * unfold)
        w_ = (e[0] + dirx * (12 * ext + sw_ * 0.6), e[1] - 2 * ext + 10 * (1.0 - 0.25 * min(ext, 1.4)))
        # 臂杆
        a.line([s0, e], "#4f5b67", w=5.4); a.line([s0, e], "#b5c0ca", w=2.8)
        a.line([e, w_], "#4f5b67", w=4.6); a.line([e, w_], "#a9b5bf", w=2.2)
        a.dot(s0[0], s0[1], 3.2, "#3c4753"); a.dot(s0[0], s0[1], 1.5, P["m"])
        a.dot(e[0], e[1], 3.0, "#3c4753")
        a.dot(e[0], e[1], 1.6, P["m"] if ext > 1.15 else "#95a2ad")
        # 焊爪
        for j in (-1, 0, 1):
            a.line([w_, (w_[0] + dirx * 3 + j * 3.0, w_[1] + 4.5)], "#4a5560", w=1.6)
        if act and unfold > 0.3:
            a.dot(w_[0] + dirx * 2, w_[1] + 4, 1.8, P["hi"]); a.glow(w_[0], w_[1] + 3, 9, P["m"], 0.40 * unfold)

    # ---- 展开时的能量脉冲环 ----
    if act and 0.10 <= t <= 0.80:
        u = (t - 0.10) / 0.70
        cxs, cys = a.iso(1.0, 1.0, 4)
        rr = 28 + 78 * u
        a.arc_line(cxs, cys, rr, rr * 0.5, 0, 360, P["m"], w=2.4 - 1.0 * u, a=int(235 * (1.0 - u) + 30))

    # ---- 受损态：装甲外翻 + 破口 + 烟 + 能量槽闪烁 ----
    if dmg:
        hx_, hy_ = a.iso(1.48, 1.30, ZT + 2)
        # 外翻装甲板
        for j, (ox, oy, rot, L1) in enumerate([(-4, -8, -38, 15), (10, -2, 32, 13), (-12, 3, -70, 11)]):
            local = L._rot([(0, 0), (L1, -3.5), (L1 + 1.5, 3.5), (0, 4)], 0.0, 0.0, rot + t * 12 * (1 if seq == "dmg" else 0))
            pts = [(hx_ + ox + p[0], hy_ + oy + p[1]) for p in local]
            a.poly(pts, rgba(sh("#aab5bf", 0.95 if j != 1 else 0.72)), outline=(30, 38, 46, 230), ow=0.9)
        dmg_hole(a, hx_, hy_ - 2, 10, seed=5, smoke_n=5 if seq != "dmg" else 4, smoke_col=(66, 70, 78))
        # 能量槽（塔身）闪烁
        for k in range(5):
            zz = 18 + k * 5.5
            c_ = (mix(P["m"], (255, 120, 40), 0.5 + 0.5 * math.sin(2 * math.pi * (t * 2.2 + k * 0.21)))) if flick > 0.45 else (70, 54, 44)
            a.line([a.iso(0.8205, 1.0, zz), a.iso(0.8205, 1.0, zz + 3.2)] if False else [a.iso(1.181, 1.0 - 0.12, zz), a.iso(1.181, 1.0 - 0.12, zz + 3.0)], c_, w=2.4, a=245, cap=False)
            a.line([a.iso(1.0 - 0.12, 1.181, zz), a.iso(1.0 + 0.02, 1.181, zz + 3.0)], c_, w=2.4, a=245, cap=False)
        if seq == "dmg" and (t % 0.5) < 0.25:
            sparks(a, hx_ + 6, hy_ - 12, 12, seed=91, n=4)
        a.smoke(a.iso(1.0, 1.0, 100)[0], a.iso(1.0, 1.0, 100)[1], 7, n=3 if seq != "dmg" else 2, seed=44, a=110, rise=1.4)


# ===========================================================================
# 2a) 核聚变电站·环 fusion_ring —— 1×1 · 球形托卡马克 + 环形磁约束线圈 + 散热塔 + 淡蓝热雾
# ===========================================================================
def _tokamak(a, sc, r_s, pl, seq, t, P, dmg, coil_col="#7c8894", sphere_col="#e2e8ed", main_coil=None, glow_r=None, crack_seed=0):
    """球形托卡马克核心：后半磁约束环 → 球体 → 等离子窗口 → 前半环。sc=屏幕中心(z 已含)。"""
    x, y = sc
    main = main_coil or (r_s * 1.30, max(4.0, r_s * 0.22))
    # 后半球体阴影底（略暗，让环有前后感）
    a.sphere(x, y, r_s, sphere_col, lit=1.26, dark=0.50)
    # 等离子窗口
    plasma_disc(a, x - 1.0, y - 1.5, r_s * 0.62, r_s * 0.60, pl, glow_r=glow_r or r_s * 2.6)
    # 高光
    a.ell(x - r_s * 0.42, y - r_s * 0.52, r_s * 0.16, r_s * 0.09, (255, 255, 255), a=150)
    if dmg >= 2:
        # 裂纹（暗线）
        rnd = Rnd(crack_seed + 3)
        for k in range(2 if dmg == 2 else 4):
            a0 = rnd.r(-1.2, 1.2)
            p0 = (x + math.cos(a0) * r_s * 0.2, y + math.sin(a0) * r_s * 0.2)
            pts = [p0]
            px_, py_ = p0
            for j in range(3):
                px_ += math.cos(a0 + rnd.r(-0.7, 0.7)) * r_s * 0.24
                py_ += math.sin(a0 + rnd.r(-0.7, 0.7)) * r_s * 0.24
                pts.append((px_, py_))
            a.line(pts, (18, 20, 26), w=1.3, a=225)
    return main


@reg("fusion_ring")
def b_fusion_ring(a, st):
    P = lp(st); seq = st.seq; t = st.t; dmg = st.dmg
    live = st.live
    if seq == "idle":
        live *= beat(t, 0.86, 1.10)
    elif seq == "active":
        live = min(1.25, live * beat(t, 0.92, 1.28, sharp=0.7))
    elif seq == "action":
        k = one(t, 0.0, 0.55, 0.80, 1.0)
        live = st.live * (0.8 + 0.6 * k)
    elif seq == "dmg":
        live = st.live * beat(t, 0.05, 0.4)
    live = min(1.3, live)
    dead = dmg >= 3

    # 基座
    a.box(0.10, 0.90, 0.10, 0.90, 0, 8, "#b3bcc4", top="#c6ced5", sw=sh("#c0c9d1", 0.84), se=sh("#c0c9d1", 0.60), outline=(36, 44, 52, 225))
    a.box(0.17, 0.83, 0.17, 0.83, 8, 11, "#98a3ad", top="#aab4bd", outline=(36, 44, 52, 220))
    # 基座状态灯
    for (wx, wy) in [(0.20, 0.80), (0.80, 0.80), (0.80, 0.20)]:
        px_, py_ = a.iso(wx, wy, 11.6)
        c_ = P["m"] if (not dead and live > 0.2) else (70, 78, 86)
        a.dot(px_, py_, 1.5, c_)
        if not dead and live > 0.2:
            a.glow(px_, py_, 6, P["m"], 0.32 * min(1.0, live))

    # 散热塔（右后）
    tw_x, tw_y = 0.74, 0.28
    pl_t = 0.0 if dead else live
    radiator_tower(a, tw_x, tw_y, 7.5, 8, 46, col="#c5ced6", bands=4, pl=pl_t, steam_n=3 if seq != "active" else 4,
                   steam_r=7.5 + (2.0 if seq == "active" else 0.0) + (3.5 * (t % 0.5) if seq == "active" else 0),
                   seed=3, steam_a=118)
    if dmg >= 2:
        # 受损塔体烟
        tx_, ty_ = a.iso(tw_x, tw_y, 46)
        a.smoke(tx_ + 1, ty_ - 4, 6, n=3 if dmg == 2 else 5, seed=17, a=125, col=(64, 68, 76))

    # 冷却管（塔 → 球）
    sx, sy = a.iso(0.45, 0.52, 28)
    tx_, ty_ = a.iso(tw_x, tw_y, 14)
    pipe = [(tx_ - 2, ty_ + 2), (tx_ - 12, ty_ + 6), (sx + 12, sy + 12)]
    a.line(pipe, "#4e5a66", w=3.6); a.line(pipe, "#98a5b1", w=1.6)
    a.dot(pipe[1][0] + 1, pipe[1][1], 2.4, "#3c4753")

    # 磁约束线圈 r=27.5：后弧 → 球 → 前弧
    R_COIL = 27.0; W_COIL = 4.6
    coil_back = "#5f6b77" if not dead else "#4a525c"
    _coil_ring(a, 0.45, 0.52, 28, R_COIL, W_COIL, coil_back, front=False, ribs=0)
    _tokamak(a, (sx, sy), 20.5, live, seq, t, P, dmg, crack_seed=11)
    # 前弧线圈
    _coil_ring(a, 0.45, 0.52, 28, R_COIL, W_COIL, coil_back, front=True, ribs=8, rib_col="#2f3942",
               lights=4, light_col=(P["m"] if not dead else (90, 84, 80)), glow=5.5 if not dead else None, dot_r=1.5)
    if dmg >= 1 and not dead:
        # 线圈小裂口
        ang = 0.55 if dmg == 1 else 1.25
        px_ = sx + R_COIL * math.cos(ang); py_ = sy + R_COIL * 0.5 * math.sin(ang)
        sparks(a, px_, py_, 5, seed=23 + dmg, n=2 + dmg)
    if dead:
        # 熄灭的蓝色心脏：顶部裂开的残壳 + 烟 + 余烬
        a.smoke(sx, sy - 12, 9, n=5, seed=41, a=140, col=(56, 58, 64))
        dmg_hole(a, sx + 2, sy - 4, 8, seed=7, smoke_n=0)
    elif dmg == 2:
        a.smoke(sx - 4, sy - 20, 5, n=3, seed=13, a=105, col=(70, 72, 78))


# ===========================================================================
# 2b) 核聚变电站·泰坦 fusion_titan —— 2×2 · 巨型球形托卡马克 + 多重磁约束线圈 + 3 散热塔
# ===========================================================================
@reg("fusion_titan")
def b_fusion_titan(a, st):
    P = lp(st); seq = st.seq; t = st.t; dmg = st.dmg
    live = st.live
    if seq == "idle":
        live *= beat(t, 0.88, 1.10)
    elif seq == "active":
        live = min(1.28, live * beat(t, 0.92, 1.30, sharp=0.7))
    elif seq == "action":
        k = one(t, 0.0, 0.55, 0.80, 1.0)
        live = st.live * (0.8 + 0.62 * k)
    elif seq == "dmg":
        live = st.live * beat(t, 0.05, 0.4)
    live = min(1.3, live)
    dead = dmg >= 3

    # ---- 底座平台 ----
    a.box(0.12, 1.88, 0.12, 1.88, 0, 8, "#aeb7bf", top="#c1c9d0", sw=sh("#b9c2ca", 0.84), se=sh("#b9c2ca", 0.60), outline=(36, 44, 52, 225))
    a.box(0.22, 1.78, 0.22, 1.78, 8, 12, "#949fa9", top="#a6b0b9", outline=(36, 44, 52, 220))
    # 平台灯带（左前 & 右前边）
    strip_lights(a, a.iso(0.26, 1.78, 12.6), a.iso(1.74, 1.78, 12.6), 11, P["m"] if not dead else (74, 80, 88), a_=235, r=1.4)
    strip_lights(a, a.iso(1.78, 0.26, 12.6), a.iso(1.78, 1.74, 12.6), 11, P["m"] if not dead else (74, 80, 88), a_=235, r=1.4)
    if not dead and live > 0.25:
        for u in (0.2, 0.5, 0.8):
            px_, py_ = a.iso(0.26 + 1.48 * u, 1.78, 12.6)
            a.glow(px_, py_, 16, P["m"], 0.30 * min(1.0, live))
            px2, py2 = a.iso(1.78, 0.26 + 1.48 * u, 12.6)
            a.glow(px2, py2, 16, P["m"], 0.26 * min(1.0, live))

    # ---- 三座散热/冷却塔（后左、后右、右前）----
    towers = [(0.40, 0.36, 9.0, 64, 4, 3), (1.64, 0.40, 8.5, 56, 4, 4), (1.66, 1.62, 8.0, 46, 3, 5)]
    for k, (twx, twy, tr, tz1, bands, sd) in enumerate(towers):
        pl_t = 0.0 if dead else live
        st_n = (3 if k != 1 else 4) + (1 if seq == "active" else 0)
        if dmg >= 2 and k == 2:
            # 前右塔倒塌倾斜（只画残根）
            a.cyl(twx, twy, tr, 12, 12 + (tz1 - 12) * 0.35, "#b3bdc6", top="#7a848e", hi=0.28, n=10)
            cx_, cy_ = a.iso(twx, twy, 12 + (tz1 - 12) * 0.35)
            a.smoke(cx_, cy_ - 3, 8, n=4 + dmg, seed=sd + 40, a=135, col=(60, 62, 68))
            continue
        # 冷却管（塔底 → 中央基座）
        p_a = a.iso(twx, twy, 10)
        c_mid = a.iso(1.0 + (twx - 1.0) * 0.62, 1.02 + (twy - 1.02) * 0.62, 16)
        a.line([p_a, c_mid], "#48545f", w=3.4 if tr >= 8.5 else 2.8)
        a.line([p_a, c_mid], "#93a0ac", w=1.5)
        radiator_tower(a, twx, twy, tr, 8, tz1, col="#c6cfd7", bands=bands, pl=pl_t, steam_n=st_n if not dead else 0,
                       steam_r=tr * 1.02 + (2.5 if seq == "active" else 0.0) + (4.0 * (t % 0.5) if seq == "active" else 0),
                       seed=sd, steam_a=116)
        if dead:
            cx_, cy_ = a.iso(twx, twy, tz1)
            a.smoke(cx_, cy_ - 4, tr * 0.8, n=4, seed=sd + 3, a=130, col=(58, 60, 66))
        else:
            # 塔顶警示灯
            cx_, cy_ = a.iso(twx, twy, tz1)
            a.dot(cx_, cy_ - 2, 1.6, P["m"]); a.glow(cx_, cy_ - 2, 7, P["m"], 0.35 * live)

    # ---- 中央基座（反应堆底座）----
    a.cyl(1.0, 1.02, 50, 12, 22, "#9aa5af", top="#b8c2cb", hi=0.28, n=20, top_sh=1.12)
    a.cyl(1.0, 1.02, 40, 22, 27, "#b6c0c9", top="#c9d2da", hi=0.28, n=18)
    # 基座环向灯带
    for k in range(8):
        th = math.radians(10 + 20 * k) * 1.0
        th = math.radians(20 + 20 * k)
        x_, y_ = a.iso(1.0, 1.02, 24.5)
        px_ = x_ + 47 * math.cos(th); py_ = y_ + 23.5 * math.sin(th)
        a.dot(px_, py_, 1.7, P["m"] if not dead else (72, 78, 86), a=250)
        if not dead:
            a.glow(px_, py_, 7, P["m"], 0.30 * live)

    # ---- 球体 + 等离子窗 ----
    sc = a.iso(1.0, 1.02, 52); sx, sy = sc
    R_S = 34.0
    # 后弧主环（水平磁约束环）
    _coil_ring(a, 1.0, 1.02, 52, 48.0, 7.5, "#5f6b77" if not dead else "#49515b", front=False, ribs=0)
    # 后弧纵环（两条倾斜）
    _tilt_ring(a, sc, 52, 16, 64, 5.0, "#5f6b77" if not dead else "#49515b", front=False)
    _tilt_ring(a, sc, 52, 16, -64, 5.0, "#5f6b77" if not dead else "#49515b", front=False)

    a.sphere(sx, sy, R_S, "#e6ebef", lit=1.28, dark=0.50)
    # 主等离子窗（大圆）
    plasma_disc(a, sx - 1.5, sy - 2.5, R_S * 0.60, R_S * 0.58, live, glow_r=R_S * 2.2)
    # 副窗（左右两个小槽）
    for (ox, oy, rr) in [(-R_S * 0.52, R_S * 0.22, 4.6), (R_S * 0.50, R_S * 0.18, 4.2), (R_S * 0.10, -R_S * 0.62, 3.4)]:
        c_ = mix((110, 190, 255), (16, 22, 30), 1.0 - min(1.0, live * 0.95))
        a.ell(sx + ox, sy + oy, rr, rr * 0.9, c_, outline=(40, 52, 64, 220), ow=1.0)
        if live > 0.2:
            a.ell(sx + ox - 0.6, sy + oy - 0.5, rr * 0.5, rr * 0.42, C_PLUE_CORE, a=int(120 + 120 * live))
            a.glow(sx + ox, sy + oy, rr * 2.6, (150, 210, 255), 0.36 * live)
    # 顶部高光
    a.ell(sx - R_S * 0.46, sy - R_S * 0.55, R_S * 0.17, R_S * 0.085, (255, 255, 255), a=150)
    if dmg >= 2:
        rnd = Rnd(77 + dmg)
        for k in range(3 if dmg == 2 else 5):
            a0 = rnd.r(-1.8, 1.4)
            p0 = (sx + math.cos(a0) * R_S * 0.2, sy + math.sin(a0) * R_S * 0.2)
            pts = [p0]; px_, py_ = p0
            for j in range(3):
                px_ += math.cos(a0 + rnd.r(-0.8, 0.8)) * R_S * 0.22; py_ += math.sin(a0 + rnd.r(-0.8, 0.8)) * R_S * 0.22
                pts.append((px_, py_))
            a.line(pts, (18, 20, 26), w=1.5, a=230)

    # 前弧主环
    _coil_ring(a, 1.0, 1.02, 52, 48.0, 7.5, "#5f6b77" if not dead else "#49515b", front=True, ribs=12, rib_col="#2d3740",
               lights=6, light_col=(P["m"] if not dead else (92, 86, 82)), glow=8.0 if not dead else None, dot_r=1.9)
    # 前弧纵环
    _tilt_ring(a, sc, 52, 16, 64, 5.0, "#6b7783" if not dead else "#4d555f", front=True)
    _tilt_ring(a, sc, 52, 16, -64, 5.0, "#6b7783" if not dead else "#4d555f", front=True)
    if not dead:
        # 环间电弧（活跃 / 完好弧光）
        if seq in ("active", "action") or dmg == 0:
            a.arc((sx + 44, sy + 10), (sx + 30, sy - 22), col=(180, 230, 255), amp=5, jag=4, w=1.2, seed=101 + int(t * 4), a=215, glow=0.42)
            a.arc((sx - 44, sy + 12), (sx - 34, sy + 22), col=(180, 230, 255), amp=4, jag=3, w=1.0, seed=202 + int(t * 4), a=195, glow=0.32)
    else:
        # 熄灭：断环 + 烟 + 余烬
        a.smoke(sx - 4, sy - 26, 13, n=6, seed=51, a=142, col=(54, 56, 62))
        a.smoke(sx + 22, sy - 6, 8, n=4, seed=52, a=125, col=(60, 62, 68))
        dmg_hole(a, sx + 3, sy - 6, 13, seed=9, smoke_n=0, scorch=True)
    if dmg in (1, 2):
        a.smoke(sx + 26, sy - 24, 7 + dmg * 2, n=3 + dmg, seed=61 + dmg, a=118, col=(66, 68, 76))
        for k in range(dmg + 1):
            sparks(a, sx - 30 + k * 26, sy - 8 + k * 6, 8, seed=71 + k + dmg, n=3)