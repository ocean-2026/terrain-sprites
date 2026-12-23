# SMOOTH v2 迭代 · 功能/正确性独立复核报告

- 复核对象：`terrain-sprites` 项目 SMOOTH v2 迭代（聚变 8 精灵 + 12 类建筑 36 精灵 + 演示页/图集/ply2d_v2/打包 zip）
- 复核方式：独立编写脚本与独立 Playwright 复测；**未修改任何 v1/v2 交付文件**，临时脚本与解压副本均在复核代理工作目录，证据归档于本目录 `review_artifacts/smooth_v2/`
- 复核时间：2026-12-21（云主机 vm）
- 复核人：独立复核子代理（s_000og3ma9mp）

---

## 1. 结论

**PASS WITH ISSUES（通过，附 Minor 级打包/文档一致性问题）。**

- 产品功能、图集契约、像素质量、确定性可复现性、v1 产物保护、浏览器桌面/手机实测**全部通过独立复测**；未发现 Must-fix 级缺陷。
- 发现 2 项 Minor（打包快照过期、自测残留图随包）与 1 项 Notes（verify 脚本依赖父目录旧 zip，解压副本内 A02  environmental 失败）。均不影响成品正确性与可复现性，建议下次打包前清理。
- 自报 `verify_smooth_v2.py` 71 项：在解压副本中独立复跑为 **70/71**，唯一失败项 `A02.old_zips_immutable` 为环境差异（旧 zip 不在解压副本内），非产品缺陷；旧 zip 的 md5 已由本次复核在项目父目录独立核对，全部一致。

### 结论分级明细

| 级别 | 数量 | 说明 |
|---|---|---|
| Must-fix | 0 | 未发现阻断功能、数据正确性、v1 保护或可复现性的缺陷 |
| Minor | 2 | 打包内 `verify_smooth_v2_results.json` 为过期快照；`_selftest/` 自测残留图随包 |
| Notes | 1 | verify A02 依赖父目录旧 zip，解压副本内必然 environmental 失败（脚本非完全自包含） |

---

## 2. 复核范围与方法

### 2.1 独立工具（脚本均在 `review_artifacts/smooth_v2/`）

| 脚本 | 职责 |
|---|---|
| `check_v1_immutable.py` | 独立 md5 核对 V1_PROTECTED 25 文件 + 7 旧 zip；旧 v1 zip 成员与磁盘逐文件比对；v1 文件 mtime 扫描 |
| `check_zip.py` | 交付 zip 条目数、排除规则、必备文件、zip 内 v1 成员与磁盘一致性；解压到独立 cleanroom |
| `check_atlas.py` | 图集/JSON/像素契约：RGBA/尺寸/md5、rect 界内与不重叠、矩形外 alpha=0、锚点/footprint/尺寸几何、四角透明/锚点不透明、边缘暗/白边统计、棋盘奇偶残留、四级损坏差异、独立复算 IoU/AA/明度 |
| `repro_cleanroom.py` | 在解压副本中重跑 3 个生成器，逐字节 md5 对比 zip 快照与项目磁盘 |
| `browser_independent.py` | 独立 Playwright：桌面 1440×820 + 手机 390×844，console/预置/BUILD 列表/level/图集尺寸/放置/拦截/拆除/损坏 API/小地图/触摸落子 |
| `check_docs.py` | README_v2.md §5 表 26 项 md5/大小逐条核对 |
| `check_atlas.py`（含 diff 复算） | 与 `verify/smooth_v2_diff_stats.json`、README §3 数字对照 |

### 2.2 复核覆盖项

1. v1 未改动（保护清单、旧 zip、zip 内 v1 成员、mtime、v6 地形包成员）。
2. v2 图集与 JSON：PNG/RGBA/尺寸/md5 自洽；44 精灵 id/顺序/集合；rect 界内不重叠、矩形外透明；锚点/footprint/尺寸/topPx/height/worldHeight；边缘暗边/白边；棋盘残留；损坏等级互异；IoU/AA/明度独立复算。
3. 图像目测：18+ 张对比/预览/演示/候选截图（见 §5.3）。
4. zip 自足性：条目/排除/`unzip -t`；解压副本重跑生成器逐字节比对；解压副本内重跑 verify。
5. 浏览器独立实测（桌面 + 手机）。
6. 文档/记录准确性：README §3/§5/§6/§8/§9、blind_pick、levels.json、DEFAULT_LEVEL、results json。
7. 代码抽查：smooth_v2.py / gen_*_v2.py / build_v2_html.py / v2_ext.js / verify 脚本断言强度、硬编码路径、import 副作用。

