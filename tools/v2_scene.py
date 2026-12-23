#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // SMOOTH v2 — 合成场景小工具（样张 / 对比图用：terrain v6 草地 + 建筑/聚变精灵按锚点落位）"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
SHOTS = os.path.join(ROOT, "shots")


def load_terrain():
    meta = json.load(open(os.path.join(BUILD, "terrain_atlas.json"), encoding="utf-8"))
    img = Image.open(os.path.join(BUILD, "terrain_atlas.png")).convert("RGBA")
    return meta, img


def grass_tile(meta, img, k, v):
    name = f"grass_f{k}" + (f"_v{v}" if v else "")
    for s in meta["sprites"]:
        if s["name"] == name and s.get("style", 0) == 0:
            return img.crop((s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]))
    raise KeyError(name)


class IsoScene:
    """iso 2:1 草地底 + 按锚点放置精灵。anchor(c,r) = (ox + (c-r)*64, oy + (c+r)*32)。"""

    def __init__(self, cols, rows, pad=24, tile_band=(192, 288)):
        self.cols, self.rows = cols, rows
        self.top_off = 256 - tile_band[0]       # 裁剪带内 anchor 的 y（band 192..288 → 64）
        self.ox = 64 * (rows - 1) + pad
        self.oy = pad + self.top_off
        self.W = 64 * (cols + rows - 1) + 2 * pad
        self.H = self.oy + 32 * (cols + rows - 1) + pad
        self.img = Image.new("RGBA", (self.W, self.H), (13, 26, 20, 255))
        self.pad = pad
        self.tile_band = tile_band
        self._tmeta, self._timg = load_terrain()
        self._tiles = {}
        for c in range(cols):
            for r in range(rows):
                k = (c * 3 + r * 5 + 1) % 4
                v = (c * 7 + r * 11 + c * r) % 4
                key = (k, v)
                if key not in self._tiles:
                    t = grass_tile(self._tmeta, self._timg, k, v).crop((0, tile_band[0], 128, tile_band[1]))
                    self._tiles[key] = t
                ax, ay = self.anchor(c, r)
                self.img.alpha_composite(self._tiles[key], (int(ax - 64), int(ay - self.top_off)))
        self._placed = []

    def anchor(self, c, r):
        return self.ox + (c - r) * 64, self.oy + (c + r) * 32

    def place(self, sprite, anchor_xy, c, r, cols=1, rows=1, order=None):
        """按 footprint 左上角 (c,r) 与尺寸落位；sprite 的 anchor 对齐到 footprint 中心。"""
        ax, ay = self.anchor(c, r)
        ax += 0
        ay += 32 * 2 * (cols - 1)   # 2×2：中心 = 四格公共节点（向下 64px）
        depth = c + r + cols + (order or 0)
        self._placed.append((depth, sprite, ax, ay, anchor_xy))

    def flush(self):
        self._placed.sort(key=lambda t: t[0])
        for (_, sprite, ax, ay, anchor_xy) in self._placed:
            self.img.alpha_composite(sprite, (int(round(ax - anchor_xy[0])), int(round(ay - anchor_xy[1]))))
        self._placed = []
        return self.img


def load_atlas(json_name, png_name):
    meta = json.load(open(os.path.join(BUILD, json_name), encoding="utf-8"))
    img = Image.open(os.path.join(BUILD, png_name)).convert("RGBA")
    sprites = {}
    for e in meta["sprites"]:
        r = e["atlasRect"]
        sprites[e["id"]] = (img.crop((r[0], r[1], r[0] + r[2], r[1] + r[3])), tuple(e["anchor"]), e)
    return meta, sprites


def on_bg(img, bg=(9, 19, 25, 255)):
    b = Image.new("RGBA", img.size, bg)
    b.alpha_composite(img)
    return b.convert("RGB")


def label_font(size=14, bold=False):
    try:
        fn = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
        return ImageFont.truetype(fn, size)
    except Exception:
        return ImageFont.load_default()


def shelf(sprites, max_w=1040, pad=6, bg=(9, 19, 25, 255)):
    """把 [(img)] 按货架排到深色底板上（原尺寸），返回 RGB 图。"""
    x = y = pad
    row_h = 0
    pos = []
    for im in sprites:
        if x + im.width + pad > max_w and x > pad:
            x = pad
            y += row_h + pad
            row_h = 0
        pos.append((x, y))
        x += im.width + pad
        row_h = max(row_h, im.height)
    W = max_w
    H = y + row_h + pad
    out = Image.new("RGBA", (W, H), bg)
    for im, (px, py) in zip(sprites, pos):
        out.alpha_composite(im, (px, py))
    return out.convert("RGB")