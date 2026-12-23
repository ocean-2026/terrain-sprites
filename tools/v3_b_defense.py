#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组 3：防御类 —— II 型激光武器（五棱镜塔）、中程电磁轨道炮（双轨长炮）、无人机巢（倒扣蜂巢塔）。"""
import math

from v3_art import *  # noqa

C_FRAME = (30, 38, 46)


def _polyring(a, cx, cy, r, n, rot):
    return [(cx + r * math.cos(math.radians(rot + 360.0 * i / n)), cy + r * math.sin(math.radians(rot + 360.0 * i / n))) for i in range(n)]


def _prism(a, cx, cy, r, z0, z1, col, n=5, rot=0.0, top_col=None, hi=1.12, outline=C_FRAME, ow=0.9, top=True, light_ang=160.0):
    """正 n 棱柱（轴对齐）：自动按屏幕深度跳过背面。返回顶点世界坐标列表与屏幕中心。"""
    pts = _polyring(a, cx, cy, r, n, rot)
    cs = a.iso(cx, cy, (z0 + z1) / 2.0)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        q = [a.iso(pts[i][0], pts[i][1], z0), a.iso(pts[j][0], pts[j][1], z0), a.iso(pts[j][0], pts[j][1], z1), a.iso(pts[i][0], pts[i][1], z1)]
        my_s = (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4.0
        faces.append((my_s, i, j, q))
    faces.sort(key=lambda f: f[0])
    for my_s, i, j, q in faces:
        if my_s < cs[1] + 0.2:
            continue
        mx = (pts[i][0] + pts[j][0]) / 2.0 - cx; my = (pts[i][1] + pts[j][1]) / 2.0 - cy
        ang = math.atan2(my, mx)
        lf = 0.56 + 0.50 * max(0.0, math.cos(ang - math.radians(light_ang)))
        a.poly(q, rgba(sh(col, min(hi, lf))), outline=outline, ow=ow)
    if top:
        tp = [a.iso(px_, py_, z1) for px_, py_ in pts]
        a.poly(tp, rgba(top_col or sh(col, 1.16)), outline=outline, ow=ow)
    return pts


# ===========================================================================
# 7) II 型激光武器 laser_tower —— 1×1 · 五棱镜塔 + 五个花瓣状发射口
# ===========================================================================
@reg("laser_tower")
def b_laser_tower(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    rot = 0.0; petal = 1.0; charge = 0.0; fire = 0.0; glowk = 0.75
    if seq == "idle":
        rot = 8.0 * math.sin(2 * math.pi * t); glowk = beat(t, 0.55, 1.0)
    elif seq == "active":
        rot = 26.0 * math.sin(2 * math.pi * t); glowk = beat(t, 0.65, 1.2, sharp=0.7)
        charge = 0.35 + 0.25 * beat(t, 0, 1)
    elif seq == "action":
        rot = -14.0 * one(t, 0.0, 0.25, 0.7, 0.95)
        charge = one(t, 0.0, 0.30, 0.30, 0.36)
        fire = one(t, 0.28, 0.40, 0.66, 0.92)
        petal = 1.0 - 0.70 * max(charge, fire)
        glowk = 0.7 + 0.5 * max(charge, fire)
    L_HI = (225, 250, 255); L_M = P["m"]; L_CORE = (255, 255, 255)

    # ---- 底座：大型齿轮 + 厚重基座 ----
    gx_, gy_ = a.iso(0.5, 0.5, 2.0)
    # 齿轮（地面）
    teeth = 18; r_g = 42.0; r_t = 46.5
    gph = (t * 1.0) % 1.0 if seq in ("active",) else 0.0
    gpts = []
    for k in range(teeth * 2):
        ang = 2 * math.pi * (k / (2.0 * teeth)) + gph * 0  # 齿轮静止（塔身旋转，齿轮不动）
        rr = r_t if (k % 4) in (0, 1) else r_g
        gpts.append((gx_ + rr * math.cos(ang), gy_ + rr * 0.5 * math.sin(ang)))
    a.poly(gpts, rgba("#4d5966"), outline=(24, 30, 36, 240), ow=1.0)
    a.ell(gx_, gy_, 39, 19.5, "#67737f")
    a.ell(gx_, gy_, 30, 15, "#8d99a6")
    # 基座主体（八边形重台）
    a.cyl(0.5, 0.5, 32, 3, 14, "#77848f", top="#9aa6b2", hi=0.30, n=18, lo=0.50, hi_sh=1.14)
    a.cyl(0.5, 0.5, 26, 14, 20, "#8e9aa6", top="#aebbC7".replace("C", "c"), hi=0.30, n=16, lo=0.54)
    # 液压缓冲器 ×3（基座前缘的斜撑活塞）
    for k, ang in enumerate((90, 30, 150)):
        bx_, by_ = a.iso(0.5 + 0.34 * math.cos(math.radians(ang)), 0.5 + 0.34 * math.sin(math.radians(ang)), 1.5)
        tx_, ty_ = a.iso(0.5 + 0.24 * math.cos(math.radians(ang)), 0.5 + 0.24 * math.sin(math.radians(ang)), 17)
        a.line([(bx_, by_), ((bx_ + tx_) / 2, (by_ + ty_) / 2)], "#3c4854", w=4.6)
        a.line([((bx_ + tx_) / 2, (by_ + ty_) / 2), (tx_, ty_)], "#b9c5d0", w=2.4)
        a.dot(bx_, by_, 2.4, "#2c3640")
    # 基座状态灯
    for k in range(4):
        ang = math.radians(20 + 46 * k)
        px_ = gx_ + 33 * math.cos(ang); py_ = gy_ - 7 + 16.5 * math.sin(ang)
        c_ = P["m"] if not dmg else (86, 82, 80)
        a.dot(px_, py_, 1.3, c_)
        if not dmg:
            a.glow(px_, py_, 5, P["m"], 0.28 * glowk)

    # ---- 五棱塔身（下段固定）----
    _prism(a, 0.5, 0.5, 0.27, 20, 46, "#a6b3bf", n=5, rot=-90, top_col="#c4cfd9", hi=1.10)

    # ---- 旋转炮塔头（上段五棱 + 发射口）----
    c_top = 0.5
    # 上段棱柱（旋转 rot°）
    _prism(a, c_top, c_top, 0.245, 46, 58, "#8e9ba8", n=5, rot=-90 + rot, top_col="#b3bfcb", hi=1.14)
    # 顶面内凹暗腔
    top_c = a.iso(c_top, c_top, 58.0)
    a.ell(top_c[0], top_c[1], 13, 6.5, "#3a4652", outline=(24, 30, 36, 235), ow=0.9)
    # 中央聚焦棱晶（小晶体）
    core_br = (0.55 + 0.45 * glowk) if not dmg else 0.25 * flick
    a.sphere(top_c[0], top_c[1] - 4.5, 6.2, mix("#8fe9ff", P["m"], 0.35) if not dmg else "#5a6068", lit=1.40, dark=0.45)
    if not dmg:
        a.glow(top_c[0], top_c[1] - 5, 16, P["m"], 0.42 * core_br)
    # 五个发射口（花瓣状张开：沿五边形顶点向外）
    emit_pts = []
    for k in range(5):
        ang = math.radians(-90 + rot + 72 * k)
        # 发射器：根部在 r=0.14，梢部在 r=0.14+0.18*petal
        r0 = 0.13; r1 = 0.13 + 0.19 * petal
        z_r = 56.0; z_t = 61.0 - 3.0 * (1.0 - petal)
        p0 = a.iso(c_top + r0 * math.cos(ang), c_top + r0 * math.sin(ang), z_r + 5.0)
        p1 = a.iso(c_top + r1 * math.cos(ang), c_top + r1 * math.sin(ang), z_t + 6.0)
        front = math.sin(ang) > -0.45
        if not front:
            # 背面发射器只露尖端
            if k == 4 or k == 3:
                pass
        broken = dmg and k == 1
        if broken:
            a.line([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 + 2)], "#4c5865", w=4.2)
            continue
        # 花瓣状外壳（菱形/叶片）
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        Ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / Ln, dx / Ln
        w0 = 4.2; w1 = 2.6
        leaf = [(p0[0] + nx * w0, p0[1] + ny * w0), (p1[0] + nx * w1, p1[1] + ny * w1), (p1[0] + dx * 0.10, p1[1] + dy * 0.10),
                (p1[0] - nx * w1, p1[1] - ny * w1), (p0[0] - nx * w0, p0[1] - ny * w0)]
        a.poly(leaf, rgba("#b9c5d1" if front else "#8f9ba8"), outline=C_FRAME, ow=0.9)
        # 发射口晶体（尖端发光）
        lit = (0.5 + 0.5 * glowk) * (0.72 + 0.28 * math.sin(k * 1.3 + t * 6.28)) if not dmg else 0.2 * flick
        cc = mix(P["m"], L_HI, min(1.0, 0.25 + 0.55 * lit)) if not dmg else (110, 90, 80)
        a.dot(p1[0], p1[1], 2.5, cc)
        a.dot(p1[0], p1[1], 1.1, L_CORE if not dmg else (170, 150, 130), a=235)
        if not dmg:
            a.glow(p1[0], p1[1], 8 + 4 * charge, P["m"], 0.34 * lit + 0.30 * charge)
        emit_pts.append(p1)

    # ---- 发射（action）：五束汇聚 → 一束粗光柱 ----
    if not dmg and (fire > 0.02 or charge > 0.2):
        # 蓄力：五束细光线向中心汇聚
        focus = (top_c[0], top_c[1] - 9.0)
        if charge > 0.15:
            for k, pt in enumerate(emit_pts):
                if len(emit_pts) < 5:
                    break
                a.line([pt, focus], mix(P["m"], L_HI, charge), w=1.0 + 0.8 * charge, a=int(90 + 130 * charge))
            rr = 5.0 + 5.0 * charge
            a.ell(focus[0], focus[1], rr, rr, (0, 0, 0, 0), outline=rgba(L_HI, int(150 + 90 * charge)), ow=1.4)
            a.glow(focus[0], focus[1], 14 + 8 * charge, P["m"], 0.45 * charge)
        if fire > 0.02:
            # 粗光柱：从炮口聚焦点向屏幕上方略偏右
            ang = math.radians(-72.0)
            ux, uy = math.cos(ang), math.sin(ang)
            px_, py_ = -uy, ux
            Lb = 66.0 * min(1.0, 0.35 + fire)
            w0 = 3.0 + 3.4 * fire; w1 = 1.2 + 1.0 * fire
            o = (top_c[0] + ux * 4, top_c[1] - 8 + uy * 4)
            end = (o[0] + ux * Lb, o[1] + uy * Lb)
            a.poly([(o[0] + px_ * w0, o[1] + py_ * w0), (end[0] + px_ * w1, end[1] + py_ * w1),
                    (end[0] - px_ * w1, end[1] - py_ * w1), (o[0] - px_ * w0, o[1] - py_ * w0)], rgba(P["m"], int(120 + 95 * fire)))
            a.line([o, end], L_HI, w=2.6 + 3.0 * fire, a=250, cap=False)
            a.line([o, end], L_CORE, w=1.4 + 1.6 * fire, a=255, cap=False)
            # 星芒 + 末端光斑
            for k in range(4):
                th = ang + k * math.pi / 4 + 0.35
                L1 = (9 + 13 * fire) * (1.0 if k % 2 == 0 else 0.62)
                a.line([(o[0], o[1]), (o[0] + math.cos(th) * L1, o[1] + math.sin(th) * L1)], L_CORE, w=1.6, a=235)
            a.dot(end[0], end[1], 3.5 * fire + 1.5, L_HI)
            a.glow(o[0], o[1], 26, P["m"], 0.55 * fire)
            a.glow(end[0], end[1], 20, P["m"], 0.50 * fire)
            a.glow(o[0] + ux * Lb * 0.5, o[1] + uy * Lb * 0.5, 30, P["m"], 0.36 * fire)

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, *a.iso(0.5, 0.5, 34), 9, seed=21, smoke_n=4 if seq != "dmg" else 3, smoke_col=(62, 66, 74))
        a.line([a.iso(0.42, 0.62, 22), a.iso(0.47, 0.58, 30), a.iso(0.45, 0.55, 38)], (18, 20, 24), w=1.4, a=230)
        if seq == "dmg" and (t % 0.5) < 0.28:
            sparks(a, top_c[0] - 6, top_c[1] - 4, 12, seed=33, n=4)


