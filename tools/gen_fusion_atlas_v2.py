#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // FUSION v2（SMOOTH）— 聚变电站体素模型 → 图集精灵（稍微平滑版）

与 v1（tools/gen_fusion_atlas.py，只读复用、不改动）的关系：
  - 体素集合 / 损坏变形 deform / 火焰位置 / 尺寸求解 / 锚点 / footprint / atlas 排布 完全沿用 v1（同一套模型与几何）；
  - 仅渲染层走 tools/smooth_v2.py 的平滑管线（level = 盲评定档，默认 smooth_v2.DEFAULT_LEVEL）：
      1) 干净配色：基座镂空格栅补齐 + 金属面按区域/高度分色带（去棋盘抖动、杂色、碎点冰纹）；
      2) 超采样 AA（ss=4/6 倍 → 预乘盒式下采样回 atlas 分辨率）；
      3) 解析径向衰减椭圆阴影；4) 发光体素 / 能量流 / 火光改为连续渐变光晕（screen 叠加）；
      5) 金属调色板压暗一档（PAL2），三面明暗略收。

运行：python3 tools/gen_fusion_atlas_v2.py [--level light|medium]
输出：build/fusion_atlas_v2.png / fusion_atlas_v2.json / fusion_atlas_v2_labeled.png
      build/fusion_preview_v2_1x.png / fusion_preview_v2_2x.png
      build/ply2d_v2/（可选：8 条切片条 + stack.json + index.json）
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gen_fusion_atlas as GF
import smooth_v2 as S

ROOT = GF.ROOT
BUILD = GF.BUILD
ATLAS_PNG = os.path.join(BUILD, "fusion_atlas_v2.png")
ATLAS_JSON = os.path.join(BUILD, "fusion_atlas_v2.json")
LABELED_PNG = os.path.join(BUILD, "fusion_atlas_v2_labeled.png")
PREVIEW_1X = os.path.join(BUILD, "fusion_preview_v2_1x.png")
PREVIEW_2X = os.path.join(BUILD, "fusion_preview_v2_2x.png")
PLY_DIR = os.path.join(BUILD, "ply2d_v2")

VERSION = "2.0.0"


def _draw_voxel_faces(d, px, py, col, HW, HH, ZH, face):
    top = py - ZH
    cT, cL, cR = face[col]
    d.polygon([(px, top - HH), (px + HW, top), (px, top + HH), (px - HW, top)], fill=cT, outline=cT)
    d.polygon([(px - HW, top), (px, top + HH), (px, top + HH + ZH), (px - HW, top + ZH)], fill=cL, outline=cL)
    d.polygon([(px, top + HH), (px + HW, top), (px + HW, top + ZH), (px, top + HH + ZH)], fill=cR, outline=cR)


