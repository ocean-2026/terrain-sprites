# TACTICAL GRID // TERRAIN SPRITES v2

为 `tactical_grid_original.html`（TACTICAL GRID // FUI, BUILD 0.5.2，Three.js 正交相机 ISO 2:1）制作的程序化等距地形精灵图集与配套演示页。

**v2 模型：地形 = 材质 × 高度等级；树木/灌木/巨石是独立物件层，不烘进地形格。** 同一套精灵按行优先顺序直接叠放即可拼出任意高度场，地块之间靠不规则搭接边缘与台地峭壁自然衔接。

## 目录

| 路径 | 说明 |
| --- | --- |
| `tactical_grid_original.html` | 用户原版（未改动，留作对照） |
| `tactical_grid_sprites.html` | v2 单文件演示页（内嵌 base64 图集与脚本；three.js 与原版一样走 unpkg importmap，首次打开需联网） |
| `build/terrain_atlas.png` | 图集本体：1024×1536 RGBA 透明底，8 列 × 8 行（60 个精灵，末 4 格空） |
| `build/terrain_atlas.json` | 元数据：尺寸/锚点/高度步长/材质表/物件表/逐精灵条目 |
| `build/terrain_atlas_labeled.png` | 标注浏览版（每格名称 + 材质/高度/fringe/mask 说明） |
| `build/terrain_map_preview.png` / `_2x.png` | 14×12 示例场景拼接预览（湖/沙滩/三级台地/道路/物件） |
| `shots/` | 演示页与示例场景运行截图 |
| `tools/gen_terrain_atlas.py` | 图集生成器（纯程序化，固定种子，可逐字节复现） |
| `tools/demo_script.js` / `tools/build_demo_html.py` | 演示页脚本与单文件构建脚本 |
| `tools/shot_demo.py` / `tools/shot_original.py` | Playwright 无头截图脚本 |
| `tools/archive/` | v1（8×5、把森林/山地烘进格）旧版脚本，仅供对照 |
| `tools/proto_mountain.py` / `proto_mountain2.py` | 早期台地/山体绘制原型（开发留档，不参与构建） |

## 投影与规格

- 逻辑菱形 64×32（2:1），逻辑单元格 64×96；**2× 导出** → 图集格 128×192，菱形 128×64。
- 与 three.js `OrthographicCamera` pitch 30° / yaw 45°、`PX_PER_UNIT = 73.2` 对应；`worldUnitsPerLogicalPx = 0.022097`（= √2/64）。
- 锚点 `(64, 160)`（单元格像素）= 脚下菱形中心；`footprint` 在 `terrain_atlas.json` 中为图集绝对坐标，在 `sprites[]` 中 `anchor` 为格内坐标（如 `64,160`）。
- 每个精灵占 128×192 格：脚底菱形贴齐单元格底边（`y=128..192`），上方空间留给抬升顶面/峭壁与树冠；物件精灵根部落在锚点上、下方留白。
- **高度步长**：每级在屏幕上抬升 16 逻辑 px = 32 图集 px = **0.4082 世界单位**（`heightStepWorld`）；高度级 0–3。

## 精灵类型（8 列 × 8 行）

| 行 | 内容 |
| --- | --- |
| 0 | `void`, `grass_f0..f3`, `sand_f0..f2` |
| 1 | `sand_f3`, `dirt_f0..f3`, `rock_f0..f2` |
| 2 | `rock_f3`, `grass_h1..h3`, `dirt_h1..h3`, `sand_h1` |
| 3 | `sand_h2`, `sand_h3`, `rock_h1..h3`, `water_0..2` |
| 4 | `water_3`, `road_0..6` |
| 5 | `road_7..14` |
| 6 | `road_15`, `pine_s`, `pine_m`, `pine_l`, `oak_a`, `oak_b`, `oak_s`, `bush_a` |
| 7 | `bush_b`, `boulder_a`, `boulder_b`, `pebbles`（末 4 格空） |

