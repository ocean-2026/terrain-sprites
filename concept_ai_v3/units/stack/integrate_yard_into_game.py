#!/usr/bin/env python3
"""把 4×4 盟军建造场（construction_yard）接入 tactical_grid_v3.html → tactical_grid_v3_yard.html。

做的事：
  1) 图集 building_atlas_v3.png 底部追加 6 个建造场精灵（blue / red / placeholder × intact / damaged）
  2) __BUILDING_META__ 里追加 type=construction_yard（size [4,4]）与 6 条 sprite 记录，更新 atlas 尺寸/计数
  3) 运行期：V3_SHORT 增加「建造场」；restoreBase 包装为「预置基地 + 在基地旁找合法 4×4 地块放置建造场」
  4) 重新内嵌 base64 图集 / meta，输出新 HTML + 图集 + meta 备份
"""
import base64, io, json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent            # units/stack
UNITS = HERE.parent                               # units
GAME_DIR = UNITS.parents[1]                       # terrain-sprites
SRC_HTML = GAME_DIR / "tactical_grid_v3.html"
OUT_HTML = GAME_DIR / "tactical_grid_v3_yard.html"
SPR_DIR = UNITS / "sprites" / "game_yard"

VARIANTS = [  # (sprite key, png)
    ("intact", "yard_sprite_blue.png"),
    ("intact_red", "yard_sprite_red.png"),
    ("intact_placeholder", "yard_sprite_placeholder.png"),
    ("damaged", "yard_sprite_damaged_blue.png"),
    ("damaged_red", "yard_sprite_damaged_red.png"),
    ("damaged_placeholder", "yard_sprite_damaged_placeholder.png"),
]


