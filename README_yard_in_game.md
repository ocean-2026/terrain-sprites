# 盟军建造场（Construction Yard）· 接入 TACTICAL GRID v3（4×4 格）

产物：`tactical_grid_v3_yard.html`（自包含单文件，旧的 `tactical_grid_v3.html` 未改动）

## 1. 改了什么
| 项 | 内容 |
| --- | --- |
| 基座 | rig 地台由 131×90 长方形改为 **130×130 正方形**（`W,L,H=136,136,64`，L2..L6 用 `export_part(origin=(0,20,0))` 整体 +y 平移 20 居中；L1 重写为方地台） |
| 投影 | 与游戏完全同契约：iso 2:1 · yaw 45° · pitch 30°（squash=0.5）· `S=2.78 atlas px/vox`；1 格 = 128×64 atlas px，4×4 底菱形 = **512×256**，anchor = 底菱形中心 `[256, 374]`，画布 512×503（高 = anchor_y + 128） |
| 精灵 | `units/sprites/game_yard/yard_sprite_{blue,red,placeholder,damaged_blue,damaged_red,damaged_placeholder}.png`，由 `units/stack/render_yard_game_sprite.py` 生成（红方/占位变体在 rig 体素层替换阵营色后重渲；受损态 = 去饱和+压暗+焦斑+余烬） |
| 图集 | `build/building_atlas_v3_yard.png`：原 4096×1500 图集底部追加 6 个精灵（`[4+i*516, 1504, 512, 503]`）→ **4096×2011**，120 sprites |
| meta | `types` 追加 `construction_yard`（`nameZh: 盟军建造场`，`category: command`，`size: [4,4]`，6 条 sprites 映射）；`sprites` 追加 6 条（含 `atlasRect/anchor/footprint/topPx/localBBox`） |
| 运行期 | `V3_SHORT` 加「建造场」；`restoreBase` 包装：预置 17 座后 `findYardSite()` 按偏好偏移 `[[12,2],[12,-1],[-5,0],[-5,3],[3,8],…]` 找第一个合法 4×4 地块放建造场（本图落在 base(121,101)+[3,8] = **(124,109)**），RESET BASE 同样会带上它；`BLD_API` 的 BUILD 列表自动多出第 18 项「盟军建造场 4×4 · CMD」 |
| 文案 | 底栏 18 TYPES · 120 SPR；MAP DATA BLD ATLAS 4096×2011 · 120 SPR；RESET BASE tooltip 改为 18 类 / 57 格 |

## 2. 自检结果（headless Chromium + SwiftShader）
- `BUILDINGS 18 · 57 CELLS`（原 17 座 41 格 + 建造场 16 格 = 57）；`STATES 18 INTACT · 0 DMG`
- `stats().byType.construction_yard = 1`；`BUILD.types.construction_yard.size = [4,4]`
- `BUILD.spriteId` 解析：intact→`construction_yard_intact`、red→`construction_yard_intact_red`、damaged→`construction_yard_damaged`；6 个精灵 id 全部在 `BUILD_SPR` 中
- BUILD 面板 18 个按钮，最后一项 title = `盟军建造场 Construction Yard · 4×4`
- 截图：`shots/yard_in_game_full.png`（全景）、`shots/yard_in_game_closeup.png`（特写）、`shots/yard_in_game_zoom.png`（2× 裁剪）

## 3. 复现
```bash
cd terrain-sprites/concept_ai_v3/units/stack
python3 build_construction_yard_rig.py                       # 方形地台 rig
cd ../.. && python3 stack/tools/articulate.py rigs/construction_yard_rig/rig.json --check --atlas \
  --preview rigs/construction_yard_rig/rig_check.png \
  --html rigs/construction_yard_rig/construction_yard_viewer.html --title "盟军建造场 · Construction Yard"
python3 stack/patch_yard_viewer.py                            # 层秩 Explode + 中文层名
python3 stack/render_yard_game_sprite.py                      # 6 变体游戏精灵
python3 stack/integrate_yard_into_game.py                     # 图集/meta/运行期 → tactical_grid_v3_yard.html
```
