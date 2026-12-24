#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.6 补丁：战争迷雾 / 地图生成器 + 导入导出 / n 出生点空投 / D 键展开 / 血条 / 开局无打印厂。
在 build_units_game.py 的 OUT.write_text 之前调用 apply_v36(s, R)。"""
from __future__ import annotations


def apply_v36(s: str, R) -> str:
    def rep(old, new, cnt=1, label=""):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    def cut(a, b, new, label=""):
        nonlocal s
        i = s.find(a); assert i >= 0 and s.count(a) == 1, f"[{label}] start anchor x{s.count(a)}"
        j = s.find(b, i); assert j > i, f"[{label}] end anchor"
        s = s[:i] + new + s[j + len(b):]

    # =====================================================================
    # 19.1 地形/物件着色器：aShade（迷雾明暗，per-instance）
    # =====================================================================
    rep('''const VERT = /* glsl */`
  attribute vec2 aCell;
  varying vec2 vUv;
  varying vec2 vCell;
  void main() {
    vUv = uv;
    vCell = aCell;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', '''const VERT = /* glsl */`
  attribute vec2 aCell;
  attribute float aShade;
  varying vec2 vUv;
  varying vec2 vCell;
  varying float vShade;
  void main() {
    vUv = uv;
    vCell = aCell;
    vShade = aShade;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', 1, "fog-vert")

    rep('''  varying vec2 vCell;
  void main() {
    vec2 cuv = vec2((vCell.x + vUv.x) / uGrid.x, (vCell.y + 1.0 - vUv.y) / uGrid.y);
    vec4 c = texture2D(uAtlas, cuv);
    if (c.a < 0.5) discard;
    gl_FragColor = c;
  }''', '''  varying vec2 vCell;
  varying float vShade;
  void main() {
    vec2 cuv = vec2((vCell.x + vUv.x) / uGrid.x, (vCell.y + 1.0 - vUv.y) / uGrid.y);
    vec4 c = texture2D(uAtlas, cuv);
    if (c.a < 0.5) discard;
    gl_FragColor = vec4(c.rgb * vShade, c.a);
  }''', 1, "fog-frag")

    rep("tileGeo.setAttribute('aCell', cellAttr);\nconst tileMesh = new THREE.InstancedMesh(tileGeo, shaderMat, TILE_COUNT);",
        "tileGeo.setAttribute('aCell', cellAttr);\n"
        "/* v3.6 迷雾：地形 per-instance 明暗（1=可见 / FOG_SHADE 见下） */\n"
        "const tileShadeArr = new Float32Array(TILE_COUNT).fill(1);\n"
        "const tileShadeAttr = new THREE.InstancedBufferAttribute(tileShadeArr, 1);\n"
        "tileShadeAttr.setUsage(THREE.DynamicDrawUsage);\n"
        "tileGeo.setAttribute('aShade', tileShadeAttr);\n"
        "let objShadeArr = null, objShadeAttr = null;\n"
        "const tileMesh = new THREE.InstancedMesh(tileGeo, shaderMat, TILE_COUNT);", 1, "tile-shade")

    rep("function initInstances() {\n  for (let r = 0; r < MAP_ROWS; r++) {",
        "function initInstances() {\n"
        "  waterInstances.length = 0;\n"
        "  if (objMesh) { scene.remove(objMesh); if (objMesh.geometry) objMesh.geometry.dispose(); objMesh = null; }  /* v3.6：重生成地图时换掉旧物件层 */\n"
        "  for (let r = 0; r < MAP_ROWS; r++) {", 1, "initinst-head")

    rep("  const attr = new THREE.InstancedBufferAttribute(oc, 2);\n  geo.setAttribute('aCell', attr);\n  objMesh = new THREE.InstancedMesh(geo, shaderMat, Math.max(objs.length, 1));",
        "  const attr = new THREE.InstancedBufferAttribute(oc, 2);\n  geo.setAttribute('aCell', attr);\n"
        "  objShadeArr = new Float32Array(Math.max(objs.length, 1)).fill(1);\n"
        "  objShadeAttr = new THREE.InstancedBufferAttribute(objShadeArr, 1);\n"
        "  objShadeAttr.setUsage(THREE.DynamicDrawUsage);\n"
        "  geo.setAttribute('aShade', objShadeAttr);\n"
        "  objMesh = new THREE.InstancedMesh(geo, shaderMat, Math.max(objs.length, 1));", 1, "obj-shade")

    rep("  attr.needsUpdate = true;\n  objMesh.instanceMatrix.needsUpdate = true;\n  rebuildObjCount();\n  bldRemovedObjects += removed;",
        "  attr.needsUpdate = true;\n  objMesh.instanceMatrix.needsUpdate = true;\n"
        "  if (typeof window.__FOG_OBJ_REFRESH__ === 'function') window.__FOG_OBJ_REFRESH__();\n"
        "  rebuildObjCount();\n  bldRemovedObjects += removed;", 1, "obj-compact-fog")

    # =====================================================================
    # 19.2 建筑静态层着色器：aShade
    # =====================================================================
    rep('''const BLD_VERT = /* glsl */`
  attribute vec4 aRect;
  varying vec2 vUv;
  varying vec4 vRect;
  void main() {
    vUv = uv;
    vRect = aRect;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', '''const BLD_VERT = /* glsl */`
  attribute vec4 aRect;
  attribute float aShade;
  varying vec2 vUv;
  varying vec4 vRect;
  varying float vShade;
  void main() {
    vUv = uv;
    vRect = aRect;
    vShade = aShade;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', 1, "bld-vert")

    rep('''  varying vec2 vUv;
  varying vec4 vRect;
  void main() {
    vec2 px = vRect.xy + vec2(vUv.x, 1.0 - vUv.y) * vRect.zw;
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.5) discard;
    if (uGhost > 0.5) {
      float g = dot(c.rgb, vec3(0.299, 0.587, 0.114));
      vec3 col = mix(c.rgb, uTint, 0.58) * (0.55 + 0.6 * g);
      gl_FragColor = vec4(col, 0.74);
    } else {
      gl_FragColor = c;
    }''', '''  varying vec2 vUv;
  varying vec4 vRect;
  varying float vShade;
  void main() {
    vec2 px = vRect.xy + vec2(vUv.x, 1.0 - vUv.y) * vRect.zw;
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.5) discard;
    if (uGhost > 0.5) {
      float g = dot(c.rgb, vec3(0.299, 0.587, 0.114));
      vec3 col = mix(c.rgb, uTint, 0.58) * (0.55 + 0.6 * g);
      gl_FragColor = vec4(col, 0.74);
    } else {
      gl_FragColor = vec4(c.rgb * vShade, c.a);
    }''', 1, "bld-frag")

    rep('''function makeBldMesh(ghost, cap) {
  const geo = new THREE.PlaneGeometry(1, 1);
  const rectArr = new Float32Array(cap * 4);
  const rectAttr = new THREE.InstancedBufferAttribute(rectArr, 4);
  rectAttr.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aRect', rectAttr);
  const mat = makeBldMaterial(ghost);
  const mesh = new THREE.InstancedMesh(geo, mat, cap);
  mesh.frustumCulled = false;
  mesh.count = 0;
  if (ghost) mesh.renderOrder = 1200;
  scene.add(mesh);
  return { mesh, rectArr, rectAttr, mat };
}''', '''function makeBldMesh(ghost, cap) {
  const geo = new THREE.PlaneGeometry(1, 1);
  const rectArr = new Float32Array(cap * 4);
  const rectAttr = new THREE.InstancedBufferAttribute(rectArr, 4);
  rectAttr.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aRect', rectAttr);
  const shadeArr = new Float32Array(cap).fill(1);                 /* v3.6 迷雾：per-instance 明暗 */
  const shadeAttr = new THREE.InstancedBufferAttribute(shadeArr, 1);
  shadeAttr.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aShade', shadeAttr);
  const mat = makeBldMaterial(ghost);
  const mesh = new THREE.InstancedMesh(geo, mat, cap);
  mesh.frustumCulled = false;
  mesh.count = 0;
  if (ghost) mesh.renderOrder = 1200;
  scene.add(mesh);
  return { mesh, rectArr, rectAttr, shadeArr, shadeAttr, mat };
}''', 1, "bld-mesh-shade")

    rep("  layer.mesh.setMatrixAt(slot, _m4);\n  layer.rectArr[slot * 4] = rect[0];",
        "  layer.mesh.setMatrixAt(slot, _m4);\n"
        "  layer.shadeArr[slot] = (typeof window.__FOG_SHADE__ === 'function') ? window.__FOG_SHADE__(b) : 1;\n"
        "  layer.shadeAttr.needsUpdate = true;\n"
        "  layer.rectArr[slot * 4] = rect[0];", 1, "bld-place-shade")

    # =====================================================================
    # 19.3 动画层 / 降落伞层：aShade
    # =====================================================================
    rep('''  const A_VERT = /* glsl */`
  attribute vec4 aRect;
  attribute float aFrame;
  attribute float aFaction;
  uniform float uFrameCols;
  varying vec2 vUv;
  varying vec4 vRect;
  varying vec2 vFR;
  varying float vFac;
  void main() {
    vUv = uv;
    vRect = aRect;
    float cols = max(1.0, uFrameCols);
    vFR = vec2(mod(aFrame, cols), floor(aFrame / cols));
    vFac = aFaction;''', '''  const A_VERT = /* glsl */`
  attribute vec4 aRect;
  attribute float aFrame;
  attribute float aFaction;
  attribute float aShade;
  uniform float uFrameCols;
  varying vec2 vUv;
  varying vec4 vRect;
  varying vec2 vFR;
  varying float vFac;
  varying float vShade;
  void main() {
    vUv = uv;
    vRect = aRect;
    float cols = max(1.0, uFrameCols);
    vFR = vec2(mod(aFrame, cols), floor(aFrame / cols));
    vFac = aFaction;
    vShade = aShade;''', 1, "anim-vert")

    rep('''  varying vec2 vFR;
  varying float vFac;
  void main() {
    vec2 px = vRect.xy + vec2((vFR.x + vUv.x) * vRect.z, (vFR.y + (1.0 - vUv.y)) * vRect.w);
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.03) discard;
    gl_FragColor = c;
  }
`;
  const animRectArr = new Float32Array(BLD_CAP * 4);
  const animFrameArr = new Float32Array(BLD_CAP);
  const animFacArr = new Float32Array(BLD_CAP);
  const animGeo = new THREE.PlaneGeometry(1, 1);''', '''  varying vec2 vFR;
  varying float vFac;
  varying float vShade;
  void main() {
    vec2 px = vRect.xy + vec2((vFR.x + vUv.x) * vRect.z, (vFR.y + (1.0 - vUv.y)) * vRect.w);
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.03) discard;
    gl_FragColor = vec4(c.rgb * vShade, c.a);
  }
`;
  const animRectArr = new Float32Array(BLD_CAP * 4);
  const animFrameArr = new Float32Array(BLD_CAP);
  const animFacArr = new Float32Array(BLD_CAP);
  const animShadeArr = new Float32Array(BLD_CAP).fill(2.0);
  const animGeo = new THREE.PlaneGeometry(1, 1);''', 1, "anim-frag")

    rep("  animGeo.setAttribute('aFaction', animFacAttr);\n  const hexV3 = ",
        "  animGeo.setAttribute('aFaction', animFacAttr);\n"
        "  const animShadeAttr = new THREE.InstancedBufferAttribute(animShadeArr, 1);\n"
        "  animShadeAttr.setUsage(THREE.DynamicDrawUsage);\n"
        "  animGeo.setAttribute('aShade', animShadeAttr);\n"
        "  const hexV3 = ", 1, "anim-shade-attr")

    rep("  const animLayer = { mesh: animMesh, rectArr: animRectArr, frameArr: animFrameArr, facArr: animFacArr, rectAttr: animRectAttr, frameAttr: animFrameAttr, facAttr: animFacAttr, mat: animMat };",
        "  const animLayer = { mesh: animMesh, rectArr: animRectArr, frameArr: animFrameArr, facArr: animFacArr, shadeArr: animShadeArr, rectAttr: animRectAttr, frameAttr: animFrameAttr, facAttr: animFacAttr, shadeAttr: animShadeAttr, mat: animMat };",
        1, "anim-layer")

    rep("    animFacArr[slot] = b.accent === 'red' ? 1.0 : 0.0;\n  }",
        "    animFacArr[slot] = b.accent === 'red' ? 1.0 : 0.0;\n"
        "    animShadeArr[slot] = (typeof window.__FOG_SHADE__ === 'function') ? window.__FOG_SHADE__(b) : 1;\n  }", 1, "anim-place-shade")

    rep("    animFacAttr.needsUpdate = true;\n    /* 降落伞：仅空投中的集装箱挂伞（飞行 + 触地收伞 AIR_COLLAPSE 秒） */",
        "    animFacAttr.needsUpdate = true;\n    animShadeAttr.needsUpdate = true;\n    /* 降落伞：仅空投中的集装箱挂伞（飞行 + 触地收伞 AIR_COLLAPSE 秒） */", 1, "anim-sync-shade")

    # ---- 降落伞层 ----
    rep('''  const PARA_VERT = /* glsl */`
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', '''  const PARA_VERT = /* glsl */`
  attribute float aShade;
  varying vec2 vUv;
  varying float vShade;
  void main() {
    vUv = uv;
    vShade = aShade;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;''', 1, "para-vert")

    rep('''  uniform sampler2D uTex;
  varying vec2 vUv;
  void main() {
    vec4 c = texture2D(uTex, vUv);
    if (c.a < 0.03) discard;
    gl_FragColor = c;
  }''', '''  uniform sampler2D uTex;
  varying vec2 vUv;
  varying float vShade;
  void main() {
    vec4 c = texture2D(uTex, vUv);
    if (c.a < 0.03) discard;
    gl_FragColor = vec4(c.rgb * vShade, c.a);
  }''', 1, "para-frag")

    rep("  const paraGeo = new THREE.PlaneGeometry(1, 1);\n  const paraMesh = new THREE.InstancedMesh(paraGeo, paraMat, 4);",
        "  const paraGeo = new THREE.PlaneGeometry(1, 1);\n"
        "  const paraShadeArr = new Float32Array(4).fill(1);\n"
        "  const paraShadeAttr = new THREE.InstancedBufferAttribute(paraShadeArr, 1);\n"
        "  paraShadeAttr.setUsage(THREE.DynamicDrawUsage);\n"
        "  paraGeo.setAttribute('aShade', paraShadeAttr);\n"
        "  const paraMesh = new THREE.InstancedMesh(paraGeo, paraMat, 4);", 1, "para-shade")

    rep("    paraMesh.setMatrixAt(slot, _m4);\n  }\n  function placeAnimInstance(",
        "    paraMesh.setMatrixAt(slot, _m4);\n"
        "    paraShadeArr[slot] = (typeof window.__FOG_SHADE__ === 'function') ? window.__FOG_SHADE__(b) : 1;\n"
        "  }\n  function placeAnimInstance(", 1, "para-place-shade")

    rep("    paraMesh.count = pc;\n    if (pc > 0) paraMesh.instanceMatrix.needsUpdate = true;\n    return slot;",
        "    paraMesh.count = pc;\n    if (pc > 0) { paraMesh.instanceMatrix.needsUpdate = true; paraShadeAttr.needsUpdate = true; }\n    return slot;", 1, "para-sync-shade")

    # =====================================================================
    # 19.4 放置钩子：集装箱不再自动展开（等选中后按 D）
    # =====================================================================
    cut("  window.__UNITS_ON_PLACE__ = function (b) {",
        "    b.unfoldT = performance.now() / 1000 + 0.45 + 0.65 * (_uPlaceSeq++ % 2);\n    b.state = 'intact';\n  };",
        '''  window.__UNITS_ON_PLACE__ = function (b) {
    const A = ANIM_SEQ[b.type];
    b.state = 'intact';
    if (!A || !A.unfold) return;
    if (_uAirNext) {
      _uAirNext = false;
      b.airT = _uNow(); b.airDur = AIR_DUR; delete b.unfoldT; b.state = 'intact';
      return;
    }
    /* v3.6：集装箱落地后不再自动展开 —— 由玩家选中集装箱按 D 展开（UNITS_API.unfoldNow） */
    delete b.unfoldT;
  };''', "onplace-noauto")

    rep("      if (b.unfoldT == null) return { seq: 'unfold', frame: 0 };",
        "      if (b.unfoldT == null) return (b.airT != null) ? { seq: 'unfold', frame: 0 } : null;   /* v3.6 静置集装箱走静态精灵，空投中才用第 0 帧 */",
        1, "pickanim-idle")

    rep('''      if (b.unfoldT == null && el >= dur) {
        b.unfoldT = _uNow() + 0.06;
        setStatus(`TOUCHDOWN · ${b.nameZh} @ ${b.col},${b.row}`);
      }
      if (el >= dur + AIR_COLLAPSE) { delete b.airT; v3SyncAnimLayer(); }''',
        '''      if (b.unfoldT == null && !b._touch && el >= dur) {
        b._touch = true;
        setStatus(`TOUCHDOWN · ${b.nameZh} @ ${b.col},${b.row} · 选中后按 D 展开`);
      }
      if (el >= dur + AIR_COLLAPSE) { delete b.airT; rebuildBuildings(); v3SyncAnimLayer(); }''', 1, "tick-noauto")

    rep("      b.category = t2.category || b.category;\n      delete b.unfoldT;",
        "      b.category = t2.category || b.category;\n      delete b.unfoldT; delete b._touch;\n"
        "      if (typeof window.__V36_ON_UPGRADE__ === 'function') window.__V36_ON_UPGRADE__(b);", 1, "tick-upgrade-hook")

    rep("  const V3_PRESET = [\n    ['yard_container', 2, 1], ['printer_container', 7, 1],\n  ];",
        "  const V3_PRESET = [\n    ['yard_container', 0, 0],\n  ];   /* v3.6：开局不再预置 3D 打印厂（玩家自建），实际开局由 v3.6 startGame 按出生点空投 */", 1, "preset")

    # ---- UNITS_API 增强 ----
    rep("    clearUnfold: () => { for (const b of BUILDINGS) { delete b.unfoldT; delete b.airT; } rebuildBuildings(); v3SyncAnimLayer(); return true; },",
        "    clearUnfold: () => { for (const b of BUILDINGS) { delete b.unfoldT; delete b.airT; } rebuildBuildings(); v3SyncAnimLayer(); return true; },\n"
        "    /* v3.6：选中集装箱后按 D 展开 */\n"
        "    unfoldNow: (uid) => { const b = BUILDINGS.find((q) => q.uid === uid); if (!b) return false; const A = ANIM_SEQ[b.type]; if (!A || !A.unfold) return false; if (b.airT != null || b.unfoldT != null) return false; b.unfoldT = _uNow() + 0.03; rebuildBuildings(); setStatus(`UNFOLDING · ${b.nameZh} @ ${b.col},${b.row}`); return true; },\n"
        "    holdClock: () => _uNow(),", 1, "api-unfold")

    rep("buildings: () => BUILDINGS.map((b) => ({ uid: b.uid, type: b.type, state: b.state, col: b.col, row: b.row, unfolding: b.unfoldT != null, unfoldT: b.unfoldT == null ? null : b.unfoldT, unfolded: b._unfolded || 0 })),",
        "buildings: () => BUILDINGS.map((b) => ({ uid: b.uid, type: b.type, state: b.state, col: b.col, row: b.row, accent: b.accent, hp: b.hp == null ? null : b.hp, maxHp: b.maxHp || null, air: b.airT != null, unfolding: b.unfoldT != null, unfoldT: b.unfoldT == null ? null : b.unfoldT, unfolded: b._unfolded || 0 })),",
        1, "api-buildings")

    # ---- 选中文案：集装箱提示按 D ----
    rep("    setStatus(`SELECTED · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除`);",
        "    setStatus(`SELECTED · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开' : ''}`);",
        1, "selected-text")

    # =====================================================================
    # 19.5 地图生成器：seed 偏移（噪声 / hash2 / u32 样式盐）
    # =====================================================================
    rep("function makeGridNoise(seed, gw, gh) {\n  const rng = makeRng(seed);",
        "function makeGridNoise(seed, gw, gh) {\n  const rng = makeRng((seed + (window.__MAP_SEED__ || 0) * 7919) >>> 0);", 1, "seed-noise")

    rep("function hash2(x, y, s) {\n  let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s + 1, 1442695041)) | 0;",
        "function hash2(x, y, s) {\n  s = (s + (window.__MAP_SEED__ || 0) * 104729) | 0;\n  let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s + 1, 1442695041)) | 0;", 1, "seed-hash2")

    rep("function u32(a, b, c) {\n  let h = ((a >>> 0) ^ Math.imul(b | 0, 0x9e3779b1) ^ Math.imul(c | 0, 0x85ebca6b)) >>> 0;",
        "function u32(a, b, c) {\n  b = (b + ((window.__MAP_SEED__ || 0) * 40503)) | 0;\n  let h = ((a >>> 0) ^ Math.imul(b | 0, 0x9e3779b1) ^ Math.imul(c | 0, 0x85ebca6b)) >>> 0;", 1, "seed-u32")

    # =====================================================================
    # 19.6 控制条：#animctl 增加地图生成器 / 出生点数 / 导入导出；重开替代重播展开
    # =====================================================================
    cut("    bar.innerHTML =\n      '<span class=\"ac-tag\">UNITS</span>' +",
        "    vp.appendChild(bar);",
        '''    bar.innerHTML =
      '<span class="ac-tag">UNITS</span>' +
      '<button id="ac-new" class="ac-btn hot" title="重新开局：按出生点空投基地集装箱（落地后选中集装箱按 D 展开）">⟲ 重开</button>' +
      '<button id="ac-place" class="ac-btn" title="在基地旁空地放置一对折叠集装箱（落地后选中按 D 展开）">+ 放置集装箱</button>' +
      '<button id="ac-air" class="ac-btn hot2" title="空投一只建造场折叠集装箱：降落伞从高空落地 → 收伞（选中后按 D 展开）">✈ 空投建造场箱</button>' +
      '<button id="ac-state" class="ac-btn" title="全部建筑 完好 / 受损 切换（血条同步）">STATE · INTACT</button>' +
      '<span class="ac-sep"></span>' +
      '<button id="ac-map" class="ac-btn mapb" title="随机生成一张新地图（新地形 + n 个出生点，出生点即空投基地集装箱的位置）">🗺 新地图</button>' +
      '<select id="ac-players" class="ac-sel" title="出生点数量（玩家数）"><option value="2">2 人</option><option value="3">3 人</option><option value="4">4 人</option><option value="6">6 人</option></select>' +
      '<button id="ac-import" class="ac-btn" title="导入地图文件（JSON：本游戏导出的地图）">⬆ 导入</button>' +
      '<button id="ac-export" class="ac-btn" title="导出当前地图（JSON：种子 + 地形 + 出生点）">⬇ 导出</button>' +
      '<input id="ac-file" type="file" accept=".json,application/json" style="display:none">';
    vp.appendChild(bar);''', "animctl-bar")

    rep("    $('#ac-unfold').addEventListener('click', (e) => { e.preventDefault(); restoreBase(); focusBase(); });",
        "    $('#ac-new').addEventListener('click', (e) => { e.preventDefault(); restoreBase(); focusBase(); });", 1, "ac-new-handler")

    rep("    setStatus(placed.length ? `CONTAINERS DEPLOYED × ${placed.length} · AUTO UNFOLD` : 'NO FREE SITE FOR CONTAINERS');",
        "    setStatus(placed.length ? `CONTAINERS DEPLOYED × ${placed.length} · 选中后按 D 展开` : 'NO FREE SITE FOR CONTAINERS');", 1, "ac-place-text")

    # 样式：分隔符 / 地图按钮 / 下拉
    rep("  #ac-air.hot2 { border-color: rgba(94,196,255,.85); color: #d7f0ff; background: rgba(38,110,170,.42); }",
        "  #ac-air.hot2 { border-color: rgba(94,196,255,.85); color: #d7f0ff; background: rgba(38,110,170,.42); }\n"
        "  /* v3.6 地图生成器控件 */\n"
        "  #animctl .ac-sep { width: 1px; height: 18px; background: rgba(0,229,255,.28); margin: 0 2px; }\n"
        "  #animctl #ac-map.mapb { border-color: rgba(255,216,106,.75); color: #ffe9a8; background: rgba(96,72,16,.42); }\n"
        "  #animctl .ac-sel { font: inherit; font-size: 10px; letter-spacing: .04em; color: var(--fui-text, #cfe9f2); background: rgba(0,20,30,.85); border: 1px solid var(--fui-line, rgba(0,229,255,.35)); border-radius: 2px; padding: 3px 4px; height: 26px; }\n",
        1, "ac-css")

    # =====================================================================
    # 19.7 追加 v3.6 运行时（迷雾 / 地图生成器 / D 展开 / 血条）
    # =====================================================================
    rep("})();\n</script>\n</body>", "})();\n" + V36_JS + "\n</script>\n</body>", 1, "v36-append")

    # 版本号 → v3.6
    s = s.replace("UNITS v3.5", "UNITS v3.6").replace("version: '3.5.0'", "version: '3.6.0'")
    return s


V36_JS = r'''
/* =====================================================================
 *  v3.6：战争迷雾（三态）+ 地图生成器 / 导入导出 + n 个出生点空投
 *        + 集装箱选中后按 D 展开 + 建筑/集装箱血条
 * ===================================================================== */
(function initV36() {
  const $1 = (q) => document.querySelector(q);
  const FOG_SHADE = [0.045, 0.40, 1.0];               /* 未探索 / 已探索 / 可见 */
  const FOG_R = { construction_yard: 7.5, printer_factory: 5, yard_container: 5.5, printer_container: 4, vehicle_factory: 6.5 };
  const BLD_HP_MAX = { construction_yard: 2000, printer_factory: 1200, yard_container: 800, printer_container: 600, vehicle_factory: 1500 };
  let PLAYERS = 2;
  let MAP_SEED = 0;

  const cellOf = (b) => [
    Math.min(MAP_COLS - 1, Math.max(0, Math.floor(b.col + b.size[0] / 2))),
    Math.min(MAP_ROWS - 1, Math.max(0, Math.floor(b.row + b.size[1] / 2))),
  ];

  /* ---------------- 1) 战争迷雾：状态机 ---------------- */
  const mmFog = document.createElement('canvas'); mmFog.width = MAP_COLS; mmFog.height = MAP_ROWS;
  const mmFogCtx = mmFog.getContext('2d');
  const FOG = {
    ready: false,
    state: new Uint8Array(TILE_COUNT),               /* 0 未探索 / 1 已探索（记忆压暗） / 2 可见 */
    vis: new Int32Array(TILE_COUNT),
    shadeAt(c, r) { return (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) ? FOG_SHADE[0] : FOG_SHADE[this.state[r * MAP_COLS + c]]; },
    refreshObj() {
      if (!objMesh || !objShadeArr || !objShadeAttr) return;
      const objs = MAP.objects, st = this.state;
      for (let k = 0; k < objs.length; k++) { const o = objs[k]; objShadeArr[k] = FOG_SHADE[st[o.row * MAP_COLS + o.col]]; }
      objShadeAttr.needsUpdate = true;
    },
    paintMinimap() {
      const img = mmFogCtx.createImageData(MAP_COLS, MAP_ROWS), d = img.data, st = this.state;
      for (let i = 0; i < TILE_COUNT; i++) {
        const v = st[i];
        if (v === 2) continue;                        /* 可见：透明（露出小地图底色） */
        d[i * 4] = 2; d[i * 4 + 1] = 8; d[i * 4 + 2] = 14;
        d[i * 4 + 3] = v === 0 ? 255 : 150;
      }
      mmFogCtx.putImageData(img, 0, 0);
    },
    apply() {
      const st = this.state;
      for (let i = 0; i < TILE_COUNT; i++) tileShadeArr[i] = FOG_SHADE[st[i]];
      tileShadeAttr.needsUpdate = true;
      this.refreshObj();
      this.paintMinimap();
      rebuildBuildings();                             /* 包装版：静态层 + 动画层 + 降落伞层同步 aShade */
    },
    recompute() {
      if (!this.ready) return false;
      const vis = this.vis; vis.fill(0);
      for (const b of BUILDINGS) {
        if (b.accent === 'red') continue;             /* 仅玩家（蓝方）设施提供视野 */
        const R = FOG_R[b.type] || 6, hw = b.size[0] / 2, hh = b.size[1] / 2;
        const cx = b.col + hw, cy = b.row + hh, R2 = R * R;
        const x0 = Math.max(0, Math.floor(cx - hw - R)), x1 = Math.min(MAP_COLS - 1, Math.ceil(cx + hw + R));
        const y0 = Math.max(0, Math.floor(cy - hh - R)), y1 = Math.min(MAP_ROWS - 1, Math.ceil(cy + hh + R));
        for (let r = y0; r <= y1; r++) {
          const dy = Math.max(0, Math.abs(r + 0.5 - cy) - hh);
          for (let c = x0; c <= x1; c++) {
            const dx = Math.max(0, Math.abs(c + 0.5 - cx) - hw);
            if (dx * dx + dy * dy <= R2) vis[r * MAP_COLS + c] = 1;
          }
        }
      }
      let dirty = false;
      for (let i = 0; i < TILE_COUNT; i++) {
        const v = vis[i] ? 2 : Math.min(this.state[i], 1);
        if (v !== this.state[i]) { this.state[i] = v; dirty = true; }
      }
      if (dirty) this.apply();
      return dirty;
    },
  };
  window.__FOG_SHADE__ = (b) => { if (!FOG.ready) return 1; const cr = cellOf(b); return FOG_SHADE[FOG.state[cr[1] * MAP_COLS + cr[0]]]; };
  window.__FOG_OBJ_REFRESH__ = () => FOG.refreshObj();
  window.__V36_ON_UPGRADE__ = (b) => { initBldHp(b); FOG.recompute(); };

  /* 小地图叠雾（在建筑标记之后画：未探索全黑、已探索压暗） */
  const _prevDrawMinimap36 = drawMinimap;
  drawMinimap = function () {
    _prevDrawMinimap36();
    if (!FOG.ready || !mmPx || !mmCtx) return;
    mmCtx.drawImage(mmFog, mmOx, mmOy, MAP_COLS * mmPx, MAP_ROWS * mmPx);
  };

  /* ---------------- 2) 血条 overlay（建筑粗 / 集装箱细；迷雾中隐藏） ---------------- */
  const hpCv = document.createElement('canvas'); hpCv.id = 'hp-canvas';
  hpCv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:6;';
  viewport.appendChild(hpCv);
  const hpCtx = hpCv.getContext('2d');
  const ub = document.createElement('button'); ub.id = 'unfold-btn'; ub.textContent = 'D · 展开集装箱';
  ub.style.cssText = 'position:absolute;left:50%;bottom:70px;transform:translateX(-50%);z-index:9;display:none;cursor:pointer;pointer-events:auto;' +
    'padding:8px 18px;font:600 12px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.08em;color:#04141a;background:#3fd8ff;border:1px solid #c9f4ff;border-radius:3px;box-shadow:0 0 14px rgba(63,216,255,.55);';
  viewport.appendChild(ub);
  ub.addEventListener('click', (e) => { e.preventDefault(); const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) tryUnfold(b); });

  const isBldType = (t) => t === 'construction_yard' || t === 'printer_factory' || t === 'vehicle_factory';
  function initBldHp(b) {
    const mx = BLD_HP_MAX[b.type] || 1000;
    b.maxHp = mx;
    b.hp = b.state === 'damaged' ? Math.round(mx * 0.4) : mx;
  }
  function syncHp(b) { const mx = b.maxHp || (BLD_HP_MAX[b.type] || 1000); b.maxHp = mx; b.hp = b.state === 'damaged' ? Math.round(mx * 0.4) : mx; }

  const SEQ = () => (window.__UNITS && window.__UNITS.seq) || {};
  function canUnfold(b) { const a = SEQ()[b.type]; return !!(a && a.unfold && b.unfoldT == null && b.airT == null); }
  function tryUnfold(b) {
    if (!canUnfold(b)) { if (b && b.airT != null) setStatus('AIRBORNE · 集装箱还在空投中，落地后才能展开'); return false; }
    return window.__UNITS.unfoldNow(b.uid);
  }

  function drawHpBars() {
    const vw = viewport.clientWidth, vh = viewport.clientHeight;
    if (vw < 2 || vh < 2) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cw = Math.round(vw * dpr), ch = Math.round(vh * dpr);
    if (hpCv.width !== cw || hpCv.height !== ch) { hpCv.width = cw; hpCv.height = ch; }
    hpCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    hpCtx.clearRect(0, 0, vw, vh);
    const cr = renderer.domElement.getBoundingClientRect(), vr = viewport.getBoundingClientRect();
    const toLocalX = (x) => x - vr.left, toLocalY = (y) => y - vr.top;
    const zscale = BLD_S_PX * PPU * camera.zoom;
    let selCan = null;
    for (const b of BUILDINGS) {
      if (b.airT != null) continue;                                  /* 空投中：尚未落地，不画 */
      const cr2 = cellOf(b);
      if (FOG.ready && FOG.state[cr2[1] * MAP_COLS + cr2[0]] !== 2) continue;
      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      const s = bldScreenOf(b);
      if (!sp || !s) continue;
      const isB = isBldType(b.type);
      const SH = (sp.atlasRect && sp.atlasRect[3]) || 297;
      const topInset = (sp.localBBox && sp.localBBox[1] != null) ? sp.localBBox[1] : (sp.topPx || 0);   /* 精灵内可见内容顶边距 */
      const cx = toLocalX(s.cx), topY = toLocalY(s.cy) - (SH / 2 - topInset) * zscale;
      const bw = isB ? (b.size[0] >= 4 ? 112 : 64) : 42;             /* 建筑血条更长 */
      const bh = isB ? 6 : 3;                                        /* 建筑血条更粗（集装箱 3px） */
      const mx = b.maxHp || 1000, frac = Math.max(0, Math.min(1, (b.hp == null ? mx : b.hp) / mx));
      const x = Math.round(cx - bw / 2), y = Math.round(topY - bh - 8);
      hpCtx.fillStyle = 'rgba(2,10,16,0.90)';
      hpCtx.fillRect(x - 1.5, y - 1.5, bw + 3, bh + 3);
      hpCtx.fillStyle = 'rgba(120,160,175,0.30)';
      hpCtx.fillRect(x, y, bw, bh);
      hpCtx.fillStyle = frac > 0.6 ? '#41e07c' : (frac > 0.3 ? '#ffc23c' : '#ff4b3a');
      hpCtx.fillRect(x, y, Math.max(1, bw * frac), bh);
      hpCtx.fillStyle = 'rgba(255,255,255,0.26)';
      hpCtx.fillRect(x, y, Math.max(1, bw * frac), Math.max(1, Math.round(bh * 0.34)));
      if (b.uid === bldSelectedUid) {
        hpCtx.strokeStyle = '#ffffff'; hpCtx.lineWidth = 1.5;
        hpCtx.strokeRect(x - 3.5, y - 3.5, bw + 7, bh + 7);
      }
      if (b.uid === bldSelectedUid && canUnfold(b)) selCan = b;
    }
    ub.style.display = selCan ? 'block' : 'none';
  }

  const _prevAnim36 = animate;
  animate = function (t) { _prevAnim36(t); try { drawHpBars(); } catch (e) {} };

  /* ---------------- 3) 放置 / 拆除 / 状态 包装：HP + 迷雾联动 ---------------- */
  const _clearRaw = clearAllBuildings;
  const _pB36 = placeBuilding;
  placeBuilding = function (type, col, row, state, accent) {
    const b = _pB36(type, col, row, state, accent);
    if (b) { initBldHp(b); FOG.recompute(); }
    return b;
  };
  const _rB36 = removeBuilding;
  removeBuilding = function (uid) {
    const ok = _rB36(uid);
    if (ok) FOG.recompute();
    return ok;
  };
  const _sAll36 = setAllState;
  setAllState = function (state) { _sAll36(state); for (const b of BUILDINGS) syncHp(b); };
  const _sOne36 = setBuildingState;
  setBuildingState = function (uid, state) { const ok = _sOne36(uid, state); const b = BUILDINGS.find((q) => q.uid === uid); if (b) syncHp(b); return ok; };
  clearAllBuildings = function () { _clearRaw(); FOG.recompute(); };

  /* ---------------- 4) 出生点（4×4 可建空地，最远点采样分散全图） ---------------- */
  function usableCell(c, r) {
    const i = r * MAP_COLS + c, m = MAP.mat[i];
    return (m === MAT.GRASS || m === MAT.DIRT || m === MAT.ROCK || m === MAT.SAND || m === MAT.SNOW) && !MAP.slope[i] && !MAP.cover[i] && !MAP.pond[i] && MAP.lvl[i] === 0;
  }
  function findSpawns(n) {
    const W = MAP_COLS, H = MAP_ROWS;
    const P = new Int32Array((W + 1) * (H + 1));
    for (let r = 0; r < H; r++) {
      let rowSum = 0;
      for (let c = 0; c < W; c++) {
        rowSum += usableCell(c, r) ? 0 : 1;
        P[(r + 1) * (W + 1) + (c + 1)] = P[r * (W + 1) + (c + 1)] + rowSum;
      }
    }
    const rectSum = (c, r, w, h) => P[(r + h) * (W + 1) + (c + w)] - P[r * (W + 1) + (c + w)] - P[(r + h) * (W + 1) + c] + P[r * (W + 1) + c];
    const cands = [];
    for (let r = 10; r <= H - 14; r++) for (let c = 10; c <= W - 14; c++) {
      if (rectSum(c, r, 4, 4) !== 0) continue;
      if (rectSum(c - 1, r - 1, 6, 6) > 2) continue;        /* 周边一圈基本可通行，视野干净 */
      cands.push([c, r]);
    }
    const out = [];
    if (!cands.length) return out;
    out.push(cands[Math.floor(Math.random() * cands.length)]);
    while (out.length < n && out.length < cands.length) {
      let best = null, bd = -1;
      for (const p of cands) {
        let dmin = Infinity;
        for (const q of out) { const d = Math.hypot(p[0] - q[0], p[1] - q[1]); if (d < dmin) dmin = d; }
        dmin += Math.random() * 6;
        if (dmin > bd) { bd = dmin; best = p; }
      }
      if (!best) break;
      out.push(best);
    }
    return out;
  }

  function focusSpawn(s) { panTarget.set(s.col + 2 - HALF_W, 0, s.row + 2 - HALF_D); clampPan(); updateCamera(); }

  /* v3.6：focusBase 只看蓝方（玩家）建筑 —— 多出生点地图上红方集装箱在地图另一侧，不能并入包围盒 */
  focusBase = function () {
    const mine = BUILDINGS.filter((b) => b.accent !== 'red');
    if (!mine.length) { panTarget.set(bldBaseSite.col + 2 - HALF_W, 0, bldBaseSite.row + 2 - HALF_D); clampPan(); updateCamera(); return; }
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const b of mine) {
      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      if (!sp) continue;
      const cx = (b.col - bldBaseSite.col) + b.size[0] / 2, cz = (b.row - bldBaseSite.row) + b.size[1] / 2;
      const sx = 32 * (cx - cz), sy = 16 * (cx + cz);
      const top = sy - sp.topPx / 2;
      x0 = Math.min(x0, sx - 32 * b.size[0]); x1 = Math.max(x1, sx + 32 * b.size[0]);
      y0 = Math.min(y0, top); y1 = Math.max(y1, sy + 16 * b.size[1]);
    }
    if (!isFinite(x0)) { panTarget.set(bldBaseSite.col + 2 - HALF_W, 0, bldBaseSite.row + 2 - HALF_D); clampPan(); updateCamera(); return; }
    const bcx = (x0 + x1) / 2, bcy = (y0 + y1) / 2;
    const px = bcx / 64 + bcy / 32, pz = -bcx / 64 + bcy / 32;
    panTarget.set(bldBaseSite.col + px - HALF_W - 0.18, 0, bldBaseSite.row + pz - HALF_D - 0.18);
    clampPan(); updateCamera();
  };

  function tryPlaceSpawn(sp, idx) {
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

  /* 开局 / 重开：清空 → 每个出生点空投一只基地集装箱（只落地，不展开；选中按 D 展开）→ 迷雾 ---------------- */
  function startGame(opt) {
    const o = opt || {};
    if (o.players) PLAYERS = Math.max(1, Math.min(8, o.players | 0));
    _clearRaw();
    if (bldBuildMode) cancelBuildMode();
    if (bldDemolishMode) setDemolishMode(false, true);
    FOG.ready = true; FOG.state.fill(0);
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

  /* ---------------- 5) 地图生成器：生成 / 导出 / 导入 ---------------- */
  function refreshAfterTerrain() {
    MAP.pmask.fill(0); MAP.variant.fill(0); MAP.pvari.fill(0);
    initInstances();
    rebuildObjCount();
    updateSlopeCount(); updateCoverCount(); updateStyleStats();
    if (typeof updateVariantStats === 'function') updateVariantStats();
    buildMinimapStatic();
    bldRemovedObjects = 0;
    FOG.refreshObj();
  }
  function newMap(o) {
    o = o || {};
    const seed = (o.seed != null) ? (o.seed | 0) : ((Math.random() * 899999 + 100000) | 0);
    window.__MAP_SEED__ = seed; MAP_SEED = seed;
    generateMap();
    refreshAfterTerrain();
    FOG.ready = false; FOG.state.fill(0);
    const placed = startGame({ seed, players: o.players || PLAYERS, spawns: o.spawns });
    if (!o.silent) setStatus(`NEW MAP · SEED ${seed} · ${placed.length}P SPAWN`);
    return { seed, spawns: MAP.spawns, placed: placed.length };
  }
  const b64enc = (u8) => { let str = ''; const CH = 0x8000; for (let i = 0; i < u8.length; i += CH) str += String.fromCharCode.apply(null, u8.subarray(i, i + CH)); return btoa(str); };
  const b64dec = (str, n) => { const bin = atob(str); if (bin.length !== n) throw new Error('数据长度不符 ' + bin.length + '≠' + n); const u = new Uint8Array(n); for (let i = 0; i < n; i++) u[i] = bin.charCodeAt(i); return u; };
  function exportMapJson() {
    return {
      format: 'tactical-grid-map', version: 1, name: 'TACTICAL GRID MAP', seed: MAP_SEED, cols: MAP_COLS, rows: MAP_ROWS, players: PLAYERS,
      spawns: (MAP.spawns || []).map((sp) => [sp.col, sp.row]),
      terrain: { mat: b64enc(MAP.mat), lvl: b64enc(MAP.lvl), slope: b64enc(MAP.slope), cover: b64enc(MAP.cover), pond: b64enc(MAP.pond) },
      objects: MAP.objects.map((o) => [o.col, o.row, o.name, +(o.dx || 0).toFixed(3), +(o.dz || 0).toFixed(3), o.k || 0]),
    };
  }
  function importMapJson(j) {
    if (!j || typeof j !== 'object') throw new Error('不是有效的 JSON 对象');
    const sp0 = Array.isArray(j.spawns) ? j.spawns : null;
    const players = Math.max(1, Math.min(8, (j.players | 0) || (sp0 ? sp0.length : 2)));
    const T = j.terrain;
    if (T && T.mat) {
      const n = TILE_COUNT;
      const nm = b64dec(T.mat, n), nl = b64dec(T.lvl, n), ns = b64dec(T.slope, n), nc = b64dec(T.cover, n), np = b64dec(T.pond, n);
      for (let i = 0; i < n; i++) {
        if (nm[i] > MAT.SNOW) throw new Error('材质值越界 @ ' + i);
        MAP.mat[i] = nm[i]; MAP.lvl[i] = Math.min(MAX_LEVEL, nl[i]); MAP.slope[i] = ns[i] <= 4 ? ns[i] : 0;
        MAP.cover[i] = nc[i] ? 1 : 0; MAP.pond[i] = Math.min(3, np[i]);
        if (MAP.mat[i] === MAT.VOID || MAP.mat[i] === MAT.WATER) { MAP.slope[i] = 0; MAP.cover[i] = 0; MAP.pond[i] = 0; }
      }
      MAP.objects.length = 0;
      if (Array.isArray(j.objects)) {
        for (const o of j.objects) {
          if (!Array.isArray(o) || o.length < 3) continue;
          const c = o[0] | 0, r = o[1] | 0, name = String(o[2]);
          if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS || !SPR[name]) continue;
          const m = MAP.mat[r * MAP_COLS + c];
          if (m === MAT.VOID || m === MAT.WATER) continue;
          MAP.objects.push({ col: c, row: r, name, dx: +o[3] || 0, dz: +o[4] || 0, k: o[5] | 0 });
        }
      }
      MAP_SEED = (j.seed | 0) || 0; window.__MAP_SEED__ = MAP_SEED;
      refreshAfterTerrain();
      FOG.ready = false; FOG.state.fill(0);
      const placed = startGame({ seed: MAP_SEED, players, spawns: sp0 });
      return { kind: 'terrain', name: j.name || '', seed: MAP_SEED, spawns: MAP.spawns, placed: placed.length };
    }
    if (j.seed != null) {
      const r = newMap({ seed: j.seed | 0, players, spawns: sp0 });
      return { kind: 'seed', name: j.name || '', seed: r.seed, spawns: r.spawns, placed: r.placed };
    }
    throw new Error('缺少 seed 或 terrain 字段');
  }

  /* ---------------- 6) 交互：控制条 / 导入导出 / D 键 ---------------- */
  const selPlayers = $1('#ac-players');
  if (selPlayers) {
    selPlayers.value = String(PLAYERS);
    selPlayers.addEventListener('change', () => { PLAYERS = Math.max(1, Math.min(8, selPlayers.value | 0)); setStatus(`PLAYERS · ${PLAYERS} · 新地图/重开时生效`); });
  }
  const btnMap = $1('#ac-map');
  if (btnMap) btnMap.addEventListener('click', (e) => { e.preventDefault(); newMap({ players: PLAYERS }); focusBase(); });
  const fileInp = $1('#ac-file'), btnImp = $1('#ac-import');
  if (btnImp && fileInp) {
    btnImp.addEventListener('click', (e) => { e.preventDefault(); fileInp.value = ''; fileInp.click(); });
    fileInp.addEventListener('change', () => {
      const f = fileInp.files && fileInp.files[0]; if (!f) return;
      const rd = new FileReader();
      rd.onload = () => {
        try {
          const res = importMapJson(JSON.parse(String(rd.result)));
          focusBase();
          setStatus(`MAP IMPORTED · ${res.kind.toUpperCase()} · ${res.placed}P SPAWN${res.name ? ' · ' + res.name : ''}`);
        } catch (err) { setStatus('IMPORT FAILED · ' + (err && err.message ? err.message : err)); }
      };
      rd.readAsText(f);
    });
  }
  const btnExp = $1('#ac-export');
  if (btnExp) btnExp.addEventListener('click', (e) => {
    e.preventDefault();
    const txt = JSON.stringify(exportMapJson());
    const blob = new Blob([txt], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `tactical-grid-map-${MAP_SEED || 0}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    setStatus(`MAP EXPORTED · SEED ${MAP_SEED} · ${(txt.length / 1024) | 0} KB`);
  });

  window.addEventListener('keydown', (e) => {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key !== 'd' && e.key !== 'D') return;
    const b = BUILDINGS.find((q) => q.uid === bldSelectedUid);
    if (!b) return;
    if (tryUnfold(b)) e.preventDefault();
  });

  /* ---------------- 7) API / 重置入口 ---------------- */
  window.__FOG = { state: FOG.state, ready: () => FOG.ready, recompute: () => FOG.recompute(), shadeAt: (c, r) => FOG.shadeAt(c, r), SHADE: FOG_SHADE };
  window.__MAPGEN = {
    newMap, startGame, importMapJson, exportMapJson, findSpawns, tryUnfold,
    get players() { return PLAYERS; }, set players(v) { PLAYERS = Math.max(1, Math.min(8, v | 0)); },
    get seed() { return MAP_SEED; },
  };
  Object.assign(window.__TACTICAL, { FOG: window.__FOG, MAPGEN: window.__MAPGEN });

  const _startGame36 = startGame;
  restoreBase = function () { const p = _startGame36({ players: PLAYERS }); focusBase(); return p.length; };
  if (window.__BUILDINGS) { window.__BUILDINGS.restoreBase = restoreBase; window.__BUILDINGS.resetBase = restoreBase; window.__BUILDINGS.focusBase = focusBase; }
  if (window.__TACTICAL) { window.__TACTICAL.restoreBase = restoreBase; window.__TACTICAL.focusBase = focusBase; }
  /* 包装后的 place/remove/state/clear 必须回写到已导出的 API 对象（它们捕获的是包装前的引用，否则外部调用会绕过 HP/迷雾） */
  Object.assign(window.__TACTICAL, { placeBuilding, removeBuilding, setAllState, setBuildingState, clearAllBuildings });
  if (window.__BUILDINGS) Object.assign(window.__BUILDINGS, { place: placeBuilding, placeBuilding, remove: removeBuilding, removeBuilding: removeBuilding, clearAll: clearAllBuildings, setAllState, setBuildingState });

  /* ---------------- 8) 首次进入：按出生点空投开局 ---------------- */
  startGame({ players: PLAYERS, seed: 0 });
  MAP_SEED = 0; window.__MAP_SEED__ = 0;
})();
'''