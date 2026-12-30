# 待办总表（terrain-sprites）

> 非 bug 需求登记于此；bug 另记临时待办并带日期、2 天内修复。

## 战斗系统（2026-12-26 核查；2026-12-27 v3.25 收尾，占位数值待策划拍板）

| # | 事项 | 现状 | 优先级 | 状态 |
|---|------|------|--------|------|
| C1 | 战斗数值 schema：射程 / 伤害 / 射速 / 冷却 / 护甲 / 射程类型（直射·光束·导弹） | v3.24 `COMBAT_STATS` 已落地 range/damage/rof/armor/proj/splash，v3.25 补 minRange；均为占位平衡值，待调优 | 高 | 已完成（占位值待调优） |
| C2 | 索敌 + 开火循环；投射物系统（炮弹 / 激光束 / 导弹） | v3.22 Bullet 基类；v3.24 索敌/开火/命中结算闭环；v3.25 弹道双家族 ballistic/cruise；beam 即时命中。命中走 cSettleBullet，护甲减免/下限 1 | 高 | 已完成（占位值待调优） |
| C3 | 阵营 / 敌方单位与 AI（接战、走位） | v3.24 team/alert、红方预置 AI、警戒追击 / 非警戒 hold、Ctrl 强击；v3.25 p79 minRange 后撤走位。阵型、维修、资源经济仍未做 | 高 | 部分完成（进行中） |
| C4 | 导弹车 p79 特殊分支：起竖姿态、导弹弹道、范围伤害、超远程 | v3.25 已落双家族：近距 ballistic（高抛三段+末段机动）/ 远距 cruise（地形跟随蛇行+航路点+末段跃升俯冲）；minRange 3.0 内后撤拉开、出外再打；splash 1.5 范围伤害已接。剩余：发射起竖姿态动画、真实地形高度跟随采样、尾迹粒子流、数值调优 | 中 | 进行中 |
| C5 | 防御塔数值（射程/伤害/射速/耗电）与棱镜塔中继接力链式光束 | v3.26 多级链式中继已落：链头 beam（激光塔/a7）→ 棱镜逐级延伸，`RELAY_HOPS=3` 链深、`RELAY_MULT=1.5` 每跳倍率，链路记录 `__COMBAT.relayChains()`（head/棱镜数组/末端目标/hops/传递后 damage/段），链头段/中继段短命直射闪光；棱镜占位 `powerDrain=5`。剩余：完整链式光线几何与遮挡/障碍视线判定、耗电接入经济/电力结算、链路可视化完善（持续段/颜色/选中高亮）、数值调优 | 高 | 部分完成（进行中） |
| C6 | 建筑/单位受损档位动画接入实际伤害链路 | 受损档动画由演示/外部触发，未接战斗 | 中 | 待开始 |

## Bug（2026-12-27 记录，2 天内修复）

| # | 现象 | 根因定位 | 优先级 | 状态 |
|---|------|------|--------|------|
| B1 | 没点到建筑贴图（透明空白处）也选中了该建筑 | 基座 `pickBuildingAt`（tactical_grid_v3.html ~L3430）alpha 未命中时走 `loose` 回退：整张贴图包围盒（W×H atlas rect）内任一透明像素都回退命中最近建筑；高塔/窄塔包围盒四周透明区很大。单位 `pickUnitAt` 无此回退（严格 alpha），故只建筑过度选中 | 高 | 已修复（v3.27） |

### v3.27 B1 修复口径
- 主判定保持实心像素 alpha 命中不变；去掉整张贴图包围盒 loose 回退。
- 透明像素 loose 候选改为地面足迹判定：点击经 `clientToGround` 反投影到地面格 (c,r)，仅当落在足迹 `[b.col, b.col+size0) × [b.row, b.row+size1)` 内，或距足迹中心 `BLD_PICK_CENTER_TOL=0.35`（世界单位，占位常量）半径内（镂空/细长塔身中心）才放宽；足迹外、贴图四周/上方透明天空一律返回 null。
- 自检 `shots/v327/building_hitbox.py`：实心命中 / 足迹外透明 null / 足迹外空地 null；v321–v326 回归全绿。
- 遗留：中心容差半径 0.35 为占位值，待策划按塔型 footprint 拍板；未做建筑遮挡视线（与 v326 中继遮挡 backlog 同批）。

## 动画与打印厂（2026-12-27 记录，v3.28）

| # | 事项 | 要求 | 优先级 | 状态 |
|---|------|------|--------|------|
| D1 | 建造场完工反馈动画 | v3.28 第一版已落：完工瞬间（展开成型/直建塔落地/打印出载具）打 `_doneFxT` 标记，0.9s 内高亮覆盖+亮边+顶部短横摆臂正弦摆动后回落；调试口 `__ANIM328.done()/mark(uid)` 可读事件。近似素材，待帧序列资产 | 中 | 已完成（第一版，待优化） |
| D2 | 建筑运行时（idle）动画 | v3.28 第一版已落：运行态呼吸辉光框+灯条呼吸+小角度旋扫弧，独立 2D fx canvas（z-index 8），不参与战斗/选中/碰撞，离线待机不亮；`__ANIM328.idle()/running()` 可读相位/breath。待丰富旋转件/臂扫动 | 中 | 已完成（第一版，待优化） |
| D3 | 打印厂出厂修复 | v3.28 核对：载具卡下单路径自 v316 起已接入同一 `startDrive/DRIVES` 开出 tween，p130/t100 均进 DRIVES 到格 spawn；落位格避让未挡别的 key。**遗留**：运输车仍走 legacy `placeBuilding` 完工路径（debug 可达），未真正接入载具卡下单与统一开出 tween | 高 | 部分完成 |
| D4 | 去掉「打印运输车·T」命令 | v3.28 已解绑 v39 `t/T` 键监听、移除浮动按钮 `#print-btn`（创建/挂载/监听/同步置空）、选中打印厂状态模板与侧边说明去「T 打印运输车/按 T」；运输车类型/精灵/HP/装卸/`__UNITS.printStart` 保留 | 中 | 已完成 |
| D5 | 去掉打印进度条/百分比 | v3.28 已撤生产卡 `.bi-prog` 底条/`.bi-pct` 角标、状态栏 `PRODUCING · xx · nn%` 进度刷新块、打印厂头顶 canvas 进度条；`printJob/jobProgress/__PRINT/__DRIVES316` 数据层保留；完工反馈由 D1 动画 + PRINTED ✓ 体现 | 中 | 已完成 |

## 操控与资产（2026-12-27 记录，v3.29）

| # | 事项 | 要求 | 优先级 | 状态 |
|---|------|------|--------|------|
| E1 | 载具移动指令 | 选中己方载具后，点击空白地面 → 载具尝试走向该区域；区分点按与 RMB 拖拽平移 | 高 | 已完成（v3.29 点按分流；v3.31 接 A* 寻路逐段推进；阵型/避障权重后续） |
| E2 | 运输车画风统一 | 运输车现为旧通用 `vehicle_unit_rig`，与各坦克专用体素 rig 画风/光照/色板不一致；按坦克同套体素规格重渲运输车并统一 6 变体精灵 | 中 | Backlog（v3.29 未重渲，缺口见下） |

## 操控/资产修正（2026-12-27 记录，并入 v3.29）

