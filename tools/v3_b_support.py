#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组 2：支援/科研类 —— 通讯站、量子超距通信中心、纳米修复仓、电磁干扰仪。"""
import math

from v3_art import *  # noqa

C_FRAME = (30, 38, 46)


# ---------------------------------------------------------------------------
# 抛物面雷达碟
# ---------------------------------------------------------------------------
def draw_dish(a, cx, cy, rx, ry, nang_deg, rim_col, outer="#3a444e", inner="#4d5965", rim_w=1.9, rim_a=255,
              glow=0.0, legs=True, torn=False, seed=0, dark=False):
    """nang_deg：碟面法线方向（屏幕角度，-90°=朝正上，0°=朝右）。"""
    maj = nang_deg + 90.0
    nrad = math.radians(nang_deg)
    p_out = L.ell_pts(cx, cy, rx, ry, maj, n=30)
    # 背面厚度（碟沿，向上偏一点，表现抛物面深度）
    nx, ny = math.cos(nrad), math.sin(nrad)
    p_back = [(p[0] - nx * 3.0, p[1] - ny * 3.0) for p in p_out]
    a.poly(p_back, (22, 28, 34, 255), outline=(14, 18, 22, 240), ow=0.9)
    a.poly(p_out, rgba(outer), outline=(16, 21, 26, 240), ow=1.0)
    # 内凹面（向法线反方向微移，制造碗深）
    p_in = L.ell_pts(cx - nx * 1.6, cy - ny * 1.6, rx * 0.78, ry * 0.78, maj, n=26)
    a.poly(p_in, rgba(inner))
    p_in2 = L.ell_pts(cx - nx * 2.6, cy - ny * 2.6, rx * 0.50, ry * 0.50, maj, n=22)
    a.poly(p_in2, rgba(sh(inner, 0.86)))
    # 同心环
    for k in (0.88, 0.64, 0.38):
        pr = L.ell_pts(cx - nx * 1.6, cy - ny * 1.6, rx * k * 0.95, ry * k * 0.95, maj, n=24)
        a.line(pr, sh(outer, 1.28) if not dark else sh(outer, 0.9), w=0.9, a=190)
    # 放射肋
    mrad = math.radians(maj)
    for k in range(6):
        th = 2 * math.pi * k / 6 + 0.3
        ex = rx * 0.74 * math.cos(th); ey = ry * 0.74 * math.sin(th)
        px_ = cx - nx * 1.2 + ex * math.cos(mrad) - ey * math.sin(mrad)
        py_ = cy - ny * 1.2 + ex * math.sin(mrad) + ey * math.cos(mrad)
        a.line([(cx - nx * 1.2, cy - ny * 1.2), (px_, py_)], sh(outer, 0.78), w=0.9, a=165)
    if torn:
        rnd = Rnd(seed + 5)
        pts = []
        for k in range(6):
            th = rnd.r(0, 2 * math.pi)
            r0 = rnd.r(0.1, 0.60)
            pts.append((cx + rx * r0 * math.cos(th), cy + ry * r0 * math.sin(th)))
        a.poly(pts, (14, 15, 18, 235), outline=(70, 62, 52, 230), ow=0.8)
    # 边缘发光环
    if rim_a > 0:
        a.line(p_out + [p_out[0]], rim_col, w=rim_w, a=rim_a, cap=False)
        if glow > 0:
            # v3.1（审美 R1 P1-4）：只在碟沿灯珠处发光，碟面保持中性金属色（不再整面 cyan 罩染成 teal）
            for k in (0, 5, 11, 18, 24):
                a.glow(p_out[k][0], p_out[k][1], 9, rim_col, glow * 0.95)
    # 馈源 + 支腿
    fx, fy = cx + nx * ry * 1.22, cy + ny * ry * 1.22
    if legs:
        for k in (0.08, 0.42, 0.75):
            th = 2 * math.pi * k
            ex = rx * 0.95 * math.cos(th); ey = ry * 0.95 * math.sin(th)
            px_ = cx + ex * math.cos(mrad) - ey * math.sin(mrad)
            py_ = cy + ex * math.sin(mrad) + ey * math.cos(mrad)
            a.line([(px_, py_), (fx, fy)], (22, 28, 34), w=1.1, a=240)
    a.dot(fx, fy, 3.0, (26, 32, 38)); a.dot(fx, fy, 1.5, rim_col if rim_a > 0 else (90, 100, 110))
    return fx, fy


