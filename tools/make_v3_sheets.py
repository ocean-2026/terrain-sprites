#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 build/building_atlas_v3.json 的条目直接裁图，合成「阵营色对照板」「调色板板」两张评审/说明图（shots/）：
  shots/v3_team_compare.png   17 类 × [占位色 intact | 蓝方 intact | 红方 intact | 占位色 受损 | 蓝方 受损 | 红方 受损]（聚变取 L3）
  shots/v3_palette_board.png  38 色统一调色板（中性 18 + cyan 7 + amber 5 + purple 5 + 占位 3）+ 蓝/红方三档
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
SHOTS = os.path.join(ROOT, "shots")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from v3_types import TYPE_ORDER, TMAP, FUSION_TYPES  # noqa: E402

atlas = Image.open(os.path.join(BUILD, "building_atlas_v3.png")).convert("RGBA")
meta = json.load(open(os.path.join(BUILD, "building_atlas_v3.json"), encoding="utf-8"))
by_id = {e["id"]: e for e in meta["sprites"]}
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
F = ImageFont.truetype(FONT, 15)
FB = ImageFont.truetype(FONT, 24)
FS = ImageFont.truetype(FONT, 12)
BG = (9, 17, 23, 255); PANEL = (14, 26, 34, 255); LINE = (26, 60, 72, 255)


def crop(e):
    x, y, w, h = e["atlasRect"]
    return atlas.crop((x, y, x + w, y + h))


