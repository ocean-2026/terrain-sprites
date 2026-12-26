#!/usr/bin/env python3
"""棱镜中继塔（PRISM TOWER）· 1×1 格固定式光中继防御建筑 rig · 分层拆解版（5 层）· 按 DESIGN_STYLE v3.20.0 设计。

造型设定（母题：受光透镜 → 集光环 → 立方结晶簇 → 顶部晶冠；接收并中继激光塔发来的光束）：
  · L1_base      圆角混凝土基座 + 钢甲板 + 阵营蓝裙带（team 色位）+ 四角琥珀地灯 + 前缘 hazard 条；
  · L2_column    高瘦柱座：收分装甲柱体 + 阵营蓝腰环 + 加强肋 + 散热百叶；
  · L3_saddle    头部承托座（静态，不可回转）；
  · L4_crystal  立方结晶头（静态，不可俯仰）：肩部装甲 + 集光环 + 阶梯立方晶簇 + 后侧受光透镜；
  · L5_details  侧置储能电容罐（青环带）+ 前侧控制柜（蓝面板条 + 青/琥珀指示灯）+ 线缆。

本版无活动铰链（旋转/俯仰均已去掉）；发光 = 青（立方晶簇/集光环/受光透镜/侧晶）+ 琥珀信标；
阵营色 BL/BL_L/BL_D 只落裙边、腰环、座壳识别条、肩甲条、控制柜面板条（capture 在 shade 之前记录掩码）。
零件（5 层）：L1_base · L2_column · L3_saddle · L4_crystal · L5_details。
"""
import math, sys, json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
REF = Path("/home/user/.doubao/agent_mode/workspace/.sessions/38462045330075906/agents/m_0cwrUAk40in/ref/terrain-sprites/concept_ai_v3/units/stack")
sys.path.insert(0, str(REF / "tools"))
sys.path.insert(0, str(REF))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, build_rig_viewer,
    MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)
import team_color  # noqa: E402

OUT = HERE.parent / "rigs" / "prism_tower_rig"
W, L, H = 64, 48, 108
CX, CY = 32.0, 24.0

# ---- 色板（亮色系铝蓝同族）----
AL_B = (150, 166, 184)
AL_BL = (178, 192, 208)
AL_L = (206, 216, 228)
AL_D = (116, 132, 152)
STEEL = (182, 190, 198)
STEEL_L = (228, 234, 240)
STEEL_D = (122, 130, 142)
CONC = (88, 96, 104)
CONC_D = (62, 70, 78)
DECK = (128, 136, 146)
CHAR = (56, 62, 72)
CHAR_L = (82, 90, 102)
GLASS = (22, 30, 40)
COIL_E = (64, 196, 244)         # 青能量
CY_L = (216, 248, 252)          # 折射晶体亮青
AMBER = (250, 182, 66)
RUBBER = (34, 36, 42)
RUBBER_HI = (70, 74, 84)
BL, BL_L, BL_D = (47, 143, 216), (74, 168, 236), (32, 99, 158)
HY, HK = (232, 176, 48), (28, 30, 34)


def finish(v, wt=1.12, cs=0.80, ao=0.16, za=0.92):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    return v


