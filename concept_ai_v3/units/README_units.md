# units · 可抓握机械臂 + 独立运输车（废除基地方案后的单位线）

> 2026-12-22 · 用户指令：「废除基地方案。我们只留下机械臂。要求机械臂能抓握。运输车作为单独载具单位，同时要大点」
> 并新增长期偏好：**每做出一个建筑 / 单位精灵 / rig，就同时交付一个自包含 HTML 展示动画页**（含播放 / 逐帧 / 时间轴 / 分镜）。

旧 `pgt_mobile_base/`（纯净底板 + 塔 + 四臂 + 建造动画 + 旧版 64 长运输车 + 旧展示页）**文件保留在磁盘未删除**，仅停止投入；本目录是新的主线。

## 目录

```
units/
├─ stack/                       生成脚本（可复现）
│  ├─ tools/articulate.py, views_to_slices.py, rig_viewer.html    ply2d sprite-stacking rig 工具链副本
│  ├─ build_gripper_arm_rig.py  可抓握机械臂 rig（6 零件，含双指夹爪）→ rigs/arm_grip_rig/
│  ├─ build_crate_rig.py        补给货箱 rig（13×11×12）→ rigs/crate_rig/
│  ├─ build_vehicle_unit_rig.py 放大版六轮运输车 rig（7 零件）→ rigs/vehicle_unit_rig/
│  ├─ unit_render.py            多物体共享 zbuf 场景渲染器（load_rig / camera_extent / render_scene）
│  ├─ render_grasp_anim.py      抓取动画（IK 2 连杆 + 夹爪开合 + 底座回转 + 货箱状态机）→ anim/grasp_frames/（96 帧）
│  ├─ assemble_grasp_anim.py    sheet / gif / mp4
│  ├─ render_vehicle_anim.py    运输车 360° 转台 + 六轮滚动 + 灯光呼吸 → anim/vehicle_frames/（96 帧）
│  ├─ assemble_vehicle_anim.py  sheet / gif / mp4
│  ├─ make_unit_sprites.py      独立单位透明底精灵（RGBA）→ sprites/
├─ rigs/
│  ├─ arm_grip_rig/             rig.json + 每零件 slices/normals/emissive/materials + atlas_* + rig_check.png + arm_grip_viewer.html（HTML 查看器）
│  ├─ crate_rig/                rig.json + crate_*（4 张贴图）+ rig_check.png + crate_viewer.html（HTML 查看器）
│  └─ vehicle_unit_rig/         rig.json + body_*/wheel_* + atlas_* + rig_check.png + vehicle_unit_viewer.html（HTML 查看器）
├─ anim/
│  ├─ arm_grasp_anim.{mp4,gif} / arm_grasp_anim_2x.mp4 / arm_grasp_anim_web.mp4（-g 12 -bf 0，供网页逐帧 seek）
│  ├─ arm_grasp_sheet.png       3×3 分镜总览 1556×1802
│  ├─ vehicle_unit_anim.{mp4,gif} / vehicle_unit_anim_2x.mp4 / vehicle_unit_anim_web.mp4
│  ├─ vehicle_unit_sheet.png    3×3 分镜总览 1556×1676
│  └─ grasp_frames/ vehicle_frames/   原始 96 帧 PNG（748×811 / 798×798，不进 zip，可重渲）
└─ sprites/
   ├─ arm_unit_sprite.png       机械臂独立精灵（RGBA 透明底 903×606）
   ├─ crate_unit_sprite.png     货箱独立精灵（204×226）
   └─ vehicle_unit_sprite.png   运输车独立精灵（755×659）
```

## 1. 可抓握机械臂 `arm_grip_rig`

平滑 v2 画风（ply2d sprite-stacking / VoxelVolume rig）程序化雕塑，rig 外框 112×28×36 vx，center (55.5, 13.5, 0)。

| 零件 | 关节 | pivot | axis | limits | 说明 |
|---|---|---|---|---|---|
| base | 底座回转 | (15,14,0) | z | ±180° | 脚座 + 前立板 |
| upper | 大臂 | (18,14,16) | y | −130°…70° | L1 = 30 vx |
| forearm | 小臂 | (48,14,16) | y | −15°…140° | L2 = 34 vx |
| wrist | 腕座 | (82,14,16) | y | ±170° | 圆筒腕铰 + 轭架横梁 + 左右指根竖销 |
| jaw_l / jaw_r | 左/右夹指 | (94,5,16) / (94,23,16) | z | l −22°…34° / r −34°…22° | 内侧橡胶防滑垫，指尖琥珀灯，外侧青灯线，黄黑警示条 |

**抓握几何**：两指内侧指尖间距关于中线 y=14 对称——±0° → 16.0 vx、±6° → 13.1、±10.5° → 10.9、±14° → 9.3 vx。
货箱宽 11 vx → **闭合角 ±10.8°（指距 11 vx，正好夹住）**，张开取 ∓16°（指距 16 vx）。rig check ok；atlas 575×80，6 parts。

## 2. 补给货箱 `crate_rig`

13(x)×11(y)×12(z) vx，单零件 `crate`，pivot=(6,5,0)（item pos = 箱体中心 xy + 箱底 z）。橙色箱体 + 深色箍带 + 合金包角 + 黄黑底边 + 青/琥珀灯。

## 3. 抓取动画 `arm_grasp_anim`

12 fps × 96 帧 = 8.0 s，单帧 748×810，相机 yaw −24° / pitch 34° / S=10。
2 连杆 IK：SH=(18,16)，L1=30，L2=34，腕→夹持点 26.5；拾取半径 R_PICK=43 → 货箱在 A=(58,14,0)；投放点 = 底座回转 β=34° 后同半径处 B≈(50.65,38.05,0)，货箱随底座 yaw 转 34°。

| 时间 (s) | 阶段 | 动作 |
|---|---|---|
| 0.00–0.55 | 待机 | 夹爪张开 ±16°，灯呼吸 |
| 0.55–1.40 | 悬停对准 | IK 把夹持点移到货箱正上方 (58, 24) |
| 1.40–2.00 | 下降 | 夹指落到箱体两侧，夹持点 z=4.5（箱底贴地） |
| 2.00–2.75 | 双指合拢 · 夹紧 | jaw 0→1（±16°→±10.8°），发光增益 +0.45 |
| 2.75–3.55 | 夹持抬升 | 带箱抬到 z=24 |
| 3.55–4.60 | 底座回转 34° | base 绕 z 转，货箱随之摆向 B 点 |
| 4.60–5.20 | 下降就位 | 货箱落地于 B，yaw=34° |
| 5.20–5.60 | 松开 · 卸载 | jaw 1→0 |
| 5.60–7.40 | 抬离并回转复位 | 空载回摆 |
| 7.40–8.00 | 待机 | 灯呼吸（货箱已搬运到 B 点） |

输出：`arm_grasp_anim.mp4`（748×810）/ `_2x.mp4`（1496×1620）/ `arm_grasp_anim.gif`（480×520）/ `arm_grasp_sheet.png`（3×3 关键帧：t=0/2.0/2.5/3.67/4.67/5.33/6.0/7.0/7.92 s）。

## 4. 运输车（独立载具单位）`vehicle_unit_rig`

W=96 × L=42 × H=54 vx（rig 外框），车体 78×33×39（视觉车长 76 vx，对比旧基地版 64×28×36 的车体 50 vx → **约 1.5 倍**）。
7 零件：`body` + `wheel_front_l/r`、`wheel_mid_l/r`、`wheel_rear_l/r`（cyl R=8.5、宽 6，轴 x=70/47/24，pivot=(ax, 7.5 | 32.5, 8.5)，axis y ±180°，胎纹 cos7θ + 4 辐轮毂 + 青色轴心灯）。
细节：加长货柜 5 道顶筋、侧灯带 + 压条、尾门 + 把手 + 尾门指示灯、通风格栅、顶部设备箱、加高驾驶室 + 倾斜前挡风 + 侧窗中柱、车门缝 + 把手、琥珀车顶灯条 4 段、车顶行李架 + 行李 + 天线杆（琥珀尖灯）、前保险杠 + 格栅 + 青色前灯 + 琥珀雾灯、尾灯、三轮眉 + 挡泥板、轴间侧裙、黄黑警示条。
rig check ok（1 条 warn：body 在切片 (27, 38) 处有 1 px 薄边，非 error）；atlas 3042×69，7 parts。

### 转台动画 `vehicle_unit_anim`

12 fps × 96 帧 = 8.0 s，单帧 798×798，S=8，pitch 30°；相机绕车 360°（yaw = −30° + 3.75°·f，车体置于世界原点），6 轮同步按 **45°/帧** 累计滚动（8 s 共 12 圈），灯光呼吸 g = 0.86 + 0.34·sin(2πt/1.0) + 0.10·sin(2πt/0.4)。阴影为地面平面内沿车头方向的长椭圆（42×20 vx）按俯角压扁投影。
输出：`vehicle_unit_anim.mp4`（798×798）/ `_2x.mp4`（1596×1596）/ `.gif`（480×480）/ `vehicle_unit_sheet.png`（3×3：f0/12/24/36/48/60/72/84/95）。

## 5. HTML 展示页（与 vehicle_viewer.html 同款：ply2d 3D 铰接 rig 交互查看器）

每个单位 rig 都随附一个**自包含**的交互查看器（articulate.py `build_rig_viewer` 生成，rig 数据与切片 base64 内嵌，单文件离线可用）：
- 拖拽 3D 轨道旋转 / 滚轮缩放，Turntable 360° 转台，**Animate hinges** 关节动画，右侧逐零件滑块（关节角）与显隐开关
- 底部 Yaw / Pitch / Light / Explode（爆炸视图）/ Slices（切片间距）/ Scale / Shadow / Outline
- Save PNG、Record 360°（录 WebM），Midnight 暗色舞台

| 单位 | 查看器源文件 | 已发布 |
|---|---|---|
| 可抓握机械臂（GRIPPER ARM RIG，6 parts） | `rigs/arm_grip_rig/arm_grip_viewer.html` | app_17mfwd785w2 |
| 装甲运输车（独立载具单位 RIG，7 parts） | `rigs/vehicle_unit_rig/vehicle_unit_viewer.html` | app_17mfvqmk6sn |
| 补给货箱（CRATE RIG，1 part） | `rigs/crate_rig/crate_viewer.html` | app_17mfwfjn71d |
| 产品 130「红色雷暴」聚变电磁突击坦克（TANK P130 RIG，16 parts） | `rigs/tank_p130_rig/tank_p130_viewer.html` | app_17mm66yawk5 |
| 100 式主战坦克（TANK T100 RIG，12 parts） | `rigs/tank_t100_rig/tank_t100_viewer.html` | app_17mm7cgknwu |
| 长矛-X 隐身电磁狙击坦克（TANK LANCE-X RIG，10 parts） | `rigs/tank_lancex_rig/tank_lancex_viewer.html` | app_17mm6cs3gtr |

注：生成后把三份 html 的默认 Scale 滑块值调大（机械臂 6 / 运输车 5 / 货箱 7），重新生成时需再调一次。
`units_showcase_html/` 里的视频展示页（video + 时间轴形式）已按要求移除，不再交付。

## 6. 复现命令

```bash
cd units/stack
python3 build_gripper_arm_rig.py && python3 build_crate_rig.py && python3 build_vehicle_unit_rig.py
python3 render_grasp_anim.py --frames ../anim/grasp_frames && python3 assemble_grasp_anim.py
python3 render_vehicle_anim.py --frames ../anim/vehicle_frames && python3 assemble_vehicle_anim.py
python3 make_unit_sprites.py

```

## 7. 已知限制 / 备忘

- `units/stack/tools/` 必须同时有 `articulate.py` 与 `views_to_slices.py`（articulate 依赖后者）。
- `unit_render.render_scene` 的 item `pos`：世界 = rig 局部坐标 − center + pos；要让 rig 落在自身局部坐标系就传 `tuple(rig["center"])`，要绕 rig 中心转台则传 `(0,0,0)`。
- 货箱放下后必须钉在投放点常量 B（不能跟随后续 beta 复位），否则会出现「放下后货箱跳回原位」。
- 渲染脚本输出别用 `head -N` 截断（SIGPIPE 会中途杀掉渲染进程）。
- 所有建筑 / 基地 / 地形旧产物（v1–v6、建筑 v1、fusion、v3 16 类建筑、pgt_mobile_base 底板）已按用户指令「去掉所有建筑」从项目中移除，本项目只保留 units（机械臂 / 运输车 / 货箱）。
## 8. 建筑：盟军建造场 Construction Yard（分层拆解版）

> 2026-12-22 晚 · 用户指令：「分析红警盟军建筑特点，结合我们游戏 ui 和地形色系特点做一个建造场（也称基地），先做一个有图层拆解的版本，使用 html 展示」

- 脚本：`stack/build_construction_yard_rig.py` → `rigs/construction_yard_rig/`（`rig.json` + 每层 slices/normals/emissive/materials + `atlas_*` + `rig_check.png` + `construction_yard_viewer.html`）
- 查看器改造：`stack/patch_yard_viewer.py`（Explode 改为按层秩竖直拆层 `(rank−2.5)·expK·11`；侧栏中文图层名；初始缩放 640/maxSpan；标题改为「盟军建造场 · 图层拆解」）。重新生成 viewer 后要再跑一次本脚本。
- 体量：136 × 96 × 64 vx，6 层 / 51,383 vox，rig check 通过（4 条 thin_part warn，非 error）。
- 发布：doubao-html app_17mfx1mrkmw。

### 红警 2 盟军建筑特点（取自 11 张设定卡）
1. **造型母题**：大跨度圆拱 / 半筒机库（棱肋屋面）+ 混凝土厚墙裙；圆形塔/圆筒堡垒（穹顶玻璃）；格构式桁架吊臂/雷达/吊机；蓝色竖向鳍板与宽横带；圆角或八边形基座。
2. **配色**：盟军蓝（#2f8fd8 系）作为阵营带；主体是风化混凝土灰 + 钢灰 + 合金白；橙色/黄色只用于吊臂、抓斗等机械件与黄黑警示条；青蓝玻璃穹顶、青色灯带、琥珀航路灯。
3. **细节语言**：铆钉/螺栓圈、板缝、卷帘门横棱、警示条纹坡道/导轨、油桶群、木箱、灯杆、天线、通风百叶、台阶。
4. **建造场专属**：侧面旋转吊机（转台 + 橙黄格构臂 + 抓斗 + 配重）+ 拱形车间（大卷帘门 + 门楣翼徽）+ 前方导轨 + 蓝色鳍板 + 屋顶风扇/天线。

### 结合我们游戏的 UI 与色系
- 统一 38 色板：石墨 `#1c2126…#48515b`、钢灰 `#5f6870…#a6aeb5`、合金白 `#aab2b8…#dfe3e6`；能量统一青色 `#4fd8e8`；琥珀 `#e8a33a` 只做警示/热源；阵营蓝 `#2f8fd8 / #4aa8ec / #20639e`；紫色不用。
- 与既有单位（机械臂 / 运输车）同一套钢灰 + 青色灯 + 琥珀警示的语言；深色工业 UI（#0b0f14 / #5be0ea / #ffb020）对应 viewer 的 Midnight 舞台。

### 六层拆分
| 层 | 名称 | 内容 | 外框 |
|---|---|---|---|
| L1_base | 基座地台 | 圆角混凝土板 + 裙边 + 面板缝 + 青色引导线 + 黄黑警示转角 + 前场警示导轨 + 琥珀小灯 | 131×90×5 |
| L2_body | 机库墙体 | 混凝土勒脚 + 蓝色壁柱/铆钉 + 青色灯带 + 后墙百叶 + 合金卷帘门（蓝门柱黄黑柱脚）+ 门楣蓝底翼徽 + 青色门楣灯条 + 后部三片蓝色竖鳍 | 74×67×42 |
| L3_roof | 圆拱屋面 | 半椭圆拱壳 + 每 8 格棱肋 + 蓝色拱前缘 + 脊线青灯 + 2 个屋脊通风箱 + 左坡检修走道 | 65×59×19 |
| L4_tower | 回旋吊机塔 | 蓝底座筒（竖肋/螺栓）+ 回转盘（青环灯）+ 玻璃窗带驾驶舱 + 合金顶盖 + 配重块（后缘警示条 + 琥珀灯）+ 铰座 | 33×27×30 |
| L5_boom | 格构吊臂 | 4 弦杆 + 竖杆/斜腹杆桁架（琥珀）+ 臂根护套 + 臂尖滑轮头 + 缆绳 + 三爪抓斗 | 71×11×51 |
| L6_details | 细节层 | 油桶 ×6、货箱 ×3、前场灯杆 ×2、屋顶天线 ×2（琥珀航灯）、门侧警示柱 ×2、工具车箱 | 116×82×56 |

查看器里：右侧「图层 · Layers」复选可逐层显隐；底部 Explode 拉满 = 六层沿 z 竖直等距拆开（上下各 2.5×11 vx）。

---

## 9. 3D 激光打印工厂（3D Laser Printing Factory）· 分层 rig

- 生成脚本：`stack/build_printer_factory_rig.py` → `rigs/printer_factory_rig/`（6 层：L1_base / L2_frame / L3_glass / L4_gantry / L5_bridge / L6_details；`rig.json` + 各层 slices/normals/emissive/materials + atlas_* + `rig_check.png`）。
- 画布：96 × 96 × 72 vx，方形基座 92×92 → 对应游戏里 printer_factory 的 2×2 格；6 层共 49,891 vox，rig check 通过（1 条 thin_part warn：L5 缆链，非 error）。
- 查看器改造：`stack/patch_layer_viewer.py <html> printer`（通用脚本，支持 `yard` / `printer` 预设：按层秩竖直拆层 `(rank−2.5)·expK·11`、侧栏中文图层名、初始缩放 printer=480/maxSpan→5×、标题「3D激光打印工厂 · 图层拆解」）。重新生成 viewer 后要再跑一次本脚本。
- 发布：doubao-html app_17mfynuuwfj（见交付回执）。

### 造型来源（对齐 game v3 printer_factory 设定）
开放式方形龙门架工厂：四角格构立柱 + 顶部桁架梁框 + 框内平贴青色激光扫描网格（振镜扫描平面）+ 中置阵营蓝横梁 / 滑座 / 悬吊打印头（喷嘴关闭、仅指示灯）+ 后侧两面玻璃幕墙 + 材料卷轴 ×5 + 待命机械臂 ×3；内部中空留待成型件（不放车辆 / 线框 / 打印光束）。

### 六层拆分
| 层 | 名称 | 内容 | 外框 |
|---|---|---|---|
| L1_base | 基座地台 | 圆角混凝土板 + 地板拼缝 + 蓝裙边 + 青色引导方框/打印床虚线圈/十字基准线 + 琥珀警示短条 + 四角小灯 + 四角柱脚墩（螺栓顶面） | 92×92×10 |
| L2_frame | 四角格构立柱 | 每柱 4 根弦杆 + 上下柱箍 + 每 8 格一段蓝/深蓝交叉斜撑 + 柱顶承托块 | 76×76×43 |
| L3_glass | 后侧玻璃幕墙 | y=8..9 与 x=8..9 两面玻璃（斜向高光条）+ 每 11 格竖框 + 上下压条 + 青色虚线条 | 70×70×44 |
| L4_gantry | 顶部桁架梁框 + 激光网格 | 4 根箱梁（顶面亮带）+ 四角节点块 + 外侧蓝/深蓝锯齿腹杆 + 内沿青灯条 + 框内 2 格宽青色扫描网格（每 7 格，主线每 21 格发光）+ 四角振镜扫描头 | 82×82×13 |
| L5_bridge | 中置横梁 + 滑座 + 打印头 | 阵营蓝横梁（顶亮/底暗/侧亮边）+ 两端行走小车（琥珀灯）+ 深色滑座（青灯条）+ 升降滑枕 + 机头（青色视窗带/散热鳍片/指示灯 3 青 1 琥珀/蓝色铭牌）+ 收拢喷嘴 + 侧向辅助喷嘴 + 拖链线缆 | 74×14×38 |
| L6_details | 卷轴 / 机械臂 / 控制台 | 材料卷轴 ×5（法兰盘 + 绕线纹 + 轴孔；蓝/钢灰/琥珀丝材）+ 待命机械臂 ×3（底座/肩肘球铰/两段臂/双指夹爪 + 琥珀腕灯）+ 前场控制台（青屏）+ 警示短柱 ×2 + 地板线槽 | 74×60×17 |

查看器里：右侧「图层 · Layers」复选可逐层显隐；底部 Explode 拉满 = 六层沿 z 竖直等距拆开。截图：`shots/printer_factory_view.png`（默认）、`shots/printer_factory_view_explode.png`（Explode 100%）、`shots/printer_factory_view_zoom.png`（2.2× 裁剪）。

---

## 10. 3D 打印工厂 · 逐层打印动画（Printer Print Animation）

- 渲染器：`stack/render_printer_anim.py`（121 帧 @12fps ≈ 10.1 s，帧目录 `anim/printer_frames/f_000..f_120.png` 1120×994 RGBA + `frames_meta.json`）。命令：`cd stack && python3 render_printer_anim.py --frames ../anim/printer_frames`（~3.2 s/帧，总 ~6.5 min）。
- 装配器：`stack/assemble_printer_anim.py`（`sheet / gif / mp4 / web` 四件套，PIL + ffmpeg）。
- 输出：
  - `anim/printer_anim.gif`（480×426，121 帧，暗底舞台 + 烘焙 HUD）
  - `anim/printer_anim.mp4`（1120×994，h264 crf18 yuv420p，12 fps）
  - `anim/printer_print_sheet.png`（10 关键帧联系表 2320×1675，含阶段说明）
  - `anim/printer_anim_viewer.html`（单文件交互页，~10 MB：896×795 RGBA webp 帧内嵌 + 舞台/CSS HUD + 播放/暂停/拖动/倍速 0.5–2×/7 个阶段跳转/循环；hash `#f=70&paused` 定格到指定帧）
- 发布：doubao-html app_17mgbk3087m。

### 动画时间线
| 阶段 | 帧 | 说明 |
|---|---|---|
| 待机 idle | 0–7 | 横梁/喷头停在原位，蓝图扫描网格休眠 |
| 校准 calib | 8–15 | 喷头下降到首层 z=6，L4 网格十字高亮点亮 |
| 逐层打印 print | 16–96（53 帧） | 喷头按蛇形顺序在 14 层 z=6..19 上逐颗吐出 2,199 个外壳体素（每层帧数 `max(3, ceil(cells/52))`），新体素炽热发光 + 火花，喷头辉光脉动 |
| 层间抬层 hop | 每层后 2 帧（共 26） | 横梁上抬 1 层、滑座/打印头/拖链随行，网格高亮十字跟上 |
| 固化扫描 finish | 97–110 | 打印头抬头回位，青色固化带 `scan_z` 自 z=5.5 升到 21.1 扫过全件，最后 44 个热体素冷却为成品色 |
| 完成 done | 111–120 | 冷却完成（cool=999），坦克定格 |

### 打印物：小坦克（2,199 外壳体素）
- `shell_order()` 取 6 邻暴露外壳体素 2,199 个，逐层蛇形排序；层体素数 `[350,422,114,114,186,116,94,105,230,146,74,78,147,23]`。
- 帧元数据 `frames_meta.json` 每帧记录：`by / sx / dz`（横梁 / 滑座 / 机头位移）、`n_solid`、`scan_z`、`phase / layer / beam / cool / grid`。

### 实现要点（复用 L1/L2/L3/L4/L6，动态重建 L5）
- 静态层由 `unit_render.load_rig(rig.json)` 读入，剔除 L5；L5 逐帧重建：`make_beam_vol`（蓝横梁 + 两端小车，沿 y 平移 `by`，pos z=−1 避与 z=51 网格共面闪烁）、`make_slider_vol`（滑座，沿 x 平移 `sx`）、`make_head_vol`（机头 + 喷嘴，平移 `(sx, by, dz)`）、`make_ram_vol(dz)`、`make_chain_vol(x_left)`。
- 内存体素卷转 `loaded` 时必须 `loaded["center"] = RIG_CENTER = [47.5, 47.5, 0]`（`_compose_rig_transforms` 里 `base = off − center`），否则动态件整体偏移 (+47.5, +47.5) 画到台外；`vol_to_loaded` 裁紧包围盒 + `compute_normals(flat_normal=…)`；`glow_overlay` 的 mapper 坐标同样减 RIG_CENTER。
- L4 扫描网格（z=51）静态态调暗为蓝图格，逐帧用 `make_grid_hl(hx, hy)` 在打印头正上方点亮十字线（|x−hx|≤3 或 |y−hy|≤3，色 (104,214,232)）+ 半径 10 附近格，pos z=+0.45 叠在网格上方。
- 相机：`YAW=16.0, PITCH=28.0`（前排立柱 (80,80) 不再挡坦克/喷头）；坦克整体 np.roll 平移 (−3,−2) 让出炮口。
- 合成 HUD：`assemble_printer_anim.py` 里构建暗色舞台（渐变 + 蓝图网格 + 暗角）+ 上下 scrim + 标题 / 阶段徽章 / 层号 / 体素计数 / 进度条（带各层刻度）；交互页 HUD 由 DOM 叠层绘制。

### 截图
`shots/printer_print_sheet.png`（联系表）、`shots/printer_anim_frame070.png`（f070 打印中 z=14）、`shots/printer_anim_frame118.png`（f118 完成）、`shots/printer_anim_viewer_f070.png`、`shots/printer_anim_viewer_f110.png`（交互页整页）。

### 10.2 多打印内容（v2）：按精灵切片逐层打印

打印工厂不再固定打印小坦克：**打印内容 = 目标 rig 精灵的体素切片卷**，三个目标由同一渲染器驱动。

- `stack/print_jobs.py`
  - `compose_rig_volume(rig_dir)`：`_compose_rig_transforms` 把 rig 各部件体素卷按 rest 姿态合成一个体素卷（base 已减 center；identity R 直接平移）。
  - `resample_volume(v, k)`：k>0 放大 ×k；k=−N 缩小 1/N（块内 any 占据 → 取块内首个占据体素颜色）。
  - `place_on_bed(v, cx=46.5, cy=45.5, z0=6)` → 96×96×32 打印床卷；`slice_cells(vol)` 逐层蛇形只取外壳（6 邻暴露）。
  - `TARGETS`：`tank` 小坦克（程序化体素，2,199 外壳 / 14 层 z=6..19 / 121 帧）；`vehicle` 运输车（vehicle_unit_rig，k=−2 → 40×18×24，2,956 外壳 / 23 层 z=6..28 / 162 帧）；`crate` 补给货箱（crate_rig，k=1，718 外壳 / 12 层 z=6..17 / 98 帧）。
  - `export_slice_sheet` → `anim/print_jobs/{tank,vehicle,crate}_slices.png`（每层一行切片联系表；vehicle 可辨：六轮 → 车身 → 顶肋条 → 炮塔/驾驶室）。
- `stack/render_printer_anim.py`：`AnimRenderer(target)`，CLI `--target tank|vehicle|crate`；`--meta-only` 只写 `frames_meta.json`；`--only a..b` 分段并行渲染。每层帧数 `max(3, ceil(层体素数/52))`，层数/层高随目标变化。
- `stack/assemble_printer_anim_v2.py`：多目标四件套
  - `anim/printer_anim_{tank,vehicle,crate}.gif`（480×426）、`anim/printer_anim_{t}.mp4`（1120×994 h264）、`anim/printer_print_sheet_{t}.png`（10 关键帧）
  - `anim/printer_anim_viewer.html`（三目标切换单页，~19 MB：768×681 q52 帧内嵌 + DOM HUD + 每层体素数柱状条 / 高亮当前层 / 三目标按钮 / 阶段跳转 / 倍速 / `T` 切目标；hash `#t=vehicle&f=118&paused`）
  - 单目标页 `anim/printer_anim_viewer_{t}.html`（~5–8 MB，lark 单文件 10MB 上限内，用于在线发布；在线 app：vehicle=`app_17mgbk3087m`，crate=`app_17mhqdm6dpc`，tank=`app_17mhm1tckef`）。
- 帧目录：`anim/printer_frames/`（tank v1）、`anim/printer_frames_vehicle/`、`anim/printer_frames_crate/`，各含 `frames_meta.json`（`target / zh / n / fps / layers / per_layer / cell_total / frames[{i,phase,layer,n_solid,by,sx,dz,beam,scan_z,grid,cool}]`）。
- 截图：`shots/printer_v2_vehicle_print.png`、`shots/printer_v2_vehicle_done.png`、`shots/printer_v2_crate_print.png`、`shots/printer_v2_tank_done.png`、`shots/printer_print_sheet_{t}.png`。

---

## 11. 载具装配厂（Vehicle Assembly Plant · 车厂）· 分层 rig

`rigs/vehicle_factory_rig/` · 96×96×80 vx · 6 层 · 80,763 外壳体素 · 画风沿用打印工厂（石墨钢灰 / 蓝腰线 / 琥珀灯 / 青灯带 / 高窗玻璃带）
查看器：`rigs/vehicle_factory_rig/vehicle_factory_viewer.html`（`stack/patch_layer_viewer.py … vf` 打了 6 层中文名 + 等距 Explode 拆层）→ 在线 app `app_17mj9hzwmcy`（https://4msum3n2hhgn2.doubao.link/app/app_17mj9hzwmcy）。

| 层 | 包围盒 (w×l×h @ offset) | 内容 |
|---|---|---|
| L1_base | 93×93×10 @ (2,2,0) | 混凝土地台（拼缝 + 蓝裙边）、青色引导框、两条行车引导虚线（x=35/36、59/60）、装配台虚线圈、前沿琥珀短条、四角柱脚墩 |
| L2_walls | 87×87×56 @ (5,5,4) | 三面墙 + 正面两段墙（厚 4，门洞 x=22..74, z=5..46）；按高度带涂装：混凝土基座 z4..8 → 竖向压筋钢板 → 蓝腰线 z30..32 → 高窗玻璃带 z40..46（窗宽 9 / 间距 14）→ 檐口青灯带 z47；四角角楼到 z58（蓝带 / 琥珀灯）；正面门楣横梁 z46..53（蓝条 / 琥珀灯 / 青状态灯）；门导轨 ×2 + 卷轴箱 |
| L3_roof | 82×82×24 @ (7,7,53) | 屋面板 z53 + 女儿墙 z54..58（蓝檐带 z55..57）、中央天窗（玻璃 + 框条）、通风筒 ×2（带扇叶）、空调箱 ×2、角楼航标灯、天线桅（z58..76） |
| L4_door | 52×9×49 @ (22,80,3) | 正面卷帘门：10 片钢帘板（每片 4 行 z5..44）+ 朝外凸棱 + 底片黄黑斜纹 + 胶条 + 门面中央蓝徽 + 卷轴箱 |
| L5_crane | 70×70×27 @ (13,13,23) | 室内天车：行车轨 ×2（x13..16 / 79..82）+ 工字主梁（蓝腹板 / 银翼缘，y55..62）+ 两端走行台车 + 小车（青灯 / 琥珀灯 / 卷筒）+ 吊索 ×2 + 滑轮块 + 吊钩（z23..33） |
| L6_details | 66×66×24 @ (15,16,4) | 装配台（x35..61, y25..67 滚筒面 + 蓝边）、焊装机械臂 ×2（底座 x=30 / 66, y=46，肩 z14）、轮胎架、工具柜、前场控制台（青屏）、警示柱 ×2、地面线槽 |

构建：`stack/build_vehicle_factory_rig.py`（内部按 `PARTS` 逐层建 `VoxelVolume` → 写 slices/normals/emissive/materials.png → `pack_rig_atlas` → `build_rig_viewer`），改色/改造型只需改该脚本后重跑。
截图：`shots/vehicle_factory_view.png`（默认视角）、`shots/vehicle_factory_explode.png`（Explode 100%）。

## 12. 车厂下线动画（Vehicle Roll-out Animation）

脚本：`stack/render_vf_anim.py`（渲染 124 帧 → `anim/vf_frames/`）+ `stack/assemble_vf_anim.py`（sheet / gif / mp4 / 单文件交互页）。

**动态件逐帧重建**（静态层 = rig 的 L1/L2/L3 + 去掉装配台与焊臂后的 L6，另加 `make_apron()` 门外引道 y92..130）：

| 动态件 | 做法 |
|---|---|
| 卷帘门 L4 | `_door_base()` 重建 10 片钢帘，`make_door_vol(shift)` 把行沿 z 上移 shift（裁在 z≤44），shift 0→42 即逐片上卷收进卷轴箱 |
| 天车 L5 | `VF.build_l5()` 体素卷沿 y 平移 `dy`（缓存），升起阶段 0→+16 让位到门前 |
| 升降装配台 | `pad_at(zt)`：台面行 zt-1..zt（滚筒条纹 / 蓝边），zt>7 时露出内缩两级伸缩升降柱（G2/G3）；zt 6→12 升起、回落 |
| 焊装机械臂 | `arm_pose(side,a1,a2)` 两段正解（上臂 10 + 小臂 9 + 焊枪 3.6，t3=a1+a2+22°）；`arm_vol` 按 3° 量化缓存重建（底座柱 / 肩肘关节球 / 大小臂管 / 焊枪 / 2×2×2 琥珀喷嘴 / 腕灯） |
| 运输车 | `print_jobs.compose_rig_volume(vehicle_unit_rig)` → `resample_volume(v,-2)`（16×38×23）→ 转置 90° 车长沿 y（rgb 要 transpose(0,2,1,3)）；x 居中 48、y0=26，随台面升降 `pos=(0, dy, zveh)` |
| 辉光叠加 | `glow_overlay`：焊装时近侧焊枪尖端暖白核 + 橙色光晕 + 11 颗随机火花；驶出时车头两盏青色前灯 |

**时间线（12 fps，124 帧 ≈ 10.3 s）**

| 阶段 | 帧 | 内容 |
|---|---|---|
| idle 待机 | 0–9 | 卷帘门闭合、装配台 z6、车藏于台面下（不绘制） |
| open 卷帘门开启 | 10–23 | 帘板 shift 0→42（ease），厂内装配线露出 |
| lift 装配台升起 | 24–39 | 台面 z6→12 + 车随台面（车底 zt+1），天车 y 0→+16 |
| weld 焊装 | 40–69 | 焊臂由直立待机位（a1=-15°,a2=-10°）伸到车体近侧翼子板（a1=-15±2.5°, a2=106±9°），尖端 ≈ (39.6, 22) 上下来回，电弧辉光 + 火花，emissive 脉动 |
| retract 收臂 | 70–77 | 焊臂回到直立待机（枪口朝天） |
| rollout 驶出厂门 | 78–107 | 车 dy 0→54（ease）沿引导虚线驶出到引道，台面 8 帧内 12→6 回落；离台后车底降到地面 z=5；车头灯亮 |
| done 下线完成 | 108–123 | 车停在引道末端 y=80..118，定格 |

**相机与画幅**：`YAW=16°, PITCH=23°`（pitch 28 时门楣会遮住室内 z>25 的焊臂，降到 23 后可见到 z≈31）；`fit = camera_extent([全 rig, 引道, 车在终点]) + 2`，`S = 1080/(宽+4)` → 1120×1199。

**产物**
- `anim/vf_anim_sheet.png`（10 关键帧联系表，含烘焙 HUD）
- `anim/vf_anim.gif`（480×514，烘焙 HUD）、`anim/vf_anim.mp4`（1120×1198 h264 @12fps）
- `anim/vf_anim_viewer.html`（~6 MB 单文件：760×814 q60 webp 帧内嵌 + DOM HUD + 播放/拖动/倍速/循环 + 7 阶段跳转 + 进度条阶段刻度；hash `#f=54&paused`）→ 在线 app `app_17mjftmqsja`（https://4msum3n2hhgn2.doubao.link/app/app_17mjftmqsja）
- `anim/vf_frames/`（124 帧 RGBA + `frames_meta.json`，gitignore / 打包时只留 meta）
- 截图：`shots/vf_anim_sheet.png`、`shots/vf_anim_viewer_weld.png`、`shots/vf_anim_viewer_done.png`

**复现**：
```bash
cd concept_ai_v3/units/stack
python3 build_vehicle_factory_rig.py                 # rig + atlas + viewer
python3 patch_layer_viewer.py ../rigs/vehicle_factory_rig/vehicle_factory_viewer.html vf
python3 render_vf_anim.py --test /tmp/vf_test         # 6 张抽帧
python3 render_vf_anim.py --frames ../anim/vf_frames  # 124 帧 ~14 分钟
python3 assemble_vf_anim.py                           # sheet / gif / mp4 / web
```

## 13. 折叠集装箱 rig ×2：`yard_container_rig` / `printer_container_rig`

给「盟军建造场」「3D 打印厂」各做一个**展开前**的折叠集装箱形态：一个**小于运输车**（`vehicle_unit_rig` 视觉 78×33×54 vx）的自带铰链方箱，收起时是标准 20ft 折叠集装箱房的样子，把所有 Hinge 滑块拉到位就平铺成一块十字底板（展开动画见 §14）。

**规模**：画布 48×72×48 vx，箱体外形 **x 10..37（28 宽 + 两侧瓦楞凸棱）· y 10..61（52 长）· z 0..28（滑橇 2 + 底板 3 + 四壁 20 + 顶盖 3）→ 实测包围盒 30×54×33 vx**（含滑橇/角锁/锁杆/把手），明显小于运输车 78×33×54。合计 17,522 体素 / 11 个部件。

