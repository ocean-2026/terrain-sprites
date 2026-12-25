#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""3D 打印厂 · 游戏内「逐层打印运输车」动画帧（TACTICAL GRID v3.9 · UNITS）。

复用 render_printer_anim 的打印时间线（待机 → 归零 → 逐层打印 → 固化扫描 → 成品定格），
但改用**游戏内相机契约**（yaw 45° / pitch 30° / game_fit('printer') 的 fit、S、256×210 画幅、anchor、outline），
与 printer_factory 静态精灵同一画幅与锚点 → 打印中由动画层顶替静态精灵，帧 0 / 末帧与静态精灵对齐无跳变。

时间线 162 帧 @12fps → 抽帧 step=2 得 81 帧 @18fps ≈ 4.5 s。
输出：concept_ai_v3/units/anim/printer_print_frames/f_XX.png + frames_meta.json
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
import render_printer_anim as PA  # noqa: E402
from render_printer_anim import (AnimRenderer, build_timeline, NOZ_X, NOZ_Y, NOZ_Z, RIG_CENTER, RIG,  # noqa: E402
                                 BEAM_Y0, BEAM_Y1, SLIDER_X1)
from unit_render import load_rig, render_scene  # noqa: E402

UNITS = HERE.parent
ANIM = UNITS / "anim"
GYAW, GPITCH = 45.0, 30.0
PRINT_FPS = 18
STEP = 2


def glow_overlay_game(buf, mapper, st, fi, k=1.0):
    """屏幕空间辉光（按画幅缩放 k = S_game / S_demo，避免小画幅上光斑过大）。"""
    ah, aw = buf.shape[:2]
    ph = st["phase"]
    if ph not in ("print", "hop", "calib"):
        return
    rng = np.random.default_rng(9000 + fi)
    yy, xx = np.mgrid[0:ah, 0:aw].astype(np.float32)
    glow = np.zeros((ah, aw, 3), dtype=np.float32)
    if ph == "print":
        cx, cy = mapper((NOZ_X + st["sx"] - RIG_CENTER[0], NOZ_Y + st["by"] - RIG_CENTER[1], st["layer"] + 1.0))
        r2 = (xx - cx) ** 2 + (yy - cy) ** 2
        s1 = max(1.2, 5.0 * k); s2 = max(4.0, 22.0 * k)
        glow += np.exp(-r2 / (2 * s1 ** 2))[..., None] * np.array([255, 250, 225], np.float32)
        glow += np.exp(-r2 / (2 * s2 ** 2))[..., None] * np.array([255, 150, 50], np.float32) * 0.80
        for _ in range(7):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(4, 26) * k * (0.5 + rng.uniform(0, 1))
            sxp, syp = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.7 - rng.uniform(0, 12) * k
            rr = (xx - sxp) ** 2 + (yy - syp) ** 2
            glow += np.exp(-rr / (2 * max(0.8, 1.5 * k) ** 2))[..., None] * np.array([255, 205, 120], np.float32) * rng.uniform(0.45, 0.9)
    else:
        px, py = mapper((NOZ_X + st["sx"] - RIG_CENTER[0], NOZ_Y + st["by"] - RIG_CENTER[1], NOZ_Z + st["dz"]))
        r2 = (xx - px) ** 2 + (yy - py) ** 2
        glow = np.exp(-r2 / (2 * max(1.0, 3.6 * k) ** 2))[..., None] * np.array([190, 240, 255], np.float32) * 0.8
    solid = buf[..., 3] > 0
    add = np.clip(glow, 0, 255).astype(np.uint8)
    out = buf[..., :3].astype(np.float32) + add.astype(np.float32) * (1.0 - 0.15 * solid[..., None].astype(np.float32))
    buf[..., :3] = np.clip(out, 0, 255).astype(np.uint8)


