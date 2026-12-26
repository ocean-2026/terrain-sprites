#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.16.0 补丁（挂在 build_units_game.py 第 28 步，叠在 v314 之后）：

  1) 9 台载具「逐层打印帧」：注入 `window.__PRINT_FRAMES__`（build/units_game/print_units_meta.json）+
     `window.__PRINT_ATLAS_URL__`（print_units_atlas.webp base64）。打印中（b.printJob）不再用静态精灵的
     逐层显形着色器，而是用独立打印帧层（InstancedMesh + 同一 U_VERT/U_FRAG，独立 webp 图集，PCAP=16）
     按 jobProgress 播该 key 的 48 帧（底→顶逐层堆叠，末帧 == 静态单位精灵）。图集未就绪 / 缺 key /
     加载失败 → 自动回退 v3.10 的「静态精灵 + 逐层显形着色器」。
  2) 打印完成「开出」tween：v39Tick 到点不再直接 spawnUnitAt，而是 startDrive：从打印厂出口位（打印厂中心朝
     落位格方向 ~1.25 格）ease-out cubic 驶到落位格，1.0 s；3 次轻微颠簸（putInstance bump）+ 3 个尾尘 sprite；
     期间不在 UNITS 里 → 不可选中 / 不参战 / 不参与建筑避让；到点后 spawnUnitAt（位置 / HP / 可选中 / glow 衰减完全同原逻辑）。
  3) 版本 3.14.0 → 3.16.0。
