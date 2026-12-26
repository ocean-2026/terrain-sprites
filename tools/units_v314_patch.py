# -*- coding: utf-8 -*-
"""v3.14 补丁：2×2 防御建筑「电磁线圈巨炮」（key = coilcannon）+ 折叠集装箱 coilcannon_container。

叠在 `apply_v313` 之后（`tools/build_units_game.py` 第 27 步）。
精灵 / 图集 / building_meta / 展开动画（unfold_game_atlas.webp + anim_meta）由
`stack/render_units_game_sprites.py`（ASSETS + THEORY）与 `stack/render_unfold_game_frames.py`（TARGETS）产出，
JS 侧 type 表来自 `window.__BUILDING_META__` 自动注入；本补丁把新类型挂进各处硬编码名单与右栏「防御」页签：

  1) UNFOLD_TYPES / v39IsContainer / U.containerTypes 追加 coilcannon_container
  2) V3_SHORT 短名；FOG_R 视野半径；BLD_HP_MAX 血量上限；isBuilding 名单（2 处）追加 coilcannon
  3) v3.11 生产表 PROD 追加 { coilcannon_container → coilcannon, 10 s, tab: 'defense' }
  4) 右栏「防御」页签：buildCards() 把 tab='defense' 的卡建到 #defense-grid（去 EMPTY 占位），
     页签计数 ra-n-defense、卡片悬停/点按说明、syncCards / __BUILD.state 选择器覆盖防御网格、
     DESC.defense 文案替换为真实说明；版本号 3.13.0 → 3.14.0
"""
from __future__ import annotations


