# TACTICAL GRID // SMOOTH v2（聚变 v2 + 12 类建筑 v2 同屏）

> 版本：`2.0.0` · 页面 `BUILD 2.2.0` · 平滑档位 **`light`**（盲评定标）
> 范围：聚变电站 2 类型 × 4 损坏等级 = **8 精灵**；其余 12 类建筑 × (intact / damaged / intact_red) = **36 精灵**；共 **44 精灵 / 14 类型**，全部走同一套 `tools/smooth_v2.py` 平滑管线重出。
> **未改动任何 v1 产物**：`fusion_atlas.png/.json`（聚变 v1）、`building_atlas.png/.json`（建筑 v1）、`terrain_atlas.*`（地形 v6）、旧 `tactical_grid_*.html`、旧 zip —— 旧 md5 全部保持不变（verify `A01`/`A02` 25 文件 + 7 zip 回归 PASS）。v2 产物全部以 `_v2` / `_v2.` 命名并存。

---

## 1. 为什么做 v2

v1 的聚变图集与建筑图集是「体素硬像素」风格：2× 图集上每个体素是硬边实心多边形，带来四个观感问题 ——

1. **棋盘抖动**：基座/顶面用 `(x+y)%2` 双色抖动模拟材质，远看碎、噪；
2. **碎点发光**：能量流光/灯/余烬是 2×2 实心亮块，像撒了一层白点；
3. **过白**：聚变银白基座 + 冰蓝加色叠太多，平均亮度 152（0–255），高光成片死白，形体被吃掉；
4. **阴影/轮廓生硬**：椭圆阴影是 5 层阶梯 alpha，轮廓 0 AA 锯齿。

v2 的目标是用户原话的 **「稍微平滑」**：去抖动、干净色带、1 px 级轻 AA、连续光晕与阴影、明度不过白，但**仍是体素/像素 2.5D 风格，不是矢量插画** —— 轮廓台阶、体素分面、精灵辨识度必须保留。

---

## 2. v1 → v2 做了什么（管线 `tools/smooth_v2.py`）

`tools/smooth_v2.py` 是纯渲染后端库：**不 import 改动 v1**（只 `import gen_fusion_atlas as GF`、`import gen_building_atlas as GB` 复用体素模型与投影/配色/seed），v1 生成器文件未动一字。

| # | 处理 | 做法 |
|---|---|---|
| 1 | **去抖动、干净色带** | `fill_base_floor()` 补齐源模型 `(x+y)%2` 镂空格栅地板（只补 z=0、半径内缺失体素；ring +332、titan +788）；`clean_model_inplace()` 把基座体素按半径分区改写成纯色带（外圈 `steel`、槽带 `steel`、台面其余 `silverD`；titan 另有 `silver` 台面环），环体按高度色带 `{2:steelD,3:steel,4:silverD,5:silver,6:silver,7:silverL}`，冰肋按 `abs(sin(6a))>rib_thr` 选 `iceD/ice/iceB` 并 `em=True`；核心柱 `iceD→ice→iceB→core`、冷却装置/冷却塔同色带；**彻底消灭棋盘抖动与 v1 边缘暗带** |
| 2 | **超采样 AA（4×）** | `HiPainter(GB.Painter)` 保持逻辑 1× 坐标系不变，`_ScaledDraw` 绘制代理把所有坐标/线宽 ×`ss=4` 画进 4× 画布，`premul_box_downsample(arr, 4)` 以**预乘 alpha** 盒式下采样回 atlas 2× 分辨率 → 1 px 级轻 AA，轮廓台阶仍在（`ss=6` 为 medium 档） |
| 3 | **解析接触阴影** | 聚变：`make_ellipse_shadow` 椭圆内 `a=alpha_max*clip((1-r)/(1-inner),0,1)^gamma` 连续衰减；建筑：`make_diamond_shadow`（L1 距离 `|dx|/hw+|dy|/hd` 同公式）替代 v1 的 5 层阶梯椭圆/菱形 |
| 4 | **径向柔光** | `apply_glows()`：em/flow/fire/余烬源点统一 `w=clip(1-d,0,1)^2*strength`，screen 叠色 `T*=1-c*w`，只作用在已有像素（不回写 alpha），替代 v1 像素化硬圆；余烬仍保留 v1 的 2×2 碎点位置（超采样画再降采样） |
| 5 | **不过白** | 新配色 `PAL2`：silver `#a7b9cc` / silverL `#c4d3e2` / silverD `#7f95ab` / steel `#465c6e` / steelD `#2c3c4a` / ice `#3fb3e6` / iceB `#8ddcf8` / iceD `#2a7ea8` / core `#70d6f4`；三面明暗表 `face_table(level)`；聚变平均明度 152.3 → **136.6**（−10.3%），近白像素占比 17.9% → 13.5%；建筑调色板不变（平均明度 85.6 → 84.8，±4 内） |
| 6 | **契约不变** | 只改渲染后端，不改任何 draw 函数/模型/seed/投影；建筑 v2 复用 `GB.render_sprite` 同参同序，画布 `top_alloc +(52 if intact else 86)` 同 v1；v1 聚变 8 精灵的 anchor/footprint/atlasRect 尺寸/顺序逐项相等 |

