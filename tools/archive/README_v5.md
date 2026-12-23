# TACTICAL GRID // TERRAIN SPRITES v5

为 `tactical_grid_original.html`（TACTICAL GRID // FUI, BUILD 0.5.2，Three.js 正交相机 ISO 2:1）制作的程序化等距地形精灵图集与配套演示页。

**v5 模型 = v4 模型 + 两个新维度：① 每种地块多个可辨样式（`style` 变体，5 个平地材质各 3 套纹理、柱体 2 套、水 3 套、道路 2 套、覆雪 2 套、潮湿 2 套）；② 邻接感知——`styleAt(c,r)` 按低频 Voronoi 片区 + 共享边缘哈希挑风格，且相邻积水格（`pond ≥ 2`）按 4 邻连接掩码 *随机合并水坑*（`pond_<MAT>_s<2|3>_m<mask>`，连通概率 0.68，对称）。** v4 的全部能力（LV0..LV5、SNOW、60 个坡、覆雪 `MAP.cover`、积水三态 `MAP.pond`、6 个覆雪物件、`setTile/setSlope/setCover/setPond`、小地图混色、手机端）零回归：v4 的 182 个同名精灵在图集中**逐像素冻结**（style 0 = v4 原图）。

**v5 快照**：**406 精灵**，**16 列 × 26 行 = 416 格（末 10 格透明）**，图集 **2048×7488** RGBA（单格 128×288，任一边 ≤ 8192，兼容 swiftshader）；JSON `version: "5.0.0"`（每个精灵含 `style` / `styleName`，顶层新增 `styles` 块、`cover.pond.merge` 合并规则）；演示页 `TACTICAL GRID // TERRAIN v5` / `BUILD 1.0.0`（`ATLAS 16×26 · 406 SPR`，新增 `STYLES` 统计行）。相对 v4（206 精灵）：+60 平地风格（5 材质 × 2 新风格 × 4 fringe）、+25 柱体风格（5 × 5 级 × 1 新风格）、+8 水面（2 新风格 × 4 帧）、+16 道路（1 套新铺装）、+27 覆雪（平地 12 + 柱体 15）、+12 潮湿（3 材质 × 4 fringe × 1 新风格）、+72 合并积水掩码（3 材质 × 2 状态 × 16 掩码 = 96，取代 v4 的 24 个 `pond_*_s2/s3_f0..f3`）→ 206 + 60 + 25 + 8 + 16 + 27 + 12 + 72 = **406**。

## 目录

| 路径 | 说明 |
| --- | --- |
| `tactical_grid_original.html` | 用户原版（未改动，留作对照） |
| `tactical_grid_sprites.html` | v5 单文件演示页（内嵌 base64 图集与脚本；three.js 与原版一样走 unpkg importmap，首次打开需联网） |
| `build/terrain_atlas.png` | 图集本体：2048×7488 RGBA 透明底，16 列 × 26 行（406 个精灵，末 10 格空） |
| `build/terrain_atlas.json` | 元数据（5.0.0）：尺寸/锚点/高度等级/高度明度/坡定义/cover 块（含 `pond.merge` 合并规则）/**`styles` 块**/材质表（`sprites` 嵌套 `{s0,s1,s2}` 结构）/物件表/逐精灵条目（含 `style`/`styleName`）/拼接 notes |
| `build/terrain_atlas_labeled.png` | 标注浏览版（每格名称 + 材质/高度/fringe/坡向/积水状态/风格说明） |
| `build/terrain_map_preview.png` / `_2x.png` | 16×12 示例场景拼接预览（v5 规则：`styleAt` 风格分区 + 积水随机合并，标注图同规则），3× 与 2× 两版 |
| `shots/` | 演示页与示例场景截图（v5 重拍 10 张 `demo_*.png` + `original.png`，**新增 `demo_styles.png`（多风格平地）、`demo_pondmerge.png`（连通/孤立积水）**） |
| `tools/gen_terrain_atlas.py` | v5 图集生成器（纯程序化，固定种子，约 13 s，可逐字节复现；含 Python 版 `styleAt`/`pondMaskAt` 镜像供预览/标注图） |
| `tools/demo_script.js` / `tools/build_demo_html.py` | 演示页脚本（v5）与单文件构建脚本 |
| `tools/shot_demo.py` / `tools/shot_original.py` | Playwright 无头截图脚本（`shot_demo.py` 无参数 = 批量重拍 10 张 `shots/demo_*.png`，其中 `demo_styles` / `demo_pondmerge` 的相机位与悬停点由运行时扫描 MAP 自动选取） |
| `tools/archive/` | 旧版脚本归档：`*_v1.*`、`*_v2.*`、`*_v3.*`、**`*_v4.*`**（`gen_terrain_atlas_v4.py`、`demo_script_v4.js`、`build_demo_html_v4.py`、`shot_demo_v4.py`、`README_v4.md` 等） |
| `tools/proto_mountain.py` / `proto_mountain2.py` | 早期台地/山体绘制原型（开发留档，不参与构建） |
| `verify/` | v5 回归套件与结果：`final_verify_v5.py`（v5 全量回归：离线 26 + 干净副本复现 + HTML/README 一致性 + 桌面/手机浏览器实测）、`offline_check_v5.py`（离线 26 项，可单独运行）、`v5rules.py`（v5 样式/积水规则的 Python 逐位镜像）、`ref_v4/`（v4 最终图集与 JSON 参考副本，像素冻结对照）、`final_verify_v5_results.json`、`final_verify_v5.log`、`archive_v4/`（v4 的 verify 脚本与结果存档） |

## 投影与规格（与 v4 相同）

- 逻辑菱形 64×32（2:1）；**逻辑单元格 64×144**；**2× 导出** → 图集格 **128×288**，菱形 128×64。
- 菱形贴齐单元格底部：`DY0 = 112` 逻辑 px（atlas 224）；锚点（脚下菱形中心）= 逻辑 `(32,128)` / atlas `(64,256)`。
- `footprint` 在 `terrain_atlas.json` 中为图集绝对坐标（`x = col*128, y = row*288 + 224, w = 128, h = 64`）；`sprites[]` 中 `anchor` 为格内坐标 `(64,256)`。
- 与 three.js `OrthographicCamera` pitch 30° / yaw 45°、`PX_PER_UNIT = 73.2` 对应；`worldUnitsPerLogicalPx = 0.022097`（= √2/64）。
- **高度步长**：每级在屏幕上抬升 16 逻辑 px = 32 图集 px = **0.4082 世界单位**（`heightStepWorld`）；高度级 **0–5**，LV5 抬升 80 逻辑 px = **2.041 世界单位**。
- `heightLevels`（JSON）：`LV0..LV5` → `liftLogicalPx 0/16/32/48/64/80`，`liftPx 0/32/64/96/128/160`，`elevationWorld 0/0.4082/0.8164/1.2246/1.6328/2.041`；高度明度 `HEIGHT_TINT`：`1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26`。
- 精灵最大高度：LV5 柱体顶面最高到锚点上方 `32+80 = 112` 逻辑 px → 单元格 144 高可容纳（顶部留 32 逻辑 px 余量）。
- **v5 图集尺寸**：16 列 × 26 行 × (128×288) = **2048×7488**；`spriteCount: 406`、`emptyCells: 10`（row 25 的 col 6..15 透明）。

