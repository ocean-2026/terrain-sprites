#!/usr/bin/env python3
"""可抓握机械臂 rig（units 计划：只保留机械臂，废除基地方案）。

在旧 arm_rig 的 base / upper / forearm 骨架上重做末端：
  base（脚座+肩铰）→ upper（大臂，肩铰）→ forearm（小臂，肘铰）→ wrist（腕座：腕铰圆筒 + 宽横梁轭架 + 左右指根销）
  → jaw_l / jaw_r（双指夹爪，各自绕 z 轴竖销开合，内侧面贴防滑胶垫）。
静止姿态各零件沿 +x 平放；闭合时左指 +角（向 +y 内收）、右指 −角（向 −y 内收），
夹爪朝下时两指自然挂在货箱左右两侧并夹紧。
"""
import math, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)

OUT = HERE.parent / "rigs" / "arm_grip_rig"
W, L, H = 112, 28, 36
CY = 14

DARK = (26, 32, 40)
GRAPH = (43, 49, 56)
STEEL_D = (74, 86, 100)
STEEL = (110, 122, 136)
STEEL_L = (150, 159, 168)
ALLOY = (201, 208, 212)
SEAM = (22, 27, 34)
CYAN = (79, 216, 232)
AMBER = (232, 163, 58)
HAZ_Y = (230, 168, 46)
HAZ_K = (28, 30, 34)
RUBBER = (24, 27, 33)
PAD = (34, 40, 50)


def exposed(vol):
    occ = vol.occ
    m = np.zeros_like(occ)
    m[:, :, 1:] |= ~occ[:, :, :-1]
    m[:, :, :-1] |= ~occ[:, :, 1:]
    m[:, 1:, :] |= ~occ[:, :-1, :]
    m[:, :-1, :] |= ~occ[:, 1:, :]
    m[:-1] |= ~occ[1:]
    return m & occ


