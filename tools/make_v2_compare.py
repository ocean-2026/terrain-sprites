#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // SMOOTH v2 — v1 ↔ v2 对比图（README / 评审用）

输出 (shots/)：
  compare_fusion_v1_vs_v2_2x.png     环/泰坦 各 L0/L1/L3：v1 | v2（2× 最近邻放大，同一深色底板）
  compare_fusion_v1_vs_v2_1x.png     同上 1× 原始分辨率
  compare_buildings_v1_vs_v2.png     12 类 × [v1 intact | v2 intact | v1 damaged | v2 damaged | v1 red | v2 red] 对照表
  compare_building_zoom_v1_vs_v2.png 细节放大（炮塔 / 雷达 / 发电厂 / 指挥中心：v1 与 v2 各自 ×3 放大并排）
  compare_scene_v1.png / compare_scene_v2.png        同一 15×10 草地场景：v1（旧建筑 v1 + 聚变 v1）vs v2（建筑 v2 + 聚变 v2）
  compare_scene_v1_vs_v2.png                         上面两张上下并排（标注 v1 / v2）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw

import v2_scene as SC

BUILD = SC.BUILD
SHOTS = SC.SHOTS
ORDER_F = ["fusion_ring_intact", "fusion_ring_damaged_l1", "fusion_ring_damaged",
           "fusion_titan_intact", "fusion_titan_damaged_l1", "fusion_titan_damaged"]
B_TYPES = ["turret", "missile_turret", "radar", "power_plant", "barracks", "depot",
           "repair_bay", "extractor", "hq", "factory", "helipad", "refinery"]


def fusion_compare():
    _, v1 = SC.load_atlas("fusion_atlas.json", "fusion_atlas.png")
    _, v2 = SC.load_atlas("fusion_atlas_v2.json", "fusion_atlas_v2.png")
    for zoom, suf in ((1, "1x"), (2, "2x")):
        rows = []
        for sid in ORDER_F:
            a, b = v1[sid][0], v2[sid][0]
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
        if zoom != 1:
            cat = cat.resize((cat.width * zoom, cat.height * zoom), Image.NEAREST)
        p = os.path.join(SHOTS, f"compare_fusion_v1_vs_v2_{suf}.png")
        cat.save(p, optimize=True)
        print("wrote", p, cat.size)


def buildings_table():
    _, v1 = SC.load_atlas("building_atlas.json", "building_atlas.png")
    _, v2 = SC.load_atlas("building_atlas_v2.json", "building_atlas_v2.png")
    cols = [("intact", "intact"), ("intact", "intact_red"), ("damaged", "damaged")]
    cell_w, cell_h = 262, 322
    lab_w = 120
    W = lab_w + 6 * cell_w + 12
    H = 44 + 12 * cell_h + 10
    img = Image.new("RGBA", (W, H), (9, 19, 25, 255))
    d = ImageDraw.Draw(img)
    f = SC.label_font(14, True)
    fs = SC.label_font(11)
    d.text((10, 10), "v1 → v2 per-building (pairs: v1 | v2)", font=f, fill=(0, 229, 255))
    for i, t in enumerate(B_TYPES):
        y0 = 44 + i * cell_h
        d.text((8, y0 + cell_h // 2 - 8), t, font=fs, fill=(190, 210, 220))
    heads = ["intact (blue)", "intact (red)", "damaged"]
    for ci, hname in enumerate(heads):
        d.text((lab_w + ci * 2 * cell_w + 8, 26), hname, font=fs, fill=(255, 179, 71))
    for i, t in enumerate(B_TYPES):
        y0 = 44 + i * cell_h
        for ci, (s1, s2) in enumerate(cols):
            for k, (sp, sfx) in enumerate(((v1, s1), (v2, s2))):
                sid = f"{t}_{sfx}"
                if sid not in sp:
                    continue
                im, anc, e = sp[sid]
                x0 = lab_w + ci * 2 * cell_w + k * cell_w
                ox = x0 + (cell_w - im.width) // 2
                oy = y0 + (cell_h - im.height) // 2
                img.alpha_composite(im, (ox, oy))
                if k == 1:
                    d.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], outline=(0, 120, 140, 110))
    img = img.convert("RGB")
    p = os.path.join(SHOTS, "compare_buildings_v1_vs_v2.png")
    img.save(p, optimize=True)
    print("wrote", p, img.size)