**档位参数**（`smooth_v2.LEVELS`，`SMOOTH_VERSION="2.0.0"`）：

| 档 | ss | face (顶,SW,SE) | glow_em (σ,str) | glow_flow | glow_fire | shadow (α,inner,γ) | rib_thr |
|---|---|---|---|---|---|---|---|
| **light（默认，盲评选定）** | 4 | 1.11 / 0.85 / 0.62 | 5.0 / 0.26 | 3.2 / 0.50 | 8.0 / 0.18 | 132 / 0.56 / 1.30 | 0.93 |
| medium（备选，未采用） | 6 | 1.09 / 0.86 / 0.655 | 6.0 / 0.34 | 3.8 / 0.60 | 9.0 / 0.24 | 124 / 0.52 / 1.45 | 0.90 |

### 2.1 定标：A/B 盲评 → 选 A = light

- 候选：`tools/make_smooth_candidates.py` 产出 `build/smooth_v2/candidates/candidate_{A,B}_{1x,2x}.png`、`candidate_A_vs_B_{1x,2x}.png`、`levels.json`，以及 `shots/smooth_candidate_{A,B}_scene(.png/_2x.png)`（IsoScene 15×10 草地 + v1 建筑 + 候选聚变同屏）。`levels.json` 记录 `{"A":"light","B":"medium"}`。
- 评审：**独立新子代理（未读取 `levels.json`）** 逐张查看 v1 参考、A/B 的 1×/2× 与并排图、两张同屏场景图后给出 **`PICK: A`**，MUST-FIX 无（备注：A 地面残留极轻微纹理可接受，不建议采用 B 的偏软边缘）。
- 结论落盘：`build/smooth_v2/blind_pick.json`（`picked:"A"`,`picked_level:"light"`），并把 `smooth_v2.DEFAULT_LEVEL` 设为 `light` 后重生成全部 v2 图集 / 演示页。
- 如需切档：`python3 tools/gen_fusion_atlas_v2.py --level medium`、`python3 tools/gen_building_atlas_v2.py --level medium`，再跑 `tools/build_v2_html.py`（两份 json 的 `smooth.level` 需一致；verify `A09` 断言二者都等于 `DEFAULT_LEVEL`）。

---

## 3. v1 → v2 差分（`verify/smooth_v2_diff_stats.json`，参考对齐画布上统计）

| 指标 | 聚变 8 精灵 | 建筑 36 精灵 |
|---|---|---|
| 轮廓 IoU（alpha≥128 掩码，按 anchor 对齐） | min **0.957** / avg **0.980** | min **0.868**（extractor，1px 细天线）/ avg **0.961** |
| AA 边缘像素数（30≤α≤225 且邻域同时含 ≥240 与 ≤10 的过渡像素） | 256 → **2 479**（×9.7） | 577 → **15 551**（×27） |
| 不透明像素平均明度（0–255） | 152.3 → **136.6**（不过白） | 85.6 → 84.8（调色板保持） |
| anchor / footprint / rect 尺寸 | 与 v1 **逐项相等**；仅 `topPx` 有 ±1 px 取整差（titan L3 79→80） | anchor dx=0、dy ∈ [−2, +1] px；rect 高 = anchor.y + rows×32 或 +1（超采样顶裁对齐取整）；**落地公式与 footprint 语义完全不变** |
| 精灵 ID / state / accent / 类型元数据 | 全等 | 全等（36 个 id、12 类型、tags 追加 `smooth-v2`） |

