#!/usr/bin/env python3
"""Quantitative aesthetic checks for smooth v2 atlases:
edge fringe (dark/light), checkerboard residual, mean brightness v1 vs v2.
Read-only; writes only this dir's JSON.
"""
import json, os, numpy as np
from PIL import Image

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
OUT = os.path.dirname(os.path.abspath(__file__))

def load(png, js):
    im = Image.open(os.path.join(ROOT, png)).convert("RGBA")
    m = json.load(open(os.path.join(ROOT, js)))
    return im, {s["id"]: s for s in m["sprites"]}

f1, fs1 = load("build/fusion_atlas.png", "build/fusion_atlas.json")
f2, fs2 = load("build/fusion_atlas_v2.png", "build/fusion_atlas_v2.json")
b1, bs1 = load("build/building_atlas.png", "build/building_atlas.json")
b2, bs2 = load("build/building_atlas_v2.png", "build/building_atlas_v2.json")

def arr(im, spr):
    x, y, w, h = spr["atlasRect"]
    a = np.asarray(im.crop((x, y, x + w, y + h))).astype(np.float32)
    return a

def analyze(im1, s1, im2, s2):
    rows = {}
    for sid in s2:
        if sid not in s1: continue
        a1 = arr(im1, s1[sid]); a2 = arr(im2, s2[sid])
        def stats(a):
            r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
            op = al > 128
            lum = 0.299*r + 0.587*g + 0.114*b
            mean = float(lum[op].mean()) if op.any() else 0.0
            # checkerboard parity on opaque
            yy, xx = np.mgrid[0:r.shape[0], 0:r.shape[1]]
            par = (xx + yy) % 2 == 0
            if op.any():
                m0 = lum[op & par].mean() if (op & par).any() else 0
                m1 = lum[op & ~par].mean() if (op & ~par).any() else 0
                cb = float(abs(m0 - m1))
            else:
                cb = 0.0
            # fringe: semi-transparent pixels
            fr = (al > 30) & (al < 225)
            dark_fr = int(((fr) & (r < 60) & (g < 60) & (b < 60)).sum())
            light_fr = int(((fr) & (r > 200) & (g > 200) & (b > 200)).sum())
            return dict(mean=round(mean, 2), checker=round(cb, 2),
                        dark_fringe=dark_fr, light_fringe=light_fr,
                        edge=int(fr.sum()))
        rows[sid] = {"v1": stats(a1), "v2": stats(a2)}
    return rows

fusion = analyze(f1, fs1, f2, fs2)
buildings = analyze(b1, bs1, b2, bs2)

# summary aggregates
def agg(rows, key):
    v1 = [r["v1"][key] for r in rows.values()]
    v2 = [r["v2"][key] for r in rows.values()]
    return dict(v1=round(float(np.mean(v1)), 3), v2=round(float(np.mean(v2)), 3))

summary = {
    "fusion": {"n": len(fusion), "mean_lum": agg(fusion, "mean"),
               "checker_gap": agg(fusion, "checker"),
               "dark_fringe_total": sum(r["v2"]["dark_fringe"] for r in fusion.values()),
               "light_fringe_total": sum(r["v2"]["light_fringe"] for r in fusion.values())},
    "buildings": {"n": len(buildings), "mean_lum": agg(buildings, "mean"),
               "checker_gap": agg(buildings, "checker"),
               "dark_fringe_total": sum(r["v2"]["dark_fringe"] for r in buildings.values()),
               "light_fringe_total": sum(r["v2"]["light_fringe"] for r in buildings.values())},
}

# list building sprites with biggest v1->v2 brightness drop
drops = []
for sid, r in buildings.items():
    d = round(r["v1"]["mean"] - r["v2"]["mean"], 2)
    drops.append((sid, d, r["v1"]["mean"], r["v2"]["mean"]))
drops.sort(key=lambda x: -x[1])
summary["biggest_drops"] = drops[:8]

json.dump({"summary": summary, "fusion": fusion, "buildings": buildings},
          open(os.path.join(OUT, "quant_check.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
