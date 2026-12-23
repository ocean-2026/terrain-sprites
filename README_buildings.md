# TACTICAL GRID // BUILDINGS v1 — 建筑贴图规范与交付说明

给 `terrain-sprites`（terrain v6）新增的**现代/近未来战术军事基地**像素建筑层：独立建筑图集 + JSON 1.0.0 + 可在 v6 地形上点选放置的演示页。
terrain v6 的全部产物、脚本与验证保持不动（`tactical_grid_sprites.html`、`build/terrain_atlas.*`、`tools/gen_terrain_atlas.py`、`tools/demo_script.js`、`README.md` 等 md5 未变，见 §11）。

- 风格：橄榄绿 `OLIVE` / 水泥灰 `CEM` / 枪灰 `GUN` + 青色 FUI 点缀（蓝方）/ 红色警戒点缀（红方）；受损态用焦黑 + 余烬橙 + 灰烟。
- 视角：与 terrain v6 **完全一致**的 2:1 等距投影（pitch 30° / yaw 45°，逻辑格 64×32，2× 最近邻导出，PPU 73.2）。
- 清单：12 类建筑（1×1 八种 + 2×2 四种）× 3 个精灵（`intact` 蓝方 / `damaged` / `intact_red` 红方 accent）= **36 精灵**，图集 **2048×1252**（单边 ≤8192，shelf 排布，间距 4px）。
- 演示页：`tactical_grid_buildings.html`（BUILD 面板点选 → 蓝图/幽灵预览 → 左键放置 → 右键或 DEMOLISH 拆除 → STATE / RESET BASE），首屏默认显示 12 建筑预置基地。

---

## 1. 交付物清单

| 路径 | 说明 |
|---|---|
| `build/building_atlas.png` | 建筑图集 2048×1252 RGBA，36 精灵，md5 `115576625cb171fe88c36bb257e3dfe3` |
| `build/building_atlas.json` | 建筑元数据 **1.0.0**（见 §4） |
| `build/building_atlas_labeled.png` | 标注图 1428×4744：3 列 × 12 行，每格 id / 状态 / topPx / anchor / 尺寸 / 名称（不再与邻格碰撞） |
| `build/building_preview_1x.png` | 2048×1252 深色底合成预览（1× 尺寸） |
| `build/building_preview_2x.png` | 4096×2504 深色底合成预览（2× 放大） |
| `tactical_grid_buildings.html` | 演示页（terrain v6 全部地形能力 + 建筑层，单文件自包含） |
| `tools/gen_building_atlas.py` | 程序化像素画生成器（纯 PIL + numpy，逻辑 1× 绘制后 NEAREST ×2；确定性，~3 s） |
| `tools/build_buildings_html.py` | 演示页合成脚本（原版外壳 + terrain v6 图集/脚本 + 建筑图集/元数据/`buildings_ext.js`） |
| `tools/buildings_ext.js` | 建筑运行时代码（渲染/拾取/蓝图/交互/API），追加在 terrain `demo_script.js` 同一 module 作用域 |
| `tools/shot_buildings.py` | Playwright 无头截图脚本（`shots/demo_building*.png`） |
| `verify/offline_check_buildings_v1.py` | 离线断言（36 项，不 import 生成器） |
| `verify/final_verify_buildings_v1.py` | 全量回归（离线 + 静态 HTML + 干净副本复现 + 桌面/手机浏览器交互） |
| `shots/demo_building*.png` | 7 张验收截图（见 §9） |
| `README_buildings.md` | 本文件 |

---

## 2. 投影、尺寸与锚点公式

### 2.1 与地形一致的 2:1 等距投影

| 参数 | 值 | 说明 |
|---|---|---|
| 逻辑格 | `64 × 32` 逻辑 px | 底菱形宽 64、高 32（2:1） |
| 图集倍率 `scale` | `2` | 逻辑 1× 绘制 → NEAREST ×2 导出 |
| 图集格 `atlasCell` | `128 × 64` atlas px | 与地形图集精灵底菱形一致 |
| `ppu` | `73.2` | 每世界单位 CSS 像素（terrain v6 同值） |
| `worldPerAtlasPx` | `√2/128 ≈ 0.01104854` | 1 atlas px 对应的世界单位长度（terrain `SPRITE_W=√2` 对应 128 atlas px） |
| `terrainAnchorLiftPx` | `224` atlas px | terrain 精灵锚点距精灵中心的抬升（`256-144/2=224`，仅作对照） |

坐标约定（逻辑 1×，`(x,z)` 为相对建筑中心的格坐标，`h` 为离地高度）：

```
P(x,z,h) = ( ax + 32·(x − z),  ay + 16·(x + z) − h )        # ax = W_logical/2, ay = 锚点行
```

