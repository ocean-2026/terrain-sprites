#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坦克 8 向朝向帧图集（v1 分层前的整车刚性朝向帧）。

契约与静态单位精灵一致：isometric-2:1 · yaw 45° · pitch 30° · S=0.66。
每台车按 8 个车体朝向（绕 z 每 45°）渲染中性炮塔/炮管整车；取景窗取 8 朝向投影包围盒并集，
保证侧后视图不被裁切。变体：blue/red/placeholder × intact/damaged（damaged 由 intact 帧做受损后处理）。

输出（独立图集，不覆盖既有 unit_atlas.png）：
  build/units_game/unit_dir_atlas.png
  build/units_game/unit_dir_meta.json
meta 每台：frameSize、anchor、dir.{intact,damaged,red,red_damaged,placeholder} 各 8 帧 rect。
阵亡/爆炸帧、炮塔独立转向切片在后续增量（本版 death 留空）。
"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import unit_render as UR  # noqa: E402
import render_unit_game_sprites as RU   # noqa: E402  (ROSTER / S / PAD / YAW / PITCH)
import render_units_game_sprites as BU  # noqa: E402  (recolor_rig / make_damaged / TEAM)

RIGS = HERE.parent / "rigs"
OUT_BUILD = HERE.parent.parent.parent / "build" / "units_game"
OUT_BUILD.mkdir(parents=True, exist_ok=True)

NDIR = 8
DIR_STEP = 360.0 / NDIR


def common_fit(ld):
    """8 个朝向的投影包围盒并集；返回 fit,w,h,ax,ay（锚点 = 车体中心投影）。"""
    mnx = mny = 1e9
    mxx = mxy = -1e9
    for k in range(NDIR):
        it = [{"loaded": ld, "pos": (0.0, 0.0, 0.0), "yaw_deg": k * DIR_STEP}]
        a = UR.camera_extent(it, RU.YAW, RU.PITCH)
        mnx, mxx = min(mnx, a[0]), max(mxx, a[1])
        mny, mxy = min(mny, a[2]), max(mxy, a[3])
    fit = (mnx, mxx, mny, mxy)
    w = int(math.ceil((mxx - mnx) * RU.S))
    h = int(math.ceil((mxy - mny) * RU.S))
    # 锚点：中心 (0,0,0) 在 yaw45/pitch30 下的投影
    ax = int(round(RU.S * (0.0 - mnx)))
    ay = int(round(RU.S * (0.0 - mny)))
    return fit, w, h, ax, ay


def render_dir(ld, fit, k):
    it = [{"loaded": ld, "pos": (0.0, 0.0, 0.0), "yaw_deg": k * DIR_STEP}]
    buf, _ = UR.render_scene(it, RU.YAW, RU.PITCH, RU.S, pad=0, fit=fit, outline=True)
    return buf


def bbox_of(buf, anchor):
    a = buf[..., 3] > 24
    ys, xs = np.nonzero(a)
    if len(xs) == 0:
        return [0, 0, buf.shape[1], buf.shape[0]], 0
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return [x0 - anchor[0], y0 - anchor[1], x1 - anchor[0], y1 - anchor[1]], int(y0)


def main():
    atlas_w = 2048
    packed = []          # (key, layer, k, buf, ax, ay, bb, topPx)
    units = []
    for u in RU.ROSTER:
        base = UR.load_rig(RIGS / u["rig"] / "rig.json")
        base["center"] = np.zeros(3, dtype=np.float64)
        fit, w, h, ax, ay = common_fit(base)
        # 各变体着色后的 ld
        lds = {v: BU.recolor_rig(UR.load_rig(RIGS / u["rig"] / "rig.json"), BU.TEAM[v]) for v in ("blue", "red", "placeholder")}
        for ld in lds.values():
            ld["center"] = np.zeros(3, dtype=np.float64)

        dir_bufs = {}
        # blue intact
        dir_bufs["intact"] = [render_dir(lds["blue"], fit, k) for k in range(NDIR)]
        dir_bufs["damaged"] = [BU.make_damaged(b) for b in dir_bufs["intact"]]
        dir_bufs["red"] = [render_dir(lds["red"], fit, k) for k in range(NDIR)]
        dir_bufs["red_damaged"] = [BU.make_damaged(b) for b in dir_bufs["red"]]
        dir_bufs["placeholder"] = [render_dir(lds["placeholder"], fit, k) for k in range(NDIR)]

        meta = {
            "key": u["key"], "short": u["short"], "name": u["name"], "en": u["en"], "cls": u["cls"],
            "time": u["time"], "hp": u["hp"], "desc": u["desc"],
            "frameSize": [w, h], "anchor": [ax, ay], "dir": {},
        }
        for layer, bufs in dir_bufs.items():
            rects = []
            for k, buf in enumerate(bufs):
                assert buf.shape[1] == w and buf.shape[0] == h, (u["key"], layer, k, buf.shape, (h, w))
                bb, topY = bbox_of(buf, (ax, ay))
                packed.append((u["key"], layer, k, buf, ax, ay, bb, topY))
                rects.append(None)  # 占位，图集排好后回填
            meta["dir"][layer] = rects
        units.append((u["key"], meta))
        print(f"{u['key']:7s} {w}x{h} anchor=({ax},{ay})  dirs={NDIR}", flush=True)

    # ---- 货架式图集（按高度降序；行宽 ≤ 2048，行间 6px 防串色）----
    order = sorted(range(len(packed)), key=lambda i: -packed[i][3].shape[0])
    rects = {}
    x = 4; y = 4; row_h = 0
    for i in order:
        buf = packed[i][3]; h, w = buf.shape[:2]
        if x + w + 4 > atlas_w:
            x = 4; y += row_h + 6; row_h = 0
        rects[i] = [x, y, w, h]
        x += w + 6; row_h = max(row_h, h)
    atlas_h = y + row_h + 4
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    for i, (key, layer, k, buf, ax, ay, bb, topY) in enumerate(packed):
        rx, ry, w, h = rects[i]
        atlas[ry:ry + h, rx:rx + w] = buf
        # 回填 meta
        meta = next(m for k2, m in units if k2 == key)
        meta["dir"][layer][k] = {"atlasRect": [rx, ry, w, h], "anchor": [ax, ay], "localBBox": bb, "topPx": topY}

    Image.fromarray(atlas, "RGBA").save(OUT_BUILD / "unit_dir_atlas.png")
    meta_out = {
        "version": "1.0.0", "generator": "concept_ai_v3/units/stack/render_unit_game_frames.py",
        "kind": "units_dir", "projection": {"yaw": RU.YAW, "pitch": RU.PITCH, "S": round(RU.S, 4)},
        "atlas": {"image": "unit_dir_atlas.png", "width": atlas_w, "height": atlas_h, "dirs": NDIR},
        "units": [m for _, m in units],
    }
    (OUT_BUILD / "unit_dir_meta.json").write_text(json.dumps(meta_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("unit_dir_atlas", atlas_w, "x", atlas_h, (OUT_BUILD / "unit_dir_atlas.png").stat().st_size, "B")


if __name__ == "__main__":
    main()
