# TACTICAL GRID // FUSION v1 — 独立功能/正确性复核报告

- 复核员：全新独立子代理（此前未参与本任务）；未复用既有 verify 脚本的结论，断言全部独立编写。
- 复核时间：2026-12-21（Asia/Shanghai）
- 项目根 P：`/home/user/Doubao/chats/38461200079432194/terrain-sprites`
- 复核脚本与原始结果：本目录 `scripts/`、`results/`（offline_review_results.json / desktop_review_results.json / mobile_review_results.json / minimap5.json 等）

## 结论：**PASS WITH ISSUES**

核心交付（图集契约、8 精灵、演示页 14 类型、放置/拦截/拆除/多级损坏、spriteId 回归、桌面+手机交互、零 console 报错、可复现生成、旧产物零改动）全部独立实测通过。
遗留 1 个 Major（小地图 fusion 分级标记不可见，系与 buildings v1 基线同源的坐标缺陷，非 fusion 新增回归）、若干 Minor/Nit（文档 md5 滞后、占位符未填、index.json 绝对路径、shadow 椭圆微凸菱形）。

---

## A. 源与归档 —— PASS

| 项 | 结果 | 证据/数字 |
|---|---|---|
| 源 ring HTML 未改、与上传件逐字节一致 | PASS | `92f2f92babc01484a1a9c5348bc5aa96`（P/source 与 attachments 双侧 md5 相同，期望值一致） |
| 源 titan HTML 未改、与上传件逐字节一致 | PASS | `5f73506bb4cf3f02f111420dda74d30e` |
| 旧产物 md5 全部保持原值（12 项） | PASS | terrain_atlas.png `2a7d7b2e…`、tactical_grid_sprites.html `a42956e0…`、README.md `46ff05b7…`、building_atlas.png `11557662…`、building_atlas.json `b0b18661…`、building_atlas_labeled.png `88ab9d86…`、building_preview_1x.png `7c8528c1…`、building_preview_2x.png `4266d956…`、tactical_grid_buildings.html `cb573571…`、buildings_ext.js `8b8ac14ff…`、build_buildings_html.py `58a57a0c…`、gen_building_atlas.py `a12dc8f1…` —— 逐项 md5 比对一致 |
| 旧地形 v6 附加文件未改（demo_script.js / gen_terrain_atlas.py / shot_demo.py / terrain_atlas.json） | PASS | 解压 v6 zip 逐项 md5 比对，4/4 IDENT |
| 旧 zip 未动 | PASS | `../terrain-sprites-v6.zip` `15b6b0ac06…`；`../terrain-sprites-buildings-v1.zip` `84821c0f8c…` |
| README_buildings.md 未改 | PASS | 磁盘 md5 `7491eb5993…`，与 buildings-v1 zip 内同名文件一致 |
| 生成器可重复运行（干净副本） | PASS | 在 agent 私有临时目录复制脚本/输入后依次跑 `gen_fusion_atlas.py` + `build_fusion_html.py`：fusion_atlas.png/.json、labeled、preview_1x/2x、tactical_grid_fusion.html 6 项与 P 下产物**逐字节 md5 一致**；确定性（无随机数/时间依赖）成立。未触碰 P/build 下最终产物。 |

## B. 图集契约 —— PASS（含 1 Nit）