即屏幕右 = `+x`，屏幕左下 = `+z`，与地形柱体 `top / SW / SE` 三个面方向完全一致。

### 2.2 底菱形、footprint 与 anchor

- **anchor = 底菱形中心像素 `[ax, ay]`**（atlasRect 内部局部像素坐标，`ax = W/2`）。
  - 1×1：`(ax, ay)` = 该格中心，底菱形 `128×64` atlas px（`top=[ax, ay−32]`, `right=[ax+64, ay]`, `bottom=[ax, ay+32]`, `left=[ax−64, ay]`）。
  - 2×2：`(ax, ay)` = 四格公共节点（世界坐标 `col+1, row+1` 处），底菱形 `256×128` atlas px（`top=ay−64`, `bottom=ay+64`, `left=ax−128`, `right=ax+128`）。
- 精灵画布：`W = 128 × cols` atlas px；`H = topPx + 32 × rows` atlas px（`H − ay = 32 × rows`，即底菱形下顶点恰在精灵最后一行，与地形锚点约定一致）。高度方向不设上限，按需向上生长；`finish()` 会紧裁顶部空白。
- 2×2 建筑绘制的逻辑画布为 `128 × H_logical`（锚点 `(64, H−32)`），导出后 256×2H；示例：`hq_intact` `256×284`，`anchor=[128,220]`，`footprint={cols:2, rows:2, w:256, h:128, top:[128,156], right:[256,220], bottom:[128,284], left:[0,220], center:[128,220]}`。
- **锚点直接映射地面点**（重要）：建筑精灵的 anchor 像素对应地面格中心/节点，不需要再叠加地形的 `ANCHOR_LIFT`。terrain 精灵之所以有 `ANCHOR_LIFT=112·√2 = 224 atlas px`，只是因为地形画布 `ay−H/2 = 256−144 = 112` 逻辑 px。建筑放置时：

```
ground(col,row,level) = ( col + sizeW/2 − HALF_W ,  level·HEIGHT_STEP ,  row + sizeH/2 − HALF_D )   # HALF_W=128, HALF_D=96, HEIGHT_STEP=0.4082
spriteCenter = ground + CAM_R·(W/2 − ax)·S + CAM_U·(ay − H/2)·S + CAM_N·bias
       其中 S = √2/128，CAM_R/CAM_U/CAM_N 为相机右/上/朝向相机的单位向量
       bias = 0.72 + 0.0006·(col+row) + biasExtra   （深度偏置，见 §7）
```

### 2.3 明暗约定与状态

| 面 | shade | 说明 |
|---|---|---|
| 顶面 | 最亮（`TOP 1.18` 取色提亮） | 与地形柱体顶面一致 |
| SW 侧墙（画面左下） | `1.0` | 受光面 |
| SE 侧墙（画面右下） | `0.74` | 背光面（`WALL_SE_SHADE = 0.74`） |
| 接触阴影 | 三层同心菱形（scale 1.0 / 0.9 / 0.78，alpha 72 / 96 / 122） | 合成后约 α 72 / 150 / 197，外淡内深、边缘更柔和；顶格底阴影向深绿偏色，避免"黑坑"感 |

- `intact`（蓝方 accent）：青/蓝 FUI 灯、门环、旗、天线灯等。
- `damaged`（受损态）：整体压暗 ~7%、焦黑破口、屋顶塌陷、门炸开、余烬橙 + 灰烟；**烟团被钳制在精灵画布内**，不会在右/上边缘被裁成硬边。
- `intact_red`（红方 accent）：把蓝方青色点缀替换为红/警戒色（旗、导弹识别带、灯、门环等），用于敌方/红方阵营；受损态为公共变体（`<type>_damaged`）。

---

## 3. 建筑清单（12 类 / 36 精灵）

