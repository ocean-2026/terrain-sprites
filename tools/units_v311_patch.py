#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.11 补丁：红警式「只能造集装箱」生产队列 + 建造场旁自动落位 + 等待态 + 右栏大图标卡片。

在 build_units_game.py 中 apply_v310(s) 之后调用 apply_v311(s)。改动点（全部断言唯一命中）：
  1) <style>：右栏卡片改版 —— 大图标（56px）+ 下方换行小字名 + 下方小字价格（$ — 占位，经济系统未做）
     + 生产进度条 / 百分比 / 排队角标 / 等待（灰化 + 「等待」）
  2) 建筑页签只剩 5 张「集装箱生产」卡（建造场箱 / 打印厂箱 / 聚变站箱 / 约束环箱 / 反物质箱）：
     点卡排队 → 按时间生产 → 完工自动出现在己方（蓝）建造场周围 1..8 格内最近的可放置格；
     周围无空位（或没有完好建造场）→ 该卡变灰显示「等待」并阻塞队列，一旦有空位自动落位；不能直接放置任何建筑
  3) 载具页签卡片统一装饰（隐藏旧副标题 i，改为价格行；图标升到 56px 并重绘运输车 / 坦克图标）
  4) DESC.build 默认说明改为「建筑只能造集装箱…」；版本 → v3.11 / 3.11.0；window.__BUILD 自检 API
