#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.20.0 补丁（build_units_game.py 第 33 步，叠在 v318 + v319_cursor + v319_patch 之后；对版本号幂等）：

用户 12-26 玩法迭代四点：
  ① 开场不再空投建造厂：地图文件声明 `yards: [[col,row], …]`（建造场 4×4 左上角格；缺省 / 旧地图 → 回退到 spawns 出生点），
     开局直接在该点放「已展开」的 construction_yard（无 airT / 无 unfoldT / 无降落伞 / 无落点标记）；exportMapJson 写入 yards。
  ② 运输车「攻击」集装箱 = 装载：选中运输车（BUILDINGS 里的 transport）左键点集装箱 / 已展开建造场 → BFS 驶近（逐格 STEP_DUR 行驶）
     → 装上车（折叠形态叠画在车上：hp-canvas 上画折叠 container 精灵；cargo 记录原 type/state/hp）→ 目标从地图移除；
     载货期间按 D（或再点自身）= 卸货部署：就地找合法落点（被占/越界 → 就近合法格；全无 → 拒绝并提示），折叠集装箱卸下后播放展开动画，
     已展开建造场卸下即恢复展开态；卸货点压住运输车时车自动让到最近空位。
     仅玩家（blue）运输车可装；敌方建筑 / 已载货 / 目标正忙（空投·展开·打印）→ 提示并拒绝；非集装箱系建筑（如 vehicle_factory）照常选中。
  ③ 部署光标（新增第 18 个 32×32 光标 `deploy`）：选中可部署对象（载货运输车 / 可展开折叠集装箱）后悬停其自身 → `deploy` 光标；
     此时左键点自身 = 执行部署（= D：卸货 / 展开）。
  ④ 左键框选改为地图平面（地面 y=0）轴对齐矩形：按下点 / 当前点经射线投到地面 → 世界 XZ 矩形 → 四角 project 回屏幕画平行四边形/菱形，
     命中判定（unitInMarquee）在地面矩形里做（单位占 1×1 格，中心在内或面积重叠 ≥30%）。
  版本号 3.19.0 → 3.20.0（11 处）；标题 / 副标 FOLD-OUT + AIRDROP → FOLD-OUT + DEPLOY。
"""


def apply_v320(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:120]!r}"
        s = s.replace(old, new)

    # =====================================================================================
    # A) ① 开局直接展开建造场（地图声明点 yards）
    # =====================================================================================
    old_try = """  function tryPlaceSpawn(sp, idx) {
    let site = null;
    if (bldCanPlaceAt('yard_container', sp.col, sp.row).ok) site = [sp.col, sp.row];
    else {
      let bd = Infinity;
      for (let r = Math.max(0, sp.row - 14); r <= Math.min(MAP_ROWS - 4, sp.row + 14); r++)
        for (let c = Math.max(0, sp.col - 14); c <= Math.min(MAP_COLS - 4, sp.col + 14); c++) {
          const d = (c - sp.col) ** 2 + (r - sp.row) ** 2;
          if (d < bd && bldCanPlaceAt('yard_container', c, r).ok) { bd = d; site = [c, r]; }
        }
    }
    if (!site) return null;
    const accent = idx === 0 ? 'blue' : 'red';
    const b = placeBuilding('yard_container', site[0], site[1], 'intact', accent);
    if (!b) return null;
    b.airT = performance.now() / 1000 + 0.10 + 0.40 * idx;   /* 依次空投（错开起落时刻） */
    b.airDur = 2.9;
    rebuildBuildings();
    return b;
  }
"""
    new_try = """  function tryPlaceYard(sp, idx) {
    /* v3.20：不再空投基地集装箱 —— 在地图声明的「建造场展开点」直接放置已展开的建造场（4×4，无 airT / 无 unfoldT / 无降落伞） */
    let site = null;
    if (bldCanPlaceAt('construction_yard', sp.col, sp.row).ok) site = [sp.col, sp.row];
    else {
      let bd = Infinity;
      for (let r = Math.max(0, sp.row - 14); r <= Math.min(MAP_ROWS - 4, sp.row + 14); r++)
        for (let c = Math.max(0, sp.col - 14); c <= Math.min(MAP_COLS - 4, sp.col + 14); c++) {
          const d = (c - sp.col) ** 2 + (r - sp.row) ** 2;
          if (d < bd && bldCanPlaceAt('construction_yard', c, r).ok) { bd = d; site = [c, r]; }
        }
    }
    if (!site) return null;
    const accent = idx === 0 ? 'blue' : 'red';
    const b = placeBuilding('construction_yard', site[0], site[1], 'intact', accent);
    if (!b) return null;
    delete b.airT; delete b.unfoldT; delete b.printT;
    b._unfolded = (b._unfolded || 0) + 1;
    rebuildBuildings();
    return b;
  }
"""
    rep(old_try, new_try, "v320-tryPlaceYard")

    old_sg = """  /* 开局 / 重开：清空 → 每个出生点空投一只基地集装箱（只落地，不展开；选中按 D 展开）→ 迷雾 ---------------- */
  function startGame(opt) {
    const o = opt || {};
    if (o.players) PLAYERS = Math.max(1, Math.min(8, o.players | 0));
    _clearRaw();
    if (bldBuildMode) cancelBuildMode();
    if (bldDemolishMode) setDemolishMode(false, true);
    FOG.ready = true; FOG.reset();
    let spawns = o.spawns;
    if (!spawns || !spawns.length) spawns = findSpawns(PLAYERS).map((p) => ({ col: p[0], row: p[1] }));
    spawns = spawns.map((sp) => (Array.isArray(sp) ? { col: sp[0] | 0, row: sp[1] | 0 } : { col: sp.col | 0, row: sp.row | 0 }))
      .filter((sp) => sp.col >= 0 && sp.row >= 0 && sp.col <= MAP_COLS - 4 && sp.row <= MAP_ROWS - 4);
    if (!spawns.length) spawns = findSpawns(Math.max(2, PLAYERS)).map((p) => ({ col: p[0], row: p[1] }));
    MAP.spawns = spawns;
    const placed = [];
    spawns.forEach((sp, i) => { const b = tryPlaceSpawn(sp, i); if (b) placed.push(b); });
    const s0 = placed.length ? { col: placed[0].col, row: placed[0].row } : spawns[0];
    bldBaseSite.col = s0.col; bldBaseSite.row = s0.row; bldBaseSite.cols = 4; bldBaseSite.rows = 4;
    FOG.recompute();
    if (o.focus !== false) focusSpawn(s0);
    setStatus(`AIRDROPPING · ${placed.length}P SPAWN · 落地后选中集装箱按 D 展开`);
    return placed;
  }