**部件与铰链（rig.json 里都是真铰接件）**

| 部件 | 说明 | pivot (中心) | 轴 | parent | limits |
|---|---|---|---|---|---|
| `base` | 底架：滑橇 ×2、底板（C1 拼缝 + 青色引导圈）、四底角件 + 琥珀角灯、四边铰链座 | — | — | — | 静态 |
| `lock0..3` | 四角扭转锁（位置 (6,10)/(38,10)/(6,58)/(38,58)，贴在角柱外侧），琥珀锁灯 | (lx+1.5, ly+1.5, 7) | z | — | 0..75° |
| `wall_l` / `wall_r` | 长边两壁：瓦楞凸棱 + 上下梁 + 角柱（角柱竖向缝/青色灯）+ 黄黑警示底带 + 编号块/铭牌 | (10, 35.5, 5) / (37, 35.5, 5) | y | — | −90..0 / 0..90° |
| `lid_l` / `lid_r` | 顶盖双扇（x 10..23 / 24..37，z 25..27，凸棱 + 角件 + 铰链筒） | (9.5, 35.5, 26.5) / (37.5, 35.5, 26.5) | y | `wall_l` / `wall_r` | 0..100° / −100..0° |
| `wall_f` | 前端壁：4 根镀铬锁杆（y 8..9 外凸）+ 固定座 + 琥珀把手 + 门缝 + 警示带 + 门楣标牌 | (23.5, 10, 5) | x | — | 0..90° |
| `wall_b` | 后端壁：百叶 ×2 + 警示带 + 青色灯条 | (23.5, 61, 5) | x | — | −90..0° |

**旋转方向（`_rot_axis` 约定：R_y(+θ) 把 +x 压向 −z；R_x(+θ) 把 +z 压向 −y）**：`wall_l` 转 **−90°** 向 −x 倒、`wall_r` **+90°** 向 +x 倒；`wall_f` **+90°** 向 −y 倒、`wall_b` **−90°** 向 +y 倒；`lid_l/lid_r` 在 parent 基础上再折 ±100°。全部转到位后：`wall`+`lid` 平铺在 z≈5..8 的十字底板上，跨 x −25.5..25.5、y −25.5..25.5（相对箱心）。

**涂装（KINDS）**
- `yard`：盟军蓝 BL 箱体 / BL_L 瓦楞凸棱 / BL_D 槽；两顶盖拼出**白蓝双翼 + 8×8 盾徽**（4 层白羽条逐层缩短，靠轴处青色羽尖；盾徽白边 + 蓝底 + 中间青色星条，右盖自动镜像）；长边壁：白虚线上横带 + 白框蓝底编号块；角柱琥珀灯 + 青灯。
- `printer`：石墨 S1 箱体 / S2 凸棱 / G3 槽 + 钢灰底架；顶盖为**青色激光格**（竖向线连过凸棱、横向线在平板行）+ BL 蓝框线 + **琥珀打印床圈** + 四角琥珀标；长边壁青色虚线光带（emissive）+ 蓝白铭牌；端壁锁杆镀铬。

> 踩坑：`build_container_rig.py` 里箱心 `CCX, CCY = 23.5, 35.5` 原本叫 `CX, CY`，和下方色板 `CY = (79,216,232)` 撞名，导致 pivot 变成颜色元组、`export_part` 报 `float() argument … not 'tuple'`；已改名 `CCX/CCY`。

**产物**
- `rigs/yard_container_rig/`、`rigs/printer_container_rig/`：`rig.json` + 11×(`*_slices/normals/emissive/materials.png`) + `atlas_*.png` + `rig_check.png` + `*_container_viewer.html`（articulate 3D 铰接 rig viewer，已用 `patch_layer_viewer.py` 注入 `yard_container` / `printer_container` 预设：4 级拆层 base / lock / wall / lid，中文图层名，scale 600）
- 校验：`articulate.py --check` 无 error，只剩 2 条无害 warn（`wall_f` 锁杆 1px 细杆；`lid` pivot 距 parent 2.6 vx）
- 截图：`shots/yard_container_view.png`、`shots/printer_container_view.png`、`shots/container_states_check.png`（闭合 / 解锁 / 全开 / 半开四态联系表）
- 在线：yard `app_17mkpc15c3t`（https://4msum3n2hhgn2.doubao.link/app/app_17mkpc15c3t）、printer `app_17mkpvtyt7e`（https://4msum3n2hhgn2.doubao.link/app/app_17mkpvtyt7e）

**复现**：
```bash
cd concept_ai_v3/units/stack
python3 build_container_rig.py                 # 生成两个 rig（可传参数 yard / printer）
cd ..
python3 stack/tools/articulate.py rigs/yard_container_rig/rig.json --check --atlas --preview rigs/yard_container_rig/rig_check.png --html rigs/yard_container_rig/yard_container_viewer.html --title "盟军建造场 · 折叠集装箱（展开前）· ALLIED FOLD-OUT CONTAINER"
python3 stack/patch_layer_viewer.py rigs/yard_container_rig/yard_container_viewer.html yard_container
```

## 14. 折叠集装箱展开动画（Container → Building Unfold Animation）

`stack/render_unfold_anim.py`（渲染）+ `stack/assemble_unfold_anim.py`（装配，双目标 `yard` / `printer`）。集装箱用 `yard_container_rig` / `printer_container_rig` 多部件 loaded 摆铰链角；建筑用 `merge_rig_volume()` 把 `construction_yard_rig` / `printer_factory_rig` 合成 canvas 体素卷，再逐帧按掩码裁剪 + `compute_normals` 重建为单部件 loaded（`center=(0,0,0)`，`pos=(0,0,0)`，直接落在 canvas 坐标）；集装箱 `pos=(建筑中心)`、`yaw_deg=180`（锁杆端面朝镜头）。

**时间线（12 fps，122 帧 ≈ 10.2 s）**

| 阶段 | 帧 | 内容 |
|---|---|---|
| idle 集装箱静置 | 0–11 | 闭合集装箱，远景特写（近景 fit 只框住箱体） |
| unlock 四角扭转锁解锁 | 12–21 | lock0..3 绕 z 轴 0→75°（依次错开 0.07t），琥珀锁灯 emissive 增强 |
| lid 顶盖双扇下折 | 22–37 | lid_l +100° / lid_r −100°（ease），长边壁尚直立，像两扇舱门翻下 |
| wall 四壁外翻 | 38–53 | wall_l −90 / wall_r +90 / wall_f +90 / wall_b −90（顶盖随 parent 一起放平成十字底板）；镜头同步 `zoom 0→1` 平滑拉远到全画幅 |
| morph 溶解 · 基座铺开 | 54–73 | 集装箱按体素 hash 噪声全息溶解（`keep = noise > dis*1.12−0.02`）；同时建筑 L1 基座（yard z<5 / printer z<9）按 `d=max(|x−cx|,|y−cy|)/reach ≤ base_p` 自中心径向铺开，外沿 2.8% 体素置热色 + emissive |
| rise 逐层生长 | 74–103 | 主体按 `lvl=(z−zsplit)/(zmax−zsplit) ≤ q` 自下而上出现（线性 q，±0.02 噪声抖动）；前沿 3.4% 体素置热色发光 |
| done 建成 | 104–121 | 完整建筑，灯光呼吸（emi 1.22 + 0.26·sin） |

- 热色：yard 琥珀橙 `(255,172,66)`（像熔融金属浇筑），printer 青蓝 `(64,198,248)`（激光烧结）；morph/rise 期间 `emi_gain=1.10+0.12·pulse`，避免整片烧成白色。
- 镜头：`YAW=26°, PITCH=30°`；固定输出 **1124×914**（canvas 比 AW×AH 各大 4px 防 ceil 溢出）；`cfit` = 闭合集装箱 `camera_extent`（±1.5），`ffit` = 展开集装箱 ∪ 完整建筑（±2），按 `zoom` 线性插值 → `S = min((AW−36)/w, (AH−36)/h)`，`render_scene(fit=…)` 后居中贴进 canvas。
- 性能：`_bcache`（按 (base_p, rise_q)）与 `_ccache`（按 dis）缓存 loaded，done 阶段只算 1 次；两台目标并行渲染约 3.5 分钟 / 3 分钟。

**产物**
- `anim/unfold_yard_anim_{sheet.png(2096×786), gif(480×390), mp4(1124×914 h264), viewer.html(3.7MB)}`、`anim/unfold_printer_anim_{sheet, gif, mp4, viewer}`（同规格）
- `anim/unfold_yard_frames/`、`anim/unfold_printer_frames/`（各 122 帧 RGBA + `frames_meta.json`，gitignore）
- 在线交互页：yard `app_17mkqrb55ea`（https://4msum3n2hhgn2.doubao.link/app/app_17mkqrb55ea）、printer `app_17mknrmpvh5`（https://4msum3n2hhgn2.doubao.link/app/app_17mknrmpvh5）（DOM HUD：阶段色点 + 进度条阶段刻度 + 播放/拖动/0.5×/1×/2×/循环 + 7 阶段跳转 + hash `#f=75&paused`）
- 截图：`shots/unfold_yard_sheet.png`、`shots/unfold_printer_sheet.png`、`shots/unfold_yard_viewer.png`、`shots/unfold_printer_viewer.png`

**复现**：
```bash
cd concept_ai_v3/units/stack
python3 render_unfold_anim.py --target yard --test /tmp/unfold_test       # 7 张抽帧
python3 render_unfold_anim.py --target yard --frames ../anim/unfold_yard_frames
python3 render_unfold_anim.py --target printer --frames ../anim/unfold_printer_frames
python3 assemble_unfold_anim.py yard      # sheet/gif/mp4/web
python3 assemble_unfold_anim.py printer
```

## 15. 游戏内整合 v3.2：3 建筑 + 2 折叠集装箱 + 纯部件运动展开动画（`tactical_grid_v3.html`）

- **玩法**：只有 `construction_yard`(4×4) / `printer_factory`(2×2) / `vehicle_factory`(2×2) 三家 + `yard_container` / `printer_container` 两只折叠集装箱。放置集装箱 → 自动播放 40 帧 @14fps 展开动画 → 播完就地升级为对应建筑（`unfoldTo`）。预置 = 两只集装箱 + 装配厂；BUILD 面板 5 项；顶部 `▶ 重播展开 / + 放置集装箱 / STATE·INTACT`。
- **展开动画（V3 设定，纯部件运动，无溶解 / 淡入 / 噪声蚀刻 / 缩放充气）**——`stack/fold_unfold.py`：
  - `spread(t0,t1)`：L1 折叠底座、L6 细部 = 同一片材在平面上铺展到最终尺寸（`ease_out`）。
  - `ground_rise(ts0,ts1,tr0,tr1)`：L2 车库体 / L4 塔架 / 打印厂 L2 立柱 / L3 玻璃 = 折叠片沉入地下，整面墙按 z≥0 裁切从地底升起。
  - `hinge(t0,tA,t1,axis,ang,anchor)`：L3 拱顶 / L5 吊臂 / 打印厂 L4 龙门 / L5 横梁 = A 段从折叠包滑出并转到折起姿态（θ=ang），B 段绕固定铰链点 H 翻转到位（尺寸在前半段先伸到位）。`_pose_item()` 用「逆旋转取样 + 2×2×2 超采样」把旋转体积光栅化回轴对齐体素网格，z<0 被地面裁掉。
  - 时刻表（40 帧）：yard 底座 1–12 / 车库 3–20 / 塔 4–22 / 拱顶 14–19–30 / 吊臂 20–24–33 / 细部 23–35；printer 底座 1–12 / 立柱 3–21 / 玻璃 5–24 / 龙门 13–18–30 / 横梁 19–23–34 / 细部 23–35。36–39 帧 == 静态建筑精灵（逐像素 diff=0），首帧 == 集装箱精灵（diff=0）。
  - 倒放即建造动画（部件绕铰链折起 / 沉入 → 收缩成 30×54×33 折叠体）。
- **游戏内调试 API**：`window.__UNITS.hold(sec|null)` 冻结展开时钟（截图定帧用；`buildings()` 带 `unfoldT`）；`replay() / placePair() / unfoldAll() / clearUnfold() / containers() / buildings()`。
- **构建/验证**：`python3 tools/build_units_game.py --base /tmp/v3ref/tactical_grid_v3_yard.html`（或默认 `git show 5793d10:tactical_grid_v3_yard.html`）→ `tactical_grid_v3.html`（5.9 MB）；`python3 tools/shot_units_game.py` 跑 Playwright 自检 + 13 张 `shots/units_game_*.png`。
- 在线页（lark）：https://4msum3n2hhgn2.doubao.link/app/app_17mkpkqm3fx

### 15.1 v3.3 修订（2026-12-24）
- **丢弃载具装配厂**：`build_units_game.py` 构建时从 `building_meta` 过滤 `vehicle_factory`（4 类 24 精灵图集不变，仅多余像素不用）；BUILD 面板 4 项（建造场 / 打印工厂 / 建造场箱 / 打印厂箱）；预置 = 折叠集装箱 ×2（居中：`['yard_container',2,1], ['printer_container',7,1]`），落地自动展开成 建造场 4×4 + 打印工厂 2×2。
- **右栏只留 小地图 + 建筑栏**：MAP DATA / TARGET 整块包进 `<div id="rb-hidden" style="display:none">`（JS 读数元素仍在，不报错），小地图放大到整栏宽。
- **修复「建造场缺了一角」**：4×4 建造场底座（512×297，anchor y=168）底部内容在锚点下方 124px，超过 `BLD_BIAS=0.72` 的深度补偿范围 → 被前排地形格 billboard 盖住底角。改为按精灵底部余量补偏置 `biasDeep = max(0, (H − ay) − 48) * BLD_S_PX * 1.34`（静态层 `placeBldMatrix` 与展开动画层 `placeAnimInstance` 同步），建造场 / 建造场箱 总偏置 ≈ 1.9、打印厂 ≈ 0.95、折叠体内容本身短不受影响（透明像素 discard 不写深度）。

### 15.2 v3.4 空投建造场箱（2026-12-24）
- **需求**：做一个「空投建造场集装箱」动画 —— 集装箱从天上掉下来（降落伞可选，决定做）。
- **降落伞精灵**（`build/units_game/para_yard.png` 288×351，anchor=(144,345) 为底部挂点）：`concept_ai_v3/units/stack/render_para_sprite.py` 用与建筑同一体素管线（`unit_render.render_scene`, yaw45/pitch30/S=2.78/outline）渲一个穹顶伞衣（半径 34 vox、高 17 vox、壳厚 3、顶部排气孔、8 扇区蓝白相间、伞缘裙边加厚压暗），再用 PIL 画 8 根 1px 收拢吊索（下半段 2px 加粗）汇聚到挂点。元数据 `para_meta.json`。
- **游戏内空投状态机**（`tools/build_units_game.py` §16，全部在动画层上做，不动静态层）：
  - 新增 `b.airT`（起飞时刻）/ `b.airDur`；`_uAirNext` 让「下一只放置的折叠集装箱」走空投路径（`__UNITS_ON_PLACE__` 里 `b.airT=_uNow(); delete b.unfoldT`）。空投中 `rebuildBuildings` 同样零缩放隐藏静态层、`pickAnim` 返回 `unfold` 第 0 帧（折叠态）。
  - 运动学 `airOff(b)`：`lift = AIR_H·(1−kk)`，`AIR_H=7.6` 世界单位、`AIR_DUR=1.7 s`；末段 15% 二次拉平减速（flare）；`sway = AIR_SWAY·sin(2πk)·(1−k)^0.55`（左右钟摆，起落两端归零），`phi = AIR_ROT·同名波形`（屏幕平面内摆角，`placeAnimInstance` 旋转 right/up 基向量实现），深度 `CAM_N += lift·0.06` 使高空箱盖过地面物体。`AIR_SWAY=0.5`、`AIR_ROT=0.15 rad`。
  - 伞层 `paraMesh`（独立 `ShaderMaterial` InstancedMesh，renderOrder 902，depthWrite=false，NoColorSpace 直出同管线）：`placeParaInstance` 把伞底挂点钉在集装箱帧 0 内容顶边中轴（`sp.topPx`：yard 91 / printer 67），随箱同摆；**触地收伞** `c=(el−dur)/AIR_COLLAPSE`（0.6 s）：伞盖纵向缩 95%、横向缩 40%、倾角 +0.24c、下压 0.10c、横漂 0.30c、深度退 0.03c 到箱后，被箱体前沿遮住 → c=1 后移除。
  - `v3Tick`：`el ≥ airDur` → `b.unfoldT = _uNow()+0.06`（交回既有 40 帧展开动画，状态栏 `TOUCHDOWN`）；`el ≥ airDur + AIR_COLLAPSE` → `delete b.airT`；空投存活期间每 tick `v3SyncAnimLayer()` 重摆容器 + 伞。
  - UI：动画控制条新增 `✈ 空投建造场箱`（`#ac-air`，蓝框高亮）→ `airdropYard()`（基地附近找 4×4 空地 → 走空投路径）；`window.__UNITS` 新增 `airdrop({col,row,t0,dur}) / airStart(t) / air() / airParams()`，`clearUnfold()` 一并清 `airT`。
  - 数据注入：`__PARA_META__` / `__PARA_URL__` 两行 `<script>` 插到 `</head>` 前（data URL）。
- **验证**：`python3 tools/shot_units_game.py` 新增断言 —— 冻结钟 `hold(100)` + `airdrop({t0:100})`：0.62 s 伞+箱在半空（landed=False）→ 1.25 s 低空 → 1.68 s 触地前拉平 → 1.95 s landed=True 且进入 unfold（`yard_container*`）→ 2.75 s 展开中 → 6.5 s 升级为第 2 座建造场；再用真实时钟点击 `#ac-air` 验证 2 → 3 建筑；全程 0 console error。截图 `shots/units_game_14_airdrop_para.png` … `21_airdrop_click_built.png`。
- 在线页（lark）：https://4msum3n2hhgn2.doubao.link/app/app_17mkpkqm3fx（同一 app_id 复发）。

### 15.3 v3.4.1 修订（2026-12-24）
- **修复伞盖上下颠倒**：`paraTex.flipY = true` 已把图片翻正，着色器里再写 `1.0 - vUv.y` 等于二次翻转 → 穹顶朝下成「碗」。改为直接 `texture2D(uTex, vUv)`。
- **空投更慢 + 风摆仿真**：`AIR_H=8.2, AIR_DUR=2.9 s, AIR_SWAY=0.8, AIR_ROT=0.16`；钟摆位移 `(sin(ph) + 0.28·sin(2.3ph+0.7)·min(1,5k))·(1−k)^0.42`，`ph = 2π·1.35k`（1.35 个周期 + 阵风高频扰动）；摆角取「摆速」相位 `cos(ph)`（领先位移 90°，像被风推着摆的伞）并限幅 ±1.5、起摆渐入。末段 15% 仍拉平减速（flare）。
- **右栏增设 VEHICLE / DEFENSE 空栏**：与 BUILD 并列，`#vehicle-title/#vehicle-grid`（`UNIT` 计数 tag `0`）与 `#defense-title/#defense-grid`，内部为 `.build-empty` 虚线空态「— 暂无载具 / 暂无防御 · EMPTY —」；沿用 `.build-grid`，后续接入实体时替换 `.build-empty` 即可。截图 `shots/units_game_22_rightbar_empty_panels.png`。
- 自检时刻随新时长更新：para 0.70 s / low 1.50 s / flare 2.75 s / collapse 3.05 s / unfold 3.95 s / built 8.50 s；新增右栏三栏结构断言；全部通过（0 console error，桌面 + 移动端）。

### 15.4 v3.5 右栏改为红警（RA2）风格布局（2026-12-24）
- **结构**（从上到下，对齐 RA2 苏军侧栏）：`MINIMAP` → **动作条**（`STATE · INTACT | DEMOLISH` 两键一行 + `RESET BASE` 通栏，对应红警的维修/变卖位）→ **页签条** `#ra-tabs`（`▦ 建筑 4` / `◈ 防御 0` / `⚙ 载具 0`，右上角小计数徽标，激活页签下沉 + 青色高亮发光）→ **图标网格区** `#ra-body[data-tab]`（同一时刻只显示当前页签的网格：`#build-grid` 4 项 / `#defense-grid` / `#vehicle-grid` 空态 `— 暂无防御/载具 · EMPTY —`，可滚动）→ **底部说明框** `#ra-desc`（金色标题行 `#ra-desc-t` + 右上角 `#build-mode-tag` 放置状态 + 4 行截断描述 `#ra-desc-b`）→ `BUILDINGS / STATES` 统计。说明框贴底 = RA2 底栏说明区。
- **交互**：页签点击切换（切离 `build` 页签会自动 `cancelBuildMode()` 取消放置）；鼠标悬停/点击建筑卡时说明框显示 `BLD_TYPES[type].desc`（标题 = `短名 · 英文名`），移开恢复默认提示；MutationObserver 自动给 `createBuildList()` 重建出来的卡片补绑悬停事件。`window.__RA = { tab(), setTab(n), desc() }` 供自检用。
- **验证**：`shot_units_game.py` 新增断言 —— 3 个页签文案/顺序、`#ra-body` 默认 `build` 且只显示 `#build-grid`(4 项)、点 防御/载具 后只显示对应网格且空态文案含 EMPTY、说明框标题随之切换、悬停建造场卡后说明框含「建造场」及完整描述；截图 `shots/units_game_22_rightbar_ra_layout.png`、`23_ra_tab_defense.png`、`23_ra_tab_vehicle.png`；桌面 + 移动端（390×844）均通过、0 console error。

### 15.5 v3.6 战争迷雾 + 地图生成器 / 导入导出 + 出生点空投 + D 展开 + 血条（2026-12-24）
实现方式：`tools/units_v36_patch.py`（`apply_v36(s, R)`，在 `tools/build_units_game.py` §19 于写盘前调用），全部为源码级补丁，不改动 v3.2–v3.5 既有段。

- **战争迷雾（三态）**：`FOG.state`（`Uint8Array(256*192)`）0=未探索 / 1=已探索（记忆压暗）/ 2=可见。可见区 = 蓝方（`accent !== 'red'`）建筑的矩形占地 + 圆形半径 `FOG_R`（建造场 7.5 / 打印厂 5 / 建造场箱 5.5 / 打印厂箱 4）。`recompute()` 把失去视野的 2 降为 `min(state,1)`（保留记忆，永不回 0）。着色：地形/物件/建筑静态层/展开动画层/降落伞层的顶点着色器统一加 `attribute float aShade`，片元 `c.rgb * vShade`；`FOG_SHADE = [0.045, 0.40, 1.0]`。小地图叠一张 `256×192` 雾图（未探索 α255 / 已探索 α150 / 可见透明），在建筑标记之后绘制。
- **血条 overlay**：`<canvas id="hp-canvas">`（`pointer-events:none; z-index:6`，挂在 `#viewport`，随 `animate` 每帧重绘）。建筑 `bw=112/64, bh=6`；集装箱 `bw=42, bh=3`（建筑明显更粗）。颜色 >60% 绿 / >30% 黄 / 其余红；选中加白框。`HP 上限`：建造场 2000 / 打印厂 1200 / 建造场箱 800 / 打印厂箱 600；`damaged` 态同步为 40%。迷雾中（非可见格）与空投中的不绘制。
- **不再自动展开**：`__UNITS_ON_PLACE__` 里普通放置只 `delete b.unfoldT`；空投触地也不再设 `unfoldT`，只置 `_touch` 并提示「TOUCHDOWN · … 选中后按 D 展开」。选中集装箱后：状态栏追加 `· D 展开`、底部出现浮动按钮 `D · 展开集装箱`（`#unfold-btn`）；按 `D`（或点按钮，或 `window.__UNITS.unfoldNow(uid)`）才开始 40 帧展开动画。展开完成回调 `__V36_ON_UPGRADE__` 重置 HP 并重算迷雾。
- **地图生成器**：`window.__MAPGEN = { newMap, startGame, importMapJson, exportMapJson, findSpawns, tryUnfold, players, seed }`。
  - `newMap({players})`：随机 seed（100000–999999）写 `window.__MAP_SEED__`（`makeGridNoise / hash2 / u32` 三个噪声入口混入 seed）→ `generateMap()` → 重建实例/小地图静态底图 → `startGame()`。
  - 出生点：`findSpawns(n)` 用二维前缀和在「4×4 全可用格（GRASS/DIRT/ROCK/SAND/SNOW、lvl=0、无坡/覆盖/积水），且 6×6 外圈至多 2 格不可用」的候选里，随机起点 + 最远点采样（带抖动）分散全图。`startGame` 在 n 个出生点各空投一只 `yard_container`（i=0 蓝方，其余红方；`airT` 错开 0.4 s），相机 `focusSpawn(spawn0)`（`focusBase` 只取蓝方建筑，避免多出生点时居中到地图中央的迷雾里）。
  - 导出 JSON（`⬇ 导出`，约 640–760 KB）：
    ```json
    {"format":"tactical-grid-map","version":1,"name":"TACTICAL GRID MAP","seed":153594,
     "cols":256,"rows":192,"players":4,"spawns":[[159,106],[10,10],[11,178],[241,18]],
     "terrain":{"mat":"<base64 49152 B>","lvl":"…","slope":"…","cover":"…","pond":"…"},
     "objects":[[col,row,"tree_1",dx,dz,k], …]}
    ```
  - 导入（`⬆ 导入` 文件选择器或 `importMapJson(obj)`）：① 含 `terrain.mat` → 完整还原地形/物件/出生点；② 仅 `{seed, players?, spawns?}` → 同 seed 重新生成，最小示例 `{"seed":153594,"players":4}`。缺字段 / base64 长度不符 / 材质越界均抛错，状态栏显示 `IMPORT FAILED · …`。
- **开局不再预置 3D 打印厂**：`V3_PRESET = [['yard_container', 0, 0]]`；`startGame` 在出生点空投 `yard_container`；`RESET`（`restoreBase`）同样只回空投出生点，所有建筑都靠玩家在 BUILD 面板自建。
- **控制条新增**：`⟲ 重开` / `+ 放置集装箱` / `✈ 空投建造场箱` / `STATE·INTACT` / `🗺 新地图` / 玩家数下拉（2/3/4/6） / `⬆ 导入` / `⬇ 导出`。
- **验证**：`python3 tools/shot_units_game.py`（重写为 v3.6 版）断言：初始 2 出生点空投、开局仅 `yard_container`、落地 `unfolding=false`、迷雾计数 48952/0/200、点选→D 展开→`construction_yard` hp 2000、`x` 受损 hp 800、BUILD 面板建打印厂 hp 1200、蓝方箱放置→拆除后出现 60 格「已探索」记忆区、4 人新地图（seed/matSum 变化、4 出生点、蓝+红×3、相机对准玩家出生点）、导出→换图→文件选择器导入后 `matSum/seed/spawns` 完全一致、seed-only 导入 3 人、非法 JSON 抛错、`+ 放置集装箱` 等 4.2 s 仍不自动展开→选中按 D 升级为打印厂、RESET 回 2 只箱；桌面 1440×820 + 移动端 390×844 全部通过、0 console error。截图：`shots/units_game_01_airdrop_2p.png` … `18_mobile.png`（含 `10_hpbar_compare.png` 血条粗细对比）。

## 16. 产品 130「红色雷暴」聚变电磁突击坦克（苏联风格）`tank_p130_rig`

> 2026-12-24 · 用户指令：「用精灵切片技术做一个坦克动画。概念命名：产品 130『红色雷暴』聚变电磁突击坦克（苏联风格）」。后续改版：「用钢蓝配色，注意留出一些作为阵营标记色」——主装甲由深橄榄绿改为钢蓝，原白色冬季识别条 / 白漆编号统一改为**朱红阵营标记色**（只用于阵营标记，不沾任何机械件与装甲底色）。**再改版（亮色系）**：用户要求「所有载具都改成亮色系，如铝蓝色之类的，不要太暗」——主装甲由深钢蓝整体提亮为**亮色铝蓝**（配色见 16.2），朱红阵营标记色不变，rig / 96 帧动画 / 精灵 / 查看器已全部重出并重新发布（release `7722830558091218208`）。
> 全流程复用现有体素 sprite-stacking 管线：`build_tank_p130_rig.py`（造型）→ `articulate.py --check --atlas --preview --html`（校验 / 图集 / 预览 / 3D 铰接查看器）→ `render_tank_anim.py` + `assemble_tank_anim.py`（96 帧转台动画）→ `make_tank_sprite.py`（透明底精灵）。

### 16.1 造型与规模

画布 **148×88×58 vx**（车头朝 +x，关于 y=43.5 镜像），**16 个零件**，合计 **308,076 体素**（外表面 67,983 surf px）。比运输车（96×42×54、78×33×39）体量约 1.9×，低矮宽大、四履带铸铁堡垒轮廓。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 142×88×32 @ (0,0,8) | (67, 43.5, 0) 静态 | 232,951 | 飞碟式上装甲壳体 + IS-7/279 混合大倾角箭簇首（z 21..33 逐层后收 1.3 vx/层）+ 驾驶员舱（窄观察窗 + 防弹百叶）+ 聚变动力舱 + 发动机舱 + 侧裙/ERA/格栅/备用履带板 |
| `track_l_outer` / `track_l_inner` / `track_r_inner` / `track_r_outer` | 131×8×19 | 静态 | 各 9,540 | 四履带：每侧两条并列（外侧 y 5..12 / 内侧 y 16..23，镜像 75..82 / 64..71，中间 3 vx 间隙）；体育场环带 r_out 8.2 / r_in 5.4、8 齿抓地齿、履带板明暗链节；内侧两条带静态轮盘（r 4.3 + 4 辐） |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 11×6×11 | 车轴中心 · **y** · −180..180 | 各 455 | 外侧两条履带两端带 8 齿的主动/诱导轮（轮毂镀铬 + 4 辐镂空 + 红色轴心灯），可滚动 |
| `turret` | 71×42×25 @ (25,23,33) | (64, 43.5, 33) · **z** · ±180 | 30,749 | 大型铸造低矮炮塔（r=10 圆角铸造体 + taper_top 3）+ 后部加长尾舱（x 28..52）：超导线圈筒 ×4（铜色 + 青色发光环）、电容组（铜排 + 青色状态灯带）、尾部两组大型散热器（圆框 + 散热片 + 内腔暗底）、指挥塔/装填手舱盖、双镜头激光测距仪、3 管 ×2 烟雾弹发射器、鞭状通信天线（红尖灯）、扶手、铸造焊缝与铆钉；侧壁涂装朱红「130」（原白漆）与褪色红星 |
| `gun` | 56×21×16 @ (92,33,35) | 父 `turret` · (88, 43.5, 41) · **y** · −22..6（负角=抬起） | 5,443 | 超长电磁轨道炮：炮根装甲套筒 + 粗壮耳轴/液压机构 + 回旋冷却管；x 104..146 方形双轨（两轨 y ±3.2..6.6、z 38..43），内侧铜色加速轨 + 青色辉光条、中央间隙横向磁通隔环（每 9 vx，青色发光芯）、外侧冷却套（每 7 vx 青环）、顶部加强肋（每 5 vx）；x 142..146 巨大炮口制退/消焰方框（y ±9 · z 35..45、四角亮块、上下消焰齿）；炮管顶部 3 道朱红识别带（阵营色，原白） |
| `aa_mount` | 10×9×9 @ (60,30,46) | 父 `turret` · (66, 43.5−9, 46) · **z** · ±150 | 260 | 老式高射机枪底座 / 立柱 / 枪座 / 耳轴 / 弹药箱 / 弹链 |
| `aa_barrel` | 38×7×5 @ (59,31,51) | 父 `aa_mount` · (66, 34.5, 52.5) · **y** · −35..20 | 479 | 机匣 + 穿孔散热套筒（每 2 vx 孔）+ 细长枪管 + 喇叭消焰器 + 护盾小挡板 + 照门/准星 + 拉机柄 |
| `searchlight` | 13×11×10 @ (79,50,46) | 父 `turret` · (84, 43.5+12, 46) · **z** · ±65 | 610 | 红外探照灯：底座 + 灯筒 + 发光红外滤光镜 + 遮光罩 + 俯仰支臂 |
| `fan_l` / `fan_r` | 2×9×8 | 父 `turret` · (27.5, 43.5∓7.5, 40.5) · **x** · ±180 | 各 76 | 炮塔尾部散热器 5 叶风扇（轮缘 + 轮毂），可反向旋转 |

### 16.2 概念 → 体素落点

- **车体**：首上大倾角箭簇首 + 鼻脊亮线 + 朱红阵营识别条（原白色冬季条）；驾驶员舱埋在前部中央（防弹百叶 x=124/125、舱盖把手）；聚变动力舱 x 85..113：一排 5 块铆接检修盖（两端+中段铆钉 BRASS、提手、琥珀/CYAN 小灯）、两侧翼横片散热百叶（z 22..31）、磁流体冷却管道（粗管 + 铜芯 + 4 卡箍/侧）、粗大波纹管（`ribbed_hose` 沿 x 交替半径 2.9/2.1 两道）、红色手轮阀门、黄黑警示条（动力舱前后 & 车尾）、黄色反应堆警示灯（侧 4 + 顶面 4）；发动机舱 x 4..28：大散热风扇（护圈 + 7 叶 + 轴毂 + 护栅横条）、两侧纵置排气管（锈色热变色段 + 黑管口 + 卡箍）、尾拖曳钩 ×2、红/琥珀示廓灯。
- **行走**：四履带 + 宽履带板（链节明暗 + 抓地齿 + 履带销点）；厚重侧裙 9 段（检修孔、排泥口、上缘折边、螺栓）；ERA 反应装甲砖 16 块/侧（5×2×6、螺栓 + 中缝）；备用履带板 2 块/侧；车尾两侧格栅装甲（11 竖条 + 3 横梁）。
- **配色（亮色铝蓝 + 朱红阵营标记色）**：主装甲铝蓝 `SB(118,148,172)` / 受光 `SB_L(148,176,198)` / 暗 `SB_D(86,112,136)` / 阴影腔 `SB_DD(58,82,102)`（浅钢灰 `STEEL(148,156,164)/STEEL_D(98,106,114)/STEEL_L(202,208,214)` 为金属件，散热片/风扇改为 `(72,98,122)`、软管 `(74,100,124)`、排气口 `(36,56,74)`、首上警示带 `(170,198,220)`，铜/黄铜/锈/琥珀只用于管线与灯，青色只用于能量辉光）。**阵营标记色 `FACTION(206,66,50)`** 单独保留：褪色朱红只出现在识别条与徽记上——车首识别条、侧裙识别带（x 113 宽 4 / x 66 宽 3）、炮管 3 道环带、白漆改朱红的「130」`FACTION_HI(232,112,88)`（5×7 点阵 ×2 倍 = 10×14 vx，双面）、标语「为了祖国」（NotoSansCJK-Bold 11px 取阈值位图 → 车体侧翼 40×10 vx，双面）、褪色红星 11×11（气刷掉漆 `chip=FACTION_HI` 抖动）、车首红星与近卫军徽（橙黑圣乔治绶带 + 朱红星 9×9，`paint_front` 沿前斜面贴附）；磨损露底 `FACTION_LO(150,46,36)`。不涂红星的部位（装甲、行走、炮管、炮塔、机械件）一律不出现朱红，远看是「亮铝蓝铸铁车体 + 一道朱红阵营标」。`paint_side / paint_front` 统一「行 0=顶、列 0=左」，`side='l'` 自动镜像列。
- **照明**：红色示廓灯、黄色反应堆警示灯、超导线圈青色发光环、电容状态灯带、炮管加速轨青色辉光、红外滤光镜（均为 `emissive` 通道，随 `emi_gain` 呼吸）。

### 16.3 转台动画 `tank_p130_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **860×860**，S=4.6，pitch 28°，yaw = −32° + 3.75°·f（相机绕车 360°）：

| 关节 | 运动 |
|---|---|
| `turret` | 34°·sin(2πt/8)：左右扫视，t=2 s 达 +34°、t=6 s 达 −34° |
| `gun` | −5.5° − 10.5°·cos(2πt/8)：仰角在 −16°（抬起）↔ +5°（压平）之间缓慢俯仰 |
| `aa_mount` / `aa_barrel` | 55°·sin(2πt/3.2+0.5) 回旋 / −15° − 7°·sin(2πt/2.4) 俯仰（高射机枪随动） |
| `searchlight` | 25°·sin(2πt/4+1) 左右摆动 |
| `fan_l` / `fan_r` | +40°/帧、−55°/帧 反向旋转 |
| 4× `sprocket_*` | 18°/帧 滚动 |
| 全局 | `emi_gain = 0.92 + 0.20·sin(2πt/1.0) + 0.08·sin(2πt/0.35)` 灯光呼吸；背景平台环 + 地面椭圆阴影（66×36 vx） |

产物：`anim/tank_p130_anim.mp4`（860×860 h264，8.0 s）、`tank_p130_anim_web.mp4`（480×480）、`tank_p130_anim.gif`（480×480）、`tank_p130_sheet.png`（3×3 分镜，1736×1856）；`anim/tank_frames/` 96 帧原始 PNG 已加入 `.gitignore`。透明底精灵：`sprites/tank_p130_sprite.png`（1413×896 RGBA，yaw −34° / pitch 28° / S=8.2，摆好关节姿态）。

### 16.4 交互查看器（ply2d 3D 铰接 rig，自包含单文件）