def _dim_rig():
    """载入 printer_factory rig 并把 L4 扫描网格压成蓝图暗格（打印中才由 grid_hl 点亮）。"""
    rig = load_rig(RIG)
    parts = [p for p in rig["parts"] if p["name"] != "L5_bridge"]
    vols = {k: v for k, v in rig["vols"].items() if k != "L5_bridge"}
    p4 = [p for p in parts if p["name"] == "L4_gantry"][0]
    v4 = vols["L4_gantry"]
    ox, oy, oz = int(p4["offset"][0]), int(p4["offset"][1]), int(p4["offset"][2])
    hh, ll, ww = v4["occ"].shape
    zz, yy, xx = np.mgrid[0:hh, 0:ll, 0:ww]
    gx, gy, gz = xx + ox, yy + oy, zz + oz
    grid = v4["occ"] & (gz == 51) & (gx >= 13) & (gx <= 82) & (gy >= 13) & (gy <= 82)
    major = grid & (((gx - 13) % 21) <= 1) | grid & (((gy - 13) % 21) <= 1)
    minor = grid & ~major
    v4["rgb"][major] = (34, 106, 122); v4["emi"][major] = False
    v4["rgb"][minor] = (22, 70, 86); v4["emi"][minor] = False
    grid_xy = np.stack([gx[grid], gy[grid]], axis=1).astype(np.float32)
    return {"bounds": rig["bounds"], "center": rig["center"], "parts": parts, "vols": vols}, grid_xy


def _merge(rig, skip=()):
    """把 rig 的多个部件按画布坐标合并成一整卷（与 fold_unfold.FoldRenderer.merged 同一合并顺序）。"""
    Wc, Lc, Hc = int(rig["bounds"]["w"]), int(rig["bounds"]["l"]), int(rig["bounds"]["h"])
    occ = np.zeros((Hc, Lc, Wc), bool); rgb = np.zeros((Hc, Lc, Wc, 3), np.uint8)
    emi = np.zeros((Hc, Lc, Wc), bool); mat = np.zeros((Hc, Lc, Wc), np.uint8)
    for p in rig["parts"]:
        if p["name"] in skip:
            continue
        v = rig["vols"][p["name"]]
        x0, y0, z0 = int(p["offset"][0]), int(p["offset"][1]), int(p["offset"][2])
        m = v["occ"]
        sl = (slice(z0, z0 + p["h"]), slice(y0, y0 + p["l"]), slice(x0, x0 + p["w"]))
        occ[sl] |= m
        rgb[sl][m] = v["rgb"][m]
        emi[sl] |= v["emi"] & m
        mat[sl][m] = v["mat"][m]
    return dict(occ=occ, rgb=rgb, emi=emi, mat=mat)


def _zero(ld):
    ld["center"] = np.zeros(3, dtype=np.float64)
    return ld