> 建筑 anchor y 的 ±2 px 是**画布原点**差异：v2 为让超采样画布高可被 ss 整除在顶部补了 0~3 行透明再下采样，画布相对内容整体偏移，anchor 随之下移同样的像素；`footprint.center == anchor`、`rect.bottom == anchor + rows×32` 恒成立，所以世界落点一像素不差（verify `A07` 44/44 断言）。

---

## 4. 产物清单

### 4.1 聚变 v2（`build/fusion_atlas_v2.{png,json}`，1040×392，md5 `7fe3c2cea7089e7e062819e27fb2a1ed`）

| id | 类型 | 尺寸 | 状态 (L) | atlasRect | anchor | topPx |
|---|---|---|---|---|---|---|
| `fusion_ring_intact` | 聚变电站·环 | 1×1 | intact (L0) | [4,4,128,92] | [64,60] | 52 |
| `fusion_ring_damaged_l1` | 同 | 1×1 | damaged_l1 (L1) | [136,4,128,92] | [64,60] | 52 |
| `fusion_ring_damaged_l2` | 同 | 1×1 | damaged_l2 (L2) | [268,4,128,92] | [64,60] | 55 |
| `fusion_ring_damaged` | 同 | 1×1 | damaged (L3) | [400,4,128,92] | [64,60] | 60 |
| `fusion_titan_intact` | 聚变电站·泰坦 | 2×2 | intact (L0) | [532,4,256,189] | [128,125] | 118 |
| `fusion_titan_damaged_l1` | 同 | 2×2 | damaged_l1 (L1) | [4,197,256,189] | [128,125] | 118 |
| `fusion_titan_damaged_l2` | 同 | 2×2 | damaged_l2 (L2) | [264,197,256,189] | [128,125] | 118 |
| `fusion_titan_damaged` | 同 | 2×2 | damaged (L3) | [524,197,256,189] | [128,125] | 80 |

- 附加产物：`fusion_atlas_v2_labeled.png`（968×1288 带标注）、`fusion_preview_v2_1x.png`、`fusion_preview_v2_2x.png`、`build/ply2d_v2/`（8 条 `*.stack.png` + `*.stack.json` + `index.json`，`format: tactical-grid-ply2d-stack/2.0`，`smoothLevel: light`；切片用 `face_table` 三面硬边体素，**不受 AA 影响**）。
- JSON 元：`version 2.0.0`、`name "TACTICAL GRID // FUSION v2 (SMOOTH)"`、`smooth{version,level,levels,pipeline,steps,palette}`、`projection` 同 v1（2:1 iso，logicalCell 64×32，atlasScale 2，terrainAnchorLiftPx 224，worldPerAtlasPx √2/128）、`categories` 含 `power`、tags 追加 `smooth-v2`。
- 内容：干净银白分面基座（无抖动）+ 冰蓝环带/冰肋 + 连续光晕的能量核心柱；L1 外圈破洞+报警体素，L2 环缺口 2 段+火焰+能量流减少，L3 环缺口 4 段+核心熄灭黑柱+火柱+红色报警+余烬；泰坦四级：完好 10 组冷却单元 + 4 座双曲冷却塔 → 逐级削顶/缺顶/倾斜/拦腰断/短柱。

### 4.2 建筑 v2（`build/building_atlas_v2.{png,json}`，2048×1248，md5 `5d174278855760af06350f9a7422977c`）

| 类型 | 中文名 | 分类 | 尺寸 | 精灵（intact / damaged / intact_red） |
|---|---|---|---|---|
| turret | 机枪塔 | defense | 1×1 | `turret_intact` / `turret_damaged` / `turret_intact_red` |
| missile_turret | 防空导弹阵地 | defense | 1×1 | `missile_turret_*` |
| radar | 雷达站 | support | 1×1 | `radar_*` |
| power_plant | 发电厂 | support | 1×1 | `power_plant_*` |
| barracks | 兵营 | infrastructure | 1×1 | `barracks_*` |
| depot | 补给仓库 | logistics | 1×1 | `depot_*` |
| repair_bay | 维修站 | logistics | 1×1 | `repair_bay_*` |
| extractor | 能量采集井 | economy | 1×1 | `extractor_*` |
| hq | 指挥中心 | command | 2×2 | `hq_*` |
| factory | 战车工厂 | production | 2×2 | `factory_*` |
| helipad | 停机坪 | aviation | 2×2 | `helipad_*` |
| refinery | 精炼厂 | economy | 2×2 | `refinery_*` |

