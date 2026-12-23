#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // SMOOTH v2 — 平滑强度候选样张（A / B 盲评用）

输出：
  build/smooth_v2/candidates/candidate_A_1x.png / _2x.png     （A 档：环/泰坦 × intact/L1/L2/L3，深色底板）
  build/smooth_v2/candidates/candidate_B_1x.png / _2x.png     （B 档）
  build/smooth_v2/candidates/candidate_A_vs_B_2x.png          （逐精灵 A|B 并排）
  shots/smooth_candidate_A_scene.png / _2x.png                （A 档上草地 + 与 v1 建筑同屏）
  shots/smooth_candidate_B_scene.png / _2x.png                （B 档同场景）
  build/smooth_v2/candidates/levels.json                      （A/B 对应档位与参数，评审时不必查看）
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

import gen_fusion_atlas as GF
import smooth_v2 as S
import v2_scene as SC

ROOT = SC.ROOT
BUILD = SC.BUILD
SHOTS = SC.SHOTS
CAND = os.path.join(BUILD, "smooth_v2", "candidates")

BLIND = {"A": "light", "B": "medium"}   # 盲评映射（仅记录在 levels.json）


def render_fusion_set(level):
    out = {}
    for kind in ("ring", "titan"):
        m = GF.make_model(kind, 0)
        GF.finalize_geometry(m)
        S.fill_base_floor(m)
        S.clean_model_inplace(m, rib_thr=S.LEVELS[level]["rib_thr"])
        for state in ("intact", "damaged_l1", "damaged_l2", "damaged"):
            dmg = m["state_dmg"][state]
            img = S.render_fusion_state_v2(m, dmg, 0, level)
            ax, ay = m["ax"], m["ay"]
            out[f'fusion_{m["sheet"]}_{state}'] = (img, (ax, ay))
    return out


def build_scene(fusion_sprites):
    sc = SC.IsoScene(15, 10)
    bmeta, bsp = SC.load_atlas("building_atlas.json", "building_atlas.png")
    bplace = [
        ("power_plant_intact", 2, 1, 1), ("radar_intact", 1, 4, 2), ("factory_intact", 2, 7, 1),
        ("depot_intact", 1, 10, 2), ("hq_intact", 2, 1, 5), ("repair_bay_intact", 1, 4, 6),
        ("refinery_intact", 2, 10, 5), ("turret_intact", 1, 5, 4),
    ]
    for sid, cols, c, r in bplace:
        img, anc, e = bsp[sid]
        sc.place(img, anc, c, r, cols=cols, rows=cols)
    fplace = [
        ("fusion_fusion_ring_intact", 1, 6, 5), ("fusion_fusion_ring_damaged_l1", 1, 8, 6),
        ("fusion_fusion_ring_damaged", 1, 9, 4), ("fusion_fusion_titan_intact", 2, 2, 3),
        ("fusion_fusion_titan_damaged_l2", 2, 12, 8), ("fusion_fusion_ring_damaged_l2", 1, 6, 8),
    ]
    for sid, cols, c, r in fplace:
        img, anc = fusion_sprites[sid]
        sc.place(img, anc, c, r, cols=cols, rows=cols)
    return sc.flush()


def main():
    os.makedirs(CAND, exist_ok=True)
    os.makedirs(SHOTS, exist_ok=True)
    order = ["fusion_fusion_ring_intact", "fusion_fusion_ring_damaged_l1", "fusion_fusion_ring_damaged_l2", "fusion_fusion_ring_damaged",
             "fusion_fusion_titan_intact", "fusion_fusion_titan_damaged_l1", "fusion_fusion_titan_damaged_l2", "fusion_fusion_titan_damaged"]
    sets = {}
    for lab, lvl in BLIND.items():
        sp = render_fusion_set(lvl)
        sets[lab] = sp
        imgs = [sp[k][0] for k in order]
        sheet = SC.shelf(imgs, max_w=1040, pad=4)
        sheet.save(os.path.join(CAND, f"candidate_{lab}_1x.png"), optimize=True)
        sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(os.path.join(CAND, f"candidate_{lab}_2x.png"), optimize=True)
        scene = build_scene(sp)
        scene.convert("RGB").save(os.path.join(SHOTS, f"smooth_candidate_{lab}_scene.png"), optimize=True)
        scene.resize((scene.width * 2, scene.height * 2), Image.NEAREST).convert("RGB").save(
            os.path.join(SHOTS, f"smooth_candidate_{lab}_scene_2x.png"), optimize=True)
        print(f"candidate {lab} ({lvl}): sheet {sheet.size}, scene {scene.size}")

    # 逐精灵 A|B 并排（2×）
    rows = []
    for k in order:
        a = sets["A"][k][0]
        b = sets["B"][k][0]
        pair = Image.new("RGBA", (a.width + b.width + 24, max(a.height, b.height) + 8), (9, 19, 25, 255))
        pair.alpha_composite(a, (4, 4))
        pair.alpha_composite(b, (a.width + 20, 4))
        rows.append(pair)
    W = max(r.width for r in rows)
    H = sum(r.height for r in rows) + 8 * len(rows) + 8
    cat = Image.new("RGBA", (W, H), (9, 19, 25, 255))
    y = 8
    for r in rows:
        cat.alpha_composite(r, (0, y))
        y += r.height + 8
    cat = cat.convert("RGB")
    cat.save(os.path.join(CAND, "candidate_A_vs_B_1x.png"), optimize=True)
    cat.resize((cat.width * 2, cat.height * 2), Image.NEAREST).save(os.path.join(CAND, "candidate_A_vs_B_2x.png"), optimize=True)

    with open(os.path.join(CAND, "levels.json"), "w", encoding="utf-8") as f:
        json.dump({"blind": BLIND, "levels": S.LEVELS, "note": "A=light, B=medium（盲评时请勿查看本文件）"},
                  f, ensure_ascii=False, indent=1)
    print("wrote candidates →", CAND)


if __name__ == "__main__":
    main()