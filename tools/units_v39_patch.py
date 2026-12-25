#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.9/v3.9.1 补丁：去掉格子选中 / 3D 打印厂逐层打印运输车。
v3.9.1 修正：折叠集装箱是「建筑」（归「建筑」页签、计入 BUILDINGS），只有运输车才是「载具/单位」（载具页签只列运输车）。

在 build_units_game.py 中 apply_v38 之后调用 apply_v39(s)。自带本地 rep/cut，只操作并返回自己的 s。
改动点（全部断言唯一命中）：
  1) placeHover → 恒隐藏（去掉青色格子高亮 / 选中格子的功能）
  2) 右栏：建筑页签 = 5 座建筑 + 5 种折叠集装箱（均可在建筑栏点击放置，计入 BUILDINGS）；载具页签只列「运输车」（不可购买，由打印厂制造）；统计新增 VEHICLES 行
  3) 选中提示文案：折叠集装箱 = BUILDING · … · D 展开；运输车 = VEHICLE · 运输车；选中打印厂提示 T 打印运输车
  4) pickAnim：打印厂 printT 存在时播 print 序列（逐层打印运输车动画帧）
  5) V39_JS：v39StartPrint / v39Tick（打完在旁边空地生成 transport 单位）/ 浮动按钮 print-btn / T 键 / __UNITS 扩展（version 3.9.0）
  6) FOG_R / BLD_HP_MAX / V3_SHORT / 血条宽度 追加 transport