`rigs/tank_p130_rig/tank_p130_viewer.html`（265 KB，rig + atlas base64 内嵌）：拖拽旋转 / 滚轮缩放 / Turntable 360° / Animate hinges / 右侧 16 零件逐件显隐与 11 个关节滑块 / Explode / Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°。
- 生成后把自动缩放目标由模板的 `420/maxSpan` 改为 `900/maxSpan`（148 宽 → 默认 6x，否则只有 2x 太小），重新生成时需再改一次。
- 验证（Chromium headless 1440×900）：0 console error；关节滑块全响应（turret 24° / gun −11° / aa_mount 55° / aa_barrel −18° / searchlight 22° / fan 50°·130°）；平均帧耗时 ≈ 22 ms；Explode 72% + Midnight 正常。
- 在线：**app_17mm66yawk5**（https://4msum3n2hhgn2.doubao.link/app/app_17mm66yawk5 ，release `7722826328579820773`（钢蓝版）finished，首发 `7722819546348440884`；亮色铝蓝版 release `7722830558091218208` finished）。

### 16.5 复现与校验

```bash
cd concept_ai_v3/units/stack
python3 build_tank_p130_rig.py                                   # 16 零件 → rigs/tank_p130_rig/
python3 tools/articulate.py ../rigs/tank_p130_rig/rig.json --check --atlas \
  --preview ../rigs/tank_p130_rig/rig_check.png \
  --html ../rigs/tank_p130_rig/tank_p130_viewer.html \
  --title "产品 130「红色雷暴」· 聚变电磁突击坦克 · PRODUCT 130 RED THUNDERSTORM"
python3 render_tank_anim.py --frames ../anim/tank_frames          # 96 帧（~1.5 s/帧）
python3 assemble_tank_anim.py                                     # sheet / gif / mp4
python3 make_tank_sprite.py                                       # sprites/tank_p130_sprite.png
```

- `articulate.py --check`：**0 error**，5 条无害 warn（hull/turret 的 1px 薄边为涂装/扶手，`gun` 的 pivot (88,43.5,41) 距炮体 4 vx 是刻意的耳轴位置，fan 2 vx 厚圆盘）。
- 图集 `atlas_slices/normals/emissive/materials.png` 4544×252，16 parts；`rig_check.png` 八宫格预览。
- 截图：`shots/tank_p130_hero.png`、`tank_p130_sheet.png`、`tank_p130_rig_check.png`、`tank_p130_viewer_hero.png`、`tank_p130_viewer_posed.png`、`tank_p130_viewer_exploded.png`、`tank_p130_sprite.png`。
- 已知备忘：`paint_side/paint_front/paint_top` 的像素图行序必须 `z = z0 + (hh-1-j)`（翻转前文字/红星都是倒的）；`side='l'` 需镜像列；在斜面（箭簇首）上贴图要 `paint_front` 逐列取最外层 x，且贴图前不要把识别条画到徽记所在 y 区间；备份色板时注意 `WHITE/RED` 现均为 `FACTION` 别名，旧说明里的「白」都是阵营朱红；渲染测试帧若复用 `/tmp/tank_test` 旧路径，`Read` 可能显示旧缓存，需换新文件名查看。

---

## 17. 100 式主战坦克（量产型聚变电磁 MBT）`tank_t100_rig`

> 2026-12-24 · 用户概念：「远看像普通主战坦克加了一根加长炮管，没有夸张外露反应堆，也没有科幻流线……聚变动力舱做成车体后部标准化模块舱，像一只厚装甲集装箱……涂装低可视度灰绿，编号白色模板字……单看很普通，像『够用就好』的工业标准件，成群出现就是压倒性的数量优势」。并强调**别忘了阵营标记色**（朱红，只用于阵营标记）。后续亮色系改版：主装甲提亮为**亮色浅灰绿**。
> 新增共享工具模块 `stack/tank_helpers.py`（`exposed / hazard / paint_side / paint_front / paint_top / paint_side_region / dot_top / ribbed_hose / text_mask / digits_mask`（5×7 模板字 0-9 X - A L N C E）/ `STAR7 / DIAMOND7 / track_vol / sprocket_vol`），由 P130、100 式、长矛-X 三台共用（`track_vol / sprocket_vol` 用 `TRACK_COL` 字典传色，键 `link, rubber, rubber_hi, steel_d, steel_l, edge, dark_wheel, ring, cap, MAT_*`）。

### 17.1 造型与规模

画布 **152×76×56 vx**（车头朝 +x，关于 y=37.5 镜像），**12 个零件**，合计 **263,907 体素**（外表面 57,287 surf px）。常规双履带重坦底盘，体量比 P130 更收敛。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 141×76×27 @ (1,0,8) | (68, 37.5, 0) 静态 | 178,209 | 方正低矮车体 + 大倾角箭簇首（z 21..30 逐层后收 3 vx）+ 驾驶员舱潜望镜 + 顶置备用履带板 ×3 + 分段侧裙 7 段（交替 ERA 砖 / 工具箱）+ 车尾格栅 + 拖曳钩 + 扶手 + 烟幕弹发射器 + 尾灯 |
| `power_module` | 42×58×13 @ (3,9,29) | (25, 37.5, 29) 静态 | 23,339 | **标准化聚变动力模块舱**：厚装甲「集装箱」，坐落车体后甲板 z 29..39；顶部低调散热格栅（y ±22 两片）与铆接检修盖、四角吊装快换接口、侧面朱红识别带 |
| `track_l` / `track_r` | 127×10×19 @ (5,2,0) / (5,64,0) | (68, 6.5/68.5, 9) | 各 13,700 | 常规宽履带（链节明暗 + 抓地齿 + 销点） |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 11×11×11 | (122/14, 6.5/68.5, 9) · **y** · ±180 | 各 520 | 主动 / 诱导轮（轮毂 + 4 辐镂空 + 螺栓） |
| `turret` | 71×42×21 @ (34,17,29) | (70, 37.5, 29) · **z** · ±180 | 27,749 | 焊接式保守多面体炮塔（圆角铸造体 + taper_top 2.4，棱角克制不夸张）：车长周视镜（玻璃鼓）、激光测距仪双镜头、短天线 ×2、烟幕弹发射器、扶手、铸造焊缝与铆钉；两侧白色模板字「100」+ 朱红 7×7 星徽 |
| `gun` | 55×21×10 @ (96,30,29) | 父 `turret` · (98, 37.5, 34) · **y** · −18..8（负=抬起） | 4,638 | **加长矩形双轨电磁炮**：x 104..146 矩形双轨（上下两条 y ±3 轨道）+ 普通加强套 + 每 6 vx 散热肋 + 中央芯梁 + 连接箍 + 炮口简单制退框架 x146..150；顶部 1 道朱红识别环 |
| `aa_mount` | 6×8×6 @ (73,43,40) | 父 `turret` · (76, 47.5, 41) · **z** · ±150 | 168 | 简化的老式高射机枪立柱底座 |
| `aa_barrel` | 33×4×4 @ (71,45,44) | 父 `aa_mount` · (76, 47.5, 46) · **y** · −30..25 | 324 | 机枪机匣 + 枪管 + 消焰器 + 护盾 |

### 17.2 概念 → 体素落点

- **配色（亮色浅灰绿 + 白色模板字 + 朱红阵营标记色）**：主装甲 `G(122,134,118)` / 受光 `G_L(152,162,146)` / 暗 `G_D(92,102,88)` / 阴影腔 `G_DD(62,70,60)`；动力模块 `MOD(134,146,130)` / `MOD_D(100,110,96)` / `MOD_DD(74,82,72)`；金属 `STEEL(150,156,150)` / `STEEL_D(98,104,100)` / `STEEL_L(198,202,196)`；白色模板字 `WHITE_ST(238,240,232)`。**阵营标记色 `FACTION(206,66,50)` 只用于四处识别**：① 动力模块侧/顶识别带（侧 x12..14 z31..37 双侧 + 顶面 x15..17 全宽）；② 车首斜面两条横带（z24/25，`paint_front`）；③ 炮塔两侧 7×7 星徽 `STAR7`（chip `FACTION_LO`）；④ 侧裙前段小红块。炮管环带 1 道朱红。除这四处外全车无朱红。
- **工业标准件气质**：模块化动力舱、分段侧裙每段可换、车尾标准快换接口与拖曳钩、顶置备用履带板、外露扶手，无一件科幻造型。
- **动效**：炮塔 24°·sin(2πt/8) 扫视，炮管 −4°−8°·cos 缓慢俯仰，高射机枪 35°·sin 回旋 / −10°−6°·sin 俯仰，4 个驱动轮 16°/帧滚动。

### 17.3 转台动画 `tank_t100_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **770×770**，S=4.2，pitch 28°，yaw = −32° + 3.75°·f；产物：`anim/tank_t100_anim.mp4`（770×770 h264，2.25 MB）、`tank_t100_anim_web.mp4`（480，0.63 MB）、`tank_t100_anim.gif`（480，6.4 MB）、`tank_t100_sheet.png`（3×3 分镜 1736×1856）；透明底精灵 `sprites/tank_t100_sprite.png`（1256×772 RGBA）。`anim/t100_frames/` 96 帧原始 PNG 入 `.gitignore`。

### 17.4 交互查看器与校验

`rigs/tank_t100_rig/tank_t100_viewer.html`（192 KB，rig + atlas base64 内嵌）：拖拽 / 滚轮 / Turntable / Animate hinges / 12 零件显隐与 6 关节滑块 / Explode / Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error（hero / posed / exploded 三连截图）。
- 在线：**app_17mm7cgknwu**（release `7722829660781956079` finished）。
- `articulate.py --check`：0 error，6 条无害 warn（thin_part / rest_overlap）。

### 17.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_t100_rig.py
python3 tools/articulate.py ../rigs/tank_t100_rig/rig.json --check --atlas \
  --preview ../rigs/tank_t100_rig/rig_check.png \
  --html ../rigs/tank_t100_rig/tank_t100_viewer.html \
  --title "100 式主战坦克 · 量产型聚变电磁 MBT · TYPE 100 STANDARD MBT"
# 再把查看器里的 `420 / Math.max(32, maxSpan)` 改回 `900 / Math.max(32, maxSpan)`
python3 render_t100_anim.py --frames ../anim/t100_frames
python3 assemble_t100_anim.py
python3 make_t100_sprite.py
```

截图：`shots/tank_t100_hero.png`、`_sheet.png`、`_rig_check.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`、`_sprite.png`。

---

## 18. 长矛-X 隐身电磁狙击坦克（精锐体系作战平台）`tank_lancex_rig`

> 2026-12-24 · 用户概念：「一看就是高成本精锐装备：低矮楔形车体，多面体隐身装甲拼成，边缘锐利，外露管线极少……聚变舱紧凑藏在车体后部，只有扁平液冷散热板和磁屏蔽格栅……无人多面体炮塔，集成相控阵雷达、光电桅杆、激光告警和主动防护拦截弹发射器……细长电磁轨道炮，分段冷却套和磁屏蔽层，炮口低信号特征消焰/制退结构……灰蓝/炭黑数码迷彩，标识小而克制，车首和炮塔有精锐部队徽记」。并强调**阵营标记色**（朱红）。亮色系改版：数码迷彩整体提亮为**铝蓝 / 柔和石板蓝**。

### 18.1 造型与规模

画布 **152×78×52 vx**（车头朝 +x，关于 y=38.5 镜像），**10 个零件**，合计 **205,761 体素**（外表面 50,547 surf px）。三车中最低矮（H=52）。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 141×78×24 @ (1,0,7) | (70, 38.5, 0) 静态 | 163,299 | 低矮车腹 + 中层外扩 + 楔形分层上甲（z 19..28 逐层前伸 4.8 vx、半宽 30→24.6 逐层削角，band 色 `CB_L/CB/CB_D` 形成折面）；后部液冷散热板 x10..36 顶面 + 磁屏蔽格栅 x14..32；车首与四周近距防卫传感器玻璃窗 + 暗青发光点；车尾两角 APS 拦截弹发射箱、拖曳钩、尾灯；**全包覆 6 段侧裙**（上角斜切、斜向面板折线、传感器窗），第三段 `X-01` 小号编号；车首楔形首上斜面贴 ELITE9 精锐菱形矛徽；**数码迷彩** `digital_camo(vol, seed)`：对 exposed 且颜色恰为 `CB/CB_L/CB_D` 的体素按 2 vx 块随机替换（必须在 `compute_cavity_ao / shade_surface / bevel_edges` **之前**调用，否则颜色已被乘系数几乎不可见） |
| `track_l` / `track_r` | 129×10×19 @ (4,2,0) / (4,66,0) | (68, 6.5/70.5, 9) | 各 13,140 | 宽履带、轻量化履带板 |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 11×11×11 | (123/13, 6.5/70.5, 9) · **y** · ±180 | 各 520 | 驱动 / 诱导轮 |
| `turret` | 58×30×15 @ (45,23,28) | (70, 38.5, 28) · **z** · ±180 | 10,700 | **无人多面体炮塔**（rrect 54..96 y±13 z28..35，taper_top 2.8）+ 融合炮盾 88..102；两侧 3 块模块化装甲块（x 57..66 / 68..77 / 79..88，z29..35）带螺栓，其中一块平面贴 ELITE7 朱红菱形精锐徽 + 嵌入式传感器窗；顶面相控阵雷达面板 x57..75（阵元点阵）+ 4 只激光告警穹顶 + 4 组 APS 拦截弹发射器（x46..55 两侧 2×2 筒口）+ 尾部短刀形天线 ×2 |
| `eo_mast` | 6×13×6 @ (62,40,35) | 父 `turret` · (64, 43.5, 35) · **z** · ±180 | 157 | 光电桅杆：底座 + 伸缩杆 z37..41 + 玻璃球罩 z41..46 + 顶盖 + 前向光学窗（CYAN 发光） |
| `gun` | 58×18×8 @ (94,33,29) | 父 `turret` · (99, 38.5, 33) · **y** · −14..6 | 3,245 | **细长电磁轨道炮**：与炮塔融合段 x94..112 → 细长双轨 x110..144（两条 y 36..37 / 40..41 轨道，上下炭黑磁屏蔽层，每 8 vx 一格铝蓝冷却套，铜内轨 + 暗青点线，中央芯梁 + 连接箍）→ 炮口低信号消焰器 x144..151（收敛 + 侧向排气孔） |

### 18.2 概念 → 体素落点与配色

- **配色（亮色铝蓝数码迷彩 + 朱红阵营标记色）**：`CB(126,148,170)` 铝蓝主色 / `CB_L(156,176,196)` 浅铝蓝 / `CB_D(98,116,138)` 深铝蓝；`CHAR(70,84,100)` 柔和石板蓝（原炭黑提亮）/ `CHAR_L(92,106,122)` / `CHAR_D(52,64,78)`；`CB_DD(40,50,62)` 阴影腔；金属 `STEEL(150,160,172)` / `STEEL_D(98,108,122)` / `STEEL_L(204,212,222)`。数码迷彩由 `digital_camo` 在 `CB / CB_L / CB_D` 之间按 2 vx 块打散，另把最亮块换 `CHAR` 形成低对比度多面体迷彩；在 `compute_cavity_ao / shade_surface / bevel_edges` 之前调用。
- **阵营标记色 `FACTION(206,66,50)` 只用于两处精锐菱形矛徽**：车首楔形首上斜面顶部平贴 `ELITE9`（`paint_top` x128, y=CY−4），炮塔两侧模块化装甲块平面 `ELITE7`（`paint_side` x80, z29）。编号 `WHITE_ST(236,240,244)` 小号「X-01」贴第三段侧裙 x96, z13（`paint_side`）。除这两处徽记外全车无朱红——「小而克制」。
- **踩坑**：① 迷彩必须在 AO/shade 之前；② 浅楔面上用 `paint_front` 会把徽记沿斜面拉成长条碎点 → 改 `paint_top`；③ 贴花跨装甲块缝隙会被切断成碎片 → 移到整块平面；④ 编号原写在炮塔两侧跨缝隙质量差 → 移到整段侧裙。
- **动效**：炮塔 28°·sin(2πt/8)，炮管 −4°−8°·cos，光电桅杆 70°·sin(2πt/4+0.8) 环视，驱动轮 16°/帧。

### 18.3 转台动画 `tank_lancex_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **774×774**，S=4.2，pitch 28°，yaw = −32° + 3.75°·f；产物：`anim/tank_lancex_anim.mp4`（774×774 h264，2.56 MB）、`tank_lancex_anim_web.mp4`（480，0.61 MB）、`tank_lancex_anim.gif`（480，6.5 MB）、`tank_lancex_sheet.png`（3×3 分镜 1736×1856）；透明底精灵 `sprites/tank_lancex_sprite.png`（1264×753 RGBA）。`anim/lancex_frames/` 96 帧原始 PNG 入 `.gitignore`。
> 注：`assemble_t100_anim.py` / `assemble_lancex_anim.py` 曾误带一行写死覆盖 `tank_p130_anim_web.mp4`，已删除并用 `git checkout --` 还原 P130 的 web mp4。

### 18.4 交互查看器与校验

`rigs/tank_lancex_rig/tank_lancex_viewer.html`（176 KB，rig + atlas base64 内嵌）：拖拽 / 滚轮 / Turntable / Animate hinges / 10 零件显隐与 4 关节滑块 / Explode / Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error（hero / posed / exploded 三连截图；默认亮色舞台更能看清铝蓝迷彩与朱红徽记）。
- 在线：**app_17mm6cs3gtr**（release `7722829657431329755` finished）。
- `articulate.py --check`：0 error，4 条无害 warn（turret / eo_mast thin_part、track / sprocket rest_overlap）。

### 18.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_lancex_rig.py
python3 tools/articulate.py ../rigs/tank_lancex_rig/rig.json --check --atlas \
  --preview ../rigs/tank_lancex_rig/rig_check.png \
  --html ../rigs/tank_lancex_rig/tank_lancex_viewer.html \
  --title "长矛-X 隐身电磁狙击坦克 · 精锐体系作战平台 · LANCE-X STEALTH RAIL SNIPER"
# 再把查看器里的 `420 / Math.max(32, maxSpan)` 改回 `900 / Math.max(32, maxSpan)`
python3 render_lancex_anim.py --frames ../anim/lancex_frames
python3 assemble_lancex_anim.py
python3 make_lancex_sprite.py
```

截图：`shots/tank_lancex_hero.png`、`_sheet.png`、`_rig_check.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`、`_sprite.png`。

> **三车统一亮色系说明（2026-12-24 晚间）**：按用户「所有载具都改成亮色系，如铝蓝色之类的，不要太暗」，P130 深钢蓝 → 亮色铝蓝 `SB(118,148,172)`；100 式低可视灰绿 → 亮色浅灰绿 `G(122,134,118)`；长矛-X 暗灰蓝/炭黑数码 → 亮色铝蓝/柔和石板蓝数码 `CB(126,148,170)`。三台的朱红阵营标记色 `FACTION(206,66,50)` 一律保留且只用于阵营标记；rig、图集、96 帧动画、sheet/gif/mp4/web mp4、透明底精灵、查看器截图与在线 release 均已同步重出。

---

## 19. v3.7 三座全新能源建筑（全新 rig，不复用旧聚变/反物质资产）+ 接入游戏（2026-12-24）

> 用户要求：分别设计核聚变发电站、约束环装置、反物质发电站；**不得复用既有的反物质 / 聚变资产（旧 ring / titan 为反面教材）**；
> **留出阵营色位置**（BL / BL_L / BL_D 精确 RGB，供 red / placeholder 变体换色）；先出方案 `ENERGY_BUILDINGS_PLAN.md` 再实施。

### 19.1 三座建筑一览

| type | 中文 | 格位 | HP | 视野 FOG_R | 分类码 | rig | 查看器（已发布） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `fusion_plant` | 核聚变发电站 | 4×4 | 2200 | 6.5 | PWR | `rigs/fusion_plant_rig`（6 层 · 136×136×88） | 已发布（`app_17mm8k2pryy`） |
| `confinement_ring` | 约束环装置 | 2×2 | 900 | 4.5 | PWR | `rigs/confinement_ring_rig`（5 层 · 96×96×76） | 已发布（`app_17mm4redt69`） |
| `antimatter_plant` | 反物质发电站 | 4×4 | 2600 | 7.0 | PWR | `rigs/antimatter_plant_rig`（6 层 · 136×136×88） | 已发布（`app_17mm5wkxaxc`） |

生成脚本（都在 `stack/`）：
- `build_fusion_plant_rig.py`：托卡马克式环形真空室（D 截面环壳一侧剖开展示等离子体环带）+ 8 组 D 形超导线圈 + 中央低温恒温柱 / 检修平台 + 3 组散热翅片塔 + 双曲线冷却塔 ×2 + 变压器列 / 铜母线桥 / 低温冷却液罐 ×2。
- `build_confinement_ring_rig.py`：四柱托举环形约束室（铜绕组 + 青色状态条 + 4 个电流引线盒）+ 中央约束磁通芯与上下磁镜极靴 + 顶部信标 + 液氦杜瓦罐 ×2 + 低温管路 / 控制柜。
- `build_antimatter_plant_rig.py`：六边形钨黑屏蔽墙（压顶石 / 扶壁 / 冷紫腰线 / 蓝带）围合大厅 + 中央下沉彭宁阱（同心电极环 ×3 + **极小的**悬浮反物质芯：品红小亮核 r1.9 + 细环 R5.4）+ 墙顶 6 组六边形超导线圈环 + 环向冷却主管 + 四角放电针角塔 + 厅内 6 根电容柱 / 铜排 / 控制柜。
- `patch_energy_viewer.py fusion|ring|antimatter`：查看器图层补丁（图层中文名 / LAYER_RANK、Explode 竖直拆层、初始 scale 540/maxSpan）。

### 19.2 阵营色验证（`team_color.py` —— 重要易错点）

`build_*_rig.py` 末尾的 `shade_surface()` 会按顶面/阴影对 rgb 做乘性明暗，**精确 RGB (47,143,216) 等在导出条带里已经不存在** → 旧 `recolor_rig` 的「精确 RGB 相等」换色会静默失效（red 变体仍是蓝的）。
修复：
1. `stack/team_color.py::capture(v)` 在 `shade_surface()` **之前** 采出阵营色掩码（1=BL 2=BL_L 3=BL_D）→ `write_strip()` 写成 `<part>_team.png`（与 slices 同构的横向条带，R 通道 = 码值），`export_part` 的 part 字典加 `"team"` 键。
2. `stack/unit_render.py::load_rig` 读取 `team` 条带挂到 `vols[name]['team']`。
3. `stack/render_units_game_sprites.py::recolor_rig` 按码值换色：`dst' = dst × (voxel 亮度 / 源色亮度)`（保留明暗）。

### 19.3 接入游戏（`tools/build_units_game.py` → `tactical_grid_v3.html`，6.51 MB）

- 精灵：`render_units_game_sprites.py` 的 `ASSETS` 追加 3 条 `kind="rig"`（cells 4 / 2 / 4，category `power`）+ `THEORY` 三条 → 8 类 48 精灵（含被 build 过滤掉的 vehicle_factory 8 张），`build/units_game/building_atlas.png` 3904×1529。
- 新补丁 `tools/units_v37_patch.py::apply_v37`（在 `apply_v36` 之后）：`V3_SHORT` 补三条中文短名；`BLD_CAT_SHORT` 补 `power: 'PWR'`；v3.6 运行时 `FOG_R` / `BLD_HP_MAX` / `isBldType`（建筑粗血条判定）补三座；版本 → v3.7（`UNITS v3.7`，`version: '3.7.0'`）。
- **易错点**：`apply_v37(s, R, cut)` 若调用 `build_units_game.main` 传入的 `R` 闭包，`R` 改的是 main 的 `s`，而 `apply_v37` 内部 `return s` 返回的是入参旧值 → 覆盖掉全部修改；且该闭包签名是 `R(a, b, label)` 三参。改为 `apply_v37` 内部自建本地 `rep(old, new, label="", cnt=1)`。
- BUILD 面板现为 7 项：建造场 / 打印工厂 / 聚变电站 / 约束环 / 反物质站 / 建造场箱 / 打印厂箱（`*_container` 仍列在面板中，可手动放置后按 D 展开）。

### 19.4 自检（`tools/shot_units_game.py`，v3.7 追加第 9 节）

- `buildButtons == [construction_yard, printer_factory, fusion_plant, confinement_ring, antimatter_plant, yard_container, printer_container]`；`ver=3.7.0`。
- 三座能源建筑逐一：点 BUILD 面板卡 → 状态条 `BLUEPRINT · 核聚变发电站/约束环装置/反物质发电站` → 鼠标点地图落位 → `hp==maxHp`（2200 / 900 / 2600）、无 unfolding / air。
- 战争迷雾可见格 `200 → 428`（三座提供视野）。
- 反物质站 x 切受损：`damaged 1040 / 2600`（橙红 40% 血条）。
- 结果：`desktop OK, no console errors` / `mobile OK`；新截图 `shots/units_game_19_energy_three.png`、`20_energy_zoom.png`（反物质站 2× 特写）、`21_energy_damaged.png`。
- 游戏在线页：`app_17mkpkqm3fx`（本轮已复发布 finished）。

### 19.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_fusion_plant_rig.py && python3 build_confinement_ring_rig.py && python3 build_antimatter_plant_rig.py
for r in fusion_plant_rig confinement_ring_rig antimatter_plant_rig; do
  python3 tools/articulate.py ../rigs/$r/rig.json --check --atlas --preview ../rigs/$r/rig_check.png; done
# 查看器（如需重建：--html 后必须重跑 patch_energy_viewer.py，否则图层中文名 / Explode 拆层丢失）
python3 render_units_game_sprites.py
cd ../../.. && python3 tools/build_units_game.py && python3 tools/shot_units_game.py
```

## 20. v3.8 三座能源建筑的折叠集装箱 + 展开动画 + 静态精灵对位修复（2026-12-24）

### 20.1 折叠集装箱（`stack/fold_unfold.py` 新增 3 个 SPECS）

| 目标 | 折叠体尺寸（vox） | 军备/占地 | 界面短名 | 展开后 | 集装箱 HP → 建筑 HP |
| --- | --- | --- | --- | --- | --- |
| `fusion` | 30×54×33（比运输车 78×33×54 小） | 4×4 PWR | 聚变站箱 | `fusion_plant` | 1000 → 2200 |
| `ring` | 30×54×30 | 2×2 PWR | 约束环箱 | `confinement_ring` | 500 → 900 |
| `antimatter` | 30×54×33 | 4×4 PWR | 反物质箱 | `antimatter_plant` | 1100 → 2600 |

- 折叠体 = 各 rig 的分层部件直接收缩叠放（**同一部件，没有新增「箱子」模型**）：`L1_base` 垫底 30×54×5，其上逐层叠 `L2/L5/L4/L3/L6`，总高 30~33 vox。
- 展开日程（40 帧 @14fps ≈ 2.9s，**纯刚体运动，无溶解/淡入/充气**）：
  - `L1 spread(1,12)` 底座铺开成基座；
  - `L2/L5/L4 ground_rise(...)` 壳体 / 冷却塔 / 恒温柱 / 角塔 / 彭宁阱 / 四柱自地底升起；
  - `L3 hinge(14,19,30,"x",90°,(0.5,1,0))` 线圈 / 约束环 / 屏蔽环顶线圈绕铰链翻转到位；
  - `L6 spread(23,35)` 细部铺开；`t≥36` 与静态建筑精灵一致。
- 阵营色：`FoldRenderer` recolor 改为 **team 掩码换色**（`TEAM_SRC` 三档蓝，按 `voxel 亮度/源色亮度` 缩放）——`shade_surface()` 之后精确 RGB 已不存在，旧的精确匹配对 v3.7 三座 rig 会静默不换色。
- 精灵：`render_units_game_sprites.py` ASSETS 追加 `fusion_container / ring_container / antimatter_container`（`kind="fold"`，`foldOf` 指向建筑，category `power`）→ 10 类 60 精灵（+ 被 build 过滤的 vehicle_factory），`building_atlas.png` 3904×2431。
- 游戏补丁 `tools/units_v38_patch.py::apply_v38`（在 `apply_v37` 之后）：`UNFOLD_TYPES` 追加 3 只；`V3_SHORT` / `FOG_R`（5.5 / 4.0 / 5.5）/ `BLD_HP_MAX`（1000 / 500 / 1100）追加；版本 → v3.8 / 3.8.0。
- 规则沿用 v3.6：集装箱落地**不自动展开**，选中按 D（或浮动按钮）才展开；展开完成后 `unfolded=1`、HP 抬升到建筑上限、视野随新建筑生效。
- 动画图集 `build/units_game/unfold_game_atlas.webp`：5 序列 200 帧（yard/printer/fusion/ring/antimatter），4096×7005，q82 ≈ 3.46 MB；`unfold_game_anim_meta.json` 同步 5 条（`frames:200`、`sequences:5`）。
- 游戏 HTML `tactical_grid_v3.html` 9.62 MB（含 3.46 MB webp base64）。

### 20.2 【重要修复】静态建筑精灵整体上移 ~132px（v3.7 遗留）

- **现象**：`render_unfold_game_frames.py` 对 fusion 做 `last==building` 校验失败（`differs by 118313 px`；折叠末帧 y 0..321，静态精灵 y 0..189）。
- **根因**：`UR.render_scene` 渲染 rig 时世界坐标 = **画布坐标 − center**，而 `rig_layout` / `game_fit` 给出的 `fit` 与 `anchor` 都是**画布坐标**（`FoldRenderer.make_item` 也按画布坐标摆位，所以折叠链一致）。`render_rig` 直接把 `UR.load_rig()` 结果丢给 `render_scene`，整张图相对锚点上移 `a_wy·S = (cx+cy)/√2·0.5·S` 像素：4×4 为 132 px（`fusion_plant` / `antimatter_plant`），2×2 的 `confinement_ring` 上移 62 px。表现 = 精灵底边跑到锚点之上（`bottom-anchor_y = -9 / -7 / -4`，正常应 ≈ +123）、顶部被裁 1 行、与占地菱形 / 选中框错位。
- **修复**：`render_units_game_sprites.py::render_rig` 中 `ld["center"] = np.zeros(3)`（归零后渲染与 fit 同处画布坐标系）。修复后 `bottom-anchor_y`：fusion 123 / ring 59 / antimatter 126（yard 123 为基准），`diff px` 从 118313 → 4123（仅剩 1px 部件接缝描边）。**v3.7 的三座能源建筑、以及任何走 `kind="rig"` + `rig_layout` 的建筑都受此 bug 影响，已随 v3.8 一并修正。**
- **校验策略**：`render_unfold_game_frames.py` 的 `first==container` 仍要求逐像素 0 差异；`last==building` 放宽为「alpha 差 ≤ max(4, 0.2% opaque) 且逐像素差 ≤ 8% opaque」——折叠末帧是合并体（单 part，无部件间接缝描边），静态精灵按 part 描边，差的就是那些细线（fusion 4.25% / ring 6.54% / antimatter 3.31%）。

### 20.3 自检（`tools/shot_units_game.py` 第 10 节 + 两处脚本修正）

- 断言 `buildButtons == [construction_yard, printer_factory, fusion_plant, confinement_ring, antimatter_plant, yard_container, printer_container, fusion_container, ring_container, antimatter_container]`，`ver=3.8.0`。
- 第 10 节：三只新箱逐一点 BUILD 面板 → 状态条 `BLUEPRINT · …` → 点图落位 → hp==1000/500/1100、unfolding=False → 等 3.2s 仍不自动展开 → 选中按 D → 1.15s 后 `unfolding=True` → 完成后 `fusion_plant / confinement_ring / antimatter_plant` 且 hp==2200/900/2600、`unfolded=1`。
- 脚本修正：① 第 9 节 `if not b:` 恒真（`b` 是 Playwright browser）导致 API 落位兜底从未生效 → 改 `if not bl:`；② 新增 `point_on_building(pg, uid)` 用 `pickBuildingAt` 在包围盒内找真正命中的点（精灵对位修复后旧的 `cy+0.16h` 会落到脚下空地）。
- 结果：`desktop OK, no console errors` / `mobile OK`。新截图 `shots/units_game_22_energy_containers.png`、`23_energy_unfolding.png`、`24_energy_all_built.png`；对照图 `shots/v38_energy_containers.png`（两旧三新 × 蓝/红/占位）、`shots/v38_energy_unfold_strip.png`（三目标 × 8 关键帧）。
- 复现：`python3 tools/build_units_game.py && python3 tools/shot_units_game.py`（动画帧：`cd concept_ai_v3/units/stack && python3 render_unfold_game_frames.py`）。

## 21. 产品 79「雪暴」聚变导弹车（苏联风格·玻璃大炮型）`tank_p79_rig` — v3 返工（2026-12-25）

> 2026-12-24 首版 · 2026-12-25 v2（导弹同长平躺 + 起竖发射）· **2026-12-25 v3 返工**：用户反馈「① 导弹设计改为简单的，就白色弹体加阵营色弹头，最多弹体上面加一个星；② 导弹车车头中间凹下方便导弹躺，导弹不要架这么高」。
> - **简单导弹**：去掉 v2 发射筒的全部装饰（四条纵向加强肋 / 三道钢箍 / 两道警示环 / 顶部电缆槽 / 「为了祖国」「79」字样 / 整流罩分段环），只留**白色弹体（x18..124, r8.4）+ 朱红阵营色弹头（x126..146，等径段接 5 级 ogive 收尖，x146 钢制引信尖）+ 弹体两侧各一颗红星（x92..98）**；弹体/弹头之间一道钢质分界箍 x124..125；仅弹尾保留钢制尾段（x14..17）与耳轴架（SB_D）。
> - **导弹下沉 + 车头中线凹槽**：弹轴由 z62 降到 **z47.5**（弹体占 y24..39 / z40..55，v2 为 z53..71）；车头驾驶室顶中线切出 **18 宽 × 8 深的鞍形凹槽**（x113..142, y23..40, z39..46，槽底 z38），弹头段直接躺进驾驶室中央，驾驶室顶只剩左右两肩（各宽 9–10 vx）用来放探照灯 / 舱盖 / 机枪 / 天线；槽底两只鞍座垫块（x117..120 / 129..132）+ 导向颊。聚变舱（x64..112）同样中部下凹（主箱顶 z38）成导弹槽、两侧升起成 **铜管肩台**（y14..22 / 41..49, z39..45 + 铜管 z46.4）；散热器拆成 **左右两列侧置百叶堆**（y7..22 / 41..56, z26..50，仍每 4 行 1 行 GLOW 热辉光）夹住导弹。后甲板矮 U 形托架（x46..49，横梁顶 z39）托弹尾。起竖架 / 耳轴随之下沉到 `pivot (16, 31.5, 47.5)`，液压缸矮化。发射仍绕车尾耳轴 0° → −28° → 0° 起竖。主装甲仍为亮色铝蓝 `SB(118,148,172)`。

### 21.1 造型与规模

画布 **148×64×128 vx**（车头朝 +x，y=CY(31.5) 镜像），**12 个零件**，合计 **229,000 体素**（外表面 52,335 surf px）。平躺时全车最高点 z55（弹体顶；v2 为 74），起竖到 −28° 时弹头尖升到 z≈124。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 143×64×54 @ (0,0,0) | (70, 31.5, 0) 静态 | 170,896 | 10×10 五轴轮式底盘（轴 x=20/41/62/86/112）+ 挡泥板（白色冬季识别条 paint_top x131）+ 工具 / 电缆卷盘；**前部焊接驾驶室** x113..140 z29..44（窄观察窗三缝百叶 z34..38、车门缝 / 把手 / 侧窗、侧「79」+ 车首红星、前照灯 / 示廓灯、左侧检修梯；**顶中线切出导弹槽 x113..142 / y23..40 / z39..46**，槽底 z38 + 两只鞍座垫块 x117..120 / 129..132 + 导向颊，槽沿包边铆点；**两肩顶饰**：右肩探照灯 cyl_x(CY+12, z47, r2.3) + 发光镜面 x130 + 舱盖 x131..137；左肩机枪座圈 cyl_z(130, CY−15) + 枪管 x131..139 + 通风帽 x122；两肩短波天线 ×2 到 z52 + 扶手）；**中部铆接聚变舱** x64..112：主箱 z29..38 顶面成槽底（检修盖缝 + 螺栓）、**两侧铜管肩台** y14..22 / 41..49 z39..45（顶 z45 + 铜管 z46.4 x68..108 + 卡箍 x72/88/104）、外侧竖向波纹管 4 列 + 水平铜管、黄黑 hazard 条 z30..31、两侧黄底黑字警示牌「ОПАСНО / ГОРЯЧО」；**左右两列侧置百叶散热器** x54..61：左 y7..22 / 右 y41..56，z26..50，每 4 行 1 行 GLOW 热辉光 + 横向加强带 z44..45 + 侧面横带 z35/46 + 两根波纹软管（y15 / y48）；**矮化尾部起竖架**：基座 rrect x9..26 y15..48 z29..38 + 顶部托座 x11..23 z38..39 + 两侧轴承颊板 y12..17 / 46..51 z38..51 + 台阶顶 z52..53 + 轴承端盖 cyl_y(16,47.5,r3.8) 于 y=11/52 + 起竖液压缸 tube((29,yy,31)→(23,yy,38)) 与活塞杆 (25,yy,35)→(22,yy,40)；后甲板 **矮 U 形托架** x46..49（立柱 z29..36 + 横梁 z37..39 + 左右颊 z40..42）；油桶 x=31（y=CY±15.5, z29..43）、液压控制箱 x36..45、中段甲板检修盖 x37..44；车尾设备柜大红「79」+ 大型液压驻锄 + 两支液压支腿 |
| `wheel_l1`..`wheel_l5` / `wheel_r1`..`wheel_r5` | 21×9×21 @ (10/31/52/76/102, 1 或 54, 0) | (20/41/62/86/112, 5 / 58, 10) · **y** · ±180 | 各 2,958 | 10 只重载越野轮：暗胎 + 24 块胎面块 + 亮铝蓝轮盘（SB / SB_D）+ 钢轮毂 / 中心盖 + 5 颗轮毂螺栓 + 8 个轮盘通风孔（与 v1 相同） |
| `launcher` | 135×40×18 @ (11,12,39) | 父 `hull` · **(16, 31.5, 47.5)** · **y** · **−28..0°**（初始 **0°** 平躺） | 28,524 | **简单导弹**：白色弹体 cyl_x(CY, 47.5, r8.4) x18..124（TUBE_W 228,230,226）+ 钢质分界箍 x124..125（STEEL_D, r8.65）+ **朱红阵营色弹头** x126..131 r8.4 → x132..135 r7.2 → x136..138 r5.6 → x139..141 r4.0 → x142..143 r2.6 → x144..145 r1.6 → x146 引信尖 r0.8 STEEL_L（FACTION 206,66,50, MAT_MATTE）；弹尾钢制尾段 x14..17（r8.7 / 尾板 x14 r7.4 SB_DD / chrome 环 x17 r8.9）；耳轴架 box(11..22, y18..22 / 41..45, z43..52) + 尾部托梁 box(12..21, 23..40, 40..43) + 起竖缸耳座（(20..24, yy±1, 39..41)，yy=CY±4.5）+ 耳轴 cyl_y(16,47.5,r2.5) x2 + 箍 r3.4；**涂装只有一颗星**：STAR7_MASK 7×7 画在 x92..98 / z44..50（两侧各一颗，FACTION） |

### 21.2 概念 → 体素落点与配色（亮色铝蓝）

- **主装甲铝蓝**：`SB(118,148,172)` / `SB_L(148,176,198)` / `SB_D(86,112,136)` / `SB_DD(58,82,102)`；聚变铁箱与尾柜 `RB(100,124,146)` / `RB_D(72,94,114)`；金属 `STEEL(150,158,166)` / `STEEL_D(100,108,116)` / `STEEL_L(202,208,214)`；铜管 `COPPER(178,112,64)` / `COPPER_D(118,70,42)`；弹体白漆 `TUBE_W(228,230,226)`、模板字 / 冬季条 `WHITE_ST(238,240,232)`；散热器热辉光 `GLOW(250,150,64)` emissive；警示条 `AMBER(234,178,56)`；前照灯 `LAMP(250,238,200)` 发光；示廓灯 `RED_EM(240,72,52)` 发光；反应堆警示灯 `AMBER_EM(246,180,60)` 发光。
- **朱红 `FACTION(206,66,50)` 只用于阵营标记**（5 处，均带 `FACTION_LO(150,46,36)` 掉漆）：① **导弹弹头整段（x126..146）**；② **弹体两侧各一颗红星**（STAR7_MASK，x92..98 / z44..50）；③ 驾驶室两侧小号「79」（x118, z32, scale 1，带掉漆）+ 车首正面红星（paint_front, z32）；④ 车尾设备柜大红「79」（x6, z25, scale 2）；⑤ 车体两侧朱红识别条（x32..61, z22..24）。机械件、管线、散热器、起竖架、弹药尾段均无朱红；弹体除一颗星外全白。
- **踩坑（v3）**：① 弹体半径取 8.4、轴线 47.5 时 voxel 实际占据 y24..39 / z40..55（cy=31.5 半格偏移），所以导弹槽宽取 y23..40（18 宽、两侧各留 1 格余量），槽底 z38 + 垫块 z38..39 正好托住弹底 z40；② 原来放在驾驶室顶中线的探照灯 / 舱盖 / 机枪 / 天线都落在被挖空的槽里，必须整体挪到左右两肩（y13..22 / 41..51）；③ 聚变舱原顶部检修盖（z44..45）+ 中央铜歧管（z46.6）正挡在新弹道上 → 主箱压到 z38、两侧改肩台走管；④ 散热器若整体降低会失去体量 → 拆成左右两列百叶堆（中间让出 18 宽的槽）既让弹又能保留 z50 高度；⑤ 驾驶室前窗百叶 paint_front 原 z34..38（5 行）保留在槽底下沿，车首红星 z32..38 保留在两肩前脸；⑥ 后托架不能再用 v2 的高鞍座（横梁 z50..51），改为横梁顶 z39 的矮 U 形托架。
- **动效**：导弹 `−28·(0.5 − 0.5·cos(2πt/8))`（0° → −28° → 0°，负向 = 弹头 +x 端上仰）；10 轮各 14°/帧。

### 21.3 转台动画 `tank_p79_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **719×719**（mp4 偶数化裁成 718×718），S=4.1，PAD=22，pitch 28°，yaw=−32°+3.75°·f；阴影椭圆 58×27（center (4,0,0)），地面环 64·S。产物：`anim/tank_p79_anim.mp4`（718×718 h264，2.69 MB）、`tank_p79_anim_web.mp4`（480，1.20 MB）、`tank_p79_anim.gif`（480，6.45 MB）、`tank_p79_sheet.png`（3×3 分镜 1736×1856，1.47 MB）；透明底精灵 `sprites/tank_p79_sprite.png`（940×664 RGBA，S=5.8，pad 22，yaw −34 / pitch 26，launcher 0.0° 平躺，wheels 18°）。`anim/p79_frames/` 96 帧原始 PNG 入 `.gitignore`。分镜首格标语「左前 3/4（yaw −32°）· 导弹平躺 0°」，其余九格依次标注起竖过程（−4° / −14° / −24° / −28° 发射 / −24° / −14° / −4° / ≈0°）。

