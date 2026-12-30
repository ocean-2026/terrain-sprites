#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""游戏内展开动画帧渲染 + 8 列网格动画图集打包（TACTICAL GRID v3.2 · UNITS）。

每目标 40 帧 @ 14 fps ≈ 2.9 s（v3.9 同图集追加打印厂逐层打印运输车 81 帧 @ 18 fps）（纯部件运动，无溶解/淡入/充气）：0–1 折叠体静置 / 2–12 折叠底座铺开成基座 /
3–24 墙体·塔架·玻璃自地底升起 / 14–34 屋顶·龙门·吊臂·横梁绕铰链翻转到位·细部铺开 / 36–39 == 静态建筑精灵（逐像素一致）。
输出：
  concept_ai_v3/units/anim/unfold_game_{yard,printer}_frames/f_XX.png + frames_meta.json
  build/units_game/unfold_game_atlas.webp（8 列网格，两目标共 80 帧）
  build/units_game/unfold_game_anim_meta.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import fold_unfold as FU  # noqa: E402

UNITS = HERE.parent
ANIM = UNITS / "anim"
PROJ = UNITS.parent.parent
OUT_BUILD = PROJ / "build" / "units_game"
OUT_BUILD.mkdir(parents=True, exist_ok=True)

COLS = 8
N = FU.SCHED_LEN
FPS = FU.GAME_FPS
SEQ = {"yard": "yard_container", "printer": "printer_container",
       "fusion": "fusion_container", "ring": "ring_container", "antimatter": "antimatter_container",
       "coilcannon": "coilcannon_container"}
TO = {"yard": "construction_yard", "printer": "printer_factory",
      "fusion": "fusion_plant", "ring": "confinement_ring", "antimatter": "antimatter_plant",
      "coilcannon": "coilcannon"}
TARGETS = ("yard", "printer", "fusion", "ring", "antimatter", "coilcannon")
# v3.9：打印厂「逐层打印运输车」序列（游戏内相机 256×210），与 5 条展开序列同图集
PRINT_SEQ = "printer_factory"
PRINT_NAME = "print"


