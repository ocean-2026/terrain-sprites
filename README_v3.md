# TACTICAL GRID // BUILDINGS v3.1 —— 建筑全置换 + 动画（统一调色板 / 阵营色预留 / 理论化造型 / 参数化动画）

> 状态：**v3.1 全量定稿** —— 17 个类型（15 std + 2 聚变；1×1 / 2×2 混合）全部按新美术方向重绘：
> 38 色统一调色板 + 每座 ≥2 处平整阵营色占位区（占位色 → 蓝 / 红方逐字节替换）+ 每座「理论依据 + 可辨结构」；
> 动画 = 参数化 / 分层程序化重绘（AI 概念图只作剪影 / 配色参照），68 序列 / 408 帧离线帧 + 演示页运行时动画层（含红方着色器换色）。
> v1 / v2 全部产物未改动（§11 受保护 md5 回归，45 项）。本版不推 GitHub（按用户指示）。
> 流程口径（用户 2026-12-21 定）：素材 / 美术贴图类任务**不再派独立功能复核子代理**（verify 脚本 + 运行时自检照做），只保留**审美评审子代理**（每两轮换新、迭代至 ACCEPT，见 §10）。

---

## 0. 交付速览

| 产物 | 路径 | 说明 |
|---|---|---|
| 静态图集 | `build/building_atlas_v3.png` / `.json` | 4096×1500，**114 精灵** = 15 std × 6（intact / damaged × blue·red·placeholder）+ 2 fusion × 12（intact / l1 / l2 / damaged × 3 变体）；JSON 顶层 `palette` / `teamColor` / `types[].theory` / 每精灵 team 字段 |
| 标注 / 预览 | `build/building_atlas_v3_labeled.png`、`building_preview_v3_1x.png`、`_2x.png` | 68 个蓝 / 红主状态标注板 + 整图预览 |
| 动画图集 | `build/anim_v3/anim_atlas_v3.png` / `.json`、`strips/*.png`（68 条）、`anim_contact_v3.png` | 3864×5964，**68 序列 / 408 帧**（17 类 × idle / active / action / dmg），帧为**占位色整帧**（运行时着色器换色） |
| 演示页 | `tactical_grid_v3.html`（6.76 MB） | v6 地形 + 17 类全阵容预置基地（41 格）+ 动画控制条 + 运行时动画层（蓝 / 红方着色器换色）+ 小地图 / BUILD 图标 |
| 对照板 | `shots/v3_team_compare.png`（17 类 × 占位/蓝/红/受损 六列）、`shots/v3_palette_board.png`（38 色 + 蓝/红三档） | 评审 / 说明用 |
| 运行截图 | `shots/v3_base.png`、`v3_overview`、`v3_teams`、`v3_red_anim`、`v3_printer`、`v3_anim_{laser,railgun,skyhook,silo,drone,active}`、`v3_damaged`、`v3_levels`、`v3_mobile`（14 张） | `tools/shot_v3.py` 无头 Chromium 实拍（含运行时断言：动画槽 17 / 红方 0 蓝像素 / 受损 15 dmg 槽 等） |
| 校验 | `verify/verify_v3.py` → `verify/verify_v3_results.json`；`verify/verify_v3_draft.py`（DRAFT-1，保留） | 见 §8 |
| 文档 | `README_v3.md`、`terrain-sprites-fusion-v3.zip`、`../history.md`、`../experience.md` | 本文件 + 打包 + 易错点 / 经验追加 |

DRAFT-1（6 座初版，已上传过）保留在 `build/draft_v1/`（36 精灵 + `draft_preview_v1*.png` + `draft_teamcolor_check.json`）与 `verify/verify_v3_draft.py`（9/9），作为过程稿与对照。

---

## 1. 三条新美术方向如何落进 v3.1

| 用户定调 | 落地机制 | 代码 / 数据落点 |
|---|---|---|
| ① 配色统一 | 全部 17 类共用一套 **38 色彩色板**（中性 18 + 青 7 + 琥珀 5 + 紫 5 + 阵营占位 3）。`a.finish()` 之后逐像素做**调色板吸附**（色族分类 → 族内最近欧氏距离；alpha 不变；极暗接触阴影保留） | `tools/v3_pal.py`：`NEUTRALS / ENERGY / WARN / ANTI`、`quantize_palette()`、`palette_json()`；图集 JSON `palette` |
| ② 阵营色预留区 | 每座在 builder 里用 `TeamMask` 画 **≥2 处平整色块**（底座前缘裙带 + 立面宽横带 / 环带 / 塔中段 / 裙墙弧带…），只记录 shade 档位；4× 超采样下采样后 coverage≥0.5 的像素写入**精确占位色**（`#e6eaec` / `#eef1f2` / `#d0d6da`）。蓝 / 红方版本 = `apply_faction()` 仅替换这三种占位色 → 其余像素逐字节相同。动画帧同样只存占位色整帧，运行时着色器按 `aFaction` 实时换色 | `tools/v3_pal.py`：`TeamMask / team_face_y / team_face_x / team_cyl_band / team_arc_band / finalize() / apply_faction() / team_regions() / team_json()`；`tools/v3_b_final.py`（6 座 draft + 11 座阵营带包装）；`tools/v3_ext.js`（`v3TeamSwap` 着色器） |
| ③ 外观有理论支撑 | 每座按真实工程 / 物理结构画（§4 每类「理论依据 + 可辨结构」）；造型参照 `concept_ai_v3/draft_v1、draft_v2` 概念图定稿 | `tools/v3_b_draft.py`（6 座：塔台式激光塔重写、打印厂新写、其余包装）、`tools/v3_b_final.py`（11 座包装 + 阵营带）、`tools/v3_theory.py`（17 类 theory）→ JSON `types[].theory` |
| 动画口径 | AI 概念图只作剪影 / 配色参照；动画 = **参数化 / 分层程序化重绘**（`St(seq, t)` → 部件随 t 旋转 / 升降 / 展开，发光 / 烟雾 / 电弧独立层） | `tools/v3_art.py`（`one()` 修复，见 §5）、`tools/gen_v3_atlas.py::gen_anim`、`tools/v3_ext.js` |

