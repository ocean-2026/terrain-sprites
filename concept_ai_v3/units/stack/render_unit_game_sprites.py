#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.9 · 七台设计单位（载具）的游戏内精灵 + 图集（供 3D 打印厂打印 / 成品出厂使用）。

契约（与建筑精灵一致）：isometric-2:1 · yaw 45° · pitch 30° · 1 格 = 128×64 atlas px；
atlas px → 世界单位换算同 BLD_S_PX（128 px = √2 世界单位）。
单位不强行套 1×1/2×2 画幅：取景窗按真实体素包围盒计算，anchor = 履带接地中心（rig 画布中心的 cx,cy,0），
S 统一取 0.66（1 格单位尺度：车宽 ≈ 100–140 px ≈ 1 个 128 px 格），七台车互相同尺度。
输出：
  concept_ai_v3/units/sprites/game_units/unit_<key>.png   （7 张透明底）
  build/units_game/unit_atlas.png + unit_meta.json
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import unit_render as UR  # noqa: E402
import fold_unfold as FU  # noqa: E402

UNITS = HERE.parent
PROJ = UNITS.parent.parent
RIGS = UNITS / "rigs"
OUT_SPR = UNITS / "sprites" / "game_units"
OUT_BUILD = PROJ / "build" / "units_game"
OUT_SPR.mkdir(parents=True, exist_ok=True)
OUT_BUILD.mkdir(parents=True, exist_ok=True)

YAW, PITCH = 45.0, 30.0
S = 0.66                                # px / voxel：v3.11 单位尺度 —— 所有载具长/宽 ≈ 1 格（128 px）。1.32 时车宽 ≈ 2 格已偏大
PAD = 6

# 单位表（侧栏 VEHICLE 排序 = 设计时间顺序）；
# time = 打印耗时（秒）；hp = 成品血量；desc = 侧栏说明框文案（≤ 4 行）
ROSTER = [
    dict(key="p130", rig="tank_p130_rig", short="红色雷暴", name="产品 130「红色雷暴」", en="P130 RED THUNDER",
         cls="聚变电磁突击坦克 · 苏联", time=7.0, hp=950,
         desc="苏联聚变电磁突击坦克：亮色铝蓝车体 + 朱红识别条。打印 7 s · HP 950 · 重型突击单位。"),
    dict(key="t100", rig="tank_t100_rig", short="100 式", name="100 式主战坦克", en="TYPE 100 MBT",
         cls="量产型聚变电磁主战坦克 · 东亚", time=6.0, hp=850,
         desc="东亚量产型聚变电磁主战坦克：方正低矮、接口通用。打印 6 s · HP 850 · 标准主战单位。"),
    dict(key="lancex", rig="tank_lancex_rig", short="长矛-X", name="长矛-X 隐身电磁狙击坦克", en="LANCE-X",
         cls="隐身电磁狙击坦克 · 精锐", time=7.0, hp=600,
         desc="隐身电磁狙击坦克：长身管轨道炮、低矮多面体。打印 7 s · HP 600 · 远程狙击单位。"),
    dict(key="a7", rig="tank_a7_rig", short="阿基米德-7", name="阿基米德-7 聚变激光攻城车", en="ARCHIMEDES-7",
         cls="聚变激光攻城车 · 欧洲 · 玻璃大炮", time=9.0, hp=650,
         desc="欧洲聚变激光攻城车：履带移动天文台 + 光学炮塔 + 液冷散热翼。打印 9 s · HP 650 · 超远程攻城玻璃大炮。"),
    dict(key="p79", rig="tank_p79_rig", short="雪暴", name="产品 79「雪暴」聚变导弹车", en="P79 SNOWSTORM",
         cls="聚变导弹发射车 · 苏联 · 玻璃大炮", time=8.0, hp=600,
         desc="苏联重型轮式导弹车：导弹平躺凹槽车头、起竖发射聚变导弹。打印 8 s · HP 600 · 超远程战略打击玻璃大炮。"),
    dict(key="t09", rig="tank_t09_rig", short="铁砧", name="09 式「铁砧」电磁攻城自行炮", en="T09 ANVIL",
         cls="聚变电磁攻城自行炮 · 东亚 · 玻璃大炮", time=7.0, hp=700,
         desc="东亚量产型自行攻城炮：集装箱聚变舱 + 后置炮架超长电磁炮。打印 7 s · HP 700 · 攻城玻璃大炮。"),
    dict(key="490m", rig="tank_490m_rig", short="铁幕-天启", name="产品 490M「铁幕-天启」", en="P490M IRON CURTAIN",
         cls="聚变超重型特种坦克 · 苏联", time=11.0, hp=1800,
         desc="苏联四履带超重型坦克：推土碾铲 + 双联粗短电磁炮 + 铁砧厚甲 + 双管防空炮。打印 11 s · HP 1800 · 重装碾压单位。"),
    dict(key="c67", rig="tank_c67_rig", short="卡戎", name="C-67「卡戎」曲率突击坦克", en="C-67 CHARON",
         cls="曲率突击坦克 · 欧洲 · 无炮塔要塞", time=9.0, hp=1200,
         desc="欧洲无炮塔曲率突击坦克：加宽高车体全包侧裙 + 偏左短反步兵机枪 + 车尾曲率场环与缓冲壳。打印 9 s · HP 1200 · 重装突击/跃迁单位。"),
    dict(key="coilgun", rig="tank_coilgun_rig", short="雷枷", name="K-90「雷枷」电磁线圈巨炮", en="K-90 THUNDERLOCK",
         cls="电磁线圈攻城巨炮 · 超远程 · 玻璃大炮", time=12.0, hp=850,
         desc="10 级同轴驱动线圈巨炮：亮铝蓝车体 + 车尾 6 联脉冲电容罐 + 液压驻锄。打印 12 s · HP 850 · 超远程攻城玻璃大炮。"),
]


