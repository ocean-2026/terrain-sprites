# -*- coding: utf-8 -*-
"""v3.30 补丁（补丁链第 43 步，3.29.0 → 3.30.0）。

COMBAT_SPEC.md §16 + TODO G1：防御塔独立生产线 + 就绪手动部署。
  - 防御线仅含 coilcannon / laser_tower / prism_tower（PROD 中 tab === 'defense'）。
  - 防御塔完工**不再自动落位**到建造场旁，进入「就绪 ready」待部署态（Q.ready 数组）。
  - 就绪防御未部署前不是 BUILDINGS：不占战场格、不可被攻击。
  - 点就绪防御卡 → 进入既有 bldBuildMode 选点放置模式（ghost 预览 + 合法/非法高亮），
    左键合法格手动建出（沿用直建生长 growT 动画）；右键 / Esc 取消。
  - 建筑生产线（建造场 / 能源站 / 打印厂集装箱）现有自动落位流程不变。
  - 排队（queued）/ 作业（active）/ 等待（wait）/ 就绪（ready）四态区分清楚。

约定：每个锚点 rep 命中 == 1；幂等（重复 apply 不再替换）；版本整串 replace。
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


def apply_v330(s: str) -> str:
    # ---- R1：生产状态机新增 ready（就绪待部署）队列 ----
    s = _rep_once(
        s,
        "const Q = { queue: [], job: null, wait: null };",
        "const Q = { queue: [], job: null, wait: null, ready: [] };",
        "R1 Q ready",
    )

    # ---- R2：完工分流——防御塔进就绪态，建筑集装箱维持原自动落位 / 等待 ----
    s = _rep_once(
        s,
        """    if (!Q.wait && Q.job && (t - Q.job.t0) >= Q.job.dur) {
      const c = Q.job.c; Q.job = null;
      let ok = false;
      const spot = findSpot(c);
      if (spot) ok = deliver(c, spot);
      if (!ok) { Q.wait = { c: c, _n: 0 }; setStatus(`WAITING · ${BY_C[c].zh} 已完工 · 建造场周围没有空位 · 图标变灰等待空位`); }
      _lastPctMsg = -1;
    }""",
        """    if (!Q.wait && Q.job && (t - Q.job.t0) >= Q.job.dur) {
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
    }""",
        "R2 completion routing",
    )

    # ---- R3：就绪态进入选点模式 + 手动部署落位（生长动画 + 摘掉就绪态） ----
    s = _rep_once(
        s,
        """      setStatus(p.direct
        ? `DELIVERED · ${p.zh} 直接成型 → @ ${spot[0]},${spot[1]}（生长中）`
        : `DELIVERED · ${p.zh} 完工 → @ ${spot[0]},${spot[1]} · 选中后按 D 展开为 ${BLD_TYPES[p.b].nameZh}`);
      return true;
    }
    return false;
  }""",
        """      setStatus(p.direct
        ? `DELIVERED · ${p.zh} 直接成型 → @ ${spot[0]},${spot[1]}（生长中）`
        : `DELIVERED · ${p.zh} 完工 → @ ${spot[0]},${spot[1]} · 选中后按 D 展开为 ${BLD_TYPES[p.b].nameZh}`);
      return true;
    }
    return false;
  }
  /* v3.30 G1：就绪防御 → 进既有选点放置模式（ghost 预览 + 合法/非法高亮，右键/Esc 取消） */
  function enterDeploy(c) {
    if (Q.ready.indexOf(c) < 0) return false;
    const p = BY_C[c];
    window.__V330_deploy = c;
    if (window.__BUILDINGS && typeof window.__BUILDINGS.setBuildMode === 'function') {
      window.__BUILDINGS.setBuildMode(p.b);
      setStatus(`DEPLOY · ${p.zh} 就绪 · 左键选空地建出 · 右键/Esc 取消`);
    }
    return true;
  }
  /* v3.30 G1：选点左键建出；非法格拦截；成功后打生长时间戳、摘掉就绪态、接完工反馈 */
  function deployAt(c, col, row) {
    const i = Q.ready.indexOf(c);
    if (i < 0) return false;
    const p = BY_C[c];
    const btype = p.b;
    const res = bldCanPlaceAt(btype, col, row);
    if (!res.ok) { setStatus(`BLOCKED · ${res.reason}`); return false; }
    const b = placeBuilding(btype, col, row, 'intact', ACCENT);
    if (!b) return false;
    b.growT = nowSec(); b.growDur = 0.6;
    if (typeof window.__ANIM328_mark === 'function') window.__ANIM328_mark(b, 'deliver');
    Q.ready.splice(i, 1);
    window.__V330_deploy = null;
    try { rebuildBuildings(); } catch (e) {}
    setStatus(`DEPLOYED · ${p.zh} 手动部署 → @ ${col},${row}（生长中）`);
    return true;
  }""",
        "R3 enterDeploy/deployAt",
    )

    # ---- R4：就绪防御卡点击 = 进部署；其余卡维持下单/取消 ----
    s = _rep_once(
        s,
        "btn.addEventListener('click', (e) => { e.preventDefault(); orderProd(p.c); });",
        "btn.addEventListener('click', (e) => { e.preventDefault(); if (p.tab === 'defense' && Q.ready.indexOf(p.c) >= 0) enterDeploy(p.c); else orderProd(p.c); });",
        "R4 card click",
    )

    # ---- R5：就绪角标节点 ----
    s = _rep_once(
        s,
        """      const wt = document.createElement('span'); wt.className = 'bi-wait-t'; wt.textContent = '等待';
      const qb = document.createElement('span'); qb.className = 'bi-q-t'; qb.textContent = '排队';
      btn.append(cv, tx, wt, qb);   /* v3.28 D5：进度底条 / % 角标节点已撤（jobProgress 数据层保留） */""",
        """      const wt = document.createElement('span'); wt.className = 'bi-wait-t'; wt.textContent = '等待';
      const qb = document.createElement('span'); qb.className = 'bi-q-t'; qb.textContent = '排队';
      const rb = document.createElement('span'); rb.className = 'bi-ready-t'; rb.textContent = '就绪';
      btn.append(cv, tx, wt, qb, rb);   /* v3.28 D5：进度底条 / % 角标节点已撤（jobProgress 数据层保留） */""",
        "R5 ready badge node",
    )

    # ---- R6：卡片状态机新增 ready 态 ----
    s = _rep_once(
        s,
        """  function cardState(c) {
    if (Q.wait && Q.wait.c === c) return { st: 'wait', p: 1 };
    if (Q.job && Q.job.c === c) return { st: 'active', p: clamp01((nowSec() - Q.job.t0) / Q.job.dur) };""",
        """  function cardState(c) {
    if (Q.wait && Q.wait.c === c) return { st: 'wait', p: 1 };
    if (Q.ready.indexOf(c) >= 0) return { st: 'ready', p: 1 };
    if (Q.job && Q.job.c === c) return { st: 'active', p: clamp01((nowSec() - Q.job.t0) / Q.job.dur) };""",
        "R6 cardState ready",
    )

    # ---- R7：syncCards 挂 ready 样式 ----
    s = _rep_once(
        s,
        "      el.classList.toggle('prod-wait', s.st === 'wait');",
        "      el.classList.toggle('prod-wait', s.st === 'wait');\n      el.classList.toggle('prod-ready', s.st === 'ready');",
        "R7 syncCards ready class",
    )

    # ---- R8：重置清空就绪队列 ----
    s = _rep_once(
        s,
        "function resetProd() { Q.queue.length = 0; Q.job = null; Q.wait = null; _lastPctMsg = -1; syncCards(true); }",
        "function resetProd() { Q.queue.length = 0; Q.job = null; Q.wait = null; Q.ready.length = 0; _lastPctMsg = -1; syncCards(true); }",
        "R8 resetProd ready",
    )

    # ---- R9：自检 / 调试桥接 API ----
    s = _rep_once(
        s,
        "    order: (c) => orderProd(c),",
        """    order: (c) => orderProd(c),
    ready: () => Q.ready.slice(),
    enterDeploy: (c) => enterDeploy(c),
    deployContext: () => window.__V330_deploy || null,
    deployReadyAt: (c, col, row) => deployAt(c, col, row),""",
        "R9 __BUILD deploy api",
    )
    s = _rep_once(
        s,
        "      return { queue: Q.queue.slice(), job: Q.job ? { c: c, dur: dur, p: p, left: left } : null, wait: Q.wait ? Q.wait.c : null, cards: cards };",
        "      return { queue: Q.queue.slice(), job: Q.job ? { c: c, dur: dur, p: p, left: left } : null, wait: Q.wait ? Q.wait.c : null, ready: Q.ready.slice(), cards: cards };",
        "R9 state ready",
    )

    # ---- R10：就绪角标 / 高亮样式（青角标，与排队黄、等待灰区分） ----
    s = _rep_once(
        s,
        "  #rightbar .ra-body .build-item.prod-wait .bi-prog > s { width: 100% !important; background: #9aa4ab; box-shadow: none; }",
        """  #rightbar .ra-body .build-item.prod-wait .bi-prog > s { width: 100% !important; background: #9aa4ab; box-shadow: none; }
  /* --- 就绪（防御塔完工待手动部署）：青角标「就绪」+ 高亮描边 --- */
  #rightbar .ra-body .build-item .bi-ready-t {
    position: absolute; top: 2px; left: 2px; padding: 0 3px; font-size: 7px; line-height: 1.35; font-weight: 700; letter-spacing: 0.06em;
    color: #03222a; background: #00e5ff; border-radius: 2px; display: none; pointer-events: none;
  }
  #rightbar .ra-body .build-item.prod-ready .bi-ready-t { display: block; }
  #rightbar .ra-body .build-item.prod-ready { border-color: rgba(0, 229, 255, 0.7); box-shadow: inset 0 0 10px rgba(0, 229, 255, 0.18), 0 0 8px rgba(0, 229, 255, 0.18); }""",
        "R10 ready CSS",
    )

    # ---- R11：既有选点放置分支挂就绪部署钩子（合法/非法复用既有 ghost 与 canPlaceAt） ----
    s = _rep_once(
        s,
        """  if (bldBuildMode) {
    e.preventDefault();
    if (!bldHoverTile) return;
    const res = bldCanPlaceAt(bldBuildMode.type, bldHoverTile.c, bldHoverTile.r);""",
        """  if (bldBuildMode) {
    e.preventDefault();
    if (!bldHoverTile) return;
    /* v3.30 G1：就绪防御塔手动部署走 deployReadyAt（生长动画 + 摘掉就绪态）；legacy 放置路径不变 */
    if (window.__BUILD && typeof window.__BUILD.deployReadyAt === 'function' && window.__BUILD.deployContext()) {
      const dRes = bldCanPlaceAt(bldBuildMode.type, bldHoverTile.c, bldHoverTile.r);
      if (!dRes.ok) {
        if (e.pointerType !== 'touch') { refreshBldGhost(bldHoverTile); bldUpdateTarget(bldHoverTile, null, bldGhostState); }
        setStatus(`BLOCKED · ${dRes.reason}`);
        return;
      }
      if (window.__BUILD.deployReadyAt(window.__BUILD.deployContext(), bldHoverTile.c, bldHoverTile.r)) {
        cancelBuildMode(); updateBuildingStats();
      }
      return;
    }
    const res = bldCanPlaceAt(bldBuildMode.type, bldHoverTile.c, bldHoverTile.r);""",
        "R11 pointerdown deploy hook",
    )

    # ---- R12：卡片悬停说明 / 防御页签默认文案：完工进就绪、手动选点部署 ----
    s = _rep_once(
        s,
        """      setRaDesc(`${p.zh} · ${t.name}`,
        `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工直接在己方建造场周围 1–8 格内成型（${bt.size[0]}×${bt.size[1]}，无折叠集装箱，无需按 D 展开）；落地后从一个点生长为 ${bt.nameZh}。价格：待实装。`);""",
        """      setRaDesc(`${p.zh} · ${t.name}`,
        `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工进入「就绪」待部署（不自动落位、不占格、不可被攻击）；点就绪防御卡进入选点放置，左键空地建出（${bt.size[0]}×${bt.size[1]}，无折叠集装箱，无需按 D 展开），从一个点生长为 ${bt.nameZh}；右键/Esc 取消。价格：待实装。`);""",
        "R12 prod desc",
    )
    s = _rep_once(
        s,
        "const DB_DEFAULT_D = '防御建筑：线圈巨炮（2×2 集装箱展开）+ 激光塔 / 棱镜塔（1×1 直接建造）。直建塔无折叠集装箱：点卡按时间生产，完工自动落在建造场周围 1–8 格内，从一个点生长成型；周围无空位时图标变灰显示「等待」。线圈巨炮落地后仍需选中按 D 展开。';",
        "const DB_DEFAULT_D = '防御建筑：线圈巨炮 / 激光塔 / 棱镜塔为独立防御生产线。点卡按时间生产（可排队，再点一次取消），完工进入「就绪」待部署——不自动落位、不占格、不可被攻击；点就绪防御卡进入选点放置模式，ghost 预览合法/非法落点，左键空地建出并生长成型，右键/Esc 取消。建筑生产线（建造场 / 能源站 / 打印厂集装箱）仍完工自动落位到建造场周围。';",
        "R12 defense default desc",
    )

    # ---- 版本整串 replace 3.29.0 → 3.30.0 ----
    if "3.29.0" in s:
        s = s.replace("3.29.0", "3.30.0")
    assert "3.29.0" not in s, "版本 3.29.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    patched = apply_v330(text)
    target.write_text(patched, encoding="utf-8")
    print("v330 patched", target)
