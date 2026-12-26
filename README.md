# TACTICAL GRID // TERRAIN SPRITES v6

为 `tactical_grid_original.html`（TACTICAL GRID // FUI, BUILD 0.5.2，Three.js 正交相机 ISO 2:1）制作的程序化等距地形精灵图集与配套演示页。

## 游戏入口 · 首页界面 `tactical_grid_home.html`（指挥中心 · HOME）

> 2026-12-24 新增。首页设计稿 + 可交互原型，对应 `tactical_grid_v3.html`（UNITS v3.5）的启动入口；单文件自包含，仅字体走 `miaoda.feishu.cn` 镜像，不依赖 three.js。

- **视觉**：沿用 v3 的 FUI 变量（`#020a0f` / `#00e5ff` / `#ff8a3d` / 面板四角括号）。背景是与 terrain v6 同源 fbm 噪声程序化渲染的 256×192 等距地形（草 / 林 / 沙 / 岩 / 雪 / 水 + 高度壁面，离屏一次渲染后逐帧漂移），叠加雷达扫线、12 个脉冲光点、选中格虚线框 `GRID 127,105` 与标签。
- **结构**：顶栏（品牌 / `BUILD 3.1.0` / `UNITS v3.5` / FPS / 实时时钟）→ 左侧主视觉（`TACTICAL` 实心发光 + `GRID` 描边 + 橙色光标、中文副标「战术网格」、定位句）与 5 项主菜单（01 进入战区 / 02 继续行动 / 03 蓝图数据库 / 04 系统设置 / 05 退出指挥中心）→ 右栏三张情报卡（SECTOR MAP 小地图、TELEMETRY 遥测、DISPATCH 行动日志）→ 底栏状态条。
- **交互（全部可点）**：`进入战区` 播部署序列日志 + 进度条 → `SECTOR-7G READY` 三步上手并写入自动存档（localStorage），此后 `继续行动` 走存档恢复序列；`蓝图数据库` 右侧抽屉列 4 建筑 + 载具 / 防御空态（对应 v3.5 右栏「⚙ 载具 / ◈ 防御」页签）；`系统设置` 抽屉的扫描线 / 背景动效 / 辉光三个开关真实生效并持久化（音效为占位项）；`退出指挥中心` 确认框 → `SESSION TERMINATED` 屏，点击重新接入。键盘 `↑ ↓ / W S` 选择、`Enter` 确认、`1–5` 直选、`Esc` 返回；小地图悬停读 `COORD`。
- **适配**：1440×900、1280×720（矮屏自动收起一行读数与第 5 条日志，面板不截断）、390×844 单列滚动；`prefers-reduced-motion` 自动停动效。
- **验证**：Playwright 全流程断言（键盘导航、部署 / 存档、抽屉、设置开关落类、退出 → 终止 → 恢复、小地图坐标）0 console error；截图 `shots/home_1440.png`、`home_1280x720.png`、`home_mobile.png`、`home_boot.png`、`home_ready.png`、`home_resume.png`、`home_blueprints.png`、`home_settings.png`、`home_dialog.png`、`home_dead.png`。
- **在线预览（豆包 html）**：https://4msum3n2hhgn2.doubao.link/app/app_17mm3hr8qu4

**v6 模型 = v5 模型 + 一个「图案层次」维度：每种风格再出 1~4 种不同图案组合（`variant` 变体）**——平地 5 材质 × 3 风格各 4 变体、柱体各 2 变体、水面 3 风格各 2 变体、覆雪平地/柱体 ROCK 4 变体（薄雪斑/疏斑露岩/整片厚雪·零星露岩/大块露岩）与 GRASS/DIRT 3 变体、潮湿 s1 两风格各 3 变体；坡 / 道路 / 合并积水 / 物件 / void 仍只有 1 种。变体只重排图案（同调色板、同元素、新 seed / 新雪场参数 / 新露岩尺度），**不改轮廓、不改 alpha、不改锚点**（416 个新变体的 alpha 通道与各自 v0 逐像素相同）。**选择规则是纯位置函数 `variantAt(c,r,n)`（逐格哈希 + 左/上邻微调）**：同一张雪原/草地/水面里，相邻格自动错开不同图案，不再整片同一张图逐格复制。**同时并入 v5 审美评审（6.5/10）的修订（契约 R1）**：覆雪岩石露岩对比柔化 + 4 变体露岩形态各异（R1.3）、连通水面接缝去近白勾边（R1.2）、潮湿泥土湿斑去拱形/鱼鳞重复并加密到 3 变体（R1.4）、三叶草白花密度 −25%（R1.5）。v5 的全部能力（style 多风格、邻接感知 Voronoi 风格分区、积水合并掩码、LV0..LV5、60 坡、覆雪、物件、setter 刷新、小地图、手机端）零回归：**v5 的 406 个同名精灵在 v6 中全部为 variant 0；其中 235 个与 `ref_v5` 逐像素一致，另 171 个因 R1 审美修订而变化并列入白名单**（`verify/v6_changed_vs_v5.json`：seam 96 / snowcast 54 / pond1 12 / grassflower 9，白名单外差异 0）。

**v6 快照**：**822 精灵**，**32 列 × 26 行 = 832 格（末 10 格透明）**，图集 **4096×7488** RGBA（单格 128×288，任一边 ≤ 8192，兼容 swiftshader）；JSON `version: "6.0.0"`（每个精灵新增 `variant` / `variantName`，顶层新增 `variants` 块，`materials[].sprites` 叶子改为按变体分层）；演示页 `TACTICAL GRID // TERRAIN v6` / `BUILD 1.1.0`（`ATLAS 32×26 · 822 SPR`，新增 `VARIANTS` 统计行，TARGET 读数追加变体名）。相对 v5（406 精灵）：+180 平地（5 材质 × 3 风格 × 3 新变体 × 4 fringe = 180）、+50 柱体（5 材质 × 5 级 × 2 风格 × 1 新变体）、+12 水面（3 风格 × 4 帧 × 1 新变体）、+56 覆雪平地（GRASS/DIRT 各 2 新变体 × 2 风格 × 4 fringe = 32；ROCK 3 新变体 × 2 风格 × 4 fringe = 24）、+70 覆雪柱体（GRASS/DIRT 各 2 新变体 × 2 风格 × 5 级 = 40；ROCK 3 新变体 × 2 风格 × 5 级 = 30）、+48 潮湿 s1（3 材质 × 2 风格 × 4 fringe × 2 新变体）→ 180 + 50 + 12 + 56 + 70 + 48 = 416 新精灵 → 406 + 416 = **822**。按变体层计：variant 0 = 406、variant 1 = 200、variant 2 = 138、variant 3 = 78。

## 目录