"""
    new_sg = """  /* 开局 / 重开（v3.20）：清空 → 按地图声明的「建造场展开点」直接展开建造场（无空投）→ 迷雾 ----------------
   *   o.yards: [[col,row], …] 建造场 4×4 左上角格（地图文件字段 yards；缺省 / 旧地图 → 回退到出生点 spawns）
   *   yards[0] = 玩家（蓝）；其余 = 红方（多出生点地图照旧各有 1 座建造场） */
  function startGame(opt) {
    const o = opt || {};
    if (o.players) PLAYERS = Math.max(1, Math.min(8, o.players | 0));
    _clearRaw();
    if (bldBuildMode) cancelBuildMode();
    if (bldDemolishMode) setDemolishMode(false, true);
    FOG.ready = true; FOG.reset();
    let spawns = o.spawns;
    if (!spawns || !spawns.length) spawns = findSpawns(PLAYERS).map((p) => ({ col: p[0], row: p[1] }));
    spawns = spawns.map((sp) => (Array.isArray(sp) ? { col: sp[0] | 0, row: sp[1] | 0 } : { col: sp.col | 0, row: sp.row | 0 }))
      .filter((sp) => sp.col >= 0 && sp.row >= 0 && sp.col <= MAP_COLS - 4 && sp.row <= MAP_ROWS - 4);
    if (!spawns.length) spawns = findSpawns(Math.max(2, PLAYERS)).map((p) => ({ col: p[0], row: p[1] }));
    MAP.spawns = spawns;
    let yards = Array.isArray(o.yards) ? o.yards : [];
    yards = yards.map((y) => (Array.isArray(y) ? { col: y[0] | 0, row: y[1] | 0 } : { col: y.col | 0, row: y.row | 0 }))
      .filter((y) => y.col >= 0 && y.row >= 0 && y.col <= MAP_COLS - 4 && y.row <= MAP_ROWS - 4);
    const declared = yards.length > 0;
    if (!declared) yards = spawns.map((sp) => ({ col: sp.col, row: sp.row }));
    const placed = [];
    yards.forEach((sp, i) => { const b = tryPlaceYard(sp, i); if (b) placed.push(b); });
    if (placed.length < spawns.length) {                    /* 声明点不足 / 部分落不下 → 余下按出生点补齐 */
      for (let i = placed.length; i < spawns.length; i++) { const b = tryPlaceYard(spawns[i], i); if (b) placed.push(b); }
    }
    MAP.yards = placed.length ? placed.map((b) => [b.col, b.row]) : yards.map((y) => [y.col, y.row]);
    const s0 = placed.length ? { col: placed[0].col, row: placed[0].row } : (yards[0] || spawns[0]);
    bldBaseSite.col = s0.col; bldBaseSite.row = s0.row; bldBaseSite.cols = 4; bldBaseSite.rows = 4;
    FOG.recompute();
    if (o.focus !== false) focusSpawn(s0);
    setStatus(`YARD DEPLOYED · ${placed.length}P SPAWN · 建造场已在地图声明点直接展开（${declared ? 'yards' : 'spawns 回退'}）`);
    return placed;
  }
"""
    rep(old_sg, new_sg, "v320-startGame")

    rep("    const placed = startGame({ seed, players: o.players || PLAYERS, spawns: o.spawns });",
        "    const placed = startGame({ seed, players: o.players || PLAYERS, spawns: o.spawns, yards: o.yards });",
        "v320-newMap-yards")

    rep("""      spawns: (MAP.spawns || []).map((sp) => [sp.col, sp.row]),
      terrain:""",
        """      spawns: (MAP.spawns || []).map((sp) => [sp.col, sp.row]),
      yards: ((MAP.yards && MAP.yards.length) ? MAP.yards : (MAP.spawns || []).map((sp) => [sp.col, sp.row])).map((y) => [y[0], y[1]]),   /* v3.20：建造场展开点（缺省 = 出生点，旧版读取回退） */
      terrain:""",
        "v320-export-yards")

    rep("""    const sp0 = Array.isArray(j.spawns) ? j.spawns : null;
""",
        """    const sp0 = Array.isArray(j.spawns) ? j.spawns : null;
    const yd0 = Array.isArray(j.yards) ? j.yards : null;   /* v3.20：地图文件声明的建造场展开点（旧地图无此字段 → null → 回退到出生点） */
""",
        "v320-import-yards0")

    rep("      const placed = startGame({ seed: MAP_SEED, players, spawns: sp0 });",
        "      const placed = startGame({ seed: MAP_SEED, players, spawns: sp0, yards: yd0 });",
        "v320-import-startGame")
    rep("      const r = newMap({ seed: j.seed | 0, players, spawns: sp0 });",
        "      const r = newMap({ seed: j.seed | 0, players, spawns: sp0, yards: yd0 });",
        "v320-import-newMap")

    rep("  /* ---------------- 8) 首次进入：按出生点空投开局 ---------------- */",
        "  /* ---------------- 8) 首次进入：按地图声明的建造场点直接展开开局（v3.20：无空投） ---------------- */",
        "v320-init-comment")

    # 顶栏按钮提示文案
    rep("'<button id=\"ac-new\" class=\"ac-btn hot\" title=\"重新开局：按出生点空投基地集装箱（落地后选中集装箱按 D 展开）\">⟲ 重开</button>' +",
        "'<button id=\"ac-new\" class=\"ac-btn hot\" title=\"重新开局：按地图声明的建造场展开点直接展开建造场（v3.20 起不再空投）\">⟲ 重开</button>' +",
        "v320-ac-new-title")
    rep("'<button id=\"ac-map\" class=\"ac-btn mapb\" title=\"随机生成一张新地图（新地形 + n 个出生点，出生点即空投基地集装箱的位置）\">🗺 新地图</button>' +",
        "'<button id=\"ac-map\" class=\"ac-btn mapb\" title=\"随机生成一张新地图（新地形 + n 个出生点 = 建造场展开点 yards；导出地图时写入 yards 字段）\">🗺 新地图</button>' +",
        "v320-ac-map-title")

    # =====================================================================================
    # B) ② 运输车「攻击」集装箱 = 装载 / D 卸货部署 —— base pointerdown 挂钩 + D 键 + 浮动按钮 + drawHpBars
    # =====================================================================================
    old_pd = """  const b = pickBuildingAt(e.clientX, e.clientY);
  if (b) {
    e.preventDefault();
    if (bldDemolishMode) { removeBuilding(b.uid); bldHoverUid = null; return; }
    bldSelectedUid = b.uid;
    bldHoverTile = { c: b.col, r: b.row };
    updateTargetReadout(bldHoverTile);
    bldSetTargetRows(b, bldHoverTile, null);
    setStatus(`${v39IsUnit(b.type) ? 'VEHICLE' : 'BUILDING'} · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开' : ''}${(b.type === 'printer_factory' && b.printT == null && b.state === 'intact' && b.airT == null && b.unfoldT == null) ? ' · T 打印运输车' : ''}`);
  }
