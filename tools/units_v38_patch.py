#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.8 补丁：三座能源建筑配备折叠集装箱形态 + 展开动画（fusion_container / ring_container / antimatter_container）。

在 build_units_game.py 中 apply_v37 之后调用 apply_v38(s)。自带本地 rep，只操作并返回自己的 s。
改动点（全部断言唯一命中）：
  1) UNFOLD_TYPES 追加三种集装箱（API / 校验用）
  2) V3_SHORT 追加三种集装箱中文短名
  3) 战争迷雾视野 FOG_R / 血条上限 BLD_HP_MAX 追加三种集装箱（展开后由建筑接管）
  4) 版本号 → v3.8
"""
from __future__ import annotations


def apply_v38(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # 1) 可展开集装箱类型
    rep("const UNFOLD_TYPES = ['yard_container', 'printer_container'];",
        "const UNFOLD_TYPES = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];",
        "v38-unfold-types")
    # 2) 短名
    rep("    fusion_plant: '聚变电站', confinement_ring: '约束环', antimatter_plant: '反物质站',\n  };",
        "    fusion_plant: '聚变电站', confinement_ring: '约束环', antimatter_plant: '反物质站',\n"
        "    fusion_container: '聚变站箱', ring_container: '约束环箱', antimatter_container: '反物质箱',\n  };",
        "v38-short")
    # 3) 视野半径 / 血条上限（集装箱同量级：聚变箱 5.5 / 1000，约束环箱 4.0 / 500，反物质箱 5.5 / 1100）
    rep("antimatter_plant: 7.0 };", "antimatter_plant: 7.0, fusion_container: 5.5, ring_container: 4.0, antimatter_container: 5.5 };",
        "v38-fogr")
    rep("antimatter_plant: 2600 };", "antimatter_plant: 2600, fusion_container: 1000, ring_container: 500, antimatter_container: 1100 };",
        "v38-hpmax")
    # 4) 版本
    s = s.replace("UNITS v3.7", "UNITS v3.8").replace("version: '3.7.0'", "version: '3.8.0'")
    return s