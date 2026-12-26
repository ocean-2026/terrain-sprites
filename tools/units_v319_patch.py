#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.19.0 补丁（挂在 build_units_game.py 第 32 步，叠在 v318 + v319_cursor 之后；对版本号幂等）：

  线圈巨炮「俯角大、仰角小」调整（用户 12-26 反馈：「炮俯角大仰角小好点」）：
  - rig 只改仰角/俯仰范围：预置仰角 ELEV 36° → 22°（炮身放平，长炮更横）；L3_coilgun 枢轴 limits (-14, +32)
    （y 轴：正=压低、负=抬高）→ 俯仰范围 俯角 10° .. 仰角 36°；几何不变（218 体素身管、方形装甲炮塔、双液压缸）。
  - L3 bbox 209×51×96 off[124,23,34]；slide = [-20.398, 0, -8.241]（沿 22° 炮轴向后 22 体素）；
    fx = {recoil 22, dir [0.92718,0,0.37461], muzzle [328.69,48,123.31], coil [203.52,48,72.74], 70ms / 830ms}。
  - 精灵/动画画幅 472×202（448 宽时炮口右余量只剩 3px → 加宽 24px，留白 L124/T5/R15/B17），锚点 (236,138)，仍 2×2 占地 cells=2。
  - 版本 3.18.0 → 3.19.0，并更新防御页签说明文案（俯仰范围 俯角 −10° ~ 仰角 36°）。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def apply_v319(s: str) -> str:
    # ---------- 1) 防御说明文案：放平长炮 + 俯角/仰角范围 ----------
    old_b = "v3.18 红警2 法国巨炮式：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 22°..52°。"
    new_b = "v3.19 红警2 法国巨炮式 · 放平长炮：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 俯角 10° ~ 仰角 36°（静置 22°）。"
    assert s.count(old_b) == 1, s.count(old_b)
    s = s.replace(old_b, new_b)

    # ---------- 2) 版本号 3.18.0 → 3.19.0（幂等：若前一步 revisions_v319_cursor 已把版本号提到 3.19.0 则只核验） ----------
    if "3.18.0" in s:
        n = s.count("3.18.0")
        assert n >= 6, n
        s = s.replace("3.18.0", "3.19.0")
    assert "3.18.0" not in s
    assert s.count("UNITS v3.19.0") >= 5 and "version: '3.19.0'" in s and "U.version = '3.19.0'" in s
    return s


if __name__ == "__main__":
    p = ROOT / "tactical_grid_v3.html"
    p.write_text(apply_v319(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v319 patched", p)