| 路径 | 说明 |
| --- | --- |
| `DESIGN_STYLE.md` | **建筑与单位设计风格指南**：色板 / 阵营色位 / 体素 rig 与等距渲染规格 / 逐座建筑与 9 台载具清单 / 折叠展开与光标交互风格（截至 v3.20.0） |
| `tactical_grid_original.html` | 用户原版（未改动，留作对照） |
| `tactical_grid_sprites.html` | v6 单文件演示页（内嵌 base64 图集与脚本；three.js 与原版一样走 unpkg importmap，首次打开需联网） |
| `build/terrain_atlas.png` | 图集本体：4096×7488 RGBA 透明底，32 列 × 26 行（822 个精灵，末 10 格空）；MD5 `2a7d7b2e6914b9a7080065697f38b0bc`（2,347,132 B） |
| `build/terrain_atlas.json` | 元数据（6.0.0）：尺寸/锚点/高度等级/高度明度/坡/cover 块（含 `pond.merge`）/**`styles` 块**/**`variants` 块**/材质表（`sprites` 变体分层结构）/物件表/逐精灵条目（含 `style`/`styleName`/`variant`/`variantName`）/notes；MD5 `1b42bff0ef19220dac65dad42338c739`（569,427 B） |
| `build/terrain_atlas_labeled.png` | 标注浏览版（每格名称 `·v<k>` + 材质/高度/fringe/坡向/积水状态/风格说明） |
| `build/terrain_map_preview.png` / `_2x.png` | 16×12 示例场景拼接预览（v6 规则：`styleAt` + `pondMaskAt` + `variantAt`，标注图同规则），3× 与 2× 两版 |
| `shots/` | 演示页与示例场景截图（v6 重拍 10 张 `demo_*.png` + **新增 `demo_snowrock_variants.png`（覆雪岩石 4 图案并现）、`demo_variants.png`（多族变体并现）** + `original.png`） |
| `tools/gen_terrain_atlas.py` | v6 图集生成器（纯程序化，固定种子，约 8 s，可逐字节复现；含 Python 版 `styleAt`/`pondMaskAt`/`variantAt` 镜像供预览/标注图） |
| `tools/demo_script.js` / `tools/build_demo_html.py` | 演示页脚本（v6）与单文件构建脚本 |
| `tools/shot_demo.py` / `tools/shot_original.py` | Playwright 无头截图脚本（`shot_demo.py` 无参数 = 批量重拍 12 张 `shots/demo_*.png`：8 张固定视角 + `demo_styles` / `demo_pondmerge` / `demo_snowrock_variants` / `demo_variants` 四张自动选景） |
| `tools/archive/` | 旧版脚本归档：`*_v1.*` … `*_v4.*`、**`*_v5.*`**（`gen_terrain_atlas_v5.py`、`demo_script_v5.js`、`build_demo_html_v5.py`、`shot_demo_v5.py`、`README_v5.md`） |
| `tools/proto_mountain.py` / `proto_mountain2.py` | 早期台地/山体绘制原型（开发留档，不参与构建） |
| `verify/` | v6 回归套件与结果：`final_verify_v6.py`（v6 全量回归）、`offline_check_v6.py`（离线断言，可单独运行）、`v6rules.py`（v6 样式/积水/变体规则的 Python 逐位镜像）、`v6_changed_vs_v5.json`（v0 差异白名单 171 条）、`ref_v5/`（v5 最终图集与 JSON 参考副本，v0 冻结对照）、`final_verify_v6_results.json`、`final_verify_v6.log`、`offline_results_v6.json`；历史存档：`archive_v5/`（v5 全套 verify 脚本/结果 + `ref_v4/`）、`archive_v4/`，以及顶层保留的 `final_verify_v5.py` 等 v5 文件 |

## 投影与规格（与 v5 相同）

- 逻辑菱形 64×32（2:1）；**逻辑单元格 64×144**；**2× 导出** → 图集格 **128×288**，菱形 128×64。
- 菱形贴齐单元格底部：`DY0 = 112` 逻辑 px（atlas 224）；锚点（脚下菱形中心）= 逻辑 `(32,128)` / atlas `(64,256)`。
- `footprint` 在 `terrain_atlas.json` 中为图集绝对坐标（`x = col*128, y = row*288 + 224, w = 128, h = 64`）；`sprites[]` 中 `anchor` 为格内坐标 `(64,256)`。
- 与 three.js `OrthographicCamera` pitch 30° / yaw 45°、`PX_PER_UNIT = 73.2` 对应；`worldUnitsPerLogicalPx = 0.022097`（= √2/64）。
- **高度步长**：每级在屏幕上抬升 16 逻辑 px = 32 图集 px = **0.4082 世界单位**（`heightStepWorld`）；高度级 **0–5**，LV5 抬升 80 逻辑 px = **2.041 世界单位**。
- `heightLevels`（JSON）：`LV0..LV5` → `liftLogicalPx 0/16/32/48/64/80`，`liftPx 0/32/64/96/128/160`，`elevationWorld 0/0.4082/0.8164/1.2246/1.6328/2.041`；高度明度 `HEIGHT_TINT`：`1.00 / 1.05 / 1.10 / 1.15 / 1.20 / 1.26`。
- 精灵最大高度：LV5 柱体顶面最高到锚点上方 `32+80 = 112` 逻辑 px → 单元格 144 高可容纳（顶部留 32 逻辑 px 余量）。
- **v6 图集尺寸**：32 列 × 26 行 × (128×288) = **4096×7488**；`spriteCount: 822`、`emptyCells: 10`（row 25 的 col 22..31 透明）。

## 精灵清单（822 = 32 列 × 26 行 = 832 格，末 10 格透明）

命名：v0 = v5 原名（不加后缀）；v1.. = 原名加 `_v<k>`（如 `grass_f0_v2`、`snowcover_rock_h3_v1`、`water_st1_f0_v1`、`pond_dirt_st1_s1_f2_v2`）。

| # | 族 | 命名（v0；变体追加 `_v1..`） | 变体数 n | 个数 |
|---|---|---|---|---|
| 1 | void | `void` | 1 | 1 |
| 2 | 平地 flat（5 材质 × 3 风格 × 4 fringe × 4 变体） | `<mat>_f0..f3` / `<mat>_st1_f0..f3` / `<mat>_st2_f0..f3`（mat = grass/dirt/rock/sand/snow） | **4** | 240 |
| 3 | 柱体 column（5 材质 × 5 级 × 2 风格 × 2 变体） | `<mat>_h1..h5` / `<mat>_st1_h1..h5` | **2** | 100 |
| 4 | 水面 water（3 风格 × 4 帧 × 2 变体） | `water_0..3` / `water_st1_f0..f3` / `water_st2_f0..f3` | **2** | 24 |
| 5 | 覆雪平地（3 材质 × 2 风格 × 4 fringe） | `snowcover_<mat>_f0..f3` / `snowcover_<mat>_st1_f0..f3`（mat = grass/dirt/rock） | **ROCK 4**；GRASS/DIRT 3 | 32 + 48 = 80 |
| 6 | 覆雪柱体（3 材质 × 2 风格 × 5 级） | `snowcover_<mat>_h1..h5` / `snowcover_<mat>_st1_h1..h5` | **ROCK 4**；GRASS/DIRT 3 | 40 + 60 = 100 |
| 7 | 潮湿 s1（3 材质 × 2 风格 × 4 fringe × 3 变体） | `pond_<MAT>_s1_f0..f3` / `pond_<MAT>_st1_s1_f0..f3`（MAT = GRASS/DIRT/SAND） | **3** | 72 |
| 8 | 坡 slope（GRASS/ROCK/SNOW × N/E/S/W × L0..4） | `slope_<MAT>_<dir>_b<L>` | 1 | 60 |
| 9 | 道路 road（16 掩码 × 2 风格） | `road_0..15` / `road_st1_0..15` | 1 | 32 |
| 10 | 合并浅积水 s2（3 材质 × 16 掩码） | `pond_<MAT>_s2_m0..m15` | 1（掩码即变体） | 48 |
| 11 | 合并积水 s3（3 材质 × 16 掩码） | `pond_<MAT>_s3_m0..m15` | 1（掩码即变体） | 48 |
| 12 | 物件（不变） | 11 普通 + 6 覆雪 = `pine_s/m/l`、`oak_a/b/s`、`bush_a/b`、`boulder_a/b`、`pebbles` + `pine_snow_s/m/l`、`bush_snow_a`、`boulder_snow_a/b` | 1 | 17 |
| | **合计** | | | **822** |

- 按变体层计（图集里实际存在的精灵数）：**v0 406 · v1 200 · v2 138 · v3 78**。按 style 计：style0 **454** / style1 **280** / style2 **88**。
- 材质表 `materials[].sprites` 结构（v6）：STRATA 5 材质为 `{flat:{s0:[[v0×4],[v1×4],[v2×4],[v3×4]], s1:[[...]×4], s2:[[...]×4]}, h:{s0:[[v0…×5],[v1…×5]], s1:[[...],[...]]}, snowcover:{flat:{s0:[[v0...],…],s1:[[...],…]}, h:{...}}, pond:{s1:{s0:[[v0..v2]×fringe], s1:[[...]]}, s2:{m0..m15}, s3:{m0..m15}}, slopes:{...原样...}}`；WATER 为 `{flat:{s0:[[v0×4],[v1×4]], s1:…, s2:…}}`；ROAD 为 `{flat:{s0:[road_0..15],s1:[road_st1_0..15]}}`（单变体保持 v5 原样）；VOID 为 `{any:"void"}`。
- 顶层 `variants` 块：`rule`（规则文字）、`scale: 1`、`salt: "0x76af31c3"`、`naming`、`counts`（`{flat:4, column:2, water:2, snowcoverFlat:{ROCK:4,GRASS:3,DIRT:3}, snowcoverColumn:{ROCK:4,GRASS:3,DIRT:3}, pondDamp:3, slope:1, road:1, pondMerged:1, object:1}`）、`names`（`generic:["","变式B","变式C","变式D"]` 与 `snowcoverFlat`/`snowcoverColumn` 每材质每风格的中文名表）。
- 顶层 `styles` 块与 v5 相同（每族风格数与中文名）。`notes` / `model` / `cover.pondLook` 已更新为 v6 规则（含 variant 说明、`SEAM_W=0.028`/`SEAM_BLEND=0.10` 新公式说明；旧的 406 / 16 列 / 2048 宽数字已清理）。

