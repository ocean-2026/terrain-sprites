# TACTICAL GRID // TERRAIN SPRITES v3

为 `tactical_grid_original.html`（TACTICAL GRID // FUI, BUILD 0.5.2，Three.js 正交相机 ISO 2:1）制作的程序化等距地形精灵图集与配套演示页。

**v3 模型：地形 = 材质 × 高度等级（LV0..LV5）+ 坡（slope，斜顶面）；树木/灌木/巨石是独立物件层，不烘进地形格。** 同一套精灵按行优先顺序直接叠放即可拼出任意高度场，地块之间靠不规则搭接边缘、台地峭壁与坡面自然衔接。v3 相对 v2：高度等级 0..3 → 0..5（新增 LV4/LV5「极高地形」）、新增材质 SNOW（雪）、新增 60 个坡精灵（`slope_<MAT>_<dir>_b<L>`）、演示页地图生成全面升级（fBm + ridged 山脉、雪线、A* 道路、坡、海拔分带物件）。

## 目录

| 路径 | 说明 |
| --- | --- |
| `tactical_grid_original.html` | 用户原版（未改动，留作对照） |
| `tactical_grid_sprites.html` | v3 单文件演示页（内嵌 base64 图集与脚本；three.js 与原版一样走 unpkg importmap，首次打开需联网） |
| `build/terrain_atlas.png` | 图集本体：1024×5184 RGBA 透明底，8 列 × 18 行（137 个精灵，末 7 格空） |
| `build/terrain_atlas.json` | 元数据：尺寸/锚点/高度等级/高度明度/坡定义/材质表/物件表/逐精灵条目/拼接 notes |
| `build/terrain_atlas_labeled.png` | 标注浏览版（每格名称 + 材质/高度/fringe/mask/坡向说明） |
| `build/terrain_map_preview.png` / `_2x.png` | 16×12 示例场景拼接预览（湖/沙滩/泥地/雪山 LV0–LV5/坡/道路/分带物件），3× 与 2× 两版 |
| `shots/` | 演示页与示例场景运行截图（v3 重拍，含 `demo_slope.png`） |
| `tools/gen_terrain_atlas.py` | 图集生成器（纯程序化，固定种子，可逐字节复现） |
| `tools/demo_script.js` / `tools/build_demo_html.py` | 演示页脚本（v3）与单文件构建脚本 |
| `tools/shot_demo.py` / `tools/shot_original.py` | Playwright 无头截图脚本（`shot_demo.py` 无参数 = 批量重拍 shots/） |
| `tools/archive/` | 旧版脚本归档：`*_v1.*`（8×5、森林/山地烘进格）、`*_v2.*`（8×8、LV0..3、60 精灵）与 `README_v2.md` |
| `tools/proto_mountain.py` / `proto_mountain2.py` | 早期台地/山体绘制原型（开发留档，不参与构建） |

## 投影与规格（v3）

- 逻辑菱形 64×32（2:1）；**逻辑单元格 64×144**（v2 为 64×96）；**2× 导出** → 图集格 **128×288**，菱形 128×64。
- 菱形贴齐单元格底部：`DY0 = 112` 逻辑 px（atlas 224）；锚点（脚下菱形中心）= 逻辑 `(32,128)` / atlas `(64,256)`。
- `footprint` 在 `terrain_atlas.json` 中为图集绝对坐标（`x = col*128, y = row*288 + 224, w = 128, h = 64`）；`sprites[]` 中 `anchor` 为格内坐标 `(64,256)`。
- 与 three.js `OrthographicCamera` pitch 30° / yaw 45°、`PX_PER_UNIT = 73.2` 对应；`worldUnitsPerLogicalPx = 0.022097`（= √2/64）。
- **高度步长**：每级在屏幕上抬升 16 逻辑 px = 32 图集 px = **0.4082 世界单位**（`heightStepWorld`）；高度级 **0–5**，LV5 抬升 80 逻辑 px = **2.041 世界单位**（v2 最高 LV3 = 1.2246，v3 约为其 1.67 倍）。
- `heightLevels`（JSON）：`LV0..LV5` → `liftLogicalPx 0/16/32/48/64/80`，`liftPx 0/32/64/96/128/160`，`elevationWorld 0/0.4082/0.8164/1.2246/1.6328/2.041`。
- 高度明度 `HEIGHT_TINT`（6 级）：`1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26`。
- 精灵最大高度：LV5 柱体顶面最高到锚点上方 `32+80 = 112` 逻辑 px → 单元格 144 高可容纳（顶部留 32 逻辑 px 余量）。