"""
    new_pd = """  const b = pickBuildingAt(e.clientX, e.clientY);
  if (b) {
    e.preventDefault();
    if (bldDemolishMode) { removeBuilding(b.uid); bldHoverUid = null; return; }
    /* v3.20：① 已选中的可部署对象再点自身 = 部署（D）：折叠集装箱 → 展开；载货运输车 → 卸货部署
              ② 已选中运输车时点集装箱 / 已展开建造场 = 「攻击」装载（实现见 window.__V320.onBldClick） */
    if (window.__V320) { window.__V320._swallow(false); if (window.__V320.onBldClick(b)) { bldHoverUid = b.uid; return; } }   /* v3.20 吞掉本次 pointerup 的 handleClickSel（装载/部署已处理，别把选中清掉） */
    bldSelectedUid = b.uid;
    bldHoverTile = { c: b.col, r: b.row };
    updateTargetReadout(bldHoverTile);
    bldSetTargetRows(b, bldHoverTile, null);
    setStatus(`${v39IsUnit(b.type) ? 'VEHICLE' : 'BUILDING'} · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(b.cargo ? ' · 载货 ' + (BLD_SHORT[b.cargo.type] || b.cargo.type) + ' · D 卸货部署（再点自身 = 部署）' : '')}${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开（再点自身 = 部署）' : ''}${(b.type === 'printer_factory' && b.printT == null && b.state === 'intact' && b.airT == null && b.unfoldT == null) ? ' · T 打印运输车' : ''}`);
  }
"""
    rep(old_pd, new_pd, "v320-bld-pointerdown")

    old_d = """    if (e.key !== 'd' && e.key !== 'D') return;
    const b = BUILDINGS.find((q) => q.uid === bldSelectedUid);
    if (!b) return;
    if (tryUnfold(b)) e.preventDefault();
"""
    new_d = """    if (e.key !== 'd' && e.key !== 'D') return;
    const b = BUILDINGS.find((q) => q.uid === bldSelectedUid);
    if (!b) return;
    if (window.__V320 && window.__V320.onDKey(b)) { e.preventDefault(); return; }   /* v3.20：载货运输车 → D 卸货部署 */
    if (tryUnfold(b)) e.preventDefault();
"""
    rep(old_d, new_d, "v320-Dkey")

    rep("  ub.addEventListener('click', (e) => { e.preventDefault(); const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) tryUnfold(b); });",
        "  ub.addEventListener('click', (e) => { e.preventDefault(); const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) { if (window.__V320 && window.__V320.onDKey(b)) return; tryUnfold(b); } });",
        "v320-ub-click")

    # 注意：基座 drawHpBars 的 hp-canvas 已被 v3.12 停用（display:none）；真正可见的血条层是 unit-fx-canvas 上的 drawBldHpV312
    rep("""      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      const s = bldScreenOf(b);
      if (!sp || !s) continue;
      watchHp(b, now);
      const selected = (b.uid === bldSelectedUid);
""",
        """      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      const s = bldScreenOf(b);
      if (!sp || !s) continue;
      if (b.cargo && window.__V320) window.__V320.drawCargo(ctx, b, s, vr, b.uid === bldSelectedUid);   /* v3.20：载货运输车 → 车上叠画折叠集装箱（unit-fx-canvas：与可见血条同层） */
      watchHp(b, now);
      const selected = (b.uid === bldSelectedUid);
""",
        "v320-draw-cargo-call")

    rep("""      if (b.uid === bldSelectedUid && canUnfold(b)) selCan = b;
    }
    ub.style.display = selCan ? 'block' : 'none';
  }
""",
        """      if (b.uid === bldSelectedUid && canUnfold(b)) selCan = b;
    }
    /* v3.20：选中的载货运输车 → 同一个浮动按钮显示「D · 卸货部署」 */
    const _selB20 = (bldSelectedUid != null) ? BUILDINGS.find((q) => q.uid === bldSelectedUid) : null;
    const _cargoSel20 = !!(_selB20 && _selB20.type === 'transport' && _selB20.cargo && _selB20.airT == null && _selB20.unfoldT == null);
    ub.textContent = _cargoSel20 ? 'D · 卸货部署' : 'D · 展开集装箱';
    ub.style.display = (selCan || _cargoSel20) ? 'block' : 'none';
  }
""",
        "v320-ub-display")

    # __UNITS.buildings() 带上 cargo / moving（自检用）
    rep("unit: v39IsUnit(b.type), container: v39IsContainer(b.type), printing: b.printT != null }));",
        "unit: v39IsUnit(b.type), container: v39IsContainer(b.type), printing: b.printT != null, cargo: (b.cargo ? b.cargo.type : null), moving: !!b._mv }));",
        "v320-U-buildings-cargo")

    # 侧栏文案：运输车可装载
    rep("    if (b) b.textContent = `运输车（选中打印厂按 T，82 帧逐层打印）+ ${ROSTER.length} 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造。`;",
        "    if (b) b.textContent = `运输车（选中打印厂按 T，82 帧逐层打印）+ ${ROSTER.length} 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造。v3.20：运输车可「攻击」集装箱 = 装上车（选中运输车 → 左键点集装箱/建造场），按 D 或再点自身 = 卸货部署。`;",
        "v320-vehicle-desc-default")
    rep("      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：选中完好的 3D 打印厂按 T 逐层打印（82 帧）；9 台已设计载具：点单位卡下单，由 3D 打印厂逐层打印后从前坪出场。不可直接购买；折叠集装箱在「建筑」页签。' },",
        "      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：选中完好的 3D 打印厂按 T 逐层打印（82 帧）；9 台已设计载具：点单位卡下单，由 3D 打印厂逐层打印后从前坪出场。不可直接购买；折叠集装箱在「建筑」页签。v3.20：选中运输车 → 左键点集装箱/建造场 = 装载（车上叠画折叠集装箱），按 D 或再点自身 = 卸货部署；已展开建造场被装走后卸下即恢复展开态。' },",
        "v320-vehicle-desc-sidebar")

    # =====================================================================================
    # C) ④ 左键框选 = 地图平面矩形 → 屏幕平行四边形 / 菱形
    # =====================================================================================
    old_marq = """  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.pointerType === 'touch') return;
    if (bldBuildMode || bldDemolishMode) return;
    MARQ = { x0: e.clientX, y0: e.clientY, x1: e.clientX, y1: e.clientY, drag: false, add: !!e.shiftKey, pid: e.pointerId };
    try { renderer.domElement.setPointerCapture(e.pointerId); } catch (err) {}
  });
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (!MARQ || e.pointerId !== MARQ.pid) return;
    MARQ.x1 = e.clientX; MARQ.y1 = e.clientY;
    if (!MARQ.drag && Math.hypot(MARQ.x1 - MARQ.x0, MARQ.y1 - MARQ.y0) > DRAG_THRESH) MARQ.drag = true;
  });