| # | 事项 | 要求 | 优先级 | 状态 |
|---|------|------|--------|------|
| F1 | 去掉单位选中框 | 选中单位不再画直角括号/包围框（血条与名称保留） | 中 | 已完成（v3.29；括号/包围框绘制已撤，血条 + 名标签保留） |
| F2 | 打印厂占地 2×2 | `printer_factory` 由 3×3 改为 2×2，占位/避让/出厂落位同步 | 中 | 已完成（v3.29；`printer_factory`/`printer_container` 足迹 meta 改 2×2；精灵画幅未重切） |
| F3 | 左键指令口径（纠正 E1） | 选中己方载具后**左键点空地=移动过去**；左键点可打击目标=过去攻击；左键拖拽仍框选；非右键 | 高 | 已完成（v3.29 点按空地/点敌对目标分流，非法落点拒；v3.31 空地移动接 A* 寻路；拖拽框选与点建筑语义未动） |
| F4 | 车辆行驶表现 | 行驶中精灵全程可见，车头/车身朝向行进方向转向，带履带/车轮行进动画；不得平移滑动、闪现/闪烁到终点 | 高 | 部分完成（v3.29；行驶记录全程可见、朝向角 + 相位可观测、不再终点闪现；履带/车轮帧动画未做，朝向为单精灵平面近似旋转） |
| F5 | 运输车载货口径 | 单位=非建筑对象，载具等都是单位；运输车只能运输单位（待确认集装箱归类与可装范围） | 高 | 已完成（v3.29；仅折叠集装箱箱体 + 己方载具可装，已展开建筑拒装；载具装卸往返；载具货物车斗仅标签） |
| F6 | 防御塔去掉集装箱（含巨炮） | 所有防御塔（含 coilcannon 巨炮）不做集装箱版本；直接从原地建出，建造动画=部件拼装/生长，不是溶解/渐变透明 | 高 | 已完成（v3.29；coilcannon 去集装箱、PROD 直建 + 生长成型、无 D 展开入口；图集槽位未清） |

## 生产线与发布（2026-12-27 记录，v3.30）

| # | 事项 | 要求 | 优先级 | 状态 |
|---|------|------|--------|------|
| G1 | 防御塔独立生产线 + 就绪手动部署 | 防御塔与建筑分两条生产线；防御塔完工后显示「就绪」，玩家点击后进入选点放置模式，自选空地建出（同早期无集装箱建筑的手动选点），不再自动落位到建造场旁 | 高 | 已完成（v3.30 首版；coilcannon/laser_tower/prism_tower 完工进 ready，点卡 ghost 选点左键建出 + 生长动画，右键/Esc 取消；建筑集装箱线自动落位不变） |
| G2 | 每版本发布上线 | 每个版本自检全绿后复用既有在线应用重新发布（不新建重复应用） | 高 | 已切换：旧 app_17mkpkqm3fx 对当前 CLI 身份无 deploy 权限（400002579，+list 为空、release-list 400000047）；v3.31 起当前在线应用为 app_17mrkskd8vn（https://4mmu3rhg9cmdy.doubao.link/app/app_17mrkskd8vn），后续版本覆盖此应用；旧链接待恢复写权限后再回填 |

## 寻路与避让（2026-12-27 记录，v3.31）

| # | 事项 | 要求 | 优先级 | 状态 |
|---|------|------|--------|------|
| H1 | 路线规划 + 自主让路 | 单位移动不再直线 tween：基于可走格做路径规划（A*），绕开建筑/不可通行地形；动态避让其他单位，被挡时自行决策绕行/让路（让位/避让），不穿模、不死锁；沿用左键移动/攻击口径 | 高 | 已完成（v3.31 占位实现；4 向 A* 绕建筑/地形，逐段 DRIVES 推进；被挡先等待、超时重规划/侧向避让；阵型/避障权重/对头死锁优化待后续） |
| H2 | 战斗 AI 走位接入寻路 | 警戒追击、p79 minRange 后撤等 AI 走位不再直推，改用 v331 寻路；接战指令打断旧路径时显式清路径；路径段时长按单位速度差异化 | 中 | 已完成（v3.32 占位实现；追击/后撤走 4 向 A* 到射程边缘格；强击/目标丢失显式清 AI 残留路径，手动路径不被误清；段时长按占位速度表差异化；速度字段/权重数值待调优） |

## 遗留收口批次（2026-12-27，规格 §19）

| # | 批次 | 事项 | 状态 |
|---|------|------|------|
| I-A | v3.33 | D3 运输车接统一 DRIVES 开出；C6 受损档接伤害链路；F5 车斗叠载具精灵；v330 就绪取消/拆除 + 双生产槽位 + 就绪浮层；C5 中继遮挡视线 + 持续链光线 + 选中高亮；F6 清 coilcannon_container 残留槽位 | **v3.33.0 第一段（Batch A）已绿**：C6 伤害三档、F5 车斗载具缩略精灵、C5 遮挡 LoS + 段 blocked 标记、F6 清 meta/anim 残留。**v3.33.1 第二段（Batch A）已绿**：D3 运输车走统一 printJob → startDrive/DRIVES 开出 → placeBuilding 落位（kind=building）；v330 就绪取消/拆除入口、防御/建筑双独立生产计时槽位、就绪清单浮层数据口；C5 持续段 2D canvas 光线（头/中继/末端分色 + 选中链整条提亮，遮挡段不画）。遗留见 v3.33.1 小节 |
| I-B | v3.34 | 对角移动+贴墙代价+堆优化；多选阵型/间距；动态目标跟踪重规划；体积半径；F4 轮组/履带动画 + 地形高度贴合 | **v3.34.0 已绿**：8 向 A*（对角 √2、切角禁止、贴墙 0.2 惩罚）+ 开放表二叉堆；多选阵型环内分散落位不叠格；目标在动按 v332 边界格周期性重规划；单位 `radius` 字段默认 1.0（占位预留）；F4 在途 drive 暴露 phase/heading/wheelPhase、到格保留 `lastHeading`。遗留见 v3.34 小节 |
| I-C | v3.35 | 导弹尾迹粒子流；地形高度采样；起竖姿态近似；电力耗电结算最小占位；胜负判定+最简定时增援+结束态横幅 | **v3.35.0 已绿**：尾迹 2D 粒子流（弹道细白/巡航粗灰，短寿命淡出，不参与碰撞/索敌）；弹道/巡航接真实格高采样（空值兜底 0）；p79 俯仰角观测字段（近似占位，无独立姿态精灵）；电源出力 vs powerDrain 供需缺口数据口+最简状态条提示；双方建造场存活跟踪 → 毁红场=胜/毁蓝场=负；最简定时增援占位；结束态 RA2 风格横幅（复用状态条，无新弹窗/面板）。遗留见 v3.35 小节 |
| I-D | 资产 | E2 运输车 voxel 6 变体重渲；F2 打印厂画幅重切；D1/D2 臂件/帧序列资产（需先补资产渲染管线） | 阻塞于资产管线 |

## v3.25 遗留项（如实登记）
- p79 发射起竖姿态动画（起竖/俯仰姿态精灵切换）未做。
- 巡航弹地形跟随为固定间隙（地面网格 y=0），未接真实地形高度采样；无航路点避障。
- 尾迹仅按 traj 上色/粗细（弹道细白 / 巡航粗灰），未做独立尾迹粒子流。
- 占位数值待调优：CRUISE_RANGE=6 分型阈值、p79 minRange=3.0、弹道/巡航高度剖面、间隙与航路点幅度、各单位 damage/rof/armor/splash。
- 历史自检：`shots/v323/check_glide.py` 已标 superseded，仅保留 ballistic 抛物线回归 + cruise 低高度轻断言；剖面细节以 `shots/v325/check_missiles.py` 为准。

## v3.26 遗留项（如实登记）
- 棱镜链式中继：遮挡 / 障碍视线判定未做（当前相邻节点只做射程闸门，不看地形/建筑遮挡）。
- `powerDrain` 仅占位字段（=5），未接经济 / 电力结算；无数值平衡。
- 链路可视化为每跳一道短命直射闪光（hitKind `relay-head` / `relay`），未做持续链光线、选中高亮、段间渐变；颜色区分仅靠 payload 标记。
- 链路为单线 BFS（每链头取最近下游棱镜），不支持一棱镜多下游 / 分支网；单位 uid 与建筑 uid 各用独立计数器，跨命名空间存在同号（链路段记录用 uid 数值，解析时需按 unit/building 分查）。
- 占位数值待调优：RELAY_HOPS=3、RELAY_MULT=1.5、RELAY_POWER_DRAIN=5。

