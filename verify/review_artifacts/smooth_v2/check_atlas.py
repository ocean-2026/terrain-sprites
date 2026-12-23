#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立复核 v2 图集 / JSON / 像素契约（不依赖 verify_smooth_v2.py 的辅助函数）。"""
import os, json, hashlib, sys, math
import numpy as np
from PIL import Image

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
WORK = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review"

def md5_file(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()

def load(atlas_png, atlas_json):
    im = Image.open(atlas_png)
    arr = np.array(im.convert('RGBA'))
    meta = json.load(open(atlas_json, encoding='utf-8'))
    return im, arr, meta

report = {"fusion": {}, "building": {}, "issues": []}

def check_atlas(tag, png_rel, json_rel, v1_png, v1_json, is_fusion):
    png = os.path.join(ROOT, png_rel); js = os.path.join(ROOT, json_rel)
    im, arr, meta = load(png, js)
    R = {"png_mode": im.mode, "png_size": list(im.size),
         "json_size": [meta["atlas"]["width"], meta["atlas"]["height"]],
         "md5_disk": md5_file(png), "md5_json": meta["atlas"]["md5"],
         "sprite_count": len(meta["sprites"]), "json_spriteCount": meta["atlas"]["spriteCount"],
         "issues": [], "sprites": []}
    if im.size != (meta["atlas"]["width"], meta["atlas"]["height"]):
        R["issues"].append("png size != json")
    if md5_file(png) != meta["atlas"]["md5"]:
        R["issues"].append("png md5 != json md5")
    if len(meta["sprites"]) != meta["atlas"]["spriteCount"]:
        R["issues"].append("spriteCount mismatch")

    H, W = arr.shape[:2]
    # rect disjoint + in bounds
    rects = []
    for s in meta["sprites"]:
        x, y, w, h = s["atlasRect"]
        rects.append((s["id"], x, y, w, h))
        if x < 0 or y < 0 or x + w > W or y + h > H:
            R["issues"].append(f"{s['id']} rect out of bounds")
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i], rects[j]
            if a[1] < b[1]+b[3] and b[1] < a[1]+a[3] and a[2] < b[2]+b[4] and b[2] < a[2]+a[4]:
                R["issues"].append(f"rect overlap {a[0]} vs {b[0]}")

    # outside any rect: alpha must be 0
    covered = np.zeros((H, W), bool)
    for _, x, y, w, h in rects:
        covered[y:y+h, x:x+w] = True
    outside_alpha = arr[~covered, 3]
    if (outside_alpha != 0).any():
        R["issues"].append(f"outside rect alpha nonzero: {int((outside_alpha!=0).sum())} px")

    # per-sprite geometry + alpha stats
    v1 = json.load(open(os.path.join(ROOT, v1_json), encoding='utf-8'))
    v1_by = {s["id"]: s for s in v1["sprites"]}
    for s in meta["sprites"]:
        x, y, w, h = s["atlasRect"]
        crop = arr[y:y+h, x:x+w]
        alpha = crop[..., 3]
        fp = s["footprint"]
        col, row = s["size"]
        info = {"id": s["id"], "state": s["state"], "accent": s.get("accent"),
                "size": s["size"], "rect": s["atlasRect"], "anchor": s["anchor"],
                "topPx": s["topPx"], "height": s["height"], "worldHeight": s["worldHeight"]}
        # geometry
        if s["anchor"] != fp["center"]:
            info["geo"] = "anchor != footprint.center"
        if w != col * 128:
            info["geo"] = f"rect width {w} != cols*128"
        if h != s["anchor"][1] + row * 32 and h != s["anchor"][1] + row * 32 + 1:
            info["geo"] = f"rect height {h} != anchor.y+rows*32 ({s['anchor'][1]+row*32})"
        # corners transparent
        corners = [alpha[0, 0], alpha[0, -1], alpha[-1, 0], alpha[-1, -1]]
        info["corner_alpha"] = [int(c) for c in corners]
        if any(c > 0 for c in corners):
            info["geo"] = (info.get("geo", "") + " corner opaque").strip()
        # anchor pixel opaque
        ax, ay = s["anchor"]
        if 0 <= ay < h and 0 <= ax < w:
            info["anchor_alpha"] = int(alpha[ay, ax])
            if alpha[ay, ax] < 128:
                info["geo"] = (info.get("geo", "") + " anchor transparent").strip()
        # alpha ratios
        nz = alpha > 0
        info["opaque_ratio"] = round(float((alpha >= 128).mean()), 3)
        info["transparent_ratio"] = round(float((alpha == 0).mean()), 3)
        # fringe: semi-transparent band pixels adjacent to a transparent neighbor
        band = (alpha > 8) & (alpha < 247)
        if band.any():
            al_p = np.pad(alpha, 1, mode='constant')
            near_trans = ((al_p[1:-1, :-2] == 0) | (al_p[1:-1, 2:] == 0) |
                          (al_p[:-2, 1:-1] == 0) | (al_p[2:, 1:-1] == 0))
            fringe_mask = band & near_trans
            if fringe_mask.any():
                rgb = crop[..., :3][fringe_mask]
                dark = int(((rgb < 50).all(axis=1) & (alpha[fringe_mask] > 100)).sum())
                white = int(((rgb > 245).all(axis=1) & (alpha[fringe_mask] > 100)).sum())
                info["fringe_dark"] = dark
                info["fringe_white"] = white
                info["fringe_n"] = int(fringe_mask.sum())
                info["fringe_mean_rgb"] = [round(float(v), 1) for v in rgb.mean(axis=0)]
            else:
                info["fringe_dark"] = info["fringe_white"] = 0
                info["fringe_n"] = 0
        else:
            info["fringe_dark"] = info["fringe_white"] = 0
            info["fringe_n"] = 0
        # checkerboard parity gap on opaque pixels
        op = alpha >= 200
        yy, xx = np.mgrid[0:h, 0:w]
        parity = (xx + yy) % 2
        if op.sum() > 10:
            rgb_op = crop[..., :3][op]
            p0 = rgb_op[parity[op] == 0].mean(axis=0) if (parity[op] == 0).any() else np.zeros(3)
            p1 = rgb_op[parity[op] == 1].mean(axis=0) if (parity[op] == 1).any() else np.zeros(3)
            info["parity_gap"] = [round(float(v), 2) for v in abs(p0 - p1)]
            info["opaque_colors"] = int(len(np.unique(rgb_op.reshape(-1, 3), axis=0)))
        # v1 contract compare
        v = v1_by.get(s["id"])
        if v is None:
            info["v1"] = "MISSING in v1"
        else:
            info["v1_state_match"] = v["state"] == s["state"]
            info["v1_anchor_eq"] = v["anchor"] == s["anchor"]
            info["v1_fp_eq"] = v["footprint"] == s["footprint"]
            info["v1_rectwh_eq"] = [v["atlasRect"][2], v["atlasRect"][3]] == [w, h]
            info["topPx_delta"] = s["topPx"] - v["topPx"]
            info["anchor_dy"] = s["anchor"][1] - v["anchor"][1]
            info["anchor_dx"] = s["anchor"][0] - v["anchor"][0]
            wh_ratio = s["worldHeight"] / s["height"] if s["height"] else 0
            info["worldHeight_per_height"] = round(wh_ratio, 6)
        R["sprites"].append(info)

    # issues summary from sprites
    for sp in R["sprites"]:
        if sp.get("geo"):
            R["issues"].append(f"{sp['id']}: {sp['geo']}")
        if sp.get("v1") == "MISSING in v1":
            R["issues"].append(f"{sp['id']}: missing in v1")
    return R