## 精灵清单（406 = 16 列 × 26 行 = 416 格，末 10 格透明）

style 0 = v3/v4 既有名字（像素与 v4 逐像素相同，**不加后缀**）；style 1/2 = 新样式（名字带 `st1` / `st2`）；合并积水用独立命名 `_m<mask>`。

| # | 族 | 命名 | 个数 | 风格数 |
|---|---|---|---|---|
| 1 | void | `void` | 1 | 1 |
| 2 | 平地 flat（5 材质 × 3 风格 × 4 fringe） | style0：`<mat>_f0..f3`；style1：`<mat>_st1_f0..f3`；style2：`<mat>_st2_f0..f3`（mat = grass/dirt/rock/sand/snow） | 60 | 3 |
| 3 | 柱体 column（5 材质 × 5 级 × 2 风格） | style0：`<mat>_h1..h5`；style1：`<mat>_st1_h1..h5` | 50 | 2 |
| 4 | 坡 slope | `slope_<MAT>_<dir>_b<L>`（GRASS/ROCK/SNOW × N/E/S/W × L0..4），`style 0` | 60 | 1 |
| 5 | 水面 water（3 风格 × 4 帧） | style0：`water_0..3`；style1：`water_st1_f0..f3`；style2：`water_st2_f0..f3` | 12 | 3 |
| 6 | 道路 road（16 掩码 × 2 风格） | style0：`road_0..15`；style1：`road_st1_0..15` | 32 | 2 |
| 7 | 覆雪平地 | style0：`snowcover_<mat>_f0..f3`；style1：`snowcover_<mat>_st1_f0..f3`（mat = grass/dirt/rock） | 24 | 2 |
| 8 | 覆雪柱体 | style0：`snowcover_<mat>_h1..h5`；style1：`snowcover_<mat>_st1_h1..h5` | 30 | 2 |
| 9 | 潮湿 s1（3 材质 × 4 fringe × 2 风格） | style0：`pond_<MAT>_s1_f0..f3`；style1：`pond_<MAT>_st1_s1_f0..f3`（MAT = GRASS/DIRT/SAND） | 24 | 2 |
| 10 | 合并浅积水 s2（3 材质 × 16 掩码） | `pond_<MAT>_s2_m0..m15` | 48 | —（掩码即变体） |
| 11 | 合并积水 s3（3 材质 × 16 掩码） | `pond_<MAT>_s3_m0..m15` | 48 | —（掩码即变体） |
| 12 | 物件（不变） | 11 普通 + 6 覆雪 = `pine_s/m/l`、`oak_a/b/s`、`bush_a/b`、`boulder_a/b`、`pebbles` + `pine_snow_s/m/l`、`bush_snow_a`、`boulder_snow_a/b` | 17 | 1 |
| | **合计** | | **406** | |

- v4 的 `pond_<MAT>_s2_f0..f3` / `pond_<MAT>_s3_f0..f3`（24 个）**不再存在**，由 `pond_<MAT>_s2_m0..m15` / `pond_<MAT>_s3_m0..m15` 取代（`m0` 即孤立形态，无连接方向的岸线）。
- 按 style 计：style0 **278** / style1 **104** / style2 **24**（style2 = 平地 5×4 + 水 4）。
- 材质表 `materials[].sprites` 新结构：STRATA 5 材质为 `{flat:{s0:[4],s1:[4],s2:[4]}, h:{s0:[5],s1:[5]}, snowcover:{flat:{s0:[4],s1:[4]}, h:{s0:[5],s1:[5]}}, pond:{s1:{s0:[4],s1:[4]}, s2:{m0..m15}, s3:{m0..m15}}, slopes:{...原样...}}`；WATER 为 `{flat:{s0:[water_0..3],s1:[...],s2:[...]}}`；ROAD 为 `{flat:{s0:[road_0..15],s1:[road_st1_0..15]}}`；VOID 为 `{any:"void"}`。
- `notes` / `model` / `cellRule` / `pondLook` 已改写为 v5 规则（旧的 206 / 8 列 / 1024 宽数字已清理），顶层 `styles` 块给出每族风格数与中文名（`flat` 按材质分列、`column`、`slope`、`water`、`road`、`snowcoverFlat`、`snowcoverColumn`、`pondDamp`、`pondMerged`、`object`）。

### 图集布局（行 → 精灵）

| 行 | 内容（col 0 → col 15） |
| --- | --- |
| 0 | `void`, `grass_f0..f3`, `dirt_f0..f3`, `rock_f0..f3`, `sand_f0..f2` |
| 1 | `sand_f3`, `snow_f0..f3`, `grass_st1_f0..f3`, `dirt_st1_f0..f3`, `rock_st1_f0..f2` |
| 2 | `rock_st1_f3`, `sand_st1_f0..f3`, `snow_st1_f0..f3`, `grass_st2_f0..f3`, `dirt_st2_f0..f2` |
| 3 | `dirt_st2_f3`, `rock_st2_f0..f3`, `sand_st2_f0..f3`, `snow_st2_f0..f3`, `grass_h1..h3` |
| 4 | `grass_h4`, `grass_h5`, `dirt_h1..h5`, `rock_h1..h5`, `sand_h1..h4` |
| 5 | `sand_h5`, `snow_h1..h5`, `grass_st1_h1..h5`, `dirt_st1_h1..h5` |
| 6 | `rock_st1_h1..h5`, `sand_st1_h1..h5`, `snow_st1_h1..h5`, `slope_GRASS_N_b0` |
| 7 | `slope_GRASS_N_b1..b4`, `slope_GRASS_E_b0..b4`, `slope_GRASS_S_b0..b4`, `slope_GRASS_W_b0..b1` |
| 8 | `slope_GRASS_W_b2..b4`, `slope_ROCK_N_b0..b4`, `slope_ROCK_E_b0..b4`, `slope_ROCK_S_b0..b2` |
| 9 | `slope_ROCK_S_b3`, `slope_ROCK_S_b4`, `slope_ROCK_W_b0..b4`, `slope_SNOW_N_b0..b4`, `slope_SNOW_E_b0..b3` |
| 10 | `slope_SNOW_E_b4`, `slope_SNOW_S_b0..b4`, `slope_SNOW_W_b0..b4`, `water_0..3`, `water_st1_f0` |
| 11 | `water_st1_f1..f3`, `water_st2_f0..f3`, `road_0..road_8` |
| 12 | `road_9..road_15`, `road_st1_0..road_st1_8` |
| 13 | `road_st1_9..road_st1_15`, `snowcover_grass_f0..f3`, `snowcover_dirt_f0..f3`, `snowcover_rock_f0` |
| 14 | `snowcover_rock_f1..f3`, `snowcover_grass_st1_f0..f3`, `snowcover_dirt_st1_f0..f3`, `snowcover_rock_st1_f0..f3`, `snowcover_grass_h1` |
| 15 | `snowcover_grass_h2..h5`, `snowcover_dirt_h1..h5`, `snowcover_rock_h1..h5`, `snowcover_grass_st1_h1..h2` |
| 16 | `snowcover_grass_st1_h3..h5`, `snowcover_dirt_st1_h1..h5`, `snowcover_rock_st1_h1..h5`, `pond_grass_s1_f0..f2` |
| 17 | `pond_grass_s1_f3`, `pond_dirt_s1_f0..f3`, `pond_sand_s1_f0..f3`, `pond_grass_st1_s1_f0..f3`, `pond_dirt_st1_s1_f0..f2` |
| 18 | `pond_dirt_st1_s1_f3`, `pond_sand_st1_s1_f0..f3`, `pond_grass_s2_m0..m10` |
| 19 | `pond_grass_s2_m11..m15`, `pond_dirt_s2_m0..m10` |
| 20 | `pond_dirt_s2_m11..m15`, `pond_sand_s2_m0..m10` |
| 21 | `pond_sand_s2_m11..m15`, `pond_grass_s3_m0..m10` |
| 22 | `pond_grass_s3_m11..m15`, `pond_dirt_s3_m0..m10` |
| 23 | `pond_dirt_s3_m11..m15`, `pond_sand_s3_m0..m10` |
| 24 | `pond_sand_s3_m11..m15`, `pine_s`, `pine_m`, `pine_l`, `oak_a`, `oak_b`, `oak_s`, `bush_a`, `bush_b`, `boulder_a`, `boulder_b`, `pebbles` |
| 25 | `pine_snow_s`, `pine_snow_m`, `pine_snow_l`, `bush_snow_a`, `boulder_snow_a`, `boulder_snow_b`（col 6..15 空，透明） |