- 每类 3 精灵 = `intact`（蓝 accent）/ `damaged`（受损：破洞/断件/火焰余烬，状态 `state:"damaged"`）/ `intact_red`（红 accent，`state:"intact"`,`accent:"red"`）；id、seed、模型、尺寸与 v1 完全一致（`seed = 1000 + ti*37 + (0|11) + (0|5)`）。
- 附加产物：`building_atlas_v2_labeled.png`（1428×4732 带标注）、`building_preview_v2_1x.png`、`building_preview_v2_2x.png`（4096×2496）。
- 视觉变化：建筑造型/调色板/明暗不变，仅 —— 顶面/墙面硬边 → 4× 超采样轻 AA；椭圆阶梯阴影 → 菱形解析渐变阴影；灯/窗/火炬硬圆光斑 → 径向柔光；烟/余烬按原 rng 序列超采样重画后降采样。IBL 轮廓、体素分面、每类标志物（雷达碟、冷却塔、烟囱、旋翼、天线、履带门等）全部保留。

### 4.3 演示页 `tactical_grid_v2.html`（4,074,425 B，md5 `a70cce70b44974704ec387d236eba827`）

- 生成：`tools/build_v2_html.py`（由 `build_fusion_html.py` 派生），输入 `tactical_grid_original.html` + `build/terrain_atlas.{png,json}` + `build/building_atlas_v2.*` + `build/fusion_atlas_v2.*`；注入脚本 `tools/demo_script.js`、`tools/buildings_ext.js`、`tools/fusion_ext.js`（三者零改动）+ **新增 `tools/v2_ext.js`**。
- 运行时合成图集：building v2（2048×1248）置顶 + fusion v2（1040×392）置 `y=OFF_Y=1248` → **2048×1640**，md5 `aef7ca173809d0d7ba169c1bb7307d0f`；合并 meta：`sprites 44 / types 14 / version 2.0.0 / categories 9（含 power）`、`fusion.offsetY 1248`、`smooth{version:"2.0.0", level:"light", pipeline:"tools/smooth_v2.py", building:{...}, fusion:{...}}`；8 个 fusion 精灵 `atlasRect.y += 1248` 且保留 `atlasCanvasY`。
- 页面：标题 `TACTICAL GRID // SMOOTH v2`、`BUILD 2.2.0`、brand-sub `// SECTOR-7G · SMOOTH OPS`；右栏新增 `STYLE` 行 `SMOOTH v2 · light`；底栏 `SMOOTH v2 ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS`（≤600px：`SMOOTH v2 · 14 UNITS`）；预置基地 14 栋（12 建筑 + `fusion_titan@+8,+6` + `fusion_ring@+10,+5`）= 29 格。
- `tools/v2_ext.js`：**统一修正小地图 14 类建筑点位**（v1 `buildings_ext.js` 的点位公式多加 `HALF_W/HALF_D` 落到画布外，v2 从 `origDrawMinimapBld()` 出发按 `(b.col+w/2, b.row+h/2)` 正确落点，颜色按损坏等级：`intact #00e5ff` / `damaged_l1 #ffd25c` / `damaged_l2 #ffb347` / `damaged #ff8a3d` / red accent `#ff5a44`，带黑色底线）；底栏/STYLE 文案；`window.__SMOOTH = {version, level, pipeline, meta, fixedMinimap:true}`（同时挂 `__BUILDINGS.SMOOTH`、`__TACTICAL.SMOOTH`）。
- 交互 API 与 v1 相同：`__BUILDINGS`（`stats/place/canPlaceAt/demolishAt/restoreBase/setAllState/setZoom/screenOf/tileToScreen/ghostState/buildMode…`）、`__FUSION`（`setBuildingDamage(uid,'damaged_l1'|'damaged_l2'|'damaged'|'intact')`、`setFusionDamage`、`stats`、`types`）、按钮 `#btn-state`（全部完整/受损 L3 切换）、`#btn-demolish`（拆除模式：左/右键点建筑）、`#btn-reset`（恢复预置基地）。
- 注意：`__BUILDINGS.spriteId(type,state,accent)` 中聚变忽略 accent，`damaged_l1/damaged_l2` 只能经 `__FUSION.setBuildingDamage` / `__BUILDINGS.setBuildingState(uid,state)` 切换；`setAllState('damaged')` 对聚变等价于 L3。

---

## 5. 关键文件 md5 / 大小（v2，light 档定稿）

