# TACTICAL GRID // FUSION v1 — 聚变电站精灵与演示页集成

> 建筑贴图 v1 之后的追加迭代：把用户原创的两台程序化体素聚变电站（**聚变电站·环 Ring** / **聚变电站·泰坦 Titan**）
> 离线转换为符合本作建筑图集 1.0.0 契约的像素精灵资产，并集成进新的演示页 `tactical_grid_fusion.html`
> （terrain v6 地形 + 既有 12 种建筑 + 新增 2 台聚变电站）。
> **未改动** terrain v6 与 buildings v1 的任何产物（旧 md5 表全部保持有效，见 §11）。

---

## 1. 输入来源与设计说明

| 原件（原样归档于 `source/`，未改一字） | 大小 | md5 | 模型参数 |
|---|---|---|---|
| `source/fusion-reactor-ring.html` | 25,575 B | `92f2f92babc01484a1a9c5348bc5aa96` | GRID=44，R=16 银白格栅基座 + 环形核心（z2..7）+ 环内发光核心柱；canvas 340×280 |
| `source/fusion-reactor-titan.html` | 31,379 B | `5f73506bb4cf3f02f111420dda74d30e` | GRID=60，R=24 基座 + 环形核心 + 10 组冷却装置 + 4 座双曲线超高冷却塔（TOP=21）；canvas 500×380 |

两份原件均为用户自写的 Canvas 2D 程序化体素建筑（2:1 等距：`HW=4, HH=2, ZH=4`，体素 8×4 px）：
- 银白合金 + 冰蓝能量冷色调：`silver/silverL/silverD/steel/steelD/ice/iceB/iceD/core/dead/deadD/warn/alarm/f0..f5`
- 三面明暗：`FACE[k] = [shade(k,1.13), shade(k,0.84), shade(k,0.60)]`（顶面 / 左下 SW / 右下 SE）
- 自带 4 档损坏 `L0 完好 / L1 轻度 / L2 中度 / L3 严重`：基座块级破洞、环整段缺口（环 16 段中 L2 两段 / L3 四段；泰坦 18 段）、冷却装置按易损阈值削顶、冷却塔按命运表 `ok/lean/chip1..3/broken/stub/leanChip` 倾斜（罗德里格斯旋转量化到整数格）或断顶/拦腰断/只剩地基、L3 核心熄灭为 `dead/deadD`；
- 可切 4 个视角 `camDir = ISO-0..3`；运行时含建造阶段、动态粒子/能量流/方块火焰/扫描线/报警闪烁，以及深色底 + 地面网格 + HUD 文字 —— 这些都**不进**精灵。

**转换保留**：体素集合、损坏变形（逐公式一致，含哈希）、调色板、FACE 明暗公式、2:1 投影比例；
**转换去除/静态化**：背景、地面网格、扫描线、HUD 文字、建造动画、随机粒子；
**转换新增（静态像素）**：接触阴影（贴圆形基座的 5 层同心椭圆）、发光体素 2×2 高光点、环顶能量流光点（源 `drawEnergyFlow(t=0)` 的静态化、跳过缺口）、断口/塔顶/核心的确定性方块火焰（`f0..f5`）与零星余烬、报警体素常亮（L1/L2 = `warnOn`，L3 = `alarmOn`）。

---

## 2. 转换方法（`tools/gen_fusion_atlas.py`，纯 Python / PIL，确定性，约 2.7 s）

1. **模型移植**：把两份 HTML 的 `buildModel()` / `deformation()` / `blockHash()` / `rotXY()` / `project()` / `drawVoxel()` 逐行移植为 Python：
   - 体素计数：ring **2,181**、titan **7,336**；
   - JS 数值语义保真：`Math.round` = 向 +∞ 取整（非 Python 银行家舍入）；`(h^(h>>>13))*1274126177>>>0` 用 float64 乘法后 mod 2³² 复现 ToUint32；`blockHash` 的 `bx*73856093 ^ by*19349663 ^ 0x5f3a7c1d` 先 ToInt32 再异或。
   - `camDir` 对比了 ISO-0..3 四套渲染（见 `build/fusion_preview_*.png` 同款对比过程），最终选 **ISO-0**（源默认视角）：环的缺口/火焰在画面上左右对称展开，泰坦四塔呈前低后高的“王冠”轮廓，L3 断塔与熄灭核心可读性最好。
2. **尺寸求解（严格贴合契约底菱形）**：
   - 对 4 个损坏等级的存活体素（含倾斜/变形坐标）求投影后的最大水平外廓 `max_du` 与最大纵向 `max_dv`；
   - 体素立方体沿用源比例 `HW : HH : ZH = 1 : 1/2 : 1`，取 `HW = min( (W/2 − 0.6)/(max_du+1), (64·rows − 1.2)/(max_dv+1) )` 向下取 3 位小数：
     - `fusion_ring`：**HW=2.730, HH=1.365, ZH=2.730**，W=128, H=92，anchor=(64,60)；
     - `fusion_titan`：**HW=2.831, HH=1.4155, ZH=2.831**，W=256, H=189，anchor=(128,125)。
   - `W = 128·cols`、`H = anchor.y + 32·rows`，ground center 对齐 anchor；`ay = ceil(top_units·HW) + 4 + 2`。