## 2. 统一调色板（38 色，写入 `palette`）

- **结构金属仅三档中性色**（各 6 级柔和色带）：
  - 石墨灰 graphite：`#1c2126 #252b31 #2b3138 #333a42 #3d454e #48515b`（主暗面 ~`#2b3138`）
  - 钢灰 steel：`#5f6870 #6f7880 #7d868e #8b949c #99a2a9 #a6aeb5`（主中面 ~`#8b949c`）
  - 浅合金白 alloy：`#aab2b8 #b6bec4 #c2c9ce #c9d0d4 #d5dade #dfe3e6`（主亮面 ~`#c9d0d4`）
- **能量 / 光学统一青色**：`#0e5f73 #1b90a8 #2fb7cc #4fd8e8 #8fe9f3 #d8f8fc #f4fdff`（主色 **`#4fd8e8`**，带柔光晕）——等离子体、光束、电弧、灯带、指示灯全部同一青色。
- **琥珀黄**：`#8a5a1c #c4842a #e8a33a #f6c26a #ffe2a8`（主色 **`#e8a33a`**）——仅警示条 / 警示灯 / 热源。
- **紫色**：`#4b2f96 #7048c8 #9a6bf0 #bfa0f8 #e4d6ff`（主色 **`#9a6bf0`**）——仅反物质 / 量子相关小面积光效（真空球、井盖徽记、导弹尖锥、干扰核心），不做大面积色。
- **旧 v1/v2 橄榄绿军用色（0x4a5a3a 系）不再用于 v3**：吸附时任何偏绿（h 68°–150°）一律归入 cyan；verify V02 断言调色板内不存在「G 为最大通道且 G−R>10 且 G−B>10」的条目，38 色全唯一。
- 吸附规则（`quantize_palette`）：色度 `d=max−min`；`d≤34` 或相对饱和度 `<0.20` → 中性族（冷灰 / 钢蓝灰金属不会被误判成紫 / 青）；否则按色相分族：`68°–235°`→cyan（含绿）、`235°–330°`→purple、其余→amber（含红）；族内取 RGB 欧氏距离最近条目。`alpha==0`、`max<26`（接触阴影）与 `max<34 且 s<0.137` 的极暗像素保留；半透明烟 / 汽（alpha 0–255）同样吸附。全部 114 精灵 + 408 帧都过这条管线。

## 3. 阵营色预留区契约

- 占位色（离散 palette key，纯平涂，无纹理 / 图案）：

  | shade | key | 用途 |
  |---|---|---|
  | base | **`#e6eaec`**（`teamColorKey`） | 主占位：正面裙带 / 横带主面 |
  | light | `#eef1f2` | 受光面 / 顶面（如打印厂横梁顶面） |
  | dark | `#d0d6da` | 背光面 / 侧面 |

- 阵营替换色表 `factions`：

  | faction | base | light | dark |
  |---|---|---|---|
  | blue | **`#2f8fd8`** | `#4aa8ec` | `#20639e` |
  | red | **`#d84a3a`** | `#f0705e` | `#9c2f24` |

- 每精灵 JSON：`teamColorKey`、`teamShades`、`teamRegions:[{shade,key,bbox,px}…]`（8 连通域，按 px 降序）、`teamRegionCount`、`teamPx`、`primaryRegions`（px≥40 的主要区域数，**38 个占位精灵全部 ≥2**，受损态同样 ≥2）。
- 静态图集三变体命名：`<type>_<key>`（蓝）/ `<type>_<key>_red`（红）/ `<type>_<key>_placeholder`（占位）；std `key ∈ {intact, damaged}`，fusion `key ∈ {intact, damaged_l1, damaged_l2, damaged}`。`types[].sprites` 映射齐全。
- 替换规则：`apply_faction(img, faction)` 只匹配 `RGB==占位 key 且 alpha==255` 的像素并改写为对应 faction shade；**其余像素逐字节相同**（verify V06 对 38 个占位精灵 × blue/red 断言：替换后数组 == 图集内 blue/red 精灵、变化像素数 == `teamPx`、mask 外差异 0、蓝红差异仅落 mask 内、faction base 像素数 == 占位 base 像素数、无残留占位色、蓝红均值距离 ≥100）。
- **动画帧**：68 条 strip / 408 帧只存**占位色整帧**（每帧均含 ≥2 处占位区、≥416 占位像素，verify V07）；演示页 `v3_ext.js` 动画层片元着色器 `v3TeamSwap(c, vFac)` 精确匹配三档占位色（距离阈值 0.006，且 `c.a>0.996`），按实例属性 `aFaction`（蓝 0 / 红 1）实时替换为 `uTeamB / uTeamR`（取自 `meta.teamColor.factions`）；离线可由 `v3_pal.apply_faction(strip, 'blue'|'red')` 派生蓝 / 红帧条。`bldSpriteId` 在 v3_ext 中重写：红方同样支持 `damaged(_l1/_l2)` → `<key>_red`。

## 4. 17 类全阵容（15 std + 2 聚变；1×1 / 2×2 混合）