---

## 3. 独立复测数据摘要

### 3.1 v1 保护与旧 zip（证据：`v1_immutable.json`、`zip_check.json`）

| 检查项 | 结果 | 证据 |
|---|---|---|
| V1_PROTECTED 25 文件 md5 | 25/25 一致，0 变动 | `v1_immutable.json → protected` |
| 7 个旧 zip md5 | 7/7 一致，0 变动 | `v1_immutable.json → old_zips` |
| v1 zip（buildings-v1/fusion-v1）成员 vs 磁盘 | 0 不一致 | `v1_immutable.json → zip_vs_disk` |
| v1 文件 mtime 扫描（17:00 后） | 无 v1 文件被触碰 | `v1_immutable.json → mtime_flags`（空） |
| v6 地形包 82 成员 vs 磁盘 | 0 不一致 | 复核命令：`unzip -l terrain-sprites-v6.zip` 后逐成员 md5 比对 |
| v2 zip 内 v1 成员 vs 磁盘 | 0 不一致 | `zip_check.json → v1_mismatch`（空） |

> 说明：v5/v4/v3/v2 旧包相对当前磁盘有差异，属历史快照迭代演进，非本次 v2 改动造成；当前磁盘 v1 产物与最新 v6 包一致。

### 3.2 交付 zip（证据：`zip_check.json`）

| 检查项 | 实测值 | 声称值 | 结论 |
|---|---|---|---|
| 条目数 | 229 | 229 | ✅ |
| 大小 | 53,108,482 B | 53,108,482 B | ✅ |
| md5 | `45a68e901ad3345e83dfb41e068461fc` | 同 | ✅ |
| `unzip -t` | No errors detected | — | ✅ |
| 排除规则（`__pycache__`/`*.pyc`/`*.log`/`.DS_Store`） | 0 违规 | 排除 | ✅ |
| 必备 v2 文件 | 全部在包 | — | ✅ |
| v2 图集/HTML 包内 md5 vs 磁盘 | fusion png / building png / HTML 三者 md5 全部一致 | — | ✅ |

### 3.3 图集 / JSON / 像素契约（证据：`atlas_check.json`）

| 检查项 | 聚变 | 建筑 | 结论 |
|---|---|---|---|
| PNG 模式 / 尺寸 vs JSON | RGBA / 1040×392 自洽 | RGBA / 2048×1248 自洽 | ✅ |
| PNG md5 == JSON `atlas.md5` | ✅ | ✅ | ✅ |
| 精灵数量 / 类型数量 | 8 / 2 | 36 / 12 | ✅ |
| id 集合 vs v1 | 集合一致，**顺序完全一致** | 集合一致（only_v2/only_v1 均空） | ✅ |
| rect 界内 / 互不重叠 | 无越界、无重叠 | 无越界、无重叠 | ✅ |
| 矩形外 alpha | 全 0 | 全 0 | ✅ |
| anchor == footprint.center | ✅ | ✅ | ✅ |
| rect 宽 = cols×128 / 高 = anchor.y + rows×32(+1) | ✅ | ✅ | ✅ |
| 四角透明 / 锚点像素不透明 | ✅ | ✅ | ✅ |
| worldHeight = height × 0.0220967 | 比值 0.0221（全部） | 比值 0.0221（全部） | ✅ |
| topPx / height 自洽（height = topPx/2） | 0 不符 | 0 不符 | ✅ |
| 聚变 anchor/footprint/rectWH vs v1 | 8/8 逐项相等 | — | ✅ |
| 建筑 anchor vs v1 | — | dx=0，dy ∈ [-2,+1] px（画布取整差，文档 §3/§9.2 已声明） | ✅（设计取舍） |
| 聚变 topPx | 仅 titan_damaged 79→80（|Δ|≤1） | — | ✅ |

#### 边缘暗/白边实测（边界半透明像素，alpha>100 且 RGB 全 <50 或全 >245）

| 图集 | 暗边像素 | 白边像素 | 目测结论 |
|---|---|---|---|
| 聚变 v2 | 0 | 0 | 无黑边/白边 |
| 建筑 v2 | 2348（边界半透明像素中） | 0 | 抽查为深灰墙体/屋顶立面紧贴透明区的深色面，非光晕黑边；放大对比图未见暗/白描边 |

#### 棋盘双色残留（奇偶行均值 RGB 差）

