#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // BUILDINGS v3.1 —— 全量置换（17 个类型：15 std + 2 fusion）+ 阵营色预留 + 理论化造型 + 参数化动画

运行：python3 tools/gen_v3_atlas.py [--no-anim] [--only-ids a,b]
输出：build/building_atlas_v3.png / .json / _labeled.png / building_preview_v3_1x.png / _2x.png
      build/anim_v3/anim_atlas_v3.png / anim_atlas_v3.json / strips/<type>_<seq>.png / frames/<type>_<seq>_<i>.png
      build/anim_v3/anim_contact_v3.png
管线：IsoArt(v3_lib, 4× 超采样) → FINAL_BUILDERS（tools/v3_b_final.py：6 座 draft + 11 座旧结构 + 阵营色带）
      → v3_pal.finalize（38 色调色板吸附 + 团队占位色 #e6eaec/#eef1f2/#d0d6da 写入）
      → v3_pal.apply_faction（仅替换占位色 → 蓝方 / 红方；其余像素逐字节相同）。
精灵排布：std 6 个 stateKey（intact / intact_red / intact_placeholder / damaged / damaged_red / damaged_placeholder）
          fusion 12 个（intact / damaged_l1 / damaged_l2 / damaged × blue|red|placeholder）→ 15×6 + 2×12 = 114 精灵。
动画帧：只存占位色整帧（14×4 = 68 序列 / 408 帧），运行时 v3_ext.js 的动画层着色器按实例 aFaction 把三档占位色
        实时替换为蓝/红方色 —— 离线帧天然可替换（strip 即占位版，可随时 apply_faction 派生 blue/red）。
