#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.11.1 补丁：全单位上打印线（叠在 v3.10 的 7 车打印机制上；v3.11 只改素材尺度：打印厂 3×3 · 载具 1 格） —— 至今为止设计的 7 台载具全部由 3D 打印厂（printer_factory）逐层打印。

在 build_units_game.py 中 apply_v39(s)（v3.9.1：打印厂逐层打印运输车）之后调用 apply_v310(s)。
改动点（全部断言唯一命中）：
  1) 注入 <script>window.__UNIT_META__ = {...}</script> 与 <script>window.__UNIT_ATLAS_URL__ = "data:image/png;base64,..."</script>
     （build/units_game/unit_meta.json + unit_atlas.png —— 由 stack/render_unit_game_sprites.py 生成）
  2) 右栏 VEHICLE 页签默认说明文案（DESC.vehicle）改为「运输车 + 7 台载具均由 3D 打印厂制造」；
     载具页签 = 运输车卡（v3.9.1）+ 7 张坦克单位卡；v39StartPrint 在坦克打印中时拒绝接单；
     v39IsUnit 仍只认 transport（集装箱归建筑），7 台坦克是独立单位层（__PRINT）
  3) 主脚本末尾追加 initV39Units()：车辆卡列表 / 下单 / 打印中逐层显形 / 完成出厂 / 选中与血条 / 建筑避让 / __PRINT API
  4) 版本号 → v3.11.1 / 3.11.1（v3.11.1 修复：vGlow 未夹紧 + 时钟回退时出生时刻未重定基 → 载具顶边残留纯白「热亮带」）
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UG = ROOT / "build" / "units_game"