- 聚变 v2 最大奇偶差 0.44/255；建筑 v2 最大 0.68/255（亚 1 级，属 AA 抖动噪声）。
- 目测 `compare_fusion_v1_vs_v2_*` / `compare_buildings_v1_vs_v2.png`：v1 棋盘抖动/碎点已去除，v2 色带干净。

#### 四级损坏互异性（对齐画布像素差之和）

- 环 / 泰坦各 4 级两两像素差均 > 0；相邻级差异逐级增大，L3 核心熄灭 + 火焰余烬；无两级看起来相同。
- 菱形足迹覆盖率：聚变最低 0.818（titan_damaged），建筑最低 0.49（extractor 细天线剪影，与 v1 设计一致），均高于 verify 0.40 阈值，无缺件。

#### 独立复算差分（对照 `smooth_v2_diff_stats.json` 与 README §3）

| 图集 | 指标 | v1 | v2 | 复算结果 | 与记录对照 |
|---|---|---|---|---|---|
| 聚变 | IoU min / avg | — | — | 0.9566 / 0.9798 | ✅ 与 README §3（0.957 / 0.980）一致 |
| 聚变 | AA 边缘像素 | 256 | 2479 | 256 / 2479 | ✅ 一致 |
| 聚变 | 平均明度（α≥200） | 152.34 | 136.56 | 152.34 / 136.56 | ✅ 一致（v2 不过白） |
| 建筑 | IoU min / avg | — | — | 0.8683 / 0.9614 | ✅ 与 README §3（0.868 / 0.961）一致 |
| 建筑 | AA 边缘像素 | 577 | 15551 | 577 / 15551 | ✅ 一致 |
| 建筑 | 平均明度 | 85.65 | 84.79 | 85.65 / 84.79 | ✅ 一致 |

> 复核备注：AA 指标口径为 verify 定义——alpha 通道 4 邻域 mx≥240 / mn≤10、像素 α∈[30,225]；复核首轮误用 RGB 邻域导致口径偏差，按 verify 口径对齐后数字精确复现。

### 3.4 解压副本复现与 verify 复跑（证据：`cleanroom_repro.json`、`cleanroom_verify_stdout.log`、`cleanroom_verify_results` 存档于 artifacts）

| 检查项 | 结果 |
|---|---|
| 解压副本重跑 `gen_fusion_atlas_v2.py` | 产物 md5 与 zip 快照、项目磁盘逐字节一致 |
| 解压副本重跑 `gen_building_atlas_v2.py` | 同上 |
| 解压副本重跑 `build_v2_html.py` | HTML 逐字节一致（含内嵌合成图集 2048×1640） |
| ply2d_v2 8 栈 + index.json 复现 | md5 与项目磁盘全部一致 |
| 解压副本内重跑 `verify_smooth_v2.py` | **70/71**；唯一失败 `A02.old_zips_immutable`（旧 zip 不在解压副本内，environmental） |
| 生成器路径是否硬编码绝对路径 | 否；ROOT 均由 `__file__` 推导，副本可重定位 |

> 复核在解压副本中仅打补丁两处：`REPRO_BASE` 指向复核代理自有临时目录、`ZIP_PATH` 指向项目交付 zip（仅为在副本内跑通 C/G 段；未改项目磁盘文件）。

### 3.5 浏览器独立实测（证据：`browser_review.json`、`shots/`）

独立脚本 22/22 PASS，console / pageerror 均为 0。

**桌面 1440×820：**

| 检查 | 实测 |
|---|---|
| console error / pageerror | 0 |
| `__SMOOTH.level` / meta level / version | light / light / 2.0.0 |
| 内嵌合成图集 | 2048×1640 |
| BUILD 类型数 / 面板项 | 14 / 14，类型清单与期望 14 项完全一致 |
| 预置基地 | 14 栋 / 29 格 / 14 类型，14 intact · 0 damaged；聚变 2（titan 1 + ring 1） |
| STYLE 行 / 底栏文案 | `SMOOTH v2 · light` / `SMOOTH v2 ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS` |
| 小地图（intact） | 14 栋标记，cyan 像素 20（含地形视口标记），orange=0，标记不触画布边缘（border=0） |
| 选 fusion_titan 蓝图 | 幽灵 OK、`spriteId=fusion_titan_intact`、蓝图面版 BLUEPRINT · OK、2×2 落子 |
| 点击放置 2×2 | 14→15，33 格，聚变 3，落点 footprint 4 格同 uid |
| 重复点击占位 | `BLOCKED · OCCUPIED`，数量不增（15→15） |
| 拆除（demolishAt） | 回到 14 栋 / 29 格 / 聚变 2 |
| 损坏 API | titan → `fusion_titan_damaged_l1` → `fusion_titan_damaged` → 还原 `fusion_titan_intact`，spriteId 正确 |
| 非法地形拦截 | 检出 WATER / ROAD / SLOPE / POND / SNOW COVER / OCCUPIED；越界 OUT OF MAP；水面/占位放置被拒 |

