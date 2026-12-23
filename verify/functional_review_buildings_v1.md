# TACTICAL GRID「建筑贴图 v1」独立复核报告

- 复核对象：`/home/user/Doubao/chats/38461200079432194/terrain-sprites/`
- 复核方式：独立 Python + Playwright 脚本（存放于本代理工作目录 `verify/`，未改动项目内任何文件）；离线断言 + 干净副本重跑 + 真实鼠标/触摸交互 + 截图目检。
- 浏览器：bundled chromium `/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome`，swiftshader；桌面 1440×820，手机 390×844。
- 复核时间：2026-12-20。

## 结论：**ACCEPT WITH ISSUES**

功能与正确性全部通过（离线 35/35、干净副本 6/6 字节一致、浏览器交互 40+ 项 PASS、桌面/手机控制台零错误）。仅发现 **1 个 LOW 级文档问题**：`README_buildings.md` §11 中演示页 HTML 的 md5/大小为旧值，未随 zoom 修复后的重建更新。无功能性缺陷，不阻塞交付。

---

## 一、离线图集 / 元数据断言（`offline_audit.py`，35/35 PASS）

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 版本 1.0.0 | PASS | JSON `version="1.0.0"` |
| 2 | 图集尺寸 2048×1252，单边 ≤8192 | PASS | PNG 2048×1252；JSON `atlas.width/height` 一致 |
| 3 | 精灵数 36（12 类 × 3 态） | PASS | `spriteCount=36`，id 唯一 |
| 4 | JSON `atlas.md5` == PNG 实际 md5 | PASS | `115576625cb171fe88c36bb257e3dfe3` 两者一致 |
| 5 | 投影 2:1 等距，逻辑格 64×32，atlasCell 128×64，scale 2 | PASS | `projection.logicalCell=[64,32]`、`atlasCell=[128,64]`、`atlasScale=2`、`type=isometric-2:1` |
| 6 | 明暗约定 top 1.0 / SW 1.0 / SE 0.74 / 接触阴影 | PASS | `shading` 字段；生成器 `WALL_SW_SHADE=1.00`、`WALL_SE_SHADE=0.74`；`cols_for()` 中 SE 面 `sh(base,0.74)`，顶面取 L/H 最亮档 |
| 7 | 1×1 八类 / 2×2 四类清单精确匹配 | PASS | 1×1: turret, missile_turret, radar, power_plant, barracks, depot, repair_bay, extractor；2×2: hq, factory, helipad, refinery |
| 8 | 每类 intact/damaged/intact_red 三精灵映射正确 | PASS | 12 类 `sprites` 键齐全且 id 命名一致 |
| 9 | 字段齐全自洽 | PASS | id/type/name/nameZh/category/size/state/accent/tags/atlasRect/anchor/footprint/topPx/height/worldHeight/localBBox 全部存在；`localBBox` 与 PNG 非透明包围盒逐像素一致；`topPx=anchorY−bboxTop`、`height=topPx/2` 一致 |
| 10 | 矩形互不重叠、在图集内、精灵非空 | PASS | 36 矩形无重叠、均在图集内；每精灵存在不透明像素（图集合计 656,492 不透明 px） |
| 11 | 四角透明 | PASS | 36 精灵四角 alpha 均为 0（0 个非透明角点） |
| 12 | 接触阴影存在 | PASS | 每精灵底菱形内检出半透明暗色阴影像素 |
| 13 | 三态差异明确 | PASS | intact↔damaged alpha 差异 ≥5；intact↔red 彩色差异 ≥5 且红变体含红色像素 |
| 14 | 标注图 / 1× / 2× 预览存在且尺寸正确 | PASS | labeled 1428×4744；preview_1x 2048×1252；preview_2x 4096×2504（=图集 2× 最近邻放大） |

## 二、干净副本复现（`cleanroom/`，6/6 字节一致）

复制 `tools/`（gen_building_atlas.py / build_buildings_html.py / demo_script.js / buildings_ext.js）+ `build/terrain_atlas.*` + `tactical_grid_original.html` 到独立目录，依次重跑生成器与 HTML 合成脚本，与项目当前产物逐字节 `cmp`：