| 类型 | 中文名 | 尺寸 | kind | 占位 px / 区域（完好） | 占位 px / 区域（受损） | topPx（蓝完好） | 概念参照 / 来源 |
|---|---|---|---|---|---|---|---|
| `mobile_base` | 机动基地 | 2×2 | std | 1055 / 4 | 1055 / 4 | 104 | draft_v2/mobile_base ★draft |
| `fusion_ring` | 核聚变电站·环 | 1×1 | fusion | 558 / 3 | 416 / 2（L3） | 69 | 既有理论化结构 + 阵营带 |
| `fusion_titan` | 核聚变电站·泰坦 | 2×2 | fusion | 1972 / 5 | 1321 / 4（L3） | 132 | draft_v1/fusion_titan ★draft |
| `comms_station` | 通讯站 | 1×1 | std | 712 / 3 | 712 / 3 | 78 | 既有理论化结构 + 阵营带 |
| `quantum_center` | 量子超距通信中心 | 2×2 | std | 1942 / 3 | 1942 / 3 | 194 | 既有理论化结构 + 阵营带 |
| `resource_plant` | 资源处理厂 | 2×2 | std | 1305 / 4 | 1305 / 4 | 127 | 既有理论化结构 + 阵营带 |
| `printer_factory` | 3D 激光打印工厂 | 2×2 | std | 2147 / 4 | 2147 / 4 | 136 | draft_v2/laser_printer ★draft 新写 |
| `laser_tower` | II 型激光武器 | 1×1 | std | 663 / 3 | 663 / 3 | 102 | draft_v2/laser_tower ★draft 塔台式重写 |
| `railgun` | 中程电磁轨道炮 | 1×1 | std | 768 / 3 | 768 / 3 | 89 | draft_v2/railgun ★draft |
| `drone_nest` | 无人机巢 | 1×1 | std | 869 / 3 | 869 / 3 | 85 | 既有理论化结构 + 阵营带 |
| `repair_dome` | 纳米修复仓 | 1×1 | std | 1524 / 2 | 1524 / 2 | 54 | 既有理论化结构 + 阵营带 |
| `emp_tower` | 电磁干扰仪 | 1×1 | std | 742 / 3 | 742 / 3 | 86 | 既有理论化结构 + 阵营带 |
| `containment_ring` | 约束环反应场 | 2×2 | std | 2649 / 3 | 2506 / 4 | 96 | draft_v2/collider_field ★draft |
| `skyhook` | 天钩航天基地 | 2×2 | std | 1285 / 4 | 1285 / 4 | 196 | 既有理论化结构 + 阵营带 |
| `silo` | 地基核弹井 | 1×1 | std | 1189 / 2 | 1189 / 2 | 66 | 既有理论化结构 + 阵营带 |
| `molecular_cracker` | 分子裂解站 | 1×1 | std | 1013 / 4 | 659 / 3 | 99 | 既有理论化结构 + 阵营带 |
| `antimatter_reactor` | 反物质反应堆 | 2×2 | std | 1213 / 2 | 997 / 2 | 170 | 既有理论化结构 + 阵营带 |

★draft = 6 座 DRAFT-1 定稿直接复用（`v3_b_draft.DRAFT_BUILDERS`）；其余 11 座在 `v3_b_final.py` 包装既有理论化 builder 并追加阵营色带：

| 类型 | 阵营色带位置（v3_b_final.py） |
|---|---|
| `fusion_ring` | 方形基座前缘裙带（+y 面 base / +x 面 dark）＋ 散热塔 z22–30 中段环带（dmg≥3 跳过） |
| `comms_station` | 基座前缘裙带 ＋ 云台立柱 z17.4–25.4 环带 |
| `quantum_center` | 基座前缘裙带 ＋ 中央阶梯基座 cyl r44 z27–36 环带 |
| `resource_plant` | 地坪前缘裙带 ＋ 精炼罐 ×2 中段环带（40%–62% 高度） |
| `drone_nest` | 小基座 cyl r24 裙带 ＋ 上段六棱巢体宽横带 z43–53（受光面 base / 背光面 dark） |
| `repair_dome` | 白色圆底座 cyl r46 裙带 ＋ 底座顶面环形领圈（r 33.5–42 顶面环带） |
| `emp_tower` | 方形基座裙带 ＋ 塔身下段 cyl r11.5 z15–27 环带 |
| `skyhook` | 平台基座裙带 ＋ 细长塔架 z36–52 左 / 右面横带（按 builder 的屏幕坐标塔宽函数） |
| `silo` | 混凝土圆堡 cyl r45 裙带 ＋ 圆形井盖外缘环带（r 27–34.5） |
| `molecular_cracker` | 地坪前缘裙带 ＋ 右炉 z22–32 环带（左炉仅完好时 z26–38） |
| `antimatter_reactor` | 基座圆台 cyl r66 裙带 ＋ 散热塔中段环带 z42–58（受损 → 残存塔基 z13–21 环带，保证受损态仍 ≥2 区） |

### 每类「理论依据 + 可辨结构」（与 `tools/v3_theory.py` / 图集 JSON `types[].theory` 同文）

1. **机动基地 `mobile_base`（2×2）**
   - 理论依据：模块化六边形远征平台：六边形对称受力框架可模块拼接，磁悬浮/液压缓冲支脚隔离地形冲击；C2 指挥塔顶置通讯桅杆保证视线覆盖；甲板内嵌无人机停机坪；液压折叠臂用于现场组装/展开。
   - 可辨结构：六边形厚平台（六瓣对称裙边 + 顶面灯带）；磁悬浮缓冲支脚 ×4（平台角下磁垫）；液压折叠建造臂（机械花展开）；C2 指挥塔 + 通讯桅杆 + 顶部指挥灯带；甲板右侧无人机停机坪（青色环）；正面大舱门 + 资源接口。
2. **聚变·环（小型聚变堆） `fusion_ring`（1×1）**
   - 理论依据：紧凑型环形磁约束聚变堆：环形真空室被水平极向场线圈（PF）环抱，等离子体电流由中心螺线管感应；外侧散热塔以淡青水蒸气排出余热；方形基座承载并屏蔽中子。
   - 可辨结构：方形基座（基座状态灯 + 阵营裙带）；磁约束线圈主环（r=27 分块环 + 灯珠）；环形等离子体真空室（托卡马克环腔）；散热塔（分节鳍环 + 热雾 + 阵营中段带）；冷却回路管道。
3. **核聚变电站 `fusion_titan`（2×2）**
   - 理论依据：球形托卡马克（Spherical Tokamak）：低长径比球形真空室更利于高比压约束；环向场线圈（TF）绕球壳纵切、极向场线圈（PF）水平环绕约束等离子体；中心螺线管柱感应等离子体电流；底部偏滤器排出热量与灰渣；冷却塔将一次回路余热以淡青水蒸气排出。
   - 可辨结构：球形真空室（浅合金白球壳 + 中央主等离子窗 / 副窗）；环向场线圈（两条倾斜纵环）；极向场主环（水平大环）；中心螺线管柱 / 反应堆基座（环向灯带 + 阵营带）；冷却塔 ×3（分节散热鳍环 + 淡青热雾 + 阵营中段带）；冷却回路管道。