"""
from __future__ import annotations


def apply_v39(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    def cut(a, b, new, label=""):
        nonlocal s
        i = s.find(a); assert i >= 0 and s.count(a) == 1, f"[{label}] start anchor x{s.count(a)}"
        j = s.find(b, i); assert j > i, f"[{label}] end anchor"
        s = s[:i] + new + s[j + len(b):]

    # =====================================================================
    # 1) 去掉「选中格子」：placeHover 恒隐藏 hoverBox（v3.6 指针高亮格子四边形）
    # =====================================================================
    cut('''function placeHover(tile) {
  if (!tile) { hoverBox.visible = false; return; }''',
        '''  posAttr.needsUpdate = true;
  hoverBox.visible = true;
}''',
        '''function placeHover(tile) {
  /* v3.9：不再保留「选中格子」——悬停/点击地面不再高亮青色格子框 */
  hoverBox.visible = false;
}''', 'placeHover')

    # =====================================================================
    # 2) 右栏：集装箱 → 载具（单位）页签；统计只数建筑 + 新增 UNITS 行
    # =====================================================================
    # 2.1 统计 HTML：STATES 行后追加 UNITS 行
    rep('''      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>''',
        '''      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
      <div class="kv"><span class="k">VEHICLES</span><span class="v" id="ro-units">--</span></div>
    </div>''', 'stats-html')

    # 2.2 buildingStats：跳过单位（集装箱 / 运输车）；total 由 intact+damaged 得出
    rep('''  for (const b of BUILDINGS) {
    if (b.state === 'damaged') damaged++; else intact++;''',
        '''  for (const b of BUILDINGS) {
    if (v39IsUnit(b.type)) continue;            /* v3.9.1：只有运输车是单位（载具），不计入建筑；折叠集装箱是建筑 */
    if (b.state === 'damaged') damaged++; else intact++;''', 'bstats-skip')
    rep("  return { total: BUILDINGS.length, intact, damaged, cells, red, types: Object.keys(byType).length, byType, removedObjects: bldRemovedObjects };",
        "  return { total: intact + damaged, intact, damaged, cells, red, types: Object.keys(byType).length, byType, removedObjects: bldRemovedObjects };",
        'bstats-total')
    rep('''  if (e2) e2.textContent = `${st.intact} INTACT · ${st.damaged} DMG`;
}''',
        '''  if (e2) e2.textContent = `${st.intact} INTACT · ${st.damaged} DMG`;
  const e3 = document.getElementById('ro-units');
  if (e3) {
    let trk = 0;
    for (const b of BUILDINGS) { if (b.type === 'transport') trk++; }
    e3.textContent = `${trk} 车`;
  }
}''', 'bstats-units')

    # 2.3 createBuildList：5 建筑 + 5 折叠集装箱进 #build-grid（集装箱=建筑）；#vehicle-grid 只列运输车（不可购买）
    cut('''function createBuildList() {
  const grid = document.getElementById('build-grid');
  if (!grid) return;
  grid.innerHTML = '';''',
        '''  drawBuildIcons();
}''',
        '''function createBuildList() {
  const grid = document.getElementById('build-grid');
  if (!grid) return;
  const ugrid = document.getElementById('vehicle-grid');
  grid.innerHTML = '';
  if (ugrid) { ugrid.innerHTML = ''; ugrid.classList.remove('is-empty'); ugrid.removeAttribute('data-empty'); }
  /* v3.9.1：5 座建筑 + 5 种折叠集装箱都归「建筑」页签（集装箱是建筑，不是载具） */
  for (const t of BLD_TYPE_LIST) {
    if (t.type === 'transport') continue;
    const isC = v39IsContainer(t.type);
    const btn = document.createElement('button');
    btn.className = 'build-item';
    btn.dataset.type = t.type;
    btn.title = `${t.nameZh} ${t.name} · ${t.size[0]}×${t.size[1]}` + (isC ? ' · 折叠集装箱（按 D 展开）' : '');
    const cv = document.createElement('canvas');
    cv.className = 'bi-ic'; cv.width = 30; cv.height = 30; cv.dataset.sid = t.sprites.intact;
    const tx = document.createElement('span'); tx.className = 'bi-tx';
    const nm = document.createElement('b'); nm.textContent = BLD_SHORT[t.type] || t.nameZh;
    const sub = document.createElement('i'); sub.textContent = `${t.size[0]}×${t.size[1]} · ${BLD_CAT_SHORT[t.category] || t.category}`;
    tx.append(nm, sub);
    btn.append(cv, tx);
    btn.addEventListener('click', (e) => { e.preventDefault(); if (bldBuildMode && bldBuildMode.type === t.type) cancelBuildMode(); else setBuildMode(t.type); });
    grid.appendChild(btn);
  }
  /* 载具页签：只有运输车（单位）——由 3D 打印厂制造，不可直接购买；点击仅看说明 */
  if (ugrid) {
    const tv = BLD_TYPES.transport;
    if (tv) {
      const btn = document.createElement('button');
      btn.className = 'build-item unit-item';
      btn.dataset.type = 'transport';
      btn.title = '运输车 transport · 1×1 · 载体（由 3D 打印厂逐层打印下线）';
      const cv = document.createElement('canvas');
      cv.className = 'bi-ic'; cv.width = 30; cv.height = 30; cv.dataset.sid = tv.sprites.intact;
      const tx = document.createElement('span'); tx.className = 'bi-tx';
      const nm = document.createElement('b'); nm.textContent = BLD_SHORT.transport || tv.nameZh;
      const sub = document.createElement('i'); sub.textContent = '1×1 · 车辆';
      tx.append(nm, sub);
      btn.append(cv, tx);
      ugrid.appendChild(btn);
    }
  }
  drawBuildIcons();
}''', 'createBuildList')

    # 2.4 drawBuildIcons 选择器（base 版 + v3 覆盖版 共 2 处）
    rep("  document.querySelectorAll('#build-grid canvas.bi-ic').forEach((cv) => {",
        "  document.querySelectorAll('#build-grid canvas.bi-ic, #vehicle-grid canvas.bi-ic').forEach((cv) => {",
        'drawBuildIcons-sel', cnt=2)
    # 2.5 syncBuildPanel 选择器
    rep("  document.querySelectorAll('#build-grid .build-item').forEach((el) => {\n    el.classList.toggle('active', !!(bldBuildMode && bldBuildMode.type === el.dataset.type));",
        "  document.querySelectorAll('#build-grid .build-item, #vehicle-grid .build-item').forEach((el) => {\n    el.classList.toggle('active', !!(bldBuildMode && bldBuildMode.type === el.dataset.type));",
        'syncBuildPanel-sel')

    # =====================================================================
    # 3) RA 侧栏（红警布局）：建筑页签 = 5 建筑 + 5 折叠箱；载具页签 = 运输车；说明框 / 鼠标悬停 / 计数
    # =====================================================================
    rep("      vehicle: { t: '载具 · VEHICLE', b: '载具栏位为空（EMPTY）：暂无载具单位。' },",
        "      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：由 3D 打印厂逐层打印下线——选中完好的打印厂按 T 或点「⚙ 打印运输车」。不可直接购买；折叠集装箱在「建筑」页签。' },",
        'ra-desc-vehicle')
    rep("选择一项建筑后点击地图放置；右键 / Esc 取消。", "选择一项建筑（含折叠集装箱）后点击地图放置；右键 / Esc 取消。", 'ra-desc-build', cnt=2)
    rep("      const it = (tab === 'build' && cur) ? BLD_TYPES[cur] : null;",
        "      const it = ((tab === 'build' || tab === 'vehicle') && cur) ? BLD_TYPES[cur] : null;",
        'ra-showDesc')
    rep("      if (nx !== 'build') raCancel();", "      if (nx !== 'build' && nx !== 'vehicle') raCancel();", 'ra-setTab')
    cut('''    const grid = document.getElementById('build-grid');
    if (grid) {
      const bind = () => {''',
        '''    const nb = document.getElementById('ra-n-build');
    if (nb) nb.textContent = (document.querySelectorAll('#build-grid .build-item').length || BLD_TYPE_LIST.length);''',
        '''    for (const gid of ['build-grid', 'vehicle-grid']) {
      const grid = document.getElementById(gid);
      if (!grid) continue;
      const bind = () => {
        grid.querySelectorAll('.build-item').forEach((el) => {
          if (el._raBound) return; el._raBound = true;
          el.addEventListener('mouseenter', () => { if (tab === 'build' || tab === 'vehicle') { cur = el.dataset.type; showDesc(); } });
          el.addEventListener('mouseleave', () => { if (tab === 'build' || tab === 'vehicle') { cur = null; showDesc(); } });
          el.addEventListener('click', () => { cur = el.dataset.type; showDesc(); });
        });
      };
      bind();
      new MutationObserver(bind).observe(grid, { childList: true });
    }
    const nb = document.getElementById('ra-n-build');
    if (nb) nb.textContent = document.querySelectorAll('#build-grid .build-item').length;
    const nv = document.getElementById('ra-n-vehicle');
    if (nv) nv.textContent = document.querySelectorAll('#vehicle-grid .build-item').length;''', 'ra-bind')

    # =====================================================================
    # 4) 选中提示：运输车 = VEHICLE；建筑/集装箱 = BUILDING；选中打印厂提示 T；选中集装箱提示 D
    # =====================================================================
    rep('''    setStatus(`SELECTED · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开' : ''}`);''',
        '''    setStatus(`${v39IsUnit(b.type) ? 'VEHICLE' : 'BUILDING'} · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开' : ''}${(b.type === 'printer_factory' && b.printT == null && b.state === 'intact' && b.airT == null && b.unfoldT == null) ? ' · T 打印运输车' : ''}`);''',
        'selected-status')

    # =====================================================================
    # 5) pickAnim：打印厂 printT 存在 → 播 print 序列（逐层打印运输车）
    # =====================================================================
    rep('''    const t = BLD_TYPES[b.type], A = ANIM_SEQ[b.type];
    if (!A) return null;
    if (A.unfold) {''',
        '''    const t = BLD_TYPES[b.type], A = ANIM_SEQ[b.type];
    if (!A) return null;
    if (A.print) {
      /* v3.9：3D 打印厂逐层打印运输车（一次性动作；播完由 v39Tick 结算 → 旁边空地生成 transport，随后回到静态精灵） */
      if (b.printT != null) {
        const P = A.print, el = _uNow() - b.printT;
        if (el < P.frames / P.fps) return { seq: 'print', frame: Math.max(0, Math.min(P.frames - 1, Math.floor(el * P.fps))) };
      }
      return null;
    }
    if (A.unfold) {''', 'pickAnim-print')

    # =====================================================================
    # 6) 阵营色表 / 短名 / 血条 / 视野：追加 transport
    # =====================================================================
    rep("fusion_container: '聚变站箱', ring_container: '约束环箱', antimatter_container: '反物质箱',\n  };",
        "fusion_container: '聚变站箱', ring_container: '约束环箱', antimatter_container: '反物质箱',\n    transport: '运输车',\n  };",
        'short-transport')
    rep("antimatter_container: 5.5 };", "antimatter_container: 5.5, transport: 3.0 };", 'fogr-transport')
    rep("antimatter_container: 1100 };", "antimatter_container: 1100, transport: 320 };", 'hpmax-transport')
    rep("      const bw = isB ? (b.size[0] >= 4 ? 112 : 64) : 42;             /* 建筑血条更长 */",
        "      const bw = isB ? (b.size[0] >= 4 ? 112 : 64) : (b.type === 'transport' ? 64 : 42);   /* 建筑血条更长；运输车 64 */",
        'hpbar-transport')

    # =====================================================================
    # 7) V39_JS：追加到模块末尾（v36 之后）
    # =====================================================================
    V39_JS = r'''
/* =====================================================================
 *  v3.9（2026-12-25）：
 *    ① 去掉「选中格子」（见 placeHover 改写）
 *    ② v3.9.1：折叠集装箱 = 建筑（建筑页签 / 计入 BUILDINGS）；只有运输车是载具单位（载具页签，VEHICLES 行）
 *    ③ 3D 激光打印厂可制造运输车：选中打印厂 → 按 T / 点浮动按钮 → 播「逐层打印」帧序列
 *       （ANIM_SEQ.printer_factory.print，82 帧 @18fps，与静态精灵逐像素对齐）→ 打印厂旁空地生成 transport 单位
 * ===================================================================== */
function v39IsContainer(t) {
  return t === 'yard_container' || t === 'printer_container' || t === 'fusion_container' || t === 'ring_container' || t === 'antimatter_container';
}
function v39IsUnit(t) { return t === 'transport'; }   /* v3.9.1：只有运输车是单位（载具）；集装箱归建筑 */
function v39Now() { const U = window.__UNITS; return (U && U.holdClock) ? U.holdClock() : performance.now() / 1000; }
function v39Seq(t) { return (window.__ANIM && window.__ANIM.sequences && window.__ANIM.sequences[t]) || null; }

(function initV39() {
  'use strict';

  /* ---------------- 1) 打印厂 → 运输车 ---------------- */
  function v39FindTruckSpot(b) {
    const cands = [];
    for (let dr = -3; dr <= b.size[1] + 2; dr++) for (let dc = -3; dc <= b.size[0] + 2; dc++) {
      const c = b.col + dc, r = b.row + dr;
      if (c >= b.col && c < b.col + b.size[0] && r >= b.row && r < b.row + b.size[1]) continue;
      const d2 = Math.pow(dc + 0.5 - b.size[0] / 2, 2) + Math.pow(dr + 0.5 - b.size[1] / 2, 2);
      /* 优先停在「前面」（屏幕下方 / 右侧）——画幅是 3/4 俯视，北侧 / 西侧的格子会被打印厂本体遮住 */
      const front = (dc + dr >= b.size[0] + b.size[1] - 2) ? 0 : 1;
      cands.push([c, r, d2, front]);
    }
    cands.sort((a, b2) => (a[3] - b2[3]) || (a[2] - b2[2]));
    for (const cr of cands) { if (bldCanPlaceAt('transport', cr[0], cr[1]).ok) return [cr[0], cr[1]]; }
    return null;
  }
  function v39StartPrint(b) {
    if (!b || b.type !== 'printer_factory') return false;
    if (b.state !== 'intact' || b.airT != null || b.unfoldT != null) return false;
    if (b.printT != null) return false;
    const A = v39Seq(b.type);
    if (!A || !A.print) return false;
    b.printT = v39Now() + 0.02;
    rebuildBuildings();
    setStatus(`PRINTING · ${b.nameZh} @ ${b.col},${b.row} · 逐层打印运输车 · ${A.print.frames} 帧 / ${(A.print.frames / A.print.fps).toFixed(1)}s`);
    return true;
  }
  /* 浮动按钮（选中打印厂时出现；样式同 D·展开集装箱 按钮，琥珀色区分） */
  let _pbtnMode = '';
  const pbtn = document.createElement('button');
  pbtn.id = 'print-btn'; pbtn.textContent = '⚙ 打印运输车 · T';
  pbtn.style.cssText = 'position:absolute;left:50%;bottom:108px;transform:translateX(-50%);z-index:9;display:none;cursor:pointer;pointer-events:auto;' +
    'padding:8px 18px;font:600 12px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.08em;color:#1a1204;background:#ffc23c;border:1px solid #ffe6a6;border-radius:3px;box-shadow:0 0 14px rgba(255,194,60,.5);';
  viewport.appendChild(pbtn);
  pbtn.addEventListener('click', (e) => { e.preventDefault(); const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) v39StartPrint(b); });
  function v39SyncPrintBtn() {
    const b = bldSelectedUid != null ? BUILDINGS.find((q) => q.uid === bldSelectedUid) : null;
    let mode = '';
    if (b && b.type === 'printer_factory' && b.state === 'intact' && b.airT == null && b.unfoldT == null) mode = b.printT != null ? 'busy' : 'ready';
    if (mode !== _pbtnMode) {
      _pbtnMode = mode;
      pbtn.style.display = mode ? 'block' : 'none';
      pbtn.textContent = mode === 'busy' ? '⏳ 打印中 · 运输车…' : '⚙ 打印运输车 · T';
      pbtn.style.opacity = mode === 'busy' ? '0.72' : '1';
    }
  }
  function v39Tick() {
    for (const b of BUILDINGS) {
      if (b.printT == null) continue;
      const A = v39Seq(b.type), P = A && A.print;
      if (!P) { delete b.printT; continue; }
      if (v39Now() - b.printT < P.frames / P.fps) continue;
      delete b.printT;
      const spot = v39FindTruckSpot(b);
      let made = null;
      if (spot) made = placeBuilding('transport', spot[0], spot[1], 'intact', b.accent === 'red' ? 'red' : 'blue');
      rebuildBuildings();
      if (made) setStatus(`PRINT COMPLETE · 运输车下线 @ ${spot[0]},${spot[1]} · 由 ${b.nameZh} 逐层打印`);
      else setStatus(`PRINT COMPLETE · ${b.nameZh} 旁无空地停放运输车`);
    }
    v39SyncPrintBtn();
  }
  const _v39PrevAnimate = animate;
  animate = function (t) { v39Tick(); _v39PrevAnimate(t); };
  window.addEventListener('keydown', (e) => {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key !== 't' && e.key !== 'T') return;
    const b = BUILDINGS.find((q) => q.uid === bldSelectedUid);
    if (b && v39StartPrint(b)) e.preventDefault();
  });

  /* ---------------- 2) 右栏列表 / 图标 / 统计 重建 + 计数 ---------------- */
  try {
    createBuildList(); drawBuildIcons(); syncBuildPanel(); updateBuildingStats();
    const nb = document.getElementById('ra-n-build'), nv = document.getElementById('ra-n-vehicle');
    if (nb) nb.textContent = document.querySelectorAll('#build-grid .build-item').length;
    if (nv) nv.textContent = document.querySelectorAll('#vehicle-grid .build-item').length;
  } catch (err) { if (window.console) console.error('[v39] sidebar rebuild', err); }

  /* ---------------- 3) API ---------------- */
  const U = window.__UNITS;
  if (U) {
    U.version = '3.9.1';
    U.unitTypes = ['transport'];
    U.containerTypes = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];
    U.units = () => BUILDINGS.filter((b) => v39IsUnit(b.type)).map((b) => ({ uid: b.uid, type: b.type, col: b.col, row: b.row, accent: b.accent, hp: b.hp == null ? null : b.hp, maxHp: b.maxHp || null, air: b.airT != null, unfolding: b.unfoldT != null, printing: b.printT != null, madeBy: b._madeBy || null }));
    U.buildings = () => BUILDINGS.map((b) => ({ uid: b.uid, type: b.type, state: b.state, col: b.col, row: b.row, accent: b.accent, hp: b.hp == null ? null : b.hp, maxHp: b.maxHp || null, air: b.airT != null, unfolding: b.unfoldT != null, unfoldT: b.unfoldT == null ? null : b.unfoldT, unfolded: b._unfolded || 0, unit: v39IsUnit(b.type), container: v39IsContainer(b.type), printing: b.printT != null }));
    U.printStart = (uid) => v39StartPrint(BUILDINGS.find((q) => q.uid === uid));
    U.printing = () => BUILDINGS.filter((b) => b.printT != null).map((b) => { const P = v39Seq(b.type).print; return { uid: b.uid, col: b.col, row: b.row, left: Math.max(0, P.frames / P.fps - (v39Now() - b.printT)), total: P.frames / P.fps }; });
    U.printSeq = () => { const q = v39Seq('printer_factory'); return (q && q.print) || null; };
  }
  if (window.__TACTICAL) window.__TACTICAL.V39 = { isUnit: v39IsUnit, isContainer: v39IsContainer, printStart: (uid) => v39StartPrint(BUILDINGS.find((q) => q.uid === uid)) };
})();
'''
    # 打印中（printT != null）：静态层隐藏，动画层独占显示「逐层打印」帧序列（同展开中/空投中的处理）
    rep("    if (b.unfoldT != null || b.airT != null) {\n      /* 空投中 / 展开中：静态层用零缩放矩阵隐藏",
        "    if (b.unfoldT != null || b.airT != null || b.printT != null) {\n      /* 空投中 / 展开中 / 打印中：静态层用零缩放矩阵隐藏",
        'v39-bld-hide-on-print')
    rep("})();\n\n</script>\n</body>", "})();\n" + V39_JS + "\n\n</script>\n</body>", 'v39-append')

    # 版本号
    rep("version: '3.8.0'", "version: '3.9.1'", 'version-api')
    s = s.replace("UNITS v3.8", "UNITS v3.9.1")
    return s