| 文件 | 大小 (B) | md5 |
|---|---|---|
| `build/fusion_atlas_v2.png` | 159,933 | `7fe3c2cea7089e7e062819e27fb2a1ed` |
| `build/fusion_atlas_v2.json` | 12,542 | `635ca0e55541cf926defcb14807aff6c` |
| `build/fusion_atlas_v2_labeled.png` | 189,518 | `ff9fb7b80a4ee0ab17f3285e7286a038` |
| `build/fusion_preview_v2_1x.png` | 139,824 | `dec239b5b48467d3c5722f5d9dc410b4` |
| `build/fusion_preview_v2_2x.png` | 179,043 | `3ea9e0da59d121de0a00548425d3d643` |
| `build/ply2d_v2/index.json` | 1,899 | `93af3655c52aa7040e74772bf8bc081f` |
| `build/building_atlas_v2.png` | 381,047 | `5d174278855760af06350f9a7422977c` |
| `build/building_atlas_v2.json` | 36,188 | `b6747bfba38ba5c5b1e39e79b6d47aa2` |
| `build/building_atlas_v2_labeled.png` | 453,734 | `8236ebe55d5b50dd7c31baed299e1706` |
| `build/building_preview_v2_1x.png` | 346,446 | `451135b9a8a91e4b89d526e431930fd5` |
| `build/building_preview_v2_2x.png` | 451,827 | `b01e2f717b7fed771d14418706b578ea` |
| `tactical_grid_v2.html` | 4,074,425 | `a70cce70b44974704ec387d236eba827` |
| `tools/smooth_v2.py` | 27,400 | `fc2def1183aa3eb8dc770aa823eabac4` |
| `tools/gen_fusion_atlas_v2.py` | 17,034 | `86bf5e836719cd9310154a92139a0982` |
| `tools/gen_building_atlas_v2.py` | 10,622 | `03a6a1ff826e04f3c951180101023ad0` |
| `tools/build_v2_html.py` | 18,155 | `3b6c070cb3d72ba12ed3cb47b1c30b5a` |
| `tools/v2_ext.js` | 2,632 | `57924e1e87189b7f02437899382e8146` |
| `tools/shot_v2.py` | 11,849 | `31649b8df14582dd980c5e09410cdc58` |
| `tools/make_v2_compare.py` | 7,750 | `6ecfeb16c3c9bf693f2d05316ce6b330` |
| `tools/make_smooth_candidates.py` | 4,989 | `09cf6435881123217dbae494e8900a6d` |
| `tools/v2_scene.py` | 4,398 | `c0e57b772e3d903b0b1dd86294cd3f10` |
| `verify/verify_smooth_v2.py` | 76,178 | `bb7bfe3ba997d8223885081b00a3b373` |
| `verify/verify_smooth_v2_results.json` | 12,850 | `073072fa025eadd625e19c31445c33d3` |
| `verify/smooth_v2_diff_stats.json` | 6,077 | `92d9cf38439705e5ea742d847c8145fe` |
| `verify/cleanroom_smooth_v2.json` | 1,965 | `23cfb8f2e0ad1eb4c92fba797a629da2` |
| `build/smooth_v2/blind_pick.json` | 1,081 | `aba6fb89a856560592822687fd66d392` |

> 运行时合成图集（仅内嵌 HTML，不落盘）：2048×1640，md5 `aef7ca173809d0d7ba169c1bb7307d0f`（= `building_atlas_v2.png` 置顶 + `fusion_atlas_v2.png` 贴 `y=1248`，verify `B.combined_pixels_match` 逐像素 PASS）。
> 注：`verify_smooth_v2.py` 的 md5 会随脚本后续修补变化，以 `md5sum` 实测与 `verify/verify_smooth_v2_results.json` 为准；`README_v2.md` / 评审报告 / zip 的 md5 见交付消息。
> **交付 zip**：`../terrain-sprites-fusion-v2.zip` —— `terrain-sprites/` 整个可运行目录，排除 `__pycache__` / `*.pyc` / `*.log` / `.DS_Store` / 自测残留 `build/smooth_v2/_selftest`（`verify/verify_smooth_v2.log` 留在磁盘项目目录，不进 zip）；zip 大小 / 条目数 / md5 记录在交付说明与 zip 同目录的 `terrain-sprites-fusion-v2.zip.md5`（zip 无法自含自身 md5；`verify_smooth_v2_results.json` 的 G01–G04 只断言内容性质，不写 zip md5）。