"""
    new_marq = """  /* v3.20：框选 = 地图平面（地面 y=0）上的轴对齐矩形：按下点 / 当前点经相机射线投到地面 → 世界 XZ 矩形
     → 四角 project(camera) 回屏幕成平行四边形 / 菱形（等距 2:1 视角下即菱形；相机平移 / 缩放后仍成立，投影由 camera 矩阵决定） */
  const _mqV = new THREE.Vector3();
  function clientToGround(cx, cy) {
    const r = renderer.domElement.getBoundingClientRect();
    _ndc.x = ((cx - r.left) / r.width) * 2 - 1;
    _ndc.y = -((cy - r.top) / r.height) * 2 + 1;
    _ray.setFromCamera(_ndc, camera);
    const o = _ray.ray.origin, d = _ray.ray.direction;
    if (Math.abs(d.y) < 1e-6) return null;
    const t = -o.y / d.y; if (!(t > 0)) return null;
    const gx = o.x + d.x * t, gz = o.z + d.z * t;
    return { x: Math.max(-HALF_W - 24, Math.min(MAP_COLS - HALF_W + 24, gx)), z: Math.max(-HALF_D - 24, Math.min(MAP_ROWS - HALF_D + 24, gz)) };
  }
  function groundToClient(gx, gz) {
    const r = renderer.domElement.getBoundingClientRect();
    _mqV.set(gx, 0, gz).project(camera);
    return { x: r.left + (_mqV.x * 0.5 + 0.5) * r.width, y: r.top + (-_mqV.y * 0.5 + 0.5) * r.height };
  }
  function marqueeWorldRect(m) {
    const a = m && m.g0, b = m && m.g1; if (!a || !b) return null;
    return { x0: Math.min(a.x, b.x), x1: Math.max(a.x, b.x), z0: Math.min(a.z, b.z), z1: Math.max(a.z, b.z) };
  }
  function marqueeCorners(m) {
    const r = marqueeWorldRect(m); if (!r) return null;
    return [groundToClient(r.x0, r.z0), groundToClient(r.x1, r.z0), groundToClient(r.x1, r.z1), groundToClient(r.x0, r.z1)];
  }
  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.pointerType === 'touch') return;
    if (bldBuildMode || bldDemolishMode) return;
    const g = clientToGround(e.clientX, e.clientY);
    MARQ = { x0: e.clientX, y0: e.clientY, x1: e.clientX, y1: e.clientY, g0: g, g1: g, drag: false, add: !!e.shiftKey, pid: e.pointerId };
    try { renderer.domElement.setPointerCapture(e.pointerId); } catch (err) {}
  });
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (!MARQ || e.pointerId !== MARQ.pid) return;
    MARQ.x1 = e.clientX; MARQ.y1 = e.clientY;
    if (!MARQ.g0) MARQ.g0 = clientToGround(MARQ.x0, MARQ.y0);
    MARQ.g1 = clientToGround(e.clientX, e.clientY);
    if (!MARQ.drag && Math.hypot(MARQ.x1 - MARQ.x0, MARQ.y1 - MARQ.y0) > DRAG_THRESH) MARQ.drag = true;
  });
"""
    rep(old_marq, new_marq, "v320-marq-pointer")

    old_in = """  function unitInMarquee(u, r) {
    const s = unitScreenOf(u); if (!s) return false;
    const ix = Math.max(0, Math.min(s.x + s.w, r.x1) - Math.max(s.x, r.x0));
    const iy = Math.max(0, Math.min(s.y + s.h, r.y1) - Math.max(s.y, r.y0));
    const inter = ix * iy, area = Math.max(1, s.w * s.h);
    return inter / area >= 0.30 || (s.cx >= r.x0 && s.cx <= r.x1 && s.cy >= r.y0 && s.cy <= r.y1);
  }
  function finishMarquee(m) {
    const r = { x0: Math.min(m.x0, m.x1), y0: Math.min(m.y0, m.y1), x1: Math.max(m.x0, m.x1), y1: Math.max(m.y0, m.y1) };
    const hits = [];
    for (const u of UNITS) if (fogVisible(u.col, u.row) && unitInMarquee(u, r)) hits.push(u);
"""
    new_in = """  /* v3.20：命中判定同样在地图平面（世界 XZ）里做：单位占 1×1 格 = [col−HALF_W, col+1−HALF_W] × [row−HALF_D, row+1−HALF_D] */
  function unitInMarquee(u, r) {
    if (!r) return false;
    const x0 = u.col - HALF_W, x1 = x0 + 1, z0 = u.row - HALF_D, z1 = z0 + 1;
    const cx = x0 + 0.5, cz = z0 + 0.5;
    if (cx >= r.x0 && cx <= r.x1 && cz >= r.z0 && cz <= r.z1) return true;
    const ix = Math.max(0, Math.min(x1, r.x1) - Math.max(x0, r.x0));
    const iz = Math.max(0, Math.min(z1, r.z1) - Math.max(z0, r.z0));
    return ix * iz >= 0.30;
  }
  function finishMarquee(m) {
    const r = marqueeWorldRect(m);
    const hits = [];
    if (r) for (const u of UNITS) if (fogVisible(u.col, u.row) && unitInMarquee(u, r)) hits.push(u);
"""
    rep(old_in, new_in, "v320-unitInMarquee")

    old_8c = """    /* 8c) 框选矩形（左键长按拖拽中） */
    if (MARQ && MARQ.drag) {
      const mx0 = Math.min(MARQ.x0, MARQ.x1) - vr.left, my0 = Math.min(MARQ.y0, MARQ.y1) - vr.top;
      const mw = Math.abs(MARQ.x1 - MARQ.x0), mh = Math.abs(MARQ.y1 - MARQ.y0);
      uxCtx.fillStyle = 'rgba(92,206,255,0.10)'; uxCtx.fillRect(mx0, my0, mw, mh);
      uxCtx.strokeStyle = 'rgba(150,232,255,0.92)'; uxCtx.lineWidth = 1.2; uxCtx.setLineDash([6, 4]);
      uxCtx.strokeRect(Math.round(mx0) + 0.5, Math.round(my0) + 0.5, Math.round(mw), Math.round(mh)); uxCtx.setLineDash([]);
      const L = Math.min(12, mw * 0.25, mh * 0.25);
      uxCtx.strokeStyle = '#e9fbff'; uxCtx.lineWidth = 1.8; uxCtx.beginPath();
      for (const [ox, oy, sx, sy] of [[mx0, my0, 1, 1], [mx0 + mw, my0, -1, 1], [mx0 + mw, my0 + mh, -1, -1], [mx0, my0 + mh, 1, -1]]) { uxCtx.moveTo(ox + sx * L, oy); uxCtx.lineTo(ox, oy); uxCtx.lineTo(ox, oy + sy * L); }
      uxCtx.stroke();
      const r = { x0: Math.min(MARQ.x0, MARQ.x1), y0: Math.min(MARQ.y0, MARQ.y1), x1: Math.max(MARQ.x0, MARQ.x1), y1: Math.max(MARQ.y0, MARQ.y1) };
      let n = 0; for (const u of UNITS) if (fogVisible(u.col, u.row) && unitInMarquee(u, r)) n++;
      const txt = `框选 ${n} 台载具` + (MARQ.add ? ' · 加选' : '');
      uxCtx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; uxCtx.textAlign = 'left'; uxCtx.textBaseline = 'alphabetic';
      const tw = uxCtx.measureText(txt).width + 10;
      uxCtx.fillStyle = 'rgba(4,14,20,0.82)'; uxCtx.fillRect(Math.round(mx0) + 4, Math.round(my0) - 16, tw, 14);
      uxCtx.fillStyle = '#c9f2ff'; uxCtx.fillText(txt, Math.round(mx0) + 9, Math.round(my0) - 5);
    }
"""
    new_8c = """    /* 8c) 框选（v3.20）：地图平面矩形四角投影 → 屏幕平行四边形 / 菱形（半透明填充 + 虚线边 + 四角高亮 + 计数） */
    if (MARQ && MARQ.drag) {
      const cc = marqueeCorners(MARQ);
      if (cc) {
        const pts = cc.map((q) => [q.x - vr.left, q.y - vr.top]);
        uxCtx.beginPath(); uxCtx.moveTo(pts[0][0], pts[0][1]);
        for (let k = 1; k < 4; k++) uxCtx.lineTo(pts[k][0], pts[k][1]);
        uxCtx.closePath();
        uxCtx.fillStyle = 'rgba(92,206,255,0.12)'; uxCtx.fill();
        uxCtx.strokeStyle = 'rgba(150,232,255,0.92)'; uxCtx.lineWidth = 1.2; uxCtx.setLineDash([6, 4]);
        uxCtx.stroke(); uxCtx.setLineDash([]);
        uxCtx.strokeStyle = '#e9fbff'; uxCtx.lineWidth = 1.8; uxCtx.beginPath();
        for (let k = 0; k < 4; k++) {
          const a = pts[(k + 3) % 4], b0 = pts[k], c2 = pts[(k + 1) % 4];
          const l1 = Math.hypot(b0[0] - a[0], b0[1] - a[1]) || 1, l2 = Math.hypot(c2[0] - b0[0], c2[1] - b0[1]) || 1;
          const L1 = Math.min(12, l1 * 0.30), L2 = Math.min(12, l2 * 0.30);
          uxCtx.moveTo(b0[0] + (a[0] - b0[0]) / l1 * L1, b0[1] + (a[1] - b0[1]) / l1 * L1);
          uxCtx.lineTo(b0[0], b0[1]);
          uxCtx.lineTo(b0[0] + (c2[0] - b0[0]) / l2 * L2, b0[1] + (c2[1] - b0[1]) / l2 * L2);
        }
        uxCtx.stroke();
        let top = 0; for (let k = 1; k < 4; k++) if (pts[k][1] < pts[top][1]) top = k;
        const r = marqueeWorldRect(MARQ);
        let n = 0; if (r) for (const u of UNITS) if (fogVisible(u.col, u.row) && unitInMarquee(u, r)) n++;
        const txt = `框选 ${n} 台载具` + (MARQ.add ? ' · 加选' : '');
        uxCtx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; uxCtx.textAlign = 'left'; uxCtx.textBaseline = 'alphabetic';
        const tw = uxCtx.measureText(txt).width + 10;
        const lx = Math.max(4, Math.min(vw - tw - 4, Math.round(pts[top][0]) + 4)), ly = Math.max(16, Math.round(pts[top][1]) - 6);
        uxCtx.fillStyle = 'rgba(4,14,20,0.82)'; uxCtx.fillRect(lx, ly - 12, tw, 14);
        uxCtx.fillStyle = '#c9f2ff'; uxCtx.fillText(txt, lx + 5, ly - 1);
      }
    }
"""
    rep(old_8c, new_8c, "v320-overlay-8c")

    rep("""      if (had) setStatus('SELECTION CLEARED · 已取消选中');
    }
  }