"""
from __future__ import annotations

V311_CSS = r'''
<style>
  /* ================= v3.11 右栏卡片改版：大图标 + 下方换行小字名 + 小字价格 ================= */
  #rightbar .ra-body .build-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 3px; align-content: start; }
  #rightbar .ra-body .build-item {
    position: relative; display: flex; flex-direction: column; align-items: center; justify-content: flex-start;
    gap: 2px; height: auto; min-height: 0; padding: 4px 2px 6px; text-align: center; overflow: hidden;
  }
  #rightbar .ra-body .build-item .bi-ic {
    width: 56px; height: 56px; flex: 0 0 56px; background: rgba(0, 10, 16, 0.55);
    border: 1px solid rgba(0, 229, 255, 0.16); image-rendering: pixelated;
  }
  #rightbar .ra-body .build-item .bi-tx { display: flex; flex-direction: column; align-items: center; width: 100%; min-width: 0; gap: 1px; line-height: 1.12; }
  #rightbar .ra-body .build-item .bi-tx b {
    font-size: 8.5px; font-weight: 600; color: #d7f3f7; white-space: normal; word-break: break-all; overflow-wrap: anywhere;
    line-height: 1.15; max-height: 2.3em; overflow: hidden; text-align: center; letter-spacing: 0.01em;
  }
  #rightbar .ra-body .build-item .bi-pr { font-style: normal; font-size: 7.5px; color: #ffd86a; opacity: 0.9; letter-spacing: 0.05em; white-space: nowrap; }
  /* --- 生产进度：底条 + 图标上百分比 --- */
  #rightbar .ra-body .build-item .bi-prog { position: absolute; left: 2px; right: 2px; bottom: 1px; height: 3px; background: rgba(0, 20, 28, 0.9); display: none; }
  #rightbar .ra-body .build-item .bi-prog > s { display: block; height: 100%; width: 0; background: linear-gradient(90deg, #ffb733, #ffe07a); box-shadow: 0 0 6px rgba(255, 190, 70, 0.7); }
  #rightbar .ra-body .build-item.prod-active { border-color: rgba(255, 194, 60, 0.85); box-shadow: inset 0 0 10px rgba(255, 194, 60, 0.22), 0 0 8px rgba(255, 194, 60, 0.22); }
  #rightbar .ra-body .build-item.prod-active .bi-prog { display: block; }
  #rightbar .ra-body .build-item .bi-pct {
    position: absolute; left: 0; right: 0; top: 44px; text-align: center; font-size: 12px; font-weight: 700; color: #fff3c4;
    text-shadow: 0 1px 2px #000, 0 0 6px rgba(255, 180, 40, 0.9); pointer-events: none; display: none; letter-spacing: 0.02em;
  }
  #rightbar .ra-body .build-item.prod-active .bi-pct { display: block; }
  /* --- 排队角标 --- */
  #rightbar .ra-body .build-item .bi-q-t {
    position: absolute; top: 2px; right: 2px; padding: 0 3px; font-size: 7px; line-height: 1.35; font-weight: 700; letter-spacing: 0.06em;
    color: #1a1204; background: #ffc23c; border-radius: 2px; display: none; pointer-events: none;
  }
  #rightbar .ra-body .build-item.prod-queued .bi-q-t { display: block; }
  #rightbar .ra-body .build-item.prod-queued { border-color: rgba(255, 194, 60, 0.45); }
  /* --- 等待（完工但建造场周围无空位）：整卡灰化 + 居中「等待」 --- */
  #rightbar .ra-body .build-item.prod-wait { background: rgba(52, 56, 62, 0.62); border-color: rgba(190, 196, 204, 0.55); }
  #rightbar .ra-body .build-item.prod-wait .bi-ic { filter: grayscale(1) brightness(0.72); opacity: 0.8; }
  #rightbar .ra-body .build-item.prod-wait .bi-tx b { color: #a7b2b8; }
  #rightbar .ra-body .build-item.prod-wait .bi-pr { color: #9fa8ae; opacity: 0.75; }
  #rightbar .ra-body .build-item .bi-wait-t {
    position: absolute; left: 0; right: 0; top: 18px; text-align: center; font-size: 13px; font-weight: 800; color: #ffe08a;
    letter-spacing: 0.2em; text-indent: 0.2em; text-shadow: 0 1px 3px #000, 0 0 8px rgba(0, 0, 0, 0.9); display: none; pointer-events: none;
  }
  #rightbar .ra-body .build-item.prod-wait .bi-wait-t { display: block; }
  #rightbar .ra-body .build-item.prod-wait .bi-prog { display: block; }
  #rightbar .ra-body .build-item.prod-wait .bi-prog > s { width: 100% !important; background: #9aa4ab; box-shadow: none; }
</style>
'''

V311_JS = r'''
/* =====================================================================
 *  v3.11（2026-12-25）：红警式集装箱生产队列 + 建造场旁自动落位 + 等待态 + 大图标卡片
 *   - 不能直接建造任何建筑：建筑页签只 5 张「集装箱生产」卡（点卡排队 → 按时间生产，进度条 + %）
 *   - 完工 → 自动出现在己方（蓝）建造场周围 1..8 格内最近的可放置格 → 成为集装箱（BUILDING），选中按 D 展开为建筑
 *   - 完工但建造场周围没有空位 → 该卡变灰显示「等待」并阻塞队列；每次 tick 重试，一有空位自动落位再开工
 *   - 卡片改版：大图标 56px + 下方换行小字名 + 下方小字价格（经济系统未做 → "$ —" 占位）
 * ===================================================================== */
(function initV311() {
  'use strict';
  const ACCENT = 'blue';
  const PRICE_TXT = '$ —';                      /* 价格功能尚未实现：占位 */
  const PROD = [
    { c: 'yard_container',       b: 'construction_yard', zh: '建造场箱', time: 12.0 },
    { c: 'printer_container',    b: 'printer_factory',   zh: '打印厂箱', time: 8.0 },
    { c: 'fusion_container',     b: 'fusion_plant',      zh: '聚变站箱', time: 10.0 },
    { c: 'ring_container',       b: 'confinement_ring',  zh: '约束环箱', time: 6.0 },
    { c: 'antimatter_container', b: 'antimatter_plant',  zh: '反物质箱', time: 14.0 },
  ];
  const BY_C = {}; for (const p of PROD) BY_C[p.c] = p;
  const Q = { queue: [], job: null, wait: null };
  const nowSec = () => (window.__UNITS && typeof window.__UNITS.holdClock === 'function') ? window.__UNITS.holdClock() : performance.now() / 1000;
  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const DB_DEFAULT = '建筑只能造集装箱：点卡按时间生产（可排队；再点一次取消），完工后自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。集装箱落地后选中按 D 展开为建筑。';

  function setRaDesc(t, b) {
    const dT = document.getElementById('ra-desc-t'), dB = document.getElementById('ra-desc-b');
    if (dT) dT.textContent = t; if (dB) dB.textContent = b;
  }
  function curTab() { try { return window.__RA ? window.__RA.tab() : 'build'; } catch (e) { return 'build'; } }
  function showProdDesc(p) {
    const t = BLD_TYPES[p.c], bt = BLD_TYPES[p.b]; if (!t || !bt) return;
    setRaDesc(`${p.zh} · ${t.name}`,
      `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。落地后选中按 D 展开为 ${bt.nameZh}（${bt.size[0]}×${bt.size[1]}）。价格：待实装。`);
  }
  function resetBuildDesc() { if (curTab() === 'build') setRaDesc('建筑 · BUILD', DB_DEFAULT); }

  /* ---------------- 1) 建造场 & 落位搜索 ---------------- */
  function yards() {
    return BUILDINGS.filter((b) => b.type === 'construction_yard' && b.accent === ACCENT && b.airT == null && b.unfoldT == null);
  }
  function findSpot(ctype) {
    const ys = yards(); if (!ys.length) return null;
    const t = BLD_TYPES[ctype]; if (!t) return null;
    const w = t.size[0], h = t.size[1];
    const y = ys[0];
    const RMAX = Math.max(1, Math.min(8, (window.__BUILD && window.__BUILD.radius) || 8));
    for (let d = 1; d <= RMAX; d++) {
      /* 同一圈里优先「正面」（屏幕下方 = dr 大的行 → 阳面不被建造场本体遮住），再按 dc 从大到小 */
      for (let dr = h - 1 + d; dr >= -d; dr--) {
        for (let dc = w - 1 + d; dc >= -d; dc--) {
          const onBorder = (dc === -d || dc === w - 1 + d || dr === -d || dr === h - 1 + d);
          if (!onBorder) continue;
          const c = y.col + dc, r = y.row + dr;
          if (c < 0 || c >= MAP_COLS || r < 0 || r >= MAP_ROWS) continue;
          if (bldCanPlaceAt(ctype, c, r).ok) return [c, r];
        }
      }
    }
    return null;
  }

  /* ---------------- 2) 生产状态机 ---------------- */
  function deliver(c, spot) {
    const p = BY_C[c];
    const b = placeBuilding(c, spot[0], spot[1], 'intact', ACCENT);
    if (b) {
      try { rebuildBuildings(); } catch (e) {}
      setStatus(`DELIVERED · ${p.zh} 完工 → @ ${spot[0]},${spot[1]} · 选中后按 D 展开为 ${BLD_TYPES[p.b].nameZh}`);
      return true;
    }
    return false;
  }
  function startNext() {
    if (Q.job || Q.wait || !Q.queue.length) return false;
    const c = Q.queue[0];
    if (!yards().length) { setStatus('HOLD · 没有完好的建造场：集装箱生产等待建造场就绪'); return false; }
    Q.queue.shift();
    const p = BY_C[c];
    Q.job = { c: c, t0: nowSec(), dur: p.time };
    setStatus(`PRODUCING · ${p.zh} · ${p.time.toFixed(0)}s · 完工后自动出现在建造场旁`);
    return true;
  }
  function orderProd(c) {
    const p = BY_C[c]; if (!p) return false;
    if (Q.job && Q.job.c === c) {                       /* 再点一次正在生产的卡 → 取消 */
      Q.job = null; setStatus(`PRODUCTION CANCELLED · ${p.zh}`); syncCards(); startNext(); return true;
    }
    const i = Q.queue.indexOf(c);
    if (i >= 0) { Q.queue.splice(i, 1); setStatus(`QUEUE REMOVED · ${p.zh}`); syncCards(); return true; }
    Q.queue.push(c);
    const started = startNext();
    if (!started) setStatus(Q.wait ? `QUEUED · ${p.zh} 已排队 · 等「${BY_C[Q.wait.c].zh}」落位后开工`
      : (Q.job ? `QUEUED · ${p.zh} 已排队 · 等「${BY_C[Q.job.c].zh}」完工后开工` : `QUEUED · ${p.zh} 已排队 · 等待完好的建造场`));
    syncCards();
    return true;
  }
  let _lastPctMsg = -1, _mapKey = null;
  function tick() {
    const t = nowSec();
    /* 0) 换图 / 重开（seed / 人数 / 出生点数变化）→ 清空生产队列 */
    try {
      const mg = window.__MAPGEN, mp = window.__TACTICAL && window.__TACTICAL.MAP;
      if (mg && mp) {
        const mk = mg.seed + '|' + mg.players + '|' + (mp.spawns || []).length;
        if (_mapKey === null) _mapKey = mk;
        else if (mk !== _mapKey) { _mapKey = mk; resetProd(); }
      }
    } catch (e) {}
    /* 1) 等待中的完工箱：一有空位（或建造场恢复）就落位 */
    if (Q.wait) {
      const spot = findSpot(Q.wait.c);
      if (spot && deliver(Q.wait.c, spot)) {
        Q.wait = null; _lastPctMsg = -1;
      } else if ((Q.wait._n = (Q.wait._n || 0) + 1) % 120 === 0) {
        setStatus(`WAITING · ${BY_C[Q.wait.c].zh} 已完工 · 建造场周围没有空位 · 图标变灰等待空位`);
      }
    }
    /* 2) 当前作业倒计时结束 → 落位 / 进入等待 */
    if (!Q.wait && Q.job && (t - Q.job.t0) >= Q.job.dur) {
      const c = Q.job.c; Q.job = null;
      let ok = false;
      const spot = findSpot(c);
      if (spot) ok = deliver(c, spot);
      if (!ok) { Q.wait = { c: c, _n: 0 }; setStatus(`WAITING · ${BY_C[c].zh} 已完工 · 建造场周围没有空位 · 图标变灰等待空位`); }
      _lastPctMsg = -1;
    }
    /* 3) 空闲则开工下一项 */
    if (!Q.job && !Q.wait && Q.queue.length) startNext();
    /* 4) 进度百分比刷新到状态栏（每 10% 一次） */
    if (Q.job) {
      const pr = clamp01((t - Q.job.t0) / Q.job.dur);
      const pct = Math.floor(pr * 10) * 10;
      if (pct !== _lastPctMsg) {
        _lastPctMsg = pct;
        setStatus(`PRODUCING · ${BY_C[Q.job.c].zh} · ${Math.round(pr * 100)}% · ${Math.max(0, Q.job.dur - (t - Q.job.t0)).toFixed(1)}s 后完工 → 自动出现在建造场旁`);
      }
    }
    syncCards();
  }

  /* ---------------- 3) 建筑页签：只 5 张集装箱生产卡 ---------------- */
  function buildCards() {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    grid.innerHTML = '';
    for (const p of PROD) {
      const t = BLD_TYPES[p.c], bt = BLD_TYPES[p.b]; if (!t || !bt) continue;
      const btn = document.createElement('button');
      btn.className = 'build-item prod-item'; btn.dataset.type = p.c; btn.dataset.prod = p.b; btn._raBound = true;
      btn.title = `${p.zh} · ${t.nameZh} 折叠集装箱 · 生产 ${p.time.toFixed(0)}s · 完工自动出现在建造场周围 → 选中按 D 展开为 ${bt.nameZh}`;
      const cv = document.createElement('canvas'); cv.className = 'bi-ic'; cv.width = 56; cv.height = 56; cv.dataset.sid = t.sprites.intact;
      const tx = document.createElement('span'); tx.className = 'bi-tx';
      const nm = document.createElement('b'); nm.textContent = p.zh;
      const pr = document.createElement('em'); pr.className = 'bi-pr'; pr.textContent = PRICE_TXT;
      tx.append(nm, pr);
      const bar = document.createElement('i'); bar.className = 'bi-prog'; const fill = document.createElement('s'); bar.appendChild(fill);
      const pct = document.createElement('span'); pct.className = 'bi-pct'; pct.textContent = '';
      const wt = document.createElement('span'); wt.className = 'bi-wait-t'; wt.textContent = '等待';
      const qb = document.createElement('span'); qb.className = 'bi-q-t'; qb.textContent = '排队';
      btn.append(cv, tx, bar, pct, wt, qb);
      btn.addEventListener('click', (e) => { e.preventDefault(); orderProd(p.c); });
      btn.addEventListener('mouseenter', () => { if (curTab() === 'build') showProdDesc(p); });
      btn.addEventListener('mouseleave', () => resetBuildDesc());
      btn.addEventListener('pointerdown', () => { if (curTab() === 'build') showProdDesc(p); });
      grid.appendChild(btn);
    }
    const nb = document.getElementById('ra-n-build'); if (nb) nb.textContent = String(grid.querySelectorAll('.build-item').length);
    setRaDesc('建筑 · BUILD', DB_DEFAULT);
    try { drawBuildIcons(); } catch (e) {}
    syncCards();
  }
  function cardState(c) {
    if (Q.wait && Q.wait.c === c) return { st: 'wait', p: 1 };
    if (Q.job && Q.job.c === c) return { st: 'active', p: clamp01((nowSec() - Q.job.t0) / Q.job.dur) };
    if (Q.queue.indexOf(c) >= 0) return { st: 'queued', p: 0 };
    return { st: 'idle', p: 0 };
  }
  function syncCards(force) {
    const grid = document.getElementById('build-grid'); if (!grid) return;
    grid.querySelectorAll('.prod-item').forEach((el) => {
      const s = cardState(el.dataset.type);
      const pct = Math.round(s.p * 100);
      const key = s.st + '|' + pct;
      if (!force && el._v311 === key) return; el._v311 = key;
      el.classList.toggle('prod-active', s.st === 'active');
      el.classList.toggle('prod-queued', s.st === 'queued');
      el.classList.toggle('prod-wait', s.st === 'wait');
      const fill = el.querySelector('.bi-prog > s'); if (fill) fill.style.width = (s.st === 'active' ? (s.p * 100).toFixed(1) : '0') + '%';
      const pctEl = el.querySelector('.bi-pct'); if (pctEl) pctEl.textContent = s.st === 'active' ? pct + '%' : '';
    });
  }

  /* ---------------- 4) 载具页签卡片装饰（大图标 + 价格行）---------------- */
  const uImg = new Image(); let uLoaded = false;
  uImg.onload = () => { uLoaded = true; drawTankIcons(); };
  if (window.__UNIT_ATLAS_URL__) uImg.src = window.__UNIT_ATLAS_URL__;
  function drawTankIcons() {
    if (!uLoaded || !window.__UNIT_META__) return;
    const BY = {}; for (const u of window.__UNIT_META__.units) BY[u.key] = u;
    document.querySelectorAll('#vehicle-grid .tank-item canvas.bi-ic').forEach((cv) => {
      const el = cv.closest('.tank-item'); const u = el && BY[el.dataset.unit]; if (!u) return;
      const r = u.sprites.intact.atlasRect, ctx = cv.getContext('2d');
      ctx.imageSmoothingEnabled = false; ctx.clearRect(0, 0, cv.width, cv.height);
      const sc = Math.min((cv.width - 4) / r[2], (cv.height - 4) / r[3]);
      const dw = r[2] * sc, dh = r[3] * sc;
      ctx.drawImage(uImg, r[0], r[1], r[2], r[3], (cv.width - dw) / 2, (cv.height - dh) / 2, dw, dh);
    });
  }
  function decorateVehicleCards() {
    const grid = document.getElementById('vehicle-grid'); if (!grid) return;
    grid.querySelectorAll('.build-item').forEach((el) => {
      if (el._v311d) return; el._v311d = true;
      const cv = el.querySelector('canvas.bi-ic'), tx = el.querySelector('.bi-tx');
      const sub = tx && tx.querySelector('i'); if (sub) sub.style.display = 'none';
      if (tx && !tx.querySelector('em.bi-pr')) { const em = document.createElement('em'); em.className = 'bi-pr'; em.textContent = PRICE_TXT; tx.appendChild(em); }
      if (cv) { cv.width = 56; cv.height = 56; }
    });
    try { drawBuildIcons(); } catch (e) {}     /* 运输车卡（有 dataset.sid） */
    drawTankIcons();
  }

  /* ---------------- 5) 挂接：主循环 / 页签 / 重置 ---------------- */
  const _prevAnim311 = animate;
  animate = function (t) { try { tick(); } catch (e) { console.error('[v311]', e); } _prevAnim311(t); };
  document.querySelectorAll('#ra-tabs .ra-tab').forEach((tb) => tb.addEventListener('click', () => { if (tb.dataset.tab === 'build') setTimeout(resetBuildDesc, 0); }));
  function resetProd() { Q.queue.length = 0; Q.job = null; Q.wait = null; _lastPctMsg = -1; syncCards(true); }
  if (window.__MAPGEN && typeof window.__MAPGEN.startGame === 'function') {
    const _sg = window.__MAPGEN.startGame;
    window.__MAPGEN.startGame = function () { resetProd(); const r = _sg.apply(this, arguments); setTimeout(() => { try { buildCards(); decorateVehicleCards(); } catch (e) {} }, 0); return r; };
  }
  if (window.__TACTICAL && typeof window.__TACTICAL.restoreBase === 'function') {
    const _rb = window.__TACTICAL.restoreBase;
    window.__TACTICAL.restoreBase = function () { resetProd(); return _rb.apply(this, arguments); };
    window.__TACTICAL.resetBase = window.__TACTICAL.restoreBase;
  }

  /* ---------------- 6) 启动 + 自检 API ---------------- */
  createBuildList = buildCards;         /* 任何后续 createBuildList() 重建出来的都是生产卡（不再有建筑直建卡） */
  buildCards();
  decorateVehicleCards();

  if (window.__UNITS) window.__UNITS.version = (window.__PRINT && window.__PRINT.version && String(window.__PRINT.version).indexOf('1.1') === 0) ? '3.12.0' : '3.11.1';   /* v3.12：叠在 v310 之后时保留 3.12.0 */
  window.__BUILD = {
    version: '1.0.0',
    priceTxt: PRICE_TXT,
    radius: 8,                                  /* 落位搜索半径（格）；自检可调小以构造「周围无空位」 */
    prod: () => PROD.map((p) => ({ c: p.c, b: p.b, zh: p.zh, time: p.time, price: null })),
    order: (c) => orderProd(c),
    hurry: (sec) => { if (Q.job) Q.job.t0 -= (sec == null ? 1e6 : sec); return !!Q.job; },
    tick: () => tick(),
    clear: () => { resetProd(); return true; },
    state: () => {
      let p = null, left = null, c = null, dur = null;
      if (Q.job) { c = Q.job.c; dur = Q.job.dur; p = clamp01((nowSec() - Q.job.t0) / Q.job.dur); left = Math.max(0, dur - (nowSec() - Q.job.t0)); }
      const cards = [...document.querySelectorAll('#build-grid .prod-item')].map((el) => ({
        c: el.dataset.type, cls: el.className, pct: (el.querySelector('.bi-pct') || {}).textContent || '',
        name: (el.querySelector('.bi-tx b') || {}).textContent || '', price: (el.querySelector('.bi-pr') || {}).textContent || '',
      }));
      return { queue: Q.queue.slice(), job: Q.job ? { c: c, dur: dur, p: p, left: left } : null, wait: Q.wait ? Q.wait.c : null, cards: cards };
    },
  };
})();
'''


def apply_v311(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # 1) <style> 追加在 </head> 前（v310 注入的 meta/atlas script 也在 </head> 前）
    rep("\n</head>", "\n" + V311_CSS + "</head>", "v311-css")

    # 2) DESC.build 默认说明（HTML 初始文案 + RA DESC.build —— v3.9.1 共 2 处）
    old_desc = "选择一项建筑（含折叠集装箱）后点击地图放置；右键 / Esc 取消。"
    new_desc = ("建筑只能造集装箱：点卡按时间生产（可排队；再点一次取消），完工后自动出现在己方建造场周围 1–8 格内；"
                "周围无空位时图标变灰显示「等待」。集装箱落地后选中按 D 展开为建筑。")
    rep(old_desc, new_desc, "v311-desc", cnt=2)

    # 3) 主脚本末尾追加 V311 模块（在 v310 模块之后、</script> 之前）
    rep("\n</script>\n</body>\n</html>\n", V311_JS + "\n</script>\n</body>\n</html>\n", "v311-module")

    # 4) 版本号 → v3.11.1（远端 v3.11 尺度校正 / v3.11.1 glow 修复补丁已设版本号时归一为 3.11.1）
    if "UNITS v3.10" in s:
        assert s.count("UNITS v3.10") >= 3
        s = s.replace("UNITS v3.10", "UNITS v3.11.1")
    tgt = "3.12.0" if "version: '3.12.0', types: BLD_META.types" in s else "3.11.1"   # v3.12：v310 已升 3.12.0 时不再回退
    if tgt == "3.11.1":
        for oldv in ("3.10.0", "3.11.0"):
            a1 = "    version: '%s', types: BLD_META.types.map((t) => t.type)," % oldv
            if a1 in s:
                s = s.replace(a1, "    version: '3.11.1', types: BLD_META.types.map((t) => t.type),")
            a2 = "  if (window.__UNITS) window.__UNITS.version = '%s';" % oldv
            if a2 in s:
                s = s.replace(a2, "  if (window.__UNITS) window.__UNITS.version = '3.11.1';")
    assert ("version: '3.11.1', types: BLD_META.types" in s) or ("version: '3.12.0', types: BLD_META.types" in s), "v311 api version not applied"
    return s