### 21.4 交互查看器与校验

`rigs/tank_p79_rig/tank_p79_viewer.html`（0.27 MB，rig + atlas base64 内嵌，title 同旧）：拖拽 / 滚轮 / Turntable / Animate hinges / 12 零件显隐与 launcher + 10 轮共 11 个关节滑块（launcher 范围 −28..0）/ Explode / Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error：`hero`（Scale 5×，yaw −33 / pitch 24，导弹平躺 0°）、`posed`（手动 launcher −28° + 10 轮 16°，Scale 4.2×，yaw −33 / pitch 22）、`exploded`（Explode 72%，Scale 3×，yaw −150 / pitch 30）。`articulate.py --check`：**0 error**，12 条无害 warn（hull thin_part slices [(30,42),(45,52)] 1 + 10 轮 floating_pivot + launcher floating_pivot 8.5）。
- 在线：**app_17mm6y63qut**（v3 release `7723111479743302586` finished）。

### 21.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_p79_rig.py
python3 tools/articulate.py ../rigs/tank_p79_rig/rig.json --check --atlas \
  --preview ../rigs/tank_p79_rig/rig_check.png \
  --html ../rigs/tank_p79_rig/tank_p79_viewer.html \
  --title "产品 79「雪暴」聚变导弹车 · 玻璃大炮型 · PRODUCT 79 SNOWSTORM"
sed -i 's|Math.floor(420 / Math.max(32, maxSpan))|Math.floor(900 / Math.max(32, maxSpan))|' ../rigs/tank_p79_rig/tank_p79_viewer.html
python3 render_p79_anim.py --frames ../anim/p79_frames
python3 assemble_p79_anim.py
python3 make_p79_sprite.py
```

截图：`shots/tank_p79_hero.png`、`_sheet.png`、`_rig_check.png`、`_sprite.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`。

## 22. 阿基米德-7 聚变激光攻城车（欧洲风格·玻璃大炮型）`tank_a7_rig`

> 2026-12-24 · 用户概念：「被装上履带的移动天文台……后部紧凑聚变舱，中前部竖着一座可升降的大型激光发射塔。行军时发射塔折叠收进装甲围壳；作战时塔架升起，两侧展开巨型液冷散热翼板，像一只张开翅膀的精密机械鸟……灰蓝 / 炭黑低对比数码迷彩，标识小而克制……火力极强但被打中就废的玻璃大炮」。按亮色系指令，数码迷彩整体提亮为**铝蓝 / 柔和石板蓝**（与长矛-X 同款 `digital_camo`）。

### 22.1 造型与规模

画布 **148×96×60 vx**（车头朝 +x，y=CY(47.5)），**12 个零件**，合计 **265,362 体素**（外表面 57,824 surf px）。含两片 72×27 的展开式翼板（翼展 y 1..94）。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 128×94×30 @ (2,1,5) | (66, 47.5, 0) 静态 | 204,087 | 低矮多面体履带底盘：车腹 z5..16 + 中层 z13..19 + **楔形上甲 z19..26 逐层前收 2.6 vx / 两侧逐层削角** + 甲板 z27；**全包覆 6 段斜切侧裙**（下角 / 上角斜切、锁扣、螺栓）第 2 段深色名牌板 + 白色模板字「A-7」（x31, z12，`digits_mask gap=0`）；车首近距传感器 pod ×2 + 青色发光点；车尾 **APS 拦截弹箱 ×2**（2×3 弹管口）；后甲板无人机数据链接口（青色点）；**后部扁平聚变舱** x10..44 y22..73 z27..34（顶面液冷散热条纹 CYAN_D/STEEL_D 交替 + 后段磁屏蔽格栅、侧面细红带）；翼板肩部支座 ×6（x30/46/62 两侧 y13..19 / 76..82）；车首甲板 ELITE9 精锐菱形徽（paint_top x90）；**数码迷彩** `digital_camo(hull, seed=7)` 在 AO/shade 之前 |
| `track_l` / `track_r` | 121×10×13 @ (8,4,0) / (8,82,0) | (68, 8.5/86.5, 6) | 各 9,720 | 宽履带（x6..130，zc 6.0，r 5.6/3.8） |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 9×10×9 | (124/12, 8.5/86.5, 6) · **y** · ±180 | 各 450 | 驱动 / 诱导轮 |
| `wing_l` | 72×27×4 @ (24,1,31) | 父 `hull` · (58, 27, 32.5) · **x** · **−78..6°**（初始 **−16°**） | 4,794 | **液冷散热翼板**（由 wing_r 沿 y 镜像）：z31..34，前缘后掠（le = 24+46·t）、前后缘 / 翼尖收薄至 z32..33；铰链耳 + 铰链轴 ×3（x30/46/62）；`digital_camo(seed=21)` 后重画顶面冷却流道（6 条，CYAN_D / STEEL 交替 + 卡箍）、翼尖朱红识别条（y90..91，paint 上下表面）、青色端灯（y92..93 emissive） |
| `wing_r` | 72×27×4 @ (24,68,31) | 父 `hull` · (58, 68, 32.5) · **x** · **−6..78°**（初始 **16°**） | 4,794 | 同上（未镜像） |
| `turret` | 47×40×20 @ (58,28,27) | (82, 47.5, 27) · **z** · ±180 | 16,940 | 低矮多面体炮塔（z27..35 + 上层 35..37）；两侧（y28..30 / 65..67）冷却剂接口 ×2 + 电容检修盖 + 螺栓，炮塔双侧 ELITE9 朱红菱形徽（x82, z27）；**后部超导储能环 2 组**（cyl_x x59..72，铜环 ×3 + x58 CYAN 发光端面）+ 中央激光增益箱（散热鳍）；**相控阵雷达面板** x74..83 z35..37（阵元点阵 STEEL_L / CYAN_D）；激光告警穹顶 ×4；卫通平板；刀形天线 ×2；`digital_camo(seed=33)` 在细节之前 |
| `eo_mast` | 5×6×13 @ (84,45,35) | 父 `turret` · (86, 47.5, 35) · **z** · ±160 | 162 | 升降式光电桅杆：底座 + 杆 z37..43 + 玻璃球罩 z43..45 + CYAN 前向光学窗（x88）+ 钢环 + 顶盖 |
| `optic` | 23×46×21 @ (95,25,32) | 父 `turret` · (100, 47.5, 40.5) · **y** · −20..32 | 13,345 | **巨大光学炮塔**（rrect x96..112 z32..49 + 多边形镜框 x112..116 z33..48，`digital_camo(seed=41)`）：**正面圆形光学窗口** —— STEEL_D 镜框环（r8.4 r_in 7.0）+ **LENS(168,228,250) 发光浅青镜芯 cyl_x r7.0** + **LENS_HOT(232,250,255) 高亮内核 r3.6**（z40.6）；**上下收拢的装甲百叶** z34..35 / 45..46（x112..117，带铰链 cyl_y ×4）；顶部指向环（cyl_z r6.6 r_in 5.4）+ 测距 / 气象传感器（CYAN 顶灯）+ 气象格栅；两侧散热肋（STEEL_D / STEEL_L 交替）+ 冷却快换接口（CYAN_D 芯） |

### 22.2 概念 → 体素落点与配色（亮色铝蓝数码迷彩）

- **数码迷彩**：`CB(126,148,170)` / `CB_L(156,176,196)` / `CB_D(98,116,138)` + `CHAR(70,84,100)` / `CHAR_L(92,106,122)` / `CHAR_D(52,64,78)`；`digital_camo(v, seed, cell=2)` 对 exposed 且非 emissive 体素按 2 vx 块（3D 网格哈希）替换，权重 0.40 / 0.15 / 0.22 / 0.13 / 0.06 / 0.04。**必须在 compute_cavity_ao / shade_surface / bevel_edges 之前调用**；且 `np.nonzero(exposed)` 返回 (z, y, x) 序，网格维度按 (H, L, W) 建。
- **点缀色**：`LENS(168,228,250)` / `LENS_HOT(232,250,255)` 镜芯发光；`CYAN(96,214,224)` 与 `CYAN_D(60,130,140)` 用于端灯 / 流道 / 接口 / 阵元；`COPPER(178,112,64)` 铜环；`STEEL(150,158,168)` 系金属。
- **朱红 `FACTION(206,66,50)` 只用于阵营标记**（4 处小而克制）：① 车首甲板 ELITE9 精锐菱形徽 + 炮塔双侧 ELITE9；② 聚变舱侧面细红带；③ 两片翼板翼尖朱红识别条；④ 首下红条 paint_front。标识字 `WHITE_ST` 「A-7」落在深色名牌板上。
- **踩坑**：① `digital_camo` 初版把网格维度写成 (W,L,H) 导致 IndexError → 按 (z,y,x) 修正；② 「A-7」直接喷在迷彩上 1px 细笔画被亮色迷彩吃掉 → 加深色名牌底板 + 纯白、`gap=0`（15 宽正好放进 18 宽侧裙段）并把锁扣从段尾挪到段头避免遮挡列；③ wing 初版 z27..30 平展几乎被车体挡住 → z31..34 + 初始 16° 上反后成为「张开的翅膀」。
- **动效**：炮塔 26°·sin(2πt/8)；光学炮塔 −2°−10°·cos(2πt/8)；光电桅杆 60°·sin(2πt/3+0.6) 环视；`wing = 16 + 9·sin(2πt/4)`（wing_r = +wing，wing_l = −wing，16°↔25° 张合）；4 个驱动轮 16°/帧。

### 22.3 转台动画 `tank_a7_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **804×804**，S=4.3，PAD=24，pitch 28°，yaw=−32°+3.75°·f；阴影 62×40，地面环 68·S。产物：`anim/tank_a7_anim.mp4`（804×804，3.83 MB）、`tank_a7_anim_web.mp4`（480，1.35 MB）、`tank_a7_anim.gif`（480，6.99 MB）、`tank_a7_sheet.png`（1736×1856，1.65 MB）；透明底精灵 `sprites/tank_a7_sprite.png`（670×1044 RGBA，S=6.3，yaw −34 / pitch 27，emi_gain 1.2）。`anim/a7_frames/` 入 `.gitignore`。

### 22.4 交互查看器与校验

`rigs/tank_a7_rig/tank_a7_viewer.html`（0.22 MB，rig + atlas base64 内嵌）：拖拽 / 滚轮 / Turntable / Animate hinges / 12 零件显隐与 wing_l / wing_r / turret / eo_mast / optic / 4 驱动轮共 9 个关节滑块 / Explode / Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error（hero / posed / exploded 三连截图；hero 用 Scale 4×）。`articulate.py --check`：**0 error**，5 条无害 warn（turret / optic thin_part、wing_l / wing_r / optic floating_pivot）。
- 在线：**app_17mm8bcacth**（release `7722840161478839592` finished）。

### 22.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_a7_rig.py
python3 tools/articulate.py ../rigs/tank_a7_rig/rig.json --check --atlas \
  --preview ../rigs/tank_a7_rig/rig_check.png \
  --html ../rigs/tank_a7_rig/tank_a7_viewer.html \
  --title "阿基米德-7 聚变激光攻城车 · 移动光学炮台 · ARCHIMEDES-7 LASER SIEGE"
sed -i 's|Math.floor(420 / Math.max(32, maxSpan))|Math.floor(900 / Math.max(32, maxSpan))|' ../rigs/tank_a7_rig/tank_a7_viewer.html
python3 render_a7_anim.py --frames ../anim/a7_frames
python3 assemble_a7_anim.py
python3 make_a7_sprite.py
```

截图：`shots/tank_a7_hero.png`、`_sheet.png`、`_rig_check.png`、`_sprite.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`。

---

## 23. 09 式聚变电磁攻城自行炮「铁砧」（东亚风格·玻璃大炮型）`tank_t09_rig` — v3 返工（2026-12-25）

> 2026-12-24 首版 · 2026-12-25 v2（炮台后置到车尾）· **2026-12-25 v3 返工**：用户反馈「电磁自行炮炮基放到车后部，现在太前了」。
> v3 做法：**炮台组（炮架 `turret` + 超长电磁炮 `gun` + 顶部机枪 `aa_*`）坐标一格不动，把整个车体（`hull` / 集装箱聚变舱 `power_module` / 两条履带 / 4 个主动·诱导轮）相对炮台 +x 平移 `SHIFT = 14` vx** —— 等价于炮台再向后挪 14：
> - 炮架 x0..64、超导储能环 x4..20 整体**探出车尾 14 vx**（车尾装甲面在 x≈16）；炮架回转中心 x=32（TPIV 不变）落到车尾悬伸段上；火炮耳轴 x=66 从旧「车长 44% 处」退到 **约车长后 1/3 处**（车体 x16..161，耳轴距车尾 50 vx）。
> - 车尾新加一块 **炮架支承平台**（x3..19, y17..58, z21..26，底缘 taper 1.6 + 加强肋 + 后缘牵引梁 x2..4），承托后悬的炮架并和加长的车体底盘中段融成一体；驻锄 / 撑地支腿 / 尾灯随车体前移 14。
> - 集装箱聚变舱随之在新坐标 x90..108 中部（off (91,17,27)）、驾驶舱 x110..147、车首大倾角装甲到 x158；履带 x20..146（8 对负重轮 x 36/50/64/78/92/106/120/134，前主动轮 x=140、后诱导轮 x=26）。
> - 超长电磁炮完全不变：套筒 x56..76、双轨炮管 x76..252、炮口制退框架 x252..258（车头 x161 → 炮管仍前伸约 97 vx，整车 x0..258 = 画布 260 宽不变）。亮色浅灰绿 `G` 系 + 朱红 `FACTION` 只做阵营标记，均不变。

### 23.1 造型与规模

画布 **260×76×58 vx**（车头朝 +x，y=CY(37.5) 镜像），**12 个零件**，合计 **270,203 体素**（外表面 78,656 surf px）。车体（含平台）x2..162，炮架后悬到 x0，炮口到 x258。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 160×76×40 @ (2,0,0) | (84, 37.5, 0) 静态 | 157,866 | 原 v2 hull（x0..147）整体 +14：方正低矮车体（底盘 z8..19 + 中段 z18..26 + 顶甲板 z26 + 检修盖缝）+ 挡泥板 x20..159 + **8 段分段侧裙**（x26..144，si∈2/5/7 为工具箱，首段朱红块）+ **车首大倾角装甲**（x151 起逐层内收至 x158）+ 拖曳钩 x158..161 + 前照灯 + 首上识别带 + 备用履带板 ×3 + **驾驶舱 x110..147 z26..37**（舱盖 / 潜望镜 / 把手 / 扶手 / 观察窗百叶 / 侧红带 + 白模板「09」）+ 车体两侧外露冷却管 x82..114（铜芯管 x84..110 + 4 卡箍） + 车尾特大液压驻锄（x 15..29 段）+ 尾灯；**新增车尾炮架支承平台**：rrect x3..19 / y17..58 / z21..26（G_D, taper_bottom 1.6）+ 顶板 box(4..18, 19..56, z26) + 加强肋 range(22,56,6) + 螺栓 + 后缘牵引梁 box(2..4, 24..51, 23..25, STEEL_D) |
| `power_module` | 17×42×16 @ (91,17,27) | (99, 37.5, 27) 静态（独立零件，可在查看器单独显隐） | 9,404 | 集装箱式聚变动力舱（中部 x90..108，v2 为 76..94）：rrect 90..108/18..57/z27..39 + 顶盖 91..107/z39..40；顶面扁平散热格栅 + 分隔条 x 94/99/104；两侧快速接口 ×2（xc=95/104）+ 检修盖 + 螺栓；hazard 底条 + 侧朱红带 + 顶面朱红带；4 吊装环；顶部 AMBER_EM 反应堆警示灯（x=104） |
| `track_l` / `track_r` | 129×12×19 @ (19,2,0) / (19,62,0) | (83, 7.5/67.5, 9) | 各 18,000 | 加长双履带 x20..146，zc 9.0，**8 对负重轮**（x=36/50/64/78/92/106/120/134，r4.2） |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 11×12×11 | (140 / 26, 7.5/67.5, 9) · **y** · ±180 | 各 780 | 前主动轮 x=140 / 后诱导轮 x=26 |
| `turret` | 75×43×28 @ (0,16,27) | **(32, 37.5, 27)** · **z** · ±180 | 40,841 | **后置大型低矮炮架 x0..64（v3 后悬 14 vx）**：rrect(0,64,18,57,27,37,r3.0) + 上层 rrect(18,62,21,54,37,41)；两侧 4 组加厚电容机柜（x 2..13 / 15..26 / 28..39 / 41..52）+ 超导储能环 2 组（cyl_x cyc=CY±11, z41, r4.0, x4..20，铜环 6/10/14/18，前青端面 x=3）+ 中部箱 22..32 + **薄防盾 x64..66 z34..48** + 耳轴护套 x62..74 z41..54；顶部周视镜 cyl_z(36, CY−13)、激光测距 46..54、短天线 x56、烟幕 48..52；炮架侧 Star7 朱红星徽（x53, z28）。（坐标与 v2 完全相同，未改脚本） |
| `gun` | 209×27×16 @ (50,24,41) | 父 `turret` · **(66, 37.5, 48)** · **y** · **−16..+4°** | 22,472 | 抬高式超长矩形双轨电磁攻城炮（与 v2 相同）：套筒 rrect x56..76 z41..55（r5.5 + 顶盒 60..72 + 加强肋 range(58,76,5) + 后坐液压筒 52..68 + 顶箱 58..70）；矩形双轨 x76..252 z45..50 + 分段冷却套每 12 vx（80..252）+ 铜加速轨 x78..250 + 芯梁 + 强化连接箍每 24 vx（84..252）+ 朱红环带 ×2（x118..119 / x234..235）+ 炮口制退框架 x252..258；套筒侧白模板字「09」（x61, z42, scale 2） |
| `aa_mount` | 6×8×8 @ (39,44,41) | 父 `turret` · (42, 48.5, 42) · **z** · ±150 | 168 | 顶部机枪架（ax0=42，同 v2） |
| `aa_barrel` | 36×5×4 @ (37,46,45) | 父 `aa_mount` · (42, 48.5, 47) · **y** · −30..25 | 332 | 机枪管（同 v2） |

### 23.2 概念 → 体素落点与配色（亮色浅灰绿）

- **主装甲浅灰绿**：`G(122,134,118)` / `G_L(152,162,146)` / `G_D(92,102,88)` / `G_DD(62,70,60)`；集装箱动力舱 `MOD(134,146,130)` / `MOD_D(100,110,96)` / `MOD_DD(74,82,72)`；金属 `STEEL(150,156,150)` / `STEEL_D(98,104,100)` / `STEEL_L(198,202,196)`；铜轨 / 铜环 `COPPER(172,106,60)`；模板字 `WHITE_ST(238,240,232)`；状态灯 `CYAN_D(60,130,140)` / `AMBER(230,170,54)` / `AMBER_EM(244,178,58)` 发光；`RED_EM(240,72,52)` 尾灯 / 侧灯；`LAMP(250,236,196)` 前照灯。
- **朱红 `FACTION(206,66,50)` 只用于阵营标记**（5 处，v2 同）：① 集装箱聚变舱侧面 + 顶面朱红识别带（hazard 条仍为琥珀色）；② 炮管两道朱红环带（x118..119 / x234..235，绕托梁 z43..52 + 上下轨面）；③ 炮架侧 Star7 朱红星徽（x53, z28）；④ 车首首上朱红识别带（paint_front 2×36）+ 驾驶舱侧沿红细线 x113..143；⑤ 侧裙 / 车尾下装甲红块（x27..30, z11..20）。其余全部亮色浅灰绿 / 钢 / 铜。
- **踩坑 / 实现要点（v3）**：① 没有逐字改 turret / gun / aa 的几十处 x 坐标，而是加了 10 行 `shifted_x(v, dx)`（对 `occ / rgb / emi / mat` 四通道做非环形的 +x 平移）把 hull / power_module / track / sprocket 在 `export_part` 前整体 +14，pivot 的 x 也同步 +SHIFT（hull 84、power_module 99、track 83、sprocket 140/26）—— 炮台组脚本一行未改，天然保持同坐标系的耳轴 / 套筒 / 导轨 / 炮口对位；② 车尾平台必须在 `finish(h)` 之前加，否则新体素没有 AO / 明暗 / 倒角会显得死平 → 先 `h = shifted_x(h, SHIFT)`、在绝对坐标画平台、再 `finish(h)`；③ 平台 x2..19 与车体底盘中段（x16 起）重叠 3 vx 融合成一整块，后悬 14 vx 不会看着悬空；④ 炮架仍在 `z27` 底面，平台顶 z26 正好贴住；⑤ 车体前移到 x161 后，炮口 x258 离车头 97 vx，比 v2 少 12，但仍是车体长约 1.7 倍（炮管 x76..252 = 176 vx）。
- **动效**：炮塔 18°·sin(2πt/8) 扫视；超长炮 −3°−7.5°·cos(2πt/8) 俯仰（落在 −16..+4 内）；机枪座 35°·sin(2πt/3.2+0.5) + 枪管 −12°−6°·sin(2πt/2.4)；4 个驱动轮 16°/帧。

### 23.3 转台动画 `tank_t09_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **902×902**，S=3.1，PAD=22，pitch 28°，yaw=−32°+3.75°·f；阴影 72×26，地面环 78·S。产物：`anim/tank_t09_anim.mp4`（902×902，2.08 MB）、`tank_t09_anim_web.mp4`（480，0.64 MB）、`tank_t09_anim.gif`（480，4.57 MB）、`tank_t09_sheet.png`（3×3 分镜 1736×1856，0.93 MB）；透明底精灵 `sprites/tank_t09_sprite.png`（1311×712 RGBA，S=4.9，pad 22，yaw −34 / pitch 26；静态姿态 turret 10° / gun −6° / aa_mount 26° / aa_barrel −12° / sprockets 20°）。`anim/t09_frames/` 入 `.gitignore`。九格标语沿用 v2：后置炮台 + 超长电磁炮 / 炮架扫视 + 机枪随动 / 中部集装箱聚变舱 + 前部驾驶舱 / 车尾（驻锄 · 后置炮架）/ 右侧 · 炮管越过集装箱顶 / 炮架套筒「09」白模板字 + 星徽 / 驾驶舱侧窗 + 分段侧裙 / 工具箱 / 车首大倾角装甲（识别带 · 炮口框架）。

### 23.4 交互查看器与校验

`rigs/tank_t09_rig/tank_t09_viewer.html`（约 0.21 MB / 219,855 B，rig + atlas base64 内嵌，title 同旧）：拖拽 / 滚轮 / Turntable / Animate hinges / 12 零件显隐与 turret / gun / aa_mount / aa_barrel / 4 驱动轮共 8 个关节滑块（gun 范围 −16..+4）/ Explode（power_module 可独立拆出）/ Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error：`hero`（Scale 4×，yaw −30 / pitch 24，炮台 0°）、`posed`（手动 turret 16° / gun −9° / aa_mount 28° / aa_barrel −14° / sprockets 18°，Scale 3.4×，yaw −24 —— 不直接点 Animate hinges，因 turret 范围 ±180° 动画会取到 −151° 把炮管甩出画面）、`exploded`（Explode 72%，Scale 2.5×，yaw −150 / pitch 30）。`articulate.py --check`：**0 error**，1 条无害 warn（turret thin_part slices [(15,25)]）。
- 在线：**app_17mm88m7unz**（v3 release `7723111431617891294` finished）。

### 23.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_t09_rig.py
python3 tools/articulate.py ../rigs/tank_t09_rig/rig.json --check --atlas \
  --preview ../rigs/tank_t09_rig/rig_check.png \
  --html ../rigs/tank_t09_rig/tank_t09_viewer.html \
  --title "09 式聚变电磁攻城自行炮「铁砧」· 后置炮台 · TYPE 09 ANVIL"
