# -*- coding: utf-8 -*-
"""v3.26 补丁：棱镜多级链式中继（C5，在 v3.24 v1 单跳中继上扩展）。

规则（COMBAT_SPEC.md §13.1–13.4）：
  - 链头：同队正持有敌对目标的 beam 节点（激光塔 / a7）；棱镜 proj==='relay' 自身不开火。
  - 多级接力：棱镜把上游光线再中继给下游棱镜逐级延伸；链深上限 RELAY_HOPS=3（链头→首棱镜算
    第一跳），链上棱镜数 ≤ RELAY_HOPS；每经一座棱镜 ×RELAY_MULT（占位 1.5，可配）。
  - 链路构建：每座棱镜在射程内选上游（优先同队 beam 塔，其次同队已挂上游的棱镜）；下游跟随
    上游当前目标；相邻两节点距离都须在该棱镜 stats.range 内；超链深 / 无合法上游 / 无合法
    下游则该节点断开不中继；上游死亡 / 离场本轮整条链重算。
  - 伤害：从链头原始伤害逐跳传递，末端棱镜才对敌对目标结算；中间棱镜只接力；按末端棱镜 rof 节流。
  - 几何 / 可视化：逐段记录链路（head uid → 棱镜 uid 数组 → 末端目标 uid），调试 API
    __COMBAT.relayChains() 可读；每跳一道零时长短命直射闪光（链头段 / 中继段颜色区分）；
    遮挡 / 障碍视线留 backlog，本轮不做。
  - 耗电：棱镜登记占位 powerDrain 字段，暂不接经济 / 电力结算，仅留数据与展示口。

挂在 `apply_v325` 之后（build_units_game.py 第 39 步）。beam 保持即时命中，不加飞行段；
不动 v322 Bullet 体系、v325 弹道 / minRange 行为。
"""
from __future__ import annotations


RELAY_JS = r"""
  /* ================= v3.26 · 棱镜多级链式中继（C5） ================= */
  const RELAY_HOPS = 3;          /* 链深上限：链头→首棱镜算第 1 跳；链上棱镜数 ≤ RELAY_HOPS */
  const RELAY_MULT = 1.5;         /* 每经一座棱镜的伤害倍率（占位，可配） */
  const RELAY_POWER_DRAIN = 5;   /* 占位耗电字段（暂不接经济/电力结算，仅留数据/展示口） */
  let _relayChains = [];

  function cHeadTarget(x) {
    if (!x.target) return null;
    const t = (typeof x.target === 'object') ? x.target : cTargetByUid(x.target);
    return (t && t.alive && cEnemyOf(x, t)) ? t : null;
  }

  function cRelayTick(all) {
    _relayChains = [];
    const prisms = all.filter(b => b.stats.proj === 'relay');
    for (const p of prisms) {
      p.upstream = null; p.relayTarget = null; p.chainDepth = 0;
      p.downstreamPrism = null; p.powerDrain = RELAY_POWER_DRAIN;
    }
    const heads = all.filter(x => x.stats.proj === 'beam' && cHeadTarget(x));
    const used = new Set();

    for (const head of heads) {
      const hTarget = cHeadTarget(head);
      if (!hTarget) continue;
      const chain = { head: head, prisms: [], target: hTarget, hops: 0, damage: head.stats.damage || 0 };
      let node = head, depth = 0;
      while (depth < RELAY_HOPS) {
        /* 在 node 射程内找最近的、尚未入链的同队棱镜 */
        let best = null, bestD = Infinity;
        for (const q of prisms) {
          if (used.has(q.uid) || q === node || q.team !== head.team) continue;
          const d = cDist(node, q);
          if (d > q.stats.range + 1e-9) continue;                 /* 棱镜射程闸门：对上游链路 */
          if (node.stats.proj === 'relay' && d > node.stats.range + 1e-9) continue;
          if (d < bestD - 1e-9) { best = q; bestD = d; }
        }
        if (!best) break;
        used.add(best.uid);
        best.upstream = node.uid;
        best.chainDepth = depth + 1;
        if (node.stats.proj === 'relay') node.downstreamPrism = best.uid;
        chain.prisms.push(best);
        node = best; depth++;
      }
      if (!chain.prisms.length) continue;                       /* 无合法棱镜：链头单独成链，不中继 */
      chain.hops = chain.prisms.length;
      chain.damage = (head.stats.damage || 0) * Math.pow(RELAY_MULT, chain.prisms.length);
      _relayChains.push(chain);
    }

    /* 逐链结算：末端棱镜对敌对目标结算；中间棱镜只接力；按末端棱镜 rof 节流 */
    for (const chain of _relayChains) {
      const end = chain.prisms[chain.prisms.length - 1];
      const t = chain.target;
      if (!t || !t.alive || !cEnemyOf(end, t)) continue;
      end.relayTarget = t.uid;
      if (!(chain.damage > 0) || (end.cd || 0) > 0) continue;
      cApplyDamage(t, chain.damage);
      end.cd = end.stats.rof || 1.0;
      /* 链路闪光：链头段 / 中继段颜色区分；零时长短命直射（复用 beam 即时视觉） */
      let prev = chain.head;
      const segs = [];
      for (let i = 0; i < chain.prisms.length; i++) {
        const q = chain.prisms[i];
        segs.push([prev, q, i === 0 ? 'head' : 'relay']);
        prev = q;
      }
      segs.push([prev, t, 'relay']);
      for (const [a, b, kind] of segs) {
        try { window.__BULLETS.spawn('bullet', [a.col, a.row], [b.col, b.row], {
          faction: chain.head.team, dur: 0.25,
          payload: { damage: 0, splash: 0, team: chain.head.team, forceUid: b.uid,
                     hitKind: kind === 'head' ? 'relay-head' : 'relay' } }); } catch (e) {}
      }
    }
  }

  function cRelayChains() {
    return _relayChains.map(chain => {
      const segs = [];
      let prev = chain.head;
      chain.prisms.forEach((q, i) => {
        segs.push({ from: prev.uid, to: q.uid, kind: i === 0 ? 'head' : 'relay' });
        prev = q;
      });
      segs.push({ from: prev.uid, to: chain.target.uid, kind: 'relay' });
      return {
        head: chain.head.uid,
        headKey: chain.head.key || chain.head.type,
        prisms: chain.prisms.map(q => q.uid),
        target: chain.target.uid,
        hops: chain.hops,
        damage: Math.round(chain.damage * 100) / 100,
        powerDrain: RELAY_POWER_DRAIN,
        segments: segs,
      };
    });
  }
"""