## 精灵类型（8 列 × 18 行 = 144 格，137 精灵 + 7 空）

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
| 17 | `pebbles`（末 7 格空） |

计数：1 void + 20 flat（5 材质 × f0..f3）+ 25 柱体（5 材质 × h1..h5）+ **60 坡**（3 材质 × 4 方向 × b0..b4）+ 4 水 + 16 路 + 11 物件 = **137**。

### 1. 平铺材质（高度 0）

`GRASS / DIRT / ROCK / SAND / SNOW` 各 4 个边缘搭接变体 `*_f0..f3`，全部是同一个 64×64 周期俯视纹理在菱形内的裁切（`f0` 无搭接，`f1..f3` 分别带 N / W / N+W fringe）：

- `fringeMask`：bit0=1 → **N 邻**（`col, row-1`，画在身后右上）材质或高度与本格不同；bit1=1 → **W 邻**（`col-1, row`，身后左上）不同。
- fringe 沿对应的上右（NE）/ 上左（NW）边向菱形**身后溢出约 0.2–5.1 px（中位约 1.6 px）的不规则锯齿**（各材质幅值公式范围 1.1–5.6 px，草最大、雪次之），颜色由同一周期纹理在菱形外续采样得到，所以与邻格底色无缝；溢出轮廓 1px 压暗 ×0.78。
- 行优先（row 升序、col 升序）绘制时，E/S 邻格天然后画，边界由它们自己的 fringe 负责 —— 因此每格只需看 N、W 两个邻居。
- 每格只有 2 bit 状态（4 个精灵），没有 16 向组合爆炸。
- **SNOW 雪**（v3 新增）：材质色 `#d7e3ef`（id 7）；f0..f3 为浅雪白 + 蓝灰洼地阴影 + 细颗粒与冰晶亮点（`spark`），N/W fringe 幅度为各材质第二（平均约 3.2 px，仅次于草地约 3.4 px，大于岩/沙/泥约 2.5–2.8 px；雪檐感）。

### 2. 抬升台地（高度 1–5）

`grass / dirt / sand / rock / snow` 各 `_h1 _h2 _h3 _h4 _h5`（v3 起 5 种材质全部出齐 h1..h5）：抬升后的顶面（同一俯视纹理上移 16/32/48/64/80 逻辑 px）+ 向下延伸到基底的两面峭壁（只画朝前的 SE、SW 面）。

- 顶面按高度级提亮 `HEIGHT_TINT`（×1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26），俯视时高度级一眼可辨；峭壁不参与提亮。
- 前两面峭壁：SE 面 shade 0.74、SW 面 1.0；墙色由 `WALL_PAL` 分层 + 8/16 格噪声沿深度取样；顶缘有「材质唇」——草 4px（深草绿）、其余 2px，厚度随噪声起伏；底部 2px 压暗；ROCK 带竖向裂纹。
- SNOW 柱体：顶面雪颗粒/微起伏，峭壁为压实雪/冰壁的蓝灰分层（`WALL_PAL["SNOW"]` 由深到浅 `#3c4d63 → #8aa2bc`），顶缘白色雪檐唇（`LIP_PAL["SNOW"]`，厚 3px + 噪声起伏）。
- 墙体画满整个抬升高度（最高 80 逻辑 px），前方更高或同高的 E/S 邻格后绘制时自然遮住多余部分 —— **同一套精灵可拼出任意高度场**，不需要按邻居组合选图。

