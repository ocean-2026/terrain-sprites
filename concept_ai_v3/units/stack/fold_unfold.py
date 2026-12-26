#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""建筑折叠 / 展开渲染器（V3 设定：纯部件运动，无溶解 / 淡入 / 充气）。

设计（按用户 2026-12-24 指示）：
  * 「集装箱」只是叫法——它就是**整座建筑的各层部件折叠收缩后的紧凑体**（高 33 vox，占 30×54 底，
    比运输车还小），并不是一个箱子。
  * 展开（unfold）= 部件运动（同一个部件，只是从折叠姿态运动到最终姿态），**没有任何 alpha 溶解 /
    淡入 / 噪声蚀刻 / 缩放充气**：
      - spread    : 折叠底座 / 细部折叠片**铺开**（同一块片材在平面上铺展到最终尺寸与位置）；
      - ground_rise: 墙体 / 塔架 / 玻璃折叠片沉入地下，整面墙**从地底升起来**（按 z≥0 平面裁切，出地为真）；
      - hinge     : 屋顶 / 吊臂 / 横梁 / 龙门绕固定铰链线**翻转**（先滑出折叠包，再绕铰链翻到位）。
  * 展开动画倒放 = 建造动画（建筑各部件绕铰链折起 / 沉入 → 收缩成超小折叠体），天然一致。

用法：
  python3 fold_unfold.py --selftest                # 校验折叠体 / 最终帧 / 时长
  python3 fold_unfold.py --target yard --test DIR  # 关键帧抽检
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import unit_render as UR  # noqa: E402
from views_to_slices import compute_normals  # noqa: E402

RIGS = HERE.parent / "rigs"
UNITS = HERE.parent