def export_ply2d(models, cam_dir, level):
    """v2 切片条（ply2d 兼容）：干净配色 + v2 三面明暗；结构与 v1 export_ply2d 一致，写入 build/ply2d_v2/。"""
    os.makedirs(PLY_DIR, exist_ok=True)
    face = S.face_table(level)
    entries = []
    for m in models:
        W = m["W"]
        ax = m["ax"]
        HW, HH, ZH = m["HW"], m["HH"], m["ZH"]
        G, CX, CY = m["GRID"], m["CX"], m["CY"]
        rx0, ry0 = GF.rot_xy(CX, CY, cam_dir, G)
        for state in ("intact", "damaged_l1", "damaged_l2", "damaged"):
            dmg = m["state_dmg"][state]
            alive, alarm = GF.make_state(m, dmg, cam_dir)
            zs = sorted({v.wz for v in alive})
            slices = []
            for z in zs:
                layer = [v for v in alive if v.wz == z]
                proj = []
                for v in layer:
                    rx, ry = GF.rot_xy(v.wx, v.wy, cam_dir, G)
                    px = ((rx - ry) - (rx0 - ry0)) * HW
                    py = ((rx + ry) - (rx0 + ry0)) * HH
                    proj.append(((rx + ry) * 100, v.di, px, py, "alarmOn" if (id(v) in alarm and dmg > 0) else v.colorNow))
                proj.sort(key=lambda t: (t[0], t[1]))
                ys = [p[3] for p in proj]
                top = min(ys) - 2 * ZH - 4
                bot = max(ys) + ZH + 4
                sh = int(np.ceil(bot - top))
                slice_img = Image.new("RGBA", (W, sh), (0, 0, 0, 0))
                sd = ImageDraw.Draw(slice_img)
                for (_, _, px, py, col) in proj:
                    _draw_voxel_faces(sd, px + ax, py - top, col, HW, HH, ZH, face)
                slices.append((int(round(top)), sh, slice_img))
            strip_h = sum(s[1] for s in slices)
            strip = Image.new("RGBA", (W, strip_h), (0, 0, 0, 0))
            y = 0
            frames = []
            for (top, sh, simg) in slices:
                strip.alpha_composite(simg, (0, y))
                frames.append({"y": y, "h": sh, "topOffset": top})
                y += sh
            fpng = os.path.join(PLY_DIR, f'{m["sheet"]}_{state}.stack.png')
            fjson = os.path.join(PLY_DIR, f'{m["sheet"]}_{state}.stack.json')
            strip.save(fpng, optimize=True)
            meta = {
                "format": "tactical-grid-ply2d-stack/2.0",
                "note": "fusion v2 切片条（干净配色 + v2 三面明暗；不含超采样 AA / 光晕 / 阴影——切片只含体素本体）。坐标单位 = fusion_atlas_v2.png 的 atlas px。",
                "type": m["sheet"], "state": state, "damageLevel": dmg, "camDir": cam_dir, "smoothLevel": level,
                "image": os.path.basename(fpng), "sheetWidth": W, "sheetHeight": strip_h,
                "frameWidth": W, "order": "bottom-to-top", "zLevels": [int(z) for z in zs],
                "voxel": {"HW": HW, "HH": HH, "ZH": ZH}, "anchorX": ax,
                "frames": frames,
            }
            with open(fjson, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=1)
            entries.append({"file": os.path.relpath(fpng, ROOT).replace(os.sep, "/"), "json": os.path.relpath(fjson, ROOT).replace(os.sep, "/"),
                            "image": os.path.basename(fpng), "frames": len(slices), "w": W, "h": strip_h})
    with open(os.path.join(PLY_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"format": "tactical-grid-ply2d-stack/2.0", "generator": "tools/gen_fusion_atlas_v2.py",
                   "smoothLevel": level, "stacks": entries}, f, ensure_ascii=False, indent=1)
    print(f"wrote ply2d_v2 stacks: {len(entries)} → {PLY_DIR}")


