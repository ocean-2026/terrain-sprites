# -*- coding: utf-8 -*-
"""v3.23 补丁：远程导弹按距离切换钱学森滑翔弹道（boost-glide）。

规则（用户既定）：
  - 导弹车射程很远；弹道较短 → 普通抛物线弹道；弹道较长（水平距离 ≥ GLIDE_RANGE 格）→ 切换
    钱学森滑翔弹道：助推爬升 → 高空平滑翔 → 末端俯冲。
  - 滑翔弹道只改垂直面高度剖面；水平航线仍是从起点直线到目标格。
  - 近程 / 直射弹保持原逻辑不变；弹道选择可被 opts.traj 强制覆盖。

挂在 `apply_v322` 之后（build_units_game.py 第 36 步）。
"""
from __future__ import annotations


def apply_v323(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 弹道参数常量 + 构造器：按距离选轨 ----
    rep("""  class Bullet {
    constructor(opts) {
      this.uid = ++BULLET_UID.n;
      this.kind = opts.kind || 'bullet';                 /* shell | missile | bullet */
      this.faction = opts.faction || 'blue';
      this.from = opts.from || [0, 0];
      this.to = opts.to || [0, 0];
      this.t0 = opts.t0;
      this.dur = Math.max(0.01, opts.dur || (this.kind === 'missile' ? 1.6 : 0.8));
      this.maxHp = Math.max(1, opts.hp || 1);
      this.hp = this.maxHp;
      this.payload = opts.payload || { damage: 10, splash: 0, burst: this.kind === 'missile' ? 'air' : 'ground' };
      this.state = 'flying';                            /* flying | intercepted | detonated | detonated-air */
      this.u = 0;
      this.pos = [0, 0, 0];
      this.altitude = opts.altitude != null ? opts.altitude : (this.kind === 'missile' ? 0.9 : 0.25);
      this.arcH = opts.arcH != null ? opts.arcH : (this.kind === 'missile' ? 1.4 : 0);
      this.burstT = null;
    }""",
        """  const GLIDE_RANGE = 7;        /* 水平距离（格）≥ 此值 → 钱学森滑翔弹道；以下用近程抛物线 */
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
    }""",
        "v323-constructor")

    # ---- 2) update()：高度 = 基础高度 + 弹道剖面 ----
    rep("""      let y = gy + this.altitude;
      if (this.kind === 'missile') y += this.arcH * 4 * this.u * (1 - this.u);   /* 抛物线：中点最高 */""",
        """      let y = gy + this.altitude + this.altOffset(this.u);""",
        "v323-update-alt")

    # ---- 3) 调试 API：透传 traj，结果 / 列表带 traj 与射程 ----
    rep("""    spawn(kind, from, to, opts = {}) {
      const b = new Bullet({ kind, from, to, t0: clockNow(), hp: opts.hp, faction: opts.faction,
                             dur: opts.dur, altitude: opts.altitude, arcH: opts.arcH, payload: opts.payload });
      BULLETS.push(b);
      return { uid: b.uid, kind: b.kind, hp: b.hp, maxHp: b.maxHp, state: b.state };
    },
    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos })),""",
        """    spawn(kind, from, to, opts = {}) {
      const b = new Bullet({ kind, from, to, t0: clockNow(), hp: opts.hp, faction: opts.faction,
                             dur: opts.dur, altitude: opts.altitude, arcH: opts.arcH, traj: opts.traj, payload: opts.payload });
      BULLETS.push(b);
      return { uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, hp: b.hp, maxHp: b.maxHp, state: b.state };
    },
    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, traj: b.traj, range: Math.round(b.range * 100) / 100, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos })),
    profile(uid, u) { const b = BULLETS.find(q => q.uid === uid); return b ? b.altOffset(u) : null; },""",
        "v323-api")

    # ---- 4) 版本号 3.22.0 → 3.23.0 ----
    n0 = s.count("3.22.0")
    assert n0 >= 8, ("v323-version-count", n0)
    s = s.replace("3.22.0", "3.23.0")
    assert "3.22.0" not in s
    assert "altOffset" in s and "GLIDE_RANGE" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v323(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v323 patched", p)