### 3. 坡 slope（v3 新增，60 个）

**命名** `slope_<MAT>_<dir>_b<L>`：`MAT ∈ GRASS / ROCK / SNOW`（DIRT、SAND 不出坡）；`dir ∈ N / E / S / W` = **坡的抬升方向**，同时是抬升邻格的方位；`L = 0..4` = **低边所在高度级**（坡面从高度 L 线性升到 L+1）。JSON 每个坡精灵：`layer:"terrain", kind:"slope", material, baseLevel:L, topLevel:L+1, riseDir, heightLevel:L`，`materials[].slopes` 给出 `pattern/dirs/baseLevels/sprites`。

方向约定（与现有邻格屏幕偏移一致）：

| dir | 抬升方向 | 邻格偏移 (dc,dr) | 邻格中心相对本格（逻辑 px） | 含义 |
| --- | --- | --- | --- | --- |
| N | 朝后右上 | (0, −1) | (+32, −16) | 坡面向身后右上抬升，高边紧贴 N 邻格 |
| E | 右 | (+1, 0) | (+32, +16) | 向右抬升，高边紧贴 E 邻格 |
| S | 前左下 | (0, +1) | (−32, +16) | 向前左下抬升，自带高墙正对相机 |
| W | 左 | (−1, 0) | (−32, −16) | 向左抬升，高边紧贴 W 邻格 |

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

高边与高邻格对齐：以 rise-N 为例，坡的 顶/右 顶点 = `(0,−32−Lk)`、`(32,−16−Lk)`，恰好等于 N 邻格（中心偏移 (+32,−16)）的 `h_{L+1}` 顶面菱形左顶点 `(−32,0)` / 下顶点 `(0,+16)` 再抬升 `(L+1)k` 后的屏幕位置 → 坡顶高边与高邻格前缘逐像素重合（E/W/S 同理，旋转对称）。低边与 L 级平铺菱形对应边重合。

**自带完整峭壁**（从地面线画满，和柱体一样不需邻格补墙）：

- 朝相机的两面：**SE (+x) 面 shade 0.74**（地面线 右顶点(32,0) → 底顶点(0,16)），**SW (+z) 面 shade 1.0**（地面线 左顶点(−32,0) → 底顶点(0,16)）；顶缘 = 斜顶面对应边的两个端点。
- 各方向两面墙的顶缘形状（hSE(z) / hSW(x)，z、x 为格内局部坐标 −0.5..+0.5）：

| dir | SE (+x, 0.74) 顶缘 | SW (+z, 1.0) 顶缘 |
| --- | --- | --- |
| N | 楔形：后端 L+1 → 前端 L（右高底低） | 齐平：L（低边侧，与 L 级柱体同） |
| E | 满高矩形：L+1 | 楔形：左 L → 右 L+1 |
| S | 楔形：后端 L → 前端 L+1 | 满高矩形：L+1 |
| W | 齐平：L | 楔形：左 L+1 → 右 L |

- 顶面纹理：同一周期俯视纹理按斜面做仿射反解取样（`(qx,qz)` = 屏幕像素反投影到格内平面坐标），明度按像素处局部高度在 `HEIGHT_TINT[L] .. HEIGHT_TINT[L+1]` 间线性插值；靠前两边（S→E、W→S）内侧 1.6px 压暗 ×0.84；墙底 2px 压暗 ×0.84，顶缘材质唇同柱体（厚 `LIP_DEPTH + 噪声`），ROCK 带裂纹。