class GamePrintRenderer(AnimRenderer):
    """与 AnimRenderer 同一打印时间线，但：
      - 相机 = 游戏内打印机契约（yaw45/pitch30、game_fit('printer')、256×210、anchor，与静态精灵逐像素对齐）；
      - 待机帧 = 静态精灵合并卷（与 printer_factory_intact 逐像素一致，无跳变）；成品帧 = 合并卷 + 打印件；
      - 打印中各帧 = 合并底卷（压暗扫描网格）+ 动态 L5 横梁 / 滑座 / 打印头 + 逐层打印件 + 扫描高亮 + 缩放辉光。"""

    def __init__(self, target="vehicle"):
        self.target = target
        rig_full = load_rig(RIG)
        self.item_full = FU.make_item("full", _merge(rig_full), 0, 0, 0)               # == 静态精灵（make_item 返回 item，center 已为 0）
        self.item_base_dim = FU.make_item("base", _merge(_dim_rig()[0], skip=("L5_bridge",)), 0, 0, 0)
        self.beam = _zero(PA.vol_to_loaded(PA.make_beam_vol(), "beam"))
        self.slider = _zero(PA.vol_to_loaded(PA.make_slider_vol(), "slider"))
        self.head = _zero(PA.vol_to_loaded(PA.make_head_vol(), "head"))
        self.fit, self.S, self.w, self.h, self.ax, self.ay = FU.game_fit("printer")
        self.tank, self.cells, self.shell, self.info = PA.build_target(target)
        self.ram_cache, self.chain_cache, self.obj_cache, self.hl_cache = {}, {}, {}, {}
        self.glow_k = self.S / 8.0

    def _hl(self, hx, hy):
        key = (round(hx * 2), round(hy * 2))
        if key in self.hl_cache:
            return self.hl_cache[key]
        arr = _dim_rig()[1] if not hasattr(self, "_grid_xy") else self._grid_xy
        self._grid_xy = arr
        dx = np.abs(arr[:, 0] - hx); dy = np.abs(arr[:, 1] - hy)
        cross = (dx <= 3.0) | (dy <= 3.0)
        near = (dx * dx + dy * dy) <= 10.0 ** 2
        v = PA.VoxelVolume(PA.W, PA.L, PA.H)
        a = arr[cross]
        if len(a):
            v.occ[51, a[:, 1].astype(int), a[:, 0].astype(int)] = True
            v.rgb[51, a[:, 1].astype(int), a[:, 0].astype(int)] = (104, 214, 232)
            v.emi[51, a[:, 1].astype(int), a[:, 0].astype(int)] = True
        b = arr[near & ~cross]
        if len(b):
            v.occ[51, b[:, 1].astype(int), b[:, 0].astype(int)] = True
            v.rgb[51, b[:, 1].astype(int), b[:, 0].astype(int)] = (40, 150, 172)
            v.emi[51, b[:, 1].astype(int), b[:, 0].astype(int)] = True
        ld = PA.vol_to_loaded(v, "grid_hl", flat_normal=(0.0, 0.0, 1.0)) if v.occ.any() else None
        if ld is not None:
            _zero(ld)
        self.hl_cache[key] = ld
        return ld

    def ram(self, dz):
        key = int(math.floor(45 + dz))
        if key not in self.ram_cache:
            v = PA.make_ram_vol(dz)
            self.ram_cache[key] = None if v is None else _zero(PA.vol_to_loaded(v, "ram"))
        return self.ram_cache[key]

    def chain(self, x_left):
        key = int(round(x_left))
        if key not in self.chain_cache:
            v = PA.make_chain_vol(x_left)
            self.chain_cache[key] = None if v is None else _zero(PA.vol_to_loaded(v, "chain"))
        return self.chain_cache[key]

    def obj(self, st):
        key = (st["n_solid"], None if st["scan_z"] is None else round(st["scan_z"], 2), min(st.get("cool", 0), 999))
        if key not in self.obj_cache:
            o = PA.make_object_loaded(self.tank, self.cells, st["n_solid"], scan_z=st["scan_z"], cool=min(st.get("cool", 0), 999))
            self.obj_cache[key] = None if o is None else _zero(o)
        return self.obj_cache[key]

    def render(self, st, fi=0):
        ph = st["phase"]
        if ph == "idle":
            items = [self.item_full]
            emi_gain = 1.0
        elif ph == "done":
            items = [self.item_full]
            o = self.obj(st)
            if o is not None:
                items.append({"loaded": o, "pos": (0, 0, 0)})
            emi_gain = 1.0
        else:
            items = [self.item_base_dim,
                     {"loaded": self.beam, "pos": (0.0, st["by"], -1.0)},
                     {"loaded": self.slider, "pos": (st["sx"], st["by"], 0.0)},
                     {"loaded": self.head, "pos": (st["sx"], st["by"], st["dz"])}]
            r = self.ram(st["dz"])
            if r is not None:
                items.append({"loaded": r, "pos": (st["sx"], st["by"], 0.0)})
            c = self.chain(SLIDER_X1 + 1 + st["sx"])
            if c is not None:
                items.append({"loaded": c, "pos": (0.0, st["by"], 0.0)})
            o = self.obj(st)
            if o is not None:
                items.append({"loaded": o, "pos": (0, 0, 0)})
            if st.get("grid", 0.0) > 0.02:
                hl = self._hl(NOZ_X + st["sx"], NOZ_Y + st["by"])
                if hl is not None:
                    items.append({"loaded": hl, "pos": (0, 0, 0.45)})
            emi_gain = 1.0 + 0.10 * math.sin(fi * 0.5) + 0.35 * st.get("beam", 0.0)
        buf, mapper = render_scene(items, GYAW, GPITCH, self.S, pad=0, fit=self.fit, emi_gain=emi_gain, outline=True)
        if ph not in ("idle", "done"):
            glow_overlay_game(buf, mapper, st, fi, self.glow_k)
        out = np.zeros((self.h, self.w, 4), np.uint8)
        n = min(self.h, buf.shape[0]); m = min(self.w, buf.shape[1])
        out[:n, :m] = buf[:n, :m]
        return out