## 风格（style）系统

每个精灵条目带 `style`（0..n-1）与 `styleName`（中文名，与 JSON `styles` 块一致）。**style 0 与 v4 同名精灵逐像素相同**（`verify/ref_v4/` 对照 182 个，0 差异）；所有新 style 精灵的 alpha 通道与对应 style 0 精灵完全相同（224 对，0 差异）——风格只改纹理，不改轮廓、锚点、footprint、elevation。新纹理都是 64×64 周期俯视纹理（`warp()` 采样，fringe 溢出续采样），平铺无缝。

| 族 | style 0 | style 1 | style 2 |
| --- | --- | --- | --- |
| 平地 GRASS | 茂密草地（v4） | 三叶草花簇（浅色三叶草小簇 + 零星白花点） | 高草丛斑（深绿高草斑块 + 亮草叶笔触） |
| 平地 DIRT | 深色湿泥（v4） | 龟裂干泥（多边形裂纹 + 浅色裂边） | 碎石泥（零星浅色碎石粒） |
| 平地 ROCK | 整石纹（v4） | 裂隙岩（深色裂隙 + 错台亮边） | 碎石拼合（碎块多边形、块间暗缝） |
| 平地 SAND | 风纹沙（v4） | 平沙（近均匀细沙 + 弱颗粒） | 卵石沙（浅底 + 零星小卵石） |
| 平地 SNOW | 平雪（v4） | 吹雪纹（斜向风蚀条纹） | 雪丘（低频圆缓起伏 + 亮脊线） |
| 柱体（5 材质 × h1..h5） | 常规台地（v4） | 断裂台地（顶面用该材质风格 1 纹理；峭壁层理错位 + 斜向裂隙线，LIP 不变） | — |
| 坡 | 标准坡面（v4 不变） | — | — |
| 水面 | 平静细波（v4 `water_0..3`） | 大波纹（波长更大、亮带更宽） | 浮萍浪花（漂移绿色浮萍斑 + 白色浪花） |
| 道路 | 新沥青（v4 `road_0..15`） | 旧裂纹（更旧路面 + 裂纹 + 磨损补丁 + 白色虚线标线） | — |
| 覆雪平地 | 薄雪斑（v4，约 3/4 雪面） | 厚雪连片（雪面占比更大，连片为主） | — |
| 覆雪柱体 | 薄雪顶（v4） | 厚雪顶（顶面雪盖更大、雪檐更厚） | — |
| 潮湿 s1 | 浸润湿痕（v4） | 深色湿斑（湿痕更深、湿泥斑更多更大、水光点略多） | — |
| 合并积水 s2/s3 | 按 4 邻连接掩码合并水洼（`m0`..`m15`，m0 = 孤立形态） | — | — |
| 物件 | 标准（v4 不变，未加变体） | — | — |

- 命名规则：style 0 不加后缀；style 1 在族名后加 `st1`（平地/柱体 `<mat>_st1_f<k>` / `<mat>_st1_h<L>`；覆雪 `snowcover_<MAT>_st1_f<k>` / `snowcover_<MAT>_st1_h<L>`；潮湿 `pond_<MAT>_st1_s1_f<k>`；水 `water_st1_f<k>`；路 `road_st1_<mask>`）；style 2 用 `st2`（`<mat>_st2_f<k>`、`water_st2_f<k>`）。
- **fringe 正交**：平地 5 材质 × 3 风格 × 4 fringe（f0..f3）= 60；`fringeMask` 规则与 v4 完全相同（按本格 `mat/lvl` 与 N、W 邻比较），每个风格都复用同一套 fringe 几何（边缘像素/菱形轮廓不变，只换纹理）。
- 顶层 `styles` 块是风格名的权威来源，演示页 `STYLE_INFO = ATLAS_META.styles` 即读它。

## 合并积水（水位状态 s2 浅积水 / s3 积水）

v4 的积水三态（s1 潮湿 / s2 浅积水 / s3 积水）与合法性/互斥规则全部保留；v5 中 **s2/s3 不再是 4 个 fringe 变体，而是 16 个 4 邻连接掩码变体**：

- **命名**：`pond_<MAT>_s<2|3>_m<mask>`，`MAT ∈ GRASS/DIRT/SAND`，`mask = 0..15`，`bit0=N(1) bit1=E(2) bit2=S(4) bit3=W(8)`；JSON 条目含 `kind:"pond", pondState:2|3, stateName:"shallow"|"flooded", connectMask, connects:[...], outline:"f0", fringeMask:0, style:0, styleName:"按 4 邻连接掩码合并水洼（m0=孤立形态）"`。`materials[].sprites.pond = {s1:{s0:[4],s1:[4]}, s2:{m0..m15}, s3:{m0..m15}}`；`cover.pond.merge` 给出 `naming / maskBits / connectProbability:0.68 / vocabulary / rule / seam`。
- **随机连通规则（对称）**：对 `pond ≥ 2` 的格，四个方向各自判断：邻格在界内、邻格 `pond ≥ 2`（**s2 与 s3 相邻亦可连通**；s1 不连水）、且 `edgeRand(c1,r1,c2,r2) < 0.68` → 置位，否则不置位。`edgeRand` 来自**共享边缘哈希**（水平相邻对 `kind=0, a=min(c1,c2), b=r`；垂直相邻对 `kind=1, a=c1, b=min(r1,r2)`；`(u32(a*8+kind, b, 0x3c6ef372) >>> 8) / 16777216`），两格各自计算得到同一值 → **A 的 E 位 == 东邻的 W 位、A 的 S 位 == 南邻的 N 位**，任何一格看到的结果都对称。于是同样是积水的相邻格，约 68% 的共享边连通（连成一片大水坑），32% 随机断开（各自保持独立水坑，用不含该 bit 的掩码精灵）。
- **能表达的形状**：孤立水坑（`m0`）；2 格横向/纵向相连（`m2`+`m8` / `m1`+`m4`）；L 形（`m3` / `m6` / `m12` / `m9`）；T 形与十字成片（`m7`、`m11`、`m13`、`m14`、`m15` …）；随机断开（邻格 `pond ≥ 2` 但 bit = 0）。
- **精灵几何**（逻辑单元坐标 `un=_U/64, vn=_V/64`；顶点 N(0,0) E(1,0) S(1,1) W(0,1)；N 邻格的 S 边与本格 N 边共享同一 `un`，E/W 邻格共享同一 `vn`）：