**拼接约定（JSON `notes` 同款）**：坡格数据 `lvl = L`（低边高度）、`slope = dir`；要求抬升方向邻格 `(col+dc, row+dr)` 的 `lvl = L+1`、非水/非路/非虚空/非坡（`slope = 0`）、材质与坡同材质（雪线处 `ROCK ↔ SNOW` 互通，即 GRASS 坡只能接 GRASS 高邻格）。行优先绘制下：**N/W 抬升的坡顶紧贴后方高邻格**（其高边与高邻格前缘重合，坡自身不遮挡高邻格）；**S/E 抬升的坡前面自带可见墙**（低边侧墙与柱体同高，抬升侧补齐楔形/矩形墙至 L+1）。同材质、同等级、同方向的相邻坡可并排成宽带；相邻坡方向/等级/材质不同视为冲突（非法）。水/路/沙/泥/虚空无坡。

### 4. 水与道路

- `water_0..3`：4 帧循环（约 4 fps），俯视菱形水面 + 波纹高光。
- `road_0..15`：16 向自动拼接，4 位连接掩码 bit0=N bit1=E bit2=S bit3=W（`connectMask` / `connects`）；无缝、出界方向不画横向路缘。**道路仅用于高度 0**。

### 5. 物件层（`layer: "object"`，11 个）

`pine_s / pine_m / pine_l`、`oak_a / oak_b / oak_s`、`bush_a / bush_b`、`boulder_a / boulder_b`、`pebbles`。v3 中物件精灵同样占 128×288 格、锚点 `(64,256)`（根部落在锚点上，下方留白）。

- 不烘进地形：同一格可以是「草地 + 高度 4 + 一棵松树」，树只是叠在上面的独立精灵，像建筑一样可放可移（砍伐、占地、建造交给上层玩法）。
- 渲染建议：物件实例位置 = 地块顶面中心（地面中心 + 世界竖直高度：普通格 `L × heightStepWorld`，坡格 `(L+0.5) × heightStepWorld`）+ 相机上向 × `ANCHOR_LIFT`（`0.875√2 ≈ 1.2374` 世界单位 = 56 逻辑 px，脚底到 128×288 精灵中心的距离），再沿**朝相机方向**偏移 `OBJ_EPS = 0.035`（同格第 2 件 ×1.6），即可稳定压在同格地形之上而不穿模。高度/坡状态变化时需同步重算该格物件的竖直位置。程序化生成的物件不放坡格。

## 演示页 `tactical_grid_sprites.html`（v3）