3. **光栅化**：每个体素画三面立方体（顶面菱形 / 左下 SW 面 / 右下 SE 面，PIL 无抗锯齿 `polygon` + 同色 outline 封缝，硬边像素）。
   `px = (rx−ry−Δ0)·HW + ax`，`py = (rx+ry−Δ0y)·HH − wz·ZH + ay`，painter 排序 `depth = (rx+ry)·100 + wz`（稳定排序，与原 JS 一致）。
   火焰体素与模型体素合并进同一 depth 排序后绘制，保证前后遮挡正确。
4. **静态化细节**：
   - 高光点：仅对“顶面暴露”的发光体素（`(wx,wy,wz+1)` 非存活）画 2×2 亮像素（`core`/`iceB`，α235）；
   - 能量流：ring n=18/R=14、titan n=26/R=15，固定 `t=0` 的 18/26 个环顶光点，跳过该等级缺口段，颜色 intact=`core`、L1=`warnOn`、L2=`f2`；
   - 火焰：每个火源（断口/塔顶残骸/核心泄漏，与源 `buildFireSources` 同址）生成确定性火柱（L2 每源 2 柱、L3 每源 5 柱，高 2–5 体素，`f3/f4→f2→f1→f0` 渐变）+ 零星 2×2 余烬；
   - 报警灯：与源 `alarmAnchors`/`recomputeAlarmVoxels` 同锚点，取第一个存活候选体素改色为常亮 `warnOn`（L1/L2）/`alarmOn`（L3）。
5. **接触阴影**：基座为圆形（等距投影为椭圆），沿用 buildings v1 的同心渐淡思路改为 **5 层同心椭圆**（scale 1.0/0.94/0.87/0.79/0.70，alpha 44/53/62/71/80，色 `(6,12,10)`→`(3,6,6)`，外淡内深、偏深绿）；椭圆外缘 `hw=(max_du+1)·HW ≤ 64·cols`、`hh=(max_dv+1)·HH ≤ 32·rows`，水平/纵向不越出 128×64 / 256×128 瓦片包围盒、不入地。椭圆与模型圆基座的投影外廓重合：由于圆基座半径（ring R=16 / titan R=24 体素）略大于瓦片菱形，精灵基座及其阴影在**对角方向**会略微探过瓦片菱形的斜边（压到斜对角相邻格边缘，属圆形基座的物理外廓；瓦片本体仍是 1×1 / 2×2）。
6. **输出**：`build/fusion_atlas.png`（RGBA，shelf 排布 pad=4，1040×392）、`fusion_atlas.json`、`fusion_atlas_labeled.png`（968×1288，2 列×4 行，460px 格宽）、`fusion_preview_1x.png`、`fusion_preview_2x.png`（2080×784）、`build/ply2d/`。

---

## 3. 精灵清单（2 类型 × 4 状态 = 8 精灵）

| id | 类型 / 中文名 | size | state（损坏等级） | atlasRect [x,y,w,h] | anchor | topPx | height(logical px) | worldHeight | localBBox | 视觉要点 |
|---|---|---|---|---|---|---|---|---|---|---|
| `fusion_ring_intact` | fusion_ring · 聚变电站·环 | 1×1 | intact (L0) | [4,4,128,92] | [64,60] | 52 | 26.0 | 0.5745 | [1,8,127,92] | 银白格栅环 + 冰蓝环带 + 发光核心柱（顶面 2×2 高光）+ 18 个环顶能量流光点 |
| `fusion_ring_damaged_l1` | 同上 | 1×1 | damaged_l1 (L1) | [136,4,128,92] | [64,60] | 52 | 26.0 | 0.5745 | [1,8,127,92] | 外圈基座局部破洞（块级哈希）+ 5 个 `warnOn` 报警体素；核心完好 |
| `fusion_ring_damaged_l2` | 同上 | 1×1 | damaged_l2 (L2) | [268,4,128,92] | [64,60] | 55 | 27.5 | 0.6077 | [1,5,127,92] | 环缺口 2 段（seg 2,10）+ 缺口处方块火焰 + 能量流减为 9 点（暖色）；核心仍亮 |
| `fusion_ring_damaged` | 同上 | 1×1 | damaged (L3) | [400,4,128,92] | [64,60] | 60 | 30.0 | 0.6629 | [0,0,127,92] | 环缺口 4 段（2,5,10,13）+ 核心熄灭（`dead/deadD` 黑柱）+ 5 处火源 + `alarmOn` 红色报警 + 余烬 |
| `fusion_titan_intact` | fusion_titan · 聚变电站·泰坦 | 2×2 | intact (L0) | [532,4,256,189] | [128,125] | 118 | 59.0 | 1.3037 | [0,7,256,181] | 2×2 银白基座 + 大环 + 核心柱 + 10 组蓝顶冷却单元 + 4 座双曲线冷却塔（冰蓝塔口）+ 26 个能量流光点 |
| `fusion_titan_damaged_l1` | 同上 | 2×2 | damaged_l1 (L1) | [4,197,256,189] | [128,125] | 118 | 59.0 | 1.3037 | [0,7,256,181] | 基座成片破洞 + 部分冷却单元按易损阈值削顶 + `warnOn` 报警；塔全完好 |
| `fusion_titan_damaged_l2` | 同上 | 2×2 | damaged_l2 (L2) | [264,197,256,189] | [128,125] | 118 | 59.0 | 1.3037 | [0,7,256,181] | 环缺口 2 段（2,11）+ 塔 0 缺顶 / 塔 1 倾斜(~14°) / 塔 2 缺顶 / 塔 3 残顶 + 冷却单元多处削顶 + 断口火焰 |
| `fusion_titan_damaged` | 同上 | 2×2 | damaged (L3) | [524,197,256,189] | [128,125] | 79 | 39.5 | 0.8728 | [0,46,256,181] | 环缺口 4 段（2,5,11,14）+ 核心熄灭黑柱 + 塔 0 拦腰断 / 塔 1 倾斜残缺(~20.5°) / 塔 2 只剩地基短柱 / 塔 3 拦腰断 + 塔顶/缺口/核心火焰 + `alarmOn` 红色报警 |