| 方向 | bit | t（沿边） | w（离边距离） |
|---|---|---|---|
| N | 1 | un − 0.5 | vn |
| E | 2 | vn − 0.5 | 1 − un |
| S | 4 | un − 0.5 | 1 − vn |
| W | 8 | vn − 0.5 | un |

  常量：`CW = 0.17`、`VC = 0.36`、`SEAM_W = 0.045`、`SEAM_BLEND = 0.16`。连接胶囊带 `conn_d: t² + max(0, w − VC)² ≤ CW²`（每条置位的 bit 一条，宽 2·CW 沿边、伸入 0.36+0.17）。水体 `P`：
  - **s3 积水**：`P3 = 菱形 ∩ ((1 − (|a|+|b|)) > rth)`（`a=FXC/32, b=FYC/16`，`rth = 0.030 + 0.080·fbm + 噪声抖动`，贴近 v4 的铺满水面，留 1–4 逻辑 px 岸沿；种子随 mat/state/mask 变 → 各掩码岸沿略不同）；`P = ((P3 & ~shore) | ∪conn_d) ∩ 菱形`。
  - **s2 浅积水**：`B` = 中央角向摆动椭圆并集（1–2 个 blob，按 `target·菱形面积` 缩放：`m0` 目标 64%–69%，`mask≠0` 目标 50%–58%）；`P = ((B & ~shore) | ∪conn_d) ∩ 菱形`。
  - **岸带 `shore`**（只对未连通方向）：`w < 0.085 + 0.045·(rp − 0.5)`（`rp` 为 0..1 平滑噪声）→ 该方向最外沿保留约 2–4 逻辑 px 的圆滑岸线/湿泥岸沿（未连通边不出现水，也不切断中央水体）。
  - 渲染沿用 v4 `make_pond` 规则：底色 = 该材质 `td` 平铺；s2 三圈湿边压暗（×0.54/0.70/0.85 抖动）+ 薄水层 alpha 0.34→0.70 + 背缘天空反光带 + 高光点 + 前缘压暗；s3 岸沿压暗（×0.50/0.54/0.58）+ 贴水微亮 + 水体 alpha 0.80→0.97 + 反光/高光/前缘；水色 `POND_SHAL→MID→DEEP` 深度渐变经 `_pond_murk` 与材质色混合（DIRT s3 ×1.07）。
  - **接缝 `SEAM(t)`（两侧逐像素相同，只依赖沿边坐标 t）**：`s = t/CW ∈ [−1,1]`；`base = mix(#4f97b2, #2f7492, 0.55)`；`rip = 0.5 + 0.5·sin(2π(1.5·s + 0.15))`；`col = base·(0.94 + 0.10·rip)`；若 `|s + 0.15| < 0.10` 则 `col = 0.45·col + 0.55·#eaf7fc`；四舍五入取整。**连通方向**：`w ≤ SEAM_W` 的像素直接取 `SEAM(t)`（RGB、alpha=255，覆盖水底/高光/反光）；`SEAM_W < w ≤ SEAM_BLEND` 由 `SEAM(t)` 线性渐变回原水色。因为两侧精灵在同一条共享边上会算出同一个 `t`（N/S 用 `un−0.5`，E/W 用 `vn−0.5`），所以**连通处水色/水位逐像素一致**（gen 自测 3072 个接缝像素偏差 ≤ 2、alpha=255；离线断言 `pond_mask_seam_color_equals_SEAMt` 同样 PASS，`pond_mask_cross_sprite_N_S_seam_consistent` 336 条带与 m15 参照逐像素相等）。
  - **alpha 轮廓**：s2/s3 掩码精灵一律 = 纯菱形（`<mat>_f0` 的 alpha，无 fringe 溢出）。这是规格允许的裁决（见「规格冲突裁决」）。
- **演示页规则**：`pondConnectAt(c1,r1,c2,r2)`（两格在界内、都 `pond ≥ 2`、`edgeRand < POND_CONNECT_P`）；`pondMaskAt(c,r)`（`pond < 2` → 0，否则按 N=1,E=2,S=4,W=8 组装），结果缓存在 `MAP.pmask: Uint8Array(49152)`；`POND_CONNECT_P` 读 `ATLAS_META.merge.connectProbability`（0.68）。`cellForTile`：`pond ≥ 2` → `pond_<mat>_s<st>_m<pondMaskAt>`（`MAP.pmask[i]` 同步写入）。
- **演示地图实测**：`pond ≥ 2` 的格共 **1,170**（s2 820 + s3 350）：连通（掩码 ≠ 0）**1,009** 格 = **86.2%**（s2 **690/820 = 84%**、s3 **319/350 = 91%**），孤立（`m0`）**161** 格；相邻积水格对 1,543 条，其中连通 1,054 条 = **68.3%**（≈ `POND_CONNECT_P = 0.68`）。掩码分布：

| mask | m0 | m1 | m2 | m3 | m4 | m5 | m6 | m7 | m8 | m9 | m10 | m11 | m12 | m13 | m14 | m15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 格数 | 161 | 84 | 71 | 56 | 89 | 67 | 64 | 69 | 76 | 63 | 49 | 65 | 50 | 71 | 65 | 70 |

（位统计：N 位总数 == S 位总数、E 位总数 == W 位总数，见回归。）

## 邻接感知样式选择 `styleAt(c,r)`