def main():
    s = SRC_HTML.read_text(encoding="utf-8", errors="ignore")
    meta_i = s.find("window.__BUILDING_META__ = ")
    meta_j = s.find("</script>", meta_i)
    meta = json.loads(s[meta_i + len("window.__BUILDING_META__ = "):meta_j].rstrip().rstrip(";"))

    if any(t["type"] == "construction_yard" for t in meta["types"]):
        print("already integrated"); return

    # ---- 1) 解码图集并追加精灵 ----
    _pre = 'window.__BUILDINGS_ATLAS_URL__ = "data:image/png;base64,'
    ai = s.find(_pre) + len(_pre)
    aj = s.find('";', ai)
    b64 = s[ai:aj]
    atlas = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")
    AW0, AH0 = atlas.size
    print("atlas", atlas.size)
    pad = 4
    x = pad
    y_new = AH0 + pad
    rects = {}
    maxh = 0
    for key, fn in VARIANTS:
        im = Image.open(SPR_DIR / fn).convert("RGBA")
        rects[key] = [x, y_new, im.width, im.height]
        maxh = max(maxh, im.height)
        x += im.width + pad
    assert x <= AW0, (x, AW0)
    AH1 = y_new + maxh + pad
    new_atlas = Image.new("RGBA", (AW0, AH1), (0, 0, 0, 0))
    new_atlas.paste(atlas, (0, 0))
    for key, fn in VARIANTS:
        im = Image.open(SPR_DIR / fn).convert("RGBA")
        new_atlas.paste(im, (rects[key][0], rects[key][1]))
    buf = io.BytesIO(); new_atlas.save(buf, "PNG", optimize=True); png_bytes = buf.getvalue()
    print("new atlas", new_atlas.size, "png bytes", len(png_bytes), "b64", len(base64.b64encode(png_bytes)))
    (GAME_DIR / "build" / "building_atlas_v3_yard.png").write_bytes(png_bytes)

    # ---- 2) meta ----
    sm = json.loads((SPR_DIR / "yard_sprite_meta.json").read_text(encoding="utf-8"))
    vb = sm["variants"]["intact_blue"]
    apos = vb["anchor"]; fp = vb["footprint"]
    meta["atlas"]["height"] = AH1
    meta["atlas"]["spriteCount"] = meta["atlas"].get("spriteCount", 114) + len(VARIANTS)
    meta["atlas"]["typeCount"] = len(meta["types"]) + 1
    meta["atlas"]["blueSprites"] = meta["atlas"].get("blueSprites", 38) + 2
    meta["atlas"]["redSprites"] = meta["atlas"].get("redSprites", 38) + 2
    meta["atlas"]["placeholderSprites"] = meta["atlas"].get("placeholderSprites", 38) + 2
    meta["atlas"].pop("md5", None)

    ty = {
        "type": "construction_yard", "name": "Construction Yard", "nameZh": "盟军建造场", "short": "建造场",
        "category": "command", "size": [4, 4], "kind": "std",
        "tags": ["command", "construction-yard", "ally", "4x4", "yard-v1"],
        "desc": "RA2 盟军建造场（基地）：大跨度圆拱机库 + 卷帘大门 + 翼徽 + 回旋吊机塔 / 格构吊臂 + 方形混凝土基座，占地 4×4 格。",
        "teamColorKey": "#e6eaec",
        "sprites": {
            "intact": "construction_yard_intact", "intact_red": "construction_yard_intact_red",
            "intact_placeholder": "construction_yard_intact_placeholder",
            "damaged": "construction_yard_damaged", "damaged_red": "construction_yard_damaged_red",
            "damaged_placeholder": "construction_yard_damaged_placeholder",
        },
    }
    meta["types"].append(ty)
    wp = meta["projection"].get("worldPerAtlasPx", 0.01104854)
    for key, fn in VARIANTS:
        state = "intact" if key.startswith("intact") else "damaged"
        accent = "blue" if key in ("intact", "damaged") else key.rsplit("_", 1)[1]
        sid = "construction_yard_" + key
        sp = {
            "id": sid, "type": "construction_yard", "name": "Construction Yard", "nameZh": "盟军建造场",
            "category": "command", "size": [4, 4], "state": state, "stateKey": state, "accent": accent, "variant": accent,
            "tags": ["command", "construction-yard", "4x4", state, f"{accent}-variant"],
            "atlasRect": rects[key], "anchor": apos, "footprint": fp, "topPx": vb["topPx"],
            "height": round(vb["topPx"] / 2.0, 1), "worldHeight": round(vb["topPx"] * wp, 3),
            "localBBox": [0, vb["h"] - vb["topPx"], vb["w"], vb["h"]],
            "teamColorKey": "#e6eaec",
            "teamShades": {"base": "#e6eaec", "light": "#eef1f2", "dark": "#d0d6da"},
            "teamRegions": [], "teamRegionCount": 0, "teamPx": 0, "primaryRegions": 0,
        }
        meta["sprites"].append(sp)
    meta["roster"]["typeCount"] = len(meta["types"])
    meta["roster"]["fourByFour"] = ["construction_yard"]

    new_meta_json = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    out = s
    # 2a) replace meta json
    out = out[:meta_i] + "window.__BUILDING_META__ = " + new_meta_json + out[meta_j:]
    # 2b) replace atlas data url
    ai = out.find(_pre) + len(_pre)
    aj = out.find('";', ai)
    out = out[:ai] + base64.b64encode(png_bytes).decode("ascii") + out[aj:]

    # ---- 3) 运行期补丁 ----
    old_short = "molecular_cracker: '分子裂解', antimatter_reactor: '反物质堆',"
    assert old_short in out
    out = out.replace(old_short, old_short + " construction_yard: '建造场',", 1)

    old_init = "  const v3Placed = restoreBase();"
    assert old_init in out
    yard_patch = r"""  /* ---------------- 9b) 盟军建造场（4×4）接入：随基地一起预置 ---------------- */
  const YARD_OFFSETS = [[12, 2], [12, -1], [-5, 0], [-5, 3], [3, 8], [7, 8], [12, 5], [-5, 5], [0, -5], [5, -5], [-5, 8], [12, 8]];
  function findYardSite() {
    for (const [dc, dr] of YARD_OFFSETS) {
      const c = bldBaseSite.col + dc, r = bldBaseSite.row + dr;
      if (bldCanPlaceAt('construction_yard', c, r).ok) return { col: c, row: r };
    }
    for (let r = 0; r <= MAP_ROWS - 4; r++) for (let c = 0; c <= MAP_COLS - 4; c++)
      if (bldCanPlaceAt('construction_yard', c, r).ok) return { col: c, row: r };
    return null;
  }
  const _v3RestoreBase = restoreBase;
  restoreBase = function () {
    const n = _v3RestoreBase();
    const site = findYardSite();
    const b = site ? placeBuilding('construction_yard', site.col, site.row, 'intact', 'blue') : null;
    window.__YARD_INFO__ = { site, uid: b ? b.uid : null, ok: !!b };
    return n + (b ? 1 : 0);
  };
  const v3Placed = restoreBase();"""
    out = out.replace(old_init, yard_patch, 1)
    # 文案：17 → 18 类 / 图集尺寸 / 预置统计
    out = out.replace("恢复预置基地（17 类新建筑全阵容：8×2×2 + 9×1×1 = 41 格）",
                      "恢复预置基地（18 类建筑全阵容：8×2×2 + 9×1×1 + 1×4×4 = 57 格）")
    out = out.replace("'SMOOTH v3 · 17 UNITS · ANIM'", "'SMOOTH v3 · 18 UNITS · ANIM'")
    out = out.replace("SMOOTH v3 ATLAS ONLINE · 17 TYPES ·", "SMOOTH v3 ATLAS ONLINE · 18 TYPES ·")
    out = out.replace("4096×1500 · 114 SPR", f"{AW0}×{AH1} · {meta['atlas']['spriteCount']} SPR")
    OUT_HTML.write_text(out, encoding="utf-8")
    # meta 备份
    (GAME_DIR / "build" / "building_meta_v3_yard.json").write_text(
        json.dumps({k: meta[k] for k in ("version", "atlas", "projection", "types", "sprites")}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", OUT_HTML, OUT_HTML.stat().st_size)


if __name__ == "__main__":
    main()