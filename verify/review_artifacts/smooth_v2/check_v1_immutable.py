#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立复核：v1 产物与旧 zip 是否被改动。
- 期望 md5 抄自 verify/verify_smooth_v2.py 顶部 V1_PROTECTED / OLD_ZIPS（仅作交叉比对基准）；
- 另把旧 v1 zip 内文件解压到临时目录，与磁盘逐文件 md5 对比（独立于 verify 内置清单）。
"""
import os, json, hashlib, zipfile, tempfile, subprocess, sys
from collections import OrderedDict

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
PARENT = os.path.dirname(ROOT)

V1_PROTECTED = OrderedDict([
    ('build/fusion_atlas.png', 'a64302c2d0ebe53bca01d680c42aa4b5'),
    ('build/fusion_atlas.json', '36fdff641717f358b66485a03971ca38'),
    ('build/fusion_atlas_labeled.png', 'dcc16c7b58c86cd84d88b4cab987ba46'),
    ('build/fusion_preview_1x.png', 'dac0f26cea94beb9c75cefee279c65ec'),
    ('build/fusion_preview_2x.png', '68abe0779fb797f80d9241b8f377b406'),
    ('build/ply2d/index.json', '9bfa176f04aee9c925f4f070f5b374cc'),
    ('tactical_grid_fusion.html', 'c92679be1a7cb3176b1acdf0b732dd22'),
    ('tools/gen_fusion_atlas.py', '796855def979d0117c01d4912a6081b5'),
    ('tools/build_fusion_html.py', 'cdbaa087afd62e673b52dccb812d086a'),
    ('tools/fusion_ext.js', 'e45dec152f5da998920733b0628a0354'),
    ('tools/shot_fusion.py', '8517ed3c39bcaa173f4bc448409f059c'),
    ('source/fusion-reactor-ring.html', '92f2f92babc01484a1a9c5348bc5aa96'),
    ('source/fusion-reactor-titan.html', '5f73506bb4cf3f02f111420dda74d30e'),
    ('build/building_atlas.png', '115576625cb171fe88c36bb257e3dfe3'),
    ('build/building_atlas.json', 'b0b1866149417db1ac3df86209941b06'),
    ('build/building_atlas_labeled.png', '88ab9d86fb78741b10f4d99fb8d1d906'),
    ('build/building_preview_1x.png', '7c8528c1bbb1e2ee1bee204b3b7b8898'),
    ('build/building_preview_2x.png', '4266d95692f4541632df9c0f2b472e8f'),
    ('tactical_grid_buildings.html', 'cb5735719d688008f3daed9f083dd8f8'),
    ('tools/buildings_ext.js', '8b8ac14ff3503ce4e74c123faca88b30'),
    ('tools/build_buildings_html.py', '58a57a0ccb17b48357056748df13f0e6'),
    ('tools/gen_building_atlas.py', 'a12dc8f1f2f00797b9884df580767059'),
    ('build/terrain_atlas.png', '2a7d7b2e6914b9a7080065697f38b0bc'),
    ('tactical_grid_sprites.html', 'a42956e09d52fa2050b1771121aaa015'),
    ('README.md', '46ff05b7770e59c04cdf0af5e6807f86'),
])
OLD_ZIPS = OrderedDict([
    ('terrain-sprites-v2.zip', '4330b7552d7bad8faccbb341888d5014'),
    ('terrain-sprites-v3.zip', '484bb0b4254e9474816271de87cca456'),
    ('terrain-sprites-v4.zip', 'f49b3231d91f064574e366c08a3ec914'),
    ('terrain-sprites-v5.zip', '639feecd198f43fd08a0c582d1461753'),
    ('terrain-sprites-v6.zip', '15b6b0ac06bc904eab0f8d2942348960'),
    ('terrain-sprites-buildings-v1.zip', '84821c0f8c8c7de2a8d2134aec8affd5'),
    ('terrain-sprites-fusion-v1.zip', '3660f30fd2a9356394c5e6837b442cff'),
])

def md5_bytes(b):
    return hashlib.md5(b).hexdigest()

def md5_file(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

report = {"protected": {}, "old_zips": {}, "zip_vs_disk": [], "mtime_flags": []}

# 1) protected files vs expected md5
for rel, exp in V1_PROTECTED.items():
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        report["protected"][rel] = {"ok": False, "reason": "missing"}
        continue
    actual = md5_file(p)
    report["protected"][rel] = {"ok": actual == exp, "expected": exp, "actual": actual}

# 2) old zips md5
for name, exp in OLD_ZIPS.items():
    p = os.path.join(PARENT, name)
    if not os.path.exists(p):
        report["old_zips"][name] = {"ok": False, "reason": "missing"}
        continue
    actual = md5_file(p)
    report["old_zips"][name] = {"ok": actual == exp, "expected": exp, "actual": actual,
                                "size": os.path.getsize(p)}

# 3) old v1 zips: extract member bytes and compare md5 with disk
for name in ["terrain-sprites-buildings-v1.zip", "terrain-sprites-fusion-v1.zip"]:
    zp = os.path.join(PARENT, name)
    with zipfile.ZipFile(zp) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = info.filename[len("terrain-sprites/"):]
            if not rel:
                continue
            disk = os.path.join(ROOT, rel)
            if not os.path.exists(disk):
                report["zip_vs_disk"].append({"zip": name, "rel": rel, "ok": False, "reason": "disk missing"})
                continue
            zb = z.read(info.filename)
            if md5_bytes(zb) != md5_file(disk):
                report["zip_vs_disk"].append({"zip": name, "rel": rel, "ok": False,
                                              "zip_md5": md5_bytes(zb), "disk_md5": md5_file(disk)})

# 4) mtime scan: any v1-named file touched after 2026-12-21 17:00 (v2 build window)
CUTOFF = 1766317200  # placeholder replaced below
import time
# 2026-12-21 17:00:00 +08 = ?
cutoff = time.mktime(time.strptime("2026-12-21 17:00:00", "%Y-%m-%d %H:%M:%S"))
V1_NAME_HINT = ("v1",)  # v1 files don't carry suffix; rely on explicit list + known v1 dirs
known_v1 = list(V1_PROTECTED.keys())
# also check remaining v1 tools/source/ply2d/verify old artifacts
extra_v1 = [
    "build/ply2d/index.json",
    "README_fusion.md", "README_buildings.md",
    "tools/demo_script.js", "tools/gen_terrain_atlas.py", "tools/build_demo_html.py",
    "tools/shot_buildings.py", "tools/shot_demo.py", "tools/shot_original.py",
    "tools/proto_mountain.py", "tools/proto_mountain2.py",
    "source/fusion-reactor-ring.html", "source/fusion-reactor-titan.html",
    "tactical_grid_original.html",
]
for rel in known_v1 + extra_v1:
    p = os.path.join(ROOT, rel)
    if os.path.exists(p):
        mt = os.path.getmtime(p)
        if mt > cutoff:
            report["mtime_flags"].append({"rel": rel, "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt))})

# ply2d v1 stacks
ply_dir = os.path.join(ROOT, "build/ply2d")
for f in sorted(os.listdir(ply_dir)):
    p = os.path.join(ply_dir, f)
    mt = os.path.getmtime(p)
    if mt > cutoff:
        report["mtime_flags"].append({"rel": "build/ply2d/" + f,
                                      "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt))})

# verify old files (v1 era) mtime
v1_verify = [
    "verify/final_verify_buildings_v1.py", "verify/final_verify_buildings_v1_results.json",
    "verify/final_verify_fusion_v1.py", "verify/final_verify_fusion_v1_results.json",
    "verify/cleanroom_buildings_v1.json", "verify/cleanroom_fusion_v1.json",
    "verify/offline_buildings_results_v1.json", "verify/offline_fusion_results_v1.json",
    "verify/functional_review_buildings_v1.md", "verify/functional_review_fusion_v1.md",
]
for rel in v1_verify:
    p = os.path.join(ROOT, rel)
    if os.path.exists(p):
        mt = os.path.getmtime(p)
        if mt > cutoff:
            report["mtime_flags"].append({"rel": rel, "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt))})

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence", "v1_immutable.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

bad_p = [k for k, v in report["protected"].items() if not v["ok"]]
bad_z = [k for k, v in report["old_zips"].items() if not v["ok"]]
bad_d = [x for x in report["zip_vs_disk"] if not x["ok"]]
print("protected mismatches:", bad_p)
print("old zip mismatches:", bad_z)
print("zip-vs-disk mismatches:", bad_d)
print("mtime flags:", report["mtime_flags"])
print("evidence:", out)