- 单文件：图集以 base64 内嵌在独立 `<script>`，脚本与元数据全部内联；three.js 走原版同一 importmap（unpkg `three@0.160.0`，首次打开需联网）。`<title>` = `TACTICAL GRID // TERRAIN v3`，底栏 `BUILD 0.8.0`。
- 渲染：地形一个 `InstancedMesh` + `ShaderMaterial`（`aCell` → 8×18 图集格，`alpha < 0.5` discard）；物件层另一个 `InstancedMesh` 共用材质。整屏 2 次 draw call（悬停框显示时 3 次），117,532 三角形（49,152 地形格 + 9,614 物件，各 2 三角形）。
- 侧栏：`HEIGHT STEP 0.41 u · LV 0–5`、`ATLAS 8×18 · 137 SPR`、`SPRITE CELL 128 × 288`、MAP DATA 新增 `SLOPE` 行（当前坡格数，编辑后实时更新）；MATERIALS 图例 **7 项**：草地 / 水域 / 岩石 / 道路 / 沙地 / 泥土 / 雪地（JSON `materials` 仍含 `VOID` id 0 共 8 条，图例不列虚空；缩略图取各材质平铺精灵的底部菱形区）。
- 程序化 256×192 地图（固定种子，可复现）`generateMap()`：
  1. **高度场**：`0.52 × fBm(1337)` + `0.48 × ridged(4242)`（`1−|2·fbm−1|`）归一化；按分位阈值切 LV0..LV5（水 10.5% 以下 → 湖；LV1 上 37.5%、LV2 上 22.5%、LV3 上 12.5%、LV4 上 5.5%、LV5 上 1.5%）；再 2 遍 3×3 多数平滑去 1 格噪点。
  2. **湖泊/河流**：低地 10.5% 分位以下为湖；另有一条沿谷地的河（沿曲线窗口 ±7 列内选 raw 最低列，仅当窗口最低处 ≤ LV2 阈值时才刻，不爬山）。
  3. **沙滩**：水边 1 圈必选 + 外圈 42% 随机；泛洪填 ≤6 格沙内小孔；去孤立沙格。
  4. **材质**：雪线 `L + (snowN−0.5)×1.9 + (bias−0.5)×0.6 > 3.75` 或 `L = 5` → SNOW（LV5 全雪、LV4 约 92% 雪 + 8% 岩石出露）；`L ≥ 3` 或 `rockN > 0.70 − 0.035L` 或陡坡（4 邻高差 ≥2 且 L≥1 且 rockN>0.46）→ ROCK；LV3 紧邻 LV4+ 的草地强制 ROCK（雪线下方岩石带）；`moist < 0.372 且 L ≤ 1` → DIRT；其余 GRASS；小连通域清理（ROCK<10 与 DIRT<14 → GRASS，SNOW<12 → ROCK）；LV2 紧邻 LV3 岩石的草格改为 ROCK（山脚岩石裙，让 LV2→LV3 的坡为 ROCK 材质）。
  5. **道路**：13 对航点（先吸附到 lvl ≤1 非水格）用 4 邻 A* 连接，代价 = 步长 1 + 高度惩罚 `[0, 2.5, 7, 26, 900, 3000]`（LV0..LV5）+ 水 +45 + 入水/雪 +6 + 上坡差×1.2 + 坡 +30；已修路段代价 0.35 使后修的路并入既有主干；航点十字扩容；所有路格 `mat=ROAD, lvl=0`（在台地中形成切沟），并清理其上坡。
  6. **坡**：材质 ∈ {GRASS, ROCK, SNOW}、L ∈ 0..4、4 邻中恰有 1 个更高邻格且其 `lvl = L+1`、材质兼容（同材质或 ROCK↔SNOW）、按 `hash < [0.62, 0.66, 0.62, 0.52, 0.46][L]` 决定是否放坡；放坡后立即用 `slopeValidAt()` 校验（含相邻坡冲突），最后再全量校验一遍。
  7. **物件**：按海拔分带——低地 GRASS/DIRT（L≤1）阔叶/松按湿度混合 + 灌木/碎石；中山 GRASS（L2/L3）松为主 + 灌木/碎石；ROCK 巨石/碎石；SNOW 稀疏巨石/碎石；DIRT 碎石；SAND 偶有巨石；坡格不放。
- 交互与拾取：
  - `pickTile()` 对候选格（7×7 窗口，覆盖 LV5 顶面投影最大 ~2.5 格偏移）的顶面（水平面或**斜坡面**，射线与 `y = HS·(L+0.5) + bx·Δx + bz·Δz` 求交）与朝前两面峭壁（顶缘高度 `hSE(z)` / `hSW(x)` 随坡线性变化）做解析求交，取最小 t。
  - 悬停高亮框：普通格水平放 `y = lvl·step + 0.03`；**坡格为贴合坡面的倾斜四边形**（四角取坡面四角局部高度 + 0.03，`hoverBox.position.y = 0`）。
  - TARGET 读数：普通格 `LV L · x.xx u`；**坡格 `LV L→L+1 · 坡↑N/E/S/W`**（橙色）；水/路/虚空不提坡。`pointerleave` 清空并复位颜色（触摸抬起不清，保持点选读数）。
  - `setTile(col,row,material,level,variant,slopeDir)`：兼容 v2 旧签名；`elevatable` 材质钳制 `0..MAX_LEVEL`（非可抬升固定 0）；不传 `slopeDir` 视为普通格（清掉旧坡）；传 `slopeDir`（0..4）且材质 ∈ SLOPE_MATS、`level < 5` 时写入并校验。随后刷新本格 + 四邻的精灵顶点数据（fringe、道路掩码、坡合法性自动清除：邻格高度/材质/坡/水/路变化使 `slopeValidAt` 失败即清坡）、重锚物件、更新小地图与 SLOPE 计数。
  - `setSlope(col,row,dir)`：0 = 清坡，1..4 = N/E/S/W；合法才写入并返回 `true`，否则还原并返回 `false`。
  - 小地图：材质本色 × 高度明度（`MM_F = [0.86,1.0,1.16,1.32,1.46,1.62]`，支持小数等级插值）；**SNOW 用蓝白渐变** `(158,188,220) → (228,242,252)`；**坡格取 `L` 与 `L+1` 中间明度**（`L+0.5`）；水 `[40,96,140]`、虚空 `[18,20,26]`。
  - 其他：小地图点击/拖动平移；边缘滚动；`R` 复位；`F` 全屏；手机端方向盘。
