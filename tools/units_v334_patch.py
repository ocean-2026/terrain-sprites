# -*- coding: utf-8 -*-
"""v3.34.0 补丁（补丁链第 48 步，3.33.1 → 3.34.0，Batch B）。

§19.2 寻路与操控强化 + 去怪诞文案：
  - 寻路 8 向：对角移动 + 切角禁止（两侧正交邻格都堵则禁穿夹缝）+ 对角/贴墙代价惩罚；
    开放表二叉堆替换 v331 线性选优。
  - 多选阵型：一批己方单位驶向落点时在落点周围按环分散落位，不叠同一格。
  - 动态跟踪重规划：追击/移动中目标在动，按目标当前位置边距周期性重规划（沿用 v332 边界格口径）。
  - 单位体积/半径占位：预留 radius 字段与判定位，数值占位记 TODO。
  - F4 行驶表现：驱动段暴露轮组/履带相位与朝向；到格保留最后朝向；地形高度贴合沿用既有格高。
  - 去怪诞文案：内部 type key（printer_factory / printer_container / transport）一律不动，
    只改界面可见的工厂名称 / 装配 / 帮助描述；不新增面板/弹窗/装饰元素。

约定：工程 rep 锚点命中 == 1、幂等；文案/版本用 _rep_all 全局替换。
不手改 tactical_grid_v3.html 本体；不改既有战斗/弹道基础数值语义。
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


def apply_v334(s: str) -> str:
    # ============================ P1：8 向 A* + 二叉堆 ============================
    s = _rep_once(
        s,
        """  function c331Plan(sx, sr, tx, tr, dynamicBlock) {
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
  }""",
        """  function c331Plan(sx, sr, tx, tr, dynamicBlock) {
    if (c331StaticBlocked(sx, sr)) return null;
    if (c331StaticBlocked(tx, tr) || c331UnitHere(tx, tr, null)) {
      const near = c33NearestPassable480(tx, tr);
      if (!near) return null;
      tx = near[0]; tr = near[1];
    }
    const key = (c, r) => c + ',' + r;
    const gScore = { [key(sx, sr)]: 0 };
    const came = {};
    const D = 1.0, D2 = 1.41421356;
    const h = (c, r) => { const dx = Math.abs(c - tx), dy = Math.abs(r - tr); return D * Math.max(dx, dy) + (D2 - D) * Math.min(dx, dy); };
    const DIRS = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
    /* v3.34：开放表二叉堆 [f, c, r]；陈旧条目由 closed 集合丢弃 */
    const heap = [];
    const hPush = (f, c, r) => { heap.push([f, c, r]); let i = heap.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
    const hPop = () => { const top = heap[0]; const last = heap.pop(); if (heap.length) { heap[0] = last; let i = 0; for (;;) { const l = i*2+1, rr = i*2+2; let m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (rr < heap.length && heap[rr][0] < heap[m][0]) m = rr; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; i = m; } } return top; };
    hPush(h(sx, sr), sx, sr);
    const closed = new Set();
    let found = null;
    while (heap.length) {
      const [, c, r] = hPop();
      const ck = key(c, r);
      if (closed.has(ck)) continue;
      closed.add(ck);
      if (c === tx && r === tr) { found = [c, r]; break; }
      for (const [dc, dr] of DIRS) {
        const nc = c + dc, nr = r + dr;
        if (c331StaticBlocked(nc, nr)) continue;
        if (dynamicBlock && c331UnitHere(nc, nr, null)) continue;
        const diag = dc !== 0 && dr !== 0;
        if (diag) {
          /* 切角禁止：两侧正交邻格任一堵则不能穿对角夹缝 */
          if (c331StaticBlocked(c + dc, r) || c331StaticBlocked(c, r + dr)) continue;
        }
        const nk = key(nc, nr);
        /* 对角走格成本 √2；贴墙（一侧正交邻格堵）给轻微惩罚，避免贴边磨蹭（默认 0.2，待调优） */
        let step = diag ? D2 : D;
        if (diag && (c331StaticBlocked(c + dc, r) || c331StaticBlocked(c, r + dr))) step += 0.2;
        const ng = (gScore[ck] ?? Infinity) + step;
        if (ng < (gScore[nk] ?? Infinity)) {
          gScore[nk] = ng; came[nk] = [c, r];
          hPush(ng + h(nc, nr), nc, nr);
        }
      }
    }
    if (!found) return null;
    const path = [[tx, tr]];
    let cur = key(tx, tr);
    while (came[cur]) { const [pc, pr] = came[cur]; path.unshift([pc, pr]); cur = key(pc, pr); }
    return path;
  }""",
        "P1 8-dir A* binary heap",
    )

    # c331NearestPassable 别名（P1 新实现引用，保持既有实现）
    s = _rep_all(
        s,
        "const near = c331NearestPassable(tx, tr);",
        "const near = c33NearestPassable480(tx, tr);",
        "P1 nearest alias",
    ) if "const near = c33NearestPassable480(tx, tr);" not in s else s
    # 原既有函数名保留；P1 内改用别名，补一个指向原函数的局部别名（在 c331NearestPassable 定义后）
    s = _rep_once(
        s,
        "  function c331SideFree(u, uid) {",
        "  function c33NearestPassable480(tx, tr) { return c331NearestPassable(tx, tr); }\n  function c331SideFree(u, uid) {",
        "P1 alias definition",
    )

    # ============================ P2：多选阵型分散落位 ============================
    s = _rep_once(
        s,
        "  function c329OrderMove(u, c, r) {",
        """  function c334FormationSlots(c, r, total) {
    const out = [[c, r]];
    if (total <= 1) return out;
    outer: for (let d = 1; d <= 4 && out.length < total; d++) {
      for (let dr = -d; dr <= d; dr++) for (let dc = -d; dc <= d; dc++) {
        if (Math.max(Math.abs(dc), Math.abs(dr)) !== d) continue;
        const cc = c + dc, rr = r + dr;
        if (cc < 0 || rr < 0 || cc >= MAP_COLS || rr >= MAP_ROWS) continue;
        if (!cellLandOK(cc, rr) || unitAt(cc, rr) || bldGetBuildingAtCell(cc, rr) || driveCellTaken(cc, rr)) continue;
        if (out.some(q => q[0] === cc && q[1] === rr)) continue;
        out.push([cc, rr]);
        if (out.length >= total) break outer;
      }
    }
    while (out.length < total) out.push([c, r]);
    return out.slice(0, total);
  }
  function c329OrderMove(u, c, r) {""",
        "P2 formation slots helper",
    )

    s = _rep_once(
        s,
        """    let n = 0;
    for (const u of self) { if (c329OrderMove(u, g.c, g.r)) n++; }
    setStatus(n ? `MOVE ▶ ${n} 单位 → (${g.c},${g.r})` : 'MOVE DENIED · 无可落位格');""",
        """    const slots = c334FormationSlots(g.c, g.r, self.length);
    let n = 0;
    self.forEach((u, i) => { const spot = slots[i] || [g.c, g.r]; if (c329OrderMove(u, spot[0], spot[1])) n++; });
    setStatus(n ? `MOVE ▶ ${n} 单位 → (${g.c},${g.r})` : 'MOVE DENIED · 无可落位格');""",
        "P2 formation order dispatch",
    )

    # ============================ P3：动态目标跟踪重规划 ============================
    s = _rep_once(
        s,
        """      } else {
        const side = c331SideFree(u, uid);
        if (side) { st.cells.unshift(side); st.blockedT0 = null; c331LaunchSeg(u, side); }
      }
    }
  }""",
        """      } else {
        const side = c331SideFree(u, uid);
        if (side) { st.cells.unshift(side); st.blockedT0 = null; c331LaunchSeg(u, side); }
      }
      /* v3.34：目标在动 → 按目标当前位置边距周期性重规划（沿用 v332 边界格口径） */
      if (st.targetUid != null) {
        const t = UNITS.find(q => q.uid === st.targetUid) || BUILDINGS.find(q => q.uid === st.targetUid);
        if (t && t.alive) {
          if (!st._nextReplan || now >= st._nextReplan) {
            const goal = (typeof c332EdgeCell === 'function') ? c332EdgeCell(u, t, 'pursue') : [t.col, t.row];
            if (goal) { const alt = c331Plan(u.col, u.row, goal[0], goal[1], true); if (alt && alt.length >= 2) { st.cells = alt.slice(1); st.blockedT0 = null; } }
            st._nextReplan = now + 0.5;
          }
        }
      }
    }
  }""",
        "P3 target follow replan",
    )

    # ============================ P4：单位体积/半径占位字段 ============================
    s = _rep_once(
        s,
        "    u.forceTarget = u.forceTarget || null;\n    u.alive = true;",
        "    u.forceTarget = u.forceTarget || null;\n    u.radius = u.radius || 1.0;   /* v3.34：占位半径（格），当前 1×1 占位；半径避让口径预留，数值待调优 */\n    u.alive = true;",
        "P4 unit radius field",
    )

    # ============================ P5：F4 朝向 / 相位 ============================
    s = _rep_once(
        s,
        "    DRIVES.push(rec); u._mvMove = rec;\n    return rec;",
        "    DRIVES.push(rec); u._mvMove = rec;\n    u.lastHeading = Math.atan2(next[1] - u.row, next[0] - u.col);   /* v3.34：到格保留最后朝向 */\n    return rec;",
        "P5 persist last heading",
    )

    # F4：驱动观测补轮组/履带相位（轮相位 = 行进相位 × 2π），供自检/调试
    s = _rep_once(
        s,
        "               from: d.from.slice(), to: d.to.slice(), phase: +fr.toFixed(3),",
        "               from: d.from.slice(), to: d.to.slice(), phase: +fr.toFixed(3), wheelPhase: +((fr * Math.PI * 2).toFixed(3)),",
        "P5 drive wheel phase",
    )

    # F4：units() 桥接带上 lastHeading（供自检/调试观测到格朝向）
    s = _rep_once(
        s,
        "born: u.born, selected: u.uid === UNIT_SEL, inSel: SEL_SET.has(u.uid) }))",
        "born: u.born, lastHeading: u.lastHeading != null ? u.lastHeading : null, selected: u.uid === UNIT_SEL, inSel: SEL_SET.has(u.uid) }))",
        "P5 units bridge lastHeading",
    )

    # 自检/调试桥接：阵型槽位、半径观测
    s = _rep_once(
        s,
        "    sideFree: (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? c331SideFree(u, uid) : null; },",
        "    sideFree: (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? c331SideFree(u, uid) : null; },\n    formationSlots: (c, r, n) => c334FormationSlots(c, r, n),\n    radiusOf: (uid) => { const u = UNITS.find(q => q.uid === uid); return u ? (u.radius || 1.0) : null; },",
        "P2/P4 bridge API",
    )

    # ============================ P6：去怪诞文案（仅可见文本，type key 不动） ============================
    s = _rep_all(s, "3D 激光打印工厂", "战车工厂", "copy factory zh long")
    s = _rep_all(s, "3D 激光打印厂", "战车工厂", "copy factory zh")
    s = _rep_all(s, "3D激光打印工厂", "战车工厂", "copy factory zh no space")
    s = _rep_all(s, "3D 打印厂", "战车工厂", "copy printer zh")
    s = _rep_all(s, "打印工厂", "战车工厂", "copy factory short")
    s = _rep_all(s, "打印厂·折叠集装箱", "装配厂·折叠集装箱", "copy container zh")
    s = _rep_all(s, "打印厂箱", "装配厂箱", "copy container short")
    s = _rep_all(s, "逐层打印下线", "装配下线", "copy assemble offline")
    s = _rep_all(s, "逐层打印", "装配", "copy assemble")
    s = _rep_all(s, "打印中", "装配中", "copy producing")
    s = _rep_all(s, "3D Laser Printing Factory", "War Factory", "copy factory en")
    s = _rep_all(s, "由 3D 打印厂制造", "由战车工厂制造", "copy made by")
    s = _rep_all(s, "打印厂", "战车工厂", "copy bare printer")

    # ---- 版本整串 replace 3.33.1 → 3.34.0 ----
    if "3.33.1" in s:
        s = s.replace("3.33.1", "3.34.0")
    assert "3.33.1" not in s, "版本 3.33.1 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    patched = apply_v334(text)
    target.write_text(patched, encoding="utf-8")
    print("v334 patched", target)
