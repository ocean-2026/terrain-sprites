# -*- coding: utf-8 -*-
"""v3.32 补丁（补丁链第 45 步，3.31.0 → 3.32.0）。

COMBAT_SPEC.md §18 + TODO H2：战斗 AI 走位接入 v331 寻路。
  - 警戒追击 / p79 minRange 后撤不再单格直推，改走 A* 路径；追击到射程边缘格（不贴脸）。
  - 新指令 / 交战目标打断旧移动路径时显式清路径（cOrderAttack / 目标丢失）。
  - 段时长按单位速度差异化（速度字段缺失 → 占位 SPEED_BY_KEY，记遗留）。
  - 不改 v331 手动选点移动 / 避让 / 让路口径；minRange 触发条件、战斗/碰撞/就绪态语义不变。

约定：锚点 rep 命中 == 1；幂等；版本整串 replace。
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


C332_JS = r"""
  /* ================= v3.32 · H2 战斗走位接入寻路 ================= */
  const SPEED_BY_KEY = { p130: 1.0, t100: 1.1, '490m': 0.9, a7: 1.2, lancex: 1.0, p79: 0.8, c67: 1.0, t09: 1.0, coilgun: 1.0 };
  function c332Speed(u) { return (u.stats && u.stats.speed) || SPEED_BY_KEY[u.key] || 1.0; }
  function c332SegDur(u) { return SEG_DUR / Math.max(0.3, c332Speed(u)); }
  function c332ClearPath(uid) { C331_PATHS.delete(uid); }
  function c332EdgeCell(self, t, mode) {
    const st = self.stats;
    const base = mode === 'pursue' ? st.range : (st.minRange || 0);
    const cands = [];
    const R = Math.ceil(base) + 1;
    for (let r = t.row - R; r <= t.row + R; r++) for (let c = t.col - R; c <= t.col + R; c++) {
      if (c331StaticBlocked(c, r)) continue;
      if (c331UnitHere(c, r, self.uid)) continue;
      const d = Math.hypot(c - t.col, r - t.row);
      if (mode === 'pursue') { if (d < st.range - 0.4 || d > st.range + 1.5) continue; }
      else { if (d < base + 0.8) continue; }
      cands.push({ c, r, d, sd: Math.hypot(c - self.col, r - self.row) });
    }
    if (!cands.length) return null;
    cands.sort((a, b) => mode === 'pursue' ? (a.d - b.d) : (a.sd - b.sd));
    return [cands[0].c, cands[0].r];
  }
  function c332IssueMove(self, goal, targetUid) {
    const path = c331Plan(self.col, self.row, goal[0], goal[1], false);
    if (!path || path.length < 2) return false;
    C331_PATHS.delete(self.uid);
    C331_PATHS.set(self.uid, { cells: path.slice(1), blockedT0: null, replans: 0, targetUid: targetUid || null });
    c331LaunchSeg(self, path[1]);
    return true;
  }
  if (window.__C331) {
    window.__C331.clearPath = c332ClearPath;
    window.__C331.segDur = (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? c332SegDur(u) : null; };
    window.__C331.speed = (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? c332Speed(u) : null; };
  }