### 图集布局（行 → 精灵）

各族按行优先连续排布（每格 128×288）：

| 族 | 起止格（row,col） | 排列顺序 |
| --- | --- | --- |
| VOID（1） | (0,0) | `void` |
| FLAT（240） | (0,1) → (7,16) | 材质 grass → dirt → rock → sand → snow；每材质风格 s0 → s1 → s2；每风格 fringe f0 → f3；每个 fringe 后紧跟其变体：`<base>`, `<base>_v1`, `_v2`, `_v3` |
| COLUMN（100） | (7,17) → (10,20) | 材质 grass → dirt → rock → sand → snow；每材质 L1 → L5；每级 s0、s1；每个基名紧跟 `_v1` |
| SLOPE（60） | (10,21) → (12,16) | GRASS → ROCK → SNOW；每材质 N → E → S → W；每方向 b0 → b4 |
| WATER（24） | (12,17) → (13,8) | s0：`water_0..3`，`water_0_v1..water_3_v1`；s1：`water_st1_f0..f3`，`…_v1`；s2：`water_st2_f0..f3`，`…_v1` |
| ROAD（32） | (13,9) → (14,8) | `road_0..15`，`road_st1_0..15` |
| SNOWF（80） | (14,9) → (16,24) | 材质 grass → dirt → rock；每材质 fringe f0 → f3，每 fringe 内 s0、s1；每个基名紧跟其变体（grass/dirt：`_v1,_v2`；rock：`_v1,_v2,_v3`） |
| SNOWC（100） | (16,25) → (19,28) | 材质 grass → dirt → rock；每材质 L1 → L5，每级 s0、s1；每个基名紧跟其变体（同上） |
| POND1（72） | (19,29) → (22,4) | 材质 grass → dirt → sand；每材质 fringe f0 → f3，每 fringe 内 s0、st1；每个基名紧跟 `_v1,_v2` |
| MERGED（96） | (22,5) → (25,4) | GRASS s2 m0..15、DIRT s2、SAND s2、GRASS s3、DIRT s3、SAND s3 |
| OBJECT（17） | (25,5) → (25,21) | `pine_s`、`pine_m`、`pine_l`、`oak_a`、`oak_b`、`oak_s`、`bush_a`、`bush_b`、`boulder_a`、`boulder_b`、`pebbles`、`pine_snow_s`、`pine_snow_m`、`pine_snow_l`、`bush_snow_a`、`boulder_snow_a`、`boulder_snow_b` |
| （空） | (25,22) → (25,31) | 10 格透明 |

## 风格（style）系统（v5 沿用；v6 不改风格定义）

每个精灵条目带 `style`（0..n-1）、`styleName`（中文名，与 JSON `styles` 块一致）。**v6 中 style 与变体正交**：同一 (族, 材质, 风格) 下 v0..v(n-1) 共享同一个 styleName 与轮廓，只换图案。各 style 的纹理仍是 64×64 周期俯视纹理，平铺无缝。

| 族 | style 0 | style 1 | style 2 |
| --- | --- | --- | --- |
| 平地 GRASS | 茂密草地 | 三叶草花簇（白花密度 v6 起 −25%） | 高草丛斑 |
| 平地 DIRT | 深色湿泥 | 龟裂干泥 | 碎石泥 |
| 平地 ROCK | 整石纹 | 裂隙岩 | 碎石拼合 |
| 平地 SAND | 风纹沙 | 平沙 | 卵石沙 |
| 平地 SNOW | 平雪 | 吹雪纹 | 雪丘 |
| 柱体（5 材质 × h1..h5） | 常规台地 | 断裂台地 | — |
| 坡 | 标准坡面（不变） | — | — |
| 水面 | 平静细波（`water_0..3`） | 大波纹 | 浮萍浪花 |
| 道路 | 新沥青（`road_0..15`） | 旧裂纹 | — |
| 覆雪平地 | 薄雪斑 | 厚雪连片 | — |
| 覆雪柱体 | 薄雪顶 | 厚雪顶 | — |
| 潮湿 s1 | 浸润湿痕 | 深色湿斑（v6 湿斑对比收窄、低频 4→5） | — |
| 合并积水 s2/s3 | 按 4 邻连接掩码合并水洼（`m0`..`m15`） | — | — |
| 物件 | 标准（不变） | — | — |

## 变体（variant）系统 v6

### 数量与命名

| 族 | n | v0 | v1 | v2 | v3 | variantName 规则 |
| --- | --- | --- | --- | --- | --- | --- |
| 平地 FLAT（5 材质 × 3 风格） | 4 | styleName | styleName·变式B | styleName·变式C | styleName·变式D | 例：`茂密草地·变式B` |
| 柱体 COLUMN（5 材质 × 2 风格） | 2 | styleName | styleName·变式B | — | — | 例：`常规台地·变式B`、`断裂台地·变式B` |
| 水面 WATER（3 风格） | 2 | styleName | styleName·变式B | — | — | 例：`大波纹·变式B` |
| 潮湿 s1 POND1（3 材质 × 2 风格） | 3 | styleName | styleName·变式B | styleName·变式C | — | 例：`深色湿斑·变式C` |
| 覆雪平地 GRASS / DIRT | 3 | 薄雪斑 / 厚雪连片 | 疏斑露地 | 整片厚雪 | — | 独立中文名（无「·变式」后缀） |
| 覆雪平地 ROCK | 4 | 薄雪斑 / 厚雪连片 | 疏斑露岩 | 整片厚雪·零星露岩 | 大块露岩 | 独立中文名 |
| 覆雪柱体 GRASS / DIRT | 3 | 薄雪顶 / 厚雪顶 | 疏斑露地 | 整片厚雪 | — | 独立中文名 |
| 覆雪柱体 ROCK | 4 | 薄雪顶 / 厚雪顶 | 疏斑露岩 | 整片厚雪·零星露岩 | 大块露岩 | 独立中文名 |
| 坡 / 道路 / 合并积水 / 物件 / void | 1 | — | — | — | — | `variantName: ""` |

- 命名：v0 用 v5 原名，v(k≥1) = 原名 + `_v{k}`。`variantName` 权威来源是 `build/terrain_atlas.json` 的 `variants.names` 与每个 sprite 条目。

### 选择规则 `variantAt(c,r,n)`（R1.1：逐格哈希 + 左/上邻微调，纯位置函数）

```js
const VAR_SALT = 0x76af31c3;                        // VAR_MEMO: Int8Array(256*102*4)，按 (c,r,n) 缓存
function variantAt(c, r, n) {
  if (!(n > 1)) return 0;
  if (c < 0 || r < 0 || c >= 256 || r >= 102) return -1;
  let k = u32(c, r, VAR_SALT) % n;
  const kw = c > 0 ? variantAt(c - 1, r, n) : -1;  // 左邻（先算）
  const kn = r > 0 ? variantAt(c, r - 1, n) : -1;  // 上邻
  if (k === kw || k === kn) k = (k + 1) % n;        // 第一次微调
  if (n >= 3 && (k === kw || k === kn)) k = (k + 1) % n;  // n≥3 再微调一次 → 必与左/上邻不同
  return k;
}
```

