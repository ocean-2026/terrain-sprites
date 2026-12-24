#!/usr/bin/env python3
"""折叠集装箱 → 建筑 展开动画渲染器（Allied Yard / 3D Printer Factory unfold animation）。

阶段（12 fps）：
  idle    12  集装箱静置（闭合，四角锁旋锁锁住）
  unlock  10  lock0..3 绕 z 轴旋转 0→75° 解锁（琥珀锁灯闪）
  lid     16  顶盖双扇 lid_l/lid_r 绕自身铰链下折（parent 随长边壁）
  wall    16  四壁外翻 90°（wall_l -90 / wall_r +90 / wall_f +90 / wall_b -90），顶盖随 parent 平铺落地
  morph   20  集装箱体素全息溶解（噪声蚀刻）⇄ 建筑 L1 基座自中心向外径向铺开（前沿热色发光）
  rise    30  建筑主体逐层自下而上生长（前沿 5% 体素置热色 + emissive）
  done    18  全部建成，灯光呼吸定格
用法：
  python3 render_unfold_anim.py --target yard|printer --test DIR
  python3 render_unfold_anim.py --target yard|printer --frames DIR [--only 0,1,2] [--meta-only]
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
from unit_render import load_rig, render_scene, camera_extent  # noqa: E402
from views_to_slices import compute_normals  # noqa: E402

RIGS = HERE.parent / "rigs"
ANIM = HERE.parent / "anim"
FPS = 12
YAW, PITCH = 26.0, 30.0
CONTAINER_YAW = 180.0

TARGETS = {
    "yard": dict(rig="construction_yard_rig", cont="yard_container_rig", frames="unfold_yard_frames",
                 cx=67.5, cy=67.5, zsplit=5, reach=64.0, hot=(255, 172, 66), accent=(91, 224, 234),
                 title="ALLIED CONSTRUCTION YARD", sub="CONTAINER → ALLIED CONSTRUCTION YARD"),
    "printer": dict(rig="printer_factory_rig", cont="printer_container_rig", frames="unfold_printer_frames",
                    cx=47.5, cy=47.5, zsplit=9, reach=45.0, hot=(64, 198, 248), accent=(91, 224, 234),
                    title="3D LASER PRINTING FACTORY", sub="CONTAINER → 3D LASER PRINTING FACTORY"),
}

PHASE_ZH = {"idle": "集装箱静置", "unlock": "四角扭转锁解锁", "lid": "顶盖双扇下折", "wall": "四壁外翻",
            "morph": "溶解 · 基座铺开", "rise": "逐层生长", "done": "建成"}
PHASE_C = {"idle": (110, 140, 160), "unlock": (255, 190, 90), "lid": (91, 224, 234), "wall": (120, 170, 220),
           "morph": (180, 140, 255), "rise": (120, 240, 170), "done": (255, 120, 190)}


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def clamp01(t):
    return max(0.0, min(1.0, t))


# ============================================================
# 把 rig 合成成一张完整体素卷（canvas 坐标）
# ============================================================
def merge_rig_volume(rig_path):
    rig = json.loads((rig_path / "rig.json").read_text(encoding="utf-8"))
    Wc, Lc, Hc = int(rig["bounds"]["w"]), int(rig["bounds"]["l"]), int(rig["bounds"]["h"])
    occ = np.zeros((Hc, Lc, Wc), dtype=bool)
    rgb = np.zeros((Hc, Lc, Wc, 3), dtype=np.uint8)
    emi = np.zeros((Hc, Lc, Wc), dtype=bool)
    mat = np.zeros((Hc, Lc, Wc), dtype=np.uint8)
    ld = load_rig(rig_path / "rig.json")
    for p in ld["parts"]:
        pv = ld["vols"][p["name"]]
        h, l, w = pv["occ"].shape
        x0, y0, z0 = [int(round(v)) for v in p["offset"]]
        sl = (slice(z0, z0 + h), slice(y0, y0 + l), slice(x0, x0 + w))
        m = pv["occ"]
        occ[sl] |= m
        rgb[sl][m] = pv["rgb"][m]
        emi[sl] |= pv["emi"] & m
        mat[sl][m] = pv["mat"][m]
    return dict(occ=occ, rgb=rgb, emi=emi, mat=mat)


def vol_to_loaded(arr, name, mask=None, hot=None, hot_mask=None, center=(0.0, 0.0, 0.0)):
    occ = arr["occ"] if mask is None else (arr["occ"] & mask)
    zs, ys, xs = np.nonzero(occ)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    z0, z1 = int(zs.min()), int(zs.max()) + 1
    o = occ[z0:z1, y0:y1, x0:x1].copy()
    rgb = arr["rgb"][z0:z1, y0:y1, x0:x1].copy()
    emi = (arr["emi"][z0:z1, y0:y1, x0:x1] & o).copy()
    mat = arr["mat"][z0:z1, y0:y1, x0:x1].copy()
    if hot is not None and hot_mask is not None:
        hm = hot_mask[z0:z1, y0:y1, x0:x1] & o
        if hm.any():
            rgb[hm] = np.asarray(hot, dtype=np.uint8)
            emi[hm] = True
            mat[hm] = 0
    h, l, w = o.shape
    rgba = np.zeros((h, l, w, 4), dtype=np.uint8)
    rgba[o, :3] = rgb[o]
    rgba[o, 3] = 255
    nrm = compute_normals(rgba)[..., :3].astype(np.float32) / 127.5 - 1.0
    part = {"name": name, "w": w, "l": l, "h": h, "offset": [float(x0), float(y0), float(z0)],
            "pivot": [0.0, 0.0, 0.0], "axis": None}
    return {"bounds": {"w": w, "l": l, "h": h}, "center": np.asarray(center, dtype=np.float64),
            "parts": [part], "vols": {name: {"occ": o, "rgb": rgb, "norm": nrm, "mat": mat, "emi": emi}}}


def hash_noise(shape, seed=7):
    rng = np.random.default_rng(seed)
    return rng.random(shape, dtype=np.float32)


# ============================================================
# 时间线
# ============================================================
def build_timeline():
    fr = []

    def add(n, **st):
        for _ in range(n):
            fr.append(dict(st))

    # 1) 静置 12
    add(12, phase="idle", k=0.0, locks=[0.0] * 4, lid=0.0, wall=0.0, dis=0.0, base_p=0.0, rise_q=-1.0, zoom=0.0)
    # 2) 解锁 10（四角依次转动）
    for i in range(1, 11):
        t = i / 10.0
        locks = [75.0 * ease(clamp01((t - 0.07 * j) / 0.72)) for j in range(4)]
        add(1, phase="unlock", k=t, locks=locks, lid=0.0, wall=0.0, dis=0.0, base_p=0.0, rise_q=-1.0, zoom=0.0)
    # 3) 顶盖下折 16
    for i in range(1, 17):
        t = i / 16.0
        ang = ease(t) * 100.0
        add(1, phase="lid", k=t, locks=[75.0] * 4, lid=ang, wall=0.0, dis=0.0, base_p=0.0, rise_q=-1.0, zoom=0.0)
    # 4) 四壁外翻 16
    for i in range(1, 17):
        t = i / 16.0
        add(1, phase="wall", k=t, locks=[75.0] * 4, lid=100.0, wall=ease(t) * 90.0, dis=0.0, base_p=0.0, rise_q=-1.0, zoom=ease(t))
    # 5) 溶解 ⇄ 基座铺开 20
    for i in range(1, 21):
        t = i / 20.0
        add(1, phase="morph", k=t, locks=[75.0] * 4, lid=100.0, wall=90.0,
            dis=clamp01((t - 0.05) / 0.85), base_p=ease(t), rise_q=-1.0, zoom=1.0)
    # 6) 逐层生长 30
    for i in range(1, 31):
        t = i / 30.0
        add(1, phase="rise", k=t, locks=[75.0] * 4, lid=100.0, wall=90.0, dis=1.0, base_p=1.0, rise_q=t, zoom=1.0)
    # 7) 建成定格 18
    add(18, phase="done", k=1.0, locks=[75.0] * 4, lid=100.0, wall=90.0, dis=1.0, base_p=1.0, rise_q=1.0, zoom=1.0)
    for i, f in enumerate(fr):
        f["prog"] = round(i / (len(fr) - 1), 4)
    return fr


# ============================================================
# 渲染器
# ============================================================
class UnfoldRenderer:
    def __init__(self, target):
        self.tg = TARGETS[target]
        self.name = target
        tg = self.tg
        self.bld = merge_rig_volume(RIGS / tg["rig"])
        self.cont_rig = load_rig(RIGS / tg["cont"] / "rig.json")
        self.Hc, self.Lc, self.Wc = self.bld["occ"].shape
        self.cx, self.cy = tg["cx"], tg["cy"]
        zz, yy, xx = np.mgrid[0:self.Hc, 0:self.Lc, 0:self.Wc]
        self.zz, self.yy, self.xx = zz.astype(np.float32), yy.astype(np.float32), xx.astype(np.float32)
        self.noise_b = hash_noise((self.Hc, self.Lc, self.Wc), 11)
        self.noise_c = {p["name"]: hash_noise(self.cont_rig["vols"][p["name"]]["occ"].shape, 21 + i)
                        for i, p in enumerate(self.cont_rig["parts"])}
        # 径向距离（基座铺开）0..1
        dx = np.abs(self.xx - self.cx) / tg["reach"]
        dy = np.abs(self.yy - self.cy) / tg["reach"]
        self.rad = np.maximum(dx, dy).astype(np.float32)
        # 每层高度 0..1
        zmax = float(np.nonzero(self.bld["occ"].any(axis=1).any(axis=1))[0].max())
        self.zmax = zmax
        self.lvl = np.clip((self.zz - tg["zsplit"]) / max(1.0, zmax - tg["zsplit"]), 0.0, 1.0).astype(np.float32)
        self.is_base = self.zz < tg["zsplit"]
        # 画幅：近景（闭合集装箱）→ 远景（展开 + 整座建筑），镜头随四壁外翻平滑拉远
        full_b = vol_to_loaded(self.bld, "bld")
        open_ang = {"lock0": 75, "lock1": 75, "lock2": 75, "lock3": 75, "lid_l": 100, "lid_r": -100,
                    "wall_l": -90, "wall_r": 90, "wall_f": 90, "wall_b": -90}
        cit = {"loaded": self.cont_rig, "pos": (self.cx, self.cy, 0.0), "angles": {}, "yaw_deg": CONTAINER_YAW}
        mnx, mxx, mny, mxy = camera_extent([cit], YAW, PITCH)
        self.cfit = (mnx - 1.5, mxx + 1.5, mny - 1.5, mxy + 1.5)
        oit = {"loaded": self.cont_rig, "pos": (self.cx, self.cy, 0.0), "angles": open_ang, "yaw_deg": CONTAINER_YAW}
        mnx, mxx, mny, mxy = camera_extent([{"loaded": full_b}, oit], YAW, PITCH)
        self.ffit = (mnx - 2.0, mxx + 2.0, mny - 2.0, mxy + 2.0)
        self.AW, self.AH = 1120, 910
        self._bcache = {}
        self._ccache = {}

    # ---- 集装箱溶解副本 ----
    def container_loaded(self, dis):
        if dis >= 1.0:
            return None
        if dis <= 0.0:
            return self.cont_rig
        key = round(dis, 4)
        if key in self._ccache:
            return self._ccache[key]
        ld = dict(self.cont_rig)
        vols = {}
        for p in self.cont_rig["parts"]:
            nm = p["name"]
            pv = self.cont_rig["vols"][nm]
            n = self.noise_c[nm]
            keep = pv["occ"] & (n > dis * 1.12 - 0.02)
            vols[nm] = {"occ": keep, "rgb": pv["rgb"], "norm": pv["norm"], "mat": pv["mat"], "emi": pv["emi"] & keep}
        ld["vols"] = vols
        self._ccache[key] = ld
        return ld

    def container_angles(self, st):
        w, l = st["wall"], st["lid"]
        return {"lock0": st["locks"][0], "lock1": st["locks"][1], "lock2": st["locks"][2], "lock3": st["locks"][3],
                "wall_l": -w, "wall_r": w, "wall_f": w, "wall_b": -w, "lid_l": l, "lid_r": -l}

    # ---- 建筑生长体 ----
    def building_loaded(self, st):
        if st["rise_q"] < 0 and st["base_p"] <= 0.0:
            return None
        bkey = (round(st["base_p"], 4), round(st["rise_q"], 4))
        if bkey in self._bcache:
            return self._bcache[bkey]
        hot = self.tg["hot"]
        if st["rise_q"] < 0:
            p = st["base_p"]
            jit = (self.noise_b - 0.5) * 0.05
            keep = self.is_base & (self.rad + jit <= p)
            front = keep & (self.rad + jit > p - 0.028)
            out = vol_to_loaded(self.bld, "bld", mask=keep, hot=hot, hot_mask=front)
            self._bcache[bkey] = out
            return out
        q = st["rise_q"]
        jit = (self.noise_b - 0.5) * 0.04
        lv = self.lvl + jit
        keep = self.is_base | (lv <= q)
        front = (~self.is_base) & keep & (lv > q - 0.034) & (lv > 0.02)
        out = vol_to_loaded(self.bld, "bld", mask=keep, hot=hot, hot_mask=front)
        self._bcache[bkey] = out
        return out

    def render(self, st, fi=0):
        items = []
        cl = self.container_loaded(st["dis"])
        if cl is not None:
            items.append({"loaded": cl, "pos": (self.cx, self.cy, 0.0), "angles": self.container_angles(st),
                          "yaw_deg": CONTAINER_YAW})
        bl = self.building_loaded(st)
        if bl is not None:
            items.append({"loaded": bl, "pos": (0.0, 0.0, 0.0)})
        pulse = 0.5 + 0.5 * math.sin(fi * 0.42)
        emi = 1.0 + 0.06 * pulse
        if st["phase"] == "unlock":
            emi += 0.45 * st["k"]
        elif st["phase"] in ("morph", "rise"):
            emi = 1.10 + 0.12 * pulse
        elif st["phase"] == "done":
            emi = 1.22 + 0.26 * pulse
        u = st.get("zoom", 1.0)
        fit = tuple(self.cfit[i] * (1 - u) + self.ffit[i] * u for i in range(4))
        pad = 18
        S = min((self.AW - 2 * pad) / (fit[1] - fit[0]), (self.AH - 2 * pad) / (fit[3] - fit[2]))
        buf, mapper = render_scene(items, YAW, PITCH, S, pad=pad, fit=fit, emi_gain=emi)
        canvas = np.zeros((self.AH + 4, self.AW + 4, 4), dtype=np.uint8)
        ox = (self.AW + 4 - buf.shape[1]) // 2
        oy = (self.AH + 4 - buf.shape[0]) // 2
        canvas[oy:oy + buf.shape[0], ox:ox + buf.shape[1]] = buf

        def mapper2(p):
            px, py = mapper(p)
            return px + ox, py + oy

        if st["phase"] in ("morph", "rise", "done"):
            self._bloom(canvas, mapper2, st, fi)
        return canvas

    def _bloom(self, buf, mapper, st, fi):
        if st["phase"] == "morph":
            k = 1.0 - abs(0.5 - st["k"]) * 0.6
        elif st["phase"] == "rise":
            k = 1.0 + 0.15 * math.sin(fi * 0.8)
        else:
            k = 0.55 + 0.25 * math.sin(fi * 0.32)
        cx, cy = mapper((self.cx, self.cy, 6.0))
        ah, aw = buf.shape[:2]
        yy, xx = np.mgrid[0:ah, 0:aw].astype(np.float32)
        col = np.array(self.tg["hot"], np.float32)
        r = 120.0 if self.name == "yard" else 88.0
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))[..., None] * col * 0.13 * k
        buf[..., :3] = np.clip(buf[..., :3].astype(np.float32) + g, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="yard")
    ap.add_argument("--test", default=None)
    ap.add_argument("--frames", default=None)
    ap.add_argument("--only", default=None)
    ap.add_argument("--meta-only", action="store_true")
    args = ap.parse_args()
    R = UnfoldRenderer(args.target)
    frames = build_timeline()
    print("target", args.target, "frames", len(frames), "cfit", [round(float(v), 1) for v in R.cfit],
          "ffit", [round(float(v), 1) for v in R.ffit], flush=True)
    meta = [dict(i=i, **st) for i, st in enumerate(frames)]
    if args.test:
        d = Path(args.test); d.mkdir(parents=True, exist_ok=True)
        idx = {}
        for i, f in enumerate(frames):
            idx.setdefault(f["phase"], []).append(i)
        picks = {"idle": idx["idle"][3], "unlock": idx["unlock"][6], "lid": idx["lid"][10], "wall": idx["wall"][12],
                 "morph": idx["morph"][12], "rise": idx["rise"][16], "done": idx["done"][8]}
        for nm, fi in picks.items():
            t = time.time()
            buf = R.render(frames[fi], fi)
            Image.fromarray(buf, "RGBA").save(d / f"test_{nm}.png")
            print("test", nm, fi, buf.shape, round(time.time() - t, 2), "s", flush=True)
        return
    if args.frames:
        d = Path(args.frames); d.mkdir(parents=True, exist_ok=True)
        only = None
        if args.only:
            only = set()
            for part in args.only.split(","):
                if ".." in part:
                    a, b = part.split(".."); only.update(range(int(a), int(b) + 1))
                else:
                    only.add(int(part))
        t0 = time.time()
        buf = None
        for fi, st in enumerate(frames):
            if only is not None and fi not in only:
                continue
            buf = R.render(st, fi)
            Image.fromarray(buf, "RGBA").save(d / f"f_{fi:03d}.png")
            if fi % 10 == 0:
                print(f"frame {fi}/{len(frames)}  {time.time() - t0:.1f}s", flush=True)
        if only is None:
            (d / "frames_meta.json").write_text(json.dumps({
                "fps": FPS, "n": len(frames), "fw": buf.shape[1], "fh": buf.shape[0],
                "phase_zh": PHASE_ZH, "phase_c": PHASE_C, "frames": meta}, ensure_ascii=False), encoding="utf-8")
        print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()