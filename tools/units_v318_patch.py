#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.18.0 补丁（挂在 build_units_game.py 第 30 步，叠在 v317 之后）：

  线圈巨炮「红警2 法国巨炮」式重做（用户 12-26 反馈：「炮管再长一点；炮台和基座要差不多大；这么长的炮台该用液压杆；
  炮台可旋转、炮俯仰角可调」+ 参照红警2 Grand Cannon）：
  - rig 重建（画布 W=344, L=96, H=176）：L2_mount = 方形装甲大炮塔 79×73×72（rrect 72×72、顶甲板、装甲缝/铆钉/阵营蓝腰带、
    耳轴两侧扇形护甲 mantlet fan、后坐凹槽让后穿出的炮尾通过）+ 齿圈转盘，pivot [140,47.5,12] axis z limits ±180°（炮塔回转）；
    L3_coilgun = 218 体素细长身管 x124..342（炮尾后穿 48 / 炮口前伸 170）、加细（炮尾 r11 · 穿颚滑筒 r10.5 · 复进套筒 r12 · 中段 r7.2 · 前段 r3.8 · 制退器 r6.2）
    + 两根液压俯仰缸，pivot [140,48,60] axis y limits [-14,+16]（相对预置 36°：22°..52°），parent = L2_mount；
    L4_power = 基座四向电容储能舱；L5_details = 控制柜 + 电枢弹箱×2 + 储能舱顶琥珀灯×8。
  - 精灵画幅 448×251（仍 2×2 占地 cells=2，S 不变），锚点 (224,187)，炮口/炮尾/塔身四边留白（top 5 / left 112 / right 28 / bottom 16）。
  - 版本 3.17.0 → 3.18.0，并更新防御页签说明文案。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def apply_v318(s: str) -> str:
    # ---------- 1) 防御说明文案：红警2 巨炮式 + 回转/俯仰 ----------
    old_b = "v3.17 古斯塔夫式：162 体素身管一体横贯炮架，粗大炮尾从双颊板后方穿出、细长炮口前伸，仰角 36°。"
    new_b = "v3.18 红警2 法国巨炮式：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 22°..52°。"
    assert s.count(old_b) == 1, s.count(old_b)
    s = s.replace(old_b, new_b)

    # ---------- 2) 版本号 3.17.0 → 3.18.0 ----------
    n = s.count("3.17.0")
    assert n >= 6, n
    s = s.replace("3.17.0", "3.18.0")
    assert s.count("UNITS v3.18.0") >= 5
    assert "version: '3.18.0'" in s
    return s


if __name__ == "__main__":
    p = ROOT / "tactical_grid_v3.html"
    p.write_text(apply_v318(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v318 patched", p)