- `u32` 哈希与 v5 相同（demo_script.js / `v6rules.py` / 生成器镜像逐位一致）。`variantAt` 只依赖 `(c,r,n)`，与邻居材质/编辑无关；`n` 由 `variantCountFor(fam,mat,st)` 从 JSON `variants.counts` 读取（flat/column/water 为数字，覆雪按 `MAT → {s0,s1}` 或 `MAT → n`，pondDamp=3），单变体族返回 1。
- 256×192 实测分布：n=2 → 0.500/0.500；n=3 → 0.333/0.333/0.334；n=4 → 0.248/0.249/0.253/0.249。**左/上邻同变体冲突：n=3 与 n=4 均为 0**（n=2 在规则一次微调下实测也为 0）。抽样：`(0,0,4)=1`、`(1,0,4)=2`、`(0,3,4)=2`、`(1,3,4)=3`、`(5,7,3)=1`、`(10,12,2)=1`、`(20,30,4)=2`。
- 生成器 Python 镜像 `variant_at(c,r,n)` 同样递归缓存，供 `sample_scene()` 预览/标注图使用。
- 演示页地图（256×102）实测每格变体选择：多规格格共 **45,249** 格（n=4：FLAT 21,149 + 覆雪 ROCK 1,379 = 22,528；n=3：覆雪 GRASS/DIRT 713 + 潮湿 s1 1,524 = 2,237；n=2：柱体 14,905 + 水面 5,579 = 20,484）。`VARIANTS` 行统计（`variantStats()`）：**v0 16591 · v1 16607 · v2 6407 · v3 5644**（n=4 组每变体 ≈5,632；n=3 组 ≈746；n=2 两组各 ≈10,242；合计 = 2×22,528 + 3×2,237 + 2×20,484 = 92,225 = 16,591+16,607+6,407+5,644，等分成立）。

### 各族的图案差异（生成器实现）

- **平地 FLAT**：`mat_td(mat, style, variant)`；variant ≥1 用同一纹理函数换 seed（`base + 10000*variant + 7919`）重新生成同调色板、同元素类型的 64×64 周期纹理（元素位置/密度自然不同），仍走 `make_flat(mat, fmask, td)` → 轮廓/fringe/alpha 与 v0 相同。
- **柱体 COLUMN**：variant 1 顶面用对应材质/风格的新 seed 纹理；峭壁层理横向相位 `xi = (x + xoff + 7*variant) % 64`（SE 暗面 / SW 亮面光照系数与 lip 规则不变）。
- **水面 WATER**：`_water_style_frames(style, 300 + 10*style + 500*variant)` → 同风格参数、新深度场/相位/波纹排布的 4 帧循环；调色板与风格主题不变（注：R1.5 可选的深水高光 −35% **未实施**，见「偏差」）。
- **潮湿 s1 POND1**：`seed = 7100 + 131*matIdx + 47 + 11*fringe + 1001*(style==1) + 2000*variant`，同风格参数新 seed；style1 按 R1.4 修订：mud 压暗 `[0.80,0.82,0.86]`，整体 `fac = 0.90 − 0.26*w`（原 0.86 − 0.32*w），湿泥判定 `mud = dia & (nmid>0.52) & (w>0.38) & (mudg>0.45)` 叠加低频门槛 `mudg = pnoise(seed+13, 4)`，低频 fbm 周期 4→5（`[(5,0.55),(8,0.45)]`）；style0 参数不动。
- **覆雪平地/柱体**：v0 = v5 原雪场参数（仅 R1.3 的 `_snow_edge_fx` 阴影/雪面 clip 变化）；v1/v2/v3 用 `_SNOW_VAR_FLAT[MAT][variant][style]` / `_SNOW_VAR_COL[...]` 的 `(w_noise, w_back, thr, layers)` 新雪场 + 新 seed（`seed + 719*variant + 37`；ROCK v3 用低频大块层 `_SNOW_LF = [(2,0.62),(4,0.38)]`；DIRT st1 v2 的 threshold 经差异度复测取 −0.24，见下）。覆雪柱体变体同样换顶面雪场并调前端雪檐厚度。ROCK 4 变体实测形态（`snowcover_rock_f*`，菱形内露岩）：v0 原薄雪斑（8 块，最大块占比 0.896，露岩 356 px）、v1 疏斑团块（4 块，0.936，608 px）、v2 零星小露头（9 块，0.500，108 px）、v3 大面块连片（1 块，1.000，426 px）。雪面占比（菱形内 score>0 雪像素）见下表。

| 组 | v0 | v1 | v2 | v3 |
|---|---|---|---|---|
| FLAT GRASS st0 / st1 | 0.750 / 0.991* | 0.490 | 0.935 | — |
| FLAT DIRT st0 / st1 | 0.829 / 0.989* | 0.490 | 0.936 / 0.916 | — |
| FLAT ROCK st0 / st1 | 0.754 / 0.989* | 0.506 | 0.944 | 0.641 |
| COL GRASS / DIRT / ROCK st0 | 0.804 / 0.710 / 0.893* | 0.490 / 0.489 / 0.505 | 0.936 / 0.936 / 0.944 | — / — / 0.641 |
| COL GRASS / DIRT / ROCK st1 | 0.899* / 0.927* / 0.938* | （同族同变体参数，见生成器 `_SNOW_VAR_COL`） | | |

（带 * 的 v0 厚雪连片/柱体是 v5 冻结原值，超出契约 §7 按 style0 标定的区间，属已记录偏差；v1 目标 0.42–0.56、v2 目标 0.90–0.97、ROCK v3 目标 0.58–0.70 全部达标。）

- **R1.3 覆雪边缘效果 `_snow_edge_fx`**：cast（雪斑正下方）压暗 `[0.72,0.76,0.82] → [0.78,0.81,0.86]`，侧/上 near `0.90 → 0.92`，edge 提亮保留；雪覆盖像素 `clip(td_s * 1.02, 0, 245)`（任何通道 ≤ 245）。
- **R1.2 SEAM**（见下节）；**R1.5 草花**：`grass_td1` 白花阈值 `pnoise(seed+7,16) > 0.93 → > 0.947`（约 −25%）。

### 变体差异度与 alpha（实测，基于导出 `build/terrain_atlas.png`）

- **alpha 零回归**：416 个新变体的 alpha 通道与各自 v0 逐像素相同（416/416），无空变体。
- 两两最小差异像素占比（同组内，并集 alpha>0 掩码内 `(a!=b).any(axis=2)`，基于导出 `build/terrain_atlas.png` 复算）：**全部达标**——FLAT 0.4995（门槛 0.25）、COLUMN 0.5618（0.10）、WATER 0.7832（0.10）、SNOWC 0.4365（0.18）、POND1 0.8678（0.12）、**SNOWF 0.1963（0.18，`snowcover_grass_st1_f1` 的 v0/v2）**。
  - 注：`snowcover_dirt_st1_f1` 的 v0(厚雪连片 0.989) 与 v2(整片厚雪) 最初实测仅 0.1677 < 0.18；已把 `_SNOW_VAR_FLAT["DIRT"][2][1]` 的雪场阈值 `thr` 由 −0.2646 调到 −0.24（雪占比 0.9355 → 0.916，仍在 0.90–0.97 区间），该对升至 **0.2221**，SNOWF 全族最小差异度 0.1963 ≥ 0.18，导出像素口径与生成器自测口径一致通过（重新生成后 build/verify 全套复跑）。

## 合并积水（水位状态 s2 浅积水 / s3 积水）

v4 的积水三态（s1 潮湿 / s2 浅积水 / s3 积水）与合法性/互斥规则全部保留；v5 起 s2/s3 为 16 个 4 邻连接掩码变体；v6 不改掩码系统，只按 R1.2 柔化接缝。