| type | 中文名 / 英文名 | category | 占地 | 精灵尺寸 intact / damaged (atlas px) | topPx intact / damaged | tags |
|---|---|---|---|---|---|---|
| `turret` | 机枪塔 / MG Turret | defense | 1×1 | 128×140 / 128×162 | 108 / 130 | 1x1, anti-infantry, defense |
| `missile_turret` | 防空导弹阵地 / SAM Site | defense | 1×1 | 128×138 / 128×170 | 106 / 138 | 1x1, anti-air, defense |
| `radar` | 雷达站 / Radar Station | support | 1×1 | 128×286 / 128×316 | 254 / 284 | 1x1, recon, support |
| `power_plant` | 发电厂 / Power Plant | support | 1×1 | 128×160 / 128×190 | 128 / 158 | 1x1, power, support |
| `barracks` | 兵营 / Barracks | infrastructure | 1×1 | 128×160 / 128×160 | 128 / 128 | 1x1, infantry, infrastructure |
| `depot` | 补给仓库 / Supply Depot | logistics | 1×1 | 128×128 / 128×172 | 96 / 140 | 1x1, logistics, storage |
| `repair_bay` | 维修站 / Repair Bay | logistics | 1×1 | 128×114 / 128×158 | 82 / 126 | 1x1, repair, logistics |
| `extractor` | 能量采集井 / Energy Extractor | economy | 1×1 | 128×186 / 128×184 | 154 / 152 | 1x1, resource, economy |
| `hq` | 指挥中心 / Command HQ | command | 2×2 | 256×284 / 256×324 | 220 / 260 | 2x2, headquarters, command |
| `factory` | 战车工厂 / War Factory | production | 2×2 | 256×244 / 256×306 | 180 / 242 | 2x2, vehicle, production |
| `helipad` | 停机坪 / Helipad | aviation | 2×2 | 256×232 / 256×250 | 168 / 186 | 2x2, air, aviation |
| `refinery` | 精炼厂 / Refinery | economy | 2×2 | 256×234 / 256×286 | 170 / 222 | 2x2, resource, economy |

> 每类另有 `<type>_intact_red`（与 intact 同尺寸/同锚点/同 footprint）。`helipad` 含待命直升机与旋转桨叶；受损态为烧毁残骸。

精灵 id 约定：`<type>_intact` / `<type>_damaged` / `<type>_intact_red`（全部 snake_case）。

---

## 4. JSON 1.0.0 结构

顶层字段：`version`、`name`、`generator`、`atlas`、`projection`、`shading`、`categories`、`types`、`sprites`。

```jsonc
{
  "version": "1.0.0",
  "atlas": { "image": "building_atlas.png", "width": 2048, "height": 1252, "scale": 2,
             "packing": "shelf", "padPx": 4, "spriteCount": 36, "md5": "115576625cb171fe88c36bb257e3dfe3" },
  "projection": { "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2,
                  "logicalCell": [64, 32], "atlasScale": 2, "atlasCell": [128, 64],
                  "terrainAnchorLiftPx": 224, "worldPerAtlasPx": 0.01104854 },
  "shading": { "topLuma": 1.0, "wallSW": 1.0, "wallSE": 0.74, "contactShadow": true },
  "categories": ["aviation", "command", "defense", "economy", "infrastructure", "logistics", "production", "support"],
  "types": [ { "type": "hq", "name": "Command HQ", "nameZh": "指挥中心", "category": "command",
               "size": [2, 2], "tags": ["2x2","headquarters","command"],
               "sprites": { "intact": "hq_intact", "damaged": "hq_damaged", "intact_red": "hq_intact_red" } } ],
  "sprites": [ {
      "id": "hq_intact", "type": "hq", "name": "Command HQ", "nameZh": "指挥中心",
      "category": "command", "size": [2, 2], "state": "intact", "accent": "blue",
      "tags": ["2x2","headquarters","command","intact","blue-accent"],
      "atlasRect": [x, y, 256, 284],            // 图集内像素矩形
      "anchor": [128, 220],                     // 底菱形中心（局部 atlas px）
      "footprint": { "cols": 2, "rows": 2, "w": 256, "h": 128,
                     "top": [128, 156], "right": [256, 220], "bottom": [128, 284],
                     "left": [0, 220], "center": [128, 220] },
      "topPx": 220,                             // 锚点 → 不透明像素最高点（atlas px）
      "height": 110.0,                           // = topPx / 2（逻辑 1× px）
      "worldHeight": 2.4307,                     // = topPx × worldPerAtlasPx（世界单位）
      "localBBox": [0, 0, 256, 284]              // alpha>0 紧包围盒（局部 atlas px）
  } ]
}
```

说明：
- `footprint.w/h` 与 `top/right/bottom/left/center` 均为 **atlas px**（与 `atlasRect`、`anchor` 同一局部坐标）。
- `atlas.md5` 是 `building_atlas.png` 整文件 md5；`localBBox` 顶部恒为 0（生成器已紧裁）。
- `topPx`（图集像素）与 `height`（逻辑像素）二者都提供；`worldHeight = topPx × worldPerAtlasPx`。

---

## 5. 生成器

```bash
cd /home/user/Doubao/chats/38461200079432194/terrain-sprites
python3 tools/gen_building_atlas.py       # 重新生成 build/building_atlas.{png,json} + 标注图 + 1×/2× 预览
```

