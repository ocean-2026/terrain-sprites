# -*- coding: utf-8 -*-
"""v3.31 补丁（补丁链第 44 步，3.30.0 → 3.31.0）。

COMBAT_SPEC.md §17 + TODO H1：寻路规划 + 自主避让让路。
  - 静态寻路：4 向 A*，绕开建筑足迹 / 不可通行地形（void/water/slope/cover/pond）；
    目标格不可达时取最近可达邻格；路径由途经格序列驱动，DRIVES 逐段推进，朝向随每段方向。
  - 动态避让：前方格被其他单位（己方/友方/敌方）或在途 DRIVES 落点占据时，先等待让位；
    超时（AVOID_WAIT）后重规划绕行（把动态单位视为障碍），仍堵则侧向避让；不穿模、不叠单位。
  - 保留 v329 左键空地移动 / 左键目标攻击 / 拖拽框选分流口径；c329OrderMove 改为委托 __C331。
  - 占位实现：等待超时 / 避让侧选 / 代价权重 / 阵型编队均待调优，见 TODO v3.31 遗留。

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


C331_JS = r"""
  /* ===================================================================== */
  /* v3.31 · H1 寻路规划（A* 4 向）+ 逐段推进 + 动态避让让路                 */
  /* ===================================================================== */
  const SEG_DUR = 0.34;        /* 每格段时长（秒，占位待调优） */
  const AVOID_WAIT = 1.1;       /* 被挡等待上限（秒），超时重规划 / 侧向让路（占位待调优） */
  const C331_PATHS = new Map(); /* uid -> { cells: [[c,r]...], blockedT0: number|null, replans: n } */

  function c331StaticBlocked(c, r) {
    if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return true;
    if (!cellLandOK(c, r)) return true;
    if (bldGetBuildingAtCell(c, r)) return true;
    return false;
  }
  function c331UnitHere(c, r, ignoreUid) {
    const u = unitAt(c, r);
    if (u && u.uid !== ignoreUid) return u;
    for (const d of DRIVES) {
      if (d.unit && d.unit.uid === ignoreUid) continue;
      if (d.to[0] === c && d.to[1] === r) return d.unit || { dynamic: true };
    }
    return null;
  }
  function c331NearestPassable(tx, tr) {
    for (let d = 1; d <= 12; d++) {
      for (let dr = -d; dr <= d; dr++) for (let dc = -d; dc <= d; dc++) {
        if (Math.max(Math.abs(dc), Math.abs(dr)) !== d) continue;
        const nc = tx + dc, nr = tr + dr;
        if (c331StaticBlocked(nc, nr)) continue;
        if (c331UnitHere(nc, nr, null)) continue;
        return [nc, nr];
      }
    }
    return null;
  }
  function c331Plan(sx, sr, tx, tr, dynamicBlock) {
    if (c331StaticBlocked(sx, sr)) return null;
    if (c331StaticBlocked(tx, tr) || c331UnitHere(tx, tr, null)) {
      const near = c331NearestPassable(tx, tr);
      if (!near) return null;
      tx = near[0]; tr = near[1];
    }
    const key = (c, r) => c + ',' + r;
    const gScore = { [key(sx, sr)]: 0 };
    const came = {};
    const h = (c, r) => Math.abs(c - tx) + Math.abs(r - tr);
    const open = [[sx, sr]];
    const closed = new Set();
    const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    let found = null;
    while (open.length) {
      let bi = 0, bf = Infinity;
      for (let i = 0; i < open.length; i++) {
        const [oc, orr] = open[i];
        const f = (gScore[key(oc, orr)] ?? Infinity) + h(oc, orr);
        if (f < bf) { bf = f; bi = i; }
      }
      const [c, r] = open.splice(bi, 1)[0];
      const ck = key(c, r);
      if (closed.has(ck)) continue;
      closed.add(ck);
      if (c === tx && r === tr) { found = [c, r]; break; }
      for (const [dc, dr] of DIRS) {
        const nc = c + dc, nr = r + dr;
        if (c331StaticBlocked(nc, nr)) continue;
        if (dynamicBlock && c331UnitHere(nc, nr, null)) continue;
        const nk = key(nc, nr), ng = (gScore[ck] ?? Infinity) + 1;
        if (ng < (gScore[nk] ?? Infinity)) {
          gScore[nk] = ng; came[nk] = [c, r];
          if (!open.some(([oc, orr]) => oc === nc && orr === nr)) open.push([nc, nr]);
        }
      }
    }
    if (!found) return null;
    const path = [[tx, tr]];
    let cur = key(tx, tr);
    while (came[cur]) { const [pc, pr] = came[cur]; path.unshift([pc, pr]); cur = key(pc, pr); }
    return path;
  }
  function c331SideFree(u, uid) {
    const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
    for (const [dc, dr] of DIRS) {
      const nc = u.col + dc, nr = u.row + dr;
      if (c331StaticBlocked(nc, nr)) continue;
      if (c331UnitHere(nc, nr, uid)) continue;
      return [nc, nr];
    }
    return null;
  }
  function c331LaunchSeg(u, next) {
    const lvl = (MAP.lvl && MAP.lvl[next[1] * MAP_COLS + next[0]] != null) ? MAP.lvl[next[1] * MAP_COLS + next[0]] : 0;
    const rec = { kind: 'move', unit: u, key: u.key, from: [u.col, u.row], to: [next[0], next[1]], lvl, t0: clockNow(), dur: SEG_DUR };
    DRIVES.push(rec); u._mvMove = rec;
    return rec;
  }
  function c331StartMove(u, tx, tr) {
    if (!u || !u.alive) return false;
    let path = c331Plan(u.col, u.row, tx, tr, false);
    if (!path || path.length < 2) {
      const near = c331NearestPassable(tx, tr);
      if (near) path = c331Plan(u.col, u.row, near[0], near[1], false);
    }
    if (!path || path.length < 2) return false;
    C331_PATHS.delete(u.uid);
    C331_PATHS.set(u.uid, { cells: path.slice(1), blockedT0: null, replans: 0 });
    c331LaunchSeg(u, path[1]);
    return true;
  }
  function c331Tick() {
    const now = clockNow();
    for (const [uid, st] of [...C331_PATHS]) {
      const u = UNITS.find(q => q.uid === uid);
      if (!u || !u.alive) { C331_PATHS.delete(uid); continue; }
      if (DRIVES.find(d => d.unit === u)) continue;   /* 段在途，等 v315DriveTick 落位 */
      if (!st.cells.length) { C331_PATHS.delete(uid); continue; }
      const next = st.cells[0];
      const occ = c331UnitHere(next[0], next[1], uid);
      if (!occ) {
        st.blockedT0 = null;
        st.cells.shift();
        c331LaunchSeg(u, next);
        continue;
      }
      /* 被动态单位挡住：先等待让位，超时重规划 / 侧向避让 */
      if (st.blockedT0 == null) st.blockedT0 = now;
      if (now - st.blockedT0 < AVOID_WAIT) continue;
      st.replans = (st.replans || 0) + 1;
      const goal = st.cells[st.cells.length - 1];
      const alt = c331Plan(u.col, u.row, goal[0], goal[1], true);
      if (alt && alt.length >= 2) {
        st.cells = alt.slice(1); st.blockedT0 = null;
        c331LaunchSeg(u, st.cells[0]);
      } else {
        const side = c331SideFree(u, uid);
        if (side) { st.cells.unshift(side); st.blockedT0 = null; c331LaunchSeg(u, side); }
      }
    }
  }
  function c331Clear() { C331_PATHS.clear(); }
  window.__C331 = {
    startMove: (uid, c, r) => { const u = UNITS.find(q => q.uid === uid); return u ? c331StartMove(u, c, r) : false; },
    plan: (sx, sr, tx, tr) => c331Plan(sx, sr, tx, tr, false),
    state: () => [...C331_PATHS.entries()].map(([uid, st]) => ({
      uid, cells: st.cells.map(x => x.slice()), blockedT0: st.blockedT0, replans: st.replans || 0,
    })),
    sideFree: (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? c331SideFree(u, uid) : null; },
    staticBlocked: (c, r) => c331StaticBlocked(c, r),
    clear: c331Clear,
    params: { SEG_DUR, AVOID_WAIT },
  };
