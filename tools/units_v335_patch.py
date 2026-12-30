# -*- coding: utf-8 -*-
"""v3.35.0 补丁（补丁链第 49 步，3.34.0 → 3.35.0，Batch C）。

三块闭环（只做闭环，不加花哨 UI / 面板 / 弹窗）：
  - C4 武器表现：
      · 导弹尾迹粒子流：弹道/巡航弹在既有 2D fx 覆盖层（独立 canvas，不引 THREE）
        沿飞行轨迹放短寿命粒子，按 traj 分色（弹道细白 / 巡航粗灰，沿用 v325 口径）；
        粒子随弹体推进、逐帧淡出，不参与碰撞/索敌。
      · 地形高度采样：弹道/巡航高度剖面接真实格高（MAP.lvl），贴地段按格高起伏；
        无高度数据的格按 0 兜底。
      · 起竖姿态近似：p79/导弹车在既有朝向上叠加俯仰角观测字段（弧度占位）；
        无独立姿态精灵 → 记资产缺口，不糊新 rig。
  - C3 电力/耗电最小占位：汇总己方电源出力 vs 各防御/建筑 powerDrain 占用，
    出力不足给缺口数据口 + 最简可见提示；不做扣费经济；数值占位记 TODO。
  - 最小可玩闭环：双方 construction_yard 存活跟踪 → 毁红场=胜、毁蓝场=负；
    最简定时敌方增援占位；结束态 RA2 风格横幅（复用既有状态文字，不新建弹窗/面板）；
    调试口可读 胜/负/触发方/时间。

明确留后续（写 TODO，本批不做）：资金/矿石采集经济、维修/出售回收、编队编组保存、
战斗日志/战损统计、就绪浮层卡片排版。

约定：工程 rep 锚点命中 == 1、幂等；版本整串 replace；不手改产物 HTML；
不改既有战斗/弹道/寻路/走位基础语义。
"""
import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


def _rep_all(s: str, old: str, new: str, label: str) -> str:
    if old not in s:
        return s
    return s.replace(old, new)


