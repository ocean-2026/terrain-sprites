# -*- coding: utf-8 -*-
"""TACTICAL GRID v3.1 // 最终 17 类 builder 注册表（统一调色板 + 阵营色预留带 + 理论化造型）

  - 6 座已定稿品类直接复用 tools/v3_b_draft.py 的 builder（laser_tower 塔台式重写、printer_factory 新写、
    mobile_base / fusion_titan / railgun / containment_ring 包装既有结构 + 阵营色带）；
  - 其余 11 类：调用既有理论化 builder（v3_b_core/support/defense/tech/econ）后补 ≥2 处平整阵营色带：
      底座前缘裙带（等距 box 立面 / 圆柱半圈 / 防爆墙弧带）
      + 立面宽横带（塔身上段 / 塔柱中段 / 冷却塔中段 / 精炼罐中段 / 冷却塔环带 / 穹顶基座环带）。
  约定：a.tm = TeamMask(a) 由生成器在调用 builder 之前挂好；未挂时跳过阵营带（不影响旧调用）。
"""
import math

from v3_pal import team_face_y, team_face_x, team_cyl_band, team_arc_band
import v3_b_core as BC
import v3_b_support as BS
import v3_b_defense as BD
import v3_b_tech as BT
import v3_b_econ as BE
import v3_b_draft as DR

FINAL_BUILDERS = dict(DR.DRAFT_BUILDERS)


def team_prism_band(tm, a, cx, cy, r, n, rot, z0, z1, base_shade=0, dark_shade=2, light_ang=160.0):
    """正 n 棱柱可见立面（判定同 v3_lib._prism）上的水平宽带 z0..z1。"""
    cs = a.iso(cx, cy, (z0 + z1) / 2.0)
    for i in range(n):
        j = (i + 1) % n
        a0 = math.radians(rot + 360.0 * i / n); a1 = math.radians(rot + 360.0 * j / n)
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0)); p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        q = [a.iso(p0[0], p0[1], z0), a.iso(p1[0], p1[1], z0), a.iso(p1[0], p1[1], z1), a.iso(p0[0], p0[1], z1)]
        my_s = sum(p[1] for p in q) / 4.0
        if my_s < cs[1] + 0.2:
            continue
        mx = (p0[0] + p1[0]) / 2.0 - cx; my = (p0[1] + p1[1]) / 2.0 - cy
        lf = math.cos(math.atan2(my, mx) - math.radians(light_ang))
        tm.poly(q, base_shade if lf >= 0.10 else dark_shade)


def _reg(name):
    def deco(fn):
        FINAL_BUILDERS[name] = fn
        return fn
    return deco


# ---------------------------------------------------------------------------
# 1) 核聚变·环 fusion_ring（1×1）：基座裙带 + 散热塔中段环带
# ---------------------------------------------------------------------------
@_reg("fusion_ring")
def f_fusion_ring(a, st):
    BC.b_fusion_ring(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.115, 0.885, 0.90, 2.2, 6.2, 0)
    team_face_x(tm, a, 0.90, 0.115, 0.885, 2.2, 6.2, 2)
    if st.dmg < 3:
        team_cyl_band(tm, a, 0.74, 0.28, 7.5, 22.0, 30.0, shade=0, r_add=0.5, n=16)


# ---------------------------------------------------------------------------
# 2) 通讯站 comms_station（1×1）：基座裙带 + 旋转云台立柱环带
# ---------------------------------------------------------------------------
@_reg("comms_station")
def f_comms_station(a, st):
    BS.b_comms_station(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.14, 0.86, 0.87, 2.4, 7.6, 0)
    team_face_x(tm, a, 0.87, 0.14, 0.86, 2.4, 7.6, 2)
    team_cyl_band(tm, a, 0.58, 0.58, 11.0, 17.4, 25.4, shade=0, r_add=0.5, n=16)


# ---------------------------------------------------------------------------
# 3) 量子超距通信中心 quantum_center（2×2）：基座裙带 + 中央基座环带
# ---------------------------------------------------------------------------
@_reg("quantum_center")
def f_quantum_center(a, st):
    BS.b_quantum_center(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.17, 1.83, 1.84, 2.4, 7.4, 0)
    team_face_x(tm, a, 1.84, 0.17, 1.83, 2.4, 7.4, 2)
    team_cyl_band(tm, a, 1.0, 1.0, 44.0, 27.0, 36.0, shade=0, r_add=0.5, n=30)


# ---------------------------------------------------------------------------
# 4) 资源处理厂 resource_plant（2×2）：地坪裙带 + 精炼罐中段环带 ×2
# ---------------------------------------------------------------------------
@_reg("resource_plant")
def f_resource_plant(a, st):
    BE.b_resource_plant(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.15, 1.85, 1.86, 1.1, 4.2, 0)
    team_face_x(tm, a, 1.86, 0.15, 1.85, 1.1, 4.2, 2)
    for (tx_, ty_, rr_, hh_) in [(1.42, 0.58, 17.0, 44.0), (1.68, 1.02, 14.0, 36.0)]:
        z0 = 5.0 + hh_ * 0.40; z1 = 5.0 + hh_ * 0.62
        team_cyl_band(tm, a, tx_, ty_, rr_, z0, z1, shade=0, r_add=0.5, n=20)