# ---------------------------------------------------------------------------
# 规格：折叠体（= 集装箱）与展开时间表
#   slots[name] = (w, l, h, cx_off, cy_off, z0)  —— 折叠片尺寸 / 相对建筑中心的中心偏移 / 底面高度
#   折叠体总高 18~21 vox、底 30×54 vox（v3.9 压矮：原 30~33 vox 太高，像竖箱；与运输车 78×33×54 相比体量更小）
#   sched 时间单位为「40 帧时间表」里的帧号（其它帧数按比例缩放）
# ---------------------------------------------------------------------------
SPECS = {
    "yard": dict(
        rig="construction_yard_rig", cx=67.5, cy=67.5, hot=(255, 172, 66), accent=(91, 224, 234),
        title="ALLIED CONSTRUCTION YARD", sub="FOLDED BUNDLE → ALLIED CONSTRUCTION YARD",
        game=dict(S=2.78, w=512),
        slots={
            "L1_base":    (30, 54, 3, 0.0, 0.0, 0.0),
            "L2_body":    (26, 46, 5, 1.0, 0.0, 3.0),
            "L3_roof":    (24, 42, 4, -1.0, 2.0, 8.0),
            "L4_tower":   (14, 14, 4, -4.0, -12.0, 12.0),
            "L5_boom":    (28, 8, 2, 2.0, 8.0, 16.0),
            "L6_details": (22, 38, 2, 0.0, 2.0, 18.0),
        },
        # 模式: spread(t0,t1) | ground_rise(ts0,ts1,tr0,tr1) | hinge(t0,tA,t1,axis,ang,anchor(u,v,w))
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_body":    ("ground_rise", 3, 9, 7, 20),
            "L4_tower":   ("ground_rise", 4, 10, 9, 22),
            "L3_roof":    ("hinge", 14, 19, 30, "x", 90.0, (0.5, 1.0, 0.0)),
            "L5_boom":    ("hinge", 20, 24, 33, "z", 90.0, (0.08, 0.5, 0.0)),
            "L6_details": ("spread", 23, 35),
        },
    ),
    "printer": dict(
        rig="printer_factory_rig", cx=47.5, cy=47.5, hot=(64, 198, 248), accent=(91, 224, 234),
        title="3D LASER PRINTING FACTORY", sub="FOLDED BUNDLE → 3D LASER PRINTING FACTORY",
        # v3.11：打印厂改为 3×3 格（w = 128*3 = 384；S 同比例放大 1.5×：底菱形 96√2 vox × S = 384 px）
        game=dict(S=384.0 / (96.0 * math.sqrt(2.0)), w=384),
        slots={
            "L1_base":    (30, 54, 3, 0.0, 0.0, 0.0),
            "L2_frame":   (26, 46, 5, 0.0, 0.0, 3.0),
            "L3_glass":   (24, 42, 4, 0.0, 2.0, 8.0),
            "L4_gantry":  (26, 44, 3, 0.0, 0.0, 12.0),
            "L5_bridge":  (24, 8, 3, 0.0, 6.0, 15.0),
            "L6_details": (20, 36, 2, 0.0, 0.0, 18.0),
        },
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_frame":   ("ground_rise", 3, 9, 7, 21),
            "L3_glass":   ("ground_rise", 5, 11, 10, 24),
            "L4_gantry":  ("hinge", 13, 18, 30, "x", 90.0, (0.5, 1.0, 0.0)),
            "L5_bridge":  ("hinge", 19, 23, 34, "y", 90.0, (0.0, 0.5, 0.0)),
            "L6_details": ("spread", 23, 35),
        },
    ),
    # =====================================================================
    # v3.8（2026-12-24）：三座全新能源建筑的折叠体（集装箱）规格
    #   折叠体底 30×54 vox · 高 30~33 vox（与建造场箱 / 打印厂箱同量级，比运输车 78×33×54 小）
    #   展开 = 纯部件运动：底座铺开 spread / 墙体·塔架·冷却塔·恒温柱自地底升起 ground_rise /
    #         线圈环（对应屋顶）绕 x 轴铰链翻转 hinge / 细部铺开 spread
    # =====================================================================
    "fusion": dict(
        rig="fusion_plant_rig", cx=67.5, cy=67.5, hot=(255, 172, 66), accent=(91, 224, 234),
        title="NUCLEAR FUSION POWER PLANT", sub="FOLDED BUNDLE → NUCLEAR FUSION POWER PLANT",
        game=dict(S=1.39, w=256),   # v3.11：聚变电厂改 2×2 格 —— S 减半(2.78→1.39)、画幅 512→256；取景窗世界范围不变，rig 整座缩到 2 格
        # v3.11：聚变电厂改 2×2 后 S 减半（1.39）→ 折叠槽位按 1.35× 放大，折叠体屏幕尺寸回到 ~111×80 px（与打印厂箱 / 约束环箱同量级、小于运输车）
        slots={
            "L1_base":    (40, 72, 4, 0.0, 0.0, 0.0),      # 基座折叠片
            "L2_vessel":  (35, 62, 7, 0.0, 1.4, 4.0),      # 环形真空室折叠片
            "L5_cooling": (32, 51, 6, 1.4, 4.0, 11.0),     # 散热翅片塔 + 冷却塔折叠片
            "L4_core":    (19, 19, 6, -4.0, -15.0, 17.0),  # 中央低温恒温柱折叠片
            "L3_coils":   (30, 57, 4, -1.4, -2.7, 23.0),   # 8 组 D 形超导线圈（顶盖，铰链翻转）
            "L6_details": (27, 49, 3, 2.7, 0.0, 27.0),     # 变压器 / 母线桥 / 冷却液罐（细部片）
        },
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_vessel":  ("ground_rise", 3, 9, 7, 20),
            "L5_cooling": ("ground_rise", 4, 10, 10, 24),
            "L4_core":    ("ground_rise", 5, 11, 12, 26),
            "L3_coils":   ("hinge", 14, 19, 30, "x", 90.0, (0.5, 1.0, 0.0)),
            "L6_details": ("spread", 23, 35),
        },
    ),
    "ring": dict(
        rig="confinement_ring_rig", cx=47.5, cy=47.5, hot=(64, 198, 248), accent=(91, 224, 234),
        title="CONFINEMENT RING DEVICE", sub="FOLDED BUNDLE → CONFINEMENT RING DEVICE",
        game=dict(S=256.0 / (96.0 * math.sqrt(2.0)), w=256),
        slots={
            "L1_base":    (30, 54, 3, 0.0, 0.5, 0.0),
            "L2_pillars": (26, 44, 5, 0.0, 0.0, 3.0),
            "L4_core":    (12, 12, 4, -4.0, -10.0, 8.0),
            "L3_ring":    (24, 42, 3, 1.0, 2.0, 12.0),
            "L5_details": (20, 36, 3, 0.0, 0.0, 15.0),
        },
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_pillars": ("ground_rise", 3, 9, 7, 20),
            "L4_core":    ("ground_rise", 4, 10, 9, 22),
            "L3_ring":    ("hinge", 14, 19, 30, "x", 90.0, (0.5, 1.0, 0.0)),
            "L5_details": ("spread", 23, 35),
        },
    ),
    "antimatter": dict(
        rig="antimatter_plant_rig", cx=67.5, cy=67.5, hot=(255, 120, 208), accent=(91, 224, 234),
        title="ANTIMATTER POWER PLANT", sub="FOLDED BUNDLE → ANTIMATTER POWER PLANT",
        game=dict(S=2.78, w=512),
        slots={
            "L1_base":    (30, 54, 3, 0.0, 0.0, 0.0),
            "L2_shield":  (26, 46, 5, 0.0, 1.0, 3.0),
            "L5_towers":  (24, 40, 4, 1.0, 2.0, 8.0),
            "L4_trap":    (14, 14, 4, -3.0, -11.0, 12.0),
            "L3_coils":   (22, 42, 3, -1.0, -2.0, 16.0),
            "L6_details": (20, 36, 2, 2.0, 0.0, 19.0),
        },
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_shield":  ("ground_rise", 3, 9, 7, 20),
            "L5_towers":  ("ground_rise", 4, 10, 10, 24),
            "L4_trap":    ("ground_rise", 5, 11, 12, 26),
            "L3_coils":   ("hinge", 14, 19, 30, "x", 90.0, (0.5, 1.0, 0.0)),
            "L6_details": ("spread", 23, 35),
        },
    ),
    # =====================================================================
    # v3.14（2026-12-26）：电磁线圈巨炮（2×2 防御建筑）折叠体（集装箱）规格
    #   折叠体底 30×54 vox；展开 = 纯部件运动：基座铺开 spread / 炮座·电源舱自地底升起 ground_rise /
    #   线圈炮身（仰起 30° 的整根炮）随炮座升起后复位铺开 spread / 细部铺开 spread
    #   初始槽位为父代理估的初值，渲染后按集装箱观感微调
    # =====================================================================
    "coilcannon": dict(
        rig="coilcannon_rig", cx=171.5, cy=47.5, hot=(64, 198, 248), accent=(91, 224, 234),
        title="COIL CANNON EMPLACEMENT", sub="FOLDED BUNDLE → COIL CANNON EMPLACEMENT",
        # v3.19：红警2法国巨炮式——方形装甲大炮塔 79×73×72 + 218 体素细长身管，预置仰角 36° → 22°（炮身放平、长炮更横）；
        # L3 枢轴 limits (-14, +32) → 俯仰范围 俯角 10° .. 仰角 36°；L3 转折后 bbox 209×51×96 off[124,23,34]（更宽更矮）
        # 画布 344 宽 → 448 画幅右余量仅 3px（炮口描边贴边）→ 加宽到 472 宽（仍 2×2 占地 cells=2：底菱形半高 64）；实测留白 L124/T5/R15/B17，span 333px
        game=dict(S=256.0 / (96.0 * math.sqrt(2.0)), w=472, cells=2, top_pad=6.0),
        # v3.19 rig 画布 344×96×176、center 171.5,47.5；L1 77×77×10 off[134,10,0] · L2 79×73×72 off[130,12,8] · L3 209×51×96 off[124,23,34] · L4 89×81×16 off[128,6,6] · L5 87×91×16 off[129,5,8]
        # 折叠体总高 20 vox（L1 0..4 · L2 4..10 · L4 10..13 · L3 13..18 · L5 18..20），footprint 44×52；L3 细长炮身折叠片 44×16×5 横搭在顶上（不压扁）；
        # L4/L5 取 3 / 2 厚 + 内缩 footprint（28×36 / 22×30）避免重采样在顶部留浮空碎点
        slots={
            "L1_base":    (32, 52, 4, 0.0, 0.0, 0.0),
            "L2_mount":   (30, 40, 6, 0.0, 1.0, 4.0),
            "L4_power":   (28, 36, 3, 0.0, 1.0, 10.0),
            "L3_coilgun": (44, 16, 5, 0.0, -2.0, 13.0),
            "L5_details": (22, 30, 2, 0.0, 1.0, 18.0),
        },
        sched={
            "L1_base":    ("spread", 1, 12),
            "L2_mount":   ("ground_rise", 3, 9, 7, 20),
            "L4_power":   ("ground_rise", 4, 10, 9, 22),
            "L3_coilgun": ("spread", 14, 24),
            "L5_details": ("spread", 23, 35),
        },
    ),
}