```js
const POND_CONNECT_P = 0.68;                     // 读 ATLAS_META.merge.connectProbability
function u32(a,b,c){ let h=((a>>>0)^Math.imul(b|0,0x9e3779b1)^Math.imul(c|0,0x85ebca6b))>>>0;
  h=Math.imul(h^(h>>>15),0x2c1b3c6d)>>>0; h=Math.imul(h^(h>>>12),0x297a2d39)>>>0; return (h^(h>>>15))>>>0; }
function edgeRand(c1,r1,c2,r2){ let kind,a,b;
  if(r1===r2){ kind=0; a=Math.min(c1,c2); b=r1; } else { kind=1; a=c1; b=Math.min(r1,r2); }
  return (u32(a*8+kind, b, 0x3c6ef372)>>>8)/16777216; }
// 样式族 famCode：FLAT=1 COLUMN=2 WATER=3 ROAD=4 SNOWF=5 SNOWC=6 POND1=7（VOID/坡/合并水格 = 单一样式族）
// n：FLAT 3, COLUMN 2, WATER 3, ROAD 2, SNOWF 2, SNOWC 2, POND1 2；salt = famCode*1000003 + matId*7919
function voronoiStyle(c,r,salt,n){
  const SX=9, SY=7, gi=Math.floor(c/SX), gj=Math.floor(r/SY); let d1=1e18,d2=1e18,k1=0,k2=0;
  for(let dj=-1;dj<=1;dj++)for(let di=-1;di<=1;di++){ const I=gi+di,J=gj+dj;
    const h1=u32(I,J,salt^0x51ed270b)/4294967296, h2=u32(I,J,salt^0x2f6bb1d3)/4294967296;
    const sx=(I+0.5)*SX+(h1-0.5)*0.8*SX, sy=(J+0.5)*SY+(h2-0.5)*0.8*SY;
    const dx=(c+0.5)-sx, dy=(r+0.5)-sy, d=dx*dx+dy*dy, key=(I+1024)*4096+(J+1024);
    if(d<d1){d2=d1;k2=k1;d1=d;k1=key;} else if(d<d2){d2=d;k2=key;} }
  let region=k1; if(d2-d1<4.0){ const lo=Math.min(k1,k2), hi=Math.max(k1,k2);
    if(u32(lo,hi,((c*73856093)^(r*19349663)^salt)|0)&1) region=k2; }   // 片区边界带：共享边缘哈希抖动
  return u32(region,(salt^0x7a4c1f05)|0,17)%n;
}
function styleAt(c,r){ if(!inBounds(c,r)) return 0; const f=styleFamAt(c,r); if(!f.fam) return 0;
  return voronoiStyle(c,r,(f.fam*1000003+f.mat*7919)|0,f.n); }
```

- **低频 Voronoi 片区**（9×7 抖动格点，jitter ±0.4·S）+ **边界带共享边缘哈希** → 同族相邻格大概率同风格形成自然片区，风格边界处可换风格；**不同族/不同材质各自独立分区**（salt 含 famCode + matId；WATER 用 matId=2、ROAD 用 matId=4）。
- **style 族（`styleFamAt`，与 `cellForTile` 优先级一致）**：WATER → `WATER(3)`；ROAD → `ROAD(4)`；VOID → 单一样式；坡 → 单一样式；`L == 0`：`pond == 1` → `POND1(7)`，`pond ≥ 2` → 合并水格（掩码精灵，style 0），`cover == 1` → `SNOWF(5)`，否则 → `FLAT(1)`；`L > 0`：`cover == 1` → `SNOWC(6)`，否则 → `COLUMN(2)`。
- **确定性且只依赖位置**：`styleAt(c,r)` 是 `(c,r)` 的纯函数（不看邻居、不随编辑变化）；`edgeRand` 对交换两端对称（`edgeRand(A,B) === edgeRand(B,A)`）。全图同族 4 邻对同风格占比实测 ≥ 80%。
- `styleNameAt(c,r)` 按族返回 JSON `styles` 块中的中文名（TARGET 读数用）；`waterSpriteName(style, frame)`：style0 → `water_<frame>`，style1/2 → `water_st<k>_f<frame>`。`stepWater` 每帧对每个水格按 `waterSpriteName(styleAt(c,r), waterFrame)` 更新 cell（3 套水风格各自动画循环，帧号 `MAP.variant[i] % 4` 起步）。道路 `roadMaskAt` 16 掩码按 `styleAt` 选 `road_<mask>` / `road_st1_<mask>`。
- 全图风格分布实测（`styleFamAt`×`styleAt` 逐格统计）：

| 族 | style 0 | style 1 | style 2 | 合计 |
|---|---|---|---|---|
| 平地 FLAT（多风格平地格） | **6,297** | **7,195** | **7,657** | 21,149 |
| — GRASS | 5,308 | 6,121 | 6,809 | 18,238 |
| — SAND | 463 | 416 | 405 | 1,284 |
| — ROCK | 342 | 249 | 379 | 970 |
| — DIRT | 184 | 409 | 64 | 657 |
| 柱体 COLUMN | 6,932 | 7,973 | — | 14,905 |
| 水面 WATER（3 风格） | 1,871 | 1,652 | 2,056 | 5,579 |
| 道路 ROAD | 468 | 510 | — | 978 |
| 覆雪柱体 SNOWC | 956 | 1,136 | — | 2,092 |
| 潮湿 s1 POND1 | 827 | 697 | — | 1,524 |
| 覆雪平地 SNOWF | 0 | 0 | — | 0（生成只用 LV≥1 覆雪，备用精灵） |

## 演示页 `tactical_grid_sprites.html`（v5）

- 单文件：图集 base64 内嵌；three.js 走原版同一 importmap。`<title>` = `TACTICAL GRID // TERRAIN v5`，底栏 `BUILD 1.0.0`；侧栏 `ATLAS 16×26 · 406 SPR`、`SPRITE CELL 128 × 288`、`HEIGHT STEP 0.41 u · LV 0–5`。仍为 2 次 draw call（地形 1 + 物件 1，悬停框显示时 +1）、117,532 三角形。
- 侧栏新增 **`STYLES` 行**（紧跟 `COVER` 行，`#ro-styles`，由 `styleStats()` 实时统计、`refreshTilesAround` 后更新）：`平地 s0/s1/s2 6297 / 7195 / 7657 · 连通 s2 690/820 (84%) · s3 319/350 (91%)`（三项各自 `nowrap`）。其余 `MAP DATA` 行保持原样。
- **TARGET 读数**（`updateTargetReadout`）在 v4 基础上追加：非坡格有样式名时追加 ` · <styleName>`（平地/柱体/覆雪/潮湿/水/路；如 `LV 0 · 0.00 u · 三叶草花簇`、`LV 0 · 0.00 u · 潮湿 · 深色湿斑`、`LV 3 · 1.22 u · 覆雪 · 薄雪顶`）；`pond ≥ 2` 的格追加连接态：` · 连通N,E`（按 N/E/S/W 顺序列出 `pondMaskAt` 置位的方向）或 ` · 孤立`（掩码 0，如 `LV 0 · 0.00 u · 浅积水 · 连通N,E`）；坡格读数不变（`LV L→L+1 · 坡↑N`，不追加风格/连通）。
- `cellForTile(c,r)` v5 顺序：`VOID → WATER(风格帧) → ROAD(风格+掩码) → 坡 → L==0: pond≥2 → pond_<mat>_s<st>_m<mask>；pond==1 → pond_<mat>_[st<k>_]s1_f<f>；cover==1 → snowcover_<mat>_[st<k>_]f<f>；否则 <mat>_[st<k>_]f<f> → L>0: cover==1 → snowcover_<mat>_[st<k>_]h<L>；否则 <mat>_[st<k>_]h<L>`。
- `setTile(col,row,material,level,variant,slopeDir)` / `setSlope` / `setCover` / `setPond`：v4 语义（合法性与互斥、越界返回 false、自动清 0）完全不变，合法性判定仍由 `coverValidAt(col,row)`（有坡或 `L==0`、`material` 不在 GRASS/ROCK/DIRT 时不可覆雪）与 `pondValidAt(col,row)`（`L==0`、无坡、`material ∈ GRASS/DIRT/SAND`、无覆雪）给出；成功后 `refreshTilesAround(col,row)` 刷新 **本格 + 4 邻**的 `cellArray`（fringe、道路掩码、坡校验、覆雪/积水合法性、**积水连通掩码（邻居新增/撤销 pond 会改变本格 `m<mask>`）**）、物件锚点、小地图像素、`SLOPE/COVER/STYLES` 统计行与 `MAP.pmask`。
- `MAP` 新增 `pmask: Uint8Array(49152)`（`MAP.cover`、`MAP.pond` 同 v4；`mat/lvl/slope/fringe/variant` 同 v3）。
- 控制台：`window.__TACTICAL` 在 v4 全部导出键基础上新增 `styleAt, styleNameAt, styleFamAt, voronoiStyle, u32, edgeRand, pondConnectAt, pondMaskAt, pmask, POND_CONNECT_P, POND_DIR_BITS, POND_DIR_NAMES, waterSpriteName, styleStats, STYLE_INFO, SF`。
- 程序化 256×192 地图（固定种子）与 v4 **完全相同**（高度/材质/道路/坡/物件/覆雪 2,092/积水 1,524+820+350/110 件覆雪物件），v5 只改“出哪个精灵”。示例场景预览 `sample_scene()` 与标注图也用 Python 镜像的 `styleAt`/`pondMaskAt` 规则出图。