- 纯程序化：`Painter` 在逻辑 1× 画布上绘制（`prism / cyl / dish / antenna / smoke / flame / hole / scorch / crack / sandbags / crate / glow / text_top` 等），`finish()` 紧裁顶部，NEAREST ×2 导出。
- 确定性：相同源码 + 相同 Pillow/numpy 版本逐字节一致（`verify` cleanroom 7/7 产物 md5 相同）。
- 若顶部被裁剪，生成器会向 stderr 打印 `WARN possible top clipping`；当前 0 条 WARN。
- 修改清单/绘制后只需重跑本脚本 + `python3 tools/build_buildings_html.py` + `python3 tools/shot_buildings.py`。

---

## 6. 演示页：`tactical_grid_buildings.html`

构建：`python3 tools/build_buildings_html.py`（读取 `tactical_grid_original.html` 外壳 + terrain v6 图集/`tools/demo_script.js` + 建筑图集/元数据 + `tools/buildings_ext.js`）。

### 6.1 继承自 terrain v6 的能力（全部保留）
- 256×192 地图 / 822 地形精灵（材质 11 种、LV0–5 高程、柱体、草坡/岩坡、覆雪/积雪覆盖、积水/潮湿、道路、样式与图案变体、树/灌木/岩石等物件）。
- 相机：滚轮缩放、拖拽平移、边缘滚动、触屏方向盘、`R` 重置视角、`F` 全屏、小地图点击/拖动定位、地形 TARGET 读数（COL/ROW/TYPE/HEIGHT/OBJECTS）。

### 6.2 建筑层交互
- **BUILD 面板**（右栏 12 项，2 列，每项 30×30 图标取自蓝方 intact 精灵 + 中文短名 + `1×1 · DEF` 类目缩写）。点击进入放置模式（高亮 + `PLACING` 标签）；再点同项 / 右键画布 / `Esc` 退出。
- **放置蓝图与幽灵预览**：鼠标在画布移动时，`pointermove` 拾取光标地形格，计算 `canPlaceAt(type, col, row)`：
  - 合法：地面绘制青色菱形蓝图（半透明填充 + 亮边，`depthTest:false`），上方叠加半透明青色幽灵建筑（单实例，`uTint=0x22d8ff`、alpha 0.74）；TARGET 卡片显示 `BLUEPRINT · OK` 与 `W×H @ col,row`。
  - 非法：蓝图/幽灵变为橙红色（`uTint=0xff5a3c`）；TARGET 显示 `BLOCKED · <reason>`，底部状态栏同步 `BLOCKED · <reason>`；点击不放置。
- **点击放置**：左键点击合法格 → `placeBuilding(type, col, row, globalState, 'blue')`，保持放置模式可连续建造；新建筑立即占用占地格、重建实例矩阵、更新统计。
- **拆除**：
  - 非放置模式下**右键点击建筑** → 立即拆除；
  - `DEMOLISH` 按钮进入拆除模式（橙色高亮），**左键点击建筑**拆除；右键/Esc/再点按钮退出；
  - 拆除即释放占地格（建筑数据、实例、统计同步）。
- **STATE 按钮**：全部建筑在 `intact ↔ damaged` 间切换（蓝方/红方 accent 保留：红方 intact 在受损后恢复为 `intact_red`）。
- **RESET BASE 按钮**：清空当前全部建筑并恢复 12 建筑预置基地，重新聚焦基地（`focusBase()`）。已清除的树/石等物件**不会**因此复活（见 6.4）。
- **`X` 键**：切换最近选中建筑的状态（单击建筑可选中，底部状态 `SELECTED · …`）。
- **`R` 键**：`focusBase()` 重新取景基地。
- **TARGET 卡片**（建筑/幽灵悬停时）：隐藏原版 `TYPE / HEIGHT / OBJECTS` 三行，改为三行卡片：
  - `BUILDING`：`<中文名> · <English Name>`（红方建筑名字显示为警戒红）
  - `STATE`：`INTACT · 完整` / `DAMAGED · 受损` / `BLUEPRINT · OK` / `BLOCKED · <reason>`
  - `FOOTPRINT`：`W×H @ col,row · LV<level>`（蓝图态无 LV）
  - 鼠标离开建筑后自动恢复地形读数行（不残留建筑信息）。
- **统计**：右栏 `BUILDINGS = total · cells CELLS`，`STATES = intact INTACT · damaged DMG`；底部状态栏显示最近操作结果（`PLACED …` / `DEMOLISHED …` / `BLOCKED …` / `BASE RESTORED …`）。
- **小地图**：在原有地形/视野框之上叠加建筑标记方块（蓝方 intact 青色、红方 intact 红色、damaged 橙色；2×2 标记略大）。
- **手机端**：≤600px 布局（右栏单列 BUILD 列表、HUD label/value 留间距并允许折行、统计行上下两行卡片、顶栏缩小字号、底栏不换行截断）；触摸点选 BUILD 项后在画布轻点合法格即放置并自动退出放置模式。`has_touch` 下原有双指缩放/方向盘仍可用。