report["fusion"] = check_atlas(
    "fusion", "build/fusion_atlas_v2.png", "build/fusion_atlas_v2.json",
    "build/fusion_atlas.png", "build/fusion_atlas.json", True)
report["building"] = check_atlas(
    "building", "build/building_atlas_v2.png", "build/building_atlas_v2.json",
    "build/building_atlas.png", "build/building_atlas.json", False)

# ---- v1 id/set contract ----
def id_set(rel):
    d = json.load(open(os.path.join(ROOT, rel), encoding='utf-8'))
    return [s["id"] for s in d["sprites"]], {s["id"] for s in d["sprites"]}

f_v1_ids, f_v1_set = id_set("build/fusion_atlas.json")
f_v2_ids, f_v2_set = id_set("build/fusion_atlas_v2.json")
b_v1_ids, b_v1_set = id_set("build/building_atlas.json")
b_v2_ids, b_v2_set = id_set("build/building_atlas_v2.json")
report["contract"] = {
    "fusion_ids_order_equal": f_v1_ids == f_v2_ids,
    "fusion_set_equal": f_v1_set == f_v2_set,
    "building_set_equal": b_v1_set == b_v2_set,
    "building_only_v2": sorted(b_v2_set - b_v1_set),
    "building_only_v1": sorted(b_v1_set - b_v2_set),
}

# ---- diff stats recompute ----
report["diff"] = {"fusion": {}, "building": {}}
def align_crop(arr, s, W=440, H=600, AY=400):
    x, y, w, h = s["atlasRect"]
    crop = arr[y:y+h, x:x+w]
    c = np.zeros((H, W, 4), np.uint8)
    ox = (W - w) // 2
    oy = AY - s["anchor"][1]
    c[oy:oy+h, ox:ox+w] = crop
    return c

