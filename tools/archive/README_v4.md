# TACTICAL GRID // TERRAIN SPRITES v4

为 `tactical_grid_original.html`（TACTICAL GRID // FUI, BUILD 0.5.2，Three.js 正交相机 ISO 2:1）制作的程序化等距地形精灵图集与配套演示页。

**v4 模型：地形 = 材质 × 高度等级（LV0..LV5）+ 坡（slope）+ 两种互斥的地块级附加状态（覆雪 `MAP.cover` / 地块积水状态 `MAP.pond`）；树木/灌木/巨石是独立物件层（v4 新增 6 个覆雪变体），不烘进地形格。** 附加状态不改材质、等级、坡与几何，只换精灵（同一个 InstancedMesh，不新增 draw call）——同一套精灵按行优先顺序叠放即可拼出任意「高度场 + 覆雪 + 积水」。v4 相对 v3：v3 的 137 个精灵、LV0..LV5、SNOW、60 个坡全部保留不变；新增 27 个覆雪精灵（`snowcover_<MAT>_f0..f3` / `_h1..h5`）、36 个地块积水状态精灵（`pond_<MAT>_s<1|2|3>_f0..f3`）、6 个覆雪物件（`pine_snow_s/m/l`、`bush_snow_a`、`boulder_snow_a/b`）→ 共 **206 精灵**，**8 列 × 26 行 = 208 格（末 2 格透明）**，图集 **1024×7488**；JSON `version: "4.0.0"`；演示页 `TACTICAL GRID // TERRAIN v4` / `BUILD 0.9.0`。

## 目录