### 5.1 截图（`shots/`）

| 文件 | 说明 |
|---|---|
| `demo_v2_base.png` | 桌面 1440×820 首屏：v6 地形 + 14 类全 intact |
| `demo_v2_overview.png` | zoom 0.62 全景：全部 14 类同屏 |
| `demo_v2_showcase.png` | zoom 1.7 特写：两台聚变（环 + 泰坦）平滑版 |
| `demo_v2_damaged.png` | STATE 全损：两台聚变 L3（断塔/缺口/熄核/火柱），TARGET 显示 `DAMAGED · 受损` |
| `demo_v2_levels.png` / `demo_v2_titan_levels.png` | 环 / 泰坦 四级损坏 L0→L1→L2→L3 并排 |
| `demo_v2_place.png` | 选「聚变·泰坦」蓝图：幽灵 + `BLUEPRINT · OK` / `2×2 @ col,row`（draw calls 7） |
| `demo_v2_blocked.png` | 悬停已占格 → `BLOCKED · OCCUPIED` |
| `demo_v2_demolish.png` | `demolishAt` 拆除 1 栋：14 → 13 |
| `demo_v2_mobile.png` | 手机 390×844（dsf2 → 780×1688）：BUILD 14 项、小地图、footer `SMOOTH v2 · 14 UNITS` |
| `compare_fusion_v1_vs_v2_1x.png` / `_2x.png` | 聚变 v1｜v2 逐状态并排（ring/titan × intact/L1/L3） |
| `compare_buildings_v1_vs_v2.png` | 12 类 × 6 列（v1｜v2 × intact/red/damaged） |
| `compare_building_zoom_v1_vs_v2.png` | 3× 放大：turret_intact / radar_intact / power_plant_intact / hq_damaged |
| `compare_scene_v1.png` / `compare_scene_v2.png` / `compare_scene_v1_vs_v2.png` | IsoScene 同屏场景 v1 与 v2 及上下对比 |
| `smooth_candidate_{A,B}_scene(.png/_2x.png)` | 定标候选 A/B 场景样张 |

---

## 6. 验证（`verify/verify_smooth_v2.py` → `verify/verify_smooth_v2_results.json`，日志 `verify/verify_smooth_v2.log`）

**71 / 71 PASS**（A 离线 11 · B HTML 静态 8 · C 干净副本 1 · D 桌面 41 · E 手机 4 · F 截图 2 · G zip 4）。

- **A 离线**（独立实现，不 import 生成器）：
  - `A01` v1 受保护 25 文件 md5 全等；`A02` 旧 7 个 zip md5 全等；
  - `A03` 聚变 v2：version 2.0.0 / smooth.level=light / 8 精灵 id·顺序·anchor·footprint·rectWH 与 v1 全等（topPx |Δ|≤1）；`A04` 建筑 v2：36 精灵 id 集合、类型/名称/分类/尺寸/状态、12 类型 tags 与 sprite 映射全等，anchor dy ∈ [−2,1]，`worldHeight≈height×0.0220967`；
  - `A05` 图集自洽：RGBA、尺寸==JSON、md5==JSON、44 矩形界内不重叠、矩形外 alpha 全 0；`A06` alpha 非空/无背景残留：44 精灵锚点不透明、四角透明、透明占比 ≥26%/35%、底菱形覆盖率 ≥0.818/0.49、不透明占比 0.20~0.85、建筑底行贴底；`A07` 几何 44/44：`anchor==footprint.center`、rect 宽 = cols×128、rect 高 = anchor.y + rows×32 (+0/1)、topPx 合法；
  - `A08` v1→v2 差分统计见 §3（写入 `smooth_v2_diff_stats.json`）；`A09` 定标：`DEFAULT_LEVEL=light`、`blind_pick.picked_level=light`、两图集 `smooth.level/levels` 一致；`A10` ply2d_v2 8 条 + index（format 2.0）；`A11` 标注/预览/对比图/候选样张 25 项齐全。