"""
import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UG = ROOT / "build" / "units_game"

V315_JS = r"""
  /* ---------------- v3.16：载具逐层打印帧（print_units_atlas.webp）+ 打印完成「开出」tween ---------------- */
  const PFM = window.__PRINT_FRAMES__ || null;
  const PCAP = 16;
  const DRIVE_DUR = 1.0;                 /* 开出 tween 时长（s）：ease-out 位移 + 3 次轻微颠簸 + 尾尘 */
  const DRIVES = [];                     /* { key, from:[c,r], to:[c,r], lvl, t0, dur } —— 格坐标（格中心 = k+0.5） */
  let pReady = false;                    /* 打印帧图集是否已加载；false → 回退逐层显形着色器 */
  const pTex = new THREE.Texture();
  const pImg = new Image();
  function mkLayer316(mat, cap, ro) {
    const geo = new THREE.PlaneGeometry(1, 1);
    const aR = new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4);
    const aV = new THREE.InstancedBufferAttribute(new Float32Array(cap).fill(1), 1);
    const aS = new THREE.InstancedBufferAttribute(new Float32Array(cap).fill(1), 1);
    const aG = new THREE.InstancedBufferAttribute(new Float32Array(cap), 1);
    for (const a of [aR, aV, aS, aG]) a.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('aRect', aR); geo.setAttribute('aReveal', aV); geo.setAttribute('aShade', aS); geo.setAttribute('aGlow', aG);
    const m = new THREE.InstancedMesh(geo, mat, cap);
    m.frustumCulled = false; m.count = 0; m.renderOrder = ro; scene.add(m);
    return { mesh: m, geo: geo, rectAttr: aR, revAttr: aV, shdAttr: aS, glwAttr: aG, rect: aR.array, rev: aV.array, shd: aS.array, glw: aG.array };
  }
  const pMat = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: pTex }, uAtlasPx: { value: new THREE.Vector2(PFM && PFM.atlas ? PFM.atlas.width : 1, PFM && PFM.atlas ? PFM.atlas.height : 1) } },
    vertexShader: U_VERT, fragmentShader: U_FRAG, transparent: true, depthTest: true, depthWrite: true,
  });
  const PL = mkLayer316(pMat, PCAP, 902);
  if (PFM && PFM.units && window.__PRINT_ATLAS_URL__) {
    pTex.flipY = false; pTex.magFilter = THREE.NearestFilter; pTex.minFilter = THREE.NearestFilter;
    pTex.generateMipmaps = false; pTex.colorSpace = THREE.NoColorSpace;
    pImg.onload = () => { pTex.image = pImg; pTex.needsUpdate = true; pReady = true; _dirty = true; };
    pImg.onerror = () => { pReady = false; };            /* 加载失败 → 回退静态精灵 + 逐层显形（不白屏不报错） */
    pImg.src = window.__PRINT_ATLAS_URL__;
  }
  function printFrameOf(j) {
    if (!pReady || !PFM || !PFM.units) return null;
    const f = PFM.units[j.key]; if (!f) return null;
    const p = jobProgress(j);
    const k = Math.max(0, Math.min(f.n - 1, Math.floor(p * f.n)));
    return { k: k, f: f };
  }
  function putFrame(slot, f, k, c, r, lvl) {
    const w = f.w, h = f.h, ax = f.anchor[0], ay = f.anchor[1];
    const fx = f.rect[0] + (k % f.cols) * w, fy = f.rect[1] + Math.floor(k / f.cols) * h;
    const [gx, gy, gz] = unitGround(c, r, lvl);
    _uPos.set(gx, gy, gz)
      .addScaledVector(CAM_R, (w / 2 - ax) * BLD_S_PX)
      .addScaledVector(CAM_U, (ay - h / 2) * BLD_S_PX)
      .addScaledVector(CAM_N, 0.46 + 0.0006 * (c + r));
    _uR.copy(CAM_R).multiplyScalar(w * BLD_S_PX);
    _uU.copy(CAM_U).multiplyScalar(h * BLD_S_PX);
    _m4.makeBasis(_uR, _uU, CAM_N);
    _m4.setPosition(_uPos.x, _uPos.y, _uPos.z);
    PL.mesh.setMatrixAt(slot, _m4);
    PL.rect[slot * 4] = fx; PL.rect[slot * 4 + 1] = fy; PL.rect[slot * 4 + 2] = w; PL.rect[slot * 4 + 3] = h;
    PL.rev[slot] = 1; PL.shd[slot] = fogShade(c, r); PL.glw[slot] = 0;
  }
  function driveCellTaken(c, r) { for (const d of DRIVES) if (d.to[0] === c && d.to[1] === r) return true; return false; }
  function startDrive(b, j, cell) {
    const sz = (b.size && b.size[0]) ? b.size : [3, 3];
    const pc = b.col + (sz[0] - 1) / 2, pr = b.row + (sz[1] - 1) / 2;       /* 打印厂中心（格坐标） */
    const tx = cell[0], ty = cell[1];
    const dx = tx - pc, dy = ty - pr, len = Math.max(0.001, Math.hypot(dx, dy));
    const k = Math.min(0.6, 1.25 / len);                                    /* 出口位：中心朝落位格方向 ~1.25 格（打印厂边缘） */
    const lvl = (MAP.lvl && MAP.lvl[ty * MAP_COLS + tx] != null) ? MAP.lvl[ty * MAP_COLS + tx] : 0;
    const d = { key: j.key, from: [pc + dx * k, pr + dy * k], to: [tx, ty], lvl: lvl, t0: clockNow(), dur: DRIVE_DUR };
    DRIVES.push(d);
    return d;
  }
  function v315DriveTick() {
    if (!DRIVES.length) return;
    const now = clockNow();
    for (let i = DRIVES.length - 1; i >= 0; i--) {
      const d = DRIVES[i];
      if (now - d.t0 < d.dur) continue;
      DRIVES.splice(i, 1);
      const u = spawnUnitAt(d.key, d.to[0], d.to[1]);
      if (!u) continue;
      u.born = now;
      const uu = BY_KEY[d.key];
      setStatus(`PRINTED \u2713 ${uu.short} \u00b7 \u51fa\u5382 @ (${d.to[0]},${d.to[1]}) \u00b7 HP ${uu.hp}`);
      obj_flash = now;
      markUnitCards(); _dirty = true;
    }
  }
  /* 尾尘：3 个柔和圆点 sprite（跟着 tween 轨迹落后 q 段出现并淡出） */
  const dustTex = (() => {
    const cv = document.createElement('canvas'); cv.width = cv.height = 32;
    const g = cv.getContext('2d');
    const rg = g.createRadialGradient(16, 16, 1, 16, 16, 15);
    rg.addColorStop(0, 'rgba(228,222,208,0.95)'); rg.addColorStop(0.55, 'rgba(198,190,172,0.55)'); rg.addColorStop(1, 'rgba(180,172,156,0)');
    g.fillStyle = rg; g.fillRect(0, 0, 32, 32);
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  const DUST = [];
  for (let i = 0; i < 6; i++) {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: dustTex, transparent: true, opacity: 0, depthWrite: false, depthTest: true }));
    sp.visible = false; sp.renderOrder = 903; scene.add(sp); DUST.push(sp);
  }
  function syncDriveDust() {
    const now = clockNow();
    let k = 0;
    for (const d of DRIVES) {
      for (let q = 0; q < 3 && k < DUST.length; q++, k++) {
        const fr = clamp01((now - d.t0) / d.dur);
        const u0 = clamp01(fr - 0.10 * (q + 1));
        const sp = DUST[k];
        if (u0 <= 0 || u0 >= 0.999) { sp.visible = false; continue; }
        const e = 1 - Math.pow(1 - u0, 3);
        const cf = d.from[0] + (d.to[0] - d.from[0]) * e, rf = d.from[1] + (d.to[1] - d.from[1]) * e;
        const [gx, gy, gz] = unitGround(cf, rf, d.lvl);
        sp.visible = true;
        sp.position.set(gx, gy + 0.30, gz);
        const s = 0.40 + 0.55 * u0; sp.scale.set(s, s, 1);
        sp.material.opacity = 0.58 * Math.sin(Math.PI * Math.min(1, u0 * 1.15));
      }
    }
    for (; k < DUST.length; k++) DUST[k].visible = false;
  }
  window.__DRIVES316 = DRIVES;