TEAM_SRC = [(47, 143, 216), (74, 168, 236), (32, 99, 158)]     # 阵营色三档（BL / BL_L / BL_D，与 team_color.CODES 同序）
SCHED_LEN = 40          # 时间表基准帧数
SETTLE_FROM = 36        # 之后的帧直接画整座建筑（与静态精灵逐像素一致）
GAME_FPS = 14


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def clamp01(t):
    return max(0.0, min(1.0, t))


def rot_matrix(axis, deg):
    """绕 +x / +y / +z 轴的右手旋转矩阵（世界坐标 x,y,z 顺序）。"""
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])
    if axis == "y":
        return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


# ---------------------------------------------------------------------------
# 体素体积工具
# ---------------------------------------------------------------------------
def _bounds(src, dst):
    i = np.arange(dst)
    st = (i * src) // dst
    en = np.maximum(st + 1, -((-(i + 1) * src) // dst))
    en = np.minimum(en, src)
    return st.astype(np.int64), en.astype(np.int64)


def _cum(a):
    c = a.astype(np.float64)
    for ax in range(3):
        pad = [(0, 0)] * c.ndim
        pad[ax] = (1, 0)
        c = np.cumsum(np.pad(c, pad, mode="constant"), axis=ax)
    return c


def _box(C, s, e):
    z0, y0, x0 = s
    z1, y1, x1 = e
    return (C[np.ix_(z1, y1, x1)] - C[np.ix_(z0, y1, x1)] - C[np.ix_(z1, y0, x1)] - C[np.ix_(z1, y1, x0)]
            + C[np.ix_(z0, y0, x1)] + C[np.ix_(z0, y1, x0)] + C[np.ix_(z1, y0, x0)] - C[np.ix_(z0, y0, x0)])


def resample_vol(vol, dims):
    """把体积盒式重采样到 dims=(h2,l2,w2)：occ=盒内任一占位；rgb=占位体素均值；emi=任一；mat=最近邻。"""
    H, L, W = vol["occ"].shape
    h2, l2, w2 = int(dims[0]), int(dims[1]), int(dims[2])
    if (h2, l2, w2) == (H, L, W):
        return {k: vol[k].copy() for k in ("occ", "rgb", "emi", "mat")}
    occ = vol["occ"].astype(np.float32)
    C = _cum(occ)
    s = _bounds(H, h2), _bounds(L, l2), _bounds(W, w2)
    st = (s[0][0], s[1][0], s[2][0])
    en = (s[0][1], s[1][1], s[2][1])
    cnt = _box(C, st, en)
    occ2 = cnt > 0.5
    rgb = vol["rgb"].astype(np.float32) * occ[..., None]
    C2 = _cum(rgb)
    rgb2 = _box(C2, st, en) / np.maximum(cnt, 1.0)[..., None]
    C3 = _cum(vol["emi"].astype(np.float32) * occ)
    emi2 = _box(C3, st, en) > 0.5
    mids = tuple(((s[k][0] + s[k][1]) // 2).astype(np.int64) for k in range(3))
    mat2 = vol["mat"][np.ix_(mids[0], mids[1], mids[2])]
    return dict(occ=occ2, rgb=np.clip(np.rint(rgb2), 0, 255).astype(np.uint8), emi=emi2 & occ2, mat=mat2)


def make_item(name, vol, x0, y0, z0):
    """体积（画布体素坐标框 x0,y0,z0 + vol 数组）→ unit_render item（center=0, pos=框左下角）。"""
    occ, rgb, emi, mat = vol["occ"], vol["rgb"], vol["emi"], vol["mat"]
    if not occ.any():
        return None
    zs, ys, xs = np.nonzero(occ)
    za, zb = int(zs.min()), int(zs.max()) + 1
    ya, yb = int(ys.min()), int(ys.max()) + 1
    xa, xb = int(xs.min()), int(xs.max()) + 1
    o = occ[za:zb, ya:yb, xa:xb].copy()
    c = rgb[za:zb, ya:yb, xa:xb].copy()
    e = (emi[za:zb, ya:yb, xa:xb] & o).copy()
    m = mat[za:zb, ya:yb, xa:xb].copy()
    h, l, w = o.shape
    rgba = np.zeros((h, l, w, 4), dtype=np.uint8)
    rgba[o, :3] = c[o]
    rgba[o, 3] = 255
    nrm = compute_normals(rgba)[..., :3].astype(np.float32) / 127.5 - 1.0
    pname = name + "_p"
    part = {"name": pname, "w": w, "l": l, "h": h, "offset": [0.0, 0.0, 0.0], "pivot": [0.0, 0.0, 0.0], "axis": None}
    loaded = {"bounds": {"w": w, "l": l, "h": h}, "center": np.zeros(3, dtype=np.float64), "parts": [part],
              "vols": {pname: {"occ": o, "rgb": c, "norm": nrm, "mat": m, "emi": e}}}
    return {"loaded": loaded, "pos": (float(x0 + xa), float(y0 + ya), float(z0 + za)), "yaw_deg": 0.0}


class FoldRenderer:
    """建筑 ⇄ 折叠体 的状态求值 + 渲染。t 以「帧」计（0..N-1，N 帧覆盖 40 单位时间表）。"""

    def __init__(self, target, N=SCHED_LEN, yaw=45.0, pitch=30.0, fit=None, S=1.0, pad=0, outline=True, emi_boost=1.10,
                 recolor=None):
        self.name = target
        self.tg = SPECS[target]
        self.N = int(N)
        self.yaw, self.pitch = float(yaw), float(pitch)
        self.fit, self.S, self.pad, self.outline = fit, float(S), int(pad), outline
        self.emi_boost = float(emi_boost)
        self.cx, self.cy = self.tg["cx"], self.tg["cy"]
        ld = UR.load_rig(RIGS / self.tg["rig"] / "rig.json")
        self.parts = {}
        self.slots = {}
        for p in ld["parts"]:
            nm = p["name"]
            v = ld["vols"][nm]
            off = [float(a) for a in p["offset"]]
            w, l, h = int(p["w"]), int(p["l"]), int(p["h"])
            assert nm in self.tg["slots"], f"{target}: rig part {nm} missing in slots"
            assert nm in self.tg["sched"], f"{target}: rig part {nm} missing in sched"
            sw, sl, sh, sox, soy, sz0 = self.tg["slots"][nm]
            rgb_ = v["rgb"].copy()
            if recolor:
                team = v.get("team")
                if team is not None and team.any():
                    # v3.7+ rig：shade_surface() 之后精确 RGB 已不存在 → 按 team 掩码（1=BL 2=BL_L 3=BL_D）换色，保留明暗
                    for code, (src, dst) in enumerate(zip(TEAM_SRC, [mm[1] for mm in recolor]), 1):
                        m = team == code
                        if not m.any():
                            continue
                        s_ = np.asarray(src, np.float32); d_ = np.asarray(dst, np.float32)
                        t = (rgb_[m].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)) / float(s_ @ np.array([0.299, 0.587, 0.114], np.float32))
                        rgb_[m] = np.clip(d_[None, :] * t[:, None], 0, 255).astype(np.uint8)
                else:
                    for src, dst in recolor:
                        m = (rgb_[..., 0] == src[0]) & (rgb_[..., 1] == src[1]) & (rgb_[..., 2] == src[2])
                        rgb_[m] = dst
            self.slots[nm] = dict(w=sw, l=sl, h=sh, cx=self.cx + sox, cy=self.cy + soy, z0=sz0, cz=sz0 + sh * 0.5)
            self.parts[nm] = dict(
                name=nm, w=w, l=l, h=h,
                occ=v["occ"].copy(), rgb=rgb_, mat=v["mat"].copy(), emi=v["emi"].copy(),
                x0=off[0], y0=off[1], z0=off[2],
                cx=off[0] + w * 0.5, cy=off[1] + l * 0.5, cz=off[2] + h * 0.5,
                slot=dict(w=sw, l=sl, h=sh, cx=self.cx + sox, cy=self.cy + soy, z0=sz0, cz=sz0 + sh * 0.5),
            )
        # 整座建筑合并卷（最终帧 / 静态精灵 / 展示页取景）
        Wc, Lc, Hc = int(ld["bounds"]["w"]), int(ld["bounds"]["l"]), int(ld["bounds"]["h"])
        self.Wc, self.Lc, self.Hc = Wc, Lc, Hc
        occ = np.zeros((Hc, Lc, Wc), bool); rgb = np.zeros((Hc, Lc, Wc, 3), np.uint8)
        emi = np.zeros((Hc, Lc, Wc), bool); mat = np.zeros((Hc, Lc, Wc), np.uint8)
        for nm, p in self.parts.items():
            x0, y0, z0 = int(p["x0"]), int(p["y0"]), int(p["z0"])
            sl = (slice(z0, z0 + p["h"]), slice(y0, y0 + p["l"]), slice(x0, x0 + p["w"]))
            m = p["occ"]
            occ[sl] |= m
            rgb[sl][m] = p["rgb"][m]
            emi[sl] |= p["emi"] & m
            mat[sl][m] = p["mat"][m]
        self.merged = dict(occ=occ, rgb=rgb, emi=emi, mat=mat)
        self.full_item = make_item("full", self.merged, 0, 0, 0)
        self._final = {nm: make_item(nm, dict(occ=p["occ"], rgb=p["rgb"], emi=p["emi"], mat=p["mat"]),
                                     p["x0"], p["y0"], p["z0"]) for nm, p in self.parts.items()}
        self._foldcache = {}
        self._rcache = {}
        self._dcache = {}
        # 稳定噪声卷（所有部件共用，按归一化 UVW 取样 → 重采样不闪烁）
        rng = np.random.default_rng(20261224)
        self.noise = rng.random((64, 64, 64), dtype=np.float32)

    # ---- 折叠片体积（缓存）----
    def folded_vol(self, nm, dims=None):
        p = self.parts[nm]
        sl = p["slot"]
        dims = (sl["h"], sl["l"], sl["w"]) if dims is None else dims
        key = (nm, dims)
        if key not in self._rcache:
            self._rcache[key] = resample_vol(dict(occ=p["occ"], rgb=p["rgb"], emi=p["emi"], mat=p["mat"]), dims)
        return self._rcache[key]

    @staticmethod
    def _clipz(vol, zcut):
        """裁掉 z < zcut 的体素（地下部分）。返回 (vol, dz) 或 None。"""
        if zcut <= 0:
            return vol, 0
        H = vol["occ"].shape[0]
        if zcut >= H:
            return None
        out = dict(occ=vol["occ"].copy(), rgb=vol["rgb"], emi=vol["emi"].copy(), mat=vol["mat"])
        out["occ"][:zcut] = False
        out["emi"][:zcut] = False
        if not out["occ"].any():
            return None
        return out, zcut

    def _noise_lookup(self, dims, box=None):
        """稳定噪声：按「整卷归一化坐标」取样（box=(x0,y0,z0,w,l,h) 给出该块在整卷中的位置；
        省略时视为整卷本身）。同世界位置的不同重采样分辨率拿到同一噪声 → 互补蚀刻不闪烁。"""
        h, l, w = dims
        key = (dims, box)
        if key not in self._dcache:
            if box is None:
                x0, y0, z0, Wf, Lf, Hf = 0, 0, 0, self.Wc, self.Lc, self.Hc
            else:
                x0, y0, z0, Wf, Lf, Hf = box
            fx = x0 + (np.arange(w) + 0.5) / w * Wf
            fy = y0 + (np.arange(l) + 0.5) / l * Lf
            fz = z0 + (np.arange(h) + 0.5) / h * Hf
            ix = np.clip((fx / self.Wc * 64).astype(int), 0, 63)
            iy = np.clip((fy / self.Lc * 64).astype(int), 0, 63)
            iz = np.clip((fz / self.Hc * 64).astype(int), 0, 63)
            self._dcache[key] = self.noise[np.ix_(iz, iy, ix)]
        return self._dcache[key]

    # ---- 折叠片（槽位原样）----
    def _slot_item(self, nm):
        sl = self.slots[nm]
        v = self.folded_vol(nm)
        return make_item(nm, v, sl["cx"] - sl["w"] * 0.5, sl["cy"] - sl["l"] * 0.5, sl["z0"])

    def _pose_item(self, nm, dims, theta_deg, axis, center, anchor, zclip=True, name=None):
        """同一部件（重采样到 dims 的体素卷）经刚体变换：绕自身 anchor 点所在、平行 axis 的轴旋转
        theta_deg，再把盒中心放到 center；最近邻+2×2×2 超采样光栅化回轴对齐体素网格（z<0 被地面裁掉）。"""
        h, l, w = int(dims[0]), int(dims[1]), int(dims[2])
        nm = nm or self.name
        v = self.folded_vol(nm, (h, l, w))
        occ, rgb, emi, mat = v["occ"], v["rgb"], v["emi"], v["mat"]
        a = np.array([(anchor[0] - 0.5) * w, (anchor[1] - 0.5) * l, (anchor[2] - 0.5) * h])
        R = rot_matrix(axis, theta_deg)
        c = np.array(center, dtype=np.float64)
        cor = np.array([[sx * w * 0.5, sy * l * 0.5, sz * h * 0.5] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
        wc = (cor - a) @ R.T + a + c
        x0 = int(math.floor(wc[:, 0].min())); x1 = int(math.ceil(wc[:, 0].max()))
        y0 = int(math.floor(wc[:, 1].min())); y1 = int(math.ceil(wc[:, 1].max()))
        z0 = int(math.floor(wc[:, 2].min())); z1 = int(math.ceil(wc[:, 2].max()))
        if zclip:
            z0 = max(z0, 0)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return None
        gx = np.arange(x0, x1, dtype=np.float64) + 0.5
        gy = np.arange(y0, y1, dtype=np.float64) + 0.5
        gz = np.arange(z0, z1, dtype=np.float64) + 0.5
        X, Y, Z = np.meshgrid(gx, gy, gz, indexing="ij")      # (nx, ny, nz)
        shp = X.shape
        out_occ = np.zeros(shp, bool)
        out_rgb = np.zeros(shp + (3,), np.uint8)
        out_emi = np.zeros(shp, bool)
        out_mat = np.zeros(shp, np.uint8)
        Rt = R.T
        offs = (-0.25, 0.25)
        for dx in offs:
            for dy in offs:
                for dz in offs:
                    wx = X + dx - c[0] - a[0]
                    wy = Y + dy - c[1] - a[1]
                    wz = Z + dz - c[2] - a[2]
                    px = wx * Rt[0, 0] + wy * Rt[1, 0] + wz * Rt[2, 0] + a[0] + w * 0.5
                    py = wx * Rt[0, 1] + wy * Rt[1, 1] + wz * Rt[2, 1] + a[1] + l * 0.5
                    pz = wx * Rt[0, 2] + wy * Rt[1, 2] + wz * Rt[2, 2] + a[2] + h * 0.5
                    ix = np.floor(px).astype(np.int32); iy = np.floor(py).astype(np.int32); iz = np.floor(pz).astype(np.int32)
                    ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < l) & (iz >= 0) & (iz < h)
                    ix = np.clip(ix, 0, w - 1); iy = np.clip(iy, 0, l - 1); iz = np.clip(iz, 0, h - 1)
                    hit = ok & occ[iz, iy, ix]
                    new = hit & ~out_occ
                    if new.any():
                        out_occ |= new
                        out_rgb[new] = rgb[iz[new], iy[new], ix[new]]
                        out_emi[new] = emi[iz[new], iy[new], ix[new]]
                        out_mat[new] = mat[iz[new], iy[new], ix[new]]
        if not out_occ.any():
            return None
        vol = dict(occ=out_occ.transpose(2, 1, 0), rgb=out_rgb.transpose(2, 1, 0, 3),
                   emi=out_emi.transpose(2, 1, 0), mat=out_mat.transpose(2, 1, 0))
        return make_item(nm + "_R", vol, float(x0), float(y0), float(z0))

    def _lerp_dims(self, nm, k):
        p = self.parts[nm]; sl = self.slots[nm]
        return (max(1, int(round(sl["h"] + (p["h"] - sl["h"]) * k))),
                max(1, int(round(sl["l"] + (p["l"] - sl["l"]) * k))),
                max(1, int(round(sl["w"] + (p["w"] - sl["w"]) * k))))

    # ---- 状态求值：返回 (items, emi_gain) ----
    def items_at(self, t):
        """t: 帧号（0..N-1，N 帧映射到 40 单位时间表）。返回 (items, emi_gain)。"""
        u = float(t) * (SCHED_LEN - 1) / max(1, self.N - 1)
        if u >= SETTLE_FROM - 0.001:
            return [self.full_item], 1.0
        items = []
        for nm, p in self.parts.items():
            sch = self.tg["sched"][nm]
            mode = sch[0]
            sl = self.slots[nm]
            if mode == "spread":
                # 折叠片铺开：同一片材在平面上铺展到最终尺寸（中心同步移到最终位置）
                _, t0, t1 = sch
                if u <= t0:
                    it = self._slot_item(nm)
                    if it: items.append(it)
                elif u >= t1:
                    items.append(self._final[nm])
                else:
                    k = ease_out((u - t0) / (t1 - t0))
                    dims = self._lerp_dims(nm, k)
                    cx = sl["cx"] + (p["cx"] - sl["cx"]) * k
                    cy = sl["cy"] + (p["cy"] - sl["cy"]) * k
                    cz = sl["cz"] + (p["cz"] - sl["cz"]) * k
                    v = self.folded_vol(nm, dims)
                    it = make_item(nm, v, cx - dims[2] * 0.5, cy - dims[1] * 0.5, cz - dims[0] * 0.5)
                    if it: items.append(it)
            elif mode == "ground_rise":
                # 折叠片沉入地下；整面墙 / 塔从 z≥0 平面裁切自地底升起（纯平移）
                _, ts0, ts1, tr0, tr1 = sch
                if u < ts1:
                    k = ease(clamp01((u - ts0) / max(1e-6, ts1 - ts0)))
                    sink = k * (sl["z0"] + sl["h"] + 1.5)
                    cz = sl["cz"] - sink
                    z0 = cz - sl["h"] * 0.5
                    v = self.folded_vol(nm)
                    zd = int(math.ceil(max(0.0, -z0)))
                    res = self._clipz(v, zd)
                    if res is not None:
                        vv, dz = res
                        it = make_item(nm, vv, sl["cx"] - sl["w"] * 0.5, sl["cy"] - sl["l"] * 0.5, z0 + dz)
                        if it: items.append(it)
                if u >= tr0:
                    k = ease(clamp01((u - tr0) / max(1e-6, tr1 - tr0)))
                    dz = -(p["z0"] + p["h"] + 1.0) * (1.0 - k)
                    if abs(dz) < 1e-9:
                        items.append(self._final[nm])
                    else:
                        zd = int(math.ceil(-dz))
                        v = dict(occ=p["occ"], rgb=p["rgb"], emi=p["emi"], mat=p["mat"])
                        res = self._clipz(v, zd)
                        if res is not None:
                            vv, cut = res
                            it = make_item(nm, vv, p["x0"], p["y0"], p["z0"] + dz + cut)
                            if it: items.append(it)
            elif mode == "hinge":
                # 铰链翻转：A 段从折叠包滑出并转到「折起姿态」→ B 段绕固定铰链线翻到位（同时伸展到最终尺寸）
                _, t0, tA, t1, axis, ang, anchor = sch
                if u <= t0:
                    it = self._slot_item(nm)
                    if it: items.append(it)
                elif u >= t1:
                    items.append(self._final[nm])
                else:
                    hs, ls, ws = sl["h"], sl["l"], sl["w"]
                    a_s = np.array([(anchor[0] - 0.5) * ws, (anchor[1] - 0.5) * ls, (anchor[2] - 0.5) * hs])
                    a_f = np.array([(anchor[0] - 0.5) * p["w"], (anchor[1] - 0.5) * p["l"], (anchor[2] - 0.5) * p["h"]])
                    c_slot = np.array([sl["cx"], sl["cy"], sl["cz"]])
                    c_final = np.array([p["cx"], p["cy"], p["cz"]])
                    H = c_final + a_f                      # 固定铰链点（世界）
                    c_B0 = H - a_s                         # B 段起点盒中心：铰链挂在 H 上、折起姿态
                    if u <= tA:
                        ka = ease(clamp01((u - t0) / max(1e-6, tA - t0)))
                        c = c_slot + (c_B0 - c_slot) * ka
                        theta = ang * ka
                        dims = (hs, ls, ws)
                    else:
                        kb = clamp01((u - tA) / max(1e-6, t1 - tA))
                        kd = ease_out(clamp01(kb / 0.5))          # 尺寸在翻转前半段先伸展到位（翻转时是完整尺寸的板）
                        dims = self._lerp_dims(nm, kd)
                        a_k = np.array([(anchor[0] - 0.5) * dims[2], (anchor[1] - 0.5) * dims[1], (anchor[2] - 0.5) * dims[0]])
                        c = H - a_k
                        theta = ang * (1.0 - ease(kb))
                    it = self._pose_item(nm, dims, theta, axis, c, anchor)
                    if it: items.append(it)
        emi = 1.0 if (u < 3.0 or u > 34.0) else self.emi_boost
        return items, emi

    # ---- 渲染一帧 ----
    def render(self, t):
        items, emi = self.items_at(t)
        buf, mapper = UR.render_scene(items, self.yaw, self.pitch, self.S, pad=self.pad, fit=self.fit,
                                      emi_gain=emi, outline=self.outline)
        return buf, mapper


# ---------------------------------------------------------------------------
# 取景窗（游戏契约 / 展示页）
# ---------------------------------------------------------------------------
def voxel_extent(ld):
    """按真实体素（不是 bbox 角）在原始画布坐标下求相机包围盒 (minx,maxx,miny,maxy)（yaw45/pitch30）。"""
    mnx = mny = 1e9; mxx = mxy = -1e9
    for p in ld["parts"]:
        v = ld["vols"][p["name"]]
        zs, ys, xs = np.nonzero(v["occ"])
        if len(zs) == 0:
            continue
        X = xs.astype(np.float64) + p["offset"][0] + 0.5
        Y = ys.astype(np.float64) + p["offset"][1] + 0.5
        Z = zs.astype(np.float64) + p["offset"][2] + 0.5
        px = (X - Y) / math.sqrt(2.0)
        py = (X + Y) / math.sqrt(2.0) * 0.5 - Z * 0.8660254037844386
        mnx = min(mnx, float(px.min())); mxx = max(mxx, float(px.max()))
        mny = min(mny, float(py.min())); mxy = max(mxy, float(py.max()))
    return mnx, mxx, mny, mxy


def game_fit(target):
    """游戏契约取景窗（原始画布体素坐标）：anchor = 底菱形中心 (cx,cy,0)；
    画布宽 = 128*cell（由底菱形定死），高 = 顶点留 1.5px 到 底菱形下顶点；S 由 atlas px / voxel 定。"""
    tg = SPECS[target]
    g = tg["game"]
    cx, cy = tg["cx"], tg["cy"]
    S = g["S"]
    cell = int(g.get("cells", g["w"] // 128))      # v3.17：宽画幅（如 384 宽 2×2 坐标）时 cells 单独给，底菱形半高仍按占地
    half_w = g["w"] * 0.5
    half_h = 32 * cell
    ld = UR.load_rig(RIGS / tg["rig"] / "rig.json")
    mnx, mxx, mny, mxy = voxel_extent(ld)
    a_w0 = (cx - cy) / math.sqrt(2.0)
    a_wy = ((cx + cy) / math.sqrt(2.0)) * 0.5
    top_pad = float(g.get("top_pad", 1.5))          # v3.16：高炮管（巴黎大炮式长身管）顶部留白，避免描边顶到画布上沿
    fit = (a_w0 - half_w / S, a_w0 + half_w / S, mny - top_pad / S, a_wy + half_h / S)
    w = int(math.ceil((fit[1] - fit[0]) * S))
    h = int(math.ceil((fit[3] - fit[2]) * S))
    anchor_x = int(round(S * (a_w0 - fit[0])))
    anchor_y = int(round(S * (a_wy - fit[2])))
    assert w == g["w"] and anchor_x == g["w"] // 2, f"{target}: w={w} anchor_x={anchor_x}"
    return fit, S, w, h, anchor_x, anchor_y


def showcase_fit(target):
    """展示页取景窗：包住整座建筑（含地面以下升起前的留白取整座），16:13 画幅。"""
    tg = SPECS[target]
    R = FoldRenderer(target, N=1, yaw=24.0, pitch=30.0, S=1.0)
    mnx, mxx, mny, mxy = UR.camera_extent([R.full_item], 24.0, 30.0)
    fit = (mnx - 3.0, mxx + 3.0, mny - 3.2, mxy + 3.0)
    return fit


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="yard", choices=list(SPECS.keys()))
    ap.add_argument("--test", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        for tg in ("yard", "printer", "fusion", "ring", "antimatter"):
            fit, S, w_, h_, ax_, ay_ = game_fit(tg)
            R = FoldRenderer(tg, N=SCHED_LEN, yaw=45.0, pitch=30.0, fit=fit, S=S, pad=0, outline=True)
            t0 = time.time()
            for tt in (0, 6, 12, 18, 24, 30, 36, 39):
                buf, mp = R.render(tt)
                print(tg, "t", tt, buf.shape, "items", len(R.items_at(tt)[0]), flush=True)
            print(tg, "per-frame ~", round((time.time() - t0) / 8, 2), "s", flush=True)
        sys.exit(0)
    if args.test:
        d = Path(args.test); d.mkdir(parents=True, exist_ok=True)
        fit, S, w_, h_, ax_, ay_ = game_fit(args.target)
        R = FoldRenderer(args.target, N=SCHED_LEN, yaw=45.0, pitch=30.0, fit=fit, S=S, pad=0, outline=True)
        for tt in (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 39):
            buf, _ = R.render(tt)
            Image.fromarray(buf, "RGBA").save(d / f"t_{tt:02d}.png")
        print("test frames ->", d)