| 项 | 结果 | 证据/数字 |
|---|---|---|
| PNG 尺寸 / RGBA / 透明底 | PASS | `1040×392`，4 通道；四角 alpha 均为 0；8 个精灵 rect 之外逐像素扫描，非零 alpha 像素数 = **0**（无网格/扫描线/HUD 残留） |
| JSON 自洽：atlas.md5 | PASS | `63f6d0469eefde7b6a81ce6854a3d5ff` == 实际 PNG md5 |
| 类型 2 / 精灵 8 / 每类型 4 状态 | PASS | types=[fusion_ring, fusion_titan]；sprites=8；状态集合 {intact, damaged_l1, damaged_l2, damaged}；damageLevels 0/1/2/3；sprites 映射键与 damageLevels 键一致 |
| 字段齐全 | PASS | 每条精灵含 id/type/name/nameZh/category/size/state/accent/tags/damageLevel/atlasRect/anchor/footprint/topPx/height/worldHeight/localBBox（缺字段扫描 = 0） |
| category / tags | PASS | category=`power`；tags 均含 `fusion`、`reactor`、`power` |
| rect 落在画布内、互不重叠 | PASS | 8 条 rect 全在 1040×392 内；两两矩形无交集 |
| 同类型 4 状态两两有像素差异、intact≠damaged 显著 | PASS | ring 差异像素：intact~l1=342、~l2=1243、~l3=3030、l1~l2=957、l1~l3=2772、l2~l3=2161；titan：1982/8816/13046/7801/12151/8873 |
| 受损态可辨（破洞/缺口/熄灭核心/焦黑/火焰） | PASS | 颜色统计（alpha 内像素）：ring intact 冰蓝 2559 / 暖色 0 / 暗色 693 → L3 冰蓝 1659 / 暖色 99 / 暗色 2062；titan intact 7456 / 0 / 6728 → L3 3545 / 233 / 10254。L3 冰蓝锐减、暗色与暖色上升；标注图/预览图目视确认断塔、缺口、黑柱、火柱 |
| 源配色保留（银白+冰蓝发光+青蓝格栅） | PASS | 精灵主色为 silver/silverL/steel/ice/core，与源 HTML PAL 一致；compare 截图对照源 canvas |
| localBBox 与实际 alpha 紧 bbox | Nit | JSON localBBox 比紧 bbox 宽松 1px（如 ring_intact 紧 bbox [1,8,126,91]，JSON [1,8,127,92]）。与 building_atlas.json 既有约定一致（既有精灵 localBBox 即 rect 外廓），不影响落地/拾取 |

## C. 锚点 / 落地几何 —— PASS（含观察项）

| 项 | 结果 | 证据/数字 |
|---|---|---|
| anchor == footprint.center | PASS | 8/8 一致；ring anchor=(64,60)、titan anchor=(128,125) |
| footprint 六点与 128·cols / 64·rows 一致 | PASS | ring 128×64（top[64,28] right[128,60] bottom[64,92] left[0,60]）；titan 256×128（top[128,61] right[256,125] bottom[128,189] left[0,125]）；center 为上下顶点中点，左右顶点与 center 同 y |
| anchor 约定与 building_atlas.json 既有 1×1/2×2 一致 | PASS | 抽样既有精灵，anchor 同样 == footprint.center |
| localBBox 在 atlasRect 内 | PASS | 8/8 在内 |
| 模型坐在底菱形上、不明显出瓦片 | PASS（观察项） | 菱形外像素分解：**底缘以下（入土）像素 = 0**；菱形两侧/上下带外像素：ring ≈2.9k、titan ≈7.0–8.4k，主要集中在顶部顶点附近（向上塔体/上半圆环墙，允许项）；中腰带最大横向外凸约 ring ≤56px、titan ≤111px（位于近顶行 28/61）。未发现明显悬浮或穿墙 |
| 接触阴影在底菱形内 | 观察项 | 阴影为 5 层同心椭圆（alpha 38→70），hw/hh 被 cap 在 64·cols / 32·rows；对角方向椭圆略凸菱形（见缺陷 #3），外缘无入土像素 |

## D. ply2d 切片条 —— PASS（含 1 Nit）