- 控制台：`window.__TACTICAL = { MAP, MAT, SPR, camera, panTarget, updateCamera, setTile, cellArray, waterInstances, objects, pickTile, placeHover, updateTargetReadout, renderer, scene, slope, setSlope, slopeValidAt, cellForTile, hoverBox, hoverGeo, mmColor, mmTileRGB, SLOPE_MATS, SLOPE_DIR_NAMES, centerLevel, slopeTopRel, slopeWallXRel, slopeWallZRel, MAX_LEVEL, HEIGHT_STEP, ATLAS_COLS, ATLAS_ROWS, CELL_PX, CELL_PY, SPRITE_H, ANCHOR_LIFT }`；`MAP` 新增 `slope: Uint8Array(49152)`（0=无，1..4=N/E/S/W，格 `lvl` 即低边 L）。

## 重新生成 / 截图

```bash
cd terrain-sprites
python3 tools/gen_terrain_atlas.py      # 写 build/ 五件（atlas / json / labeled / preview / preview_2x）
python3 tools/build_demo_html.py        # 重建 tactical_grid_sprites.html
python3 tools/shot_demo.py              # 批量重拍 shots/demo_*.png（7 张）
python3 tools/shot_original.py          # 重拍 shots/original.png（原版对照）
# 单张：python3 tools/shot_demo.py shots/out.png ["pan_x,pan_z"] ["col,row"]
```

依赖：Python 3.12 + numpy + Pillow（生成器），playwright + chromium（截图）。无头用 `--use-gl=swiftshader`（帧率 1–2 fps 属正常，真实 GPU 不限）。

## 当前演示地图统计（固定种子与参数，v3）

| 项 | 数值 |
| --- | --- |
| 地块 | 256×192 = 49,152 |
| 材质 | 草地 30,285 · 水 5,579 · 岩石 6,041 · 雪 2,527 · 沙 1,888 · 泥 1,854 · 道路 978 |
| 高度 LV0..LV5 | 30,967 (63.0%) · 7,323 (14.9%) · 4,781 (9.7%) · 3,404 (6.9%) · 1,976 (4.0%) · 701 (1.4%) |
| 坡 | 1,755 格（L0 567 · L1 548 · L2 341 · L3 232 · L4 67；草 1,056 · 岩 640 · 雪 59） |
| 物件 | 9,614 个：松 4,532（m 1,929 / s 1,418 / l 1,185）· 阔叶 3,255（a 1,354 / b 1,187 / s 714）· 灌木 1,221 · 碎石 267 · 巨石 339 |
| 雪 | LV5 701 格全雪；LV4 1,976 格中 1,826 格雪（92%）+ 150 格岩石出露 |
| 道路 | 978 格，单一连通网络（A* 主干 + 航点十字） |
| 图集 | 1024×5184，137 精灵（地形 126 + 物件 11），末 7 格空 |

## 截图（`shots/`）

