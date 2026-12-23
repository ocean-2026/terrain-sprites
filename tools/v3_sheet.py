#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3 目检 contact sheet：python3 tools/v3_sheet.py [--types a,b,c] [--dmg intact|damaged|levels|all] [--seq idle] [--t 0.3] [--out ...] [--scale 2]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont

from v3_lib import IsoArt
from v3_art import St, BUILDERS
from v3_types import TMAP, TYPE_ORDER, FUSION_TYPES
import v3_load  # noqa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def render_sprite(tid, accent="blue", dmg=0, seq=None, t=0.0):
    m = TMAP[tid]; s = m["size"]
    a = IsoArt(s, s, m["top"], seed=1000 + TYPE_ORDER.index(tid) * 37)
    BUILDERS[tid](a, St(accent=accent, dmg=dmg, seq=seq, t=t))
    return a.finish() if seq is None else a.finish_overlay()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default="all")
    ap.add_argument("--dmg", default="intact")
    ap.add_argument("--seq", default=None)
    ap.add_argument("--t", type=float, default=0.0)
    ap.add_argument("--out", default="build/v3_review_contact.png")
    ap.add_argument("--scale", type=int, default=2)
    ap.add_argument("--cols", type=int, default=6)
    args = ap.parse_args()

    tids = TYPE_ORDER if args.types == "all" else args.types.split(",")
    cells = []   # (label, img)
    for tid in tids:
        if tid not in BUILDERS:
            print("MISSING builder", tid); continue
        m = TMAP[tid]
        if args.dmg == "intact":
            cells.append((f"{tid} intact", render_sprite(tid, "blue", 0, args.seq, args.t)))
        elif args.dmg == "damaged":
            cells.append((f"{tid} damaged", render_sprite(tid, "blue", 3 if m["kind"] == "fusion" else 1, args.seq, args.t)))
        elif args.dmg == "red":
            cells.append((f"{tid} intact_red", render_sprite(tid, "red", 0, args.seq, args.t)))
        else:
            if m["kind"] == "fusion":
                for d in range(4):
                    cells.append((f"{tid} L{d}", render_sprite(tid, "blue", d, args.seq, args.t)))
            else:
                cells.append((f"{tid} intact", render_sprite(tid, "blue", 0, args.seq, args.t)))
                cells.append((f"{tid} damaged", render_sprite(tid, "blue", 1, args.seq, args.t)))
                cells.append((f"{tid} red", render_sprite(tid, "red", 0, args.seq, args.t)))

    sc = args.scale
    cols = args.cols
    cw = max(c[1].size[0] for c in cells) * sc + 12
    ch = max(c[1].size[1] for c in cells) * sc + 26
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGBA", (cw * cols, ch * rows), (10, 20, 26, 255))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
    except Exception:
        font = ImageFont.load_default()
    for i, (lab, img) in enumerate(cells):
        cx = (i % cols) * cw; cy = (i // cols) * ch
        # 棋盘格底
        g = 16
        for yy in range(0, ch - 26, g):
            for xx in range(0, cw, g):
                if ((xx // g) + (yy // g)) % 2 == 0:
                    d.rectangle([cx + xx, cy + yy, cx + xx + g - 1, cy + yy + g - 1], fill=(16, 30, 38, 255))
        im = img.resize((img.size[0] * sc, img.size[1] * sc), Image.NEAREST) if sc != 1 else img
        ox = cx + (cw - im.size[0]) // 2; oy = cy + (ch - 26 - im.size[1]) // 2
        sheet.alpha_composite(im, (ox, oy))
        d.text((cx + 5, cy + ch - 22), lab, font=font, fill=(150, 220, 235, 255))
    out = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.convert("RGB").save(out, optimize=True)
    print("wrote", out, sheet.size, "cells", len(cells))


if __name__ == "__main__":
    main()