sed -i 's|Math.floor(420 / Math.max(32, maxSpan))|Math.floor(900 / Math.max(32, maxSpan))|' ../rigs/tank_t09_rig/tank_t09_viewer.html
python3 render_t09_anim.py --frames ../anim/t09_frames
python3 assemble_t09_anim.py
python3 make_t09_sprite.py
```

截图：`shots/tank_t09_hero.png`、`_sheet.png`、`_rig_check.png`、`_sprite.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`。

## 24. 产品 490M「铁幕-天启」聚变超重型特种坦克（苏联风格·天启式厚重感）`tank_490m_rig` — 首版（2026-12-25）

> 2026-12-25 首版。按用户收敛要求「各种花里胡哨功能去掉，只保留碾压 + 双炮 + 厚甲 + 防空」：不做雷达 / 探照灯 / 激光测距 / 近防拦截箱 / 烟幕弹 / 电子战天线 / 超导储能环 / 尾部风扇——全车只讲四件事：
> 1. **碾压**：四履带超重型底盘（四条 10 宽履带，x 8..160，8 对负重轮）+ 车首大倾角箭簇首 + 车首低置**推土式破障碾铲**（z5..20 斜刃 x 170→156 逐层后收 + 三条竖向钢加强肋 + 钢切刃 z5）+ 车首下**横贯撞城梁**（x 163..169, y 14..85, z 20..23，前缘铆钉 + 撞角中块）。
> 2. **双炮**：两根**粗短**并列聚变电磁炮 `gun_l` / `gun_r`（各自独立俯仰，耳轴 (116, 41/58, 50)，−12..+5°）——矩形双轨短炮管 x 128..164（13 宽 × 11 高，中央 3 宽导轨槽：铜导轨 + 分段青色辉光），炮衣 x 114..130，每 8 vx 一道重型加强肋（x 134/142/150/158，17×13 截面），炮管上方一对复进液压筒（z 56.3, x 116..146），炮口**巨大制退 / 消焰框架** x 164..176（**17 宽 × 19 高**，上下横梁 + 左右立柱 + 内侧消焰齿 + 前缘亮面 + 顶梁加强脊 + 底梁滑撬），朱红阵营识别环 x 154..155。两炮中缝 4 vx（y 48..50 为中夹块）。
> 3. **厚甲**：宽体「飞碟式」铝蓝装甲壳体（x 4..156, y 3..96，**92 宽**，z 22..36，底缘外扩 taper_bottom 4.2）+ 车体两侧上部**外挂侧护甲板**（z 27..35，6 段 × 12，钢板 + 上缘折边 + 螺栓）+ **分段重型侧裙墙**（z 11..26，11 段 × 14，贴在履带外侧 y 0..2 / 97..99，检视孔 / 排泥口 / 螺栓）+ 前肩 7 列 × 3 行 **ERA 反应装甲砖** + **炮塔正面三块式铁砧复合装甲**（翼块 x 106..121, y 21..34 / 65..79, z 37..58，翼面 4 行 × 3 列 ERA 砖；中夹块 y 48..50；**楔形铁砧眉** z 58..61 由 x126 → x120 逐层前收）+ 铸造巨炮塔厚体（x 44..116, y CY±29 = **58 宽**, z 36..55，顶缘 3.6 收分）+ 尾部装甲尾舱（x 24..52, z 36..51）。
> 4. **防空**：炮塔顶右侧**双管高射机关炮**（`aa_mount` 绕 z 旋转 ±170°，`aa_barrel` 双管可抬到 **−70°** 对空）：回转座 + 摇架 + 两侧弹箱（铜弹链口）+ 防盾 + 双管（散热套筒打孔 / 长枪管 / 喇叭消焰器）+ 准星照门，炮匣/耳轴在 z 61..66。
>
> 另保留的只是「底盘/动力视觉」与识别涂装：尾部两台**装甲锅炉式聚变舱**（x 9..41，左 y 15..41 / 右 y 58..84：RB 锅炉钢圆角壳 + 4 道磁屏蔽箍 + 顶面 8 片散热百叶夹热辉光 GLOW + 外侧铜冷却管与 4 卡箍 + 烟囱（锈色热变色段 + 黑口）+ 琥珀反应堆警示灯 + 车尾黄黑 hazard 条）；车首驾驶员舱（窄观察窗 + 防弹百叶 + 舱盖）；尾部挂架 ×3 块备用履带板；油桶 ×4；工具箱；前肩备用履带板；扶手；拖曳钩；顶甲板铆钉；手写「490M」、褪色红星、格言「为了祖国」、车首红星、车首与碾铲面朱红冬季识别条。

### 24.1 造型与规模

画布 **180×100×76 vx**（车头朝 +x，y=CY(49.5) 镜像），**14 个零件**，合计 **568,153 体素**（外表面 125,798 surf px）。整车 x 0..176、y 0..99、z 1..69：车体 172 长 × 100 宽 × 55 高，炮口到 x=176（车体前缘 x≈170，即炮口仅探出 6 vx —— 「短粗」）。

| 零件 | 尺寸 / 偏移 | pivot · 轴 · limits | 体素 | 说明 |
|---|---|---|---|---|
| `hull` | 172×100×55 @ (0,0,5) | (84, 49.5, 0) 静态 | 365,600 | 车腹托带舱 x 6..162, y 26..73, z 10..23 + 宽体飞碟壳体 + 箭簇首（z 23..36，x 167→153 逐层后收 + 中脊亮线）+ **碾铲**（z 5..20 斜刃 + 切刃 z5 STEEL_L + 竖肋 ×3）+ **撞城梁** + 侧裙墙（11 段）+ 侧护甲板（6 段）+ 前肩 ERA + 驾驶舱（x 130..143, y CY±9, z 36..41）+ 双装甲锅炉 + 烟囱 + 油桶 / 工具箱 / 备用履带板 / 扶手 / 铆钉 + 尾拖曳钩 / 尾灯 + 车首大灯（x 164..165） |
| `track_l_outer` / `track_l_inner` / `track_r_inner` / `track_r_outer` | 156×10×20 @ (7, 2/14/76/88, 1) | (84, 6.5/18.5/80.5/92.5, 10.5) 静态 | 12,760 ×2 外侧 · 19,760 ×2 内侧 | 四条宽履带 x 8..160，zc 10.5，r_out 9.2 / r_in 6.3；内侧两条带 10 个静态负重轮（r 4.7，x 22/36/50/64/78/92/106/120/134/146）；链节明暗 + 抓地齿 + 销孔 |
| `sprocket_front_l` / `sprocket_rear_l` / `sprocket_front_r` / `sprocket_rear_r` | 11×8×12 | (151 / 17, 6.5 / 92.5, 10.5) · **y** · ±180° | 各 640 | 8 齿前主动轮 x=151 / 后诱导轮 x=17（位于外侧履带环内腔），轮毂端面 RED_EM 朱红点 |
| `turret` | 106×60×34 @ (20,20,36) | **(82, 49.5, 36)** · **z** · ±180° | 105,534 | 铸造厚体 + 尾部装甲尾舱 + 正面三块式铁砧（翼 + 中夹块 + 楔形铁砧眉）+ 翼面 ERA 砖（4×3 ×2）+ 车长指挥塔（x 56..70, y CY−22..CY−6, z 55..60，舱盖 + 3 观察缝）+ 装填手舱盖（x 72..84, y CY+2..CY+14）+ 扶手 ×2 + 鞭状天线 ×2（到 z 68 / 62，红点尖）+ 尾舱百叶 ×2 + 尾部挂架（3 块备用履带板）+ 侧面「490M」（x 70..115, z 41..54，FACTION_HI）+ 褪色红星（x 54..64, z 43..53） |
| `gun_l` / `gun_r` | 83×18×21 @ (94,32/50,40) | 父 `turret` · (116, 41.0 / 58.0, 50.0) · **y** · **−12..+5°** | 各 13,640 | 炮尾摇架 x 94..116 + 耳轴端盖 + 复进液压筒 ×2 + 炮衣 x 114..130 + 矩形双轨炮管 x 128..164 + 铜导轨 / 青色辉光 + 加强肋 ×4 + 朱红环 x 154..155 + 炮口制退框架 x 164..176 |
| `aa_mount` | 10×15×16 @ (89,53,50) | 父 `turret` · (94, 60.5, 59.0) · **z** · **±170°** | 1,072 | 防空回转座（cyl_z r3.4 z50..57）+ 立柱 + 摇架（z 61..65）+ 两侧弹箱（z 59..63）+ 耳轴（z 63.5） |
| `aa_barrel` | 45×13×11 @ (89,54,58) | 父 `aa_mount` · (94, 60.5, 63.5) · **y** · **−70..+15°** | 1,067 | 双管炮匣（z 61..66）+ 防盾（x 97..98）+ 双管散热套筒（x 98..110, 开孔）+ 枪管（x 110..130）+ 喇叭消焰器（x 130..134）+ 准星 / 照门 |

### 24.2 概念 → 体素落点与配色（亮色铝蓝 + 朱红只做标记）

- **主装甲铝蓝**：`SB(118,148,172)` / `SB_L(148,176,198)` / `SB_D(86,112,136)` / `SB_DD(58,82,102)`；锅炉钢 `RB(104,128,150)` / `RB_D(76,98,118)`；金属 `STEEL(150,158,166)` / `STEEL_D(100,108,116)` / `STEEL_L(202,208,214)`；铜 `COPPER(176,110,62)`、黄铜 `BRASS(190,164,98)`；锅炉热辉光 `GLOW(250,150,64)` emissive；导轨辉光 `CYAN(92,214,236)` emissive；反应堆警示灯 `AMBER_EM(246,180,60)`、hazard `AMBER(234,178,56)`；前照灯 `LAMP(250,238,200)`；尾灯 / 示廓灯 `RED_EM(240,72,52)`；烟囱热变色段 `RUST(122,68,44)`。
- **朱红 `FACTION(206,66,50)` 只用于阵营标记**：① 侧裙墙三道冬季识别条（x 98/104/110，各 3 宽 13 高）；② 碾铲正面两道竖识别条（y 20..23 / 75..78, z 8..18）；③ 车首红星（paint_front，z 26..36）+ 侧裙红星（x 130..140, z 14..24）；④ 手写编号「490M」：侧裙（x 74..119, z 12..25，FACTION_HI）/ 炮塔侧（x 70..115, z 41..54，FACTION_HI）；⑤ 格言「为了祖国」（侧裙 x 16..61, z 14..25）；⑥ 两根炮管各一道朱红识别环（x 154..155）；⑦ 四个主动/诱导轮轮毂端面朱红点（RED_EM 发光）。其余装甲、锅炉、炮管、碾铲本体无朱红。
- **踩坑 / 实现要点**：
  - 双炮独立零件各占 17 宽（y ±8）的外框，炮心间距只能取 **17**（41 / 58），才能让两套炮口框架（y 33..49 与 50..66 / 镜向对称）不重叠而中缝刚好 0–1 vx；炮管导轨槽宽 3（y yi−1..yi+1），中夹块只能放到 y 48..50，宽了就会和炮衣（y 34..47 / 51..64 的体素）在空间重叠。
  - 炮塔顶一旦加高到 z55，任何「抬头对空」的防空炮都会被铁砧眉（z 58..61）挡住射界 → 防空座整体抬到耳轴 z 63.5、防盾 z 58..68、枪管中心 z 63.5（下沿 62，高于眉顶 61 一格），炮塔旋转 / 俯仰 / 防空任意组合都不穿模。
  - 炮塔加宽到 58 后侧裙的「490M」与红星若放在 x ≤ 52 会被更窄的尾舱（CY±23）截成阶梯 → 星（x 54..64）与编号（x 70..115）全部落在主炮塔体段（x 46..114 外侧 y=20/79），天然同平面。
  - 碾铲斜刃用 `for z in 5..20: xf = int(170 − 0.93·(z−5)); box(xf−3, xf, ...)` 逐层叠出，层间 0.93 的错位保证斜面连续不透光；加强肋在每层 `box(xf, xf+1, ya, yb, z, z)` 再 +1 vx，等于贴在刃面上的三条竖筋。
  - `tank_helpers.track_vol / sprocket_vol` 的 `colors` 字典除 9 个颜色键外还必须带 `MAT_SATIN / MAT_CHROME`（负重轮轮毂用 `c["MAT_CHROME"]`），否则 KeyError。
  - `tank_helpers._GLYPH` 没有「M」→ 本脚本 `mask490()` 在 `_GLYPH` 副本里补 5×7 的 M 字形再 `np.kron` 放大（scale=2 → 「490M」46×14）。
- **动效**：炮塔 ±20°·sin(2πt/8)；双炮同步 −4° − 8°·cos(2πt/8)（−12° 抬起 ↔ +4° 压平）；防空枪座 45°·sin(2πt/2.4+0.4) + 双管 −30° − 25°·sin(2πt/1.6)（−55° ↔ −5°，持续对空扫描）；4 个主动/诱导轮各 14°/帧。

### 24.3 转台动画 `tank_490m_anim`

12 fps × **96 帧 = 8.0 s**，单帧 **882×882**，S=4.0，PAD=22，pitch 28°，yaw=−32°+3.75°·f；阴影椭圆 88×42、地面环 96·S。产物：`anim/tank_490m_anim.mp4`（882×882 h264，3.56 MB）、`tank_490m_anim_web.mp4`（520×520，1.26 MB）、`tank_490m_anim.gif`（480，6.06 MB）、`tank_490m_sheet.png`（3×3 分镜 1736×1856，1.48 MB）；透明底精灵 `sprites/tank_490m_sprite.png`（97 KB，S=4.2，pad 22，yaw −34 / pitch 26，turret 0 / guns 0 / aa −38°）。`anim/490m_frames/` 96 帧原始 PNG 入 `.gitignore`。分镜九格标语见 `assemble_490m_anim.py` 的 `LABEL`（左前 3/4 / 炮塔扫视 + 双炮俯仰 / 尾部双锅炉热辉光 / 车尾尾舱挂架 / 右侧炮管强化肋 + 朱红环 / 炮塔「490M」+ 红星 / 分段侧裙 + ERA + 双管高射炮对空 / 车首碾铲 / 回正循环）。

### 24.4 交互查看器与校验

`rigs/tank_490m_rig/tank_490m_viewer.html`（399 KB，14 parts / 125,798 surf px / 180×100×76，rig + atlas base64 内嵌）：拖拽 / 滚轮 / Turntable / Animate hinges / 14 零件显隐与 9 个关节滑块（sprocket ×4、turret ±180、gun_l / gun_r −12..+5、aa_mount ±170、aa_barrel −70..+15）/ Explode（炮塔连双炮一起抬离车体、四条履带 ×4 轮可分体）/ Slices / Scale / Shadow / Outline / Midnight / Save PNG / Record 360°；生成后已重打 `900/maxSpan` 补丁。Chromium headless 1440×900 验证 0 console error：`hero`（Scale 4.6×，yaw −33 / pitch 24）、`posed`（手动 sprockets 20 / turret 22 / gun_l −10 / gun_r −4 / aa_mount 32 / aa_barrel −55，Scale 4.2×，yaw −28 / pitch 20）、`exploded`（Explode 72%，Scale 2.9×，yaw −150 / pitch 28）。`articulate.py --check`：**0 error**，3 条无害 warn（turret thin_part slices [(17,33)]、aa_barrel thin_part slices [(7,9)]、aa_mount floating_pivot 4.0）。
- 在线：**app_17mnuq25wwp**（首版 release `7723120528588246322` finished）。

### 24.5 复现

```bash
cd concept_ai_v3/units/stack
python3 build_tank_490m_rig.py
python3 tools/articulate.py ../rigs/tank_490m_rig/rig.json --check --atlas \
  --preview ../rigs/tank_490m_rig/rig_check.png \
  --html ../rigs/tank_490m_rig/tank_490m_viewer.html \
  --title "产品 490M「铁幕-天启」聚变超重型特种坦克 · 双联粗短电磁炮 · PRODUCT 490M IRON CURTAIN"
sed -i 's|Math.floor(420 / Math.max(32, maxSpan))|Math.floor(900 / Math.max(32, maxSpan))|' ../rigs/tank_490m_rig/tank_490m_viewer.html
python3 render_490m_anim.py --frames ../anim/490m_frames
python3 assemble_490m_anim.py
python3 make_490m_sprite.py
```

截图：`shots/tank_490m_hero.png`、`_sheet.png`、`_rig_check.png`、`_sprite.png`、`_viewer_hero.png`、`_viewer_posed.png`、`_viewer_exploded.png`。

> **三台「玻璃大炮」统一亮色系说明（2026-12-24）**：P79「雪暴」铝蓝 `SB(118,148,172)`；阿基米德-7 铝蓝数码迷彩 `CB(126,148,170)`；09 式「铁砧」浅灰绿 `G(122,134,118)`。三台朱红阵营标记色 `FACTION(206,66,50)` 一律只用做阵营标记，其余机械件 / 管线 / 散热器 / 储能模块均为亮色装甲同系或金属色。**v2 返工（2026-12-25）**：P79 导弹改为与车同长水平平躺于三只托架、发射绕车尾耳轴 0→−28° 起竖；T09 炮台整体后置、集装箱聚变舱移到车体中部、驾驶舱前移、火炮抬高过顶、履带加长 8 负重轮。两台的亮色系与朱红阵营标记规则不变。
> **环境易错点**：`/tmp` 在本会话中被环境重置清空过一次（工作副本、脚本、渲染帧全部丢失，仅 GitHub 远端 `a87be68` 安全）。此后工作副本固定放在 **`/home/user/work/tank`**（凭据 `/home/user/work/ghcred.sh`，从 `~/.config/gh/hosts.yml` 提取），重要产物及时 commit + push。

> **v3 返工（2026-12-25）**：① 产品 79「雪暴」——导弹改为极简涂装（白色弹体 + 朱红阵营色弹头 + 弹体一颗红星），弹轴 z62→47.5，车头驾驶室与聚变舱中线切出 18 宽鞍形导弹槽，散热器拆左右两列侧置百叶堆，总 229,000 vx、帧 719×719（mp4 718×718，2.69 MB）；② 09 式「铁砧」——炮台组坐标不动、车体（hull / 集装箱聚变舱 / 履带 / 4 轮）整体 +14 前移（`SHIFT=14`，`shifted_x()`），炮架探出车尾 14 vx、车尾加炮架支承平台 x3..19 z21..26，总 270,203 vx、帧 902×902（2.08 MB）。两台在线查看器同 app_id 已复发布（P79 release 7723111479743302586 / T09 release 7723111431617891294）；其余亮色系与「朱红只做阵营标记」规则不变。

> **490M「铁幕-天启」首版（2026-12-25）**：全车做减法——只保留碾压（四履带 + 推土碾铲 + 撞城梁）、双炮（粗短双联电磁炮 + 巨大炮口框架）、厚甲（92 宽飞碟车体 + 侧裙墙 + ERA + 三块式铁砧炮塔）、防空（双管高射炮 aa_mount/aa_barrel）；亮色铝蓝 SB 系 + 朱红只做标记规则同前；在线查看器 app_17mnuq25wwp（release 7723120528588246322 finished），本机截图 `shots/tank_490m_*` 七张，项目目录副本 `tank_490m/`。

> **三台「玻璃大炮」统一亮色系说明（2026-12-24）**：P79「雪暴」铝蓝 `SB(118,148,172)`；阿基米德-7 铝蓝数码迷彩 `CB(126,148,170)`；09 式「铁砧」浅灰绿 `G(122,134,118)`。三台朱红阵营标记色 `FACTION(206,66,50)` 一律只用做阵营标记，其余机械件 / 管线 / 散热器 / 储能模块均为亮色装甲同系或金属色。
> **环境易错点**：`/tmp` 在本会话中被环境重置清空过一次（工作副本、脚本、渲染帧全部丢失，仅 GitHub 远端 `a87be68` 安全）。此后工作副本固定放在 **`/home/user/work/tank`**（凭据 `/home/user/work/ghcred.sh`，从 `~/.config/gh/hosts.yml` 提取），重要产物及时 commit + push。
## 25. v3.9：去「选中格子」+ 集装箱归一为单位 + 3D 打印厂逐层打印运输车（2026-12-25）

用户四点要求：① 不再保留「选中格子」；② 折叠集装箱视为**单位**而非建筑；③ 3D 打印厂能制造**运输车**（按精灵切片逐层打印）；④ 部分集装箱做得太高。

### 25.1 压低折叠集装箱（`stack/fold_unfold.py::SPECS`）

5 只折叠体总高从 30–33 vox 压到 **18–21 vox**（底仍 30×54）：yard 20 / printer 20 / fusion 21 / ring 18 / antimatter 21。重渲 `render_units_game_sprites.py`（32 s，12 types / 72 sprites）与 `render_unfold_game_frames.py`（5 条展开 × 40 帧）；校验：首帧==集装箱精灵 diff 0，末帧==建筑精灵 diff 与 v3.8 相同（fusion 4.25% / ring 6.54% / antimatter 3.31%，1px 部件接缝差）。

### 25.2 运输车单位精灵（`stack/render_units_game_sprites.py`）

新增 `type="transport", kind="unit", rig="vehicle_unit_rig", cells=1, unitS=1.55, unitPad=8`：`unit_layout()` 取体素紧包围盒（fit=bbox，canvas=bbox×S+2·pad，anchor=盖地中心投影），`render_unit()` 渲染 + 描边。**画幅 138×134、anchor [66,100]、topPx 81**（≈1 格宽 117 px 视觉宽度，比折叠集装箱 111 px 略大——满足「集装箱 < 运输车」且不再像 2×2 建筑；最初 unitS=2.6 的 225×218 画幅明显过大，已改）。atlas 3974×2431 → **3904×2431**（meta 3.2.0，12 types / 72 sprites）。

### 25.3 游戏内「逐层打印运输车」动画（`stack/render_printer_game_print.py`，新文件）

- 同一打印时间线（`print_jobs.py::TARGETS["vehicle"]` = `vehicle_unit_rig` 1/2 重采样 40×18×24 vx / 22 层），但相机 = 游戏内契约：yaw45 / pitch30、`fold_unfold.game_fit("printer")`、256×210、anchor (128,145)、pad=0、outline。
- **合并卷**：`_merge(rig)` 得到与静态 `printer_factory_intact.png` 逐像素一致的待机卷（`_zero()` 归零 center）；打印中帧 = 压暗底卷（`_dim_rig()`，跳过 L5_bridge）+ 动态 beam / slider / head / ram / chain / 打印件 / 扫描高亮十字 + 缩放辉光（`k=S/8`）。
- 时间线 162 帧 @12fps → `step=2` 抽帧 **82 帧 @18fps ≈ 4.56 s** → `anim/printer_print_frames/f_00..81.png + frames_meta.json`。
- 已并入 `render_unfold_game_frames.py`：`sequences.printer_factory.print = {frames:82, fps:18, atlasRect:[0,7005,256,210], frameSize:[256,210], cols:8, loop:false, oneShot:true, holdLast:true, target:"transport", targetZh:"运输车"}`；图集 4096×9319 webp（282 帧 / 6 序列），meta version "3.9.0" / kind "fold-unfold+print"。

### 25.4 游戏补丁（`tools/units_v39_patch.py::apply_v39`，挂在 `build_units_game.py` 的 apply_v38 之后）

1. `placeHover(tile)` → `{ hoverBox.visible = false; }`（去「选中格子」高亮）。
2. 右栏：`createBuildList()` 重写 —— 5 座建筑进 `#build-grid`，5 只折叠箱（`*_container`）进 `#vehicle-grid`（`.unit-item`，副标题「NxM · 单位」）；`drawBuildIcons` / `syncBuildPanel` 双 grid；`setTab`/`showDesc`/RA 计数 `#ra-n-build=5`、`#ra-n-vehicle=5`；`DESC.vehicle.b` 说明「集装箱=单位、选中打印厂按 T 打印运输车」。
3. 统计：`buildingStats()` 跳过单位；新 `#ro-units` 行「n · x 箱 · y 车」；BUILDINGS 行不含单位。
4. 选中文案：单位 `UNIT · 集装箱` / `UNIT · 车辆`，打印厂完好时追加「· T 打印运输车」。
5. `pickAnim` 打印分支：`b.printT != null` → `{seq:'print', frame: clamp(floor(el*fps))}`；其余返回 null（静态精灵）。
6. `rebuildBuildings` 隐藏静态层条件加 `|| b.printT != null`（打印中由动画层独占显示打印帧——否则静态精灵盖住打印动画）。
7. `V39_JS`：`v39IsContainer/v39IsUnit/v39Now(=_uNow via __UNITS.holdClock)/v39Seq(=__ANIM.sequences)`；`v39FindTruckSpot`（打印厂周边空地，**优先正面 dc+dr≥w+h-2**，避免被 2×2 画幅遮住）；`v39StartPrint`（键 T 或琥珀色浮动按钮 `#print-btn`）→ 设 `b.printT` → `rebuildBuildings()`；`v39Tick`（每帧）到时长后 `placeBuilding('transport', ...)`（1×1、HP 320、FOG_R 3.0、细血条 64px）；`__UNITS` 扩展 `version 3.9.0 / unitTypes / units() / printStart(uid) / printing() / printSeq()`；`__TACTICAL.V39 = {isUnit, isContainer, printStart}`。
8. 版本 3.9.0，标题 UNITS v3.9。

### 25.5 自检（`tools/shot_units_game.py`，v3.9 新增第 11 节；desktop OK + mobile OK，无 console 错误）

- init：`buildButtons` 5 建筑、`vehicleButtons` 5 集装箱、`ra-n-build/veh = 5/5`、`printSeq = 82 帧 @18fps`、`ver 3.9.0`；落地统计 `0 · 0 CELLS` / `2 · 2 箱 · 0 车`。
- 11a 鼠标划过/点击空地：`hoverBox.visible === false`。
- 11b 建筑栏放打印厂 → 选中：状态 `BUILDING · 3D激光打印工厂 · … · T 打印运输车`，`#print-btn` 显示。
- 11c **时钟冻结定帧**（`__UNITS.hold(__UNITS.holdClock())` 后按 T，再 `hold(th+0.55)` / `hold(th+2.5)`）：早段 seq=print frame 9，中段 frame 44（`left 2.08s`），期间再按 T 不重复触发；`hold(null)` 放行 → 自然播完，`PRINT COMPLETE · 运输车下线 @ col,row`，`transport` HP 320 / unit=true，停在打印厂正面（col ≥ pf.col+2），UNITS 行 `… 1 车`，BUILDINGS 行不含它，选中文案 `UNIT · 车辆`；再点 `#print-btn` 打第二辆 → 两辆不重叠。
- 截图：`units_game_25_printer_selected.png`、`26_printing_early.png`、`26b_printing_early_zoom.png`、`27_printing_mid.png`、`28_printing_zoom.png`、`29_transport_built.png`、`30_printer_truck_zoom.png`。

### 25.6 复现

```bash
cd concept_ai_v3/units/stack
python3 render_units_game_sprites.py            # 12 types / 72 sprites → build/units_game/building_atlas.png
python3 render_printer_game_print.py --out ../anim/printer_print_frames   # 82 帧
python3 render_unfold_game_frames.py            # 5 展开 + print → unfold_game_atlas.webp / meta
cd ../../../.. && python3 tools/build_units_game.py && python3 tools/shot_units_game.py
```

在线：**app_17mkpkqm3fx**（v3.9，`tactical_grid_v3.html` 10.98 MB）。


### 25.7 v3.9.1 归类修正（2026-12-25）：集装箱是建筑，运输车才是载具

用户口径：「集装箱作为建筑，而不是载具，运输车才是」。改动只在 `tools/units_v39_patch.py`（`v39IsUnit(t)` 收紧为 `t === 'transport'`，集装箱走建筑路径）：

- **建筑页签（10 项）**：5 座建筑 + 5 种折叠集装箱（`yard/printer/fusion/ring/antimatter_container`），点选后照旧「落地 → 选中 → D 展开」；建造统计 `BUILDINGS` 重新计入集装箱（开局 2 只建造场箱 = `2 · 32 CELLS`），选中态为 `BUILDING · 建造场·折叠集装箱 · INTACT · RMB 拆除 · D 展开`。
- **载具页签（1 项）**：只列 `运输车 transport`（`1×1 · 车辆`），点击仅切换说明框、不进入放置模式、不出现 BLUEPRINT；仍只能由 3D 打印厂按 T / 浮动按钮逐层打印下线（选中时状态栏 `VEHICLE · 运输车 · INTACT · RMB 拆除`）。
- **统计栏**：`UNITS` 行改名 `VEHICLES`，只显示在役运输车数量（`0 车` / `1 车`）。
- **API**：`__UNITS.unitTypes = ['transport']`、新增 `containerTypes`（5 个折叠箱）、`buildings()` 每项带 `unit`（仅运输车 true）/`container`（折叠箱 true）；版本 `3.9.1`，标题 `UNITS v3.9.1`。
- **自检**：`shot_units_game.py` 断言同步（buildButtons 10 项顺序、vehicleButtons=['transport']、载具页签点击不进入蓝图、开局 `2 · 32 CELLS` + `0 车`、集装箱选中 `BUILDING · …`、运输车 `VEHICLE · 运输车`、`1 车`）；另给 `point_on_building` 前加 `center_on(uid)`（把镜头平移到目标建筑）以消除随机出生点导致建筑落在视口外时真实点击落空。重跑 `EXIT=0`（desktop OK / mobile OK）。
- **在线**：app_17mkpkqm3fx（release `7723177147195559183`，status finished，10.98 MB）。

## 26. v3.10 全单位上打印线：7 台已设计载具进 3D 打印厂（与 v3.9.1 运输车打印线并存）（2026-12-25）

> 需求：「我们至今为止设计的所有单位都应在 3D 打印厂中制造」。与并行推进的 v3.9 / v3.9.1（去格子高亮、集装箱归建筑、打印厂按 T 逐层打印**运输车** 82 帧动画）合并为 **v3.10**：载具页签 = 运输车卡（v3.9.1 保留）+ 7 张已设计载具卡（本线）；后者点卡下单 → 蓝方 `printer_factory` 逐层打印（自下而上扫描显形）→ 在打印厂外第 2 圈「前坪」出厂 → 成为可选中、带血条的单位。
>
> 合并协调：`v39StartPrint`（运输车）在 `__PRINT.busy(uid)` 为真时拒绝接单；坦克下单时 `printers()`/`requestPrint` 把 `b.printT != null`（正在打运输车）视为 BUSY；运输车落位 `v39FindTruckSpot` 走 `bldCanPlaceAt('transport', …)` → 自动遵守坦克的 `UNIT OCCUPIES CELL` / `PRINT APRON RESERVED` 占格；坦克卡按钮设 `_raBound = true`，不交给 v3.9.1 面向 `BLD_TYPES` 的统一悬停绑定；`v39IsUnit` 仍只认 transport，7 台坦克是独立单位层 `__PRINT`（`__UNITS.version = 3.10.0`，标题 `UNITS v3.10`）。

### 26.1 单位 roster（`build/units_game/unit_meta.json` v1.0.0）

| key | 短名 | 全名 | 类别 | 打印耗时 | HP | 精灵 w×h（anchor） |
| --- | --- | --- | --- | --- | --- | --- |
| `p130` | 红色雷暴 | 产品 130「红色雷暴」 | 聚变电磁突击坦克 · 苏联 | 7 s | 950 | 220×144（110,95） |
| `t100` | 100 式 | 100 式主战坦克 | 量产型聚变电磁主战坦克 · 东亚 | 6 s | 850 | 210×140（105,95） |
| `lancex` | 长矛-X | 长矛-X 隐身电磁狙击坦克 | 隐身电磁狙击坦克 · 精锐 | 7 s | 600 | 214×128（107,82） |
| `a7` | 阿基米德-7 | 阿基米德-7 聚变激光攻城车 | 聚变激光攻城车 · 欧洲 · 玻璃大炮 | 9 s | 650 | 222×134（111,84） |
| `p79` | 雪暴 | 产品 79「雪暴」聚变导弹车 | 聚变导弹发射车 · 苏联 · 玻璃大炮 | 8 s | 600 | 207×143（103,103） |
| `t09` | 铁砧 | 09 式「铁砧」电磁攻城自行炮 | 聚变电磁攻城自行炮 · 东亚 · 玻璃大炮 | 7 s | 700 | 289×149（144,121） |
| `490m` | 铁幕-天启 | 产品 490M「铁幕-天启」 | 聚变超重型特种坦克 · 苏联 | 11 s | 1800 | 257×182（128,123） |

- 精灵：`concept_ai_v3/units/stack/render_unit_game_sprites.py` —— 对 7 个 `tank_*_rig` 按 **yaw45 / pitch30 / outline / S=1.32 px/vox**（`PAD=6`）作等距渲染；取景窗改为 **由整型 w/h 反推 fit 并留 0.001 余量**（否则 `ceil(w−0)≈w+1` 会多出 1px，断言 `buf.shape == (h,w)` 直接失败），`ld["center"]` 归零，anchor 取履带接地中心（rig 中心 `cx,cy,0`）。`S=1.8856` 时车宽 2.8–3.2 格会把 2×2 打印厂围死，改 **S=1.32** 后车宽约 1.9–2.3 格。
- 产出：`concept_ai_v3/units/sprites/game_units/unit_<key>.png` ×7；货架打包 `build/units_game/unit_atlas.png`（2048×190，180,779 B）+ `unit_meta.json`（每台 `atlasRect / anchor / localBBox / topPx`）。

### 26.2 游戏补丁 `tools/units_v310_patch.py::apply_v310`（在 `apply_v39`（v3.9.1）之后调用）

- **注入**：`<script>window.__UNIT_META__ = {...}</script>` 与 `<script>window.__UNIT_ATLAS_URL__ = "data:image/png;base64,..."</script>` 插在 `</head>` 前；版本 → 标题 `UNITS v3.10`、`__UNITS.version = '3.10.0'`；`DESC.vehicle` 文案改为「运输车（选中完好的 3D 打印厂按 T 逐层打印，82 帧）+ 7 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造」；文件末尾追加 IIFE `initV39Units()`。
- **单位层**：独立 `InstancedMesh`（`UCAP=128`）+ `ShaderMaterial`，逐实例属性 `aRect / aReveal / aShade / aGlow`；片元 `if (vUv.y > vReveal) discard;` 做「自下而上显形」，前沿 4.5px 青色热亮带 + 扫描纹；depth bias = `0.46 + 0.0006*(c+r)`（建筑为 `BLD_BIAS 0.72` 起算，按同样 `c+r` 递增，所以贴邻处单位必画在前排、但被更靠前的建筑正确遮住）。Sprite basis 用 `_m4` + `CAM_R/CAM_U/CAM_N`，与 `placeBldMatrix` 同法。
- **打印作业**挂在打印机建筑上：`b.printJob = {key, t0, dur, cell}`，`t0 = __UNITS.holdClock()` 时钟（可用 `__UNITS.hold(sec)` 冻结推进，测试靠它逐帧控制），`dur` 取 roster 的 `time`。
  - `requestPrint(key)`：须有蓝方 `printer_factory` 且 `airT == null && unfoldT == null`、该厂空闲、前坪有空位；否则返回 `NO PRINTER` / `BUSY` / `NO SPACE`。
  - `findSpawnCell(b)`：`ringCells` 从打印厂外扩第 2 圈（先 front +row、再 right +col、再 left、最后 back，同侧由近及远）扫到第 6 圈；该格须陆地（非 VOID/WATER/slope/cover/pond）、无建筑 / 单位 / 已订作业，且与已有单位、在打作业格切比雪夫距离 ≥ 2 格。
  - 打印中：单位以 `sc = 0.58 + 0.42*p` 缩放，`reveal = lo + (1-lo)*p`（`lo` 由各精灵 `localBBox[3]` 的最低实体行换算），`glow = 1`；完工后同格转为正式单位（`glow` 0.5s 内衰减到 0），`level` 取该格 `MAP.lvl`。
- **UI**：`createUnitList()` 在 `#vehicle-grid` 保留 v3.9.1 运输车卡、追加 7 个 `.build-item.unit-item.tank-item`（30×30 `canvas.bi-ic` 画 cameo，`<b>短名</b>` + `<i>打印 Ns · HP N</i>`），`#ra-n-vehicle = 8`（1 运输车 + 7 坦克）；悬停/按下更新说明框；点击卡片下单，正在打印的卡片加 `.active`。
- **叠加层**：`#viewport` 内新建 z-index 7 的 `pointer-events:none` canvas `#unit-fx-canvas`，每帧画：打印厂顶 `topY-30` 处 76×5 青色进度条 + 「短名 · 3D 打印 NN%」；每单位 52×4 血条；选中单位白色四角括号 + 「◈ 短名 hp/maxHp」标签（受 `__FOG.state` 控制）。
- **点选**：新增 `pointerdown`：先取 `pickBuildingAt` 与 `pickUnitAt`（按图集 alpha 测试 + 迷雾可见性），比较单位/建筑沿 `CAM_N` 的深度，谁更靠镜头选谁（修过一处：原先无条件让建筑优先，点 490M 时选到了它身后的建造场）；选中单位时清 `bldSelectedUid`，状态栏 `SELECTED · <name> · HP x/y · 打印耗时 Ns · cls`。
- **占格**：包装 `bldCanPlaceAt`：覆盖单位格 → `UNIT OCCUPIES CELL`，覆盖打印前坪预留格 → `PRINT APRON RESERVED`。
- **清场**：包装 `clearAllBuildings` / `restoreBase` / `__MAPGEN.startGame / newMap / importMapJson` + `#ac-map` 点击，并同步 `window.__BUILDINGS` 与 `window.__TACTICAL` 上捕获的旧函数引用（原导出对象持有的是包装前的引用）。
- **主循环**：包装 `animate`：`v39Tick()` → `syncUnitLayer()` → 原 `_anim39(t)` → `drawUnitOverlay()`（try/catch + `console.error`）。
- **调试 API `window.__PRINT`**：`version('1.0.1')`、`busy(uid)`、`roster()`、`request(key)`、`jobs()`、`units()`、`screenOf(uid)`、`pointOf(uid)`、`spawn(key,col,row)`、`clear()`、`sel()`、`select(uid)`、`layerCount()`、`atlasReady()`。

### 26.3 自检 `tools/shot_print_v39.py`

流程：就绪 → 断言 `ver 3.9` / `roster` 7 台 / 7 张卡 / 徽标 7 → 无打印厂 `request('p130')` 得 `NO PRINTER` → 展开蓝方集装箱并建 `printer_factory` → 点开「载具」页签（desc 含「打印厂」）→ 悬停 490M（标题含「铁幕-天启」「P490M」、正文含 1800）→ `hold(499.5)` 点 490M 卡 → job `key=490m, dur=11`、`.active`、状态含 `PRINT ▶` → 再点得 `BUSY` → 推进到 4.4s：`p≈0.445`、`layer==1`、`units==0`（截图 `_26/_26b`）→ 推进到完工：`units==1`、HP 1800、状态含 `PRINTED ✓`（截图 `_27/_27b`）→ 用 `__PRINT.pointOf(uid)` 真实点击选中（`SELECTED · 产品 490M`，截图 `_29`）→ 用打印厂 2×2 覆盖该单位格的 4 个锚点调 `canPlaceAt`，全部 `UNIT OCCUPIES CELL` → 依次 `hold` 打印 `p79 / a7 / t09 / p130 / t100 / lancex` → `units==7, jobs==0, layer==7`（截图 `_28/_28b`）→ `__MAPGEN.newMap({players:2,silent:true})` 后 `units==0, layer==0, jobs==0` → 全程 console error 0；另有 390×844 移动端截图 `_25b`。

- **合并版自检**：`shot_print_v39.py` 适配 v3.10（`ver` 3.10、载具页签 8 张卡 = 运输车 + 7 坦克、badge 8、悬停运输车卡说明不受影响）；`tools/shot_units_game.py`（v3.1–v3.9.1 全量回归）把 `vehicleButtons` / `nVeh` 断言改为 8 项并加 `__PRINT` 就绪检查。
- **本次测试修正**：单位格断言原先只查 `canPlaceAt('printer_factory', u.col, u.row)` 一个锚点，随机地图上单位格相邻格是坡地时会先返回 `SLOPE` —— 改为遍历 4 个能覆盖单位格的 2×2 锚点，要求「至少一个 `UNIT OCCUPIES CELL` 且无一可建」。
- **旧自检回归**：`tools/shot_units_game.py` 版本断言放宽为 `startswith("3.9")`；`point_on_building()` 跳过视口外 / 被 HUD 盖住的点（要求 `elementFromPoint` 是 `#viewport` 内的 canvas），找不到时 `setZoom(9)` 再试（随机地图把反物质发电站放到屏幕边缘时，点击会被 HUD 吞掉）。
- 结果：`desktop OK, no console errors` / `mobile OK`。
- 截图（shots/）：`units_game_25_vehicle_tab.png`、`_25b_vehicle_tab_mobile.png`、`_26_print_mid.png`、`_26b_print_mid_zoom.png`、`_27_print_done.png`、`_27b_print_done_zoom.png`、`_28_all_units.png`、`_28b_all_units_zoom.png`、`_29_unit_selected.png`。
- 复现：
  ```bash
  cd concept_ai_v3/units/stack && python3 render_unit_game_sprites.py     # 精灵 + 图集 + unit_meta.json
  cd /home/user/work/tank && python3 tools/build_units_game.py            # -> tactical_grid_v3.html ~11.24 MB（含单位/建筑/动画图集）
  cd /home/user/work/tank && python3 tools/shot_print_v39.py              # v3.9 自检 + 截图
  ```

## 27. v3.11 尺度校正：3D 打印厂 3×3 格，全部载具 ≈1 格（2026-12-25；与 §28 的 v3.11 生产机制/卡版/聚变 2×2 并行合入同一版本）

> 用户：「3D 打印厂做得 3×3 格子。目前我们所有已做的载具（坦克和车辆统称载具）都不是大型载具，长宽应在 1 格左右。」

### 27.1 打印厂 2×2 → 3×3

- `stack/fold_unfold.py`：`SPECS["printer"]["game"] = dict(S=384/(96√2)=2.8284, w=384)`（原 256 / 1.8856；底菱形 96√2 vox × S = 384 px = 3 格）；`game_fit()` 里 `cell` 由 `4 if w==512 else 2` 改为 `w // 128`（ring 2×2=256 不受影响）。
- `stack/render_units_game_sprites.py`：`printer_factory` 与 `printer_container` 的 `cells` 2→3、tags `2x2`→`3x3`、desc 改「占地 3×3 格」。重渲后：画幅 **384×314**、anchor **(192, 217)**（原 256×210 / (128,145)）；`building_atlas.png` 3896×2535（72 精灵）。
- `stack/render_unfold_game_frames.py`（+ `render_printer_game_print.py` 自动跟随 `game_fit('printer')`）：打印厂展开 40 帧与「逐层打印运输车」**82 帧 @18fps → 384×314 / anchor (192,217)**，首帧 == `printer_factory_intact.png` 逐像素 0 差异；图集 4096×10983，webp q82 **5.71 MB**（原 3.44 MB）；`tactical_grid_v3.html` 12.63 MB。
- 游戏代码零改动：占地/精灵框/血条/选中/落位全部读 `building_meta.json` 的 `size` 与 sprite `anchor/localBBox`，`BUILD` 页签副标题自动变为「3×3 · PROD」，打印厂的落位、前坪出厂圈（按 `b.size` 外扩）、运输车落位都是按尺寸通用计算。

### 27.2 载具 1 格尺度（`render_unit_game_sprites.py`: S 1.32 → 0.66 px/vox）

| key | 旧（S=1.32） | 新（S=0.66） | anchor |
| --- | --- | --- | --- |
| p130 红色雷暴 | 220×144 | 116×78 | (58,51) |
| t100 100 式 | 210×140 | 111×76 | (55,51) |
| lancex 长矛-X | 214×128 | 113×70 | (56,44) |
| a7 阿基米德-7 | 222×134 | 117×73 | (58,45) |
| p79 雪暴 | 207×143 | 110×78 | (55,55) |
| t09 铁砧 | 289×149 | 151×81 | (75,64) |
| 490m 铁幕-天启 | 257×182 | 135×97 | (67,65) |

- 1 格 = 128 atlas px：七台车宽 **110–151 px（0.86–1.18 格）**，铁砧最长 1.18 格、其余 ≈1 格；运输车（1×1 单位，画幅 138×134）不变。`unit_atlas.png` 2048×105（66,195 B）。
- 占位仍是 1×1 格（v3.10 的 `UNITS[].col/row` 单格），血条 52×4、选中四角括号按精灵框缩放，全部跟随 `unit_meta.json` 的 `atlasRect/anchor/localBBox`。

### 27.3 自检

