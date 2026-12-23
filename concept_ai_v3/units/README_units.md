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