> `topPx = anchor.y − localBBox 顶`（atlas px）；`height = topPx/2`（逻辑 px）；`worldHeight = topPx × √2/128`（世界单位，与 building_atlas 同公式）。
> L3 的 `topPx` 比 L0 小（塔被截断/倾斜变矮），属预期；`atlasRect` 高度不变以保证同一底菱形中心与尺寸稳定。
>
> **L1 可读化（导出层叠加，审美评审 M2）**：源 HTML 的 L1 只在基座外圈有块级破洞 + 报警灯，基地视角下容易被读成“完好亮灯”。导出层在不改源配色/整体剪影、不动 L2/L3（与源 `deformation()` 逐式一致）的前提下，为 L1 叠加轻度可见结构损伤：
> - `fusion_ring_damaged_l1`：围栏前右段 1 处窄缺口（宽 0.6 段，削掉 z≥5 上半层）+ 缺口下沿焦黑壁板（`steelD`/`dead`）；上方能量流光点避开缺口。明显轻于 L2 的两整段缺口。
> - `fusion_titan_damaged_l1`：左侧次要塔轻微倾斜（0.13 rad，L2 0.24 / L3 0.36 递进）、右侧次要塔轻微削顶（`chip1`，L2 `chip3` / L3 拦腰断递进）；后主塔与前塔保持完整；冷却单元按源磨损阈值局部削顶。
> - 相关元数据写入 `fusion_atlas.json` 的 `augment` 字段；`ply2d` 切片条同步反映（L1 同模型）。

---

## 4. 契约（与 `building_atlas.json` 1.0.0 同构，可直接被既有落地/拾取公式复用）

```jsonc
// build/fusion_atlas.json 摘要
{
 "version": "1.0.0",
 "name": "TACTICAL GRID // FUSION",
 "generator": "tools/gen_fusion_atlas.py",
 "atlas": {"image":"fusion_atlas.png","width":1040,"height":392,"scale":2,"packing":"shelf","padPx":4,"spriteCount":8,"md5":"63f6d0469eefde7b6a81ce6854a3d5ff"},
 "projection": {"type":"isometric-2:1","pitchDeg":30,"yawDeg":45,"ppu":73.2,"logicalCell":[64,32],"atlasScale":2,"atlasCell":[128,64],"terrainAnchorLiftPx":224,"worldPerAtlasPx":0.01104854,"voxelScale":{"ring":{"HW":2.73,"HH":1.365,"ZH":2.73,"camDir":0},"titan":{"HW":2.831,"HH":1.4155,"ZH":2.831,"camDir":0}}},
 "shading": {"topLuma":1.13,"wallSW":0.84,"wallSE":0.60,"contactShadow":true},
 "augment": {"l1Readability":"…导出层 L1 可读化…","staticFx":"…静态火焰/高光/能量流/报警…"},
 "categories": ["power"],
 "types": [
   {"type":"fusion_ring","name":"Fusion Ring Reactor","nameZh":"聚变电站·环","category":"power","size":[1,1],"tags":["1x1","fusion","reactor","power"],
    "sprites":{"intact":"fusion_ring_intact","damaged_l1":"fusion_ring_damaged_l1","damaged_l2":"fusion_ring_damaged_l2","damaged":"fusion_ring_damaged"},
    "damageLevels":{"intact":0,"damaged_l1":1,"damaged_l2":2,"damaged":3},
    "source":{"file":"source/fusion-reactor-ring.html","grid":44,"voxel":4}},
   {"type":"fusion_titan","name":"Fusion Titan Reactor","nameZh":"聚变电站·泰坦","category":"power","size":[2,2], ...}
 ],
 "sprites": [ /* 8 条：id,type,name,nameZh,category,size,state,accent,tags,damageLevel,atlasRect,anchor,footprint,topPx,height,worldHeight,localBBox */ ]
}
```

- **anchor** = 底菱形中心像素：`anchor = [W/2, H − 32·rows]`；`footprint = {cols, rows, w:128·cols, h:64·rows, top:[ax, ay−32·rows], right:[ax+64·cols, ay], bottom:[ax, ay+32·rows], left:[ax−64·cols, ay], center:[ax, ay]}`。
- 1×1：中心 = 地形格中心；2×2：中心 = 四格公共节点 `offset(col+1, row+1)` —— **与 buildings v1 完全一致**。
- 运行时落地公式（`buildings_ext.js` 原样复用，零改动）：
  `center = ground + CAM_R·(W/2 − ax)·S + CAM_U·(ay − H/2)·S + CAM_N·bias`，`S = √2/128 = 0.01104854`，`ground = (col + cols/2 − HALF_W, level·HEIGHT_STEP, row + rows/2 − HALF_D)`，`bias = 0.72 + 0.0006·(col+row)`。
