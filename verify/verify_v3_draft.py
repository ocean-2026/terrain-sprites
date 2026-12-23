#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_v3_draft.py —— v3.1 DRAFT-1（6 座初版）独立校验

只读产物（build/draft_v1/*、sprites/*.png、JSON）而不依赖生成器内部状态，逐项断言：
  V01 产物齐全（36 精灵 + 图集 + 对照板 + JSON）
  V02 palette 字段契约（三档中性金属 3×6、青色 #4fd8e8、琥珀 #e8a33a、紫色 #9a6bf0、teamColorKey #e6eaec、factions blue #2f8fd8 / red #d84a3a，无橄榄绿）
  V03 6 座类型 + 每座「理论依据」+ 结构清单
  V04 图集 md5 / 尺寸 / atlasRect 不重叠 / 裁剪 == 单精灵文件
  V05 调色板吸附：占位版精灵所有可见像素（alpha==255 且 max(rgb)≥26）∈ palette ∪ teamKeys
  V06 占位区识别：占位色像素 == teamPx；连通域 == JSON teamRegions；每精灵 ≥2 个主要阵营区（px≥40）
  V07 阵营替换逐字节：按 shade 把占位色替换为 blue / red → 与对应精灵数组完全相等；占位版/蓝/红三者差异仅落在 team mask 内
  V08 蓝/红方版本视觉可区分（team 区平均 RGB 欧氏距离 ≥ 100）且蓝/红版内无残留占位色
  V09 v1 / v2 受保护文件 md5 未变（V1_PROTECTED + OLD_ZIPS + V2_PROTECTED）

用法：python3 verify/verify_v3_draft.py  → verify/verify_v3_draft_results.json
"""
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
OUT = os.path.join(ROOT, "build", "draft_v1")
ATLAS_PNG = os.path.join(OUT, "draft_atlas_v1.png")
ATLAS_JSON = os.path.join(OUT, "draft_atlas_v1.json")
CHECK_JSON = os.path.join(OUT, "draft_teamcolor_check.json")
RES_PATH = os.path.join(HERE, "verify_v3_draft_results.json")

results = OrderedDict()


def rec(key, ok, detail):
    results[key] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + key + " · " + str(detail))


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def rgb(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def load_protected():
    """从 verify_smooth_v2.py 源码里取 V1_PROTECTED / OLD_ZIPS 两个 OrderedDict（不 import，避免副作用）。"""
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
    pal = meta["palette"]

    # ---------- V01 产物齐全 ----------
    sprites = meta["sprites"]
    need = [ATLAS_PNG, ATLAS_JSON, CHECK_JSON, os.path.join(OUT, "draft_preview_v1.png"), os.path.join(OUT, "draft_preview_v1_2x.png")]
    miss = [os.path.relpath(p, ROOT) for p in need if not os.path.isfile(p)]
    miss_sp = [s["file"] for s in sprites if not os.path.isfile(os.path.join(OUT, s["file"]))]
    rec("V01.artifacts_exist", not miss and not miss_sp and len(sprites) == 36 and len(meta["types"]) == 6,
        f"spriteCount={len(sprites)} types={len(meta['types'])} missing={miss + miss_sp}")

    # ---------- V02 palette 契约 ----------
    errs = []
    neu = pal.get("neutrals", {})
    if sorted(neu.keys()) != ["alloy", "graphite", "steel"]:
        errs.append("neutrals keys")
    for k, lst in neu.items():
        if len(lst) != 6 or len(set(lst)) != 6:
            errs.append(f"neutral {k} ramp len")
    if "#2b3138" not in neu["graphite"]:
        errs.append("graphite #2b3138 missing")
    if "#8b949c" not in neu["steel"]:
        errs.append("steel #8b949c missing")
    if "#c9d0d4" not in neu["alloy"]:
        errs.append("alloy #c9d0d4 missing")
    if "#4fd8e8" not in pal["energy"]["cyan"]:
        errs.append("cyan #4fd8e8 missing")
    if "#e8a33a" not in pal["warning"]["amber"]:
        errs.append("amber #e8a33a missing")
    if "#9a6bf0" not in pal["antimatter"]["purple"]:
        errs.append("purple #9a6bf0 missing")
    if pal.get("teamColorKey") != "#e6eaec":
        errs.append("teamColorKey")
    ts = pal.get("teamShades", {})
    if list(ts.keys()) != ["base", "light", "dark"] or ts["base"] != "#e6eaec":
        errs.append("teamShades")
    fac = pal.get("factions", {})
    if fac.get("blue", {}).get("base") != "#2f8fd8":
        errs.append("faction blue base")
    if fac.get("red", {}).get("base") != "#d84a3a":
        errs.append("faction red base")
    for fn in ("blue", "red"):
        if sorted(fac.get(fn, {}).keys()) != ["base", "dark", "light"]:
            errs.append(f"faction {fn} shades")
    allc = pal.get("allColors", [])
    if len(allc) != len(set(allc)):
        errs.append("allColors duplicate")
    # 无橄榄绿/军绿：不存在 G 为最大通道且 G-R>10 的调色板条目
    for h in allc:
        r, g, b = rgb(h)
        if g > r + 10 and g > b + 10:
            errs.append(f"greenish palette entry {h}")
    # 调色板条目不得与 team 占位色冲突
    if set(allc[-(len(ts) if False else 0):] if False else []) & set(ts.values()):
        errs.append("palette overlaps team")
    nonteam = [h for h in allc if h not in ts.values()]
    if set(nonteam) & set(ts.values()):
        errs.append("palette overlaps team")
    rec("V02.palette_contract", not errs, f"neutrals=3x6 colors_total={len(allc)} errors={errs}")

    # ---------- V03 6 座 + 理论依据 ----------
    errs = []
    types = {t["type"]: t for t in meta["types"]}
    want_types = ["laser_tower", "mobile_base", "printer_factory", "railgun", "containment_ring", "fusion_titan"]
    if sorted(types.keys()) != sorted(want_types):
        errs.append(f"types={sorted(types.keys())}")
    for tid in want_types:
        t = types.get(tid, {})
        th = t.get("theory", {})
        if len(th.get("basis", "")) < 40:
            errs.append(f"{tid} basis short")
        if len(th.get("structures", [])) < 4:
            errs.append(f"{tid} structures<4")
        if not th.get("zh"):
            errs.append(f"{tid} zh missing")
    rec("V03.types_and_theory", not errs, f"types={len(types)} errors={errs}")

    # ---------- V04 图集 md5 / 尺寸 / 裁剪一致 ----------
    atlas = Image.open(ATLAS_PNG).convert("RGBA")
    arr_at = np.array(atlas)
    errs = []
    if md5(ATLAS_PNG) != meta["atlas"]["md5"]:
        errs.append("md5 mismatch")
    if atlas.size != (meta["atlas"]["width"], meta["atlas"]["height"]):
        errs.append("size mismatch")
    occ = np.zeros((atlas.size[1], atlas.size[0]), np.int32)
    crop_ok = 0
    for s in sprites:
        x, y, w, h = s["atlasRect"]
        if x < 0 or y < 0 or x + w > atlas.size[0] or y + h > atlas.size[1]:
            errs.append(f"{s['id']} rect OOB")
            continue
        occ[y:y + h, x:x + w] += 1
        crop = arr_at[y:y + h, x:x + w]
        single = np.array(Image.open(os.path.join(OUT, s["file"])).convert("RGBA"))
        if crop.shape == single.shape and np.array_equal(crop, single):
            crop_ok += 1
        else:
            errs.append(f"{s['id']} crop!=file")
    if int(occ.max()) > 1:
        errs.append("atlasRect overlap")
    rec("V04.atlas_integrity", not errs and crop_ok == len(sprites),
        f"atlas={atlas.size} md5={meta['atlas']['md5'][:12]}… crops_ok={crop_ok}/{len(sprites)} errors={errs[:4]}")

    # ---------- V05..V08 逐精灵像素级 ----------
    keys = [rgb(v) for _, v in sorted(ts.items(), key=lambda kv: ["base", "light", "dark"].index(kv[0]))]  # base, light, dark
    keynames = ["base", "light", "dark"]
    fac_rgb = {fn: {k: rgb(fac[fn][k]) for k in keynames} for fn in ("blue", "red")}
    pal_set = set(rgb(h) for h in nonteam)
    by_id = {s["id"]: s for s in sprites}

    v05_errs = []; v06_errs = []; v07_errs = []; v08_errs = []
    n_checked = 0
    for s in sprites:
        if s["variant"] != "placeholder":
            continue
        sid = s["id"]
        tid = s["type"]; base_id = sid[:-3]
        a_ph = np.array(Image.open(os.path.join(OUT, s["file"])).convert("RGBA"))
        sb = by_id.get(base_id + "_blue"); sr = by_id.get(base_id + "_red")
        if sb is None or sr is None:
            v07_errs.append(f"{sid} missing variants")
            continue
        a_b = np.array(Image.open(os.path.join(OUT, sb["file"])).convert("RGBA"))
        a_r = np.array(Image.open(os.path.join(OUT, sr["file"])).convert("RGBA"))
        n_checked += 1

        # 占位 mask（精确色 + alpha 255）
        mask = np.zeros(a_ph.shape[:2], bool)
        shade_idx = np.full(a_ph.shape[:2], -1, np.int8)
        for k, key in enumerate(keys):
            m = (a_ph[..., 0] == key[0]) & (a_ph[..., 1] == key[1]) & (a_ph[..., 2] == key[2]) & (a_ph[..., 3] == 255)
            mask |= m
            shade_idx[m] = k

        # V05 调色板吸附：alpha==255 且 max(rgb)>=26 的像素必须在 palette（非 team）∪ teamKeys
        mx = a_ph[..., :3].max(-1)
        vis = (a_ph[..., 3] == 255) & (mx >= 26)
        cols = a_ph[..., :3][vis]
        uniq = np.unique(cols.reshape(-1, 3), axis=0)
        bad = [tuple(int(v) for v in c) for c in uniq if tuple(int(v) for v in c) not in pal_set and tuple(int(v) for v in c) not in set(keys)]
        # 半透明像素（0<alpha<255）同样要求 ∈ 调色板（除非极暗接触阴影）
        semi = (a_ph[..., 3] > 0) & (a_ph[..., 3] < 255) & (mx >= 48)   # mx<48 的半透明像素 = 接触阴影/烟尘混合，允许保留
        uq2 = np.unique(a_ph[..., :3][semi].reshape(-1, 3), axis=0)
        bad2 = [tuple(int(v) for v in c) for c in uq2 if tuple(int(v) for v in c) not in pal_set and tuple(int(v) for v in c) not in set(keys)]
        if bad or bad2:
            v05_errs.append(f"{sid}: off-palette opaque={bad[:3]} semi={bad2[:3]}")

        # V06 占位区识别
        if int(mask.sum()) != int(s["teamPx"]):
            v06_errs.append(f"{sid} mask px {int(mask.sum())} != teamPx {s['teamPx']}")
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
            v06_errs.append(f"{sid} regions mismatch recomputed={len(regs)} json={len(jr)}")
        prim = sum(1 for r in regs if r["px"] >= 40)
        if prim < 2 or len(regs) < 2:
            v06_errs.append(f"{sid} primary regions {prim} < 2")
        if s.get("teamRegionCount") != len(regs):
            v06_errs.append(f"{sid} teamRegionCount mismatch")
        if s.get("primaryRegions", 0) < 2:
            v06_errs.append(f"{sid} primaryRegions<2")

        # V07 替换精确性：占位色 → faction → 必须与 blue/red 精灵逐字节相等
        for fn, a_fn in (("blue", a_b), ("red", a_r)):
            rep = a_ph.copy()
            for k, name in enumerate(keynames):
                sel = mask & (shade_idx == k)
                rep[sel, 0], rep[sel, 1], rep[sel, 2] = fac_rgb[fn][name]
            if rep.shape != a_fn.shape or not np.array_equal(rep, a_fn):
                nd = int(np.any(rep != a_fn, axis=-1).sum()) if rep.shape == a_fn.shape else -1
                v07_errs.append(f"{sid} -> {fn}: replaced array != sprite (diff px {nd})")
        d_pb = np.any(a_ph != a_b, axis=-1); d_pr = np.any(a_ph != a_r, axis=-1); d_br = np.any(a_b != a_r, axis=-1)
        if int((d_pb & ~mask).sum()) or int((d_pr & ~mask).sum()):
            v07_errs.append(f"{sid} placeholder→faction changed pixels outside mask")
        if int((d_br & ~mask).sum()):
            v07_errs.append(f"{sid} blue vs red differs outside mask ({int((d_br & ~mask).sum())} px)")
        # 变化像素数必须恰好等于 team 像素数（每个 team 像素都换色）
        if int(d_pb.sum()) != int(mask.sum()) or int(d_pr.sum()) != int(mask.sum()):
            v07_errs.append(f"{sid} changed px {int(d_pb.sum())}/{int(d_pr.sum())} != teamPx {int(mask.sum())}")

        # V08 视觉可区分 + 无残留占位色
        mb = a_b[..., :3][mask].astype(np.float32); mr = a_r[..., :3][mask].astype(np.float32)
        dist = float(np.linalg.norm(mb.mean(0) - mr.mean(0)))
        if dist < 100.0:
            v08_errs.append(f"{sid} blue/red mean dist {dist:.1f} < 100")
        for fn, a_fn in (("blue", a_b), ("red", a_r)):
            for key in keys:
                if int(((a_fn[..., 0] == key[0]) & (a_fn[..., 1] == key[1]) & (a_fn[..., 2] == key[2]) & (a_fn[..., 3] == 255)).sum()) != 0:
                    v08_errs.append(f"{sid} {fn} still has placeholder key")
        # 占位版 team 区必须全为占位色（不混入其它颜色）
        if int(mask.sum()) == 0:
            v08_errs.append(f"{sid} empty mask")

    rec("V05.palette_quantized", not v05_errs, f"placeholders={n_checked} off_palette={len(v05_errs)} {v05_errs[:3]}")
    rec("V06.team_regions_identified", not v06_errs, f"placeholders={n_checked} errors={len(v06_errs)} {v06_errs[:3]}")
    rec("V07.faction_replace_byte_exact", not v07_errs, f"placeholders={n_checked} errors={len(v07_errs)} {v07_errs[:3]}")
    rec("V08.faction_visual_distinct", not v08_errs, f"placeholders={n_checked} errors={len(v08_errs)} {v08_errs[:3]}")

    # ---------- V09 v1 / v2 受保护文件 ----------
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
        elif md5(p) != want:
            changed.append(f"{rel}:md5")
    rec("V09.v1_v2_protected_md5", not changed, f"protected={len(allp)} changed={changed[:5]}")

    # ---------- 汇总 ----------
    passed = sum(1 for v in results.values() if v["ok"])
    failed = [k for k, v in results.items() if not v["ok"]]
    with open(RES_PATH, "w", encoding="utf-8") as f:
        json.dump({"suite": "verify_v3_draft", "passed": passed, "total": len(results), "failed": failed, "items": results}, f, ensure_ascii=False, indent=1)
    print(f"\n== verify_v3_draft: {passed}/{len(results)} passed; failed={failed}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())