### 1. 平铺材质（高度 0）

`GRASS / DIRT / ROCK / SAND` 各 4 个边缘搭接变体 `*_f0..f3`，全部是同一个 64×64 周期俯视纹理在菱形内的裁切（`f0` 无搭接，`f1..f3` 分别带 N / W / N+W fringe）：

- `fringeMask`：bit0=1 → **N 邻**（`col, row-1`，画在身后右上）材质或高度与本格不同；bit1=1 → **W 邻**（`col-1, row`，身后左上）不同。
- fringe 沿对应的上右（NE）/ 上左（NW）边向菱形**身后溢出约 0.3–6.5 px（中位约 2 px）的不规则锯齿**，颜色由同一周期纹理在菱形外续采样得到，所以与邻格底色无缝；溢出轮廓 1px 压暗 ×0.78。
- 行优先（row 升序、col 升序）绘制时，E/S 邻格天然后画，边界由它们自己的 fringe 负责 —— 因此每格只需看 N、W 两个邻居。
- 每格只有 2 bit 状态（4 个精灵），没有 16 向组合爆炸。

### 2. 抬升台地（高度 1–3）

`grass / dirt / sand / rock` 各 `_h1 _h2 _h3`：抬升后的顶面（同一俯视纹理上移 16/32/48 逻辑 px）+ 向下延伸到基底的两面峭壁（只画朝前的 SE、SW 面）。

- 顶面按高度级略微提亮（×1.06 / ×1.12 / ×1.18，`HEIGHT_TINT`），俯视时高度级一眼可辨；峭壁不参与提亮。
- 前两面峭壁：SE 面 shade 0.74、SW 面 1.0；墙色由 `WALL_PAL` 分层 + 8/16 格噪声沿深度取样；顶缘有「材质唇」——草 4px（深草绿）、其余 2px，厚度随噪声起伏；底部 2px 压暗；ROCK 带竖向裂纹。
- 墙体画满整个抬升高度（最高 48 逻辑 px），前方更高或同高的 E/S 邻格后绘制时自然遮住多余部分 —— **同一套精灵可拼出任意高度场**，不需要按邻居组合选图。

### 3. 水与道路

- `water_0..3`：4 帧循环（约 4 fps），俯视菱形水面 + 波纹高光。
- `road_0..15`：16 向自动拼接，4 位连接掩码 bit0=N bit1=E bit2=S bit3=W（`connectMask` / `connects`）；无缝、出界方向不画横向路缘。**道路仅用于高度 0**。

### 4. 物件层（`layer: "object"`，11 个）

`pine_s / pine_m / pine_l`、`oak_a / oak_b / oak_s`、`bush_a / bush_b`、`boulder_a / boulder_b`、`pebbles`。

- 不烘进地形：同一格可以是「草地 + 高度 2 + 一棵松树」，树只是叠在上面的独立精灵，像建筑一样可放可移（砍伐、占地、建造交给上层玩法）。
- 锚点同为脚下菱形中心 `(64, 160)`；树干/根部落在锚点上。
- 渲染建议：物件实例位置 = 地块顶面中心（地面中心 + 世界竖直高度 `L × heightStepWorld`）+ 相机上向 × √2/2，再沿**朝相机方向**偏移 0.03–0.07 世界单位（同格第 2 件更深），即可稳定压在同格地形之上而不穿模。高度变化时需同步重算该格物件的竖直位置。

## 演示页 `tactical_grid_sprites.html`