def iou(a, b):
    ma = a[..., 3] >= 128; mb = b[..., 3] >= 128
    return float((ma & mb).sum() / max(1, (ma | mb).sum()))

def aa_edges(a):
    al = a[..., 3].astype(int)
    pad = np.pad(al, 1, mode='edge')
    mx = np.maximum.reduce([pad[1:-1, :-2], pad[1:-1, 2:], pad[:-2, 1:-1], pad[2:, 1:-1]])
    mn = np.minimum.reduce([pad[1:-1, :-2], pad[1:-1, 2:], pad[:-2, 1:-1], pad[2:, 1:-1]])
    return int(((al >= 30) & (al <= 225) & (mx >= 240) & (mn <= 10)).sum())

def luma(a):
    op = a[..., 3] >= 200
    if not op.any(): return 0.0
    rgb = a[..., :3][op].astype(float)
    return float((0.2126*rgb[:,0] + 0.7152*rgb[:,1] + 0.0722*rgb[:,2]).mean())

def diff_block(v1_json, v2_json, v1_png, v2_png):
    m1 = json.load(open(os.path.join(ROOT, v1_json), encoding='utf-8'))
    m2 = json.load(open(os.path.join(ROOT, v2_json), encoding='utf-8'))
    a1 = np.array(Image.open(os.path.join(ROOT, v1_png)).convert('RGBA'))
    a2 = np.array(Image.open(os.path.join(ROOT, v2_png)).convert('RGBA'))
    rows = []
    for s2 in m2["sprites"]:
        s1 = next(x for x in m1["sprites"] if x["id"] == s2["id"])
        c1 = align_crop(a1, s1); c2 = align_crop(a2, s2)
        rows.append({"id": s2["id"], "iou": round(iou(c1, c2), 4),
                     "aa_v1": aa_edges(c1), "aa_v2": aa_edges(c2),
                     "luma_v1": round(luma(c1), 1), "luma_v2": round(luma(c2), 1)})
    ious = [r["iou"] for r in rows]
    aa1 = sum(r["aa_v1"] for r in rows); aa2 = sum(r["aa_v2"] for r in rows)
    lu1 = sum(r["luma_v1"] for r in rows)/len(rows); lu2 = sum(r["luma_v2"] for r in rows)/len(rows)
    return {"rows": rows, "iou_min": round(min(ious), 4), "iou_avg": round(sum(ious)/len(ious), 4),
            "aa": [aa1, aa2], "luma": [round(lu1, 2), round(lu2, 2)]}

report["diff"]["fusion"] = diff_block("build/fusion_atlas.json", "build/fusion_atlas_v2.json",
                                     "build/fusion_atlas.png", "build/fusion_atlas_v2.png")
report["diff"]["building"] = diff_block("build/building_atlas.json", "build/building_atlas_v2.json",
                                        "build/building_atlas.png", "build/building_atlas_v2.png")

# damage-level distinctness: fusion per type pairwise pixel diff on aligned crops
def level_distinct():
    m2 = json.load(open(os.path.join(ROOT, "build/fusion_atlas_v2.json"), encoding='utf-8'))
    a2 = np.array(Image.open(os.path.join(ROOT, "build/fusion_atlas_v2.png")).convert('RGBA'))
    by = {}
    for s in m2["sprites"]:
        by.setdefault(s["type"], []).append(s)
    out = {}
    for t, ss in by.items():
        ss.sort(key=lambda z: z["damageLevel"])
        crops = [align_crop(a2, s) for s in ss]
        pairs = []
        for i in range(len(ss)):
            for j in range(i+1, len(ss)):
                d = int(np.abs(crops[i].astype(int) - crops[j].astype(int)).sum())
                pairs.append({"a": ss[i]["id"], "b": ss[j]["id"], "diff_sum": d})
        out[t] = pairs
    return out
report["fusion_levels_distinct"] = level_distinct()

out = os.path.join(WORK, "evidence", "atlas_check.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

# console summary
for tag in ["fusion", "building"]:
    R = report[tag]
    print(f"== {tag} ==")
    print("  size:", R["png_size"], "json:", R["json_size"], "md5 ok:", R["md5_disk"] == R["md5_json"])
    print("  issues:", R["issues"])
print("contract:", report["contract"])
print("diff fusion:", {k: v for k, v in report["diff"]["fusion"].items() if k != "rows"})
print("diff building:", {k: v for k, v in report["diff"]["building"].items() if k != "rows"})
# fringe summary
for tag in ["fusion", "building"]:
    dark = sum(s.get("fringe_dark", 0) for s in report[tag]["sprites"])
    white = sum(s.get("fringe_white", 0) for s in report[tag]["sprites"])
    print(f"fringe {tag}: dark={dark} white={white}")
print("evidence:", out)