## 当前演示地图统计（固定种子与参数，v5；基础数据与 v4 相同，无回归）

**基础地形**

| 项 | 数值 |
| --- | --- |
| 地块 | 256×192 = 49,152 |
| 材质 | 草地 **30,285** · 水 **5,579** · 岩石 **6,041** · 雪 **2,527** · 沙 **1,888** · 泥 **1,854** · 道路 **978** |
| 高度 LV0..LV5 | **30,967** (63.0%) · **7,323** (14.9%) · **4,781** (9.7%) · **3,404** (6.9%) · **1,976** (4.0%) · **701** (1.4%) |
| 坡 | **1,755** 格（L0 **567** · L1 **548** · L2 **341** · L3 **232** · L4 **67**；草 1,056 · 岩 640 · 雪 59） |
| 物件 | **9,614** 个（明细见下） |
| 雪 | LV5 701 格全雪；LV4 1,976 格中 1,826 格雪（92%）+ 150 格岩石出露 |
| 道路 | 978 格，单一连通网络（A* 主干 + 航点十字） |
| 图集 | 2048×7488，**406** 精灵（地形 389 + 物件 17），16 列 × 26 行，末 10 格空 |

**覆雪（`MAP.cover == 1`）：2,092 格**（4.3%）：GRASS 681 · ROCK 1,379 · DIRT 32；LV1 332 · LV2 523 · LV3 1,104 · LV4 133；`cover>0 && pond>0` = 0。覆雪精灵 v5 按 `styleAt` 拆成 2 套（`snowcover_<MAT>_h<L>` / `snowcover_<MAT>_st1_h<L>`，覆雪柱体 956 / 1,136）。

**积水（`MAP.pond`）：s1 潮湿 1,524 格 · s2 浅积水 820 格 · s3 积水 350 格（合计 2,694 格，5.5%）**

| 状态 | 合计 | GRASS | DIRT | SAND |
| --- | --- | --- | --- | --- |
| s1 潮湿 | **1,524** | 839 | 421 | 264 |
| s2 浅积水 | **820** | 360 | 224 | 236 |
| s3 积水 | **350** | 225 | 125 | 0 |
| 合计 | 2,694 | 1,424 | 770 | 500 |

- 全部 2,694 格均为 `LV0`、`slope == 0`、非覆雪的 GRASS/DIRT/SAND。s1 不走合并：2 套风格 × 4 fringe = 24 个 `pond_<MAT>_s1_f0..f3` / `pond_<MAT>_st1_s1_f0..f3`（全图 s1 用到两套风格 827 / 697 格）。s2/s3 全部走掩码精灵（用到全部 96 个 `pond_*_s2/s3_m0..m15`，掩码分布见上）。
- 程序化生成目标区间：s1 1,200–2,000（实测 1,524）· s2 500–900（实测 820）· s3 200–450（实测 350），全部落在目标内。

**物件（9,614；仅 110 件换成覆雪变体）**

| 类 | 合计 | 普通 | 覆雪变体 |
| --- | --- | --- | --- |
| 松 | 4,532 | `pine_s` 1,405 · `pine_m` 1,916 · `pine_l` 1,184 | `pine_snow_s` 13 · `pine_snow_m` 13 · `pine_snow_l` 1 |
| 阔叶 | 3,255 | `oak_a` 1,354 · `oak_b` 1,187 · `oak_s` 714 | — |
| 灌木 | 1,221 | `bush_a` 688 · `bush_b` 526 | `bush_snow_a` 7 |
| 巨石 | 339 | `boulder_a` 131 · `boulder_b` 132 | `boulder_snow_a` 37 · `boulder_snow_b` 39 |
| 碎石 | 267 | `pebbles` 267 | — |

## 截图（`shots/`，v5 全部重拍 10 张 + 原版对照）

| 文件 | 视角 / 内容 |
| --- | --- |
| `shots/demo_center.png` | 默认视角（tile 128,96）：草地风格片区（三叶草花簇/高草丛斑）+ 湖岸沙滩风格 + 切沟道路 |
| `shots/demo_junction.png` | 道路十字路口（tile 140,26）：A* 路网切沟 + 阶梯台地（常规/断裂台地并现）与草坡 |
| `shots/demo_highland.png` | 极高地形（tile 220,112）：LV5 雪峰 + 覆雪台地与覆雪岩石柱 + 雪坡/岩坡/草坡群 |
| `shots/demo_coast.png` | 大湖岸线（tile 135,113）：湖水（3 套水风格片区）→ 沙地积水/浅积水 → 草地潮湿 → 干草地的过渡 |
| `shots/demo_forest.png` | 低地混交林（tile 172,76）：松/阔叶/灌木 + 蜿蜒切沟道路 + 覆雪物件 |
| `shots/demo_hover.png` | 悬停雪坡 `slope_SNOW_N_b4`：倾斜高亮框 + TARGET `LV 4→5 · 坡↑N` |
| `shots/demo_slope.png` | 悬停岩坡 `slope_ROCK_N_b3`：读数 `LV 3→4 · 坡↑N` |
| `shots/demo_snowcover.png` | 雪线覆雪（相机 tile 202,20，悬停 (197,21) = 覆雪 ROCK LV3）：覆雪台地/覆雪岩石柱（薄雪顶/厚雪顶两套风格）+ TARGET 读数带 ` · 覆雪 · <风格名>`、COVER 行 `覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350` |
| `shots/demo_pond.png` | 积水三态（相机 tile 240,136，悬停积水草地）：草地潮湿(s1) → 浅积水(s2) → 积水(s3) 的过渡与合并水洼，TARGET 读数带 ` · 积水 · 连通…/孤立` |
| `shots/demo_styles.png` | **v5 新增**：多风格平地（自动选景 tile 148,44，窗口 133/187 格为纯平地，草地/沙地/泥土 各 3 风格齐全，风格边界穿过画面中心）；TARGET `LV 0 · 0.00 u · <风格名>`、STYLES 行 |
| `shots/demo_pondmerge.png` | **v5 新增**：积水随机合并（自动选景 tile 116,64，窗口内 56 格连通 + 6 格孤立水坑（s2 2 / s3 4））；可见成片连通水洼与孤立水坑对照；悬停格为多向连通格，TARGET 读数 ` · 连通…`；STYLES 行 `连通 s2 690/820 (84%) · s3 319/350 (91%)` |
| `shots/original.png` | 原版 HTML 首屏（对照，未变） |