- **命名**：`pond_<MAT>_s<2|3>_m<mask>`，`MAT ∈ GRASS/DIRT/SAND`，`mask = 0..15`，`bit0=N(1) bit1=E(2) bit2=S(4) bit3=W(8)`；JSON 条目含 `kind:"pond", pondState:2|3, stateName:"shallow"|"flooded", connectMask, connects:[...], outline:"f0", fringeMask:0, style:0, styleName, variant:0, variantName:""`。
- **随机连通规则（对称）**：对 `pond ≥ 2` 的格，四向各自判断：邻格在界内、邻格 `pond ≥ 2`（s2 与 s3 相邻亦可连通；s1 不连水）、且 `edgeRand(c1,r1,c2,r2) < 0.68`（`(u32(a*8+kind, b, 0x3c6ef372) >>> 8) / 16777216`，共享边缘哈希）→ 置位。A 的 E 位 == 东邻的 W 位、A 的 S 位 == 南邻的 N 位。
- **精灵几何**（逻辑单元坐标 `un=_U/64, vn=_V/64`；方向 `t,w`：N `un−0.5, vn`；E `vn−0.5, 1−un`；S `un−0.5, 1−vn`；W `vn−0.5, un`）：胶囊带 `conn_d: t² + max(0, w−VC)² ≤ CW²`。常量：`CW = 0.17`、`VC = 0.36`（不变），**`SEAM_W = 0.028`（原 0.045）、`SEAM_BLEND = 0.10`（原 0.16）**。
  - **s3 积水**：`P3 = 菱形 ∩ ((1 − (|a|+|b|)) > rth)`（`rth = 0.030 + 0.080·fbm + 噪声抖动`）；`P = ((P3 & ~shore) | ∪conn_d) ∩ 菱形`。
  - **s2 浅积水**：`B` = 中央角向摆动椭圆并集（`m0` 目标 64%–69%，`mask≠0` 目标 50%–58%）；`P = ((B & ~shore) | ∪conn_d) ∩ 菱形`。
  - **岸带 `shore`**（只对未连通方向）：`w < 0.085 + 0.045·(rp − 0.5)`。底色/湿边/水层/反光/高光/岸沿压暗等渲染沿用 v4/v5。
  - **接缝 `SEAM(t)`（R1.2 柔化后；两侧逐像素相同，只依赖沿边坐标 t）**：`s = t/CW ∈ [−1,1]`；`base = mix(#3f7f9c, #2f7492, 0.50)`；`rip = 0.5 + 0.5·sin(2π(1.5·s + 0.15))`；`col = round(base · (0.97 + 0.06·rip))`——**没有近白亮带分支**（旧版 `|s+0.15|<0.10` 混 `#eaf7fc` 的勾边已删除；新接缝色 max 通道 = 156 < 230）。**连通方向**：`w ≤ SEAM_W(0.028)` 取纯 `col`（alpha=255）；`SEAM_W < w ≤ SEAM_BLEND(0.10)` 线性渐变回原水色；`w > SEAM_BLEND` 与 v5 相同。因为两侧精灵在同一条共享边上算出同一个 `t`（N/S 用 `un−0.5`，E/W 用 `vn−0.5`），连通处水色/水位跨精灵逐像素一致。
  - **alpha 轮廓**：s2/s3 掩码精灵一律 = 纯菱形（`<mat>_f0` 的 alpha，无 fringe 溢出）。
  - **效果**：连片 s3 水面远看是一整块连续蓝、无勾边线；96 个 merged 精灵列入 v0 变更白名单（seam）。
- **演示页规则**：`pondConnectAt(c1,r1,c2,r2)`、`pondMaskAt(c,r)`（缓存 `MAP.pmask`）、`POND_CONNECT_P = 0.68`（读 JSON）。`cellForTile`：`pond ≥ 2` → `pond_<mat>_s<st>_m<pondMaskAt>`（不变体，`pvari = 0`）。
- **演示地图实测**：`pond ≥ 2` 共 **1,170** 格（s2 820 + s3 350）：连通 **1,009** = 86.2%（s2 **690/820 = 84%**、s3 **319/350 = 91%**），孤立（`m0`）**161** 格；相邻积水格对 1,543 条，连通 1,054 条 = **68.3%**。掩码分布同 v5：

| mask | m0 | m1 | m2 | m3 | m4 | m5 | m6 | m7 | m8 | m9 | m10 | m11 | m12 | m13 | m14 | m15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 格数 | 161 | 84 | 71 | 56 | 89 | 67 | 64 | 69 | 76 | 63 | 49 | 65 | 50 | 71 | 65 | 70 |

## 邻接感知样式选择 `styleAt(c,r)`（v5 沿用；v6 在其上叠加 variantAt）

```js
const POND_CONNECT_P = 0.68;
function u32(a,b,c){ let h=((a>>>0)^Math.imul(b|0,0x9e3779b1)^Math.imul(c|0,0x85ebca6b))>>>0;
  h=Math.imul(h^(h>>>15),0x2c1b3c6d)>>>0; h=Math.imul(h^(h>>>12),0x297a2d39)>>>0; return (h^(h>>>15))>>>0; }
function edgeRand(c1,r1,c2,r2){ let kind,a,b;
  if(r1===r2){ kind=0; a=Math.min(c1,c2); b=r1; } else { kind=1; a=c1; b=Math.min(r1,r2); }
  return (u32(a*8+kind, b, 0x3c6ef372)>>>8)/16777216; }
// 样式族 famCode：FLAT=1 COLUMN=2 WATER=3 ROAD=4 SNOWF=5 SNOWC=6 POND1=7（VOID/坡/合并水格 = 单一样式族）
// n：FLAT 3, COLUMN 2, WATER 3, ROAD 2, SNOWF 2, SNOWC 2, POND1 2；salt = famCode*1000003 + matId*7919
function voronoiStyle(c,r,salt,n){ /* 9×7 抖动 Voronoi + 边界带 d2−d1<4.0 共享边缘哈希抖动 */ }
function styleAt(c,r){ if(!inBounds(c,r)) return 0; const f=styleFamAt(c,r); if(!f.fam) return 0;
  return voronoiStyle(c,r,(f.fam*1000003+f.mat*7919)|0,f.n); }
```

- **style 族（`styleFamAt`，与 `cellForTile` 优先级一致）**：WATER → `WATER(3)`；ROAD → `ROAD(4)`；VOID → 单一样式；坡 → 单一样式；`L == 0`：`pond == 1` → `POND1(7)`，`pond ≥ 2` → 合并水格（掩码精灵，style 0），`cover == 1` → `SNOWF(5)`，否则 → `FLAT(1)`；`L > 0`：`cover == 1` → `SNOWC(6)`，否则 → `COLUMN(2)`。
- **确定性**：`styleAt(c,r)` 与 `variantAt(c,r,n)` 都只依赖 `(c,r)` 与自身状态；`edgeRand` 对称；全图同族 4 邻对同风格占比实测 ≥ 80%。
- 全图风格分布实测（v6 未变）：

| 族 | style 0 | style 1 | style 2 | 合计 |
|---|---|---|---|---|
| 平地 FLAT | **6,297** | **7,195** | **7,657** | 21,149 |
| — GRASS | 5,308 | 6,121 | 6,809 | 18,238 |
| — SAND | 463 | 416 | 405 | 1,284 |
| — ROCK | 342 | 249 | 379 | 970 |
| — DIRT | 184 | 409 | 64 | 657 |
| 柱体 COLUMN | 6,932 | 7,973 | — | 14,905 |
| 水面 WATER | 1,871 | 1,652 | 2,056 | 5,579 |
| 道路 ROAD | 468 | 510 | — | 978 |
| 覆雪柱体 SNOWC | 956 | 1,136 | — | 2,092 |
| 潮湿 s1 POND1 | 827 | 697 | — | 1,524 |
| 覆雪平地 SNOWF | 0 | — | — | 0（生成只用 LV≥1 覆雪，备用精灵） |

## 演示页 `tactical_grid_sprites.html`（v6）