def hazard(vol, x0, x1, period=4, y0=None, y1=None):
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]
    band = (xx >= x0) & (xx <= x1)
    if y0 is not None:
        band &= (yy >= y0) & (yy <= y1)
    ex = exposed(vol)
    stripe = (((xx + yy + zz) // 2) % (period // 2)) == 0
    m = band & ex
    vol.rgb[m & stripe] = HAZ_Y
    vol.rgb[m & ~stripe] = HAZ_K
    vol.emi[m] = False
    vol.mat[m] = MAT_SATIN


def seam_col(vol, col, xs):
    zz, yy, xx = np.mgrid[0:vol.H, 0:vol.L, 0:vol.W]
    ex = exposed(vol)
    m = ex & np.isin(xx, xs)
    vol.rgb[m] = col


# ============================================================
# 1) base：脚座 + 踝块 + 肩铰（沿用旧臂）
# ============================================================
b = VoxelVolume(W, L, H)
b.rrect_prism(3, 27, 3, 25, 0, 3, 5.0, STEEL_D, material=MAT_SATIN)
b.rrect_prism(6, 25, 6, 22, 4, 4, 3.0, STEEL, material=MAT_SATIN)
b.box(11, 24, 8, 20, 5, 10, STEEL, material=MAT_SATIN)
b.box(11, 24, 8, 20, 11, 12, GRAPH, material=MAT_SATIN)
hazard(b, 3, 9)
hazard(b, 21, 27)
b.cyl_y(18.0, 16.0, 6.0, 7, 21, GRAPH, material=MAT_SATIN)
b.cyl_y(18.0, 16.0, 6.0, 20, 21, STEEL_L, material=MAT_CHROME)
b.cyl_y(18.0, 16.0, 6.0, 7, 8, STEEL_L, material=MAT_CHROME)
b.cyl_y(18.0, 16.0, 2.4, 21, 22, CYAN, emissive=True, material=MAT_MATTE)
b.cyl_y(18.0, 16.0, 2.4, 6, 7, CYAN, emissive=True, material=MAT_MATTE)
b.box(12, 17, 24, 25, 1, 2, CYAN, emissive=True, material=MAT_MATTE)
b.box(12, 17, 2, 3, 1, 2, CYAN, emissive=True, material=MAT_MATTE)
for cx_, cy_ in [(5, 5), (25, 5), (5, 23), (25, 23)]:
    b.box(cx_ - 1, cx_ + 1, cy_ - 1, cy_ + 1, 4, 4, AMBER, emissive=True, material=MAT_MATTE)
# 基座前立板（增加「固定安装座」的感觉）
b.box(11, 24, 24, 26, 0, 6, GRAPH, material=MAT_SATIN)

# ============================================================
# 2) upper：大臂（肩铰 → 肘铰，静止沿 +x：x 18..48）
# ============================================================
u = VoxelVolume(W, L, H)
u.box(19, 48, 8, 19, 10, 21, STEEL, material=MAT_SATIN)
u.box(19, 21, 8, 19, 10, 21, GRAPH, material=MAT_SATIN)
u.box(46, 48, 8, 19, 10, 21, GRAPH, material=MAT_SATIN)
u.box(22, 45, 9, 18, 22, 22, STEEL_L, material=MAT_SATIN)
u.box(24, 32, 10, 17, 23, 23, STEEL_D, material=MAT_SATIN)
u.box(26, 30, 11, 13, 23, 23, CYAN, emissive=True, material=MAT_MATTE)
u.box(34, 37, 12, 15, 23, 23, AMBER, emissive=True, material=MAT_MATTE)
hazard(u, 38, 44)
seam_col(u, SEAM, [26, 33, 37])
u.box(23, 28, 8, 8, 14, 15, CYAN, emissive=True, material=MAT_MATTE)
u.box(23, 28, 19, 19, 14, 15, CYAN, emissive=True, material=MAT_MATTE)

# ============================================================
# 3) forearm：小臂（肘铰 → 腕铰，静止沿 +x：x 48..82）
# ============================================================
f = VoxelVolume(W, L, H)
f.box(49, 82, 9, 18, 11, 20, STEEL, material=MAT_SATIN)
f.box(49, 51, 9, 18, 11, 20, GRAPH, material=MAT_SATIN)
f.box(80, 82, 9, 18, 11, 20, GRAPH, material=MAT_SATIN)
f.box(52, 79, 11, 16, 21, 21, STEEL_L, material=MAT_SATIN)
f.box(56, 60, 12, 15, 22, 22, GRAPH, material=MAT_SATIN)
f.box(57, 59, 13, 14, 22, 22, CYAN, emissive=True, material=MAT_MATTE)
hazard(f, 68, 76)
seam_col(f, SEAM, [55, 64, 67])
f.box(61, 65, 9, 9, 14, 15, CYAN, emissive=True, material=MAT_MATTE)
f.box(61, 65, 18, 18, 14, 15, CYAN, emissive=True, material=MAT_MATTE)
# 腕端铰耳：上下两片耳板（夹住腕座圆筒）
f.box(79, 82, 9, 18, 21, 23, STEEL_D, material=MAT_SATIN)
f.box(79, 82, 9, 18, 8, 10, STEEL_D, material=MAT_SATIN)

# ============================================================
# 4) wrist：腕座（腕铰圆筒 + 宽横梁轭架 + 左右指根竖销）
# ============================================================
w = VoxelVolume(W, L, H)
# 腕铰圆筒（沿 y）
w.cyl_y(84.0, 16.0, 5.2, 8, 20, GRAPH, material=MAT_SATIN)
w.cyl_y(84.0, 16.0, 5.2, 19, 20, STEEL_L, material=MAT_CHROME)
w.cyl_y(84.0, 16.0, 5.2, 8, 9, STEEL_L, material=MAT_CHROME)
w.cyl_y(84.0, 16.0, 2.2, 20, 21, CYAN, emissive=True, material=MAT_MATTE)
w.cyl_y(84.0, 16.0, 2.2, 7, 8, CYAN, emissive=True, material=MAT_MATTE)
# 连接颈
w.box(86, 89, 10, 18, 12, 20, STEEL_D, material=MAT_SATIN)
# 宽横梁轭架（y 2..26）
w.box(89, 95, 2, 26, 11, 12, GRAPH, material=MAT_SATIN)          # 下沿
w.box(89, 95, 2, 26, 12, 20, STEEL, material=MAT_SATIN)          # 主体
w.box(89, 95, 3, 25, 20, 21, STEEL_L, material=MAT_SATIN)        # 顶盖亮板
w.box(89, 95, 2, 4, 12, 20, GRAPH, material=MAT_SATIN)           # 左端暗端
w.box(89, 95, 24, 26, 12, 20, GRAPH, material=MAT_SATIN)         # 右端暗端
hazard(w, 91, 93, y0=6, y1=11)
hazard(w, 91, 93, y0=17, y1=22)
# 左、右指根竖销（z 轴铰链）
w.cyl_z(94.5, 5.0, 3.4, 11, 21, STEEL_D, material=MAT_SATIN)
w.cyl_z(94.5, 23.0, 3.4, 11, 21, STEEL_D, material=MAT_SATIN)
w.box(93, 95, 4, 6, 21, 21, ALLOY, material=MAT_CHROME)          # 左销顶帽
w.box(93, 95, 22, 24, 21, 21, ALLOY, material=MAT_CHROME)        # 右销顶帽
# 中部传感窗（青色）与两侧琥珀状态灯
w.box(92, 94, 12, 16, 14, 18, CYAN, emissive=True, material=MAT_MATTE)
w.box(94, 95, 12, 16, 15, 16, ALLOY, material=MAT_CHROME)        # 镜头上沿亮箍
w.box(92, 94, 8, 10, 16, 17, AMBER, emissive=True, material=MAT_MATTE)
w.box(92, 94, 18, 20, 16, 17, AMBER, emissive=True, material=MAT_MATTE)
# 顶面设备小盒
w.box(90, 94, 11, 17, 22, 22, STEEL_D, material=MAT_SATIN)
w.box(91, 93, 13, 15, 22, 22, CYAN, emissive=True, material=MAT_MATTE)

# ============================================================
# 5) jaw_l / jaw_r：左右夹指（静止沿 +x：x 94..109；绕 z 轴竖销开合）
#    jaw_l y 3..6（枢轴 y=5），jaw_r 为镜像 y 22..25（枢轴 y=23）
# ============================================================
def build_jaw(mirror: bool):
    j = VoxelVolume(W, L, H)
    def yy(a, c):
        return (28 - c, 28 - a) if mirror else (a, c)
    y0, y1 = yy(3, 6)
    # 指根 / 指身 / 指节（略收窄）
    j.box(95, 100, y0, y1, 12, 20, STEEL, material=MAT_SATIN)
    j.box(100, 105, y0, y1, 12, 20, STEEL_L, material=MAT_SATIN)
    j.box(105, 108, y0, y1, 13, 19, STEEL_L, material=MAT_SATIN)
    j.box(108, 109, y0, y1, 14, 18, ALLOY, material=MAT_CHROME)
    # 内侧面防滑胶垫（朝向中线的 y 边）
    if mirror:
        j.box(100, 109, 22, 22, 14, 18, RUBBER, material=MAT_MATTE)   # y=22 是内侧
        j.box(96, 100, 22, 22, 13, 19, PAD, material=MAT_MATTE)
        j.box(105, 108, 22, 22, 15, 17, PAD, material=MAT_MATTE)
    else:
        j.box(100, 109, 6, 6, 14, 18, RUBBER, material=MAT_MATTE)     # y=6 是内侧
        j.box(96, 100, 6, 6, 13, 19, PAD, material=MAT_MATTE)
        j.box(105, 108, 6, 6, 15, 17, PAD, material=MAT_MATTE)
    # 加强脊（顶面亮条）与侧面青色灯线
    j.box(96, 106, y0 + 1, y1 - 1, 21, 21, STEEL_D, material=MAT_SATIN)
    j.box(97, 104, y0, y0, 16, 17, CYAN, emissive=True, material=MAT_MATTE)   # 外侧面灯线
    # 指尖琥珀灯
    j.box(107, 108, y0, y0, 14, 15, AMBER, emissive=True, material=MAT_MATTE)
    j.box(107, 108, y0, y0, 17, 18, AMBER, emissive=True, material=MAT_MATTE)
    # 指根黄黑警示条
    hazard(j, 95, 96)
    return j


jl = build_jaw(False)
jr = build_jaw(True)

# ============================================================
# 明暗 + 导出
# ============================================================
for vol in (b, u, f, w, jl, jr):
    vol.compute_cavity_ao(0.14)
    vol.shade_surface(warm_top=1.12, cool_shadow=0.80, z_ao_min=0.93)
    vol.bevel_edges(1)

OUT.mkdir(parents=True, exist_ok=True)
SH = (18.0, float(CY), 16.0)          # 肩铰
EL = (48.0, float(CY), 16.0)          # 肘铰
WR = (82.0, float(CY), 16.0)          # 腕铰
PIV_L = (94.0, 5.0, 16.0)             # 左指竖销
PIV_R = (94.0, 23.0, 16.0)            # 右指竖销
TH1, TH2, TH3 = -55.0, 85.0, 25.0     # 展示用默认姿态（抬臂、屈肘、腕微屈）
JAW_OPEN_L, JAW_OPEN_R = -8.0, 8.0    # 默认微张

parts = [
    export_part(b, OUT, "base", pivot=(15.0, float(CY), 0.0), axis="z", limits=(-180.0, 180.0), initial_angle=0.0),
    export_part(u, OUT, "upper", pivot=SH, axis="y", parent="base", limits=(-130.0, 70.0), initial_angle=TH1),
    export_part(f, OUT, "forearm", pivot=EL, axis="y", parent="upper", limits=(-15.0, 140.0), initial_angle=TH2),
    export_part(w, OUT, "wrist", pivot=WR, axis="y", parent="forearm", limits=(-170.0, 170.0), initial_angle=TH3),
    export_part(jl, OUT, "jaw_l", pivot=PIV_L, axis="z", parent="wrist", limits=(-22.0, 34.0), initial_angle=JAW_OPEN_L),
    export_part(jr, OUT, "jaw_r", pivot=PIV_R, axis="z", parent="wrist", limits=(-34.0, 22.0), initial_angle=JAW_OPEN_R),
]
rig = write_rig_manifest(OUT, parts, (W, L, H))
print("gripper arm rig:", rig)
for p in parts:
    print("  %-8s off %s size %s pivot %s vox %d" % (p["name"], p["offset"], (p["w"], p["l"], p["h"]), p["pivot"], p["voxels"]))

# 校验：夹爪朝下（总角 90°）时，指尖内侧面到中线（y=14）的距离
def y_inner_tip(angle_deg, mirror):
    a = math.radians(angle_deg)
    dx, dy = 14.0, (1.0 if not mirror else -1.0)   # 指尖 dx=14；内侧 dy=±1（相对枢轴 y=5/23）
    ny = math.sin(a) * dx + math.cos(a) * dy
    base_y = 23.0 if mirror else 5.0
    return base_y + ny, abs(base_y + ny - 14.0)

for deg in (-16, -8, 0, 6, 10.5, 14):
    yl, dl = y_inner_tip(deg, False)
    yr, dr = y_inner_tip(-deg, True)
    print("  jaw ±%.1f° -> 内侧指尖 y_l=%.2f y_r=%.2f  gap=%.2f vox" % (deg, yl, yr, dr + dl))