### 6.3 放置合法性规则（`canPlaceAt(type, col, row)`）

逐格检查占地 `cols×rows`（1×1 或 2×2）：

| 条件 | 规则 | `reason` |
|---|---|---|
| 越界 | 占地全部格必须在 `[0,255]×[0,191]` 内 | `OUT OF MAP` |
| 可建材质 | 材质 ∈ `{GRASS, DIRT, ROCK, SAND, SNOW}`；`VOID / WATER / ROAD` 不可建 | `VOID` / `WATER` / `ROAD` |
| 高程 | 不得为坡（`slope != 0`） | `SLOPE` |
| 覆雪 | 不得为雪线覆雪格（`cover != 0`） | `SNOW COVER` |
| 积水 | 不得为潮湿/浅积水/积水格（`pond != 0`） | `POND` |
| 等级一致 | 占地所有格 `MAP.lvl` 必须相同（2×2 不能跨台阶） | `LEVEL MISMATCH` |
| 占用 | 占地所有格不得已被其它建筑占用 | `OCCUPIED` |
| 通过 | `{ok:true, reason:'OK', level, cells}` | `OK` |

地面物件（树 / 灌木 / 树桩 / 岩石 / 覆雪物件等，即 `MAP.objects` 中的全部对象）：

### 6.4 物件自动清除策略
- 放置成功时，**自动清除占地格内的全部物件**（无需空位），并从实例缓冲中移除对应实例；`stats().removedObjects` 累计被清除数量。
- 这是**永久改变**：拆除建筑或 `RESET BASE` 都不会恢复这些物件（防止"拆了再建刷资源/刷树"）；刷新页面恢复初始地图。`MAP.objects`、`MAP` 关联数组与 `__TACTICAL.objects` 引用保持同步重建。

---

## 7. 渲染与与地形集成（`tools/buildings_ext.js`）

- **独立图集纹理 + 自定义 ShaderMaterial**：`THREE.Texture` 单独加载 `building_atlas.png`；顶点属性 `aRect`（vec4：atlasRect x,y,w,h）与 `aBias`（float 深度偏置），片元用 `px = vRect.xy + vec2(uv.x, 1.0-uv.y)*vRect.zw` 采样并做 alpha 裁切；支持 `uTint` 灰度混色（幽灵预览）。
- **单 draw call 建筑层**：全部建筑（含普通/受损/红方/未来更多）由同一个 `THREE.InstancedMesh`（`BLD_CAP=256`，`frustumCulled=false`）绘制；每实例矩阵由锚点公式直出（见 §2.2），不做旋转。
- **深度/遮挡**：`CAM_N` 方向偏置 `bias = 0.72 + 0.0006·(col+row) + biasExtra`（`biasExtra` 随占地大小略增，2×2 更靠前）；地形与物件、建筑各自固定图层（`renderOrder`：地形 tile < 物件 < 建筑 < hoverBox/蓝图/gizmo），同类之间按偏置/实例顺序稳定排序；2×2 大建筑以足迹底节点（`col+1,row+1`）参与前后关系，与 y 序等距深度一致。
- **draw calls 实测**（`renderer.info.render.calls`）：普通浏览 3（tile + obj + bld；悬停地形格 +hoverBox = 4）；放置模式 7（tile + obj + bld + ghost + 蓝图填充 + 蓝图描边 + hoverBox），始终个位数（≤9）。
- **拾取**（`pickBuildingAt`）：屏幕空间按精灵矩形 + 图集 alpha 采样（>96）命中，按深度从近到远排序；镂空/细长结构（如采集井塔身中心）在包围盒内无实心像素时回退到最近包围盒命中；悬停无建筑时清空卡片并恢复地形读数。
- **集成到其它 Three.js/WebGL 工程**：加载 `building_atlas.json` → 对每个建筑按 §2.2 计算 `ground`、`spriteCenter`、四点仿射 quad（`CAM_R·W·S`, `CAM_U·H·S`）→ 用 atlasRect/128W 映射 UV；深度用 `CAM_N·bias`。不改地形引擎任何代码即可共存。

---

## 8. 演示页调试 / 放置 API

全局：`window.__BUILDINGS`（=== `window.__TACTICAL.BUILD`），另有别名直接挂在 `window.__TACTICAL` 上（`placeBuilding` / `removeBuilding` / `canPlaceAt` / `getBuildingAtCell` / `pickBuildingAt` / `setAllState` / `setBuildingState` / `buildingStats` / `restoreBase` / `clearAllBuildings` / `focusBase` / `setBuildMode` / `cancelBuildMode` / `setDemolishMode` / `updateTargetReadout` / `setZoom` / `screenOf` / `tileToScreen`）。