def apply_v326(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 替换 v1 单跳 cRelayTick：多级链式中继 + 链路记录 API ----
    old_v1 = """  function cRelayTick(all) {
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
  }"""
    rep(old_v1, RELAY_JS.strip() + "\n", "v326-relay-tick")

    # ---- 2) cList 透出中继占位字段（powerDrain / upstream / relayTarget）；target/forceTarget 归一为 uid 避免对象引用成环 ----
    rep(
        "      target: o.target, forceTarget: o.forceTarget, stats: o.stats, cd: Math.round((o.cd || 0) * 100) / 100,",
        "      target: (o.target && typeof o.target === 'object') ? o.target.uid : o.target,\n"
        "      forceTarget: (o.forceTarget && typeof o.forceTarget === 'object') ? o.forceTarget.uid : o.forceTarget,\n"
        "      stats: o.stats, cd: Math.round((o.cd || 0) * 100) / 100,\n"
        "      powerDrain: o.powerDrain || 0, upstream: (o.upstream && typeof o.upstream === 'object') ? o.upstream.uid : (o.upstream || null),\n"
        "      relayTarget: (o.relayTarget && typeof o.relayTarget === 'object') ? o.relayTarget.uid : (o.relayTarget || null),",
        "v326-list-pack")

    # ---- 3) 调试 API：relayChains() 暴露当前链路记录 ----
    rep(
        "    focusCell: cFocusCell,\n    _ctrlClick: cCtrlClick,",
        "    focusCell: cFocusCell,\n    relayChains: cRelayChains,\n    _ctrlClick: cCtrlClick,",
        "v326-api")

    # ---- 4) 重置时清空链路记录 / 棱镜中继状态 ----
    rep(
        """  function cResetCombat() {
    for (const u of UNITS) { u.alive = true; u.target = null; u.forceTarget = null; u.cd = 0; }
    for (const b of BUILDINGS) { b.alive = true; b.target = null; b.cd = 0; b.state = 'intact'; }
    try { window.__BULLETS.clear(); } catch (e) {}
  }""",
        """  function cResetCombat() {
    for (const u of UNITS) { u.alive = true; u.target = null; u.forceTarget = null; u.cd = 0; u.upstream = null; u.relayTarget = null; }
    for (const b of BUILDINGS) { b.alive = true; b.target = null; b.cd = 0; b.state = 'intact'; b.upstream = null; b.relayTarget = null; }
    _relayChains = [];
    try { window.__BULLETS.clear(); } catch (e) {}
  }""",
        "v326-reset")

    # ---- 5) 版本号 3.25.0 → 3.26.0 ----
    n0 = s.count("3.25.0")
    assert n0 >= 8, ("v326-version-count", n0)
    s = s.replace("3.25.0", "3.26.0")
    assert "3.25.0" not in s
    assert "RELAY_HOPS" in s and "cRelayChains" in s and "RELAY_POWER_DRAIN" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v326(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v326 patched", p)