- **B HTML 静态 8/8**：标题/BUILD 2.2.0/brand-sub；`__BUILDING_META__` 44 精灵/14 类型/8 融合/smooth.level=light/categories 9 含 power；内嵌合成图集 2048×1640、md5 `aef7ca17…` == `meta.atlas.md5` == sources（building/fusion v2 md5）、逐像素 == building_atlas_v2 置顶 + fusion_atlas_v2 贴 y=1248；8 fusion `atlasRect.y == 原 y+1248` 且 `atlasCanvasY` 保留；合并元数据与源 JSON 逐字段相等。
- **C 干净副本 1/1**：只复制 10 个脚本/扩展 + `build/terrain_atlas.{png,json}` + `tactical_grid_original.html` 到临时目录（本 agent 工作目录 `v2work/cleanroom_smooth_v2`，不污染项目），依次跑 `gen_fusion_atlas_v2.py` → `gen_building_atlas_v2.py` → `build_v2_html.py` → **12 产物逐字节 md5 全部一致**（fusion png/json/labeled/preview1x/2x、building png/json/labeled/preview1x/2x、`tactical_grid_v2.html`、`ply2d_v2/index.json`），9.0s；记录 `verify/cleanroom_smooth_v2.json`。
- **D 桌面 1440×820（41 项，console error = 0）**：导出齐全 + `__SMOOTH{version:"2.0.0", level:"light", pipeline, fixedMinimap:true}` + atlas 2048×1640 + typeList 14；预置 14 栋/29 格/14 类型、融合在 `+8,+6`/`+10,+5`、占格与 MAP.lvl 一致、右栏无溢出、draw calls 3、`STYLE=SMOOTH v2 · light`、底栏文案；悬停泰坦/环/机枪塔/空的 TARGET 读数正确；损坏 API 四级 + 非法 uid/非聚变返回 false + `setFusionDamage('damaged_l2'→'intact')` + spriteId（ring/titan 4 档、turret 3 键）；L1 悬停卡 `DAMAGED_L1 · 受损 L1`；**小地图**：intact=14 青点（≥14px、包围盒落在按建筑坐标推算区域内、不触边）+ L1 黄点 + 全损=橙点且仅剩 ≤9 青色（地形相机视口标记，**无 v1 旧蓝点残留**）；STATE 全损/还原（`0 INTACT · 14 DMG` → 还原）；2×2 泰坦蓝图（幽灵 ok / `BLUEPRINT · OK` / `2×2 @ c,r` / calls 7）→ 点击放置（15/33 格/3 聚变/四格 uid 一致）→ 同格 `BLOCKED · OCCUPIED` 不再落子 → Esc 取消；合法性地形：`WATER/ROAD/SLOPE/POND/SNOW COVER/OCCUPIED/OUT OF MAP`，API 放水/占格返回 null，UI 悬停道路 `BLOCKED · ROAD` 无落子；1×1 环 UI 放置 → 右键拆除；旧建筑机枪塔 UI 放置 → `#btn-demolish` 拆除模式左键拆除；API 放泰坦 + `demolishAt`；`#btn-reset` 还原 14 栋；zoom 0.7/1.0/1.4 拾取泰坦/环/机枪塔正确；全局 damaged 态下新放聚变环 → `fusion_ring_damaged`、机枪塔 → `turret_damaged`，`restoreBase` 回 intact。
- **E 手机 390×844（is_mobile+has_touch，dsf2）4/4**：无横向溢出、BUILD 14 项、`STYLE=SMOOTH v2 · light`、触摸点选聚变·环 → 触摸落子到 15 栋/30 格/3 聚变并**自动退出放置模式**、console error = 0。
- **F 截图 2/2**：10 张 `demo_v2_*.png` 尺寸/非空/互异 md5 均正确（桌面 1440×820 ×9，mobile 780×1688），7 张对比图存在且 >500px。
- **G zip 4/4**：`unzip -t` 无错误；无 `__pycache__/*.pyc/*.log`；关键文件齐全；zip 内 v1 文件 md5 与磁盘一致。

### 复现步骤

```bash
cd terrain-sprites
python3 tools/gen_fusion_atlas_v2.py        # light 档；--level medium 可切档；--cam 0..3
python3 tools/gen_building_atlas_v2.py
python3 tools/build_v2_html.py              # → tactical_grid_v2.html
python3 tools/shot_v2.py                    # 全部 demo_v2_* 截图（可传名字只拍部分）
python3 tools/make_v2_compare.py            # 全部 compare_*.png
python3 verify/verify_smooth_v2.py          # 全量 71 项；SMOOTH_VERIFY_PHASE=offline|html|cleanroom|desktop|mobile|shots|zip 分段跑
```

---

## 7. 如何切回 v1 / 并存关系