def game_timeline(cells):
    """打印时间线，但待机位 = rig 静止位（HOME_BY/HOME_SX=0 → 与静态精灵 L5 横梁位置一致）。"""
    hb, hs = PA.HOME_BY, PA.HOME_SX
    PA.HOME_BY, PA.HOME_SX = 0.0, 0.0
    try:
        return build_timeline(cells)
    finally:
        PA.HOME_BY, PA.HOME_SX = hb, hs


def render_game_print_frames(out_dir, step=STEP, fps=PRINT_FPS, target="vehicle"):
    """渲染游戏内打印帧序列 → (frames(bufs), w, h, fps, ax, ay, meta)。"""
    R = GamePrintRenderer(target)
    all_frames, zs = game_timeline(R.cells)
    idx = list(range(0, len(all_frames), step))
    # 末帧必须是成品定格（done）
    if idx[-1] != len(all_frames) - 1:
        idx.append(len(all_frames) - 1)
    d = Path(out_dir); d.mkdir(parents=True, exist_ok=True)
    frames = []
    t0 = time.time()
    for k, fi in enumerate(idx):
        buf = R.render(all_frames[fi], fi)
        Image.fromarray(buf, "RGBA").save(d / f"f_{k:02d}.png")
        frames.append(buf)
    print("printer_print frames", len(frames), f"from {len(all_frames)} timeline ({step}x)", f"{time.time() - t0:.1f}s",
          "canvas", R.w, "x", R.h, "anchor", (R.ax, R.ay), flush=True)
    meta = {"target": target, "zh": "运输车", "fps": fps, "n": len(frames), "w": R.w, "h": R.h, "anchor": [R.ax, R.ay],
            "cols": 8, "step": step, "timeline_frames": len(all_frames), "timeline_fps": PA.FPS,
            "layers": zs, "cell_total": len(R.cells),
            "src_index": idx, "frames": [all_frames[i] for i in idx]}
    (d / "frames_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return frames, R.w, R.h, fps, R.ax, R.ay, meta


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default=None, help="只渲染若干关键帧到 DIR 目检")
    ap.add_argument("--frames", default=str(ANIM / "printer_print_frames"), help="输出目录")
    args = ap.parse_args()
    if args.test:
        R = GamePrintRenderer("vehicle")
        all_frames, zs = game_timeline(R.cells)
        idx = list(range(0, len(all_frames), STEP))
        picks = {"idle": idx[0], "calib": 14, "mid1": 40, "mid2": 70, "mid3": 100, "finish": 150, "done": len(all_frames) - 1}
        for nm, fi in picks.items():
            t = time.time(); buf = R.render(all_frames[fi], fi)
            Image.fromarray(buf, "RGBA").save(Path(args.test) / f"test_{nm}.png")
            print("test", nm, fi, all_frames[fi]["phase"], round(time.time() - t, 2), "s")
        # 与静态精灵的一致性
        buf0 = R.render(all_frames[idx[0]], idx[0])
        sp = np.array(Image.open(UNITS / "sprites" / "game_units" / "printer_factory_intact.png").convert("RGBA"))
        if sp.shape == buf0.shape:
            dd = np.abs(buf0.astype(np.int16) - sp.astype(np.int16))
            diff = int((dd.max(axis=-1) > 0).sum()); da = int((dd[..., 3] > 0).sum())
            opq = int(max((buf0[..., 3] > 0).sum(), 1))
            print(f"idle==static: diff {diff} px ({diff / opq * 100:.2f}% of opaque), alpha diff {da}")
        return
    render_game_print_frames(args.frames)


if __name__ == "__main__":
    main()