V39_JS = r"""
/* =====================================================================
 *  v3.11.1：全单位上打印线（叠加在 v3.9.1 运输车打印线之上；素材尺度：打印厂 3×3、载具 ≈1 格） —— 7 台已设计载具全部由 3D 打印厂逐层打印
 *   - 右栏「载具」页签：7 张单位卡（cameo 取自 unit_atlas；悬停/点击 → 说明框）
 *   - 点卡下单 → 蓝方空闲 printer_factory 接单；在「打印厂前坪预留格」按真实精灵高度自下而上逐层显形（热亮前沿）
 *   - 打印完成 → 原地成为可选中单位（HP 条 / 选中框 / 占格；建筑不可压单位格）
 *   - 打印中打印厂上方画进度条（%）；单位层 = 独立 InstancedMesh + 专用着色器（aReveal / aGlow）
 * ===================================================================== */
(function initV39Units() {
  'use strict';
  const META = window.__UNIT_META__;
  const ATLAS_URL = window.__UNIT_ATLAS_URL__ || '';
  if (!META || !META.units || !META.units.length || !ATLAS_URL) return;
  const ROSTER = META.units;
  const BY_KEY = {}; for (const u of ROSTER) BY_KEY[u.key] = u;

  /* ---------------- 0) 时钟 / 工具 ---------------- */
  const clockNow = () => (window.__UNITS && typeof window.__UNITS.holdClock === 'function') ? window.__UNITS.holdClock() : performance.now() / 1000;
  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const fogShade = (c, r) => (typeof window.__FOG_SHADE__ === 'function') ? window.__FOG_SHADE__({ col: c, row: r, size: [1, 1] }) : 1;
  const fogVisible = (c, r) => { const F = window.__FOG; if (!F || !F.ready || !F.state) return true; return F.state[r * MAP_COLS + c] === 2; };

  /* ---------------- 1) 单位图集纹理（+ 2D 画布：cameo 图标 / 像素级拾取） ---------------- */
  const uTex = new THREE.Texture();
  const uImg = new Image();
  const uCanvas = document.createElement('canvas');
  let uReady = false, uCtx2d = null;
  uImg.onload = () => {
    uTex.image = uImg; uTex.flipY = false;
    uTex.magFilter = THREE.NearestFilter; uTex.minFilter = THREE.NearestFilter;
    uTex.generateMipmaps = false; uTex.colorSpace = THREE.NoColorSpace;
    uTex.needsUpdate = true;
    uCanvas.width = META.atlas.width; uCanvas.height = META.atlas.height;
    try { uCtx2d = uCanvas.getContext('2d', { willReadFrequently: true }); uCtx2d.imageSmoothingEnabled = false; uCtx2d.drawImage(uImg, 0, 0); } catch (e) { uCtx2d = null; }
    uReady = true;
    drawUnitIcons();
    _dirty = true;
  };
  uImg.src = ATLAS_URL;

  /* ---------------- 2) 单位渲染层（InstancedMesh + 逐层显形着色器） ---------------- */
  const U_VERT = /* glsl */`
    attribute vec4 aRect;
    attribute float aReveal;
    attribute float aShade;
    attribute float aGlow;
    varying vec2 vUv;
    varying vec4 vRect;
    varying float vReveal;
    varying float vShade;
    varying float vGlow;
    void main() {
      vUv = uv; vRect = aRect; vReveal = aReveal; vShade = aShade; vGlow = aGlow;
      gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
    }
  `;
  const U_FRAG = /* glsl */`
    uniform sampler2D uAtlas;
    uniform vec2 uAtlasPx;
    varying vec2 vUv;
    varying vec4 vRect;
    varying float vReveal;
    varying float vShade;
    varying float vGlow;
    void main() {
      if (vUv.y > vReveal) discard;                       /* 逐层显形：只保留前沿以下的像素 */
      vec2 px = vRect.xy + vec2(vUv.x, 1.0 - vUv.y) * vRect.zw;
      vec4 c = texture2D(uAtlas, px / uAtlasPx);
      if (c.a < 0.5) discard;
      vec3 col = c.rgb * vShade;
      float vg = clamp(vGlow, 0.0, 1.0);                 /* v3.11.1：防御性夹紧，热亮只允许在 [0,1] 内 */
      if (vg > 0.001) {
        float band = 4.5 / max(vRect.w, 1.0);              /* 前沿热亮带 ~4.5px */
        float d = vReveal - vUv.y;
        float hot = smoothstep(band, 0.0, d);
        float scan = 0.80 + 0.20 * step(0.5, fract(vUv.x * vRect.w * 0.22));
        vec3 hotc = vec3(0.50, 0.93, 1.0) * scan;
        col = mix(col, hotc, clamp(hot * vg, 0.0, 1.0) * 0.92);
        col += vec3(0.04, 0.10, 0.13) * vg * smoothstep(band * 4.5, 0.0, d);
      }
      gl_FragColor = vec4(col, c.a);
    }
  `;
  const UCAP = 128;
  const uGeo = new THREE.PlaneGeometry(1, 1);
  const uRectArr = new Float32Array(UCAP * 4);
  const uRevealArr = new Float32Array(UCAP).fill(1);
  const uShadeArr = new Float32Array(UCAP).fill(1);
  const uGlowArr = new Float32Array(UCAP);
  const uRectAttr = new THREE.InstancedBufferAttribute(uRectArr, 4);
  const uRevealAttr = new THREE.InstancedBufferAttribute(uRevealArr, 1);
  const uShadeAttr = new THREE.InstancedBufferAttribute(uShadeArr, 1);
  const uGlowAttr = new THREE.InstancedBufferAttribute(uGlowArr, 1);
  for (const a of [uRectAttr, uRevealAttr, uShadeAttr, uGlowAttr]) a.setUsage(THREE.DynamicDrawUsage);
  uGeo.setAttribute('aRect', uRectAttr);
  uGeo.setAttribute('aReveal', uRevealAttr);
  uGeo.setAttribute('aShade', uShadeAttr);
  uGeo.setAttribute('aGlow', uGlowAttr);
  const uMat = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: uTex }, uAtlasPx: { value: new THREE.Vector2(META.atlas.width, META.atlas.height) } },
    vertexShader: U_VERT, fragmentShader: U_FRAG,
    transparent: true, depthTest: true, depthWrite: true,
  });
  const uMesh = new THREE.InstancedMesh(uGeo, uMat, UCAP);
  uMesh.frustumCulled = false; uMesh.count = 0; uMesh.renderOrder = 901;
  scene.add(uMesh);

  /* ---------------- 3) 数据：单位 / 打印作业（作业挂在打印机建筑上 b.printJob） ---------------- */
  const UNITS = [];
  let UID_SEQ = 0;
  let UNIT_SEL = null;
  let _dirty = true;

  const isPrinter = (b) => b && b.type === 'printer_factory' && b.airT == null && b.unfoldT == null;
  const jobProgress = (j) => clamp01((clockNow() - j.t0) / Math.max(0.01, j.dur));

  function unitAt(c, r) { for (const u of UNITS) if (u.col === c && u.row === r) return u; return null; }
  function jobCellTaken(c, r, ignoreJob) {
    for (const b of BUILDINGS) { const j = b.printJob; if (j && j !== ignoreJob && j.cell && j.cell[0] === c && j.cell[1] === r) return true; }
    return false;
  }
  function cellLandOK(c, r) {
    if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return false;
    const i = r * MAP_COLS + c, m = MAP.mat[i];
    if (m === MAT.VOID || m === MAT.WATER) return false;
    if (MAP.slope[i] || MAP.cover[i] || MAP.pond[i]) return false;
    return true;
  }
  function ringCells(b, ring) {
    /* 打印机占位外扩 ring 格的一圈格：前(+row) → 右(+col) → 左 → 后，同侧由近及远 */
    const c0 = b.col - ring, c1 = b.col + b.size[0] - 1 + ring, r0 = b.row - ring, r1 = b.row + b.size[1] - 1 + ring;
    const cx = b.col + (b.size[0] - 1) / 2, cy = b.row + (b.size[1] - 1) / 2;
    const out = [];
    for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
      if (c > c0 && c < c1 && r > r0 && r < r1) continue;
      out.push([c, r]);
    }
    const side = (c, r) => (r === r1 ? 0 : (c === c1 ? 1 : (c === c0 ? 2 : 3)));
    out.sort((a, b2) => {
      const sa = side(a[0], a[1]), sb = side(b2[0], b2[1]); if (sa !== sb) return sa - sb;
      const da = (a[0] - cx) * (a[0] - cx) + (a[1] - cy) * (a[1] - cy), db = (b2[0] - cx) * (b2[0] - cx) + (b2[1] - cy) * (b2[1] - cy);
      return da - db;
    });
    return out;
  }
  function findSpawnCell(b, ignoreJob) {
    /* v3.9：出车格从「打印厂外扩第 2 圈」起找（与打印厂留 1 格空隙），且与已有单位 / 在打作业格保持 ≥2 格车距 */
    for (let ring = 2; ring <= 6; ring++) {
      for (const [c, r] of ringCells(b, ring)) {
        if (bldGetBuildingAtCell(c, r)) continue;
        if (unitAt(c, r)) continue;
        if (jobCellTaken(c, r, ignoreJob)) continue;
        if (!cellLandOK(c, r)) continue;
        let bad = false;
        for (const u of UNITS) if (Math.max(Math.abs(u.col - c), Math.abs(u.row - r)) < 2) { bad = true; break; }
        if (!bad) for (const b2 of BUILDINGS) { const j2 = b2.printJob; if (j2 && j2 !== ignoreJob && j2.cell && Math.max(Math.abs(j2.cell[0] - c), Math.abs(j2.cell[1] - r)) < 2) { bad = true; break; } }
        if (bad) continue;
        return [c, r];
      }
    }
    return null;
  }

  /* ---------------- 4) 下单 / 交付 ---------------- */
  function printers() { return BUILDINGS.filter((b) => isPrinter(b) && b.accent !== 'red' && b.state === 'intact'); }
  function requestPrint(key) {
    const u = BY_KEY[key];
    if (!u) return { ok: false, reason: 'UNKNOWN UNIT' };
    const ps = printers();
    if (!ps.length) { setStatus('NO PRINTER · 需要先建造 3D 打印厂（建筑 → 打印工厂）'); return { ok: false, reason: 'NO PRINTER' }; }
    const idle = ps.find((b) => !b.printJob && b.printT == null);   /* v3.10：打印厂在打运输车（printT）时也算忙 */
    if (!idle) { setStatus('PRINTER BUSY · 打印厂正忙：等当前单位打印完成'); return { ok: false, reason: 'BUSY' }; }
    const cell = findSpawnCell(idle, null);
    if (!cell) { setStatus('NO SPACE · 打印厂周围没有空位出车'); return { ok: false, reason: 'NO SPACE' }; }
    const t0 = clockNow();
    idle.printJob = { key, t0, dur: u.time, cell };
    _dirty = true; syncUnitLayer(); markUnitCards();
    setStatus(`PRINT ▶ ${u.short} · ${u.time.toFixed(0)}s · 打印厂 (${idle.col},${idle.row}) → 前坪 (${cell[0]},${cell[1]})`);
    return { ok: true, printer: idle.uid, col: idle.col, row: idle.row, cell, key, t0, dur: u.time };
  }
  function spawnUnitAt(key, col, row) {
    const u = BY_KEY[key]; if (!u) return null;
    const i = row * MAP_COLS + col;
    const lvl = (MAP.lvl && MAP.lvl[i] != null) ? MAP.lvl[i] : 0;
    const obj = { uid: ++UID_SEQ, key, col, row, level: lvl, hp: u.hp, maxHp: u.hp, born: clockNow() };
    UNITS.push(obj);
    try { bldRemoveObjectsInCells([i]); } catch (e) {}
    _dirty = true; syncUnitLayer();
    return obj;
  }
  function v39Tick() {
    let changed = false;
    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      if (jobProgress(j) < 1) continue;
      /* 完成：优先留在前坪预留格；若被占（理论上已被 canPlaceAt 拦住）则再找一格；都无 → 等待 */
      let cell = j.cell;
      const blocked = bldGetBuildingAtCell(cell[0], cell[1]) || unitAt(cell[0], cell[1]) || jobCellTaken(cell[0], cell[1], j) || !cellLandOK(cell[0], cell[1]);
      if (blocked) { const nc = findSpawnCell(b, j); if (!nc) { j._wait = true; continue; } cell = nc; j.cell = cell; }
      const u = BY_KEY[j.key];
      spawnUnitAt(j.key, cell[0], cell[1]);
      delete b.printJob;
      changed = true;
      setStatus(`PRINTED ✓ ${u.short} · 出厂 @ (${cell[0]},${cell[1]}) · HP ${u.hp}`);
      obj_flash = clockNow();
    }
    if (changed) { markUnitCards(); _dirty = true; }
  }
  let obj_flash = 0;

  /* ---------------- 5) 单位层同步（成品 + 打印中） ---------------- */
  const _uPos = new THREE.Vector3(), _uR = new THREE.Vector3(), _uU = new THREE.Vector3();
  function unitGround(c, r, lvl) { return [c + 0.5 - HALF_W, (lvl || 0) * HEIGHT_STEP, r + 0.5 - HALF_D]; }
  function revealLo(sp) { const H = sp.atlasRect[3]; const bb = sp.localBBox || [0, 0, 0, 0]; return clamp01(1.0 - (sp.anchor[1] + bb[3]) / H); }
  function putInstance(slot, key, c, r, lvl, sc, reveal, glow) {
    const sp = BY_KEY[key].sprites.intact, rect = sp.atlasRect, W = rect[2], H = rect[3];
    const [gx, gy, gz] = unitGround(c, r, lvl);
    _uPos.set(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX * sc)
      .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX * sc)
      .addScaledVector(CAM_N, 0.46 + 0.0006 * (c + r));
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc);
    _m4.makeBasis(_uR, _uU, CAM_N);
    _m4.setPosition(_uPos.x, _uPos.y, _uPos.z);
    uMesh.setMatrixAt(slot, _m4);
    uRectArr[slot * 4] = rect[0]; uRectArr[slot * 4 + 1] = rect[1]; uRectArr[slot * 4 + 2] = W; uRectArr[slot * 4 + 3] = H;
    uRevealArr[slot] = reveal; uShadeArr[slot] = fogShade(c, r); uGlowArr[slot] = clamp01(glow);   /* v3.11.1：vGlow 夹在 [0,1]，溢出会把精灵顶边加成纯白 */
  }
  function syncUnitLayer() {
    let slot = 0;
    const now = clockNow();
    for (const u of UNITS) {
      if (slot >= UCAP) break;
      /* v3.11.1：时钟回退（__UNITS.hold 定帧后 hold(null) 回到更小的墙钟 / 切图重放）→ 把出生时刻重定基到当前时刻，
         否则 now - born < 0 会让出厂「热亮前沿」glow 永久 ≥1（甚至爆表成纯白帽顶） */
      if (now < u.born) u.born = now;
      const glow = clamp01(1 - (now - u.born) / 0.5);
      u._glow = glow;
      putInstance(slot++, u.key, u.col, u.row, u.level, 1, 1, glow);
    }
    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j || slot >= UCAP) continue;
      const sp = BY_KEY[j.key].sprites.intact;
      const p = jobProgress(j);
      const sc = 0.58 + 0.42 * p;
      const [c, r] = j.cell; const lvl = (MAP.lvl && MAP.lvl[r * MAP_COLS + c] != null) ? MAP.lvl[r * MAP_COLS + c] : 0;
      const lo = revealLo(sp);
      putInstance(slot++, j.key, c, r, lvl, sc, lo + (1 - lo) * Math.max(0.02, p), 1);
    }
    uMesh.count = slot;
    uMesh.instanceMatrix.needsUpdate = true;
    uRectAttr.needsUpdate = true; uRevealAttr.needsUpdate = true; uShadeAttr.needsUpdate = true; uGlowAttr.needsUpdate = true;
  }

  /* ---------------- 6) 屏幕投影 / 拾取 ---------------- */
  function unitScreenOf(u) {
    const sp = BY_KEY[u.key].sprites.intact, rect = renderer.domElement.getBoundingClientRect();
    const W = sp.atlasRect[2], H = sp.atlasRect[3];
    const [gx, gy, gz] = unitGround(u.col, u.row, u.level);
    const v = new THREE.Vector3(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX)
      .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX).project(camera);
    const sx = rect.left + (v.x * 0.5 + 0.5) * rect.width, sy = rect.top + (-v.y * 0.5 + 0.5) * rect.height;
    const hw = W * BLD_S_PX * 0.5 * PPU * camera.zoom, hh = H * BLD_S_PX * 0.5 * PPU * camera.zoom;
    return { x: sx - hw, y: sy - hh, w: 2 * hw, h: 2 * hh, cx: sx, cy: sy, W, H, topPx: sp.topPx };
  }
  function unitAlphaAt(u, s, px, py) {
    if (!uCtx2d) return true;
    const fx = (px - s.x) / s.w, fy = (py - s.y) / s.h;
    if (fx < 0 || fx >= 1 || fy < 0 || fy >= 1) return false;
    const rect = BY_KEY[u.key].sprites.intact.atlasRect;
    const lx = Math.floor(fx * rect[2]), ly = Math.floor(fy * rect[3]);
    try { return uCtx2d.getImageData(rect[0] + lx, rect[1] + ly, 1, 1).data[3] > 96; } catch (e) { return true; }
  }
  function pickUnitAt(cx, cy) {
    for (let k = UNITS.length - 1; k >= 0; k--) {
      const u = UNITS[k];
      if (!fogVisible(u.col, u.row)) continue;
      const s = unitScreenOf(u); if (!s) continue;
      if (cx < s.x || cx > s.x + s.w || cy < s.y || cy > s.y + s.h) continue;
      if (unitAlphaAt(u, s, cx, cy)) return u;
    }
    return null;
  }
  function unitPointOf(uid) {
    const u = UNITS.find((q) => q.uid === uid); if (!u) return null;
    const s = unitScreenOf(u); if (!s) return null;
    for (let fy = 0.30; fy <= 0.78; fy += 0.04) for (let fx = 0.32; fx <= 0.68; fx += 0.03) {
      const x = s.x + s.w * fx, y = s.y + s.h * fy;
      if (unitAlphaAt(u, s, x, y)) return [x, y];
    }
    return [s.cx, s.cy];
  }

  /* ---------------- 7) 右栏「载具」页签：7 张单位卡 ---------------- */
  const curTab = () => { const b = document.getElementById('ra-body'); return b ? b.dataset.tab : 'build'; };
  function showUnitDesc(u) {
    const t = document.getElementById('ra-desc-t'), b = document.getElementById('ra-desc-b');
    if (t) t.textContent = `${u.short} · ${u.en}`;
    if (b) b.textContent = `${u.cls}｜${u.desc}`;
  }
  function resetVehicleDesc() {
    const t = document.getElementById('ra-desc-t'), b = document.getElementById('ra-desc-b');
    if (t) t.textContent = '载具 · VEHICLE';
    if (b) b.textContent = `运输车（选中打印厂按 T，82 帧逐层打印）+ ${ROSTER.length} 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造。`;
  }
  function drawUnitIcons() {
    if (!uReady) return;
    document.querySelectorAll('#vehicle-grid canvas.bi-ic').forEach((cv) => {
      const btn = cv.closest('.unit-item'); const u = BY_KEY[btn && btn.dataset.unit]; if (!u) return;
      const r = u.sprites.intact.atlasRect, ctx = cv.getContext('2d');
      ctx.imageSmoothingEnabled = false; ctx.clearRect(0, 0, cv.width, cv.height);
      const sc = Math.min((cv.width - 4) / r[2], (cv.height - 4) / r[3]);
      const dw = r[2] * sc, dh = r[3] * sc;
      ctx.drawImage(uImg, r[0], r[1], r[2], r[3], (cv.width - dw) / 2, (cv.height - dh) / 2, dw, dh);
    });
  }
  function markUnitCards() {
    const busy = new Set();
    for (const b of BUILDINGS) if (b.printJob) busy.add(b.printJob.key);
    document.querySelectorAll('#vehicle-grid .tank-item').forEach((el) => el.classList.toggle('active', busy.has(el.dataset.unit)));
  }
  function createUnitList() {
    const grid = document.getElementById('vehicle-grid'); if (!grid) return;
    grid.classList.remove('is-empty'); grid.dataset.empty = 'false';
    grid.querySelectorAll('.tank-item').forEach((el) => el.remove());   /* 保留 v3.9.1 的「运输车」卡（.unit-item[data-type=transport]） */
    for (const u of ROSTER) {
      const btn = document.createElement('button');
      btn.className = 'build-item unit-item tank-item'; btn.dataset.unit = u.key;
      btn._raBound = true;                                            /* 不交给 v3.9.1 的统一悬停绑定（它只认 BLD_TYPES） */
      btn.title = `${u.name} ${u.en} · 打印 ${u.time.toFixed(0)}s · HP ${u.hp}`;
      const cv = document.createElement('canvas'); cv.className = 'bi-ic'; cv.width = 30; cv.height = 30;
      const tx = document.createElement('span'); tx.className = 'bi-tx';
      const nm = document.createElement('b'); nm.textContent = u.short;
      const sub = document.createElement('i'); sub.textContent = `打印 ${u.time.toFixed(0)}s · HP ${u.hp}`;
      tx.append(nm, sub); btn.append(cv, tx);
      btn.addEventListener('click', (e) => { e.preventDefault(); requestPrint(u.key); });
      btn.addEventListener('mouseenter', () => { if (curTab() === 'vehicle') showUnitDesc(u); });
      btn.addEventListener('mouseleave', () => { if (curTab() === 'vehicle' && !document.getElementById('vehicle-grid').querySelector('.tank-item.active')) resetVehicleDesc(); });
      btn.addEventListener('pointerdown', () => { if (curTab() === 'vehicle') showUnitDesc(u); });
      grid.appendChild(btn);
    }
    const nb = document.getElementById('ra-n-vehicle'); if (nb) nb.textContent = String(grid.querySelectorAll('.build-item').length);
    const tabs = document.querySelectorAll('#ra-tabs .ra-tab');
    tabs.forEach((tb) => tb.addEventListener('click', () => { if (tb.dataset.tab === 'vehicle') setTimeout(resetVehicleDesc, 0); }));
    drawUnitIcons();
  }

  /* ---------------- 8) 叠加层：单位血条 / 选中框 / 打印厂进度条 ---------------- */
  const uxCv = document.createElement('canvas'); uxCv.id = 'unit-fx-canvas';
  uxCv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:7;';
  viewport.appendChild(uxCv);
  const uxCtx = uxCv.getContext('2d');
  function drawUnitOverlay() {
    const vw = viewport.clientWidth, vh = viewport.clientHeight; if (vw < 2 || vh < 2) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cw = Math.round(vw * dpr), ch = Math.round(vh * dpr);
    if (uxCv.width !== cw || uxCv.height !== ch) { uxCv.width = cw; uxCv.height = ch; }
    uxCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    uxCtx.clearRect(0, 0, vw, vh);
    const vr = viewport.getBoundingClientRect();
    const zs = BLD_S_PX * PPU * camera.zoom;

    /* 8a) 打印厂进度条（建筑血条上方） */
    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      const s = bldScreenOf(b); if (!sp || !s) continue;
      const SH = (sp.atlasRect && sp.atlasRect[3]) || 297;
      const topInset = (sp.localBBox && sp.localBBox[1] != null) ? sp.localBBox[1] : (sp.topPx || 0);
      const cx = s.cx - vr.left, topY = (s.cy - vr.top) - (SH / 2 - topInset) * zs;
      const u = BY_KEY[j.key], p = jobProgress(j);
      const bw = 76, bh = 5, x = Math.round(cx - bw / 2), y = Math.round(topY - 30);
      uxCtx.font = '600 10px ui-monospace, Menlo, Consolas, monospace';
      uxCtx.textAlign = 'center'; uxCtx.textBaseline = 'alphabetic';
      uxCtx.fillStyle = 'rgba(2,10,16,0.88)'; uxCtx.fillRect(x - 2, y - 2, bw + 4, bh + 4);
      uxCtx.fillStyle = 'rgba(80,150,170,0.32)'; uxCtx.fillRect(x, y, bw, bh);
      const grd = uxCtx.createLinearGradient(x, 0, x + bw, 0);
      grd.addColorStop(0, '#2fb7e0'); grd.addColorStop(1, '#8ff2ff');
      uxCtx.fillStyle = grd; uxCtx.fillRect(x, y, Math.max(1, bw * p), bh);
      uxCtx.fillStyle = 'rgba(255,255,255,0.35)'; uxCtx.fillRect(x, y, Math.max(1, bw * p), 2);
      uxCtx.fillStyle = '#bff4ff';
      uxCtx.fillText(`${u.short} · 3D 打印 ${Math.round(p * 100)}%`, cx, y - 5);
    }

    /* 8b) 成品单位：血条 + 选中框 + 名称 */
    for (const u of UNITS) {
      if (!fogVisible(u.col, u.row)) continue;
      const s = unitScreenOf(u); if (!s) continue;
      const cx = s.cx - vr.left, topY = (s.cy - vr.top) - (s.H / 2 - s.topPx) * zs;
      const bw = 52, bh = 4;
      const x = Math.round(cx - bw / 2), y = Math.round(topY - bh - 7);
      const frac = clamp01(u.hp / u.maxHp);
      uxCtx.fillStyle = 'rgba(2,10,16,0.90)'; uxCtx.fillRect(x - 1.5, y - 1.5, bw + 3, bh + 3);
      uxCtx.fillStyle = 'rgba(120,160,175,0.30)'; uxCtx.fillRect(x, y, bw, bh);
      uxCtx.fillStyle = frac > 0.6 ? '#41e07c' : (frac > 0.3 ? '#ffc23c' : '#ff4b3a');
      uxCtx.fillRect(x, y, Math.max(1, bw * frac), bh);
      uxCtx.fillStyle = 'rgba(255,255,255,0.26)'; uxCtx.fillRect(x, y, Math.max(1, bw * frac), 1.5);
      if (u.uid === UNIT_SEL) {
        const u0 = BY_KEY[u.key];
        const bx = s.x - vr.left + 2, by = s.y - vr.top + 2, bwd = s.w - 4, bht = s.h - 4, L = Math.min(18, bwd * 0.2);
        uxCtx.strokeStyle = '#ffffff'; uxCtx.lineWidth = 1.6;
        uxCtx.beginPath();
        for (const [ox, oy, sx, sy] of [[bx, by, 1, 1], [bx + bwd, by, -1, 1], [bx + bwd, by + bht, -1, -1], [bx, by + bht, 1, -1]]) {
          uxCtx.moveTo(ox + sx * L, oy); uxCtx.lineTo(ox, oy); uxCtx.lineTo(ox, oy + sy * L);
        }
        uxCtx.stroke();
        uxCtx.strokeStyle = 'rgba(255,255,255,0.35)'; uxCtx.lineWidth = 1;
        uxCtx.strokeRect(bx, by, bwd, bht);
        uxCtx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; uxCtx.textAlign = 'center';
        uxCtx.fillStyle = '#ffe9a8';
        uxCtx.fillText(`◈ ${u0.short}  ${u.hp}/${u.maxHp}`, cx, y - 5);
      }
    }
  }

  /* ---------------- 9) 事件：点击选单位 / 建筑避让 / 清场 ---------------- */
  const dotN = (x, y, z) => x * CAM_N.x + y * CAM_N.y + z * CAM_N.z;
  function unitDepth(u) { const g = unitGround(u.col, u.row, u.level); return dotN(g[0], g[1], g[2]) + 0.46; }
  function bldDepth(b) { const g = bldGroundAnchor(b); return dotN(g[0], g[1], g[2]) + BLD_BIAS; }
  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    if (bldBuildMode || bldDemolishMode) return;
    let bld = null; try { bld = pickBuildingAt(e.clientX, e.clientY); } catch (err) { bld = null; }
    const pu = pickUnitAt(e.clientX, e.clientY);
    /* 单位与建筑绘制的包围盒可以重叠：谁更靠镜头（深度大）谁优先；同深时单位优先（画在建筑前面） */
    if (pu && (!bld || unitDepth(pu) >= bldDepth(bld))) {
      UNIT_SEL = pu.uid; bldSelectedUid = null;
      const u0 = BY_KEY[pu.key];
      setStatus(`SELECTED · ${u0.name} · HP ${pu.hp}/${pu.maxHp} · 打印耗时 ${u0.time.toFixed(0)}s · ${u0.cls}`);
    } else if (bld) { UNIT_SEL = null; }                           /* 建筑在前：既有监听器已选中它 */
    else if (UNIT_SEL != null) { UNIT_SEL = null; }
  });

  const _canPlace39 = bldCanPlaceAt;
  bldCanPlaceAt = function (type, col, row) {
    const res = _canPlace39(type, col, row);
    if (!res.ok) return res;
    const t = BLD_TYPES[type]; if (!t) return res;
    const w = t.size[0], h = t.size[1];
    for (const u of UNITS) {
      if (u.col >= col && u.col < col + w && u.row >= row && u.row < row + h)
        return { ok: false, reason: 'UNIT OCCUPIES CELL', level: res.level, cells: res.cells };
    }
    for (const b of BUILDINGS) {
      const j = b.printJob; if (j && j.cell && j.cell[0] >= col && j.cell[0] < col + w && j.cell[1] >= row && j.cell[1] < row + h)
        return { ok: false, reason: 'PRINT APRON RESERVED', level: res.level, cells: res.cells };
    }
    return res;
  };

  function clearUnits() {
    UNITS.length = 0; UNIT_SEL = null;
    for (const b of BUILDINGS) delete b.printJob;
    _dirty = true;
    try { syncUnitLayer(); } catch (e) {}
    try { markUnitCards(); } catch (e) {}
  }
  const _clearAll39 = clearAllBuildings;
  clearAllBuildings = function () { const r = _clearAll39(); clearUnits(); return r; };
  const _restore39 = restoreBase;
  restoreBase = function () { clearUnits(); return _restore39.apply(this, arguments); };
  if (window.__MAPGEN) {
    const M = window.__MAPGEN;
    for (const nm of ['startGame', 'newMap', 'importMapJson']) {
      const f = M[nm];
      if (typeof f === 'function') M[nm] = function () { clearUnits(); return f.apply(this, arguments); };
    }
  }
  const _btnMap39 = document.getElementById('ac-map');
  if (_btnMap39) _btnMap39.addEventListener('click', () => { setTimeout(clearUnits, 0); });
  /* 既有调试 API 对象里捕获的是包装前的函数引用 → 同步成本版（自检 / 外部调用同样生效） */
  if (window.__BUILDINGS) {
    window.__BUILDINGS.canPlaceAt = bldCanPlaceAt;
    window.__BUILDINGS.clearAll = clearAllBuildings;
    window.__BUILDINGS.restoreBase = restoreBase; window.__BUILDINGS.resetBase = restoreBase;
  }
  if (window.__TACTICAL) {
    window.__TACTICAL.canPlaceAt = bldCanPlaceAt;
    window.__TACTICAL.clearAllBuildings = clearAllBuildings;
    window.__TACTICAL.restoreBase = restoreBase;
  }

  /* ---------------- 10) 挂接主循环 ---------------- */
  const _anim39 = animate;
  animate = function (t) {
    try {
      v39Tick();
      const now = clockNow();
      let live = false;
      for (const b of BUILDINGS) if (b.printJob) { live = true; break; }
      if (!live) for (const u of UNITS) if (now - u.born < 0.6 || now < u.born || (u._glow || 0) > 0) { live = true; break; }   /* v3.11.1：低帧率下也要把出厂热亮衰减跑完（sync 按时间算 glow，一帧即可归零） */
      if (live || _dirty) { _dirty = false; syncUnitLayer(); }
    } catch (e) { console.error(e); }
    _anim39(t);
    try { drawUnitOverlay(); } catch (e) { console.error(e); }
  };

  /* ---------------- 11) 启动 + 自检 API ---------------- */
  createUnitList();
  syncUnitLayer();

  if (window.__UNITS) window.__UNITS.version = '3.11.1';
  window.__PRINT = {
    version: '1.0.2',
    busy: (uid) => { const b = BUILDINGS.find((q) => q.uid === uid); return !!(b && b.printJob); },
    roster: () => ROSTER.map((u) => ({ key: u.key, short: u.short, name: u.name, en: u.en, cls: u.cls, time: u.time, hp: u.hp })),
    request: (key) => requestPrint(key),
    jobs: () => BUILDINGS.filter((b) => b.printJob).map((b) => { const j = b.printJob; return { printer: b.uid, col: b.col, row: b.row, key: j.key, cell: j.cell, p: jobProgress(j), t0: j.t0, dur: j.dur, waiting: !!j._wait }; }),
    units: () => UNITS.map((u) => ({ uid: u.uid, key: u.key, col: u.col, row: u.row, level: u.level, hp: u.hp, maxHp: u.maxHp, born: u.born, selected: u.uid === UNIT_SEL })),
    screenOf: (uid) => { const u = UNITS.find((q) => q.uid === uid); if (!u) return null; const s = unitScreenOf(u); return s ? { x: s.x, y: s.y, w: s.w, h: s.h, cx: s.cx, cy: s.cy } : null; },
    pointOf: (uid) => unitPointOf(uid),
    spawn: (key, col, row) => { const o = spawnUnitAt(key, col, row); return o ? { uid: o.uid, col: o.col, row: o.row } : null; },
    clear: () => { clearUnits(); return true; },
    sel: () => UNIT_SEL,
    select: (uid) => { UNIT_SEL = uid == null ? null : uid; return UNIT_SEL; },
    layerCount: () => uMesh.count,
    atlasReady: () => uReady,
    glows: () => UNITS.map((u) => (u._glow == null ? 0 : Math.round(u._glow * 1000) / 1000)),
  };
})();
"""