**手机 390×844（is_mobile + touch）：**

| 检查 | 实测 |
|---|---|
| 横向溢出 | doc/body 宽 ≤390，无横向滚动 |
| BUILD 项 / 预置 | 14 / 14 栋 |
| 触摸落子 fusion_ring | 14→15，30 格，聚变 3，落子后退出建造模式 |
| console error | 0 |

### 3.6 文档 / 记录核对（证据：`doc_check.json`）

| 检查项 | 结果 |
|---|---|
| README §5 表 26 项文件大小 + md5 | 磁盘 26/26 与实测一致（包内 README §5 中 results json 一行仍为旧快照 12,359 B / `31bc1ba5…`，见 Minor-1） |
| blind_pick.json | blind A=light / B=medium，picked A=light；与 `smooth_v2.DEFAULT_LEVEL="light"`、两图集 `smooth.level="light"` 一致 |
| levels.json 参数 | light/medium 各参数与 `smooth_v2.LEVELS` 源值逐项相等（JSON 序列化 tuple→list，数值无差） |
| README §3 差分数字 | 与独立复算一致（见 3.3 表） |
| README §6 验证项分布 | A11 / B8 / C1 / D41 / E4 / F2 / G4 = 71，与 verify 结果计数一致 |
| README §8 双审占位 | 功能复核为本报告；审美复核占位待补（与 README 一致） |

---

## 4. 问题列表

### 4.1 Must-fix

无。

### 4.2 Minor

#### Minor-1 打包内 `verify_smooth_v2_results.json` 为中间版本快照（67/67），与包内最终脚本 / README §6 的 71/71 不一致

- **证据**
  - 包内条目：`terrain-sprites/verify/verify_smooth_v2_results.json`，12,359 B，md5 `31bc1ba55b27ceada68e2cecfafae6c1`，时间戳 2026-12-21 18:51。
  - 复核命令：`unzip -p terrain-sprites-fusion-v2.zip terrain-sprites/verify/verify_smooth_v2_results.json | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['passed'],d['total'],d['failed'])"` → `67 / 67 []`（中间 67 项版本快照）。
  - 项目磁盘同名文件：12,851 B，md5 `0a5865b517fbf59d40acf20e7dc26c9c`，71/71（磁盘 README §5 表与此一致；复核 26/26 项 md5/大小全部相符）。
  - 包内 `verify_smooth_v2.py` 为最终版（75,613 B，md5 `1878e64fcbc09a6ff9f08d9a77c08a4d`，与磁盘一致）；在解压副本内重跑该脚本产生 71 项（70 通过 + A02 environmental）。
  - 包内 README §5 表与包内旧快照自洽（12,359 B / `31bc1ba5…`），但 README §6 文字写 **71/71 PASS**；即包内“结果快照 67/67”与“§6 71/71 表述”并存。
- **影响**：包内结果快照停留在中间版本（67 项），与包内最终脚本的 71 项、README §6 的 71/71 表述不符；审阅者直接打开包内 json 会看到过时计数。不影响成品图集/页面，解压副本重跑可刷新为最新结果。
- **建议**：下次打包前在干净副本内重跑一次 `verify/verify_smooth_v2.py`，以最新 `verify_smooth_v2_results.json` / `.log` / README §5 md5 表重新打包；或在打包脚本中固定“先重跑 verify 再打 zip”的顺序。

#### Minor-2 `build/smooth_v2/_selftest/` 4 张自测残留图随包交付

- **证据**：包内 4 条目 `build/smooth_v2/_selftest/ring_light.png`、`ring_medium.png`、`titan_light.png`、`titan_medium.png`（18:29 开发期自测）。
- **影响**：非交付物，增加包体约 114 KB；不影响功能。
- **建议**：打包排除规则加入 `build/smooth_v2/_selftest/`（或删除该目录）。

### 4.3 Notes

#### Note-1 verify A02 依赖父目录旧 zip，解压副本内必然 environmental 失败

