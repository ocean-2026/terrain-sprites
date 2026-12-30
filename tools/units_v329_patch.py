#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.29 补丁（补丁链第 42 步，3.28.0 → 3.29.0）。

COMBAT_SPEC.md §15 + TODO F1–F6 / E1/E2：
- F3：左键空地移动 / 点目标攻击（拖拽仍框选；点建筑维持选中/拆除语义）。
- F4：行驶全程可见 + 朝向转向 + 行进动画（tween 相位 / 朝向可观测）。
- F1：去单位选中括号 / 包围框；血条与名称标签保留。
- F2：printer_factory / printer_container 足迹 3×3 → 2×2（meta JSON 另改）。
- F5：载货口径收紧——只装折叠集装箱箱体 + 己方载具；已展开建筑拒装。
- F6：coilcannon 去集装箱版本，原地直建 + 生长成型（不挂 D 展开）。
- 版本整串 replace 3.28.0 → 3.29.0（替换后无残留）。

约定：每个锚点 rep 命中 == 1；幂等（重复 apply 不再替换）。
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

V329_MARK = "/* v3.29 · F3/F4 module */"


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


# ---------------------------------------------------------------------------
# v3.29 行为模块（注入主 IIFE 闭包；复用 UNITS / SEL_SET / DRIVES / 既有指令口）
# ---------------------------------------------------------------------------
C329_JS = r"""
  /* ===================================================================== */
  /* v3.29 · F3 左键移动 / 攻击指令 + F4 行驶朝向 / 相位观测                  */
  /* ===================================================================== */
  const MOVE_DUR = 1.8;
  function c329SelfUnits() {
    const out = [];
    for (const uid of SEL_SET) { const u = UNITS.find(q => q.uid === uid); if (u && u.alive && u.team === 'blue') out.push(u); }
    return out;
  }
  function c329FreeNear(c, r) {
    if (c >= 0 && r >= 0 && c < MAP_COLS && r < MAP_ROWS && cellLandOK(c, r) && !unitAt(c, r) && !bldGetBuildingAtCell(c, r) && !driveCellTaken(c, r)) return [c, r];
    for (let d = 1; d <= 6; d++) for (let dr = -d; dr <= d; dr++) for (let dc = -d; dc <= d; dc++) {
      if (Math.max(Math.abs(dc), Math.abs(dr)) !== d) continue;
      const cc = c + dc, rr = r + dr;
      if (cc < 0 || rr < 0 || cc >= MAP_COLS || rr >= MAP_ROWS) continue;
      if (cellLandOK(cc, rr) && !unitAt(cc, rr) && !bldGetBuildingAtCell(cc, rr) && !driveCellTaken(cc, rr)) return [cc, rr];
    }
    return null;
  }
  function c329OrderMove(u, c, r) {
    if (!cellLandOK(c, r)) return false;            /* 非法落点（水 / 虚空）直接拒绝，不做邻近兜底 */
    const spot = c329FreeNear(c, r); if (!spot) return false;
    const lvl = (MAP.lvl && MAP.lvl[spot[1] * MAP_COLS + spot[0]] != null) ? MAP.lvl[spot[1] * MAP_COLS + spot[0]] : 0;
    const rec = { kind: 'move', unit: u, key: u.key, from: [u.col, u.row], to: [spot[0], spot[1]], lvl, t0: clockNow(), dur: MOVE_DUR };
    DRIVES.push(rec); u._mvMove = rec;
    return true;
  }
  function c329OrderAttack(u, tUid) {
    if (window.__COMBAT && typeof window.__COMBAT.orderAttack === 'function') return window.__COMBAT.orderAttack(u.uid, tUid);
    return false;
  }
  function c329GroundCell(e) {
    const g = clientToGround(e.clientX, e.clientY); if (!g) return null;
    const c = Math.round(g.x + HALF_W), r = Math.round(g.z + HALF_D);
    if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return null;
    return { c, r };
  }
  function c329ClickOrder(e) {
    if (e.ctrlKey || e.metaKey) return false;
    const self = c329SelfUnits(); if (!self.length) return false;
    let tgt = null;
    try { tgt = (typeof cResolveTarget === 'function') ? cResolveTarget(e.clientX, e.clientY) : null; } catch (e2) { tgt = null; }
    if (tgt) {
      const hostile = tgt.team && tgt.team !== 'blue';
      if (hostile) {
        for (const u of self) c329OrderAttack(u, tgt.uid);
        setStatus(`ATTACK ▶ ${self.length} 单位 → ${tgt.nameZh || tgt.key || tgt.uid}`);
        return true;
      }
      return false;   /* 己方单位 / 建筑：维持既有选中语义 */
    }
    const g = c329GroundCell(e); if (!g) return false;
    if (!cellLandOK(g.c, g.r) || unitAt(g.c, g.r) || bldGetBuildingAtCell(g.c, g.r)) {
      setStatus('MOVE DENIED · 落点不可通行 / 被占用');
      return true;
    }
    let n = 0;
    for (const u of self) { if (c329OrderMove(u, g.c, g.r)) n++; }
    setStatus(n ? `MOVE ▶ ${n} 单位 → (${g.c},${g.r})` : 'MOVE DENIED · 无可落位格');
    return true;
  }
  function c329Drives() {
    return DRIVES.map(d => {
      const fr = clamp01((clockNow() - d.t0) / d.dur);
      const dc = d.to[0] - d.from[0], dr = d.to[1] - d.from[1];
      return { kind: d.kind || 'print', uid: d.unit ? d.unit.uid : null, key: d.key,
               from: d.from.slice(), to: d.to.slice(), phase: +fr.toFixed(3),
               heading: +Math.atan2(dr, dc).toFixed(3), moving: true };
    });
  }
  function c329FreeCell(uid, minDist) {
    const me = uid != null ? UNITS.find(q => q.uid === uid) : null;
    let best = null, bestD = Infinity;
    for (let r = 2; r < MAP_ROWS - 2; r++) for (let c = 2; c < MAP_COLS - 2; c++) {
      if (!cellLandOK(c, r) || unitAt(c, r) || bldGetBuildingAtCell(c, r) || driveCellTaken(c, r)) continue;
      if (me && Math.abs(c - me.col) + Math.abs(r - me.row) < (minDist || 3)) continue;
      const d = me ? (c - me.col) ** 2 + (r - me.row) ** 2 : 0;
      if (d < bestD) { bestD = d; best = [c, r]; }
    }
    return best;
  }
  function c329Blocked() {
    for (let r = 2; r < MAP_ROWS - 2; r++) for (let c = 2; c < MAP_COLS - 2; c++) {
      if (!cellLandOK(c, r)) return [c, r];
    }
    return null;
  }
  function c329CellScreen(c, r) {
    const [gx, gy, gz] = unitGround(c, r, 0);
    const v = new THREE.Vector3(gx, gy, gz).project(camera);
    const rect = renderer.domElement.getBoundingClientRect();
    return [rect.left + (v.x * 0.5 + 0.5) * rect.width, rect.top + (-v.y * 0.5 + 0.5) * rect.height];
  }
  window.__C329 = {
    clickOrder: c329ClickOrder,
    orderMove: (uid, c, r) => { const u = UNITS.find(q => q.uid === uid); return u ? c329OrderMove(u, c, r) : false; },
    orderAttack: (uid, tUid) => { const u = UNITS.find(q => q.uid === uid); return u ? c329OrderAttack(u, tUid) : false; },
    drives: c329Drives, selfUnits: () => c329SelfUnits().map(u => u.uid), cellScreen: c329CellScreen,
    freeCell: c329FreeCell, blocked: c329Blocked, f1: { bracketRemoved: true },
  };
"""


