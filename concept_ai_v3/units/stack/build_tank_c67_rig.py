#!/usr/bin/env python3
"""C-67「卡戎」曲率突击坦克（欧洲风格 · 无炮塔 · 高车体 · 全包裹侧裙 · 战斗要塞式）→ 精灵切片 sprite-stacking rig。

设计要点（按用户 2026-12-25 概念稿落 voxel）：
  · 整体：无炮塔、高大方正车体（高 ≈ 3 m 级、宽 ≈ 5 m、长 ≈ 10 m），平坦装甲甲板 + 可回转小型任务舱，
    视觉 = 红警「战斗要塞」的欧洲高科技版（移动装甲堡垒）。灰蓝 / 炭黑低对比数码迷彩，边缘锐利、厚重干净。
  · 全包裹侧裙（x 6..172, z 4..43，左右外侧整片 + 前/后包角）：多块大尺寸装甲板（12 段）、快速检修盖、
    吊装环、嵌入式传感器窗口（青色）、近防拦截弹发射口（3×2 暗格 + 琥珀点）；无油桶 / 铆钉 / 杂物。
  · 车尾曲率场环：嵌在尾部隆起围壳（x 2..46, z 46..58）内 —— 外圈磁屏蔽装甲环（22.5° 分段）、
    内圈暗色场线圈（16 段暗蓝分段灯带 emissive）、中心暗色轮毂；外侧整圈 4 块可抛弃牺牲式缓冲壳
    （buffer_t/b/l/r，薄装甲瓦 11.25° 分块，Explode 可逐块分离）；围壳顶液冷散热百叶（冷蓝辉光缝）；
    车尾两侧定向等离子泄放口（紫蓝 emissive）+ 热迹抑制格栅；车尾 4 角琥珀「退泡禁区」警示灯。
  · 武器：车首中央**嵌入式电磁炮**（细长炮管 x 150..183 从首上矩形开口伸出，根部与车体融合，
    分段冷却套 + 磁屏蔽箍 + 导轨辉光 + 炮口消焰框架，可小俯仰 gun 轴 y −6..+12°）；
    车顶中央偏前**可回转任务舱 pod**（扁平、行军收平不形成炮塔：光电窗口 / 激光测距 / 卫星通信 /
    近防拦截弹箱 / 小型相控阵）。
  · 四角：液压锚桩 ×4（anchor_fl/fr/rl/rr，跃迁前落地锁地；rig 中为独立零件，可在 Explode 拆出）。
  · 亮色系：主装甲亮灰蓝 CD_B(132,152,170) / CD_BL(160,178,194)，炭黑只做数码迷彩块与格栅；
    阵营色克制：仅灯带（琥珀 / 冷蓝 / 紫蓝）、细白编号「C-67」与三叉渡舟徽（paint_side）。

零件（18）：hull · gun(y, −8..+10°，改型：偏左短反步兵机枪) · pod(z, ±180°) · ring(x, ±360°) ·
  buffer_t / buffer_b / buffer_l / buffer_r · track_l / track_r ·
  sprocket_front_l / sprocket_rear_l / sprocket_front_r / sprocket_rear_r (y, ±180°) · anchor_fl / fr / rl / rr
车头朝 +x，几何按旧坐标 y=CY(49.5)/L=100 编写，导出时统一经 widen() 沿 y 加宽到 L_OUT=124
（体素中心映射，关于中线严格对称；所有 pivot 用 PY() 换算）。画布 200×124×78：车体 174×124 ≈ 10 m : 7.4 m。
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
sys.path.insert(0, str(HERE))
from articulate import (  # noqa: E402
    VoxelVolume, export_part, write_rig_manifest, MAT_MATTE, MAT_SATIN, MAT_CHROME, MAT_GLASS,
)
from tank_helpers import (  # noqa: E402
    exposed, hazard, paint_side, paint_front, dot_top, text_mask, track_vol, sprocket_vol,
)

OUT = HERE.parent / "rigs" / "tank_c67_rig"
W, L, H = 200, 100, 78          # 几何坐标系（旧宽度 100）
L_OUT = 124                     # 导出宽度：再放宽一档 100 → 124（+24%，约 7.4 m）
_KW = L_OUT / float(L)
CY = 49.5
_CY_OUT = (L_OUT - 1) / 2.0     # 61.5


def PY(y):
    """旧 y 坐标 → 加宽后导出坐标（对称中心映射；旧中心 49.5 → 61.5）。"""
    return _CY_OUT + (y - CY) * _KW


def widen(v):
    """沿 y 加宽到 L_OUT（目标行→源行最近邻取样：只复制行不插值，无空洞；round(a)+round(99-a)=99 严格镜像对称）。"""
    v2 = VoxelVolume(v.W, L_OUT, v.H)
    for yn in range(L_OUT):
        yo = int(round((yn - _CY_OUT) / _KW + CY))
        yo = max(0, min(v.L - 1, yo))
        v2.occ[:, yn, :] = v.occ[:, yo, :]
        v2.rgb[:, yn, :] = v.rgb[:, yo, :]
        v2.emi[:, yn, :] = v.emi[:, yo, :]
        v2.mat[:, yn, :] = v.mat[:, yo, :]
    return v2


def chamfer_plan(v, x0, x1, y0, y1, R):
    """把体素体积的四个竖直棱角按平面圆角半径 R 砍掉（圆角柱面：dx²+dy² > R² 的角区体素清除）。"""
    H, L, W = v.occ.shape
    xs = np.arange(W, dtype=np.float32)
    ys = np.arange(L, dtype=np.float32)
    dx = np.maximum(np.maximum(x0 + R - xs, xs - (x1 - R)), 0.0)
    dy = np.maximum(np.maximum(y0 + R - ys, ys - (y1 - R)), 0.0)
    cut = ((dx[None, :] ** 2 + dy[:, None] ** 2) > (R * R + 0.5)) & (dx[None, :] > 0) & (dy[:, None] > 0)
    m = cut[None, :, :] & v.occ
    v.occ[m] = False
    v.emi[m] = False
    v.mat[m] = MAT_MATTE


BRASS = (206, 176, 88)          # 机枪弹链黄铜
TARP = (94, 106, 100)           # 帆布 / 防水布卷
TARP_D = (64, 76, 72)           # 帆布暗折 / 捆带
WOOD = (116, 96, 70)            # 木箱 / 圆木
WOOD_L = (140, 120, 92)         # 木头受光面
WOOD_D = (80, 66, 48)           # 木板缝 / 年轮暗
JERRY = (88, 100, 84)           # 帆布油桶（橄榄）
JERRY_D = (62, 72, 60)
GUNM = (58, 64, 74)             # 机枪机匣深枪钢
GUNM_L = (88, 96, 108)

# ---------------- 亮色系「灰蓝 / 炭黑」数码迷彩家族（比苏联铝蓝略冷、更干净） ----------------
CD_B = (132, 152, 170)       # 亮灰蓝主装甲
CD_BL = (160, 178, 194)      # 受光灰蓝
CD_L = (176, 192, 206)       # 高光折边
CD_D = (100, 120, 138)       # 暗灰蓝
CD_DD = (68, 84, 100)        # 阴影腔体
CHAR = (56, 62, 72)          # 炭黑（数码迷彩块 / 格栅）
CHAR_L = (80, 88, 100)
SLATE = (88, 104, 120)
STEEL = (172, 180, 188)
STEEL_L = (210, 216, 222)
STEEL_D = (116, 124, 134)
GLASS = (22, 30, 40)
DARK = (16, 20, 24)
RUBBER = (34, 36, 42)
RUBBER_HI = (66, 70, 80)
LINK = (60, 64, 72)
RING_D = (30, 40, 66)        # 场线圈暗色底
RING_E = (104, 156, 240)     # 分段灯带（亮）
RING_E2 = (52, 84, 150)      # 分段灯带（未点亮 / 暗段）
RING_G = (70, 104, 168)      # 顶部液冷散热百叶辉光缝
AMBER = (250, 182, 66)       # 退泡禁区警示灯 / 传感器点（emissive）
PLASMA = (188, 138, 252)     # 定向等离子泄放口（emissive）
CYAN = (98, 212, 240)        # 传感器窗口 / 炮管导轨辉光（emissive）
LAMP = (252, 244, 220)       # 前照灯
WHITE_PAINT = (214, 222, 230)  # 模板喷字（C-67）
BUFA = (182, 196, 208)       # 牺牲式缓冲壳瓦（亮）
BUFB = (150, 166, 182)       # 缓冲壳瓦（暗）
BUF_HI = (208, 218, 226)
RUST = (138, 86, 56)

TCOL = {
    "link": LINK, "rubber": RUBBER, "rubber_hi": RUBBER_HI,
    "steel_d": STEEL_D, "steel_l": STEEL_L, "edge": (86, 92, 100),
    "dark_wheel": (40, 44, 50), "ring": (104, 112, 122), "cap": CYAN,
    "MAT_MATTE": MAT_MATTE, "MAT_SATIN": MAT_SATIN, "MAT_CHROME": MAT_CHROME,
}

# 渡舟三叉戟（卡戎 = 冥河摆渡者）：9×11 像素徽
FERRY_MASK = np.array([[c == "#" for c in r] for r in [
    "#...#...#",
    ".#..#..#.",
    "..#.#.#..",
    "...###...",
    "....#....",
    "#########",
    "....#....",
    "....#....",
    "....#....",
    "...#.#...",
    "..#...#..",
]], dtype=bool)


def finish(v, wt=1.13, cs=0.82, ao=0.15, za=0.95):
    v.compute_cavity_ao(ao)
    v.shade_surface(warm_top=wt, cool_shadow=cs, z_ao_min=za)
    v.bevel_edges(1)
    return v


def face_rect(h, face, x0, x1, z0, z1, col, emi=None, mat=None):
    """在侧面最外层（y=face 且该处有 voxel）涂一块矩形：数码迷彩块 / 面板细节。"""
    for z in range(z0, z1 + 1):
        for x in range(x0, x1 + 1):
            if 0 <= z < h.H and 0 <= x < h.W and h.occ[z, face, x]:
                h.rgb[z, face, x] = col
                if emi is not None:
                    h.emi[z, face, x] = bool(emi)
                if mat is not None:
                    h.mat[z, face, x] = mat


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    TRK_X0, TRK_X1, TRK_ZC = 8, 162, 10.5
    TRK_RO, TRK_RI = 9.6, 6.6

    # =====================================================================
    # A. 车体 hull（高大方正战斗要塞底盘 + 全包裹侧裙 + 尾部场环围壳）
    # =====================================================================
    h = VoxelVolume(W, L, H)
    # A1. 车腹托带舱（两履带之间）
    h.box(14, 158, 32, 67, 8, 19, CD_DD, material=MAT_MATTE)
    h.rrect_prism(10, 162, 30, 69, 10, 21, 5.0, CD_D, taper_bottom=2.0, material=MAT_SATIN)
    # 车腹外圈托板：随车身大圆角收边（封住圆角下方空腔，不再露黑洞）
    h.rrect_prism(8, 166, 6, 91, 11, 17, 10.0, CD_D, taper_bottom=2.0, material=MAT_SATIN)

    # A2. 宽体高大方正主壳体（x 6..172, y 2..97, z 18..46）
    h.rrect_prism(6, 172, 2, 97, 18, 46, 22.0, CD_B, taper_bottom=3.4, taper_top=3.0, material=MAT_SATIN)
    # 侧面上缘折边亮线（z 45）
    for side_y in (2, 97):
        for x in range(8, 171):
            if h.occ[45, side_y, x]:
                h.rgb[45, side_y, x] = CD_BL
            if h.occ[18, side_y, x]:
                h.rgb[18, side_y, x] = CD_D

    # A3. 车首：下首板（小倾角）+ 首上大倾角箭簇（z 30..46 逐层后收）
    h.rrect_prism(160, 173, 8, 91, 17, 29, 16.0, CD_D, taper_bottom=2.8, material=MAT_SATIN)
    h.rrect_prism(160, 172, 10, 89, 5, 18, 15.0, CD_D, taper_bottom=4.0, material=MAT_SATIN)   # 前下首补板（最低段，封住前视缺口）
    for yy_ in range(14, 86, 8):                                       # 前下首竖向加强肋 + 亮棱
        h.box(172, 172, yy_, yy_ + 1, 6, 17, CD_B, material=MAT_SATIN)
    h.box(166, 172, 48, 51, 6, 18, CD_BL, material=MAT_SATIN)          # 前下首中央牵引/吊装梁
    for z in range(30, 46):
        t = (z - 30) / 15.0
        xf = 174.0 - 1.04 * (z - 30)
        hw = 46.0 - 5.2 * t
        h.rrect_prism(142, xf, CY - hw, CY + hw, z, z, 6.0, CD_BL if z >= 37 else CD_B, material=MAT_SATIN)
    for z in range(31, 46):                                   # 首上中脊亮线 + 两侧折棱
        xf = min(W - 1, int(round(174.0 - 1.04 * (z - 30))))
        for yy_ in (int(CY) - 1, int(CY) + 1):
            if h.occ[z, yy_, xf]:
                h.rgb[z, yy_, xf] = CD_L
        for yy_ in (int(CY) - 24, int(CY) + 24):
            if h.occ[z, yy_, xf]:
                h.rgb[z, yy_, xf] = CD_D
    # 首上两侧数码迷彩块（炭黑）
    for zz_, xx_, ww_, hh_ in ((33, 150, 7, 3), (38, 143, 6, 3), (41, 148, 5, 3), (35, 160, 4, 2)):
        for z in range(zz_, zz_ + hh_ + 1):
            for x in range(xx_, xx_ + ww_ + 1):
                xs = np.nonzero(h.occ[z, :, x])[0]
                if len(xs) and z >= 30:
                    h.rgb[z, xs[-1], x] = CHAR if (x + z) % 2 else CHAR_L

    # A4. 车首甲板左侧：反步兵机枪基座（去掉电磁炮槽与炮管后，首上恢复完整大倾角；
    #     仅留一个小圆形枪座坑 + 四角加强螺栓，机枪本体为独立零件 gun）
    MGX, MGY = 150.0, CY - 17.0                                  # (150, 32.5) → 中线偏左 17 体素
    mgy = int(MGY)
    h.rrect_prism(144, 156, MGY - 6.5, MGY + 6.5, 46, 47, 4.0, CD_DD, material=MAT_MATTE)   # 座圈坑（暗）
    h.box(144, 145, mgy - 6, mgy + 7, 47, 47, STEEL_D, material=MAT_SATIN)                  # 坑前后缘钢边
    h.box(155, 156, mgy - 6, mgy + 7, 47, 47, STEEL_D, material=MAT_SATIN)
    for (xx_, yy_) in ((142, 25), (142, 40), (158, 25), (158, 40)):                         # 四角加强螺栓
        h.box(xx_ - 1, xx_ + 1, yy_ - 1, yy_ + 1, 46, 47, CD_D, material=MAT_SATIN)
        h.rgb[47, yy_, xx_] = STEEL_L

    # A5. 车尾：隆起场环围壳（x 2..46, y 12..87, z 46..58）+ 围壳顶液冷散热百叶
    h.rrect_prism(2, 46, 12, 87, 46, 58, 15.0, CD_B, taper_top=4.0, material=MAT_SATIN)
    # 围壳正面过渡台阶（与甲板接缝）
    h.box(44, 46, 16, 83, 47, 50, CD_D, material=MAT_SATIN)
    for x in range(8, 43):                                     # 百叶：厚片 CD_D + 冷蓝辉光缝
        pass
    for xl in range(8, 42, 4):
        h.box(xl, xl + 1, 18, 81, 58, 58, CD_D, material=MAT_SATIN)
        h.box(xl, xl + 1, 18, 81, 59, 59, CD_BL if xl % 8 == 0 else CD_B, material=MAT_SATIN)
        h.box(xl + 2, xl + 2, 19, 80, 58, 58, RING_G, emissive=True, material=MAT_MATTE)   # 辉光缝
    h.box(7, 42, 17, 17, 58, 58, CD_DD, material=MAT_MATTE)    # 百叶框前后缘
    h.box(7, 42, 82, 82, 58, 58, CD_DD, material=MAT_MATTE)
    # 围壳顶部四角：琥珀色「退泡禁区」警示灯 ×4
    for (xx_, yy_) in ((6, 15), (6, 81), (41, 15), (41, 81)):
        h.box(xx_, xx_ + 1, yy_, yy_ + 1, 59, 60, AMBER, emissive=True, material=MAT_GLASS)
        h.box(xx_ - 1, xx_ + 2, yy_ - 1, yy_ + 2, 58, 58, CD_DD, material=MAT_SATIN)
    # 围壳侧面黄黑 hazard 条（尾围壳两肩）
    hazard(h, 3, 8, 12, 87, 48, 52, AMBER, DARK, MAT_SATIN)

    # A6. 车尾两侧：定向等离子泄放口 + 热迹抑制格栅（x 2..5 / 47..64）
    for sgn in (-1, 1):
        yv = int(round(CY + sgn * 37))                        # 12 / 87
        ya, yb = min(yv, yv + sgn * 10), max(yv, yv + sgn * 10)
        h.box(1, 5, ya, yb, 30, 38, CD_DD, material=MAT_SATIN)          # 泄放口护罩
        h.box(1, 2, ya + 2, yb - 2, 33, 35, PLASMA, emissive=True, material=MAT_GLASS)   # 等离子泄放缝
        h.box(1, 3, ya + 1, yb - 1, 37, 38, CD_D, material=MAT_SATIN)
        for yb2 in range(ya, yb + 1, 3):                                # 护罩栅齿
            h.box(1, 1, yb2, yb2, 30, 38, STEEL_D, material=MAT_SATIN)
        # 热迹抑制格栅（尾甲板两侧，z 46 面）
        yg0, yg1 = (6, 28) if sgn < 0 else (71, 93)
        h.box(48, 66, yg0, yg1, 46, 47, CD_DD, material=MAT_MATTE)
        for xg in range(50, 66, 3):
            h.box(xg, xg, yg0 + 1, yg1 - 1, 47, 47, CHAR, material=MAT_MATTE)
            h.box(xg + 1, xg + 1, yg0 + 1, yg1 - 1, 47, 47, CHAR_L, material=MAT_MATTE)
        h.box(48, 66, yg0, yg0, 47, 47, STEEL_D, material=MAT_SATIN)
        h.box(48, 66, yg1, yg1, 47, 47, STEEL_D, material=MAT_SATIN)

    # A7. 全包裹侧裙：12 段大尺寸装甲板（x 6..172, z 4..43）+ 前/后包角
    for side in (0, 1):
        y0, y1 = (0, 2) if side == 0 else (97, 99)
        face = 0 if side == 0 else 99
        sname = "l" if side == 0 else "r"
        for seg in range(12):
            xa = 6 + seg * 14
            xb = min(xa + 12, 172)
            h.box(xa, xb, y0, y1, 4, 43, CD_B if seg % 2 == 0 else (124, 144, 162), material=MAT_SATIN)
            h.box(xa, xb, y0, y1, 43, 43, CD_BL, material=MAT_SATIN)            # 上缘折边
            h.box(xa, xb, y0, y1, 4, 5, CD_D, material=MAT_SATIN)               # 下缘加强折边
            for xs_ in (xa, xb):                                                # 板缝亮棱
                for zz_ in range(7, 43):
                    if h.occ[zz_, face, xs_]:
                        h.rgb[zz_, face, xs_] = STEEL_D
            # 数码迷彩块（炭黑 / 亮灰蓝，低对比像素块）
            for (dx, dz, ww, hh, c) in ((2, 26, 4, 4, CHAR), (8, 30, 3, 3, CHAR_L), (4, 10, 3, 2, CHAR),
                                         (9, 16, 2, 4, SLATE), (1, 36, 2, 2, CHAR)):
                if xa + dx + ww <= xb and dz + hh <= 42:
                    face_rect(h, face, xa + dx, xa + dx + ww - 1, dz, dz + hh - 1, c, emi=False, mat=MAT_MATTE)
            if seg in (1, 5, 9):                                                # 快速检修盖（内嵌方盖 + 拉手）
                face_rect(h, face, xa + 3, xa + 9, 18, 30, CD_D, emi=False, mat=MAT_SATIN)
                face_rect(h, face, xa + 4, xa + 8, 19, 29, CD_BL if seg != 5 else CD_B, emi=False, mat=MAT_SATIN)
                face_rect(h, face, xa + 5, xa + 7, 27, 27, STEEL_D, emi=False, mat=MAT_CHROME)
                for zc_ in (18, 30):
                    h.rgb[zc_, face, xa + 3] = STEEL_L
                    h.rgb[zc_, face, xa + 9] = STEEL_L
            if seg in (0, 3, 6, 9, 11):                                         # 吊装环（上缘钢环）
                hx = xa + 6
                h.box(hx, hx + 1, y0 if side == 0 else 98, 1 if side == 0 else 99, 44, 45, STEEL, material=MAT_CHROME)
                h.rgb[45, face, hx] = DARK
            if seg in (2, 8):                                                   # 嵌入式传感器窗口（青色细缝）
                face_rect(h, face, xa + 4, xa + 8, 33, 34, CYAN, emi=True, mat=MAT_GLASS)
                face_rect(h, face, xa + 3, xa + 9, 32, 32, CD_DD, emi=False, mat=MAT_SATIN)
                face_rect(h, face, xa + 3, xa + 9, 35, 35, CD_DD, emi=False, mat=MAT_SATIN)
            if seg in (0, 10):                                                  # 近防拦截弹发射口（3×2 暗格 + 琥珀点）
                bx0, bz0 = xa + 4, 24
                face_rect(h, face, bx0 - 1, bx0 + 8, bz0 - 1, bz0 + 10, CD_DD, emi=False, mat=MAT_SATIN)
                for cc in range(3):
                    for rr_ in range(2):
                        cx_ = bx0 + cc * 3
                        cz_ = bz0 + rr_ * 5
                        face_rect(h, face, cx_, cx_ + 1, cz_, cz_ + 3, GLASS, emi=False, mat=MAT_MATTE)
                        h.rgb[cz_ + 3, face, cx_] = AMBER
                        h.emi[cz_ + 3, face, cx_] = True
                        h.mat[cz_ + 3, face, cx_] = MAT_GLASS
            if seg in (0, 11):                                                  # 前后端黄黑警示条（侧裙下缘）
                for xx_ in range(xa + 1, xb):
                    for zz_ in (6, 7):
                        if h.occ[zz_, face, xx_]:
                            h.rgb[zz_, face, xx_] = AMBER if ((xx_ + zz_) // 2) % 2 == 0 else DARK
                            h.emi[zz_, face, xx_] = False
                            h.mat[zz_, face, xx_] = MAT_SATIN
        # 侧裙上沿：琥珀色小示宽灯（四角附近，退泡禁区提示）
        for xe in (10, 166):
            face_rect(h, face, xe, xe + 2, 40, 41, AMBER, emi=True, mat=MAT_GLASS)

    # A8. 前/后包角裙板（整圈包裹：x 172..175 前角、x 2..5 后角，y 0..34 / 65..99）
    for (ya, yb) in ((0, 34), (65, 99)):
        h.box(171, 174, ya, yb, 4, 30, CD_B, material=MAT_SATIN)
        h.box(174, 174, ya, yb, 26, 30, CD_BL, material=MAT_SATIN)
        h.box(171, 174, ya, yb, 4, 6, CD_D, material=MAT_SATIN)
        h.box(2, 6, ya, yb, 4, 28, CD_B, material=MAT_SATIN)
        h.box(1, 1, ya, yb, 22, 26, CD_D, material=MAT_SATIN)
        h.box(2, 6, ya, yb, 4, 5, CD_D, material=MAT_SATIN)
    # 前照灯（包角板 z 20..23 亮条）+ 尾灯
    for yy_ in (6, 25, 74, 93):
        h.box(174, 174, yy_, yy_ + 3, 20, 22, LAMP, emissive=True, material=MAT_GLASS)
    for yy_ in (6, 25, 74, 93):
        h.box(1, 1, yy_, yy_ + 3, 14, 16, AMBER, emissive=True, material=MAT_GLASS)

    # A9. 甲板（z 46 平坦面）：拼板缝 + 防滑脊 + 四角小设备
    for xs_ in (44, 74, 96, 138, 150):                                  # 横向拼板缝
        for y in range(8, 92):
            if h.occ[46, y, xs_]:
                h.rgb[46, y, xs_] = CD_D
    for ys_ in (29, 70):                                                # 纵向拼板缝
        for x in range(10, 168):
            if h.occ[46, ys_, x]:
                h.rgb[46, ys_, x] = CD_D
    for (xa, xb, ya, yb) in ((104, 132, 32, 67), (76, 94, 8, 26), (76, 94, 73, 91), (136, 148, 8, 26), (136, 148, 73, 91)):
        h.box(xa, xb, ya, yb, 46, 47, CD_BL, material=MAT_SATIN)       # 甲板模块化盖板（略抬 1 vx）
        for x in range(xa, xb + 1, 4):
            h.rgb[47, ya, x] = CD_L
            h.rgb[47, yb, x] = CD_L
    # 甲板两侧防滑脊（炭黑短条）
    for x in range(110, 150, 6):
        for yy_ in (12, 87):
            h.box(x, x + 2, yy_ - 1, yy_ + 1, 47, 47, CHAR_L, material=MAT_MATTE)
    for (cx0, cx1, cy0, cy1, cc) in ((16, 24, 12, 20, CHAR), (18, 22, 78, 84, CHAR_L), (20, 26, 14, 18, CD_D),
                                       (30, 36, 82, 90, CHAR), (78, 86, 10, 18, CHAR), (80, 84, 84, 90, CD_D),
                                       (152, 160, 12, 18, CHAR_L), (150, 158, 80, 88, CHAR)):
        for yy_ in range(cy0, cy1 + 1):
            for xx_ in range(cx0, cx1 + 1):
                if h.occ[46, yy_, xx_] and not h.occ[47, yy_, xx_]:
                    h.rgb[46, yy_, xx_] = cc
    # 车首甲板两角：前照灯盒 + 测距窗口
    for yy_ in (12, 79):
        h.box(154, 164, yy_, yy_ + 8, 46, 49, CD_D, material=MAT_SATIN)
        h.box(162, 164, yy_ + 1, yy_ + 7, 48, 49, CD_BL, material=MAT_SATIN)
        h.box(164, 164, yy_ + 2, yy_ + 6, 47, 48, LAMP, emissive=True, material=MAT_GLASS)
    # 车首甲板：小相控阵 + 光电小窗（自动化，无观察窗）
    h.box(146, 156, 38, 61, 46, 48, CD_D, material=MAT_SATIN)
    for x in range(147, 156, 2):
        for yy_ in range(40, 60, 2):
            h.rgb[48, yy_, x] = CD_L
    h.box(140, 143, 44, 55, 47, 48, CD_DD, material=MAT_SATIN)
    h.box(143, 143, 46, 53, 47, 48, CYAN, emissive=True, material=MAT_GLASS)
    # 车尾甲板：卫星通信天线（短粗碟）+ 细鞭天线
    h.cyl_z(134, 16, 3.0, 46, 48, CD_D, material=MAT_SATIN)
    h.cyl_z(134, 16, 2.0, 48, 49, STEEL, material=MAT_CHROME)
    h.tube((134, 16, 49), (132, 15, 60), 0.5, STEEL_D, material=MAT_SATIN)
    h.box(132, 132, 15, 15, 60, 61, CYAN, emissive=True, material=MAT_GLASS)
    h.cyl_z(134, 84, 2.4, 46, 48, CD_D, material=MAT_SATIN)
    h.cyl_z(134, 84, 1.2, 48, 49, STEEL_L, material=MAT_CHROME)
    # 甲板四周小传感器节点（青色点）
    for (xx_, yy_) in ((70, 10), (70, 89), (100, 10), (100, 89), (142, 34), (142, 65)):
        h.box(xx_, xx_ + 1, yy_, yy_ + 1, 47, 48, CD_DD, material=MAT_SATIN)
        h.rgb[48, yy_, xx_] = CYAN
        h.emi[48, yy_, xx_] = True
    # 车尾四角琥珀锚桩位警示灯（甲板面）
    for (xx_, yy_) in ((10, 8), (10, 91), (40, 8), (40, 91)):
        h.box(xx_, xx_ + 2, yy_ - 1, yy_ + 1, 46, 47, CD_DD, material=MAT_SATIN)
        h.box(xx_ + 1, xx_ + 1, yy_, yy_, 47, 48, AMBER, emissive=True, material=MAT_GLASS)

    # A10. 锚桩座（四角，静态座体；锚桩本体为独立零件）
    for xc, yc in ((18, 5), (18, 94), (154, 5), (154, 94)):
        h.box(xc - 5, xc + 5, yc - 2, yc + 2, 16, 26, CD_DD, material=MAT_SATIN)
        h.box(xc - 5, xc + 5, yc - 2, yc + 2, 26, 27, CD_BL, material=MAT_SATIN)
        hazard(h, xc - 5, xc + 5, yc - 2, yc + 2, 18, 20, AMBER, DARK, MAT_SATIN)

    # A11. 模板喷字：侧裙「C-67」+ 渡舟三叉徽；车首「C-67」小号
    m_c67 = text_mask("C-67", 22)
    print("C-67 mask", m_c67.shape)
    for side in ("l", "r"):
        paint_side(h, side, 86, 20, m_c67, WHITE_PAINT, mat=MAT_MATTE, chip=CD_B, seed=3)
        paint_side(h, side, 46, 24, FERRY_MASK, WHITE_PAINT, mat=MAT_MATTE, chip=CD_B, seed=5)
        paint_side(h, side, 136, 30, FERRY_MASK, CD_L, mat=MAT_MATTE, chip=CD_B, seed=7)
    paint_front(h, int(CY) - 22, 36, FERRY_MASK, WHITE_PAINT, mat=MAT_MATTE)
    paint_front(h, int(CY) + 14, 36, FERRY_MASK, WHITE_PAINT, mat=MAT_MATTE)

    # A12. 战斗要塞「乱七八糟」外挂杂件（甲板 / 侧裙上沿 / 围壳两侧）
    #      帆布卷·铁锹撬棍·工具箱·备用负重轮·圆木·木箱·油桶·电缆盘·弹药箱·备用履带板·软管电缆
    #      （全部在 finish 前添加，吃同一套 AO / 明暗 / 倒角档位）
    # —— 左舷甲板（y 10..30）
    # ① 帆布 / 防水布卷（沿 x 横放）+ 三道捆扎带 + 下垂一角
    h.cyl_x(17.0, 51.0, 4.2, 48, 72, TARP, material=MAT_MATTE)
    for xb in (52, 60, 68):
        h.cyl_x(17.0, 51.0, 4.7, xb, xb, TARP_D, material=MAT_MATTE)
    h.box(54, 64, 21, 24, 46, 47, TARP_D, material=MAT_MATTE)
    h.box(55, 63, 21, 23, 47, 48, TARP, material=MAT_MATTE)
    # ② 工具箱 + 叠放小弹药箱（x 98..110, y 12..24）
    h.box(98, 110, 12, 24, 46, 51, CD_D, material=MAT_SATIN)
    h.box(98, 110, 12, 24, 51, 52, CD_BL, material=MAT_SATIN)
    for xl in (100, 104, 108):
        h.box(xl, xl, 12, 12, 50, 52, STEEL_L, material=MAT_CHROME)
        h.box(xl, xl, 24, 24, 50, 52, STEEL_D, material=MAT_SATIN)
    for xh in (101, 107):
        h.box(xh, xh + 1, 15, 21, 52, 53, STEEL_D, material=MAT_CHROME)
    h.box(101, 107, 14, 20, 52, 55, CD_DD, material=MAT_SATIN)
    h.box(101, 107, 14, 20, 55, 56, CD_D, material=MAT_SATIN)
    h.box(102, 106, 16, 18, 56, 56, CD_BL, material=MAT_SATIN)
    # ③ 备用负重轮（平放：橡胶轮缘 + 亮钢轮毂 + 轴孔 + 6 颗螺栓）
    h.cyl_z(122, 18.0, 6.0, 46, 48, RUBBER, material=MAT_MATTE)
    h.cyl_z(122, 18.0, 4.8, 46, 49, RUBBER_HI, material=MAT_MATTE)
    h.cyl_z(122, 18.0, 3.6, 46, 50, STEEL_D, material=MAT_SATIN)
    h.cyl_z(122, 18.0, 2.0, 46, 51, STEEL, material=MAT_CHROME)
    h.cyl_z(122, 18.0, 0.9, 46, 52, DARK, material=MAT_MATTE)
    for a6 in range(0, 360, 60):
        bx = int(round(122 + 2.9 * math.cos(math.radians(a6))))
        by = int(round(18.0 + 2.9 * math.sin(math.radians(a6))))
        if 0 <= by < L:
            h.rgb[50, by, bx] = STEEL_L
    # ④ 铁锹 + 撬棍（绑在帆布卷旁）
    h.box(48, 64, 27, 28, 46, 47, WOOD, material=MAT_MATTE)
    h.box(64, 68, 26, 29, 46, 47, STEEL_D, material=MAT_CHROME)
    h.box(48, 66, 29, 29, 46, 46, STEEL_D, material=MAT_CHROME)
    h.box(66, 67, 28, 30, 46, 47, STEEL_D, material=MAT_CHROME)
    # ⑤ 帆布油桶（单只，左舷后段）
    h.box(70, 76, 22, 28, 46, 51, JERRY, material=MAT_SATIN)
    h.box(70, 76, 22, 28, 51, 51, JERRY_D, material=MAT_SATIN)
    h.box(70, 76, 25, 25, 46, 50, JERRY_D, material=MAT_MATTE)
    h.box(72, 74, 24, 26, 52, 52, CD_D, material=MAT_SATIN)
    h.box(71, 75, 24, 24, 52, 53, STEEL_D, material=MAT_SATIN)

    # —— 右舷甲板（y 70..92）
    # ⑥ 圆木（沿侧裙上沿横放 x 44..70）+ 三道钢带 + 端面亮木芯
    h.cyl_x(87.0, 50.0, 3.2, 44, 70, WOOD, material=MAT_MATTE)
    for xb in (48, 56, 64):
        h.cyl_x(87.0, 50.0, 3.6, xb, xb, STEEL_D, material=MAT_SATIN)
    for xe in (44, 70):
        h.cyl_x(87.0, 50.0, 1.9, xe, xe, WOOD_L, material=MAT_MATTE)
        h.cyl_x(87.0, 50.0, 0.7, xe, xe, WOOD_D, material=MAT_MATTE)
    # ⑦ 木箱两件（x 50..66, y 74..84；角铁包角 + 木板缝）
    h.box(50, 58, 74, 84, 46, 52, WOOD, material=MAT_MATTE)
    h.box(50, 58, 74, 84, 52, 52, WOOD_L, material=MAT_MATTE)
    for yp in range(76, 84, 2):
        for xx_ in range(51, 58):
            if h.occ[52, yp, xx_]:
                h.rgb[52, yp, xx_] = WOOD_D
    for (xx_, yy_) in ((50, 74), (58, 74), (50, 84), (58, 84)):
        h.box(xx_, xx_, yy_, yy_, 46, 52, STEEL_D, material=MAT_SATIN)
    for xx_ in range(51, 58, 2):
        for zz_ in range(47, 52, 2):
            h.rgb[zz_, 74, xx_] = WOOD_D
    h.box(59, 66, 76, 84, 46, 50, WOOD_L, material=MAT_MATTE)
    h.box(59, 66, 76, 84, 50, 50, WOOD, material=MAT_MATTE)
    for yp in range(77, 84, 2):
        for xx_ in range(60, 66):
            if h.occ[50, yp, xx_]:
                h.rgb[50, yp, xx_] = WOOD_D
    h.box(59, 59, 76, 84, 46, 50, STEEL_D, material=MAT_SATIN)
    # ⑧ 帆布油桶 ×2（x 70..79, y 74..80）+ 固定横带
    for xj in (70, 75):
        h.box(xj, xj + 4, 74, 80, 46, 52, JERRY, material=MAT_SATIN)
        h.box(xj, xj + 4, 74, 80, 52, 52, JERRY_D, material=MAT_SATIN)
        h.box(xj, xj + 4, 77, 77, 46, 51, JERRY_D, material=MAT_MATTE)
        h.box(xj + 1, xj + 3, 76, 78, 53, 53, CD_D, material=MAT_SATIN)
        h.box(xj + 2, xj + 2, 75, 75, 53, 54, STEEL_D, material=MAT_SATIN)
    h.box(70, 79, 82, 83, 46, 50, STEEL_D, material=MAT_SATIN)
    # ⑨ 电缆盘（x 102..110, y≈80）+ 放出来的一段粗缆
    h.cyl_x(80.0, 50.5, 4.6, 102, 110, CHAR, material=MAT_MATTE)
    h.cyl_x(80.0, 50.5, 5.6, 102, 103, CD_D, material=MAT_SATIN)
    h.cyl_x(80.0, 50.5, 5.6, 109, 110, CD_D, material=MAT_SATIN)
    h.cyl_x(80.0, 50.5, 1.4, 102, 110, STEEL_D, material=MAT_CHROME)
    for xb in (105, 107):
        h.cyl_x(80.0, 50.5, 4.9, xb, xb, SLATE, material=MAT_MATTE)
    h.box(104, 108, 73, 75, 46, 47, CD_DD, material=MAT_SATIN)
    h.tube((111.0, 80.0, 47.5), (118.0, 74.5, 47.0), 0.8, CHAR, material=MAT_MATTE)
    # ⑩ 叠放弹药箱（x 118..130, y 78..88）+ 琥珀弹药标识条
    h.box(118, 130, 78, 88, 46, 50, CD_D, material=MAT_SATIN)
    h.box(118, 130, 78, 88, 50, 51, CD_BL, material=MAT_SATIN)
    for xl in (120, 124, 128):
        h.box(xl, xl, 78, 78, 49, 51, STEEL_L, material=MAT_CHROME)
    h.box(119, 122, 82, 82, 51, 51, AMBER, material=MAT_GLASS)
    h.box(119, 122, 84, 84, 51, 51, AMBER, material=MAT_GLASS)
    h.box(123, 128, 80, 86, 51, 54, CD_DD, material=MAT_SATIN)
    h.box(123, 128, 80, 86, 54, 54, CD_D, material=MAT_SATIN)
    h.box(125, 126, 82, 84, 55, 55, STEEL_L, material=MAT_CHROME)
    # ⑪ 备用履带板（右舷前甲板 3 片叠放：炭黑链板 + 亮棱 + 胶垫点）
    for i in range(3):
        xb0 = 156 - i * 3
        h.box(xb0 - 2, xb0, 66, 77, 46, 47 + (i % 2), LINK, material=MAT_MATTE)
        h.box(xb0 - 2, xb0, 66, 66, 46, 48, STEEL_D, material=MAT_SATIN)
        for yh in range(68, 77, 2):
            h.rgb[47, yh, xb0 - 1] = RUBBER_HI
            h.rgb[47, yh, xb0 - 2] = RUBBER_HI

    # —— 侧裙上沿（z 44..48；左舷 y 0..4 / 右舷 y 96..99）
    # ⑫ 左舷：圆木 + 长条随车储物箱 + 铁锹 + 撬棍
    h.cyl_x(2.0, 46.6, 2.6, 28, 56, WOOD, material=MAT_MATTE)
    for xb in (34, 42, 50):
        h.cyl_x(2.0, 46.6, 3.0, xb, xb, STEEL_D, material=MAT_SATIN)
    h.box(60, 84, 0, 3, 44, 48, CD_D, material=MAT_SATIN)
    h.box(60, 84, 0, 3, 48, 48, CD_BL, material=MAT_SATIN)
    for xl in (62, 71, 80):
        h.box(xl, xl, 0, 0, 47, 48, STEEL_L, material=MAT_CHROME)
    for xh in (64, 74, 82):
        h.box(xh, xh + 1, 1, 2, 49, 49, STEEL_D, material=MAT_CHROME)
    h.box(90, 104, 1, 2, 44, 45, WOOD, material=MAT_MATTE)
    h.box(104, 108, 0, 3, 44, 46, STEEL_D, material=MAT_CHROME)
    h.box(90, 106, 4, 4, 44, 44, STEEL_D, material=MAT_CHROME)
    h.box(106, 107, 3, 5, 44, 45, STEEL_D, material=MAT_CHROME)
    # ⑬ 右舷：油桶架 ×2 + 侧挂备用履带板 ×4 + 拖曳钢缆（盘绕件）
    for xj in (30, 36):
        h.box(xj, xj + 4, 96, 99, 44, 51, JERRY, material=MAT_SATIN)
        h.box(xj, xj + 4, 96, 99, 51, 51, JERRY_D, material=MAT_SATIN)
        h.box(xj, xj + 4, 97, 97, 44, 50, JERRY_D, material=MAT_MATTE)
        h.box(xj + 1, xj + 3, 98, 98, 52, 52, CD_D, material=MAT_SATIN)
    h.box(29, 41, 97, 99, 47, 49, STEEL_D, material=MAT_SATIN)
    for i in range(4):
        xs0 = 50 + i * 7
        h.box(xs0, xs0 + 5, 97, 99, 44, 48, LINK, material=MAT_MATTE)
        h.box(xs0, xs0 + 5, 99, 99, 44, 44, STEEL_D, material=MAT_SATIN)
        h.box(xs0, xs0 + 5, 99, 99, 48, 48, RUBBER_HI, material=MAT_MATTE)
        h.rgb[46, 99, xs0 + 2] = DARK
        h.rgb[46, 99, xs0 + 3] = DARK
    # ⑭ 围壳两侧：软管 / 电缆（从围壳顶垂到甲板）+ 尾部小杂物
    h.tube((8.0, 14.0, 58.0), (30.0, 8.0, 48.5), 0.9, CHAR, material=MAT_MATTE)
    h.tube((10.0, 86.0, 59.0), (40.0, 92.0, 49.5), 0.8, STEEL_D, material=MAT_SATIN)
    h.tube((36.0, 60.0, 59.5), (52.0, 70.0, 48.0), 0.8, CHAR_L, material=MAT_MATTE)
    h.box(34, 42, 56, 62, 59, 61, JERRY_D, material=MAT_SATIN)                 # 围壳顶小油壶
    h.box(35, 41, 57, 61, 61, 61, CD_D, material=MAT_SATIN)
    h.box(37, 39, 58, 60, 62, 62, STEEL_D, material=MAT_CHROME)

    # A13. 砍棱：侧裙上下外缘倒角（最外一层上下缘各退 1 体素）+ 整体四角平面圆角 R=24
    for zz_, yy_, yi_ in ((43, 0, 1), (4, 0, 1), (43, 99, 98), (4, 99, 98)):
        for xx_ in range(1, 176):
            if h.occ[zz_, yy_, xx_] and h.occ[zz_, yi_, xx_]:
                h.occ[zz_, yy_, xx_] = False
                h.emi[zz_, yy_, xx_] = False
    chamfer_plan(h, 6, 174, 1, 98, 24)

    finish(h)
    parts.append(export_part(widen(h), OUT, "hull", pivot=(90.0, PY(CY), 0.0), axis=None))

    # =====================================================================
    # B. 履带 ×2（宽履带，只露底缘）+ 主动/诱导轮 ×4
    # =====================================================================
    tracks = {"track_l": (11, 33), "track_r": (66, 88)}
    WHEELS = (20, 34, 48, 62, 76, 90, 104, 118, 132, 148)
    for nm, (y0, y1) in tracks.items():
        tv = track_vol(W, L, H, y0, y1, x0=TRK_X0, x1=TRK_X1, zc=TRK_ZC, r_out=TRK_RO, r_in=TRK_RI,
                       wheels=WHEELS, wheel_r=5.0, colors=TCOL)
        parts.append(export_part(widen(tv), OUT, nm, pivot=(85.0, PY((y0 + y1) / 2.0), TRK_ZC), axis=None))
    spk = {
        "sprocket_front_l": (154.0, 11, 18), "sprocket_rear_l": (16.0, 11, 18),
        "sprocket_front_r": (154.0, 81, 88), "sprocket_rear_r": (16.0, 81, 88),
    }
    for nm, (cx, y0, y1) in spk.items():
        sv = sprocket_vol(W, L, H, cx, y0, y1, cz=TRK_ZC, r_tip=6.2, r_root=4.9, colors=TCOL, n_teeth=8)
        parts.append(export_part(widen(sv), OUT, nm, pivot=(cx, PY((y0 + y1) / 2.0), TRK_ZC), axis="y", limits=(-180.0, 180.0)))

    # =====================================================================
    # C. 偏左短反步兵机枪 gun（遥控武器站；绕座圈耳轴 (150, CY-17, 48) 小俯仰 −8..+10°）
    #    机匣 11 体素 + 枪管很短（全长仅 18 体素 ≈ 1.1 m / 车长 10 m），无长炮管、无炮塔
    # =====================================================================
    g = VoxelVolume(W, L, H)
    YL, YH = 30, 35                                              # 机匣 y 30..35（中线 32.5 = CY-17，偏左）
    # 回转座（落进 hull 座圈坑）
    g.rrect_prism(145, 155, 29, 36, 47, 48, 2.6, CD_D, taper_top=0.8, material=MAT_SATIN)   # 底座环
    g.cyl_z(MGX, MGY, 2.4, 48, 49, STEEL_D, material=MAT_SATIN)                            # 回转轴
    g.cyl_z(MGX, MGY, 2.8, 49, 50, CD_B, material=MAT_SATIN)
    # 摇架耳轴（两侧）
    g.box(148, 152, YL - 1, YL - 1, 50, 52, STEEL_D, material=MAT_SATIN)
    g.box(148, 152, YH + 1, YH + 1, 50, 52, STEEL_D, material=MAT_SATIN)
    # 机匣（短粗方形，深枪钢）：x 146..157, y 30..35, z 50..53
    g.box(146, 157, YL, YH, 50, 53, GUNM, material=MAT_SATIN)
    g.box(147, 156, YL + 1, YH - 1, 54, 54, GUNM_L, material=MAT_SATIN)                    # 顶盖（略抬 1 级）
    g.box(146, 157, YL, YH, 53, 53, GUNM_L, material=MAT_SATIN)
    g.box(157, 157, YL + 1, YH - 1, 51, 52, GUNM_L, material=MAT_SATIN)                    # 前端箍
    for xs_ in range(148, 156, 2):                                                        # 机匣两侧散热竖槽
        for zz_ in (51, 52):
            g.rgb[zz_, YL, xs_] = DARK
            g.rgb[zz_, YH, xs_] = DARK
    # 外挂弹箱（机匣左侧，靠车体外沿）+ 黄铜弹链
    g.box(147, 153, 24, 29, 49, 55, CD_D, material=MAT_SATIN)                              # 弹箱
    g.box(147, 153, 24, 29, 55, 55, CD_BL, material=MAT_SATIN)                             # 箱盖
    g.box(147, 153, 24, 24, 50, 51, CD_DD, material=MAT_SATIN)                             # 侧面凹腰
    g.box(146, 147, 26, 27, 55, 55, AMBER, material=MAT_GLASS)                             # 余弹指示灯（琥珀）
    g.emi[55, 26, 147] = True
    for xb in range(148, 154):                                                            # 弹链（从箱顶跨进机匣左侧）
        g.rgb[55, 29, xb] = BRASS
        g.rgb[54, 30, xb] = BRASS
    # 光电观瞄盒（机匣右侧，遥控武器站）：小方形 + 青色镜片
    g.box(149, 155, 36, 40, 52, 57, CD_D, material=MAT_SATIN)
    g.box(150, 154, 37, 39, 57, 57, CD_BL, material=MAT_SATIN)
    g.box(155, 155, 37, 39, 54, 56, GLASS, material=MAT_GLASS)
    g.box(155, 155, 38, 38, 55, 55, CYAN, emissive=True, material=MAT_GLASS)
    # 小枪盾（只护机匣正面：x 157..158, y 25..35, z 49..56；右侧让出观瞄盒正前方视界）
    g.rrect_prism(157, 158, 25, 35, 49, 56, 2.6, CD_B, taper_top=3.0, material=MAT_SATIN)
    for yy_ in range(25, 36):
        if g.occ[56, yy_, 158]:
            g.rgb[56, yy_, 158] = CD_BL                                             # 盾顶折边亮线
        if g.occ[49, yy_, 158]:
            g.rgb[49, yy_, 158] = CD_D                                              # 盾下缘暗折边
    for yy_ in range(27, 34, 3):                                                    # 盾上散热百叶短槽
        g.rgb[52, yy_, 158] = DARK
    g.rgb[55, 27, 158] = CYAN; g.emi[55, 27, 158] = True; g.mat[55, 27, 158] = MAT_GLASS   # 盾上警示小灯
    # 短枪管（很短：x 158..167 共 10 体素，2×2 口径，中轴 z 51..52 / y 32..33）
    g.box(158, 166, 32, 33, 51, 52, CHAR, material=MAT_SATIN)                              # 枪管
    for xb in range(158, 167):
        g.rgb[52, 32, xb] = GUNM_L                                                         # 管顶高光
    g.box(159, 162, 31, 34, 50, 53, CD_D, material=MAT_SATIN)                              # 气冷散热套（短）
    g.box(162, 162, 31, 34, 50, 53, CD_DD, material=MAT_SATIN)                             # 散热套后环槽
    g.box(163, 163, 31, 34, 50, 53, CD_BL, material=MAT_SATIN)                             # 散热套前亮环
    # 枪口制退/消焰器（x 165..167，粗 4×4，侧向开槽 + 黑膛孔）
    g.box(165, 167, 31, 34, 50, 53, STEEL_D, material=MAT_SATIN)
    g.rgb[53, 31, 165] = STEEL_L; g.rgb[53, 34, 165] = STEEL_L
    g.rgb[50, 31, 167] = STEEL_L; g.rgb[50, 34, 167] = STEEL_L
    for xr in (165, 167):
        g.rgb[51, 31, xr] = DARK; g.rgb[52, 34, xr] = DARK                                 # 侧向泄气槽
    g.box(167, 167, 32, 33, 51, 52, DARK, material=MAT_MATTE)                              # 枪口黑孔
    finish(g, wt=1.13, cs=0.80, ao=0.15, za=0.95)
    parts.append(export_part(widen(g), OUT, "gun", pivot=(MGX, PY(MGY), 48.0), axis="y", limits=(-8.0, 10.0)))

    # =====================================================================
    # D. 可回转任务舱 pod（扁平、行军收平；绕 z 轴 (116, CY, 46) 回转 ±180°）
    # =====================================================================
    p = VoxelVolume(W, L, H)
    p.rrect_prism(101, 131, CY - 15.5, CY + 15.5, 46, 48, 6.0, CD_D, taper_top=1.2, material=MAT_SATIN)   # 回转座环
    p.rrect_prism(103, 129, CY - 12.5, CY + 12.5, 48, 53, 5.0, CD_B, taper_top=1.8, material=MAT_SATIN)   # 扁平舱体
    p.rrect_prism(106, 126, CY - 9.5, CY + 9.5, 53, 54, 3.4, CD_BL, material=MAT_SATIN)                   # 顶盖
    for yy_ in (int(CY) - 12, int(CY) + 12):                                  # 侧面浅折棱
        for x in range(105, 128):
            if p.occ[51, yy_, x]:
                p.rgb[51, yy_, x] = CD_L
    # 正面光学窗口（大矩形玻璃 + 青色扫描缝 + 装甲百叶两片）
    p.box(128, 129, int(CY) - 6, int(CY) + 6, 49, 52, GLASS, material=MAT_GLASS)
    p.box(129, 129, int(CY) - 5, int(CY) + 5, 50, 51, CYAN, emissive=True, material=MAT_GLASS)
    p.box(127, 127, int(CY) - 6, int(CY) + 6, 53, 53, CD_D, material=MAT_SATIN)       # 百叶压檐
    for yy_ in range(int(CY) - 6, int(CY) + 7, 3):                            # 百叶齿
        p.box(129, 129, yy_, yy_, 52, 52, CD_DD, material=MAT_SATIN)
    for s2 in (-1, 1):                                                        # 侧传感器窗（青色短缝）
        yf = int(CY + s2 * 12)
        p.box(110, 115, min(yf, yf + s2), max(yf, yf + s2), 50, 51, GLASS, material=MAT_GLASS)
        p.box(111, 114, min(yf, yf + s2), max(yf, yf + s2), 50, 50, CYAN, emissive=True, material=MAT_GLASS)
    # 顶部：激光测距 / 气象仪（小塔）+ 卫星通信碟 + 近防拦截弹箱（4 格琥珀点）
    p.cyl_z(110, CY - 5, 3.0, 54, 56, CD_D, material=MAT_SATIN)
    p.cyl_z(110, CY - 5, 2.2, 56, 57, STEEL, material=MAT_CHROME)
    p.box(110, 110, int(CY) - 6, int(CY) - 5, 57, 58, CYAN, emissive=True, material=MAT_GLASS)
    p.cyl_z(122, CY + 5, 2.6, 54, 55, CD_D, material=MAT_SATIN)
    p.cyl_z(122, CY + 5, 1.6, 55, 56, STEEL_L, material=MAT_CHROME)
    p.tube((122, CY + 5, 56), (123, CY + 6, 62), 0.45, STEEL_D, material=MAT_SATIN)
    p.box(123, 123, int(CY) + 6, int(CY) + 6, 62, 63, AMBER, emissive=True, material=MAT_GLASS)
    p.box(116, 122, int(CY) - 11, int(CY) - 5, 54, 55, CD_D, material=MAT_SATIN)      # APS 拦截弹箱（后左）
    for cc in range(2):
        for rr_ in range(2):
            p.rgb[55, int(CY) - 10 + cc * 3, 117 + rr_ * 3] = AMBER
            p.emi[55, int(CY) - 10 + cc * 3, 117 + rr_ * 3] = True
            p.mat[55, int(CY) - 10 + cc * 3, 117 + rr_ * 3] = MAT_GLASS
    for yy_ in range(int(CY) - 11, int(CY) - 4):                              # 小相控阵格栅（前顶）
        for x in range(106, 116, 2):
            p.rgb[54, yy_, x] = CD_L
    finish(p, wt=1.14, cs=0.82, ao=0.14, za=0.95)
    parts.append(export_part(widen(p), OUT, "pod", pivot=(116.0, PY(CY), 46.0), axis="z", limits=(-180.0, 180.0)))

    # =====================================================================
    # E. 车尾曲率场环 ring（嵌在围壳内；绕 x 轴 (3.5, CY, 30) 旋转）
    # =====================================================================
    r = VoxelVolume(W, L, H)
    zz, yy, xx = np.mgrid[0:H, 0:L, 0:W]
    dy = yy - CY
    dz = zz - 30.0
    rho = np.hypot(dy, dz)
    th = np.arctan2(dz, dy)                                  # −π..π（0 = +y 右舷，+π/2 = 顶）
    deg = np.degrees(th)
    # 中心轮毂（x 1..3, rho < 4）+ 辐条
    hub = (xx >= 1) & (xx <= 3) & (rho < 4.0)
    r.occ[hub] = True; r.rgb[hub] = STEEL_D; r.mat[hub] = MAT_SATIN
    cap = (xx == 1) & (rho < 1.6)
    r.rgb[cap] = AMBER; r.emi[cap] = True; r.mat[cap] = MAT_GLASS
    hubb = (xx >= 1) & (xx <= 3) & (rho >= 4.0) & (rho < 13.0)
    r.occ[hubb] = True
    r.rgb[hubb & (rho >= 10.5)] = CD_DD
    r.rgb[hubb & (rho < 10.5)] = CD_DD
    r.mat[hubb] = MAT_MATTE
    # 辐条（4 条，45° 斜十字）
    for a0 in (45, 135, 225, 315):
        d_ = np.abs(((deg - a0 + 180) % 360) - 180)
        m = (xx >= 1) & (xx <= 3) & (rho >= 4.0) & (rho < 15.0) & (d_ < 4.5)
        r.rgb[m] = SLATE; r.mat[m] = MAT_SATIN
    # 内隔环（rho 13..15）：炭黑
    gap = (xx >= 1) & (xx <= 5) & (rho >= 13.0) & (rho < 15.0)
    r.occ[gap] = True; r.rgb[gap] = CHAR; r.mat[gap] = MAT_MATTE
    # 场线圈（rho 15..22, x 2..5）：暗蓝底 + 16 段暗蓝分段灯带
    coil = (xx >= 2) & (xx <= 5) & (rho >= 15.0) & (rho < 22.0)
    r.occ[coil] = True; r.rgb[coil] = RING_D; r.mat[coil] = MAT_SATIN
    seg16 = np.floor((deg + 180.0) / 22.5).astype(int)       # 0..15，每 22.5° 一段 → 16 段
    lit = (xx >= 2) & (xx <= 4) & (rho >= 17.0) & (rho < 20.5) & (seg16 % 2 == 0)
    dim = (xx >= 2) & (xx <= 4) & (rho >= 17.0) & (rho < 20.5) & (seg16 % 2 == 1)
    edg = (xx >= 2) & (xx <= 4) & (rho >= 16.2) & (rho < 17.0)
    r.rgb[lit] = RING_E; r.emi[lit] = True; r.mat[lit] = MAT_GLASS
    r.rgb[dim] = RING_E2; r.emi[dim] = False; r.mat[dim] = MAT_SATIN
    r.rgb[edg] = STEEL_D; r.emi[edg] = False
    # 外圈磁屏蔽装甲环（rho 22..26.5, x 1..6）：22.5° 分段交替 + 接缝
    arm = (xx >= 1) & (xx <= 6) & (rho >= 22.0) & (rho <= 26.5)
    r.occ[arm] = True; r.mat[arm] = MAT_SATIN
    segA = np.floor((deg + 180.0) / 22.5).astype(int)
    frac = ((deg + 180.0) / 22.5) - segA
    joint = frac < 0.11
    r.rgb[arm] = CD_D
    r.rgb[arm & (segA % 2 == 0)] = CD_B
    r.rgb[arm & (rho > 25.6)] = CD_BL
    r.rgb[arm & joint] = CHAR
    r.rgb[arm & (xx == 6)] = CD_L
    r.rgb[arm & (xx == 1)] = CD_DD
    # 环上 4 个琥珀锁扣（0/90/180/270°）
    for a0 in (0, 90, 180, 270):
        aa = np.abs(((deg - a0 + 180) % 360) - 180)
        m = (xx == 1) & (rho >= 23.2) & (rho <= 24.6) & (aa < 2.6)
        r.rgb[m] = AMBER; r.emi[m] = True; r.mat[m] = MAT_GLASS
    parts.append(export_part(widen(r), OUT, "ring", pivot=(3.5, PY(CY), 30.0), axis="x", limits=(-360.0, 360.0)))

    # =====================================================================
    # F. 牺牲式缓冲壳 ×4（buffer_t / b / l / r；薄装甲瓦 11.25° 分块）
    # =====================================================================
    segB = np.floor((deg + 180.0) / 11.25).astype(int)
    fracB = ((deg + 180.0) / 11.25) - segB
    shell = (xx >= 0) & (xx <= 2) & (rho >= 26.8) & (rho <= 30.3)
    sectors = {
        "buffer_t": (deg >= 45) & (deg < 135),
        "buffer_b": (deg >= -135) & (deg < -45),
        "buffer_r": (deg >= -45) & (deg < 45),
        "buffer_l": (deg >= 135) | (deg < -135),
    }
    for nm, mask in sectors.items():
        b = VoxelVolume(W, L, H)
        m = shell & mask
        b.occ[m] = True
        b.mat[m] = MAT_SATIN
        b.rgb[m] = BUFB
        b.rgb[m & (segB % 2 == 0)] = BUFA
        b.rgb[m & (fracB < 0.09)] = CHAR              # 瓦间缝
        b.rgb[m & (rho > 29.6)] = BUF_HI              # 外缘亮瓦
        b.rgb[m & (xx == 2)] = CD_D                   # 背衬暗
        # 每块瓦上一颗固定螺栓（钢点）
        for a0 in range(-180, 180, 11):
            aa = a0 + 5.5
            for rr_ in (28.6,):
                yy_ = int(round(CY + rr_ * math.cos(math.radians(aa))))
                zz_ = int(round(30 + rr_ * math.sin(math.radians(aa))))
                if 0 <= yy_ < L and 0 <= zz_ < H and b.occ[zz_, yy_, 1]:
                    if nm == ("buffer_t" if 45 <= aa < 135 else "buffer_b" if -135 <= aa < -45 else "buffer_r" if -45 <= aa < 45 else "buffer_l"):
                        b.rgb[zz_, yy_, 1] = STEEL_L
        parts.append(export_part(widen(b), OUT, nm, pivot=(1.0, PY(CY), 30.0), axis=None))

    # =====================================================================
    # G. 四角液压锚桩 ×4（anchor_fl / fr / rl / rr；跃迁前落地锁地）
    # =====================================================================
    anchors = {"anchor_fl": (154, 6), "anchor_fr": (154, 93), "anchor_rl": (18, 6), "anchor_rr": (18, 93)}
    for nm, (xc, yc) in anchors.items():
        a = VoxelVolume(W, L, H)
        sgn = -1 if yc < 50 else 1
        # 液压缸柱外露段（z 8..18，上段藏进车体锚桩座）
        a.cyl_z(xc, yc, 3.2, 8, 18, CD_D, material=MAT_SATIN)
        a.cyl_z(xc, yc, 3.4, 10, 11, STEEL_D, material=MAT_SATIN)        # 法兰箍
        a.cyl_z(xc, yc, 1.5, 2, 9, STEEL_L, material=MAT_CHROME)         # 活塞杆
        # 锁地脚盘（外伸十字垫）
        a.rrect_prism(xc - 6, xc + 6, yc - 6, yc + 6, 0, 1, 2.6, STEEL_D, material=MAT_SATIN)
        a.box(xc - 6, xc + 6, yc - 1, yc + 1, 1, 1, STEEL_L, material=MAT_CHROME)
        a.box(xc - 1, xc + 1, yc - 6, yc + 6, 1, 1, STEEL_L, material=MAT_CHROME)
        # 侧向液压斜撑
        a.box(xc - 2, xc + 2, min(yc, yc + sgn * 4), max(yc, yc + sgn * 4), 13, 15, STEEL_D, material=MAT_SATIN)
        # 顶端琥珀状态灯
        a.box(xc - 1, xc + 1, yc - 1, yc + 1, 18, 18, AMBER, material=MAT_GLASS); a.emi[18, yc, xc] = True
        chamfer_plan(a, 6, 174, 1, 98, 12)       # 脚盘随车身圆角略削角（小半径保留脚盘）
        finish(a, ao=0.14)
        parts.append(export_part(widen(a), OUT, nm, pivot=(float(xc), PY(float(yc)), 18.0), axis="z", limits=(-180.0, 180.0)))

    rig = write_rig_manifest(OUT, parts, (W, L_OUT, H))
    print("tank C-67 rig:", rig, "parts:", len(parts))
    tot = 0
    for p in parts:
        tot += p["voxels"]
        print("  %-18s off %-22s size %-14s pivot %-22s axis %-4s vox %d" % (
            p["name"], [round(v, 1) for v in p["offset"]], (p["w"], p["l"], p["h"]),
            [round(v, 1) for v in p["pivot"]], p.get("axis"), p["voxels"]))
    print("total voxels:", tot)


if __name__ == "__main__":
    main()