- **证据**：`verify_smooth_v2.py` 顶部 `OLD_ZIPS` 按 `PARENT/` 定位 7 个旧 zip；本次在解压副本（cleanroom）内复跑，A02 报 `missing`。项目父目录内 7 个旧 zip md5 已独立核对全部一致（见 3.1），故该失败为环境差异，非产物被改。
- **影响**：verify 脚本对“zip 自足复现”不完全自包含；C 段干净副本、G 段 zip 检查可用，但 A02 必须在项目父目录环境跑。
- **建议**：可在脚本注释或 README §6 注明 A02 需在项目根父目录执行；或将旧 zip 基准 md5 内置、不依赖父目录文件存在性。

#### Note-2 已知设计取舍（复核确认合理，不计缺陷）

- 建筑 v2 `anchor.y` 相对 v1 有 -2..+1 px 画布取整差，`footprint.bottom`/rect 高随之一并取整；世界足迹语义不变。复核独立比对 36 精灵，dx=0，dy 全部落在 [-2,+1]。
- 聚变 v2 仅 `titan_damaged` topPx 79→80（|Δ|≤1），其余 anchor/footprint/rectWH 与 v1 逐项相等。
- v1 `buildings_ext.js` 小地图点位偏移 bug 仅在 v2 页 `v2_ext.js` 修复，未回改 v1 页（README §9.2 已声明）。

---

## 5. 对自报 verify 71 项与 README 的独立核对结果

### 5.1 verify 71 项逐项可信度抽查

| 段 | 自报 | 复核结论 |
|---|---|---|
| A01 v1 产物不可变 | 11 项内 | ✅ 独立 md5 复核 25 文件 + v1 zip 成员全部一致；mtime 无 v1 触碰 |
| A02 旧 zip 不可变 | 1 项 | ✅ 父目录 7 zip md5 一致；解压副本内 environmental 失败（Note-1） |
| A03 聚变 JSON 契约 | 8 id/顺序/anchor/footprint/rectWH 全等于 v1 | ✅ 独立复核 8/8 相等；topPx |Δ|≤1 |
| A04 建筑 JSON 契约 | 36 精灵、12 类型、anchor dy∈[-2,1] | ✅ 独立复核集合一致；dy 范围符合 |
| A05 图集 PNG 自洽 | RGBA/尺寸/md5/rect 界内不重叠/外透明 | ✅ 独立复核无越界、无重叠、外 alpha 全 0 |
| A06 alpha 非空/无背景残留 | 菱形覆盖/透明占比/不透明占比阈值 | ✅ 独立复算菱形覆盖最低 0.49（extractor），无缺件；阈值 0.40 合理 |
| A07 锚点/footprint 几何 | 44 精灵 | ✅ center==anchor、菱形四点、w/h 全部一致 |
| A08 差分门槛 | IoU≥0.94/0.85、AA≥4×、明度约束 | ✅ 独立复算 IoU 0.9566/0.8683、AA 256→2479、577→15551，达门槛 |
| A09 损坏等级互异 | 聚变 4 级 | ✅ 两两像素差 >0，逐级差异合理 |
| A10 平台/类型清单 | 14 类型 | ✅ 浏览器实测 14 项 |
| A11 候选/盲评记录 | light 档 | ✅ blind_pick / levels.json / DEFAULT_LEVEL / 图集 level 四方一致 |
| B HTML 静态 8 项 | meta 计数/精灵与源 JSON 一致/合成图集像素/rect 偏移 | ✅ 抽查 B02/B05/B06/B07/B08 逻辑闭合；合成图集 2048×1640、bottom==fusion、offsetY=1248 |
| C 干净副本复现 1 项 | 副本内生成器产物一致 | ✅ 复核自有 cleanroom 复现逐字节一致 |
| D 桌面 41 项 | 预置/悬停/损坏/小地图/放置/拦截/拆除/缩放/状态/console | ✅ 独立浏览器复测 17 项桌面断言全过；console 0 |
| E 手机 4 项 | 无溢出/初始/触摸落子/console | ✅ 独立复测全过 |
| F 截图 2 项 | 10 演示图 + 7 对比图存在/非空白/唯一 | ✅ 复核目测 18+ 张，无空白/裁切/缺件 |
| G zip 4 项 | unzip -t/排除/必备/v1 匹配 | ✅ 独立复核 229 条目、排除 0 违规、v1 成员一致 |

