#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合成 v3 演示页 tactical_grid_v3.html（v6 地形 + 17 类全新建筑 114 精灵 = 蓝/红/占位 × 38 状态 + 68 序列 / 408 帧占位动画）：
  原版 tactical_grid HTML 外壳 + terrain v6 图集/脚本（demo_script.js）
  + building_atlas_v3（单一图集：15 std×6 + 2 fusion×12 = 114 精灵；每状态含 blue / red / placeholder 三变体）
  + anim_v3/anim_atlas_v3（离线帧动画图集：17 类 × idle/active/action/dmg = 68 序列 / 408 帧，占位色帧 + 运行时着色器按 aFaction 实时换蓝/红）
  + buildings_ext.js（零改动）+ fusion_ext.js（零改动）+ v2_ext.js（零改动）+ v3_ext.js（17 类短名/预置布局/动画层/控制条/小地图/图标）
  不改动 v1/v2 任何产物（tactical_grid_v2.html、*_v2.* 等）。
"""
import base64
import copy
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_HTML = os.path.join(ROOT, "tactical_grid_original.html")
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "tactical_grid_v3.html")
TITLE = "TACTICAL GRID // SMOOTH v3"
VER = "BUILD 3.1.0"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    if n < count:
        raise SystemExit(f"build_v3_html: anchor not found ({n}<{count}): {old[:70]!r}")
    return s.replace(old, new)


with open(SRC_HTML, encoding="utf-8") as f:
    html = f.read()
head, _ = html.split('<script type="importmap">', 1)

# ---- 地形图集 / 元数据（v6，只读） ----
with open(os.path.join(BUILD, "terrain_atlas.png"), "rb") as f:
    terrain_bytes = f.read()
terrain_b64 = base64.b64encode(terrain_bytes).decode("ascii")
with open(os.path.join(BUILD, "terrain_atlas.json"), encoding="utf-8") as f:
    meta = json.load(f)

# ---- 建筑图集 v3.1（单一图集，114 精灵：蓝/红/占位） ----
with open(os.path.join(BUILD, "building_atlas_v3.png"), "rb") as f:
    bld_png_bytes = f.read()
with open(os.path.join(BUILD, "building_atlas_v3.json"), encoding="utf-8") as f:
    bmeta = json.load(f)
assert bmeta["atlas"]["md5"] == hashlib.md5(bld_png_bytes).hexdigest(), "building_atlas_v3 md5 mismatch"
bld_b64 = base64.b64encode(bld_png_bytes).decode("ascii")

# ---- 动画图集 v3（68 序列 / 408 帧） ----
with open(os.path.join(BUILD, "anim_v3", "anim_atlas_v3.png"), "rb") as f:
    anim_png_bytes = f.read()
with open(os.path.join(BUILD, "anim_v3", "anim_atlas_v3.json"), encoding="utf-8") as f:
    ameta = json.load(f)
assert ameta["atlas"]["md5"] == hashlib.md5(anim_png_bytes).hexdigest(), "anim_atlas_v3 md5 mismatch"
assert ameta["atlas"]["width"] == ameta.get("atlas", {}).get("width"), "anim atlas meta"
anim_b64 = base64.b64encode(anim_png_bytes).decode("ascii")

# ---- 合并元数据：__BUILDING_META__ = building_atlas_v3.json + anim 声明 ----
cmeta = copy.deepcopy(bmeta)
cmeta["name"] = "TACTICAL GRID // SMOOTH v3"
cmeta["runtimeBuilder"] = "tools/build_v3_html.py"
cmeta["anim"] = {
    "version": ameta["version"], "kind": ameta["kind"], "generator": ameta["generator"],
    "source": "build/anim_v3/anim_atlas_v3.json", "atlas": ameta["atlas"], "semantics": ameta.get("semantics"),
    "teamColor": ameta.get("teamColor"),
    "note": ameta.get("note"),
    "sequences": {t: {s: {"frames": d["frames"], "fps": d["fps"], "loop": d["loop"], "dmgLevel": d["dmgLevel"],
                           "frameSize": d["frameSize"], "atlasRect": d["atlasRect"], "strip": d["strip"]} for s, d in seqs.items()}
                  for t, seqs in ameta["sequences"].items()},
}
for t in cmeta["types"]:
    if t["type"] in ameta["sequences"]:
        t["anim"] = {s: {"frames": d["frames"], "fps": d["fps"], "loop": d["loop"], "dmgLevel": d["dmgLevel"]} for s, d in ameta["sequences"][t["type"]].items()}
        t["animStrip"] = {s: d["strip"] for s, d in ameta["sequences"][t["type"]].items()}
cmeta["roster"]["anim"] = {"sequences": ameta["atlas"]["sequences"], "frames": ameta["atlas"]["frames"],
                           "perType": {t: ["idle", "active", "action", "dmg"] for t in ameta["sequences"]}}
cmeta["sources"] = {"terrain": {"image": "terrain_atlas.png", "md5": hashlib.md5(terrain_bytes).hexdigest()},
                    "building": {"image": "building_atlas_v3.png", "md5": hashlib.md5(bld_png_bytes).hexdigest()},
                    "anim": {"image": "anim_v3/anim_atlas_v3.png", "md5": hashlib.md5(anim_png_bytes).hexdigest()}}
bmeta = cmeta

index = {e["name"]: [e["col"], e["row"]] for e in meta["sprites"]}


def _flat_s0(m):
    sp = m.get("sprites", {})
    if "any" in sp:
        return [sp["any"]]
    fl = sp.get("flat")
    if isinstance(fl, dict):
        v = fl.get("s0") or next(iter(fl.values()))
        if v and isinstance(v[0], list):
            v = v[0]
        return v or []
    if fl and isinstance(fl[0], list):
        return fl[0]
    return fl or []


mats = []
for m in meta["materials"]:
    mats.append({
        "key": m["key"], "id": m["id"], "name": m["name"], "color": m["color"], "walkable": m["walkable"],
        "elevatable": bool(m.get("elevatable", False)), "flat": _flat_s0(m),
    })
_merge = ((meta.get("cover") or {}).get("pond") or {}).get("merge") or {}
demo_meta = {
    "index": index, "materials": mats, "objects": [o["name"] for o in meta["objects"]],
    "heightStep": meta["heightStepWorld"], "maxLevel": len(meta["heightLevels"]) - 1,
    "cols": meta["columns"], "rows": meta["rows"], "heightTint": meta.get("heightTint"),
    "slopes": {"materials": meta["slope"]["materials"], "dirs": meta["slope"]["dirs"], "baseLevels": meta["slope"]["baseLevels"]},
    "cover": {
        "snowMaterials": meta["cover"]["snow"]["materials"], "pondMaterials": meta["cover"]["pond"]["materials"],
        "states": meta["cover"]["states"], "snowObjectMap": meta["cover"]["snowObjects"]["map"], "snowObjects": meta["cover"]["snowObjects"]["sprites"],
    },
    "styles": meta.get("styles", {}), "merge": {"connectProbability": _merge.get("connectProbability", 0.68)}, "variants": meta.get("variants", {}),
}

# ---- HTML 文案 / 样式 ----
head = must_replace(head, "<title>TACTICAL GRID // FUI</title>", "<title>TACTICAL GRID // SMOOTH v3 · ANIM</title>")
BLD_CSS = """
  /* ===== SMOOTH v3（在 v2 紧凑样式上再收一档：容纳 17 项 BUILD 列表 + 动画读数） ===== */
  #rightbar { padding: 7px 10px 2px; gap: 1px; }
  #rightbar .kv { padding: 1px 0; }
  #rightbar .panel-title { padding-bottom: 2px; margin-top: 1px; }
  #rightbar .panel-title + .panel-title, #rightbar .kv + .panel-title,
  #rightbar #minimap-wrap + .panel-title, #rightbar .build-grid + .panel-title,
  #rightbar .build-ctrl + .panel-title, #rightbar .bld-stats + .panel-title { margin-top: 4px; }
  #minimap-wrap { width: 56%; margin: 0 auto; }
  .build-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2px; flex-shrink: 0; }
  .build-item { display: flex; align-items: center; gap: 3px; padding: 1px 3px; min-width: 0; height: 27px;
    background: rgba(0,229,255,0.035); border: 1px solid rgba(0,229,255,0.16); color: var(--fui-text);
    font-family: inherit; cursor: pointer; text-align: left; transition: background .12s, border-color .12s, box-shadow .12s; }
  .build-item:hover { background: rgba(0,229,255,0.10); border-color: rgba(0,229,255,0.5); }
  .build-item.active { background: rgba(0,229,255,0.16); border-color: var(--fui-cyan);
    box-shadow: inset 0 0 8px rgba(0,229,255,0.28), 0 0 6px rgba(0,229,255,0.25); }
  .build-item .bi-ic { width: 24px; height: 24px; flex-shrink: 0; image-rendering: pixelated;
    background: rgba(0,10,16,0.55); border: 1px solid rgba(0,229,255,0.14); }
  .build-item .bi-tx { display: flex; flex-direction: column; min-width: 0; line-height: 1.12; }
  .build-item .bi-tx b { font-size: 8.5px; font-weight: 600; color: #d7f3f7; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; letter-spacing: 0.01em; }
  .build-item .bi-tx i { font-style: normal; font-size: 7px; color: var(--fui-text-dim); white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; letter-spacing: 0.02em; }
  .build-item[data-type^="fusion_"] { background: rgba(111,216,255,0.07); border-color: rgba(124,232,255,0.38); }
  .build-item[data-type^="fusion_"] .bi-tx b { color: #b9f1ff; }
  .build-item[data-type^="fusion_"].active { background: rgba(124,232,255,0.20); border-color: #7ce8ff;
    box-shadow: inset 0 0 9px rgba(124,232,255,0.34), 0 0 8px rgba(79,195,247,0.42); }
  .build-ctrl { display: grid; grid-template-columns: 1fr 1fr; gap: 3px; flex-shrink: 0; margin-top: 2px; }
  .build-ctrl .fui-btn { padding: 3px 2px; font-size: 8.5px; letter-spacing: 0.05em; }
  .build-ctrl .fui-btn#btn-reset { grid-column: 1 / -1; }
  .fui-btn.active { background: rgba(255,138,61,0.18); border-color: var(--fui-orange); color: var(--fui-orange);
    box-shadow: 0 0 6px rgba(255,138,61,0.35); }
  #build-mode-tag { color: var(--fui-orange); font-size: 8px; margin-left: auto; letter-spacing: 0.06em; }
  .kv.bld-kv { flex-direction: column; align-items: flex-start; gap: 1px; padding: 2px 0 3px; }
  .kv.bld-kv .k { font-size: 8px; letter-spacing: 0.12em; }
  .kv.bld-kv .v { max-width: 100%; width: 100%; text-align: left; font-size: 10.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .bld-stats { display: flex; flex-direction: column; flex-shrink: 0; }

  /* ===== 动画控制条（浮于视口顶部；v3_ext.js 动态插入 #animctl） ===== */
  #animctl { position: absolute; top: 10px; left: 0; right: 0; margin: 0 auto; width: max-content; z-index: 14;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 3px; max-width: calc(100% - 28px);
    padding: 4px 6px; pointer-events: auto;
    background: linear-gradient(180deg, rgba(8,22,30,0.92), rgba(4,12,18,0.92));
    border: 1px solid rgba(0,229,255,0.40);
    box-shadow: 0 0 14px rgba(0,229,255,0.18), inset 0 0 10px rgba(0,229,255,0.06); }
  #animctl .ac-tag { font-size: 8.5px; letter-spacing: 0.16em; color: var(--fui-cyan); padding: 0 3px 0 2px; font-weight: 700; }
  #animctl .ac-sep { width: 1px; height: 16px; background: rgba(0,229,255,0.28); margin: 0 2px; }
  #animctl .ac-btn { font-family: inherit; font-size: 9px; letter-spacing: 0.03em; padding: 3px 6px; min-height: 21px;
    background: rgba(0,229,255,0.06); border: 1px solid rgba(0,229,255,0.24); color: #cfeaf0; cursor: pointer; white-space: nowrap;
    transition: background .12s, border-color .12s, box-shadow .12s; }
  #animctl .ac-btn:hover { background: rgba(0,229,255,0.16); border-color: var(--fui-cyan); }
  #animctl .ac-btn.on { background: rgba(0,229,255,0.22); border-color: var(--fui-cyan); color: #fff;
    box-shadow: inset 0 0 8px rgba(0,229,255,0.25), 0 0 6px rgba(0,229,255,0.30); }
  #animctl .ac-btn.hot { border-color: rgba(255,138,61,0.55); color: #ffb27a; background: rgba(255,138,61,0.08); }
  #animctl .ac-btn.hot:hover { background: rgba(255,138,61,0.22); border-color: var(--fui-orange); }
  #animctl .ac-btn:active { transform: translateY(1px); }

  @media (max-width: 900px) {
    #rightbar { padding: 5px 6px 4px; gap: 2px; }
    #minimap-wrap { width: 100%; }
    .build-item .bi-tx i { display: none; }
    .kv.bld-kv .v { font-size: 9px; }
    #animctl { top: 6px; padding: 3px 5px; gap: 2px; }
    #animctl .ac-btn { font-size: 8px; padding: 2px 5px; min-height: 19px; }
  }
  @media (max-width: 600px) {
    .build-grid { grid-template-columns: 1fr; }
    .build-item { height: 26px; }
    .build-item .bi-ic { width: 22px; height: 22px; }
    .build-ctrl { grid-template-columns: 1fr; }
    .build-ctrl .fui-btn#btn-reset { grid-column: auto; }
    .kv.bld-kv .v { font-size: 9px; }
    #topbar { padding: 0 8px; }
    .brand { gap: 4px; }
    .brand .glyph { font-size: 11px; }
    .brand-name { font-size: 10.5px; letter-spacing: 0.08em; }
    .top-readouts { gap: 6px; }
    .ro { gap: 2px; }
    .ro-k { font-size: 6.5px; letter-spacing: 0.04em; }
    .ro-v { font-size: 9.5px; min-width: 0; }
    #leftbar { padding: 5px 4px; }
    .type-row { padding: 3px 3px; gap: 4px; }
    .type-row .tname { white-space: nowrap; font-size: 8.5px; letter-spacing: 0; overflow: hidden; text-overflow: ellipsis; }
    .type-row .tid { font-size: 7px; }
    #bottombar .status { white-space: nowrap; overflow: hidden; min-width: 0; }
    #ro-status { display: inline-block; vertical-align: bottom; max-width: 40vw; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    #bottombar .ver { white-space: nowrap; }
    #rightbar .kv { gap: 5px; align-items: flex-start; }
    #rightbar .kv .k { font-size: 8px; letter-spacing: 0.03em; flex-shrink: 0; line-height: 1.25; }
    #rightbar .kv .v { font-size: 8.5px; min-width: 0; text-align: right; white-space: normal; overflow-wrap: anywhere; line-height: 1.3; }
    .bld-stats .kv { flex-direction: column; gap: 1px; }
    .bld-stats .kv .v { text-align: left; font-size: 9px; }
    .kv.bld-kv .k { font-size: 7.5px; }
    .kv.bld-kv .v { font-size: 8.5px; white-space: normal; overflow-wrap: anywhere; }
    #animctl { top: 5px; padding: 3px 4px; gap: 2px; max-width: calc(100% - 14px); }
    #animctl .ac-tag, #animctl .ac-opt, #animctl .ac-sep { display: none; }
    #animctl .ac-btn { font-size: 7.5px; padding: 2px 4px; min-height: 18px; letter-spacing: 0; }
  }