| 项 | 结果 | 证据/数字 |
|---|---|---|
| 8 条 stack.png + .stack.json + index.json | PASS | ring 4 条（13 层，128×691）；titan intact/L1/L2 各 22 层（256×2597 / 2597 / 2591）；titan damaged 17 层（256×1552） |
| 帧高连续、不重叠、不超 sheetHeight | PASS | 逐帧校验：下一帧 y == 上一帧 y+h；末帧底 ≤ sheetHeight；PNG 实际高 == sheetHeight |
| frameWidth == 精灵 W；zLevels 递增；order=bottom-to-top | PASS | ring 128 / titan 256；zLevels 0..N-1 严格递增；order 字段 `bottom-to-top` |
| index.json 与各 stack.json 自洽 | PASS | 帧数/宽高与索引一致 |
| index.json 内嵌机器绝对路径 | Nit | `file`/`json` 字段为 P 绝对路径；干净副本重跑后路径不同（stack PNG/JSON 其余内容逐字节一致）。建议改为相对路径 |
| 像素级叠放还原 | 未做全量重建 | 仅做结构/尺寸/连续性校验；未把切片逐条叠回与图集精灵做像素比对（受限项，见末节） |

## E. 演示页静态与内嵌图集 —— PASS（含 1 备注）

| 项 | 结果 | 证据/数字 |
|---|---|---|
| 标题 / 版本 | PASS | `<title>TACTICAL GRID // FUSION v1</title>`、`BUILD 2.1.0`；HTML 3,599,772 B |
| 元数据 44 精灵 / 14 类型 / fusion 8 | PASS | `__BUILDING_META__` 解析：sprites=44、types=14、fusion.spriteCount=8；fusion 类型顺序 [fusion_ring, fusion_titan] |
| 内嵌合成图集尺寸 | PASS | 2048×1644，OFF_Y=1252 |
| 合成图集 md5 == meta.atlas.md5 | PASS | `3d54348859b810d6b6fb8b642e5a7d66` |
| 合成图集像素 == building+fusion 拼接 | PASS | 上半 == building_atlas.png 逐像素；下半（y=1252 起）== fusion_atlas.png 逐像素 |
| fusion rect.y 偏移 / atlasCanvasY | PASS | 8 条 fusion rect.y = 原图集 y + 1252；atlasCanvasY 保留原坐标；偏移异常清单为空 |
| JS 语法 / 运行时错误 | PASS | 桌面与手机两轮真实浏览器会话 console.error / pageerror / requestfailed 均为 **0** |
| 外部网络请求 | 备注 | 全页仅 1 个外部 URL：`https://unpkg.com/three@0.160.0/build/three.module.js`（importmap）。该引用继承自原始 v1 演示页与 buildings v1 基线（旧文件 md5 未变，非 fusion 新增）；离线/内网环境需把 three.js 本地化 |
| 自包含资源 | PASS | 地形/建筑/聚变图集全部 base64 内嵌；无缺失图片/字体/@import |

## F. 桌面真实浏览器交互（1440×820，swiftshader）—— PASS

