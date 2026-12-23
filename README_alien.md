# XENO TERRAIN v1 · 异星主题地块（alien atlas + 等距演示页）

> 与 `tactical_grid_v3.html` 同源的「TACTICAL GRID」像素风战术大地图系列新题材：一套**独立**的 52 精灵异星地表图集（不并入 v6 图集，不改现有游戏页）。
> 产物目录：`build/alien/`（图集）+ `tools/gen_alien_atlas.py`（生成器）+ `tools/build_alien_demo.py`（演示页打包器）+ `tactical_grid_alien.html`（演示页）+ `shots/alien_grid_{day,night}.png`（截图）。

---

## 1. 文件清单

| 文件 | 说明 |
|---|---|
| `build/alien/alien_atlas.png` | 主图集 1024×2016 RGBA，8 列 × 7 行，cell 128×288，52 个精灵（末 4 格空） |
| `build/alien/alien_atlas_glow.png` | 自发光层（同尺寸，黑底仅发光像素；夜间用 `screen`/`lighter` 叠加） |
| `build/alien/alien_atlas.json` | 元数据：`tiles[]`（name/kind/material/level/variant/zh/desc/col/row/cell/anchor/footprint）、`materials`、`liquid`、`objects`、`heightTint` 等 |
| `build/alien/alien_labeled.png` | 标注联系表 1114×2418（每格标 name + 中文名） |
| `tools/gen_alien_atlas.py` | 图集生成器（自包含，numpy + PIL，~1.1 s） |
| `tools/build_alien_demo.py` | 把图集/发光图/JSON 内嵌成单文件 HTML 演示页（~570 KB） |
| `tactical_grid_alien.html` | 等距演示页：白昼 / 夜间生物荧光 / 液面 4 帧动画 / 网格 / 放大 1.5× / 换 seed / 悬停显示地块信息 / 52 格 TILE INDEX 缩略条 |
| `shots/alien_grid_day.png` / `shots/alien_grid_night.png` | 1440×1420 演示页截图（seed 7） |

重新生成：
```bash
cd terrain-sprites
python3 tools/gen_alien_atlas.py        # → build/alien/*
python3 tools/build_alien_demo.py       # → tactical_grid_alien.html
```

## 2. 投影契约（与 v6 地形完全一致）

- 逻辑菱形 64×32 → 图集菱形 **128×64**（2× NEAREST 导出）。
- 单元格 64×144 → 图集 **128×288**；`DY0=112`（地面菱形顶角距 cell 顶的图集 px）。
- 锚点：逻辑 (32, 128) → 图集 **(64, 256)**（地面菱形中心）。
- 柱体每升 1 级抬升 `LIFT=16` 逻辑 px → 图集 **32 px**（`liftPerLevel = 32`）。
- 相邻格放置偏移（图集 px）：列 +1 → `(+64, +32)`；行 +1 → `(-64, +32)`；绘制顺序按 `d = r + c` 升序（同 d 内 r 升序），物件在本地块之后画。

## 3. 题材与调色

- 深空异星地表：紫靛苔原 + 青蓝生物荧光 + 熔岩橙裂壳 + 赭红赤砂 + 暗紫晶岩；统一「青色生物光 / 洋红孢子光 / 琥珀热光」三色发光语言，与既有单位（钢灰 + 青灯 + 琥珀警示）的 UI 色系可共存。
- 全部为像素硬边（无抗锯齿模糊），自发光图只保留发光像素，方便运行时夜间叠亮。

## 4. 图集内容（52 精灵）

### 4.1 平地块（5 材质 × 4 变体 = 20）`kind=flat`
| 材质 | 中文 | 说明 | 名称 |
|---|---|---|---|
| `xmoss` | 紫苔原 | 紫靛色异星苔原：发光青苔簇 + 粉色孢子花 + 淡紫浮游孢子点 | `xmoss_v0..3` |
| `xash` | 灰烬壳 | 火山灰结壳：冷灰玄武岩壳夹熔岩裂纹（余烬发光）+ 浮石粉尘 | `xash_v0..3` |
| `xcrys` | 晶岩地 | 暗紫晶岩基岩：棱面碎块 + 青/紫晶簇碎屑（晶芯发光） | `xcrys_v0..3` |
| `xsand` | 赤砂 | 赭红赤砂：风成波纹 + 青绿矿砂粒 + 深色砾石与玻璃珠反光 | `xsand_v0..3` |
| `xbio` | 菌毯 | 青蓝色菌毯：膜胞格纹 + 发光脉络与荧光囊（粉/琥珀/青） | `xbio_v0..3` |

