#!/usr/bin/env python3
# 打包 terrain-sprites 美术素材包：鼠标光标、地块精灵、建筑/单位 viewer.html、动画 viewer、导出 2D 图集。
# viewer.html 均为自包含（voxel + 切片图集已内嵌 base64），双击即可在浏览器打开。
import json, shutil, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT  = pathlib.Path("/home/user/Doubao/chats/38462045330075906/artifacts/terrain-sprites-assets")
if OUT.exists():
    shutil.rmtree(OUT)

def cp(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

RIG = ROOT/"concept_ai_v3/units/rigs"
ANIM = ROOT/"concept_ai_v3/units/anim"

# ---- 01 鼠标光标 ----
cur = ROOT/"build/units_game/cursors"
for p in cur.glob("*"):
    cp(p, OUT/"01_鼠标光标"/p.name)

# ---- 02 地块精灵 ----
cp(ROOT/"build/terrain_atlas.png", OUT/"02_地块精灵/terrain_atlas.png")
cp(ROOT/"build/terrain_atlas.json", OUT/"02_地块精灵/terrain_atlas.json")
for n in ("terrain_atlas_labeled.png", "terrain_map_preview.png", "terrain_map_preview_2x.png"):
    f = ROOT/"build"/n
    if f.exists(): cp(f, OUT/"02_地块精灵"/n)

# ---- 03 建筑 viewer（rig 自包含 html）----
BUILDINGS = {
    "construction_yard_rig":   "建造场",
    "war_factory_rig":         "战车工厂-新封闭",
    "printer_factory_rig":    "打印厂-旧龙门",
    "vehicle_factory_rig":     "载具装配厂",
    "fusion_plant_rig":        "核聚变发电站",
    "confinement_ring_rig":    "约束环装置",
    "antimatter_plant_rig":    "反物质发电站",
    "coilcannon_rig":          "电磁线圈巨炮",
    "laser_tower_rig":         "激光塔",
    "prism_tower_rig":         "棱镜塔",
    "yard_container_rig":      "建造场-折叠包",
    "printer_container_rig":   "打印厂-折叠包",
    "vehicle_unit_rig":        "运输车",
    "crate_rig":               "板条箱-装饰",
    "arm_grip_rig":            "机械夹-装饰",
}
for rig, label in BUILDINGS.items():
    d = RIG/rig
    html = next(d.glob("*_viewer.html"), None)
    if html:
        cp(html, OUT/"03_建筑viewer"/f"{label}__{html.name}")

# ---- 04 单位 viewer（tank rig 自包含 html）----
UNITS = {
    "tank_p130_rig":   "P130-红色雷暴",
    "tank_t100_rig":   "100式主战坦克",
    "tank_lancex_rig": "长矛-X狙击坦克",
    "tank_a7_rig":     "阿基米德-7攻城车",
    "tank_p79_rig":    "P79雪暴",
    "tank_t09_rig":    "T09铁砧",
    "tank_490m_rig":   "490M铁幕天启",
    "tank_c67_rig":    "C67卡戎",
    "tank_coilgun_rig":"雷枷",
}
for rig, label in UNITS.items():
    d = RIG/rig
    html = next(d.glob("*_viewer.html"), None)
    if html:
        cp(html, OUT/"04_单位viewer"/f"{label}__{html.name}")

# ---- 05 动画 viewer（展开 / 打印装配，自包含帧条）----
ANIM_VIEWERS = {
    "unfold_yard_anim_viewer.html":     "建造场-展开动画",
    "unfold_printer_anim_viewer.html": "战车工厂-展开动画",
    "printer_anim_viewer.html":        "打印装配-通用",
    "printer_anim_viewer_vehicle.html":"打印装配-载具",
    "printer_anim_viewer_crate.html":  "打印装配-板条箱",
    "printer_anim_viewer_tank.html":   "打印装配-坦克",
    "vf_anim_viewer.html":             "载具厂-动画",
}
for fn, label in ANIM_VIEWERS.items():
    f = ANIM/fn
    if f.exists():
        cp(f, OUT/"05_动画viewer"/f"{label}__{fn}")

# ---- 06 导出 2D 精灵图集（配套 meta，非 viewer）----
cp(ROOT/"build/units_game/building_atlas.png", OUT/"06_导出精灵图集/building_atlas.png")
cp(ROOT/"build/units_game/building_meta.json", OUT/"06_导出精灵图集/building_meta.json")
cp(ROOT/"build/units_game/unit_atlas.png", OUT/"06_导出精灵图集/unit_atlas.png")
cp(ROOT/"build/units_game/unit_meta.json", OUT/"06_导出精灵图集/unit_meta.json")
sp_dir = ROOT/"concept_ai_v3/units/sprites/game_units"
for p in sp_dir.glob("*.png"):
    if p.name.startswith("unit_") or p.name == "war_factory_preview.png":
        continue
    cp(p, OUT/"06_导出精灵图集/建筑单精灵"/p.name)
for p in sp_dir.glob("unit_*.png"):
    cp(p, OUT/"06_导出精灵图集/单位单精灵"/p.name)
yd = ROOT/"concept_ai_v3/units/sprites/game_yard"
for p in yd.glob("*"):
    cp(p, OUT/"06_导出精灵图集/建造场个体"/p.name)

# ---- 统计 ----
def count(pat): return sum(1 for _ in OUT.rglob(pat) if _.is_file())

t = json.load(open(ROOT/"build/terrain_atlas.json", encoding="utf-8"))

manifest = f"""# terrain-sprites 美术素材包 · v3.36

打包时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}（+08）
投影：等距 45° 方位 / 30° 俯仰。

## 目录
- `01_鼠标光标/` — 放置/选中/拆除/悬停边缘等光标 PNG + `cursors_meta.json`（含 hotspot 与 data_uri）。
- `02_地块精灵/` — 地形地块图集 `terrain_atlas.png` + `terrain_atlas.json`（切片框/锚点/材质/高度/斜坡/雪盖/积水状态），另附标注版与地图预览。
- `03_建筑viewer/` — 每座建筑/装饰的自包含 viewer.html，内嵌 voxel 模型与切片图集，浏览器双击即可查看、旋转、分层。
- `04_单位viewer/` — 9 台作战单位的自包含 viewer.html。
- `05_动画viewer/` — 建筑展开、单位打印装配等逐帧动画 viewer（帧条已内嵌）。
- `06_导出精灵图集/` — 从 rig 渲染出的 2D 等距静帧图集与单精灵（配套 meta，供直接切片摆格使用）。

## 建筑 viewer（{len(BUILDINGS)}）
""" + "\n".join(f"- {v}" for v in BUILDINGS.values()) + f"""

## 单位 viewer（{len(UNITS)}）
""" + "\n".join(f"- {v}" for v in UNITS.values()) + f"""

## 动画 viewer（{len(ANIM_VIEWERS)}）
""" + "\n".join(f"- {v}" for v in ANIM_VIEWERS.values()) + f"""

## 地块
- 地块精灵总数：{t.get('spriteCount')}
- 地表材质：{ '、'.join(m['name'] for m in t['materials']) }
- 装饰物类别：{ '、'.join(sorted({o.get('category') or o.get('kind') for o in t['objects']})) }

## 数量统计
- 01 光标：{count('01_鼠标光标/*')} 个
- 02 地块：{count('02_地块精灵/*')} 个文件
- 03 建筑 viewer：{count('03_建筑viewer/*.html')} 个
- 04 单位 viewer：{count('04_单位viewer/*.html')} 个
- 05 动画 viewer：{count('05_动画viewer/*.html')} 个
- 06 导出图集：建筑单精灵 {count('06_导出精灵图集/建筑单精灵/*.png')} 张，单位单精灵 {count('06_导出精灵图集/单位单精灵/*.png')} 张

## 说明
- viewer.html 自包含，无需联网、无需同目录素材；页面上「Load rig…」按钮仅用于手动导入外部 rig 文件夹，不影响内嵌模型显示。
- `06_导出精灵图集` 为静帧切片；逐帧动作见 `05_动画viewer`。
"""
(OUT/"MANIFEST.md").write_text(manifest, encoding="utf-8")
print("packed ->", OUT)
print("total files:", count("*"))