| 路径 | 说明 |
| --- | --- |
| `tactical_grid_original.html` | 用户原版（未改动，留作对照） |
| `tactical_grid_sprites.html` | v4 单文件演示页（内嵌 base64 图集与脚本；three.js 与原版一样走 unpkg importmap，首次打开需联网） |
| `build/terrain_atlas.png` | 图集本体：1024×7488 RGBA 透明底，8 列 × 26 行（206 个精灵，末 2 格空） |
| `build/terrain_atlas.json` | 元数据（4.0.0）：尺寸/锚点/高度等级/高度明度/坡定义/**cover 覆盖状态块**/材质表/物件表/逐精灵条目/拼接 notes |
| `build/terrain_atlas_labeled.png` | 标注浏览版（每格名称 + 材质/高度/fringe/坡向/积水状态说明） |
| `build/terrain_map_preview.png` / `_2x.png` | 16×12 示例场景拼接预览（湖/沙滩/泥地/雪山 LV0–LV5/坡/道路/分带物件/**雪线覆雪 + 湖岸潮湿→浅积水→积水过渡**），3× 与 2× 两版 |
| `shots/` | 演示页与示例场景运行截图（v4 重拍 9 张 + `original.png`，新增 `demo_snowcover.png`、`demo_pond.png`） |
| `tools/gen_terrain_atlas.py` | 图集生成器（纯程序化，固定种子，可逐字节复现） |
| `tools/demo_script.js` / `tools/build_demo_html.py` | 演示页脚本（v4）与单文件构建脚本 |
| `tools/shot_demo.py` / `tools/shot_original.py` | Playwright 无头截图脚本（`shot_demo.py` 无参数 = 批量重拍 9 张 shots/demo_*.png） |
| `tools/archive/` | 旧版脚本归档：`*_v1.*`、`*_v2.*`、`*_v3.*`（`gen_terrain_atlas_v3.py`、`demo_script_v3.js`、`build_demo_html_v3.py`、`README_v3.md`、`shot_demo_v3.py` 等） |
| `tools/proto_mountain.py` / `proto_mountain2.py` | 早期台地/山体绘制原型（开发留档，不参与构建） |
| `verify/` | v4 回归套件与结果：`final_verify_v4.py`（100 项全量回归：离线 44 + 干净副本复现 + HTML/README 一致性 + 桌面/手机浏览器实测）、`offline_check_v4.py`（离线 44 项，可单独运行）、`final_verify_v4_results.json`、`final_verify_v4.log` |

## 投影与规格（v4）

- 逻辑菱形 64×32（2:1）；**逻辑单元格 64×144**；**2× 导出** → 图集格 **128×288**，菱形 128×64。
- 菱形贴齐单元格底部：`DY0 = 112` 逻辑 px（atlas 224）；锚点（脚下菱形中心）= 逻辑 `(32,128)` / atlas `(64,256)`。
- `footprint` 在 `terrain_atlas.json` 中为图集绝对坐标（`x = col*128, y = row*288 + 224, w = 128, h = 64`）；`sprites[]` 中 `anchor` 为格内坐标 `(64,256)`。
- 与 three.js `OrthographicCamera` pitch 30° / yaw 45°、`PX_PER_UNIT = 73.2` 对应；`worldUnitsPerLogicalPx = 0.022097`（= √2/64）。
- **高度步长**：每级在屏幕上抬升 16 逻辑 px = 32 图集 px = **0.4082 世界单位**（`heightStepWorld`）；高度级 **0–5**，LV5 抬升 80 逻辑 px = **2.041 世界单位**。
- `heightLevels`（JSON）：`LV0..LV5` → `liftLogicalPx 0/16/32/48/64/80`，`liftPx 0/32/64/96/128/160`，`elevationWorld 0/0.4082/0.8164/1.2246/1.6328/2.041`。
- 高度明度 `HEIGHT_TINT`（6 级）：`1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26`。
- 精灵最大高度：LV5 柱体顶面最高到锚点上方 `32+80 = 112` 逻辑 px → 单元格 144 高可容纳（顶部留 32 逻辑 px 余量）。
- 图集尺寸：8 列 × 26 行 × (128×288) = **1024×7488**；`spriteCount: 206`、`emptyCells: 2`（row 25 的 col 6、7 透明）。

## 精灵类型（8 列 × 26 行 = 208 格，206 精灵 + 2 空）

行 0–17 与 v3 完全相同（137 精灵，位置不变）；v4 新增精灵接在其后（行 17 末 5 格起 → 行 25）。

| 行 | 内容 |
| --- | --- |
| 0 | `void`, `grass_f0..f3`, `dirt_f0..f2` |
| 1 | `dirt_f3`, `rock_f0..f3`, `sand_f0..f2` |
| 2 | `sand_f3`, `snow_f0..f3`, `grass_h1..h3` |
| 3 | `grass_h4`, `grass_h5`, `dirt_h1..h5`, `rock_h1` |
| 4 | `rock_h2..h5`, `sand_h1..h4` |
| 5 | `sand_h5`, `snow_h1..h5`, `slope_GRASS_N_b0`, `slope_GRASS_N_b1` |
| 6 | `slope_GRASS_N_b2..b4`, `slope_GRASS_E_b0..b4` |
| 7 | `slope_GRASS_S_b0..b4`, `slope_GRASS_W_b0..b2` |
| 8 | `slope_GRASS_W_b3`, `slope_GRASS_W_b4`, `slope_ROCK_N_b0..b4`, `slope_ROCK_E_b0` |
| 9 | `slope_ROCK_E_b1..b4`, `slope_ROCK_S_b0..b3` |
| 10 | `slope_ROCK_S_b4`, `slope_ROCK_W_b0..b4`, `slope_SNOW_N_b0`, `slope_SNOW_N_b1` |
| 11 | `slope_SNOW_N_b2..b4`, `slope_SNOW_E_b0..b4` |
| 12 | `slope_SNOW_S_b0..b4`, `slope_SNOW_W_b0..b2` |
| 13 | `slope_SNOW_W_b3`, `slope_SNOW_W_b4`, `water_0..3`, `road_0`, `road_1` |
| 14 | `road_2..road_9` |
| 15 | `road_10..road_15`, `pine_s`, `pine_m` |
| 16 | `pine_l`, `oak_a`, `oak_b`, `oak_s`, `bush_a`, `bush_b`, `boulder_a`, `boulder_b` |
| 17 | `pebbles`, **`snowcover_grass_f0..f3`, `snowcover_dirt_f0..f2`** |
| 18 | **`snowcover_dirt_f3`, `snowcover_rock_f0..f3`, `snowcover_grass_h1..h3`** |
| 19 | **`snowcover_grass_h4`, `snowcover_grass_h5`, `snowcover_dirt_h1..h5`, `snowcover_rock_h1`** |
| 20 | **`snowcover_rock_h2..h5`, `pond_grass_s1_f0..f3`** |
| 21 | **`pond_grass_s2_f0..f3`, `pond_grass_s3_f0..f3`** |
| 22 | **`pond_dirt_s1_f0..f3`, `pond_dirt_s2_f0..f3`** |
| 23 | **`pond_dirt_s3_f0..f3`, `pond_sand_s1_f0..f3`** |
| 24 | **`pond_sand_s2_f0..f3`, `pond_sand_s3_f0..f3`** |
| 25 | **`pine_snow_s`, `pine_snow_m`, `pine_snow_l`, `bush_snow_a`, `boulder_snow_a`, `boulder_snow_b`**（末 2 格空） |

计数：v3 137（1 void + 20 flat + 25 柱体 + 60 坡 + 4 水 + 16 路 + 11 物件）+ **27 覆雪**（3 材质 × (4 flat + 5 柱体)）+ **36 积水状态**（3 材质 × 3 状态 × 4 fringe）+ **6 覆雪物件** = **206**（8 列 × 26 行 = 208 格，末 2 格透明）。

### 1. 平铺材质（高度 0）

`GRASS / DIRT / ROCK / SAND / SNOW` 各 4 个边缘搭接变体 `*_f0..f3`，全部是同一个 64×64 周期俯视纹理在菱形内的裁切（`f0` 无搭接，`f1..f3` 分别带 N / W / N+W fringe）：

- `fringeMask`：bit0=1 → **N 邻**（`col, row-1`，画在身后右上）材质或高度与本格不同；bit1=1 → **W 邻**（`col-1, row`，身后左上）不同。
- fringe 沿对应的上右（NE）/ 上左（NW）边向菱形**身后溢出约 0.2–5.1 px（中位约 1.6 px）的不规则锯齿**（各材质幅值公式范围 1.1–5.6 px，草最大、雪次之），颜色由同一周期纹理在菱形外续采样得到，所以与邻格底色无缝；溢出轮廓 1px 压暗 ×0.78。
- 行优先（row 升序、col 升序）绘制时，E/S 邻格天然后画，边界由它们自己的 fringe 负责 —— 因此每格只需看 N、W 两个邻居。
- **SNOW 雪**（v3）：材质色 `#d7e3ef`（id 7）；f0..f3 为浅雪白 + 蓝灰洼地阴影 + 细颗粒与冰晶亮点（`spark`），N/W fringe 幅度为各材质第二（雪檐感）。

### 2. 抬升台地（高度 1–5）

`grass / dirt / sand / rock / snow` 各 `_h1 _h2 _h3 _h4 _h5`：抬升后的顶面（同一俯视纹理上移 16/32/48/64/80 逻辑 px）+ 向下延伸到基底的两面峭壁（只画朝前的 SE、SW 面）。

- 顶面按高度级提亮 `HEIGHT_TINT`（×1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26），俯视时高度级一眼可辨；峭壁不参与提亮。
- 前两面峭壁：SE 面 shade 0.74、SW 面 1.0；墙色由 `WALL_PAL` 分层 + 8/16 格噪声沿深度取样；顶缘有「材质唇」——草 4px（深草绿）、其余 2px，厚度随噪声起伏；底部 2px 压暗；ROCK 带竖向裂纹。
- SNOW 柱体：顶面雪颗粒/微起伏，峭壁为压实雪/冰壁的蓝灰分层，顶缘白色雪檐唇（厚 3px + 噪声起伏）。
- 墙体画满整个抬升高度（最高 80 逻辑 px），前方更高或同高的 E/S 邻格后绘制时自然遮住多余部分 —— **同一套精灵可拼出任意高度场**。

### 3. 坡 slope（60 个）

**命名** `slope_<MAT>_<dir>_b<L>`：`MAT ∈ GRASS / ROCK / SNOW`（DIRT、SAND 不出坡）；`dir ∈ N / E / S / W` = **坡的抬升方向**，同时是抬升邻格的方位；`L = 0..4` = **低边所在高度级**（坡面从高度 L 线性升到 L+1）。JSON 每个坡精灵：`layer:"terrain", kind:"slope", material, baseLevel:L, topLevel:L+1, riseDir, heightLevel:L`，`materials[].slopes` 给出 `pattern/dirs/baseLevels/sprites`。

| dir | 抬升方向 | 邻格偏移 (dc,dr) | 邻格中心相对本格（逻辑 px） |
| --- | --- | --- | --- |
| N | 朝后右上 | (0, −1) | (+32, −16) |
| E | 右 | (+1, 0) | (+32, +16) |
| S | 前左下 | (0, +1) | (−32, +16) |
| W | 左 | (−1, 0) | (−32, −16) |

**斜顶面四角**（相对锚点的屏幕偏移，逻辑 px；k=16；`hi` 见下），4 个顶点按 N/E/S/W 菱形顶点顺序命名：

```
N 顶点 (0, −16 − k·(L+hiN))      E 顶点 (+32, −k·(L+hiE))
S 顶点 (0, +16 − k·(L+hiS))      W 顶点 (−32, −k·(L+hiW))
高边 hi： N→N,E   E→E,S   S→S,W   W→W,N   （即高边是紧贴抬升邻格的那条菱形边）
```

展开成设计给定的四角（k=16，Lk = 16·L）：

| dir | 顶 N | 右 E | 底 S | 左 W |
| --- | --- | --- | --- | --- |
| N | (0, −32−Lk) | (32, −16−Lk) | (0, 16−Lk) | (−32, −Lk) |
| E | (0, −16−Lk) | (32, −16−Lk) | (0, −Lk) | (−32, −Lk) |
| S | (0, −16−Lk) | (32, −Lk) | (0, −Lk) | (−32, −16−Lk) |
| W | (0, −32−Lk) | (32, −Lk) | (0, 16−Lk) | (−32, −16−Lk) |

高边与高邻格对齐：以 rise-N 为例，坡的 顶/右 顶点 = `(0,−32−Lk)`、`(32,−16−Lk)`，恰好等于 N 邻格（中心偏移 (+32,−16)）的 `h_{L+1}` 顶面菱形左顶点 `(−32,0)` / 下顶点 `(0,+16)` 再抬升 `(L+1)k` 后的屏幕位置 → 坡顶高边与高邻格前缘逐像素重合（E/W/S 同理）。低边与 L 级平铺菱形对应边重合。

**自带完整峭壁**（从地面线画满）：朝相机的两面 **SE (+x) 面 shade 0.74**、**SW (+z) 面 shade 1.0**；顶缘形状随 dir 为楔形/满高/齐平（见 v3 归档说明）；顶面纹理按斜面仿射反解取样，明度在 `HEIGHT_TINT[L] .. HEIGHT_TINT[L+1]` 间线性插值；靠前两边内侧 1.6px 压暗 ×0.84；墙底 2px 压暗 ×0.84，顶缘材质唇同柱体。

**拼接约定（JSON `notes` 同款）**：坡格数据 `lvl = L`（低边高度）、`slope = dir`；要求抬升方向邻格 `(col+dc, row+dr)` 的 `lvl = L+1`、非水/非路/非虚空/非坡（`slope = 0`）、材质与坡同材质（雪线处 `ROCK ↔ SNOW` 互通，即 GRASS 坡只能接 GRASS 高邻格）。行优先绘制下：**N/W 抬升的坡顶紧贴后方高邻格**；**S/E 抬升的坡前面自带可见墙**。相邻坡方向/等级/材质不同视为冲突（非法）。水/路/沙/泥/虚空无坡。

### 4. 水与道路

- `water_0..3`：4 帧循环（约 4 fps），俯视菱形水面 + 波纹高光。
- `road_0..15`：16 向自动拼接，4 位连接掩码 bit0=N bit1=E bit2=S bit3=W（`connectMask` / `connects`）；无缝、出界方向不画横向路缘。**道路仅用于高度 0**。

### 5. 物件层（`layer: "object"`，11 个普通 + 6 个覆雪变体）

普通物件：`pine_s / pine_m / pine_l`、`oak_a / oak_b / oak_s`、`bush_a / bush_b`、`boulder_a / boulder_b`、`pebbles`。物件精灵占 128×288 格、锚点 `(64,256)`（根部落在锚点上，下方留白）。

- 不烘进地形：同一格可以是「草地 + 高度 4 + 一棵松树」，树只是叠在上面的独立精灵（砍伐、占地、建造交给上层玩法）。
- 渲染建议：物件实例位置 = 地块顶面中心（普通格 `L × heightStepWorld`，坡格 `(L+0.5) × heightStepWorld`）+ 相机上向 × `ANCHOR_LIFT`（`0.875√2 ≈ 1.2374` 世界单位）+ 朝相机方向偏移 `OBJ_EPS = 0.035`（同格第 2 件 ×1.6）。高度/坡状态变化时需同步重算该格物件的竖直位置。程序化生成的物件不放坡格。
- **覆雪物件（v4 新增 6 个）**：`pine_snow_s / pine_snow_m / pine_snow_l / bush_snow_a / boulder_snow_a / boulder_snow_b`，分别对应 `pine_s / pine_m / pine_l / bush_a / boulder_a / boulder_b`：**同几何、同 seed、同锚点、同 footprint、同 alpha 轮廓，仅针叶层 / 树冠 / 巨石顶部叠覆雪**（雪盖高光 + 底部雪沿）。JSON：`layer:"object", snow:true, cover:"snow", base:"<原物件名>"`，`kind/category/anchor/footprint` 与原物件一致；`objects[]` 同步追加这 6 条（共 17 条）。`cover.snowObjects.map` 给出 `{base → snow}` 映射。

## v4 新增：地形格附加状态（覆雪 / 地块积水状态）

v4 在地形格上引入**两个互斥的附加状态维度**，存在 `MAP.cover` 与 `MAP.pond` 两个 `Uint8Array(49152)` 里；`mat / lvl / slope` 与几何完全不变，`cellForTile` 只按状态换精灵。

```
MAP.cover[i] : 0 无 | 1 覆雪
MAP.pond[i]  : 0 干燥 | 1 潮湿(damp) | 2 浅积水(shallow) | 3 积水/淹没(flooded)
```

### 6. 覆雪 `snowcover_*`（27 个）

- **命名**：`snowcover_<MAT>_f0..f3`（覆雪平地，12 个：GRASS/DIRT/ROCK × 4 fringe 变体）、`snowcover_<MAT>_h1..h5`（覆雪台地柱体，15 个：GRASS/DIRT/ROCK × LV1..5）。
- **fringe 规则与同材质 flat 完全一致**：`fringeMask` 仍按 **base 材质与 base 等级** 对 N/W 邻计算（覆雪与否不参与比较）；`snowcover_<MAT>_f<k>` 的 alpha 轮廓与 `<mat>_f<k>` 逐像素相同（雪只画在轮廓内）。
- **外观**：在对应 base 精灵（同 seed 的周期纹理/柱体）之上加覆雪——雪白 `#eaf3fb` 级别提亮 + 蓝灰阴影 + 雪面颗粒噪点 + 零星冰晶亮点；平地覆雪**以连片雪面为主**（雪场 `w_noise=0.58 / w_back=0.42 / thr=−0.07`，约 3/4 轮廓面积覆雪，fBm 高频权重下调使雪面成整片而非碎点），基底材质主要从 S 前缘与背阴处以**较少、较大的连续斑块**露出，N/W 上缘有更厚的雪檐堆；柱体/坡的**峭壁保留原材质**（草/泥/岩石壁不变），只把顶面与顶缘的材质唇换成雪盖，因此覆雪台地仍能看出下面的材质。
- **合法性**：`coverValidAt(col,row,1)` 需 `mat ∈ {GRASS,DIRT,ROCK}` 且 `slope == 0` 且 `0 ≤ lvl ≤ 5` 且 `pond == 0` 且对应精灵存在；`coverValidAt(col,row,0)` 恒 `true`。SAND（沙地不可覆雪）、SNOW、WATER、ROAD、VOID、坡格均不可覆雪。
- **JSON**：`layer:"terrain", kind:"flat"|"column", material, heightLevel, fringeMask(平地), cover:"snow"`；`materials[].sprites.snowcover = {flat:[...], h1..h5}`；`materials[].covers` 含 `"snow"`。

### 7. 地块积水状态 `pond_*`（36 个）

**积水不是“在草地上画几个水洼斑块”的贴图装饰，而是地块级的状态维度**：不同地块有不同程度的积水，按状态出对应精灵。

- **命名**：`pond_<MAT>_s<state>_f<fringeMask>`，`MAT ∈ GRASS / DIRT / SAND`，`state ∈ 1/2/3`，`fringeMask ∈ 0..3` → 3 × 3 × 4 = **36 个**。JSON：`layer:"terrain", kind:"pond", material, pondState:1..3, stateName:"damp"|"shallow"|"flooded", heightLevel:0, fringeMask, elevation:0`；`materials[].sprites.pond = {s1:[4],s2:[4],s3:[4]}`；`materials[].covers` 含 `"pond"`。
- **fringe 规则与同材质 flat 完全一致**：`fringeMask` 按 base 材质/等级对 N/W 邻计算；**水只画在轮廓内**（`pond_<MAT>_s<st>_f<k>` 的 alpha 与 `<mat>_f<k>` 逐像素相同）。
- **只对陆地材质出积水精灵**：GRASS / DIRT / SAND。**WATER / ROAD / ROCK / SNOW / VOID / 坡格不可有积水**；积水只允许 `LV0`、`slope == 0` 的 GRASS/DIRT/SAND 格（`pondValidAt`）。

| 状态 | 名字 | 画面 |
| --- | --- | --- |
| **1 潮湿** damp | 地面被浸湿压暗（斑块状湿痕，整体明度 ×0.60–0.90 的 fBm 湿润场，保留原地表材质），更深色的湿泥斑（×0.80–0.86），菱形内零星短条水光/湿泥反光（薄水膜 + 高光点），**没有成片水体** | 仍见原地表材质 |
| **2 浅积水** shallow | 菱形内 **1–3 个连通的摆动椭圆浅水洼**，合计约 60%–68% 的菱形面积（“一半到七成”）；噪声起伏的柔和不贴边边缘；半透明薄水层（alpha 0.34→0.70 三圈湿边 + 水心）透出浅底与原地表，3 圈湿泥湿边，背缘**柔和的天空反光**（`POND_SKY` 以 38% 混入、仅深度 ≤1 且噪声较高处散布，不成连续亮圈），高光点，前缘压暗 ×0.82；水洼轮廓角向起伏 `wob=0.14–0.20`，形状更不规则自然 | 边缘露出湿泥/原地表 |
| **3 积水（淹没）** flooded | 水面**基本铺满整格**（约 90%–97% 面积，`1-extra > rth` 的噪声岸线），只留一圈湿润压暗的岸沿/材质唇边（×0.50/0.54/0.58，贴水微亮），水色经 `_pond_murk` 与材质色相混合（草偏绿 / 泥偏褐 / 沙偏青灰；DIRT 水色另提亮 ×1.07，避免淹没泥地读成深水），**比湖 WATER 略浅略浑**（亮度高于 water_0），alpha 0.80→0.97，高光与背缘柔和天空反光 | 只留湿润岸沿，能辨认下面原地表材质 |

- 调色：`POND_DEEP #1d5271` / `POND_MID #2f7492` / `POND_SHAL #4f97b2` / `POND_SKY #a9d8e8` / `POND_GLINT #eaf7fc`；材质染色 `POND_TINT = {GRASS:(#3d8f63, 0.28), DIRT:(#7a6a45, 0.36), SAND:(#a2b8a2, 0.26)}`。
- **合法性**：`pondValidAt(col,row,state)`：`state == 0` 恒 `true`；`1..3` 需 `mat ∈ {GRASS,DIRT,SAND}` 且 `slope == 0` 且 `lvl == 0` 且 `cover == 0` 且对应精灵存在。`SAND` 在规则上允许 s1/s2/s3（`pond_sand_s3_*` 精灵在册），程序化生成时沙地封顶 s2（见下），因此演示地图里 `pond_sand_s3_*` 为备用精灵（使用数 0）。

### 8. 合法性 / 互斥 / 自动清 0

| 规则 | 覆雪 `cover = 1` | 积水 `pond = 1..3` |
| --- | --- | --- |
| 材质 | GRASS / DIRT / ROCK（**SAND 不可覆雪**） | GRASS / DIRT / SAND（**ROCK / SNOW 不可积水**；WATER / ROAD / VOID 亦不可） |
| 高度 | `0 ≤ lvl ≤ 5`（生成只用 LV1..LV4；JSON 规则允许 LV0，精灵在册） | 仅 `lvl == 0` |
| 坡 | `slope == 0` | `slope == 0` |
| 另一状态 | `pond == 0` | `cover == 0` |

- **互斥**：同一格不能既覆雪又积水——`cover == 1` 时 `setPond(...,1..3)` 返回 `false` 且 `pondValidAt` 为 `false`；`pond > 0` 时 `setCover(...,1)` 返回 `false` 且 `coverValidAt` 为 `false`。（程序化生成里覆雪只在 LV≥1、积水只在 LV0，天然错开；演示地图实测 `cover>0 && pond>0` 的格数 = 0。）
- **`setTile` / `setSlope` 使状态非法时自动清 0**：二者改完材质/高度/坡后都会 `refreshTilesAround(col,row)`，对本格 + 四邻凡 `cover && !coverValidAt` → `cover = 0`、`pond && !pondValidAt` → `pond = 0`，并同步重算精灵顶点、物件锚点、小地图像素与 COVER 统计行。例：GRASS LV0 有 pond s2 → `setTile` 抬高到 LV1 → pond 清 0（显示 `grass_h1`）；→ 换成 ROCK/WATER/ROAD → pond 清 0；→ 换成 SAND → pond s2 仍合法保留（`pond_sand_s2_f*`）；覆雪 GRASS LV0 → `setTile` 抬到 LV2 → 仍有覆雪（`snowcover_grass_h2`）；→ 换成 SAND/WATER → 覆雪清 0；对覆雪格 `setSlope` 成功设坡 → 覆雪清 0（变 `slope_*`）。
- **JSON `cover` 块**：`field`、`states{cover:{none:0,snow:1}, pond:{dry:0,damp:1,shallow:2,flooded:3}}`、`snow{naming,materials,flatLevels,columnLevels,valid,sprites}`、`pond{materials,levels,stateValues,states{s1,s2,s3 各含 value/name/cn/look},valid,sprites}`、`snowObjects{pattern,map,sprites}`、`cellRule`、`autoClear`、`mutex`、`snowCoverLook`、`pondLook`、`snowObjectRule`；`notes` 追加 3 条 v4 说明（状态是格状态非新图层、合法性与互斥、覆雪物件）。

## 演示页 `tactical_grid_sprites.html`（v4）

- 单文件：图集以 base64 内嵌在独立 `<script>`，脚本与元数据全部内联；three.js 走原版同一 importmap（unpkg `three@0.160.0`，首次打开需联网）。`<title>` = `TACTICAL GRID // TERRAIN v4`，底栏 `BUILD 0.9.0`。
- 渲染：地形一个 `InstancedMesh` + `ShaderMaterial`（`aCell` → 8×26 图集格，`alpha < 0.5` discard）；物件层另一个 `InstancedMesh` 共用材质（覆雪物件只是普通物件的换名，实例数不变）。整屏 2 次 draw call（悬停框显示时 3 次），117,532 三角形（49,152 地形格 + 9,614 物件）。
- 侧栏：`HEIGHT STEP 0.41 u · LV 0–5`、`ATLAS 8×26 · 206 SPR`、`SPRITE CELL 128 × 288`、`SLOPE` 行（1,755，实时更新）、**`COVER` 行：`覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350`**（`coverCounts()` 实时统计，编辑后更新）；MATERIALS 图例 **11 项**：草地 / 水域 / 岩石 / 道路 / 沙地 / 泥土 / 雪地 / **覆雪(#S) / 潮湿(#P1) / 浅积水(#P2) / 积水(#P3)**（后 4 项缩略图直接取 `snowcover_grass_f0` / `pond_grass_s1_f0` / `pond_grass_s2_f0` / `pond_grass_s3_f0`；`type-count` = 11）。
- 程序化 256×192 地图（固定种子，可复现）：步骤 1–6 与 v3 完全相同（高度场 fBm+ridged 切 6 级、湖 + 谷地河、沙滩、雪线/岩石/泥土材质、A* 道路、坡、海拔分带物件 9,614）。**v4 新增 5b / 5b-2，并改写物件命名：**
  - **5b 覆雪**：`covN = fBm(5150, [[5,4,.50],[11,8,.30],[22,16,.20]])`；候选格 = `lvl ≥ 1`、非坡、`mat ∈ {GRASS,DIRT,ROCK}`；`covN < 阈值` 则 `cover = 1`，阈值按 (材质 × 海拔 × 是否紧邻 SNOW 材质 `nearSnow`) 取分位：

    | 材质 | L4 | L3 | L2 | L1 |
    | --- | --- | --- | --- | --- |
    | ROCK | 0.72 | 0.66（nearSnow）/ 0.625 | 0.42 / 0.39 | 0.33 / 0.318 |
    | GRASS | — | 0.60 / 0.30 | 0.42 / 0.41 | 0.25 / 0.24 |
    | DIRT | — | — | 0.20 / 0.05 | 0.331 |

    （格式：`nearSnow / 非 nearSnow`；阈值越小越难覆雪，雪线附近/高海拔越密。）最后去 1 格孤立雪斑：8 邻无覆雪且 `lvl < 4` → 清 0（LV4 保留少量孤立雪点）。
  - **5b-2 地块积水状态**：湿度噪声 `wetN = fBm(6260, [[4,3,.50],[9,7,.30],[18,14,.20]])`、低洼噪声 `lowN = fBm(7171, [[3,2,.50],[6,4,.30],[12,9,.20]])`、基底湿润 `moist = fBm(2024, ...)`；`dw` = 到 WATER 的 4 邻 BFS 步数（封顶 4）；`nwt = dd≤1 → 1.0, 2 → 0.6, 3 → 0.3, 其余 0`；
    `W = 0.40·wetN + 0.26·lowN + 0.16·moist + 0.18·nwt + 材质偏置（DIRT +0.08 更湿 / SAND −0.10 更干 / GRASS 0）`；
    候选格 = `lvl == 0`、非坡、非覆雪、`mat ∈ {GRASS,DIRT,SAND}`；`W > 0.535 → 3（积水）`、`> 0.510 → 2（浅积水）`、`> 0.477 → 1（潮湿）`、否则 0；**SAND 封顶 s2**（沙滩仅近水潮湿/浅积水）。→ 低洼/紧邻水/湿地处 s3（积水），外围 s2（浅积水），再外围/随机湿度斑块 s1（潮湿）；草地多浅积水、泥地多潮湿/积水、沙地仅 s1/s2。
  - **物件覆雪替换**：`SNOW_OBJ_MAP`（`pine_s→pine_snow_s`、`pine_m→pine_snow_m`、`pine_l→pine_snow_l`、`bush_a→bush_snow_a`、`boulder_a→boulder_snow_a`、`boulder_b→boulder_snow_b`）；物件落在 `cover == 1` 格或 SNOW 材质格时按 `hash2(c, r, 9300 + k)` 概率换名（数量不变、几何同 base）：SNOW 格 `min(0.95, 0.70 + 0.05·L)`，覆雪格 `min(0.90, 0.30 + 0.11·L)`。
- 交互与拾取：
  - `pickTile()` 对候选格（7×7 窗口）的顶面（水平面或斜坡面）与朝前两面峭壁做解析求交，取最小 t（v3 逻辑不变）。
  - 悬停高亮框：普通格水平、坡格倾斜四边形（v3 不变）。
  - **TARGET 读数**：普通格 `LV L · x.xx u`，有积水状态时追加 ` · 潮湿` / ` · 浅积水` / ` · 积水`（颜色 s1 `#cfe9c8`、s2/s3 `#8fd8f0`），覆雪时追加 ` · 覆雪`（颜色 `#bfe3ff`）；坡格仍是 `LV L→L+1 · 坡↑N/E/S/W`（橙色 `#ffb347`）；LV≥1 普通格读数颜色 `#ffb347`。`pointerleave` 清空并复位颜色。
  - `setTile(col,row,material,level,variant,slopeDir)` / `setSlope(col,row,dir)`：v3 语义不变；v4 起改变材质/高度/坡后 `refreshTilesAround` 会自动清掉不合法的 `cover` / `pond`（见上）。
  - **`setCover(col,row,cover)`**：`cover` 0=清除 1=覆雪；`Math.trunc(Number())` 后必须在 0..1（越界如 2 / −1 返回 `false`，不静默截断）；非 0 需 `coverValidAt` 为真，否则保持原状返回 `false`；成功后刷新并返回 `true`。**`setPond(col,row,state)`**：`state` 0..3，越界（如 5 / −1）返回 `false`；非 0 需 `pondValidAt` 为真否则返回 `false`；成功写入并刷新返回 `true`。`coverValidAt(col,row,cover)` / `pondValidAt(col,row,state)` 为纯校验（0 恒真）。
  - `cellForTile(c,r)`：`VOID → water → road`；坡（合法）→ `slope_*`；`L == 0`：先算 `fringeAt`，若 `pond > 0` 且 `pond_<mat>_s<st>_f<f>` 存在 → 积水精灵；否则 `cover == 1` 且 `snowcover_<mat>_f<f>` 存在 → 覆雪精灵；否则 `base_f<f>`；`L > 0`：`cover == 1` 且 `snowcover_<mat>_h<L>` 存在 → 覆雪柱体；否则 `base_h<L>`。
  - **小地图混色**：`mmTileRGB(i)`：VOID/WATER 不变（`[40,96,140]` / `[18,20,26]`）；否则 `base = mmColor(mat, centerLevel)`；`pond == 1` → 微暗 `base × [0.80, 0.80, 0.84]`（略偏冷）；`pond == 2/3` → `mmLerp(base, MM_POND_WATER[46,110,150], 0.45 / 0.70)`（浅积水 / 积水向水蓝混合，保留材质色相）；`cover == 1` → `mmLerp(base, MM_COVER_SNOW[232,243,252], 0.62)`。坡格中间明度与 SNOW 蓝白渐变同 v3。例：GRASS LV0 base `[50,108,58]` → s1 `[40,86,49]`、s2 `[48,109,99]`、s3 `[47,109,122]`、覆雪 `[163,192,178]`。
  - 其他：小地图点击/拖动平移；边缘滚动；`R` 复位；`F` 全屏；手机端方向盘（与 v3 相同）。
- 控制台：`window.__TACTICAL = { MAP, MAT, SPR, camera, panTarget, updateCamera, setTile, cellArray, waterInstances, objects, pickTile, placeHover, updateTargetReadout, renderer, scene, slope, setSlope, slopeValidAt, cellForTile, hoverBox, hoverGeo, mmColor, mmTileRGB, SLOPE_MATS, SLOPE_DIR_NAMES, centerLevel, slopeTopRel, slopeWallXRel, slopeWallZRel, MAX_LEVEL, HEIGHT_STEP, ATLAS_COLS, ATLAS_ROWS, CELL_PX, CELL_PY, SPRITE_H, ANCHOR_LIFT, cover, setCover, coverValidAt, coverCounts, updateCoverCount, COVER, COVER_SNOW_MATS, pond, setPond, pondValidAt, POND, POND_MATS, POND_CN, SNOW_OBJ_MAP, mmLerp, MM_COVER_SNOW, MM_POND_WATER, MM_POND_MIX }`。`MAP` 新增 `cover: Uint8Array(49152)`、`pond: Uint8Array(49152)`（`MAT`、`MAP.slope` 同 v3）。

## 重新生成 / 截图

```bash
cd terrain-sprites
python3 tools/gen_terrain_atlas.py      # 写 build/ 五件（atlas / json / labeled / preview / preview_2x），约 1 分钟
python3 tools/build_demo_html.py        # 重建 tactical_grid_sprites.html
python3 tools/shot_demo.py              # 批量重拍 shots/demo_*.png（9 张：7 张 v3 视角 + demo_snowcover + demo_pond）
python3 tools/shot_original.py          # 重拍 shots/original.png（原版对照）
# 单张：python3 tools/shot_demo.py shots/out.png ["pan_x,pan_z"] ["col,row"]
```

依赖：Python 3.12 + numpy + Pillow（生成器），playwright + chromium（截图）。无头用 `--use-gl=swiftshader`（帧率 1–2 fps 属正常，真实 GPU 不限）。

## 当前演示地图统计（固定种子与参数，v4）

**基础地形（与 v3 完全一致，无回归）**

| 项 | 数值 |
| --- | --- |
| 地块 | 256×192 = 49,152 |
| 材质 | 草地 30,285 · 水 5,579 · 岩石 6,041 · 雪 2,527 · 沙 1,888 · 泥 1,854 · 道路 978 |
| 高度 LV0..LV5 | 30,967 (63.0%) · 7,323 (14.9%) · 4,781 (9.7%) · 3,404 (6.9%) · 1,976 (4.0%) · 701 (1.4%) |
| 坡 | 1,755 格（L0 567 · L1 548 · L2 341 · L3 232 · L4 67；草 1,056 · 岩 640 · 雪 59） |
| 物件 | 9,614 个（明细见下） |
| 雪 | LV5 701 格全雪；LV4 1,976 格中 1,826 格雪（92%）+ 150 格岩石出露 |
| 道路 | 978 格，单一连通网络（A* 主干 + 航点十字） |
| 图集 | 1024×7488，206 精灵（地形 189 + 物件 17），末 2 格空 |

**v4 覆雪（`MAP.cover == 1`）：2,092 格**（占 49,152 格的 4.3%）

| 维度 | 明细 |
| --- | --- |
| 按材质 | GRASS 681 · ROCK 1,379 · DIRT 32（SAND / SNOW 不可覆雪 → 0） |
| 按高度 | LV1 332 · LV2 523 · LV3 1,104 · LV4 133（LV0 / LV5 = 0） |
| 材质 × 高度 | ROCK L3 1,104 · GRASS L2 398 · GRASS L1 283 · ROCK L4 133 · ROCK L2 125 · DIRT L1 32 · ROCK L1 17 |
| 密度（该级覆雪 / 该级总格） | LV1 4.5% → LV2 10.9% → LV3 32.4% → LV4 全体 6.7%（LV4 的 1,976 格中 1,826 格已是 SNOW 材质不可覆雪；岩石出露 150 格中 133 格覆雪 = 88.7%） |
| 用到的覆雪精灵 | 7/27：`snowcover_dirt_h1`、`snowcover_grass_h1`、`snowcover_grass_h2`、`snowcover_rock_h1`、`snowcover_rock_h2`、`snowcover_rock_h3`、`snowcover_rock_h4`（生成只在 LV1–LV4 覆雪 → 12 个覆雪平地 `snowcover_{grass,dirt,rock}_f0..f3` 与 `snowcover_grass_h3..h5`、`snowcover_dirt_h2..h5`、`snowcover_rock_h5` 在演示地图中为备用精灵，可用 `setCover` 调出） |
| 互斥 | `cover > 0 && pond > 0` 的格数 = **0** |

**v4 地块积水状态（`MAP.pond`）：s1 潮湿 1,524 格 · s2 浅积水 820 格 · s3 积水 350 格（合计 2,694 格，占 5.5%）**

| 状态 | 合计 | GRASS | DIRT | SAND |
| --- | --- | --- | --- | --- |
| s1 潮湿 | **1,524** | 839 | 421 | 264 |
| s2 浅积水 | **820** | 360 | 224 | 236 |
| s3 积水 | **350** | 225 | 125 | 0 |
| 合计 | 2,694 | 1,424 | 770 | 500 |

- 全部 2,694 格均为 `LV0`、`slope == 0`、非覆雪的 GRASS/DIRT/SAND；`WATER/ROAD/ROCK/SNOW/VOID/坡格` 上积水格数 = 0。
- 用到的积水精灵：32/36（`pond_grass/dirt_s1..s3_f0..f3` 12+12、`pond_sand_s1..s2_f0..f3` 8 全部出现；`pond_sand_s3_f0..f3` 4 个为备用——SAND 生成封顶 s2）。
- 程序化生成目标区间：s1 1,200–2,000（实测 1,524）· s2 500–900（实测 820）· s3 200–450（实测 350），全部落在目标内。

**物件（9,614，总数与 v3 相同；v4 仅把 110 件换成覆雪变体）**

| 类 | 合计 | 普通 | 覆雪变体 |
| --- | --- | --- | --- |
| 松 | 4,532 | `pine_s` 1,405 · `pine_m` 1,916 · `pine_l` 1,184 | `pine_snow_s` 13 · `pine_snow_m` 13 · `pine_snow_l` 1 |
| 阔叶 | 3,255 | `oak_a` 1,354 · `oak_b` 1,187 · `oak_s` 714 | — |
| 灌木 | 1,221 | `bush_a` 688 · `bush_b` 526 | `bush_snow_a` 7 |
| 巨石 | 339 | `boulder_a` 131 · `boulder_b` 132 | `boulder_snow_a` 37 · `boulder_snow_b` 39 |
| 碎石 | 267 | `pebbles` 267 | — |

覆雪物件合计 **110**（27 松 + 7 灌木 + 76 巨石）；其余 9,504 件为普通物件。

## 截图（`shots/`）

| 文件 | 视角 / 内容 |
| --- | --- |
| `shots/demo_center.png` | 默认视角（tile 128,96）：湖岸/沙滩/泥地/草地的 fringe 自然衔接 + 切沟道路（含 2 处沙地浅积水） |
| `shots/demo_junction.png` | 道路十字路口（tile 140,26）：A* 路网切沟 + 阶梯台地与草坡 |
| `shots/demo_highland.png` | 极高地形（tile 220,112）：LV5 雪峰 + LV4/LV3 覆雪台地与覆雪岩石柱 + 雪坡/岩坡/草坡群 |
| `shots/demo_coast.png` | 大湖岸线（tile 135,113）：湖水→沙地积水/浅积水→草地潮湿→干草地的过渡 |
| `shots/demo_forest.png` | 低地混交林（tile 172,76）：松/阔叶/灌木 + 蜿蜒切沟道路 + 覆雪物件 |
| `shots/demo_hover.png` | 悬停雪坡 `slope_SNOW_N_b4`：贴合坡面的倾斜高亮框 + TARGET `LV 4→5 · 坡↑N` |
| `shots/demo_slope.png` | 悬停岩坡 `slope_ROCK_N_b3`：ROCK 坡面/坡向读数 `LV 3→4 · 坡↑N` |
| `shots/demo_snowcover.png` | **v4 雪线覆雪**（相机 tile 202,20，悬停 (197,21) = 覆雪的 ROCK LV3）：高海拔雪线覆雪台地/覆雪岩石柱 + TARGET 读数 `LV 3 · 1.22 u · 覆雪`、COVER 行 `覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350` |
| `shots/demo_pond.png` | **v4 地块积水状态**（相机 tile 240,136，悬停 (240,136) = 积水草地）：同一片低地里 草地潮湿(s1) → 浅积水(s2) → 积水(s3) → 湖水/河(WATER) 的过渡，TARGET 读数 `LV 0 · 0.00 u · 积水` |
| `shots/original.png` | 原版 HTML 首屏（对照） |

## v3 → v4 变更

- **新状态维度**：`MAP.cover: Uint8Array(49152)`（0/1）与 `MAP.pond: Uint8Array(49152)`（0..3），不改 `mat/lvl/slope`，只换精灵；两者互斥。
- **图集**：137 → **206 精灵**；行数 18 → **26**（高度 5,184 → **7,488 px**，仍是 1024 宽，8 列；末 2 格透明）；新增块 = 覆雪 27（`snowcover_<MAT>_f0..f3` 12 + `snowcover_<MAT>_h1..h5` 15）+ 地块积水状态 36（`pond_<MAT>_s<1|2|3>_f0..f3`，GRASS/DIRT/SAND）+ 覆雪物件 6（`pine_snow_s/m/l`、`bush_snow_a`、`boulder_snow_a/b`）。v3 的 137 个精灵位置/像素不变。
- **JSON `4.0.0`**：新增 `cover` 块（states / snow / pond / snowObjects / cellRule / autoClear / mutex / look / snowObjectRule）、`materials[].sprites.snowcover|pond`、`materials[].covers`（GRASS/DIRT `["snow","pond"]`、ROCK `["snow"]`、SAND `["pond"]`）、`objects[]` 追加 6 条覆雪物件（`snow:true, base`），`notes` 追加 3 条 v4 规则。
- **演示页**（`TERRAIN v4` / `BUILD 0.9.0`）：`ATLAS 8×26 · 206 SPR`、`COVER` 统计行、图例 11 项（覆雪 #S / 潮湿 #P1 / 浅积水 #P2 / 积水 #P3）、TARGET 读数追加 `· 潮湿/· 浅积水/· 积水/· 覆雪` 与对应颜色、小地图按状态混色、`cellForTile` 状态分支、`setCover/setPond/coverValidAt/pondValidAt/coverCounts`、`refreshTilesAround` 自动清 0、覆雪物件替换、控制台导出扩充。
- **程序化生成**：5b 覆雪（LV1–LV4 分位阈值 = 332 / 523 / 1,104 / 133）+ 5b-2 积水状态（湿度×洼地×近水加权 = s1 1,524 / s2 820 / s3 350）+ 物件覆雪换名（110 件）。
- **规格冲突裁决**：原规格「沙不可覆盖」与「积水含 SAND」冲突 → 取 **SAND 不可覆雪、可积水**（生成封顶 s2 浅积水；`pond_sand_s3_*` 精灵仍按 36 个名额出齐，作为规则允许的备用）。覆雪 JSON 规则允许 LV0（精灵在册），程序化生成只用 LV1–LV4。
- **审美打磨（交付前，不改结构/统计/API）**：① 覆雪平地的雪场高频权重下调（`(4,0.46),(8,0.36),(16,0.18)`，`w_noise=0.58 / w_back=0.42 / thr=−0.07`）→ 雪面连片为主、基底只从 S 前缘/背阴露出较少的大斑块（原为碎斑）；覆雪柱体 `snowcover_*_h*` 的顶面雪场同步受益。② 浅积水 `pond_*_s2_*`：水洼角向起伏 `wob 0.10–0.15 → 0.14–0.20`（轮廓更不规则），背缘天空反光混合比 `0.52 → 0.38` 且只取 `nlow > 0.30` 的散布像素（不再是一圈连续亮边）。③ `pond_dirt_s3_*` 水色单独提亮 ×1.07，三材质 s3 都读作“比湖 WATER 略浅略浑”。④ 演示页 `COVER` 统计行四项各自 `white-space:nowrap`，折行只发生在状态项之间（不再把 `浅积水 820` 拆成 `浅积水` / `820`；`textContent` 不变）。
- **修复（v4 开发中）**：gen 导出的覆雪物件映射曾为反向（snow→base）导致演示页取不到映射、雪物件 0 个 → 已改为 `{base: snow}`（`cover.snowObjects.map` 与 `SNOW_OBJ_MAP` 一致）；`setPond/setCover` 由静默截断改为越界返回 `false`；`demo_snowcover.png` 悬停点由落在 SNOW 材质格改为落在覆雪 ROCK LV3 格（读数出现 `· 覆雪`）。

## 回归与验收（v4）

**最终结果：100/100 PASS**（`verify/final_verify_v4.log` / `verify/final_verify_v4_results.json`；离线 44 项 + 复现/一致性/浏览器 56 项）。v3 的 74 项回归在此全部有等效断言并通过，另加 26 项 v4 新增断言。

- **离线断言（44 项）**：图集 1024×7488 RGBA / 8×26 / 206 精灵 / 末 2 格透明 / 版本 4.0.0 / 布局无重叠 / 条目计数（flat 68、column 40、slope 60、water 4、road 16、object 17）；材质表 8 条 + SNOW 字段 + 5 实材质 flat/h 完整 + 坡 60 个四角公式与高边对齐 + 高度表；notes 关键字（v3 坡规则 + v4 cover/pond 规则）；v4：snowcover 27 / pond 36 / 覆雪物件 6 条字段自洽、`covers` 表、`cover` 元块完整、27+36+6 个精灵 alpha 轮廓与 base 逐像素一致（水/雪只画在轮廓内）、覆雪平地比 base 明显更亮、覆雪柱体顶面比 base 更白、积水三类“水色像素”（`b > r+16 且 b > 70`）占比 s1 < s2 < s3（0.01–0.03 → 0.37–0.56 → 0.79–0.80）、s1 比 base 暗、s3 比湖 WATER 亮且三材质色相互不相同。
- **干净副本复现**：只拷贝 `tools/gen_terrain_atlas.py`、`tools/demo_script.js`、`tools/build_demo_html.py` 与 `tactical_grid_original.html` 到空目录重跑 → `build/` 五件 + `tactical_grid_sprites.html` 与交付物 **MD5 逐字节一致**。
- **HTML 内嵌一致性**：内嵌 base64 = 当前 `build/terrain_atlas.png`；内嵌 `demo_meta`（index 206 + materials 8 条含 snowcover/pond + cover 块）与 JSON 字节级一致；`<title>` / `BUILD 0.9.0` / `8×26 · 206 SPR` / `ro-cover`。
- **浏览器实测（桌面 1440×820 + 手机 390×844 触摸）**：无 pageerror / console error；初始统计与 README 完全一致（材质/高度/坡/物件/水 + 覆雪 2,092 + 潮湿 1,524 + 浅积水 820 + 积水 350，draw call 2、三角形 117,532）；全图 49,152 格 `cellForTile` 精灵名与独立重算的期望一致（`snowcover_*` 2,092 格、`pond_*` 2,694 格；用到的覆雪精灵 7 种、积水精灵 32 种）；全图覆雪/积水量逐个 `coverValidAt` / `pondValidAt` 通过、无同格双状态、无非法材质/高度/坡格；真实鼠标逐类悬停 23 次（潮湿 DIRT ×4、浅积水 GRASS ×4、积水 GRASS ×4、覆雪 ROCK LV3 ×4、普通 LV0 ×3、抬升格 ×2、坡 ×2）读数文本与颜色全部与 MAP 状态吻合（` · 潮湿 / · 浅积水 / · 积水 / · 覆雪`；s1 `#cfe9c8`、s2/s3 `#8fd8f0`、LV0 覆雪 `#bfe3ff`、LV≥1 橙 `#ffb347`）；解析拾取 3,211 个采样点 0 失配（含 310 坡面命中、294 LV5 命中）；`setPond(1/2/3)` → `pond_grass_s1/s2/s3_f0`、`setCover(1)` → `snowcover_grass_f0`（ROCK LV3 → `snowcover_rock_h3`）、互斥双向 `false`、越界值 `false`、SAND 可积水不可覆雪、ROCK 只可覆雪、LV1 不可积水可覆雪、WATER/ROAD/SNOW/VOID/坡格均 `false`；`setTile` 抬高/换 ROCK/WATER/ROAD 自动清 pond，换 SAND 保留合法 pond；换 SAND/WATER 自动清 cover，抬高保留合法 cover，`setSlope` 成坡自动清 cover；小地图混色 s1 微暗 / s2 / s3 水蓝 / 覆雪雪白且保留材质色相；v3 原有的坡冲突矩阵、悬停坡面/坡墙、解析拾取精度、R/F/小地图拖动/边缘滚动/水帧/resize/手机方向盘全部复验通过。
- 复现方式：`python3 verify/offline_check_v4.py`（离线 44 项）；完整 100 项需 playwright + chromium，在交付机上以 `ROOT` 指向交付目录后 `python3 verify/final_verify_v4.py`（脚本内 `ROOT`/`WORK` 常量为开发机路径，换机时改这两行即可）。
- 最终交付物 MD5：`build/terrain_atlas.png`、`build/terrain_atlas.json`、`build/terrain_atlas_labeled.png`、`build/terrain_map_preview.png`、`build/terrain_map_preview_2x.png`、`tactical_grid_sprites.html` 六件与干净副本重跑结果逐字节一致（见 `verify/final_verify_v4.log` 的 `repro_gen_and_build_byte_identical` 行）。