| 成员 | 说明 |
|---|---|
| `meta` / `types` / `sprites` | JSON 1.0.0 原样；`sprites[<id>]` 为精灵条目 |
| `buildings` | 当前建筑数组，元素 `{uid, type, name, nameZh, category, size:[w,h], col, row, level, state, accent}` |
| `baseSite` / `presetLayout` | 预置基地选址 `{col:121,row:101,cols:11,rows:8,score:10.86}` 与 12 项相对布局（见生成器/源码 `PRESET_LAYOUT`） |
| `canPlaceAt(type, col, row)` | 合法性：`{ok, reason, level, cells}`（见 §6.3） |
| `cellReason(col, row)` | 单格原因（ok / VOID / WATER / ROAD / SLOPE / SNOW COVER / POND / LEVEL MISMATCH（2×2 聚合时）/ …） |
| `placeBuilding(type, col, row, state='intact', accent='blue')` | 放置；成功返回建筑对象，非法返回 `null`；`accent='red'` 使用 `intact_red` 变体 |
| `removeBuilding(uid)` / `demolishAt(col,row)` / `getBuildingAtCell(col,row)` | 拆除 / 定位（返回占用该格的建筑或 `null`） |
| `pickBuildingAt(clientX, clientY)` | 屏幕坐标拾取 |
| `setAllState('intact'\|'damaged')` / `setBuildingState(uid,state)` | 全量/单栋状态切换（保留 accent） |
| `restoreBase()` / `clearAllBuildings()` / `focusBase()` | 恢复预置基地（12 栋）/ 清空 / 重新取景 |
| `setBuildMode(type)` / `cancelBuildMode()` / `setDemolishMode(bool)` | 进入/退出放置、拆除模式 |
| `refreshGhost(tile)` / `hideGhost()` / `updateTarget(tile)` | 刷新幽灵/蓝图、隐藏、重写 TARGET |
| `stats()` | `{total, intact, damaged, cells, red, types, byType, removedObjects}` |
| `spriteId(type, state, accent)` | 解析精灵 id（如 `hq_intact` / `hq_damaged` / `turret_intact_red`） |
| `screenOf(bld)` / `tileToScreen(col,row[,level])` | 屏幕坐标工具（返回 `{x,y,w,h,cx,cy}` / `{x,y}`） |
| `atlas` `{w,h,ready()}`、`mesh`、`ghostMesh`、`bpMesh`、`bpLine` | 渲染对象与就绪状态 |

示例：
```js
const B = window.__BUILDINGS;
B.placeBuilding('turret', 120, 99);                 // 1×1 蓝方 intact
B.placeBuilding('hq', 115, 103, 'intact', 'red');   // 2×2 红方 accent
B.canPlaceAt('factory', 118, 97);                    // → {ok:false, reason:'ROAD', ...}
B.setAllState('damaged'); B.setAllState('intact');   // 全量切换；红方保持红 accent
B.removeBuilding(B.buildings[B.buildings.length - 1].uid);
```

---

## 9. 截图（`shots/`，`tools/shot_buildings.py` 重拍）

| 文件 | 内容 |
|---|---|
| `demo_buildings_base.png` | 首屏默认视角 1440×820：预置基地 12 建筑（intact）全在画布内，右栏 BUILD 面板/TARGET 默认态 |
| `demo_building_showcase.png` | 全景俯瞰（zoom 0.88 → 10.34×）：12 建筑同屏排列，沙地/湖岸边缘可见 |
| `demo_building_hover.png` | 悬停指挥中心：TARGET 卡片 `指挥中心 · Command HQ` / `INTACT · 完整` / `2×2 @ 127,101 · LV0` |
| `demo_building_place.png` | 选中战车工厂 2×2 → 半透明青色幽灵 + 菱形蓝图 + TARGET `BLUEPRINT · OK / 2×2 @ …`（draw calls 7） |
| `demo_building_damaged.png` | STATE 切换全部受损态（焦黑/余烬/灰烟），悬停受损 HQ 显示 `DAMAGED · 受损` |
| `demo_building_red.png` | 通过 API 在基地南侧草地摆放红方 accent 变体（turret / missile_turret / radar `intact_red`） |
| `demo_building_mobile.png` | 手机 390×844（@2×）：单列 BUILD 列表、无横向溢出、HUD 读数不串字 |

---

## 10. 验证

```bash
python3 verify/offline_check_buildings_v1.py    # 36 项离线断言（~1 s）
python3 verify/final_verify_buildings_v1.py     # 全量回归（离线 + HTML 静态 + 干净副本复现 + 桌面/手机浏览器）
```