- `tools/shot_print_v39.py`（v3.10 线，`ver` 断言 → 3.11）：`desktop OK, no console errors` / `mobile OK`；`shot_units_game.py`（v3.1–v3.9.1 全量回归，含 3×3 打印厂的落位、`printer_container --D--> printer_factory` 展开、按 T 逐层打印运输车 82 帧、`BUILDINGS 9 · 113 CELLS`）：`desktop OK, no console errors` / `mobile OK`。
- 自检加固：`point_on_building()` 跳过视口外 / 被 HUD 盖住的点（要求 `elementFromPoint` 是 `#viewport` 内 canvas），选中打印厂前先 `center_on(uid)`（打印厂 3×3 后精灵更大，随机落点贴边时点击会被 HUD 吞掉）。
- 截图同上覆写：`units_game_25_vehicle_tab.png`、`_26b_print_mid_zoom.png`、`_27b_print_done_zoom.png`、`_28b_all_units_zoom.png`、`_29_unit_selected.png`、`_25_printer_selected.png`、`_27_printing_mid.png`、`_29_transport_built.png` 等。
- 复现：
  ```bash
  cd concept_ai_v3/units/stack && python3 render_unit_game_sprites.py          # 载具精灵 S=0.66
  cd concept_ai_v3/units/stack && python3 render_units_game_sprites.py         # 建筑/折叠箱精灵（printer 3×3）
  cd concept_ai_v3/units/stack && python3 render_unfold_game_frames.py         # 展开 40 帧 ×5 + 打印 82 帧
  cd /home/user/work/tank && python3 tools/build_units_game.py && python3 tools/shot_print_v39.py && python3 tools/shot_units_game.py
  ```

## 28. v3.11（生产机制 + 卡版 + 聚变 2×2）：只能造集装箱（红警式生产队列 / 建造场旁自动落位 / 等待态）+ 右栏卡片改版 + 聚变电厂 2×2（2026-12-25）

> 用户原话：「现在起，不能直接建造建筑，只能造集装箱，建造建筑集装箱需要时间，就是类似红警的机制。但是建筑的集装箱建造完成之后会自动出现在建造厂周围几个格子的地方（如果周围没有空间放了但是还是有建好了的建筑，则该建筑图标变灰显示“等待”）。右边栏的建筑、载具等图标改为大图标加下方小字名字换行小字价格（目前没做此功能）。请你看看 GitHub。还有，聚变电厂改为 2*2 格」

### 27.1 资产：聚变电厂 4×4 → 2×2
- `concept_ai_v3/units/stack/fold_unfold.py`：`SPECS["fusion"]["game"] = dict(S=1.39, w=256)`（原 `S=2.78, w=512`），`game_fit('fusion')` → 256×164 / anchor (128,100)；`S` 减半后折叠体变小，`fusion` 的 `slots` （L1_base / L2_vessel / L5_cooling / L4_core / L3_coils / L6_details）整体放大 ~1.35×，折叠体 110×77px（与 ring_container 111×76 同量级，< transport 117×105）。
- `render_units_game_sprites.py`：`fusion_plant` / `fusion_container` 的 `cells` 4→2、`S=1.39`、tags `4x4`→`2x2`。重渲 → `build/units_game/building_atlas.png` 3904×1939（12 类 / 72 精灵）、`building_meta.json`。
- `render_unfold_game_frames.py` 重渲 → `unfold_game_atlas.webp` 4096×8509（q82 3875.6KB）、`unfold_game_anim_meta.json`：`fusion` 40 帧 256×164，新 y0=2543（ring 3367 / antimatter 4316 / print 6195）。

### 27.2 游戏补丁 `tools/units_v311_patch.py`（挂在 `tools/build_units_game.py` 的 `apply_v310` 之后）
- **不能直建建筑**：`createBuildList = buildCards`，`#build-grid` 只出 5 张 `.build-item.prod-item`（`data-type`=集装箱、`data-prod`=目标建筑）：建造场箱 12s / 打印厂箱 8s / 聚变站箱 10s / 约束环箱 6s / 反物质箱 14s。点击 = 下单（不进 `buildMode`）。
- **生产队列 `Q = {queue, job, wait}`**（`window.__BUILD` 调试 API：`version / priceTxt / radius / prod() / order(c) / hurry(sec) / tick() / clear() / state()`）：
  - `orderProd(c)`：点正在生产的卡 → 取消；点排队中的卡 → 移出队列；否则 `queue.push(c)` 并在空闲时 `startNext()`。
  - `startNext()`：无 `job/wait` 且有完好的己方（蓝）`construction_yard` 才开工；没有建造场则状态 `HOLD · 没有完好的建造场…`、队列保留。
  - `tick()`（每帧由包装后的 `animate` 调用，时钟用 `__UNITS.holdClock()`）：① `Q.wait` 时每帧 `findSpot` → `deliver`（成功清 wait，失败每 120 帧刷 `WAITING · …建造场周围没有空位…`）；② job 到时：`findSpot` 成功 → `deliver`（`placeBuilding` + `rebuildBuildings` + 状态 `DELIVERED · <箱名> 完工 → @ c,r · 选中后按 D 展开为 <建筑>`），失败 → `Q.wait = c`（卡变灰「等待」，**阻塞队列**）；③ 空闲 → `startNext()`；④ 进行中按 10% 步进刷 `PRODUCING · <箱名> · P% · Xs 后完工 → 自动出现在建造场旁`；⑤ 每帧 `syncCards()`；⑥ 换图/重开（`seed|players|spawns.length` 变化）或 `startGame/restoreBase` 被调用时 `resetProd()`。
  - `findSpot(ctype)`：对己方建造场按圈 `d=1..RMAX`（`RMAX = __BUILD.radius`，clamp 1..8，默认 8）扫 2D 矩形外框（`dr`、`dc` 均从大到小 → 优先正面/屏幕下方，避免被建造场本体遮住），首个 `bldCanPlaceAt(ctype,c,r).ok` 的顶左格即落位点（2×2 箱如约束环箱按圈 1 时整圈放不下，会自动落到圈 2）。
- **右栏卡片改版（CSS `V311_CSS`）**：`#build-grid` 2 列；`.build-item` 竖排居中（`flex-direction:column`）；`canvas.bi-ic` 56×56；`.bi-tx b` 8.5px 可换行的名字（最多 ~2 行）；`em.bi-pr` 7.5px `$ —`（价格占位，表明「未做」）；`.bi-prog` 3px 琥珀进度条 + `.bi-pct` 百分比（active）；右上角 `.bi-q-t`「排队」；`.prod-wait` 整卡灰背景、图标 `grayscale(1)`、`.bi-wait-t`「等待」；`.prod-active` 琥珀描边 + 内发光。载具页签 `decorateVehicleCards()`：8 张卡（运输车 + 7 坦克）同样 56×56 图标 + 隐藏旧副标题 + `$ —`，坦克图标从 `window.__UNIT_ATLAS_URL__` / `window.__UNIT_META__` 的 `sprites.intact.atlasRect` 重绘。
- 版本号 `3.10.0` → `3.11.0`（标题 / `version` / `__UNITS.version`），默认说明改为「建筑只能造集装箱：点卡按时间生产（可排队；再点一次取消），完工后自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。集装箱落地后选中按 D 展开为建筑。」

### 27.3 自检 `tools/shot_units_game.py`（按 v3.11 全量改写）+ 结果
- 新增 helper：`produce(pg, ctype)`（点生产卡 → `__BUILD.hurry(999)` → 等新集装箱自动落位）、`unfold_click(pg, uid, bt)`（真实点击选中 → 断言展开按钮 → D → 断言 unfolding → 等建筑出现）。
- 断言覆盖：5 张生产卡（名 / `$ —` / 56px 图标 / `data-prod`）、没有任何建筑直建卡、聚变电厂与聚变箱 `size == [2,2]`；打印厂箱与被展开的打印厂都在建造场 1–8 格圈内；聚变/约束环/反物质三只能源集装箱「下单 → 免费加速 → 自动落位（HP 1000/500/1100）→ 2.2s 不自展开 → D → 建筑 HP 2200/900/2600 + size 2×2 / 2×2 / 4×4」；**生产队列**：点卡 → `job`、`buildMode == None` → 再点另一张 → `queue=[antimatter_container]` 且卡带 `prod-queued`「排队」→ 再点取消；**等待态**：`__BUILD.radius=2` + 用 1×1 运输车占满建造场外 7×7 环带 → 约束环箱完工后 `wait == 'ring_container'`、卡 `prod-wait`、`.bi-wait-t == '等待'` 可见、状态 `WAITING · …没有空位`、再排打印厂箱被阻塞（`job == None`）→ 腾出一整块 2×2 角空地（拆除 4 辆运输车）→ 约束环箱自动落在该角（HP 500）→ 队列里的打印厂箱开工。
- 截图：`units_game_12a_producing.png`、`_12b_producing_sidebar.png`（40% 进度条侧栏特写）、`_22a_producing_energy.png`、`_22_energy_containers.png`、`_31_prod_queue.png`、`_32_prod_wait.png`、`_32b_prod_wait_sidebar.png`、`_33_wait_resolved.png`；其余沿用旧编号重新出图。

---

---

## 29. v3.11.1 修复：出厂「热亮前沿」残留成车顶白帽（`__UNITS.hold` 时钟回退）

- **现象**（用户反馈截图 `units_game_28b_all_units_zoom.png`）：7 台载具头顶各有一块纯白/亮青的「白帽」，像积雪一样盖在炮塔顶上。
- **根因**：不是精灵本身（`unit_atlas.png` 的 7 张精灵近白像素只有 0.1%–0.9%，p79 的 8.9% 是白色导弹弹体），而是 `units_v310_patch.py` 单位层着色器的**出厂热亮前沿**：
  - `syncUnitLayer()`: `glow = max(0, 1 - (now - u.born) / 0.5)`；`U_FRAG` 用 `vGlow` 做 `mix(col, hotc, hot*vGlow*0.92)`（前沿 4.5 px 热亮带）+ `col += vec3(0.04,0.10,0.13) * vGlow * smoothstep(band*4.5, 0, d)`。
  - 回归自检用 `__UNITS.hold(t)` 定帧（t ≈ 500–611 s）打印全部 7 台 → 每台 `born` 落在定帧时刻；截图前 `hold(null)` 放开时钟后回到墙钟（`performance.now()/1000` ≈ 40 s），于是 `now - born < 0` → `glow = 1 - 负数/0.5` 远大于 1 且**未夹紧** → 加性项爆表截断为纯白，停在精灵最顶几行（`vReveal=1`）→ 就是那顶「白帽」。真实对局走墙钟不会回退，但属于未夹紧的健壮性 bug，且污染了所有交付截图。
- **修复**（`tools/units_v310_patch.py`）：
  1. `syncUnitLayer()`：`if (now < u.born) u.born = now;`（时钟回退时把出生时刻重定基）+ `glow = clamp01(...)`，并记 `u._glow` 供自检；`putInstance()` 写入 `uGlowArr = clamp01(glow)`。
  2. `U_FRAG`：`float vg = clamp(vGlow, 0.0, 1.0)`，热亮项全部改用 `vg`（防御性夹紧，即使属性再异常也不会过曝）。
  3. `animate` 包装里的续帧条件加上 `now < u.born || (u._glow||0) > 0` —— 低帧率（软件渲染 ~1 fps）下也让 0.5 s 衰减跑完一帧归零，不会冻在 glow=1。
  4. `__PRINT.glows()` 调试 API（返回各成品单位当前 `_glow`）。
- **自检**：`tools/shot_print_v39.py` 在出厂截图前先 `hold(null)` 并断言 `glows().every(g => g === 0)`；7 台全出后 `hold(null)` 同样断言 7 个 glow 全 0。结果：`glows after settle: [0]`、`glows after release: [0,0,0,0,0,0,0]`、`desktop OK, no console errors` / `mobile OK`（版本 `UNITS v3.11.1` / `3.11.1` / `__PRINT.version 1.0.2`）。
- 新版 `units_game_28b_all_units_zoom.png`：7 台车顶干净（仅 p79 保留设计内的白色导弹弹体）。

## 30. C-67「卡戎」曲率突击坦克（欧洲 · 无炮塔要塞）`tank_c67_rig` — 首版（2026-12-25）

- **定位**：无炮塔·高车体·全包裹侧裙·战斗要塞式曲率突击坦克（灰蓝/炭黑低对比数码迷彩）。高约 3 m、宽约 5 m、长约 10 m；画布 `W=240, L=100, H=78, CY=49.5`（车体 x 6..174，细长炮管伸出到 x≈235；长:宽 ≈ 2:1）。
- **18 个部件**：`hull`（宽体主壳 x6..172 + 首上大倾角箭簇 + 车首中央凹槽 + 尾部隆起围壳/液冷百叶（冷蓝发光缝）/热迹格栅/两侧定向等离子泄放口 + 4×AMBER 退泡禁区灯 + 左右各 12 段全包侧裙：检修盖·吊装环·青传感器窗·近防拦截口·黄黑示宽条 + 甲板拼缝/模块盖板/炭黑迷彩/防滑脊/前照灯/相控阵/光电窗/卫星碟/鞭天线 + 「C-67」喷字(`text_mask`)+ 渡舟三叉徽 `FERRY_MASK`）、`track_l/r`（全包侧裙下只露底缘）、4×`sprocket_*`、`gun`（车首中央嵌入式电磁炮：炮根护套 + 矩形双轨细长炮管 x160..230，中央导槽 CYAN 分段辉光 + 13 道分段冷却套 + 炭黑磁屏蔽箍 + 炮口制退框 x230..235；pivot (151, CY, 34) 轴 y 俯仰 −6..+12°）、`pod`（可回转扁平任务舱 x101..131：GLASS 光学窗 + CYAN 扫描缝 + 激光测距塔 + 卫星鞭 + APS + 相控阵；pivot (116, CY, 46) 轴 z ±180°）、`ring`（车尾曲率场环：轮毂 + 4 辐条 + 16 段暗蓝线圈（偶段 RING_E 发光）+ 22.5° 分段外装甲环 + 4×AMBER 锁扣；pivot (3.5, CY, 30) 轴 x ±360°）、`buffer_t/b/l/r`（4 象限 11.25° 牺牲式缓冲壳薄瓦环壳，静态）、`anchor_fl/fr/rl/rr`（四角液压锚桩：裙下外露缸柱/法兰/活塞/十字脚盘/斜撑/AMBER 灯；pivot z）。
- **产物**：`rigs/tank_c67_rig/`（rig.json + 每件 slices/normals/emissive/materials + atlas_slices.png(10150×441) + rig_check.png + 自包含 `tank_c67_viewer.html`，已打 `900/maxSpan` 取景补丁、发布为在线 app）；`anim/tank_c67_anim.gif/.mp4/_web.mp4/_sheet.png`（96 帧 12 fps 转台：pod 42° 正弦回转、gun −8..+4° 俯仰、ring 连续旋转、sprocket 步进；九宫格标签已精简防重叠）；`sprites/tank_c67_sprite.png`（600×889）；游戏精灵 `unit_c67.png`（151×103，anchor (75,70)，solid x−70..60 y−65..28 ≈ 1 格）。
- **自检**：`stack/tools/articulate.py rigs/tank_c67_rig/rig.json --check --atlas --preview …` → 2 条无害 warn（hull/pod thin_part）+ 2 条 rest_overlap（track 与 sprocket，可接受）。viewer 由 Playwright 截图 `shots/tank_c67_viewer_{hero,posed,exploded}.png`（Turntable / Animate hinges / Explode 77%）。

## 31. v3.12：血条显隐 + 受击·回血特效 + 细血条 + 左键框选 + 鼠标操作方案（2026-12-25）

- **C-67 接入**：`__PRINT.roster()` 8 台（追加 `c67`：hp 1200、打印 9 s、载具页签 9 张卡 = 运输车 + 8 台）；`render_unit_game_sprites.py` ROSTER 追加 `c67`，`unit_atlas.png` 2048×111（8 台）。
- **血条显隐规则（建筑 + 单位一致）**：平时**隐藏**；`bldSelectedUid` / 选中集合常显直至取消选中；HP 变化（受击/回血）时 `watchHp()` 记录 `_hpShowT` 并把血条**短暂显示 2.4 s**（`HP_SHOW_SEC`）。时钟回拨（`__UNITS.hold` 释放）时 `age<0` 视为已过期，不会卡显。
  - 建筑血条在基座 `v3.6` 独立 IIFE 内（不可跨作用域覆盖）→ v3.12 隐藏其 `hp-canvas`，由 `units_v310_patch.py` 的 `drawBldHpV312()` 在 `unit-fx-canvas`（z-index 7）统一绘制建筑（64/112×6，集装箱 42..64×3）+ 单位血条（**46×2**，更细）。基座 `drawHpBars` 仍每帧运行以维护「D 展开」按钮显隐。
- **受击特效**（`drawHpBarFx`，定帧可复现）：血条抖动（`sin(age*68)` 衰减 0.35 s）+ 闪白（0.26 s）+ **白热残影条**从旧血量宽度按 3 次方缓出收缩到新血量 + 削血位置火花 8 粒 / 冲击环（0.38 s）+ 红色外框 + 飘字 `-N`（0.9 s）。回血：绿色扩散描边 + 横向扫光 + 上升光点 + 飘字 `+N`。
- **鼠标操作方案**：
  - **左键单击单位** = 单选（白色四角括号 + 名称 `◈ 短名 HP/max`）；
  - **左键长按拖拽**（>6 px 判定为拖拽）= 框选：半透明蓝框 + 角标 + 实时“框选 N 台载具”；框内单位 bbox 重叠 ≥30% 或中心落入即选中；主选 = 最后一个；其它选中单位用青蓝括号 `◇`；
  - **Shift + 单击** = 加选 / 再点一次减选（多选时主选标签显示 `+N`）；
  - **Shift + 拖拽** = 追加框选；**左键单击空地** = 取消全部选中（单位 + 建筑）；**Esc** = 取消选中（并沿用退出建造/拆除模式）；**右键** = 原有：取消建造蓝图 / 拆除光标下建筑 / 退出拆除模式；点击建筑 = 选中建筑（血条常显 + 展开按钮）；边缘滚屏 / R 复位 / F 全屏 / 滚轮 = 原有不变；触摸轻点 = 点选/取消。
- **调试 API**：`__PRINT.damage(uid,n)` / `heal(uid,n)` / `bldDamage(uid,n)` / `bldHeal(uid,n)` / `select(uid|null|array)` / `selList()` / `hpDbg()`（各对象 visible/sel/fx 快照）；`__UX = { hpDbg, selList, selCount }`；版本 `UNITS 3.12.0 / __PRINT 1.1.0 / __UX 1.0.0`。
- **自检**：`tools/shot_hpbox.py`（v3.12 全链路）：默认两画布全透明（0 像素）→ 点选单位 2 行×46 px 绿色细血条 → Esc 归零 → 受击@0.10 s 行宽 43 px（35 绿 + 5 暖白残影）×2 行、2.55 s 后归零 → 回血@0.22 s → 建筑受击/2.6 s 隐藏/选中常显/Esc 隐藏 → 拖拽框选 5 台（拖动中 `marquee.drag=true` 截图）→ Shift 减选 5→4 → 点空地全部归零。全部通过，无 console 错误。

## 32. C-67「卡戎」改型（2026-12-25，同一 v3.12 资产线内替换）— 去长炮 / 偏左短机枪 / 加宽 / 砍棱圆角 / 满身杂件

> 用户三连意见依次落地：① 不要那根大炮管 → 改一挺**很短的偏左侧反步兵机枪**；② 车体**更宽一点**；③ **棱砍掉、角砍掉，身上加一些乱七八糟的零件**。

- **加宽（100 → 112 → 再放宽到 124，+24%）**：首轮 +12% 后用户反馈「还是太窄了」→ `L_OUT` 提到 **124**（≈7.4 m : 10 m）。几何仍按旧坐标（`L=100, CY=49.5`）书写，导出前统一经 `widen(v)`（**目标行→源行最近邻取样** `yo=round((yn−61.5)/1.24+49.5)`，只复制行不插值：无空洞；`round(a)+round(99−a)=99` 严格镜像对称）与 `PY(y)=61.5+(y−49.5)·1.24` 换算 pivot；画布 `W=200, L_OUT=124, H=78`。18 个零件全部过 `widen()`；`hull` 尺寸 174×124×59，`track_l/r` 28 宽、ring/buffer 相应成椭圆比例。
- **去电磁炮 → 偏左短反步兵机枪（仍名 `gun`，pivot (150, 36.5, 48) · 轴 y · −8..+10°）**：删掉 A4 电磁炮槽/领圈/压檐/炮管全部几何，首上恢复完整大倾角，只留左侧一个小圆枪座坑 `rrect(144..156, MGY±6.5)` 与四角螺栓（`MGX=150, MGY=CY−17=32.5`，居中线偏左 17 vx；`track_l` 是低 y 侧 = 左舷）。机枪零件 23×19×11 / 1209 vx：回转座+轴、摇架耳轴、深枪钢方机匣（x146..157, z50..54，顶盖 GUNM_L+散热竖槽）、左侧帆布弹箱（CD_D/箱盖+AMBER 余弹灯+BRASS 黄铜弹链跨进机匣）、右侧光电观瞄盒（GLASS+CYAN 镜片）、小枪盾 `rrect(157..158, 25..35, 49..56, r2.6)`（只护机匣正面，右侧让出观瞄视界）、**很短枪管**：x158..166 2×2 口径 CHAR + 气冷套 x159..162 + 制退/消焰器 x165..167（侧泄气槽 + 黑膛孔）——枪口到 x167，仅伸出 ~17 vx（≈1.0 m），无长炮管。
- **砍棱 / 砍角**：① 主壳 `rrect` 圆角 15→22、`taper_bottom 2.2→3.4 / taper_top 1.6→3.0`；首下/首上圆角 10→16、12→15；车尾围壳 `rrect` 11→15、`taper_top 2.2→4.0`；② 新增 `chamfer_plan(v, x0,x1,y0,y1,R)`：对 4 条竖直棱角按平面圆角柱面砍角，`hull` 用 `R=24`（盒 6..174 × 1..98），四角变 ~1.4 m 大圆角，侧裙/包角/前照灯盒/杂件随同一条圆弧收边；锚桩脚盘用 `R=12` 轻削；③ 侧裙上下外缘（z43 / z4 最外排）倒角各退 1 vx；④ 车腹外圈托板 `rrect(8..166, 6..91, 11..17, r10)` 随圆角收边，封住圆角下方空腔不再露黑洞（附带 hull×track 的 rest_overlap warn，均静态件可忽略）。
- **浑身杂乱件（A12，全部在 `finish(h)` 前加、吃同一套 AO/明暗；新增配色 TARP/TARP_D 帆布、WOOD/WOOD_L/WOOD_D 低饱和木色、JERRY/JERRY_D 橄榄油桶）**：
  - 左舷甲板：帆布防水布卷 `cyl_x(17,51,r4.2,x48..72)` + 三道 TARP_D 捆带 + 下垂一角；工具箱+叠放小弹药箱（STEEL_L 锁扣/提手）；**平放备用负重轮**（RUBBER/RUBBER_HI/STEEL 轮毂/亮轴/6 螺栓）；铁锹（木柄+钢锹头）+ 撬棍；单只帆布油桶（提手+桶口）。
  - 右舷甲板：圆木 `cyl_x(87,50,r3.2,x44..70)` + 三道钢带 + 端面亮木芯/年轮；木箱两件（角铁包角+木板缝）；帆布油桶×2 + 固定横带；**电缆盘**（CHAR 缆芯+CD_D 挡盘+轴+SLATE 缠圈+托架+`tube` 拖出粗缆）；叠放弹药箱 + 琥珀标识条；备用履带板 3 片叠放（LINK 链板+RUBBER_HI 胶垫点）。
  - 侧裙上沿：左舷圆木（钢带）+ 长条随车储物箱（提手）+ 铁锹/撬棍；右舷帆布油桶架×2（横梁）+ 侧挂备用履带板×4 + 炭黑胶垫。
  - 围壳：三条软管/电缆 `tube`（左舷→甲板 / 右舷→甲板 / 顶部→右后甲板）+ 围壳顶小油壶（STEEL_D 壶嘴）。
- **产物再生**：`rigs/tank_c67_rig/`（rig.json + 18 件 + atlas_slices.png 10266×541 + rig_check.png + `tank_c67_viewer.html`，标题「超宽车体(124) · 砍棱圆角 · 满身杂件 · 偏左短反步兵机枪」，已打 900/maxSpan 取景补丁；`articulate --check` 0 error / 2 thin_part + 8 rest_overlap warn（原 2 + 新增 hull×track×6，静态重叠无害））；viewer 截图 `shots/tank_c67_viewer_{hero,posed,exploded}.png`（Playwright，0 console error）；`anim/tank_c67_anim.mp4`（992×992 / 4.35 MB）、`_web.mp4`（520 / 1.33 MB）、`.gif`（480 / 6.68 MB）、`tank_c67_sheet.png`（1736×1856；九宫格标签已改「加宽车体 + 偏左短机枪 / 无炮管 + 偏左短反步兵机枪 / 短机枪俯仰」）；`sprites/tank_c67_sprite.png`（639×942 RGBA）；游戏精灵 `unit_c67.png` 147×105 anchor (73,71) solid y[−66,29] x[−68,58]（≈1 格）；`build/units_game/unit_atlas.png` 2048×113（8 台）；`render_unit_game_sprites.py` c67 `desc` 改为「加宽高车体全包侧裙 + 偏左短反步兵机枪 + 车尾曲率场环与缓冲壳」；`tactical_grid_v3.html` 重建（12,236,195 B）。自检：`tools/shot_hpbox.py` 全链通过（v3.12 HP/框选 OK，0 console error）；`tools/shot_print_v39.py` 见日志。

## 33. v3.12.0（2026-12-25）：战争迷雾 1/4 格子格化 + 平滑边界 / 「建筑莫名受伤」根因修复 / 载具页签下单文案澄清

补丁：`tools/units_v312_patch.py::apply_v312`（挂在 `tools/build_units_game.py` 的 `apply_v311` 之后，第 25 步）；版本号 `3.11.1 → 3.12.0`（`__UNITS.version` / `version:` / 标题 `UNITS v3.12.0`）。

### 33.1 战争迷雾 1/4 格细化（A 部分）
- **子格状态机**：`FOG_SUB = 4`，子格网格 `1024×768`（`SUB_N = 786432`，每整格 4×4）。`sub: Uint8Array(SUB_N)` 三态（0 未探索 / 1 已探索记忆 / 2 可见）+ `vis: Uint8Array(SUB_N)`。蓝方建筑视野半径 `FOG_R[type] × 4` 子格圆盘（红方建筑仍不提供视野），`vis?2:min(sub,1)` 记忆规则与 v3.6 相同（离开视野只降到 1，不回清）。
- **平滑送达**（不再是整格硬方块）：`paintTex()` 把 `sub` 映射为 `FOG_SHADE=[0.045,0.40,1.0]` 的 8bit 亮度 → 可分离 `[1,2,1]/4` 模糊一遍 → 写入 `1024×768 RGBA DataTexture`（`LinearFilter` / `ClampToEdge` / `flipY=false`）。地形 + 物件共用的 `shaderMat` 的 VERT 多传世界坐标 `vFogW = (modelMatrix*instanceMatrix*vec4(position,1)).xyz`；FRAG 用 `g = vFogW.xz - vFogW.y*uFogSkew`（`uFogSkew = dir.xz/dir.y`，从 `camera.getWorldDirection` 取）反投影回地面坐标采样雾纹理：`fs = texture2D(uFogTex, fuv).r; sh = mix(vShade, fs, uFogOn)`。即：1/4 格子格 + [1,2,1] 模糊 + 双线性插值三层叠加，圆盘边缘是渐变。
- **小地图同步**：`mmFog` 升为 1024×768 子格 ImageData（可见透明 / 已探索 α150 / 未探索 α255）→ 平滑缩到 512×384 `mmFogLo` → `drawMinimap` 包装里 `imageSmoothingEnabled=true` 叠画。
- **兼容层**：`__FOG.state` 仍是 49152 整格汇总（任一子格 2→2；否则任一 1→1；否则 0），旧断言/血条/拾取/`fogVisible` 不改即可用；新增 `__FOG.sub / SUB / SUB_W / SUB_H / SUB_N / subShadeAt / smooth / tex / texData / on() / reset()`。`__FOG_SHADE__ / __FOG_OBJ_REFRESH__ / __V36_ON_UPGRADE__` 签名不变（建筑/动画/伞/单位层仍 per-instance aShade，取建筑中心子格）。
- **重置**：`startGame` / `newMap` / `importMapJson` 三处的 `FOG.state.fill(0)` 改为 `FOG.reset()`（清 sub/state/vis + 重画纹理与小地图）。
- **自检实测**（`shot_units_game.py` 的 `SUB_JS / sub_fog()`）：
  - 落地：`cnt=[783240,0,3192]`（整格 state 224 可见 → 子格 3192，约 14×）；`mixed=48`（同一整格内 4×4 子格「部分可见」的格数）；`mid=448`（雾纹理中非三档纯值 11/102/255 的插值像素数）；`magFilter=1006(LinearFilter)`、`on=1`。
  - 展开建造场：子格可见 `3192 → 5004`、`mixed=68`、`mid=568`。断言：`cnt[0]>700000`、`cnt[2] > 整格×4`、`mixed>8`、`mid>100`。
  - 新图 4P：子格已重置（`cnt[1]==0`、`mixed>0`）。迷雾记忆（放置/拆除打印厂箱）：`sub1` 可见增加 >100 子格；拆除后子格可见回到原值、新增已探索子格记忆 = 新看到的子格数。能源建筑：`sf3.cnt[2] > 整格×4`。
  - 新截图：`shots/units_game_02b_fog_subcell_boundary.png`（平滑圆形雾边）、`units_game_04_minimap_fog.png`（小地图）。

### 33.2 「建筑莫名受伤」根因与修复（B 部分）
- **结论：代码里没有任何 tick / 计时 / 自毁扣血**。HP 只由 `state` 经 v3.6 的 `initBldHp/syncHp` 重算：`b.state === 'damaged' ? round(0.4·maxHp) : maxHp`。`state` 变 damaged 的入口只有三处：`x/X` 键（`setBuildingState`，仅当前选中那一座）、顶栏 `#ac-state` 与右栏 `#btn-state`（`setAllState`，**全部建筑**）、fusion 调试 API（无 UI 入口）。
- **「莫名掉血」= state 被切 damaged 后的两条传播缺陷（已修）**：
  1. **受损折叠箱展开 → 新建筑一落地就是 damaged / 40% 血**（v3Tick 展开完成块沿用容器原 `b.state`，`__V36_ON_UPGRADE__ → initBldHp` 按 damaged 给 40%）。实测修复前：`ring_container 200/500 → confinement_ring 360/900`、`fusion_container 400/1000 → fusion_plant 880/2200`。**修复**：展开完成时 `b.state = 'intact'` 再走升级钩 → 新建筑恒满血（900/900、1200/1200）。
  2. **`placeBuilding` 默认 `state || bldGlobalState`**；全局 STATE 按钮置 `bldGlobalState='damaged'` 后它粘住，点击放置路径又显式传 `bldGlobalState` → 之后新建的建筑也带伤、集装箱展开也继承 damaged。**修复**：`placeBuilding` 默认 `'intact'`、点击放置传 `'intact'`；`bldGlobalState` 只服务于「全场切换当前建筑」。
  3. 附带：`restoreBase`/换图复位后顶栏 `#ac-state` 文案仍停在 `STATE · DAMAGED`（右栏 `#btn-state` 本来会复位）→ 在 v36 的 `restoreBase` 里同时复位两个按钮文案。
- **自检回归**（`shot_units_game.py` 第 12 节，实测输出）：
  - `12a clean flow intact/full: 9 bad: []` —— 干净流程全程所有建筑必须 `intact` 且 `hp==maxHp`（若存在 tick 误扣会挂）。
  - `12b after x on printer: [('printer_factory', 480, 1200)] others bad: []` —— x 键只切选中那一座，再按 x 复原满血。
  - `12c damaged container: 200/500 → unfolded from damaged: confinement_ring intact 900/900` —— 修复① 回归。
  - `12d` 真实点顶栏 `#ac-state` → `STATE · DAMAGED`，全场 40%；此时 `placeBuilding('printer_container')` 无 state 参数 → `intact 600/600`；展开 → `printer_factory intact 1200/1200`；再点一次 → `STATE · INTACT`，全场复原满血。截图 `shots/units_game_34_v312_state_switch.png`。

### 33.3 载具页签下单 / 3×3 打印厂打印排查（C 部分）
- **结论：链路完好**。`#vehicle-grid` 8 张卡（运输车 `unit-item[data-type=transport]` 只出说明；7 张 `tank-item[data-unit=…]` 逐张绑定 `click → requestPrint(key)`）。v3.11 `buildCards()` 只重建 `#build-grid`，`decorateVehicleCards()` 只改图标/价格不移监听。实测：无打印厂点 7 张坦克卡 → `NO PRINTER`、`jobs=0`、`buildMode=null`；展开建造场 + 放 3×3 打印厂 → 逐台真实点击 → 7 台全部打印出厂（`shot_print_v39.py` EXIT_P=0）；`restoreBase/newMap` 后 8 张卡与事件仍在。
- **真正的问题：文案把「建造场能不能造车」说不清**（用户以为建造场是造车的地方）→ 修订：
  1. `NO PRINTER · 载具只能由 3D 打印厂制造：先在「建筑」页签生产「打印厂箱」，落地后选中按 D 展开为打印厂；建造场不生产载具`
  2. 建筑页签默认说明（3 处）追加：`载具（运输车 / 坦克）只能由 3D 打印厂制造，建造场不生产载具。`
  3. 建造场箱卡悬停说明追加：`建造场仅生产集装箱 / 落位，不制造载具（载具 = 3D 打印厂）。`
- **自检回归**：`shot_units_game.py` 载具页签段 —— 无打印厂时逐张真实点击 7 张坦克卡：`jobs==0 && units==0 && buildMode is None` 且状态栏含「打印厂箱」「建造场不生产载具」；建筑页签默认说明含该句。`shot_print_v39.py` 第 2 段同样点 `p130` 断言拒绝文案。

### 33.4 自检结果（v3.12.0）
- `python3 tools/shot_units_game.py` → `desktop OK, no console errors` / `mobile OK` / `EXIT=0`（含 30.1 / 30.2 / 30.3 新增断言）。
- `python3 tools/shot_print_v39.py` → `EXIT_P=0`、`glows after release: [0,0,0,0,0,0,0]`。

## 34. K-90「雷枷」电磁线圈巨炮（`tank_coilgun_rig`）— 父代理亲自设计（2026-12-25）

### 34.1 设定（方案）
- **代号/名称**：K-90「雷枷」（K-90 THUNDERLOCK · COIL SIEGE GUN）；族系 = 通用重工/苏联重型自行火炮线。
- **定位**：超远程攻城自行线圈炮（玻璃大炮）——车体是「会走的脉冲发电站」，炮是 10 级同轴驱动线圈炮。
  一发入魂、射速极慢（游戏数值建议：打印 12 s · HP 850 · 高单发伤害、长装填）。
- **理论支撑（coilgun / 多级同步感应线圈加速器）**：电枢在身管内被沿程排列的驱动线圈逐级同步感应加速，
  级数越多、加速段越长 → 出膛速度越高。因此造型语言取自加速器本体：
  **炮尾脉冲耦合块（Marx/PFN 脉冲形成网络）→ 复进套筒 → 10 级驱动线圈（外护环 + 内嵌发光衬环 + 级间铜绕组 + 钢卡箍）
  → 炮口聚能环 → 四叉放电爪**；车尾 6 联横置超级电容罐 + 汇流母线（青色环带），对应「脉冲功率源」；
  车尾两角液压驻锄（开火吸后坐），车首行军托架（鞍座）在俯仰 −2° 时仍留间隙不干涉。
- **造型基准**：亮铝蓝主装甲 `AL_B(148,164,182)` / `AL_BL(176,190,206)`；炭黑只做格栅、数字迷彩小块与腔体；
  铜绕组 `GOLD(178,134,70)` 仅出现在级间窄带与炮尾线圈；发光 = 驱动线圈「青 `COIL_E(64,196,244)` / 紫电 `COIL_V(152,104,252)`」隔级交替。
- **阵营色位（可整体换色）**：侧裙中段两段朱红识别条 `FACTION(206,72,60)`（x 42..66 / 108..132, z 30..35）+ 炮架双颊板识别条（x 100..118, z 59..63）。
- **杂件（克制、分主次）**：车尾左甲板备用铜线圈卷、右甲板 2 只冷媒罐（琥珀压环）、帆布卷、木箱、2 只油桶、鞭状天线 ×2、
  车首 2 组备用履带板、甲板扶手杆、前甲板散热格栅、吊装环、检修盖、传感器青色细缝。
- **识别特征（一眼可辨）**：身管 ≈ 132 体素长（车长 176 的 75%），炮口伸出车首 33 体素，四叉爪 + 紫电爪尖；
  炮身 10 道银环夹青/紫辉光带；车尾 6 罐电容阵列；侧裙白字模板「K-90」+ 线圈徽（3 环 + 中心电枢）。

### 34.2 几何 / 零件（`stack/build_tank_coilgun_rig.py`）
- 画布 `212×112×92`；车头朝 +x；`CY=55.5`；履带 `x 12..170, zc 10.5, r_out 10.0 / r_in 7.0`，负重轮 9 只；主动/诱导轮 4 只（x 156 / 24）。
- 主壳体 `rrect(10..176, 5..106, 22..43, r15)` + 首上大倾角（z 30..43 逐层后收）+ 12 段全包侧裙（y 1..4 / 107..110, z 4..41）；
  尾部脉冲电源舱（x 8..64, z 43..52）+ 6 根电容罐（y 27/39/50/61/72/84, z 56, r 4.6）+ 顶母线 ×2 + 尾部 hazard。