- 透明底 RGBA；无平滑/无背景残留；轮廓外 alpha=0；接触阴影为贴合圆基座的 5 层同心椭圆（非菱形），不超出瓦片包围盒（对角处随圆基座外廓略越菱形斜边，见 §2.5）。
- state 命名：`intact`（L0）、`damaged_l1`（L1）、`damaged_l2`（L2）、`damaged`（L3，既有 STATE 按钮切换到的“受损”即 L3）。

---

## 5. 预览 / 标注 / ply2d（可选加分）

- `build/fusion_atlas_labeled.png`（968×1288 RGB）：2 列 × 4 行，每格 460×`cell_h`（`max(H)+84`），格内画底菱形参考框、精灵、id / 尺寸 / state / L 等级 / topPx / anchor / 像素尺寸 / 英文名，注释不越格。
- `build/fusion_preview_1x.png`（1040×392 RGB）与 `build/fusion_preview_2x.png`（2080×784 RGB）：深底 `(9,19,25)` 合成。
- **ply2d 兼容切片条**（`build/ply2d/`，共 8 条）：`<type>_<state>.stack.png` + `*.stack.json` + `index.json`。
  - 格式 `tactical-grid-ply2d-stack/1.0`：竖直条 PNG（宽 = 精灵 W，高 = 各层切片高之和），**底层 z 最小 → 顶层 z 最大**；每个切片是该 `z` 层全部存活体素（按 painter 深度排序、含报警改色，**不含火焰/高光**，保持可旋转体素模型纯净）光栅化到统一 W 宽画布的结果。
  - `*.stack.json` 字段：`type, state, damageLevel, camDir, image, sheetWidth, sheetHeight, frameWidth(=W), order:"bottom-to-top", zLevels[], voxel{HW,HH,ZH}, anchorX, frames[{y,h,topOffset}]`。
  - `index.json` 的 `stacks[]` 用**相对项目根的路径**（`file:"build/ply2d/…stack.png"`、`json:"build/ply2d/…stack.json"`、`image` 文件名、`frames/w/h`），不内嵌机器绝对路径。
  - 用法：按 `frames` 顺序 `ctx.drawImage(stackImg, 0, f.y, W, f.h, dx, dy + f.topOffset, W, f.h)` 从底到顶叠放即可还原该状态；若要 4 向旋转精灵，可用 `gen_fusion_atlas.py --cam 1|2|3` 重新导出另一视角的切片条（4 个 camDir 即 4 个朝向）。
  - 条数/帧数：ring 各状态 13 层（128×691）；titan intact/L1/L2 22 层（256×2597）、L3 17 层（256×1552，因断塔层消失）。

---

## 6. 演示页集成（`tactical_grid_fusion.html`）

**构建：`tools/build_fusion_html.py`（输出 `tactical_grid_fusion.html`，约 3.61 MB）**
- 外壳与 terrain v6 注入、右栏结构、紧凑 CSS 全部沿用 `build_buildings_html.py` 的 fusion 版（标题 `TACTICAL GRID // FUSION v1`、版本 `BUILD 2.1.0`、品牌 `// SECTOR-7G · FUSION OPS`）。
- **运行时合成图集**：`building_atlas.png`（2048×1252，置顶）+ `fusion_atlas.png`（1040×392，置 y=1252）→ 合成 PNG 2048×1644（md5 `3d54348859b810d6b6fb8b642e5a7d66`，仅内嵌于 HTML，不落盘覆盖旧图集）；fusion 8 个精灵的 `atlasRect.y` 加 1252（`atlasCanvasY` 保留原图集坐标）。
- **合并元数据**：`__BUILDING_META__` = buildings 36 精灵/12 类型 + fusion 8 精灵/2 类型 = **44 精灵 / 14 类型 / 15 categories→含 power**；`fusion` 字段保留 fusion 原图集类型/精灵/体素比例；`atlas.md5` 为合成 PNG md5，`atlas.sources` 记录两张源图集 md5 与偏移。
- **零改动复用**：`tools/buildings_ext.js` 原文件不改；构建时仅在生成的 HTML 里、`initBuildings();` 之前注入一行 `PRESET_LAYOUT.push(['fusion_titan', 8, 6], ['fusion_ring', 10, 5]);`。
- **`tools/fusion_ext.js`**（追加在 buildings_ext.js 之后、同一 module 作用域）：
  - `BLD_SHORT`: `fusion_ring → 聚变·环`、`fusion_titan → 聚变·泰坦`；`BLD_CAT_SHORT.power → PWR`；`BLD_STATE_CN.damaged_l1 → 受损 L1`、`damaged_l2 → 受损 L2`；
  - 包装 `bldSpriteId`：带 `damageLevels` 的 fusion 类型支持 `intact/damaged_l1/damaged_l2/damaged`，无 `intact_red` 时忽略红方 accent（避免 API 传 `'red'` 取到 undefined）；既有 12 类型透传原实现；
  - `setBuildingDamage(uid, state)`、`setFusionDamage(state)`（全部聚变电站切档）、`fusionStats()`；挂在 `window.__FUSION`、`window.__TACTICAL`，并 `Object.assign` 到 `window.__BUILDINGS`；
  - `createBuildList()` 重建 BUILD 列表（14 项，fusion 两项带冰蓝高亮边框）；小地图包装：在既有小地图之上为受损的聚变电站补画分级色点（L1 `#ffd25c` 黄 / L2 `#ffb347` 琥珀 / L3 `#ff8a3d` 橙，ring 2.2px、titan 3.2px），坐标按小地图像素映射 `mmOx+(col+cols/2)·mmPx, mmOy+(row+rows/2)·mmPx` 直接换算（既有 12 类建筑的原生小地图点位公式继承自 v1 基线，对基地附近的点存在同源偏移，本版未改动既有逻辑）；
  - 底栏状态在 `bldImg.onload` 后改写：桌面 `FUSION ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS`，窄屏（≤600px）`FUSION ATLAS · 14 STRUCTURES` 并把 `#ro-status` 上限放宽到 40vw，避免手机底栏被截成半词。

