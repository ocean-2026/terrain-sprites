#!/usr/bin/env python3
"""Aesthetic review helper: extract v1/v2 sprites and build side-by-side zoom crops.
Read-only wrt project; outputs only into this script's directory.
"""
import json, os
from PIL import Image

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
OUT = os.path.dirname(os.path.abspath(__file__))

def load(atlas_png, atlas_json):
    img = Image.open(os.path.join(ROOT, atlas_png)).convert("RGBA")
    meta = json.load(open(os.path.join(ROOT, atlas_json)))
    sprites = {s["id"]: s for s in meta["sprites"]}
    return img, sprites

f1, fs1 = load("build/fusion_atlas.png", "build/fusion_atlas.json")
f2, fs2 = load("build/fusion_atlas_v2.png", "build/fusion_atlas_v2.json")
b1, bs1 = load("build/building_atlas.png", "build/building_atlas.json")
b2, bs2 = load("build/building_atlas_v2.png", "build/building_atlas_v2.json")

def crop(img, spr):
    x, y, w, h = spr["atlasRect"]
    return img.crop((x, y, x + w, y + h))

def zoom(im, k=3):
    return im.resize((im.width * k, im.height * k), Image.NEAREST)

def pair(id1, spr1, im1, spr2, im2, tag, k=3):
    c1 = crop(im1, spr1)
    c2 = crop(im2, spr2)
    h = max(c1.height, c2.height)
    w = c1.width + c2.width + 16
    canvas = Image.new("RGBA", (w, h), (18, 22, 28, 255))
    canvas.paste(c1, (0, 0), c1)
    canvas.paste(c2, (c1.width + 16, 0), c2)
    canvas = zoom(canvas, k)
    canvas.save(os.path.join(OUT, f"pair_{tag}.png"))
    return canvas

# Fusion: all 8
for sid in fs2:
    if sid in fs1:
        tag = sid.replace("fusion_", "")
        pair(sid, fs1[sid], f1, fs2[sid], f2, "fusion_" + tag, k=3)

# Buildings: intact blue per type + one damaged per type + extractor (thin antenna)
b_types = ["turret","missile_turret","radar","power_plant","barracks","depot",
           "repair_bay","extractor","hq","factory","helipad","refinery"]
for t in b_types:
    for state in ["intact", "damaged"]:
        sid = f"{t}_{state}"
        if sid in bs1 and sid in bs2:
            pair(sid, bs1[sid], b1, bs2[sid], b2, f"b_{t}_{state}", k=3)

# Red accent for a few types
for t in ["turret","radar","hq","factory","helipad","refinery"]:
    sid = f"{t}_intact_red"
    if sid in bs1 and sid in bs2:
        pair(sid, bs1[sid], b1, bs2[sid], b2, f"b_{t}_red", k=3)

print("crops written to", OUT)