- **零件（9）**：`hull`（pivot 96, CY, 0）· `turret`（z 轴 ±180°，pivot 112, CY, 46：座圈转盘 r21.5 + 炮架壳体 + 双耳轴颊板 x 95..123 z 56..71 + 光电盒）·
  `gun`（**y 轴 −2°..+30°**，pivot 106, CY, 62：炮尾 84..110 → 复进套筒 104..116 → 内膛管 104..206 → 10 级线圈 114+8k → 聚能环 194..202 → 四叉爪 202..209）·
  `track_l / track_r` · `sprocket_front_l / sprocket_rear_l / sprocket_front_r / sprocket_rear_r`（y ±180°）。
- 附件产出：`rigs/tank_coilgun_rig/`（rig.json + 每零件 slices/normals/emissive/materials + `tank_coilgun_viewer.html` 自包含 3D 铰接查看器）。

### 34.3 动画 / 精灵
- `stack/render_coilgun_anim.py`（12 fps × 96 帧；yaw0 −34°、pitch 28°、S 4.0）：炮架回转 ±38°（周期 6 s）+ 巨炮俯仰 −2°..+26°（周期 8 s）+ 四轮 14°/帧 + 全辉光呼吸。
- `stack/assemble_coilgun_anim.py` → `anim/tank_coilgun_anim.gif / _anim.mp4 / _anim_web.mp4 / _sheet.png`（帧目录 `anim/coilgun_frames/`）。
- `stack/make_coilgun_sprite.py` → `sprites/tank_coilgun_sprite.png`（RGBA 独立精灵，turret 16° / gun 12°）。
- **进游戏打印线（v3.13.0 已落地）**：`stack/render_unit_game_sprites.py` ROSTER 末尾追加 `coilgun`（第 9 台，紧跟 c67）→ `sprites/game_units/unit_coilgun.png`（141×99，anchor 70,69，S 0.66 与其他载具同尺度）+ `build/units_game/unit_atlas.png`（2048×113，9 台）+ `unit_meta.json`（9 台）→ `tools/build_units_game.py` 第 26 步 `tools/units_v313_patch.py` 只升版本号到 3.13.0 + 静态说明「9 台已设计载具」+ 兜底断言。
  载具页签 10 张卡（运输车 + 9 台），hover 文案：`雷枷 · K-90 THUNDERLOCK` / `电磁线圈攻城巨炮 · 超远程 · 玻璃大炮｜10 级同轴驱动线圈巨炮…打印 12 s · HP 850 · 超远程攻城玻璃大炮。`。

## 35. v3.13.0（2026-12-25）：K-90「雷枷」电磁线圈巨炮（第 9 台载具）接入打印线

- **数据**：`stack/render_unit_game_sprites.py` ROSTER +1（`key="coilgun"`, `short="雷枷"`, `time=12.0`, `hp=850`）；重跑后 `unit_atlas.png` 2048×113、`unit_meta.json` 9 台。
- **补丁**：`tools/units_v313_patch.py::apply_v313`（`build_units_game.py` 第 26 步，叠在 v312 之后）——「8 台已设计载具」→「9 台已设计载具」；`3.12.0 → 3.13.0`（6 处 `UNITS v3.13.0` + `UNITS_API.version` / `U.version` / `window.__UNITS.version`）；断言 coilgun 在 __UNIT_META__ 末尾、time 12.0 / hp 850、atlasRect 不越界、S=0.66。
- **自检更新**：`shot_print_v39.py`（roster 9、items 10、badge 10、hover coilgun 断言、rest 追加 coilgun → units 9 / layer 9 / glows 9×0）；`shot_units_game.py`（vehicleButtons +`tank:coilgun`、nVeh 10、items 10、无打印厂点击 9 张卡、ver 3.13）。
- **冒烟实测**（`.scratch/smoke_v313.py`）：`ver 3.13.0` / roster 9 台（末尾 coilgun 12s·850）/ 页签 10 卡 / `request('coilgun')` ok dur 12 → `PRINTED ✓ 雷枷 · 出厂 @ (211,160) · HP 850`；截图 `shots/units_game_25c_vehicle_tab_10cards_coilgun.png`、`shots/units_game_26c_coilgun_printing.png`。


## 36. v3.14.0（2026-12-26）：2×2 防御建筑「电磁线圈巨炮」（`coilcannon`）+ 折叠集装箱 `coilcannon_container` + 右栏「防御」页签

### 36.1 设定 / rig（`rigs/coilcannon_rig` · `stack/build_coilcannon_rig.py`，父代理设计）
- **定位**：2×2 固定防御建筑 · 电磁线圈攻城炮（超远程 · 慢射速 · 高单发伤害）；不是载具，载具线 K-90「雷枷」保持不动（ROSTER 仍 9 台）。
- **原型**：十字四足基座（4 条 45° 斜支腿 + 驻锄脚盘 + 中心圆形基座）+ 大圆盘齿圈回转座 + 两侧梯形 A 形耳轴颊板 + 粗大分段圆筒身管（后粗前细 + 双室制退器，仰角 ≈38°）+ 侧置储能舱。
- **画布 96×96×78 · 5 层零件**：`L1_base` 77×77×10（off 10,10,0）· `L2_mount` 58×55×39（18,21,8）· `L3_coilgun` 64×23×55（27,37,19；绕耳轴 (48,38) 预仰 38°，4 道青/紫发光线圈箍）· `L4_power` 85×37×19（6,30,8；左右侧储能舱：电容罐 / 百叶 / 电缆）· `L5_details` 69×80×18（14,11,6）。
- **色板**：亮铝蓝 `AL_B` / 炭黑 / 铜绕组 / 青 `COIL_E(64,196,244)` 与紫电 `COIL_V(152,104,252)` 发光 / 阵营色 `BL(47,143,216)` `BL_L` `BL_D`（`team_color.capture` 掩码，红方 / placeholder 变体自动换色）。查看器：`rigs/coilcannon_rig/coilcannon_viewer.html`（自包含 3D 分层查看器）。

### 36.2 折叠体规格（`stack/fold_unfold.py::SPECS["coilcannon"]`）
- `game=dict(S=256/(96√2), w=256)`（同约束环 2×2 契约）；`hot=(64,198,248)`, `accent=(91,224,234)`。
- **slots（按新 rig 重调）**：`L1_base (32,52,4)` · `L2_mount (26,34,5)` · `L4_power (30,34,4)` · `L3_coilgun (30,18,4)` · `L5_details (28,42,2)`（底 32×52 · 总高 19 vox；渲染实测集装箱 bbox ≈ 108×74 px，与约束环箱 111×76 / 聚变箱 110×77 同量级、比运输车小）。
- **sched**：`L1 spread 1–12` · `L2 ground_rise 3–9 / 7–20` · `L4 ground_rise 4–10 / 9–22` · `L3 spread 14–24` · `L5 spread 23–35`（纯部件运动，无溶解/淡入；末帧 == 静态建筑精灵，差异仅部件接缝描边线 3.43%）。
- 实测：t=0 折叠体 → t=8 基座铺开（十字四足底）→ t=16 炮座 / 电源舱升起 → t=24 炮身与细部铺开 → t≥36 整座建筑。

### 36.3 资产（`stack/render_units_game_sprites.py` ASSETS + THEORY、`stack/render_unfold_game_frames.py`）
- 新增 `coilcannon`（kind=rig, rig=`coilcannon_rig`, cells=2, category=`defense`）与 `coilcannon_container`（kind=fold, target=`coilcannon`, foldOf=`coilcannon`）→ 各 6 变体（blue/red/placeholder × intact/damaged）；画布 256×165 anchor (128,101)。
- `sprites/game_units/coilcannon*{_intact,_intact_red,_intact_placeholder,_damaged,_damaged_red,_damaged_placeholder}.png`；`build/units_game/building_atlas.png` 4012×2212；`building_meta.json` **14 types / 84 sprites**。
- 展开动画：`anim/unfold_game_coilcannon_frames/f_00..39.png`（40 帧 @14 fps）；`build/units_game/unfold_game_atlas.webp` **4096×11002**（q82 5284 KB）+ `unfold_game_anim_meta.json` 新增 `coilcannon_container.unfold`（frames 40, atlasRect [0,6715,256,165], unfoldTo `coilcannon`）。

### 36.4 游戏补丁 `tools/units_v314_patch.py`（`build_units_game.py` 第 27 步，叠在 v313 之后）
- 名单：`UNFOLD_TYPES` / `v39IsContainer` / `U.containerTypes` 追加 `coilcannon_container`；`V3_SHORT` → `线圈巨炮` / `线圈巨炮箱`；`FOG_R` → coilcannon 6.0 / 箱 4.5；`BLD_HP_MAX` → **coilcannon 1200 / 箱 600**；isBuilding 名单（2 处）追加 `coilcannon`。
- 生产表 `PROD` 追加 `{ c: 'coilcannon_container', b: 'coilcannon', zh: '线圈巨炮箱', time: 10.0, tab: 'defense' }`（沿用 v3.11 红警式队列：点卡 → 计时 10 s → 完工自动落在建造场周围 1–8 格 → 选中按 D 展开）。
- **右栏「防御」页签**：原来只有 `EMPTY` 占位 → `buildCards()` 把 `tab='defense'` 的卡建到 `#defense-grid`（去 `is-empty`）、`ra-n-defense` 计数、卡片悬停 / 点按说明、`syncCards` / `__BUILD.state()` 覆盖 `#ra-body .prod-item`、`DESC.defense` 与默认说明替换为真实文案、页签点击复位说明；版本号 `3.13.0 → 3.14.0`。

### 36.5 自检 / 冒烟（`.scratch/smoke_v314.py`）
- `ver 3.14.0` · `nBuild 5 / nDef 1 / nVeh 10` · `#build-grid` 5 卡 · `#defense-grid` 1 卡（`coilcannon_container`，canvas 图标已画，`is-empty` 已去）· `prod()` 末项 tab=defense。
- 切防御页签：`desc.t = 防御 · DEFENSE`，`desc.b` 含「电磁线圈巨炮」；悬停卡 → `线圈巨炮箱 · Coil Cannon Fold-Out Bundle` / `生产 10s … 电磁线圈巨炮（2×2）`。
- 真实点卡下单 → `job {c: coilcannon_container, dur: 10}` → hurry → 集装箱落地 `hp 600/600 intact` → `unfoldNow` → `coilcannon hp 1200/1200 intact`；全程无 console/page error。截图：`.scratch/v314_01_defense_tab.png` ~ `v314_04_coilcannon_built.png`（已拷入 `shots/`）。

## 37. v3.16.0（2026-12-26）：9 台载具「逐层打印」帧 + 打印完成「开出」tween

### 37.1 逐层打印帧（`stack/render_tank_print_frames.py`）
- **做法**：直接对 `tank_*_rig` 的合并体素卷按**世界 z 高度**做累计切片：第 k 帧只保留 `z <= th(k)` 的体素（`th(k) = (k+1)/48 * (H+0.01)`），最上面 1.8 层体素（热前沿）染成白→琥珀→暖棕并置 `emi=True`。
- **相机契约**：复用 `render_unit_game_sprites.unit_fit()/S=0.66/PAD` → 画幅与锚点和 `unit_<key>.png` **逐像素对齐**（帧直接铺在单位格上不位移）；末帧 th>H → 无热带、全部体素 → 与静态单位精灵差异仅合并体素的法线/描边细节（0.8%–5%，a7 因多零件叠压 18.9%，目检一致）。
- **输出**：`anim/tank_print_frames/<key>/f_00..47.png`（目检/复现用，入 gitignore）；打包 `build/units_game/print_units_atlas.webp`（**4096×1680**，q76，**784.7 KB**）+ `print_units_meta.json`（`atlas`、`n=48`、`fps=18`、`units[key] = {n, cols:8, rows, w, h, anchor, rect:[x,y,cols,rows]}` → 第 k 帧矩形 = `(x+(k%cols)*w, y+(k//cols)*h, w, h)`）。
- **体积方案**：每帧沿用单位精灵画幅（110–151 × 70–105 px，不是 384×314 的打印机画幅）→ 9 台×48 帧共 4.9 M px → webp 仅 0.78 MB，base64 内嵌 HTML 后 13.20 MB（< 20 MiB deploy 上限）；无需运行时 fetch 子资源。

### 37.2 游戏侧（`tools/units_v316_patch.py`，`build_units_game.py` 第 28 步）
- 注入 `window.__PRINT_FRAMES__` + `window.__PRINT_ATLAS_URL__`（webp base64）。
- 新独立打印帧层 `PL`（`InstancedMesh` + 同一 `U_VERT/U_FRAG`，`PCAP=16`，`renderOrder 902`）与 `pTex`（`flipY=false`、Nearest、无 mipmap）；`pImg.onerror` → `pReady=false` → **自动回退 v3.10 的「静态精灵 + 逐层显形着色器」**（不白屏不报错）。
- `syncUnitLayer()`：打印中（`b.printJob`）→ `printFrameOf(j)`: `k = floor(p*n)`，`putFrame` 用该帧的图集矩形（reveal=1, glow=0, shade=fogShade）→ 记为 `j._pf`；缺 key / 图集未就绪 → 旧路径。
- 新 API：`__PRINT.version = '1.2.0'`、`printLayer()`、`printFramesReady()`、`printFrame()`（`{key,k,n,p,hPct}`）、`driving()`（`{key,from,to,p,t0,dur}`）。

### 37.3 打印完成「开出」tween（同一补丁）
- `v39Tick()` 到点不再 `spawnUnitAt`，改 `startDrive(b, j, cell)`：出口位 = 打印厂中心朝落位格方向约 1.25 格（`k=min(0.6, 1.25/len)`），tween **1.0 s**，`ease-out cubic`；位移中用 `putInstance(..., bump)` 叠 3 次轻微颠簸（`0.09*|sin(3πf)|*(1-0.6f)` 格高）+ 3 个尾尘 `Sprite`（径向渐变 canvas 纹理，`renderOrder 903`，随 tween 落后 q 段出现并淡出）。
- 期间单位不在 `UNITS` 里（绘制在 uMesh 正常槽位，`layerCount` 计入）→ **不可选中 / 不参战 / 不参与建筑避让**；`driveCellTaken` 让开出中的落位格算被占（`jobCellTaken` + `v39Tick.blocked`）；`clearUnits` 清空 `DRIVES`。
- 到点 → `v315DriveTick()` → `spawnUnitAt(key, to)`（位置 / HP / `born=now` glow 衰减 0.5s / 可选中 / 状态栏 `PRINTED ✓ … 出厂 @ (c,r) · HP n` 完全同原逻辑）。
- 状态栏：到点先 `PRINTED ✓ … 打印完成，开出中 → (c,r) · 1.0s`，到格后 `PRINTED ✓ … 出厂 @ (c,r) · HP n`。

### 37.4 自检
- 冒烟（`.scratch/smoke_v316.py`，SMOKE_V316_OK，errs []）：ver 3.16.0 / `__PRINT` 1.2.0 / `printFramesReady()` true / `__PRINT_FRAMES__.units` 9 个 key（顺序 p130,t100,lancex,a7,p79,t09,490m,c67,coilgun）· 490m 打印 p=0.218 → `k=10, hPct=21`；p=0.673 → `k=32, hPct=68`（`printLayer()==1`, `layerCount()==0`）· 完成瞬间 `driving()=[{key:490m, from:[96,56.25], to:[96,58], p:0}]`, units 0 · tween 中点 p=0.45, layer 1, units 0 · 到点 units 1 @ cell hp 1800/1800, `PRINTED ✓ … 出厂 @` · coilgun 打印 p=0.5 → `k=24`，开出中点截图，最终 units 2 台。
- `tools/shot_print_v39.py` 已按新机制更新：`mid` 判定 `printFrame().k∈[17,21]` + `printLayer()==1` + `layerCount()==0`；新增 `mid2`（p≈0.74，k 增长 >10、hPct +15）与「开出」三段（drive start / drive mid p∈(0.3,0.8) 且 `sel is None` / done 落位）；连打 8 台循环每台多等 1.0 s 让 tween 走完；`newMap` 后 `driving()==0`。
- 截图：`shots/units_game_26c_print_mid_67pct.png`、`26d_…_zoom`、`27_print_drive_mid.png`、`27a_…_zoom`、`28_all_units.png` 等。

## 38. v3.16.0（2026-12-26）：电磁线圈巨炮「巴黎大炮」式超长身管重渲（`coilcannon`）

- **rig（父代理重做）**：`L3_coilgun` 改巴黎大炮式超长细身管（炮尾耦合块 x56..80 → 复进套筒 → 中段身管 3 道线圈箍 → 前段细身管 4 道线圈箍 + 分段钢箍 → 双室制退器 x144..152，水平段 102 体素、仰角 45°）；**画布 96×96×78 → 160×96×116**；L1/L2/L4/L5 仍在 96×96 坐标建、导出 x+32 居中（基座中心 80,48）。
  新 bbox/off：L1_base 77×77×10 off[42,10,0] · L2_mount 58×55×39 off[50,21,8] · L4_power 85×37×19 off[38,30,8] · L3_coilgun 82×23×82 off[55,37,13] · L5_details 69×80×18 off[46,11,6]。查看器 `rigs/coilcannon_rig/coilcannon_viewer.html` 已重生成。
- **fold 规格**（`fold_unfold.py::SPECS["coilcannon"]`）：`cx=79.5, cy=47.5`（160 宽画布中点）；slots：`L1_base (32,52,4,0,0,0)` · `L2_mount (26,34,5,0,1,4)` · `L4_power (30,34,4,-1,1,9)` · `L3_coilgun (40,14,5,0,-2,13)`（长杆折叠片 40×14×5 横搭在顶上，不压扁）· `L5_details (28,42,2,0,0,18)`；折叠体总高 **20 vox**（底 32×52），集装箱 bbox 105×77 px 与约束环箱 111×76 同量级。sched 不变（L1 spread 1–12 / L2 3–9,7–20 / L4 4–10,9–22 / L3 14–24 / L5 23–35）。
- **取景留白**：`game=dict(S=256/(96√2), w=256, top_pad=6.0)` → `game_fit` 顶部留白由 1.5px 放宽到 6px（`render_units_game_sprites.rig_layout(..., topPad=6.0)`，`ASSETS["coilcannon"].topPad=6.0`）→ 画布 **256×195**、anchor **(128,130)**，炮口描边不再贴画布上沿（顶行留 5px）。coilcannon / coilcannon_container 同画幅同锚点。
- **重渲**：`render_units_game_sprites.py` → building_atlas **4012×2242**、`building_meta.json` 14 types / 84 sprites（coilcannon localBBox [25,5,218,178]、container [76,80,181,158]）；`render_unfold_game_frames.py` → coilcannon 40 帧 256×195（first==container diff 0、last==building 2.89%）· `unfold_game_atlas.webp` **4096×11152**（q82 **5288 KB**，coilcannon block y0 6715 · 2048×975）· `unfold_game_anim_meta.json` `sequences.coilcannon_container.unfold.atlasRect = [0,6715,256,195]`。
- **游戏**：v314_patch 的 `coilcannon_container` 生产卡 / 防御页签 / `BLD_HP_MAX` 1200·600 / FOG_R 6.0·4.5 全部沿用；精灵锚点/高度由 meta 驱动，新画幅 256×195 自动生效。游戏内实测（smoke_v316）：`placeBuilding('coilcannon')` → hp 1200/1200、screen box ≈ 207×158 px、炮管完整（顶行上方留 ~24px 屏内空间），见 `shots/units_game_39_v316_coilcannon_longbarrel.png`。

## 39. v3.17.0（2026-12-26）：电磁线圈巨炮「古斯塔夫」式重做 —— 162 体素身管一体横贯炮架、前后穿出（`coilcannon`）

- **用户反馈**：「还是不好，建议炮管前后穿出，古斯塔夫巨炮也是我们参照的对象」+ 上传古斯塔夫 3D 打印模型 `004零件.3mf`（总长 112 cm / 炮管 75 cm：炮管横贯炮架、炮尾从炮架后方穿出、粗大炮尾 + 长细身管分段）。
- **新 rig（父代理 `stack/build_coilcannon_rig.py` 重建，`rigs/coilcannon_rig/` + `coilcannon_viewer.html` 已重生成）**：
  - 画布 **W=240, L=96, H=146**；身管一体横贯炮架：**x 66..228 = 162 体素长**（≈基座直径 77 的 2.1 倍）—— 炮尾 x66..108（r12.5，从双颊板后方穿出，金铜绕组带 + 琥珀尾灯 + 顶部青灯条）→ 穿颊滑筒 x106..136（r9.2，过双颊间隙）→ 粗大复进套筒 x134..156（r13.5 + 青发光环）→ 中段 x152..192（r9.2，3 道青/紫线圈箍）→ 前段细身管 x188..220（r4.8，3 道线圈箍 + 钢箍）→ 双室炮口制退器 x218..228（紫电环 + 黑膛）。**仰角 ELEV=36°，耳轴 (120,60)**。
  - L2：A 形双颊板加高到 z20..66（耳轴毂 / 齿弧中心 z=60，琥珀信标移到颊顶 z66..68）；为给后穿出的炮尾让位，后配重 / 发电箱压到 z12..22、后电气柜 z12..23。
  - 各层 bbox/off：L1_base 77×77×10 off[82,10,0] · L2_mount 58×55×61 off[90,21,8] · **L3_coilgun 139×29×108 off[73,34,22]** · L4_power 85×37×19 off[78,30,8] · L5_details 69×80×18 off[86,11,6]；rig center [119.5, 47.5, 0]。
- **fold 规格**（`fold_unfold.py::SPECS["coilcannon"]`）：`cx=119.5, cy=47.5`；slots：`L1_base (32,52,4,0,0,0)` · `L2_mount (26,34,5,0,1,4)` · `L4_power (30,34,4,-1,1,9)` · **`L3_coilgun (42,16,5,0,-2,13)`**（139 长的巨型长杆折叠片横搭在顶上：降采样塞进 42×16 槽，不压扁、不与 L2（高 61）重叠；槽 z 起点 13 > L2 槽顶 4+5=9）· `L5_details (28,42,2,0,0,18)`；折叠体总高 20 vox；**集装箱 bbox 105×79 px**（localBBox [140,112,245,190]，仍是 2×2 同类 ~110×80 量级）。
- **画幅加宽 256 → 384 宽（关键改动）**：新炮横跨 162 体素，256 画幅（=128×2）下 rig 右侧 (X−Y)/√2 ≈ 86.3 vox，超出 camera-x 半宽 67.9 vox 约 18 vox（≈35 px）→ 终帧 15 个不透明像素贴 x=255，**炮口被右边界截断**。改为：
  - `SPECS["coilcannon"]["game"] = dict(S=256/(96√2), w=384, cells=2, top_pad=6.0)`；`game_fit` 里 `cell = g.get("cells", g["w"] // 128)`（宽画幅时 `cells` 单独给，底菱形半高 `half_h = 32*cell` 仍按 2×2 占地 = 64），锚点 x = w/2 = 192。
  - `render_units_game_sprites.rig_layout(rig, S, cells, top_pad, w_px=None)`：`w = int(w_px) if w_px else 128*cells`；`ASSETS["coilcannon"]["wpx"] = 384`；main 断言 `w == int(a.get("wpx") or 128*cell)`。
  - 结果画布 **384×227、anchor (192,163)**：coilcannon localBBox **[89,5,322,210]** → 上留 5 px（炮口描边不截）、左留 89、右留 62、下留 17；横向 span 233 px（256 画幅时 193 px）。`coilcannon_container` 同画幅同锚点（localBBox [140,112,245,190]）。
  - 游戏侧绘制 / 拾取 / `screenOf` / 血条 / 空投降落伞全局都是按 `atlasRect W/H + anchor` 驱动（`_bRight.copy(CAM_R)*W*BLD_S_PX`、`bldScreenOf` 同公式），**无 `W == 128*cells` 假设**，384 宽直接通用；`BLD_S_PX` 不变 → 物理尺度与其它建筑一致，炮管探出 2×2 占地、前后穿出。
- **重渲**：`render_units_game_sprites.py` → `building_atlas.png` **4020×2303**、`building_meta.json` 84 sprites；`render_unfold_game_frames.py` → coilcannon 40 帧 384×227（first==container diff 0、last==building 2.59% / alpha diff 15）· `unfold_game_atlas.webp` **4096×11312**（q82 **5344.7 KB**，coilcannon block y0 6715 = 3072×1135；`unfold_game_anim_meta.json` sequences.coilcannon_container.unfold frameSize [384,227] frames 40）。
- **游戏补丁** `tools/units_v317_patch.py`（`build_units_game.py` 第 29 步）：防御页签说明文案补「v3.17 古斯塔夫式：162 体素身管一体横贯炮架，粗大炮尾从双颊板后方穿出、细长炮口前伸，仰角 36°」；版本号 3.16.0 → 3.17.0（11 处）。`tactical_grid_v3.html` 13.27 MB。
- **自检**（`.scratch/smoke_v317.py` → `SMOKE_V317_OK`）：
  - 版本 3.17.0 / `__PRINT` 1.2.0 / printFramesReady true / atlas 4020×2303 / anim atlas 4096×11312；
  - coilcannon 6 变体 + coilcannon_container 6 变体 **全部 rect [384,227] anchor [192,163] 且 localBBox 四边 ≥4 px 留白**（防截断）；
  - 长炮横向 span 233 px（断言 220..250）；集装箱 bbox 105×78（断言 ≤112×82）；
  - 游戏内 `placeBuilding('coilcannon', 242, 79)` → hp 1200/1200、size [2,2]；`screenOf` box **310.6×183.6 px**（视口 1440×900 内四边都留白 ≥2 px，不被屏幕裁）；截屏 clip 分析：炮口区（右上）亮/饱和像素比例 0.061/0.023、炮尾区（左侧）0.0015/0.026 → **炮口紫电环与炮尾金铜绕组都真画在屏上**；
  - 折叠集装箱 `placeBuilding('coilcannon_container')` hp 600/600 → 定帧 `unfoldNow` → 中段截图（UNFOLDING 状态条）→ 播完 `type == 'coilcannon'`；无 pageerror / console error。
- **截图**：`shots/units_game_45_v317_coilcannon_ingame.png`（游戏内放入：建造场旁整座长炮）、`45b_..._zoom.png`（2× 放大：炮尾金铜绕组 → 颊板 → 复进套筒 → 紫电炮口全程可见）、`45c_..._sheet.png`（intact/container/damaged/container_damaged 四合一）、`46_v317_unfold_mid.png`（展开中段：底座铺开、颊板升起、炮身半举）、`46b_..._unfold_done_zoom.png`（展开完成放大）。
- **回归**：`tools/shot_print_v39.py`（版本断言 bump 到 3.17）与 `tools/shot_units_game.py`（同）在 v3.17 上复跑通过；`history.md` 追加本轮易错点（宽画幅 atlas / 边界 alpha 自检 / 迷雾半径内才能做亮度断言）。

## 40. v3.18.0（2026-12-26）：电磁线圈巨炮「红警2 法国巨炮」式重做 —— 方形装甲大炮塔 + 218 体素细长身管 + 液压俯仰缸 + 开炮后坐（`coilcannon`）

- **用户反馈**：先 4 点「炮管再长一点；炮台和基座要差不多大；这么长的炮台该用液压杆；炮台可旋转、炮俯仰角可调」（参照红警2 法国巨炮 Grand Cannon），预览后又追加「**炮管细一点，大胆一点，长一点**」+「**增加开炮效果，开炮时炮管整体因后坐力后移**」。本版全部并入 v3.18.0（无 3.18.1）。
- **最终 rig（父代理 `stack/build_coilcannon_rig.py` 重建；`rigs/coilcannon_rig/rig.json` 3,064 B + `coilcannon_viewer.html` 475,854 B，标题「电磁线圈巨炮 · 法国巨炮式长身管 · 3D 分层查看器（可回转/俯仰/开炮后坐）」）**：
  - 画布 **W=344, L=96, H=176**、center **[171.5, 47.5, 0]**；导出 XOFF=124，PIVX=172 / PIVZ=60 / ELEV=36°。
  - **L1_base** 77×77×10 off[134,10,0]；**L2_mount** 79×73×72 off[130,12,8]，枢轴 `[172, 47.5, 12]` axis `z` limits ±180°（炮塔回转 360°）；**L3_coilgun** 185×51×141 off[129,23,25]，枢轴 `[172, 48, 60]` axis `y` limits −14..+16（世界 22°..52°），`parent = "L2_mount"`（随炮塔转）；**L4_power** 89×81×16 off[128,6,6]；**L5_details** 87×91×16 off[129,5,8]。
  - 方形 72×72 装甲炮塔 + 扇形护甲 mantlet fan + 后坐凹槽 + 铆钉/装甲缝 + 阵营蓝腰带；L4 四向电容储能舱（不随炮塔转）；L5 南侧控制柜 / 电枢弹箱 ×2 / 储能舱顶琥珀灯 ×8 / 线缆。
  - **细长身管**：x **124..342 = 218 体素长**（≈ 基座直径 2.84 倍；炮尾从炮塔后方穿出 48、炮口前伸 170）；半径：炮尾 r11 · 穿颚滑筒 r10.5 · 复进套筒 r12 · 中段 r7.2 · 前段 r3.8 · 制退器 r6.2；线圈箍中段 3（x 230/246/264）+ 前段 4（x 284/296/308/318）青/紫交替；双液压俯仰缸 (x≈196, y=27/69, z=46) → 中段耳 (x≈214, y=27/69, z≈90.6)。
- **fold 规格**（`stack/fold_unfold.py::SPECS["coilcannon"]`）：`cx=171.5, cy=47.5`；`game=dict(S=256/(96√2), w=448, cells=2, top_pad=6.0)` → **448×251、anchor (224,187)**（384 宽下新炮口右缘 −1.3 px 必截 → 加宽到 448；`cells=2` + `rig_layout(w_px)` + `ASSETS.wpx` 三处同步）。
  - slots：`L1_base (32,52,4,0,0,0)` · `L2_mount (30,40,6,0,1,4)` · `L4_power (28,36,3,0,1,10)` · `L3_coilgun (44,16,5,0,-2,13)`（185×51×141 的长细炮身折算成横搭在顶上的 44×16×5 折叠片，不压扁长杆，不与 L2 槽穿插）· `L5_details (22,30,2,0,1,18)`；折叠体总高 **20 vox**、footprint 44×52 → **集装箱 bbox 105×70 px**（localBBox [172,144,277,214]，2×2 同类 ~110×80 量级）。
  - L4/L5 取 3 / 2 厚 + 内缩（28×36 / 22×30）：避免稀疏源体重采样成薄片时顶部出现浮空碎点（4 厚 + 26×38×2 时顶部浮 15 px → 改后 4 px）。
  - sched 不变：L1 spread 1–12 · L2 ground_rise 3–9 / 7–20 · L4 4–10 / 9–22 · L3 spread 14–24 · L5 23–35。带 pivot 的件在 fold/静态精灵里仍按 initialAngle 0 静止位姿渲染（`unit_render.load_rig` 不读 pivot/axis/limits/parent/slide）。
- **开炮后坐（`slide` + `fx`，`rig_viewer.html` 通用能力，任意 rig 可复用）**：
  - 部件带 `slide: [dx,dy,dz]` → `p.slideK ∈ [0,1]` 沿向量平移（先随 parent 旋转再平移）；本 rig 只有 L3_coilgun：`slide = [-17.798, 0, -12.931]`（沿炮轴向后 22 体素 = 22·[0.809, 0, 0.588] 的反向）。
  - rig 顶层 `fx = {axis:"slide", recoil:22, dir:[0.809, 0, 0.588], muzzle:[308.72, 48, 159.34], coil:[199.51, 48, 79.98], recoilMs:70, returnMs:830}`。
  - 曲线 `recoilCurve(t)`：**0.07 s 急退到 100%**（立方缓出 1−(1−u)³）→ 保持到 **0.12 s** → **0.83 s** 平滑回位（smoothstep）；总时长 `fireDur = 1.05 s`，结束 `fireT = −1`、`slideK = 0`。
  - 三层炮口特效（主画布叠绘）：炮口白黄核 → 青 → 紫电晕 + 前向等离子舌 + 放射光芒（0–0.20 s）；前移扩散冲击环（0.02–0.52 s）；身管线圈套筒处青色充能辉光（0–0.30 s）。
  - 触发：顶部「🔥 Fire」按钮（`#fireBtn`，点击后暂停 Turntable）或键盘 **F**（输入框聚焦时不触发）；readout 末尾显示 `· FIRE recoil n%`；Reset/结束后归零。
  - 其他 rig 复用：`build_rig_viewer` 只原样透传 part 的 `slide` 与 rig 的 `fx`，无 slide/fx 的 rig 行为不变；给任意 rig.json 加这两个字段即可获得同样的开炮后坐 + 炮口特效。
- **重渲**：`render_units_game_sprites.py` → `building_atlas.png` **4070×2490**、`building_meta.json` 84 sprites；coilcannon rect [2264,1682,448,251] anchor [224,187] localBBox **[112,5,420,235]**（横向 span **308 px**，留白 L112/T5/R28/B16）；coilcannon_container rect [3424,1381,448,251] localBBox [172,144,277,214]。`render_unfold_game_frames.py` → coilcannon 40 帧 448×251（first==container diff 0；last==building diff 591 px = 1.96%、alpha diff 0）· `unfold_game_atlas.webp` **4096×11432**（q82 **5389.2 KB**，322 帧 / 7 序列；coilcannon block y0 6715 = 3584×1255）· `unfold_game_anim_meta.json` frameSize [448,251]。
- **游戏补丁** `tools/units_v318_patch.py`（`build_units_game.py` 第 30 步）：防御页签说明改为「v3.18 红警2 法国巨炮式：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 22°..52°」；3.17.0 → 3.18.0（11 处，`3.17.0` 残留 0）。`tactical_grid_v3.html` **13.37 MB（14,014,797 B）**，module `node --check`（.mjs）通过。
- **自检**（`.scratch/smoke_v318.py` → `SMOKE_V318_OK`，截图落在 `.scratch/v318_*.png` → 整理进 `shots/`）：
  - **游戏**：ver 3.18.0 / `__PRINT` 1.2.0 / atlas 4070×2490 / anim atlas 4096×11432；12 个 coilcannon 变体 rect [448,251]、anchor [224,187]、localBBox 四边 ≥4 px；长炮 span 308 px（阈值 295..340 且 >270）；集装箱 105×70（≤112×82）；seq frameSize [448,251]；`placeBuilding('coilcannon', 113, 121)` → hp 1200/1200、size [2,2]、`screenOf` **[528.8, 303.8, 362.3, 203.0]**（视口 1440×900，屏内框在 330..420 × 185..235 窗口内）；截屏 clip 分区像素统计：炮口(右) bright 0.224 / sat 0.023，炮尾(左) 0.198 / 0.018，塔身(中) 0.518 / 0.080（阈值 0.06/0.010、0.07/0.010、0.20/0.03）→ 长炮前伸段、后穿炮尾、方形炮塔都真画在屏上；`coilcannon_container` hp 600/600 → `unfoldNow` 中段截图 → 播完 `type=='coilcannon'`、屏内框同上；无 pageerror / console error。
  - **查看器 / rig 枢轴**（Playwright）：5 parts；L2_mount axis z ±180 滑块；L3_coilgun axis y −14..16 **parent=L2_mount**；静止角 0°。L2 = 90 / 180 / −90：diff 0.031 / 0.041 / 0.042，墨迹包围盒不裁切，**L3 base 随 L2 移动（父子联动）、L1/L4 不动**，R(L3)==R(L2)；L3 = −14 / −7 / 8 / 16：diff 0.019 / 0.017 / 0.018 / 0.020，不裁切，墨迹顶边 y：抬高 −14 = 232 < rest 302 < 压低 +16 = 360；滑块外值夹到 −14 / 16；`Animate hinges` 14 采样都在 limits 内；组合姿态 L2=45 + L3=−14 不裁切。
  - **查看器 / 开炮后坐**：`#fireBtn` 存在（「🔥 Fire」、keyHint「F: fire! barrel recoils on its slide axis」）；`state.fx.recoil === 22`、`fireDur 1.05`、slide 仅 L3 且向量对；`recoilCurve` 采样 [0, 0.875, 1, 1, 0.5, 0, 0] 通过；真实点击后页内 rAF 看门狗抓到峰值 **k=1 @ fireT≈0.10 s**、readout「… · FIRE recoil 100%」、Turntable 停转；在 fireT=0.10 同步 render 后世界系位移 **[-17.80, 0, -12.93]**（= slide 向量），L1/L2/L4 不动；约 1.05 s 后 `fireT=−1, slideK=0`、readout 无 FIRE、画面回到静止（与 pre-fire 差异 <1%）。冻结抓帧（`Object.defineProperty(state,'fireT')` 钉住 + `render(0)`）：0.075 s → `slideK=1`、readout 100%、墨迹像素 51,256（静止 40,249 → **+11,007**，炮口焰 + 冲击环）、包围盒 [16,222,954,774] 四边不裁切；0.30 s → `slideK=0.879`、readout 88%、墨迹 40,189（冲击环扩散中）；无 pageerror。