### 4.2 柱体 / 台地（4 材质 × LV1–LV5 = 20）`kind=column`
- `xmoss_h1..h5`（紫苔原台地，顶面青苔；与 v6 的紫苔原风格一致）
- `xash_h1..h5`（灰烬壳台地，熔岩裂纹侧壁）
- `xcrys_h1..h5`（晶岩柱，晶棱高光）
- `xbio_h1..h5`（菌毯台地，发光脉络垂壁）
- `xsand` 无柱体（只出平地）。

### 4.3 酸液池（4 帧）`kind=liquid`
- `xacid_f0..f3`：深绿发光酸液菱形池，亮纹流动；`liquid.fps = 6`，演示页按 170 ms 循环 4 帧。

### 4.4 物件（8）`kind=object`
| 名称 | 中文 | 说明 |
|---|---|---|
| `crystal_s` | 小晶簇 | 3 根青/紫小晶柱，晶芯发光 |
| `crystal_l` | 晶柱群 | 5 根高晶柱簇（最高 64px），晶芯发光 + 浮空辉点 |
| `shroom_a` | 发光菇 | 3 朵青/紫发光小蘑菇，菌盖斑点发光 |
| `shroom_b` | 巨菇树 | 粗菌柄 + 洋红大菌盖的巨菇，青色发光斑 |
| `tendril` | 卷须 | 3 根螺旋卷须，吸盘与顶端发光球 |
| `pod` | 孢子荚 | 3 枚半埋孢子荚（琥珀/青绿），发光裂缝 |
| `obelisk` | 异星碑 | 斜立黑曜石碑，青/粉发光符文与裂纹 |
| `spore_grass` | 孢草簇 | 8 根细茎 + 发光孢球（粉/青/琥珀） |

图集排布（8 列 × 7 行）：
- 行0 `xmoss_v0..3 | xash_v0..3`
- 行1 `xcrys_v0..3 | xsand_v0..3`
- 行2 `xbio_v0..3 | xmoss_h1..h4`
- 行3 `xmoss_h5 | xash_h1..h5 | xcrys_h1..h2`
- 行4 `xcrys_h3..h5 | xbio_h1..h5`
- 行5 `xacid_f0..f3 | crystal_s | crystal_l | shroom_a | shroom_b`
- 行6 `tendril | pod | obelisk | spore_grass`（+ 4 格空）

## 5. 演示页 `tactical_grid_alien.html`

- 单文件自包含（内嵌图集 + 发光图 + JSON 的 base64，约 570 KB），2D canvas 等距渲染，无外部依赖。
- 默认地图 18×12 格（seed 7，可用输入框换 seed）：大尺度噪声划分材质带（紫苔原 / 晶岩地 / 灰烬壳 / 菌毯 / 赤砂）→ fbm 阶梯化高度 LV0–LV5（边缘压低、中心抬升；xsand 只出平地）→ 低洼处生成酸液池 → 按材质概率撒物件（异星碑 / 巨菇 / 晶柱群 / 孢子荚…）。
- 控件：`☾ 夜·生物荧光`（快捷键 N）、`◉ 液面动画`（A）、`# 网格`（G，含悬停高亮菱形）、`⤢ 放大`（1× / 1.5×）、seed + `换一张`；鼠标悬停地块在状态栏显示 `(c,r) 名称 · 材质 · 等级 · 物件说明`；底部 TILE INDEX 列出 52 个精灵缩略图，点击显示说明。
- 夜间模式：整体暗化 82% 后，地面微光用 `screen` 混合 0.55 透明度、物件与酸液用 `lighter` 0.92 叠加发光层，避免「满地雪花噪点」。
- URL hash：`#night` 夜间、`#seed=12` 指定种子、`#still` 停动画、`#zoom` 1.5×。

## 6. 自检结论

- 图集：1024×2016 RGBA，52 精灵全部成形，标注联系表人工目检通过；已知可微调项：`xcrys_v*` 晶屑偏小偏暗、`xsand` 波纹对比略强、`xacid` 气泡不显眼（不影响使用）。
- 演示页：白昼 / 夜间两套截图验证，地形层次、物件分布、酸液池、HUD、TILE INDEX 条均正常；夜间发光分层后主体（蘑菇/晶柱/异星碑/孢子荚/符文）清晰可辨。

## 7. 未决 / 后续可选

- 是否把外星图集并入 v6 图集或接入 `tactical_grid_v3.html`（待用户指定）；当前为独立题材产物。
- xcrys 平地加粗晶片 / 提亮基岩、xsand 波纹降对比、xacid 加亮纹与气泡（可选美术微调）。
## 8. v2（异星图集 / 演示页）：冰层 + 荒芜异星主题 + 水岸过渡

