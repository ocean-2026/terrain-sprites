# -*- coding: utf-8 -*-
"""v3.25 补丁：对地导弹双家族（ballistic 战术弹道 / cruise 战术巡航）+ 导弹车最小射程。

规则（COMBAT_SPEC.md §12.1–12.4）：
  - 旧 v323 `glide` boost-glide 并入弹道导弹准弹道末段机动，对外不再保留 glide 名；
    自检 / 发射逻辑只暴露 `ballistic` / `cruise` / `flat`。
  - ballistic（近距）：Boost 0–20% 短亮助推程序转弯 → Midcourse 20–75% 高抛弧线（顶点在屏幕内 + 轻微随机姿态摆动）
    → Terminal 75–100% 陡直俯冲 + 小幅机动 + 再入亮边；尾迹细 / 淡 / 偏白。
  - cruise（远距）：Launch 爬升到巡航高度 → Cruise 地形跟随低空（高度=地面+1~2 单位间隙，2~3 横向航路点蛇行，速度慢于弹道弹）
    → Terminal 先 pop-up 跃升再俯冲；尾迹粗 / 灰黑 / 贴地。
  - 两类弹命中结算仍走既有 cSettleBullet；splash / 空爆 / 护甲减免不变。
  - p79：水平距离 ≥ CRUISE_RANGE(占位 6 格) → cruise；否则 ballistic。minRange(占位 3.0 格) 内不开火，自行后退到
    minRange 之外、最大射程之内再攻击；后退走空地校验。
  - beam 保持即时命中，不加飞行段。

挂在 `apply_v324` 之后（build_units_game.py 第 38 步）。
"""
from __future__ import annotations


