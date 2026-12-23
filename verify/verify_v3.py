#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_v3.py —— TACTICAL GRID // BUILDINGS v3.1 全量（17 类 / 114 精灵 / 68 序列 408 帧）独立校验

只读产物（build/building_atlas_v3.*、build/anim_v3/*、tactical_grid_v3.html、shots/v3_*.png），逐项断言：
  V01 产物齐全 + 图集结构（114 精灵 = 15 std×6 + 2 fusion×12；17 类；每类型 sprites 映射齐全；atlasRect 不重叠；top 不裁切）
  V02 palette 契约（中性 3×6 / 青色 #4fd8e8 / 琥珀 #e8a33a / 紫 #9a6bf0 / 占位 #e6eaec 三档 / 蓝 #2f8fd8 / 红 #d84a3a；38 色唯一；无橄榄绿）
  V03 17 类「理论依据 + 结构清单」
  V04 调色板吸附：38 个占位精灵的不透明像素 ∈ 38 色（35 调色板 + 3 占位）——按 README §2 保留 alpha==0 / max<26 / (max<34 且 s<0.137) 的极暗像素；半透明（mx≥48）同样约束
  V05 占位区识别：占位色像素 == teamPx；连通域 == JSON teamRegions；每精灵 primaryRegions ≥ 2（px≥40）
  V06 阵营替换逐字节：占位 → 蓝/红（按 shade 换色）与图集中 blue/red 精灵逐字节相等；变化像素 == teamPx；mask 外 0；
      蓝/红互为差异仅在 mask 内；蓝/红内无残留占位色；蓝/红均值距离 ≥ 100
  V07 动画图集：68 序列 / 408 帧；md5/尺寸；strip 文件 == atlasRect 裁剪；帧数/fps == tools/v3_types.py；每帧像素 ∈ 调色板 ∪ 占位色；
      每帧占位色像素 ≥ 400 且 ≥ 2 个占位区域（px≥10）
  V08 演示页契约：tactical_grid_v3.html —— BUILD 3.1.0 / 114 SPR / __BUILDING_META__（17 类 + theory + teamColor + sources）/
      __ANIM_META__（68 序列 / 408 帧 / teamColor placeholder+shader-swap）/ 内嵌 base64 图集 md5 == JSON md5 /
      v3_ext.js 着色器 token（v3TeamSwap / uTeamB / uTeamR / aFaction / damaged_red 解析）
  V09 受保护文件 md5 未变（v1 / v2 / 旧 zip，共 45 项）
  V10 评审/展示图产物：shots/v3_*.png（14 张）与对照板（v3_team_compare.png / v3_palette_board.png）存在且非空
  V11 确定性抽样：用 tools/gen_v3_atlas.py 的渲染函数重渲 4 个样本（laser_tower intact blue / printer_factory damaged red /
      silo intact placeholder / fusion_titan damaged_l2）→ 与图集裁剪逐字节相等

用法：python3 verify/verify_v3.py  → verify/verify_v3_results.json
"""
import base64
import hashlib
import json
import os
import re
import sys
from collections import OrderedDict

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "verify")
BUILD = os.path.join(ROOT, "build")
ANIM = os.path.join(BUILD, "anim_v3")
ATLAS_PNG = os.path.join(BUILD, "building_atlas_v3.png")
ATLAS_JSON = os.path.join(BUILD, "building_atlas_v3.json")
ANIM_PNG = os.path.join(ANIM, "anim_atlas_v3.png")
ANIM_JSON = os.path.join(ANIM, "anim_atlas_v3.json")
HTML = os.path.join(ROOT, "tactical_grid_v3.html")
RES_PATH = os.path.join(HERE, "verify_v3_results.json")
sys.path.insert(0, os.path.join(ROOT, "tools"))

FUSION = ("fusion_ring", "fusion_titan")
ALL_TYPES = ["mobile_base", "fusion_ring", "fusion_titan", "comms_station", "quantum_center", "resource_plant",
             "printer_factory", "laser_tower", "railgun", "drone_nest", "repair_dome", "emp_tower",
             "containment_ring", "skyhook", "silo", "molecular_cracker", "antimatter_reactor"]
SHOT_NAMES = ["v3_base", "v3_overview", "v3_teams", "v3_red_anim", "v3_printer", "v3_anim_laser", "v3_anim_railgun",
              "v3_anim_skyhook", "v3_anim_silo", "v3_anim_drone", "v3_anim_active", "v3_damaged", "v3_levels", "v3_mobile",
              "v3_team_compare", "v3_palette_board"]

results = OrderedDict()


def rec(key, ok, detail):
    results[key] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + key + " · " + str(detail))


def md5b(b):
    return hashlib.md5(b).hexdigest()


def md5f(p):
    return md5b(open(p, "rb").read())


def rgb(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def load_protected():
    src = open(os.path.join(HERE, "verify_smooth_v2.py"), encoding="utf-8").read()
    out = {}
    for name in ("V1_PROTECTED", "OLD_ZIPS"):
        m = re.search(name + r"\s*=\s*(OrderedDict\(\[.*?\]\))", src, re.S)
        out[name] = eval(m.group(1), {"OrderedDict": OrderedDict}) if m else OrderedDict()
    return out


V2_PROTECTED = OrderedDict([
    ("tactical_grid_v2.html", "a70cce70b44974704ec387d236eba827"),
    ("build/fusion_atlas_v2.png", "7fe3c2cea7089e7e062819e27fb2a1ed"),
    ("build/fusion_atlas_v2.json", "635ca0e55541cf926defcb14807aff6c"),
    ("build/building_atlas_v2.png", "5d174278855760af06350f9a7422977c"),
    ("build/building_atlas_v2.json", "b6747bfba38ba5c5b1e39e79b6d47aa2"),
    ("tools/smooth_v2.py", "fc2def1183aa3eb8dc770aa823eabac4"),
    ("tools/gen_building_atlas_v2.py", "03a6a1ff826e04f3c951180101023ad0"),
    ("tools/build_v2_html.py", "3b6c070cb3d72ba12ed3cb47b1c30b5a"),
    ("tools/v2_ext.js", "57924e1e87189b7f02437899382e8146"),
    ("tools/shot_v2.py", "31649b8df14582dd980c5e09410cdc58"),
    ("verify/verify_smooth_v2.py", "bb7bfe3ba997d8223885081b00a3b373"),
    ("verify/verify_smooth_v2_results.json", "073072fa025eadd625e19c31445c33d3"),
    ("README_v2.md", "189eacf5a22df8e72cb50d9ddd915bae"),
])


def main():
    meta = json.load(open(ATLAS_JSON, encoding="utf-8"))
    ameta = json.load(open(ANIM_JSON, encoding="utf-8"))
    pal = meta["palette"]
    sprites = meta["sprites"]
    by_id = {s["id"]: s for s in sprites}
    typ = {t["type"]: t for t in meta["types"]}

    # ---------- V01 产物齐全 + 图集结构 ----------
    errs = []
    need = [ATLAS_PNG, ATLAS_JSON, os.path.join(BUILD, "building_atlas_v3_labeled.png"),
            os.path.join(BUILD, "building_preview_v3_1x.png"), os.path.join(BUILD, "building_preview_v3_2x.png"),
            ANIM_PNG, ANIM_JSON, os.path.join(ANIM, "anim_contact_v3.png"), HTML]
    errs += ["missing " + os.path.relpath(p, ROOT) for p in need if not os.path.isfile(p)]
    if sorted(typ.keys()) != sorted(ALL_TYPES):
        errs.append(f"types mismatch: {sorted(typ.keys())}")
    if len(sprites) != 114 or meta["atlas"]["spriteCount"] != 114 or meta["atlas"]["typeCount"] != 17:
        errs.append(f"spriteCount {len(sprites)} / {meta['atlas']['spriteCount']}")
    if meta["atlas"]["blueSprites"] != 38 or meta["atlas"]["redSprites"] != 38 or meta["atlas"]["placeholderSprites"] != 38:
        errs.append("variant counts != 38/38/38")
    std_keys = ["intact", "intact_red", "intact_placeholder", "damaged", "damaged_red", "damaged_placeholder"]
    fus_keys = [b + suf for b in ("intact", "damaged_l1", "damaged_l2", "damaged") for suf in ("", "_red", "_placeholder")]
    for tid in ALL_TYPES:
        sp = typ[tid]["sprites"]
        want = fus_keys if tid in FUSION else std_keys
        if sorted(sp.keys()) != sorted(want):
            errs.append(f"{tid} sprites keys {sorted(sp.keys())}")
        for k in want:
            if by_id.get(sp.get(k, ""), {}).get("type") != tid:
                errs.append(f"{tid}.{k} -> bad id {sp.get(k)}")
    atlas = Image.open(ATLAS_PNG).convert("RGBA"); arr_at = np.array(atlas)
    if atlas.size != (meta["atlas"]["width"], meta["atlas"]["height"]):
        errs.append("atlas size mismatch")
    if md5f(ATLAS_PNG) != meta["atlas"]["md5"]:
        errs.append("atlas md5 mismatch")
    occ = np.zeros((atlas.size[1], atlas.size[0]), np.int32)
    top_clip = 0
    for s in sprites:
        x, y, w, h = s["atlasRect"]
        if x < 0 or y < 0 or x + w > atlas.size[0] or y + h > atlas.size[1]:
            errs.append(f"{s['id']} rect OOB"); continue
        occ[y:y + h, x:x + w] += 1
        crop = arr_at[y:y + h, x:x + w]
        ys, xs = np.where(crop[..., 3] > 0)
        if len(ys) == 0 or int(ys.min()) <= 0:
            top_clip += 1
            errs.append(f"{s['id']} top clipped/empty")
        ys2, xs2 = np.where(crop[..., 3] > 10)
        if len(ys2) and (int(ys2.max()) >= h - 1 or int(xs2.min()) <= 0 or int(xs2.max()) >= w - 1):
            errs.append(f"{s['id']} frame-edge touch")
        anchor = s.get("anchor"); sz = s.get("size", [1, 1])[0]
        if anchor != [w // 2, h - 32 * sz] or anchor != s.get("footprint", {}).get("center"):
            errs.append(f"{s['id']} anchor {anchor} != [{w // 2}, {h - 32 * sz}]")
    if int(occ.max()) > 1:
        errs.append("atlasRect overlap")
    rec("V01.atlas_structure", not errs,
        f"sprites={len(sprites)} (blue/red/ph=38/38/38) types={len(typ)} atlas={atlas.size} top_clip={top_clip} errors={errs[:4]}")

    # ---------- V02 palette 契约 ----------
    errs = []
    neu = pal.get("neutrals", {})
    if sorted(neu.keys()) != ["alloy", "graphite", "steel"]:
        errs.append("neutrals keys")
    for k, lst in neu.items():
        if len(lst) != 6 or len(set(lst)) != 6:
            errs.append(f"neutral {k} ramp len")
    if "#2b3138" not in neu["graphite"]: errs.append("graphite #2b3138 missing")
    if "#8b949c" not in neu["steel"]: errs.append("steel #8b949c missing")
    if "#c9d0d4" not in neu["alloy"]: errs.append("alloy #c9d0d4 missing")
    if len(pal["energy"]["cyan"]) != 7 or "#4fd8e8" not in pal["energy"]["cyan"]: errs.append("cyan")
    if len(pal["warning"]["amber"]) != 5 or "#e8a33a" not in pal["warning"]["amber"]: errs.append("amber")
    if len(pal["antimatter"]["purple"]) != 5 or "#9a6bf0" not in pal["antimatter"]["purple"]: errs.append("purple")
    ts = pal.get("teamShades", {})
    if list(ts.keys()) != ["base", "light", "dark"] or ts["base"] != "#e6eaec" or ts["light"] != "#eef1f2" or ts["dark"] != "#d0d6da":
        errs.append("teamShades")
    fac = pal.get("factions", {})
    if fac.get("blue", {}).get("base") != "#2f8fd8" or fac.get("red", {}).get("base") != "#d84a3a":
        errs.append("faction base colors")
    for fn in ("blue", "red"):
        if sorted(fac.get(fn, {}).keys()) != ["base", "dark", "light"]:
            errs.append(f"faction {fn} shades")
    allc = pal.get("allColors", [])
    if len(allc) != 38 or len(set(allc)) != 38:
        errs.append(f"allColors len={len(allc)} unique={len(set(allc))}")
    for h in allc:
        r, g, b = rgb(h)
        if g > r + 10 and g > b + 10:
            errs.append(f"greenish palette entry {h}")
    nonteam = [h for h in allc if h not in ts.values()]
    if len(nonteam) != 35 or (set(nonteam) & set(ts.values())):
        errs.append("team/palette overlap or nonteam != 35")
    tc = meta.get("teamColor", {})
    if tc.get("teamColorKey") != "#e6eaec" or tc.get("minRegionsPerSprite") != 2 or tc.get("variants") != ["blue", "red", "placeholder"]:
        errs.append("meta.teamColor")
    rec("V02.palette_contract", not errs, f"allColors={len(allc)} (35 palette + 3 team) errors={errs}")

    # ---------- V03 理论依据 ----------
    errs = []
    for tid in ALL_TYPES:
        th = typ[tid].get("theory", {})
        if not th.get("zh"):
            errs.append(f"{tid} zh missing")
        if len(th.get("basis", "")) < 50:
            errs.append(f"{tid} basis short ({len(th.get('basis', ''))})")
        st = th.get("structures", [])
        if len(st) < 4 or any(len(x) < 4 for x in st):
            errs.append(f"{tid} structures<4")
    mins = min(len(typ[t]["theory"]["basis"]) for t in ALL_TYPES)
    rec("V03.theory_17types", not errs, f"types={len(ALL_TYPES)} min basis len={mins} errors={errs}")

    # ---------- V04..V06 逐精灵像素级 ----------
    keys = [rgb(ts["base"]), rgb(ts["light"]), rgb(ts["dark"])]
    keynames = ["base", "light", "dark"]
    fac_rgb = {fn: {k: rgb(fac[fn][k]) for k in keynames} for fn in ("blue", "red")}
    pal_set = set(rgb(h) for h in nonteam)
    key_set = set(keys)
    v04 = []; v05 = []; v06 = []
    n_ph = 0
    for s in sprites:
        if s["variant"] != "placeholder":
            continue
        n_ph += 1
        sid = s["id"]; base = sid[:-len("_placeholder")]
        sb = by_id.get(base); sr = by_id.get(base + "_red")
        if sb is None or sr is None or sb.get("variant") != "blue" or sr.get("variant") != "red":
            v06.append(f"{sid} variants missing"); continue
        x, y, w, h = s["atlasRect"]
        a_ph = arr_at[y:y + h, x:x + w].copy()
        xb, yb, wb, hb = sb["atlasRect"]; a_b = arr_at[yb:yb + hb, xb:xb + wb]
        xr, yr, wr, hr = sr["atlasRect"]; a_r = arr_at[yr:yr + hr, xr:xr + wr]
        if not (a_ph.shape == a_b.shape == a_r.shape):
            v06.append(f"{sid} variant shape mismatch"); continue

        # V04 调色板吸附
        mx = a_ph[..., :3].max(-1)
        mn = a_ph[..., :3].min(-1)
        sat = (mx - mn) / np.maximum(mx, 1)
        # README §2 吸附规则：alpha==0、max<26（接触阴影）与 max<34 且 s<0.137 的极暗像素保留（不参与吸附）
        vis = (a_ph[..., 3] == 255) & (mx >= 26) & ~((mx < 34) & (sat < 0.137))
        uq = np.unique(a_ph[..., :3][vis].reshape(-1, 3), axis=0)
        bad = [tuple(int(v) for v in c) for c in uq if tuple(int(v) for v in c) not in pal_set and tuple(int(v) for v in c) not in key_set]
        semi = (a_ph[..., 3] > 0) & (a_ph[..., 3] < 255) & (mx >= 48)
        uq2 = np.unique(a_ph[..., :3][semi].reshape(-1, 3), axis=0)
        bad2 = [tuple(int(v) for v in c) for c in uq2 if tuple(int(v) for v in c) not in pal_set and tuple(int(v) for v in c) not in key_set]
        if bad or bad2:
            v04.append(f"{sid}: opaque={bad[:3]} semi={bad2[:3]}")

        # V05 占位区识别
        mask = np.zeros(a_ph.shape[:2], bool); shade_idx = np.full(a_ph.shape[:2], -1, np.int8)
        for k, key in enumerate(keys):
            m = (a_ph[..., 0] == key[0]) & (a_ph[..., 1] == key[1]) & (a_ph[..., 2] == key[2]) & (a_ph[..., 3] == 255)
            mask |= m; shade_idx[m] = k
        if int(mask.sum()) != int(s["teamPx"]):
            v05.append(f"{sid} mask {int(mask.sum())} != teamPx {s['teamPx']}")
        regs = []
        for k, name in enumerate(keynames):
            mm = mask & (shade_idx == k)
            lab, n = ndimage.label(mm, structure=np.ones((3, 3), int))
            for i in range(1, n + 1):
                ys, xs = np.where(lab == i)
                if len(ys) < 10:
                    continue
                regs.append({"shade": name, "bbox": [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)], "px": int(len(ys))})
        regs.sort(key=lambda r: (-r["px"], r["bbox"][1], r["bbox"][0]))
        jr = [{"shade": r["shade"], "bbox": r["bbox"], "px": r["px"]} for r in s["teamRegions"]]
        if regs != jr:
            v05.append(f"{sid} regions mismatch recomputed={len(regs)} json={len(jr)}")
        prim = sum(1 for r in regs if r["px"] >= 40)
        if prim < 2 or len(regs) < 2:
            v05.append(f"{sid} primary={prim} regions={len(regs)} < 2")
        if s.get("teamRegionCount") != len(regs) or s.get("primaryRegions") != prim:
            v05.append(f"{sid} region count fields mismatch")
        if s.get("teamColorKey") != "#e6eaec" or s.get("teamShades") != ts:
            v05.append(f"{sid} team fields mismatch")

        # V06 阵营替换
        for fn, a_fn, other in (("blue", a_b, a_r), ("red", a_r, a_b)):
            rep = a_ph.copy()
            for k, name in enumerate(keynames):
                sel = mask & (shade_idx == k)
                rep[sel, 0], rep[sel, 1], rep[sel, 2] = fac_rgb[fn][name]
            if not np.array_equal(rep, a_fn):
                v06.append(f"{sid} -> {fn}: replaced != atlas sprite")
            for key in keys:
                n_left = int(((a_fn[..., 0] == key[0]) & (a_fn[..., 1] == key[1]) & (a_fn[..., 2] == key[2]) & (a_fn[..., 3] == 255)).sum())
                if n_left:
                    v06.append(f"{sid} {fn} still has placeholder key px={n_left}")
                    break
        d_pb = np.any(a_ph != a_b, axis=-1); d_pr = np.any(a_ph != a_r, axis=-1); d_br = np.any(a_b != a_r, axis=-1)
        if int((d_pb & ~mask).sum()) or int((d_pr & ~mask).sum()) or int((d_br & ~mask).sum()):
            v06.append(f"{sid} changes outside mask")
        if int(d_pb.sum()) != int(mask.sum()) or int(d_pr.sum()) != int(mask.sum()):
            v06.append(f"{sid} changed px {int(d_pb.sum())}/{int(d_pr.sum())} != teamPx {int(mask.sum())}")
        mb = a_b[..., :3][mask].astype(np.float32); mr = a_r[..., :3][mask].astype(np.float32)
        dist = float(np.linalg.norm(mb.mean(0) - mr.mean(0)))
        if dist < 100.0:
            v06.append(f"{sid} blue/red mean dist {dist:.1f} < 100")
        # 蓝/红精灵的占位带 = 蓝/红方三档颜色（base 像素数应与占位 base 像素数一致）
        nb_base = int(((a_b[..., 0] == fac_rgb["blue"]["base"][0]) & (a_b[..., 1] == fac_rgb["blue"]["base"][1]) & (a_b[..., 2] == fac_rgb["blue"]["base"][2]) & (a_b[..., 3] == 255)).sum())
        nr_base = int(((a_r[..., 0] == fac_rgb["red"]["base"][0]) & (a_r[..., 1] == fac_rgb["red"]["base"][1]) & (a_r[..., 2] == fac_rgb["red"]["base"][2]) & (a_r[..., 3] == 255)).sum())
        n_key_base = int(((mask) & (shade_idx == 0)).sum())
        if nb_base != n_key_base or nr_base != n_key_base:
            v06.append(f"{sid} faction base px {nb_base}/{nr_base} != {n_key_base}")
    rec("V04.palette_quantized", not v04, f"placeholders={n_ph} off_palette={len(v04)} {v04[:3]}")
    rec("V05.team_regions_identified", not v05, f"placeholders={n_ph} errors={len(v05)} {v05[:3]}")
    rec("V06.faction_replace_byte_exact", not v06, f"placeholders={n_ph} errors={len(v06)} {v06[:3]}")

    # ---------- V07 动画图集 ----------
    errs = []
    from v3_types import TYPES as V3TYPES, ANIM_SEQS
    spec_by = {t["type"]: t for t in V3TYPES}
    seqs = ameta.get("sequences", {})
    n_seq = sum(len(v) for v in seqs.values())
    n_fr = sum(d["frames"] for v in seqs.values() for d in v.values())
    if n_seq != 68 or n_fr != 408 or ameta["atlas"]["sequences"] != 68 or ameta["atlas"]["frames"] != 408:
        errs.append(f"seq/frames {n_seq}/{n_fr}")
    if sorted(seqs.keys()) != sorted(ALL_TYPES):
        errs.append("anim types mismatch")
    if md5f(ANIM_PNG) != ameta["atlas"]["md5"]:
        errs.append("anim md5 mismatch")
    atc = ameta.get("teamColor", {})
    if atc.get("mode") != "placeholder+shader-swap" or atc.get("teamColorKey") != "#e6eaec":
        errs.append("anim teamColor meta")
    anim_im = Image.open(ANIM_PNG).convert("RGBA"); arr_an = np.array(anim_im)
    if anim_im.size != (ameta["atlas"]["width"], ameta["atlas"]["height"]):
        errs.append("anim size mismatch")
    strips_ok = 0; frame_min_px = 10 ** 9; frame_min_reg = 10 ** 9; frames_checked = 0
    occ_an = np.zeros((anim_im.size[1], anim_im.size[0]), np.int32)
    for tid in ALL_TYPES:
        if sorted(seqs[tid].keys()) != sorted(ANIM_SEQS):
            errs.append(f"{tid} seq keys {sorted(seqs[tid].keys())}")
            continue
        for seq in ANIM_SEQS:
            d = seqs[tid][seq]
            n, fps = spec_by[tid]["anim"][seq]
            if d["frames"] != n or d["fps"] != fps:
                errs.append(f"{tid}:{seq} frames/fps {d['frames']}/{d['fps']} != {n}/{fps}")
            if d["loop"] != (seq != "action"):
                errs.append(f"{tid}:{seq} loop flag")
            dm_want = 0 if seq != "dmg" else (2 if tid in FUSION else 1)
            if d["dmgLevel"] != dm_want:
                errs.append(f"{tid}:{seq} dmgLevel {d['dmgLevel']} != {dm_want}")
            x, y, w, h = d["atlasRect"]; W, H = d["frameSize"]
            if w != W * n or h != H:
                errs.append(f"{tid}:{seq} atlasRect size")
            if x < 0 or y < 0 or x + w > anim_im.size[0] or y + h > anim_im.size[1]:
                errs.append(f"{tid}:{seq} rect OOB"); continue
            occ_an[y:y + h, x:x + w] += 1
            crop = arr_an[y:y + h, x:x + w]
            sp_p = os.path.join(ANIM, d["strip"])
            if not os.path.isfile(sp_p):
                errs.append(f"{tid}:{seq} strip missing"); continue
            st = np.array(Image.open(sp_p).convert("RGBA"))
            if st.shape == crop.shape and np.array_equal(st, crop):
                strips_ok += 1
            else:
                errs.append(f"{tid}:{seq} strip != atlasRect")
            for fi in range(n):
                fr = crop[:, fi * W:(fi + 1) * W]
                frames_checked += 1
                m = np.zeros(fr.shape[:2], bool)
                for k in keys:
                    m |= (fr[..., 0] == k[0]) & (fr[..., 1] == k[1]) & (fr[..., 2] == k[2]) & (fr[..., 3] == 255)
                cnt = int(m.sum()); frame_min_px = min(frame_min_px, cnt)
                lab, nr = ndimage.label(m, structure=np.ones((3, 3), int))
                big = sum(1 for i in range(1, nr + 1) if int((lab == i).sum()) >= 10)
                frame_min_reg = min(frame_min_reg, big)
                if cnt < 400 or big < 2:
                    errs.append(f"{tid}:{seq} f{fi} team px={cnt} regions={big}")
                # 帧像素 ∈ 调色板 ∪ 占位三档（不透明）
                mx_ = fr[..., :3].max(-1).astype(np.int32); mn_ = fr[..., :3].min(-1).astype(np.int32)
                sat_ = (mx_ - mn_) / np.maximum(mx_, 1)
                fz = (fr[..., 3] == 255) & (mx_ >= 26) & ~((mx_ < 34) & (sat_ < 0.137))
                uq = np.unique(fr[..., :3][fz].reshape(-1, 3), axis=0)
                bf = [tuple(int(v) for v in c) for c in uq if tuple(int(v) for v in c) not in pal_set and tuple(int(v) for v in c) not in key_set]
                if bf:
                    errs.append(f"{tid}:{seq} f{fi} off-palette {bf[:2]}")
                    break
    if int(occ_an.max()) > 1:
        errs.append("anim atlasRect overlap")
    rec("V07.anim_atlas", not errs,
        f"seqs={n_seq} frames={n_fr} strips_ok={strips_ok}/68 atlas={anim_im.size} min_team_px/frame={frame_min_px} min_team_regions/frame={frame_min_reg} errors={errs[:4]}")

    # ---------- V08 演示页契约 ----------
    errs = []
    html = open(HTML, encoding="utf-8").read()
    for tok in ("BUILD 3.1.0", "SMOOTH v3 ATLAS ONLINE", "v3TeamSwap", "uTeamB", "uTeamR", "aFaction", "damaged_red", "v3TeamSwap(c.rgb, vFac)", "teamColor"):
        if tok not in html:
            errs.append(f"html missing token {tok!r}")
    m1 = re.search(r"window\.__BUILDING_META__ = (\{.*?\});</script>", html, re.S)
    m2 = re.search(r"window\.__ANIM_META__ = (\{.*?\});</script>", html, re.S)
    mb64 = re.search(r"window\.__BUILDINGS_ATLAS_URL__ = \"data:image/png;base64,([A-Za-z0-9+/=]+)\"", html)
    mab64 = re.search(r"window\.__ANIM_ATLAS_URL__ = \"data:image/png;base64,([A-Za-z0-9+/=]+)\"", html)
    if not (m1 and m2 and mb64 and mab64):
        errs.append("html meta/b64 anchors missing")
    else:
        bm = json.loads(m1.group(1)); am = json.loads(m2.group(1))
        if bm["atlas"]["spriteCount"] != 114 or bm["atlas"]["typeCount"] != 17 or len(bm["types"]) != 17:
            errs.append("html bld meta counts")
        if any(not t.get("theory", {}).get("basis") for t in bm["types"]):
            errs.append("html bld meta theory missing")
        if bm["sources"]["building"]["md5"] != meta["atlas"]["md5"] or bm["sources"]["anim"]["md5"] != ameta["atlas"]["md5"]:
            errs.append("html sources md5 mismatch")
        if md5b(base64.b64decode(mb64.group(1))) != meta["atlas"]["md5"]:
            errs.append("html embedded building png md5 mismatch")
        if md5b(base64.b64decode(mab64.group(1))) != ameta["atlas"]["md5"]:
            errs.append("html embedded anim png md5 mismatch")
        if am["atlas"]["sequences"] != 68 or am["atlas"]["frames"] != 408 or len(am["sequences"]) != 17:
            errs.append("html anim meta counts")
        if am.get("teamColor", {}).get("mode") != "placeholder+shader-swap":
            errs.append("html anim meta teamColor missing")
        if bm.get("anim", {}).get("teamColor", {}).get("mode") != "placeholder+shader-swap":
            errs.append("html merged anim.teamColor missing")
        if sorted(bm["roster"]["oneByOne"] + bm["roster"]["twoByTwo"]) != sorted(ALL_TYPES) or len(bm["roster"]["twoByTwo"]) != 8:
            errs.append("html roster split")
    rec("V08.html_contract", not errs, f"html={os.path.getsize(HTML)}B errors={errs[:4]}")

    # ---------- V09 受保护文件 ----------
    prot = load_protected()
    allp = OrderedDict()
    allp.update(prot["V1_PROTECTED"]); allp.update(V2_PROTECTED); allp.update(prot["OLD_ZIPS"])
    changed = []
    for rel, want in allp.items():
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            p2 = os.path.join(os.path.dirname(ROOT), rel)
            p = p2 if os.path.isfile(p2) else p
        if not os.path.isfile(p):
            changed.append(f"{rel}:missing")
        elif md5f(p) != want:
            changed.append(f"{rel}:md5")
    rec("V09.v1_v2_protected_md5", not changed, f"protected={len(allp)} changed={changed[:5]}")

    # ---------- V10 截图 / 展示板 ----------
    miss = []; small = []
    for n in SHOT_NAMES:
        p = os.path.join(ROOT, "shots", n + ".png")
        if not os.path.isfile(p):
            miss.append(n)
        elif os.path.getsize(p) < 20000:
            small.append((n, os.path.getsize(p)))
    rec("V10.shots_exist", not miss and not small, f"want={len(SHOT_NAMES)} missing={miss} too_small={small}")

    # ---------- V11 确定性抽样（重渲 → 与图集裁剪逐字节相等） ----------
    errs = []
    try:
        import gen_v3_atlas as G
        samples = [("laser_tower", 0, "blue", "laser_tower_intact"), ("printer_factory", 1, "red", "printer_factory_damaged_red"),
                   ("silo", 0, "placeholder", "silo_intact_placeholder"), ("fusion_titan", 2, "blue", "fusion_titan_damaged_l2")]
        for tid, dmg, variant, sid in samples:
            e = by_id[sid]
            x, y, w, h = e["atlasRect"]
            img, _, _, _, _ = G.render_sprite(tid, dmg, variant, top=meta["roster"]["topAlloc"][tid])
            arr = np.array(img)
            crop = arr_at[y:y + h, x:x + w]
            if arr.shape != crop.shape:
                errs.append(f"{sid} re-render shape {arr.shape} != atlas {crop.shape}")
            elif not np.array_equal(arr, crop):
                d = np.any(arr != crop, axis=-1); ys_, xs_ = np.where(d)
                errs.append(f"{sid} re-render != atlas crop (diff_px={int(d.sum())}, bbox={[int(xs_.min()), int(ys_.min()), int(xs_.max()), int(ys_.max())]})")
        rec("V11.deterministic_sample", not errs, f"samples={len(samples)} errors={errs}")
    except Exception as ex:  # noqa
        rec("V11.deterministic_sample", False, f"exception: {type(ex).__name__}: {ex}")

    # ---------- 汇总 ----------
    passed = sum(1 for v in results.values() if v["ok"])
    failed = [k for k, v in results.items() if not v["ok"]]
    with open(RES_PATH, "w", encoding="utf-8") as f:
        json.dump({"suite": "verify_v3", "version": meta.get("version"), "passed": passed, "total": len(results), "failed": failed,
                   "atlas_md5": meta["atlas"]["md5"], "anim_md5": ameta["atlas"]["md5"], "items": results}, f, ensure_ascii=False, indent=1)
    print(f"\n== verify_v3: {passed}/{len(results)} passed; failed={failed}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())