| 产物 | 结果 |
|---|---|
| building_atlas.png | IDENTICAL |
| building_atlas.json | IDENTICAL |
| building_atlas_labeled.png | IDENTICAL |
| building_preview_1x.png | IDENTICAL |
| building_preview_2x.png | IDENTICAL |
| tactical_grid_buildings.html | IDENTICAL |

生成器确定性可复现（固定 seed，NEAREST ×2 导出）。

## 三、terrain v6 产物未被改动（3/3 基线 md5 一致）

| 文件 | 基准 md5 | 实测 | 结果 |
|---|---|---|---|
| build/terrain_atlas.png | 2a7d7b2e6914b9a7080065697f38b0bc | 2a7d7b2e… | PASS |
| tactical_grid_sprites.html | a42956e09d52fa2050b1771121aaa015 | a42956e0… | PASS |
| README.md | 46ff05b7770e59c04cdf0af5e6807f86 | 46ff05b7… | PASS |

演示页保留 v6 全部地形能力：HTML 内检出 variantStats / coverCounts / pondConnectAt / styleAt / slopeValidAt / snowObjectMap 等符号；822 地形精灵、256×192 网格、坡/覆雪/积水/变体/风格均在。

## 四、浏览器功能测试（Playwright 真实交互）

### A. 初始加载（8 PASS）
- 控制台 `console.error` / `pageerror` 零错误（桌面 + 手机）。
- 预置基地 12 座、24 占地格（8×1 + 4×4）、12 INTACT / 0 DMG、12 类齐全、物件 9614 个。
- BUILD 面板 12 项；统计文本 `12 · 24 CELLS` / `12 INTACT · 0 DMG`。
- 普通模式 draw calls = **3**（≤4）。

### B. 占地数据一致性（1 PASS）
- 每座建筑全部占地格 `getBuildingAtCell` 命中自身；`level` 与 `MAP.lvl` 一致；建筑间无重叠格。

### D. 悬停读数（2 PASS）
- 12 座预置建筑逐一真实鼠标悬停，TARGET 均显示「中文名 · 英文名」+ 状态 + 占地（如 `指挥中心 · Command HQ / INTACT · 完整 / 2×2 @ 127,101 · LV0`）。
- 移到空地后回到地形读数，BUILDING/STATE/FOOTPRINT 行隐藏，无残留（`r-bld=--`，TYPE 行可见）。

### E. 真实点击放置（7 PASS）
- 1×1（机枪塔）：面板点选 → 悬停幽灵 `OK`（青色）→ 左键放置成功；计数 12→13，占地格命中，level 0。放置模式 draw calls = **7**（≤9）。
- 2×2（战车工厂）：幽灵 `OK`、类型 factory；左键放置 13→14，2×2 四格全部命中。

### F. 非法地形拦截（2 PASS + 原因枚举全 PASS）
- API 枚举拒绝原因：`WATER` / `ROAD` / `SLOPE` / `POND` / `LEVEL MISMATCH`（2×2 等级不一致）/ `OCCUPIED` / `OUT OF MAP`，`ok=false` 且 reason 正确。
- 屏幕内道路格：进入放置模式后悬停，幽灵 `ok=false, reason=ROAD`；左键点击后计数不变（14→14），状态栏 `BLOCKED · ROAD`。

### G. 占地物件自动清除（1 PASS + 实例同步探针 PASS）
- 在带物件的合法格放置后：`MAP.objects` 9614→9613，`stats.removedObjects=1`；场景内 `objMesh.count` 与物件数组长度一致（9613=9613）。清除为永久性（拆除/RESET 不恢复），与 README 说明一致。

### H. 拆除（2 PASS）
- 非放置模式右键建筑：拆除成功，占地格释放。
- DEMOLISH 按钮模式左键点击：拆除成功（14→13）。

