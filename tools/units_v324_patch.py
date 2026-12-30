# -*- coding: utf-8 -*-
"""v3.24 补丁：战斗闭环（索敌 / 开火 / 命中击毁 / 警戒追击 / Ctrl 强击 / 红方预置 AI / 棱镜中继 v1）。

规则（COMBAT_SPEC.md §2–§9，占位平衡值 §3）：
  - 单位补 team/alert/stats/cd/target/forceTarget/alive；建筑补 team/stats/cd/target/alive。
  - 警戒 alert：guard = range + 2.5，范围内敌人自动逼近到射程内攻击；非警戒 hold 只在射程内还击，不追击。
  - 索敌：异队、alive、射程内，取最近（平局取血少）；锁定目标死亡/离场即清空重索。
  - 开火：shell/missile 走 __BULLETS；beam 即时命中；missile 由 v3.23 按距离自动选 ballistic/glide。
  - 命中：按落点 splash 遍历 UNITS+BUILDINGS，异队受击（强制攻击目标除外），护甲减免，下限 1；
    单位 hp≤0 移出 UNITS，建筑 hp≤0 标记 destroyed。
  - Ctrl(+meta) 点任意单位/建筑（含友军）→ 给选中单位下强制攻击指令 forceTarget，忽略队伍。
  - 红方测试 AI：开局在远离蓝方基地一侧预置 t100×2 / p130×1 / 490m×1 / lancex×1 / p79×1，alert=true。
  - 棱镜塔 relay：自身不开火，把 allied 激光塔的伤害 ×1.5 中继给射程内最近敌人（v1 简化，不做光线几何）。

挂在 `apply_v323` 之后（build_units_game.py 第 37 步）。运行时 JS 注入 v3.10 单位 IIFE 作用域，
直接复用闭包内 UNITS / BUILDINGS / spawnUnitAt / unitAt / cellLandOK / clockNow / SEL_SET 等。
"""
from __future__ import annotations


