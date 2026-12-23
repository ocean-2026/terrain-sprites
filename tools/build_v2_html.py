#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合成 SMOOTH v2 演示页 tactical_grid_v2.html（聚变 v2 + 12 类建筑 v2 同屏）：
  原版 tactical_grid HTML 外壳 + terrain v6 图集/脚本（demo_script.js）
  + 建筑图集 v2（36 精灵）+ 聚变图集 v2（2 类型 × 4 状态 = 8 精灵）
  + buildings_ext.js（既有建筑层，零改动）+ fusion_ext.js（聚变扩展层，零改动）+ v2_ext.js（v2 小地图修正 / 文案）
  运行时把两张图集在构建阶段合成一张 combined atlas（building 在上、fusion 在下），
  并把 fusion 精灵的 atlasRect.y 加上偏移后合并进同一份 __BUILDING_META__ —— 于是
  既有拾取 / 落地 / 幽灵 / 蓝图 / 拆除 / 统计全部原样复用，只多出 2 个类型与 8 个精灵。
  不修改 tactical_grid_buildings.html、building_atlas.*、terrain v6 任何产物。
"""
import base64
import copy
import hashlib
import io
import json
import os
import re

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_HTML = os.path.join(ROOT, "tactical_grid_original.html")
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "tactical_grid_v2.html")
TITLE = "TACTICAL GRID // SMOOTH v2"
VER = "BUILD 2.2.0"
FUSION_PRESET_JS = "PRESET_LAYOUT.push(['fusion_titan', 8, 6], ['fusion_ring', 10, 5]);\n"


def must_replace(s, old, new, count=1):
    n = s.count(old)
    if n < count:
        raise SystemExit(f"build_fusion_html: anchor not found ({n}<{count}): {old[:70]!r}")
    return s.replace(old, new)


with open(SRC_HTML, encoding="utf-8") as f:
    html = f.read()
head, _ = html.split('<script type="importmap">', 1)

# ---- 地形图集 / 元数据 ----
with open(os.path.join(BUILD, "terrain_atlas.png"), "rb") as f:
    terrain_b64 = base64.b64encode(f.read()).decode("ascii")
with open(os.path.join(BUILD, "terrain_atlas.json"), encoding="utf-8") as f:
    meta = json.load(f)
with open(os.path.join(BUILD, "building_atlas_v2.png"), "rb") as f:
    bld_png_bytes = f.read()
with open(os.path.join(BUILD, "building_atlas_v2.json"), encoding="utf-8") as f:
    bmeta = json.load(f)
with open(os.path.join(BUILD, "fusion_atlas_v2.png"), "rb") as f:
    fus_png_bytes = f.read()
with open(os.path.join(BUILD, "fusion_atlas_v2.json"), encoding="utf-8") as f:
    fmeta = json.load(f)

# ---- 运行时合成图集：building_atlas（上）+ fusion_atlas（下） ----
b_img = Image.open(io.BytesIO(bld_png_bytes)).convert("RGBA")
f_img = Image.open(io.BytesIO(fus_png_bytes)).convert("RGBA")
assert fmeta["atlas"]["width"] == f_img.size[0] and fmeta["atlas"]["height"] == f_img.size[1]
OFF_Y = b_img.size[1]
CW = max(b_img.size[0], f_img.size[0])
CH = b_img.size[1] + f_img.size[1]
combined = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
combined.paste(b_img, (0, 0))
combined.paste(f_img, (0, OFF_Y))
buf = io.BytesIO()
combined.save(buf, format="PNG", optimize=True)
comb_bytes = buf.getvalue()
comb_b64 = base64.b64encode(comb_bytes).decode("ascii")
comb_md5 = hashlib.md5(comb_bytes).hexdigest()

# ---- 合并元数据 ----
cmeta = copy.deepcopy(bmeta)
cmeta["name"] = "TACTICAL GRID // SMOOTH v2"
_cmeta_b = copy.deepcopy(bmeta)
_cmeta_f = copy.deepcopy(fmeta)
cmeta["runtimeBuilder"] = "tools/build_v2_html.py"
fus_sprites = []
for s in fmeta["sprites"]:
    s2 = copy.deepcopy(s)
    s2["atlasCanvasY"] = s["atlasRect"][1]
    s2["atlasRect"][1] = s["atlasRect"][1] + OFF_Y
    fus_sprites.append(s2)
cmeta["sprites"] = bmeta["sprites"] + fus_sprites
cmeta["types"] = bmeta["types"] + copy.deepcopy(fmeta["types"])
cmeta["categories"] = sorted(set(bmeta["categories"]) | set(fmeta["categories"]))
cmeta["atlas"] = dict(bmeta["atlas"])
cmeta["atlas"].update({
    "image": "fusion_runtime_combined.png", "width": CW, "height": CH, "spriteCount": len(cmeta["sprites"]),
    "md5": comb_md5, "composed": True,
    "sources": {"building": {"image": "building_atlas_v2.png", "md5": hashlib.md5(bld_png_bytes).hexdigest(), "size": list(b_img.size), "offset": [0, 0]},
                "fusion": {"image": "fusion_atlas_v2.png", "md5": hashlib.md5(fus_png_bytes).hexdigest(), "size": list(f_img.size), "offset": [0, OFF_Y]}},
    "note": "运行时合成图集 = building_atlas_v2.png（上）+ fusion_atlas_v2.png（下，y 偏移 %d）；fusion 精灵 atlasRect.y 已加偏移，atlasCanvasY 保留其原图集坐标。" % OFF_Y,
})
cmeta["fusion"] = {
    "version": fmeta["version"], "generator": fmeta["generator"], "source": "build/fusion_atlas_v2.json",
    "atlasMd5": fmeta["atlas"]["md5"], "offsetY": OFF_Y, "spriteCount": len(fmeta["sprites"]),
    "types": fmeta["types"], "sprites": fmeta["sprites"],
    "voxelScale": fmeta["projection"].get("voxelScale"),
}
cmeta["smooth"] = {
    "version": fmeta.get("smooth", {}).get("version", "2.0.0"),
    "level": fmeta.get("smooth", {}).get("level", "light"),
    "pipeline": "tools/smooth_v2.py",
    "building": _cmeta_b.get("smooth", {}),
    "fusion": fmeta.get("smooth", {}),
    "note": "v2 平滑版：12 类建筑 36 精灵（building_atlas_v2）+ 2 台聚变电站 8 精灵（fusion_atlas_v2）共用同一套超采样 AA / 解析阴影 / 径向光晕管线。",
}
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
head = must_replace(head, "<title>TACTICAL GRID // FUI</title>", "<title>TACTICAL GRID // SMOOTH v2</title>")
# 与 buildings v1 相同的建筑页紧凑样式；额外压缩 BUILD 项高度以容纳 14 项（7 行）与 FUSION 读数行
BLD_CSS = """
  /* ===== SMOOTH v2（沿用 FUSION v1 的紧凑样式） ===== */
  #rightbar { padding: 7px 10px 2px; gap: 1px; }
  #rightbar .kv { padding: 1px 0; }
  #rightbar .panel-title { padding-bottom: 2px; margin-top: 1px; }
  #rightbar .panel-title + .panel-title, #rightbar .kv + .panel-title,
  #rightbar #minimap-wrap + .panel-title, #rightbar .build-grid + .panel-title,
  #rightbar .build-ctrl + .panel-title, #rightbar .bld-stats + .panel-title { margin-top: 4px; }
  #minimap-wrap { width: 66%; margin: 0 auto; }
  .build-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2px; flex-shrink: 0; }
  .build-item { display: flex; align-items: center; gap: 3px; padding: 1px 3px; min-width: 0; height: 30px;
    background: rgba(0,229,255,0.035); border: 1px solid rgba(0,229,255,0.16); color: var(--fui-text);
    font-family: inherit; cursor: pointer; text-align: left; transition: background .12s, border-color .12s, box-shadow .12s; }
  .build-item:hover { background: rgba(0,229,255,0.10); border-color: rgba(0,229,255,0.5); }
  .build-item.active { background: rgba(0,229,255,0.16); border-color: var(--fui-cyan);
    box-shadow: inset 0 0 8px rgba(0,229,255,0.28), 0 0 6px rgba(0,229,255,0.25); }
  .build-item .bi-ic { width: 27px; height: 27px; flex-shrink: 0; image-rendering: pixelated;
    background: rgba(0,10,16,0.55); border: 1px solid rgba(0,229,255,0.14); }
  .build-item .bi-tx { display: flex; flex-direction: column; min-width: 0; line-height: 1.12; }
  .build-item .bi-tx b { font-size: 9px; font-weight: 600; color: #d7f3f7; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; letter-spacing: 0.01em; }
  .build-item .bi-tx i { font-style: normal; font-size: 7.5px; color: var(--fui-text-dim); white-space: nowrap;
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
  @media (max-width: 900px) {
    #rightbar { padding: 5px 6px 4px; gap: 2px; }
    #minimap-wrap { width: 100%; }
    .build-item .bi-tx i { display: none; }
    .kv.bld-kv .v { font-size: 9px; }
  }
  @media (max-width: 600px) {
    .build-grid { grid-template-columns: 1fr; }
    .build-item { height: 30px; }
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
    /* 手机端右栏读数：label/value 留间距、过长值折行右对齐，统计行改为上下两行卡片，避免串字 */
    #rightbar .kv { gap: 5px; align-items: flex-start; }
    #rightbar .kv .k { font-size: 8px; letter-spacing: 0.03em; flex-shrink: 0; line-height: 1.25; }
    #rightbar .kv .v { font-size: 8.5px; min-width: 0; text-align: right; white-space: normal; overflow-wrap: anywhere; line-height: 1.3; }
    .bld-stats .kv { flex-direction: column; gap: 1px; }
    .bld-stats .kv .v { text-align: left; font-size: 9px; }
    .kv.bld-kv .k { font-size: 7.5px; }
    .kv.bld-kv .v { font-size: 8.5px; white-space: normal; overflow-wrap: anywhere; }
  }
</style>"""
head = must_replace(head, "</style>", BLD_CSS)
head = must_replace(head, '<span class="brand-sub">// SECTOR-7G</span>', '<span class="brand-sub">// SECTOR-7G · SMOOTH OPS</span>')
head = must_replace(head, '<span class="tick"></span>TILE TYPES</div>', '<span class="tick"></span>MATERIALS</div>')

# 整个右栏重建（保留 minimap canvas / 所有地形读数 id）
bmeta_atlas = bmeta["atlas"]
smooth_level = cmeta["smooth"]["level"]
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
      <button id="btn-reset" class="fui-btn" title="恢复预置基地（12 建筑 + 2 聚变电站）">RESET BASE</button>
    </div>

    <div class="bld-stats">
      <div class="kv"><span class="k">BUILDINGS</span><span class="v" id="ro-buildings">--</span></div>
      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>

    <div class="panel-title"><span class="tick"></span>MAP DATA</div>
    <div class="kv"><span class="k">GRID</span><span class="v">256 × 192</span></div>
    <div class="kv"><span class="k">PROJECTION</span><span class="v">ISO 2:1 · 30/45°</span></div>
    <div class="kv"><span class="k">BLD ATLAS</span><span class="v">{bmeta_atlas["width"]}×{bmeta_atlas["height"]} · {bmeta_atlas["spriteCount"]} SPR</span></div>
    <div class="kv"><span class="k">FUSION</span><span class="v">2 TYPES · 8 SPR</span></div>
    <div class="kv"><span class="k">STYLE</span><span class="v" id="ro-style">SMOOTH v2 · {smooth_level}</span></div>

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
    raise SystemExit("build_fusion_html: rightbar block not found")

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

# ---- 脚本合并：demo_script.js（注入地形 meta）+ buildings_ext.js（注入 fusion 预置）+ fusion_ext.js ----
with open(os.path.join(ROOT, "tools", "demo_script.js"), encoding="utf-8") as f:
    script = f.read()
if "__ATLAS_META__" not in script:
    raise SystemExit("demo_script.js missing __ATLAS_META__ placeholder")
script = script.replace("__ATLAS_META__", json.dumps(demo_meta, separators=(",", ":"), ensure_ascii=False))
with open(os.path.join(ROOT, "tools", "buildings_ext.js"), encoding="utf-8") as f:
    ext = f.read()
# 仅在生成的页面里，于 initBuildings() 之前把两台聚变电站追加进预置布局（源文件 buildings_ext.js 不改）
if "\ninitBuildings();" not in ext:
    raise SystemExit("buildings_ext.js: initBuildings() anchor missing")
ext = ext.replace("\ninitBuildings();", "\n/* ===== fusion preset（build_fusion_html 注入，源 buildings_ext.js 未改） ===== */\n" + FUSION_PRESET_JS + "initBuildings();", 1)
with open(os.path.join(ROOT, "tools", "fusion_ext.js"), encoding="utf-8") as f:
    fext = f.read()
with open(os.path.join(ROOT, "tools", "v2_ext.js"), encoding="utf-8") as f:
    vext = f.read()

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
    + '<script>window.__BUILDINGS_ATLAS_URL__ = "data:image/png;base64,' + comb_b64 + '";</script>\n'
    + importmap
    + '<script type="module">\n'
    + script
    + "\n/* ===== buildings extension ===== */\n"
    + ext
    + "\n/* ===== fusion extension ===== */\n"
    + fext
    + "\n/* ===== smooth v2 extension ===== */\n"
    + vext
    + "\n</script>\n</body>\n</html>\n"
)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(out)
print("wrote", OUT, len(out), "bytes; terrain sprites:", len(index), "; types:", len(bmeta["types"]), "; sprites:", bmeta_atlas["spriteCount"], "; combined atlas:", CW, "x", CH, "md5", comb_md5)