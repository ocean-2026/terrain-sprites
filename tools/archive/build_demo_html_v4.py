#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把原版 tactical_grid HTML + 图集 v4 + 渲染脚本合成为独立的 tactical_grid_sprites.html"""
import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_HTML = os.path.join(ROOT, "tactical_grid_original.html")
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "tactical_grid_sprites.html")


def must_replace(s, old, new, count=1):
    n = s.count(old)
    if n < count:
        raise SystemExit(f"build_demo_html: anchor not found ({n}<{count}): {old[:70]!r}")
    return s.replace(old, new)


with open(SRC_HTML, encoding="utf-8") as f:
    html = f.read()
head, _ = html.split('<script type="importmap">', 1)

# ---- HTML / CSS 小改动 ----
head = must_replace(head, "<title>TACTICAL GRID // FUI</title>", "<title>TACTICAL GRID // TERRAIN v4</title>")
head = must_replace(
    head,
    ".type-row .swatch { width: 12px; height: 12px; border: 1px solid rgba(255,255,255,0.25); flex-shrink: 0; }",
    ".type-row .swatch { width: 32px; height: 24px; border: 1px solid rgba(0,229,255,0.18); flex-shrink: 0; background: rgba(0,12,18,0.6); image-rendering: pixelated; }",
)
head = must_replace(head, '<span class="tick"></span>TILE TYPES</div>', '<span class="tick"></span>MATERIALS</div>')
head = must_replace(
    head,
    '    <div class="kv"><span class="k">YAW</span><span class="v">45.0°</span></div>',
    '    <div class="kv"><span class="k">YAW</span><span class="v">45.0°</span></div>\n'
    '    <div class="kv"><span class="k">HEIGHT STEP</span><span class="v">0.41 u · LV 0–5</span></div>\n'
    '    <div class="kv"><span class="k">ATLAS</span><span class="v">8×26 · 206 SPR</span></div>\n'
    '    <div class="kv"><span class="k">SPRITE CELL</span><span class="v">128 × 288</span></div>\n'
    '    <div class="kv"><span class="k">SLOPE</span><span class="v" id="ro-slope">-- TILES</span></div>\n'
    '    <div class="kv" style="display:block;padding-bottom:4px"><div class="k">COVER</div><div class="v" id="ro-cover" style="font-size:10.5px;line-height:1.55;letter-spacing:0.02em">--</div></div>',
)
head = must_replace(
    head,
    '    <div class="kv"><span class="k">TYPE</span><span class="v" id="r-type">--</span></div>\n'
    '    <div class="kv"><span class="k">WALKABLE</span><span class="v" id="r-walk">--</span></div>',
    '    <div class="kv"><span class="k">MATERIAL</span><span class="v" id="r-type">--</span></div>\n'
    '    <div class="kv"><span class="k">HEIGHT</span><span class="v" id="r-walk">--</span></div>\n'
    '    <div class="kv"><span class="k">OBJECTS</span><span class="v" id="r-obj">--</span></div>',
)
head = must_replace(
    head,
    '<span class="status"><i class="pulse"></i>SYSTEM READY</span>',
    '<span class="status"><i class="pulse"></i><span id="ro-status">SYSTEM READY</span></span>',
)
head = must_replace(head, '<span class="ver">BUILD 0.5.2</span>', '<span class="ver">BUILD 0.9.0</span>')
head = must_replace(
    head,
    '<span class="hint">EDGE · SCROLL　　R · RESET　　F · FULLSCREEN</span>',
    '<span class="hint">EDGE · SCROLL　　R · RESET　　F · FULLSCREEN　　HOVER · INSPECT</span>',
)

# ---- 图集与元数据 ----
with open(os.path.join(BUILD, "terrain_atlas.png"), "rb") as f:
    atlas_b64 = base64.b64encode(f.read()).decode("ascii")
with open(os.path.join(BUILD, "terrain_atlas.json"), encoding="utf-8") as f:
    meta = json.load(f)

index = {e["name"]: [e["col"], e["row"]] for e in meta["sprites"]}
mats = []
for m in meta["materials"]:
    sp = m.get("sprites", {})
    flat = sp.get("flat") or ([sp["any"]] if "any" in sp else [])
    mats.append({
        "key": m["key"], "id": m["id"], "name": m["name"], "color": m["color"], "walkable": m["walkable"],
        "elevatable": bool(m.get("elevatable", False)),
        "flat": flat,
        "h": [sp.get("h1"), sp.get("h2"), sp.get("h3"), sp.get("h4"), sp.get("h5")],
        "slopes": ([sp["slopes"]["sprites"][d][L] for d in ("N", "E", "S", "W") for L in range(5)]
                   if "slopes" in sp else []),
        # v4：覆盖层精灵（覆雪 / 积水）
        "snowcover": ({"flat": sp["snowcover"]["flat"],
                       "h": [sp["snowcover"].get(f"h{i}") for i in range(1, 6)]}
                      if "snowcover" in sp else None),
        "pond": ({"s1": sp["pond"]["s1"], "s2": sp["pond"]["s2"], "s3": sp["pond"]["s3"]}
                 if "pond" in sp else None),
    })
demo_meta = {
    "index": index,
    "materials": mats,
    "objects": [o["name"] for o in meta["objects"]],
    "heightStep": meta["heightStepWorld"],
    "maxLevel": len(meta["heightLevels"]) - 1,
    "cols": meta["columns"], "rows": meta["rows"],
    "heightTint": meta.get("heightTint"),
    "slopes": {
        "materials": meta["slope"]["materials"],
        "dirs": meta["slope"]["dirs"],
        "baseLevels": meta["slope"]["baseLevels"],
    },
    "cover": {
        "snowMaterials": meta["cover"]["snow"]["materials"],
        "pondMaterials": meta["cover"]["pond"]["materials"],
        "states": meta["cover"]["states"],
        "snowObjectMap": meta["cover"]["snowObjects"]["map"],
        "snowObjects": meta["cover"]["snowObjects"]["sprites"],
    },
}

with open(os.path.join(ROOT, "tools", "demo_script.js"), encoding="utf-8") as f:
    script = f.read()
if "__ATLAS_META__" not in script:
    raise SystemExit("demo_script.js missing __ATLAS_META__ placeholder")
script = script.replace("__ATLAS_META__", json.dumps(demo_meta, separators=(",", ":"), ensure_ascii=False))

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
    + '<script>window.__ATLAS_URL__ = "data:image/png;base64,' + atlas_b64 + '";</script>\n'
    + importmap
    + '<script type="module">\n'
    + script
    + "\n</script>\n</body>\n</html>\n"
)

with open(OUT, "w", encoding="utf-8") as f:
    f.write(out)
print("wrote", OUT, len(out), "bytes; sprites:", len(index), "materials:", len(mats), "rows:", meta["rows"])