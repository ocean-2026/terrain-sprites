# -*- coding: utf-8 -*-
"""v3.33.1 补丁（补丁链第 47 步，3.33.0 → 3.33.1，Batch A 第二段）。

三项余项：
  - D3：运输车走统一 printJob → startDrive/DRIVES 开出 tween → 落位 placeBuilding 分支，
    去掉 legacy printT/v39Tick 完工直落路径；载货/装卸/精灵/HP/调试口保留。
  - v330 补口：就绪防御取消/拆除；防御线与建筑线双独立生产计时槽位；就绪清单浮层数据口。
  - C5 持续段：中继链持续段光线画到既有风格 2D canvas 覆盖层（不引 three.js），头/中继/末端分色，
    选中链头/棱镜整条提亮；遮挡 LoS 判定沿用第一段，不改；powerDrain 仅留字段，耗电结算仍阻塞，记遗留。

约定：每个锚点 rep 命中 == 1；幂等（重复 apply 不再替换）；版本整串 replace。
不手改 tactical_grid_v3.html 本体；不改既有战斗/弹道/寻路/AI 走位语义。
"""
from __future__ import annotations

REPO = __import__("pathlib").Path(__file__).resolve().parent.parent


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


C5_IIFE = r"""
/* =====================================================================
 * v3.33.1 C5：中继链持续段光线覆盖层（tools/units_v3331_patch.py）
 *   - 2D canvas 叠加层（与既有 hp/fx 覆盖层同风格，不引 three.js）；
 *   - 世界→屏幕投影复用 __TACTICAL.tileToScreen（既有单位/光束取点方式）；
 *   - 链头段青、中继段紫、末端段黄；选中链头/棱镜所在链整条提亮；
 *   - 遮挡段（segment.blocked）不绘制；仅视觉层，不参与索敌/碰撞/选中。
 * ===================================================================== */
(() => {
  'use strict';
  const api = { ready: false, segmentCount: 0, visible: false, highlight: false };
  let cv = null, ctx = null;
  const COL = { head: '#00e5ff', relay: '#b46bff', end: '#ffd24a' };
  function viewportEl() { return document.getElementById('viewport') || document.querySelector('#viewport') || document.body; }
  function chainList() { try { return (window.__COMBAT && typeof window.__COMBAT.relayChains === 'function') ? window.__COMBAT.relayChains() : []; } catch (e) { return []; } }
  function selectedUids() {
    const sel = new Set();
    try {
      if (window.__COMBAT && typeof window.__COMBAT.list === 'function') {
        for (const u of window.__COMBAT.list().units) if (u.selected) sel.add(u.uid);
      }
    } catch (e) {}
    return sel;
  }
  function ensureCanvas() {
    if (cv) return;
    cv = document.createElement('canvas'); cv.id = 'c3331-relay-canvas';
    cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:7;';
    viewportEl().appendChild(cv);
    ctx = cv.getContext('2d');
    api.ready = true;
  }
  function cellScreen(c, r) {
    const T = window.__TACTICAL;
    if (!T || typeof T.tileToScreen !== 'function') return null;
    const p = T.tileToScreen(c, r);
    const vr = viewportEl().getBoundingClientRect();
    return { x: p.x - vr.left, y: p.y - vr.top };
  }
  function syncRelayLines() {
    ensureCanvas();
    if (!ctx) return;
    const vw = viewportEl().clientWidth, vh = viewportEl().clientHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (cv.width !== Math.round(vw * dpr) || cv.height !== Math.round(vh * dpr)) { cv.width = Math.round(vw * dpr); cv.height = Math.round(vh * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, vw, vh);
    const chains = chainList();
    const sel = selectedUids();
    let segCount = 0, hl = false;
    for (const ch of chains) {
      const nodes = [ch.headPos, ...(ch.prismPos || []), ch.targetPos];
      if (nodes.some((n) => !n)) continue;
      const segs = ch.segments || [];
      const chainSel = sel.has(ch.head) || ch.prisms.some((p) => sel.has(p));
      if (chainSel) hl = true;
      const pts = nodes.map((n) => cellScreen(n[0], n[1]));
      if (pts.some((p) => !p)) continue;
      for (let i = 0; i < pts.length - 1; i++) {
        const seg = segs[i] || {};
        if (seg.blocked) continue;                 /* 遮挡段不画持续光线 */
        const color = seg.kind === 'head' ? COL.head : (i === pts.length - 2 ? COL.end : COL.relay);
        ctx.strokeStyle = color;
        ctx.lineWidth = chainSel ? 3 : 2;
        ctx.globalAlpha = chainSel ? 1 : 0.85;
        ctx.shadowColor = color; ctx.shadowBlur = chainSel ? 8 : 4;
        ctx.beginPath();
        ctx.moveTo(pts[i].x, pts[i].y);
        ctx.lineTo(pts[i + 1].x, pts[i + 1].y);
        ctx.stroke();
        segCount++;
      }
    }
    ctx.shadowBlur = 0; ctx.globalAlpha = 1;
    api.segmentCount = segCount; api.visible = segCount > 0; api.highlight = hl;
  }
  window.__C3331 = { syncRelayLines, api, colors: COL };
})();
"""