def apply_v325(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 弹道常量 + 构造器 + 垂直剖面（替换 v323 glide 单模型） ----
    old_ctor = """  const GLIDE_RANGE = 7;        /* 水平距离（格）≥ 此值 → 钱学森滑翔弹道；以下用近程抛物线 */
  const GLIDE_PHASE = { boost: 0.25, glideEnd: 0.80, peak: 2.6, dip: 0.35 };

  class Bullet {
    constructor(opts) {
      this.uid = ++BULLET_UID.n;
      this.kind = opts.kind || 'bullet';                 /* shell | missile | bullet */
      this.faction = opts.faction || 'blue';
      this.from = opts.from || [0, 0];
      this.to = opts.to || [0, 0];
      this.t0 = opts.t0;
      const dC = this.to[0] - this.from[0], dR = this.to[1] - this.from[1];
      this.range = Math.hypot(dC, dR);                   /* 水平射程（格） */
      /* traj: ballistic 近程抛物线 | glide 钱学森滑翔 | flat 直射平飞 */
      this.traj = opts.traj || (this.kind === 'missile'
        ? (this.range >= GLIDE_RANGE ? 'glide' : 'ballistic') : 'flat');
      this.dur = Math.max(0.01, opts.dur || (this.kind === 'missile'
        ? (this.traj === 'glide' ? 2.6 : 1.6) : 0.8));
      this.maxHp = Math.max(1, opts.hp || 1);
      this.hp = this.maxHp;
      this.payload = opts.payload || { damage: 10, splash: 0, burst: this.kind === 'missile' ? 'air' : 'ground' };
      this.state = 'flying';                            /* flying | intercepted | detonated | detonated-air */
      this.u = 0;
      this.pos = [0, 0, 0];
      this.altitude = opts.altitude != null ? opts.altitude : (this.kind === 'missile' ? 0.9 : 0.25);
      this.arcH = opts.arcH != null ? opts.arcH : (this.kind === 'missile' ? 1.4 : 0);
      this.burstT = null;
    }
    /* 垂直面高度偏移（相对地面）：按弹道模型返回高度增量 */
    altOffset(u) {
      if (this.traj === 'ballistic') return this.arcH * 4 * u * (1 - u);   /* 近程抛物线：中点最高 */
      if (this.traj !== 'glide') return 0;                                  /* flat 直射 */
      const A = GLIDE_PHASE.boost, B = GLIDE_PHASE.glideEnd, H = GLIDE_PHASE.peak;
      if (u < A) return H * Math.pow(u / A, 1.4);                          /* ① 助推爬升（陡） */
      if (u < B) { const g = (u - A) / (B - A); return H * (1 - GLIDE_PHASE.dip * g); }  /* ② 高空滑翔（缓降） */
      const d = (u - B) / (1 - B); return H * (1 - GLIDE_PHASE.dip) * (1 - d);            /* ③ 末端俯冲 */
    }"""
    new_ctor = """  const CRUISE_RANGE = 6;        /* 水平距离（格）≥ 此值 → cruise 巡航导弹；以下 ballistic 弹道导弹（占位阈值，后续可调） */
  const BALL_PHASE = { boost: 0.20, mid: 0.75, peak: 2.3, wobble: 0.12 };
  const CRUISE_PHASE = { launch: 0.15, cruiseEnd: 0.75, clearance: 0.60, popUp: 0.85, popH: 0.90 };

  class Bullet {
    constructor(opts) {
      this.uid = ++BULLET_UID.n;
      this.kind = opts.kind || 'bullet';                 /* shell | missile | bullet */
      this.faction = opts.faction || 'blue';
      this.from = opts.from || [0, 0];
      this.to = opts.to || [0, 0];
      this.t0 = opts.t0;
      const dC = this.to[0] - this.from[0], dR = this.to[1] - this.from[1];
      this.range = Math.hypot(dC, dR);                   /* 水平射程（格） */
      /* traj: ballistic 战术弹道导弹 | cruise 战术巡航导弹 | flat 直射平飞 */
      this.traj = opts.traj || (this.kind === 'missile'
        ? (this.range >= CRUISE_RANGE ? 'cruise' : 'ballistic') : 'flat');
      this.dur = Math.max(0.01, opts.dur || (this.kind === 'missile'
        ? (this.traj === 'cruise' ? 2.8 : 1.6) : 0.8));
      this.maxHp = Math.max(1, opts.hp || 1);
      this.hp = this.maxHp;
      this.payload = opts.payload || { damage: 10, splash: 0, burst: this.kind === 'missile' ? 'air' : 'ground' };
      this.state = 'flying';                            /* flying | intercepted | detonated | detonated-air */
      this.u = 0;
      this.pos = [0, 0, 0];
      this.altitude = opts.altitude != null ? opts.altitude : (this.kind === 'missile' ? 0.9 : 0.25);
      this.arcH = opts.arcH != null ? opts.arcH : (this.kind === 'missile' ? 1.4 : 0);
      this.burstT = null;
      this.wobPhase = Math.random() * Math.PI * 2;
      this.waypoints = [];
      if (this.traj === 'cruise') {
        /* 巡航弹：2~3 个横向航路点，按从→目标方向垂直偏移，蛇行贴地 */
        const fc = this.from[0], fr = this.from[1], tc = this.to[0], tr = this.to[1];
        const len = this.range || 1;
        const nx = -dR / len, nr = dC / len;
        const nW = 2 + (Math.random() < 0.5 ? 1 : 0);
        for (let i = 1; i <= nW; i++) {
          const f = i / (nW + 1);
          const lat = (i % 2 ? 1 : -1) * (0.7 + Math.random() * 0.9);
          this.waypoints.push([fc + dC * f + nx * lat, fr + dR * f + nr * lat]);
        }
      }
    }
    /* 水平路径：巡航弹走航路点折线；弹道 / 直射沿起点→目标直线 */
    pathPoint(u) {
      if (!this.waypoints || !this.waypoints.length) {
        const [fc, fr] = this.from, [tc, tr] = this.to;
        return [fc + (tc - fc) * u, fr + (tr - fr) * u];
      }
      const pts = [this.from, ...this.waypoints, this.to];
      const seg = u * (pts.length - 1);
      const i = Math.min(pts.length - 2, Math.floor(seg));
      const f = seg - i;
      return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f];
    }
    /* 垂直面高度偏移（相对地面）：按弹道模型返回高度增量 */
    altOffset(u) {
      if (this.traj === 'flat') return 0;
      if (this.traj === 'cruise') return this._cruiseAlt(u);
      /* ballistic 三段状态机 */
      const A = BALL_PHASE.boost, B = BALL_PHASE.mid, H = BALL_PHASE.peak;
      if (u < A) return H * Math.pow(u / A, 1.3);                                   /* ① Boost 助推陡爬、程序转弯 */
      if (u < B) {
        const g = (u - A) / (B - A);
        const wob = Math.sin(u * 22 + this.wobPhase) * BALL_PHASE.wobble;          /* ② Midcourse 轻微随机姿态摆动 */
        return H * (1 - 0.10 * g) + wob;
      }
      const d = (u - B) / (1 - B);                                                   /* ③ Terminal 陡直俯冲 */
      return H * 0.90 * (1 - d) * (1 - d);
    }
    _cruiseAlt(u) {
      const L = CRUISE_PHASE.launch, C = CRUISE_PHASE.cruiseEnd, clr = CRUISE_PHASE.clearance;
      const pop = CRUISE_PHASE.popUp, popH = CRUISE_PHASE.popH;
      if (u < L) return clr * Math.pow(u / L, 1.2);                                 /* ① Launch 爬到巡航高度 */
      if (u < C) return clr;                                                         /* ② Cruise 地形跟随低空 */
      if (u < pop) { const g = (u - C) / (pop - C); return clr + (popH - clr) * g; }/* ③a Terminal pop-up 跃升 */
      const d = (u - pop) / (1 - pop); return popH * (1 - d);                         /* ③b 俯冲归零 */
    }"""
    rep(old_ctor, new_ctor, "v325-constructor")

    # ---- 2) update()：水平路径走 pathPoint，高度 = 地面 + 基础高度 + 剖面 ----
    rep("""      const [fc, fr] = this.from, [tc, tr] = this.to;
      const c = fc + (tc - fc) * this.u;
      const r = fr + (tr - fr) * this.u;
      const [gx, gy, gz] = unitGround(c, r, 0);
      let y = gy + this.altitude + this.altOffset(this.u);""",
        """      const [c, r] = this.pathPoint(this.u);
      const [gx, gy, gz] = unitGround(c, r, 0);
      let y = gy + this.altitude + this.altOffset(this.u);""",
        "v325-update")

    # ---- 3) 调试 API：sample 采样水平格 + 高度；列表透出航路点数量 ----
    rep("""    profile(uid, u) { const b = BULLETS.find(q => q.uid === uid); return b ? b.altOffset(u) : null; },""",
        """    profile(uid, u) { const b = BULLETS.find(q => q.uid === uid); return b ? b.altOffset(u) : null; },
    sample(uid, u) { const b = BULLETS.find(q => q.uid === uid); if (!b) return null; const [c, r] = b.pathPoint(u); return { u, c, r, y: Math.round(b.altOffset(u) * 100) / 100, wp: b.waypoints ? b.waypoints.length : 0 }; },""",
        "v325-api-sample")

    rep("""    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos, damage: b.payload && b.payload.damage, splash: b.payload && b.payload.splash, team: b.payload && b.payload.team })),""",
        """    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos, wp: b.waypoints ? b.waypoints.length : 0, damage: b.payload && b.payload.damage, splash: b.payload && b.payload.splash, team: b.payload && b.payload.team })),""",
        "v325-list-wp")

    # ---- 4) 尾迹视觉：弹道细白 / 巡航粗灰 ----
    rep("""      sp.material.map = b.kind === 'missile' ? missileTex : shellTex;
      sp.material.color.set(0xffffff);
      const s = b.kind === 'missile' ? 0.34 : 0.26;
      sp.scale.set(s, s, 1);""",
        """      sp.material.map = b.kind === 'missile' ? missileTex : shellTex;
      if (b.traj === 'cruise') { sp.material.color.set(0x9aa0a6); sp.scale.set(0.30, 0.30, 1); }
      else if (b.traj === 'ballistic') { sp.material.color.set(0xffffff); sp.scale.set(0.32, 0.32, 1); }
      else { sp.material.color.set(0xffffff); const s = b.kind === 'missile' ? 0.34 : 0.26; sp.scale.set(s, s, 1); }""",
        "v325-sprite")

    # ---- 5) p79 战斗数值：最小射程 minRange（占位 3.0） ----
    rep("""    p79:     { range: 10.0, damage: 50, rof: 3.5, armor: 0.15, proj: 'missile', splash: 1.5 },""",
        """    p79:     { range: 10.0, minRange: 3.0, damage: 50, rof: 3.5, armor: 0.15, proj: 'missile', splash: 1.5 },""",
        "v325-p79-stats")

    # ---- 6) 走位：最小射程内后退拉开；开火闸门加 minRange ----
    rep("""  function cPursue(self, t) {
    if (!self.alert) return;                               /* 非警戒不追击 */""",
        """  function cRetreat(self, t) {
    /* 最小射程内：朝远离目标方向走空地，把距离拉开 */
    const dirC = Math.sign(self.col - t.col), dirR = Math.sign(self.row - t.row);
    const cands = [];
    if (dirC) cands.push([self.col + dirC, self.row]);
    if (dirR) cands.push([self.col, self.row + dirR]);
    if (dirC && dirR) cands.push([self.col + dirC, self.row + dirR]);
    cands.sort((a, b) => Math.hypot(b[0] - t.col, b[1] - t.row) - Math.hypot(a[0] - t.col, a[1] - t.row));
    for (const [c, r] of cands) {
      if (!cellLandOK(c, r)) continue;
      if (unitAt(c, r)) continue;
      if (bldGetBuildingAtCell(c, r)) continue;
      self.col = c; self.row = r;
      try { syncUnitLayer(); } catch (e) {}
      return;
    }
  }

  function cPursue(self, t) {
    if (!self.alert) return;                               /* 非警戒不追击 */""",
        "v325-retreat-fn")

    rep("""      const t = self.target;
      if (!t) continue;
      cPursue(self, t);
      if (cDist(self, t) <= self.stats.range && self.cd <= 0) { cFireAt(self, t); self.cd = self.stats.rof || 1; }""",
        """      const t = self.target;
      if (!t) continue;
      const d = cDist(self, t);
      const minR = self.stats.minRange || 0;
      if (d < minR) { cRetreat(self, t); continue; }      /* 最小射程内：后退拉开，不开火 */
      cPursue(self, t);
      if (d <= self.stats.range && self.cd <= 0) { cFireAt(self, t); self.cd = self.stats.rof || 1; }""",
        "v325-tick-gate")

    # ---- 7) 版本号 3.24.0 → 3.25.0 ----
    n0 = s.count("3.24.0")
    assert n0 >= 8, ("v325-version-count", n0)
    s = s.replace("3.24.0", "3.25.0")
    assert "3.24.0" not in s
    assert "CRUISE_RANGE" in s and "pathPoint" in s and "cRetreat" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v325(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v325 patched", p)
