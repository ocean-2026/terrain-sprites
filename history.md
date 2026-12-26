
terrain-sprites[易错点] 给 `<script type="module">` 大脚本做 node 语法检查必须存成 .mjs（`node --check x.mjs`）；`.js` 走 CommonJS/sloppy 解析，模块内 `export`/顶层 await 之类差异会漏报（本次 syncUnitLayer 少/多大括号，.js 报 OK、.mjs 才报 Unexpected token 'function'）。
terrain-sprites[易错点] `window.__UNITS.version` 由 v3.12 一行三元式按 `String(window.__PRINT.version).indexOf('1.1')===0` 判定 → 只要给 `__PRINT.version` 升到 1.2.0 就会回落到 '3.11.1'；bump `__PRINT.version` 时要同步把判定前缀改成 '1.'。
terrain-sprites[易错点] Playwright `pg.evaluate("...({}).490m...")` 里 `.490m` 是非法 JS 属性名 → 必须写 `['490m']`。
terrain-sprites[易错点] 用 `pkill -f "shot_print_v39"` 会连带杀掉自己这条 bash（命令行里含同串）→ 用字符类 `shot_print_v3[9]`；但 pkill 的模式仍会匹配命令行里的 `shot_print_v3[9]`（正则 [9] == '9'）→ 直接按 pid kill 或不 pkill。