4. **通讯站 `comms_station`（1×1）**
   - 理论依据：抛物面雷达 + 双轴伺服云台：抛物面反射面把平面波聚焦到馈源（口径越大增益越高、波束越窄）；方位/俯仰伺服电机驱动碟面扫描空域；鞭天线阵列补充低频段；设备小屋内置收发信机。
   - 可辨结构：方形基座（角灯）+ 阵营裙带；设备小屋（百叶散热槽 + 状态灯）；鞭天线阵列 ×3；旋转云台立柱与伺服电机箱（阵营环带）；抛物面雷达碟 + 馈源 + 扫描波束。
5. **量子超距通信中心 `quantum_center`（2×2）**
   - 理论依据：三层同心旋转环（量子存储 / 纠缠分发 / 读出）+ 中央纠缠球：同心环对应三级量子态操纵层，环间相位由纠缠光子对关联；顶部双柱龙门悬挂读出探头；屏蔽基座隔离环境噪声。
   - 可辨结构：方形基座（阵营裙带）；中央阶梯基座与三层旋转环（青/紫灯环 + 环上节点）；中央纠缠球（悬浮 + 紫白辉光）；顶部双柱龙门 + 读数横梁；角部辅助屏蔽柜。
6. **资源处理厂 `resource_plant`（2×2）**
   - 理论依据：矿斗 + 传送带 + 精炼罐：矿斗经给料口把矿石落在传送带上，蓝色激光扫描面在线分选品位；精炼罐（带箍带与拱顶）完成熔炼/浸出，余热以蒸汽排出；管道输送成品。
   - 可辨结构：地坪 + 阵营裙带；矿斗与给料槽；传送带（托辊 + 矿石 + 蓝色扫描光幕）；精炼罐 ×2（分节箍带 + 拱顶 + 蒸汽 + 阵营中段带）；主处理厂房 + 料斗塔。
7. **3D 激光打印工厂 `printer_factory`（2×2）**
   - 理论依据：开放式方形龙门式 3D 激光打印厂（X-Y 龙门 + 振镜扫描）：四角格构立柱与顶部桁架梁组成方形龙门框架；顶部框内平贴青色激光扫描网格（振镜扫描平面）；中置横梁上的打印头可 X/Y 移动并 Z 向升降，喷嘴当前关闭（仅指示灯）；四周材料卷轴供料 + 待命机械臂上下料；半透明玻璃墙维持恒温洁净工况；内部中空留待成型件（初版按用户要求不放车辆 / 线框 / 打印光束）。
   - 可辨结构：方形厚基座平台（地板拼缝 + 前缘琥珀警示短条）；四角格构立柱（交叉斜撑 + 柱脚墩）+ 顶部桁架梁 ×4；顶部框内平贴的青色激光扫描网格；中置横梁（阵营色宽带）+ 滑座 + 悬吊打印头（机头 + 收拢喷嘴 + 小指示灯）；材料卷轴 ×5 + 待命机械臂 ×3；后侧两面半透明玻璃墙（竖框 + 高光）。
8. **II 型激光武器（塔台式） `laser_tower`（1×1）**
   - 理论依据：塔台式高能激光炮塔（机场塔台 / 城楼挑台式布局）：厚重圆形齿轮回转座 + 液压支撑脚完成 360° 方位回转与后坐承载；较细竖直方形塔柱内置竖向散热鳍片并把发射点抬高（视距 d≈√(2Rh) 增大、射界越过障碍），柱面青色棱线灯带兼作状态标识；顶部外挑环形塔台形成 360° 射界并承载一具大型可旋转激光主发射器（深色镜筒 + 大口径聚焦镜片，共孔径输出）与两具小辅助口（测距/指示）。
   - 可辨结构：厚重圆形底座（齿轮回转圈 + 分节圆柱基座 + 环形青色灯带 + 正面检修舱门）；液压支撑脚 ×4（斜撑活塞 + 地面脚垫 + 琥珀端头）；细长方柱塔身（竖向散热鳍片 + 中线青色棱线灯带 + 斜撑柱脚）；顶部外挑环形塔台（挑檐 + 外沿青色灯珠 + 琥珀警示弧线 + 回转座坑）；大型可旋转主发射器（回转座 + 摇架 + 深色镜筒 + 箍环 + 青色大镜片）；两个小辅助发射口（前左 / 前右）。
9. **中程电磁轨道炮 `railgun`（1×1）**
   - 理论依据：双轨电磁轨道炮：两根平行导轨通过脉冲成形网络（PFN）电容组逐格放电，在电枢上形成洛伦兹力加速弹丸；导轨间绝缘炮膛 / 能量槽；炮尾电容组逐格亮起表征充能进度；液压后坐缓冲吸收反冲；炮口电弧即残余等离子体。
   - 可辨结构：两根平行导轨 + 导轨间能量槽（蓄力发光）；炮尾电容组（5 格逐格亮起）+ 散热片；回转底座（齿轮环）+ 液压支撑腿 ×3；炮耳摇架；液压后坐缓冲（发射时后移）；炮口电弧。
10. **无人机巢 `drone_nest`（1×1）**
   - 理论依据：蜂巢格栅巢体 + 底部弹射轨：六棱蜂巢结构以最少壁面提供最大舱位（蜂窝堆叠）；各面格栅式起降口供无人机垂直出入；底部两条导轨以电磁/弹力弹射加速起飞；顶部旋转侦察天线提供俯视视场。
   - 可辨结构：小基座（阵营裙带）；底部无人机弹射轨 ×2（导轨灯 + 枕木）；下段六棱巢体 + 上段六棱巢体（蜂窝格栅起降口 + 阵营宽横带）；顶部六边形巢盖 + 旋转侦察天线。
11. **纳米修复仓 `repair_dome`（1×1）**
   - 理论依据：半透明穹顶修复舱：半球形压力穹顶以最小表面积容纳最大作业体积；内部纳米修复液（半透明绿色）由多节机械臂对受损单元逐点喷涂；底座侧面舱口供无人机 / 单元出入；底座顶面环带为阵营涂装区。
   - 可辨结构：白色圆形底座（环形绿灯 + 侧舱口 + 阵营裙带）；半透明穹顶（纳米修复液 + 气泡粒子 + 扫描环）；穹顶基座环带（阵营色环）；内部多节机械臂（逐点修复）。