### I. STATE / RESET BASE（3 PASS）
- STATE 切换全部受损：12 INTACT→0 INTACT / 12 DMG；再切回全部完整。
- RESET BASE：恢复 12 座预置、全部 INTACT、24 格。

### J. 红方 accent（1 PASS）
- API `place('turret', c, r, 'intact', 'red')`：红变体落位，`stats.red=1`，单座放置（非批量）。

### N. 缩放拾取（1 PASS）
- zoom 0.7 / 1.0 / 1.4 下，对每座建筑包围盒 5×5 多点采样，全部能拾取到自身（此前漏乘 `camera.zoom` 的拾取框错位问题已修复，`buildings_ext.js` 拾取与 screenOf 两处均已乘 `camera.zoom`）。

### L. 手机 390×844（7 PASS）
- 无横向溢出（scrollWidth=390=innerWidth）；面板 12 项、预置 12 座。
- `touchscreen.tap` 点选 BUILD 项进入放置模式（active 同步）；再点屏幕内合法格触摸放置成功（12→13，占地命中，放置后自动退出放置模式）；手机控制台零错误。

### 附加探针（3 PASS）
- 首屏聚焦后 12 座预置建筑包围盒全部在画布内（无离屏）。
- 小地图检出青色建筑标记像素 26 个（受损/红方另有橙/红色分支，代码在位）。
- 桌面画布 204..1216 × 48..782，1440×820 内不溢出。

### 截图目检（7 张交付截图均已核对）
- `demo_buildings_base.png`：首屏 12 座可见、面板/统计正确。
- `demo_building_showcase.png`：俯瞰全景 12 座同屏。
- `demo_building_hover.png`：HQ 悬停读数完整。
- `demo_building_place.png`：青色半透明幽灵 + 菱形蓝图 + `BLUEPRINT · OK`。
- `demo_building_damaged.png`：焦黑/余烬/灰烟受损态可辨，`DAMAGED · 受损`。
- `demo_building_red.png`：红方 accent 变体可见。
- `demo_building_mobile.png`：三栏布局、无横向溢出、12 项面板。

## 五、问题清单

| 编号 | 严重度 | 位置 | 问题 | 证据 / 复现 | 建议 |
|---|---|---|---|---|---|
| I-1 | **LOW**（文档） | `README_buildings.md` §11 校验表 HTML 行 | 演示页 md5/大小为旧值：README 记 `4380be4b2a61430014d3c8bbc0391c93` / 3,500,990 B；实际当前 `cb5735719d688008f3daed9f083dd8f8` / 3,501,046 B（zoom 修复重建后未回写 README）。同表其余 5 个产物 md5/大小均与实际一致。 | `md5sum tactical_grid_buildings.html`；`stat -c %s` | 将 §11 HTML 行 md5/大小更新为当前值，或注明「以 verify 结果 JSON 为准」。 |
| O-1 | 设计取舍（非缺陷） | 演示页 UI | 红/蓝方切换无按钮，红变体仅经控制台 API 放置；README §10 已列为已知限制。 | `place(..., 'intact', 'red')` | 后续可在 BUILD 面板加阵营切换；当前不影响验收。 |

## 六、复现命令

```bash
# 离线断言（本代理脚本）
python3 verify/offline_audit.py
# 干净副本复现：复制 tools+build 必要输入到临时目录，重跑
python3 tools/gen_building_atlas.py && python3 tools/build_buildings_html.py
# 浏览器交互（bundled chrome，swiftshader）
python3 verify/verify_final.py && python3 verify/verify_final2.py && python3 verify/verify_mobile2.py
```

## 七、未覆盖 / 说明
- 未执行主代理自带的 `verify/offline_check_buildings_v1.py`、`verify/final_verify_buildings_v1.py`（它们会向项目 `verify/` 写结果 JSON，遵循只读复核要求未运行）；其断言项已由本代理独立脚本等价覆盖。
- 头less 环境 FPS≈1，悬停/放置后均按 0.3–0.6s 等待帧稳定；鼠标坐标避开屏幕边缘 24px 以避免地形引擎边缘滚动。