def unit_fit(rig_path):
    """按真实体素包围盒求取景窗：anchor = 履带接地中心（画布中心 cx,cy,0）。返回 fit,w,h,ax,ay。"""
    ld = UR.load_rig(rig_path)
    mnx, mxx, mny, mxy = FU.voxel_extent(ld)
    cx, cy = float(ld["center"][0]), float(ld["center"][1])
    a_w0 = (cx - cy) / math.sqrt(2.0)
    a_wy = ((cx + cy) / math.sqrt(2.0)) * 0.5
    half_w = max(a_w0 - mnx, mxx - a_w0) * S + PAD
    top = (mxy - a_wy) * S + PAD
    bot = (a_wy - mny) * S + PAD
    w = int(math.ceil(half_w * 2)); h = int(math.ceil(top + bot))
    eps = 0.001                                                       # 防止 ceil(w − 0) 的浮点误差多出 1px
    fit = (a_w0 - (w - eps) / (2.0 * S), a_w0 + (w - eps) / (2.0 * S), a_wy - (bot - eps) / S, a_wy + (top - eps) / S)
    ax = int(round(S * (a_w0 - fit[0]))); ay = int(round(S * (a_wy - fit[2])))
    assert int(math.ceil((fit[1] - fit[0]) * S)) == w and int(math.ceil((fit[3] - fit[2]) * S)) == h, (w, h, fit)
    return fit, w, h, ax, ay


def render_unit(rig_name, fit):
    ld = UR.load_rig(RIGS / rig_name / "rig.json")
    ld["center"] = np.zeros(3, dtype=np.float64)       # 渲染与 fit 同处画布坐标系（同 v3.8 修正）
    buf, _ = UR.render_scene([{"loaded": ld, "pos": (0.0, 0.0, 0.0)}], YAW, PITCH, S, pad=0, fit=fit, outline=True, emi_gain=1.1)
    return buf


def local_bbox(buf, anchor):
    a = buf[..., 3] > 100
    ys, xs = np.nonzero(a)
    if len(xs) == 0:
        return [0, 0, buf.shape[1], buf.shape[0]], 0
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return [x0 - anchor[0], y0 - anchor[1], x1 - anchor[0], y1 - anchor[1]], int(y0)


def main():
    items = []
    for u in ROSTER:
        fit, w, h, ax, ay = unit_fit(RIGS / u["rig"] / "rig.json")
        buf = render_unit(u["rig"], fit)
        assert buf.shape[1] == w and buf.shape[0] == h, (u["key"], buf.shape, (h, w))
        Image.fromarray(buf, "RGBA").save(OUT_SPR / f"unit_{u['key']}.png")
        bb, topY = local_bbox(buf, (ax, ay))
        items.append((u, buf, ax, ay, bb, topY))
        print(f"{u['key']:7s} {w}x{h} anchor=({ax},{ay})  solid y[{bb[1]},{bb[3]}] x[{bb[0]},{bb[2]}]", flush=True)

    # ---- 图集打包：货架式（按高度降序，行宽 ≤ 2048，行间 6 px 透明间隔防采样串色）----
    ATLAS_W = 2048
    order = sorted(range(len(items)), key=lambda i: -items[i][1].shape[0])
    rects = {}
    x = 4; y = 4; row_h = 0
    for i in order:
        buf = items[i][1]; h, w = buf.shape[:2]
        if x + w + 4 > ATLAS_W:
            x = 4; y += row_h + 6; row_h = 0
        rects[i] = [x, y, w, h]
        x += w + 6; row_h = max(row_h, h)
    ATLAS_H = y + row_h + 4
    atlas = np.zeros((ATLAS_H, ATLAS_W, 4), np.uint8)
    for i, (u, buf, ax, ay, bb, topY) in enumerate(items):
        rx, ry, w, h = rects[i]
        atlas[ry:ry + h, rx:rx + w] = buf
    Image.fromarray(atlas, "RGBA").save(OUT_BUILD / "unit_atlas.png")

    meta = {
        "version": "1.0.0", "generator": "concept_ai_v3/units/stack/render_unit_game_sprites.py",
        "kind": "units", "projection": {"yaw": YAW, "pitch": PITCH, "S": round(S, 4)},
        "atlas": {"image": "unit_atlas.png", "width": ATLAS_W, "height": ATLAS_H},
        "units": [],
    }
    for i, (u, buf, ax, ay, bb, topY) in enumerate(items):
        rx, ry, w, h = rects[i]
        meta["units"].append({
            "key": u["key"], "short": u["short"], "name": u["name"], "en": u["en"], "cls": u["cls"],
            "time": u["time"], "hp": u["hp"], "desc": u["desc"],
            "sprites": {"intact": {"atlasRect": [rx, ry, w, h], "anchor": [ax, ay], "localBBox": bb, "topPx": topY}},
        })
    (OUT_BUILD / "unit_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("unit_atlas", ATLAS_W, "x", ATLAS_H, (OUT_BUILD / "unit_atlas.png").stat().st_size, "B")


if __name__ == "__main__":
    main()