| 文件 | 视角 / 内容 |
| --- | --- |
| `shots/demo_center.png` | 默认视角（tile 128,96）：湖岸/沙滩/泥地/草地的 fringe 自然衔接 + 切沟道路 |
| `shots/demo_junction.png` | 道路十字路口（tile 140,26）：A* 路网切沟 + 阶梯台地与草坡 |
| `shots/demo_highland.png` | 极高地形（tile 220,112）：LV5 雪峰 + 雪坡/岩坡/草坡群 + 雪线岩石出露 |
| `shots/demo_coast.png` | 大湖岸线（tile 135,113）：水→沙→草自然衔接 |
| `shots/demo_forest.png` | 低地混交林（tile 172,76）：松/阔叶/灌木 + 蜿蜒切沟道路 |
| `shots/demo_hover.png` | 悬停雪坡 `slope_SNOW_N_b4`：贴合坡面的倾斜高亮框 + TARGET `LV 4→5 · 坡↑N` |
| `shots/demo_slope.png` | 悬停岩坡 `slope_ROCK_N_b3`：ROCK 坡面/坡向读数 `LV 3→4 · 坡↑N` |
| `shots/original.png` | 原版 HTML 首屏（对照） |

## v2 → v3 变更

- **高度**：LV0..LV3 → **LV0..LV5**（每级仍 16 逻辑 px / 0.4082 世界单位，LV5 最高 2.041 世界单位）；单元格逻辑 64×96 → **64×144**（图集 128×192 → **128×288**），菱形仍贴底（`DY0=112`），锚点 `(32,128)` / atlas `(64,256)`；`HEIGHT_TINT` 扩到 6 级；`SPRITE_H = 2.25√2`、`ANCHOR_LIFT = 0.875√2`。
- **图集**：8×8（60 精灵）→ **8×18（137 精灵，1024×5184，末 7 格空）**；标注图 1662×8934、预览 16×12 两版（3× 2976×2496 / 2× 1984×1664）。
- **新材质 SNOW**（id 7，雪地）：flat f0..f3 + 柱体 h1..h5 + 20 个坡；GRASS/ROCK/SNOW 各 h1..h5；DEMO 的 MAT / MAT_INFO / 7 项图例 / 小地图蓝白配色同步。
- **新精灵族「坡」**：`slope_<MAT>_<dir>_b<L>` 共 60 个（GRASS/ROCK/SNOW × N/E/S/W × L0..4）；斜顶面仿射取样 + tint 插值、自带 SE/SW 完整峭壁、四方向四角公式见上；JSON 新增 `slope` 元信息块与每精灵 `kind:"slope"` 字段，`notes` 写清拼接约定。
- **演示页**：`MAP.slope`、`cellForTile` 坡分支、斜坡/峭壁解析拾取（7×7 候选窗）、坡格倾斜悬停框、`LV L→L+1 · 坡↑D` 读数、`setTile(...,slopeDir)` / `setSlope` / `slopeValidAt`、小地图坡格中间明度、SLOPE 统计行、BUILD 0.8.0。
- **程序化生成**：fBm + ridged 山脉（LV0..LV5 分布 63/14.9/9.7/6.9/4.0/1.4%）、湖 + 谷地河、沙滩沿用、雪线 + 高海拔/陡坡岩石 + 山脚岩石裙、连通域清理、A* 道路（高度/水/坡惩罚，避开 LV4/LV5，并入主干）、60% 左右的台阶候选放坡（1,755 格）、海拔分带物件（9,614）。
- **回归修复（v3 开发中）**：坡顶面仿射反解的常数项漏加 `k·(L+0.5)`（导致坡顶面采样错位/空洞）已修复；LV2→LV3 因 GRASS→ROCK 不兼容导致 LV2 坡仅 40 个 → 增加山脚岩石裙后 341 个；A* 后修道路与先修道路并排重复 → 已修路段代价 0.35 后路网收敛为单连通主干（道路 1,291 → 978 格）。