**演示页行为（全部沿用 buildings v1 交互与键位）**
- 首屏预置 **14 栋 / 29 格**：原 12 栋（24 格）+ `fusion_titan`（2×2 @ base+(8,6)）+ `fusion_ring`（1×1 @ base+(10,5)）；基地选址算法不变（base site = 121,101，11×8）。
- BUILD 列表 14 项（原 12 + 聚变·环 1×1·PWR + 聚变·泰坦 2×2·PWR，图标取自融合精灵缩略图）；点选进入放置模式（蓝图幽灵 + 菱形蓝图 + 合法性着红/青）。
- 左键放置、同格再点 `BLOCKED · OCCUPIED`、非法地形拦截（WATER/ROAD/SLOPE/SNOW COVER/POND/LEVEL MISMATCH/OCCUPIED/OUT OF MAP）、Esc/右键取消、右键拆除、DEMOLISH 模式左键拆除、`RESET BASE` 恢复 14 栋、`STATE · INTACT/DAMAGED` 按钮（聚变受损 = L3）、`R` 聚焦基地、`X` 切换选中建筑状态、手机触摸（tap BUILD 项 → tap 画布放置后自动退出放置模式）。
- TARGET 卡片：悬停/选中融合建筑显示 `聚变电站·泰坦 · Fusion Titan Reactor` / `INTACT · 完整`（或 `DAMAGED · 受损`、`DAMAGED_L1 · 受损 L1` 等）/ `2×2 @ 129,107 · LV0`；放置幽灵时 `BLUEPRINT · OK` / `BLOCKED · reason`；无建筑时恢复地形三行读数。
- Draw calls：普通 3（地形 1 + 物件 1 + 建筑 1）；放置/幽灵模式 7（+蓝图填充 +蓝图描边 +幽灵 +地面高亮）。
- 统计：`BUILDINGS 14 · 29 CELLS` / `STATES 14 INTACT · 0 DMG`；`MAP DATA` 新增 `FUSION 2 TYPES · 8 SPR`，`BLD ATLAS 2048×1644 · 44 SPR`。
- 手机 390×844：沿用 buildings v1 窄屏 HUD 规则（label/value 留距、value 折行、统计卡片、底栏省略），零 console error、无横向溢出。

**放置/状态 API（`window.__BUILDINGS` / `window.__FUSION` / `window.__TACTICAL`）**

| 调用 | 说明 |
|---|---|
| `__BUILDINGS.types.fusion_ring / fusion_titan` | 类型元数据（含 `damageLevels`、`sprites{intact,damaged_l1,damaged_l2,damaged}`、`source`） |
| `__BUILDINGS.canPlaceAt(type,col,row)` | `{ok,reason,level,cells}`；2×2 以光标格为左上角占 `col..col+1 × row..row+1`，四格需同 level、合法材质、无 slope/cover/pond/被占 |
| `__BUILDINGS.place(type,col,row,state?,accent?)` / `placeBuilding` | 放置；`state` 可取 `'intact'|'damaged_l1'|'damaged_l2'|'damaged'`（缺省 `bldGlobalState`）；失败返回 null 并 setStatus `PLACE FAILED · reason` |
| `__BUILDINGS.remove(uid)` / `demolishAt(col,row)` | 拆除并刷新统计 |
| `__FUSION.setBuildingDamage(uid,'damaged_l1'|'damaged_l2'|'damaged'|'intact'|0..3)` | 单座聚变电站切损坏等级（`__BUILDINGS.setBuildingDamage` 同函数） |
| `__FUSION.setFusionDamage(state)` | 全部聚变电站切档（`__BUILDINGS.setFusionDamage` 同函数） |
| `__FUSION.stats()` | `{total, byState{intact,damaged_l1,damaged_l2,damaged}, byType}` |
| `__BUILDINGS.setAllState('intact'|'damaged')` | 全部建筑完整/受损（L3）——STATE 按钮同源 |
| `__BUILDINGS.restoreBase()` / `focusBase()` | 恢复预置 14 栋 / 镜头聚焦 |
| `__BUILDINGS.spriteId(type,state,accent)` | 多级状态 → 精灵 id（fusion 忽略 red accent） |
| `__BUILDINGS.screenOf(b)` / `pickBuildingAt(x,y)` / `tileToScreen(c,r)` | 屏幕测点（已含 `camera.zoom` 修正） |

---

## 7. 验证