# ===========================================================================
# 8) 中程电磁轨道炮 railgun —— 1×1 · 竖立双轨长炮 + 电容组 + 散热片
# ===========================================================================
@reg("railgun")
def b_railgun(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    charge = 0.0; fire = 0.0; ammo = 0.0; idle_g = 0.5
    if seq == "idle":
        idle_g = beat(t, 0.35, 0.85)
    elif seq == "active":
        idle_g = beat(t, 0.45, 1.0); charge = 0.30 + 0.25 * beat(t, 0, 1, sharp=0.6)
    elif seq == "action":
        charge = one(t, 0.0, 0.44, 0.44, 0.50)
        fire = one(t, 0.42, 0.50, 0.62, 0.92)
        ammo = one(t, 0.50, 0.58, 0.80, 1.0)
        idle_g = 0.3
    E_HI = (220, 246, 255); E_M = P["m"]; PUR_HI = (236, 200, 255); PUR_M = (176, 110, 255)

    # 局部坐标：炮管方向 u=(+0.707,-0.707 世界) → 屏幕 (+90.5, 0)/单位 s；横向 w=(+0.707,+0.707) → 屏幕 (0,+45.25)/单位 wd；z 向上
    ox, oy = a.iso(0.41, 0.55, 0)
    kick = -7.0 * fire if not dmg else 0.0     # 后坐力（沿 -u）

    def gp(s, z, wd=0.0):
        return (ox + 90.5 * s + kick, oy + 45.25 * wd - z)

    # ---- 基座 + 液压支撑 ----
    a.box(0.07, 0.75, 0.25, 0.93, 0, 12, "#5f6c79", top="#7b8895", sw=sh("#6d7a87", 0.88), se=sh("#6d7a87", 0.62), outline=C_FRAME)
    for k, (wx, wy) in enumerate([(0.11, 0.89), (0.71, 0.89), (0.71, 0.29)]):
        bx_, by_ = a.iso(wx, wy, 2)
        tx_, ty_ = a.iso(0.41 + (wx - 0.41) * 0.55, 0.55 + (wy - 0.55) * 0.55, 24)
        a.line([(bx_, by_), ((bx_ + tx_) / 2 + 0.5, (by_ + ty_) / 2 + 0.5)], "#39444f", w=4.8)
        a.line([((bx_ + tx_) / 2 + 0.5, (by_ + ty_) / 2 + 0.5), (tx_, ty_)], "#bcc8d3", w=2.4)
        a.dot(bx_, by_, 2.6, "#2b343d")
    # ---- 回转底座（齿轮环）----
    gx_, gy_ = a.iso(0.41, 0.55, 12)
    a.ell(gx_, gy_, 33, 16.5, "#4b5764", outline=(24, 30, 36, 235), ow=1.0)
    a.ell(gx_, gy_ - 1.5, 29, 14.5, "#77848f")
    a.cyl(0.41, 0.55, 21, 13, 26, "#8592a0", top="#a5b1bd", hi=0.30, n=16)
    # 炮耳/摇架
    a.box(0.33, 0.51, 0.45, 0.65, 26, 40, "#6f7c89", top="#8d9aa6", outline=C_FRAME)

    # ---- 炮塔后部：电容组（3 只，逐格亮起）+ 散热片 ----
    # 散热片（后部上方，4 片斜置薄板）
    for k in range(4):
        s_ = -0.34 - k * 0.028
        p0 = gp(s_, 44 + k * 1.0, -0.10); p1 = gp(s_, 56 + k * 1.0, -0.10)
        p2 = gp(s_ + 0.012, 56 + k * 1.0, 0.14); p3 = gp(s_ + 0.012, 44 + k * 1.0, 0.14)
        a.poly([p0, p1, p2, p3], rgba(sh("#8e9ba8", 0.85 + 0.05 * k)), outline=C_FRAME, ow=0.9)
    # 电容组基体
    a.poly([gp(-0.36, 28, -0.16), gp(-0.10, 30, -0.16), gp(-0.10, 46, -0.16), gp(-0.36, 44, -0.16)], rgba("#55616e"), outline=C_FRAME, ow=0.9)
    a.poly([gp(-0.36, 28, -0.16), gp(-0.36, 28, 0.14), gp(-0.10, 30, 0.14), gp(-0.10, 30, -0.16)], rgba("#46525e"), outline=C_FRAME, ow=0.9)
    # 电容单格（沿炮管方向 5 格，逐格点亮）
    cells = 5
    for k in range(cells):
        u0 = k / float(cells); u1 = (k + 1) / float(cells)
        s0 = -0.34 + 0.22 * u0; s1 = -0.34 + 0.22 * u1
        lvl = 0.25 + 0.30 * idle_g
        if charge > 0.02:
            lvl = max(lvl, min(1.0, max(0.0, charge * cells - k)))
        elif seq == "active":
            lvl = max(lvl, 0.55 + 0.45 * beat(t, 0, 1, ph=k * 0.2))
        if dmg:
            lvl = 0.0
        c_ = mix("#3a4652", E_M, lvl) if not dmg else (mix((255, 130, 50), (50, 56, 62), 0.55 * (1 - flick) + 0.2) if k == 1 and flick > 0.4 else (44, 50, 58))
        a.poly([gp(s0, 31 + 2 * u0, -0.15), gp(s1, 31 + 2 * u1, -0.15), gp(s1, 41 + 2 * u1, -0.15), gp(s0, 41 + 2 * u0, -0.15)], rgba(c_), outline=(26, 32, 40, 230), ow=0.8)
        if not dmg and lvl > 0.5:
            a.glow(*gp(s0 + 0.022, 36 + 2 * u0, -0.15), 8, P["m"], 0.30 * lvl)
    # 电容组顶盖
    a.poly([gp(-0.36, 44, -0.16), gp(-0.10, 46, -0.16), gp(-0.10, 46, 0.14), gp(-0.36, 44, 0.14)], rgba("#7d8a97"), outline=C_FRAME, ow=0.9)

    # ---- 双轨长炮（两根平行电磁轨，向前上方伸出）----
    def rail_z(s):
        return 40.0 + 62.0 * s      # 仰角
    RAIL_L = 0.60
    broke = dmg
    # 轨道间能量槽（蓄力发光）
    gl = max(idle_g * 0.30, charge, fire)
    for wd_, colr, shade in ((-0.085, "#c9d4de", 0.86), (0.085, "#aab6c2", 0.70)):
        if broke and wd_ > 0:
            # 受损：右轨折断成两截下垂
            pts_top = [gp(0.0, rail_z(0.0) + 3, wd_), gp(0.22, rail_z(0.22) + 3, wd_), gp(0.34, rail_z(0.34) - 4, wd_), gp(0.40, rail_z(0.40) - 22, wd_)]
            pts_bot = [gp(0.0, rail_z(0.0) - 2, wd_), gp(0.22, rail_z(0.22) - 2, wd_), gp(0.34, rail_z(0.34) - 9, wd_), gp(0.40, rail_z(0.40) - 27, wd_)]
            a.poly(pts_top + pts_bot[::-1], rgba("#7c8894"), outline=C_FRAME, ow=0.9)
            continue
        # 轨体侧面（厚 5）
        a.poly([gp(0.0, rail_z(0.0), wd_), gp(RAIL_L, rail_z(RAIL_L), wd_), gp(RAIL_L, rail_z(RAIL_L) + 5.5, wd_), gp(0.0, rail_z(0.0) + 5.5, wd_)],
               rgba(sh(colr, shade)), outline=C_FRAME, ow=0.9)
        # 轨顶面高光
        a.line([gp(0.0, rail_z(0.0) + 5.5, wd_), gp(RAIL_L, rail_z(RAIL_L) + 5.5, wd_)], sh(colr, 1.22), w=1.3, a=235, cap=False)
        # 轨内侧线
        a.line([gp(0.0, rail_z(0.0) + 1.0, wd_), gp(RAIL_L, rail_z(RAIL_L) + 1.0, wd_)], sh(colr, 0.55), w=1.0, a=220, cap=False)
    # 轨道间槽（细长平行四边形，在两条轨道之间）
    a.poly([gp(0.0, rail_z(0.0) + 1.5, -0.085), gp(RAIL_L, rail_z(RAIL_L) + 1.5, -0.085), gp(RAIL_L, rail_z(RAIL_L) + 3.6, 0.085), gp(0.0, rail_z(0.0) + 3.6, 0.085)],
           rgba("#1b2530"), outline=None, ow=0)
    for k in range(3):
        s_ = 0.20 + k * 0.20
        a.line([gp(s_, rail_z(s_) + 0.5, -0.085), gp(s_, rail_z(s_) + 0.5, 0.085)], "#3a4652", w=1.6, a=230, cap=False)
    # 炮口（双轨前端箍环）
    a.line([gp(RAIL_L, rail_z(RAIL_L) + 2.2, -0.10), gp(RAIL_L, rail_z(RAIL_L) + 2.2, 0.10)], "#8794a1", w=3.2, a=245)
    if not dmg:
        # 轨道间辉光（蓄力时越亮）
        if gl > 0.04:
            a.line([gp(0.02, rail_z(0.02) + 2.6, 0.0), gp(RAIL_L - 0.02, rail_z(RAIL_L - 0.02) + 2.6, 0.0)], mix(E_M, E_HI, min(1.0, gl * 1.1)), w=1.6 + 2.0 * gl, a=int(90 + 165 * gl), cap=False)
            a.glow(*gp(RAIL_L * 0.55, rail_z(RAIL_L * 0.55) + 3, 0.0), 22, P["m"], 0.20 + 0.42 * gl)
        # 蓄力电弧（轨间跳动）
        if charge > 0.10 or seq == "active":
            amp = 3.0 + 7.0 * max(charge, 0.4 if seq == "active" else 0.0)
            for k in range(2):
                s0 = 0.06 + 0.22 * k + 0.05 * math.sin(t * 12 + k)
                p0 = gp(s0, rail_z(s0) + 3.0, -0.07); p1 = gp(min(RAIL_L - 0.02, s0 + 0.16), rail_z(s0 + 0.16) + 3.0, 0.07)
                a.arc(p0, p1, col=E_HI, amp=amp, jag=4, w=1.15, seed=700 + k * 11 + int(t * 14), a=235, glow=0.42, glow_r=12)
        # 磁场扭曲感（炮口周围的同心波纹）
        if charge > 0.25 or seq == "active":
            mz = gp(RAIL_L - 0.02, rail_z(RAIL_L) + 3.0, 0.0)
            for k in range(3):
                rr = 4 + k * 3.0 + 1.8 * math.sin(t * 9 + k)
                a.arc_line(mz[0], mz[1], rr, rr * 0.72, 0, 360, mix(E_M, E_HI, 0.4), w=1.2, a=int(120 * (charge + (0.4 if seq == "active" else 0))))
    # 炮管中段箍
    for s_ in (0.30, 0.48):
        a.line([gp(s_, rail_z(s_) + 0.5, -0.085), gp(s_, rail_z(s_) + 5.5, -0.085)], "#7d8a97", w=2.0, a=240, cap=False)
    # 摇架耳轴（炮管根部，盖在基座上）
    a.cyl(0.41, 0.55, 10.5, 26, 40, "#8f9ca9", top="#b0bcc8", hi=0.3, n=12)
    a.dot(gx_, gy_ - 34, 3.2, "#3c4854"); a.dot(gx_, gy_ - 34, 1.6, "#c9d4de")

    # ---- 开火：炮口闪光 + 紫色反物质涂层 / 辐射警示环 ----
    mz = gp(RAIL_L + 0.03, rail_z(RAIL_L) + 3.0, 0.0)
    if not dmg and fire > 0.02:
        a.sphere(mz[0] + 2, mz[1] - 1, 4.5 + 5.0 * fire, E_HI, lit=1.4, dark=0.8)
        ang = math.radians(-56.0)
        ux, uy = math.cos(ang), math.sin(ang)
        Lf = 18 + 8 * fire
        a.line([mz, (mz[0] + ux * Lf, mz[1] + uy * Lf)], E_HI, w=3.0 + 3.0 * fire, a=245)
        a.line([mz, (mz[0] + ux * Lf, mz[1] + uy * Lf)], (255, 255, 255), w=1.4 + 1.4 * fire, a=255)
        for k in range(5):
            th = k * 1.256 + 0.3
            a.line([mz, (mz[0] + math.cos(th) * (8 + 10 * fire), mz[1] + math.sin(th) * (8 + 10 * fire))], E_HI, w=1.4, a=225)
        a.glow(mz[0], mz[1], 24, P["m"], 0.55 * fire)
        # 反物质涂层弹：炮口泛紫
    if not dmg and ammo > 0.02:
        ang = math.radians(-56.0)
        a.glow(mz[0] + math.cos(ang) * 14, mz[1] + math.sin(ang) * 14, 20, PUR_M, 0.50 * ammo)
        rcx_, rcy_ = gx_ + 10, gy_ + 8
        for k in range(2):
            rr = 15 + 10 * k + 4 * (1 - ammo)
            # 辐射警示环（紫色短划虚线圈）
            for j in range(10):
                a0 = math.radians(j * 36 + t * 90)
                a1 = a0 + math.radians(20)
                a.line([(rcx_ + rr * math.cos(a0), rcy_ + rr * 0.5 * math.sin(a0)), (rcx_ + rr * math.cos(a1), rcy_ + rr * 0.5 * math.sin(a1))], PUR_HI, w=2.0, a=int(200 * ammo))
        a.dot(mz[0], mz[1], 2.6, PUR_HI)
        # 尾烟（后坐后炮口余烟）
    if seq == "action" and 0.52 <= t < 0.9 and not dmg:
        u = (t - 0.52) / 0.38
        a.smoke(mz[0] + 2 * u, mz[1] - 4 * u - 2, 4.5, n=3, seed=55, a=int(110 * (1 - u) + 20), col=(170, 190, 205), rise=1.3)

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, gx_ + 4, gy_ - 28, 8, seed=25, smoke_n=4 if seq != "dmg" else 3, smoke_col=(62, 66, 74))
        if seq == "dmg" and (t % 0.5) < 0.28:
            sparks(a, gp(0.34, rail_z(0.34), -0.085)[0], gp(0.34, rail_z(0.34), -0.085)[1], 10, seed=45, n=4)