## v3.31 遗留项（如实登记）
- 寻路为占位实现：4 向 A*（未用对角 / 对角线贴墙代价）；开放表线性选优，未做二叉堆；大地图长路径性能待压测。
- 避让策略占位：被挡先等 `AVOID_WAIT=1.1s`，超时把动态单位当障碍重规划，仍堵再侧向 8 邻格就近让位；等待超时、避让侧选、代价权重均待策划调优。
- 对头相遇的死锁消解为「超时后一侧重规划/侧让」，无对称优先级协商；极端窄道对头仍可能短暂互卡后再解，未做握手式让路。
- 动态占用仅按当前 UNITS 格位 + DRIVES 落点格判定；未做单位体积/半径预留、未做通行预测（他车下一格）。
- 无阵型 / 编队 / 集结点（后续）；多选各自沿路径驶向落点附近，未做间距保持。
- ~~战斗追击（v324 AI 走位 / minRange 后撤）仍走旧直推，未接入本寻路；单位接战指令中途打断寻路路径时未显式清路径（依赖 tick 清理）。~~ 已于 v3.32 接入寻路并显式清 AI 残留路径。
- ~~路径段时长 `SEG_DUR=0.34s` 固定，未按地形/单位速度差异化；未做真实地形高度跟随的平滑转向。~~ 段时长已按占位速度表差异化（v3.32）；地形/高度平滑转向仍未做。
- v3.30 及之前遗留项继续有效。

## v3.33.0 遗留项（Batch A 第一段，如实登记）
- **C6 档位阈值为合理默认**：HP 占比 >0.66 完好（tier0/intact）、0.33–0.66 受损（tier1/damaged）、≤0.33 重伤（tier2/damaged）；档位由 `cApplyDamage` 结算驱动，无外部演示触发；阈值/档位命名待策划调优。重伤档当前复用 damaged 精灵，未单独出重伤外观。
- **F5 车斗缩略精灵**：所载单位按 roster key 查 `BY_KEY` intact 精灵贴车斗，卸货后移除；箱体集装箱精灵路径保留。缩略精灵尺寸/居中位置为占位，未做朝向/受损态变体；敌方载具拒装、已展开建筑不可装沿用 v3.29 口径。
- **C5 遮挡 LoS**：相邻节点间 Bresenham 格线，中间格有建筑足迹或不可通行地形即断链，`relayChains()` 段带 `blocked` 标记；选曲跳过被遮候选。持续段光线/选中高亮/段间颜色已在 v3.33.1 闭环（2D canvas 覆盖层）；一棱镜多下游/分支网、uid 跨命名空间同号问题沿用 v3.26 遗留。
- **F6 残留清理**：已从内嵌 `__BUILDING_META__`（types/sprites）与 `__ANIM_META__`（sequences）剔除 `coilcannon_container`，运行时清单（unfoldTypes/isContainer 等）v3.29 起已不含；**建筑图集 PNG 仍含旧 6 精灵槽位的空数据，当前仓库无渲染管线不重切，待资产环节重出图集时清理**。
- 资产缺口（I-D）：E2 运输车 voxel 6 变体重渲、F2 打印厂画幅重切、D1/D2 臂件/帧序列，阻塞于资产管线。
- v3.32 及之前遗留项继续有效。

## v3.33.1 遗留项（Batch A 第二段，如实登记）
- **D3 运输车落位口径**：运输车不在战斗单位 ROSTER/BY_KEY，下单走 `__PRINT.request('transport')` → printJob 标 `kind='building'` → 统一 startDrive/DRIVES tween 到落位格 → `placeBuilding('transport', …)` 进 BUILDINGS；载货/装卸/精灵/HP/既有调试口保留。兜底元数据 `__C3331_TRANSPORT_META = { time:6.0s, hp:320, short:'运输车' }` 为合理默认，待策划调优；BY_KEY 缺省访问点（putInstance / unitScreenOf / unitAlphaAt / 打印逐层显形）已判空，缺精灵跳过该层显形不抛错。
- **legacy 路径 dormant 保留**：旧 v39 `printT` 倒计时 + `v39FindTruckSpot` 直落 `placeBuilding` 的完工路径不再被新流程触发（新流程置 `printJob`），仅保留兼容旧 `__UNITS.printStart` 调用；未整体拆除，避免牵动既有 printT 序列渲染与 `units()` 清单。
- **v330 双槽位**：建筑线 `queue/job/wait` 与防御线 `defQueue/defJob` 独立计时互不阻塞；就绪态可 `cancelReady(c)` 摘除（不进 BUILDINGS、不占槽位）；`readyList()` 返回 `{c,i,zh,direct}` 供浮层，点选进选点模式；未部署前不参与选中/血条/索敌。浮层 UI 卡片本身未画（仅数据/钩子口在位），视觉排版留后续。
- **C5 持续链光线**：画到独立 2D canvas 覆盖层 `c3331-relay-canvas`（z-index:7、pointer-events:none，不参与索敌/碰撞/选中），世界→屏幕投影复用 `__TACTICAL.tileToScreen`；链头段青 `#00e5ff`、中继段紫 `#b46bff`、末端段黄 `#ffd24a`；选中链头/棱镜所在链整条提亮（lineWidth 3 + shadowBlur 8），非选中 lineWidth 2/alpha 0.85；`segment.blocked` 段不画。观测 API：`window.__C3331.syncRelayLines()`、`api.{ready,segmentCount,visible,highlight}`、`colors.{head,relay,end}`。
- **powerDrain 仍阻塞**：`powerDrain` 仅保留字段，耗电/电力结算未接（沿用 v3.26/I-C 遗留）；本批未改战斗/弹道/寻路/AI 走位基础语义。
- 资产缺口（I-D）继续阻塞；v3.32 及之前遗留项继续有效。

## v3.34.0 遗留项（Batch B，如实登记）
- **8 向寻路**：A* 开放表由 v331 线性选优换为二叉堆；8 方向步长正交 1.0、对角 √2；对角穿越要求两侧正交邻格至少一侧可通行（两侧都堵则禁切角）；贴墙/对角走格给 0.2 成本惩罚（避免贴边磨蹭，默认值待策划调优）。启发式用 octile 距离。
- **多选阵型**：`c334FormationSlots(c, r, n)` 以锚格为首，按环 d=1..4 在周围找可通行、未被单位/建筑/在途占用的格补位，严格返回 n 个互不重叠格；落点被占由寻路回退最近可达邻格。阵型为静态环排布，未做编队朝向/前后排分层。
- **动态目标重规划**：在途且挂 `targetUid` 的单位，目标存活时每 0.5s 按 v332 边界格口径（`c332EdgeCell`）对目标当前位置重规划；目标消失/阵亡则停止跟随。自检未用移动靶子实测 live 跟踪，状态口 `__C331.state()` 在位。
- **体积/半径占位**：单位预留 `radius` 字段（默认 1.0 格，1×1 占位）；当前避让/占格仍按 1×1 格判定，未按半径做多格预留与推开；半径值与多单位重叠解除待后续。
- **F4 行驶表现**：在途 drive 记录暴露 `phase`（行进相位）、`heading`（行进朝向）、`wheelPhase`（轮组/履带相位 = 相位 ×2π）；到格在单位对象上保留 `lastHeading`，`units()` 桥接透出。未新增轮组/履带网格模型，相位为程序化近似；地形高度贴合沿用既有格高插值，未做真实坡度/悬挂。
- **去怪诞文案**：内部 type key `printer_factory` / `printer_container` / `transport` 未改；仅可见文案：工厂 →「战车工厂」、集装箱 →「装配箱」、逐层打印/打印中 →「装配/装配中」、英文 `3D Laser Printing Factory` → `War Factory`。工厂精灵本体未重绘（资产缺口 F2）。
- 未改战斗/弹道/基础数值语义；E2/F2/D1D2 资产缺口继续阻塞。