def apply_v335(s: str) -> str:
    # ============================ P1：弹道/巡航接真实地形格高 ============================
    s = _rep_once(
        s,
        """      const [c, r] = this.pathPoint(this.u);
      const [gx, gy, gz] = unitGround(c, r, 0);
      let y = gy + this.altitude + this.altOffset(this.u);""",
        """      const [c, r] = this.pathPoint(this.u);
      const ci = Math.max(0, Math.min(MAP_COLS - 1, Math.round(c)));
      const ri = Math.max(0, Math.min(MAP_ROWS - 1, Math.round(r)));
      const lvH = (MAP.lvl && MAP.lvl[ri * MAP_COLS + ci] != null) ? MAP.lvl[ri * MAP_COLS + ci] : 0;
      const [gx, gy, gz] = unitGround(c, r, lvH);
      let y = gy + this.altitude + this.altOffset(this.u);""",
        "P1 terrain height sampling",
    )

    # ============================ P2：俯仰角观测字段（起竖姿态近似） ============================
    s = _rep_once(
        s,
        "    u.radius = u.radius || 1.0;   /* v3.34：占位半径（格），当前 1×1 占位；半径避让口径预留，数值待调优 */",
        """    u.radius = u.radius || 1.0;   /* v3.34：占位半径（格），当前 1×1 占位；半径避让口径预留，数值待调优 */
    u.pitch = u.pitch != null ? u.pitch : 0;   /* v3.35：起竖/炮塔俯仰角近似（弧度观测字段，占位；无独立姿态精灵） */""",
        "P2 unit pitch field",
    )

    # cFireAt：导弹车开火时按射程/拱高估一个俯仰角（观测字段，不改变弹道/伤害）
    s = _rep_once(
        s,
        """  function cFireAt(self, t) {
    const st = self.stats;
    const from = [self.col, self.row], to = [t.col, t.row];""",
        """  function cFireAt(self, t) {
    const st = self.stats;
    /* v3.35：起竖姿态近似——导弹车按射程/弹道拱高估俯仰角（弧度，观测字段占位） */
    if (st.proj === 'missile') self.pitch = Math.atan2((self.arcH != null ? self.arcH : 1.4), Math.max(1, cDist(self, t))) * 0.5;
    const from = [self.col, self.row], to = [t.col, t.row];""",
        "P2 fire pitch approx",
    )

    # units() 桥接带 pitch（供自检/调试观测俯仰角）
    s = _rep_once(
        s,
        "born: u.born, lastHeading: u.lastHeading != null ? u.lastHeading : null, selected: u.uid === UNIT_SEL, inSel: SEL_SET.has(u.uid) }))",
        "born: u.born, lastHeading: u.lastHeading != null ? u.lastHeading : null, pitch: u.pitch != null ? u.pitch : 0, selected: u.uid === UNIT_SEL, inSel: SEL_SET.has(u.uid) }))",
        "P2 units bridge pitch",
    )

    # cList 快照带 pitch
    s = _rep_once(
        s,
        "state: o.state || 'intact', damageTier: o.damageTier || 0, powerDrain: o.powerDrain || 0, upstream:",
        "state: o.state || 'intact', damageTier: o.damageTier || 0, pitch: o.pitch != null ? o.pitch : 0, powerDrain: o.powerDrain || 0, upstream:",
        "P2 combat list pitch",
    )

    # ============================ P3：尾迹粒子快照（2D overlay 取用） ============================
    s = _rep_once(
        s,
        "    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }",
        """    trailSnapshot: () => BULLETS.filter(b => b.state === 'flying' && b.traj !== 'flat').map(b => { const [c, r] = b.pathPoint(b.u); return { uid: b.uid, traj: b.traj, c: Math.round(c * 100) / 100, r: Math.round(r * 100) / 100, alt: Math.round(b.pos[1] * 100) / 100, team: b.payload && b.payload.team }; }),
    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }""",
        "P3 bullet trail snapshot",
    )

    # 建筑伤害走 cApplyDamage（接入 cKill 胜负判定），供自检/调试与弹体溅射以外的触发路径
    s = _rep_once(
        s,
        "    applyDamage: (uid, raw) => { const u = cUnitByUid(uid); if (!u) return null; cApplyDamage(u, raw); return { hp: u.hp, maxHp: u.maxHp, tier: u.damageTier, state: u.state }; },",
        "    applyDamage: (uid, raw) => { const u = cUnitByUid(uid); if (!u) return null; cApplyDamage(u, raw); return { hp: u.hp, maxHp: u.maxHp, tier: u.damageTier, state: u.state }; },\n    applyBldDamage: (uid, raw) => { const b = cBldByUid(uid); if (!b) return null; cApplyDamage(b, raw); return { hp: b.hp, maxHp: b.maxHp, tier: b.damageTier, state: b.state }; },",
        "P3 building apply-damage bridge",
    )

    # ============================ P4：胜负状态 / 电力占位 / 增援占位（共享运行时） ============================
    s = _rep_once(
        s,
        "  window.__COMBAT = {",
        """  /* v3.35 最小可玩闭环状态：胜负 / 电力供需 / 定时增援占位（不做经济扣费） */
  const C335_SUPPLY = { fusion_plant: 200, confinement_ring: 120, antimatter_plant: 300 };   /* 电源出力占位（待策划调优） */
  const C335_DRAIN = { construction_yard: 20, printer_factory: 30, laser_tower: 10, prism_tower: 10, coilcannon: 20 }; /* 建筑耗电占位（relay 沿用 powerDrain=5） */
  const C335_REINFORCE_INTERVAL = 45;   /* 最简增援间隔（秒，占位；不做波次编排） */
  const C335_REINFORCE_CAP = 8;         /* 红方在途/存活单位上限占位 */
  const C335_GAME = { over: false, result: null, winner: null, trigger: null, t: null, reinforceCount: 0, _nextReinforce: null };

  function c335AliveByTeam(team) { return cAliveAll().filter(o => o.team === team); }

  function c335Power(team) {
    team = team || 'blue';
    const own = c335AliveByTeam(team);
    let supply = 0, demand = 0;
    const plants = [], drains = [];
    for (const b of own) {
      if (C335_SUPPLY[b.type]) { supply += C335_SUPPLY[b.type]; plants.push({ uid: b.uid, type: b.type, supply: C335_SUPPLY[b.type] }); }
      const drain = b.powerDrain != null ? b.powerDrain : (C335_DRAIN[b.type] || 0);
      if (drain > 0) { demand += drain; drains.push({ uid: b.uid, type: b.type, drain }); }
    }
    const gap = supply - demand;
    return { team, supply, demand, gap, shortage: gap < 0, plants, drains };
  }

  function c335AfterKill(t) {
    if (C335_GAME.over) return;
    if (t.type !== 'construction_yard') return;
    C335_GAME.over = true;
    C335_GAME.trigger = { uid: t.uid, type: t.type, team: t.team };
    C335_GAME.t = clockNow();
    if (t.team === 'blue') { C335_GAME.result = 'lose'; C335_GAME.winner = 'red'; setStatus('MISSION FAILED · 己方建造场已摧毁'); }
    else { C335_GAME.result = 'win'; C335_GAME.winner = 'blue'; setStatus('MISSION ACCOMPLISHED · 红方建造场已摧毁'); }
  }

  function c335Reinforce() {
    if (C335_GAME.over) return;
    const now = clockNow();
    if (C335_GAME._nextReinforce == null) C335_GAME._nextReinforce = now + C335_REINFORCE_INTERVAL;
    if (now < C335_GAME._nextReinforce) return;
    C335_GAME._nextReinforce = now + C335_REINFORCE_INTERVAL;
    const redCount = c335AliveByTeam('red').length;
    if (redCount >= C335_REINFORCE_CAP) return;
    const free = cFarFreeCells(); if (!free.length) return;
    let made = 0;
    for (const [key, cnt] of RED_PRESET) {
      if (C335_GAME.reinforceCount >= C335_REINFORCE_CAP) break;
      for (let k = 0; k < cnt; k++) {
        const idx = free[(C335_GAME.reinforceCount + k) % free.length];
        const u = spawnUnitAt(key, idx[0], idx[1]);
        if (!u) continue;
        enrichUnit(u); u.team = 'red'; u.alert = true;
        C335_GAME.reinforceCount++; made++;
        if (C335_GAME.reinforceCount >= C335_REINFORCE_CAP) break;
      }
    }
    try { syncUnitLayer(); markUnitCards(); } catch (e) {}
  }

  function c335PowerHint() {
    const p = c335Power('blue');
    if (p.shortage) setStatus(`POWER SHORTAGE · 缺 ${-p.gap}（出力 ${p.supply} / 耗电 ${p.demand}）`);
  }

  window.__COMBAT = {""",
        "P4 runtime state/power/reinforce",
    )

    # cKill 接入胜负判定
    s = _rep_once(
        s,
        """    } else {
      t.state = 'destroyed';
    }
  }""",
        """    } else {
      t.state = 'destroyed';
    }
    c335AfterKill(t);
  }""",
        "P4 kill resolves win/lose",
    )

    # cResetCombat：重置胜负/增援状态
    s = _rep_once(
        s,
        "    _relayChains = [];\n    try { window.__BULLETS.clear(); } catch (e) {}",
        """    _relayChains = [];
    C335_GAME.over = false; C335_GAME.result = null; C335_GAME.winner = null; C335_GAME.trigger = null; C335_GAME.t = null;
    C335_GAME.reinforceCount = 0; C335_GAME._nextReinforce = null;
    try { window.__BULLETS.clear(); } catch (e) {}""",
        "P4 reset game state",
    )

    # 结束态：禁止新下进攻指令（最小闭环；不锁移动以外的既有操控）
    s = _rep_once(
        s,
        "  function cOrderAttack(uid, targetUid) {",
        "  function cOrderAttack(uid, targetUid) {\n    if (C335_GAME.over) return false;",
        "P4 gate orders on game over",
    )

    # combatTick 末尾：定时增援 + 电力缺口提示
    s = _rep_once(
        s,
        "    cRelayTick(all);\n  }",
        "    cRelayTick(all);\n    c335Reinforce();\n    c335PowerHint();\n  }",
        "P4 reinforce + power hint tick",
    )

    # ============================ P5：尾迹粒子 2D 覆盖层（独立 canvas，不引 THREE） ============================
    s = _rep_once(
        s,
        "  window.__C3331 = { syncRelayLines, api, colors: COL };",
        """  window.__C3331 = { syncRelayLines, api, colors: COL };

/* v3.35 C4：导弹尾迹粒子流 2D 覆盖层（独立 canvas，z-index 7、pointer-events:none，不引 three.js） */
(() => {
  'use strict';
  const api = { ready: false, particles: 0, active: 0, visible: false };
  const TRAIL_LIFE = 0.35;   /* 粒子寿命（秒，占位） */
  const COL = { ballistic: '#ffffff', cruise: '#9aa0a6' };
  let cv = null, ctx = null;
  const parts = [];
  function viewportEl() { return document.getElementById('viewport') || document.querySelector('#viewport') || document.body; }
  function cellScreen(c, r) {
    const T = window.__TACTICAL;
    if (!T || typeof T.tileToScreen !== 'function') return null;
    const p = T.tileToScreen(c, r);
    const vr = viewportEl().getBoundingClientRect();
    return { x: p.x - vr.left, y: p.y - vr.top };
  }
  function snapshot() { try { return (window.__BULLETS && typeof window.__BULLETS.trailSnapshot === 'function') ? window.__BULLETS.trailSnapshot() : []; } catch (e) { return []; } }
  function syncTrail() {
    if (!cv) { cv = document.createElement('canvas'); cv.id = 'c335-trail-canvas'; cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:7;'; viewportEl().appendChild(cv); ctx = cv.getContext('2d'); api.ready = true; }
    const vw = viewportEl().clientWidth, vh = viewportEl().clientHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (cv.width !== Math.round(vw * dpr) || cv.height !== Math.round(vh * dpr)) { cv.width = Math.round(vw * dpr); cv.height = Math.round(vh * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, vw, vh);
    const now = performance.now() / 1000;
    const snaps = snapshot();
    for (const b of snaps) {
      const pt = cellScreen(b.c, b.r); if (!pt) continue;
      pt.y -= (b.alt || 0) * 4;   /* 高度抬升的近似屏幕偏移（视觉层，不参与索敌/碰撞） */
      parts.push({ x: pt.x, y: pt.y, t0: now, traj: b.traj });
    }
    for (let i = parts.length - 1; i >= 0; i--) {
      const age = now - parts[i].t0;
      if (age >= TRAIL_LIFE) { parts.splice(i, 1); continue; }
      const k = 1 - age / TRAIL_LIFE;
      const col = parts[i].traj === 'cruise' ? COL.cruise : COL.ballistic;
      ctx.globalAlpha = k * 0.8;
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.arc(parts[i].x, parts[i].y, parts[i].traj === 'cruise' ? 2.2 : 1.5, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    api.particles = parts.length; api.active = snaps.length; api.visible = parts.length > 0;
  }
  window.__C335 = Object.assign(window.__C335 || {}, { syncTrail, api, colors: COL, trailLife: TRAIL_LIFE });
})();""",
        "P5 trail overlay",
    )

    # 主循环：每帧推进尾迹覆盖层（既有渲染钩子追加，不改渲染顺序）
    s = _rep_once(
        s,
        "  try { if (window.__C3331 && typeof window.__C3331.syncRelayLines === 'function') window.__C3331.syncRelayLines(); } catch (e) {}",
        """  try { if (window.__C3331 && typeof window.__C3331.syncRelayLines === 'function') window.__C3331.syncRelayLines(); } catch (e) {}
  try { if (window.__C335 && typeof window.__C335.syncTrail === 'function') window.__C335.syncTrail(); } catch (e) {}""",
        "P5 trail per-frame hook",
    )

    # ============================ P6：__C335 调试/自检桥接（胜负/电力/增援/俯仰） ============================
    s = _rep_once(
        s,
        "    _ctrlClick: cCtrlClick,\n  };",
        """    _ctrlClick: cCtrlClick,
  };
  window.__C335 = Object.assign(window.__C335 || {}, {
    state: () => ({ over: C335_GAME.over, result: C335_GAME.result, winner: C335_GAME.winner, trigger: C335_GAME.trigger, t: C335_GAME.t, reinforceCount: C335_GAME.reinforceCount, reinforceInterval: C335_REINFORCE_INTERVAL, reinforceCap: C335_REINFORCE_CAP }),
    power: c335Power,
    pitchOf: (uid) => { const u = cUnitByUid(uid); return u ? (u.pitch != null ? u.pitch : 0) : null; },
    resetGame: () => { C335_GAME.over = false; C335_GAME.result = null; C335_GAME.winner = null; C335_GAME.trigger = null; C335_GAME.t = null; C335_GAME.reinforceCount = 0; C335_GAME._nextReinforce = null; return true; },
    grid: () => ({ cols: MAP_COLS, rows: MAP_ROWS }),
  });""",
        "P6 debug bridge",
    )

    # ---- 版本整串 replace 3.34.0 → 3.35.0 ----
    if "3.34.0" in s:
        s = s.replace("3.34.0", "3.35.0")
    assert "3.34.0" not in s, "版本 3.34.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    patched = apply_v335(text)
    target.write_text(patched, encoding="utf-8")
    print("v335 patched", target)
