#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立复核 v2 交付 zip：条目数、排除规则、关键文件、zip 内 v1 与磁盘一致、解压到 cleanroom。"""
import os, json, hashlib, zipfile, subprocess, sys

PARENT = "/home/user/Doubao/chats/38461200079432194"
ROOT = os.path.join(PARENT, "terrain-sprites")
ZIP = os.path.join(PARENT, "terrain-sprites-fusion-v2.zip")
WORK = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review"
CLEAN = os.path.join(WORK, "cleanroom")

def md5_bytes(b): return hashlib.md5(b).hexdigest()
def md5_file(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()

report = {"entries": 0, "bad_exclusion": [], "missing_required": [], "v1_mismatch": [],
          "zip_member_md5": {}, "zip_size": 0, "zip_md5": ""}

with zipfile.ZipFile(ZIP) as z:
    names = [i.filename for i in z.infolist()]
    report["entries"] = len([n for n in names if not n.endswith('/')])
    for n in names:
        if "__pycache__" in n or n.endswith(".pyc") or n.endswith(".log") or n.endswith(".DS_Store"):
            report["bad_exclusion"].append(n)
    required = [
        "terrain-sprites/tactical_grid_v2.html",
        "terrain-sprites/build/fusion_atlas_v2.png",
        "terrain-sprites/build/fusion_atlas_v2.json",
        "terrain-sprites/build/building_atlas_v2.png",
        "terrain-sprites/build/building_atlas_v2.json",
        "terrain-sprites/build/ply2d_v2/index.json",
        "terrain-sprites/tools/smooth_v2.py",
        "terrain-sprites/tools/gen_fusion_atlas_v2.py",
        "terrain-sprites/tools/gen_building_atlas_v2.py",
        "terrain-sprites/tools/build_v2_html.py",
        "terrain-sprites/tools/v2_ext.js",
        "terrain-sprites/tools/v2_scene.py",
        "terrain-sprites/tools/shot_v2.py",
        "terrain-sprites/tools/make_v2_compare.py",
        "terrain-sprites/tools/make_smooth_candidates.py",
        "terrain-sprites/verify/verify_smooth_v2.py",
        "terrain-sprites/README_v2.md",
        "terrain-sprites/build/smooth_v2/blind_pick.json",
        "terrain-sprites/build/smooth_v2/candidates/levels.json",
    ]
    for r in required:
        if r not in names:
            report["missing_required"].append(r)
    # v1 members present in zip: compare md5 to disk
    v1_members = [n for n in names if any(n.endswith(x) for x in [
        "build/fusion_atlas.png", "build/fusion_atlas.json", "build/building_atlas.png",
        "build/building_atlas.json", "build/terrain_atlas.png", "tactical_grid_fusion.html",
        "tactical_grid_buildings.html", "tactical_grid_sprites.html", "tools/gen_fusion_atlas.py",
        "tools/gen_building_atlas.py", "tools/buildings_ext.js", "tools/fusion_ext.js",
        "README.md", "README_buildings.md", "README_fusion.md",
        "build/ply2d/index.json"])]
    for n in v1_members:
        rel = n[len("terrain-sprites/"):]
        disk = os.path.join(ROOT, rel)
        if not os.path.exists(disk):
            report["v1_mismatch"].append({"rel": rel, "reason": "disk missing"}); continue
        if md5_bytes(z.read(n)) != md5_file(disk):
            report["v1_mismatch"].append({"rel": rel, "zip": md5_bytes(z.read(n)), "disk": md5_file(disk)})
    # record md5 of key v2 members
    for r in required:
        if r in names:
            report["zip_member_md5"][r] = md5_bytes(z.read(r))

report["zip_size"] = os.path.getsize(ZIP)
report["zip_md5"] = md5_file(ZIP)

# extract to cleanroom (fresh)
if os.path.exists(CLEAN):
    subprocess.run(["rm", "-rf", CLEAN], check=True)
os.makedirs(CLEAN)
with zipfile.ZipFile(ZIP) as z:
    z.extractall(CLEAN)

out = os.path.join(WORK, "evidence", "zip_check.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("entries:", report["entries"])
print("bad exclusion:", report["bad_exclusion"])
print("missing required:", report["missing_required"])
print("v1 mismatch:", report["v1_mismatch"])
print("zip size/md5:", report["zip_size"], report["zip_md5"])
print("cleanroom:", CLEAN)