**自动化校验（最终产物实测，2026-12-21）**
- **离线校验** `verify/offline_check_fusion_v1.py` → `verify/offline_fusion_results_v1.json`：**30 / 30 PASS**（独立实现，不 import 生成器；覆盖图集 RGBA/尺寸/md5 自洽、JSON 字段与类型/精灵清单、anchor/footprint/底菱形几何、四分档差异统计、标注/预览、ply2d 8 条、源归档、旧产物 md5 未变）。
- **总校验** `verify/final_verify_fusion_v1.py` → `verify/final_verify_fusion_v1_results.json` / `.log`：**48 / 48 PASS**
  - **A 离线** 1/1（转跑离线 30/30）；
  - **B HTML 静态** 7/7（标题/版本 `BUILD 2.1.0`；合并元数据 44 精灵/14 类型/2 融合；内嵌合成图集 2048×1644、md5 `bd6de4cf…` 与 `meta.atlas.md5` 一致、逐像素 == building_atlas(2048×1252) 置顶 + fusion_atlas(1040×392) 贴 y=1252；8 个 fusion 精灵 `atlasRect.y == 原 y+1252` 且保留 `atlasCanvasY`）；
  - **C 干净副本复现** 1/1：只复制生成器/构建脚本/扩展层/源图集/原件到临时目录重跑 → **6 产物逐字节 md5 全部一致**（`fusion_atlas.png/.json`、标注、两张预览、`tactical_grid_fusion.html`；`verify/cleanroom_fusion_v1.json`）；
  - **D 桌面 1440×820 真实交互** 35/35：首屏 14 栋/29 格/14 类型/2 聚变 intact；`__BUILDINGS.spriteId` 专项回归（fusion L1/L2/L3/intact、red 回落、旧 12 类透传）；`setBuildingDamage` 数字 0..3 与 `'l1'/'l2'` 规范化、只作用目标、非法 uid/类型返回 false；`setFusionDamage` 批量；STATE 按钮全损（两座融合 → `_damaged`）与复原；**真实鼠标**点 BUILD「聚变·泰坦 2×2」→ 幽灵 `BLUEPRINT · OK`/spriteId 正确/蓝图可见/draw calls 7 → 点击落地（`2×2 @124,110`，15 栋/33 格/占格 4 格同 uid/统计 `15 · 33 CELLS`）→ 同格复点 `OCCUPIED` 拦截并保持 15 栋 → Esc 取消；非法地形拦截 `OCCUPIED / POND / ROAD / SLOPE / SNOW COVER / WATER / OUT OF MAP` 及真实鼠标悬停 ROAD 拦截；**真实鼠标**放 1×1 聚变·环 → 右键拆除（16→15，fusion 4→3）；API 放 titan 再拆；RESET 恢复 14/29；缩放 0.7/1.0/1.4 拾取不漂移；损坏全局态下新放置即 L3；**console error / pageerror / requestfailed = 0**；右栏无溢出；draw calls 闲置 3 / 放置模式 7；
  - **E 手机 390×844（dsf2, touch）** 4/4：无横向溢出（doc 390/390、右栏 overflow hidden）；14 项 BUILD / 14 栋 / calls 3；tap 选「聚变·环」→ tap 画布合法格成功落地（15 栋/`15 · 30 CELLS`）并自动退出放置模式；console 0 错；
  - **F 截图** 1/1：7 张全部存在、非空、尺寸正确（桌面 1440×820 ×5、mobile 780×1688、source_compare 1000×798）、md5 互异。

**双审闭环（两轮均为本任务全新独立子代理；报告归档于 `verify/`）**
- **功能全量复核**（独立复核子代理，全新）：结论 **PASS WITH ISSUES**，报告 `verify/functional_review_fusion_v1.md`（原始结果 `verify/review_artifacts/*.json`）。独立覆盖 A 源与归档 / B 图集契约 / C 锚点几何 / D ply2d / E HTML 静态 / F 桌面交互 / G 手机 / H 截图 / I 文档 / J zip；桌面与手机 console error 均为 0；干净副本独立重跑 md5 一致；确认 `__BUILDINGS.spriteId` 的 L1/L2 解析修复生效。提出的问题与处置：
  - **Major — 小地图受损分级色点落出画布**（`fusion_ext.js` 补画点沿用了基线公式多加 `HALF_W/HALF_D`）：**已修复**为 `mmOx+(col+cols/2)·mmPx, mmOy+(row+rows/2)·mmPx`（既有 12 类原生小地图点位公式属 v1 基线同源问题，按“不改旧逻辑”保留并在 §9 说明）；
  - Minor — README §11 md5/占位符滞后：**已同步**（本版）；
  - Nit — ply2d `index.json` 内嵌绝对路径：**已改为相对项目根路径**；Nit — 阴影椭圆“严格落在菱形内”表述偏满：**已在 §2.5 改为准确描述**（与圆基座外廓重合、对角方向略越菱形斜边、不越瓦片包围盒）。
- **审美评审（第 1 轮，全新子代理）→ REVISE（7.6/10），报告 `verify/aesthetic_review_fusion_v1_round1.md`**：
  - Must-fix **M1**：`fusion_atlas_labeled.png` 右下泰坦 L3 第二行注释压下边框、环面板缺底菱形参考线；
  - Must-fix **M2**：L1 轻度损坏态与 L0 差异过小（基地视角易读成“完好亮灯”）；
  - Nice-to-have：N2 阴影内圈加深、N4 手机底栏状态截断（均已做）；N1/N3/N5/N6 中 N1（菱形统一）已做。
