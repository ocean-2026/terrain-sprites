#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在解压副本（cleanroom）中重跑 v2 生成器，逐字节 md5 对比 zip 内已有产物与项目磁盘。"""
import os, json, hashlib, subprocess, sys

CLEAN = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review/cleanroom/terrain-sprites"
PROJ = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
WORK = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review"

PRODUCTS = [
    "build/fusion_atlas_v2.png", "build/fusion_atlas_v2.json",
    "build/fusion_atlas_v2_labeled.png", "build/fusion_preview_v2_1x.png",
    "build/fusion_preview_v2_2x.png", "build/building_atlas_v2.png",
    "build/building_atlas_v2.json", "build/building_atlas_v2_labeled.png",
    "build/building_preview_v2_1x.png", "build/building_preview_v2_2x.png",
    "tactical_grid_v2.html", "build/ply2d_v2/index.json",
]

def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()

snap = {}
for rel in PRODUCTS:
    cp = os.path.join(CLEAN, rel)
    snap[rel] = md5(cp) if os.path.exists(cp) else None

runs = []
for cmd in [
    [sys.executable, "tools/gen_fusion_atlas_v2.py"],
    [sys.executable, "tools/gen_building_atlas_v2.py"],
    [sys.executable, "tools/build_v2_html.py"],
]:
    p = subprocess.run(cmd, cwd=CLEAN, capture_output=True, text=True, timeout=300)
    runs.append({"cmd": " ".join(cmd), "rc": p.returncode,
                 "err_tail": p.stderr[-500:], "out_tail": p.stdout[-300:]})

after = {}
for rel in PRODUCTS:
    cp = os.path.join(CLEAN, rel)
    after[rel] = md5(cp) if os.path.exists(cp) else None

comparison = {}
for rel in PRODUCTS:
    proj = os.path.join(PROJ, rel)
    proj_md5 = md5(proj) if os.path.exists(proj) else None
    comparison[rel] = {
        "zip_snapshot": snap[rel],
        "reproduced": after[rel],
        "project_disk": proj_md5,
        "repro_matches_zip": snap[rel] == after[rel],
        "repro_matches_project": after[rel] == proj_md5,
    }

report = {"runs": runs, "comparison": comparison,
          "all_repro_match_zip": all(v["repro_matches_zip"] for v in comparison.values()),
          "all_repro_match_project": all(v["repro_matches_project"] for v in comparison.values())}
out = os.path.join(WORK, "evidence", "cleanroom_repro.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

for r in runs:
    print(r["cmd"], "rc=", r["rc"], r["err_tail"][-200:])
print("repro == zip snapshot:", report["all_repro_match_zip"])
print("repro == project disk:", report["all_repro_match_project"])
for rel, v in comparison.items():
    if not v["repro_matches_zip"] or not v["repro_matches_project"]:
        print("DIFF", rel, v)
print("evidence:", out)