## v3.35.0 遗留项（Batch C，如实登记）
- **导弹尾迹粒子流**：独立 2D canvas 覆盖层 `c335-trail-canvas`（z-index 7、pointer-events:none，不引 three.js）；每帧从 `__BULLETS.trailSnapshot()` 取飞行中的弹道/巡航弹位置，写入短寿命粒子（寿命 `trailLife=0.35s`，占位）；弹道 `#ffffff` 细线（半径 1.5）、巡航 `#9aa0a6` 粗线（半径 2.2），随寿命线性淡出；粒子仅视觉层，不参与索敌/碰撞/选中。世界→屏幕投影复用 `__TACTICAL.tileToScreen`，高度抬升按 alt 做近似屏幕偏移。观测 API：`window.__C335.syncTrail()`、`api.{ready,particles,active,visible}`、`colors.{ballistic,cruise}`、`trailLife`。
- **地形高度采样**：弹体 `update()` 不再固定按格高 0 落地，改为按所在格 `MAP.lvl` 取高度（越界/空值兜底 0）；贴地段随格高起伏，弹道/巡航高度剖面模型本身未改。未做坡度平滑/悬架空投。
- **起竖姿态近似**：单位预留 `pitch` 字段（弧度，默认 0）；导弹车开火时按射程/拱高估一个俯仰角 `atan2(arcH, range)*0.5`，`units()`/`__C335.pitchOf(uid)` 透出。**无独立起竖/俯仰姿态精灵**（资产缺口，不糊新 rig）；pitch 为程序化近似，未接炮塔/车体独立朝向。
- **电力供需占位（C3）**：`__C335.power(team)` 返回 `{team,supply,demand,gap,shortage,plants,drains}`；电源出力占位 `fusion_plant=200 / confinement_ring=120 / antimatter_plant=300`，耗电占位 `construction_yard=20 / printer_factory=30 / laser_tower=10 / prism_tower=10 / coilcannon=20`，中继沿用 `powerDrain=5`；出力不足时状态条写 `POWER SHORTAGE · 缺 N（出力 X / 耗电 Y）`。**未接扣费经济**：不扣资金、不切电瘫痪单位/建筑；数值全为合理默认，待策划调优。
- **胜负判定**：跟踪双方 `construction_yard` 存活；蓝场被毁 → `result=lose / winner=red`，红场被毁 → `result=win / winner=blue`；`trigger={uid,type,team}`、`t=clockNow()` 记录触发方与时间。结束态禁止新下进攻指令（`cOrderAttack` 闸门），复用既有状态条写 RA2 风格横幅（`MISSION ACCOMPLISHED · 红方建造场已摧毁` / `MISSION FAILED · 己方建造场已摧毁`），**未新建弹窗/仪表盘/装饰面板**。调试口 `__C335.state()`、`__C335.resetGame()`。
- **最简定时增援占位**：`combatTick` 内按 `reinforceInterval=45s` 间隔、`reinforceCap=8` 上限，在远端自由格按 `RED_PRESET` 补一波红方单位；无波次编排/集结点/增援路径。间隔/上限为占位默认。
- **本批明确留后续（不做）**：资金/矿石采集经济、维修/出售回收、编队编组保存、战斗日志/战损统计、就绪浮层卡片排版；数值平衡待策划。

## v3.36 现场反馈收口（2026-12-27，代码批次已绿 / 资产待做）
- **[代码·已绿] 去掉常驻蓝色框**：移除 v328 运行态建筑每帧蓝色 strokeRect 外框 + 顶部灯条 + 旋扫弧；完工瞬时金色反馈短时保留；选中框只在选中时出现。
- **[代码·已绿] 地图建造进度条**：装配中工厂头顶血条下方补青色 `#3fd8ff` 细进度条（读 `b._printPct`）；不加新面板/弹窗。
- **[代码·已绿] 厂内装配不外显**：装配体不再落前坪预留格；完工 `startDrive` 开出到格保留。
- **[代码·已绿] 去贴图扭转**：去掉 `putInstance` 整张贴图基向量扭转，回退轴对齐；真朝向帧见下条。
- **[资产·静态已绿] 全封闭 4×3 战车工厂（静态精灵）**：现役 `printer_factory` 3×3 开放龙门改为全新全封闭 cuboid（独立新建 `war_factory_rig`，未复用旧 vehicle_factory_rig），size=[4,3]；钢灰钢板外墙 + 阵营蓝腰线 + 高位青色高窗带 + 可开合平屋顶（条板天窗 + 滤风筒 + 空调箱）+ 正面卷帘大门 + 侧滤风柱 + 角楼黑旗。生成器已支持非方形占地（`rig_layout`/`sprite_entry` 拆宽/深两参）；运行时放置/拾取本就按 size 双循环，无需改。v335 回归、v336 占地/精灵自检全绿，两次重建 md5 一致 `e7269d9b04dc0adb5addaf8258b1610f`，node --check 过。
  - **[残留·待做] 大门/屋顶开合 + 开出动画**：`unfold` 展开序列与 `print` 82 帧装配序列仍由旧开放龙门 rig 派生；新封闭 cuboid 只替换了静态完好/受损 6 精灵。大门上滑、屋顶翻开短帧尚未做；门帧/屋顶帧管线不足时按既有口径用门板上滑占位覆盖层并登记缺口。
  - **[残留·待做] 集装箱缩略精灵**：`printer_container` 仍 `cells=3,3`、fold target=`printer`，折叠包缩略精灵沿用旧开放龙门造型，未换成封闭 cuboid 折叠体。
  - **[残留·待做] 可见中文标签**：磁盘 `building_meta.json` / 生成器源码已是「3D打印厂 / 打印工厂」，但 v334 补丁 P6 的全局字符串替换（`打印工厂→战车工厂` 等）在注入后把 HTML 可见标签回写成「战车工厂」；需在补丁链里按 type 收窄该替换，使 UI 显示回「3D打印厂」（type key `printer_factory` 不动）。