def apply_v310(s: str) -> str:
    import re
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    meta = (UG / "unit_meta.json").read_text(encoding="utf-8")
    atlas_b64 = base64.b64encode((UG / "unit_atlas.png").read_bytes()).decode()
    inject = ('<script>window.__UNIT_META__ = ' + meta + '</script>\n'
              '<script>window.__UNIT_ATLAS_URL__ = "data:image/png;base64,' + atlas_b64 + '";</script>\n</head>')
    rep("</head>", inject, "v310-meta-inject")

    # 2) DESC.vehicle（v3.9.1 文本）→ 合并文案
    pat = re.compile(r"^      vehicle: \{ t: '载具 · VEHICLE', b: '[^\n]*\' \},$", re.M)
    mm = pat.findall(s); assert len(mm) == 1, ("vehicle-desc", len(mm))
    s = pat.sub("      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：选中完好的 3D 打印厂按 T 逐层打印（82 帧）；7 台已设计载具：点单位卡下单，由 3D 打印厂逐层打印后从前坪出场。不可直接购买；折叠集装箱在「建筑」页签。' },", s)

    # v3.9.1 的 v39StartPrint：坦克打印作业进行中时拒绝再开运输车
    rep("    if (b.state !== 'intact' || b.airT != null || b.unfoldT != null) return false;\n    if (b.printT != null) return false;",
        "    if (b.state !== 'intact' || b.airT != null || b.unfoldT != null) return false;\n    if (b.printT != null) return false;\n    if (window.__PRINT && window.__PRINT.busy && window.__PRINT.busy(b.uid)) return false;   /* v3.10：正在打印坦克 */",
        "v310-printstart-busy")

    rep("\n</script>\n</body>\n</html>", "\n" + V39_JS + "\n</script>\n</body>\n</html>", "v310-module")

    n9 = s.count("UNITS v3.9.1")
    assert n9 >= 3, n9
    s = s.replace("UNITS v3.9.1", "UNITS v3.11.1")
    rep("    version: '3.9.1', types: BLD_META.types.map((t) => t.type), unfoldTypes: UNFOLD_TYPES,",
        "    version: '3.11.1', types: BLD_META.types.map((t) => t.type), unfoldTypes: UNFOLD_TYPES,", "v310-api-version")
    rep("    U.version = '3.9.1';", "    U.version = '3.11.1';", "v310-u-version")
    return s
