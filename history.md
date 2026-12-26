
terrain-sprites[易错点] 给 `<script type="module">` 大脚本做 node 语法检查必须存成 .mjs（`node --check x.mjs`）；`.js` 走 CommonJS/sloppy 解析，模块内 `export`/顶层 await 之类差异会漏报（本次 syncUnitLayer 少/多大括号，.js 报 OK、.mjs 才报 Unexpected token 'function'）。
terrain-sprites[易错点] `window.__UNITS.version` 由 v3.12 一行三元式按 `String(window.__PRINT.version).indexOf('1.1')===0` 判定 → 只要给 `__PRINT.version` 升到 1.2.0 就会回落到 '3.11.1'；bump `__PRINT.version` 时要同步把判定前缀改成 '1.'。
terrain-sprites[易错点] Playwright `pg.evaluate("...({}).490m...")` 里 `.490m` 是非法 JS 属性名 → 必须写 `['490m']`。
terrain-sprites[易错点] 用 `pkill -f "shot_print_v39"` 会连带杀掉自己这条 bash（命令行里含同串）→ 用字符类 `shot_print_v3[9]`；但 pkill 的模式仍会匹配命令行里的 `shot_print_v3[9]`（正则 [9] == '9'）→ 直接按 pid kill 或不 pkill。
terrain-sprites[易错点] 展开/动画 8 列图集是 `W = max(COLS*bw)` 全局取宽：只要有一条序列画幅变宽（v3.17 coilcannon 384 宽 → COLS*384=3072），整个 atlas 从 2048 宽变 4096（未超 4096 上限），webp 体积 q90→q82 分支照常兜底（5288→5345 KB）；加宽前先估 `COLS*bw` 与 `H` 别超 4096×16383。
terrain-sprites[易错点] 宽画幅（`w` > 128×占地格数）要用 `fold_unfold.game_fit` 的新 `cells` 键 + `render_units_game_sprites.rig_layout(..., w_px=)` + `ASSETS["coilcannon"]["wpx"]=384` 三处一起改；否则 `cell = w//128` 会把底菱形半高算成 32*3，或 main 里 `assert w == 128*cell` 直接炸。
terrain-sprites[易错点] fold 渲染终帧/静态精灵要先用 numpy 量四边不透明像素（`al[0].sum()` 等必须为 0，localBBox 距边 ≥4px）再进游戏，否则「炮口贴右边界被截」只有等到看截图才发现（v3.17 前 256 画幅 rightcol=15 贴边）。
terrain-sprites[易错点] smoke 里给游戏内建筑截图做亮度/饱和度断言时，落点必须在己方视野半径内（§v3.17 试过距建造场 6.5 格 → 落在迷雾里，截屏全黑亮度 0 → 断言失败）；放到 ~4.6 格即可，同时避免与建造场精灵视觉重叠。