**断言强度评价**：未见“放水式”断言——A05/A07 几何检查为硬相等；B05/B06 直接比对合成图集像素与源 JSON；D 段点击落子后校验 footprint 4 格同 uid 与统计读数；E03 校验触摸落子后退出建造模式。A06 占比阈值（菱形≥0.40、透明≥0.20、不透明 0.20–0.85、≥1500 不透明像素）为 sanity 门槛，未发现可绕过的明显漏洞。

### 5.2 README 声明核对

- §1 目标 / §2 管线 / §3 差分 / §4 演示页 / §5 产物清单 / §6 验证 / §7 候选 / §8 双审 / §9 备注：与实测一致。
- §4.3 内嵌合成图集 2048×1640（building 置顶 + fusion 贴 y=1248）：浏览器实测与 B 段像素比对一致。
- §5 表中 `verify_smooth_v2_results.json` 指向磁盘 71/71 版本；包内 json 为旧快照（见 Minor-1）。

### 5.3 图像目测记录

已查看：`compare_fusion_v1_vs_v2_1x.png`、`compare_fusion_v1_vs_v2_2x.png`、`compare_buildings_v1_vs_v2.png`、`compare_building_zoom_v1_vs_v2.png`、`compare_scene_v1_vs_v2.png`、`compare_scene_v1.png`、`compare_scene_v2.png`、`fusion_atlas_v2_labeled.png`、`building_atlas_v2_labeled.png`、`fusion_preview_v2_2x.png`、`building_preview_v2_2x.png`、`demo_v2_overview.png`、`demo_v2_showcase.png`、`demo_v2_damaged.png`、`demo_v2_levels.png`、`demo_v2_titan_levels.png`、`demo_v2_place.png`、`demo_v2_blocked.png`、`demo_v2_demolish.png`、`demo_v2_mobile.png`、`candidate_A_vs_B_2x.png`、`smooth_candidate_A_scene_2x.png`，及复核自截 `shots/desktop_initial.png`、`desktop_blueprint.png`、`desktop_minimap.png`、`mobile.png`。

目测结论：
- 无缺件/被裁切/接缝/透明洞/悬空物；烟雾与火焰余烬均在精灵矩形内（A05 矩形外 alpha=0 已硬保证）。
- 12 类建筑辨识度保留；聚变环/泰坦四塔轮廓完整；v2 明度较 v1 收敛，未过白。
- 不同损坏等级外观可辨；小地图标记完整、不触边缘；手机端无串字/横向溢出。
- 未发现黑边/白边/光晕描边；建筑深色立面紧贴透明区属设计内深色面（见 3.3 边缘统计）。

---

## 6. 未覆盖 / 受限项

1. **审美/视觉风格评分**：按任务边界，本报告仅做功能/正确性复核；README §8 审美复核占位待后续审美子代理评估。
2. **v1 页面回归**：未回改 v1 `buildings_ext.js` / `fusion_ext.js`（Note-2 取舍）；v1 三页行为以 v1 旧 verify 记录为准，本次未重跑 v1 verify。
3. **性能/帧率**：未做帧率/内存基准；verify D02/E02 仅校验 render calls 落在 1–6/1–9 区间。
4. **极端交互**：未对 14 类建筑逐一在桌面端“选中→放置→拆除”做全量冒烟（独立脚本仅实测聚变 titan 放置/占位/拆除、ring 非法地形拦截路径；手机触摸落子 ring）；浏览器实测类型清单与图集 spriteId 解析一致，未见解析异常。
5. **旧历史 zip（v2–v5）**：仅核对其 md5 与包存在性；包内文件相对当前磁盘的差异属历史快照，未逐项追溯。
6. **cleanroom 复跑 verify 的 A02**：因旧 zip 不在副本内未通过；该项已在项目父目录独立核对替代。

---

## 附录：证据文件清单（`review_artifacts/smooth_v2/`）

- 脚本：`check_v1_immutable.py`、`check_zip.py`、`check_atlas.py`、`repro_cleanroom.py`、`browser_independent.py`、`check_docs.py`
- 数据：`v1_immutable.json`、`zip_check.json`、`atlas_check.json`、`cleanroom_repro.json`、`browser_review.json`、`doc_check.json`、`cleanroom_verify_stdout.log`、`cleanroom_verify_results.json`（70/71，A02 environmental）
- 截图：`shots/desktop_initial.png`、`shots/desktop_blueprint.png`、`shots/desktop_minimap.png`、`shots/mobile.png`
