#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // BUILDINGS v2（SMOOTH）— 12 类建筑 × 36 精灵，套用与聚变 v2 完全同一套平滑管线

与 v1（tools/gen_building_atlas.py，只读 import、不改动）的关系：
  - 12 种造型 draw 函数 / 配色 / 状态（intact, damaged, intact_red）/ seed / top_alloc / tags / footprint / 锚点 完全沿用 v1；
  - 渲染改走 tools/smooth_v2.py：HiPainter（超采样 ss=4/6 → 预乘盒式下采样回 2×atlas）+ 平滑菱形渐变接触阴影
    + 径向渐变柔光（p.glow）+ 抗锯齿化的 1px 细节；与聚变 v2 共用同一 super-sample 倍数、同一下采样器、同一阴影公式。

运行：python3 tools/gen_building_atlas_v2.py [--level light|medium]
输出：build/building_atlas_v2.png / building_atlas_v2.json / building_atlas_v2_labeled.png
      build/building_preview_v2_1x.png / building_preview_v2_2x.png
"""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gen_building_atlas as GB
import smooth_v2 as S

ROOT = GB.ROOT
BUILD = GB.BUILD
ATLAS_PNG = os.path.join(BUILD, "building_atlas_v2.png")
ATLAS_JSON = os.path.join(BUILD, "building_atlas_v2.json")
LABELED_PNG = os.path.join(BUILD, "building_atlas_v2_labeled.png")
PREVIEW_1X = os.path.join(BUILD, "building_preview_v2_1x.png")
PREVIEW_2X = os.path.join(BUILD, "building_preview_v2_2x.png")

VERSION = "2.0.0"


def main():
    os.makedirs(BUILD, exist_ok=True)
    level = S.DEFAULT_LEVEL
    if "--level" in sys.argv:
        level = sys.argv[sys.argv.index("--level") + 1]
    assert level in S.LEVELS, level
    lv = S.LEVELS[level]

    # 1) 渲染全部精灵（与 v1 完全相同的确定性顺序 / id / seed）
    sprites = []
    for ti, spec in enumerate(GB.ALL_TYPES):
        name, name_zh, category, draw, top_alloc, tags = spec[1:]
        size = [2, 2] if "2x2" in tags else [1, 1]
        type_id = spec[0]
        for state, accent in (("intact", "blue"), ("damaged", "blue"), ("intact", "red")):
            suffix = "intact" if (state == "intact" and accent == "blue") else ("damaged" if state == "damaged" else "intact_red")
            sid = f"{type_id}_{suffix}"
            img, ay = S.render_building_sprite(type_id, spec, state, accent,
                                               seed=1000 + ti * 37 + (0 if state == "intact" else 11) + (0 if accent == "blue" else 5),
                                               level=level)
            W, H = img.size
            sprites.append({
                "id": sid, "type": type_id, "name": name, "nameZh": name_zh, "category": category,
                "size": size, "state": state, "accent": accent, "img": img, "anchorY": ay,
                "tags": tags + (["damaged"] if state == "damaged" else ["intact"]) + (["red-accent"] if accent == "red" else ["blue-accent"]) + ["smooth-v2"],
            })
    # 2) 货架排布（与 v1 同一 shelf_pack）
    items = [(s["id"], s["img"].size[0], s["img"].size[1]) for s in sprites]
    pos, AW, AH = GB.shelf_pack(items)
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for s in sprites:
        x, y = pos[s["id"]]
        atlas.paste(s["img"], (x, y))
    assert AW <= 8192 and AH <= 8192, (AW, AH)
    atlas.save(ATLAS_PNG, optimize=True)

    # 3) JSON 元数据（字段与 v1 完全同构）
    world_per_atlas_px = round(math.sqrt(2) / 128.0, 8)
    entries = []
    for s in sprites:
        W, H = s["img"].size
        x, y = pos[s["id"]]
        ax, ay = W // 2, s["anchorY"]
        arr = np.array(s["img"])
        ys, xs = np.where(arr[..., 3] > 0)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        top_px = int(ay - bbox[1])
        hw, hh = 64 * s["size"][0], 32 * s["size"][1]
        footprint = {"cols": s["size"][0], "rows": s["size"][1], "w": 2 * hw, "h": 2 * hh,
                     "top": [ax, ay - hh], "right": [ax + hw, ay], "bottom": [ax, ay + hh], "left": [ax - hw, ay],
                     "center": [ax, ay]}
        entries.append({
            "id": s["id"], "type": s["type"], "name": s["name"], "nameZh": s["nameZh"], "category": s["category"],
            "size": s["size"], "state": s["state"], "accent": s["accent"], "tags": s["tags"],
            "atlasRect": [x, y, W, H],
            "anchor": [ax, ay], "footprint": footprint,
            "topPx": top_px, "height": round(top_px / GB.SCALE, 1), "worldHeight": round(top_px * world_per_atlas_px, 4),
            "localBBox": bbox,
        })
    types_meta = []
    for spec in GB.ALL_TYPES:
        name, name_zh, category, draw, top_alloc, tags = spec[1:]
        size = [2, 2] if "2x2" in tags else [1, 1]
        type_id = spec[0]
        sub = [s for s in sprites if s["type"] == type_id]
        types_meta.append({
            "type": type_id, "name": name, "nameZh": name_zh, "category": category, "size": size, "tags": tags + ["smooth-v2"],
            "sprites": {("intact" if s["state"] == "intact" and s["accent"] == "blue" else ("damaged" if s["state"] == "damaged" else "intact_red")): s["id"] for s in sub},
        })
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // BUILDINGS v2 (SMOOTH)",
        "generator": "tools/gen_building_atlas_v2.py",
        "atlas": {"image": "building_atlas_v2.png", "width": AW, "height": AH, "scale": GB.SCALE,
                  "packing": "shelf", "padPx": GB.PAD, "spriteCount": len(entries),
                  "md5": hashlib.md5(open(ATLAS_PNG, "rb").read()).hexdigest()},
        "projection": {
            "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
            "logicalCell": [GB.LOGICAL_CELL_W, GB.LOGICAL_CELL_H], "atlasScale": GB.SCALE,
            "atlasCell": [GB.LOGICAL_CELL_W * GB.SCALE, GB.LOGICAL_CELL_H * GB.SCALE],
            "terrainAnchorLiftPx": 112 * GB.SCALE, "worldPerAtlasPx": world_per_atlas_px,
            "note": "与 terrain v6 / building v1 / fusion v2 完全同投影同契约；anchor / footprint / 落地公式与 v1 逐项一致。",
        },
        "shading": {
            "topLuma": 1.0, "wallSW": GB.WALL_SW_SHADE, "wallSE": GB.WALL_SE_SHADE, "contactShadow": True,
            "note": "配色与 v1 完全相同（军绿/灰、蓝方/红方 accent、损坏态焦黑破口+余烬+灰烟）；区别仅在渲染：%d× 超采样 + 预乘盒式下采样（1 atlas px 级 AA）、解析菱形渐变接触阴影（中心 α=%d，inner=%.2f，gamma=%.2f，替代 v1 三层同心硬边菱形）、p.glow 改径向渐变柔光。"
                    % (lv["ss"], lv["shadow"][0], lv["shadow"][1], lv["shadow"][2]),
        },
        "smooth": {
            "version": S.SMOOTH_VERSION, "level": level, "levels": S.LEVELS,
            "pipeline": "tools/smooth_v2.py",
            "steps": [
                "超采样 AA：HiPainter 保持逻辑 1× 坐标系，绘制代理统一 ×ss=%d，再预乘 alpha 盒式下采样 （%d×%d）回 atlas 2× 分辨率" % (lv["ss"], lv["ss"] // GB.SCALE, lv["ss"] // GB.SCALE),
                "平滑接触阴影：菱形 footprint 内的解析径向衰减（|dx|/hw + |dy|/hh 的 smoothstep 梯度）",
                "径向渐变柔光：灯/火炬/发光窗的 glow 由硬边圆改为 (1-d)^2 衰减柔光",
                "造型/配色/seed 与 v1 完全一致（只改渲染后端，不改任何 draw 函数）",
            ],
            "palette": "unchanged-from-v1",
        },
        "categories": sorted({s["category"] for s in entries}),
        "types": types_meta,
        "sprites": entries,
    }
    with open(ATLAS_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # 4) 标注图（与 v1 同版式，标题标 v2）
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
        font_b = font
    cols_n = 3
    cell_w = 460
    cell_h = max(max(s["img"].size[1] for s in sprites) + 64, 300)
    rows_n = (len(sprites) + cols_n - 1) // cols_n
    margin = 24
    LW = margin * 2 + cols_n * cell_w
    LH = 64 + rows_n * cell_h + margin
    lab = Image.new("RGBA", (LW, LH), (7, 15, 20, 255))
    ld = ImageDraw.Draw(lab)
    ld.text((margin, 16), "TACTICAL GRID // BUILDINGS v2 (SMOOTH · %s) — ATLAS LABELED · atlas 2× (hi-res %d× supersample → box downsample)" % (level, lv["ss"]),
            font=font_b, fill=GB.C("#00e5ff"))
    for i, s in enumerate(sprites):
        cx = margin + (i % cols_n) * cell_w
        cy = 64 + (i // cols_n) * cell_h
        W, H = s["img"].size
        ax, ay = W // 2, s["anchorY"]
        hw, hh = 64 * s["size"][0], 32 * s["size"][1]
        ld.rectangle([cx + 4, cy + 4, cx + cell_w - 8, cy + cell_h - 28], fill=(12, 24, 31, 255), outline=(24, 60, 72, 255))
        ox = cx + (cell_w - 8 - W) // 2
        oy = cy + 8 + (cell_h - 36 - H) // 2
        ld.polygon([(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay)], outline=(0, 120, 140, 255))
        lab.alpha_composite(s["img"], (ox, oy))
        e = entries[i]
        col = GB.C("#00e5ff") if s["state"] == "intact" else GB.C("#ffb347")
        ld.text((cx + 8, cy + cell_h - 52), f'{e["id"]}  {e["size"][0]}×{e["size"][1]}  {e["state"]}', font=font, fill=col)
        ld.text((cx + 8, cy + cell_h - 34), f'top {e["topPx"]}px  anchor ({e["anchor"][0]},{e["anchor"][1]})  {W}×{H}  {e["name"]}', font=font, fill=(150, 170, 178, 255))
    lab.convert("RGB").save(LABELED_PNG, optimize=True)

    # 5) 1× / 2× 预览
    def on_bg(img, bg=(9, 19, 25, 255)):
        b = Image.new("RGBA", img.size, bg)
        b.alpha_composite(img)
        return b.convert("RGB")

    on_bg(atlas).save(PREVIEW_1X, optimize=True)
    on_bg(atlas.resize((AW * 2, AH * 2), Image.NEAREST)).save(PREVIEW_2X, optimize=True)

    print(f"wrote {ATLAS_PNG} {AW}x{AH} ({os.path.getsize(ATLAS_PNG)} B) sprites={len(entries)}")
    print(f"wrote {ATLAS_JSON} ({os.path.getsize(ATLAS_JSON)} B) md5={meta['atlas']['md5']}")
    print(f"wrote {LABELED_PNG} {LW}x{LH}; {PREVIEW_1X} {AW}x{AH}; {PREVIEW_2X} {AW*2}x{AH*2}")
    for e in entries:
        print(f'  {e["id"]:28s} size={e["size"]} state={e["state"]:7s} accent={e["accent"]:4s} rect={e["atlasRect"]} anchor={e["anchor"]} topPx={e["topPx"]}')


if __name__ == "__main__":
    main()