- 单文件：图集以 base64 内嵌在独立 `<script>`，脚本与元数据全部内联；three.js 走原版同一 importmap（unpkg `three@0.160.0`，首次打开需联网）。
- 渲染：地形一个 `InstancedMesh` + `ShaderMaterial`（`aCell` → 8×8 图集格，`alpha < 0.5` discard）；物件层另一个 `InstancedMesh` 共用材质。整屏 2 次 draw call（悬停框显示时 3 次），117,032 三角形。
- 程序化 256×192 地图（固定种子，可复现）：
  - 高度场 fBm 阈值分 3 级台地 + 2 遍 3×3 高度平滑（去 1 格噪点）；
  - 湖泊、河流、沙滩环（9 邻内伪随机变窄 + 泛洪填 ≤6 格小孔 + 去孤立沙格）；
  - 材质：越高越易出露岩石；低海拔湿润区为泥土；其余草地；小连通域清理；
  - 道路按航点连线（4 邻阶梯），路格高度归 0，在台地中形成切沟；
  - 物件按森林噪声撒在草地上（松/阔叶按湿度混合，另灌木、岩石区巨石/碎石、泥土碎石、沙滩偶有巨石）。
- 交互：悬停高亮菱形框 + 右侧 TARGET 读数（COL / ROW / MATERIAL / HEIGHT LV·u / OBJECTS）；小地图点击/拖动平移；边缘滚动；`R` 复位；`F` 全屏；手机端方向盘（触摸点选后 TARGET 保持读数）。
- 控制台：`window.__TACTICAL = { MAP, MAT, SPR, camera, panTarget, updateCamera, setTile, cellArray, waterInstances, objects, pickTile, placeHover, updateTargetReadout, renderer, scene }`；`setTile(col,row,material,level,variant)` 会同步本格与四邻的 fringe、道路掩码、水帧表与小地图，并重锚该格物件（`WATER / ROAD / VOID` 固定高度 0）。鼠标悬停/点选按可见表面（顶面 + 抬升格朝前两面峭壁）解析求交拾取。

## 重新生成 / 截图

```bash
cd terrain-sprites
python3 tools/gen_terrain_atlas.py      # 写 build/ 五件
python3 tools/build_demo_html.py        # 重建 tactical_grid_sprites.html
python3 tools/shot_demo.py shots/demo_center.png ["x,z"] ["col,row"]   # pan 为世界坐标：x=col+0.5-128, z=row+0.5-96
```

依赖：Python 3.12 + numpy + Pillow（生成器），playwright + chromium（截图）。无头用 `--use-gl=swiftshader`，帧率约 1–2 fps 属正常（真实 GPU 不限）。

## 当前演示地图统计（固定参数）

| 项 | 数值 |
| --- | --- |
| 地块 | 256×192 = 49,152 |
| 材质 | 草地 25,971 · 水 14,124 · 岩石 4,128 · 沙 2,228 · 泥 1,652 · 道路 1,049 |
| 高度 | LV0 38,467 · LV1 7,617 · LV2 2,462 · LV3 606 |
| 物件 | 9,364 个（树/灌木/巨石/碎石） |
| 图集 | 1024×1536，60 精灵（地形 49 + 物件 11） |

## 截图

| 文件 | 视图 |
| --- | --- |
| `shots/demo_center.png` | 默认视角：草地台地 + 道路切沟 + 岩石台地 + 泥地 |
| `shots/demo_junction.png` | 道路交叉口切沟 + 泥土高原 |
| `shots/demo_highland.png` | 高处台地边缘与崖壁 |
| `shots/demo_coast.png` | 湖岸：草地→沙→水→沙→岩石，边缘搭接 |
| `shots/demo_forest.png` | 森林 + 湖岸 + 道路，物件层 |
| `shots/demo_hover.png` | 悬停高亮框 + TARGET 读数 |
| `shots/original.png` | 原版 HTML 首屏（对照） |

## v1 → v2 变更

- v1：8×5 图集 40 精灵，森林/山地手绘成整格；v2 按用户反馈重做。
- v2：8×8 图集 60 精灵；地形只分材质 × 高度（0–3），树木等成为独立物件层；平铺材质带自然搭接边缘；台地以抬升柱体 + 峭壁 + 顶面提亮表达高度。