- **修复**：标注图重排版（独立文字带 `TEXT_BAND=64`、字号按格宽自适应、面板完整边框、环/泰坦统一叠画青色底菱形参考线 + anchor 点）；生成器加导出层 L1 可读化（见 §3）；阴影内圈 alpha 38..70 → 44..80；手机底栏短文案 `FUSION · 14 UNITS` + `#ro-status` 40vw；重出全部产物、重拍 7 张截图、重跑校验 48/48。
- **审美评审（第 2 轮，再次换用的全新子代理）→ ACCEPT（7.9 / 10）**，报告 `verify/aesthetic_review_fusion_v1_round2.md`。M1、M2 均验收通过（注释全部在框内、菱形参考统一；环 L1 出现单段窄缺口+焦黑壁板无明火、泰坦 L1 仅单塔轻倾+单塔削冠且主塔/前塔完整，明显轻于 L2，L0→L1→L2→L3 递进平滑），无新增阻塞项；遗留 N2/N3/N5/N6 为可选优化；手机底栏截断确认修复，另提示 390 宽下右栏末行 `FUSION 2 TYPES · 8 SPR` 贴近视口底边（可滚动查看，非阻塞）。

## 8. 截图（`shots/`）

| 文件 | 内容 |
|---|---|
| `demo_fusion_base.png` | 桌面 1440×820 首屏默认视角：预置基地 12 建筑 + 2 聚变电站 intact（右下角两座并排） |
| `demo_fusion_showcase.png` | 特写（zoom 1.6）：聚变·泰坦（2×2）+ 聚变·环（1×1）同屏完整态，银白冷色 + 冰蓝发光 + 椭圆接触阴影 |
| `demo_fusion_damaged.png` | 受损态特写：STATE 全损后两台均为 L3（环 4 处缺口+熄灭核心+火柱；泰坦断塔/短柱/倾斜残塔+熄灭核心+火焰）；鼠标悬停泰坦 TARGET 显示 `DAMAGED · 受损` |
| `demo_fusion_levels.png` | 聚变·环 四级损坏对照 L0→L1→L2→L3 并排（API 放置 4 座演示） |
| `demo_fusion_place.png` | 选「聚变·泰坦 2×2」蓝图：半透明青色幽灵 + 菱形蓝图 + `BLUEPRINT · OK` / `2×2 @ col,row`，draw calls 7 |
| `demo_fusion_mobile.png` | 手机 390×844 默认视角 |
| `fusion_source_compare.png` | 源 HTML 运行态 canvas 截图对照：上排 ring L0/L3、下排 titan L0/L3（左完好 / 右 L3 严重） |

---

## 9. 已知限制 / 设计取舍

- 体素尺寸受契约限制：圆形基座须完整落入 128×64（1×1）/ 256×128（2×2）底菱形，且 4 个损坏态共用同一 `HW`（保证换档不缩放），`fusion_ring` 取 HW=2.73、`fusion_titan` 取 HW=2.831（受 L3 倾斜塔水平外扩约束）；因此环 1×1 精灵为 128×92、泰坦 2×2 为 256×189，比 buildings v1 的高层建筑（如 HQ 256×284）矮，但宽度占满瓦片。
- 源 HTML 的动态元素（火焰粒子、能量流光、报警闪烁、蒸汽、扫描线、施工阶段）被静态化为确定性像素；不依赖运行时动画。
- 红方 accent 变体未导出（L1/L2 额外两级状态已作为可选加分交付）；API 对 fusion 传 `'red'` 会自动回落蓝方，不会崩溃。
- `fusion_titan` 的 L3 断塔/倾斜导致 `topPx` 118→79；`fusion_ring` L2/L3 因火焰/高光略高于 L0（52→55/60）。
- 演示页中 RED 阵营切换按钮仍不存在（与 buildings v1 相同，API 支持红方既有 12 类）。
- 小地图：聚变两型的受损分级色点（黄/琥珀/橙）由 fusion_ext 按 `mmOx+(col+cols/2)·mmPx` 正确落点；既有 12 类建筑的原生小地图点位公式继承自 v1 基线（多加了一次半图偏移，基地附近的点可能落出小地图），本版遵循“不改旧产物/旧逻辑”未动它。
- 演示页沿用基线的 three.js `unpkg` CDN 引用（与 tactical_grid_buildings.html / tactical_grid_sprites.html 相同），断网打开时 3D 渲染库不可用；资产本身（图集/JSON/切片条/预览）完全离线。
- L1 可读化为导出层叠加（见 §3），与源 HTML 的 L1 运行态相比多了 1 处窄缺口(环) / 轻微倾斜+削顶(泰坦次要塔)；若需 100% 源样可把生成器中 `RING_L1_NOTCH_HALF`/`TITAN_TOWER_FATE` 的 L1 项还原后重跑。
- 源 HTML 里 `ring` 的 `camDir` 为 90° 旋转对称（4 视角近似相同），`titan` 的 4 视角差异明显；本版统一用 ISO-0。

---

## 10. 文件与复现

**新增文件（均未改动旧产物）**
```
tools/gen_fusion_atlas.py     生成器（图集/JSON/标注/预览/ply2d）
tools/build_fusion_html.py    演示页构建
tools/fusion_ext.js           聚变扩展层（多级损坏态 / API / 图标 / 小地图）
tools/shot_fusion.py          Playwright 截图脚本
tactical_grid_fusion.html     聚变演示页（terrain v6 + 12 建筑 + 2 聚变电站）
source/fusion-reactor-ring.html, source/fusion-reactor-titan.html   用户原件归档
build/fusion_atlas.png/.json, fusion_atlas_labeled.png, fusion_preview_1x.png, fusion_preview_2x.png
build/ply2d/*.stack.png, *.stack.json, index.json
shots/demo_fusion_*.png, shots/fusion_source_compare.png
verify/offline_check_fusion_v1.py, final_verify_fusion_v1.py, 结果 json/log, cleanroom_fusion_v1.json
README_fusion.md
```