- 单文件：图集 base64 内嵌；three.js 走原版同一 importmap。`<title>` = `TACTICAL GRID // TERRAIN v6`，底栏 `BUILD 1.1.0`；侧栏 `ATLAS 32×26 · 822 SPR`、`SPRITE CELL 128 × 288`、`HEIGHT STEP 0.41 u · LV 0–5`。仍为 2 次 draw call（地形 1 + 物件 1，悬停框显示时 +1）、117,532 三角形。
- `MAP DATA` 新增 **`VARIANTS` 行**（紧跟 `STYLES` 之后，`#ro-variants`，`white-space: pre-line` 两行排版，由 `variantStats()` 实时统计、`refreshTilesAround` 后更新）：初始文本 `v0 16591 · v1 16607\nv2 6407 · v3 5644`（只统计 `variantCountAt > 1` 的格）。其余 `MAP DATA` 行与 v5 相同（`GRID 256 × 102`、`TILE SIZE 1.00 u`、`PX / UNIT 73.2`、`PROJECTION ISO 2:1`、`PITCH 30.0°`、`YAW 45.0°`、`HEIGHT STEP 0.41 u · LV 0–5`、`SLOPE 1755 TILES`、`COVER 覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350`、`STYLES 平地 s0/s1/s2 6297 / 7195 / 7657 · 连通 s2 690/820 (84%) · s3 319/350 (91%)`）。
- **右栏紧凑化（v6 CSS）**：为在 1440×820 里同时容纳新增的 `VARIANTS` 行与完整的 `TARGET` 面板，`#rightbar` 采用 `padding: 8px 12px 6px; gap: 3px`，`#rightbar .kv { padding: 1px 0 }`，`panel-title` 上边距 7px；实测 1440×820 下 TARGET 末行 `OBJECTS` 完整可见。
- **TARGET 读数**（`updateTargetReadout`）：坡格不变（`LV L→L+1 · 坡↑N`）；`pond ≥ 2` 不变（`… · 浅积水 · 连通N,E` / `· 孤立`）；其余格在样式名后、当该格 `variantCountAt > 1` 时再追加变体名短形式——通用族只追加 `·变式B/C/D`（如 `LV 0 · 0.00 u · 龟裂干泥 · 变式B`、`LV 0 · 0.00 u · 茂密草地 · 变式C`），覆雪族追加完整独立名（如 `LV 3 · 1.22 u · 覆雪 · 厚雪顶 · 整片厚雪·零星露岩`、`LV 3 · 1.22 u · 覆雪 · 厚雪顶 · 疏斑露岩`）。
- **v6 新函数**（`demo_script.js`）：`styleNameFor(fam,mat,st)`（`styleNameAt` 的底层实现）、`VAR_SALT`、`VAR_MEMO`、`variantAt(c,r,n)`、`variantCountFor(fam,mat,st)`、`variantCountAt(c,r)`、`variantSpriteName(base,k)`（k>0 → `base_vk`）、`variantNameFor(fam,mat,st,k)`、`variantNameAt(c,r)`（n≤1 → `""`）、`variantStats()`（统计 n>1 格的 `MAP.pvari` 计数 [v0..v3]）、`updateVariantStats()`（写 `#ro-variants`）。旧 value-noise 方案（`VAR_T/VAR_S/variantNoise`）已废弃移除。
- **`cellForTile(c,r)` v6 顺序**：`VOID`（pvari 0）→ `WATER`：`k = variantAt(c,r,variantCountFor(WATER,mat,st))`，`waterSpriteName(st, MAP.variant%4)` 再 `variantSpriteName(base,k)`（pvari=k）→ `ROAD`（pvari 0）→ 坡（pvari 0）→ `L==0`：`pond ≥ 2` → `pond_<mat>_s<st>_m<mask>`（pvari 0）；`pond == 1` → `variantSpriteName("pond_<mat>_[st1_]s1_f<fringe>", k)`（n=3）；`cover == 1` → `variantSpriteName("snowcover_<mat>_[st1_]f<fringe>", k)`（n=3 或 ROCK 4）；否则 → `variantSpriteName("<mat>_[st1_|st2_]f<fringe>", k)`（n=4）→ `L>0`：`cover == 1` → `variantSpriteName("snowcover_<mat>_[st1_]h<L>", k)`；否则 → `variantSpriteName("<mat>_[st1_]h<L>", k)`（n=2）。
- `MAP.pvari = new Uint8Array(49152)`（每格当前变体号；`MAP.variant` 仍是水帧/道路掩码，`MAP.pmask` 仍是积水掩码，互不混用）。`setTile/setSlope/setCover/setPond` 语义与 v5 完全一致；成功后 `refreshTilesAround(c,r)` 刷新本格 + 4 邻的 `cellArray`（含变体后缀）、物件锚点、小地图像素、`SLOPE/COVER/STYLES/VARIANTS` 统计行。
- 控制台 `window.__TACTICAL` 在 v5 全部导出键基础上新增：`variantAt, variantCountFor, variantCountAt, variantNameFor, variantNameAt, variantSpriteName, variantStats, updateVariantStats, pvari, VAR_SALT, VARIANT_INFO, styleNameFor`。
- 程序化 256×192 地图（固定种子）与 v5 **完全相同**（高度/材质/道路/坡/物件/覆雪/积水），v6 只改“每格多选一个变体后缀”。示例场景预览 `sample_scene()` 与标注图用 Python 镜像的 `styleAt`/`pondMaskAt`/`variantAt` 规则出图。

## 当前演示地图统计（固定种子与参数，v6；基础数据与 v4/v5 相同，零回归）

**基础地形**

| 项 | 数值 |
| --- | --- |
| 地块 | 256×192 = 49,152 |
| 材质 | 草地 **30,285** · 水 **5,579** · 岩石 **6,041** · 雪 **2,527** · 沙 **1,888** · 泥 **1,854** · 道路 **978** |
| 高度 LV0..LV5 | **30,967** (63.0%) · **7,323** (14.9%) · **4,781** (9.7%) · **3,404** (6.9%) · **1,976** (4.0%) · **701** (1.4%) |
| 坡 | **1,755** 格（L0 **567** · L1 **548** · L2 **341** · L3 **232** · L4 **67**；草 1,056 · 岩 640 · 雪 59） |
| 物件 | **9,614** 个（明细见下） |
| 雪 | LV5 701 格全雪；LV4 1,976 格中 1,826 格雪（92%）+ 150 格岩石出露 |
| 道路 | 978 格，单一连通网络 |
| 图集 | 4096×7488，**822** 精灵（地形 805 + 物件 17），32 列 × 26 行，末 10 格空 |

**覆雪（`MAP.cover == 1`）：2,092 格**（4.3%）：GRASS 681 · ROCK 1,379 · DIRT 32；LV1 332 · LV2 523 · LV3 1,104 · LV4 133；`cover>0 && pond>0` = 0。覆雪精灵按 `styleAt` 拆成 2 套风格 × 变体（ROCK 每风格 4 变体、GRASS/DIRT 每风格 3 变体）；覆雪柱体风格计数 956 / 1,136 同 v5。

**积水（`MAP.pond`）：s1 潮湿 1,524 格 · s2 浅积水 820 格 · s3 积水 350 格（合计 2,694 格，5.5%）**

| 状态 | 合计 | GRASS | DIRT | SAND |
| --- | --- | --- | --- | --- |
| s1 潮湿 | **1,524** | 839 | 421 | 264 |
| s2 浅积水 | **820** | 360 | 224 | 236 |
| s3 积水 | **350** | 225 | 125 | 0 |
| 合计 | 2,694 | 1,424 | 770 | 500 |

- 全部 2,694 格均为 `LV0`、`slope == 0`、非覆雪的 GRASS/DIRT/SAND。s1 走 3 变体（`pond_<MAT>_s1_f*[_v1|_v2]` 与 `pond_<MAT>_st1_s1_f*[_v1|_v2]`）；s2/s3 全部走掩码精灵 `pond_*_s2/s3_m0..m15`（96 个，不变体）。

**物件（9,614；仅 110 件换成覆雪变体）**：松 4,532（`pine_s` 1,405 · `pine_m` 1,916 · `pine_l` 1,184 · 覆雪 `pine_snow_s` 13 · `pine_snow_m` 13 · `pine_snow_l` 1）；阔叶 3,255（`oak_a` 1,354 · `oak_b` 1,187 · `oak_s` 714）；灌木 1,221（`bush_a` 688 · `bush_b` 526 · `bush_snow_a` 7）；巨石 339（`boulder_a` 131 · `boulder_b` 132 · `boulder_snow_a` 37 · `boulder_snow_b` 39）；碎石 267（`pebbles`）。

## 截图（`shots/`，v6 全部重拍 12 张 + 原版对照）

