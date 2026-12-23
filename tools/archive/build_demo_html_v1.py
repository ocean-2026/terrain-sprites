#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把原版 tactical_grid HTML + 图集 + 精灵渲染脚本合成为独立的 tactical_grid_sprites.html"""
import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_HTML = os.path.join(ROOT, "tactical_grid_original.html")
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "tactical_grid_sprites.html")

with open(SRC_HTML, encoding="utf-8") as f:
    html = f.read()


def must_replace(text, old, new):
    """原版 HTML 发生变化时直接报错，避免某处替换静默失效。"""
    n = text.count(old)
    if n != 1:
        raise SystemExit("[build_demo_html] 原版 HTML 中未找到唯一的替换目标 (count=%d): %r" % (n, old[:70]))
    return text.replace(old, new)


if html.count('<script type="importmap">') != 1:
    raise SystemExit("[build_demo_html] 原版 HTML 中应有且仅有一个 importmap")
head, _ = html.split('<script type="importmap">', 1)

# ---- HTML / CSS 小改动 ----
head = must_replace(head, "<title>TACTICAL GRID // FUI</title>", "<title>TACTICAL GRID // SPRITES</title>")
head = must_replace(
    head,
    ".type-row .swatch { width: 12px; height: 12px; border: 1px solid rgba(255,255,255,0.25); flex-shrink: 0; }",
    ".type-row .swatch { width: 24px; height: 36px; border: 1px solid rgba(0,229,255,0.18); flex-shrink: 0; background: rgba(0,12,18,0.6); image-rendering: pixelated; }",
)
head = must_replace(
    head,
    '    <div class="kv"><span class="k">YAW</span><span class="v">45.0°</span></div>',
    '    <div class="kv"><span class="k">YAW</span><span class="v">45.0°</span></div>\n'
    '    <div class="kv"><span class="k">ATLAS</span><span class="v">8×5 · 40 SPR</span></div>\n'
    '    <div class="kv"><span class="k">SPRITE CELL</span><span class="v">128 × 192</span></div>',
)
head = must_replace(
    head,
    '<span class="status"><i class="pulse"></i>SYSTEM READY</span>',
    '<span class="status"><i class="pulse"></i><span id="ro-status">SYSTEM READY</span></span>',
)
head = must_replace(head, '<span class="ver">BUILD 0.5.2</span>', '<span class="ver">BUILD 0.6.0</span>')
head = must_replace(
    head,
    '<span class="hint">EDGE · SCROLL　　R · RESET　　F · FULLSCREEN</span>',
    '<span class="hint">EDGE · SCROLL　　R · RESET　　F · FULLSCREEN　　HOVER · INSPECT</span>',
)

# ---- 图集与清单 ----
with open(os.path.join(BUILD, "terrain_atlas.png"), "rb") as f:
    atlas_b64 = base64.b64encode(f.read()).decode("ascii")
with open(os.path.join(BUILD, "terrain_atlas.json"), encoding="utf-8") as f:
    meta = json.load(f)
sprite_index = {e["name"]: [e["col"], e["row"]] for e in meta["sprites"]}

with open(os.path.join(ROOT, "tools", "demo_script.js"), encoding="utf-8") as f:
    script = f.read()

if "__SPRITE_INDEX__" not in script:
    raise SystemExit("[build_demo_html] tools/demo_script.js 缺少 __SPRITE_INDEX__ 占位符")
script = script.replace("__SPRITE_INDEX__", json.dumps(sprite_index, separators=(",", ":")))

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
    + importmap
    + '<script type="module">\n'
    + 'const ATLAS_URL = "data:image/png;base64,' + atlas_b64 + '";\n\n'
    + script
    + "\n</script>\n</body>\n</html>\n"
)

with open(OUT, "w", encoding="utf-8") as f:
    f.write(out)

print("wrote", OUT, len(out), "bytes; sprites:", len(sprite_index))