""",
        """      if (had) setStatus('SELECTION CLEARED · 已取消选中');
    }
    try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (err) {}
  }
""",
        "v320-handleClickSel-refresh")
    rep("""  function handleClickSel(e) {
    if (bldBuildMode || bldDemolishMode) return;
""",
        """  function handleClickSel(e) {
    if (window.__V320 && window.__V320._swallow()) { window.__V320._swallow(false); return; }   /* v3.20：装载/部署点击已由 onBldClick 处理，别再把选中清掉 */
    if (bldBuildMode || bldDemolishMode) return;
""",
        "v320-handleClickSel-swallow")

    rep("""    glows: () => UNITS.map((u) => (u._glow == null ? 0 : Math.round(u._glow * 1000) / 1000)),
  };
""",
        """    glows: () => UNITS.map((u) => (u._glow == null ? 0 : Math.round(u._glow * 1000) / 1000)),
    /* v3.20：框选（地图平面矩形 → 屏幕平行四边形）调试 / 自检快照 */
    marquee: () => {
      if (!MARQ) return null;
      const r = marqueeWorldRect(MARQ), cc = marqueeCorners(MARQ);
      return {
        drag: !!MARQ.drag, add: !!MARQ.add, rect: r || null, corners: cc ? cc.map((q) => [q.x, q.y]) : null,
        live: r ? UNITS.filter((u) => fogVisible(u.col, u.row) && unitInMarquee(u, r)).map((u) => u.uid) : [],
      };
    },
    clientToGround: (x, y) => clientToGround(x, y),
    groundToClient: (x, z) => groundToClient(x, z),
  };
""",
        "v320-PRINT-marquee")

    # =====================================================================================
    # D) ③ 部署光标：pickName 插入 deploy 分支 + JS FALLBACK + state 暴露
    # =====================================================================================
    rep("""    if (S.onCanvas) {
      if (bldBuildMode) return (bldGhostState && bldGhostState.ok === false) ? 'place-bad' : 'place';
      if (bldDemolishMode) return 'demolish';
      if (S.hover) return 'select';
    }
""",
        """    if (S.onCanvas) {
      if (bldBuildMode) return (bldGhostState && bldGhostState.ok === false) ? 'place-bad' : 'place';
      if (bldDemolishMode) return 'demolish';
      /* v3.20：选中的可部署对象（载货运输车 / 可展开折叠集装箱）→ 悬停其自身显示部署光标（再点自身 = D） */
      if (S.hover && window.__V320 && window.__V320.deployCursorFor(S.hover)) return 'deploy';
      if (S.hover) return 'select';
    }
""",
        "v320-pickName-deploy")

    rep("'demolish': 'crosshair', 'area': 'crosshair', 'link': 'pointer', 'wait': 'wait' };\n  const cv = renderer.domElement;",
        "'demolish': 'crosshair', 'area': 'crosshair', 'link': 'pointer', 'wait': 'wait', 'deploy': 'pointer' };\n  const cv = renderer.domElement;",
        "v320-cursor-FALLBACK-js")

    rep("      lDrag: S.lDrag, edge: edgeMask(S.x, S.y), hover: S.hover,",
        "      lDrag: S.lDrag, edge: edgeMask(S.x, S.y), hover: S.hover,\n      deploy: !!(S.hover && window.__V320 && window.__V320.deployCursorFor && window.__V320.deployCursorFor(S.hover)),",
        "v320-cursor-state-deploy")

    # =====================================================================================
    # E) 追加 v3.20 模块（运输车装载 / 卸货部署 / 车上传画 / 光标判定）
    # =====================================================================================
    module = r"""
/* =====================================================================
 * UNITS v3.20 · 运输车「攻击」集装箱 = 装载 / D 卸货部署 / 车上折叠箱叠画 / 部署光标判定（tools/units_v320_patch.py）
 *   - 运输车 = BUILDINGS 里的 transport（3D 打印厂打印下线的「载具单位」）；集装箱 / 已展开建造场 = 可装载货物（cargo）
 *   - 选中运输车 → 左键点可装载建筑 = 「攻击」装载：BFS 逐格驶近 → 装上车（b.cargo = {type,state,accent,hp,maxHp}）→ 目标从地图移除
 *   - 载货运输车 按 D / 再点自身 = 卸货部署：折叠集装箱 → 卸下 + 播放展开动画；已展开建造场 → 卸下即恢复展开态
 *   - 载货外观：drawCargo 在 hp-canvas 上把折叠集装箱精灵叠画在车上（+选中时「载货 · xx」标签）
 *   - 暴露 window.__V320 供自检 / 光标系统调用
 * ===================================================================== */
