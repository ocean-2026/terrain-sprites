#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.17.0 补丁（挂在 build_units_game.py 第 29 步，叠在 v316 之后）：

  线圈巨炮「古斯塔夫式」重做（用户 12-26 反馈：「还是不好，建议炮管前后穿出，古斯塔夫巨炮也是我们参照的对象」+ 004零件.3mf）：
  - rig 重建（画布 W=240, L=96, H=146，仰角 36°）：162 体素身管一体横贯炮架 x66..228 —— 粗大炮尾（金铜绕组带 + 琥珀尾灯 + 顶部青灯条）
    从双颊板后方穿出，穿颊滑筒过双颊间隙，粗大复进套筒（青环）+ 中段（3 道青/紫线圈箍）+ 前段细身管 + 双室炮口制退器（紫电环 + 黑膛）；
    A 形双颊板加高到 z20..66（耳轴毂/齿弧 z=60）。
  - 精灵画幅 256 → **384 宽**（仍 2×2 占地 cells=2：底菱形半高 64，S 不变 → 物理尺寸与其它建筑同尺度），锚点 (192,163)，炮口/炮尾左右都留白不截断。
  - 展开动画 40 帧 + coilcannon / coilcannon_container 各 6 变体 + atlas/meta 由 render_units_game_sprites / render_unfold_game_frames 重渲。
  - 版本 3.16.0 → 3.17.0，并更新防御页签说明文案。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def apply_v317(s: str) -> str:
    def rep(old, new, tag):
        assert s.count(old) >= 1, (tag, s.count(old))
        return s.replace(old, new)

    # ---------- 1) 防御说明文案：写明古斯塔夫式前后穿出 ----------
    old_b = "防御建筑：电磁线圈巨炮（2×2 固定攻城炮 · 超远程 / 慢射速 / 高单发伤害）。只能由建造场生产其折叠集装箱（防御页签 → 线圈巨炮箱 → 10 s）→ 完工自动落在建造场周围 → 落地后选中按 D 展开。"
    new_b = "防御建筑：电磁线圈巨炮（2×2 固定攻城炮 · 超远程 / 慢射速 / 高单发伤害）。v3.17 古斯塔夫式：162 体素身管一体横贯炮架，粗大炮尾从双颊板后方穿出、细长炮口前伸，仰角 36°。只能由建造场生产其折叠集装箱（防御页签 → 线圈巨炮箱 → 10 s）→ 完工自动落在建造场周围 → 落地后选中按 D 展开。"
    assert s.count(old_b) == 1, s.count(old_b)
    s = s.replace(old_b, new_b)

    # ---------- 2) 版本号 3.16.0 → 3.17.0 ----------
    n = s.count("3.16.0")
    assert n >= 6, n
    s = s.replace("3.16.0", "3.17.0")
    assert s.count("UNITS v3.17.0") >= 5
    assert "version: '3.17.0'" in s
    return s


if __name__ == "__main__":
    p = ROOT / "tactical_grid_v3.html"
    t = p.read_text(encoding="utf-8")
    p.write_text(apply_v317(t), encoding="utf-8")
    print("v317 patched", p)