- **截图**：`shots/units_game_47_v318_coilcannon_ingame.png`（游戏内放下长炮）、`47b_..._zoom.png`（2×：方形炮塔 + 细长炮口 + 后穿炮尾）、`47c_..._sheet.png`（12 格：coilcannon ×6 + container ×6，448×251 原格）、`47d_v318_viewer_rest.png`（查看器静止帧；最新 rig 目录的 `_preview.png` 缺失，用查看器静止帧替代）、`48_v318_unfold_mid.png`（展开中段）、`48b_..._unfold_done_zoom.png`、`48c_v318_unfold_done.png`；查看器 `49_v318_viewer_rest.png`、`49b/49c/49d_..._L2_90/180/m90.png`、`49e_..._L3_up14.png`、`49f_..._L3_down16.png`、`49g_..._pose.png`、`49h_..._viewer_sheet.png`（3×3 九宫格：静止 / 回转 / 俯仰 / 组合 / FIRE 0.075 s / FIRE 0.30 s）、`49i_..._viewer_fire_peaks.png`、`49j_..._viewer_fire_mid.png`。
- **回归**：`tools/shot_print_v39.py` / `tools/shot_units_game.py` 版本断言 bump 到 3.18；`shot_print_v39` 在最新 html 上复跑（desktop OK / mobile OK）。

## 41. v3.19.0：RA2 风格光标系统（2026-12-26）— 默认 / 悬停可选 / 右键长按·拖拽平移 / 边缘滚屏 8 向 / 放置 / 拆除 / 框选 / UI 手型

> 用户：「设计一套光标，风格同红警，包括普通光标，右键长按移动光标，鼠标放在窗口边缘使摄像机移动光标等等」。本版叠在远端 v3.18.0（线圈巨炮法国巨炮版）之上：`UNITS v3.18.0 → v3.19.0`（`__UNITS.version`、`U.version`、标题/副标/ro-style/v3OnlineText 共 11 处），`__PRINT.version` 保持 `1.2.0`，新增 `window.__CURSOR.version = '1.0.0'`。补丁文件 `tools/units_v319_cursor.py`（`build_units_game.py` 第 31 步）。

- **光标资源（17 个，32×32 像素画 + 透明底 PNG → data URI）**：`tools/gen_ra2_cursors.py` → `build/units_game/cursors/cur_<name>.png` + `cursors_meta.json`（`hotspot` + base64 `data_uri`）+ 预览拼图 `shots/cursor_sheet_ra2.png`。
  - 风格：琥珀金主体 `#F5BE2E` + 深棕描边（4 邻域 / ≥2 斜邻域自动描边）+ 自动倒角（上·左提亮 `#FFF09C`，下·右压暗 `#B06C10`）；按用途换强调色：绿=可选/可放，红=不可放/拆除，青=平移/滚屏，白=框选准星。
  - 清单：`default`(2,2) 普通箭头 · `select`(2,2) 箭头+绿四角括号+靶点 · `pan`(16,16) 四向金箭头+青芯 · `edge-{n,ne,e,se,s,sw,w,nw}`(16,16) 8 向粗箭头 · `place`/`place-bad`(16,16) 四角括号+金＋/金× · `demolish`(16,16) 红环+金× · `area`(16,16) 金虚线框+白准星 · `link`(15,2) 金手型 · `wait`(16,16) 沙漏（预留）。
- **接入**：
  - CSS（`<style id="ra2-cursor-css">` 注入 `</head>` 前）：`--ra2-cur-<name>: url(data:image/png;base64,…) hx hy`；`html,body` 用 default；`button/a/label/select/input[type=checkbox|range|button]/.build-item/.prod-item/.fui-btn/.ra-tab/.tab/.bi-ic/[role=button]` 用 link 手型（防御页签新卡同样覆盖）。
  - 停用 base `syncBuildPanel()` 写死的 `renderer.domElement.style.cursor = 'crosshair'/'cell'/'default'` → 改为 `window.__CURSOR.refresh()`；canvas 内联 cursor 由状态机写 `url("data:…") hx hy, <回退关键字>`。
  - 底部提示条：`EDGE · SCROLL　RMB HOLD/DRAG · PAN VIEW　RMB CLICK · DEMOLISH　LMB DRAG · BOX SELECT　R · RESET VIEW　F · FULLSCREEN　ESC · CANCEL`。
- **光标状态机（优先级从高到低）**：
  1. `pan`：右键按住 >260 ms 或位移 >6 px 进入平移拖拽；状态栏 `VIEW PAN · 拖拽平移视图`，`body.ra2-dragging` 禁选中。
  2. `area`：左键在画布空地拖拽 >6 px（框选拖拽中）。
  3. `edge-*`：指针位于窗口四边 24 px 内（与 base `EDGE_MARGIN=24`、`applyEdgeScroll` 完全一致，含侧栏边缘；四角取对角方向）。
  4. `place` / `place-bad`：`bldBuildMode` 生效时按 `bldGhostState.ok` 切换。
  5. `demolish`：`bldDemolishMode` 生效时（悬停单位/建筑仍为 demolish）。
  6. `select`：画布上悬停可选单位（`__PRINT.pickUnitAt(cx,cy)`，v3.19 新增导出）或建筑（`pickBuildingAt`）。
  7. `default`：其它；UI 控件走 CSS `link` 手型。
- **右键新手势（不破坏原语义）**：canvas `contextmenu` 的 capture 阶段 `preventDefault + stopImmediatePropagation` 接管原监听。
  - 右键按下 → 260 ms 未动（长按）或移动 >6 px → 进入 pan：屏幕像素位移按 `CAM_R/CAM_U` 地面投影反算 `panTarget -= (dx·PX·R0 + (−dy·PX/u2)·U0)`，`clampPan()+updateCamera()`；松开**不**触发拆除/取消。
  - 右键快速点按（未拖动/未长按）→ 沿用原逻辑：`bldBuildMode` → 取消蓝图；命中建筑 → 拆除；`bldDemolishMode` → 退出拆除。触摸长按 / 合成 contextmenu 走同一 legacy 分支。
- **手动放置入口**：v3.11+ 建造卡=红警式生产队列（自动落位），`bldBuildMode` 无 UI 入口 → `Object.assign(window.__TACTICAL, { setBuildMode, cancelBuildMode, buildMode(), demolishMode() })`，可用 `__TACTICAL.setBuildMode('printer_factory')` 手动进入蓝图放置（`place/place-bad` 光标即由此触发）。
- **调试 API**：`__CURSOR.{version, names, current(), css(n), hotspot(n), dataUri(n), refresh(), state(), _probe(x,y), _panByPx(dx,dy)}`；`state()` 含 `name/onCanvas/rDown/rHold/rMoved/rActive/lDrag/edge/hover/build/ghostOk/demolish`；每次切换派发 `window` 事件 `ra2cursor`。
- **自检 `tools/shot_cursor.py`（v3.19.0 全过，0 console error）**：default → 悬停单位/建筑 select → 边缘 8 向 + 边缘滚屏仍生效（panTarget 位移）→ 右键长按 pan + 拖拽位移误差 ~6e-14 → 松开不拆建筑 → 右键快点拆备用打印厂（4→3）→ 建造模式 place(ghostOk true)/place-bad(ghostOk false) → 右键快点取消蓝图 → 拆除模式 demolish → 左键拖拽 area → UI link 手型 → 0 报错。截图 `shots/units_game_40..47_cursor_*.png`（截屏后按热点把真实光标 PNG 贴到鼠标位置）+ `shots/cursor_sheet_ra2.png`。
- **回归**：`tools/shot_hpbox.py`（版本断言更新为 3.19.0 / __PRINT 1.x，受击血量断言改为 `maxHp-350` 不再写死 490M）与 `tools/shot_print_v39.py`（版本前缀 3.19）结果见运行日志；`tools/shot_units_game.py` 仅更新版本断言。

## 42. v3.19.0（2026-12-26）：电磁线圈巨炮「放平长炮」—— 预置仰角 36°→22°，俯仰范围 俯角 10° ~ 仰角 36°（与 §41 光标系统同版，叠在 §41 之后构建）

- **用户反馈**：「炮俯角大仰角小好点」→ 父代理只改仰角 / 俯仰范围（几何不动：218 体素细长身管、方形装甲炮塔、双液压缸、四向电容舱、控制柜/弹箱全保留）：
  - `stack/build_coilcannon_rig.py`：预置仰角 `ELEV` **36° → 22°**（炮身放平、长炮更横）；**L3_coilgun 枢轴 limits (−14, +32)**（y 轴：正=压低、负=抬高）→ 俯仰范围 **俯角 10°（−10°）～ 仰角 36°**（世界仰角 = 22° − y 角）。
  - **rig（`rigs/coilcannon_rig/rig.json` 3,059 B、`_preview.png` 188,429 B、`coilcannon_viewer.html` 450,497 B，均已刷新）**：bounds **344×96×176**、center **[171.5, 47.5, 0]**；L1_base 77×77×10 off[134,10,0]（不变）· L2_mount 79×73×72 off[130,12,8]（不变，pivot [172,47.5,12] axis z ±180°）· **L3_coilgun 209×51×96 off[124,23,34]**（更宽更矮；pivot [172,48,60]，axis y limits [−14, 32]，parent L2_mount，`slide = [−20.398, 0, −8.241]` = 沿 22° 炮轴向后 22 体素）· L4_power 89×81×16 off[128,6,6]（不变）· L5_details 87×91×16 off[129,5,8]（不变）。
  - **fx 重算**：`{axis:"slide", recoil:22, dir:[0.92718, 0, 0.37461] (= [cos22°, 0, sin22°]), muzzle:[328.69, 48, 123.31], coil:[203.52, 48, 72.74], recoilMs:70, returnMs:830}`；`slide = −22·dir`。
  - 后坐 / 炮口特效机制不变（`rig_viewer.html` 的 `slide` + `fx` 通用能力）：0.07 s 急退 100% → 保持到 0.12 s → 0.83 s 平滑回位（总 1.05 s）；三层特效（炮口白黄核→青→紫电晕+等离子舌 0–0.20 s、冲击环 0.02–0.52 s、线圈青色充能 0–0.30 s）；`#fireBtn`「🔥 Fire」/ F 键；readout 末尾 `· FIRE recoil n%`。
- **画幅重估 → 472×202（不再用 448）**：炮身放平后炮口在等距投影里伸得更靠右 —— 448 宽时静态精灵 bbox 右缘 x=444（右余量仅 **3 px**，描边贴边）；加宽到 **472**（+24 px）→ bbox **[124, 5, 457, 185]**，留白 **L124 / T5 / R15 / B17**，横向 span **333 px**（v3.18 为 308）→ 炮口 / 后穿炮尾 / 塔身都不截断。`fold_unfold.py::SPECS["coilcannon"]`：`cx=171.5, cy=47.5`，`game=dict(S=256/(96√2), w=472, cells=2, top_pad=6.0)` → **472×202、anchor (236, 138)**；`render_units_game_sprites.py` ASSETS coilcannon `wpx=472, topPad=6.0, tags rig-v3.19` + 新 desc（俯仰 −14..+32 / 静置 22° / 472×202）。
- **fold 槽位（不变，复核通过）**：`L1_base (32,52,4,0,0,0)` · `L2_mount (30,40,6,0,1,4)` · `L4_power (28,36,3,0,1,10)` · `L3_coilgun (44,16,5,0,-2,13)`（209×51×96 的放平炮身折算成 44×16×5 横搭折叠片，不压扁长杆、不与 L2 槽穿插）· `L5_details (22,30,2,0,1,18)`；折叠体总高 20 vox、footprint 44×52 → **集装箱 bbox 105×70 px**（localBBox [184,95,289,165]）；sched 不变（L1 spread 1–12 / L2 ground_rise 3–9,7–20 / L4 4–10,9–22 / L3 spread 14–24 / L5 23–35）。
- **重渲**：`render_units_game_sprites.py` → `building_atlas.png` **4012×2455**、`building_meta.json` 84 sprites；coilcannon rect [480,1888,472,202] anchor [236,138] localBBox **[124,5,457,185]**；coilcannon_container rect [1432,1682,472,202] anchor [236,138] localBBox [184,95,289,165]。`render_unfold_game_frames.py` → coilcannon 40 帧 **472×202**、anchor (236,138)（first==container diff 0、alpha diff 0；last==building diff 1174 px = 3.80%、alpha diff 29 —— 与同管线其他目标 3–6% 同量级）· `unfold_game_atlas.webp` **4096×11187**（q82 **5386.7 KB**，322 帧 / 7 序列；coilcannon block y0 6715 = 3776×1010）· `unfold_game_anim_meta.json` frameSize [472,202]。
- **游戏补丁** `tools/units_v319_patch.py`（`build_units_game.py` 第 32 步，叠在第 31 步光标系统之后、对版本号幂等）：防御页签文案 →「v3.19 红警2 法国巨炮式 · 放平长炮：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 俯角 10° ~ 仰角 36°（静置 22°）。」；3.18.0 → **3.19.0**（11 处，`3.18.0` 残留 0）。`tactical_grid_v3.html` **13.40 MB（14,048,007 B）**，module `node --check`（.mjs）通过；`shot_units_game.py` / `shot_print_v39.py` 的版本断言 bump 到「3.19」。
- **自检**（`.scratch/smoke_v319.py` → `SMOKE_V319_OK`，EXIT=0）：
  - **游戏**：ver 3.19.0 / `__PRINT` 1.2.0 / atlas 4012×2455 / anim atlas 4096×11187；12 个 coilcannon 变体 rect [472,202]、anchor [236,138]、localBBox 四边留白（左≥5 / 上≥4 / 右≥10 / 下≥4）；长炮 span **333 px**（320..345 且 > v3.18 的 308）；集装箱 105×70（≤112×82）；seq frameSize [472,202]、40 帧；`placeBuilding('coilcannon', 39, 170)` → hp 1200/1200、size [2,2]、`screenOf` **[519.1, 343.4, 381.7, 163.4]**（视口 1440×900，在 345..420 × 140..190 窗口内，四边不出屏）；截屏 clip 分区像素统计：炮口(右上 0.86–0.99 × 0.14–0.30) bright 0.355 / sat 0.052，炮尾(左上 0.26–0.42 × 0.06–0.32) 0.328 / 0.088，塔身(0.28–0.68 × 0.48–0.90) 0.409 / 0.102（阈值 0.10/0.03、0.07/0.01、0.20/0.03）→ 放平的长炮口、后穿炮尾、方形炮塔都真画在屏上；`coilcannon_container` hp 600/600 → `unfoldNow` 中段截图 → 播完 `type=='coilcannon'`、屏内框同上；无 pageerror / console error。
  - **查看器枢轴**：5 parts；L2_mount axis z ±180 滑块；**L3_coilgun axis y limits [−14, 32]、parent=L2_mount** 滑块 min −14 / max 32；静止角 0°。L2 = 90 / 180 / −90：diff 0.031 / 0.040 / 0.043，墨迹包围盒不裁切，L3 base 随 L2 联动（R(L3)==R(L2)）、L1/L4 不动。L3 = −14 / −7 / 8 / 16 / 32：diff 0.020 / 0.017 / 0.018 / 0.022 / 0.026，**两极限 −14（仰角 36°）与 +32（俯角 10°）均不裁切**（墨迹盒 inside=True）；墨迹顶边：仰角 36° = 302 < 静置 22° = 360（抬高上移）；俯角 10° 时最高点变成绕枢轴向后上方抬起的炮尾（顶边 334），故改用炮口点世界 z 判方向、并用墨迹右缘 x1 佐证：静置 913 → 俯角 881（炮口回收）。**炮口世界高度 z（枢轴 z=60，用查看器自己的 R 旋转 fx.muzzle 偏移）**：静置 22° = **123.31** → 仰角 36° = 159.34 → **俯角 10° = 30.65（> 10，> 0 不钻地）**。滑块外值夹到 −14 / 32；`Animate hinges` 14 采样都在 z ±180 / y −14..32 内；组合姿态 L2=45 + L3=−14 不裁切。
  - **查看器开炮后坐（v3.19 数值）**：`fx.recoil === 22`、`dir ≈ [0.92718, 0, 0.37461]`、`muzzle ≈ [328.69, 48, 123.31]`、`coil ≈ [203.52, 48, 72.74]`、`recoilMs 70 / returnMs 830`；slide 仅 L3 且 = [−20.398, 0, −8.241]（= −22·dir）；`recoilCurve` 采样 [0, 0.875, 1, 1, 0.5, 0, 0]；真实点击后 rAF 看门狗峰值 **k=1 @ fireT≈0.10 s**、readout「… · FIRE recoil 100%」、Turntable 停转；钉 0.10 s 同步 render 的世界系位移 **[−20.40, 0, −8.24]**（= slide 向量，L1/L2/L4 不动）；约 1.05 s 后 `fireT=−1, slideK=0`、readout 无 FIRE、画面回静止（<1% 差）；冻结抓帧 0.075 s → slideK 1 / readout 100% / 墨迹 **52,757 px**（静止 41,241 → +11,516）不裁切 [16,314,994,774]；0.30 s → slideK 0.879 / readout 88% / 墨迹 42,020；无 pageerror。
- **截图**（`shots/`）：`units_game_50_v319_coilcannon_ingame.png`（游戏内放下放平长炮）、`50b_..._zoom.png`（2×）、`50c_..._sheet.png`（12 格：coilcannon ×6 + container ×6，472×202 原格）、`50d_v319_rig_preview.png`（父代理新 `_preview.png` 四视图+枢轴）、`51_v319_unfold_mid.png`、`51b_..._unfold_done_zoom.png`、`51c_v319_unfold_done.png`；查看器 `52_v319_viewer_rest.png`、`52b/52c/52d_..._L2_90/180/m90.png`、`52e_..._L3_up36.png`（仰角 36°）、`52f_..._L3_down10.png`（俯角 10°，炮尾上翘）、`52g_..._pose.png`、`52h_..._viewer_sheet.png`（3×3 九宫格：静置 22° / 回转 / 仰角 36° / 俯角 10° / 组合 / FIRE 0.075 s / FIRE 0.30 s）、`52i_..._viewer_fire_peaks.png`、`52j_..._viewer_fire_mid.png`。
- **回归**：`tools/shot_print_v39.py` 在最新 html 上复跑（desktop OK / mobile OK，EXIT=0）。

## 43. v3.20.0（2026-12-26）：开局建造场直接展开（地图 `yards` 字段）· 运输车「攻击」集装箱 = 装载、D 卸货部署 · 第 18 个光标 `deploy`（选中后再点自身 = 部署）· 左键框选改为地图平面矩形 → 2:1 等距菱形

> 用户：「不再空投建造厂，而是直接默认展开在地图文件中声明的地方。现在起运输车可以'攻击'集装箱，即将其装上车，部署（D）即可卸货。是否有部署光标，即选中一个单位之后，当鼠标悬停在该单位上，再点一次这个单位就是部署。鼠标左键选中框应为基于地图平面而不是摄像机平面，即视觉上是一个平行四边形/菱形。」本版无美术重渲（载货叠画复用 `yard_container` 等现有折叠箱精灵）。补丁 `tools/units_v320_patch.py::apply_v320(s)`（`build_units_game.py` 第 33 步，确定性子串替换、`rep(old,new,label)` 断言命中数）；`3.19.0 → 3.20.0`（11 处，幂等），`v3.20.0 · FOLD-OUT + AIRDROP` → `FOLD-OUT + DEPLOY`，在线文案 `FR · AIRDROP` → `FR · DEPLOY + HAUL`；`__CURSOR.version` 仍 `1.0.0`，`__PRINT` 仍 `1.2.0`，新增 `window.__V320.version = '1.0.0'`。

### 43.1 ① 开场不再空投建造厂：地图文件字段 `yards`

- **地图格式（最小向后兼容）**：地图 JSON 顶层新增 **`yards: [[col,row], …]`** —— 每项为该方**建造场 4×4 的左上角格**（也容忍 `{col,row}` 对象）；`yards[0]` = 玩家（蓝），其余 = 红方（多出生点地图照样每方 1 座）。**旧地图没有 `yards` 字段 → 自动回退到 `spawns` 出生点**；`yards` 条数少于 `players` 时余下各家用 `spawns` 补红方。`exportMapJson()` 一定写出 `yards`（= `MAP.yards`，无则按 `spawns` 生成）；`importMapJson()` 读 `j.yards`（`const yd0 = Array.isArray(j.yards) ? j.yards : null;`）并透传给 `startGame / newMap`；右上「🗺 新地图」随机生成时把 `spawns` 同时作为 `yards` 声明写入。
- **开局**：`startGame({players, spawns, yards})` 里 `tryPlaceSpawn` → **`tryPlaceYard`**：在声明点直接 `placeBuilding('construction_yard', c, r, 'intact', accent)`，删 `airT / unfoldT / printT`，`b._unfolded++`（已经是展开态：无空投、无降落伞、无落点标记、无折叠 flap）；该点不可建（水/坡/建筑）则在其周围 ±14 格环搜最近合法 4×4 落点；仍无 → 记录进 `placed` 失败则该家无建造场（状态栏计数可见）。**不再生成 `yard_container` 空投实体**。开局蓝方为 `player`、其余 `red`；`MAP.yards` 写实际落点 `[[col,row],…]`；状态栏即时报 `YARD DEPLOYED · ${n}P SPAWN · 建造场已在地图声明点直接展开（yards|spawns 回退）`（开局动画/在线旁白随后会覆盖状态栏，属既有行为）。
- **既有属性照常**：展开态建造场可选中、有血条、可点卡生产（`ring_container` 等落位到它旁边）、可被运输车「攻击」装载。

### 43.2 ② 运输车「攻击」集装箱 = 装载；D = 卸货部署

- **事实**：运输车是 `BUILDINGS` 里边 `type === 'transport'` 的 1×1 单位（不在 `UNITS` 里；`__UNITS.buildings()` 才列出它；HP 320）。
- **可装载目标**：含折叠集装箱对应关系的建筑（`CT`：`construction_yard→yard_container`、`printer_factory→printer_container`、`fusion_plant→fusion_container`、`confinement_ring→ring_container`、`antimatter_plant→antimatter_container`、`coilcannon→coilcannon_container`）；以及这些折叠集装箱本身（`yard_container / printer_container / …`）。**已展开的建筑被装走 = 自动折成携带态**，卸下时再恢复展开态。
- **交互**：选中玩家运输车 → 左键点可装载目标（`onBldClick`；返回 true 后 `_swallowClick = true` 防止 pointerup 把选中/状态清掉）→ `orderLoad(truck, b)`：
  - 已载货 → `ALREADY LOADED`，状态 `TRUCK BUSY · 运输车已载货（…）· 不能再装第二个 · 按 D 卸货部署`；
  - 敌方目标（`accent==='red'`）→ `ENEMY`；目标正在空投/展开/打印（`airT|unfoldT|printT|printJob`）→ `TARGET BUSY`；
  - 相邻 → 立即 `doLoad`；否则 BFS（4 邻，`walkOK` 排除 VOID/WATER/坡/积水/建筑/单位）→ `truck.task = {kind:'load', bldUid, t0}` + `truck._mv = {path, i, next}`，状态 `ATTACK ▶ 运输车驶向 …（N 格）→ 装车`；`v320Tick()` 挂在包裹后的 `animate` 上逐格移动（`STEP_DUR = 0.085 s/格`，追帧 while 循环 ≤24 步/帧），到点 `finishTask → doLoad`：记 `cargo = {type,state,accent,hp,maxHp,_unfolded}`、`removeBuilding(b.uid)`、`truck.cargo = cg`、`rebuildBuildings()`、状态 `LOADED ✓ 运输车 @ c,r 已装载 … · 按 D 或再点自身 = 卸货部署`；若被装走的是当前选中项 → 选中切到运输车。
- **载货外观**：在 `drawBldHpV312(ctx, vr, zscale, now)`（可见的 `unit-fx-canvas` 血条层；v3.12 起 `hp-canvas` 已停用）里对载货运输车调 `__V320.drawCargo(ctx, b, s, vr, selected)`：用 `bldSpriteId(containerOf(type),'intact','blue')` 取折叠箱精灵，缩到 `dw = s.w*0.56` 叠画在车斗棚顶（`dx = s.x + s.w*0.38 − dw/2`，`dy = s.y + s.h*0.30 − dh/2`，带阴影），选中时在血条上方叠琥珀 chip `载货 · <短名>`；侧栏 `D` 按钮文案改 `D · 卸货部署`；状态栏选中建筑文案追加 `· 载货 X · D 卸货部署（再点自身 = 部署）`；`__UNITS.buildings()` 增加 `cargo / moving` 字段。
- **卸货（D 键 / `#unfold-btn` / 再点运输车自身）**：`unloadTruck(truck)`：目标建筑类型 `placeType = UNFOLD_TO[cg.type] || cg.type`（折叠箱 → 其展开后的建筑；已展开建筑 → 自身，**`folded = UNFOLD_TO[cg.type] != null`** 决定走展开动画还是直接恢复展开态）。把 truck 临时从 `BUILDINGS` 摘出后 `bldCanPlaceAt(placeType, c, r)` 找锚点（先 `truck.col − floor((w−1)/2), truck.row − floor((h−1)/2)`，再 d=1..6 环搜）；锚点盖住运输车格的用 `findVacate` 把车挪到最近可行走空格；全无 → `UNLOAD BLOCKED · 卸货点被占 / 越界 / 不可建造（把运输车开到平地再按 D）`。落位 `placeBuilding(placeType, site, 'intact', 'blue')` 后把车插回原索引并挪到让位格：`folded` → `__UNITS.unfoldNow(nb.uid)`（状态 `UNLOADED ✓ … 卸下并展开中 → finalType`，展开完成后即 `printer_factory / ring_container / …`）；非 folded（装走的是已展开建筑）→ `nb._unfolded++`（状态 `UNLOADED ✓ … 卸货并恢复展开态（可直接选中使用）`，`_unfolded = 1`、无 `unfoldT`）。卸完 `truck.cargo = null`、选中切到新建筑。
- 空车按 D / 再点自身 → `NO CARGO · 运输车没有载货（先用左键点集装箱 / 建造场装载）`。仅玩家运输车可装；敌方/其他运输车不可装。

### 43.3 ③ 部署光标 `deploy`（第 18 个光标）+ 选中单位再点自身 = 部署

- `tools/gen_ra2_cursors.py` 新增 `make_deploy`（金色向下箭头落入绿色托盘，hotspot (16,16)，另含 `cur_deploy.png`）；`cursors_meta.json` = **18 项**；`shots/cursor_sheet_ra2.png` 重生成；`units_v319_cursor.py` 的 JS `FALLBACK` 加 `'deploy': 'pointer'`。
- 光标状态机 `pickName` 在 `demolish` 之后插：`if (S.hover && window.__V320 && window.__V320.deployCursorFor(S.hover)) return 'deploy';`（优先级高于 `select`，仍低于 pan/area/edge/place/demolish）；`__CURSOR.state()` 增加 `deploy: bool`；`__V320.deployCursorFor(hover)` ⇔ **hover 的 uid === 当前选中 uid** 且（运输车且 `cargo && !_mv && !task`，或 `canUnfoldB(b)` 可展开的折叠集装箱 / 可原地展开项）。非选中状态或不可部署单位悬停 → 仍 `select`、`deploy:false`。
- **点击语义（`onBldClick`）**：选中者 === 被点建筑 → 载货运输车 `unloadTruck`，可展开容器 `unfoldNow`（状态 `DEPLOY ▶ …`）；选中者是运输车且目标可装载 → `orderLoad`；其余照常选中。`handleClickSel` 末尾加 `window.__CURSOR.refresh()`。

### 43.4 ④ 框选矩形基于地图（地面）平面 → 屏幕 2:1 等距菱形

- 在 `initV39Units` 闭包内：`clientToGround(cx, cy)`（NDC → `Raycaster` 与 y=0 地平面求交，clamp 地图 ±24）、`groundToClient(gx, gz)`（`Vector3.project(camera)` + canvas rect）、`marqueeWorldRect(m)`、`marqueeCorners(m)`；`MARQ` 增 `g0 / g1: {x, z}`（pointerdown 时投下第一次、pointermove 时更新当前点），在**世界 XZ 平面上取轴对齐矩形**。
- **命中**：`unitInMarquee(u, r)` 改世界 XZ：单位所占格 → `[col−HALF_W, col+1−HALF_W] × [row−HALF_D, row+1−HALF_D]`，中心在矩形内或重叠面积 ≥ 0.30 即命中；`finishMarquee` 用 `marqueeWorldRect(m)`。
- **绘制**：`drawUnitOverlay`（`uxCtx`）把矩形四角投回屏幕，用 path 连成四边形：半透明填充 + 虚线描边 + 四角 12 px 高亮角标 + 顶部角标签 `框选 N 台载具` —— 在 2:1 等距 + 相机旋转/缩放下视觉上就是**平行四边形/菱形**，不再画屏幕轴对齐矩形（HUD 变换随 `groundToClient` 走，正确）。
- **调试**：`__PRINT` 新增 `marquee()`（`{drag, add, rect, corners, live}`，mouseup 后 `MARQ = null`）、`clientToGround(cx, cy)`、`groundToClient(gx, gz)`。

### 43.5 调试 API `window.__V320`

`version`、`trucks()`、`loadables()`、`orderLoad(truck, b)`、`unload(truck)`、`onBldClick(b)`、`onDKey(b)`、`deployCursorFor(hover)`、`drawCargo(...)`、`canUnfoldB(b)`、`cargoDraws`（计数）、`tick(dt)`、`status`、`_swallow(v)`、`selected`（getter）。

### 43.6 自检（`.scratch/v320/smoke_v320.py` → `SMOKE_V320_OK`，EXIT=0，ERRS []，0 console/page error）

- **版本**：ver 3.20.0 / `__PRINT` 1.2.0 / `__V320` 1.0.0 / 标题含 `FOLD-OUT + DEPLOY`；18 个光标含 `deploy` hotspot [16,16]。
- **① 开局**：2 座 `construction_yard`（蓝 hp2000 / 红），`airT / unfoldT` 均 null、无 `yard_container` 空投体；`MAP.yards == spawns`；状态 `YARD DEPLOYED · 2P SPAWN · 建造场已在地图声明点直接展开（yards）`；`exportMapJson` 含 `yards`；1b `importMapJson` 改写 `yards=[[c,r]]` → 蓝建造场精确落该点、`MAP.yards[0]==[c,r]`；1c 删掉 `yards` 的旧地图 → 回退 `spawns`（状态含 `spawns 回退`）；1d `newMap({seed:4242,players:3})` → 3 座（blue,red,red）无空投、导出 `yards` 3 项。
- **② 装 / 卸**：运输车 320HP；左键选中 → 悬停建造场 `select`（`deploy:false`）；点击建造场 → `ATTACK ▶ …（6 格）→ 装车`、`task.kind='load'`；行驶 0.92–0.99 s 后 `LOADED ✓ … 已装载 盟军建造场`、`cargo.type='construction_yard'`、hp 2000、选中保持 truck；`#unfold-btn` 文案 `D · 卸货部署`；`cargoDraws=2`；`unit-fx-canvas` 车顶货箱区不透明像素 **84.7%**（无货时 0.0%）；再对第二目标 `orderLoad` → `ALREADY LOADED`，目标仍在地图。**部署光标**：悬停自身 → `__CURSOR.state().name==='deploy'`、`deploy:true`、`body[data-cur]='deploy'`；Esc 取消选中后悬停 → `select`、`deploy:false`；再选中后**左键点自身** → 卸货：`cargo:null`、新 `construction_yard` intact hp 2000/2000、`_unfolded=1`、无 `airT/unfoldT`、状态 `UNLOADED ✓ … 恢复展开态`、运输车让位到旁边空位、选中切到新建筑、`#unfold-btn` 隐藏、货箱区不透明像素 <5%。**新建筑职能**：`__BUILD.order('ring_container')` → `confinement_ring` 落位（0.89 s）。**折叠箱路径**：第二趟装 `printer_container` → 按 D → `printer_container` unfT=true hp600 状态 `UNLOADED ✓ … 卸下并展开中` → 播完得 `printer_factory` hp 1200/1200 intact blue。空车按 D → `NO CARGO…`。
- **④ 菱形框选**（`__PRINT.spawn` 3 台 p130/t100/lancex）：四边形中点偏差 (0.00,0.00) px；边向量 v1=(181.2,90.6) 斜率 **+0.50**、v2=(−129.4,64.7) 斜率 **−0.50**（2:1 等距）；|v1|/|v2| = 1.40 = 世界边长比；多边形/屏幕包围盒面积 = **0.49**（菱形 0.5）；live=[1,2,3]；屏幕包围盒角点投回地面落在世界矩形之外（证明确实按地面矩形取角）；mouseup → 选中 [1,2,3]、marquee 清空；单格小框只中第 1 台。

- **回归 / 截图 / 发布**：`tools/shot_print_v39.py`（版本断言 3.19→3.20）、`tools/shot_cursor.py`（光标数 17→18、`__UNITS.version` 3.20.0）已 bump 并在新 html 上复跑通过；`shot_units_game.py` / `shot_hpbox.py` 仅 bump 版本断言。截图见 `shots/units_game_53*_v320_*.png`（开局展开态 / 载货态 / 部署光标悬停（叠真光标 PNG）/ 卸货后 / 菱形框选 / 光标图 18 枚）。`tactical_grid_v3.html` 单文件发布 `app_17mkpkqm3fx`（查看器 `app_17mpmcnh3r1` 未动）。

## 44. v3.21.0（2026-12-26）：两座 1×1 防御塔接入防御栏 —— 激光塔 `laser_tower` / 棱镜塔 `prism_tower`（无折叠集装箱 · 直接建造 · 生长式落地动画）

### 44.1 资产（`stack/render_units_game_sprites.py` ASSETS / THEORY）

- **激光塔 `laser_tower`**（1×1，64×48×96 vox）：圆形混凝土基座 + 高耸装甲塔身（腰环 / 识别条 = 阵营色位）+ 齿圈回转炮塔（L3 yaw ±180°）+ 俯仰发射器（L4 pitch −10°..+32°，静置 18°）+ 青色能量透镜 / 电容储能细部。rig 目录 `rigs/laser_tower_rig/`；build / 渲染脚本 `stack/build_laser_tower_rig.py`、`stack/render_laser_tower_sprites.py`。
- **棱镜塔 `prism_tower`**（1×1，64×48×108 vox，**静态无关节**）：加高装甲柱座 + 鞍座集光环 + 阶梯立方结晶簇（基座 8×8 → 主立方 6×6 → 顶冠 4×4，两侧 3×3 小立方）+ 后侧受光透镜；接收上游激光塔光束并中继放大。L3/L4 不声明 pivot/axis/parent/limits。rig 目录 `rigs/prism_tower_rig/`；脚本 `stack/build_prism_tower_rig.py`、`stack/render_prism_tower_sprites.py`。
- 两座均 `kind="rig"`, `cells=1`, `category="defense"`, `kindTag="std"`；各 6 变体（intact / intact_red / intact_placeholder / damaged ×3）随 `building_atlas.png` / `building_meta.json` 注入。

### 44.2 游戏侧（`tools/units_v321_patch.py`，`build_units_game.py` 第 34 步）

- **无集装箱直建规则**：两座塔不生成 `fold`/`container` 条目，不进 `UNFOLD_TYPES` / `containerTypes`，不挂 D 展开按钮；`PROD` 条目带 `direct: true`（`c = b = 塔类型`），`deliver()` 直接 `placeBuilding(b)`，落位后打 `growT` 时间戳。
- **生长式落地动画**：`placeBldMatrix` 对 `b.growT != null` 的建筑按 easeOutCubic（`k = 1 − (1−t)³`，0.6 s）绕地面锚点从 0 缩放到 1；`v3.11` 生产 `tick()` 每帧检查，达标后清除 `growT` 并 `rebuildBuildings()` 恢复正常缩放。
- **运行时名单补全**：`V3_SHORT`（激光塔 / 棱镜塔）、`FOG_R`（4.0 / 3.5）、`BLD_HP_MAX`（500 / 350）、两处 `isBldType` 判定；`__BUILD.prod()` 带回 `direct` 标记；卡片标题 / 悬停说明 / 防御栏默认文案 / `defense` 分类描述区分「直建生长」与「集装箱展开」。
- **顺手修复**：`drawBuildIcons` 两处选择器此前只遍历 `#build-grid / #vehicle-grid`，防御页签卡片缩略图空白（线圈巨炮箱同款问题）；v3.21 补齐 `#defense-grid canvas.bi-ic`。
- **数值档位（占位，待策划拍板）**：激光塔 HP 500 / 生产 8 s / 视野 4.0；棱镜塔 HP 350 / 生产 6 s / 视野 3.5；射程 / 伤害 / 射速 / 耗电 / 棱镜中继链式逻辑尚未实装。

### 44.3 自检（`shots/v321/check_game.py`，EXIT=0，0 console / page error）

- `__BUILD.prod()` 含两条 `direct:true` 防御条目；`#defense-grid` 三张卡（线圈巨炮箱 / 激光塔 / 棱镜塔）缩略图非空像素分别 1025 / 1542 / 908；`__UNITS.types` 15 项含两座塔。
- 逐座下单 + `hurry(999)`：激光塔落位 HP 500/500、棱镜塔 HP 350/350，均 intact、`container:false`、`air:false`、生长收尾后 `growT` 已清除。
- 版本 `3.21.0`；`__BUILDING_META__` 15 types / 90 sprites。
