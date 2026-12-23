#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 造型组加载器：按组导入全部 builder 模块（缺失的组忽略，便于分批开发）。"""
import importlib

_MODS = ["v3_b_core", "v3_b_support", "v3_b_defense", "v3_b_tech", "v3_b_econ"]
for _m in _MODS:
    try:
        importlib.import_module(_m)
    except ModuleNotFoundError as _e:  # pragma: no cover
        if _e.name != _m:
            raise