"""


def apply_v316(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # ---------- 1) 注入打印帧 meta + webp 图集 ----------
    pf_meta = (UG / "print_units_meta.json").read_text(encoding="utf-8")
    pf_url = "data:image/webp;base64," + base64.b64encode((UG / "print_units_atlas.webp").read_bytes()).decode()
    inject = ('<script>window.__PRINT_FRAMES__ = ' + pf_meta + '</script>\n'
              '<script>window.__PRINT_ATLAS_URL__ = "' + pf_url + '";</script>\n</head>')
    rep("</head>", inject, "v316-inject")

    # ---------- 2) 模块代码：插在「10) 挂接主循环」之前 ----------
    anchor = "  /* ---------------- 10) 挂接主循环 ---------------- */"
    rep(anchor, V315_JS + "\n" + anchor, "v316-js-block")

    # ---------- 3) putInstance 加 bump 参数 ----------
    rep("  function putInstance(slot, key, c, r, lvl, sc, reveal, glow) {",
        "  function putInstance(slot, key, c, r, lvl, sc, reveal, glow, bump) {", "v316-putInstance-sig")
    rep("    _uPos.set(gx, gy, gz)\n      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX * sc)",
        "    _uPos.set(gx, gy + (bump || 0) * HEIGHT_STEP, gz)\n      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX * sc)",
        "v316-putInstance-bump")

    # ---------- 4) syncUnitLayer 整体替换 ----------
    a = s.index("  function syncUnitLayer() {")
    b = s.index("\n  }\n\n  /* ---------------- 6) 屏幕投影 / 拾取 ---------------- */", a)
    NEW_SYNC = r"""  function syncUnitLayer() {
    let slot = 0, pslot = 0;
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
    /* v3.16：开出 tween 中的单位（从打印厂出口位驶向落位格；不在 UNITS 里 → 不可选中/不参战） */
    for (const d of DRIVES) {
      if (slot >= UCAP) break;
      const fr = clamp01((now - d.t0) / d.dur);
      const e = 1 - Math.pow(1 - fr, 3);
      const cf = d.from[0] + (d.to[0] - d.from[0]) * e, rf = d.from[1] + (d.to[1] - d.from[1]) * e;
      const bump = 0.09 * Math.abs(Math.sin(fr * Math.PI * 3.0)) * (1 - 0.6 * fr);
      putInstance(slot++, d.key, cf, rf, d.lvl, 1, 1, 0, bump);
    }
    /* v3.16：打印中 —— 优先播该载具的逐层打印帧（print_units_atlas）；图集未就绪/缺 key → 回退 v3.10 逐层显形 */
    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      const [c, r] = j.cell; const lvl = (MAP.lvl && MAP.lvl[r * MAP_COLS + c] != null) ? MAP.lvl[r * MAP_COLS + c] : 0;
      const pf = printFrameOf(j);
      j._pf = pf ? pf.k : null;
      if (pf) { if (pslot < PCAP) putFrame(pslot++, pf.f, pf.k, c, r, lvl); }
      else if (slot < UCAP) {
        const sp = BY_KEY[j.key].sprites.intact;
        const p = jobProgress(j);
        const sc = 0.58 + 0.42 * p;
        const lo = revealLo(sp);
        putInstance(slot++, j.key, c, r, lvl, sc, lo + (1 - lo) * Math.max(0.02, p), 1);
      }
    }
    uMesh.count = slot;
    uMesh.instanceMatrix.needsUpdate = true;
    uRectAttr.needsUpdate = true; uRevealAttr.needsUpdate = true; uShadeAttr.needsUpdate = true; uGlowAttr.needsUpdate = true;
    PL.mesh.count = pslot;
    PL.mesh.instanceMatrix.needsUpdate = true;
    PL.rectAttr.needsUpdate = true; PL.revAttr.needsUpdate = true; PL.shdAttr.needsUpdate = true; PL.glwAttr.needsUpdate = true;
    syncDriveDust();
  }"""
    s = s[:a] + NEW_SYNC + s[b + len("\n  }"):]      # b 指向原函数收尾的 "\n  }" → 由 NEW_SYNC 自带收尾

    # ---------- 5) jobCellTaken：开出中的落位格也算被占 ----------
    rep("  function jobCellTaken(c, r, ignoreJob) {\n",
        "  function jobCellTaken(c, r, ignoreJob) {\n    if (driveCellTaken(c, r)) return true;            /* v3.16：开出 tween 的落位格 */\n",
        "v316-jobCellTaken")

    # ---------- 6) v39Tick：完成 → startDrive（不再直接 spawn） ----------
    rep("      const blocked = bldGetBuildingAtCell(cell[0], cell[1]) || unitAt(cell[0], cell[1]) || jobCellTaken(cell[0], cell[1], j) || !cellLandOK(cell[0], cell[1]);",
        "      const blocked = bldGetBuildingAtCell(cell[0], cell[1]) || unitAt(cell[0], cell[1]) || jobCellTaken(cell[0], cell[1], j) || !cellLandOK(cell[0], cell[1]) || driveCellTaken(cell[0], cell[1]);",
        "v316-blocked")
    rep("""      const u = BY_KEY[j.key];
      spawnUnitAt(j.key, cell[0], cell[1]);
      delete b.printJob;
      changed = true;
      setStatus(`PRINTED ✓ ${u.short} · 出厂 @ (${cell[0]},${cell[1]}) · HP ${u.hp}`);
      obj_flash = clockNow();""",
        """      const u = BY_KEY[j.key];
      startDrive(b, j, cell);                           /* v3.16：打印完成 → 开出 tween 1.0s → 到格后 v315DriveTick 才 spawnUnitAt */
      delete b.printJob;
      changed = true;
      setStatus(`PRINTED ✓ ${u.short} · 打印完成，开出中 → (${cell[0]},${cell[1]}) · ${DRIVE_DUR.toFixed(1)}s`);
      obj_flash = clockNow();""",
        "v316-v39Tick-spawn")

    # ---------- 7) clearUnits：清空开出队列 ----------
    rep("  function clearUnits() {\n    UNITS.length = 0; UNIT_SEL = null; SEL_SET.clear();\n    for (const b of BUILDINGS) delete b.printJob;",
        "  function clearUnits() {\n    UNITS.length = 0; UNIT_SEL = null; SEL_SET.clear();\n    for (const b of BUILDINGS) delete b.printJob;\n    DRIVES.length = 0;            /* v3.16：清空开出 tween 队列 */",
        "v316-clearUnits")

    # ---------- 8) 主循环：v315DriveTick + 有开出中的单位时保持 live ----------
    rep("""      v39Tick();
      const now = clockNow();
      let live = false;
      for (const b of BUILDINGS) if (b.printJob) { live = true; break; }""",
        """      v39Tick();
      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */
      const now = clockNow();
      let live = false;
      for (const b of BUILDINGS) if (b.printJob) { live = true; break; }
      if (DRIVES.length) live = true;""",
        "v316-animate-live")

    # ---------- 9) __PRINT API ----------
    rep("    version: '1.1.0',", "    version: '1.2.0',", "v316-print-version")
    rep("    layerCount: () => uMesh.count,",
        """    layerCount: () => uMesh.count,
    printLayer: () => PL.mesh.count,
    printFramesReady: () => pReady,
    printFrame: () => BUILDINGS.filter((b) => b.printJob).map((b) => { const j = b.printJob; const f = (PFM && PFM.units) ? PFM.units[j.key] : null; const p = jobProgress(j); const k = (j._pf == null) ? -1 : j._pf; return { key: j.key, k: k, n: f ? f.n : 0, p: p, hPct: (k < 0 || !f) ? 0 : Math.round(k / Math.max(1, f.n - 1) * 100) }; }),
    driving: () => DRIVES.map((d) => ({ key: d.key, from: [d.from[0], d.from[1]], to: [d.to[0], d.to[1]], p: clamp01((clockNow() - d.t0) / d.dur), t0: d.t0, dur: d.dur })),""",
        "v316-print-api")

    # ---------- 10) 版本号 3.14.0 → 3.16.0 ----------
    n = s.count("3.14.0")
    assert n >= 10, n
    s = s.replace("3.14.0", "3.16.0")
    assert s.count("UNITS v3.16.0") >= 5, s.count("UNITS v3.16.0")

    # v3.12 的版本判定按 __PRINT.version 前缀 1.1 → 改成 1.（__PRINT 1.2.0 起仍判为 0.66 尺度那版）
    rep("String(window.__PRINT.version).indexOf('1.1') === 0", "String(window.__PRINT.version).indexOf('1.') === 0", "v316-ver-gate")

    # ---------- 11) 兜底断言 ----------
    assert "window.__PRINT_FRAMES__ = {" in s and "window.__PRINT_ATLAS_URL__ = \"data:image/webp;base64," in s
    assert '"coilgun": {' in s and '"490m": {' in s
    assert s.count("function v315DriveTick()") == 1 and s.count("function startDrive(") == 1
    assert "UNITS v3.14.0" not in s and "3.14.0" not in s
    return s