# ===========================================================================
# 3) 通讯站 comms_station —— 1×1
# ===========================================================================
@reg("comms_station")
def b_comms_station(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    sweep = 0.0; boost = 0.0; ping = 0.0
    if seq == "idle":
        sweep = 16.0 * math.sin(2 * math.pi * t)
    elif seq == "active":
        sweep = 44.0 * math.sin(2 * math.pi * t); boost = 0.55 + 0.45 * beat(t, 0, 1, sharp=0.6)
    elif seq == "action":
        k = one(t, 0.0, 0.30, 0.72, 1.0)
        sweep = -20.0 * math.sin(math.pi * min(1.0, t / 0.3)) if t < 0.3 else 0.0
        boost = one(t, 0.26, 0.42, 0.62, 0.95)
        ping = one(t, 0.30, 0.50, 0.70, 1.0)

    # ---- 方形基座 ----
    a.box(0.13, 0.87, 0.13, 0.87, 0, 12, "#93a0ad", top="#a9b5c1", sw=sh("#a2aebb", 0.86), se=sh("#a2aebb", 0.62), outline=C_FRAME)
    a.box(0.19, 0.81, 0.19, 0.81, 12, 15, "#6f7c89", top="#84919d", outline=C_FRAME)
    # 基座角灯
    for (wx, wy) in [(0.17, 0.83), (0.83, 0.83), (0.83, 0.17)]:
        px_, py_ = a.iso(wx, wy, 12.6)
        c_ = P["m"] if not dmg else (mix(P["m"], (60, 60, 60), 1 - flick))
        a.dot(px_, py_, 1.4, c_)
        if not dmg:
            a.glow(px_, py_, 6, P["m"], 0.3)

    # ---- 设备小屋（左前角）----
    a.box(0.16, 0.44, 0.56, 0.86, 0, 24, "#a6b2be", top="#bcc7d1", sw=sh("#b4c0cb", 0.86), se=sh("#b4c0cb", 0.62), outline=C_FRAME)
    for k in range(3):
        zz = 9 + k * 4.4
        a.line([a.iso(0.20, 0.86, zz), a.iso(0.40, 0.86, zz)], (40, 50, 60), w=1.2, a=225, cap=False)
    a.dot(*a.iso(0.27, 0.86, 21.0), 1.3, (90, 255, 150) if not dmg else (80, 80, 80))

    # ---- 天线阵（后排鞭天线 ×3）----
    for k, (wx, wy, hh, sd) in enumerate([(0.24, 0.30, 46, 0), (0.34, 0.19, 36, 1), (0.15, 0.46, 30, 2)]):
        bx_, by_ = a.iso(wx, wy, 15)
        tx_, ty_ = bx_, by_ - hh
        a.line([(bx_, by_), (tx_, ty_)], (52, 62, 72), w=1.6 if k == 0 else 1.3)
        a.line([(bx_, by_), (tx_, ty_)], "#b9c5d0", w=0.8 if k == 0 else 0.6)
        for j in range(3):
            yy = by_ - hh * (0.55 + j * 0.16)
            a.line([(tx_ - 3 + j, yy), (tx_ + 3 - j, yy)], "#aab6c2", w=0.9)
        blink = (seq in ("idle", "active", "action") and ((t + k * 0.33) % 1.0) < 0.45)
        dead = dmg and k == 0
        if dead:
            continue
        c_ = mix(P["hi"] if blink else P["dk"], (80, 86, 92), 0.0 if not dmg else 0.55)
        a.dot(tx_, ty_, 1.5, c_)
        if blink or boost > 0.3:
            a.glow(tx_, ty_, 6, P["m"], 0.34 if not dmg else 0.12)

    # ---- 基座立柱 + 旋转云台 ----
    a.cyl(0.58, 0.58, 11, 15, 28, "#8794a1", top="#a3afbb", hi=0.3, n=14)
    a.cyl(0.58, 0.58, 12.5, 28, 33, "#5c6874", top="#7b8894", hi=0.3, n=14)
    # 伺服电机箱（云台侧面）
    a.box(0.66, 0.84, 0.50, 0.66, 20, 32, "#4f5b67", top="#65717d", outline=C_FRAME)
    a.line([a.iso(0.70, 0.50, 26), a.iso(0.80, 0.50, 26)], (20, 26, 32), w=1.4, a=230, cap=False)

    # ---- 雷达碟（可旋转）----
    dsx, dsy = a.iso(0.56, 0.60, 52)
    nang = -68.0 + sweep
    # 支撑臂（云台 → 碟背）
    a.line([a.iso(0.58, 0.58, 33), (dsx + 2, dsy + 12)], "#3b4652", w=6.0)
    a.line([a.iso(0.58, 0.58, 33), (dsx + 2, dsy + 12)], "#8794a1", w=3.0)
    a.dot(dsx + 2, dsy + 12, 4.2, "#3b4652"); a.dot(dsx + 2, dsy + 12, 2.0, "#9eabb7")
    rim_c = P["m"] if not dmg else mix(P["dr"] if False else P["dk"], (70, 70, 70), 0.5 + 0.5 * (1 - flick))
    rim_a = int(235 * (1.0 if not dmg else 0.25 * flick + 0.15))
    draw_dish(a, dsx, dsy, 27.0, 18.0, nang, rim_c, outer="#39434d", inner="#4b5763",
              rim_a=rim_a, glow=(0.30 + 0.30 * boost) if not dmg else 0.0, torn=dmg, seed=4, dark=dmg)
    # 碟后上方信号灯（桅杆）
    mx_, my_ = dsx + 8, dsy - 24
    a.line([(dsx + 2, dsy - 8), (mx_, my_)], (52, 62, 72), w=1.6)
    blink = (seq in ("idle", "active", "action") and (t % 0.5) < 0.28)
    sc_ = (mix(P["hi"], P["m"], 0.25) if blink else P["dk"]) if not dmg else mix((255, 120, 60), (70, 70, 70), 1 - flick)
    a.dot(mx_, my_, 2.3, sc_); a.dot(mx_, my_, 1.0, (255, 255, 255), a=210)
    if not dmg and (blink or boost > 0.2):
        a.glow(mx_, my_, 8, P["m"], 0.42 * (1.0 if blink else 0.5))

    # ---- 扫描波束 / 脉冲环（active / action）----
    nrad = math.radians(nang)
    fx, fy = dsx + math.cos(nrad) * 22.0, dsy + math.sin(nrad) * 22.0
    if boost > 0.05 and not dmg:
        Lb = 14 + 16 * boost
        # 扇形波束
        pts = [(fx, fy)]
        for k in range(7):
            th = nrad - 0.34 + 0.68 * k / 6.0
            rr = Lb * (0.86 + 0.14 * math.sin(k * 1.7 + t * 9))
            pts.append((fx + math.cos(th) * rr, fy + math.sin(th) * rr))
        a.poly(pts, rgba(P["m"], int(46 + 58 * boost)), outline=None, ow=0)
        a.line([(fx, fy), (fx + math.cos(nrad) * Lb, fy + math.sin(nrad) * Lb)], P["hi"], w=1.6, a=215)
        a.glow(fx + math.cos(nrad) * Lb * 0.5, fy + math.sin(nrad) * Lb * 0.5, 20, P["m"], 0.40 * boost)
        # 馈源亮点
        a.dot(fx, fy, 2.6, P["hi"]); a.dot(fx, fy, 1.2, (255, 255, 255))
    if ping > 0.02:
        for k in range(3):
            u = (ping + k * 0.28) % 1.0
            rr = 10 + 52 * u
            a.arc_line(dsx, dsy, rr, rr * 0.62, 0, 360, P["m"], w=2.2 - 1.4 * u, a=int(225 * (1 - u) * ping + 25))
    elif seq == "active":
        for k in range(2):
            u = (t * 2 + k * 0.5) % 1.0
            rr = 8 + 30 * u
            a.arc_line(dsx, dsy, rr, rr * 0.62, 0, 360, P["m"], w=1.6 - 0.8 * u, a=int(150 * (1 - u)))
        # 雷达扫描扇（围绕云台的旋转扫掠线）
        th = 2 * math.pi * t
        bx_, by_ = a.iso(0.58, 0.58, 50)
        a.line([(bx_, by_), (bx_ + math.cos(th) * 40, by_ + math.sin(th) * 18)], P["m"], w=1.4, a=130)

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, *a.iso(0.30, 0.86, 18), 7, seed=3, smoke_n=0, ember=False, scorch=True)
        cx_, cy_ = a.iso(0.58, 0.58, 33)
        dmg_hole(a, cx_, cy_ - 4, 7, seed=5, smoke_n=4 if seq != "dmg" else 3, smoke_col=(64, 68, 76))
        if seq == "dmg" and (t % 0.5) < 0.25:
            sparks(a, dsx + 12, dsy - 6, 11, seed=77, n=4)
            sparks(a, cx_ - 2, cy_ - 8, 8, seed=78, n=2)