| 文件 | 视角 / 内容 |
| --- | --- |
| `shots/demo_center.png` | 默认视角（tile 128,96）：草地风格片区 + 每格错开的变体图案 + 湖岸沙滩 + 切沟道路 |
| `shots/demo_junction.png` | 道路十字路口（tile 140,26）：A* 路网切沟 + 阶梯台地（常规/断裂台地并现）与草坡 |
| `shots/demo_highland.png` | 极高地形（tile 220,112）：LV5 雪峰 + 覆雪台地与覆雪岩石柱（4 种露岩图案混合）+ 雪坡/岩坡/草坡群 |
| `shots/demo_coast.png` | 大湖岸线（tile 135,113）：湖水（3 套水风格 × 2 变体）→ 沙地积水/浅积水 → 草地潮湿 → 干草地的过渡 |
| `shots/demo_forest.png` | 低地混交林（tile 172,76）：松/阔叶/灌木 + 蜿蜒切沟道路 + 覆雪物件 |
| `shots/demo_hover.png` | 悬停雪坡 `slope_SNOW_N_b4`：倾斜高亮框 + TARGET `LV 4→5 · 坡↑N`（坡族不变体，不追加后缀） |
| `shots/demo_slope.png` | 悬停岩坡 `slope_ROCK_N_b3`：读数 `LV 3→4 · 坡↑N` |
| `shots/demo_snowcover.png` | 雪线覆雪（相机 tile 202,20，悬停 (197,21) = 覆雪 ROCK LV3）：覆雪台地/覆雪岩石柱多图案混排，TARGET `LV 3 · 1.22 u · 覆雪 · 厚雪顶 · 疏斑露岩`，右栏可见 `VARIANTS` 行 |
| `shots/demo_pond.png` | 积水三态（相机 tile 240,136，悬停积水草地）：草地潮湿(s1) → 浅积水(s2) → 积水(s3) 的过渡与合并水洼（v6 柔化接缝） |
| `shots/demo_styles.png` | 多风格平地（自动选景 tile 148,44）：草地/沙地/泥土 各 3 风格 + 每格错开变体；TARGET `LV 0 · 0.00 u · <风格名> · 变式X` |
| `shots/demo_pondmerge.png` | 积水随机合并 + 多族变体（自动选景 tile 116,64）：连通水洼与孤立水坑对照；**s3 连片水面已无近白勾边**（R1.2）；草地/泥土平地每格变体错开（R1.4 后湿斑无鱼鳞）；TARGET `… · 积水 · 连通EW` |
| `shots/demo_snowrock_variants.png` | **v6 新增**：覆雪岩石高原（自动选景 tile 196,24：窗口内 92 格覆雪岩石，4 种变体 4/4 齐全、2 风格并现）；悬停 (196,24) 覆雪岩石格，TARGET `LV 3 · 1.22 u · 覆雪 · 厚雪顶 · 整片厚雪·零星露岩`；同屏可见薄雪斑/疏斑露岩/整片厚雪·零星露岩/大块露岩 4 种露岩图案 |
| `shots/demo_variants.png` | **v6 新增**：多族变体并现（自动选景 tile 138,52：窗口内 184 格为多变体格、覆盖 v0..v3 四种变体、5 个族同时出现）；悬停 (138,51) 平地泥土格，TARGET `LV 0 · 0.00 u · 龟裂干泥 · 变式B`；画面含覆雪平地/覆雪柱体（左）、沙地/水域（右上）、泥土平地（下）各变体 |
| `shots/original.png` | 原版 HTML 首屏（对照，未变） |

## v5 → v6 变更

- **图集**：406 → **822 精灵**；16 列（2048×7488）→ **32 列 × 26 行（4096×7488）**，末 10 格透明；新增 `_v1/_v2/_v3` 后缀的变体精灵 416 个。v0 中 235 个与 `ref_v5` 逐像素一致，171 个按 R1 修订并列入 `verify/v6_changed_vs_v5.json`。
- **JSON `6.0.0`**：每精灵加 `variant` / `variantName`；顶层加 `variants` 块（rule/scale/salt/naming/counts/names）；`materials[].sprites` 叶子改为按变体分层 `[[v0...],[v1...],...]`；`cover.pondLook` 更新 SEAM 新公式与 `SEAM_W=0.028`/`SEAM_BLEND=0.10`；`model`/`notes` 更新为 v6。
- **演示页**（`TERRAIN v6` / `BUILD 1.1.0`）：`variantAt/variantCountFor/variantCountAt/variantNameFor/variantNameAt/variantSpriteName/variantStats/updateVariantStats/styleNameFor`、`MAP.pvari`、`cellForTile` 按族算 n 再取变体名、`stepWater` 按风格帧 + 变体、`refreshTilesAround` 刷新 `VARIANTS` 行、TARGET 读数追加变体名、`VARIANTS` 统计行（两行 2×2 排版）、右栏 CSS 紧凑化；图例 11 项缩略图仍取 v0（`flat.s0[0]`）。
- **生成器**：新增 `_snow_edge_fx` 修订（0.78/0.81/0.86、near 0.92、雪面 clip≤245）、`_snow_field` 变体参数表 `_SNOW_VAR_FLAT/_SNOW_VAR_COL`、`_SNOW_LF` 低频层、`mat_td(mat,style,variant)` seed 变体、`make_snowcover_flat/column(..., variant)`、`make_column(..., variant)` 峭壁相位 `+7*variant`、水面变体帧、`make_pond(..., variant)` 与 style1 R1.4 参数、`_seam_colors(t)` 新公式、`_pond_noise` 低频 4→5 + `mudg`、`grass_td1` 白花阈值 0.947；变体注册表 `variant_count/variant_name/_VAR_SUFFIX`、Python 镜像 `variant_at`、`sample_scene`/标注图接入变体；`SPRITE_TOTAL=822`、`COLS=32, ROWS=26`。
- **规格冲突裁决 / 实现偏差（已记录）**：
  1. **R1.1 取代了原契约 §3 的 value-noise 阈值方案**：JSON `variants` 块只保留 rule/scale:1/salt，无 thresholds；旧 `VAR_T/VAR_S/variantNoise` 已移除。
  2. **R1.4 把 POND1 变体数由 2 改为 3** → 总精灵 798 → **822**、图集 32×26=832、末 10 空、4096×7488（原契约 §2 的 798/32×25/7200 已作废）。
  3. **R1.3 允许被修订触及的 v0 精灵变化**：白名单 171 条（seam 96：全部 merged 精灵的接缝带因新公式变化，差异占比 0–2.4%；snowcast 54：覆雪精灵边缘阴影柔化 + 雪面 clip≤245，0.4%–2.8%；pond1 12：潮湿 style1 全部 12 个精灵重新着色，56%–76%；grassflower 9：三叶草花簇相关精灵中实际含白花者，差异 0.05%）；白名单外 235 个 v0 逐像素一致，0 例外。
  4. **R1.5 深水高光 −35% 未实施**（highlight 白名单为空，`water_*` 与 `ref_v5` 逐像素一致）；草花 −25% 已实施。
  5. **7 项 v0 厚雪连片/柱体雪占比超出 §7 按 style0 标定的区间**：FLAT GRASS/DIRT/ROCK st1 v0 = 0.991/0.989/0.989；COL GRASS/DIRT/ROCK st1 v0 = 0.899/0.927/0.938；COL ROCK st0 v0 = 0.893——均为 v5 冻结原值（R1.3 要求 v0 雪场参数不动）。
  6. **变体差异度（导出像素口径修正）**：生成器自测（内存 canvas）曾报 SNOWF 最小 0.2461；独立 verify 在导出 PNG 上复算发现 `snowcover_dirt_st1_f1` 的 v0/v2 = 0.1677 < 0.18（其余 SNOWF 对 ≥0.1963）。已调 `_SNOW_VAR_FLAT["DIRT"][2][1]` 的雪场阈值 −0.2646 → −0.24（雪占比 0.916，仍达标；只影响 `snowcover_dirt_st1_f{0..3}_v2` 4 个新变体，v0 不变、白名单不变），该对升至 0.2221，SNOWF 最小 0.1963 ≥ 0.18；重新生成 + 重建 HTML + 重拍截图 + 全套 verify 复跑通过。导出 PNG MD5 `2a7d7b2e6914b9a7080065697f38b0bc`（JSON MD5 不变）。
  7. **style1 厚雪连片（v0 雪占比 ≈0.99）与 v2 整片厚雪（≈0.92–0.94）在视觉上仍属同一“近全雪盖”family**，差异主要在雪纹理/露地斑与雪檐，属于目标区间的固有接近；v1（疏斑）与 v3（大块露岩，仅 ROCK）对比鲜明。

## 回归与验收（v6）

**最终结果：离线 26/26 PASS、全量 43/43 PASS（`verify/final_verify_v6.py` 退出码 0；含离线 26 项 + 洁净副本复现 + HTML 内嵌与 README 一致性 + 桌面 1440×820 与手机 390×844 浏览器实测）。** 详见 `verify/final_verify_v6.log` / `verify/final_verify_v6_results.json` / `verify/offline_results_v6.json` / `verify/cleanroom_v6.json`。

