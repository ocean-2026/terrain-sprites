#!/usr/bin/env python3
"""补给货箱（机械臂抓握演示里的被抓物）→ 单零件静态 rig（crate_rig）。

尺寸 13(x) × 11(y) × 12(z) 体素：橙色补给箱体 + 深色金属箍带 + 合金包角 + 黄黑警示底边 + 正面青色识别灯。
箱宽 11 与夹爪闭合角 ±10.8°（内侧指尖间距≈10.7）对应，正好被两指夹住。
"""
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME  # noqa: E402

OUT = HERE.parent / "rigs" / "crate_rig"
W, L, H = 13, 11, 12

BODY = (164, 116, 60)
BODY_HI = (188, 140, 78)
BODY_DK = (126, 86, 44)
FRAME = (52, 44, 38)
FRAME_L = (86, 74, 62)
ALLOY = (201, 208, 212)
STEEL_L = (150, 159, 168)
HAZ_Y = (230, 168, 46)
HAZ_K = (30, 30, 34)
CYAN = (79, 216, 232)
AMBER = (232, 163, 58)

v = VoxelVolume(W, L, H)
v.box(0, W - 1, 0, L - 1, 0, H - 1, BODY, material=MAT_SATIN)
# 顶盖亮面 + 十字捆扎带
v.box(1, W - 2, 1, L - 2, H - 1, H - 1, BODY_HI, material=MAT_SATIN)
v.box(4, 5, 0, L - 1, H - 1, H - 1, FRAME, material=MAT_MATTE)
v.box(8, 9, 0, L - 1, H - 1, H - 1, FRAME, material=MAT_MATTE)
v.box(0, W - 1, 5, 6, H - 1, H - 1, FRAME, material=MAT_MATTE)
# 底沿深色框
v.box(0, W - 1, 0, L - 1, 0, 0, FRAME, material=MAT_MATTE)
# 侧面水平箍带（z=2..3 与 z=8..9，仅外露表面）
occ = v.occ.copy()
m = np.zeros_like(occ)
m[:, :, 1:] |= ~occ[:, :, :-1]
m[:, :, :-1] |= ~occ[:, :, 1:]
m[:, 1:, :] |= ~occ[:, :-1, :]
m[:, :-1, :] |= ~occ[:, 1:, :]
m[:-1] |= ~occ[1:]
m &= occ
zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
band = ((zz == 2) | (zz == 3) | (zz == 8) | (zz == 9)) & (yy != 5) & (yy != 6)
v.rgb[m & band] = FRAME
v.rgb[m & (zz == 9) & band & (yy >= 5)] = FRAME_L
v.mat[m & band] = MAT_MATTE
# 竖包角（四个竖棱 + 顶部包角）
post = ((xx == 0) | (xx == W - 1)) & ((yy == 0) | (yy == L - 1)) & (zz >= 1)
v.rgb[m & post] = ALLOY
v.mat[m & post] = MAT_CHROME
v.rgb[m & ((xx == 0) | (xx == W - 1)) & ((yy == 0) | (yy == L - 1)) & (zz == 1)] = STEEL_L
# 正面（y = L-1）：青色识别灯 + 琥珀小灯；背面也对称一盏琥珀灯
v.box(6, 8, L - 1, L - 1, 5, 6, CYAN, emissive=True, material=MAT_MATTE)
v.box(2, 3, L - 1, L - 1, 5, 6, AMBER, emissive=True, material=MAT_MATTE)
v.box(6, 8, 0, 0, 5, 6, CYAN, emissive=True, material=MAT_MATTE)
# 左右侧（x=0 / x=W-1）琥珀小灯
v.box(0, 0, 4, 6, 5, 5, AMBER, emissive=True, material=MAT_MATTE)
v.box(W - 1, W - 1, 4, 6, 5, 5, AMBER, emissive=True, material=MAT_MATTE)
# 黄黑警示底边（z=1 一圈暴露面，斜条分组）
occ = v.occ.copy()
m2 = np.zeros_like(occ)
m2[:, :, 1:] |= ~occ[:, :, :-1]
m2[:, :, :-1] |= ~occ[:, :, 1:]
m2[:, 1:, :] |= ~occ[:, :-1, :]
m2[:, :-1, :] |= ~occ[:, 1:, :]
m2[:-1] |= ~occ[1:]
m2 &= occ
ring = (zz == 1) & m2
stripe = (((xx + yy) // 2) % 2) == 0
v.rgb[ring & stripe] = HAZ_Y
v.rgb[ring & ~stripe] = HAZ_K
v.emi[ring] = False
v.mat[ring] = MAT_SATIN
# 正面盖沿暗线
v.rgb[m & (yy == L - 1) & (zz == 7)] = BODY_DK
v.rgb[m & (yy == L - 1) & (zz == 4)] = BODY_DK

v.compute_cavity_ao(0.14)
v.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.93)
v.bevel_edges(1)

OUT.mkdir(parents=True, exist_ok=True)
part = export_part(v, OUT, "crate", pivot=(6.0, 5.0, 0.0), axis=None)
rig = write_rig_manifest(OUT, [part], (W, L, H))
print("crate rig:", rig, "vox", part["voxels"], "size", (part["w"], part["l"], part["h"]))