12. **电磁干扰仪 `emp_tower`（1×1）**
   - 理论依据：EMP 线圈塔：塔身自上而下三级环形线圈（亥姆霍兹式）由脉冲电容器组放电，产生强瞬态电磁脉冲；中央悬浮干扰核心以陀螺环稳定；基座三只全息投影柱投射假目标。
   - 可辨结构：方形基座（阵营裙带）+ 全息投影柱 ×3；塔身（下粗上细两级圆柱 + 警示纹 + 阵营环带）；EMP 环形线圈 ×3（后台/前弧 + 灯珠）；中央旋转干扰核心 + 陀螺环；塔顶尖刺天线。
13. **约束环反应场 `containment_ring`（2×2）**
   - 理论依据：环形加速器 / 磁约束装置：同心环形束流管道（主对撞环）由成串分块超导偶极磁体弯转；水平极向场环与两道倾斜约束环提供聚焦；中央真空球容纳反物质 / 量子态（紫色小面积光效）；低温冷却管线与隔离沟、防爆墙构成安全壳。
   - 可辨结构：同心主磁体环（前弧分块 + 环上警示块 + 紫灯 + 环面阵营带）；倾斜约束环 ×2（绕球）+ 上层小环；中央真空球（紫白等离子盘）；中央基座（两级圆柱 + 阵营带）；隔离沟（地面暗环）+ 防爆墙（黄黑警示 + 阵营裙带）+ 四角隔离装甲块。
14. **天钩航天基地 `skyhook`（2×2）**
   - 理论依据：磁轨弹射塔 + 太空对接环：细长塔架把磁轨弹射架抬到高空以获得初速与入轨窗口；侧面磁轨弹射架沿斜向导轨加速空投舱 / 载荷；塔顶太空对接环与信标用于轨道对接；塔右侧挂架悬停待发空投舱。
   - 可辨结构：方形平台基座（阵营裙带）+ 中央升降井口；细长塔架（银白桁架节点 + 阵营横带）；侧面磁轨弹射架（斜向发射导轨）；空投舱挂架 ×3；顶部太空对接环 + 信标。
15. **地基核弹井 `silo`（1×1）**
   - 理论依据：圆形发射井 + 滑移式井盖：混凝土圆堡承受爆压；圆形井盖沿导轨滑开露出井口；发射井架把导弹垂直弹出，尾焰由导流槽排出；警戒塔与探照灯负责近防。
   - 可辨结构：混凝土圆堡基座（射击孔 + 阵营裙带）；圆形发射井口 + 滑移井盖（阵营外缘环带）；导弹 + 尾焰（开井 / 升空时）；发射井架 / 警戒塔（探照灯）。
16. **分子裂解站 `molecular_cracker`（1×1）**
   - 理论依据：裂解炉 + 球形反应釜 + 输送管：两座高温裂解炉（高矮双塔）把原料分子热解；球形反应釜承受内压并完成重组；斜向输送管把裂解气送入釜顶；余热由散热器排出。
   - 可辨结构：地坪（阵营裙带）；高耸裂解炉 ×2（左高右矮，分节 + 排气帽 + 阵营中段环带）；球形反应釜（前中）；斜向输送管 + 废墟入口；展开式散热器（active）。
17. **反物质反应堆 `antimatter_reactor`（2×2）**
   - 理论依据：反物质球 + 磁约束笼 + 冷却塔 + 防爆堤：反物质以电磁/磁阱悬浮在磁约束笼中避免与物质接触湮灭；冷却塔排出湮灭余热；外圈隔离沟、防爆堤与紧急停机井构成被动安全壳；紫色为反物质/量子专用光效。
   - 可辨结构：隔离沟 + 混凝土基座圆台（阵营裙带）；中央反物质球（紫色等离子 + 磁约束笼/环）；紧急停机井 ×2（紫圈 + 栅格）；防爆堤（弧形低墙 + 黄黑警示 + 紫灯）；巨型散热塔（紫能量槽 + 阵营中段环带）。

## 5. 动画（参数化 / 分层程序化重绘）