# ===========================================================================
# 9) 无人机巢 drone_nest —— 1×1 · 倒扣蜂巢塔 + 格栅起降口 + 侦察天线 + 弹射轨 + 五种无人机
# ===========================================================================
def _mini_drone(a, x, y, kind, s=1.0, a_=255, dirx=1):
    """五种无人机小图标（v3.1 审美 R1 P1-2：重画为四旋翼机体，翼展 ≈ 10.5*s px，青色座舱 + 旋翼亮环 + 类型色点缀）。
    kind 1 攻击 / 2 防御(护盾环) / 3 后援(亮青核心) / 0 自爆(聚变弹) / 5 维修(机械臂)。"""
    sx = float(dirx) * s
    sy = float(s)
    CY, CYH, CYL = (79, 216, 232), (143, 233, 243), (216, 248, 252)
    AMB, AMBH = (232, 163, 58), (246, 194, 106)
    DK, DK2, ST, AL = (43, 49, 56), (61, 69, 78), (139, 148, 156), (201, 208, 212)
    # 旋翼臂（X 交叉）
    for (ax_, ay_, bx_, by_) in ((-5.0, -3.0, 5.0, 3.0), (-5.0, 3.0, 5.0, -3.0)):
        a.line([(x + ax_ * sx, y + ay_ * sy), (x + bx_ * sx, y + by_ * sy)], DK2, w=1.9 * s, a=a_)
    # 四只旋翼（亮青桨盘环 + 深色轮毂）
    for (ox, oy) in ((-5.2, -3.1), (5.2, 3.1), (-5.2, 3.1), (5.2, -3.1)):
        px_, py_ = x + ox * sx, y + oy * sy
        a.ell(px_, py_, 2.9 * s, 1.6 * s, (0, 0, 0, 0), outline=rgba(CYH, int(235 * a_ / 255.0)), ow=1.25 * s)
        a.dot(px_, py_, 1.15 * s, DK, a=a_)
    # 机身（合金外壳 + 上缘高光 + 描边）
    a.ell(x, y, 3.5 * s, 2.6 * s, AL + (a_,), outline=(30, 37, 45, 235), ow=1.0 * s)
    a.ell(x - 0.6 * sx, y - 0.9 * sy, 1.7 * s, 0.75 * s, (223, 227, 230, a_))
    # 前向青色座舱灯
    a.dot(x + 1.6 * sx, y + 0.2 * sy, 1.35 * s, CYH, a=a_)
    a.glow(x + 1.6 * sx, y + 0.2 * sy, 6.5 * s, CY, 0.40)
    if kind == 1:      # 攻击型：琥珀机首炮 + 尾焰
        a.line([(x + 2.4 * sx, y + 0.5 * sy), (x + 5.6 * sx, y + 1.3 * sy)], AMB, w=1.9 * s, a=a_)
        a.dot(x + 5.8 * sx, y + 1.4 * sy, 1.2 * s, AMBH, a=a_)
        a.glow(x + 5.4 * sx, y + 1.3 * sy, 6.0 * s, AMB, 0.38)
    elif kind == 2:    # 防御型：微型护盾盘
        a.ell(x, y, 7.0 * s, 5.4 * s, (0, 0, 0, 0), outline=rgba(CYH, int(225 * a_ / 255.0)), ow=1.5 * s)
        a.glow(x, y, 9.0 * s, CY, 0.34)
    elif kind == 3:    # 后援型：亮青电力核心
        a.dot(x - 1.2 * sx, y, 2.0 * s, CYL, a=a_)
        a.dot(x - 1.2 * sx, y, 1.0 * s, (244, 253, 255), a=a_)
        a.glow(x - 1.2 * sx, y, 8.0 * s, CY, 0.46)
    elif kind == 0:    # 自爆型：琥珀聚变核 + 尾翼
        a.dot(x, y, 1.9 * s, AMBH, a=a_)
        a.dot(x, y, 1.0 * s, (255, 226, 168), a=a_)
        a.line([(x - 3.0 * sx, y - 2.2 * sy), (x - 5.6 * sx, y - 3.4 * sy)], AL, w=1.2 * s, a=a_)
        a.line([(x - 3.0 * sx, y + 2.2 * sy), (x - 5.6 * sx, y + 3.4 * sy)], AL, w=1.2 * s, a=a_)
        a.glow(x, y, 8.5 * s, AMB, 0.50)
    else:              # 5 维修型：机械臂 + 焊点
        a.line([(x + 2.2 * sx, y + 1.2 * sy), (x + 5.0 * sx, y + 3.2 * sy), (x + 5.4 * sx, y + 5.4 * sy)], ST, w=1.5 * s, a=a_)
        a.dot(x + 5.4 * sx, y + 5.6 * sy, 1.25 * s, CYL, a=a_)
        a.glow(x + 5.4 * sx, y + 5.6 * sy, 5.5 * s, CY, 0.40)