`final_verify_buildings_v1.py` 覆盖（结果见 `verify/final_verify_buildings_v1_results.json` 与 `.log`）：
- **A. 离线 36 项**：产物存在、PNG RGBA/尺寸/≤8192/md5=JSON.atlas.md5、投影与明暗约定（顶面最亮/SW 1.0/SE 0.74/接触阴影）、12 类清单与 3 态映射、必填字段/分类/中文名、图集矩形不重叠且水平间距 ≥4px、几何自洽（`W=128·cols`、`H=ay+32·rows`、footprint 8 个字段、topPx/height/worldHeight）、底菱形 2:1、四角透明、localBBox 紧贴、底菱形接触阴影全覆盖且压暗、intact↔damaged 像素差 ≥20% 且更暗、红方 warm 像素 > 蓝方且蓝方 cyan 像素 > 红方、标注图/1×/2× 预览、terrain v6 三份固定 md5 未改。
- **B. HTML 静态**：内嵌 building atlas 与 `build/building_atlas.png` 一致（base64）、标题/版本/`BUILD 2.0.0`、building meta 1.0.0 / 36 sprites。
- **C. 干净副本复现**：仅复制 `tools/` 必要脚本 + `tactical_grid_original.html` + `build/terrain_atlas.*` 到临时目录 → 依次运行 `gen_building_atlas.py`、`build_buildings_html.py` → 6 个产物 + 运行状态逐字节 md5 一致（`verify/cleanroom_buildings_v1.json`）。
- **D. 桌面浏览器（1440×820，bundled Chromium + swiftshader）**：零 console/pageerror；导出齐全且 `__TACTICAL.BUILD === __BUILDINGS`；预置 12 建筑（12 intact、24 cells、12 types）且 12 个精灵包围盒全在画布内；12 建筑占格 `getBuildingAtCell`/`MAP.lvl` 一致；**真实鼠标逐个悬停 12 建筑** TARGET 卡片（中文名/English/INTACT·完整/尺寸@col,row·LV）且地形三行隐藏，移出后恢复地形行；选战车工厂 → 合法幽灵（ghostCount=1、蓝图填充+描边可见、BLUEPRINT·OK、2×2）→ draw calls 7（普通 3）；点击放置：总数 13 / cells 28 / mesh 13、四格全部指向新建筑且 level 一致、统计文本 `13 · 28 CELLS`；同格再点 `BLOCKED · OCCUPIED` 且不增加；8 种非法原因（WATER/ROAD/SLOPE/SNOW COVER/POND/OCCUPIED/LEVEL MISMATCH/OUT OF MAP）全部可达，`place()` 在水/占用格返回 null；视野内道路格悬停 `BLOCKED · ROAD`、点击不放置；`Esc` 取消；**右键拆除** 2×2；`DEMOLISH` 按钮模式左键拆雷达并 `RESET BASE` 恢复 12；`STATE` 全量受损（悬停 HQ 显示 `DAMAGED · 受损`）再切回；**物件自动清除**（选有 2 个物件的可建格：`MAP.objects` 9614→9612、`removedObjects +2`、objMesh 实例计数同步 −2、拆除后不恢复）；**红方 accent API**（`turret_intact_red` → 受损 `turret_damaged` → 复原仍为 `turret_intact_red`）；小地图出现青色建筑标记；全程零报错。
- **E. 手机（390×844，is_mobile+has_touch）**：页面/右栏无横向溢出、12 项 BUILD、初始 12 建筑、轻点 BUILD 项进入放置模式、触摸画布合法格放置成功（13 栋、`13 · 25 CELLS`、自动退出放置模式）、零报错。
- **F. 截图**：7 张存在、尺寸正确（桌面 1440×820 / 手机 780×1688）、非空白、md5 互异。

**双审闭环**：
- 审美评审（独立新建子代理，对照红警/CNC、帝国时代式等距建筑、Into the Breach/FTL 式 FUI）：首轮 **ACCEPT 7.3/10**（A 辨识度 7.5 / B 地形融合 7.0 / C 三态 7.5 / D 图集标注 7.5 / E 演示页 7.0 / F 竞品对标 7.0）；并按评审"必须改"三项完成迭代：
  1. **M1 接触阴影过硬过深** → 三层同心菱形阴影（α 72/96/122，外淡内深、偏深绿）替代原两圈硬边（原 104/142）。
  2. **M2 手机端 HUD 串字** → 窄屏下 kv 行增加 label/value 间距、value 换行右对齐，BUILDINGS/STATES 改为上下两行卡片，底部状态条限宽省略；重测 390 宽无横向溢出。
  3. **M3 标注图注释与邻格碰撞** → 标注图改为 3 列 × 12 行、格子加宽至 460px、字号 13、拉高单元格，两行注释完全落在本格内。
  - 其余可选建议（O1 个别单体剪影、O2 红方识别度、O3 直升机细节、O4 factory 立面明度、O5 场景道路衔接、O6 受损态收尾、O7 图集分组）列入后续迭代，不影响 v1 交付。
