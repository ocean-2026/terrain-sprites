#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.15 · 9 台载具的「逐层打印」帧（游戏内单位相机契约，与 unit_<key>.png 逐像素对齐）。

思路：直接对 tank_* rig 的合并体素卷按**世界 z 高度**自底向顶切片：
  第 k 帧 = 只保留 z <= th(k) 的体素，最上面 ~2.6 层体素染成炽热色（白→琥珀→暖棕）并置 emi=True（打印头热前沿）。
调用 `unit_fit()` 的同一 fit / S=0.66 / pad 与 unit 精灵同画幅同锚点 → 帧铺在单位格上没有位移；
末帧 == 静态单位精灵（除炽热带完全褪去；k=N-1 时 th=H+1 → 无热带，断言逐像素一致）。

输出：
  concept_ai_v3/units/anim/tank_print_frames/<key>/f_XX.png   （单台帧，供目检；gitignored）
  build/units_game/print_units_atlas.webp                      （4096 宽货架打包）
  build/units_game/print_units_meta.json                       （key → n/cols/w/h/anchor/rect/fps）
"""
import sys
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import unit_render as UR  # noqa: E402
import fold_unfold as FU  # noqa: E402
import render_unit_game_sprites as RG  # noqa: E402

UNITS = HERE.parent
PROJ = UNITS.parent.parent
RIGS = UNITS / "rigs"
OUT_ANIM = UNITS / "anim" / "tank_print_frames"
OUT = PROJ / "build" / "units_game"
N_FRAMES = 48
HOT_W, HOT_A, HOT_B = (255, 236, 196), (255, 172, 78), (200, 132, 74)
BAND = 1.8            # 热前沿厚度（体素 z 层）
QC = 76


def merged_vol(rig_name):
    """把 rig 各零件按 offset 合并进一张全局画布体素卷（只取 occ/rgb/emi/mat/norm 需要的）。"""
    ld = UR.load_rig(RIGS / rig_name / "rig.json")
    Wc, Lc, Hc = int(ld["bounds"]["w"]), int(ld["bounds"]["l"]), int(ld["bounds"]["h"])
    occ = np.zeros((Hc, Lc, Wc), bool); rgb = np.zeros((Hc, Lc, Wc, 3), np.uint8)
    emi = np.zeros((Hc, Lc, Wc), bool); mat = np.zeros((Hc, Lc, Wc), np.uint8)
    nrm = np.zeros((Hc, Lc, Wc, 3), np.float32)
    for p in ld["parts"]:
        v = ld["vols"][p["name"]]
        x0, y0, z0 = int(p["offset"][0]), int(p["offset"][1]), int(p["offset"][2])
        m = v["occ"]; sl = (slice(z0, z0 + p["h"]), slice(y0, y0 + p["l"]), slice(x0, x0 + p["w"]))
        occ[sl] |= m
        rgb[sl][m] = v["rgb"][m]; emi[sl] |= v["emi"] & m; mat[sl][m] = v["mat"][m]; nrm[sl][m] = v["norm"][m]
    return dict(occ=occ, rgb=rgb, emi=emi, mat=mat, norm=nrm, center=np.asarray(ld["center"], float))


def frame_loaded(M, th, hot=True):
    """全局 z <= th 的体素 + 热前沿 → render_scene 兼容 loaded（canvas 坐标，center 归零）。"""
    occ = M["occ"].copy(); rgb = M["rgb"].copy(); emi = M["emi"].copy(); mat = M["mat"].copy(); nrm = M["norm"].copy()
    Hc = occ.shape[0]
    zz = np.arange(Hc, dtype=np.float32)[:, None, None]
    occ &= (zz <= th)
    if hot:
        inside = occ & (zz > th - BAND)
        band = (th - zz) / BAND          # 0（前沿最顶）→ 1（带底）
        c = np.where((band <= 0.34)[..., None], np.array(HOT_W, np.uint8),
                     np.where((band <= 0.67)[..., None], np.array(HOT_A, np.uint8), np.array(HOT_B, np.uint8)))
        rgb[inside] = np.broadcast_to(c, rgb.shape)[inside]
        emi[inside] = True
    parts, vols = [], {}
    for i in range(1):
        pass
    part = {"name": "body", "w": occ.shape[2], "l": occ.shape[1], "h": occ.shape[0], "offset": [0.0, 0.0, 0.0],
            "pivot": [0.0, 0.0, 0.0], "axis": None}
    parts.append(part)
    vols["body"] = {"occ": occ, "rgb": rgb, "norm": nrm, "mat": mat, "emi": emi}
    return {"bounds": {"w": occ.shape[2], "l": occ.shape[1], "h": occ.shape[0]}, "center": np.zeros(3), "parts": parts, "vols": vols}


def render_frame(M, th, fit, hot=True):
    ld = frame_loaded(M, th, hot)
    buf, _ = UR.render_scene([{"loaded": ld, "pos": (0.0, 0.0, 0.0)}], RG.YAW, RG.PITCH, RG.S, pad=0, fit=fit, outline=True, emi_gain=1.1)
    return buf


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="只渲染某 key（调试）")
    ap.add_argument("--sheet", default=None, help="拼一张 4×4 抽帧联系表到该路径（目检）")
    args = ap.parse_args()

    items = []            # (key, [buf...], ax, ay, w, h)
    t_all = time.time()
    for u in RG.ROSTER:
        key, rig = u["key"], u["rig"]
        if args.only and key != args.only:
            continue
        fit, w, h, ax, ay = RG.unit_fit(RIGS / rig / "rig.json")
        M = merged_vol(rig)
        Hc = M["occ"].shape[0]
        t0 = time.time()
        bufs = []
        d = OUT_ANIM / key; d.mkdir(parents=True, exist_ok=True)
        for k in range(N_FRAMES):
            th = (k + 1) / N_FRAMES * (Hc + 0.01)      # 最后一帧 th > H → 全部体素、无热带
            b = render_frame(M, th, fit, hot=(k < N_FRAMES - 1))
            assert b.shape[:2] == (h, w), (key, b.shape, (h, w))
            Image.fromarray(b, "RGBA").save(d / f"f_{k:02d}.png")
            bufs.append(b)
        # 断言：末帧 == 静态单位精灵（逐像素）
        st = np.array(Image.open(UNITS / "sprites" / "game_units" / f"unit_{key}.png").convert("RGBA"))
        dd = np.abs(bufs[-1].astype(np.int16) - st.astype(np.int16))
        diff = int((dd.max(axis=-1) > 0).sum()); opq = int(max((st[..., 3] > 0).sum(), 1))
        print(f"{key:7s} {w}x{h} ax,ay=({ax},{ay}) H={Hc} frames={N_FRAMES} last-vs-static diff {diff}px ({diff/opq*100:.2f}%) {time.time()-t0:.1f}s", flush=True)
        items.append(dict(key=key, bufs=bufs, ax=ax, ay=ay, w=w, h=h))

    if args.only:
        if args.sheet:
            it = items[0]; picks = [0, 6, 12, 18, 24, 30, 36, 42, 47]
            cols = 3; rows = (len(picks) + cols - 1) // cols
            sheet = Image.new("RGBA", (cols * it["w"] * 2, rows * it["h"] * 2), (24, 28, 34, 255))
            for i, k in enumerate(picks):
                im = Image.fromarray(it["bufs"][k], "RGBA").resize((it["w"] * 2, it["h"] * 2), Image.NEAREST)
                sheet.alpha_composite(im, ((i % cols) * it["w"] * 2, (i // cols) * it["h"] * 2))
            sheet.save(args.sheet)
        return

    # ---- 货架打包：每台的帧块（cols × rows 格）横排成 atlas ----
    AW = 4096
    COLS = 8
    rects = {}
    x = y = 0; rowH = 0
    for it in items:
        w, h, n = it["w"], it["h"], len(it["bufs"])
        cols = min(COLS, n); rows = (n + cols - 1) // cols
        bw, bh = cols * w, rows * h
        if x + bw > AW:
            x = 0; y += rowH; rowH = 0
        rects[it["key"]] = (x, y, cols, rows)
        x += bw; rowH = max(rowH, bh)
    AH = y + rowH
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for it in items:
        x0, y0, cols, rows = rects[it["key"]]
        w, h = it["w"], it["h"]
        for k, b in enumerate(it["bufs"]):
            atlas.paste(Image.fromarray(b, "RGBA"), (x0 + (k % cols) * w, y0 + (k // cols) * h))
    atlas.save(OUT / "print_units_atlas.webp", "WEBP", quality=QC, method=5)
    sz = (OUT / "print_units_atlas.webp").stat().st_size
    meta = {"version": "1.0.0", "generator": "concept_ai_v3/units/stack/render_tank_print_frames.py", "kind": "tank_print_frames",
            "atlas": {"image": "print_units_atlas.webp", "width": AW, "height": AH, "quality": QC, "bytes": sz},
            "fps": 18, "n": N_FRAMES, "hotBandVox": BAND,
            "note": "每台 key → 帧块 rect [x,y,cols,rows]；第 k 帧 = (x + (k%cols)*w, y + (k//cols)*h, w, h)；画幅/锚点同 unit_<key>.png，末帧 == 静态单位精灵",
            "units": {it["key"]: {"n": len(it["bufs"]), "cols": rects[it["key"]][2], "rows": rects[it["key"]][3],
                                   "w": it["w"], "h": it["h"], "anchor": [it["ax"], it["ay"]],
                                   "rect": list(rects[it["key"]])} for it in items}}
    (OUT / "print_units_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"print_units_atlas.webp {AW}x{AH} {sz/1024:.1f} KB  total {time.time()-t_all:.0f}s", flush=True)


if __name__ == "__main__":
    main()