def buildings_zoom():
    _, v1 = SC.load_atlas("building_atlas.json", "building_atlas.png")
    _, v2 = SC.load_atlas("building_atlas_v2.json", "building_atlas_v2.png")
    picks = ["turret_intact", "radar_intact", "power_plant_intact", "hq_damaged"]
    zoom = 3
    tiles = []
    for sid in picks:
        a, b = v1[sid][0], v2[sid][0]
        pair = Image.new("RGBA", (a.width + b.width + 20, max(a.height, b.height) + 8), (9, 19, 25, 255))
        pair.alpha_composite(a, (4, 4))
        pair.alpha_composite(b, (a.width + 16, 4))
        tiles.append(pair.resize((pair.width * zoom, pair.height * zoom), Image.NEAREST))
    W = sum(t.width for t in tiles) + 10 * (len(tiles) + 1)
    H = max(t.height for t in tiles) + 20
    out = Image.new("RGBA", (W, H), (9, 19, 25, 255))
    x = 10
    for t in tiles:
        out.alpha_composite(t, (x, 10))
        x += t.width + 10
    p = os.path.join(SHOTS, "compare_building_zoom_v1_vs_v2.png")
    out.convert("RGB").save(p, optimize=True)
    print("wrote", p, out.size)


def build_scene(v2=False):
    sc = SC.IsoScene(15, 10)
    if v2:
        bmar, bsp = SC.load_atlas("building_atlas_v2.json", "building_atlas_v2.png")
        fmar, fsp = SC.load_atlas("fusion_atlas_v2.json", "fusion_atlas_v2.png")
    else:
        bmar, bsp = SC.load_atlas("building_atlas.json", "building_atlas.png")
        fmar, fsp = SC.load_atlas("fusion_atlas.json", "fusion_atlas.png")
    bplace = [("power_plant_intact", 2, 1, 1), ("radar_intact", 1, 4, 2), ("factory_intact", 2, 7, 1),
              ("depot_intact", 1, 10, 2), ("hq_intact", 2, 1, 5), ("repair_bay_intact", 1, 4, 6),
              ("refinery_intact", 2, 10, 5), ("turret_intact", 1, 5, 4), ("barracks_intact", 1, 8, 3),
              ("helipad_intact", 2, 12, 2), ("extractor_intact", 1, 7, 3), ("missile_turret_intact", 1, 9, 2)]
    for sid, cols, c, r in bplace:
        # 2×2 类型名对应：helipad / hq / factory / refinery / power_plant 为 2×2，其余 1×1
        im, anc, e = bsp[sid]
        cols2 = e["size"][0]
        sc.place(im, anc, c, r, cols=cols2, rows=cols2)
    fplace = [("fusion_ring_intact", 6, 5), ("fusion_ring_damaged_l1", 8, 7), ("fusion_ring_damaged", 9, 4),
              ("fusion_titan_intact", 2, 3), ("fusion_titan_damaged_l2", 12, 8), ("fusion_ring_damaged_l2", 6, 8)]
    for sid, c, r in fplace:
        im, anc, _ = fsp[sid]
        cols2 = 2 if "titan" in sid else 1
        sc.place(im, anc, c, r, cols=cols2, rows=cols2)
    return sc.flush().convert("RGB")


def main():
    fusion_compare()
    buildings_table()
    buildings_zoom()
    s1 = build_scene(False)
    s2 = build_scene(True)
    p1, p2 = os.path.join(SHOTS, "compare_scene_v1.png"), os.path.join(SHOTS, "compare_scene_v2.png")
    s1.save(p1, optimize=True)
    s2.save(p2, optimize=True)
    # 上下并排 + 标签
    lab = 34
    out = Image.new("RGBA", (s1.width, s1.height + s2.height + lab * 2), (9, 19, 25, 255))
    d = ImageDraw.Draw(out)
    f = SC.label_font(16, True)
    d.text((14, 8), "v1  —  buildings v1 (hard-edge 1× pixel) + fusion v1 (voxel, noisy / over-white)", font=f, fill=(255, 138, 61))
    out.paste(s1, (0, lab))
    d.text((14, lab + s1.height + 8), "v2 SMOOTH  —  buildings v2 + fusion v2 (same pipeline: supersampled AA · clean bands · soft glow & shadow)", font=f, fill=(0, 229, 255))
    out.paste(s2, (0, lab * 2 + s1.height))
    p = os.path.join(SHOTS, "compare_scene_v1_vs_v2.png")
    out.convert("RGB").save(p, optimize=True)
    print("wrote", p1, s1.size, "|", p2, "|", p, out.size)


if __name__ == "__main__":
    main()