- 功能复核：独立新建子代理全量复核（报告见 `verify/functional_review_buildings_v1.md`）：结论 **ACCEPT WITH ISSUES** —— 离线图集 35/35、干净副本 6/6 字节一致、terrain v6 基线 3/3、浏览器交互 40+ 项全通过、桌面/手机零报错；复核中发现并修复 1 个真实缺陷 **N.zoom_pick**：`pickBuildingAt`/`bldScreenOf` 的屏幕包围盒 `hw/hh` 漏乘 `camera.zoom`，导致 zoom≠1 时拾取框尺寸错位（zoom 0.7 时悬停 HQ 拾到停机坪）。已补乘 `camera.zoom`，重建 HTML（新 md5 见 §11），并重跑 `offline_check_buildings_v1.py` 36/36、`final_verify_buildings_v1.py` 41/41。唯一 LOW 级遗留是文档 md5 旧值，已在本轮更新。

**已知限制 / 设计取舍**
- 红方 accent 变体已包含在 JSON 与 API（`placeBuilding(..., 'intact', 'red')`），演示页 UI 未提供红/蓝方切换按钮（可用控制台 API 验证，截图 `demo_building_red.png`）。
- 物件清除为永久性（拆除/`RESET BASE` 不恢复；刷新页面恢复），以便"占地内物件自动清除"语义简单、可复现。
- 建筑只与地形/其它建筑做深度偏置遮挡，不投射动态方向光阴影（采用烘焙接触阴影）；基地靠路但无自动连接支路贴图（O5）。
- 2×2 放置以光标所在格为左上角 `(col,row)`，占 `(col..col+1, row..row+1)`。

---

## 11. 关键文件校验（md5 / size）

| 文件 | 大小 (B) | md5 |
|---|---|---|
| `build/building_atlas.png` | 138,643 | `115576625cb171fe88c36bb257e3dfe3` |
| `build/building_atlas.json` | 34,074 | `b0b1866149417db1ac3df86209941b06` |
| `build/building_atlas_labeled.png` | 248,848 | `88ab9d86fb78741b10f4d99fb8d1d906` |
| `build/building_preview_1x.png` | 124,447 | `7c8528c1bbb1e2ee1bee204b3b7b8898` |
| `build/building_preview_2x.png` | 208,163 | `4266d95692f4541632df9c0f2b472e8f` |
| `tactical_grid_buildings.html` | 3,501,046 | `cb5735719d688008f3daed9f083dd8f8` |
| `tools/buildings_ext.js` | 34,897 | `8b8ac14ff3503ce4e74c123faca88b30` |
| `tools/build_buildings_html.py` | 13,007 | `58a57a0ccb17b48357056748df13f0e6` |
| `tools/shot_buildings.py` | 7,409 | `50c7157b18beec400aef25b92b3d488d` |
| `tools/gen_building_atlas.py` | 92,098 | `a12dc8f1f2f00797b9884df580767059`（迭代后以实际为准） |

**terrain v6 未改动（固定 md5，回归断言 T09）**：

| 文件 | md5 |
|---|---|
| `tactical_grid_sprites.html` | `a42956e09d52fa2050b1771121aaa015` |
| `build/terrain_atlas.png` | `2a7d7b2e6914b9a7080065697f38b0bc` |
| `README.md`（v6） | `46ff05b7770e59c04cdf0af5e6807f86` |

> 生成器/HTML 若在后续评审迭代中修改，请以 `verify/final_verify_buildings_v1_results.json`、`verify/cleanroom_buildings_v1.json` 和 zip 内为准；`building_atlas.png` 的 md5 同时写在 JSON `atlas.md5` 并由离线断言校验。

---

## 12. 复现步骤

```bash
cd /home/user/Doubao/chats/38461200079432194/terrain-sprites
python3 tools/gen_building_atlas.py           # 生成图集/JSON/标注/预览
python3 tools/build_buildings_html.py         # 合成 tactical_grid_buildings.html
python3 tools/shot_buildings.py               # 重拍 7 张截图（需 playwright + bundled chrome）
python3 verify/offline_check_buildings_v1.py  # 离线 36 项
python3 verify/final_verify_buildings_v1.py   # 全量回归（约 1.5 分钟，含桌面/手机交互）
```