- **[资产·待做] 坦克 8 向朝向帧（重点）**：unit_atlas 每车仅 1 正面帧；voxel 出 8 向帧并入图集、meta 扩 `sprites.dir[8]`，渲染按 `lastHeading` 选最近帧；缺帧 key（transport 等）回退单帧直立。先出 1–2 台车试帧复核再批量 9 台。
- **[资产+代码·待做] 坦克动作全集对齐（viewer 可表达动作须在游戏内可复现）**：逐动作核查 rig 可表达姿态 vs 现有资产 vs 运行时实现。viewer.html 上的 Turntable/Animate hinges/Save PNG/Record 360° 是检视工具，不算游戏动作；下表为游戏内需要的姿态/序列。

  | # | 动作/姿态 | rig 可表达部件 | 资产现状 | 游戏运行现状 | 缺口 |
  |---|-----------|----------------|----------|--------------|------|
  | 1 | 待机 idle | hull+turret+gun 静帧 | ✅ 9 台各 1 张 intact | ✅ 直立静帧 | — |
  | 2 | 车体 8 向朝向 | hull 朝向可渲 | ❌ 仅 1 向，无 `sprites.dir[8]` | ⚠️ 单帧直立，代码预留 dir[8] 选帧 | 资产 8 向帧 + 选帧代码（见上条/#35） |
  | 3 | 行驶/履带行进 | track×4 + sprocket×4（轴 y） | ❌ 无行走/履带循环帧 | ⚠️ 路径移动全程可见，wheelPhase/trackPhase 程序化近似，贴图静止 | 履带/行走循环帧，或运行时履带纹理滚动 |
  | 4 | 炮塔独立转向 | turret（轴 z） | ❌ 静帧炮塔与车体焊死，无炮塔朝向变体 | ❌ 炮塔不随目标转 | 炮塔朝向变体，或分层渲染 hull/turret |
  | 5 | 炮管指向/俯仰 | gun/barrel（轴 y） | ❌ 无炮管俯仰变体 | ⚠️ 导弹车 pitch 程序化近似，无姿态帧 | 炮管指向/俯仰帧，或分层渲染 |
  | 6 | 开火后坐 + 炮口焰 | gun pivot | ❌ 无后坐/炮口帧 | ⚠️ 投射物独立飞行；本体无后坐/炮口焰（后坐/炮口 fx 现仅线圈巨炮） | 后坐短帧 + 炮口焰 fx 接坦克 |
  | 7 | 受损一档/重伤 | — | ❌ 单位无 damaged/重伤变体 | ⚠️ 建筑三档已接 cApplyDamage；单位 hp≤0 直接移出 | 单位 damaged/重伤精灵 + 档位接入（C6） |
  | 8 | 阵亡/被毁 | — | ❌ 无死亡/爆炸帧序列 | ❌ 死亡即移出 UNITS，无死亡动画 | 死亡/爆炸帧序列 + 死亡播放 |
  | 9 | 阵营色变体 | teamColorKey | ❌ 单位无 red 变体 | ❌ 敌方单位同色 | 单位红方变体精灵（intact/damaged × blue/red/placeholder） |
  | 10 | 打印装配 | — | ✅ 48 帧/台（print_units 图集） | ✅ 装配序列播放 | — |

  落地路线（选型待定，倾向上层）：**A 预烘焙组合帧**——8 车体向 × N 炮塔向 × 状态全部 voxel 渲成静态图集，组合数爆炸、图集体积大；**B 分层实例渲染**——车体/炮塔/炮管/履带拆成独立层精灵，运行时按 heading/aim 分层定位与朝向（沿用现有 putInstance 基向量能力），贴合 rig 既有部件拆分，长期省帧、易扩姿态。需先出 1 台车分层试帧复核再批量。
- 纪律：补丁链 `tools/units_v336_patch.py`，build 脚本顺序登记；不手改 HTML；两次重建 md5 一致、node --check、自检全绿；不 commit/push、不发布。

## v3.34 可玩缺口（摸底登记，供后续排期；v3.35 已闭环项见 v3.35 小节）
- **资源经济**：无资金/矿石采集与消耗；单位/建筑生产不扣费；电力供需 v3.35 仅做最小占位闭环（出力 vs 耗电缺口提示，不切电、不扣费）。
- **胜负判定**：v3.35 已闭环——双方建造场存活跟踪，毁红场=胜/毁蓝场=负，结束态横幅 + 调试口可读胜/负/触发方/时间。
- **敌方进攻压力**：v3.35 仅最简定时增援占位（固定间隔 + 数量上限，远端自由格刷新）；无波次编排、集结点、进攻推进 AI。
- **维修/回收**：受损单位/建筑无维修、抢修、出售拆解回收；血条只展示不恢复。
- **生产/操控完善**：无集结点、编队编组保存、单位路径点途经；运输车载货/卸货之外的后勤闭环未做。
- **信息反馈**：战斗日志、战损统计、小地图威胁提示等可玩反馈缺失；就绪浮层/部署卡片 UI 仍待排版（沿用 v3.33.1 遗留）。

## v3.32 遗留项（如实登记）
- 速度为占位表 `SPEED_BY_KEY`：unit_meta/stats 均无 speed 字段，段时长 = `SEG_DUR / 占位速度`；真实移动速度数值、按地形减速、加速度曲线待接入 meta 并调优。
- 接战边缘格为占位选点：追击环 `[range-0.4, range+1.5]`、后撤环 `≥minRange+0.8`，优先最近目标/最近自身；未考虑掩体、弹道遮挡、射程前沿格可达性权重。
- AI 路径复用 v331 占位 A*；目标移动时仅在旧路径归属于该目标且未走完时沿用，到达/丢失后才重规划；未做行进中动态跟踪目标边距。
- 未做阵型/编队/间距保持；多选各自驶向落点附近（沿用 v331）。
- 追击/后撤的等待超时、避让侧选、代价权重均沿用 v331 占位，待策划调优。
- v3.31 及之前遗留项继续有效。

## v3.30 遗留项（如实登记）
- G1 就绪队列仅支持「完工 → 点就绪卡手动部署」；就绪态防御**无取消 / 拆除**入口（不能退回或丢弃）；多座同型就绪时，点卡部署队列中第一座。
- 选点放置复用既有 `bldBuildMode` ghost / `bldCanPlaceAt` 校验；未做部署路径遮挡 / 视野限制，落点合法性只走既有占地 + 地形 + 占用判定。
- 就绪防御未部署前不在 BUILDINGS 内，故不参与选中 / 血条 / 战斗索敌；亦无「就绪清单」浮层，仅靠卡片角标「就绪」与 `__BUILD.state().ready` 观测。
- 防御线与建筑线共用同一生产队列（Q.queue / Q.job），仅完工分流不同；未做两条独立计时槽位（防御排队会被建筑作业阻塞）。
- 建筑集装箱线自动落位流程未改；v3.29 及之前遗留项继续有效。

## v3.29 遗留项（如实登记）
- F3 移动为首版直线 tween：无寻路 / 避障 / 阵型，多选各自直线驶向落点附近；新指令可覆盖旧移动；空地落点只做可通行 + 占用校验，不做路径可达性校验。
- F4 行驶表现为近似：单精灵在屏幕平面内按行进方向做基向量旋转（非真 3D 炮塔 / 车身转向）；无履带 / 车轮滚动帧动画，靠 tween 相位起伏近似行进；未做地形高度贴合；到格保持最后朝向。
- F2 足迹已 2×2，但精灵画幅 / 图集仍按旧 3×3 裁切，未重切打印厂精灵；视觉占地可能略大于足迹。
- F5 载具货物在车斗只画标签（未叠载具精灵）；敌方载具拒装；已展开建筑（建造场 / 打印厂 / 三座能源站 / 巨炮）一律不可装。
- F6 运行时已不可达 `coilcannon_container`，但 `building_meta.json` / 建筑图集仍残留其类型与 6 精灵槽位，待资产环节重出图集时清掉。
- D3 遗留延续：运输车仍走 legacy `placeBuilding` 完工路径，未真正接入载具卡下单与统一 `startDrive/DRIVES` 开出 tween。
- E2 未重渲：缺专用坦克规格运输车体素 rig（车体 / 驾驶室 / 货斗 / 轮系或履带，对齐坦克 voxel 密度 / 光照 / 色板）；需重跑 `render_units_game_sprites.py` 重出图集 + meta，并复核命中 / 尺寸 / 6 变体（intact/damaged × blue/red/placeholder）。

## v3.28 遗留项（如实登记）
- 运输车仍走 legacy `placeBuilding` 完工路径，未真正接入载具卡下单与统一 `startDrive/DRIVES` 开出 tween。
- D1/D2 动画为第一版近似素材（2D fx 覆盖层：偏移/正弦摆动/变色/呼吸辉光）；无可分离臂件，未做真实机械臂件模型；需帧序列/旋转件资产时另立资产任务。
- 动画遮挡/障碍视线、powerDrain 经济结算仍在 backlog；CSS 进度规则残留在样式表但不产生节点。
- 自检 v327 对相机/首帧 alpha 敏感，已加 focusCell + 0.8s 稳帧；若后续仍偶发误判，再收紧采样口径。

## 色调（2026-12-26 工作区改动，未 commit）

