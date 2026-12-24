#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阵营色掩码（team strip）：给 rig 记录「哪些 voxel 是阵营色（BL / BL_L / BL_D）」。

背景：build_*_rig.py 在 shade_surface() 之后会按顶面/阴面对 rgb 做乘性明暗，
精确 RGB (47,143,216) 等不再保留 → 游戏精灵管线 recolor_rig 的「精确 RGB 相等」换色会全部落空。
做法：在 shade_surface() 之前 capture(vol) 得到 uint8 掩码（1=BL 2=BL_L 3=BL_D），
export 后 write_strip() 把掩码写成 <part>_team.png（与 slices 同构的横向条带，R 通道 = 码值）。
load_rig 会读取它并挂到 vols[name]['team']；recolor_rig 依据码值按亮度比例换色（保留明暗）。
"""
import numpy as np
from PIL import Image

CODES = [(47, 143, 216), (74, 168, 236), (32, 99, 158)]      # 1=BL 2=BL_L 3=BL_D


def capture(v) -> np.ndarray:
    """必须在 shade_surface() 之前调用。"""
    t = np.zeros(v.occ.shape, np.uint8)
    for i, c in enumerate(CODES, 1):
        m = v.occ & (v.rgb[..., 0] == c[0]) & (v.rgb[..., 1] == c[1]) & (v.rgb[..., 2] == c[2])
        t[m] = i
    return t


def write_strip(out_dir, part: dict, team_full: np.ndarray) -> str:
    x0, y0, z0 = [int(round(float(a))) for a in part["offset"]]
    w, l, h = int(part["w"]), int(part["l"]), int(part["h"])
    sub = team_full[z0:z0 + h, y0:y0 + l, x0:x0 + w]
    assert sub.shape == (h, l, w), (sub.shape, (h, l, w))
    arr = np.zeros((l, w * h, 4), np.uint8)
    for z in range(h):
        arr[:, z * w:(z + 1) * w, 0] = sub[z]
        arr[:, z * w:(z + 1) * w, 3] = 255
    fn = f"{part['name']}_team.png"
    Image.fromarray(arr, "RGBA").save(out_dir / fn)
    return fn