- 生成器：`tools/gen_alien_atlas_v2.py`（import v1 的 warp/emit_h/pdisc/_shard 等，FLAT_DEFS/MATS 扩展后复用 v1 的 make_flat/mat_td；make_column_v2 拷贝 v1 并加新材质峭壁分支；~4 s 重生成）。
- 演示页：`tools/build_alien_demo_v2.py` → 覆盖同名 `tactical_grid_alien.html`（~1.7 MB）。
- 图集：`build/alien/alien_atlas.png` 1024×6336 RGBA（8 列 × 22 行，173 精灵）+ `alien_atlas_glow.png` + `alien_atlas.json`（v2.0.0）+ `alien_labeled.png`（1114×7578）。
- **新材质 6 种**：`xice` 冰层（4 flat + LV1–5 柱）、`xrock` 风蚀岩漠、`xdust` 尘漠、`xrust` 锈壤、`xbone` 骨原、`xslag` 熔渣地（各 4 flat + LV1–5 柱）。
- **水体 2 种**：`xwater` 4 帧（新水体，深蓝 + 冷色浪纹）、`xacid` 4 帧（保留）。
- **新物件 11 个**：hoodoo 风蚀柱、spire 尖塔岩、ribcage 巨兽肋骨、skull 头骨、deadtree 枯树、drybush 枯丛、wreck 残骸、boneheap 骨堆、ice_spike 冰锥、ice_boulder 冰岩、frozen_shrub 冻灌木。
- **主题切换**（`themes`）：`异星·生物发光`（xmoss/xash/xcrys/xsand/xbio/xice）与 `荒芜异星`（xrock/xdust/xrust/xbone/xslag/xice）；`pickMat` 按主题阈值表选材质，冰层由独立噪声叠加（~0.65 概率阈值 0.655）在任一主题都可能出现成片冰台地。
- **岸线过渡（水陆交界变化）**：
  - 陆地侧：每个材质 4 条边 `{mat}_sh_{edge}`（11 材质 × 4 边 = 44）：湿岸带 + 浪沫/断渣线 + 材质碎屑（ice=碎冰屑、pebble、moss、bio、crys、sand、dust、ash、rust、bone、slag）；冰岸带改用「由浅到深的湿冰 + 亮碎冰块 + 深蓝描边」。
  - 水侧：`xwater_foam_{edge}`（浪沫/气泡）与 `xwater_ice_{edge}`（浮冰块 + 碎冰渣，薄冰渣带 0.17 + 带外独立浮冰，透明缝隙露深色水）。
  - 方向约定：`nw`=U:0（邻居 c−1）、`se`=U:64（c+1）、`ne`=V:0（r−1）、`sw`=V:64（r+1）；`edgeNames=["nw","ne","sw","se"]`。
  - 演示页 `applyShores(cells)`：陆地 LV0 邻水 → `{mat}_sh_{edge}`；水邻 `xice` LV0 → `xwater_ice_{edge}`，否则 `xwater_foam_{edge}`；地图外边界 → foam。
- **夜间修复（夜·生物发光只能看到光）**：夜间遮罩从重压暗改为 `rgba(10,16,50,0.46)` 薄罩，先正常绘制白天地形/柱体/物件/岸线，再 `drawGlow` 两遍（`screen` 0.62 含岸线 glow，`lighter` 0.92 发光层叠在物件/液体上）→ 夜间地形清晰可见。
- **岸线样张模式**：按钮 `# 岸线样张` 或 hash `#lab`（3×3 块：中心 1 格陆地 + 8 格水，24 岛 × 12 材质，水类型交替，专门看碎冰/浪沫/湿岸带）；退出 lab 回主题模式。
- 交互页其它：主题按钮、seed 输入、液面动画、网格、放大、TILE INDEX 按 section 分组（异星平地 / 异星柱体 / 荒芜平地 / 荒芜柱体 / 冰层 / 水体 / 异星物件 / 荒芜物件 / 冰层物件 / 岸线过渡）；悬停显示岸线 sprite 名。
- URL hash：`#seed=N`、`#night`、`#still`、`#zoom`、`#barren`（荒芜主题）、`#lab`（岸线样张）。
- 截图：`shots/alien_v2_day.png`、`shots/alien_v2_night.png`、`shots/alien_v2_barren.png`、`shots/alien_v2_lab.png`。
- 在线 app：app_17mgaz3wss3（已更新为 v2）。

### 8.1 物件尺寸（主次修正）

- 物件一律作为“次要装饰”缩成超小道具：`gen_alien_atlas_v2.py` 里 `OBJ_SHRINK`（各物件 0.28–0.46 倍）+ `_shrink_obj()` 绕地面接触点 (32,131) LANCZOS 重采样（alpha 与发光蒙版同步缩）。骷髅/碎骨/枯灌 ≈0.28–0.34、尖岩/风蚀柱/晶簇 ≈0.38–0.46；原 30–74 px 高 → 约 10–28 px，地形台地/柱体成为绝对主体，物件退为点缀。重生成后 `alien_atlas.png` 与 `alien_atlas_glow.png` 同步更新。