| # | 事项 | 状态 |
|---|------|------|
| P1 | 草色是否再收一档；迷雾杠杆 B（FOG_SHADE 已探索档 0.40→0.55）；水域是否向能量青靠一档 | 待用户确认 |

## v3.37.0 8 向朝向单位图集接入（2026-12-29，代码批次已绿 / 未 commit·未 push·未发布）

### 改动清单（补丁链第 51 步，tools/units_v337_patch.py，build 脚本登记在 v336 之后）
- 注入 `window.__UNIT_DIR_META__`（`build/units_game/unit_dir_meta.json`，9 台 × 5 层 × 8 帧）与 `window.__UNIT_DIR_ATLAS_URL__`（`unit_dir_atlas.png`，data URL），口径沿用 v310 旧图集注入。
- 新增独立 InstancedMesh（`DL`，renderOrder 903）+ 复用既有 `U_VERT/U_FRAG` 着色器；运行时按 `lastHeading`（无则退 `opt.heading`）归一化到 [0,2π)、`k=round(heading/(π/4)) mod 8` 选 8 向帧；按阵营/受损选 layer：blue→intact/damaged，red→red/red_damaged，placeholder→placeholder；锚点偏移沿用既有单位口径（CAM_R 向 `(W/2-anchor[0])*BLD_S_PX*sc`，CAM_U 向 `(anchor[1]-H/2)*BLD_S_PX*sc`），基向量保持轴对齐，不扭转贴图平面。
- 硬性回退：缺台 / 缺 layer / 缺帧 / 缺 atlasRect / meta 或图集未就绪 → 回退旧 `unit_meta.json` 的 `sprites.intact` 单帧直立显示，不抛错、不崩图、不出空白实例；transport 不在 dir meta 内，必然走回退。
- 版本号整串 `3.36.0→3.37.0`（幂等，断言无 `3.36.0` 残留；标题/品牌副标/面板 v 标/UNITS_API.version/`window.__UNITS.version` 均到 3.37.0）。
- 体积：产物 18,836,159 字节（≈17.96 MiB，≤20 MiB 上限），dir 图集保留 PNG，未转 webp。

### 自检结果（如实记录；N2 硬化后复核人复跑数据同口径）
- 两次 `python3 tools/build_units_game.py` 重建产物 md5 一致：`0e87e74b338d567e26d26c9701831d2e`（字节数 18,836,159，≈17.96 MiB，≤20 MiB）。
- node --check：13 个内联 `<script>` 拼 plain `.js` rc=0；1 个 `<script type="module">` 拼 `.mjs` rc=0；importmap JSON 不参与检查。
- 幂等自测：产物 html 串再喂一次 `apply_v337`，返回串与原串相等（无重复注入）；meta 注入 `<script>` ×1、atlas 注入 `<script>` ×1、`const DL =` ×1（JS 内引用另计）。
- Playwright（swiftshader chromium-1169）：READY 全局就绪；**PAGE ERRORS = 0、console.error = 0**。
  - API 抽查：`__UNIT_DIR_META__` 存在且 `units.length === 9`；`__UNIT_DIR_ATLAS_URL__` 为非空 `data:image/png;base64,...`；`__UNITS.version === '3.37.0'`；`__UNIT_DIR__.ready()===true`，keys 9 台。
  - 回退抽查：`frameFor('transport', …)===null`、`frameFor('no_such_unit', …)===null`；blue 完好/受损、red 完好/受损四态均能解析到帧。
  - 实例分层：预置 6 台 + 试 spawn 1 台 p130 共 7 台全部落到 dir 层（`dir=7`），旧单位层 `old=0`（未误落旧单帧）。
  - 截图：`shots/v337/v337_dir_frames.png`（全景）、`shots/v337/v337_dir_unit.png`（单位裁图）；目视多朝向车体落地、无串色/错位/悬空。

### 遗留缺口（第二批增量，v1 仅留接口/注释，未硬编码假动画）
- 炮塔独立回转、炮管俯仰、履带/主动轮滚动、开火后坐 + 炮口焰、阵亡爆炸短帧：均未做；阵亡沿用既有 hp≤0 移出逻辑。
- 受损阈值 v1 取 `hp/maxHp < 0.5`（既有建筑口径 0.4；单位此前无受损判定口径，**待调优**）。
- red 阵营变体在演示局内未专项跑批；layer 选择路径已接 red/red_damaged，待红方单位入图后复核。
- 后续若 dir 帧出现串色/错位/锚点偏移，先核对 meta 的 atlasRect/anchor 与渲染基向量，不改建筑/地形管线。

### 独立复核 N 项 / R 项（结论 PASS-WITH-NITS，无阻断 Bug）
- **N1（遗留）**：2D 像素拾取命中框 / cameo 图标沿用旧 intact 单帧，dir 8 向帧不参与拾取与缩略图；待后续把命中框对齐 dir 帧 atlasRect/anchor。
- **N2（已硬化）**：`apply_v337` 顶部加幂等早退守卫——串内已含 `window.__UNIT_DIR_META__` 时直接 `return s`，不再重复注入 meta/atlas `<script>` 与 DIR 块，也不重复版本 replace；`_rep_once` 断言口径不变。
- **N3（遗留）**：dir 层与旧层各占 UCAP=128 槽位；dir 槽满时该实例被静默丢弃，不降级回退旧层。满载压制口径待后续定。
- **R1（遗留·待实测）**：朝向映射 `k=round(heading/(π/4)) mod 8` 的东/南/对角帧对应关系待游戏内开车实测复核；当前仅静态帧抽查。

## 检查点存档（2026-12-29 13:12 定时任务触发 · 防时长耗尽丢状态）

### 子代理任务状态
- v337 实现/复核 organizer：`o_000S8eHxMtK`；独立审查子代理：`s_000S8Q2MXab`。状态：实现完成 + 独立复核 **PASS-WITH-NITS**（无阻断 Bug，4 项非阻断），均未 commit/push/发布/回访链接。
- 产物 `tactical_grid_v3.html` md5 `0e87e74b338d567e26d26c9701831d2e`（18,836,159 B / 17.96 MiB，≤20 MiB 余量 2.036 MiB），两次重建一致。

### v337 复核非阻断项（第二批处理，不阻断本批）
- **N1 拾取命中框仍用旧单帧**：dir 帧画幅最大 342×181，`unitScreenOf/unitAlphaAt/pickUnitAt` 仍按旧 intact 帧（最大 116×78）框与 alpha，靠边车体像素可能漏选。第二批改按当前 dir 帧 frameSize/anchor/rect 算命中框与采样。
- **N2 插入型锚点二次 apply 重复注入**：生产链路从新鲜基线单次串联，交付物无此问题；仅对已补丁字符串二次 `apply_v337` 不严格幂等。修法：注入锚点加 `if new in s: return s` 早退守卫。
- **N3 超 UCAP(128) 不降级**：dir 实例满后后续单位既不进 DL 也不回退旧层、不绘制。修法：溢出回退旧 `putInstance` 兜底或暴露上限告警。
- **R1 朝向映射待人工实测**：代码 `heading=atan2(dr,dc)`、`k=round(heading/(π/4)) mod 8`，生成器帧 `k↔yaw_deg=k*45°`；静态截图无法判定前向轴符号是否有 90° 偏置/镜像/反置。需游戏内让单位向东/向南行驶核对车头炮管朝向，对角 45/135/225/315 抽查。

### 本批次已落地文件（v337 + 资产 v1）
- 新增：`tools/units_v337_patch.py`（第 51 步）、`tools/shot_v337_dir.py`、`concept_ai_v3/units/stack/render_unit_game_frames.py`（8 向帧生成器）、`build/units_game/unit_dir_atlas.png`（2048×7409，3.42 MB）、`build/units_game/unit_dir_meta.json`（9 台 ×5 层 ×8 帧 = 360 帧）。
- 改动：`tools/build_units_game.py`（第 51 步登记）。
- 其余 git status 中 modified/untracked 为既有批次基线（地形/异形/建筑/打印帧/历史补丁/截图），非本批半成品。

