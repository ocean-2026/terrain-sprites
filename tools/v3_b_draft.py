# -*- coding: utf-8 -*-
"""TACTICAL GRID v3.1 // 5 座初版建筑（新美术方向：统一调色板 + 阵营色预留 + 理论化造型）

做法：复用既有 17 类 builder 的「理论化结构」（六边形平台/磁悬浮垫/球形托卡马克/五瓣共孔径发射口/
双轨电磁炮/分块超导磁体环…），在其上：
  1) 用 TeamMask 叠加 ≥2 处平整阵营色面（底座前缘裙带 + 立面宽横带），占位色 #e6eaec（+light/dark 两档）；
  2) 由 v3_pal.finalize() 在收尾时：finish → 调色板吸附（石墨灰/钢灰/浅合金白 + 青/琥珀/紫）→ 写入阵营占位色。
蓝图（BUILDERS）注册名加前缀 "draft:"，供 gen_v3_draft.py 使用；旧 17 类 builder 原样不动。
"""
import math

from v3_lib import rgba, sh, mix
from v3_art import lp, beat, one, dmg_flicker, dmg_hole, sparks
import v3_pal as PM
from v3_pal import team_face_y, team_face_x, team_cyl_band, team_arc_band
import v3_b_core as BC
import v3_b_defense as BD
import v3_b_tech as BT

DRAFT_BUILDERS = {}


def dreg(name):
    def deco(fn):
        DRAFT_BUILDERS[name] = fn
        return fn
    return deco