def apply_v329(s: str) -> str:
    # ---- F6: 巨炮去集装箱（PROD 直建） ----
    s = _rep_once(
        s,
        "    { c: 'coilcannon_container', b: 'coilcannon',       zh: '线圈巨炮箱', time: 10.0, tab: 'defense' },   /* v3.14：防御页签 */",
        "    { c: 'coilcannon',  b: 'coilcannon',  zh: '线圈巨炮', time: 10.0, tab: 'defense', direct: true },   /* v3.29 F6：去集装箱，原地直建 + 生长成型 */",
        "F6 PROD",
    )

    # ---- F6: 折叠类型清单摘除 ----
    s = _rep_once(
        s,
        "  const UNFOLD_TYPES = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container', 'coilcannon_container'];",
        "  const UNFOLD_TYPES = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];",
        "F6 UNFOLD_TYPES",
    )
    s = _rep_once(
        s,
        "function v39IsContainer(t) {\n  return t === 'yard_container' || t === 'printer_container' || t === 'fusion_container' || t === 'ring_container' || t === 'antimatter_container' || t === 'coilcannon_container';\n}",
        "function v39IsContainer(t) {\n  return t === 'yard_container' || t === 'printer_container' || t === 'fusion_container' || t === 'ring_container' || t === 'antimatter_container';\n}",
        "F6 v39IsContainer",
    )
    s = _rep_once(
        s,
        "    U.containerTypes = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container', 'coilcannon_container'];",
        "    U.containerTypes = ['yard_container', 'printer_container', 'fusion_container', 'ring_container', 'antimatter_container'];",
        "F6 containerTypes",
    )

    # ---- F6: FOG_R / HP_MAX 摘除集装箱条目 ----
    s = _rep_once(
        s,
        "antimatter_container: 5.5, coilcannon: 6.0, coilcannon_container: 4.5, laser_tower: 4.0",
        "antimatter_container: 5.5, coilcannon: 6.0, laser_tower: 4.0",
        "F6 FOG_R",
    )
    s = _rep_once(
        s,
        "antimatter_container: 1100, coilcannon: 1200, coilcannon_container: 600, laser_tower: 500",
        "antimatter_container: 1100, coilcannon: 1200, laser_tower: 500",
        "F6 HP_MAX",
    )

    # ---- F6: v320 折叠映射摘除 ----
    s = _rep_once(
        s,
        "  const CT = { construction_yard: 'yard_container', printer_factory: 'printer_container', fusion_plant: 'fusion_container', confinement_ring: 'ring_container', antimatter_plant: 'antimatter_container', coilcannon: 'coilcannon_container' };",
        "  const CT = { construction_yard: 'yard_container', printer_factory: 'printer_container', fusion_plant: 'fusion_container', confinement_ring: 'ring_container', antimatter_plant: 'antimatter_container' };",
        "F6 CT",
    )
    s = _rep_once(
        s,
        "  const UNFOLD_TO = { yard_container: 'construction_yard', printer_container: 'printer_factory', fusion_container: 'fusion_plant', ring_container: 'confinement_ring', antimatter_container: 'antimatter_plant', coilcannon_container: 'coilcannon' };",
        "  const UNFOLD_TO = { yard_container: 'construction_yard', printer_container: 'printer_factory', fusion_container: 'fusion_plant', ring_container: 'confinement_ring', antimatter_container: 'antimatter_plant' };",
        "F6 UNFOLD_TO",
    )

    # ---- F6: v328 运行态清单摘除集装箱条目 ----
    s = _rep_once(
        s,
        "    'laser_tower', 'prism_tower', 'coilcannon', 'coilcannon_container',\n",
        "    'laser_tower', 'prism_tower', 'coilcannon',\n",
        "F6 IDLE_RUNNING",
    )

    # ---- F1: 去单位选中括号 / 包围框（保留血条 + 名称标签） ----
    s = _rep_once(
        s,
        """      if (isSel) {
        const primary = (u.uid === UNIT_SEL);
        const bx = s.x - vr.left + 2, by = s.y - vr.top + 2, bwd = s.w - 4, bht = s.h - 4, L = Math.min(18, bwd * 0.2);
        uxCtx.strokeStyle = primary ? '#ffffff' : '#9fdcff'; uxCtx.lineWidth = primary ? 1.6 : 1.3;
        uxCtx.beginPath();
        for (const [ox, oy, sx, sy] of [[bx, by, 1, 1], [bx + bwd, by, -1, 1], [bx + bwd, by + bht, -1, -1], [bx, by + bht, 1, -1]]) {
          uxCtx.moveTo(ox + sx * L, oy); uxCtx.lineTo(ox, oy); uxCtx.lineTo(ox, oy + sy * L);
        }
        uxCtx.stroke();
        uxCtx.strokeStyle = primary ? 'rgba(255,255,255,0.35)' : 'rgba(159,220,255,0.28)'; uxCtx.lineWidth = 1;
        uxCtx.strokeRect(bx, by, bwd, bht);
      }
""",
        "",
        "F1 selection box",
    )

    # ---- F3: handleClickSel 顶部挂 v329 指令口（v320 吞咽之后） ----
    s = _rep_once(
        s,
        "    if (window.__V320 && window.__V320._swallow()) { window.__V320._swallow(false); return; }",
        "    if (window.__V320 && window.__V320._swallow()) { window.__V320._swallow(false); return; }\n"
        "    if (window.__C329 && window.__C329.clickOrder(e)) { _dirty = true; return; }",
        "F3 click hook",
    )

    # ---- 注入 v3.29 行为模块 ----
    s = _rep_once(
        s,
        "    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }\n  };\n",
        "    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }\n  };\n" + V329_MARK + "\n" + C329_JS,
        "C329 module",
    )

    # ---- F3/F4: 开出 tween 到格：原地移动单位就地更新（不重新 spawn） ----
    s = _rep_once(
        s,
        """      DRIVES.splice(i, 1);
      const u = spawnUnitAt(d.key, d.to[0], d.to[1]);
      if (!u) continue;
""",
        """      DRIVES.splice(i, 1);
      if (d.unit) {
        const uu = d.unit;
        if (uu && uu.alive) { uu.col = d.to[0]; uu.row = d.to[1]; uu.level = d.lvl; delete uu._mvMove; try { syncUnitLayer(); markUnitCards(); } catch (e) {} }
        continue;
      }
      const u = spawnUnitAt(d.key, d.to[0], d.to[1]);
      if (!u) continue;
""",
        "F3 drive arrival",
    )

    # ---- F3: 移动中的单位不在静态层重复绘制（由 DRIVES 段渲染） ----
    s = _rep_once(
        s,
        "    for (const u of UNITS) {\n      if (slot >= UCAP) break;",
        "    for (const u of UNITS) {\n      if (u._mvMove) continue;            /* v3.29 F3：移动指令 tween 途中由 DRIVES 段渲染，避免双影 */\n      if (slot >= UCAP) break;",
        "F3 skip moving static",
    )

    # ---- F4: DRIVES 段传朝向 + 相位给实例 ----
    s = _rep_once(
        s,
        """      const bump = 0.09 * Math.abs(Math.sin(fr * Math.PI * 3.0)) * (1 - 0.6 * fr);
      putInstance(slot++, d.key, cf, rf, d.lvl, 1, 1, 0, bump);
""",
        """      const bump = 0.09 * Math.abs(Math.sin(fr * Math.PI * 3.0)) * (1 - 0.6 * fr);
      const hd = Math.atan2(d.to[1] - d.from[1], d.to[0] - d.from[0]);
      putInstance(slot++, d.key, cf, rf, d.lvl, 1, 1, 0, bump, { heading: hd, phase: fr });
""",
        "F4 drive heading",
    )

    # ---- F4: putInstance 签名加 opt（朝向旋转 + 行进相位） ----
    s = _rep_once(
        s,
        "  function putInstance(slot, key, c, r, lvl, sc, reveal, glow, bump) {",
        "  function putInstance(slot, key, c, r, lvl, sc, reveal, glow, bump, opt) {",
        "F4 putInstance sig",
    )
    s = _rep_once(
        s,
        """    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc);
    _m4.makeBasis(_uR, _uU, CAM_N);
""",
        """    const _hd = (opt && opt.heading) || 0;
    const _cs = Math.cos(_hd), _sn = Math.sin(_hd);
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc * _cs).addScaledVector(CAM_U, W * BLD_S_PX * sc * _sn);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc * _cs).addScaledVector(CAM_R, -H * BLD_S_PX * sc * _sn);
    _m4.makeBasis(_uR, _uU, CAM_N);
""",
        "F4 putInstance basis",
    )

    # ---- F3: 清空时一并清掉移动指令标记 ----
    s = _rep_once(
        s,
        "    DRIVES.length = 0;            /* v3.16：清空开出 tween 队列 */",
        "    DRIVES.length = 0;            /* v3.16：清空开出 tween 队列 */\n    for (const u of UNITS) delete u._mvMove;   /* v3.29 F3：清移动指令标记 */",
        "F3 clearUnits",
    )

    # ---- F5: 主闭包经 __PRINT 暴露单位对象 / 移除 / 原始 spawn（供 v320 运输车间接访问） ----
    s = _rep_once(
        s,
        "    selList: () => [...SEL_SET],",
        "    selList: () => [...SEL_SET],\n"
        "    findUnit: (uid) => UNITS.find((q) => q.uid === uid) || null,\n"
        "    removeUnit: (u) => { const k = UNITS.indexOf(u); if (k >= 0) UNITS.splice(k, 1); if (UNIT_SEL === u.uid) UNIT_SEL = null; SEL_SET.delete(u.uid); try { syncUnitLayer(); markUnitCards(); } catch (e) {} },\n"
        "    spawnUnit: spawnUnitAt,",
        "F5 print api",
    )

    # ---- F5: 载货口径收紧——仅折叠集装箱箱体 + 己方载具；已展开建筑拒装 ----
    s = _rep_once(
        s,
        """  function isLoadableBld(b) {
    if (!b || isTruck(b) || b.type === 'transport') return null;
    return containerOf(b.type);
  }
""",
        """  function isLoadableBld(b) {
    if (!b || isTruck(b) || b.type === 'transport') return null;
    if (v39IsContainer(b.type)) return b.type;   /* v3.29 F5：仅折叠集装箱箱体可装；已展开建筑拒装 */
    return null;
  }
""",
        "F5 gate",
    )

    # ---- F5: 载具（UNITS）装车路径 ----
    s = _rep_once(
        s,
        """  function orderLoad(truck, b) {
""",
        """  function doLoadUnit(truck, u) {
    const cg = { kind: 'unit', type: u.key, key: u.key, hp: u.hp, maxHp: u.maxHp, accent: u.team || 'blue' };
    try { if (window.__PRINT && window.__PRINT.removeUnit) window.__PRINT.removeUnit(u); } catch (e) {}
    truck.cargo = cg; delete truck.task; delete truck._mv;
    rebuildBuildings();
    setStatus(`LOADED ✓ 运输车 @ ${truck.col},${truck.row} 已装载载具 ${u.key} · 按 D 或再点自身 = 卸货部署`);
    try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
    return { ok: true, truck: truck.uid, cargo: cg.type, col: truck.col, row: truck.row };
  }
  function orderLoadUnit(truck, u) {
    if (!isTruck(truck)) return { ok: false, reason: 'NOT TRUCK' };
    if (truck.airT != null || truck.unfoldT != null) return { ok: false, reason: 'BUSY' };
    if (truck.cargo) { setStatus('TRUCK BUSY · 运输车已载货'); return { ok: false, reason: 'ALREADY LOADED' }; }
    if (truck._mv || truck.task) { setStatus('TRUCK BUSY · 运输车正在行驶中'); return { ok: false, reason: 'MOVING' }; }
    if (!u) return { ok: false, reason: 'NOT FOUND' };
    if (u.team === 'red') { setStatus('LOAD DENIED · 敌方载具无法装载'); return { ok: false, reason: 'ENEMY' }; }
    const uCells = unitCells();
    const goals = ringGoals({ col: u.col, row: u.row, size: [1, 1] }).filter((g) => ((g[0] === truck.col && g[1] === truck.row) || walkOK(g[0], g[1], uCells)));
    if (!goals.length) { setStatus('NO ROUTE · 载具四周没有可停靠的格子'); return { ok: false, reason: 'NO GOAL' }; }
    if (goals.some((g) => g[0] === truck.col && g[1] === truck.row)) {
      const r = doLoadUnit(truck, u); return Object.assign({ path: [], order: 'adjacent' }, r);
    }
    const path = bfsPath(truck.col, truck.row, goals, uCells);
    if (!path || !path.length) { setStatus('NO ROUTE · 运输车无法驶近该载具'); return { ok: false, reason: 'NO PATH' }; }
    truck.task = { kind: 'loadUnit', unitUid: u.uid, t0: nowSec() };
    truck._mv = { path: path, i: 0, next: nowSec() + STEP_DUR };
    setStatus(`ATTACK ▶ 运输车驶向载具 ${u.key} @ ${u.col},${u.row}（${path.length} 格）→ 装车`);
    try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
    return { ok: true, order: 'move', path: path.map((p) => [p[0], p[1]]), truck: truck.uid, target: u.uid };
  }
  function orderLoad(truck, b) {
""",
        "F5 unit load",
    )

    # ---- F5: 行驶收尾识别 loadUnit ----
    s = _rep_once(
        s,
        """    if (task.kind === 'load') {
      truck.task = null;
      const b = bldByUid(task.bldUid);
      if (!b || !isLoadableBld(b)) { setStatus('LOAD ABORTED · 目标已不存在'); rebuildBuildings(); return; }
      doLoad(truck, b);
    }
""",
        """    if (task.kind === 'load') {
      truck.task = null;
      const b = bldByUid(task.bldUid);
      if (!b || !isLoadableBld(b)) { setStatus('LOAD ABORTED · 目标已不存在'); rebuildBuildings(); return; }
      doLoad(truck, b);
    }
    if (task.kind === 'loadUnit') {
      truck.task = null;
      const u = (window.__PRINT && window.__PRINT.findUnit) ? window.__PRINT.findUnit(task.unitUid) : null;
      if (!u) { setStatus('LOAD ABORTED · 目标已不存在'); rebuildBuildings(); return; }
      doLoadUnit(truck, u);
    }
""",
        "F5 finishTask",
    )

    # ---- F5: 卸货：载具类货物在车旁重新落地 ----
    s = _rep_once(
        s,
        """    const cg = truck.cargo;
    if (!cg) { setStatus('NO CARGO · 运输车没有载货'); return { ok: false, reason: 'NO CARGO' }; }
""",
        """    const cg = truck.cargo;
    if (!cg) { setStatus('NO CARGO · 运输车没有载货'); return { ok: false, reason: 'NO CARGO' }; }
    if (cg.kind === 'unit') {
      const site = findVacate(truck, truck.col, truck.row, 1, 1) || [truck.col, truck.row];
      const spawnF = (window.__PRINT && window.__PRINT.spawnUnit) || spawnUnitAt;
      const nu = spawnF(cg.key, site[0], site[1]);
      if (!nu) { rebuildBuildings(); setStatus('UNLOAD FAILED · 无法放下载具'); return { ok: false, reason: 'PLACE FAILED' }; }
      nu.hp = cg.hp; nu.maxHp = cg.maxHp; nu.team = cg.accent || 'blue';
      truck.cargo = null;
      bldSelectedUid = nu.uid;
      rebuildBuildings();
      setStatus(`UNLOADED ✓ 载具 ${cg.key} @ ${nu.col},${nu.row}`);
      try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
      return { ok: true, uid: nu.uid, col: nu.col, row: nu.row, type: cg.key, unit: true, truck: truck.uid };
    }
""",
        "F5 unload unit",
    )

    # ---- F5: 车上传画——载具货物只画标签（不叠集装箱精灵） ----
    s = _rep_once(
        s,
        """  function drawCargo(ctx, b, s, vr, isSel) {
    if (!bldAtlasReady || !b.cargo) return;
    const ct = containerOf(b.cargo.type) || b.cargo.type;
""",
        """  function drawCargo(ctx, b, s, vr, isSel) {
    if (!bldAtlasReady || !b.cargo) return;
    if (b.cargo.kind === 'unit') {
      if (isSel) {
        const lbl = `载货 · ${shortOf(b.cargo.type)}`;
        ctx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
        const tw = ctx.measureText(lbl).width + 10;
        const cx = s.cx - vr.left, by = Math.round(s.y + s.h * 0.142 - vr.top - 29);
        ctx.fillStyle = 'rgba(28,18,4,0.88)'; ctx.fillRect(Math.round(cx - tw / 2), by, Math.round(tw), 14);
        ctx.fillStyle = '#ffd977'; ctx.fillText(lbl, cx, by + 11);
      }
      return;
    }
    const ct = containerOf(b.cargo.type) || b.cargo.type;
""",
        "F5 drawCargo",
    )

    # ---- F5: API 暴露载具装车 ----
    s = _rep_once(
        s,
        "    orderLoad: (truckUid, bldUid) => { const t = bldByUid(truckUid), b = bldByUid(bldUid); if (!t || !b) return { ok: false, reason: 'NOT FOUND' }; return orderLoad(t, b); },",
        "    orderLoad: (truckUid, bldUid) => { const t = bldByUid(truckUid), b = bldByUid(bldUid); if (!t || !b) return { ok: false, reason: 'NOT FOUND' }; return orderLoad(t, b); },\n"
        "    orderLoadUnit: (truckUid, unitUid) => { const t = bldByUid(truckUid); const u = (window.__PRINT && window.__PRINT.findUnit) ? window.__PRINT.findUnit(unitUid) : null; if (!t || !u) return { ok: false, reason: 'NOT FOUND' }; return orderLoadUnit(t, u); },",
        "F5 API",
    )

    # ---- F6: 短名表摘除集装箱条目 ----
    s = _rep_once(
        s,
        "    coilcannon: '线圈巨炮', coilcannon_container: '线圈巨炮箱',",
        "    coilcannon: '线圈巨炮',",
        "F6 short map",
    )

    # ---- 版本整串 replace 3.28.0 → 3.29.0 ----
    if "3.28.0" in s:
        s = s.replace("3.28.0", "3.29.0")
    assert "3.28.0" not in s, "版本 3.28.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    before = len(text)
    text = apply_v329(text)
    target.write_text(text, encoding="utf-8")
    print(f"v3.29 patch applied: {before} -> {len(text)} chars")