| 项 | 结果 | 证据/数字 |
|---|---|---|
| 首屏预置 14 栋 / 29 格 / 14 类型 | PASS | stats total=14、cells=29、types=14、intact=14、damaged=0；右栏 `14 · 29 CELLS` / `14 INTACT · 0 DMG` |
| 预置 2 座聚变 intact | PASS | fstats total=2、byState.intact=2；titan @(129,107)、ring @(131,106) |
| BUILD 列表 14 项、融合两项可点选 | PASS | `.build-item` 计数=14；点选「聚变·泰坦」进入放置模式（mode.type=fusion_titan，active=1） |
| 2×2 蓝图幽灵 + TARGET OK + 坐标 + spriteId | PASS | 幽灵 {col:124,row:110,ok:true,reason:OK,spriteId:fusion_titan_intact}；蓝图网格可见；TARGET `BLUEPRINT · OK`、`2×2 @ 124,110`、名称含「泰坦」 |
| 点击放置 2×2 → 15 栋 / 33 格 | PASS | 放置后 n=15、titan @(124,110)、state intact、size [2,2]；stats total=15、cells=33；fusion 总数=3；四格占用映射一致；右栏 `15 · 33 CELLS` / `15 INTACT · 0 DMG` |
| 同格再点被 OCCUPIED 拦截 | PASS | 幽灵 ok=false、reason=OCCUPIED；TARGET `BLOCKED · OCCUPIED`；建筑数不增（15→15）；状态栏 `BLOCKED · OCCUPIED` |
| Esc 取消放置模式 | PASS | mode=null、ghostMesh.count=0、蓝图网格隐藏 |
| 非法地形拦截覆盖 WATER / ROAD / SLOPE（+OCCUPIED/OUT OF MAP/POND/SNOW COVER） | PASS | 全图扫描 reason 集合含 WATER、ROAD、SLOPE、OCCUPIED、POND、SNOW COVER；越界 (255,192)=OUT OF MAP；WATER 格 place 返回 null、已占格 place 返回 null |
| 道路格悬停拦截、点击不放置 | PASS | 幽灵 reason=ROAD、TARGET `BLOCKED · ROAD`；点击后建筑数不增、状态栏含 ROAD |
| 1×1 ring 放置 | PASS | 合法空位 (117,100) 幽灵 OK → 点击放置；n=16、last=[fusion_ring,117,100,intact]、fusion=4 |
| 右键拆除 ring | PASS | 先退出放置模式后右键；目标 uid 建筑消失、n 回到 15、fusion=3；状态栏 `DEMOLISHED · 聚变电站·环 @ 117,100` |
| API 放置 2×2 titan + demolishAt 拆除 | PASS | place 成功 → demolishAt(col,row) 返回 true、目标消失 |
| STATE 按钮全损 → 两座融合变 L3 | PASS | 全损后 damaged=14、intact=0；两座融合 state=damaged、spriteId 以 `_damaged` 结尾；右栏 `0 INTACT · 14 DMG`；再点恢复 intact |
| 损坏 API：L1/L2/L3/intact + 数字 0..3 + 'l1'/'l2' 规范化，且只影响目标 | PASS | 序列 1→damaged_l1/fusion_titan_damaged_l1；2→damaged_l2/…_l2；3→damaged/…_damaged；0→intact/…_intact；'l1'→damaged_l1；'l2'→damaged_l2；期间另一座 ring 始终 intact；非法 uid 返回 false；对非融合建筑调用返回 false |
| **专项 spriteId 回归**（修复后实测） | PASS | `fusion_titan/damaged_l1/blue`→fusion_titan_damaged_l1；`fusion_titan/damaged_l2/blue`→…_l2；`fusion_ring/damaged_l1/blue`→…_l1；`fusion_ring/damaged_l2/blue`→…_l2；`fusion_ring/damaged/blue`→fusion_ring_damaged；`fusion_ring/intact/red`→fusion_ring_intact（red 回落蓝方）；`fusion_titan/intact/red`→fusion_titan_intact；旧类型 `hq/intact/blue`→hq_intact、`turret/intact/blue`→turret_intact。（注：`turret/damaged/red`→turret_damaged 为**基线既有行为**——图集未导出 damaged_red 精灵，damaged 态忽略 accent；非缺陷） |
| 小地图分级着色 | 见缺陷 #1 | 仪器埋点确认 fusion 包装按 L1 `#ffd25c` / L2 `#ffb347` / L3 `#ff8a3d` 设置 fillStyle 并调用 fillRect；但落点在画布下缘之外（高 65px，点 y≈67.5），画面上不可见 |
| 缩放拾取 0.7 / 1.0 / 1.4 不漂移 | PASS | 三档缩放 titan/ring 锚点拾取均命中对应类型 |
| 普通 / 放置模式 draw call 受控 | PASS | 闲置 calls=3（地形+物件+建筑）；放置/幽灵模式 calls=7 |
| 右栏无溢出、文档宽度不超视口 | PASS | 右栏 scrollHeight 733 ≤ clientHeight 732(+2)、scrollWidth 219 ≤ 218(+2)；docScroll=1440=innerWidth |
| RESET BASE 恢复 14 栋 | PASS | n=14、total=14、cells=29、fusion=2、intact=14 |
| 全局受损态下放置 | PASS | setAllState('damaged') 后 place ring → state=damaged、spriteId=fusion_ring_damaged；restoreBase 后全部 intact、14/29 |
| 桌面 console 零报错 | PASS | console.error / pageerror / requestfailed 列表为空 |

