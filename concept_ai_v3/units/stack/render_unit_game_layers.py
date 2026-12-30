#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第二批分层单位精灵图集（车体 / 炮塔 / 炮管拆层，route B）。

与 v1 整车 8 向帧（render_unit_game_frames.py）并行，不覆盖 unit_dir_atlas.*。
分层供运行时独立合成：BODY 层 8 向车体帧；TURRET 层中性单帧 + 俯仰 level/up/down，
炮塔/炮管在运行时绕炮塔枢轴做屏幕平面旋转（实例矩阵基向量在 CPU 旋转，shader 不改）。

分组规则（见 TODO v3.38 小节）：
  - 无 `turret` 根件的车（p79/c67）不分层，meta 不收录，运行时回退 v1 整车帧。
  - TURRET = name==turret 及其 parent 递归子件；GUN = 其中主炮管（gun*/optic，axis=y）；
    coilgun 的 gun 虽 parent=None，按 name 前缀 gun 特例归入 TURRET/GUN。
  - 其余固定件归 BODY。

输出：
  build/units_game/unit_layer_atlas.png
  build/units_game/unit_layer_meta.json
"""
import copy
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
import articulate as A  # noqa: E402
import render_unit_game_sprites as RU  # noqa: E402  (ROSTER / YAW / PITCH / S)
import render_units_game_sprites as BU  # noqa: E402  (recolor_rig / make_damaged / TEAM)

RIGS = HERE.parent / "rigs"
OUT_BUILD = HERE.parent.parent.parent / "build" / "units_game"
OUT_BUILD.mkdir(parents=True, exist_ok=True)

NDIR = 8
DIR_STEP = 360.0 / NDIR
PITCH_LEVELS = ("level", "up", "down")
VARIANTS = ("intact", "damaged", "red", "red_damaged", "placeholder")


def classify(parts):
    """返回 (body, turret, gun)；无 turret 头返回 None。gun=主炮管（俯仰件）。"""
    turret_names = {p["name"] for p in parts if p["name"] == "turret"}
    if not turret_names:
        return None
    changed = True
    while changed:
        changed = False
        for p in parts:
            par = p.get("parent")
            if par in turret_names and p["name"] not in turret_names:
                turret_names.add(p["name"])
                changed = True
    for p in parts:  # coilgun gun 特例
        if p["name"].startswith("gun") and p.get("axis") == "y" and p["name"] not in turret_names:
            turret_names.add(p["name"])
    body, turret, gun = set(), set(), set()
    for p in parts:
        n = p["name"]
        if n in turret_names:
            turret.add(n)
            if p.get("axis") == "y" and (n.startswith("gun") or n == "optic"):
                gun.add(n)
        else:
            body.add(n)
    return body, turret, gun


def layer_ld(ld, keep):
    out = copy.deepcopy(ld)
    empty = {k: {"occ": np.zeros_like(v["occ"]), "rgb": v["rgb"], "norm": v["norm"], "mat": v["mat"],
                  "emi": v["emi"], "team": v["team"]}
             for k, v in ld["vols"].items()}
    for k in keep:
        empty[k] = ld["vols"][k]
    out["vols"] = empty
    return out


def common_fit(ld):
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
    ax = int(round(RU.S * (0.0 - mnx)))
    ay = int(round(RU.S * (0.0 - mny)))
    return fit, w, h, ax, ay


def render(ld, fit, angles=None, yaw=0.0):
    it = [{"loaded": ld, "pos": (0.0, 0.0, 0.0), "yaw_deg": yaw, "angles": angles}]
    buf, mapper = UR.render_scene(it, RU.YAW, RU.PITCH, RU.S, pad=0, fit=fit, outline=True)
    return buf, mapper


def pivot_screen(ld, mapper, part):
    xf = A._compose_rig_transforms(ld["parts"], ld["center"], angles_deg=None)
    x = next(z for z in xf if z["part"]["name"] == part)
    return [round(float(v), 1) for v in mapper(x["pivotW"])]


def pitch_angles(parts, gun):
    """按主炮管 limits 取 level/up/down 三个俯仰角（度）。"""
    lim = {}
    for p in parts:
        if p["name"] in gun and p.get("limits"):
            lim[p["name"]] = p["limits"]
    lo = min((v[0] for v in lim.values()), default=-12.0)
    hi = max((v[1] for v in lim.values()), default=6.0)
    up = min(6.0, hi)
    down = max(-10.0, lo)
    return {"level": 0.0, "up": up, "down": down}


def bbox_of(buf, anchor):
    a = buf[..., 3] > 24
    ys, xs = np.nonzero(a)
    if len(xs) == 0:
        return [0, 0, buf.shape[1], buf.shape[0]], 0
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return [x0 - anchor[0], y0 - anchor[1], x1 - anchor[0], y1 - anchor[1]], int(y0)


def main():
    atlas_w = 2048
    packed = []   # (key, layer, variant, pose, buf, ax, ay, bb, topY)
    units = []

    for u in RU.ROSTER:
        base = UR.load_rig(RIGS / u["rig"] / "rig.json")
        base["center"] = np.zeros(3, dtype=np.float64)
        cls = classify(base["parts"])
        if cls is None:
            print(f"{u['key']:7s} 无 turret 头 → 不收录分层图集，回退 v1 整车帧")
            continue
        body, turret, gun = cls
        fit, w, h, ax, ay = common_fit(base)
        pitches = pitch_angles(base["parts"], gun)

        # 各变体着色 ld
        lds = {v: BU.recolor_rig(UR.load_rig(RIGS / u["rig"] / "rig.json"), BU.TEAM[v])
               for v in ("blue", "red", "placeholder")}
        for ld in lds.values():
            ld["center"] = np.zeros(3, dtype=np.float64)

        def variant_ld(name):
            return {"intact": lds["blue"], "damaged": lds["blue"], "red": lds["red"],
                    "red_damaged": lds["red"], "placeholder": lds["placeholder"]}[name]

        meta = {"key": u["key"], "short": u["short"], "name": u["name"], "en": u["en"], "cls": u["cls"],
                "time": u["time"], "hp": u["hp"], "desc": u["desc"],
                "frameSize": [w, h], "anchor": [ax, ay], "body": {}, "turret": {}}

        # 炮塔枢轴屏幕锚点（中性姿态，相对车体中心锚点）
        _, tmap = render(base, fit)
        meta["turretPivot"] = pivot_screen(base, tmap, "turret")

        for variant in VARIANTS:
            ld = variant_ld(variant)
            # BODY 8 向
            body_bufs = [render(layer_ld(ld, body), fit, yaw=k * DIR_STEP)[0] for k in range(NDIR)]
            if variant in ("damaged", "red_damaged"):
                body_bufs = [BU.make_damaged(b) for b in body_bufs]
            meta["body"][variant] = []
            for k, buf in enumerate(body_bufs):
                bb, topY = bbox_of(buf, (ax, ay))
                packed.append((u["key"], "body", variant, k, buf, ax, ay, bb, topY))
                meta["body"][variant].append(None)

            # TURRET 俯仰 3 帧（中性朝向 yaw=0）
            meta["turret"][variant] = {}
            for pose in PITCH_LEVELS:
                ang = {g: pitches[pose] for g in gun}
                buf, _ = render(layer_ld(ld, turret), fit, angles=ang)
                if variant in ("damaged", "red_damaged"):
                    buf = BU.make_damaged(buf)
                bb, topY = bbox_of(buf, (ax, ay))
                packed.append((u["key"], "turret", variant, pose, buf, ax, ay, bb, topY))
                meta["turret"][variant][pose] = None

        units.append((u["key"], meta))
        print(f"{u['key']:7s} {w}x{h} body={len(body)} turret={len(turret)} gun={sorted(gun)} "
              f"pitch={pitches} pivot={meta['turretPivot']}", flush=True)

    # ---- 货架式图集（按高度降序；行宽 ≤ 2048，行间 6px 防串色）----
    order = sorted(range(len(packed)), key=lambda i: -packed[i][4].shape[0])
    rects = {}
    x = 4; y = 4; row_h = 0
    for i in order:
        buf = packed[i][4]; fh, fw = buf.shape[:2]
        if x + fw + 4 > atlas_w:
            x = 4; y += row_h + 6; row_h = 0
        rects[i] = [x, y, fw, fh]
        x += fw + 6; row_h = max(row_h, fh)
    atlas_h = y + row_h + 4
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    for i, (key, layer, variant, pose, buf, ax, ay, bb, topY) in enumerate(packed):
        rx, ry, fw, fh = rects[i]
        atlas[ry:ry + fh, rx:rx + fw] = buf
        meta = next(m for k2, m in units if k2 == key)
        entry = {"atlasRect": [rx, ry, fw, fh], "anchor": [ax, ay], "localBBox": bb, "topPx": topY}
        if layer == "body":
            meta["body"][variant][pose] = entry
        else:
            meta["turret"][variant][pose] = entry

    Image.fromarray(atlas, "RGBA").save(OUT_BUILD / "unit_layer_atlas.png")
    meta_out = {
        "version": "1.0.0", "generator": "concept_ai_v3/units/stack/render_unit_game_layers.py",
        "kind": "units_layer", "projection": {"yaw": RU.YAW, "pitch": RU.PITCH, "S": round(RU.S, 4)},
        "atlas": {"image": "unit_layer_atlas.png", "width": atlas_w, "height": atlas_h, "dirs": NDIR},
        "pitch": list(PITCH_LEVELS),
        "units": [m for _, m in units],
    }
    (OUT_BUILD / "unit_layer_meta.json").write_text(json.dumps(meta_out, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    nbody = sum(len(m["body"][v]) for _, m in units for v in VARIANTS)
    ntur = sum(len(m["turret"][v]) for _, m in units for v in VARIANTS)
    print("unit_layer_atlas", atlas_w, "x", atlas_h,
          (OUT_BUILD / "unit_layer_atlas.png").stat().st_size, "B",
          f"body={nbody} turret={ntur}")


if __name__ == "__main__":
    main()