- **开发中发现并修复的缺陷**：
  1. v6 演示页右栏新增 `VARIANTS` 行后，1440×820 下右栏内容溢出、TARGET 面板被裁切，且单行 `v0/v1/v2/v3 …` 被横向截断 → `#ro-variants` 改为两行（`v0 16591 · v1 16607` / `v2 6407 · v3 5644`，`white-space: pre-line`），`build_demo_html.py` 注入 `#rightbar` 紧凑化 CSS（`padding: 8px 12px 6px; gap: 3px`、`.kv{padding:1px 0}`、panel-title 上边距 7px）；重建 HTML 并重拍全部截图。
  2. 独立 verify 在**导出 PNG** 上复算变体差异度时发现 `snowcover_dirt_st1_f1` 的 v0（厚雪连片 0.989）vs v2（整片厚雪）仅 0.1677 < 0.18（生成器自测的内存 canvas 口径为 0.2461 未暴露）→ 把 `_SNOW_VAR_FLAT["DIRT"][2][1]` 的雪场阈值由 −0.2646 改为 −0.24（雪占比 0.916，仍落 0.90–0.97；只影响 `snowcover_dirt_st1_f{0..3}_v2` 4 个新变体，v0 不变、白名单不变）；该对升至 0.2221，SNOWF 全族导出像素口径最小值 0.1963 ≥ 0.18。重新生成 build/、重建 HTML、重生成白名单、重拍 12 张截图，全套 verify 复跑通过。
- **离线断言（`verify/offline_check_v6.py`，26 项全 PASS；独立实现 + `verify/v6rules.py` 规则镜像）**：图集 4096×7488 RGBA / 32×26 / 822 精灵 / 10 空 / version 6.0.0；精灵名单与规则期望逐名一致（含 416 个 `_v<k>` 变体名、无重名、布局无重叠）；`styles` / `variants` 块与每精灵 `style/styleName/variant/variantName` 一致；`materials[].sprites` 变体分层结构；v0 冻结回归（ref_v5 406 个全部存在且 variant==0；白名单外 235 个逐像素一致，白名单 171 条与 `v6_changed_vs_v5.json` 完全吻合，非白名单差异 0）；416 个新变体 alpha == v0（416/416）；**变体差异度全部达标**（导出像素口径：FLAT 0.4995 / COLUMN 0.5618 / WATER 0.7832 / SNOWC 0.4365 / POND1 0.8678 / SNOWF 0.1963）；SEAM 新公式与新常量（`SEAM_W=0.028`、`SEAM_BLEND=0.10`、base=mix(#3f7f9c,#2f7492,0.50)、无近白分支；接缝带无 ≥230 像素、merged 钻石区 alpha=255）；覆雪 ROCK 4 变体形态可分、雪占比区间（除已记录的 7 项 v0 冻结偏差）；`variant_at` 分布近似等分、n≥3 邻接冲突 0、7 个抽样值与生成器镜像一致；演示地图回归统计（材质/层级/坡/物件/覆雪/积水/掩码/连通/各风格分布）与 v5 相同。
- **洁净副本复现（`verify/cleanroom_v6.json`）**：只拷贝 `tools/gen_terrain_atlas.py`、`tools/demo_script.js`、`tools/build_demo_html.py` 与 `tactical_grid_original.html` 到空目录重跑（gen 约 23 s + build 约 0.3 s）→ `build/` 五件 + `tactical_grid_sprites.html` 与交付物 **MD5 逐字节一致**（PNG `2a7d7b2e6914b9a7080065697f38b0bc`、JSON `1b42bff0ef19220dac65dad42338c739`、labeled `1d29ee1212674f5a74a3e310db23bfe8`、preview `9a0bdb16ecd853b812da67808fa506f0`、preview_2x `12f05616aa2495f905a525bc9f9c018d`、HTML `a42956e09d52fa2050b1771121aaa015`）。
- **浏览器实测（桌面 1440×820 + 手机 390×844；无 pageerror / console error；draw call 2、三角形 117,532；bundled chromium + swiftshader）**：title `TACTICAL GRID // TERRAIN v6`、`BUILD 1.1.0`、`ATLAS 32×26 · 822 SPR`；`__TACTICAL` 导出键齐全（`VAR_SALT` = 1991193027 = `0x76af31c3`）；**49,152 格 `cellForTile` 与 `v6rules` 独立 oracle 逐格一致**（bad 0；base 44,366 / 合并积水 2,694 / 覆雪 2,092）；初始统计不变量全部命中（材质 草 30285/水 5579/岩 6041/路 978/沙 1888/泥 1854/雪 2527；LV 30967/7323/4781/3404/1976/701；坡 1755、物件 9614、覆雪 2092、积水 s1 1524/s2 820/s3 350、掩码 m0..m15 与 s2 连通 690 / s3 连通 319）；风格分布 FLAT `[6297, 7195, 7657]`、COLUMN `[6932, 7973]`、水 `[1871,1652,2056]`、路 `[468,510]`、覆雪柱 `[956,1136]`、潮湿 `[827,697]`；`#ro-variants` 文本 `v0 16591 · v1 16607\nv2 6407 · v3 5644` 与 `variantStats()` 一致且与离线 oracle 相符；悬停 TARGET 读数（含变体名、覆雪独立名、水面帧动画循环、合并积水连通态）与 API 一致；**setter 刷新**：`setTile` 改材质 → `setCover` → 复原后本格 + 4 邻 `cellArray`、`MAP.pvari`、精灵名、`#ro-variants` 与统计同步复位；右栏 18 个 kv 在 1440×820 无裁切（TARGET 末行 `OBJECTS` 完整可见），手机 390 宽无横向溢出；小地图/拖动/滚动/`R` 复位/`F` 全屏/resize 等 v5 交互全部复验。
- **截图**：`shots/` 12 张 `demo_*.png` 已对最终构建重拍（含新增 `demo_snowrock_variants.png`、`demo_variants.png`，自动选景 tile 196,24 与 138,52）；`original.png` 未动。
- **独立审美评审（换新评审员，只读复合）**：**ACCEPT（认可 v6），7.5/10**（v5 6.5）。v5 三项 must/should-fix 全部 PASS：覆雪岩 8×8 连片邻格图案差异度 v6 0.589 vs v5 0.000（同变体相邻格 0/112，4 变体露岩块数/质心/最大块占比互不重叠，cast 系数 0.78/0.81/0.86 落地）；s3 接缝紧边带相对水面中心 ΔL：GRASS +0.9% / DIRT +4.3% / SAND +7.9%（≤10%），接缝带 ≥230 像素 = 0，接缝仍可辨；泥土 6×6 连片邻格差异度 v6 0.442 vs v5 0.000，湿斑随机无鱼鳞；草花亮斑占比 0.30% vs v5 0.80%；光照方向一致（SE 墙暗 / SW 墙亮 / 雪檐投影朝 S）。**残留 P1（非阻塞，已如实记录未改）**：露岩最暗部明度 47（建议 ≥55）、雪缘高光少量像素冲 255（建议 ≤245）；P2：R1.5 深水高光 −35% 未做、s2 SAND 接缝 ΔL +15.8% 略高；P3：物件层次、材质交界、沥青纹理、FUI 行距。报告：`…/agents/s_000DqL7uG7B/work/aesthetic_v6_report.md`（含独立拼接的 8×8/6×6 对照图 `analysis/`）。
- **运行环境注意**：本机 `/usr/local/bin/chromium` 偶发挂起；回归脚本 `final_verify_v6.py` 使用 bundled chrome（`/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome`）并 pop `PLAYWRIGHT_DRIVER_PATH`；`shot_demo.py` 仍用 `/usr/local/bin/chromium`（本次批量重拍成功，如遇挂起可改用 bundled chrome 路径）。
- 复现方式：`python3 verify/offline_check_v6.py`（离线 26 项）；完整回归需 playwright + chromium：`python3 verify/final_verify_v6.py`（脚本内 `ROOT` / `WORK` 常量为开发机路径，换机时改这两行即可）。

## 重新生成 / 截图

```bash
cd terrain-sprites
python3 tools/gen_terrain_atlas.py      # 写 build/ 五件（atlas / json / labeled / preview / preview_2x），约 8 秒
python3 tools/build_demo_html.py        # 重建 tactical_grid_sprites.html
python3 tools/shot_demo.py              # 批量重拍 shots/demo_*.png（12 张：8 张固定视角 + 4 张自动选景），约 110 秒
python3 tools/shot_original.py          # 重拍 shots/original.png（原版对照）
python3 verify/offline_check_v6.py      # 离线断言
python3 verify/final_verify_v6.py       # 全量回归（含浏览器，约 5–8 分钟）
# 单张：python3 tools/shot_demo.py shots/out.png ["pan_x,pan_z"] ["col,row"]
```

依赖：Python 3.12 + numpy + Pillow（生成器），playwright + chromium（截图/回归）。无头用 `--use-gl=swiftshader`（帧率 1–2 fps 属正常，真实 GPU 不限）。