def annotate(sprites, entries, models, cam_dir, level, AW, AH):
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
        font_b = font

    cols_n = 2
    cell_w = 460
    PANEL_PAD = 4
    SPR_PAD_TOP = 10
    TEXT_BAND = 64
    cell_h = max(max(s["img"].size[1] for s in sprites) + SPR_PAD_TOP + TEXT_BAND + 2 * PANEL_PAD + 6, 300)
    rows_n = (len(sprites) + cols_n - 1) // cols_n
    margin = 24
    LW = margin * 2 + cols_n * cell_w
    LH = 64 + rows_n * cell_h + margin
    lab = Image.new("RGBA", (LW, LH), (7, 15, 20, 255))
    ld = ImageDraw.Draw(lab)
    ld.text((margin, 16), "TACTICAL GRID // FUSION v2 (SMOOTH · %s) — ATLAS LABELED · camDir ISO-%d" % (level, cam_dir),
            font=font_b, fill=(0, 229, 255))
    for i, s in enumerate(sprites):
        cx = margin + (i % cols_n) * cell_w
        cy = 64 + (i // cols_n) * cell_h
        W, H = s["img"].size
        e = entries[i]
        m = s["model"]
        ax, ay = e["anchor"]
        hw, hh = 64 * m["cols"], 32 * m["rows"]
        box_l, box_t = cx + PANEL_PAD, cy + PANEL_PAD
        box_r, box_b = cx + cell_w - PANEL_PAD - 1, cy + cell_h - PANEL_PAD - 1
        ld.rectangle([box_l, box_t, box_r, box_b], fill=(12, 24, 31, 255), outline=(24, 60, 72, 255))
        area_t = box_t + SPR_PAD_TOP
        area_b = box_b - TEXT_BAND
        ox = cx + (cell_w - W) // 2
        oy = area_t + max(0, (area_b - area_t - H) // 2)
        lab.alpha_composite(s["img"], (ox, oy))
        ref = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ref)
        pts = [(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay), (ox + ax, oy + ay - hh)]
        rd.line(pts, fill=(0, 229, 255, 150), width=1)
        rd.rectangle([ox + ax - 1, oy + ay - 1, ox + ax + 1, oy + ay + 1], fill=(255, 179, 71, 210))
        lab.alpha_composite(ref)
        col = (0, 229, 255) if s["state"] == "intact" else (255, 179, 71)
        t1 = f'{e["id"]}  {e["size"][0]}×{e["size"][1]}  {e["state"]}  (L{s["dmg"]})'
        t2 = f'top {e["topPx"]}px  anchor ({ax},{ay})  {W}×{H}  {e["name"]}'
        maxw = cell_w - 2 * PANEL_PAD - 16
        f1, f2 = font, font
        for sz in range(13, 9, -1):
            try:
                ff = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", sz)
            except Exception:
                break
            if ld.textlength(t1, font=ff) <= maxw:
                f1 = ff
            if ld.textlength(t2, font=ff) <= maxw:
                f2 = ff
            if ld.textlength(t1, font=f1) <= maxw and ld.textlength(t2, font=f2) <= maxw:
                break
        ld.text((cx + PANEL_PAD + 8, box_b - TEXT_BAND + 10), t1, font=f1, fill=col)
        ld.text((cx + PANEL_PAD + 8, box_b - TEXT_BAND + 30), t2, font=f2, fill=(150, 170, 178, 255))
    lab.convert("RGB").save(LABELED_PNG, optimize=True)
    return LW, LH


def main():
    os.makedirs(BUILD, exist_ok=True)
    level = S.DEFAULT_LEVEL
    if "--level" in sys.argv:
        level = sys.argv[sys.argv.index("--level") + 1]
    assert level in S.LEVELS, level
    lv = S.LEVELS[level]
    cam_dir = 0
    if "--cam" in sys.argv:
        cam_dir = int(sys.argv[sys.argv.index("--cam") + 1])

    models = [GF.make_model("ring", cam_dir), GF.make_model("titan", cam_dir)]
    for m in models:
        GF.finalize_geometry(m)
        added = S.fill_base_floor(m)
        S.clean_model_inplace(m, rib_thr=lv["rib_thr"])
        print(f'clean model {m["kind"]}: vox={len(m["vox"])} (floor filled +{added}) HW={m["HW"]:.3f} W={m["W"]} H={m["H"]} anchor=({m["ax"]},{m["ay"]})')

    sprites = []
    for m in models:
        for state in ("intact", "damaged_l1", "damaged_l2", "damaged"):
            dmg = m["state_dmg"][state]
            img = S.render_fusion_state_v2(m, dmg, cam_dir, level)
            sprites.append({"id": f'{m["sheet"]}_{state}', "type": m["sheet"], "model": m, "state": state, "dmg": dmg, "img": img})

    # 1) 图集
    items = [(s["id"], s["img"].size[0], s["img"].size[1]) for s in sprites]
    pos, AW, AH = GF.shelf_pack(items)
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for s in sprites:
        s["pos"] = pos[s["id"]]
        atlas.paste(s["img"], s["pos"])
    assert AW <= 8192 and AH <= 8192, (AW, AH)
    atlas.save(ATLAS_PNG, optimize=True)

    # 2) JSON（与 v1 同契约，version 升 2.0.0，附 smooth 参数块）
    world_per_atlas_px = round(2 ** 0.5 / 128.0, 8)
    entries = []
    for s in sprites:
        m = s["model"]
        W, H = s["img"].size
        x, y = s["pos"]
        ax, ay = m["ax"], m["ay"]
        bbox_px = s["img"].split()[3].point(lambda a: 255 if a > 0 else 0).getbbox()
        bbox = list(bbox_px) if bbox_px else [0, 0, 0, 0]
        top_px = int(ay - bbox[1])
        hw, hh = 64 * m["cols"], 32 * m["rows"]
        footprint = {"cols": m["cols"], "rows": m["rows"], "w": 2 * hw, "h": 2 * hh,
                     "top": [ax, ay - hh], "right": [ax + hw, ay], "bottom": [ax, ay + hh], "left": [ax - hw, ay],
                     "center": [ax, ay]}
        tags = m["tags"] + [s["state"] if s["state"] == "intact" else "damaged", "blue-accent",
                            "L%d" % s["dmg"], "camDir-%d" % cam_dir, "smooth-v2"]
        entries.append({
            "id": s["id"], "type": s["type"], "name": m["name"], "nameZh": m["nameZh"], "category": "power",
            "size": [m["cols"], m["rows"]], "state": s["state"], "accent": "blue", "tags": tags,
            "damageLevel": s["dmg"],
            "atlasRect": [x, y, W, H],
            "anchor": [ax, ay], "footprint": footprint,
            "topPx": top_px, "height": round(top_px / GF.SCALE, 1),
            "worldHeight": round(top_px * world_per_atlas_px, 4),
            "localBBox": bbox,
        })
    types_meta = []
    for m in models:
        sub = [e for e in entries if e["type"] == m["sheet"]]
        types_meta.append({
            "type": m["sheet"], "name": m["name"], "nameZh": m["nameZh"], "category": "power",
            "size": [m["cols"], m["rows"]], "tags": m["tags"] + ["smooth-v2"],
            "sprites": {e["state"]: e["id"] for e in sub},
            "damageLevels": {"intact": 0, "damaged_l1": 1, "damaged_l2": 2, "damaged": 3},
            "source": {"file": m["src_file"], "title": m["src_title"], "grid": m["GRID"], "voxel": m["HW_src"]},
        })
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // FUSION v2 (SMOOTH)",
        "generator": "tools/gen_fusion_atlas_v2.py",
        "atlas": {"image": "fusion_atlas_v2.png", "width": AW, "height": AH, "scale": GF.SCALE,
                  "packing": "shelf", "padPx": GF.PAD, "spriteCount": len(entries),
                  "md5": hashlib.md5(open(ATLAS_PNG, "rb").read()).hexdigest()},
        "projection": {
            "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
            "logicalCell": [GF.LOGICAL_CELL_W, GF.LOGICAL_CELL_H], "atlasScale": GF.SCALE,
            "atlasCell": [GF.LOGICAL_CELL_W * GF.SCALE, GF.LOGICAL_CELL_H * GF.SCALE],
            "terrainAnchorLiftPx": 112 * GF.SCALE, "worldPerAtlasPx": world_per_atlas_px,
            "voxelScale": {"ring": {"HW": models[0]["HW"], "HH": models[0]["HH"], "ZH": models[0]["ZH"], "camDir": cam_dir},
                           "titan": {"HW": models[1]["HW"], "HH": models[1]["HH"], "ZH": models[1]["ZH"], "camDir": cam_dir}},
            "note": "与 fusion v1 / building_atlas 1.0.0 完全同契约：anchor = 底菱形中心（1×1=地形格中心；2×2=四格公共节点）；几何/锚点/尺寸与 v1 逐像素一致（仅渲染层平滑）。",
        },
        "shading": {
            "topLuma": lv["face"][0], "wallSW": lv["face"][1], "wallSE": lv["face"][2], "contactShadow": True,
            "note": "v2：三面明暗（顶/SW/SE）由 v1 的 1.13/0.84/0.60 收窄为 %.2f/%.2f/%.2f；接触阴影为解析径向衰减椭圆（smoothstep，中心 α=%d，inner=%.2f，gamma=%.2f，外缘仍严格落在 footprint 内）；冰蓝发光 = 连续渐变光晕（screen 叠加径向 (1-d)^2 衰减），不再画 2×2 硬亮点。"
                    % (lv["face"][0], lv["face"][1], lv["face"][2], lv["shadow"][0], lv["shadow"][1], lv["shadow"][2]),
        },
        "smooth": {
            "version": S.SMOOTH_VERSION, "level": level, "levels": S.LEVELS,
            "pipeline": "tools/smooth_v2.py",
            "steps": [
                "去抖动/去噪：基座 (x+y)%2 镂空格栅补齐为实体地板；金属面按 z 高度色带重新配色（steelD→steel→silverD→silver→silverL），去除 (x+y)%2 棋盘、x%5 iceD 杂色、abs(sin(a*6))>0.98 碎点冰纹与 d 边缘暗带；冰纹改为连续冰蓝竖肋（z3..6：iceD→ice→ice→iceB）；核心柱 z 色带 iceD→ice→iceB→core",
                "柔化边缘：几何按 ss=%d 倍超采样光栅化，再以预乘 alpha 的精确盒式下采样（%d×%d）缩回 atlas 分辨率 → 斜边 1 atlas px 级半透明 AA，整数对齐细节保持清晰" % (lv["ss"], lv["ss"], lv["ss"]),
                "连续阴影/光晕：解析径向衰减椭圆接触阴影；发光体素顶面 / 环顶能量流 / 火光 → 径向渐变光晕（screen 叠加）",
                "明度校准：PAL2 金属调色板比 v1 压暗一档（silver #a7b9cc / silverL #c4d3e2 / silverD #7f95ab / steel #465c6e / steelD #2c3c4a），不再过白",
            ],
            "palette": S.PAL2,
        },
        "augment": {
            "l1Readability": "同 fusion v1（环 L1 前右段窄缺口 + 焦黑下沿壁板；泰坦 L1 左塔轻倾 0.13 rad、右塔轻微削顶）。",
            "staticFx": "确定性静态火焰（同 v1 位置与 f0..f5 配色）+ 连续渐变光晕（v2）。",
        },
        "categories": ["power"],
        "types": types_meta,
        "sprites": entries,
    }
    with open(ATLAS_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # 3) 标注图 / 预览
    LW, LH = annotate(sprites, entries, models, cam_dir, level, AW, AH)

    def on_bg(img, bg=(9, 19, 25, 255)):
        b = Image.new("RGBA", img.size, bg)
        b.alpha_composite(img)
        return b.convert("RGB")

    on_bg(atlas).save(PREVIEW_1X, optimize=True)
    on_bg(atlas.resize((AW * 2, AH * 2), Image.NEAREST)).save(PREVIEW_2X, optimize=True)

    export_ply2d(models, cam_dir, level)

    print(f"wrote {ATLAS_PNG} {AW}x{AH} ({os.path.getsize(ATLAS_PNG)} B) sprites={len(entries)}")
    print(f"wrote {ATLAS_JSON} ({os.path.getsize(ATLAS_JSON)} B) md5={meta['atlas']['md5']}")
    print(f"wrote {LABELED_PNG} {LW}x{LH}; {PREVIEW_1X} {AW}x{AH}; {PREVIEW_2X} {AW*2}x{AH*2}")
    for e in entries:
        print(f'  {e["id"]:26s} state={e["state"]:11s} rect={e["atlasRect"]} anchor={e["anchor"]} topPx={e["topPx"]}')


if __name__ == "__main__":
    main()