def team_compare():
    cols = [("intact_placeholder", "占位色 · intact", (230, 234, 236)),
            ("intact", "蓝方 BLUE #2f8fd8", (47, 143, 216)),
            ("intact_red", "红方 RED #d84a3a", (216, 74, 58)),
            ("dmg_placeholder", "占位色 · 受损", (230, 234, 236)),
            ("dmg_blue", "蓝方 · 受损", (47, 143, 216)),
            ("dmg_red", "红方 · 受损", (216, 74, 58))]
    cell_w, cell_h, lab_w, head_h = 252, 372, 250, 86
    W = lab_w + cell_w * len(cols) + 10
    H = head_h + cell_h * len(TYPE_ORDER) + 14
    im = Image.new("RGBA", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((14, 10), "TACTICAL GRID v3.1 · 17 TYPES × TEAM-COLOR PLACEHOLDER (占位色 → 蓝/红方 仅替换三档占位像素)", font=FB, fill=(0, 229, 255))
    d.text((14, 48), "占位色：#e6eaec / #eef1f2 / #d0d6da（纯平涂） · 蓝/红方 = apply_faction 逐像素替换；同一类型三变体除占位像素外逐字节相同 · 每座 ≥2 处占位区", font=FS, fill=(150, 170, 178))
    for ci, (_, title, col) in enumerate(cols):
        x = lab_w + ci * cell_w
        d.rectangle([x + 4, 66, x + cell_w - 4, 82], fill=PANEL)
        d.text((x + 10, 67), title, font=F, fill=col)
    for ri, tid in enumerate(TYPE_ORDER):
        t = meta["types"][TYPE_ORDER.index(tid)]
        y = head_h + ri * cell_h
        d.rectangle([6, y + 4, W - 8, y + cell_h - 4], fill=PANEL, outline=LINE)
        d.text((16, y + 16), f"{tid}", font=F, fill=(0, 229, 255))
        d.text((16, y + 40), t["nameZh"], font=F, fill=(210, 220, 226))
        d.text((16, y + 64), f'{t["size"][0]}×{t["size"][1]} · {t["category"]} · {t["kind"]}', font=FS, fill=(139, 150, 158))
        if tid in FUSION_TYPES:
            d.text((16, y + 84), "4 档损坏：intact / l1 / l2 / damaged", font=FS, fill=(139, 150, 158))
            d.text((16, y + 102), "此处受损列 = L3「damaged」", font=FS, fill=(139, 150, 158))
        ph = by_id[f"{tid}_intact_placeholder"]
        d.text((16, y + 128), f'占位像素 {ph["teamPx"]} px · 区域 {ph["teamRegionCount"]} 处 · 主区 {ph["primaryRegions"]}', font=FS, fill=(232, 163, 58))
        for ci, (key, _, _) in enumerate(cols):
            if key == "dmg_placeholder":
                e = by_id[f"{tid}_damaged_placeholder"]
            elif key == "dmg_blue":
                e = by_id[f"{tid}_damaged"]
            elif key == "dmg_red":
                e = by_id[f"{tid}_damaged_red"]
            elif key == "intact_placeholder":
                e = by_id[f"{tid}_intact_placeholder"]
            elif key == "intact":
                e = by_id[f"{tid}_intact"]
            else:
                e = by_id[f"{tid}_intact_red"]
            sp = crop(e)
            W_, H_ = sp.size
            x = lab_w + ci * cell_w
            ax, ay = W_ // 2, e["anchor"][1]
            hw, hh = 64 * t["size"][0], 32 * t["size"][1]
            ox = x + (cell_w - W_) // 2 + 4; oy = y + 8 + (cell_h - 16 - H_) // 2
            d.polygon([(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay)], outline=(0, 110, 130, 255))
            im.alpha_composite(sp, (ox, oy))
    im.convert("RGB").save(os.path.join(SHOTS, "v3_team_compare.png"), optimize=True)
    print("wrote", os.path.join(SHOTS, "v3_team_compare.png"), im.size)


def palette_board():
    pal = meta["palette"]
    W, H = 1500, 560
    im = Image.new("RGBA", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((16, 12), "TACTICAL GRID v3.1 · 统一调色板（38 色 = 中性 18 + 青色 7 + 琥珀 5 + 紫 5 + 阵营占位 3）", font=FB, fill=(0, 229, 255))
    y = 70
    for group, key, note in (("中性 NEUTRALS（graphite / steel / alloy 各 6 级）", "neutrals", "结构金属仅三档中性色，不做大面积彩色"),
                             ("能量 CYAN（等离子 / 光束 / 灯带 ~#4fd8e8）", "energy", "发光统一青色"),
                             ("警示 AMBER（警示条 / 警示灯 ~#e8a33a）", "warning", "仅警示用"),
                             ("反物质 PURPLE（反物质 / 量子 ~#9a6bf0）", "antimatter", "仅小面积光效")):
        g = pal[key]
        d.text((16, y), group, font=F, fill=(210, 220, 226)); d.text((16, y + 22), note, font=FS, fill=(139, 150, 158))
        x = 16; yy = y + 46
        for name, arr in g.items():
            d.text((x, yy), str(name), font=FS, fill=(150, 170, 178)); x += 74
            for hx in arr:
                d.rectangle([x, yy - 2, x + 40, yy + 38], fill=tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)) + (255,), outline=(0, 0, 0, 255))
                d.text((x, yy + 42), hx, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 10), fill=(139, 150, 158))
                x += 46
            x += 14
        y += 112
    d.text((16, y), "阵营占位 TEAM（base #e6eaec / light #eef1f2 / dark #d0d6da）→ 蓝方 / 红方 三档", font=F, fill=(210, 220, 226))
    x = 16; yy = y + 40
    for lab, arr in (("占位", [pal["teamShades"]["base"], pal["teamShades"]["light"], pal["teamShades"]["dark"]]),
                     ("蓝方 BLUE", [pal["factions"]["blue"]["base"], pal["factions"]["blue"]["light"], pal["factions"]["blue"]["dark"]]),
                     ("红方 RED", [pal["factions"]["red"]["base"], pal["factions"]["red"]["light"], pal["factions"]["red"]["dark"]])):
        d.text((x, yy), lab, font=FS, fill=(150, 170, 178)); x += 86
        for hx in arr:
            d.rectangle([x, yy - 2, x + 64, yy + 46], fill=tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)) + (255,), outline=(0, 0, 0, 255))
            d.text((x, yy + 50), hx, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 11), fill=(139, 150, 158))
            x += 70
        x += 30
    im.convert("RGB").save(os.path.join(SHOTS, "v3_palette_board.png"), optimize=True)
    print("wrote", os.path.join(SHOTS, "v3_palette_board.png"), im.size)


if __name__ == "__main__":
    os.makedirs(SHOTS, exist_ok=True)
    team_compare()
    palette_board()