COMBAT_JS = r"""
  /* ================= v3.24 · 战斗系统 ================= */
  const COMBAT_STATS = {
    /* 载具：range 射程 / damage 伤害 / rof 射速(s) / armor 护甲减免 / proj 投射物 / splash 溅射格 */
    t100:    { range: 4.5, damage: 25, rof: 1.2, armor: 0.30, proj: 'shell',   splash: 0 },
    p130:    { range: 4.0, damage: 35, rof: 1.4, armor: 0.35, proj: 'shell',   splash: 0 },
    c67:     { range: 4.5, damage: 30, rof: 1.1, armor: 0.45, proj: 'shell',   splash: 0 },
    '490m':  { range: 5.0, damage: 45, rof: 1.8, armor: 0.60, proj: 'shell',   splash: 0 },
    lancex:  { range: 8.0, damage: 60, rof: 2.2, armor: 0.15, proj: 'shell',   splash: 0 },
    t09:     { range: 7.0, damage: 55, rof: 2.6, armor: 0.20, proj: 'shell',   splash: 0 },
    a7:      { range: 7.5, damage: 40, rof: 2.0, armor: 0.15, proj: 'beam',    splash: 0 },
    coilgun: { range: 9.0, damage: 80, rof: 3.0, armor: 0.20, proj: 'shell',   splash: 0 },
    p79:     { range: 10.0, damage: 50, rof: 3.5, armor: 0.15, proj: 'missile', splash: 1.5 },
    /* 防御建筑 */
    coilcannon:  { range: 6.0, damage: 40, rof: 1.5, armor: 0.30, proj: 'shell', splash: 0 },
    laser_tower: { range: 5.0, damage: 20, rof: 0.8, armor: 0.20, proj: 'beam',  splash: 0 },
    prism_tower: { range: 5.0, damage: 0,  rof: 1.0, armor: 0.20, proj: 'relay', splash: 0 },
  };
  const COMBAT_GENERIC = { range: 4.0, damage: 15, rof: 1.5, armor: 0.20, proj: 'shell', splash: 0 };
  const GUARD_BONUS = 2.5;

  function _combatStats(keyOrType) { return COMBAT_STATS[keyOrType] || COMBAT_GENERIC; }

  function enrichUnit(u) {
    if (u._combatInit) return;
    u._combatInit = true;
    u.team = u.team || 'blue';
    u.alert = u.alert != null ? u.alert : true;
    u.stats = _combatStats(u.key);
    u.cd = u.cd || 0;
    u.target = u.target || null;
    u.forceTarget = u.forceTarget || null;
    u.alive = true;
  }
  function enrichBld(b) {
    if (b._combatInit) return;
    b._combatInit = true;
    b.team = b.accent || 'blue';
    b.alert = false;
    b.stats = _combatStats(b.type);
    b.cd = b.cd || 0;
    b.target = b.target || null;
    b.alive = true;
    if (b.hp == null) { const mx = BLD_HP_MAX[b.type] || 1000; b.maxHp = mx; b.hp = mx; }
  }

  function cUnitByUid(uid) { return UNITS.find(q => q.uid === uid) || null; }
  function cBldByUid(uid) { return BUILDINGS.find(q => q.uid === uid) || null; }
  function cTargetByUid(uid) { return cUnitByUid(uid) || cBldByUid(uid); }
  function cDist(a, b) { return Math.hypot(a.col - b.col, a.row - b.row); }
  function cAliveAll() {
    const out = [];
    for (const u of UNITS) { enrichUnit(u); if (u.alive) out.push(u); }
    for (const b of BUILDINGS) { enrichBld(b); if (b.alive) out.push(b); }
    return out;
  }
  function cEnemyOf(self, t) {
    if (!t || !t.alive) return false;
    if (self.forceTarget === t.uid) return true;   /* 强制攻击目标：忽略队伍归属 */
    return t.team !== self.team;
  }

  function cScanHostiles(self, limit) {
    let best = null, bestD = Infinity, bestHp = Infinity;
    for (const t of cAliveAll()) {
      if (t === self || !cEnemyOf(self, t)) continue;
      const d = cDist(self, t);
      if (d > limit) continue;
      const hp = t.hp == null ? t.maxHp : t.hp;
      if (d < bestD - 1e-9 || (Math.abs(d - bestD) < 1e-9 && hp < bestHp)) { best = t; bestD = d; bestHp = hp; }
    }
    return best;
  }
  function cFindTarget(self) {
    if (self.forceTarget != null) {
      const ft = cTargetByUid(self.forceTarget);
      if (ft && ft.alive && cDist(self, ft) <= self.stats.range + GUARD_BONUS) return ft;
      self.forceTarget = null;
    }
    /* 警戒单位在 guard 范围内索敌（再逼近到射程内开火）；非警戒只在射程内索敌 */
    const acquire = self.alert ? self.stats.range + GUARD_BONUS : self.stats.range;
    return cScanHostiles(self, acquire);
  }

  function cApplyDamage(t, raw) {
    if (!t || !t.alive) return 0;
    const armor = Math.max(0, Math.min(0.9, (t.stats && t.stats.armor) || 0));
    const dmg = Math.max(1, Math.round(raw * (1 - armor)));
    const cur = t.hp == null ? t.maxHp : t.hp;
    t.hp = cur - dmg;
    if (t.hp <= 0) { t.hp = 0; cKill(t); }
    return dmg;
  }
  function cKill(t) {
    t.alive = false;
    const k = UNITS.indexOf(t);
    if (k >= 0) {
      UNITS.splice(k, 1);
      SEL_SET.delete(t.uid);
      if (UNIT_SEL === t.uid) UNIT_SEL = SEL_SET.size ? [...SEL_SET][SEL_SET.size - 1] : null;
      try { syncUnitLayer(); markUnitCards(); } catch (e) {}
    } else {
      t.state = 'destroyed';
    }
  }

  function cFireAt(self, t) {
    const st = self.stats;
    const from = [self.col, self.row], to = [t.col, t.row];
    const payload = { damage: st.damage, splash: st.splash || 0, team: self.team, forceUid: t.uid, hitKind: st.proj };
    if (st.proj === 'relay') return;                       /* 棱镜不开火 */
    if (st.proj === 'beam') {
      /* beam 即时命中（v1 直连，不走飞行弹）；附一枚短命直射弹做视觉 */
      cApplyDamage(t, st.damage);
      try { window.__BULLETS.spawn('bullet', from, to, { faction: self.team, dur: 0.25,
        payload: { damage: 0, splash: 0, team: self.team, forceUid: t.uid, hitKind: 'beam' } }); } catch (e) {}
      return;
    }
    const kind = st.proj === 'missile' ? 'missile' : 'shell';
    try { window.__BULLETS.spawn(kind, from, to, { faction: self.team, payload }); } catch (e) {}
  }

  function cPursue(self, t) {
    if (!self.alert) return;                               /* 非警戒不追击 */
    const st = self.stats, guard = st.range + GUARD_BONUS;
    const d = cDist(self, t);
    if (d <= st.range || d > guard) return;
    const dirC = Math.sign(t.col - self.col), dirR = Math.sign(t.row - self.row);
    const cands = [];
    if (dirC) cands.push([self.col + dirC, self.row]);
    if (dirR) cands.push([self.col, self.row + dirR]);
    if (dirC && dirR) cands.push([self.col + dirC, self.row + dirR]);
    for (const [c, r] of cands) {
      if (!cellLandOK(c, r)) continue;
      if (unitAt(c, r)) continue;
      if (bldGetBuildingAtCell(c, r)) continue;
      self.col = c; self.row = r;
      try { syncUnitLayer(); } catch (e) {}
      return;
    }
  }

  function cSettleBullet(b) {
    const pl = b.payload || {};
    const tc = b.to ? b.to[0] : 0, tr = b.to ? b.to[1] : 0;
    const splash = pl.splash || 0;
    for (const t of cAliveAll()) {
      const friendly = t.team === pl.team;
      const forced = pl.forceUid != null && t.uid === pl.forceUid;
      if (friendly && !forced) continue;
      if (Math.hypot(tc - t.col, tr - t.row) > splash + 0.4) continue;
      cApplyDamage(t, pl.damage || 0);
    }
  }

  function cRelayTick(all) {
    const prisms = all.filter(b => b.stats.proj === 'relay');
    for (const p of prisms) {
      p.upstream = null; p.relayTarget = null;
      const laser = all.find(x => x !== p && x.team === p.team && x.stats.proj === 'beam' && x.target && cDist(p, x) <= p.stats.range);
      if (!laser) continue;
      p.upstream = laser.uid;
      const t = cScanHostiles(p, p.stats.range);
      if (!t) continue;
      p.relayTarget = t.uid;
      const up = laser.stats.damage || 0;
      if (up > 0 && (p.cd || 0) <= 0) { cApplyDamage(t, up * 1.5); p.cd = p.stats.rof || 1.0; }
    }
  }

  let _cLastT = null;
  function combatTick() {
    const now = clockNow();
    const dt = _cLastT == null ? 0.05 : Math.min(0.25, now - _cLastT);
    _cLastT = now;
    for (const b of BULLETS) {
      if (b.state !== 'flying' && !b._settled) { b._settled = true; try { cSettleBullet(b); } catch (e) { console.error(e); } }
    }
    const all = cAliveAll();
    for (const self of all) {
      self.cd = (self.cd || 0) - dt;
      if (self.target != null) {
        const tt = cTargetByUid(self.target);
        if (!tt || !tt.alive || !cEnemyOf(self, tt) || cDist(self, tt) > self.stats.range + GUARD_BONUS) self.target = null;
      }
      if (self.target == null) self.target = cFindTarget(self);
      const t = self.target;
      if (!t) continue;
      cPursue(self, t);
      if (cDist(self, t) <= self.stats.range && self.cd <= 0) { cFireAt(self, t); self.cd = self.stats.rof || 1; }
    }
    cRelayTick(all);
  }

  /* ---- 红方预置 AI ---- */
  const RED_PRESET = [['t100', 2], ['p130', 1], ['490m', 1], ['lancex', 1], ['p79', 1]];
  function cFarFreeCells() {
    let bc = 0, br = 0, n = 0;
    for (const b of BUILDINGS) { bc += b.col; br += b.row; n++; }
    if (!n) { bc = MAP_COLS / 2; br = MAP_ROWS / 2; } else { bc /= n; br /= n; }
    const free = [];
    for (let r = 2; r < MAP_ROWS - 2; r++) for (let c = 2; c < MAP_COLS - 2; c++) {
      if (!cellLandOK(c, r)) continue;
      if (unitAt(c, r)) continue;
      if (bldGetBuildingAtCell(c, r)) continue;
      free.push([c, r]);
    }
    free.sort((a, b) => ((b[0] - bc) ** 2 + (b[1] - br) ** 2) - ((a[0] - bc) ** 2 + (a[1] - br) ** 2));
    return free;
  }
  function spawnRed() {
    const free = cFarFreeCells(); let i = 0; const out = [];
    for (const [key, cnt] of RED_PRESET) {
      for (let k = 0; k < cnt; k++) {
        if (i >= free.length) break;
        const [c, r] = free[i++];
        const u = spawnUnitAt(key, c, r);
        if (!u) continue;
        enrichUnit(u); u.team = 'red'; u.alert = true;
        out.push(u.uid);
      }
    }
    try { syncUnitLayer(); markUnitCards(); } catch (e) {}
    return out;
  }
  function cResetCombat() {
    for (const u of UNITS) { u.alive = true; u.target = null; u.forceTarget = null; u.cd = 0; }
    for (const b of BUILDINGS) { b.alive = true; b.target = null; b.cd = 0; b.state = 'intact'; }
    try { window.__BULLETS.clear(); } catch (e) {}
  }

  /* ---- 调试 / 自检 API ---- */
  function cList() {
    const pack = (o, kind) => ({
      uid: o.uid, kind, key: o.key || o.type, team: o.team, alert: !!o.alert,
      col: o.col, row: o.row, hp: o.hp, maxHp: o.maxHp, alive: !!o.alive,
      target: o.target, forceTarget: o.forceTarget, stats: o.stats, cd: Math.round((o.cd || 0) * 100) / 100,
    });
    return {
      units: UNITS.map(u => { enrichUnit(u); return pack(u, 'unit'); }),
      buildings: BUILDINGS.map(b => { enrichBld(b); return pack(b, 'building'); }),
    };
  }
  function cOrderAttack(uid, targetUid) {
    const u = cUnitByUid(uid); if (!u) return false;
    const t = cTargetByUid(targetUid); if (!t) return false;
    enrichUnit(u);
    u.forceTarget = t.uid; u.target = t.uid;
    return true;
  }
  function cSpawn(key, col, row, team, alert) {
    const u = spawnUnitAt(key, col, row); if (!u) return null;
    enrichUnit(u);
    u.team = team || 'blue';
    u.alert = alert != null ? alert : true;
    try { syncUnitLayer(); markUnitCards(); } catch (e) {}
    return { uid: u.uid, col: u.col, row: u.row, team: u.team };
  }

  /* 屏幕坐标 → 目标：先按既有拾取（雾 + 像素 alpha）；回退到地面格反查（命令下发路径，
     不经过迷雾/像素判定，避免友军靶子落在已探索但不可见的雾里、或镜头未居中时漏拾取）。 */
  function cResolveTarget(x, y) {
    let t = null;
    try { t = pickUnitAt(x, y); } catch (e) { t = null; }
    if (t) return t;
    try { t = (typeof pickBuildingAt === 'function') ? pickBuildingAt(x, y) : null; } catch (e) { t = null; }
    if (t) return t;
    try {
      const g = clientToGround(x, y);
      if (g) {
        const c = Math.round(g.x + HALF_W), r = Math.round(g.z + HALF_D);
        const u = unitAt(c, r); if (u) return u;
        const b = bldGetBuildingAtCell(c, r); if (b) return b;
      }
    } catch (e) {}
    return null;
  }

  /* Ctrl(+meta) 点选：选中的己方单位 → 强制攻击目标（含友军 / 中立）。返回 true 表示已消费本次点击。 */
  function cCtrlClick(e) {
    if (!(e.ctrlKey || e.metaKey)) return false;
    if (!SEL_SET.size) return false;
    const tgt = cResolveTarget(e.clientX, e.clientY);
    if (!tgt) return false;
    for (const uid of [...SEL_SET]) { const u = cUnitByUid(uid); if (u) cOrderAttack(uid, tgt.uid); }
    setStatus(`FORCE ATTACK · ${SEL_SET.size} 单位 → ${tgt.nameZh || tgt.key || tgt.uid}`);
    return true;
  }

  function cFocusCell(c, r) {
    try { panTarget.set(c - HALF_W, 0, r - HALF_D); updateCamera(); } catch (e) {}
  }

  function cFreeCell(nearCol, nearRow) {
    const nc = nearCol == null ? MAP_COLS / 2 : nearCol, nr = nearRow == null ? MAP_ROWS / 2 : nearRow;
    const free = [];
    for (let r = 2; r < MAP_ROWS - 2; r++) for (let c = 2; c < MAP_COLS - 2; c++) {
      if (!cellLandOK(c, r)) continue;
      if (unitAt(c, r)) continue;
      if (bldGetBuildingAtCell(c, r)) continue;
      free.push([c, r]);
    }
    free.sort((a, b) => ((a[0] - nc) ** 2 + (a[1] - nr) ** 2) - ((b[0] - nc) ** 2 + (b[1] - nr) ** 2));
    return free[0] || null;
  }
  function cCellInfo(c, r) {
    return { land: cellLandOK(c, r), unit: !unitAt(c, r), bld: !bldGetBuildingAtCell(c, r) };
  }

  window.__COMBAT = {
    stats: COMBAT_STATS,
    list: cList,
    orderAttack: cOrderAttack,
    spawn: cSpawn,
    spawnRed,
    reset: cResetCombat,
    freeCell: cFreeCell,
    cellInfo: cCellInfo,
    focusCell: cFocusCell,
    _ctrlClick: cCtrlClick,
  };

  /* 基地重置 / 新局后重新预置红方；模块加载完成后先铺一轮 */
  (function _hookCombatReset() {
    try {
      const wrap = () => {
        const T = window.__TACTICAL;
        if (T && typeof T.restoreBase === 'function' && !T.__combatWrapped) {
          const _rb = T.restoreBase;
          T.restoreBase = function () { const r = _rb.apply(this, arguments); try { cResetCombat(); spawnRed(); } catch (e) {} return r; };
          T.__combatWrapped = true;
        }
        const M = window.__MAPGEN;
        if (M && typeof M.startGame === 'function' && !M.__combatWrapped) {
          const _sg = M.startGame;
          M.startGame = function () { const r = _sg.apply(this, arguments); try { cResetCombat(); spawnRed(); } catch (e) {} return r; };
          M.__combatWrapped = true;
        }
      };
      wrap();
      setTimeout(wrap, 300);
      cResetCombat();
      spawnRed();
    } catch (e) { console.error('[v324]', e); }
  })();
"""