def apply_v314(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 集装箱名单 ----
    rep("const UNFOLD_TYPES = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];",
        "const UNFOLD_TYPES = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container', 'coilcannon_container'];",
        "v314-unfold-types")
    rep("  return t === 'yard_container' || t === 'printer_container' || t === 'fusion_container' || t === 'ring_container' || t === 'antimatter_container';",
        "  return t === 'yard_container' || t === 'printer_container' || t === 'fusion_container' || t === 'ring_container' || t === 'antimatter_container' || t === 'coilcannon_container';",
        "v314-v39IsContainer")
    rep("U.containerTypes = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];",
        "U.containerTypes = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container', 'coilcannon_container'];",
        "v314-containerTypes")

    # ---- 2) 短名 / 视野 / 血量 / isBuilding ----
    rep("    fusion_container: '聚变站箱', ring_container: '约束环箱', antimatter_container: '反物质箱',\n    transport: '运输车',",
        "    fusion_container: '聚变站箱', ring_container: '约束环箱', antimatter_container: '反物质箱',\n"
        "    coilcannon: '线圈巨炮', coilcannon_container: '线圈巨炮箱',\n    transport: '运输车',",
        "v314-short")
    rep("antimatter_container: 5.5, transport: 3.0 };",
        "antimatter_container: 5.5, coilcannon: 6.0, coilcannon_container: 4.5, transport: 3.0 };",
        "v314-fogr")
    rep("antimatter_container: 1100, transport: 320 };",
        "antimatter_container: 1100, coilcannon: 1200, coilcannon_container: 600, transport: 320 };",
        "v314-hpmax")
    rep("t === 'antimatter_plant';\n  function initBldHp(b) {",
        "t === 'antimatter_plant' || t === 'coilcannon';\n  function initBldHp(b) {",
        "v314-isbld-1")
    rep("t === 'antimatter_plant';\n  const cellOfB312 = (b) =>",
        "t === 'antimatter_plant' || t === 'coilcannon';\n  const cellOfB312 = (b) =>",
        "v314-isbld-2")

    # ---- 3) PROD 表 + 防御页签卡 ----
    rep("    { c: 'antimatter_container', b: 'antimatter_plant',  zh: '反物质箱', time: 14.0 },\n  ];",
        "    { c: 'antimatter_container', b: 'antimatter_plant',  zh: '反物质箱', time: 14.0 },\n"
        "    { c: 'coilcannon_container', b: 'coilcannon',       zh: '线圈巨炮箱', time: 10.0, tab: 'defense' },   /* v3.14：防御页签 */\n  ];",
        "v314-prod")

    rep("""  function buildCards() {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    grid.innerHTML = '';
    for (const p of PROD) {""",
        """  function buildCards() {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    grid.innerHTML = '';
    const dgrid = document.getElementById('defense-grid');            /* v3.14：防御页签网格 */
    if (dgrid) { dgrid.innerHTML = ''; dgrid.classList.remove('is-empty'); dgrid.dataset.empty = 'false'; }
    for (const p of PROD) {""",
        "v314-buildcards-head")

    rep("      btn.addEventListener('mouseenter', () => { if (curTab() === 'build') showProdDesc(p); });\n"
        "      btn.addEventListener('mouseleave', () => resetBuildDesc());\n"
        "      btn.addEventListener('pointerdown', () => { if (curTab() === 'build') showProdDesc(p); });\n"
        "      grid.appendChild(btn);",
        "      btn.addEventListener('mouseenter', () => { if (curTab() === 'build' || curTab() === 'defense') showProdDesc(p); });\n"
        "      btn.addEventListener('mouseleave', () => resetBuildDesc());\n"
        "      btn.addEventListener('pointerdown', () => { if (curTab() === 'build' || curTab() === 'defense') showProdDesc(p); });\n"
        "      (p.tab === 'defense' && dgrid ? dgrid : grid).appendChild(btn);",
        "v314-card-listeners")

    rep("    const nb = document.getElementById('ra-n-build'); if (nb) nb.textContent = String(grid.querySelectorAll('.build-item').length);",
        "    const nb = document.getElementById('ra-n-build'); if (nb) nb.textContent = String(grid.querySelectorAll('.build-item').length);\n"
        "    const nd = document.getElementById('ra-n-defense'); if (nd) nd.textContent = String(dgrid ? dgrid.querySelectorAll('.build-item').length : 0);",
        "v314-n-defense")

    # syncCards / __BUILD.state 覆盖防御网格
    rep("""  function syncCards(force) {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    grid.querySelectorAll('.prod-item').forEach((el) => {""",
        """  function syncCards(force) {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    document.querySelectorAll('#ra-body .prod-item').forEach((el) => {""",
        "v314-synccards")
    rep("      const cards = [...document.querySelectorAll('#build-grid .prod-item')].map((el) => ({",
        "      const cards = [...document.querySelectorAll('#ra-body .prod-item')].map((el) => ({",
        "v314-state-cards")
    rep("    prod: () => PROD.map((p) => ({ c: p.c, b: p.b, zh: p.zh, time: p.time, price: null })),",
        "    prod: () => PROD.map((p) => ({ c: p.c, b: p.b, zh: p.zh, time: p.time, price: null, tab: p.tab || 'build' })),",
        "v314-prod-api")

    # ---- 4) 说明文案 / 页签切换 ----
    rep("  function resetBuildDesc() { if (curTab() === 'build') setRaDesc('建筑 · BUILD', DB_DEFAULT); }",
        "  const DB_DEFAULT_D = '防御只能造防御建筑集装箱：点卡按时间生产（可排队；再点一次取消），完工后自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。落地后选中按 D 展开为电磁线圈巨炮（2×2 固定攻城炮：超远程 · 慢射速 · 高单发伤害）。';\n"
        "  function resetBuildDesc() { if (curTab() === 'build') setRaDesc('建筑 · BUILD', DB_DEFAULT); else if (curTab() === 'defense') setRaDesc('防御 · DEFENSE', DB_DEFAULT_D); }",
        "v314-resetdesc")
    rep("  document.querySelectorAll('#ra-tabs .ra-tab').forEach((tb) => tb.addEventListener('click', () => { if (tb.dataset.tab === 'build') setTimeout(resetBuildDesc, 0); }));",
        "  document.querySelectorAll('#ra-tabs .ra-tab').forEach((tb) => tb.addEventListener('click', () => { if (tb.dataset.tab === 'build' || tb.dataset.tab === 'defense') setTimeout(resetBuildDesc, 0); }));",
        "v314-tabclick")
    rep("      defense: { t: '防御 · DEFENSE', b: '防御栏位为空（EMPTY）：暂无防御设施。' },",
        "      defense: { t: '防御 · DEFENSE', b: '防御建筑：电磁线圈巨炮（2×2 固定攻城炮 · 超远程 / 慢射速 / 高单发伤害）。只能由建造场生产其折叠集装箱（防御页签 → 线圈巨炮箱 → 10 s）→ 完工自动落在建造场周围 → 落地后选中按 D 展开。' },",
        "v314-desc-defense")

    # ---- 5) 版本号 3.13.0 → 3.14.0 ----
    n0 = s.count("3.13.0")
    assert n0 >= 8, ("v314-version-count", n0)
    s = s.replace("3.13.0", "3.14.0")
    assert s.count("UNITS v3.14.0") >= 5 and "3.13.0" not in s, "v314 version not applied"
    assert "version: '3.14.0', types: BLD_META.types" in s and "U.version = '3.14.0';" in s and "window.__UNITS.version = '3.14.0'" in s, "v314 api version not applied"
    # 兜底断言：新类型/精灵已注入
    assert '"type": "coilcannon"' in s and '"type": "coilcannon_container"' in s, "v314 coilcannon meta missing"
    assert '"coilcannon_container": {"unfold":' in s, "v314 coilcannon unfold seq missing in anim meta"
    return s