def apply_v3331(s: str) -> str:
    # ============================ D3：运输车统一开出 ============================

    # D3-1：把 placeBuilding 挂到 __TACTICAL，供单位/生产闭包跨闭包落位运输车
    s = _rep_once(
        s,
        "  objects: MAP.objects, pickTile, placeHover, updateTargetReadout, renderer, scene,",
        "  objects: MAP.objects, pickTile, placeHover, updateTargetReadout, renderer, scene, placeBuilding,",
        "D3-1 export placeBuilding",
    )

    # D3-2：运输车载具元数据（不在 ROSTER/BY_KEY）；requestPrint 放行 transport
    s = _rep_once(
        s,
        """  function printers() { return BUILDINGS.filter((b) => isPrinter(b) && b.accent !== 'red' && b.state === 'intact'); }
  function requestPrint(key) {
    const u = BY_KEY[key];
    if (!u) return { ok: false, reason: 'UNKNOWN UNIT' };""",
        """  function printers() { return BUILDINGS.filter((b) => isPrinter(b) && b.accent !== 'red' && b.state === 'intact'); }
  /* v3.33.1 D3：运输车不在 ROSTER/BY_KEY，补一份打印用元数据（时间/HP/短名取合理默认，待策划调优） */
  const __C3331_TRANSPORT_META = { key: 'transport', time: 6.0, hp: 320, short: '运输车' };
  function requestPrint(key) {
    const __isT = key === 'transport';
    const u = BY_KEY[key] || (__isT ? __C3331_TRANSPORT_META : null);
    if (!u) return { ok: false, reason: 'UNKNOWN UNIT' };""",
        "D3-2 requestPrint transport",
    )

    # D3-3：printJob 标记产出类别（building=运输车，落位走 placeBuilding；unit=既有坦克）
    s = _rep_once(
        s,
        "    idle.printJob = { key, t0, dur: u.time, cell };",
        "    idle.printJob = { key, t0, dur: u.time, cell, kind: __isT ? 'building' : 'unit', accent: 'blue' };",
        "D3-3 printJob kind",
    )

    # D3-4：完工取元数据时对运输车兜底（BY_KEY 缺省）
    s = _rep_once(
        s,
        "      const u = BY_KEY[j.key];\n      startDrive(b, j, cell);",
        "      const u = BY_KEY[j.key] || __C3331_TRANSPORT_META;\n      startDrive(b, j, cell);",
        "D3-4 v39Tick meta fallback",
    )

    # D3-5：drive 段携带类别/阵营，落位分支据此分流
    s = _rep_once(
        s,
        "    const d = { key: j.key, from: [pc + dx * k, pr + dy * k], to: [tx, ty], lvl: lvl, t0: clockNow(), dur: DRIVE_DUR };",
        "    const d = { key: j.key, from: [pc + dx * k, pr + dy * k], to: [tx, ty], lvl: lvl, t0: clockNow(), dur: DRIVE_DUR, kind: j.kind, accent: j.accent || 'blue' };",
        "D3-5 drive kind/accent",
    )

    # D3-6：开出到格后，运输车落位走 placeBuilding 分支；其余载具维持 spawnUnitAt
    s = _rep_once(
        s,
        """      const u = spawnUnitAt(d.key, d.to[0], d.to[1]);
      if (!u) continue;""",
        """      if (d.kind === 'building') {
        const tb = window.__TACTICAL.placeBuilding('transport', d.to[0], d.to[1], 'intact', d.accent || 'blue');
        if (tb) { tb._madeBy = 'printJob'; setStatus(`PRINTED \\u2713 \\u8FD0\\u8F93\\u8F66 \\u00B7 \\u51FA\\u5382 @ (${d.to[0]},${d.to[1]})`); markUnitCards(); _dirty = true; }
        continue;
      }
      const u = spawnUnitAt(d.key, d.to[0], d.to[1]);
      if (!u) continue;""",
        "D3-6 drive completion building branch",
    )

    # D3-9：打印中逐层显形兜底对 BY_KEY 缺省的运输车跳过（E2 资产缺口，不抛 .sprites 未定义）
    s = _rep_once(
        s,
        "        const sp = BY_KEY[j.key].sprites.intact;",
        "        const _metaJ = BY_KEY[j.key] || __C3331_TRANSPORT_META;\n        if (!_metaJ || !_metaJ.sprites) { continue; }\n        const sp = _metaJ.sprites.intact;",
        "D3-9 print ghost sprite guard",
    )

    # D3-10：putInstance 对 BY_KEY 缺省（运输车）跳过实例写入，不抛 .sprites 未定义
    s = _rep_once(
        s,
        "    const sp = BY_KEY[key].sprites.intact, rect = sp.atlasRect, W = rect[2], H = rect[3];",
        "    const _m = BY_KEY[key] || (key === 'transport' ? __C3331_TRANSPORT_META : null);\n"
        "    if (!_m || !_m.sprites) return;\n"
        "    const sp = _m.sprites.intact, rect = sp.atlasRect, W = rect[2], H = rect[3];",
        "D3-10 putInstance sprite guard",
    )

    # D3-11：unitScreenOf 对缺省精灵的单位返回 null（拾取调用方已判空）
    s = _rep_once(
        s,
        "    const sp = BY_KEY[u.key].sprites.intact, rect = renderer.domElement.getBoundingClientRect();",
        "    const _m = BY_KEY[u.key] || (u.key === 'transport' ? __C3331_TRANSPORT_META : null);\n"
        "    if (!_m || !_m.sprites) return null;\n"
        "    const sp = _m.sprites.intact, rect = renderer.domElement.getBoundingClientRect();",
        "D3-11 unitScreenOf guard",
    )

    # D3-12：unitAlphaAt 对缺省精灵按不透明放行（避免读空 atlasRect）
    s = _rep_once(
        s,
        "    const rect = BY_KEY[u.key].sprites.intact.atlasRect;",
        "    const _m = BY_KEY[u.key] || (u.key === 'transport' ? __C3331_TRANSPORT_META : null);\n"
        "    if (!_m || !_m.sprites) return true;\n"
        "    const rect = _m.sprites.intact.atlasRect;",
        "D3-12 unitAlphaAt guard",
    )

    # D3-7：运输车卡点击 → 走统一打印下单（此前仅看说明）
    s = _rep_once(
        s,
        "      btn.dataset.type = 'transport';",
        "      btn.dataset.type = 'transport';\n      btn.addEventListener('click', (e) => { e.preventDefault(); try { window.__PRINT.request('transport'); } catch (err) { setStatus('TRANSPORT OFFLINE \\u00B7 \\u6253\\u5370\\u5382\\u4E0D\\u53EF\\u7528'); } });",
        "D3-7 transport card order",
    )

    # ============================ v330：双槽位 / 取消 / 就绪清单 ============================

    # V30-1：状态机拆建筑线（queue/job/wait）与防御线（defQueue/defJob），ready 共用
    s = _rep_once(
        s,
        "  const Q = { queue: [], job: null, wait: null, ready: [] };",
        "  const Q = { queue: [], job: null, wait: null, defQueue: [], defJob: null, ready: [] };",
        "V30-1 dual slots Q",
    )

    # V30-2：防御线独立开工（不占建筑线槽位）
    s = _rep_once(
        s,
        """  function startNext() {
    if (Q.job || Q.wait || !Q.queue.length) return false;
    const c = Q.queue[0];
    if (!yards().length) { setStatus('HOLD · 没有完好的建造场：集装箱生产等待建造场就绪'); return false; }
    Q.queue.shift();
    const p = BY_C[c];
    Q.job = { c: c, t0: nowSec(), dur: p.time };
    setStatus(`START · ${p.zh} · 完工后自动出现在建造场旁`);
    return true;
  }""",
        """  function startNext() {
    if (Q.job || Q.wait || !Q.queue.length) return false;
    const c = Q.queue[0];
    if (!yards().length) { setStatus('HOLD · 没有完好的建造场：集装箱生产等待建造场就绪'); return false; }
    Q.queue.shift();
    const p = BY_C[c];
    Q.job = { c: c, t0: nowSec(), dur: p.time };
    setStatus(`START · ${p.zh} · 完工后自动出现在建造场旁`);
    return true;
  }
  /* v3.33.1 V30：防御线独立计时槽位——防御排队/作业不被建筑线阻塞，反之亦然 */
  function startNextDef() {
    if (Q.defJob || !Q.defQueue.length) return false;
    const c = Q.defQueue[0];
    if (!yards().length) { setStatus('HOLD · 没有完好的建造场：防御生产等待建造场就绪'); return false; }
    Q.defQueue.shift();
    const p = BY_C[c];
    Q.defJob = { c: c, t0: nowSec(), dur: p.time };
    setStatus(`START · ${p.zh}（防御线）· 完工后进入就绪待部署`);
    return true;
  }""",
        "V30-2 startNextDef",
    )

    # V30-3：orderProd 按 tab 路由到对应槽位；再点取消对应作业/排队
    s = _rep_once(
        s,
        """  function orderProd(c) {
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
  }""",
        """  function orderProd(c) {
    const p = BY_C[c]; if (!p) return false;
    const def = p.tab === 'defense';
    const queue = def ? Q.defQueue : Q.queue;
    const job = def ? Q.defJob : Q.job;
    if (job && job.c === c) {                          /* 再点一次正在生产的卡 → 取消（对应线） */
      if (def) Q.defJob = null; else Q.job = null;
      setStatus(`PRODUCTION CANCELLED · ${p.zh}`); syncCards();
      if (def) startNextDef(); else startNext();
      return true;
    }
    const i = queue.indexOf(c);
    if (i >= 0) { queue.splice(i, 1); setStatus(`QUEUE REMOVED · ${p.zh}`); syncCards(); return true; }
    queue.push(c);
    const started = def ? startNextDef() : startNext();
    if (!started) setStatus(def
      ? `QUEUED · ${p.zh} 已排队（防御线）· 等当前防御作业完工后开工`
      : (Q.wait ? `QUEUED · ${p.zh} 已排队 · 等「${BY_C[Q.wait.c].zh}」落位后开工`
        : (Q.job ? `QUEUED · ${p.zh} 已排队 · 等「${BY_C[Q.job.c].zh}」完工后开工` : `QUEUED · ${p.zh} 已排队 · 等待完好的建造场`)));
    syncCards();
    return true;
  }
  /* v3.33.1 V30：取消就绪防御——从就绪清单摘除，不进 BUILDINGS、不占槽位 */
  function cancelReady(c) {
    const i = Q.ready.indexOf(c);
    if (i < 0) return false;
    Q.ready.splice(i, 1);
    const p = BY_C[c];
    setStatus(`READY REMOVED · ${p ? p.zh : c} 已取消部署`);
    syncCards();
    return true;
  }""",
        "V30-3 orderProd dual + cancelReady",
    )

    # V30-4：tick 防御线作业完工 → 就绪；建筑线流程不变；空闲各开各的
    s = _rep_once(
        s,
        """    /* 2) 当前作业倒计时结束 → 落位 / 进入等待 */
    if (!Q.wait && Q.job && (t - Q.job.t0) >= Q.job.dur) {
      const c = Q.job.c; Q.job = null;
      const pDone = BY_C[c];
      if (pDone.tab === 'defense') {
        Q.ready.push(c);
        setStatus(`READY · ${pDone.zh} 已就绪 · 点防御卡选点部署`);
      } else {
        let ok = false;
        const spot = findSpot(c);
        if (spot) ok = deliver(c, spot);
        if (!ok) { Q.wait = { c: c, _n: 0 }; setStatus(`WAITING · ${BY_C[c].zh} 已完工 · 建造场周围没有空位 · 图标变灰等待空位`); }
      }
      _lastPctMsg = -1;
    }
    /* 3) 空闲则开工下一项 */
    if (!Q.job && !Q.wait && Q.queue.length) startNext();""",
        """    /* 2) 建筑线作业倒计时结束 → 落位 / 进入等待（防御已移到防御线，此处只处理建筑线） */
    if (!Q.wait && Q.job && (t - Q.job.t0) >= Q.job.dur) {
      const c = Q.job.c; Q.job = null;
      let ok = false;
      const spot = findSpot(c);
      if (spot) ok = deliver(c, spot);
      if (!ok) { Q.wait = { c: c, _n: 0 }; setStatus(`WAITING · ${BY_C[c].zh} 已完工 · 建造场周围没有空位 · 图标变灰等待空位`); }
      _lastPctMsg = -1;
    }
    /* 2b) 防御线作业倒计时结束 → 就绪待部署（独立槽位，不受建筑线 wait/job 阻塞） */
    if (Q.defJob && (t - Q.defJob.t0) >= Q.defJob.dur) {
      const c = Q.defJob.c; Q.defJob = null;
      const pDone = BY_C[c];
      Q.ready.push(c);
      setStatus(`READY · ${pDone.zh} 已就绪 · 点防御卡选点部署`);
      _lastPctMsg = -1;
    }
    /* 3) 空闲则各线开工下一项 */
    if (!Q.job && !Q.wait && Q.queue.length) startNext();
    if (Q.defQueue.length) startNextDef();""",
        "V30-4 tick dual completion",
    )

    # V30-5：卡片状态识别防御线作业/排队
    s = _rep_once(
        s,
        """  function cardState(c) {
    if (Q.wait && Q.wait.c === c) return { st: 'wait', p: 1 };
    if (Q.ready.indexOf(c) >= 0) return { st: 'ready', p: 1 };
    if (Q.job && Q.job.c === c) return { st: 'active', p: clamp01((nowSec() - Q.job.t0) / Q.job.dur) };""",
        """  function cardState(c) {
    if (Q.wait && Q.wait.c === c) return { st: 'wait', p: 1 };
    if (Q.ready.indexOf(c) >= 0) return { st: 'ready', p: 1 };
    if (Q.defJob && Q.defJob.c === c) return { st: 'active', p: clamp01((nowSec() - Q.defJob.t0) / Q.defJob.dur) };
    if (Q.job && Q.job.c === c) return { st: 'active', p: clamp01((nowSec() - Q.job.t0) / Q.job.dur) };""",
        "V30-5 cardState defense channel",
    )

    # V30-6：重置清空防御线槽位
    s = _rep_once(
        s,
        "  function resetProd() { Q.queue.length = 0; Q.job = null; Q.wait = null; Q.ready.length = 0; _lastPctMsg = -1; syncCards(true); }",
        "  function resetProd() { Q.queue.length = 0; Q.job = null; Q.wait = null; Q.defQueue.length = 0; Q.defJob = null; Q.ready.length = 0; _lastPctMsg = -1; syncCards(true); }",
        "V30-6 resetProd def",
    )

    # D3-8：jobs 桥接暴露产出类别（building=运输车 / unit=坦克），供自检观测开出路径
    s = _rep_once(
        s,
        "    jobs: () => BUILDINGS.filter((b) => b.printJob).map((b) => { const j = b.printJob; return { printer: b.uid, col: b.col, row: b.row, key: j.key, cell: j.cell, p: jobProgress(j), t0: j.t0, dur: j.dur, waiting: !!j._wait }; }),",
        "    jobs: () => BUILDINGS.filter((b) => b.printJob).map((b) => { const j = b.printJob; return { printer: b.uid, col: b.col, row: b.row, key: j.key, kind: j.kind || 'unit', cell: j.cell, p: jobProgress(j), t0: j.t0, dur: j.dur, waiting: !!j._wait }; }),",
        "D3-8 jobs kind",
    )

    # V30-7b：hurry 同时推进建筑线与防御线作业（自检/调试快进）
    s = _rep_once(
        s,
        "    hurry: (sec) => { if (Q.job) Q.job.t0 -= (sec == null ? 1e6 : sec); return !!Q.job; },",
        "    hurry: (sec) => { const d = sec == null ? 1e6 : sec; if (Q.job) Q.job.t0 -= d; if (Q.defJob) Q.defJob.t0 -= d; return !!(Q.job || Q.defJob); },",
        "V30-7b hurry dual",
    )

    # V30-7：自检/调试桥接：取消就绪、就绪清单、双槽位状态
    s = _rep_once(
        s,
        "    ready: () => Q.ready.slice(),",
        """    ready: () => Q.ready.slice(),
    cancelReady: (c) => cancelReady(c),
    readyList: () => Q.ready.map((c, i) => ({ c, i, zh: BY_C[c] ? BY_C[c].zh : c, direct: !!BY_C[c] && BY_C[c].direct })),""",
        "V30-7 ready/cancelReady API",
    )
    s = _rep_once(
        s,
        "      return { queue: Q.queue.slice(), job: Q.job ? { c: c, dur: dur, p: p, left: left } : null, wait: Q.wait ? Q.wait.c : null, ready: Q.ready.slice(), cards: cards };",
        "      return { queue: Q.queue.slice(), job: Q.job ? { c: c, dur: dur, p: p, left: left } : null, wait: Q.wait ? Q.wait.c : null, defQueue: Q.defQueue.slice(), defJob: Q.defJob ? { c: Q.defJob.c, dur: Q.defJob.dur, p: clamp01((nowSec() - Q.defJob.t0) / Q.defJob.dur) } : null, ready: Q.ready.slice(), cards: cards };",
        "V30-7 state dual slots",
    )

    # ============================ C5：持续段链光线 + 选中高亮 ============================

    # C5-1：cRelayChains 暴露节点坐标（供持续线段落位；不改选曲/遮挡/伤害语义）
    s = _rep_once(
        s,
        """      return {
        head: chain.head.uid,
        headKey: chain.head.key || chain.head.type,
        prisms: chain.prisms.map(q => q.uid),
        target: chain.target.uid,
        hops: chain.hops,
        damage: Math.round(chain.damage * 100) / 100,
        powerDrain: RELAY_POWER_DRAIN,
        segments: segs,
      };""",
        """      return {
        head: chain.head.uid,
        headKey: chain.head.key || chain.head.type,
        prisms: chain.prisms.map(q => q.uid),
        target: chain.target.uid,
        hops: chain.hops,
        damage: Math.round(chain.damage * 100) / 100,
        powerDrain: RELAY_POWER_DRAIN,
        headPos: [chain.head.col, chain.head.row],
        prismPos: chain.prisms.map(q => [q.col, q.row]),
        targetPos: [chain.target.col, chain.target.row],
        segments: segs,
      };""",
        "C5-1 chain node coords",
    )

    # C5-2：持续链光线覆盖层（three.js LineSegments，顶点色分色 + 选中高亮）；挂 animate 每帧同步
    s = _rep_once(
        s,
        "  renderer.render(scene, camera);\n  drawMinimap();",
        """  renderer.render(scene, camera);
  try { if (window.__C3331 && typeof window.__C3331.syncRelayLines === 'function') window.__C3331.syncRelayLines(); } catch (e) {}
  drawMinimap();""",
        "C5-2 animate hook",
    )

    # C5-3：覆盖层实现（IIFE 注入主脚本内 animate 调用之后；scene/THREE 经 __TACTICAL 桥接）
    s = _rep_once(
        s,
        "  window.__UX = { version: '1.0.0',",
        C5_IIFE + "  window.__UX = { version: '1.0.0',",
        "C5-3 relay overlay IIFE",
    )

    # ---- 版本整串 replace 3.33.0 → 3.33.1 ----
    if "3.33.0" in s:
        s = s.replace("3.33.0", "3.33.1")
    assert "3.33.0" not in s, "版本 3.33.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    patched = apply_v3331(text)
    target.write_text(patched, encoding="utf-8")
    print("v3331 patched", target)