- **序列**：每类 4 条 —— `idle`（待机循环，演示页默认）/ `active`（工作 / 强化循环）/ `action`（一次性动作，非循环）/ `dmg`（受损循环：冒烟 / 电弧 / 闪烁；std 用 damaged 外观，聚变用 L2 外观）。共 17×4 = **68 序列 / 408 帧**；每帧为该类型在同一 4× 超采样 + 38 色吸附管线下的**整帧重绘**（含接触阴影），运行时动画层（renderOrder 901）叠在静态层（900）之上完全覆盖、无残影。
- **帧条**：`build/anim_v3/strips/<type>_<seq>.png`（横向连续帧，单帧 128×(top+64) 或 256×(top+128)）；`anim_atlas_v3.png`（3864×5964）按行货架排布，`anim_atlas_v3.json` 给每序列 `frames/fps/loop/dmgLevel/frameSize/atlasRect/strip`。
- **占位色帧 + 运行时换色**：帧只存占位三档；`v3_ext.js` 顶点属性 `aFaction`（0 蓝 / 1 红）→ 片元 `v3TeamSwap()` 替换。`shot_v3.py red_anim` 实测：全 17 座切红方 + ACTIVE 循环，激光塔包围盒内红方 base 像素 ≈ 6600、蓝方 base 像素 0，`factionOfSlot == 1.0`。
- **`one()` 修复（v3.1 关键动画修复）**：`tools/v3_art.py::one(t,a0,a1,b0,b1)` 原实现只做「升 0→1」与「落 1→0」两段，`[a1,b0)` 平台期误返回 0 —— 结果是所有「升到 1 保持一段时间再回落」的动作在中段归零：核弹井开井 / 导弹升起（`lid_open=one(t,0,0.30,0.94,1.0)`、`m_rise=one(t,0.28,0.74,0.94,1.0)`、`m_flame=one(t,0.68,0.80,0.90,1.0)`）、激光塔开火保持、天钩弹射、轨道炮开火、无人机波浪放出、干扰仪脉冲、修复臂展开等；旧配色 v3 的「silo action 帧无开井 / 导弹」疑点即由此引起。修复为平台期返回 1.0（`a1==b0` 的调用如 `charge` 行为不变），并重生成全部 408 帧。
- **动作层细节（v3.1 定稿）**：`laser_tower:action` = 蓄能（0–0.34）→ 33 px 青色主光束（#4fd8e8 外层 + #8fe9f3 中层 + `#f4fdff` 白芯 + 末端衰减斑，沿镜筒中轴 dx24/dy−5；画布宽 128、镜口 x≈91，右缘仅余 4 px 无法再长）→ 余辉（0.34–0.86），镜口爆闪只在 f3–f4 最强；`drone_nest:action` = 五架四旋翼机体（翼展 ≈ 11 px：X 形旋翼臂 + 亮青桨盘环 + 合金机身 + 青色座舱灯 + 类型色点缀：攻击琥珀炮 / 防御护盾环 / 后援亮青核心 / 自爆琥珀核 / 维修机械臂）沿错开落点放出（`TOPMAN["drone_nest"]=128` 供飞行余量）；`skyhook:action` 弹舱沿斜轨爬升 → 出坞喷焰；`silo:action` 开井 → 导弹升起 → 尾焰（`TOPMAN["silo"]=104`）。
- **运行时**：`pickAnim(b)` —— 蓝 / 红方同样走 idle / active / action / dmg（聚变仅 `intact` 走循环、`damaged_l2` 走 dmg 循环，L1 / L3 用静态精确档位精灵）；`triggerAction(uid,{types,offset,label})` 只对完好建筑（蓝红均可）触发一次 action；`setMode / setSpeed / setPlaying / setTime / clearAction / snapshot / seqOf / seqOfType / factionOfSlot`。控制条 `#animctl`：播放 / 暂停、待机、工作、速度（0.5× / 1× / 2×）、全部动作、激光发射、轨道炮蓄力、天钩弹射、开井发射、机械花展开、无人机放出。

## 6. 演示页 `tactical_grid_v3.html`

- `tools/build_v3_html.py`：原版外壳 + terrain v6 图集 / `demo_script.js` + `building_atlas_v3`（内嵌 base64）+ `anim_atlas_v3` + `buildings_ext.js` / `fusion_ext.js` / `v2_ext.js`（零改动）+ `v3_ext.js`；`__BUILDING_META__` = 图集 JSON + `anim` 声明（含 `teamColor`、每类型 `anim / animStrip`）+ `sources`（三图集 md5）；`BUILD 3.1.0`，状态栏 `SMOOTH v3 ATLAS ONLINE · 17 TYPES · 114 SPR · ANIM 68 SEQ / 408 FR`。
- 预置基地：17 类全阵容 11×8 基地 41 格（8 座 2×2 + 9 座 1×1）。BUILD 列表 17 项图标按 `localBBox` 等比适配；小地图 17 类 + 四级损坏配色。
- 交互（沿用 v2 框架）：放置 / 蓝图校验 / 拆除 / STATE 切换 / RESET BASE / TARGET 读数 / 缩放平移；v3 新增动画控制条与 `window.__ANIM / __V3 / __TACTICAL.ANIM`。

## 7. 文件与复现

新增 / 重写（v3.1）：
- `tools/v3_pal.py`（调色板 + TeamMask + 吸附 + faction 替换 + 区域统计）
- `tools/v3_b_draft.py`（6 座 draft builder）、`tools/gen_v3_draft.py` + `verify/verify_v3_draft.py`（DRAFT-1 过程稿）
- `tools/v3_b_final.py`（最终 17 类注册表：6 draft + 11 包装 + `team_prism_band`）、`tools/v3_theory.py`（17 类 theory）
- `tools/gen_v3_atlas.py`（v3.1 重写：114 精灵三变体 + 占位动画帧 + 标注 / 预览）
- `tools/v3_art.py`（`one()` 平台期修复）、`tools/v3_ext.js`（`bldSpriteId` 红方档位、`v3TeamSwap` 着色器、`aFaction`、红方动画放开、`seqOfType(type, accent)` / `factionOfSlot`）、`tools/build_v3_html.py`（v3.1 文案 + `anim.teamColor`）
- `tools/shot_v3.py`（14 张运行截图 + 运行时断言）、`tools/make_v3_sheets.py`（`v3_team_compare.png` / `v3_palette_board.png`）
- `verify/verify_v3.py`（11 项）

复现（全部确定性：同 seed / 同代码 → 同 md5）：
```bash
cd terrain-sprites
python3 tools/gen_v3_atlas.py          # ≈6–7 min：静态 114 精灵 + 408 帧动画图集（静态部分 md5 连续两次一致）
python3 tools/build_v3_html.py         # ≈0.7 s：tactical_grid_v3.html
python3 tools/shot_v3.py               # ≈5 min：shots/v3_*.png（含运行时断言）
python3 tools/make_v3_sheets.py        # 对照板 / 调色板板
python3 verify/verify_v3.py            # 11/11 PASS → verify/verify_v3_results.json
python3 verify/verify_v3_draft.py      # 9/9 PASS（DRAFT-1，保留）
```

确定性指纹：

| 产物 | 尺寸 | md5 |
|---|---|---|
| `build/building_atlas_v3.png` | 4096×1500 | `10d17de907e2141bed5cbb257d4374ac` |
| `build/anim_v3/anim_atlas_v3.png` | 3864×5964 | `7564d74ffe0d783640d2e077f0a246b1` |
| `build/anim_v3/anim_atlas_v3.json` | — | `a8052d7fd0aa2d48574b26c77f10e833` |
| `tactical_grid_v3.html` | 6871171 B | `e79fd16ac5c80ed233b2c20f468b0b30` |
| `build/draft_v1/draft_atlas_v1.png`（DRAFT-1） | 3972×538 | `2902b594ecc8661aa5653aa044c3478a` |

## 8. 校验结果