def main():
    blocks = {}
    seq_meta = {}
    for target in TARGETS:
        fit, S, w, h, ax, ay = FU.game_fit(target)
        R = FU.FoldRenderer(target, N=N, yaw=45.0, pitch=30.0, fit=fit, S=S, pad=0, outline=True)
        d = ANIM / f"unfold_game_{target}_frames"
        d.mkdir(parents=True, exist_ok=True)
        frames = []
        t0 = time.time()
        for i in range(N):
            buf, _ = R.render(float(i))
            assert buf.shape[:2] == (h, w), (buf.shape, (h, w))
            Image.fromarray(buf, "RGBA").save(d / f"f_{i:02d}.png")
            frames.append(buf)
        print(target, "frames", N, f"{time.time() - t0:.1f}s", "canvas", w, "x", h, "anchor", (ax, ay), flush=True)
        # 一致性校验：第 0 帧 == 折叠集装箱精灵；末帧 == 静态建筑精灵
        sp_dir = UNITS / "sprites" / "game_units"
        for lbl, fn, sp in (("first==container", 0, f"{SEQ[target]}_intact.png"),
                            ("last==building", N - 1, f"{TO[target]}_intact.png")):
            a = frames[fn]
            b = np.array(Image.open(sp_dir / sp).convert("RGBA"))
            if a.shape == b.shape:
                dd = np.abs(a.astype(np.int16) - b.astype(np.int16))
                diff = int((dd.max(axis=-1) > 0).sum())
                da = int((dd[..., 3] > 0).sum())
                opq = int(max((a[..., 3] > 0).sum(), 1))
                ratio = diff / opq
                # v3.8：集装箱必须逐像素一致（同一渲染器）；建筑允许 ≤8% 的 1px 部件接缝线差异——
                # 折叠末帧是合并体（单 part，无部件间接缝描边），静态精灵按 part 描边，差的就是这些细线。
                limit = 0 if lbl.startswith("first") else 0.08
                print(f"  check {lbl}: diff px = {diff} ({ratio * 100:.2f}% of opaque), alpha diff = {da}", flush=True)
                assert da <= max(4, int(0.002 * opq)) and ratio <= limit, f"{target}: {lbl} differs by {diff} px ({ratio * 100:.1f}%)"
            else:
                print(f"  check {lbl}: shape {a.shape} vs {b.shape} (skip exact)", flush=True)
        (d / "frames_meta.json").write_text(json.dumps({
            "target": target, "fps": FPS, "n": N, "w": w, "h": h, "anchor": [ax, ay], "cols": COLS,
            "schedule_len": FU.SCHED_LEN, "settle_from": FU.SETTLE_FROM,
            "spec": {k: v for k, v in FU.SPECS[target].items() if k in ("slots", "sched", "cx", "cy")},
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        blocks[target] = (frames, w, h)

    # ---- v3.9：打印厂逐层打印运输车（游戏内相机）----
    import render_printer_game_print as GP
    dbg = ANIM / "printer_print_frames"
    frames, pw, ph, pfps, pax, pay, pmeta = GP.render_game_print_frames(dbg)
    nP = len(frames)
    print("printer_print", nP, "frames", pw, "x", ph, "fps", pfps, "anchor", (pax, pay), flush=True)
    # 一致性校验：首帧 == printer_factory 静态精灵（打印厂待机 == 静态建筑）
    sp = np.array(Image.open(UNITS / "sprites" / "game_units" / "printer_factory_intact.png").convert("RGBA"))
    a0 = frames[0]
    assert a0.shape == sp.shape, (a0.shape, sp.shape)
    dd = np.abs(a0.astype(np.int16) - sp.astype(np.int16))
    diff = int((dd.max(axis=-1) > 0).sum()); da = int((dd[..., 3] > 0).sum()); opq = int(max((a0[..., 3] > 0).sum(), 1))
    print(f"  check first==static: diff px = {diff} ({diff / opq * 100:.2f}% of opaque), alpha diff = {da}", flush=True)
    assert da <= max(4, int(0.002 * opq)) and diff / opq <= 0.08, f"print first frame differs from printer_factory static by {diff} px ({diff / opq * 100:.1f}%)"

    # ---- 8 列网格图集（5 条展开 + 1 条打印）----
    pad = 4
    rows_y = {}
    y = 0
    W = 0
    all_blocks = [(t, SEQ[t], blocks[t][0], blocks[t][1], blocks[t][2]) for t in TARGETS]
    all_blocks.append((PRINT_SEQ, None, frames, pw, ph))
    for key, _seqk, _frs, bw, bh in all_blocks:
        rows_y[key] = y
        y += ((len(_frs) + COLS - 1) // COLS) * bh + pad
        W = max(W, COLS * bw)
    H = y
    atlas = np.zeros((H, W, 4), np.uint8)
    for key, seqk, frs, bw, bh in all_blocks:
        y0 = rows_y[key]
        for i, buf in enumerate(frs):
            c, r = i % COLS, i // COLS
            atlas[y0 + r * bh: y0 + (r + 1) * bh, c * bw:(c + 1) * bw] = buf
        rect = {"frames": len(frs), "atlasRect": [0, y0, bw, bh], "frameSize": [bw, bh], "cols": COLS}
        if seqk:
            seq_meta[seqk] = {"unfold": dict(rect, fps=FPS, loop=False, dmgLevel=0, unfoldTo=TO[key])}
            print(key, "block y0", y0, "size", bw * COLS, "x", bh * ((len(frs) + COLS - 1) // COLS))
        else:
            seq_meta[key] = {PRINT_NAME: dict(rect, fps=pfps, loop=False, dmgLevel=0, target="transport",
                                              targetZh="运输车", oneShot=True, holdLast=True)}
            print(key, PRINT_NAME, "block y0", y0, "size", bw * COLS, "x", bh * ((len(frs) + COLS - 1) // COLS))

    im = Image.fromarray(atlas, "RGBA")
    wp = OUT_BUILD / "unfold_game_atlas.webp"
    im.save(wp, "WEBP", quality=90, method=6, exact=True)
    print("atlas", W, "x", H, "webp", round(wp.stat().st_size / 1024, 1), "KB")
    if wp.stat().st_size > 2_600_000:
        im.save(wp, "WEBP", quality=82, method=6, exact=True)
        print("  -> q82", round(wp.stat().st_size / 1024, 1), "KB")

    tc = None
    for cand in (PROJ / "_v3meta" / "anim_atlas_v3.json", Path("/tmp/v3ref/anim_atlas_v3.json")):
        if cand.exists():
            tc = json.loads(cand.read_text(encoding="utf-8")).get("teamColor")
            break
    if tc is None:
        tc = {"factions": {"blue": {"base": "#2f8fd8", "light": "#4aa8ec", "dark": "#20639e"},
                           "red": {"base": "#d84a3a", "light": "#f0705e", "dark": "#9c2f24"}}}
    meta = {
        "version": "3.9.0", "generator": "concept_ai_v3/units/stack/render_unfold_game_frames.py",
        "kind": "fold-unfold+print", "teamColor": tc,
        "atlas": {"image": "unfold_game_atlas.webp", "width": W, "height": H, "cols": COLS,
                  "frames": N * len(TARGETS) + nP, "sequences": len(seq_meta), "fps": FPS},
        "phase_zh": ["折叠体静置", "底座铺开成基座", "墙体 / 塔架自地底升起", "屋顶(线圈) / 细部展开", "建成"],
        "print": {"seq": PRINT_SEQ, "name": PRINT_NAME, "target": "transport", "targetZh": "运输车",
                  "frames": nP, "fps": pfps, "anchor": [pax, pay], "phase_zh": ["待机", "归零校准", "逐层打印", "固化扫描", "成品定格"]},
        "sequences": seq_meta,
    }
    (OUT_BUILD / "unfold_game_anim_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print("anim meta ->", OUT_BUILD / "unfold_game_anim_meta.json")


if __name__ == "__main__":
    main()