"""


def apply_v331(s: str) -> str:
    # ---- 1) 注入 C331 寻路模块（挂在 __C329 模块之后，同一闭包） ----
    s = _rep_once(
        s,
        "    freeCell: c329FreeCell, blocked: c329Blocked, f1: { bracketRemoved: true },\n  };",
        "    freeCell: c329FreeCell, blocked: c329Blocked, f1: { bracketRemoved: true },\n  };\n" + C331_JS,
        "C331 module inject",
    )

    # ---- 2) v329 直线移动委托给 v331 A* 逐段推进（分流口径不变） ----
    s = _rep_once(
        s,
        """  function c329OrderMove(u, c, r) {
    if (!cellLandOK(c, r)) return false;            /* 非法落点（水 / 虚空）直接拒绝，不做邻近兜底 */
    const spot = c329FreeNear(c, r); if (!spot) return false;
    const lvl = (MAP.lvl && MAP.lvl[spot[1] * MAP_COLS + spot[0]] != null) ? MAP.lvl[spot[1] * MAP_COLS + spot[0]] : 0;
    const rec = { kind: 'move', unit: u, key: u.key, from: [u.col, u.row], to: [spot[0], spot[1]], lvl, t0: clockNow(), dur: MOVE_DUR };
    DRIVES.push(rec); u._mvMove = rec;
    return true;
  }""",
        """  function c329OrderMove(u, c, r) {
    /* v3.31 H1：直线 tween 改为 A* 寻路逐段推进（__C331）；空地 / 目标分流口径不变。
       保留 v329 口径：水 / 虚空等不可通行格直接拒绝，不做邻近兜底；陆上被占/阻塞由寻路回退。 */
    if (!cellLandOK(c, r)) return false;
    return (typeof c331StartMove === 'function') ? c331StartMove(u, c, r) : false;
  }""",
        "delegate orderMove to C331",
    )

    # ---- 3) 主循环挂接：v315DriveTick 落位后推进路径段 ----
    s = _rep_once(
        s,
        "      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */",
        "      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */\n      c331Tick();                         /* v3.31 H1：推进寻路路径段 / 动态避让 */",
        "animate hook c331Tick",
    )

    # ---- 4) 清场时清空寻路路径 ----
    s = _rep_once(
        s,
        "    for (const u of UNITS) delete u._mvMove;   /* v3.29 F3：清移动指令标记 */",
        "    for (const u of UNITS) delete u._mvMove;   /* v3.29 F3：清移动指令标记 */\n    if (typeof c331Clear === 'function') c331Clear();   /* v3.31 H1：清寻路路径 */",
        "reset clear paths",
    )

    # ---- 版本整串 replace 3.30.0 → 3.31.0 ----
    n0 = s.count("3.30.0")
    assert n0 >= 8, ("v331-version-count", n0)
    s = s.replace("3.30.0", "3.31.0")
    assert "3.30.0" not in s, "版本 3.30.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    target.write_text(apply_v331(text), encoding="utf-8")
    print("v331 patched", target)
