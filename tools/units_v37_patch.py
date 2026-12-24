#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.7 补丁：三座全新能源建筑接入游戏（核聚变发电站 fusion_plant 4×4 / 约束环装置 confinement_ring 2×2 / 反物质发电站 antimatter_plant 4×4）。

在 build_units_game.py 中 apply_v36(s, R) 之后调用 apply_v37(s, rep, cut)。
改动点（全部断言唯一命中）：
  1) 短名表 V3_SHORT 补三条（BUILD 面板 / 说明框 / 选中条）
  2) 分类短码 BLD_CAT_SHORT 补 power: 'PWR'
  3) v3.6 运行时里的 FOG_R（视野半径）/ BLD_HP_MAX（血条上限）/ isBldType（建筑粗血条判定）补三座
  4) 版本号 → v3.7
"""
from __future__ import annotations


def apply_v37(s: str, rep=None, cut=None) -> str:
    """注意：不能借用 build_units_game.main 里的 rep 闭包（它改的是 main 的 s，本函数返回的旧 s 会把它覆盖掉），
    这里用本地 rep 操作本地 s，保证每处唯一命中断言。"""
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # 1) 短名
    rep("    yard_container: '建造场箱', printer_container: '打印厂箱',\n  };",
        "    yard_container: '建造场箱', printer_container: '打印厂箱',\n"
        "    fusion_plant: '聚变电站', confinement_ring: '约束环', antimatter_plant: '反物质站',\n  };", "v37-short")
    # 2) 分类短码
    rep("const BLD_CAT_SHORT = { defense: 'DEF', support: 'SUP', infrastructure: 'INFRA', logistics: 'LOG', economy: 'ECO', command: 'CMD', production: 'PROD', aviation: 'AIR' };",
        "const BLD_CAT_SHORT = { defense: 'DEF', support: 'SUP', infrastructure: 'INFRA', logistics: 'LOG', economy: 'ECO', command: 'CMD', production: 'PROD', aviation: 'AIR', power: 'PWR' };", "v37-cat")
    # 3) 迷雾视野半径（方案：约束环 4.5 / 聚变站 6.5 / 反物质站 7.0）
    rep("const FOG_R = { construction_yard: 7.5, printer_factory: 5, yard_container: 5.5, printer_container: 4, vehicle_factory: 6.5 };",
        "const FOG_R = { construction_yard: 7.5, printer_factory: 5, yard_container: 5.5, printer_container: 4, vehicle_factory: 6.5, fusion_plant: 6.5, confinement_ring: 4.5, antimatter_plant: 7.0 };", "v37-fogr")
    # 血量上限（方案：约束环 900 / 聚变站 2200 / 反物质站 2600）
    rep("const BLD_HP_MAX = { construction_yard: 2000, printer_factory: 1200, yard_container: 800, printer_container: 600, vehicle_factory: 1500 };",
        "const BLD_HP_MAX = { construction_yard: 2000, printer_factory: 1200, yard_container: 800, printer_container: 600, vehicle_factory: 1500, fusion_plant: 2200, confinement_ring: 900, antimatter_plant: 2600 };", "v37-hpmax")
    # 建筑（粗血条）判定
    rep("const isBldType = (t) => t === 'construction_yard' || t === 'printer_factory' || t === 'vehicle_factory';",
        "const isBldType = (t) => t === 'construction_yard' || t === 'printer_factory' || t === 'vehicle_factory' || t === 'fusion_plant' || t === 'confinement_ring' || t === 'antimatter_plant';", "v37-isbld")
    # 4) 版本
    s = s.replace("UNITS v3.6", "UNITS v3.7").replace("version: '3.6.0'", "version: '3.7.0'")
    return s