# ---------------------------------------------------------------------------
# 1) 机动基地 mobile_base（2×2）—— 模块化六边形远征平台 / 液压折叠臂 / 磁悬浮缓冲支脚 / C2 指挥塔 / 无人机停机坪
# ---------------------------------------------------------------------------
@dreg("mobile_base")
def d_mobile_base(a, st):
    BC.b_mobile_base(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    C0 = (1.0, 1.0); R = 0.90; ZT = 15.0
    cs = a.iso(C0[0], C0[1], ZT)
    # (1) 底座前缘裙带：六边形平台 3 个正面裙边 × 一整条宽带（z 7.4..11.6）
    z_hi, z_lo = 11.6, 7.4
    for i in range(6):
        j = (i + 1) % 6
        ai = math.radians(60 * i + 30); aj = math.radians(60 * j + 30)
        xi, yi = C0[0] + R * math.cos(ai), C0[1] + R * math.sin(ai)
        xj, yj = C0[0] + R * math.cos(aj), C0[1] + R * math.sin(aj)
        p_hi_i, p_hi_j = a.iso(xi, yi, z_hi), a.iso(xj, yj, z_hi)
        if (p_hi_i[1] + p_hi_j[1]) / 2.0 <= cs[1] + 0.5:
            continue
        mx = (p_hi_i[0] + p_hi_j[0]) / 2.0
        shade = 0 if mx < cs[0] else 2          # SW 左前面受光 → base；SE 右前面 → dark
        tm.poly([p_hi_i, p_hi_j, a.iso(xj, yj, z_lo), a.iso(xi, yi, z_lo)], shade)
    # (2) C2 指挥塔下塔立面宽横带（z 21.5..27.2，位于窗带 30..38 下方；SW 面 base / SE 面 dark）
    team_face_y(tm, a, 0.825, 1.175, 1.18, 20.8, 28.0, 0)
    team_face_x(tm, a, 1.18, 0.825, 1.175, 20.8, 28.0, 2)


# ---------------------------------------------------------------------------
# 2) 核聚变电站 fusion_titan（2×2）—— 球形托卡马克（球壳 + 等离子窗 + 环向/极向线圈 + 冷却塔热雾）
# ---------------------------------------------------------------------------
@dreg("fusion_titan")
def d_fusion_titan(a, st):
    BC.b_fusion_titan(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    dmg = st.dmg
    # (1) 基座前缘裙带：方形厚基座（0.12..1.88）z 0..8 的 SW / SE 立面宽带（z 2.3..6.7）
    team_face_y(tm, a, 0.135, 1.865, 1.88, 2.3, 6.7, 0)
    team_face_x(tm, a, 1.88, 0.135, 1.865, 2.3, 6.7, 2)
    # (2) 冷却塔中段环带（三座塔：后左 / 后右 / 右前；dmg≥2 时右前塔已倒塌 → 跳过）
    towers = [(0.40, 0.36, 9.0, 64), (1.64, 0.40, 8.5, 56), (1.66, 1.62, 8.0, 46)]
    for k, (twx, twy, tr, tz1) in enumerate(towers):
        if dmg >= 2 and k == 2:
            continue
        hgt = tz1 - 8.0
        zl = 8.0 + hgt * 0.44
        zh = 8.0 + hgt * 0.60
        team_cyl_band(tm, a, twx, twy, tr, zl, zh, shade=0, r_add=0.5, n=22)
    # (3) 中央反应堆基座环带（r=50 主基座，z 14.4..19.4）
    if not (dmg >= 3):
        team_cyl_band(tm, a, 1.0, 1.02, 50.0, 14.4, 19.4, shade=0, r_add=0.5, n=30)


# ---------------------------------------------------------------------------
# 3) II 型激光武器 laser_tower（1×1）—— 塔台式（用户定稿 draft_v2/laser_tower.png）
#    厚重圆形底座（齿轮回转圈 + 液压支撑脚）→ 较细竖直方形塔柱（竖向散热鳍片 + 青色棱线灯带）
#    → 顶部外挑环形塔台（机场塔台/城楼挑台式）→ 塔台上大型可旋转激光主发射器 + 2 个辅助口
# ---------------------------------------------------------------------------
@dreg("laser_tower")
def d_laser_tower(a, st):
    P = lp(st); seq = st.seq; t = st.t; dmg = st.dmg > 0
    tm = getattr(a, "tm", None)
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    if seq == "idle":
        live = beat(t, 0.55, 1.0)
    elif seq == "active":
        live = beat(t, 0.70, 1.30, sharp=0.7)
    elif seq == "action":
        live = 1.0 + 0.25 * beat(t, 0, 1)
    else:
        live = 0.82
    if dmg:
        live = 0.22 * flick
    FR = (26, 34, 44, 232)
    C = (0.5, 0.5)
    cx0, cy0 = a.iso(0.5, 0.5, 0.0)
    gx, gy = cx0, cy0 + 3.0                      # 地面圆心（屏幕）

    # ---- 0) 液压支撑脚 ×4（斜撑活塞：底座外缘 → 地面脚垫，琥珀警示端头）----
    for k, ang in enumerate((45, 135, 225, 315)):
        th = math.radians(ang)
        ca, sa = math.cos(th), math.sin(th)
        ax_, ay_ = gx + 37.4 * ca, gy + 18.7 * sa - 11.6    # 基座侧壁铰点
        fx_, fy_ = gx + 52.0 * ca, gy + 26.0 * sa - 2.0     # 地面脚垫
        mx_, my_ = (ax_ + fx_) / 2.0, (ay_ + fy_) / 2.0
        a.line([(fx_, fy_), (mx_, my_)], "#3a4550", w=5.0)
        a.line([(mx_, my_), (ax_, ay_)], "#b3bec8", w=2.6)
        a.line([(ax_, ay_), (mx_, my_)], "#8a95a0", w=1.0, a=170)
        a.ell(fx_, fy_ + 1.0, 6.2, 3.2, "#2c3640", outline=(20, 26, 32, 235), ow=0.9)
        a.ell(fx_, fy_ - 0.6, 4.0, 2.0, "#4c5763")
        if not dmg:
            a.dot(fx_ + 3.6 * ca, fy_ + 1.0 + 1.4 * sa, 1.5, PM.AMBER)
        else:
            a.dot(fx_ + 3.6 * ca, fy_ + 1.0 + 1.4 * sa, 1.5, (120, 92, 44))

    # ---- 1) 齿轮回转圈 + 厚重圆形底座 ----
    teeth = 20; r_g = 40.0; r_t = 45.0
    gpts = []
    for k in range(teeth * 2):
        ang = 2 * math.pi * k / (2.0 * teeth)
        rr = r_t if (k % 4) in (0, 1) else r_g
        gpts.append((gx + rr * math.cos(ang), gy + rr * 0.5 * math.sin(ang)))
    a.poly(gpts, rgba("#414c57"), outline=(22, 28, 34, 240), ow=1.0)
    a.ell(gx, gy, 38.0, 19.0, "#5e6a76")
    a.cyl(0.5, 0.5, 38.0, 1.5, 8.6, "#7d8894", top="#95a0aa", hi=0.28, n=20, lo=0.50, hi_sh=1.10)
    a.cyl(0.5, 0.5, 34.0, 8.6, 14.4, "#8c97a2", top="#a9b3bc", hi=0.28, n=20)
    a.cyl(0.5, 0.5, 28.0, 14.4, 17.0, "#98a3ad", top="#b7c0c8", hi=0.28, n=18)
    # 底座环带散热格栅（前弧短竖线）
    for k in range(16):
        th = math.radians(8 + 164.0 * k / 15.0)
        p0 = (gx + 34.6 * math.cos(th), gy - 8.6 + 17.3 * math.sin(th))
        a.line([p0, (gx + 34.6 * math.cos(th), gy - 13.4 + 17.3 * math.sin(th))], "#5d6874", w=1.1, a=200)
    # 底座环形青色灯带（前弧灯珠）
    for k in range(9):
        th = math.radians(12 + 156.0 * k / 8.0)
        px_ = gx + 28.5 * math.cos(th); py_ = gy - 15.6 + 14.2 * math.sin(th)
        a.dot(px_, py_, 1.3, PM.CYAN if not dmg else (92, 92, 94), a=245)
        if not dmg:
            a.glow(px_, py_, 6, PM.CYAN, 0.30 * live)
    # 正面基座舱门（小检修门）
    a.face_cy(0.42, 0.58, 0.5 + 34.0 / 64.0 * 0.7071 * 1.0, 2.2, 8.0, "#66717d", outline=(24, 30, 36, 230), ow=0.8)

    # ---- 2) 较细竖直方形塔柱（z 14 → 62）----
    HW = 0.095
    x0, x1 = 0.5 - HW, 0.5 + HW
    a.box(x0, x1, x0, x1, 14.0, 62.0, "#8a95a0", top=False, sw="#96a1ab", se="#626d79", outline=FR)
    # 柱脚斜撑肋（四面体墩座感）
    for sx_ in (-1, 1):
        pass
    foot_pts_y = [a.iso(0.5 - 0.15, 0.595, 14.2), a.iso(0.5 + 0.15, 0.595, 14.2), a.iso(0.5 + 0.095, 0.595, 22.0), a.iso(0.5 - 0.095, 0.595, 22.0)]
    a.poly(foot_pts_y, rgba("#77828e"), outline=FR, ow=0.8)
    foot_pts_x = [a.iso(0.595, 0.5 - 0.15, 14.2), a.iso(0.595, 0.5 + 0.15, 14.2), a.iso(0.595, 0.5 + 0.095, 22.0), a.iso(0.595, 0.5 - 0.095, 22.0)]
    a.poly(foot_pts_x, rgba("#5d6874"), outline=FR, ow=0.8)
    # 竖向散热鳍片（两侧各 6 条细肋）+ 中线青色棱线灯带
    for face in ("y", "x"):
        for dx in (-0.078, -0.058, -0.038, 0.038, 0.058, 0.078):
            if face == "y":
                p0 = a.iso(0.5 + dx, 0.5955, 23.0); p1 = a.iso(0.5 + dx, 0.5955, 60.0)
                c_fin = "#66717d" if dx > 0 else "#5d6874"
            else:
                p0 = a.iso(0.5955, 0.5 + dx, 23.0); p1 = a.iso(0.5955, 0.5 + dx, 60.0)
                c_fin = "#4f5a66"
            a.line([p0, p1], c_fin, w=1.7, a=225)
            a.line([(p0[0] + 0.8, p0[1]), (p1[0] + 0.8, p1[1])], "#a7b1ba" if face == "y" else "#8c97a2", w=0.7, a=170)
        # 青色棱线灯带（居中凹槽）
        if face == "y":
            p0 = a.iso(0.5, 0.596, 24.0); p1 = a.iso(0.5, 0.596, 61.0)
        else:
            p0 = a.iso(0.596, 0.5, 24.0); p1 = a.iso(0.596, 0.5, 24.0 + 37.0)
        a.line([p0, p1], "#1a2632", w=2.8, a=235)
        cc = PM.CYAN if not dmg else (96, 96, 98)
        a.line([p0, p1], cc, w=1.3, a=int(120 + 120 * min(1.0, live)))
        for u in (0.16, 0.38, 0.62, 0.84):
            px_ = p0[0] + (p1[0] - p0[0]) * u; py_ = p0[1] + (p1[1] - p0[1]) * u
            a.dot(px_, py_, 1.5, cc if not dmg else (120, 120, 122))
            if not dmg:
                a.glow(px_, py_, 6, PM.CYAN, 0.30 * live)

    # ---- 3) 顶部外挑环形塔台（挑台：z 62 → 68.6，r=30；下挑檐倒角 + 外沿青色灯带）----
    a.cyl(0.5, 0.5, 22.0, 57.5, 63.0, "#6a7581", top=None, hi=0.24, n=18, lo=0.46)
    a.cyl(0.5, 0.5, 30.0, 63.0, 68.6, "#8d98a3", top="#a6b0b9", hi=0.26, n=20, hi_sh=1.06)
    # 塔台面：内凹回转座坑 + 拼板线
    dtop = a.iso(0.5, 0.5, 68.8)
    a.ell(dtop[0], dtop[1], 19.0, 9.5, "#8a95a0", outline=(40, 48, 58, 210), ow=0.9)
    a.ell(dtop[0], dtop[1], 15.5, 7.8, "#7a8591")
    for th_ in (12, 68, 128, 168):
        th = math.radians(th_)
        a.line([(dtop[0] + 19.5 * math.cos(th), dtop[1] + 9.8 * math.sin(th)), (dtop[0] + 29.0 * math.cos(th), dtop[1] + 14.5 * math.sin(th))], "#6f7a86", w=1.1, a=210)
    # 挑台下沿暗带 + 外沿青色灯带灯珠
    for k in range(11):
        th = math.radians(6 + 168.0 * k / 10.0)
        px_ = gx + 29.6 * math.cos(th); py_ = gy - 65.4 + 14.8 * math.sin(th)
        cc = PM.CYAN if not dmg else (96, 96, 98)
        a.dot(px_, py_, 1.35, cc, a=250)
        if not dmg:
            a.glow(px_, py_, 7, PM.CYAN, 0.34 * live)
    # 塔台面黄色警示细条（前弧 3 小段）
    for k, a0 in enumerate((44, 90, 136)):
        arc = []
        for i in range(5):
            th = math.radians(a0 - 5 + 10 * i / 4.0)
            arc.append((gx + 24.4 * math.cos(th), gy - 68.4 + 12.2 * math.sin(th)))
        a.line(arc, PM.AMBER if not dmg else (120, 96, 50), w=1.0, a=210)

    # ---- 4) 塔台上的主发射器：回转座 + 摇架 + 深色镜筒 + 青色大镜片 + 2 个辅助口 ----
    tc = a.iso(0.5, 0.5, 68.8)                   # 塔台面中心（屏幕）
    tx_, ty_ = tc
    a.cyl(0.5, 0.5, 14.0, 68.8, 72.4, "#55606c", top="#727e8a", hi=0.26, n=14)   # 回转座
    # 摇架（左耳 + 右耳座）
    a.poly([(tx_ - 17, ty_ - 11), (tx_ - 8, ty_ - 14), (tx_ - 8, ty_ - 30), (tx_ - 17, ty_ - 27)], rgba("#6b7682"), outline=FR, ow=1.0)
    a.poly([(tx_ - 17, ty_ - 11), (tx_ - 12, ty_ - 12.6), (tx_ - 12, ty_ - 28.6), (tx_ - 17, ty_ - 27)], rgba("#525d69"), outline=None, ow=0.6)
    # 镜筒尾舱（breech housing，含青色指示灯/散热槽/提手）
    bx0, bx1, by0, by1 = tx_ - 12.5, tx_ + 9.0, ty_ - 30.0, ty_ - 11.0
    a.poly([(bx0, by1), (bx1, by1), (bx1, by0), (bx0, by0)], rgba("#8b96a1"), outline=FR, ow=1.0)
    a.poly([(bx0, by0), (bx1, by0), (bx1 + 2.6, by0 + 4.0), (bx0 + 2.6, by0 + 4.0)], rgba("#aab4bd"), outline=FR, ow=0.9)
    a.poly([(bx0, by1), (bx0, by0), (bx0 + 3.4, by0 + 2.6), (bx0 + 3.4, by1 - 2.6)], rgba("#5e6975"), outline=None, ow=0.6)
    for k in range(4):
        a.line([(bx0 + 3.4, by0 + 5.0 + k * 3.2), (bx0 - 0.8, by0 + 5.0 + k * 3.2)], "#3f4a55", w=1.4, a=230)
    a.line([(bx0 + 3.0, by0 + 1.6), (bx1 - 0.5, by0 + 1.6)], "#b9c2ca", w=0.9, a=200)
    cc = PM.CYAN if not dmg else (110, 100, 96)
    a.dot(bx0 + 5.0, by1 - 4.4, 1.5, cc); a.dot(bx0 + 10.2, by1 - 4.4, 1.5, cc if not dmg else (120, 96, 60))
    if not dmg:
        a.glow(bx0 + 5.0, by1 - 4.4, 6, PM.CYAN, 0.32 * live)
    # 深色镜筒（从尾舱前缘指向屏幕右前上方）
    M0 = (bx1 - 1.0, ty_ - 20.0); M1 = (tx_ + 24.0, ty_ - 25.0)
    a.line([M0, M1], "#2c3540", w=13.0)
    a.line([(M0[0] + 0.6, M0[1] - 1.4), (M1[0], M1[1] - 1.4)], "#525d69", w=9.0)
    a.line([(M0[0] + 1.0, M0[1] - 4.4), (M1[0] - 1.0, M1[1] - 4.4)], "#96a1ac", w=1.8, a=235)
    for u in (0.24, 0.56):                       # 镜筒箍环
        px_ = M0[0] + (M1[0] - M0[0]) * u; py_ = M0[1] + (M1[1] - M0[1]) * u
        a.line([(px_ - 0.8, py_ - 6.4), (px_ + 0.8, py_ + 6.4)], "#1f2730", w=2.2)
    # 炮口镜环 + 青色大镜片
    a.line([(M1[0] - 1.0, M1[1] - 7.6), (M1[0] + 1.0, M1[1] + 7.8)], "#3a454f", w=5.0)
    a.line([(M1[0] - 1.0, M1[1] - 7.6), (M1[0] + 1.0, M1[1] + 7.8)], "#77828e", w=1.2)
    if not dmg:
        a.ell(M1[0] + 1.6, M1[1], 3.4, 7.0, PM.CYAN)
        a.ell(M1[0] + 2.2, M1[1] - 0.8, 1.7, 3.8, (244, 253, 255))
        a.glow(M1[0] + 3.0, M1[1], 20, PM.CYAN, 0.58 * min(1.0, live))
        a.glow(M1[0] + 3.0, M1[1], 9, (216, 248, 252), 0.36 * min(1.0, live))
    else:
        a.ell(M1[0] + 1.6, M1[1], 3.4, 7.0, (64, 74, 82))
        a.line([(M1[0] - 0.5, M1[1] - 2.6), (M1[0] + 3.8, M1[1] + 3.0)], (24, 30, 38), w=1.4)
    # 两个辅助口（塔台前左 / 前右：小口径测距/指示发射口）
    for (ox_, oy_, lit_) in ((-23.0, 6.4, 1.0), (14.0, 9.4, 0.75)):
        px_, py_ = tx_ + ox_, ty_ + oy_
        a.ell(px_, py_, 4.6, 2.5, "#3a4550", outline=(22, 28, 34, 235), ow=0.8)
        a.poly([(px_ - 4.0, py_ - 0.4), (px_ + 4.0, py_ - 0.4), (px_ + 2.9, py_ - 7.2), (px_ - 2.9, py_ - 7.2)], rgba("#6d7884"), outline=FR, ow=0.9)
        a.ell(px_, py_ - 7.4, 2.9, 1.5, PM.CYAN if not dmg else (92, 96, 98))
        if not dmg:
            a.glow(px_, py_ - 7.4, 7, PM.CYAN, 0.40 * lit_ * min(1.0, live))

    # ---- 4b) 激光发射（action 一次性）：蓄能 → 主光束 → 余辉（v3.1：塔台式主发射器专用动作层）----
    if not dmg and seq == "action":
        chg = min(1.0, t / 0.34) if t < 0.34 else 0.0
        fire = one(t, 0.34, 0.40, 0.68, 0.86)
        if chg > 0.02:
            a.glow(M1[0] + 3.0, M1[1], 22 + 12 * chg, PM.CYAN, 0.45 + 0.5 * chg)
            a.ell(M1[0] + 1.6, M1[1], 3.4 + 1.0 * chg, 7.0 + 1.8 * chg, (216, 248, 252))
        if fire > 0.02:
            x0, y0 = M1[0] + 3.0, M1[1]
            L = 33.0; sl = -0.208                  # 沿镜筒中轴（dx 24 / dy -5）；端点 x≈124，画布 128 宽留安全边
            x1, y1 = x0 + L, y0 + sl * L
            # 外层青色束（cap=False：平头收束，避免圆帽越出右缘）
            a.line([(x0, y0 - 0.5), (x1, y1 - 0.3)], PM.CYAN, w=9.5 + 2.0 * fire, a=int(205 * fire), cap=False)
            # 中层亮青
            a.line([(x0, y0), (x1, y1)], (143, 233, 243), w=5.6 + 1.3 * fire, a=int(240 * fire), cap=False)
            # 白芯（细）
            a.line([(x0, y0 + 0.1), (x1 - 1.2, y1 + 0.1)], (244, 253, 255), w=2.2 + 0.6 * fire, a=int(252 * fire), cap=False)
            # 末端衰减斑点
            a.ell(x1 - 0.5, y1, 1.9 + 0.6 * fire, 2.4 + 0.8 * fire, (216, 248, 252), a=int(215 * fire))
            # 镜口爆闪（只在发射前 1–2 帧最强）
            fl = one(t, 0.34, 0.38, 0.46, 0.60)
            a.glow(x0, y0, 24 + 12 * fire, PM.CYAN, 0.85 * fire)
            a.glow(x0, y0, 12 + 6 * fl, (244, 253, 255), 0.90 * fl)
            a.ell(x0, y0, 4.6 + 2.4 * fl, 7.6 + 3.4 * fl, (244, 253, 255))

    # ---- 5) 受损态：塔柱破口 + 火花 + 烟 ----
    if dmg:
        dmg_hole(a, tx_ - 2.0, a.iso(0.5, 0.5, 40.0)[1], 6.5, seed=11, smoke_n=3)
        sparks(a, tx_ + 2.0, a.iso(0.5, 0.5, 30.0)[1], 12, seed=5, n=4)

    # ---- 6) 阵营色预留区（2 处平整宽带）：底座前缘裙带 + 塔柱中段宽横带 ----
    if tm is not None:
        team_cyl_band(tm, a, 0.5, 0.5, 38.0, 2.6, 8.2, shade=0, r_add=0.5, n=30)
        team_face_y(tm, a, 0.405, 0.595, 0.595, 35.0, 43.6, 0)
        team_face_x(tm, a, 0.595, 0.405, 0.595, 35.0, 43.6, 2)


# ---------------------------------------------------------------------------
# 4) 中程电磁轨道炮 railgun（1×1）—— 双轨电磁炮 + 脉冲成形电容组 + 液压后坐缓冲 + 支撑脚
# ---------------------------------------------------------------------------
@dreg("railgun")
def d_railgun(a, st):
    BD.b_railgun(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    # (1) 基座前缘裙带：方形基座（0.07..0.75 × 0.25..0.93，z 0..12）→ z 3.0..8.2
    team_face_y(tm, a, 0.085, 0.735, 0.93, 3.0, 8.2, 0)
    team_face_x(tm, a, 0.75, 0.265, 0.915, 3.0, 8.2, 2)
    # (2) 回转炮塔侧带：回转圆柱（r=21，z 13..26）→ z 15.2..22.6
    team_cyl_band(tm, a, 0.41, 0.55, 21.0, 15.2, 22.6, shade=0, r_add=0.6, n=24)


# ---------------------------------------------------------------------------
# 5) 约束环反应场 containment_ring（2×2）—— 同心环形束流环（分块超导偶极磁体）+ 倾斜约束环 + 真空球 + 隔离沟/防爆墙
# ---------------------------------------------------------------------------
@dreg("containment_ring")
def d_containment_ring(a, st):
    BT.b_containment_ring(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    dmg = st.dmg > 0
    R1, W1 = 52.0, 9.0
    gx, gy = a.iso(1.0, 1.0, 0.0)              # 地面中心（隔离沟 / 防爆墙圆心）
    y20 = a.iso(1.0, 1.0, 20.0)[1]            # 主磁体环中心高度

    # (1) 底座前缘裙带：防爆墙外圈前弧（wall_r=104）整条宽带（墙高 15，带在 y-3.6..y-11.4）
    wr = 104.0
    n = 40
    for i in range(n):
        t0 = math.radians(180.0 * i / n); t1 = math.radians(180.0 * (i + 1) / n)
        p0 = (gx + wr * math.cos(t0), gy + wr * 0.5 * math.sin(t0))
        p1 = (gx + wr * math.cos(t1), gy + wr * 0.5 * math.sin(t1))
        tm.poly([(p0[0], p0[1] - 3.6), (p1[0], p1[1] - 3.6), (p1[0], p1[1] - 11.4), (p0[0], p0[1] - 11.4)], 0)

    # (2) 磁体环带：主对撞环前弧（半径 R1..R1+W1、z=20）的环面平带
    if dmg and st.seq != "action":
        # 受损：主环前弧只剩 3 段 → 逐段贴合画带
        for (s_deg, e_deg) in [(0, 34), (58, 122), (146, 180)]:
            m = 8
            for i in range(m):
                t0 = math.radians(s_deg + (e_deg - s_deg) * i / m); t1 = math.radians(s_deg + (e_deg - s_deg) * (i + 1) / m)
                ri, ro = R1 + 1.2, R1 + W1 - 1.0
                pts = []
                for (rr, th, dz) in [(ri, t0, 2.0), (ro, t0, 1.2), (ro, t1, 1.2), (ri, t1, 2.0)]:
                    pts.append((gx + rr * math.cos(th), y20 + rr * 0.5 * math.sin(th) - dz))
                tm.poly(pts, 0)
    else:
        team_arc_band(tm, a, 1.0, 1.0, 20.0, R1 + W1 * 0.18, R1 + W1 * 0.98, t0=2.0, t1=178.0, n=30, shade=0)

    # (3) 中央基座环带：cyl(1,1,22, 4..16) → z 6.2..12.8
    team_cyl_band(tm, a, 1.0, 1.0, 22.0, 6.2, 12.8, shade=0, r_add=0.6, n=22)

# ---------------------------------------------------------------------------
# 6) 3D 激光打印工厂 printer_factory（2×2）—— 开放式方形龙门架（用户定稿 draft_v2/laser_printer.png）
#    四角格构立柱 + 顶部桁架梁；顶部框内平贴青色激光扫描网格；中置横梁悬吊打印头（喷嘴关闭，仅小指示灯）；
#    四周材料卷轴 + 待命机械臂；半透明玻璃墙；内部中空（不要车 / 不要线框 / 不要打印光束）
# ---------------------------------------------------------------------------
@dreg("printer_factory")
def d_printer_factory(a, st):
    P = lp(st); seq = st.seq; t = st.t; dmg = st.dmg > 0
    tm = getattr(a, "tm", None)
    flick = dmg_flicker(a, t, seq) if dmg else 1.0
    if seq == "idle":
        scan = beat(t, 0.45, 1.0)
    elif seq == "active":
        scan = beat(t, 0.65, 1.25, sharp=0.7)
    elif seq == "action":
        scan = 1.0 + 0.25 * beat(t, 0, 1)
    else:
        scan = 0.80
    if dmg:
        scan = 0.25 * flick
    CY = PM.CYAN
    FR = (24, 31, 40, 232)
    HOU = 24, 31, 40, 200
    gx, gy = a.iso(1.0, 1.0, 0.0)
    # ---- 0) 底部基座平台（方形厚板 z 0..10）----
    a.box(0.10, 1.90, 0.10, 1.90, 0.0, 10.0, "#8d98a3", top="#aab4bd", sw="#98a3ae", se="#6b7682", outline=FR)
    a.box_top(0.17, 1.83, 0.17, 1.83, 10.3, "#97a2ac", outline=HOU, ow=0.8)
    # 顶面地板拼缝
    for k in range(1, 6):
        u = 0.17 + 1.66 * k / 6.0
        a.line([a.iso(u, 0.17, 10.4), a.iso(u, 1.83, 10.4)], "#7c8792", w=1.0, a=190)
        a.line([a.iso(0.17, u, 10.4), a.iso(1.83, u, 10.4)], "#7c8792", w=1.0, a=190)
    # 前缘琥珀警示短条（顶面贴边）
    if not dmg:
        for u in (0.24, 0.50, 0.76):
            a.poly([a.iso(1.82, u, 10.5), a.iso(1.86, u, 10.5), a.iso(1.86, u + 0.12, 10.5), a.iso(1.82, u + 0.12, 10.5)], rgba(PM.AMBER), outline=None, ow=0)
            a.poly([a.iso(u, 1.82, 10.5), a.iso(u + 0.12, 1.82, 10.5), a.iso(u + 0.12, 1.86, 10.5), a.iso(u, 1.86, 10.5)], rgba(PM.AMBER), outline=None, ow=0)

    # ---- 1) 后侧半透明玻璃墙（cx=0.34 墙 与 cy=0.34 墙，青色调 半透明）----
    GL = (150, 214, 232)
    a.poly([a.iso(0.38, 0.355, 16.0), a.iso(1.62, 0.355, 16.0), a.iso(1.62, 0.355, 84.0), a.iso(0.38, 0.355, 84.0)], rgba(GL, 64), outline=None)
    a.poly([a.iso(0.355, 0.40, 16.0), a.iso(0.355, 1.60, 16.0), a.iso(0.355, 1.60, 84.0), a.iso(0.355, 0.40, 84.0)], rgba(GL, 52), outline=None)
    for k in range(1, 5):   # 玻璃墙竖框
        u = 0.38 + 1.24 * k / 5.0
        a.line([a.iso(u, 0.356, 16.0), a.iso(u, 0.356, 84.0)], "#8fb6c4", w=1.0, a=150)
        a.line([a.iso(0.356, 0.40 + 1.20 * k / 5.0, 16.0), a.iso(0.356, 0.40 + 1.20 * k / 5.0, 84.0)], "#8fb6c4", w=1.0, a=140)
    a.line([a.iso(0.38, 0.356, 50.0), a.iso(1.62, 0.356, 50.0)], "#8fb6c4", w=1.1, a=150)
    a.line([a.iso(0.356, 0.40, 50.0), a.iso(0.356, 1.60, 50.0)], "#8fb6c4", w=1.1, a=140)
    if not dmg:
        a.poly([a.iso(0.55, 0.357, 34.0), a.iso(0.90, 0.357, 34.0), a.iso(0.70, 0.357, 58.0), a.iso(0.42, 0.357, 58.0)], (232, 248, 252, 40), outline=None)

    # ---- 2) 四角格构立柱（z 10 → 84）----
    def column(cx, cy):
        hw = 0.045
        a.box(cx - hw, cx + hw, cy - hw, cy + hw, 10.0, 84.0, "#8a95a0", top=False, sw="#99a4ae", se="#65707c", outline=FR)
        # 柱脚墩
        a.box(cx - 0.07, cx + 0.07, cy - 0.07, cy + 0.07, 10.0, 16.0, "#7b8692", top="#98a3ad", sw="#8b96a1", se="#5e6975", outline=FR)
        # 格构斜撑（正对镜头两面：+y 面 & +x 面）
        a.face_cy(cx - hw, cx + hw, cy + hw, 17.0, 82.0, "#76828e")
        a.face_cx(cx + hw, cy - hw, cy + hw, 17.0, 82.0, "#55616d")
        nseg = 6
        for k in range(nseg):
            z0 = 17.0 + 65.0 * k / nseg; z1 = 17.0 + 65.0 * (k + 1) / nseg
            if k % 2 == 0:
                a.line([a.iso(cx - hw, cy + hw + 0.004, z0), a.iso(cx + hw, cy + hw + 0.004, z1)], "#3f4a55", w=1.3, a=220)
                a.line([a.iso(cx + hw + 0.004, cy - hw, z0), a.iso(cx + hw + 0.004, cy + hw, z1)], "#333d48", w=1.3, a=220)
            else:
                a.line([a.iso(cx + hw, cy + hw + 0.004, z0), a.iso(cx - hw, cy + hw + 0.004, z1)], "#3f4a55", w=1.3, a=220)
                a.line([a.iso(cx + hw + 0.004, cy + hw, z0), a.iso(cx + hw + 0.004, cy - hw, z1)], "#333d48", w=1.3, a=220)
    column(0.34, 0.34)

    # ---- 3) 顶部后侧桁架梁（z 84..91）----
    def beam(x0, x1, y0, y1, z0=84.0, z1=91.0, col="#8b96a1"):
        a.box(x0, x1, y0, y1, z0, z1, col, top="#b3bcc4", sw="#9ba6b0", se="#6a7581", outline=FR)
        # 桁架腹杆（沿长边）
        if (x1 - x0) >= (y1 - y0):
            n = max(3, int((x1 - x0) / 0.16))
            for k in range(n):
                u0 = x0 + (x1 - x0) * k / n; u1 = x0 + (x1 - x0) * (k + 1) / n
                if k % 2 == 0:
                    a.line([a.iso(u0, y1 + 0.003, z0 + 1.0), a.iso(u1, y1 + 0.003, z1 - 1.0)], "#4a5561", w=1.1, a=200)
                else:
                    a.line([a.iso(u0, y1 + 0.003, z1 - 1.0), a.iso(u1, y1 + 0.003, z0 + 1.0)], "#4a5561", w=1.1, a=200)
        else:
            n = max(3, int((y1 - y0) / 0.16))
            for k in range(n):
                u0 = y0 + (y1 - y0) * k / n; u1 = y0 + (y1 - y0) * (k + 1) / n
                a.line([a.iso(x1 + 0.003, u0, z0 + 1.0), a.iso(x1 + 0.003, u1, z1 - 1.0 if k % 2 == 0 else z0 + 1.0)], "#3e4954", w=1.1, a=190)
                if k % 2 == 1:
                    a.line([a.iso(x1 + 0.003, u0, z1 - 1.0), a.iso(x1 + 0.003, u1, z0 + 1.0)], "#3e4954", w=1.1, a=190)
    beam(0.30, 1.70, 0.30, 0.38)          # 后梁（沿 x）
    beam(0.30, 0.38, 0.30, 1.70)          # 左后梁（沿 y）

    # ---- 4) 顶部框内平贴的青色激光扫描网格（z=86.6，x/y 0.40..1.60）----
    a.poly([a.iso(0.40, 0.40, 86.6), a.iso(1.60, 0.40, 86.6), a.iso(1.60, 1.60, 86.6), a.iso(0.40, 1.60, 86.6)], rgba(CY, 26), outline=None)
    for k in range(11):
        u = 0.40 + 1.20 * k / 10.0
        a.line([a.iso(0.40, u, 86.6), a.iso(1.60, u, 86.6)], CY, w=1.05 if k % 5 else 1.4, a=int(120 + 100 * min(1.0, scan)))
        a.line([a.iso(u, 0.40, 86.6), a.iso(u, 1.60, 86.6)], CY, w=1.05 if k % 5 else 1.4, a=int(120 + 100 * min(1.0, scan)))
    if not dmg:
        for (u, v) in ((0.52, 0.52), (0.88, 0.76), (1.24, 0.52), (1.36, 1.24), (0.64, 1.30)):
            px_, py_ = a.iso(u, v, 86.6)
            a.glow(px_, py_, 12, CY, 0.26 * scan)

    # ---- 5) 中置横梁（阵营色宽带）+ 打印头（喷嘴关闭，仅小指示灯）----
    BY0, BY1, BZ0, BZ1, BX0, BX1 = 0.965, 1.035, 84.0, 91.0, 0.38, 1.62
    a.box(BX0, BX1, BY0, BY1, BZ0, BZ1, "#8f9aa5", top="#b6bfc7", sw="#9da8b2", se="#68737f", outline=FR)
    # 打印头滑座 + 机头（悬于横梁中部下方，位于车间中央 (1.0,1.0)）
    a.box(0.90, 1.10, 0.94, 1.06, 80.0, 85.0, "#7a8591", top="#98a3ad", sw="#88939e", se="#5b6672", outline=FR)
    a.box(0.935, 1.065, 0.935, 1.065, 71.0, 80.0, "#88939f", top="#9faab4", sw="#96a1ab", se="#636e7a", outline=FR)
    hc = a.iso(1.0, 1.0, 71.0)
    # 收拢的喷嘴（锥形，关闭）
    a.poly([(hc[0] - 7.5, hc[1] - 1.0), (hc[0] + 7.5, hc[1] - 1.0), (hc[0] + 3.0, hc[1] + 5.6), (hc[0] - 3.0, hc[1] + 5.6)], rgba("#525d69"), outline=FR, ow=0.9)
    a.poly([(hc[0] - 7.5, hc[1] - 1.0), (hc[0] - 3.0, hc[1] + 5.6), (hc[0] - 1.0, hc[1] + 5.6), (hc[0] - 5.0, hc[1] - 1.0)], rgba("#6f7a86"), outline=None, ow=0)
    a.line([(hc[0] - 3.0, hc[1] + 5.6), (hc[0] + 3.0, hc[1] + 5.6)], "#2e3842", w=1.8)
    # 机头指示灯（小，青色；喷嘴关闭 → 不出光束/不打印）
    cc = CY if not dmg else (98, 98, 100)
    for (ox_, oy_) in ((-5.0, -3.2), (0.0, -4.4), (5.0, -3.2)):
        a.dot(hc[0] + ox_, hc[1] + oy_, 1.35, cc, a=240)
    if not dmg:
        a.glow(hc[0], hc[1] - 4.0, 7, CY, 0.34 * min(1.0, scan))
    a.dot(hc[0] - 4.6, hc[1] + 5.4, 1.1, PM.AMBER if not dmg else (120, 96, 50))

    # ---- 6) 前侧格构立柱与顶部前梁 ----
    column(0.34, 1.66); column(1.66, 0.34)
    beam(0.30, 1.70, 1.62, 1.70, col="#98a3ae")     # 前左梁（沿 x）
    beam(1.62, 1.70, 0.30, 1.70, col="#8d98a3")     # 前右梁（沿 y）
    column(1.66, 1.66)

    # ---- 7) 材料卷轴 ×5 + 待命机械臂 ×3 ----
    def spool(cx, cy, lit=1.0):
        a.cyl(cx, cy, 7.2, 10.2, 15.6, "#8e99a4", top="#b3bcc4", hi=0.28, n=10, hi_sh=1.06, lo=0.56)
        a.cyl(cx, cy, 5.2, 15.6, 18.2, "#c6cdd4", top="#dfe3e6", hi=0.28, n=10, hi_sh=1.04)
        ex, ey = a.iso(cx, cy, 18.3)
        a.ell(ex, ey, 2.6, 1.3, "#4c5763")
        a.ell(ex, ey, 1.2, 0.6, "#7f8a96")
        if not dmg:
            a.dot(ex, ey - 4.4, 1.2, CY, a=230)
    for (sx_, sy_) in [(0.24, 0.92), (0.24, 1.34), (1.76, 0.92), (0.98, 1.77), (1.30, 1.77)]:
        spool(sx_, sy_)

    def arm(cx, cy, ang, sd=0):
        bx_, by_ = a.iso(cx, cy, 10.4)
        a.box(cx - 0.035, cx + 0.035, cy - 0.035, cy + 0.035, 10.4, 15.0, "#6f7a86", top="#96a1ab", sw="#7d8894", se="#55606c", outline=FR)
        j0 = (bx_, by_ - 5.0)
        th = math.radians(ang)
        j1 = (j0[0] + 9.0 * math.cos(th), j0[1] - 8.0 + 9.0 * math.sin(th) * 0.45)
        th2 = th - math.radians(52)
        j2 = (j1[0] + 9.5 * math.cos(th2), j1[1] + 9.5 * math.sin(th2) * 0.55 - 2.0)
        a.line([j0, j1], "#3d4853", w=3.6); a.line([j1, j2], "#8b96a1", w=2.8)
        a.dot(j0[0], j0[1], 2.2, "#3a4550"); a.dot(j1[0], j1[1], 1.9, "#586370")
        a.line([(j2[0] - 1.6, j2[1] + 1.6), (j2[0], j2[1] + 3.4)], "#3d4853", w=1.3)
        a.line([(j2[0] + 1.6, j2[1] + 1.6), (j2[0], j2[1] + 3.4)], "#3d4853", w=1.3)
        if not dmg:
            a.dot(j2[0], j2[1], 1.1, CY, a=235)
    arm(0.24, 0.50, 62); arm(1.76, 1.36, 118); arm(0.60, 1.78, 140)

    # ---- 8) 受损态 ----
    if dmg:
        # 横梁/打印头歪斜 + 破口 + 烟
        dmg_hole(a, hc[0] + 2.0, hc[1] - 9.0, 5.0, seed=7, smoke_n=3)
        sparks(a, gx + 10, gy - 30, 14, seed=3, n=4)

    # ---- 9) 阵营色预留区（2 处平整宽带）：基座前缘裙带 + 顶部中置横梁宽带（侧面 + 顶面）----
    if tm is not None:
        team_face_y(tm, a, 0.115, 1.885, 1.90, 2.0, 7.6, 0)
        team_face_x(tm, a, 1.90, 0.115, 1.885, 2.0, 7.6, 2)
        team_face_y(tm, a, BX0 + 0.01, BX1 - 0.01, BY1, BZ0 + 0.4, BZ1 - 0.2, 0)
        tm.poly([a.iso(BX0 + 0.01, BY0, BZ1), a.iso(BX1 - 0.01, BY0, BZ1), a.iso(BX1 - 0.01, BY1, BZ1), a.iso(BX0 + 0.01, BY1, BZ1)], 1)