## G. 手机 390×844（dsf2, is_mobile, has_touch）—— PASS

| 项 | 结果 | 证据/数字 |
|---|---|---|
| 无横向溢出 | PASS | documentElement.scrollWidth=390、body.scrollWidth=390；右栏 overflowX=hidden，scrollWidth 118 ≤ clientWidth 116(+4) |
| 初始 BUILD 14 项 / 14 栋 / fusion 2 | PASS | items=14、stats.total=14、fstats.total=2、calls=3 |
| 融合项标签渲染正常 | PASS | `聚变·环 1×1 · PWR`、`聚变·泰坦 2×2 · PWR`，无串字/乱码 |
| tap 选「聚变·环」→ tap 合法格放置并自动退出放置模式 | PASS | tap 前 mode=fusion_ring；tap (122,102) 后 n=15、last=[fusion_ring,122,102]、mode=null（自动退出）、fusion=3、cells=30 |
| 放置后仍无横向溢出 | PASS | scrollWidth=390、body=390 |
| 手机 console 零报错 | PASS | 无 console.error / pageerror / requestfailed |

## H. 截图（7 张）—— PASS

| 文件 | 尺寸 | 目视核对 |
|---|---|---|
| demo_fusion_base.png | 1440×820 | 预置基地：12 既有建筑 + 底部 titan/ring 两座 intact，统计 14·29，无 HUD 遮挡 |
| demo_fusion_showcase.png | 1440×820 | 两台聚变同屏完整：titan 四塔+核心、ring 环体+核心；银白冰蓝冷色；BUILD 末行两融合项带图标 |
| demo_fusion_damaged.png | 1440×820 | 两台 L3：断塔/残柱/倾斜残塔、黑熄核心、火柱；TARGET `DAMAGED · 受损` 2×2 @ 129,107；统计 0 INTACT · 14 DMG |
| demo_fusion_levels.png | 1440×820 | ring 四级并排 L0→L1→L2→L3，冰蓝核心逐步熄灭、缺口/火焰递增；底栏 `FUSION STATE · 聚变电站·环 → L3 严重` |
| demo_fusion_place.png | 1440×820 | titan 蓝图：半透明青色幽灵 + 菱形蓝图 + `BLUEPRINT · OK` 2×2 @ 120,98；PLACING 标记 |
| demo_fusion_mobile.png | 780×1688（390×844 @2x） | 窄屏三栏布局；BUILD 14 项含两融合；统计 14·29；文字无串字 |
| fusion_source_compare.png | 1000×798 | 对照源 HTML canvas：上排 ring L0/L3、下排 titan L0/L3；左完好右 L3，结构/配色与源一致 |

- 7 张均非空、尺寸符合约定、md5 互异；未发现 HUD 串字、遮挡、明显精灵异常。

## I. 文档一致性 —— PASS WITH NITS

| 项 | 结果 | 证据 |
|---|---|---|
| 复现步骤真实可执行 | PASS | gen → build → shot → verify 链路在干净副本实测可跑；产物逐字节一致 |
| 明确声明未改动旧文件 | PASS | README_fusion.md §1/§10/§11 均声明；实测旧 md5 全保持 |
| §11 关键文件 md5/大小 | Nit（滞后） | 与当前磁盘文件不符 2 项：① `tactical_grid_fusion.html` README 记 3,610,130 B / `051c8106efe…`，实际 3,610,153 B / `f65b78fb879…`；② `tools/fusion_ext.js` README 记 5,508 B / `5543949ed9…`，实际 5,531 B / `f97fbd0efb…`。其余 8 项（atlas.png/json、labeled、preview_1x/2x、gen、build_html、shot）md5 与大小均一致。该滞后与派发说明一致（spriteId 修复后文档待同步），记 Nit 不阻塞 |
| §7 结果占位符 | Nit | `{{OFFLINE_RESULT}}`、`{{FINAL_RESULT}}`、`{{FUNC_REVIEW}}`、`{{AESTH_REVIEW}}` 未替换为实际结论 |
| §11 引用 §12 | Nit | 文末写「见 §12 / 最终回报」，但文档仅到 §11，无 §12 |
| README_buildings.md 未被改 | PASS | 见 A 节 |