def hazard(v, x0, x1, y0, y1, z0, z1, period=4):
    x0, x1, y0, y1, z0, z1 = int(x0), int(x1), int(y0), int(y1), int(z0), int(z1)
    for x in range(x0, x1 + 1):
        c = HY if ((x // (period // 2)) % 2 == 0) else HK
        for z in range(z0, z1 + 1):
            for y in (y0, y1):
                if 0 <= z < v.H and 0 <= x < v.W and 0 <= y < v.L and v.occ[z, y, x]:
                    v.rgb[z, y, x] = c
                    v.mat[z, y, x] = MAT_SATIN


# =============================================================================
# L1_base：48×48 圆角混凝土基座（z 0..9）+ 钢甲板 + 蓝裙带 + 四角琥珀地灯
# =============================================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    for z in range(0, 6):
        m = rr <= 20.0
        v.occ[z][m] = True
        v.rgb[z][m] = CONC if z >= 2 else CONC_D
        v.mat[z][m] = MAT_MATTE
    for z in range(6, 9):
        m = rr <= 17.5
        v.occ[z][m] = True
        v.rgb[z][m] = DECK if z == 8 else STEEL_D
        v.mat[z][m] = MAT_SATIN
    band = (rr > 18.4) & (rr <= 20.0)
    for z in range(2, 5):
        v.occ[z][band] = True
        v.rgb[z][band] = BL if z == 3 else (BL_L if z == 4 else BL_D)
        v.mat[z][band] = MAT_SATIN
    ring = (rr > 15.6) & (rr <= 16.8)
    m = ring & (np.cos(np.arctan2(dy, dx) * 36) > 0.2)
    v.rgb[8][m] = AL_D
    for ang in (45, 135, 225, 315):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        lx, ly = int(round(CX + ux * 15.5)), int(round(CY + uy * 15.5))
        v.box(lx - 2, lx + 2, ly - 2, ly + 2, 8, 9, CHAR, material=MAT_SATIN)
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 9, 9, AMBER, emissive=True, material=MAT_GLASS)
    hazard(v, 14, 50, 41, 43, 3, 5)
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L2_column：高瘦柱座（z 10..56）+ 蓝腰环 + 加强肋 + 散热百叶
# =============================================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    v.cyl_z(CX, CY, 12.0, 10, 26, AL_B, material=MAT_SATIN)
    v.cyl_z(CX, CY, 10.0, 26, 56, AL_B, material=MAT_SATIN)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    for z in range(30, 33):
        r_out = 12.0 if z <= 30 else 10.0
        m = (rr > r_out - 1.9) & (rr <= r_out)
        v.occ[z][m] = True
        v.rgb[z][m] = BL if z == 31 else (BL_L if z == 32 else BL_D)
        v.mat[z][m] = MAT_SATIN
    for ang in (0, 90, 180, 270):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        rx, ry = CX + ux * 10.0, CY + uy * 10.0
        v.box(rx - 1.5, rx + 1.5, ry - 1.5, ry + 1.5, 12, 54, AL_D, material=MAT_SATIN)
    v.cyl_z(CX, CY, 13.0, 56, 57, AL_D, material=MAT_SATIN)
    for z in range(48, 54):
        v.box(28, 36, 33, 33, z, z, CHAR, material=MAT_MATTE)
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L3_saddle：头部承托座（静态，不可回转）
# =============================================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    v.cyl_z(CX, CY, 12.0, 58, 59, STEEL_D, material=MAT_SATIN)
    v.cyl_z(CX, CY, 10.0, 59, 60, AL_BL, material=MAT_SATIN)
    strip = (rr > 8.7) & (rr <= 10.0)
    for z in range(59, 60):
        v.occ[z][strip] = True
        v.rgb[z][strip] = BL_L
        v.mat[z][strip] = MAT_SATIN
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L4_crystal：立方结晶头（静态，不可俯仰）· 肩部装甲 + 集光环 + 阶梯立方晶簇 + 后侧受光透镜
# =============================================================================
def build_l4():
    g = VoxelVolume(W, L, H)
    yc = CY
    # 肩部装甲（左右）
    for face in (18, 30):
        g.box(20, 36, face, face + 2, 60, 66, AL_D, material=MAT_SATIN)
    # 肩甲阵营蓝条（team 色位）
    for face in (18, 32):
        g.box(24, 32, face, face, 62, 65, BL, material=MAT_SATIN)
    # 集光环（托住晶体根部）
    g.cyl_z(32, yc, 7.0, 60, 61, AL_D, material=MAT_SATIN)
    g.cyl_z(32, yc, 5.4, 60, 61, COIL_E, r_in=3.6, emissive=True, material=MAT_GLASS)
    # 阶梯立方晶簇：基座块 → 主立方 → 顶冠立方
    g.box(28, 35, yc - 4, yc + 3, 62, 65, CY_L, emissive=True, material=MAT_GLASS)
    g.box(29, 34, yc - 3, yc + 2, 66, 77, CY_L, emissive=True, material=MAT_GLASS)
    g.box(30, 33, yc - 2, yc + 1, 78, 81, COIL_E, emissive=True, material=MAT_GLASS)
    # 侧立方小晶（120°/240°）
    for ang in (120, 240):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        px, py = 32 + ux * 5.2, yc + uy * 5.2
        g.box(px - 1.5, px + 1.5, py - 1.5, py + 1.5, 66, 71, COIL_E, emissive=True, material=MAT_GLASS)
    # 后侧受光透镜（朝 −x 接收入射光束）
    g.cyl_x(yc, 64, 4.6, 24, 26, GLASS, material=MAT_GLASS)
    g.cyl_x(yc, 64, 2.6, 25, 26, COIL_E, emissive=True, material=MAT_GLASS)
    g._team = team_color.capture(g)
    finish(g, wt=1.13, cs=0.82, ao=0.15, za=0.94)
    return g


# =============================================================================
# L5_details：侧置储能电容罐 + 前侧控制柜 + 线缆
# =============================================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    v.cyl_z(43.0, CY, 4.5, 9, 18, AL_BL, material=MAT_SATIN)
    v.cyl_z(43.0, CY, 4.7, 13, 14, COIL_E, emissive=True, material=MAT_GLASS)
    v.cyl_z(43.0, CY, 2.6, 18, 19, AL_D, material=MAT_SATIN)
    v.box(12, 22, 37, 43, 9, 20, CHAR_L, material=MAT_SATIN)
    v.box(12, 22, 43, 43, 10, 19, GLASS, material=MAT_GLASS)
    for k in range(3):
        v.box(14 + k * 3, 14 + k * 3, 43, 43, 12 + (k % 2) * 2, 13 + (k % 2) * 2,
              COIL_E if k != 2 else AMBER, emissive=True, material=MAT_GLASS)
    v.box(12, 22, 37, 43, 17, 18, BL, material=MAT_SATIN)
    v.tube((18, 37, 11), (28, 29, 11), 1.8, RUBBER_HI, material=MAT_MATTE)
    v._team = team_color.capture(v)
    finish(v)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    for name, fn in [("L1_base", build_l1), ("L2_column", build_l2), ("L3_saddle", build_l3),
                     ("L4_crystal", build_l4), ("L5_details", build_l5)]:
        v = fn()
        p = export_part(v, OUT, name)
        p["team"] = team_color.write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))

    # 中继充能特效锚点：立方晶簇中心 / 顶部晶冠（静态直立，竖直向上）
    rj = json.loads(rig.read_text())
    core = [CX, CY, 70.0]
    muz = [CX, CY, 81.0]
    rj["fx"] = {"axis": "slide", "recoil": 0, "dir": [0.0, 0.0, 1.0],
                "muzzle": muz, "coil": core, "recoilMs": 70, "returnMs": 830}
    rig.write_text(json.dumps(rj, indent=2) + "\n", encoding="utf-8")

    html = build_rig_viewer(
        rig, OUT / "prism_tower_viewer.html",
        title="棱镜中继塔 · 1×1 光束中继塔（立方结晶·静态）· 3D 分层查看器（充能）")
    print("rig ->", rig)
    print("viewer ->", html)


if __name__ == "__main__":
    main()