</style>"""
head = must_replace(head, "</style>", BLD_CSS)
head = must_replace(head, '<span class="brand-sub">// SECTOR-7G</span>', '<span class="brand-sub">// SECTOR-7G · SMOOTH OPS · ANIM</span>')
head = must_replace(head, '<span class="tick"></span>TILE TYPES</div>', '<span class="tick"></span>MATERIALS</div>')

# 整个右栏重建（保留 minimap canvas / 所有地形读数 id）
bmeta_atlas = bmeta["atlas"]
anim_atlas = ameta["atlas"]
NEW_RIGHTBAR = f'''<aside id="rightbar" class="fui-panel">
    <div class="panel-title"><span class="tick"></span>MINIMAP</div>
    <div id="minimap-wrap">
      <canvas id="minimap"></canvas>
    </div>

    <div class="panel-title"><span class="tick"></span>BUILD<span id="build-mode-tag"></span></div>
    <div class="build-grid" id="build-grid"></div>
    <div class="build-ctrl">
      <button id="btn-state" class="fui-btn" title="切换全部建筑 intact / damaged（聚变电站 damaged = L3 严重损毁）">STATE · INTACT</button>
      <button id="btn-demolish" class="fui-btn" title="拆除模式：点击建筑拆除（或直接右键建筑）">DEMOLISH</button>
      <button id="btn-reset" class="fui-btn" title="恢复预置基地（17 类新建筑全阵容：8×2×2 + 9×1×1 = 41 格）">RESET BASE</button>
    </div>

    <div class="bld-stats">
      <div class="kv"><span class="k">BUILDINGS</span><span class="v" id="ro-buildings">--</span></div>
      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>

    <div class="panel-title"><span class="tick"></span>MAP DATA</div>
    <div class="kv"><span class="k">GRID</span><span class="v">256 × 192</span></div>
    <div class="kv"><span class="k">PROJECTION</span><span class="v">ISO 2:1 · 30/45°</span></div>
    <div class="kv"><span class="k">BLD ATLAS</span><span class="v">{bmeta_atlas["width"]}×{bmeta_atlas["height"]} · {bmeta_atlas["spriteCount"]} SPR</span></div>
    <div class="kv"><span class="k">ANIM</span><span class="v" id="ro-anim">{anim_atlas["sequences"]} SEQ · {anim_atlas["frames"]} FR</span></div>
    <div class="kv"><span class="k">STYLE</span><span class="v" id="ro-style">SMOOTH v3 · light</span></div>

    <div class="panel-title"><span class="tick"></span>TARGET</div>
    <div class="kv"><span class="k">COL</span><span class="v" id="r-col">--</span></div>
    <div class="kv"><span class="k">ROW</span><span class="v" id="r-row">--</span></div>
    <div class="kv"><span class="k">TYPE</span><span class="v" id="r-type">--</span></div>
    <div class="kv"><span class="k">HEIGHT</span><span class="v" id="r-walk">--</span></div>
    <div class="kv"><span class="k">OBJECTS</span><span class="v" id="r-obj">--</span></div>
    <div class="kv bld-kv"><span class="k">BUILDING</span><span class="v" id="r-bld">--</span></div>
    <div class="kv bld-kv"><span class="k">STATE</span><span class="v" id="r-bldstate">--</span></div>
    <div class="kv bld-kv"><span class="k">FOOTPRINT</span><span class="v" id="r-bldfp">--</span></div>
  </aside>'''
head, n_sub = re.subn(r'<aside id="rightbar" class="fui-panel">.*?</aside>', lambda m: NEW_RIGHTBAR, head, count=1, flags=re.S)
if n_sub != 1:
    raise SystemExit("build_v3_html: rightbar block not found")

head = must_replace(
    head,
    '<span class="status"><i class="pulse"></i>SYSTEM READY</span>',
    '<span class="status"><i class="pulse"></i><span id="ro-status">SYSTEM READY</span></span>',
)
head = must_replace(head, '<span class="ver">BUILD 0.5.2</span>', f'<span class="ver">{VER}</span>')
head = must_replace(
    head,
    '<span class="hint">EDGE · SCROLL　　R · RESET　　F · FULLSCREEN</span>',
    '<span class="hint">EDGE · SCROLL　　R · RESET VIEW　　F · FULLSCREEN　　CLICK · PLACE　　RMB · DEMOLISH　　ESC · CANCEL</span>',
)

# ---- 脚本合并：demo_script.js（注入地形 meta）+ buildings_ext.js + fusion_ext.js + v2_ext.js + v3_ext.js ----
with open(os.path.join(ROOT, "tools", "demo_script.js"), encoding="utf-8") as f:
    script = f.read()
if "__ATLAS_META__" not in script:
    raise SystemExit("demo_script.js missing __ATLAS_META__ placeholder")
script = script.replace("__ATLAS_META__", json.dumps(demo_meta, separators=(",", ":"), ensure_ascii=False))
with open(os.path.join(ROOT, "tools", "buildings_ext.js"), encoding="utf-8") as f:
    ext = f.read()
with open(os.path.join(ROOT, "tools", "fusion_ext.js"), encoding="utf-8") as f:
    fext = f.read()
with open(os.path.join(ROOT, "tools", "v2_ext.js"), encoding="utf-8") as f:
    vext2 = f.read()
with open(os.path.join(ROOT, "tools", "v3_ext.js"), encoding="utf-8") as f:
    vext3 = f.read()

importmap = '''<script type="importmap">
{
  "imports": {
    "three": "https://unpkg.com/three@0.160.0/build/three.module.js"
  }
}
</script>
'''

out = (
    head
    + '<script>window.__ATLAS_URL__ = "data:image/png;base64,' + terrain_b64 + '";</script>\n'
    + '<script>window.__BUILDING_META__ = ' + json.dumps(bmeta, separators=(",", ":"), ensure_ascii=False) + ';</script>\n'
    + '<script>window.__BUILDINGS_ATLAS_URL__ = "data:image/png;base64,' + bld_b64 + '";</script>\n'
    + '<script>window.__ANIM_META__ = ' + json.dumps(ameta, separators=(",", ":"), ensure_ascii=False) + ';</script>\n'
    + '<script>window.__ANIM_ATLAS_URL__ = "data:image/png;base64,' + anim_b64 + '";</script>\n'
    + importmap
    + '<script type="module">\n'
    + script
    + "\n/* ===== buildings extension (v1, unchanged) ===== */\n"
    + ext
    + "\n/* ===== fusion extension (v1, unchanged) ===== */\n"
    + fext
    + "\n/* ===== smooth v2 extension (unchanged) ===== */\n"
    + vext2
    + "\n/* ===== v3 roster + animation extension ===== */\n"
    + vext3
    + "\n</script>\n</body>\n</html>\n"
)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(out)
print("wrote", OUT, len(out), "bytes; terrain sprites:", len(index), "; types:", len(bmeta["types"]), "; sprites:", bmeta_atlas["spriteCount"],
      "; anim seq/frames:", anim_atlas["sequences"], "/", anim_atlas["frames"], "; anim atlas:", anim_atlas["width"], "x", anim_atlas["height"])