## J. 交付 zip —— 未就绪（不计 FAIL）

- `../terrain-sprites-fusion-v1.zip` **当前不存在**（父目录仅 v2–v6 与 buildings-v1 六个旧 zip）。按派发约定，未就绪不计 FAIL；打包时需确认：含全部新产物（build/fusion_*、build/ply2d/、tactical_grid_fusion.html、tools/gen_fusion_atlas.py、build_fusion_html.py、fusion_ext.js、shot_fusion.py、README_fusion.md、verify 聚变脚本/结果、shots 7 张），不含无关大文件；旧 zip 未被覆盖（已实测未动）。

---

## 缺陷清单

### Major
1. **小地图 fusion 分级标记在画面上不可见**（`tools/fusion_ext.js` L95–99；与 `tools/buildings_ext.js` L629–633 同源公式）
   - 现象：L1/L2/L3 切换后，小地图上看不到 fusion 建筑的黄/琥珀/橙标记；仪器埋点显示 fillStyle 已正确设为 `#ffd25c`/`#ffb347`/`#ff8a3d` 并执行了 fillRect，但落点 y≈67.5（画布高 65px），落在下缘之外。
   - 定位：包装层坐标公式 `mmOx + (b.col + size/2 + HALF_W)·mmPx` 相对 demo_script 基础映射（世界 x = col+0.5−HALF_W，小地图 x = mmOx+(col+0.5)·mmPx）多加了一个 HALF_W（y 方向同理），导致标记被推到地图右/下缘外。既有 12 类建筑的标记受同一公式影响（基线既有问题，非 fusion 本次回归）。
   - 建议：修正包装层 x/y 公式为 `mmOx + (b.col + size[0]/2)·mmPx`、`mmOy + (b.row + size[1]/2)·mmPx`（与 mmPos 世界坐标约定一致）；修完后在 L0/L1/L2/L3 四档复查小地图着色。

### Minor
2. **文档 md5/大小滞后**（README_fusion.md §11）：tactical_grid_fusion.html、fusion_ext.js 两项与磁盘实测不符；§7 四个结果占位符未填；§12 引用不存在。随下次文档同步更新即可。

### Nit
3. **接触阴影椭圆微凸菱形**：5 层同心椭圆在菱形对角方向略超出 rhombus 边缘（无入土像素）；与基线 hq 平台微凸菱形属同风格容差。README §4/§5「严格落在底菱形内」的表述偏绝对。
4. **localBBox 比紧 bbox 宽松 1px**：与 building_atlas 既有约定一致，无功能影响。
5. **ply2d/index.json 内嵌机器绝对路径**：跨机器复现后路径字段会变；建议相对路径。
6. **three.js 走 unpkg CDN**：继承自原始 v1/buildings v1 基线；内网离线运行需本地化（本次未引入新外部依赖）。

## 未覆盖 / 受限项
- ply2d 切片条未做像素级叠放重建比对（仅结构、尺寸、连续性、帧数、zLevels、frameWidth 校验）。
- 小地图着色因上述坐标缺陷无法在画面层验证；已通过运行时埋点（fillStyle/fillRect 坐标）间接确认代码路径与分级配色正确。
- 未二次派生子子代理；本复核由独立复核代理直接完成（派发允许）。
- 旧 verify 结果 json 仅作交叉参考，未复述其结论；所有断言由本代理独立脚本重跑。

## 附件（本代理私有工作目录）
- 脚本：`scripts/offline_review.py`、`scripts/desktop_review.py`、`scripts/mobile_review.py`、`scripts/minimap_probe3.py`、`scripts/minimap_probe4.py`、`scripts/minimap_probe5.py`
- 原始结果：`results/offline_review_results.json`、`results/desktop_review_results.json`、`results/mobile_review_results.json`、`results/minimap5.json`、`results/minimap_colors3.json`