@reg("drone_nest")
def b_drone_nest(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    spin = 0.0; blink = 0.6; launch = 0.0; orbit = 0.0
    if seq == "idle":
        spin = 34.0 * t; blink = beat(t, 0.3, 1.0)
    elif seq == "active":
        spin = 140.0 * t; blink = beat(t, 0.45, 1.15, sharp=0.7); orbit = 1.0
    elif seq == "action":
        spin = 200.0 * t; launch = 1.0; blink = 0.9
    HIVE = "#9a927c"; HIVE_D = "#6e6857"; GRILLE = (18, 24, 30)

    # ---- 小基座 ----
    a.cyl(0.5, 0.52, 24, 0, 8, "#6b6a60", top="#8b8a7c", hi=0.3, n=12)
    # ---- 底部无人机弹射轨（地面向前的两条轨道 + 导轨灯）----
    rx0, ry0 = a.iso(0.5, 0.78, 3.5)
    for k, off in enumerate((-8.5, 8.5)):
        a.line([(rx0 + off * 0.7, ry0 - 2), (rx0 + off + 4, ry0 + 22)], "#3b4652", w=2.6)
        a.line([(rx0 + off * 0.7, ry0 - 2.6), (rx0 + off + 4, ry0 + 21.4)], "#98a5b1", w=1.0)
    for j in range(3):
        yy = ry0 + 3 + j * 7
        a.line([(rx0 - 5 + j * 1.3, yy), (rx0 + 8 + j * 1.3, yy)], "#2c3640", w=1.4)
    a.line([(rx0 - 1, ry0), (rx0 + 6, ry0 + 20)], mix(P["m"], (40, 50, 60), 0.35 if not dmg else 0.85), w=1.3, a=230)

    # ---- 下段六棱巢体（倒扣：上宽下窄阶梯）----
    _prism(a, 0.5, 0.52, 0.25, 8, 26, HIVE_D, n=6, rot=0, top_col="#8c8672", hi=1.05)
    # ---- 上段六棱巢体（更宽，顶部六边形巢盖）----
    hp = _prism(a, 0.5, 0.52, 0.35, 26, 62, HIVE, n=6, rot=0, top_col="#c2b794", hi=1.08)

    # ---- 格栅式起降口（上段前向各面的蜂窝格栅）----
    cx_c, cy_c = 0.5, 0.52
    cs = a.iso(cx_c, cy_c, 44)
    vis = []
    for i in range(6):
        j = (i + 1) % 6
        mx = (hp[i][0] + hp[j][0]) / 2.0; my = (hp[i][1] + hp[j][1]) / 2.0
        if my < cy_c - 0.02:
            continue
        vis.append((i, j))
    for fi, (i, j) in enumerate(vis):
        ax_, ay_ = hp[i]; bx_, by_ = hp[j]
        for r_ in range(3):
            zz = 33 + r_ * 10.5
            for c_ in range(2):
                u = 0.28 + c_ * 0.44
                wx = ax_ + (bx_ - ax_) * u; wy = ay_ + (by_ - ay_) * u
                px_, py_ = a.iso(wx, wy, zz)
                on = (not dmg) and (((fi * 2 + r_ + c_) % 3 == 0 and blink > 0.65) or (seq == "action" and (r_ + c_) % 2 == 0))
                if dmg and (fi == 1 and r_ == 1):
                    continue
                a.ell(px_, py_, 3.4, 3.4, GRILLE, outline=(96, 90, 74, 235), ow=1.0)
                if on:
                    a.dot(px_, py_, 1.5, P["m"])
                    a.glow(px_, py_, 6.5, P["m"], 0.36)
                elif not dmg:
                    a.dot(px_, py_, 1.1, mix(P["dk"], GRILLE, 0.45))

    # ---- 顶部六边形巢盖 + 旋转侦察天线 ----
    tx_, ty_ = a.iso(0.5, 0.52, 62.0)
    a.ell(tx_, ty_, 14, 7, "#4a4f4a", outline=(26, 30, 32, 235), ow=1.0)
    # 天线桅杆
    a.cyl(0.5, 0.52, 3.0, 62, 74, "#5a636a", top="#8b959c", hi=0.3, n=8)
    # 旋转侦察天线（十字桨 + 小环）
    ax_, ay_ = a.iso(0.5, 0.52, 76.0)
    for k in range(2):
        ang = math.radians(spin * 2.0 + k * 90.0)
        dx_ = math.cos(ang) * 17.0; dy_ = math.sin(ang) * 8.0
        a.line([(ax_ - dx_, ay_ - dy_), (ax_ + dx_, ay_ + dy_)], "#3c464e", w=3.2)
        a.line([(ax_ - dx_, ay_ - dy_ - 0.8), (ax_ + dx_, ay_ + dy_ - 0.8)], "#c9d3dc", w=1.3)
        a.dot(ax_ + dx_, ay_ + dy_, 1.8, P["m"] if not dmg else (100, 96, 92))
    a.dot(ax_, ay_, 3.0, "#39434c"); a.dot(ax_, ay_, 1.3, P["hi"] if not dmg else (120, 110, 100))
    # 顶部信标（小圆球）
    a.dot(ax_, ay_ - 6, 2.2, mix(P["hi"], P["m"], 0.4) if not dmg else (110, 90, 70))
    if not dmg:
        a.glow(ax_, ay_ - 6, 8, P["m"], 0.40 * blink)

    # ---- 悬停 / 环绕的无人机（active：2 架绕巢飞行）----
    if not dmg and orbit > 0.5:
        for k, kind in enumerate((2, 1)):
            th = 2 * math.pi * (t + k * 0.5)
            dx_ = tx_ + 40 * math.cos(th); dy_ = ty_ - 6 - 13 * math.sin(th)
            _mini_drone(a, dx_, dy_, kind, s=0.92, dirx=1 if math.sin(th) > 0 else -1)

    # ---- action：五个舱口依次放出 1–5 号无人机 ----
    if not dmg and launch > 0.5:
        kinds = [(1, -1), (2, 1), (3, -1), (0, 1), (5, 1)]   # 1 攻击 / 2 防御 / 3 后援 / 0 自爆 / 5 维修
        spd = [1.55, 0.95, 0.80, 1.25, 0.70]
        start_t = [0.02, 0.08, 0.16, 0.24, 0.32]
        for k, (kind, dirx) in enumerate(kinds):
            p = (t - start_t[k]) / (0.98 - start_t[k])
            if p <= 0.0:
                continue
            p = min(1.0, p ** spd[k] * 1.02)
            sx_ = tx_ + dirx * (10 + 4 * k); sy_ = ty_ - 2
            # v3.1（审美 R1 P1-2）：放大后的机体错开落点，避免多架叠成一团
            ex_ = tx_ + (-30.0, 28.0, -44.0, 42.0, 6.0)[k]; ey_ = ty_ - 36.0 - 4.0 * k
            # 二次贝塞尔弧线
            cx_ = tx_ + (dirx * 26 if k != 4 else -14); cy_ = ty_ - 20
            x = (1 - p) ** 2 * sx_ + 2 * (1 - p) * p * cx_ + p * p * ex_
            y = (1 - p) ** 2 * sy_ + 2 * (1 - p) * p * cy_ + p * p * ey_
            # 尾迹
            for j in (0.2, 0.4, 0.6):
                pp = max(0.0, p - j * 0.18)
                tx2 = (1 - pp) ** 2 * sx_ + 2 * (1 - pp) * pp * cx_ + pp * pp * ex_
                ty2 = (1 - pp) ** 2 * sy_ + 2 * (1 - pp) * pp * cy_ + pp * pp * ey_
                a.dot(tx2, ty2, 1.6 - j, P["m"], a=int(120 - 120 * j))
            _mini_drone(a, x, y, kind, s=1.05, dirx=dirx)
        # 巢口闪光
        for k in range(5):
            ph = (t - start_t[k]) / 0.10
            if 0 <= ph <= 1.0:
                fx_ = tx_ + (1 if kinds[k][1] > 0 else -1) * (10 + 4 * k); fy_ = ty_ - 2
                rr = 4 + 9 * ph
                a.ell(fx_, fy_, rr, rr, (0, 0, 0, 0), outline=rgba(P["hi"], int(230 * (1 - ph))), ow=1.4)
                a.glow(fx_, fy_, 12, P["m"], 0.45 * (1 - ph))

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, *a.iso(0.72, 0.62, 46), 10, seed=29, smoke_n=4 if seq != "dmg" else 3, smoke_col=(62, 64, 70))
        # 被掀开的巢壳板
        hx_, hy_ = a.iso(0.74, 0.64, 50)
        lp_ = L._rot([(0, 0), (13, -4), (14, 3), (1, 4)], 0.0, 0.0, -36)
        a.poly([(hx_ + p_[0], hy_ + p_[1]) for p_ in lp_], rgba("#b3a888"), outline=C_FRAME, ow=0.9)
        if seq == "dmg" and (t % 0.5) < 0.28:
            sparks(a, tx_ - 8, ty_ - 8, 11, seed=59, n=4)