**复现步骤**
```bash
cd terrain-sprites
python3 tools/gen_fusion_atlas.py          # ~2.7 s → build/fusion_atlas.* + ply2d
python3 tools/build_fusion_html.py         # → tactical_grid_fusion.html（3.61 MB）
python3 tools/shot_fusion.py               # 重拍 7 张截图（含源 HTML 对照，约 2–3 分钟）
python3 verify/offline_check_fusion_v1.py  # 离线断言
python3 verify/final_verify_fusion_v1.py   # 离线 + HTML 静态 + 干净副本 + 桌面/手机交互 + 截图
# 其他视角切片条：python3 tools/gen_fusion_atlas.py --cam 1   （会重写 build/fusion_atlas.* 为 ISO-1；交付默认 ISO-0，重跑后请再执行一次不带 --cam 的命令恢复）
```

---

## 11. 关键文件 md5 / 大小

| 文件 | 大小 (B) | md5 |
|---|---|---|
| `build/fusion_atlas.png` | 60,706 | `a64302c2d0ebe53bca01d680c42aa4b5` |
| `build/fusion_atlas.json` | 10,610 | `36fdff641717f358b66485a03971ca38` |
| `build/fusion_atlas_labeled.png` | 106,437 | `dcc16c7b58c86cd84d88b4cab987ba46` |
| `build/fusion_preview_1x.png` | 56,144 | `dac0f26cea94beb9c75cefee279c65ec` |
| `build/fusion_preview_2x.png` | 78,049 | `68abe0779fb797f80d9241b8f377b406` |
| `build/ply2d/index.json` | 1,823 | `9bfa176f04aee9c925f4f070f5b374cc` |
| `build/ply2d/*.stack.png|.json`（16 个） | 共 258,902 | 由生成器确定性产出（8 条 × png+json） |
| `tactical_grid_fusion.html` | 3,611,812 | `c92679be1a7cb3176b1acdf0b732dd22` |
| `tools/gen_fusion_atlas.py` | 49,718 | `796855def979d0117c01d4912a6081b5` |
| `tools/build_fusion_html.py` | 17,207 | `cdbaa087afd62e673b52dccb812d086a` |
| `tools/fusion_ext.js` | 6,034 | `e45dec152f5da998920733b0628a0354` |
| `tools/shot_fusion.py` | 10,355 | `8517ed3c39bcaa173f4bc448409f059c` |
| `source/fusion-reactor-ring.html` | 25,575 | `92f2f92babc01484a1a9c5348bc5aa96`（原件） |
| `source/fusion-reactor-titan.html` | 31,379 | `5f73506bb4cf3f02f111420dda74d30e`（原件） |
| `shots/demo_fusion_base.png` | 728,720 | `7ca760b874e50f56b18ebfd84031b50e` |
| `shots/demo_fusion_showcase.png` | 572,723 | `9ad9c3469a6da2ac1aa5cbaa7a3aaad4` |
| `shots/demo_fusion_damaged.png` | 587,348 | `9b447e68c6c0607db1dd5e761c831f81` |
| `shots/demo_fusion_levels.png` | 529,463 | `d93f35b403efabef7c82ee96b10b5407` |
| `shots/demo_fusion_place.png` | 760,878 | `5962a39c424a6dd30f7652a762ead905` |
| `shots/demo_fusion_mobile.png` | 485,421 | `31b0ded1584252aae0a5acc9e9c3f492` |
| `shots/fusion_source_compare.png` | 506,645 | `3aa6841008b6c1049619b2ff6b1ea584` |

> 合成图集（运行时内嵌于 HTML，不落盘）：2048×1644，md5 `bd6de4cfcd9666ce97cacf4eda3663b8`。`build/fusion_atlas.json` 内嵌 `atlas.md5 = a64302c2…`；`verify/final_verify_fusion_v1_results.json` 记录实测。

**旧产物未改动（回归断言，全部与交付时一致）**

| 产物 | md5 |
|---|---|
| terrain v6：`build/terrain_atlas.png` | `2a7d7b2e6914b9a7080065697f38b0bc` |
| terrain v6：`tactical_grid_sprites.html` | `a42956e09d52fa2050b1771121aaa015` |
| terrain v6：`README.md` | `46ff05b7770e59c04cdf0af5e6807f86` |
| buildings v1：`build/building_atlas.png` | `115576625cb171fe88c36bb257e3dfe3` |
| buildings v1：`build/building_atlas.json` | `b0b1866149417db1ac3df86209941b06` |
| buildings v1：`tactical_grid_buildings.html` | `cb5735719d688008f3daed9f083dd8f8` |
| buildings v1：`tools/buildings_ext.js` | `8b8ac14ff3503ce4e74c123faca88b30` |
| 旧交付 zip：`../terrain-sprites-v6.zip` | `15b6b0ac06bc904eab0f8d2942348960` |
| 旧交付 zip：`../terrain-sprites-buildings-v1.zip` | `84821c0f8c8c7de2a8d2134aec8affd5` |
| 新交付 zip：`../terrain-sprites-fusion-v1.zip` | 打包后实测（见交付回报 / `verify/` 结果） |