"""


def apply_v332(s: str) -> str:
    # ---- 1) 注入 v332 战斗走位模块（挂在 __C331 之后，同一闭包） ----
    s = _rep_once(
        s,
        "    params: { SEG_DUR, AVOID_WAIT },\n  };",
        "    params: { SEG_DUR, AVOID_WAIT },\n  };\n" + C332_JS,
        "C332 module inject",
    )

    # ---- 2) 段时长按速度差异化（替代固定 SEG_DUR） ----
    s = _rep_once(
        s,
        "    const rec = { kind: 'move', unit: u, key: u.key, from: [u.col, u.row], to: [next[0], next[1]], lvl, t0: clockNow(), dur: SEG_DUR };",
        """    const segDur = (typeof c332SegDur === 'function') ? c332SegDur(u) : SEG_DUR;
    const rec = { kind: 'move', unit: u, key: u.key, from: [u.col, u.row], to: [next[0], next[1]], lvl, t0: clockNow(), dur: segDur };""",
        "seg dur by speed",
    )

    # ---- 2b) state() 暴露 targetUid（便于自检观测旧路径归属） ----
    s = _rep_once(
        s,
        "      uid, cells: st.cells.map(x => x.slice()), blockedT0: st.blockedT0, replans: st.replans || 0,",
        "      uid, cells: st.cells.map(x => x.slice()), blockedT0: st.blockedT0, replans: st.replans || 0, targetUid: st.targetUid || null,",
        "state expose targetUid",
    )

    # ---- 3) 手动路径条目记录 targetUid（null = 手动选点） ----
    s = _rep_once(
        s,
        "    C331_PATHS.set(u.uid, { cells: path.slice(1), blockedT0: null, replans: 0 });",
        "    C331_PATHS.set(u.uid, { cells: path.slice(1), blockedT0: null, replans: 0, targetUid: null });",
        "startMove targetUid",
    )

    # ---- 4) 追击：走寻路到射程边缘格，不再单格直推 ----
    s = _rep_once(
        s,
        """  function cPursue(self, t) {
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
  }""",
        """  function cPursue(self, t) {
    if (!self.alert) return;                               /* 非警戒不追击 */
    const st = self.stats, guard = st.range + GUARD_BONUS;
    const d = cDist(self, t);
    if (d <= st.range || d > guard) return;
    const entry = C331_PATHS.get(self.uid);
    if (entry && entry.targetUid === t.uid) return;        /* 已有朝该目标的路径，交给 c331Tick 推进 */
    const goal = (typeof c332EdgeCell === 'function') ? c332EdgeCell(self, t, 'pursue') : null;
    if (goal) c332IssueMove(self, goal, t.uid);
  }""",
        "cPursue via path",
    )

    # ---- 5) 后撤：走寻路到 minRange 外边缘格 ----
    s = _rep_once(
        s,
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
  }""",
        """  function cRetreat(self, t) {
    /* v3.32 H2：minRange 后撤走 A* 寻路到射程外边缘格，不再单格直推 */
    const entry = C331_PATHS.get(self.uid);
    if (entry && entry.targetUid === t.uid) return;
    const goal = (typeof c332EdgeCell === 'function') ? c332EdgeCell(self, t, 'retreat') : null;
    if (goal) c332IssueMove(self, goal, t.uid);
  }""",
        "cRetreat via path",
    )

    # ---- 6) 强击 / 交战指令显式清旧路径 ----
    s = _rep_once(
        s,
        """  function cOrderAttack(uid, targetUid) {
    const u = cUnitByUid(uid); if (!u) return false;
    const t = cTargetByUid(targetUid); if (!t) return false;
    enrichUnit(u);
    u.forceTarget = t.uid; u.target = t.uid;
    return true;
  }""",
        """  function cOrderAttack(uid, targetUid) {
    const u = cUnitByUid(uid); if (!u) return false;
    const t = cTargetByUid(targetUid); if (!t) return false;
    enrichUnit(u);
    if (typeof c332ClearPath === 'function') c332ClearPath(uid);   /* v3.32 H2：新交战指令显式清旧移动路径 */
    u.forceTarget = t.uid; u.target = t.uid;
    return true;
  }""",
        "orderAttack clear path",
    )

    # ---- 7) 目标丢失时只清 AI 交战残留路径，不动手动选点路径 ----
    # entry.targetUid == null 表示手动选点路径；targetUid 为敌方 uid 表示 AI 交战路径。
    s = _rep_once(
        s,
        "      if (self.target == null) self.target = cFindTarget(self);",
        """      if (self.target == null) {
        self.target = cFindTarget(self);
        if (!self.target && typeof c332ClearPath === 'function') {
          const stale = C331_PATHS.get(self.uid);
          if (stale && stale.targetUid != null) c332ClearPath(self.uid);
        }
      }""",
        "combatTick stale path clear",
    )

    # ---- 版本整串 replace 3.31.0 → 3.32.0 ----
    n0 = s.count("3.31.0")
    assert n0 >= 8, ("v332-version-count", n0)
    s = s.replace("3.31.0", "3.32.0")
    assert "3.31.0" not in s, "版本 3.31.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    target.write_text(apply_v332(text), encoding="utf-8")
    print("v332 patched", target)