(() => {
  'use strict';
  const CT = { construction_yard: 'yard_container', printer_factory: 'printer_container', fusion_plant: 'fusion_container', confinement_ring: 'ring_container', antimatter_plant: 'antimatter_container', coilcannon: 'coilcannon_container' };
  const UNFOLD_TO = { yard_container: 'construction_yard', printer_container: 'printer_factory', fusion_container: 'fusion_plant', ring_container: 'confinement_ring', antimatter_container: 'antimatter_plant', coilcannon_container: 'coilcannon' };
  const STEP_DUR = 0.085;                 /* 运输车行驶：每格耗时（s） */
  const nowSec = () => (window.__UNITS && typeof window.__UNITS.holdClock === 'function') ? window.__UNITS.holdClock() : performance.now() / 1000;

  const bldByUid = (uid) => BUILDINGS.find((q) => q.uid === uid) || null;
  const isTruck = (b) => !!(b && b.type === 'transport');
  const defOf = (t) => BLD_TYPES[t] || null;
  const shortOf = (t) => (BLD_SHORT && BLD_SHORT[t]) || (defOf(t) ? defOf(t).nameZh : String(t));
  function containerOf(type) { return CT[type] || (UNFOLD_TO[type] ? type : null); }     /* 该建筑对应的折叠集装箱形态（可装载 ⇔ 非 null） */
  function isLoadableBld(b) {
    if (!b || isTruck(b) || b.type === 'transport') return null;
    return containerOf(b.type);
  }
  function canUnfoldB(b) {
    const seq = window.__UNITS && window.__UNITS.seq;
    return !!(b && seq && seq[b.type] && seq[b.type].unfold && b.unfoldT == null && b.airT == null && !b.printJob);
  }
  function unitCells() {
    try { const U = (window.__PRINT && window.__PRINT.units) ? window.__PRINT.units() : []; return U.map((u) => u.col + ',' + u.row); } catch (e) { return []; }
  }
  function walkOK(c, r, uCells) {
    if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return false;
    const i = r * MAP_COLS + c, m = MAP.mat[i];
    if (m === MAT.VOID || m === MAT.WATER) return false;
    if (MAP.slope[i] || MAP.pond[i]) return false;
    if (bldGetBuildingAtCell(c, r)) return false;
    if (uCells) for (let k = 0; k < uCells.length; k++) if (uCells[k] === (c + ',' + r)) return false;
    return true;
  }
  function ringGoals(b) {
    const out = [], c0 = b.col, r0 = b.row, w = b.size[0], h = b.size[1];
    for (let c = c0 - 1; c <= c0 + w; c++) { out.push([c, r0 - 1]); out.push([c, r0 + h]); }
    for (let r = r0; r < r0 + h; r++) { out.push([c0 - 1, r]); out.push([c0 + w, r]); }
    return out;
  }
  function bfsPath(sc, sr, goals, uCells) {
    if (!goals.length) return null;
    const W = MAP_COLS, H = MAP_ROWS, N = W * H;
    const prev = new Int32Array(N).fill(-2);
    const q = new Int32Array(N); let qh = 0, qt = 0;
    const si = sr * W + sc; prev[si] = -1; q[qt++] = si;
    const gset = new Set(goals.map((g) => g[1] * W + g[0]));
    let found = -1;
    while (qh < qt) {
      const cur = q[qh++];
      if (gset.has(cur)) { found = cur; break; }
      const cc = cur % W, rr = (cur - cc) / W;
      for (const d of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nc = cc + d[0], nr = rr + d[1];
        if (nc < 0 || nr < 0 || nc >= W || nr >= H) continue;
        const ni = nr * W + nc;
        if (prev[ni] !== -2) continue;
        if (ni !== si && !walkOK(nc, nr, uCells)) continue;
        prev[ni] = cur; q[qt++] = ni;
      }
    }
    if (found < 0) return null;
    const path = [];
    for (let c2 = found; c2 !== si; c2 = prev[c2]) { const cc = c2 % W; path.push([cc, (c2 - cc) / W]); }
    path.reverse();
    return path;
  }
  function lvlAt(c, r) { const i = r * MAP_COLS + c; return (MAP.lvl && MAP.lvl[i] != null) ? MAP.lvl[i] : 0; }

  /* ---------- 装载 ---------- */
  function doLoad(truck, b) {
    const cg = { type: b.type, state: b.state, accent: b.accent, hp: b.hp, maxHp: b.maxHp, _unfolded: b._unfolded || 0 };
    const nm = b.nameZh || shortOf(b.type);
    const wasSel = (bldSelectedUid === b.uid);
    removeBuilding(b.uid);
    truck.cargo = cg;
    delete truck.task; delete truck._mv;
    if (wasSel) bldSelectedUid = truck.uid;
    rebuildBuildings();
    setStatus(`LOADED ✓ 运输车 @ ${truck.col},${truck.row} 已装载 ${nm} · 按 D 或再点自身 = 卸货部署`);
    try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
    return { ok: true, truck: truck.uid, cargo: cg.type, col: truck.col, row: truck.row };
  }
  function orderLoad(truck, b) {
    if (!isTruck(truck)) return { ok: false, reason: 'NOT TRUCK' };
    if (truck.airT != null || truck.unfoldT != null) return { ok: false, reason: 'BUSY' };
    if (truck.cargo) { setStatus(`TRUCK BUSY · 运输车已载货（${shortOf(truck.cargo.type)}）· 不能再装第二个 · 按 D 卸货部署`); return { ok: false, reason: 'ALREADY LOADED' }; }
    if (truck._mv || truck.task) { setStatus('TRUCK BUSY · 运输车正在行驶中'); return { ok: false, reason: 'MOVING' }; }
    if (!b || !isLoadableBld(b)) return { ok: false, reason: 'NOT CARGO' };
    if (b.accent === 'red') { setStatus(`LOAD DENIED · ${b.nameZh} 属于敌方，无法装载`); return { ok: false, reason: 'ENEMY' }; }
    if (b.airT != null || b.unfoldT != null || b.printT != null || b.printJob) { setStatus(`LOAD DENIED · ${b.nameZh} 正忙（空投/展开/打印中）`); return { ok: false, reason: 'TARGET BUSY' }; }
    const uCells = unitCells();
    const goals = ringGoals(b).filter((g) => ((g[0] === truck.col && g[1] === truck.row) || walkOK(g[0], g[1], uCells)));
    if (!goals.length) { setStatus('NO ROUTE · 集装箱四周没有可停靠的格子'); return { ok: false, reason: 'NO GOAL' }; }
    if (goals.some((g) => g[0] === truck.col && g[1] === truck.row)) {
      const r = doLoad(truck, b);
      return Object.assign({ path: [], order: 'adjacent' }, r);
    }
    const path = bfsPath(truck.col, truck.row, goals, uCells);
    if (!path || !path.length) { setStatus('NO ROUTE · 运输车无法驶近该集装箱（被地形 / 建筑阻挡）'); return { ok: false, reason: 'NO PATH' }; }
    truck.task = { kind: 'load', bldUid: b.uid, t0: nowSec() };
    truck._mv = { path: path, i: 0, next: nowSec() + STEP_DUR };
    setStatus(`ATTACK ▶ 运输车驶向 ${b.nameZh} @ ${b.col},${b.row}（${path.length} 格）→ 装车`);
    try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
    return { ok: true, order: 'move', path: path.map((p) => [p[0], p[1]]), truck: truck.uid, target: b.uid };
  }

  /* ---------- 卸货部署 ---------- */
  function findVacate(truck, c, r, w, h) {
    const uCells = unitCells();
    for (let d = 1; d <= 8; d++) {
      for (let dr = -d; dr <= d; dr++) for (let dc = -d; dc <= d; dc++) {
        if (Math.max(Math.abs(dr), Math.abs(dc)) !== d) continue;
        const cc = truck.col + dc, rr = truck.row + dr;
        if (cc >= c && cc < c + w && rr >= r && rr < r + h) continue;
        if (!walkOK(cc, rr, uCells)) continue;
        return [cc, rr];
      }
    }
    return null;
  }
  function unloadTruck(truck) {
    if (!isTruck(truck)) return { ok: false, reason: 'NOT TRUCK' };
    const cg = truck.cargo;
    if (!cg) { setStatus('NO CARGO · 运输车没有载货'); return { ok: false, reason: 'NO CARGO' }; }
    if (truck._mv || truck.task) { setStatus('TRUCK BUSY · 运输车正在行驶中'); return { ok: false, reason: 'MOVING' }; }
    const folded = UNFOLD_TO[cg.type] != null;           /* 装车时是折叠集装箱（container 才有展开目标）→ 卸下后展开；已展开建筑 → 直接恢复展开态 */
    const placeType = cg.type, finalType = folded ? UNFOLD_TO[cg.type] : cg.type;
    const tdef = defOf(placeType); if (!tdef) { setStatus('UNLOAD FAILED · 未知货物类型'); return { ok: false, reason: 'BAD CARGO' }; }
    const w = tdef.size[0], h = tdef.size[1];
    const idx0 = BUILDINGS.indexOf(truck);
    if (idx0 >= 0) BUILDINGS.splice(idx0, 1);            /* 暂离占位表：放置校验才不会把运输车自己当障碍 */
    try {
      const a0c = truck.col - Math.floor((w - 1) / 2), a0r = truck.row - Math.floor((h - 1) / 2);
      const cand = [[a0c, a0r]];
      for (let d = 1; d <= 6; d++) for (let dr = -d; dr <= d; dr++) for (let dc = -d; dc <= d; dc++) {
        if (Math.max(Math.abs(dr), Math.abs(dc)) !== d) continue;
        cand.push([a0c + dc, a0r + dr]);
      }
      let site = null, vac = null;
      for (const cr of cand) {
        const res = bldCanPlaceAt(placeType, cr[0], cr[1]);
        if (!res.ok) continue;
        const covers = truck.col >= cr[0] && truck.col < cr[0] + w && truck.row >= cr[1] && truck.row < cr[1] + h;
        let v2 = null;
        if (covers) { v2 = findVacate(truck, cr[0], cr[1], w, h); if (!v2) continue; }
        site = cr; vac = v2; break;
      }
      if (!site) {
        BUILDINGS.splice(Math.min(idx0 < 0 ? BUILDINGS.length : idx0, BUILDINGS.length), 0, truck);
        setStatus('UNLOAD BLOCKED · 卸货点被占 / 越界 / 不可建造（把运输车开到平地再按 D）');
        return { ok: false, reason: 'BLOCKED', truck: truck.uid };
      }
      const nb = placeBuilding(placeType, site[0], site[1], 'intact', 'blue');
      BUILDINGS.splice(Math.min(idx0 < 0 ? BUILDINGS.length : idx0, BUILDINGS.length), 0, truck);
      if (vac) { truck.col = vac[0]; truck.row = vac[1]; truck.level = lvlAt(vac[0], vac[1]); }
      if (!nb) { rebuildBuildings(); setStatus('UNLOAD FAILED · 无法放置'); return { ok: false, reason: 'PLACE FAILED' }; }
      truck.cargo = null;
      bldSelectedUid = nb.uid;
      if (folded) {
        rebuildBuildings();
        window.__UNITS.unfoldNow(nb.uid);
        setStatus(`UNLOADED ✓ ${nb.nameZh} @ ${nb.col},${nb.row} · 卸下并展开中 → ${shortOf(finalType)}`);
      } else {
        nb._unfolded = (nb._unfolded || 0) + 1;
        rebuildBuildings();
        setStatus(`UNLOADED ✓ ${nb.nameZh} @ ${nb.col},${nb.row} · 卸货并恢复展开态（可直接选中使用）`);
      }
      try { if (window.__CURSOR) window.__CURSOR.refresh(); } catch (e) {}
      return { ok: true, uid: nb.uid, col: nb.col, row: nb.row, type: nb.type, finalType: finalType, folded: folded, truck: truck.uid, truckMovedTo: vac ? [truck.col, truck.row] : null };
    } catch (err) {
      if (BUILDINGS.indexOf(truck) < 0 && idx0 >= 0) BUILDINGS.splice(Math.min(idx0, BUILDINGS.length), 0, truck);
      throw err;
    }
  }

  /* ---------- 点击 / 按键分派 ---------- */
  let _swallowClick = false;                            /* 本次 pointerdown 已被 v3.20 消费 → pointerup 的 handleClickSel 直接跳过 */
  function onBldClick(b) {
    if (!b) return false;
    const sel = (bldSelectedUid != null) ? bldByUid(bldSelectedUid) : null;
    if (sel && sel.uid === b.uid) {                     /* ① 再点自身 = 部署（D） */
      if (isTruck(b) && b.cargo) { _swallowClick = true; unloadTruck(b); return true; }
      if (isTruck(b)) return false;
      if (canUnfoldB(b)) { const ok = window.__UNITS.unfoldNow(b.uid); if (ok) { _swallowClick = true; setStatus(`DEPLOY ▶ ${b.nameZh} @ ${b.col},${b.row} · 原地展开中…`); } return !!ok; }
      return false;
    }
    if (sel && isTruck(sel)) {                          /* ② 已选中运输车 → 点集装箱 / 建造场 = 「攻击」装载 */
      if (!isLoadableBld(b)) return false;              /* 非集装箱系建筑（如战车工厂）照常选中 */
      _swallowClick = true;
      orderLoad(sel, b);
      return true;
    }
    return false;
  }
  function onDKey(b) {
    if (isTruck(b)) {
      if (b.cargo) { unloadTruck(b); return true; }
      setStatus('NO CARGO · 运输车没有载货（先用左键点集装箱 / 建造场装载）');
      return true;
    }
    return false;
  }
  function deployCursorFor(hover) {
    if (!hover || hover.uid == null) return false;
    if (bldBuildMode || bldDemolishMode) return false;
    const b = bldByUid(hover.uid); if (!b) return false;
    if (bldSelectedUid !== b.uid) return false;
    if (isTruck(b)) return !!(b.cargo && !b._mv && !b.task);
    return canUnfoldB(b);
  }

  /* ---------- 车上传画：折叠集装箱叠在运输车上（hp-canvas，跟随运输车位置 / 血条同一坐标系） ---------- */
  let _cargoDraws = 0;
  function drawCargo(ctx, b, s, vr, isSel) {
    if (!bldAtlasReady || !b.cargo) return;
    const ct = containerOf(b.cargo.type) || b.cargo.type;
    const sid = bldSpriteId(ct, 'intact', 'blue');
    const sp = sid ? BLD_SPR[sid] : null; if (!sp) return;
    const r = sp.atlasRect, bb = sp.localBBox || [0, 0, r[2], r[3]];
    const bw = Math.max(1, bb[2] - bb[0]), bh = Math.max(1, bb[3] - bb[1]);
    const cx = s.cx - vr.left;
    const dw = Math.max(22, s.w * 0.56), k = dw / bw, dh = bh * k;
    /* 落在车斗帆布棚顶（运输车精灵 138×134 的车棚在左上 0.08..0.65 宽 / 0.14..0.70 高）：中心 ≈ (0.38w, 0.30h) */
    const dx = s.x + s.w * 0.38 - vr.left - dw / 2, dy = s.y + s.h * 0.30 - vr.top - dh / 2;
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    ctx.shadowColor = 'rgba(0,0,0,0.60)'; ctx.shadowBlur = 4; ctx.shadowOffsetY = 2;
    ctx.drawImage(bldImg, r[0] + bb[0], r[1] + bb[1], bw, bh, dx, dy, dw, dh);
    ctx.restore();
    _cargoDraws++;
    if (isSel) {
      const lbl = `载货 · ${shortOf(b.cargo.type)}`;
      ctx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
      const tw = ctx.measureText(lbl).width + 10;
      const by = Math.round(s.y + s.h * 0.142 - vr.top - 29);      /* 叠在血条上方（血条 y = topY − 3 − 8） */
      ctx.fillStyle = 'rgba(28,18,4,0.88)'; ctx.fillRect(Math.round(cx - tw / 2), by, Math.round(tw), 14);
      ctx.fillStyle = '#ffd977'; ctx.fillText(lbl, cx, by + 11);
    }
  }

  /* ---------- 行驶 tick（主循环挂接） ---------- */
  function finishTask(truck) {
    const task = truck.task; delete truck._mv;
    if (!task) return;
    if (task.kind === 'load') {
      truck.task = null;
      const b = bldByUid(task.bldUid);
      if (!b || !isLoadableBld(b)) { setStatus('LOAD ABORTED · 目标已不存在'); rebuildBuildings(); return; }
      doLoad(truck, b);
    }
  }
  function v320Tick() {
    let moved = false;
    for (const b of BUILDINGS) {
      if (!b._mv) continue;
      const t = nowSec();
      let guard = 0;
      /* 每帧按时间追帧：低帧率（无 GPU 的 headless 只有 ~1 fps）时一帧可走多格，60 fps 时仍按 STEP_DUR 逐格 */
      while (b._mv && t >= b._mv.next && guard++ < 24) {
        const mv = b._mv;
        if (mv.i >= mv.path.length) { finishTask(b); moved = true; break; }
        const cell = mv.path[mv.i++];
        b.col = cell[0]; b.row = cell[1]; b.level = lvlAt(cell[0], cell[1]);
        mv.next = mv.next + STEP_DUR;
        moved = true;
        rebuildBuildings();
        if (mv.i >= mv.path.length) { finishTask(b); break; }
      }
    }
    return moved;
  }
  const _v320PrevAnim = animate;
  animate = function (t) { try { v320Tick(); } catch (e) { console.error('[v320]', e); } _v320PrevAnim(t); };

  window.__V320 = {
    version: '1.0.0',
    CT, UNFOLD_TO, STEP_DUR,
    trucks: () => BUILDINGS.filter((b) => b.type === 'transport').map((b) => ({
      uid: b.uid, col: b.col, row: b.row, hp: b.hp, maxHp: b.maxHp, accent: b.accent,
      cargo: b.cargo ? Object.assign({}, b.cargo) : null, moving: !!b._mv, stepsLeft: b._mv ? (b._mv.path.length - b._mv.i) : 0,
      task: b.task ? Object.assign({}, b.task) : null,
    })),
    loadables: () => BUILDINGS.filter((b) => !!isLoadableBld(b)).map((b) => ({ uid: b.uid, type: b.type, col: b.col, row: b.row, accent: b.accent, size: b.size.slice() })),
    orderLoad: (truckUid, bldUid) => { const t = bldByUid(truckUid), b = bldByUid(bldUid); if (!t || !b) return { ok: false, reason: 'NOT FOUND' }; return orderLoad(t, b); },
    unload: (truckUid) => { const t = bldByUid(truckUid); return t ? unloadTruck(t) : { ok: false, reason: 'NOT FOUND' }; },
    onBldClick: (b) => onBldClick(b),
    onDKey: (b) => onDKey(b),
    _swallow: (v) => { if (v === undefined) return _swallowClick; _swallowClick = !!v; return _swallowClick; },
    deployCursorFor: (hover) => deployCursorFor(hover),
    drawCargo: (ctx, b, s, vr, sel) => drawCargo(ctx, b, s, vr, sel),
    canUnfoldB: (b) => canUnfoldB(b),
    cargoDraws: () => _cargoDraws,
    tick: () => v320Tick(),
    status: () => (document.getElementById('ro-status') || {}).textContent || '',
  };
  /* 调试便捷入口：__V320.sel() 当前选中建筑对象 */
  Object.defineProperty(window.__V320, 'selected', { get: () => (bldSelectedUid != null ? bldByUid(bldSelectedUid) : null) });
})();

"""
    rep("\n\n</script>\n</body>\n</html>\n", module + "\n</script>\n</body>\n</html>\n", "v320-module")

    # =====================================================================================
    # F) 版本号 / 标题文案
    # =====================================================================================
    if "3.19.0" in s:
        n = s.count("3.19.0")
        assert n >= 10, n
        s = s.replace("3.19.0", "3.20.0")
    assert "3.19.0" not in s
    assert s.count("UNITS v3.20.0") >= 5 and "version: '3.20.0'" in s and "U.version = '3.20.0'" in s
    s2 = s.replace("v3.20.0 · FOLD-OUT + AIRDROP", "v3.20.0 · FOLD-OUT + DEPLOY")
    assert s.count("v3.20.0 · FOLD-OUT + AIRDROP") == 2, s.count("v3.20.0 · FOLD-OUT + AIRDROP")
    s = s2
    s = s.replace(" FR · AIRDROP`", " FR · DEPLOY + HAUL`")
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v320(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v320 patched", p)