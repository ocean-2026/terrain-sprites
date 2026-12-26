#!/usr/bin/env python3
"""聚变激光塔（LASER TOWER）· 1×1 格固定式近防防御建筑 rig · 分层拆解版（5 层）· 按 DESIGN_STYLE v3.20.0 全新设计。

造型设定（母题：固态激光脉冲储能 → 导光柱 → 万向回转座 → 晶体聚焦光学头）：
  · L1_base     圆角混凝土基座 + 钢甲板 + 阵营蓝裙带（team 色位）+ 四角琥珀地灯 + 前缘 hazard 条；
  · L2_column   塔身立柱：钢灰装甲柱体 + 阵营蓝腰环 + 散热百叶 + 侧装甲板 + 后部爬梯；
  · L3_turntable 齿圈回转座：转盘齿圈 + 装甲座壳 + 后置琥珀信标；绕竖轴 yaw ±180°；
  · L4_emitter  万向光学头（parent L3）：脉冲腔 → 导光套筒 → 聚焦环 → 中央发光晶核 + 前透镜；
                绕耳轴俯仰 −10°..+32°（静置 18°）；
  · L5_details  侧置超级电容罐（青环带）+ 前侧控制柜（蓝面板条 + 青/琥珀指示灯）+ 线缆。

亮色系铝蓝/钢灰/合金白；发光 = 青（能量流动/晶核/冷却）+ 琥珀（警示/信标）；阵营色 BL/BL_L/BL_D
只落裙边、腰环、座壳识别条、颊板条、控制柜面板条（team_color.capture 在 shade 之前记录掩码）。
零件（5 层）：L1_base · L2_column · L3_turntable · L4_emitter · L5_details。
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

OUT = HERE.parent / "rigs" / "laser_tower_rig"
W, L, H = 64, 48, 96
CX, CY = 32.0, 24.0
PIVX, PIVZ = 32.0, 38.0          # 光学头耳轴（rig 坐标）
ELEV = 18.0                      # 光学头静置仰角（度）

# ---- 色板（亮色系铝蓝同族）----
AL_B = (150, 166, 184)
AL_BL = (178, 192, 208)
AL_L = (206, 216, 228)
AL_D = (116, 132, 152)
AL_DD = (82, 96, 114)
STEEL = (182, 190, 198)
STEEL_L = (228, 234, 240)
STEEL_D = (122, 130, 142)
CONC = (88, 96, 104)
CONC_L = (112, 120, 128)
CONC_D = (62, 70, 78)
DECK = (128, 136, 146)
CHAR = (56, 62, 72)
CHAR_L = (82, 90, 102)
GLASS = (22, 30, 40)
COIL_E = (64, 196, 244)         # 青能量
CY_L = (216, 248, 252)          # 晶核亮青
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


def rot_y(v, px, pz, deg):
    """把体积中 (x,z) 绕 (px,pz) 旋转 deg 度（x 正端抬高为 +deg）：逆映射最近邻取样，无空洞。"""
    out = VoxelVolume(v.W, v.L, v.H)
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    for x in range(v.W):
        for z in range(v.H):
            dx, dz = x - px, z - pz
            sx = int(round(px + dx * ca + dz * sa))
            sz = int(round(pz - dx * sa + dz * ca))
            if 0 <= sx < v.W and 0 <= sz < v.H:
                col = v.occ[sz, :, sx]
                if col.any():
                    out.occ[z, :, x] = col
                    out.rgb[z, col, x] = v.rgb[sz, col, sx]
                    out.emi[z, col, x] = v.emi[sz, col, sx]
                    out.mat[z, col, x] = v.mat[sz, col, sx]
    return out


# =============================================================================
# L1_base：48×48 圆角混凝土基座（z 0..9）+ 钢甲板 + 蓝裙带 + 四角琥珀地灯
# =============================================================================
def build_l1():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    # 混凝土底层 + 钢板甲板盘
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
    # 阵营蓝裙带（team 色位，r 18.4..20.0，z 2..4）
    band = (rr > 18.4) & (rr <= 20.0)
    for z in range(2, 5):
        v.occ[z][band] = True
        v.rgb[z][band] = BL if z == 3 else (BL_L if z == 4 else BL_D)
        v.mat[z][band] = MAT_SATIN
    # 甲板外缘刻度环
    ring = (rr > 15.6) & (rr <= 16.8)
    m = ring & (np.cos(np.arctan2(dy, dx) * 36) > 0.2)
    v.rgb[8][m] = AL_D
    # 四角琥珀地灯（45° 对角）
    for ang in (45, 135, 225, 315):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        lx, ly = int(round(CX + ux * 15.5)), int(round(CY + uy * 15.5))
        v.box(lx - 2, lx + 2, ly - 2, ly + 2, 8, 9, CHAR, material=MAT_SATIN)
        v.box(lx - 1, lx + 1, ly - 1, ly + 1, 9, 9, AMBER, emissive=True, material=MAT_GLASS)
    # 前缘 hazard 条（朝南 +y）
    hazard(v, 14, 50, 41, 43, 3, 5)
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L2_column：塔身立柱（z 10..31）+ 蓝腰环 + 散热百叶 + 侧装甲板 + 后爬梯
# =============================================================================
def build_l2():
    v = VoxelVolume(W, L, H)
    # 收分柱体：下粗上细
    v.cyl_z(CX, CY, 12.5, 10, 19, AL_B, material=MAT_SATIN)
    v.cyl_z(CX, CY, 10.5, 19, 29, AL_B, material=MAT_SATIN)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    # 阵营蓝腰环（team 色位，z 18..20）
    for z in range(18, 21):
        r_out = 12.5 if z <= 19 else 10.5
        m = (rr > r_out - 1.9) & (rr <= r_out)
        v.occ[z][m] = True
        v.rgb[z][m] = BL if z == 19 else (BL_L if z == 20 else BL_D)
        v.mat[z][m] = MAT_SATIN
    # 竖向加强肋（前后左右四条）
    for ang in (0, 90, 180, 270):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        rx, ry = CX + ux * 10.6, CY + uy * 10.6
        v.box(rx - 1.5, rx + 1.5, ry - 1.5, ry + 1.5, 12, 27, AL_D, material=MAT_SATIN)
    # 顶帽
    v.cyl_z(CX, CY, 14.0, 29, 31, AL_D, material=MAT_SATIN)
    v.cyl_z(CX, CY, 11.5, 31, 32, AL_BL, material=MAT_SATIN)
    # 前部散热百叶（朝 +y 面）
    for z in range(23, 28):
        v.box(28, 36, 33, 33, z, z, CHAR, material=MAT_MATTE)
    # 后部爬梯（朝 −y）
    v.box(24, 26, 11, 12, 12, 28, STEEL_D, material=MAT_SATIN)
    v.box(38, 40, 11, 12, 12, 28, STEEL_D, material=MAT_SATIN)
    for z in range(13, 28, 3):
        v.box(24, 40, 11, 12, z, z, STEEL_D, material=MAT_SATIN)
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L3_turntable：齿圈回转座（z 31..37）+ 座壳识别条 + 后置琥珀信标 · pivot z 绕竖轴
# =============================================================================
def build_l3():
    v = VoxelVolume(W, L, H)
    xs, ys = np.meshgrid(np.arange(W), np.arange(L), indexing="xy")
    dx, dy = xs - CX, ys - CY
    rr = np.hypot(dx, dy)
    aa = np.arctan2(dy, dx)
    # 齿圈（外缘 24 齿）
    v.cyl_z(CX, CY, 14.5, 31, 33, STEEL_D, material=MAT_SATIN)
    teeth = (rr > 13.2) & (rr <= 14.5) & (np.cos(aa * 24.0) > 0.35)
    for z in range(31, 33):
        v.occ[z] |= teeth
        v.rgb[z][teeth] = STEEL
        v.mat[z][teeth] = MAT_SATIN
    # 装甲座壳
    v.cyl_z(CX, CY, 11.5, 33, 36, AL_BL, material=MAT_SATIN)
    v.cyl_z(CX, CY, 9.5, 36, 37, AL_B, material=MAT_SATIN)
    # 座壳阵营蓝识别条（team 色位，z 33..35）
    strip = (rr > 10.2) & (rr <= 11.5)
    for z in range(33, 36):
        v.occ[z][strip] = True
        v.rgb[z][strip] = BL if z == 34 else BL_L
        v.mat[z][strip] = MAT_SATIN
    # 后置琥珀信标（−y）
    v.box(29, 35, 13, 15, 36, 37, CHAR, material=MAT_SATIN)
    v.box(30, 34, 13, 15, 37, 38, AMBER, emissive=True, material=MAT_GLASS)
    v._team = team_color.capture(v)
    finish(v)
    return v


# =============================================================================
# L4_emitter：万向光学头（水平建好，绕耳轴仰 18°）· parent L3_turntable · pivot y 俯仰
#   脉冲腔(x16..28 r7.5) → 导光套筒(x28..38 r7) → 聚焦环(x37..39 r8.2) → 前透镜/晶核(x39..43)
# =============================================================================
def build_l4():
    g = VoxelVolume(W, L, H)
    AZ, yc = PIVZ, CY
    # 耳轴颊板（左右）+ 铬帽
    for face in (18, 30):
        g.box(20, 36, face, face + 2, 32, 44, AL_D, material=MAT_SATIN)
        g.cyl_y(32, AZ, 4.0, face, face + 1, STEEL_L, material=MAT_CHROME)
    # 颊板阵营蓝条（team 色位）
    for face in (18, 32):
        g.box(24, 32, face, face, 36, 40, BL, material=MAT_SATIN)
    # 后脉冲腔
    g.cyl_x(yc, AZ, 7.5, 16, 28, AL_D, material=MAT_SATIN)
    g.cyl_x(yc, AZ, 8.0, 15, 16, STEEL_D, r_in=5.0, material=MAT_SATIN)
    g.box(15, 15, yc - 2, yc + 2, AZ - 2, AZ + 2, AMBER, emissive=True, material=MAT_GLASS)
    # 导光套筒（前伸）
    g.cyl_x(yc, AZ, 7.0, 28, 42, AL_BL, material=MAT_SATIN)
    # 聚焦环 + 内嵌青色发光衬环
    g.cyl_x(yc, AZ, 8.2, 41, 43, STEEL_L, r_in=5.6, material=MAT_CHROME)
    g.cyl_x(yc, AZ, 5.6, 41, 43, COIL_E, r_in=4.0, emissive=True, material=MAT_GLASS)
    # 前透镜 + 中央发光晶核
    g.cyl_x(yc, AZ, 5.2, 43, 47, GLASS, material=MAT_GLASS)
    g.cyl_x(yc, AZ, 2.8, 45, 47, CY_L, emissive=True, material=MAT_GLASS)
    # 顶部棱镜鳍 + 晶尖
    g.box(26, 34, 23, 25, 44, 50, AL_D, material=MAT_SATIN)
    g.box(29, 31, 23, 25, 50, 52, COIL_E, emissive=True, material=MAT_GLASS)
    # 炮口三向棱镜晶爪（上 / 左下 / 右下，青色发光）
    g.box(43, 44, yc - 1, yc + 1, AZ + 5, AZ + 7, COIL_E, emissive=True, material=MAT_GLASS)
    g.box(43, 44, yc - 6, yc - 5, AZ - 3, AZ - 1, COIL_E, emissive=True, material=MAT_GLASS)
    g.box(43, 44, yc + 5, yc + 6, AZ - 3, AZ - 1, COIL_E, emissive=True, material=MAT_GLASS)
    # 套筒两侧冷却管（青）
    g.tube((28, yc - 6, AZ + 3), (41, yc - 6, AZ + 3), 1.6, COIL_E, emissive=True, material=MAT_GLASS)
    g.tube((28, yc + 6, AZ + 3), (41, yc + 6, AZ + 3), 1.6, COIL_E, emissive=True, material=MAT_GLASS)
    g._team = team_color.capture(g)
    finish(g, wt=1.13, cs=0.82, ao=0.15, za=0.94)
    g2 = rot_y(g, PIVX, PIVZ, ELEV)
    g2._team = g._team
    return g2


# =============================================================================
# L5_details：侧置超级电容罐 + 前侧控制柜 + 线缆
# =============================================================================
def build_l5():
    v = VoxelVolume(W, L, H)
    # 超级电容罐（右侧 x 40..47）
    v.cyl_z(43.0, CY, 4.5, 9, 16, AL_BL, material=MAT_SATIN)
    v.cyl_z(43.0, CY, 4.7, 13, 14, COIL_E, emissive=True, material=MAT_GLASS)
    v.cyl_z(43.0, CY, 2.6, 16, 17, AL_D, material=MAT_SATIN)
    # 控制柜（前侧 +y）
    v.box(12, 22, 37, 43, 9, 18, CHAR_L, material=MAT_SATIN)
    v.box(12, 22, 43, 43, 10, 17, GLASS, material=MAT_GLASS)
    for k in range(3):
        v.box(14 + k * 3, 14 + k * 3, 43, 43, 12 + (k % 2) * 2, 13 + (k % 2) * 2,
              COIL_E if k != 2 else AMBER, emissive=True, material=MAT_GLASS)
    v.box(12, 22, 37, 43, 15, 16, BL, material=MAT_SATIN)     # 蓝面板条（team 色位）
    # 线缆：控制柜 → 立柱
    v.tube((18, 37, 11), (28, 29, 11), 1.8, RUBBER_HI, material=MAT_MATTE)
    v._team = team_color.capture(v)
    finish(v)
    return v


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    parts = []
    HINGE = {
        "L3_turntable": dict(pivot=(PIVX, CY, 34.0), axis="z", limits=(-180.0, 180.0)),
        "L4_emitter": dict(pivot=(PIVX, CY, PIVZ), axis="y", parent="L3_turntable",
                           limits=(-10.0, 32.0)),
    }
    for name, fn in [("L1_base", build_l1), ("L2_column", build_l2), ("L3_turntable", build_l3),
                     ("L4_emitter", build_l4), ("L5_details", build_l5)]:
        v = fn()
        p = export_part(v, OUT, name, **HINGE.get(name, {}))
        p["team"] = team_color.write_strip(OUT, p, v._team)
        parts.append(p)
        print(f"{name}: voxels {p['voxels']}  size {p['w']}x{p['l']}x{p['h']}  off {p['offset']}")
    rig = write_rig_manifest(OUT, parts, (W, L, H))

    # 开炮特效锚点：晶核/透镜在静置仰角下的世界坐标（相对耳轴）；激光后坐 ≈ 0
    rj = json.loads(rig.read_text())
    ca, sa = math.cos(math.radians(ELEV)), math.sin(math.radians(ELEV))
    core_dx = 45.0 - PIVX
    muz_dx = 47.0 - PIVX
    core = [PIVX + core_dx * ca, CY, PIVZ + core_dx * sa]
    muz = [PIVX + muz_dx * ca, CY, PIVZ + muz_dx * sa]
    rj["fx"] = {"axis": "slide", "recoil": 0, "dir": [ca, 0.0, sa],
                "muzzle": muz, "coil": core, "recoilMs": 70, "returnMs": 830}
    rig.write_text(json.dumps(rj, indent=2) + "\n", encoding="utf-8")

    html = build_rig_viewer(
        rig, OUT / "laser_tower_viewer.html",
        title="聚变激光塔 · 1×1 固定式近防塔 · 3D 分层查看器（可回转/俯仰/开炮）")
    print("rig ->", rig)
    print("viewer ->", html)


if __name__ == "__main__":
    main()