`verify/verify_v3.py`（全量）→ **11/11 PASS**（`verify/verify_v3_results.json`；重复运行逐行一致）
```
PASS V01.atlas_structure · sprites=114 (blue/red/ph=38/38/38) types=17 atlas=(4096, 1500) top_clip=0 errors=[]
PASS V02.palette_contract · allColors=38 (35 palette + 3 team) errors=[]
PASS V03.theory_17types · types=17 min basis len=71 errors=[]
PASS V04.palette_quantized · placeholders=38 off_palette=0 []
PASS V05.team_regions_identified · placeholders=38 errors=0 []
PASS V06.faction_replace_byte_exact · placeholders=38 errors=0 []
PASS V07.anim_atlas · seqs=68 frames=408 strips_ok=68/68 atlas=(3864, 5964) min_team_px/frame=558 min_team_regions/frame=2 errors=[]
PASS V08.html_contract · html=6871171B errors=[]
PASS V09.v1_v2_protected_md5 · protected=45 changed=[]
PASS V10.shots_exist · want=16 missing=[] too_small=[]
PASS V11.deterministic_sample · samples=4 errors=[]

== verify_v3: 11/11 passed; failed=[]
```

`verify/verify_v3_draft.py`（DRAFT-1 6 座，保留）：9/9 PASS（`verify/verify_v3_draft_results.json`）。

`tools/shot_v3.py` 运行时自检（无头 Chromium + swiftshader，console errors 0）：
```
initial 17 类 / 17 预置 / 41 CELLS / 17 INTACT
anim slots at start: 17 of 17 seqs: ['idle']
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_base.png 856984 B 
base team pixels  blue≈ 8938  red≈ 0
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_overview.png 975675 B 
red buildings: 5
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_teams.png 882686 B 
teams team pixels  blue≈ 6220  red≈ 1417
red anim slots: 5 [('skyhook', 'idle'), ('fusion_titan', 'idle'), ('mobile_base', 'idle'), ('comms_station', 'idle'), ('emp_tower', 'idle')]
red anim laser_tower: {'uid': 13, 'seq': 'active', 'frame': 5, 'state': 'intact', 'accent': 'red'} slot faction= 1
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_red_anim.png 548150 B 
red_anim laser_tower rect team pixels  red≈ 6625  blue≈ 0 clip= {'x': 539, 'y': 123, 'width': 342, 'height': 544}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_printer.png 677274 B 
anim laser: {'uid': 13, 'seq': 'action', 'frame': 5, 'state': 'intact', 'accent': 'blue'}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_laser.png 553221 B 
anim railgun: {'uid': 14, 'seq': 'action', 'frame': 4, 'state': 'intact', 'accent': 'blue'}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_railgun.png 529781 B 
anim skyhook: {'uid': 1, 'seq': 'action', 'frame': 4, 'state': 'intact', 'accent': 'blue'}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_skyhook.png 566362 B 
anim silo: {'uid': 17, 'seq': 'action', 'frame': 6, 'state': 'intact', 'accent': 'blue'}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_silo.png 480762 B 
anim drone_nest: {'uid': 11, 'seq': 'action', 'frame': 4, 'state': 'intact', 'accent': 'blue'}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_drone.png 517228 B 
active seqs: 17 [('blue', 'active')]
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_anim_active.png 915383 B 
damaged stats: 17 intact 0 damaged 17 fusion: {'intact': 0, 'damaged_l1': 0, 'damaged_l2': 0, 'damaged': 2}
damaged anim slots: 15 dmg seq: 15 others: []
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_damaged.png 902369 B 
titan levels {'placed': [[18, 119, 110, 'intact'], [19, 121, 110, 'damaged_l1'], [20, 123, 110, 'damaged_l2'], [21, 125, 110, 'damaged']], 'n': 21}
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_levels.png 651427 B 
console errors: 0
wrote /home/user/Doubao/chats/38461200079432194/terrain-sprites/shots/v3_mobile.png 564575 B 
mobile console errors: 0
```

## 9. 截图与对照板（`shots/`）

| 文件 | 内容 |
|---|---|
| `v3_base.png` | 首屏默认视角（17 类预置基地，待机动画层 17 槽） |
| `v3_overview.png` | 全基地总览（zoom 0.62） |
| `v3_teams.png` | 阵营对照：5 座红方（skyhook / mobile_base / emp_tower / comms_station / fusion_titan）其余蓝方 |
| `v3_red_anim.png` | 全 17 座红方 + ACTIVE 工作循环（动画层着色器换色；激光塔框内 红≈6625 / 蓝=0） |
| `v3_printer.png` | 3D 打印工厂 2×2 特写 |
| `v3_anim_laser.png` / `v3_anim_railgun.png` / `v3_anim_skyhook.png` / `v3_anim_silo.png` / `v3_anim_drone.png` | 五座 ACTION 时刻（激光发射 / 轨道炮开火 / 天钩弹射 / 开井发射 / 无人机放出） |
| `v3_anim_active.png` | 全部 17 座 ACTIVE 循环总览 |
| `v3_damaged.png` | 全部受损（15 个 dmg 动画槽 + 2 聚变 L3 静态档位） |
| `v3_levels.png` | 聚变·泰坦 L0→L3 四级并排 |
| `v3_mobile.png` | 手机 390×844 默认视角 |
| `v3_team_compare.png` | 17 类 × [占位 intact / 蓝 / 红 / 占位 受损 / 蓝 受损 / 红 受损] |
| `v3_palette_board.png` | 38 色调色板 + 蓝 / 红三档 |

## 10. 审美评审（子代理，每两轮换新，迭代至 ACCEPT）