## v4 → v5 变更

- **图集**：206 → **406 精灵**；8 列 26 行（宽 1024）→ **16 列 × 26 行（2048×7488）**，末 10 格透明；v4 的 182 个同名精灵像素不变（style 0 冻结），v4 的 24 个 `pond_*_s2/s3_f0..f3` 被 96 个 `pond_*_s2/s3_m0..m15` 取代；新增 `grass_st1_f0..f3`/`grass_st2_f0..f3`（及 dirt/rock/sand/snow）、`grass_st1_h1..h5`（及 dirt/rock/sand/snow）、`water_st1_f0..f3`、`water_st2_f0..f3`、`road_st1_0..15`、`snowcover_<MAT>_st1_f0..f3`、`snowcover_<MAT>_st1_h1..h5`、`pond_<MAT>_st1_s1_f0..f3`。
- **JSON `5.0.0`**：每个 sprite 加 `style`/`styleName`；顶层 `styles` 块（counts + 每族中文名）；`materials[].sprites` 改为 `{s0,s1,s2}` 嵌套（并新增 `pond.s2/s3 = {m0..m15}`）；`cover.pond.merge` 新块；`cellRule/pondLook/model/notes` 更新为 v5。
- **演示页**（`TERRAIN v5` / `BUILD 1.0.0`）：`styleAt/styleFamAt/styleNameAt/voronoiStyle/edgeRand/pondConnectAt/pondMaskAt/waterSpriteName/styleStats`、`MAP.pmask`、`cellForTile` 全面改写、`stepWater` 按风格取帧、`refreshTilesAround` 刷新本格 + 4 邻并更新 `STYLES` 行、TARGET 读数追加风格名/连通态、`STYLES` 统计行、图例 11 项（v4 的 #S/#P1/#P2/#P3 缩略图取 style 0 精灵）。
- **生成器**：新增 10 个 64×64 周期俯视纹理（`*_td1` / `*_td2`）、`mat_td(mat, style)`、`make_flat(mat, fmask, td)`、新风格 `make_column(..., style)`、`make_water(seed_base, frames, style)`、`make_road(mask, seed, style)`、`make_snowcover_flat/column(..., style)`、`make_pond(mat, fmask, style)`（s1 两风格）、`make_pond_merged(mat, state, mask)`、`_seam_colors(t)`；Python 镜像 `u32/edge_rand/voronoi_style/pond_connect_at/pond_mask_at/style_at/cell_name`，`sample_scene()`/标注图按 v5 规则出图；导出标题更新。
- **规格冲突裁决**（已按最小合理方案决定并写明）：
  1. **积水掩码精灵固定 f0 轮廓**：`pond_<MAT>_s<2|3>_m<mask>` 的 alpha = 纯菱形（`<mat>_f0`），不再为 s2/s3 做 fringe 溢出（否则 3 材质 × 2 状态 × 16 掩码 × 4 fringe = 384 个，超出 300–420 总预算）。等价于规格允许的“掩码精灵固定用 f0 轮廓并把 fringe 溢出改为由邻格覆盖”：菱形轮廓彼此紧贴无缝、无黑缝/断角；覆雪/平地等其余族仍带 fringe 溢出。s1 潮湿仍保留 4 fringe × 2 风格。
  2. **风格数量取规格下限**：柱体每级 2 个（不做 3 个，省 25 格）；道路 2 套；水 3 套；覆雪平地/柱体各 2 套；潮湿 2 套；坡只 style 0；物件不加变体（控制预算，总计 406 精灵落在 300–420）。
  3. **s2/s3 掩码精灵不另设 style**：`style: 0`、`styleName: "按 4 邻连接掩码合并水洼（m0=孤立形态）"`（JSON `styles.pondMerged` 单元素数组）；合并水格不参与 Voronoi 风格分区（`styleFamAt` 返回 fam 0）。
  4. **未连通方向只保留岸带**：`mask` 中未置位的方向只在该方向最外沿保留宽 ≈ 0.085（±2.2% 噪声摆动）的岸带不进水，而不是把整条连接胶囊带挖掉——后者会把中央水洼/铺满水面切成碎片。连通方向的胶囊带（宽 2·CW、伸入 VC+CW）与 `SEAM(t)` 覆盖完全按契约实现（`SEAM(t)` 常数/公式未改动：CW 0.17 / VC 0.36 / SEAM_W 0.045 / SEAM_BLEND 0.16）。
  5. **默认连通概率 0.68**（`POND_CONNECT_P` 读 JSON `cover.pond.merge.connectProbability`）。
- **v5 开发中修复**：① 合并积水初版把未连通方向的整条胶囊带从水体中挖除 → `m0` 水面积只剩 12.7%（s2）/33.8%（s3）、每个未连通边出现一个胶囊形水洼；改为“只留最外沿岸带”后 `m0` 水体 ≈ 菱形 64%（s2：grass 0.640 / dirt 0.663 / sand 0.637）与 67.5%（s3），所有 16 个掩码的水体均为**单一连通块**（flood-fill 校验），连通方向水面延伸到边中点并与邻格对齐。② 生成器初版 style0 水面 crest 混合比反了、s1 种子漏了 state 项，导致 style0 像素与 v4 不一致 → 已修（style0 182/182 逐像素一致）。③ `shot_demo.py` 单张模式参数解包错误 → 已修。④ `demo_styles` / `demo_pondmerge` 自动选景器重写（优先纯平地窗口 + 主材质 3 风格齐全 + 风格边界过中心；积水窗口 = 连通成片为主 + 可见孤立水坑 + s2/s3 都有 + 悬停多向连通格）。

## 回归与验收（v5）

**最终结果：84/84 PASS（`verify/final_verify_v5.py` 退出码 0；含离线 26 项 + 干净副本复现 / HTML 内嵌与 README 事实一致性 / 桌面 1440×820 与手机 390×844 浏览器实测共 58 项）。** 详见 `verify/final_verify_v5.log` / `verify/final_verify_v5_results.json`。