def apply_v324(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 新出厂单位立即挂上战斗字段 ----
    rep(
        "    const obj = { uid: ++UID_SEQ, key, col, row, level: lvl, hp: u.hp, maxHp: u.hp, born: clockNow() };\n    UNITS.push(obj);",
        "    const obj = { uid: ++UID_SEQ, key, col, row, level: lvl, hp: u.hp, maxHp: u.hp, born: clockNow() };\n    UNITS.push(obj);\n    enrichUnit(obj);",
        "v324-spawn-enrich")

    # ---- 2) 注入战斗模块（挂在 Bullet 子系统之后、主循环挂接之前，同一 IIFE 作用域） ----
    rep(
        "    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }\n  };\n",
        "    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }\n  };\n" + COMBAT_JS + "\n",
        "v324-module")

    # ---- 2b) bullet 列表透出 payload（damage / splash / team），供自检断言 ----
    rep(
        "    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos })),",
        "    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos, damage: b.payload && b.payload.damage, splash: b.payload && b.payload.splash, team: b.payload && b.payload.team })),",
        "v324-bullet-list")

    # ---- 3) 主循环挂接：bulletTick 之后跑 combatTick ----
    rep(
        "      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */\n      bulletTick();                     /* v3.22：bullet 飞行 / 拦截 / 引爆推进 */",
        "      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */\n      bulletTick();                     /* v3.22：bullet 飞行 / 拦截 / 引爆推进 */\n      combatTick();                     /* v3.24：索敌 / 开火 / 命中结算 / 追击 / 中继 */",
        "v324-tick-hook")

    # ---- 4) 点击分派：handleClickSel 顶部先吃 Ctrl 强制攻击 ----
    rep(
        "  function handleClickSel(e) {\n    if (window.__V320 && window.__V320._swallow()) { window.__V320._swallow(false); return; }",
        "  function handleClickSel(e) {\n    if (window.__COMBAT && window.__COMBAT._ctrlClick(e)) { _dirty = true; return; }\n    if (window.__V320 && window.__V320._swallow()) { window.__V320._swallow(false); return; }",
        "v324-ctrl-hook")

    # ---- 5) 版本号 3.23.0 → 3.24.0 ----
    n0 = s.count("3.23.0")
    assert n0 >= 8, ("v324-version-count", n0)
    s = s.replace("3.23.0", "3.24.0")
    assert "3.23.0" not in s
    assert "window.__COMBAT" in s and "combatTick" in s and "COMBAT_STATS" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v324(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v324 patched", p)