# ---------------------------------------------------------------------------
# 5) II 型无人机巢 drone_nest（1×1）：小基座裙带 + 上段六棱巢体宽横带
# ---------------------------------------------------------------------------
@_reg("drone_nest")
def f_drone_nest(a, st):
    BD.b_drone_nest(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_cyl_band(tm, a, 0.5, 0.52, 24.0, 1.8, 6.4, shade=0, r_add=0.5, n=22)
    team_prism_band(tm, a, 0.5, 0.52, 0.35, 6, 0, 43.0, 53.0, base_shade=0, dark_shade=2)


# ---------------------------------------------------------------------------
# 6) 纳米修复仓 repair_dome（1×1）：白色圆形底座裙带 + 穹顶基座环带（顶面环）
# ---------------------------------------------------------------------------
@_reg("repair_dome")
def f_repair_dome(a, st):
    BS.b_repair_dome(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_cyl_band(tm, a, 0.5, 0.52, 46.0, 2.2, 7.2, shade=0, r_add=0.5, n=30)
    team_arc_band(tm, a, 0.5, 0.52, 9.4, 33.5, 42.0, t0=0.0, t1=360.0, n=40, shade=0, ry_ratio=0.5)


# ---------------------------------------------------------------------------
# 7) 电磁干扰仪 emp_tower（1×1）：基座裙带 + 塔身下段环带
# ---------------------------------------------------------------------------
@_reg("emp_tower")
def f_emp_tower(a, st):
    BS.b_emp_tower(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.19, 0.81, 0.82, 2.2, 7.4, 0)
    team_face_x(tm, a, 0.82, 0.19, 0.81, 2.2, 7.4, 2)
    team_cyl_band(tm, a, 0.5, 0.5, 11.5, 15.0, 27.0, shade=0, r_add=0.5, n=16)


# ---------------------------------------------------------------------------
# 8) 天钩航天基地 skyhook（2×2）：平台基座裙带 + 细长塔架横带
# ---------------------------------------------------------------------------
@_reg("skyhook")
def f_skyhook(a, st):
    BT.b_skyhook(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.275, 1.725, 1.74, 2.0, 7.2, 0)
    team_face_x(tm, a, 1.74, 0.275, 1.725, 2.0, 7.2, 2)
    # 塔架（builder 用屏幕坐标绘制：t0=a.iso(0.98,0.98,15)，w0=8.5 → z=168 处 w1=4.0）
    t0 = a.iso(0.98, 0.98, 15.0)
    t1 = a.iso(0.98, 0.98, 168.0)
    def prof(z):
        u = (z - 15.0) / (168.0 - 15.0)
        w = 8.5 + (4.0 - 8.5) * u
        x = t0[0] + (t1[0] - t0[0]) * u
        y = t0[1] + (t1[1] - t0[1]) * u
        return x, y, w
    z0, z1 = 36.0, 52.0
    x0, y0, w0 = prof(z0); x1, y1, w1 = prof(z1)
    tm.poly([(x0 - w0 * 0.98, y0), (x0, y0 + w0 * 0.5), (x1, y1 + w1 * 0.5), (x1 - w1 * 0.98, y1)], 0)
    tm.poly([(x0, y0 + w0 * 0.5), (x0 + w0 * 0.98, y0), (x1 + w1 * 0.98, y1), (x1, y1 + w1 * 0.5)], 2)


# ---------------------------------------------------------------------------
# 9) 地基核弹井 silo（1×1）：混凝土圆堡裙带 + 警戒塔/井盖环带
# ---------------------------------------------------------------------------
@_reg("silo")
def f_silo(a, st):
    BT.b_silo(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_cyl_band(tm, a, 0.5, 0.5, 45.0, 2.2, 6.8, shade=0, r_add=0.5, n=30)
    # 圆形井盖外缘环带（发射井口上方井盖；dmg 时井盖仍可见）
    team_arc_band(tm, a, 0.5, 0.5, 14.6, 27.0, 34.5, t0=0.0, t1=360.0, n=40, shade=0, ry_ratio=0.5)


# ---------------------------------------------------------------------------
# 10) 分子裂解站 molecular_cracker（1×1）：地坪裙带 + 裂解炉中段环带
# ---------------------------------------------------------------------------
@_reg("molecular_cracker")
def f_molecular_cracker(a, st):
    BE.b_molecular_cracker(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_face_y(tm, a, 0.13, 0.87, 0.88, 1.6, 5.6, 0)
    team_face_x(tm, a, 0.88, 0.13, 0.87, 1.6, 5.6, 2)
    # 左炉（0.31,0.30,r13.5,h64）受损时被截断 → 跳过；右炉（0.70,0.28,r11.5,h50）始终在
    if not st.dmg:
        team_cyl_band(tm, a, 0.31, 0.30, 13.5, 26.0, 38.0, shade=0, r_add=0.5, n=18)
    team_cyl_band(tm, a, 0.70, 0.28, 11.5, 22.0, 32.0, shade=0, r_add=0.5, n=16)


# ---------------------------------------------------------------------------
# 11) 反物质反应堆 antimatter_reactor（2×2）：基座圆台裙带 + 巨型散热塔中段环带
# ---------------------------------------------------------------------------
@_reg("antimatter_reactor")
def f_antimatter_reactor(a, st):
    BE.b_antimatter_reactor(a, st)
    tm = getattr(a, "tm", None)
    if tm is None:
        return
    team_cyl_band(tm, a, 1.0, 1.0, 66.0, 2.6, 8.2, shade=0, r_add=0.5, n=34)
    if not st.dmg:
        team_cyl_band(tm, a, 0.34, 0.36, 13.0, 42.0, 58.0, shade=0, r_add=0.5, n=18)
    else:
        # 散热塔倒塌后：残存塔基（r13 短柱）中段补一道环带，保证受损态仍 ≥2 处占位区
        team_cyl_band(tm, a, 0.34, 0.36, 13.0, 13.0, 21.0, shade=0, r_add=0.5, n=18)


__all__ = ["FINAL_BUILDERS", "team_prism_band"]