- **回归中发现并修复的 v5 缺陷**：`pondValidAt` 沿用 v4 的精灵名探针 `pond_<mat>_s<v>_f0`，而 v5 的 s2/s3 是 `_m0..m15` 掩码精灵 → 所有 s2/s3 被判非法（`setPond(…,2/3)` 返回 false，全图 1,170 格误报）；图例 `#P2/#P3` 缩略图名同样残留 `_s2_f0`/`_s3_f0`。已改为 s1 查 `_s1_f0`、s2/s3 查 `_s<2|3>_m0`，图例改用 `pond_grass_s2_m0` / `pond_grass_s3_m0`，重建 HTML 并整套重跑回归（84/84）与重拍截图。

- **离线断言（`verify/offline_check_v5.py`，26 项全 PASS）**：图集 2048×7488 RGBA / 16×26 / 406 精灵 / 10 空 / version 5.0.0；精灵名单与 `v5rules.expected_names()` 逐名一致、布局无重叠；`styles` 块计数与每精灵 `style/styleName` 一致；`materials[].sprites` 新结构 + `covers`；`cover.pond.merge` 块（p=0.68）；**style0 像素冻结**（与 `verify/ref_v4/` 同名 182 个逐像素 RGBA 相同，v4 移除的 24 个旧 s2/s3 名字被正确取代）；**alpha 零回归**（224 对「新 style 精灵 vs 对应 style0」逐像素相同，含 96 个 mask 精灵 == `<mat>_f0`）；几何/锚点/footprint/elevation/物件字段；风格可辨性（平地三风格两两差异像素占比 0.44–0.67、平均通道差 16–29；柱体 h3 两风格 0.15–0.19；水 3 套 0.60–0.74；路 0/5/10/15 两套 0.37–0.76；覆雪平地 0.32–0.40 / 柱体 0.12–0.15；潮湿 0.31–0.72）；覆雪比 base 更亮/更白；积水像素特征（蓝色像素占比 s1 0.01–0.04 < s2 0.41–0.64 < s3 0.67–0.68，s3 比湖 WATER 亮且三材质色相互不相同，s1 比 base 暗）；合并精灵：**接缝 `SEAM(t)` 全覆盖**（三材质 × s2/s3 × 16 掩码的连通带 3072 像素 |RGB − SEAM(t)| ≤ 2、alpha = 255）、跨精灵一致（含 bit 的 336 条带像素与 `m15` 同位置逐像素相等）、未连通方向保留岸线（无开阔水）、水面积范围与 `m15 > m0`。
  - 注：离线用“蓝色像素占比（b > r+16 且 b > 70）”度量水体面积；s2 水色按材质浑化后 sand/dirt 的蓝色占比低于真实水体面积（真实 P 面积由生成器自测给出：s2 m0 = 0.640 / 0.663 / 0.637，s3 m0 = 0.675 / 0.679 / 0.676，与契约的 58–68% / 铺满一致）。
- **干净副本复现**：只拷贝 `tools/gen_terrain_atlas.py`、`tools/demo_script.js`、`tools/build_demo_html.py` 与 `tactical_grid_original.html` 到空目录重跑（gen 约 13 s + build 约 1 s）→ `build/` 五件 + `tactical_grid_sprites.html` 与交付物 **MD5 逐字节一致**（生成器自测亦重跑两次 png/json MD5 一致）。
- **HTML 内嵌 / README 一致性**：内嵌 base64 = 当前 `build/terrain_atlas.png`；内嵌 `demo_meta`（index 406 + materials 8（`flat` = style0 4 精灵）+ cover + `styles` + `merge.connectProbability=0.68`）与 JSON 字节级一致；`<title>` / `BUILD 1.0.0` / `16×26 · 406 SPR` / `ro-styles` / `ro-cover` / `ro-slope`；本 README 的 v5 事实清单 + 过期串检查 + shots 12 张存在。
- **浏览器实测（桌面 1440×820 + 手机 390×844 触摸；无 pageerror / console error；draw call 2、三角形 117,532）**：初始统计与 README 一致；**49,152 格 `cellForTile` 与 `v5rules` 独立重算逐格一致**（精灵名、style、fringe、掩码；覆雪 2,092、积水 2,694、坡 1,755、掩码分布 m0=161…m15=70、s2 连通 690、s3 连通 319、平地 style 6,297/7,195/7,657）；**邻接一致性/对称性**（所有相邻积水对 A.E == B.W、A.S == B.N，越界位为 0；`pondConnectAt`/`edgeRand` 交换两端结果相同；N 位总数 == S 位总数、E 位总数 == W 位总数；相邻积水对连通率 68.3%）；样式函数确定性（`styleAt` 纯位置函数、取值 < 族风格数、相邻同族同风格占比 ≥ 80%、水 3 风格都出现且 `cellForTile == waterSpriteName(styleAt, variant % 4)`）；水动画按风格循环（3 套水风格各自 4 帧）；悬停读数（平地/潮湿/覆雪/水/柱体追加风格名，s2/s3 追加 `连通…`/`孤立` 且与 `pondMaskAt` 位一致，颜色 s2/s3 `#8fd8f0`、s1 `#cfe9c8`、LV0 覆雪 `#bfe3ff`、LV≥1 `#ffb347`）；**setter 刷新自 + 4 邻**（相邻两格依次 `setPond(…,2)`/`setPond(…,3)`/`setPond(…,1)`/`setCover`/`setTile` 抬高/`setSlope` 后，本格与 4 邻 `cellArray` 立即等于独立重算值——邻居的 `m<mask>` 随连通位即时变化；`#ro-styles`/`#ro-cover` 同步更新）；v4 的合法性/互斥/自动清矩阵、坡冲突矩阵、悬停坡面/坡墙、解析拾取 `pickTile`（≥2,000 采样 0 失配）、小地图更新与混色、`R` 复位、`F` 全屏、小地图拖动、边缘滚动、resize、手机方向盘/触摸/旋转全部复验通过。
- 复现方式：`python3 verify/offline_check_v5.py`（离线 26 项）；完整回归需 playwright + chromium：`python3 verify/final_verify_v5.py`（脚本内 `ROOT` / `WORK` 常量为开发机路径，换机时改这两行即可）。
- 最终交付物 MD5：见 `verify/final_verify_v5.log` 的 `repro_gen_and_build_byte_identical` 行与交付 zip 的 md5。

## 重新生成 / 截图

```bash
cd terrain-sprites
python3 tools/gen_terrain_atlas.py      # 写 build/ 五件（atlas / json / labeled / preview / preview_2x），约 13 秒
python3 tools/build_demo_html.py        # 重建 tactical_grid_sprites.html
python3 tools/shot_demo.py              # 批量重拍 shots/demo_*.png（10 张：8 张固定视角 + demo_styles + demo_pondmerge 自动选景），约 100 秒
python3 tools/shot_original.py          # 重拍 shots/original.png（原版对照）
python3 verify/offline_check_v5.py      # 离线 26 项断言
python3 verify/final_verify_v5.py       # 全量回归（约 4–6 分钟）
# 单张：python3 tools/shot_demo.py shots/out.png ["pan_x,pan_z"] ["col,row"]
```

依赖：Python 3.12 + numpy + Pillow（生成器），playwright + chromium（截图/回归）。无头用 `--use-gl=swiftshader`（帧率 1–2 fps 属正常，真实 GPU 不限）。