### 半成品残留核查（13:12）
- 无 `*.bak/*.tmp/*~/*.orig`；v337 补丁与 frames 生成器 `ast.parse` 通过；产物 md5 与双重建记录一致；仓库内无本批临时脚本（/tmp spike 在仓库外）。
- 待办：#39 分层资产（主代理）、#40 分层运行时（子代理，schema 冻结后）、#38 批次门禁（两次重建 md5 / node --check / Playwright 无错 / 覆盖发布 app_17mrkskd8vn）。

### 第二批分层 spike（13:07–13:15，已验证可行，未出批量图集）
- 分层归属：BODY=hull+4 履带+4 主动轮；TURRET=turret+aa_mount+searchlight+fan_l/r；BARREL=gun+aa_barrel。
- 复制 ld 置零非层 vols 即出单层；共享整车 fit 下三层重合成 alpha 零失配、目视与整车一致（max diff 241/mean 3.24，差在层间描边/深度序）。
- 待定调线：炮塔独立回转（烘焙相对方位 8 帧 vs 单张中性帧+运行时屏幕平面旋转）；炮管俯仰少量帧；主动轮 2 帧循环；炮口焰/爆炸优先复用既有 BURSTS 粒子，残骸复用受损车体变体。

## v3.38 第二批分层动作（2026-12-29 13:23 续，进行中）

### spike2 复核（/tmp/spike_layers2.py → /tmp/layer2_sheet.png）
- 共享整车 fit 下 BODY / TURRET 两层重合成：alpha 失配 0，max/mean diff 241/2.82（层间描边/深度序），拆分可行。
- 屏幕投影锚点已通：`_compose_rig_transforms` 出 `pivotW`，render_scene 的 mapper 投影到屏幕；p130 中性姿态 turret pivotW 世界(64,43.5,33)→屏幕(50.6,29.1)，gun pivotW(88,43.5,41)→(61.8,30.1)。
- 已验证 `angles_deg` 可驱动 turret 绕 z、gun 绕 y（父级递归带动子件）。

### 部件分组规则（9 台拓扑核对后定）
- BODY：hull、track_*、wheel_*、sprocket_*、power_module、wing_l/r、buffer_*、anchor_*（固定车体件）。
- TURRET：name==turret，及 parent∈TURRET 的子件（aa_mount/aa_barrel/eo_mast/searchlight/fan_*/gun_l/gun_r/optic）。
- GUN/俯仰：axis=y 且 parent∈TURRET（gun/gun_l/gun_r/optic）；coilgun 的 gun 虽 parent=None，按 name 前缀 gun 特例归入 GUN。
- 无 turret 头的车（p79 导弹车 launcher、c67 gun/pod/ring/buffer/anchor）**v2 不分层**，回退 v1 整车 8 向帧（同 transport 口径）。
- 带 turret 的 7 台：p130 / t100 / lancex / a7 / t09 / 490m / coilgun。

### 路线决策（待 #40 运行时联调确认）
- 路线 B（中性单帧 + 运行时屏幕平面绕炮塔枢轴旋转）：图集轻，TURRET 层出中性 1 帧 + 俯仰 level/up/down 3 帧；BODY 层复用 v1 8 向帧。
- 弃路线 A（烘焙炮塔相对方位 8 帧）：8 车体向 × 8 炮塔向组合图集爆炸，且引擎当前实例为轴对齐四象限，无逐实例旋转。
- 待定：俯仰帧数、主动轮 2 帧循环是否进 v2；炮口焰/阵亡爆炸复用 BURSTS 粒子 + 受损车体残骸，先不补精灵序列。

### 缺口 / 风险
- 运行时 #40 需为 TURRET/GUN 层加独立 InstancedMesh + 逐实例 2D 旋转（当前 shader 仅 CAM_R/CAM_U 轴对齐基向量）；离线 meta 须带炮塔枢轴相对车体中心锚点的屏幕偏移。
- p79/c67 分层留待后续（无 turret 拓扑，需另起发射架/浮筒分组）。

### 分层图集已出（13:27，主代理资产线）
- 生成器 `concept_ai_v3/units/stack/render_unit_game_layers.py`（独立图集，不覆盖 v1 dir）。
- 产物：`build/units_game/unit_layer_atlas.png`（2048×7993，2.44 MB）+ `unit_layer_meta.json`；7 台带炮塔车，body=280（5 变体×8 向）、turret=105（5 变体×level/up/down），共 385 帧无缺帧。
- 收录：p130/t100/lancex/a7/t09/490m/coilgun；p79/c67 无 turret 头，meta 不收录，运行时回退 v1 整车 8 向帧。
- meta 字段：frameSize/anchor（车体中心）、`turretPivot`（炮塔枢轴屏幕偏移，中性姿态）、`body.{variant}[8]`、`turret.{variant}.{level|up|down}`；rect 含 atlasRect/anchor/localBBox/topPx。
- 复核：7 台 BODY/TURRET 重合成 alpha 失配 0、mean diff 0.17–0.80；俯仰 level/up/down 由主炮管 gun*/optic 角度驱动（limits 内），aa_barrel 不参与俯仰。
- 风险：再嵌一张 2.44MB 图集，产物需 ≤20MiB；超限则 body 图集转 webp 或复用 v1 整帧（gate #38 校验）。

### #40 运行时接线契约（交子代理前冻结）
- 新独立 InstancedMesh 复用 U_VERT/U_FRAG；BODY 层选帧口径同 v337（lastHeading/阵营/受损），TURRET 层按 aimHeading 相对车体绕 `turretPivot` 屏幕平面旋转（CPU 转基向量，不改 shader）；俯仰帧按目标高低角选 level/up/down。
- 回退：layer meta 缺台/缺帧/图集未就绪 → v1 dir 帧；p79/c67/transport 本就走 v1。
- 待接：履带/主动轮滚动（wheelPhase）、开火后坐 + 炮口焰（复用 BURSTS）、阵亡爆炸/残骸（复用受损车体 + 粒子）。

### #40 接线已委派（13:28，监工侧）
- 复用 organizer `o_000S8eHxMtK`（v337 上下文保留），步骤 52 `tools/units_v338_patch.py`，版本 3.38.0；BODY/TURRET 分层 InstancedMesh + 炮塔屏幕平面旋转（CPU 基向量，shader 不改）。
- 回退口径：layer meta 缺台/缺帧 → v1 dir 整车帧；p79/c67/transport 走 dir。
- 本轮不做：履带轮滚动、后坐炮焰、阵亡残骸；待独立复核子代理复审。

## v3.38.0 第二批分层接线（2026-12-29 13:33–13:47，已落地，自检全绿）