| 想要 | 打开 / 使用 |
|---|---|
| v2 全部（推荐） | `tactical_grid_v2.html`（terrain v6 + 12 建筑 v2 + 2 聚变 v2，14 类同屏） |
| v1 聚变演示页（terrain v6 + 建筑 v1 + 聚变 v1） | `tactical_grid_fusion.html`（未改） |
| v1 建筑演示页（terrain v6 + 12 建筑 v1） | `tactical_grid_buildings.html`（未改） |
| 纯 terrain v6 | `tactical_grid_sprites.html`（未改） |
| v1 图集资产 | `build/fusion_atlas.*`、`build/building_atlas.*`、`build/ply2d/*`（未改，md5 见 `README_fusion.md` §11 / `README_buildings.md`） |

---

## 8. 双审闭环

| 环节 | 执行者 | 结论 | 报告 |
|---|---|---|---|
| 定标盲评（A/B 档） | 独立新子代理（未读 `levels.json`） | `PICK: A`（= light），MUST-FIX 无 | `build/smooth_v2/blind_pick.json` |
| 功能全量复核 | 独立新子代理（全新，s_000og3ma9mp） | **PASS WITH ISSUES**：0 Must-fix / 2 Minor（打包内 results json 为旧快照、`_selftest` 残留随包 → 均已修复并重打包；1 Notes：A02 在解压副本内 SKIP）。独立实测：v1 保护 25 文件+7 zip 全一致、zip 解压重跑 12 产物逐字节一致、浏览器 22/22 PASS console 0、README §5 表 26/26 相符 | `verify/functional_review_smooth_v2.md` + `verify/review_artifacts/smooth_v2/` |
| 审美评审（迭代到 ACCEPT，每两轮换新） | 独立新子代理（全新，s_000oIM3Dhdg）· 第 1 轮 | **ACCEPT**（可交付，0 阻断 Must-fix），综合 **8.4 / 10**：平滑到位 8.5 · 干净去抖 9.0 · 造型辨识 7.5 · 光影落地 8.5 · 地形融合 8.5 · 演示观感 8.5 · 相较 v1 进步 8.5。对照同类顶尖等距 2.5D 资产：v1 的棋盘抖动/碎点发光/过白/阶梯阴影四项明显改善，14 类标志物与体素分面保留完整，聚变与 12 类建筑在 v6 地形上同屏统一、落地自然，未引入脏边/黑白描边/色带断层/烟雾溢色。Nice-to-have（非阻断，留待后续版本）：N1 1px 门牌/屋顶编号（兵营 `B-02` 等）AA 后对比度下降；N2 受损烟柱略偏圆 blob；N3 采集井 1px 细天线略淡；N4 顶面奇偶色阶残留极小（目检无双重色） | `verify/aesthetic_review_smooth_v2_round1.md` + `verify/review_artifacts/smooth_v2_aesthetic/` |

> 双审均一次通过：功能复核 0 Must-fix（2 Minor 打包问题已修复重打），审美评审第 1 轮直接 ACCEPT，无需进入第 2 轮。

---

## 9. 已知备注 / 设计取舍

1. **「稍微」的边界**：盲评选择 light（ss=4、轻 AA、渐变阴影/柔光）而不是 medium（ss=6、边缘更软）；v2 轮廓 IoU 聚变 ≥0.957、AA 像素从 256 → 2 479，说明是「轻 AA」而非矢量化。若未来要更净一档，可切 medium，但不建议在其上再加模糊。
2. 建筑 v2 的 `anchor.y` 与 v1 有 0~2 px 的画布取整差（见 §3 注），**世界落点、footprint、拾取/幽灵/蓝图全部不变**；若有下游脚本直接硬编码 v1 建筑精灵的 `atlasRect` 像素坐标，请改用 `anchor`/`footprint` 语义字段。
3. 聚变 v2 的 `topPx` 有 ±1 px 取整差（仅 `fusion_titan_damaged` 79→80，`height` 39.5→40.0），来自超采样顶裁对齐。
4. `build/smooth_v2/_selftest/` 是 `python3 tools/smooth_v2.py` 的 `__main__` 自检输出（临时文件，已删除、不进 zip；需要时重跑该命令即可再生成）。
5. v1 建筑演示页（`buildings_ext.js`）的小地图点位偏移 bug 只在新页 `tactical_grid_v2.html`（`v2_ext.js`）修复；按「不改 v1 产物」约束，未回改 `buildings_ext.js`。