"""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import smooth_v2 as S
from v3_lib import IsoArt
from v3_art import St
from v3_types import TYPES, TMAP, TYPE_ORDER, FUSION_TYPES, ANIM_SEQS
import v3_load  # noqa: F401
import v3_pal as PM
from v3_b_final import FINAL_BUILDERS
from v3_theory import THEORY

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
ANIM_DIR = os.path.join(BUILD, "anim_v3")
VERSION = "3.1.0"
SCALE = 2
PAD = 4
ATLAS_MAX_W = 4096
ANIM_MAX_W = 4096

ATLAS_PNG = os.path.join(BUILD, "building_atlas_v3.png")
ATLAS_JSON = os.path.join(BUILD, "building_atlas_v3.json")
LABELED_PNG = os.path.join(BUILD, "building_atlas_v3_labeled.png")
PREVIEW_1X = os.path.join(BUILD, "building_preview_v3_1x.png")
PREVIEW_2X = os.path.join(BUILD, "building_preview_v3_2x.png")

VARIANTS = ("blue", "red", "placeholder")
SUFFIX = {"blue": "", "red": "_red", "placeholder": "_placeholder"}

# 动画帧额外顶部留白（光束 / 弹道 / 扫描面）：静态测量后再抬到该下限
TOPMAN = {"comms_station": 112, "laser_tower": 140, "silo": 104, "drone_nest": 128}


def shelf_pack(items, max_w=ATLAS_MAX_W, pad=PAD):
    """确定性货架排布：items=[(id, w, h)] → ({id: (x, y)}, W, H)。按 h 降序、同宽按 id 升序。"""
    order = sorted(items, key=lambda it: (-it[2], -it[1], it[0]))
    x = pad; y = pad; row_h = 0
    pos = {}
    wmax = 0
    for (iid, w, h) in order:
        if x + w + pad > max_w and x > pad:
            x = pad; y += row_h + pad; row_h = 0
        pos[iid] = (x, y)
        x += w + pad
        row_h = max(row_h, h)
        wmax = max(wmax, x)
    return pos, max(wmax, pad * 2), y + row_h + pad


def _states(spec):
    """[(stateKey, state, dmg, variant, accent)]；variant ∈ blue/red/placeholder。"""
    out = []
    if spec["kind"] == "fusion":
        base = [("intact", "intact", 0), ("damaged_l1", "damaged", 1), ("damaged_l2", "damaged", 2), ("damaged", "damaged", 3)]
    else:
        base = [("intact", "intact", 0), ("damaged", "damaged", 1)]
    for (sk, state, dmg) in base:
        for v in VARIANTS:
            out.append((sk + SUFFIX[v], state, dmg, v, v))
    return out


def _seed(ti, dmg):
    return 1000 + ti * 37 + dmg * 11


def render_sprite(tid, dmg, variant="placeholder", top=None, shadow="diamond", seq=None, t=None, seed=None):
    """返回 (img, mask, shades, ay, a)。builder 始终以 accent='blue' 的发光色系绘制（阵营色只来自占位带）。"""
    if top is None:
        top = TMAP[tid]["top"]
    if seed is None:
        seed = _seed(TYPE_ORDER.index(tid), dmg)
    m = TMAP[tid]; s = m["size"]
    a = IsoArt(s, s, top, seed=seed)
    a.tm = PM.TeamMask(a)
    kw = dict(accent="blue", dmg=dmg)
    if seq is not None:
        kw.update(seq=seq, t=t)
    FINAL_BUILDERS[tid](a, St(**kw))
    ph, mask, shades = PM.finalize(a, a.tm, shadow=shadow)
    if variant == "placeholder":
        img = ph
    else:
        img, _ = PM.apply_faction(ph, variant)
    return img, mask, shades, a.ay, a


def measure_top(tid, dmg, top_extra=72):
    """占位色渲染一次（无阴影、额外顶部留白）量出实际所需 top（不裁切）。"""
    m = TMAP[tid]
    top = m["top"] + top_extra
    a = IsoArt(m["size"], m["size"], top, seed=_seed(TYPE_ORDER.index(tid), dmg))
    a.tm = PM.TeamMask(a)
    FINAL_BUILDERS[tid](a, St(accent="blue", dmg=dmg))
    ph, _, _ = PM.finalize(a, a.tm, shadow=None)
    arr = np.array(ph)
    ys, xs = np.where(arr[..., 3] > 0)
    y0 = int(ys.min())
    return int(a.ay - y0), int(xs.min()), int(xs.max()) + 1, a.W


def main():
    no_anim = "--no-anim" in sys.argv
    os.makedirs(BUILD, exist_ok=True)
    level = S.DEFAULT_LEVEL
    lv = S.LEVELS[level]

    # ---------- 1) 顶部留白测量（防裁切）+ 水平越界检查 ----------
    tops = {}
    warnings = []
    for spec in TYPES:
        tid = spec["type"]
        need = spec["top"]
        dmgs = [0, 1, 2, 3] if spec["kind"] == "fusion" else [0, 1]
        for dmg in dmgs:
            t_need, x0, x1, W = measure_top(tid, dmg)
            need = max(need, t_need + 3)
            if x0 <= 1 or x1 >= W - 1:
                warnings.append(f"horizontal-edge {tid}/dmg{dmg}: x0={x0} x1={x1} W={W}")
        tops[tid] = int(math.ceil(need / 4.0) * 4)
    for tid, tv in TOPMAN.items():
        tops[tid] = max(tops[tid], tv)
    for w_ in warnings:
        print("WARN", w_)

    # ---------- 2) 渲染 114 精灵（占位一次 → 派生蓝 / 红） ----------
    sprites = []
    for ti, spec in enumerate(TYPES):
        tid = spec["type"]; size = spec["size"]
        for (st_name, state, dmg, variant, accent) in _states(spec):
            seed = _seed(ti, dmg)
            img, mask, shades, ay, a = render_sprite(tid, dmg, variant, top=tops[tid], seed=seed)
            W, H = img.size
            arr = np.array(img)
            ys, xs = np.where(arr[..., 3] > 0)
            if int(ys.min()) <= 0:
                raise RuntimeError(f"top clipped: {tid}/{st_name}")
            if int(xs.min()) <= 0 or int(xs.max()) >= W - 1:
                warnings.append(f"edge-touch {tid}/{st_name}: x0={int(xs.min())} x1={int(xs.max())} W={W}")
            tags = [spec["category"], "smooth-v3", "v3-roster"] + (["2x2"] if size == 2 else ["1x1"])
            tags += ["damaged"] if dmg > 0 else ["intact"]
            tags += [f"{variant}-variant"]
            if variant != "placeholder":
                tags += ["red-accent" if variant == "red" else "blue-accent"]
            if spec["kind"] == "fusion":
                tags += ["fusion", f"damage-level-{dmg}"]
            sprites.append(dict(id=f"{tid}_{st_name}", type=tid, name=spec["name"], nameZh=spec["nameZh"], category=spec["category"],
                                size=[size, size], state=state, stateKey=st_name, dmgLevel=dmg, variant=variant,
                                accent=("placeholder" if variant == "placeholder" else variant), tags=tags, img=img,
                                anchorY=ay, seed=seed, team=(mask, shades)))
    items = [(s["id"], s["img"].size[0], s["img"].size[1]) for s in sprites]
    pos, AW, AH = shelf_pack(items, ATLAS_MAX_W, PAD)
    assert AW <= 8192 and AH <= 8192, (AW, AH)
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for s in sprites:
        atlas.paste(s["img"], pos[s["id"]])
    atlas.save(ATLAS_PNG, optimize=True)
    atlas_md5 = hashlib.md5(open(ATLAS_PNG, "rb").read()).hexdigest()

    # ---------- 3) JSON ----------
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
                     "top": [ax, ay - hh], "right": [ax + hw, ay], "bottom": [ax, ay + hh], "left": [ax - hw, ay], "center": [ax, ay]}
        mask, shades = s["team"]
        tj = PM.team_json(mask, shades)
        entries.append({
            "id": s["id"], "type": s["type"], "name": s["name"], "nameZh": s["nameZh"], "category": s["category"],
            "size": s["size"], "state": s["state"], "stateKey": s["stateKey"], "accent": s["accent"], "variant": s["variant"],
            "tags": s["tags"],
            "atlasRect": [x, y, W, H], "anchor": [ax, ay], "footprint": footprint,
            "topPx": top_px, "height": round(top_px / SCALE, 1), "worldHeight": round(top_px * world_per_atlas_px, 4),
            "localBBox": bbox,
            "teamColorKey": tj["teamColorKey"], "teamShades": tj["teamShades"], "teamRegions": tj["teamRegions"],
            "teamRegionCount": tj["teamRegionCount"], "teamPx": tj["teamPx"], "primaryRegions": tj["primaryRegions"],
        })
    sub_by_id = {e["id"]: e for e in entries}
    types_meta = []
    for spec in TYPES:
        tid = spec["type"]
        sub = [s for s in sprites if s["type"] == tid]
        tm = {
            "type": tid, "name": spec["name"], "nameZh": spec["nameZh"], "short": spec["short"], "category": spec["category"],
            "size": [spec["size"], spec["size"]], "kind": spec["kind"],
            "tags": [spec["category"], "smooth-v3", "v3-roster"] + (["2x2"] if spec["size"] == 2 else ["1x1"]),
            "desc": spec["desc"], "theory": THEORY[tid],
            "teamColorKey": PM.TEAM_KEY,
            "sprites": {s["stateKey"]: s["id"] for s in sub},
        }
        if spec["kind"] == "fusion":
            tm["damageLevels"] = ["intact", "damaged_l1", "damaged_l2", "damaged"]
        types_meta.append(tm)

    ph_entries = [e for e in entries if e["variant"] == "placeholder"]
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // BUILDINGS v3.1 (FULL ROSTER REPLACEMENT · 17 TYPES · TEAM-COLOR PLACEHOLDER · THEORY-DRIVEN)",
        "generator": "tools/gen_v3_atlas.py",
        "atlas": {"image": "building_atlas_v3.png", "width": AW, "height": AH, "scale": SCALE, "packing": "shelf", "padPx": PAD,
                  "spriteCount": len(entries), "typeCount": len(types_meta), "md5": atlas_md5,
                  "placeholderSprites": len(ph_entries), "blueSprites": sum(1 for e in entries if e["variant"] == "blue"),
                  "redSprites": sum(1 for e in entries if e["variant"] == "red")},
        "projection": {"type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
                       "logicalCell": [64, 32], "atlasScale": SCALE, "atlasCell": [128, 64], "terrainAnchorLiftPx": 112 * SCALE,
                       "worldPerAtlasPx": world_per_atlas_px,
                       "note": "与 terrain v6 / building v1-v2 / fusion v1-v2 完全同投影同契约；anchor=底菱形中心；1×1 底菱形 128×64(atlas)、2×2 底菱形 256×128(atlas)。"},
        "palette": PM.palette_json(),
        "teamColor": {
            "teamColorKey": PM.TEAM_KEY,
            "teamColorKeys": [k for _, k in PM.TEAM_SHADES],
            "teamShades": {k: v for k, v in PM.TEAM_SHADES},
            "factions": PM.FACTIONS,
            "variants": ["blue", "red", "placeholder"],
            "policy": "占位色像素 = 纯平涂离散色块（#e6eaec 主占位 + #eef1f2 light + #d0d6da dark）；蓝/红方版本 = 仅替换这三色为 factions[blue|red] 对应三档，其余像素逐字节相同。",
            "minRegionsPerSprite": 2,
            "anim": "动画帧只存占位色整帧；运行时 v3_ext.js 动画层片元着色器按实例 aFaction 把三档占位色实时替换为蓝/红方色（离线 strip 可用 v3_pal.apply_faction 派生 blue/red）。",
        },
        "shading": {"topLuma": 1.0, "contactShadow": "diamond-analytic",
                    "note": "v3.1：38 色统一调色板（中性石墨/钢/合金 18 + cyan 7 + amber 5 + purple 5 + 占位 3 = 38）；人物/阵营色只走占位带；发光色仅 cyan/amber/purple 三族。"},
        "smooth": {"version": S.SMOOTH_VERSION, "level": level, "levels": S.LEVELS,
                   "pipeline": "tools/smooth_v2.py (primitives) + tools/v3_lib.py (IsoArt) + tools/v3_pal.py (palette/team) + tools/v3_b_final.py (17 builders)",
                   "steps": ["4× 超采样 → 预乘盒式下采样（2×2 盒）回 atlas 2× 分辨率", "解析菱形渐变接触阴影（与 v2 同公式）",
                             "径向渐变柔光 apply_glows（只作用于已有像素）", "调色板吸附 quantize_palette → 38 色（半透明像素按色度吸附）",
                             "阵营占位带写入 #e6eaec/#eef1f2/#d0d6da → apply_faction 派生 blue / red"],
                   "palette": "v3.1-unified-38"},
        "categories": sorted({t["category"] for t in types_meta}),
        "fusion": {"types": FUSION_TYPES, "states": ["intact", "damaged_l1", "damaged_l2", "damaged"], "offsetY": 0, "inCombined": False,
                   "spriteIds": {t: dict(next(x for x in types_meta if x["type"] == t)["sprites"]) for t in FUSION_TYPES},
                   "note": "v3.1：核聚变电站 fusion_ring(1×1 小型) / fusion_titan(2×2 大型)，damageLevels 4 档 × 3 变体（blue/red/placeholder）。"},
        "roster": {"specCount": 16, "typeCount": len(types_meta), "oneByOne": [t["type"] for t in types_meta if t["size"][0] == 1],
                   "twoByTwo": [t["type"] for t in types_meta if t["size"][0] == 2], "topAlloc": tops},
        "types": types_meta,
        "sprites": entries,
    }
    with open(ATLAS_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # ---------- 4) 标注图（仅蓝/红/占位主状态，114 → 取每类型 intact / intact_red / damaged / damaged_red）----------
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default(); font_b = font
    lab_sprites = [s for s in sprites if s["variant"] in ("blue", "red") and not (s["type"] in FUSION_TYPES and s["dmgLevel"] not in (0, 3))]
    cols_n = 6; cell_w = 340
    cell_h = max(max(s["img"].size[1] for s in sprites) + 34, 210)
    rows_n = (len(lab_sprites) + cols_n - 1) // cols_n
    margin = 20
    LW = margin * 2 + cols_n * cell_w; LH = 60 + rows_n * cell_h + margin
    lab = Image.new("RGBA", (LW, LH), (7, 15, 20, 255))
    ld = ImageDraw.Draw(lab)
    ld.text((margin, 14), "TACTICAL GRID // BUILDINGS v3.1 — 17 TYPES × TEAM VARIANTS (blue | red) · atlas %dx%d · %d sprites total (incl. %d placeholder)" % (AW, AH, len(sprites), len(ph_entries)), font=font_b, fill=(0, 229, 255))
    for i, s in enumerate(lab_sprites):
        cx = margin + (i % cols_n) * cell_w; cy = 60 + (i // cols_n) * cell_h
        W, H = s["img"].size; ax, ay = W // 2, s["anchorY"]
        hw, hh = 64 * s["size"][0], 32 * s["size"][1]
        ld.rectangle([cx + 3, cy + 3, cx + cell_w - 6, cy + cell_h - 26], fill=(12, 24, 31, 255), outline=(24, 60, 72, 255))
        ox = cx + (cell_w - 6 - W) // 2; oy = cy + 6 + (cell_h - 32 - H) // 2
        ld.polygon([(ox + ax, oy + ay - hh), (ox + ax + hw, oy + ay), (ox + ax, oy + ay + hh), (ox + ax - hw, oy + ay)], outline=(0, 120, 140, 255))
        lab.alpha_composite(s["img"], (ox, oy))
        e = sub_by_id[s["id"]]
        col = (0, 229, 255) if s["variant"] == "blue" and s["dmgLevel"] == 0 else ((255, 179, 71) if s["variant"] == "blue" else (255, 110, 96))
        ld.text((cx + 6, cy + cell_h - 46), f'{e["id"]}', font=font, fill=col)
        ld.text((cx + 6, cy + cell_h - 29), f'top {e["topPx"]}px  {W}×{H}  team {e["teamPx"]}px / {e["teamRegionCount"]}r', font=font, fill=(150, 170, 178, 255))
    lab.convert("RGB").save(LABELED_PNG, optimize=True)

    def on_bg(img, bg=(9, 19, 25, 255)):
        b = Image.new("RGBA", img.size, bg); b.alpha_composite(img); return b.convert("RGB")
    on_bg(atlas).save(PREVIEW_1X, optimize=True)
    on_bg(atlas.resize((AW * 2, AH * 2), Image.NEAREST)).save(PREVIEW_2X, optimize=True)

    print(f"wrote {ATLAS_PNG} {AW}x{AH} ({os.path.getsize(ATLAS_PNG)} B) sprites={len(entries)} types={len(types_meta)} md5={atlas_md5}")
    print(f"wrote {ATLAS_JSON} ({os.path.getsize(ATLAS_JSON)} B); {LABELED_PNG}; {PREVIEW_1X}; {PREVIEW_2X}")
    print("topAlloc:", json.dumps(tops))
    for w_ in warnings:
        print("WARN", w_)

    # ---------- 5) 动画帧（离线 sprite sheet + anim atlas，占位色整帧）----------
    if no_anim:
        return
    gen_anim(tops)


def render_frame(tid, top, seq, fi, n, dmg=0):
    img, _, _, _, _ = render_sprite(tid, dmg, "placeholder", top=top, shadow="diamond", seq=seq, t=(fi + 0.5) / float(n))
    return img


def gen_anim(tops):
    os.makedirs(ANIM_DIR, exist_ok=True)
    strips_dir = os.path.join(ANIM_DIR, "strips")
    os.makedirs(strips_dir, exist_ok=True)
    seq_items = []   # (key, img, meta)
    frame_clip = set()
    frames_out = {}
    _lv = S.LEVELS[S.DEFAULT_LEVEL]
    _am, _inner, _gamma = _lv["shadow"]
    _shcache = {}
    for spec in TYPES:
        tid = spec["type"]; top = tops[tid]
        frames_out[tid] = {}
        _k2 = (spec["size"], top)
        if _k2 not in _shcache:
            _shp = S.make_diamond_shadow(spec["size"] * 128, top + spec["size"] * 64, spec["size"] * 64, top + spec["size"] * 32,
                                         64 * spec["size"], 32 * spec["size"], alpha_max=int(_am), inner=_inner, gamma=_gamma)
            _shcache[_k2] = np.array(_shp)[..., 3].astype(np.int16)
        _sha = _shcache[_k2]
        for seq in ANIM_SEQS:
            n, fps = spec["anim"][seq]
            dm = 0 if seq != "dmg" else (2 if spec["kind"] == "fusion" else 1)
            imgs = []
            for fi in range(n):
                _fr = render_frame(tid, top, seq, fi, n, dmg=dm)
                _fm = (np.array(_fr)[..., 3].astype(np.int16) - _sha) > 10   # 超出“仅阴影”底层的像素 = 造型本体
                _ed = []
                if _fm[0, :].any(): _ed.append("T")
                if _fm[-1, :].any(): _ed.append("B")
                if _fm[:, 0].any(): _ed.append("L")
                if _fm[:, -1].any(): _ed.append("R")
                if _ed:
                    frame_clip.add(f"{tid}:{seq} {''.join(_ed)}(f{fi})")
                imgs.append(_fr)
            W, H = imgs[0].size
            strip = Image.new("RGBA", (W * n, H), (0, 0, 0, 0))
            for fi, im in enumerate(imgs):
                strip.paste(im, (fi * W, 0))
            strip.save(os.path.join(strips_dir, f"{tid}_{seq}.png"), optimize=True)
            key = f"{tid}:{seq}"
            seq_items.append((key, strip, dict(type=tid, seq=seq, frames=n, fps=fps, w=W, h=H, loop=(seq != "action"), dmgLevel=dm)))
            frames_out[tid][seq] = {"frames": n, "fps": fps, "loop": seq != "action", "dmgLevel": dm}
    # 货架打包（按 h 降序）
    order = sorted(seq_items, key=lambda it: (-it[2]["h"], -it[2]["w"], it[0]))
    x = PAD; y = PAD; row_h = 0; pos = {}; wmax = 0
    for (key, strip, m) in order:
        w, h = strip.size
        if x + w + PAD > ANIM_MAX_W and x > PAD:
            x = PAD; y += row_h + PAD; row_h = 0
        pos[key] = (x, y)
        x += w + PAD; row_h = max(row_h, h); wmax = max(wmax, x)
    AWD = max(wmax, PAD * 2); AHD = y + row_h + PAD
    assert AWD <= 8192 and AHD <= 8192, (AWD, AHD)
    anim_atlas = Image.new("RGBA", (AWD, AHD), (0, 0, 0, 0))
    seqs_meta = {}
    for (key, strip, m) in seq_items:
        px_, py_ = pos[key]
        anim_atlas.paste(strip, (px_, py_))
        tid = m["type"]; seq = m["seq"]
        seqs_meta.setdefault(tid, {})[seq] = {"frames": m["frames"], "fps": m["fps"], "loop": m["loop"], "dmgLevel": m["dmgLevel"],
                                              "frameSize": [m["w"], m["h"]], "atlasRect": [px_, py_, m["w"] * m["frames"], m["h"]],
                                              "strip": f"strips/{tid}_{seq}.png"}
    anim_png = os.path.join(ANIM_DIR, "anim_atlas_v3.png")
    anim_atlas.save(anim_png, optimize=True)
    amd5 = hashlib.md5(open(anim_png, "rb").read()).hexdigest()
    ameta = {
        "version": VERSION, "generator": "tools/gen_v3_atlas.py", "kind": "full-frame-sprite-animation",
        "note": "每帧均为该类型在同一 4× 超采样 + 38 色吸附管线下的整帧重绘（含接触阴影），运行时动画层叠在静态底图之上完全覆盖、无残影；帧在 atlas 内横向排布（行内连续），aFrame 取整即可采样。帧内阵营带为占位色（#e6eaec/#eef1f2/#d0d6da），运行时由 v3_ext.js 动画层着色器按实例 aFaction 实时替换为蓝/红方色；离线可用 v3_pal.apply_faction 派生 blue/red。",
        "atlas": {"image": "anim_atlas_v3.png", "width": AWD, "height": AHD, "md5": amd5, "stripDir": "strips/",
                  "sequences": len(seq_items), "frames": sum(it[2]["frames"] for it in seq_items),
                  "oneByOneFrameSize": "128x(top+64)", "twoByTwoFrameSize": "256x(top+128)"},
        "teamColor": {"mode": "placeholder+shader-swap", "teamColorKey": PM.TEAM_KEY,
                      "teamColorKeys": [k for _, k in PM.TEAM_SHADES],
                      "factions": PM.FACTIONS, "minRegionsPerSprite": 2,
                      "note": "每帧至少 2 处占位色区域（与静态精灵同 source 的 a.tm）；着色器精确匹配三档占位色（不透明像素）→ 替换。"},
        "sequences": seqs_meta,
        "types": {spec["type"]: {s_: {"frames": frames_out[spec["type"]][s_]["frames"], "fps": frames_out[spec["type"]][s_]["fps"]} for s_ in ANIM_SEQS} for spec in TYPES},
        "semantics": {"idle": "待机循环（演示页默认）", "active": "工作/强化循环", "action": "一次性动作（开火/蓄力发射/弹射/开井/展开…）", "dmg": "受损循环（冒烟/电弧/闪烁；聚变用 L2 损坏外观）"},
    }
    with open(os.path.join(ANIM_DIR, "anim_atlas_v3.json"), "w", encoding="utf-8") as f:
        json.dump(ameta, f, ensure_ascii=False, indent=1)
    # contact sheet：每类型一行 idle 3 帧 + action 4 帧 + dmg 2 帧（占位色）
    rows_ = []
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
    except Exception:
        font = ImageFont.load_default()
    strip_map = {it[0]: it[1] for it in seq_items}
    cellw = 0; cellh = 0
    rows_data = []
    for spec in TYPES:
        tid = spec["type"]
        ims = []
        for seq, picks in (("idle", (0, 2, 4)), ("action", (1, 3, 5, 6)), ("dmg", (0, 2))):
            st_ = strip_map[f"{tid}:{seq}"]
            n = spec["anim"][seq][0]
            W, H = st_.size[0] // n, st_.size[1]
            for fi in picks:
                if fi < n:
                    ims.append(st_.crop((fi * W, 0, (fi + 1) * W, H)))
        rows_data.append((tid, ims))
        for im in ims:
            cellw = max(cellw, im.size[0]); cellh = max(cellh, im.size[1])
    ncol = max(len(c[1]) for c in rows_data)
    sheet = Image.new("RGBA", (150 + (cellw + 4) * ncol, (cellh + 4) * len(rows_data)), (10, 20, 26, 255))
    d = ImageDraw.Draw(sheet)
    for ri, (tid, ims) in enumerate(rows_data):
        yy = ri * (cellh + 4)
        d.text((4, yy + cellh // 2 - 6), tid, font=font, fill=(150, 220, 235, 255))
        for ci, im in enumerate(ims):
            sheet.alpha_composite(im, (150 + ci * (cellw + 4) + (cellw - im.size[0]) // 2, yy + (cellh - im.size[1]) // 2))
    sheet.convert("RGB").save(os.path.join(ANIM_DIR, "anim_contact_v3.png"))
    print(f"wrote {anim_png} {AWD}x{AHD} ({os.path.getsize(anim_png)} B) md5={amd5}; sequences={len(seq_items)} frames={sum(it[2]['frames'] for it in seq_items)}")
    print("wrote", os.path.join(ANIM_DIR, "anim_atlas_v3.json"), os.path.join(ANIM_DIR, "anim_contact_v3.png"), strips_dir)
    if frame_clip:
        print("FRAME-EDGE-CONTACT:", "; ".join(sorted(frame_clip)))
    else:
        print("FRAME-EDGE-CONTACT: none (all frames fully inside canvas)")


if __name__ == "__main__":
    main()