# ===========================================================================
# 4) 量子超距通信中心 quantum_center —— 2×2
# ===========================================================================
@reg("quantum_center")
def b_quantum_center(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    spin = 0.0; pulse = 0.6; arc_p = 0.35; beam = 0.0
    if seq == "idle":
        spin = math.sin(2 * math.pi * t) * 16.0; pulse = beat(t, 0.72, 1.0)
    elif seq == "active":
        spin = math.sin(2 * math.pi * t) * 42.0; pulse = beat(t, 0.7, 1.25, sharp=0.6); arc_p = 0.95
    elif seq == "action":
        spin = 180.0 * t * (1.0 if t < 0.6 else 0.6); pulse = 0.6 + 0.7 * one(t, 0.0, 0.5, 0.75, 1.0); arc_p = 1.0
        beam = one(t, 0.36, 0.50, 0.62, 0.95)
    vault_l = (150, 110, 255); vault_hi = (232, 214, 255); vault_m = (158, 100, 255); vault_d = (74, 40, 150)

    # ---- 平台（八边形白灰天文台基座）----
    a.box(0.16, 1.84, 0.16, 1.84, 0, 10, "#8b98a5", top="#a2afbc", sw=sh("#9aa7b4", 0.86), se=sh("#9aa7b4", 0.62), outline=C_FRAME)
    cx8, cy8 = 1.0, 1.0
    oct_w = [(cx8 + 0.62 * math.cos(math.radians(22.5 + 45 * i)), cy8 + 0.62 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    oct_top = [a.iso(px_, py_, 10.5) for px_, py_ in oct_w]
    oct_bot = [a.iso(px_, py_, 0.0) for px_, py_ in oct_w]
    cs = a.iso(cx8, cy8, 10)
    for i in range(8):
        j = (i + 1) % 8
        mx = (oct_top[i][0] + oct_top[j][0]) / 2; my = (oct_top[i][1] + oct_top[j][1]) / 2
        if my <= cs[1]:
            continue
        a.poly([oct_top[i], oct_top[j], oct_bot[j], oct_bot[i]], rgba(sh("#c2ccd6", 0.88 if mx < cs[0] else 0.62)), outline=C_FRAME, ow=0.9)
    a.poly(oct_top, rgba("#b6c2cd"), outline=C_FRAME, ow=1.0)
    # 台座环形灯带
    for i in range(8):
        j = (i + 1) % 8
        if 1 <= i <= 5:
            c_ = mix(P["m"], (60, 70, 80), 0.35 if not dmg else 0.8)
            a.line([(oct_top[i][0] * 0.94 + cs[0] * 0.06, oct_top[i][1] * 0.94 + cs[1] * 0.06),
                    (oct_top[j][0] * 0.94 + cs[0] * 0.06, oct_top[j][1] * 0.94 + cs[1] * 0.06)], c_, w=1.6, a=230)

    # ---- 侧边实验舱（两座白灰小楼）----
    a.box(1.44, 1.78, 1.46, 1.78, 10, 34, "#c7d1da", top="#dbe2e8", sw=sh("#d4dce3", 0.84), se=sh("#d4dce3", 0.60), outline=C_FRAME)
    a.face_cy(1.47, 1.75, 1.78, 22, 28, (22, 34, 46))
    a.face_cy(1.47, 1.75, 1.78, 22, 28, (0, 0, 0, 0))
    for k in range(3):
        a.line([a.iso(1.49 + k * 0.09, 1.78, 23), a.iso(1.49 + k * 0.09 + 0.05, 1.78, 23)], mix(vault_m, (20, 30, 44), 0.35 if not dmg else 0.85), w=2.6, a=245, cap=False)
    a.box(0.24, 0.54, 0.22, 0.50, 10, 30, "#bcc7d1", top="#d2dae1", sw=sh("#ccd5dc", 0.84), se=sh("#ccd5dc", 0.60), outline=C_FRAME)

    # ---- 中央观测鼓座（白色圆鼓 + 环形玻璃带）----
    a.cyl(1.0, 1.0, 52, 10, 20, "#b9c4ce", top="#ccd5dd", hi=0.28, n=22)
    a.cyl(1.0, 1.0, 44, 20, 42, "#d5dde4", top="#e4e9ee", hi=0.28, n=20)
    # 环形观测玻璃带（圆柱侧壁条带，而非顶面圆盘）
    _cyl_band(a, 1.0, 1.0, 44.0, 25.5, 36.5, "#173042" if not dmg else "#12222e", lo=0.62, hi_sh=1.22, hi=0.30, n=22)
    gx, gy = a.iso(1.0, 1.0, 31.0)
    for k in range(22):
        th = math.radians(180.0 * k / 21.0 + 4.0 * 0)
        th = math.radians(4 + 172.0 * k / 21.0)
        if math.sin(th) < 0.05:
            continue
        px_ = gx + 44.0 * math.cos(th); py_ = gy + 22.0 * math.sin(th)
        lit = (not dmg) and ((k % 3 != 1) or pulse > 0.8)
        c_ = mix(P["m"], (22, 44, 60), 0.30 if lit else 0.86) if not dmg else (26, 40, 52)
        a.line([(px_, py_ - 4.2), (px_, py_ + 4.2)], c_, w=1.7, a=238, cap=False)
    # 鼓座上的设备（散热格栅）
    for k in range(5):
        th = math.radians(20 + 32 * k)
        px_ = a.iso(1.0, 1.0, 25)[0] + 43.5 * math.cos(th); py_ = a.iso(1.0, 1.0, 25)[1] + 21.8 * math.sin(th)
        a.line([(px_ - 2, py_ + 2), (px_ + 2, py_ + 2)], "#6f7c89", w=1.4, a=220)

    # ---- 顶部 / 底部白色支撑环（托住悬浮球）----
    SX, SY = a.iso(1.0, 1.0, 92)
    # 下方三叉支架（鼓座顶 → 球下方）
    for k, ang in enumerate((-140, -32, 85)):
        p0 = a.iso(1.0 + 0.30 * math.cos(math.radians(ang)), 1.0 + 0.30 * math.sin(math.radians(ang)), 42)
        p1 = (SX + 16 * math.cos(math.radians(ang)), SY + 20 + 8 * math.sin(math.radians(ang)))
        if ang == 85:
            continue
        a.line([p0, p1], "#5a6672", w=5.2); a.line([p0, p1], "#c3ced8", w=2.6)

    # ---- 后方支柱（2 根，形成 "粒子对撞机" 门架）----
    for (px0, py0) in [(0.32, 0.30), (1.68, 0.30)]:
        a.box(px0, px0 + 0.10, py0, py0 + 0.10, 10, 124, "#c9d3dc", top="#dfe5ea", sw=sh("#d6dee4", 0.84), se=sh("#d6dee4", 0.60), outline=C_FRAME)
        # 柱身青色灯槽
        a.line([a.iso(px0 + 0.05, py0 + 0.10, 20), a.iso(px0 + 0.05, py0 + 0.10, 118)], mix(P["m"], (60, 70, 80), 0.30 if not dmg else 0.85), w=1.5, a=235, cap=False)
    # 顶部横梁
    a.box(0.30, 1.80, 0.30, 0.40, 124, 134, "#c2ccd6", top="#dbe2e8", sw=sh("#cfd8df", 0.84), se=sh("#cfd8df", 0.60), outline=C_FRAME)
    a.line([a.iso(0.34, 0.40, 128.5), a.iso(1.76, 0.40, 128.5)], mix(P["m"], (60, 70, 80), 0.25 if not dmg else 0.85), w=2.2, a=240, cap=False)
    # 超距天线阵（横梁上的 4 根尖刺 + 横向振子）
    for k, (ax_, hgt) in enumerate([(0.46, 20), (0.62, 14), (1.36, 14), (1.52, 20)]):
        b0 = a.iso(ax_, 0.35, 134); tp = (b0[0], b0[1] - hgt)
        a.line([b0, tp], "#55616d", w=1.8); a.line([b0, tp], "#cdd7e0", w=0.9)
        a.dot(tp[0], tp[1], 1.6, P["m"] if not dmg else (90, 90, 96))
        for j in range(2):
            yy = tp[1] + 4 + j * 5
            a.line([(tp[0] - 3.5 + j, yy), (tp[0] + 3.5 - j, yy)], "#b9c5d1", w=1.0)
    # 卫星链路锅（横梁右侧，朝右上）
    qx, qy = a.iso(1.62, 0.50, 138)
    a.line([a.iso(1.62, 0.42, 134), (qx + 2, qy + 10)], "#4b5763", w=3.4)
    draw_dish(a, qx + 2, qy, 15.5, 10.5, -52, P["m"] if not dmg else (96, 96, 102), outer="#4a5560", inner="#5e6b77", rim_w=1.5,
              rim_a=230 if not dmg else 120, glow=0.25 if not dmg else 0.0)
    # 左侧小盘（量子链路发射环）
    a.ell(*a.iso(0.44, 0.40, 140), 6.5, 3.2, None, outline=rgba(P["m"] if not dmg else (96, 96, 102), 235), ow=1.6)

    # ---- 透镜环：水平环（前后两半）+ 两道倾斜纵环 ----
    ring_c = "#aeb9c5" if not dmg else "#7c8691"
    ring_c2 = "#8e9aa7" if not dmg else "#6c7681"
    # 水平环 后弧
    _hring(a, SX, SY, 40.0, 5.0, ring_c, True)
    # 倾斜环 A（后）
    _tring(a, (SX, SY), 43.0, 14.0, 38.0 + spin, 4.6, ring_c2, front=False)
    _tring(a, (SX, SY), 43.0, 14.0, -38.0 - spin * 0.8, 4.6, ring_c2, front=False)

    # ---- 悬浮量子纠缠球 ----
    pl_ = (0.55 + 0.45 * pulse) if not dmg else 0.12 + 0.08 * flick
    a.sphere(SX, SY, 23.0, "#b9c0e8", lit=1.34, dark=0.42)
    plasma_disc(a, SX - 1.0, SY - 1.5, 15.5, 15.0, min(1.15, pl_), col_hi=vault_hi, col_m=vault_m, col_d=vault_d, col_core=(250, 244, 255), glow_r=58.0, strength=0.62)
    a.ell(SX - 9.5, SY - 12.0, 3.6, 1.9, (255, 255, 255), a=150)
    if dmg:
        a.line([(SX - 8, SY - 6), (SX - 2, SY + 2), (SX - 6, SY + 9)], (20, 20, 28), w=1.4, a=230)
        a.line([(SX + 6, SY - 9), (SX + 2, SY - 2), (SX + 9, SY + 5)], (20, 20, 28), w=1.4, a=230)

    # ---- 环间电弧（蓝紫）----
    if not dmg:
        for k in range(2 if seq in (None, "idle") else 3):
            th0 = 2 * math.pi * ((t * (1 + k * 0.37) + k * 0.41) % 1.0)
            p0 = (SX + 30 * math.cos(th0), SY + 15 * math.sin(th0) + 4)
            th1 = th0 + 0.9
            p1 = (SX + 14 * math.cos(th1), SY + 13 * math.sin(th1))
            a.arc(p0, p1, col=(196, 170, 255), amp=4.5, jag=4, w=1.1, seed=300 + k * 7 + int(t * 8), a=int(120 + 130 * arc_p), glow=0.34 * arc_p, glow_r=14)
        if arc_p > 0.8:
            a.arc((SX - 36, SY - 6), (SX - 12, SY - 12), col=(196, 170, 255), amp=4, jag=4, w=1.1, seed=351 + int(t * 8), a=225, glow=0.4, glow_r=14)
            a.arc((SX + 34, SY + 8), (SX + 10, SY + 12), col=(196, 170, 255), amp=4, jag=4, w=1.1, seed=352 + int(t * 8), a=225, glow=0.4, glow_r=14)

    # ---- 前弧 / 前纵环 + 灯珠 ----
    _hring(a, SX, SY, 40.0, 5.0, ring_c, False, lights=6, light_col=P["m"] if not dmg else (98, 92, 100), glow=7.0 if not dmg else 0.0)
    _tring(a, (SX, SY), 43.0, 14.0, 38.0 + spin, 4.6, ring_c2, front=True)
    _tring(a, (SX, SY), 43.0, 14.0, -38.0 - spin * 0.8, 4.6, ring_c2, front=True)

    # ---- 前方两根门架立柱（在球下方，别挡球）----
    for (px0, py0) in [(0.32, 1.60), (1.68, 1.60)]:
        a.box(px0, px0 + 0.10, py0, py0 + 0.10, 10, 58, "#c9d3dc", top="#dfe5ea", sw=sh("#d6dee4", 0.84), se=sh("#d6dee4", 0.60), outline=C_FRAME)
        a.line([a.iso(px0 + 0.05, py0 + 0.10, 18), a.iso(px0 + 0.05, py0 + 0.10, 54)], mix(P["m"], (60, 70, 80), 0.30 if not dmg else 0.85), w=1.5, a=235, cap=False)
        a.dot(*a.iso(px0 + 0.05, py0 + 0.05, 58.8), 2.2, P["m"] if not dmg else (92, 92, 98))
        if not dmg:
            a.glow(*a.iso(px0 + 0.05, py0 + 0.05, 58.8), 8, P["m"], 0.32 * pulse)

    # ---- 超距上行光束（action）----
    if beam > 0.03 and not dmg:
        bx_, by_ = a.iso(0.44, 0.40, 140)
        Lb = 30 + 34 * beam
        pts = [(bx_ - 8, by_), (bx_ + 8, by_), (bx_ + 3.0 + 1.5 * beam, by_ - Lb), (bx_ - 3.0 - 1.5 * beam, by_ - Lb)]
        a.poly(pts, rgba(vault_hi, int(120 + 90 * beam)))
        a.line([(bx_, by_), (bx_, by_ - Lb)], (255, 255, 255), w=1.8, a=235)
        a.glow(bx_, by_ - Lb * 0.5, 22, vault_m, 0.5 * beam)
    elif seq == "active" and not dmg:
        for k in range(2):
            u = (t * 2 + k * 0.5) % 1.0
            rr = 12 + 32 * u
            a.arc_line(SX, SY, rr, rr * 0.5, 0, 360, vault_m, w=1.8 - 1.0 * u, a=int(150 * (1 - u)))

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, *a.iso(0.60, 1.0, 46), 9, seed=13, smoke_n=4 if seq != "dmg" else 3, smoke_col=(62, 64, 72))
        a.smoke(SX - 10, SY - 26, 8, n=4, seed=14, a=118, col=(60, 62, 70))
        sparks(a, SX + 22, SY - 4, 12, seed=88, n=4)
        if seq == "dmg" and (t % 0.5) < 0.28:
            a.arc((SX - 30, SY - 8), (SX - 12, SY - 14), col=(200, 180, 255), amp=6, jag=4, w=1.3, seed=771 + int(t * 9), a=240, glow=0.5, glow_r=14)
            sparks(a, SX - 26, SY - 6, 10, seed=89, n=3)


def _cyl_band(a, cx, cy, r, z0, z1, col, lo=0.55, hi_sh=1.15, hi=0.30, n=20):
    """圆柱侧壁的环带（在 z0..z1 之间的一圈"玻璃/面板带"）。"""
    x, yb = a.iso(cx, cy, z0); _, yt = a.iso(cx, cy, z1)
    ry = r * 0.5
    for i in range(n):
        t0 = i / float(n); t1 = (i + 1) / float(n); tm = 0.5 * (t0 + t1)
        x0 = -r + 2 * r * t0; x1 = -r + 2 * r * t1
        h0 = ry * math.sqrt(max(0.0, 1.0 - (2 * t0 - 1) ** 2)); h1 = ry * math.sqrt(max(0.0, 1.0 - (2 * t1 - 1) ** 2))
        f = lo + (hi_sh - lo) * math.exp(-((tm - hi) / 0.30) ** 2)
        a.poly([(x + x0, yt - h0), (x + x1, yt - h1), (x + x1, yb + h1), (x + x0, yb + h0)], rgba(sh(col, f)))


def _hring(a, sx, sy, r, w, col, back, lights=0, light_col=None, glow=0.0):
    """水平环（以屏幕球心为中心，iso 平面）。"""
    ry = r * 0.5
    s0, s1 = (180, 360) if back else (0, 180)
    seg = 26
    for i in range(seg):
        t0 = math.radians(s0 + (s1 - s0) * i / seg); t1 = math.radians(s0 + (s1 - s0) * (i + 1) / seg)
        tm = 0.5 * (t0 + t1)
        f = 0.64 if back else 0.92 + 0.22 * math.sin(tm)
        c_ = sh(col, f)
        pts = [(sx + r * math.cos(t0), sy + ry * math.sin(t0)), (sx + r * math.cos(t1), sy + ry * math.sin(t1)),
               (sx + (r + w) * math.cos(t1), sy + (ry + w * 0.5) * math.sin(t1)), (sx + (r + w) * math.cos(t0), sy + (ry + w * 0.5) * math.sin(t0))]
        a.poly(pts, rgba(c_))
    if not back:
        hl = [(sx + (r + w * 0.3) * math.cos(math.radians(s0 + (s1 - s0) * i / seg)), sy + (ry + w * 0.15) * math.sin(math.radians(s0 + (s1 - s0) * i / seg))) for i in range(seg + 1)]
        a.line(hl, sh(col, 1.42), w=1.0, a=200)
        for k in range(lights):
            th = math.radians(12 + (156.0) * k / max(1, lights - 1))
            px_ = sx + (r + w * 0.45) * math.cos(th); py_ = sy + (ry + w * 0.22) * math.sin(th)
            c2 = light_col or (0, 229, 255)
            a.dot(px_, py_, 1.7, c2)
            if glow:
                a.glow(px_, py_, glow, c2, 0.36)


def _tring(a, c, rx, ry, ang_deg, w, col, front=None, seg=40):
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
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        Ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / Ln * (w * 0.5), dx / Ln * (w * 0.5)
        f = (0.80 + 0.34 * (0.5 + 0.5 * math.sin(th0))) if is_front else 0.60
        c_ = sh(col, f)
        a.poly([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], rgba(c_))


# ===========================================================================
# 10) 纳米修复仓 repair_dome —— 1×1
# ===========================================================================
def _dome(a, x, yb, r, h, col, lit=1.30, dark=0.55, steps=16, alpha_fn=None, a_=255):
    """屏幕坐标圆顶（y=yb 为底心，r 半径，h 高）。自顶向下叠椭圆。"""
    for i in range(steps):
        t0 = i / float(steps); t1 = (i + 1) / float(steps)
        tm = (t0 + t1) / 2.0
        zz = h * (1.0 - tm)                  # 高度
        rr = r * math.sqrt(max(0.0, 1.0 - (1.0 - tm) ** 2)) if tm > 0 else 0.0
        if rr <= 0.1:
            continue
        yy = yb - zz
        f = dark + (lit - dark) * (0.35 + 0.65 * tm) * (0.86 + 0.18 * math.sin(math.pi * tm))
        c_ = sh(col, f)
        aa = a_ if alpha_fn is None else int(alpha_fn(tm))
        # 每条带的完整椭圆，用下半圆裁掉？直接画椭圆（上层先画，下层覆盖）→ 自下而上画更自然
    for i in range(steps, -1, -1):
        tm = (i + 0.5) / float(steps + 1)
        # tm 0=顶 1=底
        zz = h * (1.0 - tm)
        rr = r * math.sqrt(max(0.0, 1.0 - (1.0 - tm) ** 2))
        if rr <= 0.1:
            continue
        yy = yb - zz
        f = dark + (lit - dark) * (0.35 + 0.65 * tm) * (0.86 + 0.18 * math.sin(math.pi * tm))
        c_ = sh(col, f)
        aa = a_ if alpha_fn is None else int(alpha_fn(tm))
        a.ell(x, yy, rr, rr * 0.52, c_, a=aa)


@reg("repair_dome")
def b_repair_dome(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    breath = 0.55; scan_z = 0.5; alarm = 0.0; launch = 0.0
    if seq == "idle":
        breath = beat(t, 0.62, 1.0, sharp=1.2); scan_z = 0.5 + 0.32 * math.sin(2 * math.pi * t)
    elif seq == "active":
        breath = beat(t, 0.70, 1.15, sharp=1.0); scan_z = 0.5 + 0.40 * math.sin(2 * math.pi * t * 2.0)
    elif seq == "action":
        breath = 0.75 + 0.45 * math.sin(2 * math.pi * t * 2.0) ** 2; scan_z = 0.2 + 0.7 * t
        alarm = one(t, 0.04, 0.22, 0.70, 0.98); launch = one(t, 0.18, 0.55, 0.80, 1.0)
        if t > 0.25 and t < 0.8:
            alarm = 1.0
    G_HI = (180, 255, 210); G_M = (70, 230, 140); G_D = (22, 110, 70)

    # ---- 白色圆形底座 ----
    a.cyl(0.5, 0.52, 46, 0, 9, "#d2dae1", top="#e4e9ee", hi=0.30, n=20, lo=0.58, hi_sh=1.14)
    bx_, by_ = a.iso(0.5, 0.52, 9.2)
    # 底座绿色环灯
    for k in range(9):
        th = math.radians(14 + 19 * k)
        px_ = bx_ + 42 * math.cos(th); py_ = by_ + 21 * math.sin(th)
        c_ = G_M if not dmg else mix(G_M, (70, 76, 80), 0.75)
        a.dot(px_, py_, 1.25, c_, a=235)
        if not dmg and k in (2, 4, 6):
            a.glow(px_, py_, 6, G_M, 0.26)
    # 侧舱口（无人机出入）
    hx_, hy_ = a.iso(0.86, 0.74, 4.5)
    a.ell(hx_, hy_, 7.5, 5.2, (24, 34, 34), outline=rgba(G_M if not dmg else (80, 86, 88), 230), ow=1.3)

    # ---- 穹顶内纳米修复液（半透明绿色）----
    dcx, dcy = a.iso(0.5, 0.52, 9.5)
    R_D, H_D = 31.0, 27.0
    if not dmg:
        # v3.1（审美 R1 P1-3）：内液加深提对比（深青 → 亮青梯度、更高不透明度），让穹顶读成「有液体的修复槽」而非白盘
        _dome(a, dcx, dcy, R_D * 0.92, H_D * 0.94, G_M, lit=1.02, dark=0.26, steps=14, a_=int(190 + 52 * breath))
        # 内部气泡 / 纳米粒子
        rnd = Rnd(31)
        for k in range(7):
            u = (rnd.f() + t * 0.35 * (1 if seq in ("idle", "active", "action") else 0)) % 1.0 if seq else rnd.f()
            px_ = dcx + rnd.r(-0.62, 0.62) * R_D
            py_ = dcy - H_D * (0.15 + 0.72 * u)
            a.dot(px_, py_, rnd.r(1.0, 2.0) * (0.7 + 0.5 * breath), G_HI, a=int(120 + 110 * breath))
        a.glow(dcx, dcy - H_D * 0.45, 40, G_M, 0.34 * breath)
    else:
        _dome(a, dcx, dcy, R_D * 0.92, H_D * 0.94, (52, 70, 66), lit=0.95, dark=0.35, steps=14, a_=210)
        # 裂纹
        a.line([(dcx - 6, dcy - H_D * 0.9), (dcx - 1, dcy - H_D * 0.6), (dcx - 9, dcy - H_D * 0.34), (dcx - 2, dcy - H_D * 0.1)], (18, 26, 26), w=1.5, a=235)
        a.line([(dcx + 4, dcy - H_D * 0.84), (dcx + 2, dcy - H_D * 0.5), (dcx + 12, dcy - H_D * 0.30)], (18, 26, 26), w=1.3, a=225)

    # ---- 半透明穹顶外壳（白蓝 + 高光 + 格栅）----
    _dome(a, dcx, dcy, R_D, H_D, (196, 220, 236), lit=1.22, dark=0.50, steps=16, a_=int(16 + (8 * breath if not dmg else 0)))
    # 穹顶轮廓描边（经线弧）
    for k in (-0.62, 0.0, 0.62):
        p0 = (dcx + k * R_D * 0.98, dcy)
        p1 = (dcx + k * R_D * 0.55, dcy - H_D * 0.86)
        p2 = (dcx + k * R_D * 0.22, dcy - H_D * 0.985)
        a.line([p0, p1, p2], (238, 246, 252), w=1.2, a=135)
    a.arc_line(dcx, dcy, R_D, H_D, 180, 360, (240, 248, 252), w=1.5, a=190)
    a.ell(dcx - R_D * 0.42, dcy - H_D * 0.62, R_D * 0.20, H_D * 0.085, (255, 255, 255), a=130)
    # 扫描光带（穹顶呼吸 + 绿光扫描线）
    if not dmg:
        sz = H_D * (0.10 + 0.78 * scan_z)
        rr = R_D * math.sqrt(max(0.05, 1.0 - (1.0 - (1.0 - sz / H_D)) ** 2)) * 0.98
        yy = dcy - sz
        a.arc_line(dcx, yy, rr, rr * 0.52, 0, 180, G_HI, w=2.2, a=int(150 + 95 * breath))
        a.arc_line(dcx, yy + 1.6, rr * 0.96, rr * 0.5, 10, 170, G_M, w=1.4, a=int(120 + 80 * breath))

    # ---- 多节维修臂（3 条：左 / 右 / 前）----
    arms = [((0.16, 0.70), 1, 30, 12), ((0.86, 0.42), -1, 30, 12), ((0.70, 0.88), -1, 22, 10)]
    for k, ((axw, ayw), sgn, L1, L2) in enumerate(arms):
        if dmg and k == 1:
            s0 = a.iso(axw, ayw, 6)
            a.line([s0, (s0[0] - 8, s0[1] - 6)], "#7a8794", w=4.6)
            sparks(a, s0[0] - 9, s0[1] - 7, 5, seed=41, n=3)
            continue
        wig = math.sin(2 * math.pi * t + k * 1.7) * (3.0 if seq in ("idle", "active", "action") else 0.0)
        s0 = a.iso(axw, ayw, 6)
        el = (s0[0] + sgn * L1 * 0.62, s0[1] - L1 * 0.95)
        wr = (el[0] - sgn * (L2 * 0.55), el[1] - L2 * 0.72 + wig * 0.4)
        a.line([s0, el], "#56616e", w=6.4); a.line([s0, el], "#eef3f6", w=2.8)
        a.line([el, wr], "#56616e", w=5.2); a.line([el, wr], "#e2e9ee", w=2.2)
        for p_ in (s0, el, wr):
            a.dot(p_[0], p_[1], 3.4, "#38424d"); a.dot(p_[0], p_[1], 1.6, "#f4f8fb")
        if not dmg:
            a.dot(wr[0], wr[1], 2.2, G_HI); a.glow(wr[0], wr[1], 8, G_M, 0.45 * breath)

    # ---- 顶部修复信号发射器 + 信标 ----
    top_y = dcy - H_D
    a.line([(dcx, top_y + 2), (dcx, top_y - 12)], "#6c7884", w=2.4)
    a.line([(dcx - 4, top_y - 7), (dcx + 4, top_y - 7)], "#8e9aa7", w=1.4)
    bcx, bcy = dcx, top_y - 15
    if not dmg:
        bl = 0.42 + 0.30 * beat(t, 0, 1) + 0.5 * alarm
        a.dot(bcx, bcy, 3.0, mix(G_HI, G_M, 0.4)); a.dot(bcx, bcy, 1.3, (255, 255, 255), a=235)
        a.glow(bcx, bcy, 10 + 8 * alarm, G_M, min(0.7, bl))
        if alarm > 0.05:
            # 明显定位信标：竖直光柱 + 向外扩散环
            for k in range(3):
                u = (t * 2.4 + k * 0.33) % 1.0
                rr = 6 + 34 * u
                a.arc_line(bcx, bcy, rr, rr * 0.55, 0, 360, G_HI, w=2.0 - 1.0 * u, a=int((220 - 30 * k) * (1 - u) * alarm + 20))
            a.line([(bcx, bcy), (bcx, bcy - 26 * alarm)], G_HI, w=2.6, a=int(170 * alarm))
            a.glow(bcx, bcy - 10 * alarm, 16, G_HI, 0.45 * alarm)
    else:
        a.dot(bcx, bcy, 2.6, (120, 70, 50) if flick < 0.5 else (255, 130, 60))
        a.glow(bcx, bcy, 8, (255, 120, 50), 0.2 * flick)

    # ---- 维修无人机（active 环绕 / action 发射）----
    def mini_drone(x, y, s=1.0, col=G_HI):
        a.ell(x, y, 4.5 * s, 2.0 * s, "#dbe6ec")
        a.dot(x - 4.5 * s, y - 0.5, 1.5 * s, "#94a2ae"); a.dot(x + 4.5 * s, y - 0.5, 1.5 * s, "#94a2ae")
        a.dot(x, y + 1.4 * s, 1.1 * s, col)
        a.glow(x, y + 1.5 * s, 7 * s, G_M, 0.4)

    if not dmg:
        if seq == "active":
            for k in range(2):
                th = 2 * math.pi * (t + k * 0.5)
                dx_ = dcx + 40 * math.cos(th); dy_ = dcy - 16 - 12 * math.sin(th * 1.0) - 8
                if math.sin(th * 2) >= -0.4:
                    mini_drone(dx_, dy_, 0.9)
        elif seq == "action" and launch > 0.02:
            # 从右侧舱口发射 2 架
            for k in range(2):
                p = max(0.0, min(1.0, (t - 0.18 - k * 0.12) / 0.62))
                if p <= 0.0:
                    continue
                dx_ = hx_ + 8 + p * 34 + k * 6
                dy_ = hy_ - 4 - p * 30 - k * 12 + 6 * math.sin(p * 6 + k)
                mini_drone(dx_, dy_, 0.85 + 0.25 * (1 - p), col=G_HI)
                a.line([(hx_, hy_), (dx_, dy_)], G_M, w=1.2, a=int(160 * (1 - p) + 20))

    # ---- 受损 ----
    if dmg:
        dmg_hole(a, dcx + 14, dcy - 8, 9, seed=17, smoke_n=4 if seq != "dmg" else 3, smoke_col=(62, 68, 66))
        sparks(a, dcx + 10, dcy - H_D * 0.6, 9, seed=66, n=3 if seq != "dmg" else 5)


# ===========================================================================
# 11) 电磁干扰仪 emp_tower —— 1×1
# ===========================================================================
@reg("emp_tower")
def b_emp_tower(a, st):
    P = lp(st); seq = st.seq; t = st.t
    dmg = st.dmg > 0
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    core = beat(t, 0.55, 1.0) if seq in ("idle", None) else (beat(t, 0.7, 1.15) if seq == "active" else 0.7)
    burst = 0.0; wave = 0.0; mirage = 0.0; charge = 0.0
    if seq == "action":
        charge = one(t, 0.0, 0.34, 0.36, 0.5)
        burst = one(t, 0.30, 0.44, 0.70, 0.98)
        wave = one(t, 0.30, 0.55, 0.80, 1.0)
        mirage = one(t, 0.52, 0.64, 0.86, 1.0)
    E_M = (110, 170, 255); E_HI = (205, 235, 255); E_D = (40, 84, 190); V_HI = (225, 200, 255)

    # ---- 基座 ----
    a.box(0.18, 0.82, 0.18, 0.82, 0, 11, "#5e6a77", top="#77838f", sw=sh("#6b7885", 0.88), se=sh("#6b7885", 0.62), outline=C_FRAME)
    for k in range(4):
        a.line([a.iso(0.24 + k * 0.10, 0.82, 3.5), a.iso(0.28 + k * 0.10, 0.82, 8.2)], (30, 38, 46), w=1.4, a=220, cap=False)
    # 全息投影柱 ×3（基座三只角）
    for k, (wx, wy, hh) in enumerate([(0.22, 0.76, 29), (0.78, 0.76, 29), (0.78, 0.22, 25)]):
        if dmg and k == 1:
            continue
        a.cyl(wx, wy, 4.2, 11, 11 + hh, "#4c5865", top="#6f7c89", hi=0.3, n=8)
        px_, py_ = a.iso(wx, wy, 11 + hh + 1)
        lit = (seq in ("idle", "active", "action")) or not dmg
        a.dot(px_, py_, 2.2, mix(V_HI, (90, 96, 104), 0.0 if (lit and not dmg) else 0.8))
        if not dmg:
            a.glow(px_, py_, 8, V_HI, 0.30 + 0.2 * core)

    # ---- 塔身（下粗上细）----
    a.cyl(0.5, 0.5, 11.5, 11, 36, "#65727f", top="#7f8c99", hi=0.30, n=14)
    a.cyl(0.5, 0.5, 8.2, 36, 60, "#727f8c", top="#8d9aa7", hi=0.30, n=12)
    # 塔身警示纹 &
    for k in range(3):
        px_, py_ = a.iso(0.5, 0.5, 16 + k * 6.5)
        a.arc_line(px_, py_, 11.5, 5.75, 8, 172, (26, 32, 40), w=1.1, a=225)

    # ---- EMP 环形线圈 ×3（后弧）----
    coils = [(28.0, 29.0, 4.6), (22.5, 44.0, 4.2), (17.0, 56.0, 3.8)]
    coil_c = "#8e9ba8" if not dmg else "#69737d"
    for (rr, zz, ww) in coils:
        _coil(a, rr, zz, ww, coil_c, back=True)
    # ---- 中央旋转干扰核心（悬浮于塔顶上方）----
    CX, CY = a.iso(0.5, 0.5, 72)
    pl_target = (0.45 + 0.5 * core) if not dmg else 0.10 * flick
    # 核心后方：旋转的陀螺环（倾斜）
    sp = 0.0
    if seq == "idle":
        sp = 40.0 * t
    elif seq == "active":
        sp = 120.0 * t
    elif seq == "action":
        sp = 180.0 * t
    a.sphere(CX, CY, 11.5, "#b9a8ee" if not dmg else "#5a5f6e", lit=1.32, dark=0.40)
    plasma_disc(a, CX - 0.5, CY - 0.8, 7.4, 7.2, min(1.1, pl_target + burst * 0.5), col_hi=V_HI, col_m=(150, 120, 250), col_d=(52, 40, 140), col_core=(250, 246, 255), glow_r=30, strength=0.5)
    # 陀螺环（两道，旋转）
    for k, (ang0, rx_, ry_) in enumerate([(sp, 17.0, 6.5), (-sp * 0.7 + 60, 15.0, 5.5)]):
        pts = L.ell_pts(CX, CY, rx_, ry_, ang0, n=26)
        a.line(pts + [pts[0]], "#c9d3de" if k == 0 else "#9fb0c2", w=1.8 if k == 0 else 1.4, a=235, cap=False)
    if not dmg:
        a.glow(CX, CY, 22, (170, 140, 255), 0.34 + 0.30 * core)

    # ---- 线圈前弧 + 灯珠 ----
    for k, (rr, zz, ww) in enumerate(coils):
        _coil(a, rr, zz, ww, coil_c, back=False, light_col=P["m"] if not dmg else (96, 92, 96), n_l=5 + k, glow=5.5 if not dmg else 0.0)
    # 塔顶尖刺天线
    a.line([a.iso(0.5, 0.5, 60), a.iso(0.5, 0.5, 80)], "#55616d", w=2.4)
    a.dot(*a.iso(0.5, 0.5, 80.5), 1.6, P["m"] if not dmg else (96, 96, 102))

    # ---- 被动模式：周围空气轻微扭曲（低 alpha 波纹）----
    if not dmg and seq in (None, "idle", "active"):
        for k in range(2):
            u = ((t * (1 + (seq == "active"))) + k * 0.5) % 1.0
            rr = 22 + 22 * u
            a.arc_line(CX, CY + 34, rr, rr * 0.5, 200, 340, (150, 190, 255), w=1.3, a=int(70 * (1 - u)) if seq == "idle" else int(120 * (1 - u)))
    # ---- 受损：断裂线/烟/电弧乱窜 ----
    if dmg:
        a.smoke(CX - 2, CY - 8, 7, n=4 if seq != "dmg" else 3, seed=27, a=125, col=(62, 66, 74))
        if seq == "dmg" and (t % 0.5) < 0.3:
            a.arc((CX - 20, CY + 10), (CX + 16, CY - 12), col=(180, 220, 255), amp=8, jag=5, w=1.3, seed=501 + int(t * 9), a=240, glow=0.5, glow_r=18)
        dmg_hole(a, *a.iso(0.5, 0.5, 26), 8, seed=19, smoke_n=0, ember=True)

    # ---- 主动 EMP：线圈电弧 + 范围波纹 ----
    if not dmg and (seq == "active" or burst > 0.05 or charge > 0.05):
        inten = max(burst, charge * 0.65, 0.55 if seq == "active" else 0.0)
        for k in range(3 if inten > 0.5 else 2):
            th0 = 2 * math.pi * ((t * 1.7 + k * 0.37) % 1.0)
            rr = coils[k % 3][0]; zz = coils[k % 3][1]
            c0 = a.iso(0.5, 0.5, zz)
            p0 = (c0[0] + rr * math.cos(th0), c0[1] + rr * 0.5 * math.sin(th0))
            p1 = (CX + (9 + 3 * k) * math.cos(th0 + 2.2), CY + 9 * math.sin(th0 + 2.2))
            a.arc(p0, p1, col=E_HI, amp=6, jag=5, w=1.25, seed=600 + k * 13 + int(t * 10), a=int(130 + 120 * inten), glow=0.45 * inten, glow_r=15)
        if wave > 0.02:
            for k in range(3):
                u = (t * 1.9 + k * 0.33) % 1.0
                gx_, gy_ = a.iso(0.5, 0.5, 3)
                rr = 10 + 46 * u
                a.arc_line(gx_, gy_, rr, rr * 0.5, 0, 360, E_HI, w=2.6 - 1.6 * u, a=int(235 * (1 - u) * wave + 30))
                a.arc_line(gx_, gy_, rr * 1.03, rr * 0.515, 0, 360, P["m"], w=1.2, a=int(160 * (1 - u) * wave))
    # ---- 海市蜃楼：半透明假建筑投影（action 后段）----
    if mirage > 0.04 and not dmg:
        fx_, fy_ = CX + 26, CY + 12
        fl = (0.55 + 0.45 * math.sin(t * 60.0)) * mirage
        hcx = fx_; hby = fy_ + 22
        # 假建筑：一座小塔轮廓（全息蓝）
        body = [(hcx - 9, hby), (hcx + 9, hby), (hcx + 9, hby - 14), (hcx - 9, hby - 14)]
        a.poly(body, rgba(E_M, int(70 * fl)), outline=rgba(V_HI, int(190 * fl)), ow=1.1)
        top = [(hcx - 5, hby - 14), (hcx + 5, hby - 14), (hcx + 3, hby - 30), (hcx - 3, hby - 30)]
        a.poly(top, rgba(E_M, int(70 * fl)), outline=rgba(V_HI, int(190 * fl)), ow=1.1)
        a.line([(hcx, hby - 30), (hcx, hby - 40)], V_HI, w=1.3, a=int(200 * fl))
        for j in range(4):
            yy = hby - 2 - j * 5
            a.line([(hcx - 8, yy), (hcx + 8, yy)], V_HI, w=0.8, a=int(120 * fl))
        a.glow(hcx, hby - 14, 22, (140, 170, 255), 0.32 * fl)
        if fl < 0.5:
            a.line([(hcx - 12, hby - 20), (hcx + 12, hby - 8)], (255, 255, 255), w=1.0, a=160)


def _coil(a, r, z, w, col, back, light_col=None, n_l=4, glow=0.0):
    x, y = a.iso(0.5, 0.5, z)
    ry = r * 0.5
    s0, s1 = (180, 360) if back else (0, 180)
    seg = 26
    for i in range(seg):
        t0 = math.radians(s0 + (s1 - s0) * i / seg); t1 = math.radians(s0 + (s1 - s0) * (i + 1) / seg)
        tm = 0.5 * (t0 + t1)
        f = 0.64 if back else 0.92 + 0.24 * math.sin(tm)
        c_ = sh(col, f)
        a.poly([(x + r * math.cos(t0), y + ry * math.sin(t0)), (x + r * math.cos(t1), y + ry * math.sin(t1)),
                (x + (r + w) * math.cos(t1), y + (ry + w * 0.5) * math.sin(t1)), (x + (r + w) * math.cos(t0), y + (ry + w * 0.5) * math.sin(t0))], rgba(c_))
    if not back:
        hl = [(x + (r + w * 0.3) * math.cos(math.radians(s0 + (s1 - s0) * i / seg)), y + (ry + w * 0.15) * math.sin(math.radians(s0 + (s1 - s0) * i / seg))) for i in range(seg + 1)]
        a.line(hl, sh(col, 1.45), w=1.0, a=195)
        a.arc_line(x, y, r + w, ry + w * 0.5, s0, s1, sh(col, 0.42), w=1.0, a=215)
        if light_col is not None:
            for k in range(n_l):
                th = math.radians(12 + 156.0 * k / max(1, n_l - 1))
                px_ = x + (r + w * 0.45) * math.cos(th); py_ = y + (ry + w * 0.22) * math.sin(th)
                a.dot(px_, py_, 1.5, light_col)
                if glow:
                    a.glow(px_, py_, glow, light_col, 0.34)