### 改动清单（第 52 步，route B，不改 GLSL）
- 新补丁 `tools/units_v338_patch.py`（`apply_v338(s, R=None, cut=None)`）；`tools/build_units_game.py` 在第 51 步 v337 之后登记 import + apply；前 51 步未改。
- 注入 `window.__UNIT_LAYER_META__`（7 台）+ `window.__UNIT_LAYER_ATLAS_URL__`（layer atlas data URL）。
- 新增两个独立 InstancedMesh：**BL**（车体，renderOrder 904）+ **TL**（炮塔，renderOrder 905），各自独立 ShaderMaterial、共用同一张 layer atlas 纹理，复用 `U_VERT/U_FRAG`。
- BODY 选帧：variant 复用 `dirLayerOf`（blue→intact/damaged，red→red/red_damaged，placeholder→placeholder），`body[variant][k]`，`k=dirHeadingK(heading)`；定位/锚点口径照 v337 `putDirInstance`。
- TURRET：不按朝向切帧，运行时屏幕平面绕枢轴 2D 旋转。`aim=atan2(t.row-u.row, t.col-u.col)`（目标缺失退 lastHeading）；俯仰档按 `u.pitch` 阈值 `>0.15rad→up`、`<-0.15rad→down`、其余 `level`；枢轴世界 = 车体锚点 + `turretPivot` 偏移；CPU 转基向量 `R'=cosθ·CAM_R+sinθ·CAM_U`、`U'=-sinθ·CAM_R+cosθ·CAM_U`，炮塔 anchor/pivot 偏移在旋转后局部基内计算。
- 回退链：layer 命中 → BL+TL；否则 v337 `dirFrameFor` → DL 整车帧；再不行旧 uMesh 单帧。任一缺台/缺 variant/缺 body 帧/缺 turret 帧/缺 atlasRect/meta 或图集未就绪 → 整台回退（炮塔不单独挂出，避免双影/悬空）。DRIVES 在途沿用 v337 dir 回退，不进分层，避免双影。
- 观测口 `window.__UNIT_LAYER__`：`ready/meta/bodyCount/turretCount/frameFor/keys`。
- 版本整串 `3.37.0→3.38.0`（幂等，断言无 3.37.0 残留）。

### 自检数据（两次重建确定性 + node + Playwright）
- 两次 `python3 tools/build_units_game.py` 产物 md5 一致：`2990c0858dd0396a4fa3b2aa102143d0`；产物 **19,714,201 字节**（≈18.80 MiB，≤20,971,520 字节 / 20 MiB 硬上限）。
- **图集转 webp**：layer PNG 直嵌约 22.09MB 超限，注入侧 Pillow 转 **webp q≈76**（mime `data:image/webp;base64,`）；dir 图集保持 v337 PNG 不动。注入 webp payload md5 `15f64b261a0a9218f2e52bb568d3dc23`；源 PNG md5 `1e0e7b8c5607c0fe34852fd9f03713a9`；解码尺寸 2048×7993 与 meta 一致。
- `node --check`（`tools/v338_nodecheck.py`，importmap JSON 不参与）：plain 15 + module 1，全部 rc=0。
- Playwright（`tools/shot_v338.py`，file://，chromium-1169 swiftshader）：**PAGE ERRORS = 0、console.error = 0**。
  - `__UNIT_LAYER_META__.units.length===7`；`__UNIT_DIR_META__.units.length===9`；`__UNITS.version==='3.38.0'`；`__UNIT_LAYER__.ready()===true`。
  - layer meta 注入 JSON 与磁盘深比较一致。
  - 7 台分层单位（p130/t100/lancex/a7/t09/490m/coilgun）`frameFor` 非空；c67/p79/transport `frameFor` 为 null（走 dir/旧帧回退，不进新层）。
  - 实测计数（末次运行）：`body=17 turret=17 dir=2 old=0`（body/turret 计数相等，旧单帧层 0；dir 槽为 p79 等回退台；红方 AI 单位在场导致 body/dir 计数随局况小幅波动，另两次分别为 16/16/3、17/17/2）。
  - 截图：`shots/v338/v338_layers_full.png`（全景）、`shots/v338/v338_layer_unit.png`（分层单位裁图）。目视：车体/炮塔基本对位，未见明显串色/悬空/双影；长身管 coilgun 姿态见待复核项。

### 遗留缺口 / 待复核
- **俯仰阈值口径待调优**：`u.pitch` ±0.15rad（≈8.6°）分档为占位；未按主炮管 gun*/optic 实际 limits 映射，高低角仅取 u.pitch，未用目标高低角；连续俯仰角度插值未做。
- **炮塔屏幕平面旋转与等距投影匹配度待复核**：路线 B 在屏幕 2D 平面绕枢轴旋转，未校正等距投影 45°/30° 的轴向偏置；长身管 coilgun 在无目标（aim=heading=0）时外观偏竖直，需游戏内对准车体朝向实测复核是否存在枢轴/锚点错位。
- **回退台**：p79/c67 无 turret 拓扑，本轮不分层（走 dir 整车帧）；transport 走旧单帧；后续若分层需另起发射架/浮筒分组。
- **后续批次**：履带/主动轮滚动、开火后坐 + 炮口焰、阵亡爆炸残骸帧；本轮均未做，阵亡沿用 hp≤0 移出。
- **v337 遗留延续**：N1 拾取框/cameo 旧单帧；N3 超 UCAP 不降级；R1 8 向朝向映射待开车实测。本轮不顺带修。


## 检查点存档（2026-12-29 13:47 定时任务触发 · 防时长耗尽丢状态）

### 子代理状态
- v338（#40）organizer `o_000S8eHxMtK`：**95% 仍在执行**，未提交结论；独立复核子代理尚未派发。
- v337 已收口 PASS-WITH-NITS（未 commit/push/发布）。

### 已落地 / 已核验（13:47 主代理复核）
- 补丁：`tools/units_v338_patch.py`（第 52 步），`tools/build_units_game.py` 已登记 import+apply；`ast.parse` 通过。
- 产物 `tactical_grid_v3.html`：19,714,201 B（18.80 MiB），md5 `2990c0858dd0396a4fa3b2aa102143d0`，双重建一致；≤20MiB 余量 1,257,319 B（1.26MB）。layer 图集注入前 PNG 直嵌约 22.09MB 超限，注入侧 Pillow 转 webp q76（mime 随 webp）；dir 图集保持 v337 PNG。
- 版本串 3.38.0 标签 18 处；grep 到的 1 处 3.37.0 为 base64 图集载荷内巧合子串，非真实版本残留。
- Playwright 自检（organizer 记录）：layerN=7 / dirN=9 / ver=3.38.0 / layerReady=true；body=17 / turret=17 / dir=2 / old=0；c67/p79/transport frameFor=null 走 dir/旧帧回退；layer meta 与磁盘一致。
- 离线资产：`unit_layer_atlas.png` 2048×7993 / 2.44MB + `unit_layer_meta.json`；7 台分层、385 帧无缺帧；dir 9 台整车帧不变。

### 待闭环（勿在归档时误判为已完成）
- organizer 收尾：目视对齐/炮塔朝向复核；coilgun 长身管与离线 sheet 外观有差异（路线 B 屏幕平面旋转未校正等距轴向偏置，列为待复核）；fog shade 偏暗，需对比 v337 截图亮度确认无串色/错位/悬空/双影。
- v338 独立复核子代理复审；gate #38 全量门禁（两次重建 md5 / node --check / Playwright 无错 / ≤20MiB）绿后才覆盖发布 app_17mrkskd8vn。
- 本轮未做（后续批次）：履带/主动轮滚动循环、开火后坐+炮口焰、阵亡爆炸/残骸；俯仰高低角档位为占位阈值待映射主炮管 limits。
- 残留：无 `.bak/.tmp/~/.orig`；未 commit/push/发布/回访链接。

## v3.38.0 推送 + 发布（2026-12-30 13:0x，用户拍板：以后每版本/每次更新都推送并发布）
- 快验全绿：两次重建 md5 一致 `2990c0858dd0396a4fa3b2aa102143d0`；node --check rc=0；Playwright PAGE ERRORS/console.error 0；产物 19,714,201 B（18.80 MiB ≤20MiB）。
- Git：commit `ece31c8`（v3.38.0，234 文件），已 push `origin/main`（da4fac6..ece31c8）。
- 在线发布：`lark-cli html +publish --app-id app_17mrkskd8vn`，ok:true，链接不变 https://4mmu3rhg9cmdy.doubao.link/app/app_17mrkskd8vn ；未回访链接。
- 后续批次遗留（不阻断本次发布）：履带/主动轮滚动、开火后坐+炮口焰、阵亡爆炸残骸；俯仰档位占位阈值待映射 limits；coilgun 长身管等距偏置待实测复核；N1 拾取框/N3 超容量/R1 朝向实测。