- **R1**（`verify/aesthetic_review_v3_round1.md` · 独立审美评审子代理 round 1 · 2026-12-21）：**VERDICT: ACCEPT · 8.0 / 10 · 档位「小修后交付」**，无 P0；提出 4 项 P1——激光塔 action 光束偏短偏白 / 无人机巢 action 机体过小 / 修复仓穹顶内构对比不足 / 通讯站碟面深青（teal）——及 4 项 P2（烟团偏圆、移动端 BUILD 标签截断、打印厂龙门内部偏空、天钩出焰偏小）。→ 主代理据此改 4 项 P1 并重生成（r2，见 §13）。
- **R2**（`verify/aesthetic_review_v3_round2.md` · 全新独立审美评审子代理 round 2 · 2026-12-21）：**VERDICT: ACCEPT · 8.4 / 10（R1 8.0 → R2 8.4，+0.4）· 档位「可直接交付用户过目」**，无 P0、无 P1；R1 四项 P1 逐条复核均「已修好」，四座被改建筑完好 / 受损 / idle / active / action / dmg 帧回归检查无新裁切、越界、重叠或穿帮；残留仅 P2（自爆无人机琥珀核未显形、修复仓底座一小段黑槽 + 内液层次偏平、烟团偏圆、移动端 ANIM 控制条略挤、打印厂内部偏空、天钩喷焰偏弱），留待后续版本。

> R2 摘要（原文）：v3.1 r2 共 17 类建筑精灵（114 静态 / 68 序列 408 帧），调色板统一（38 色吸附、零旧橄榄绿残留），蓝/红阵营涂装在基地、对照板与动画帧内读色清晰、位置成体系；造型有理论支撑，17 类剪影在 1×1 与 2×2 组内基本互辨，动画四态（idle/active/action/dmg）叙事可读。第 2 轮独立评审 **ACCEPT 8.4/10**，无 P0、无 P1：R1 提出的激光束加长加青、无人机机体放大、穹顶内构提对比、碟面中性化四项 P1 均已闭环，且四座被改建筑各状态帧未见回归；残留仅为 P2 锦上添花项（自爆无人机琥珀核、修复仓底座黑槽与内液层次、烟团轮廓、移动端控制条、打印厂内部工装、天钩喷焰），可留待后续版本迭代。

> 评审证据：`verify/review_artifacts/v3_round1/`（40 件裁切/放大）、`verify/review_artifacts/v3_round2/`（28 件裁切/放大）。按用户口径，素材/美术类任务不走独立功能复核子代理、只保留审美评审；功能面由 `verify/verify_v3.py` 11/11 自检覆盖。

## 11. 受保护产物（未改动）

- v1 / terrain v6：25 个文件（`verify_smooth_v2.py` 顶部 `V1_PROTECTED`，含 `building_atlas.png`、`buildings_ext.js`、`gen_building_atlas.py`、`build/terrain_atlas.png` 等）。
- v2：13 个文件（`tactical_grid_v2.html a70cce70…`、`fusion_atlas_v2.png 7fe3c2ce…`、`fusion_atlas_v2.json 635ca0e5…`、`building_atlas_v2.png 5d174278…`、`building_atlas_v2.json b6747bfb…`、`smooth_v2.py fc2def11…`、`gen_building_atlas_v2.py 03a6a1ff…`、`build_v2_html.py 3b6c070c…`、`v2_ext.js 57924e1e…`、`shot_v2.py 31649b8d…`、`verify_smooth_v2.py bb7bfe3b…`、`verify_smooth_v2_results.json 073072fa…`、`README_v2.md 189eacf5…`）。
- 旧 zip 7 个（`OLD_ZIPS`）。verify_v3 V09 合计 45 项全部一致。

## 12. 已知限制 / 说明

- 受保护文件 `tools/buildings_ext.js` 的 `bldSpriteId` 不认识 `_red` 损毁档位：由 `v3_ext.js` 在加载时重写（追加顺序在 `fusion_ext.js` 之后，覆盖其包装），v1 / v2 页面不受影响。
- 红方损毁态在 v2 框架里没有真实数据来源（演示页只有全局 STATE 切换），图集 / 运行时已备好 `damaged_red` 与聚变 `damaged_l1_red / damaged_l2_red`，供后续阵营玩法直接使用。
- 动画帧为占位色存储：直接看 `anim_atlas_v3.png` 时阵营带是浅灰占位色，属设计使然（运行时着色器换色 / 离线 `apply_faction` 派生）。
- 1×1 建筑（尤其激光塔、干扰仪）在 4096 宽图集里 height 较小属正常；运行时可放大观察。
- 审美评审 R1 的 P1 项已修（v3.1 r2）：激光塔 action 光束 23→33 px 并改青色 + 白芯；无人机机体翼展放大到 ~11 px；修复仓穹顶内液加深提对比（内液青色不透明度 190+、外壳玻璃 alpha 16+）；通讯站碟面改中性金属（`draw_dish` 的 glow 只在碟沿灯珠处施加，不再整面罩染；`quantum_center` 小碟同步受益）。R1 的 P2（烟团更不规则 / 移动端 BUILD 标签截断 / 打印厂内部工装 / 天钩出焰更亮）未处理，留待后续版本。

## 13. 变更记录

- **v3.1 定稿 r2（2026-12-21）**：按审美评审 R1 的 4 项 P1 修改后重生成——激光塔 action 光束加长改青 + 白芯；无人机巢 action 重画四旋翼机体并错开落点（`TOPMAN drone_nest 92→128`）；修复仓穹顶内液对比；通讯站碟面中性化（`draw_dish` 只沿碟沿发光）——图集 4096×1500 / 动画 3864×5964、`verify_v3.py` 11/11、14 张截图与对照板重拍；随后由全新的审美评审子代理做 R2 复核。
- **v3.1 定稿 r1（2026-12-21）**：17 类全量重绘（114 精灵）+ 占位色动画帧（68 序列 / 408 帧）+ 运行时着色器换色 + `one()` 平台期修复 + 演示页重建 + `verify_v3.py` 11 项 + `shot_v3.py` 14 张截图 + 对照板 + 审美评审 R1（ACCEPT 8.0/10，4 项 P1 建议）。
- **v3.1 DRAFT-1（2026-12-21）**：6 座初版（36 精灵）+ `verify_v3_draft.py` 9/9（保留 `build/draft_v1/`）。
- **v3.0（旧配色）**：17 类初版 53 精灵 + 68 序列 / 408 帧（旧配色，已被 v3.1 替换；备份 zip 在 agent work 目录 `old_v3_colorway_build.zip` / `old_v3_colorway_tactical_grid_v3.html`）。
