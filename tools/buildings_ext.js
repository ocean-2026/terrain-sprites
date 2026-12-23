/* =====================================================================
 *  TACTICAL GRID // BUILDINGS v1 — building layer extension
 *  在 terrain v6 演示运行时（demo_script.js）之后追加执行；共享同一 module 作用域。
 *  职责：建筑图集实例化渲染（1 个 draw call）、幽灵预览（1）+ 蓝图（2）、
 *        BUILD 面板（12 种）、合法性判定、点击放置 / 右键或按钮拆除、intact/damaged 切换、
 *        TARGET 建筑读数、BUILDINGS 统计、小地图标记、预置基地。
 * ===================================================================== */
const BLD_META = window.__BUILDING_META__;
const BLD_ATLAS_URL = window.__BUILDINGS_ATLAS_URL__ || '';
const BLD_SPR = {};
for (const s of BLD_META.sprites) BLD_SPR[s.id] = s;
const BLD_TYPES = {};
for (const t of BLD_META.types) BLD_TYPES[t.type] = t;
const BLD_TYPE_LIST = BLD_META.types;
const BLD_AW = BLD_META.atlas.width, BLD_AH = BLD_META.atlas.height;
const BLD_S_PX = SPRITE_W / 128;              // 世界单位 / atlas px（与地形一致：128 atlas px = √2 世界单位）
const BLD_CELL_MASK = 0xFFFFFFFF;
const BLD_BIAS = 0.72;                        // 朝相机方向的深度偏置：压住占地内前方地形格（0.707），但仍让前方邻格物件(≥0.74)遮挡
const BLD_CAP = 256;
const BLD_TINT_OK = new THREE.Color(0x00e5ff);
const BLD_TINT_BAD = new THREE.Color(0xff5a3c);
const BLD_STATE_CN = { intact: '完整', damaged: '受损' };
const BLD_SHORT = { missile_turret: '导弹阵地', extractor: '采集井', power_plant: '发电厂', repair_bay: '维修站', hq: '指挥中心', factory: '战车工厂', helipad: '停机坪', refinery: '精炼厂' };
const BLD_CAT_SHORT = { defense: 'DEF', support: 'SUP', infrastructure: 'INFRA', logistics: 'LOG', economy: 'ECO', command: 'CMD', production: 'PROD', aviation: 'AIR' };

const BUILDINGS = [];
let BLD_uid = 0;
let bldGlobalState = 'intact';
let bldBuildMode = null;     // { type } 或 null
let bldDemolishMode = false;
let bldSelectedUid = null;
let bldHoverUid = null;
let bldHoverTile = null;
let bldGhostState = null;
let bldBaseSite = { col: 0, row: 0, cols: 11, rows: 8 };
let bldRemovedObjects = 0;

/* ---------------- 建筑图集纹理 & 着色器（独立于地形图集） ---------------- */
const bldTex = new THREE.Texture();
const bldImg = new Image();
const bldCanvas = document.createElement('canvas');
bldCanvas.width = BLD_AW; bldCanvas.height = BLD_AH;
let bldAtlasReady = false;
bldImg.onload = () => {
  bldTex.image = bldImg;
  bldTex.flipY = false;
  bldTex.magFilter = THREE.NearestFilter;
  bldTex.minFilter = THREE.NearestFilter;
  bldTex.generateMipmaps = false;
  bldTex.colorSpace = THREE.NoColorSpace;
  bldTex.needsUpdate = true;
  try {
    const c = bldCanvas.getContext('2d', { willReadFrequently: true });
    c.imageSmoothingEnabled = false;
    c.clearRect(0, 0, BLD_AW, BLD_AH);
    c.drawImage(bldImg, 0, 0);
    bldAtlasReady = true;
  } catch (err) { bldAtlasReady = false; }
  drawBuildIcons();
  setStatus('ATLAS ONLINE · BUILDINGS');
};
bldImg.src = BLD_ATLAS_URL;

const BLD_VERT = /* glsl */`
  attribute vec4 aRect;
  varying vec2 vUv;
  varying vec4 vRect;
  void main() {
    vUv = uv;
    vRect = aRect;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;
const BLD_FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uAtlasPx;
  uniform float uGhost;
  uniform vec3 uTint;
  varying vec2 vUv;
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
    }
  }
`;
function makeBldMaterial(ghost) {
  return new THREE.ShaderMaterial({
    uniforms: {
      uAtlas: { value: bldTex }, uAtlasPx: { value: new THREE.Vector2(BLD_AW, BLD_AH) },
      uGhost: { value: ghost ? 1 : 0 }, uTint: { value: BLD_TINT_OK.clone() },
    },
    vertexShader: BLD_VERT, fragmentShader: BLD_FRAG,
    transparent: !!ghost, depthTest: !ghost, depthWrite: !ghost,
  });
}
function makeBldMesh(ghost, cap) {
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
}
const bldLayer = makeBldMesh(false, BLD_CAP);
const bldGhostLayer = makeBldMesh(true, 1);
const bldMesh = bldLayer.mesh;
const bldGhostMesh = bldGhostLayer.mesh;

const _bPos = new THREE.Vector3();
const _bRight = new THREE.Vector3();
const _bUp = new THREE.Vector3();
function bldGroundAnchor(b) {
  return [b.col + b.size[0] / 2 - HALF_W, b.level * HEIGHT_STEP, b.row + b.size[1] / 2 - HALF_D];
}
function placeBldMatrix(layer, slot, b, spriteId, biasExtra = 0) {
  const sp = BLD_SPR[spriteId];
  const rect = sp.atlasRect, ax = sp.anchor[0], ay = sp.anchor[1];
  const W = rect[2], H = rect[3];
  const [gx, gy, gz] = bldGroundAnchor(b);
  _bPos.set(gx, gy, gz)
    .addScaledVector(CAM_R, (W / 2 - ax) * BLD_S_PX)
    .addScaledVector(CAM_U, (ay - H / 2) * BLD_S_PX)
    .addScaledVector(CAM_N, BLD_BIAS + 0.0006 * (b.col + b.row) + biasExtra);
  _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX);
  _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX);
  _m4.makeBasis(_bRight, _bUp, CAM_N);
  _m4.setPosition(_bPos.x, _bPos.y, _bPos.z);
  layer.mesh.setMatrixAt(slot, _m4);
  layer.rectArr[slot * 4] = rect[0]; layer.rectArr[slot * 4 + 1] = rect[1];
  layer.rectArr[slot * 4 + 2] = rect[2]; layer.rectArr[slot * 4 + 3] = rect[3];
}

/* ---------------- 建筑数据 / 合法性 ---------------- */
function bldSpriteId(type, state, accent) {
  const t = BLD_TYPES[type];
  if (!t) return null;
  if (state === 'damaged') return t.sprites.damaged;
  return accent === 'red' ? t.sprites.intact_red : t.sprites.intact;
}
function bldCellReason(c, r) {
  if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return 'OUT OF MAP';
  const i = r * MAP_COLS + c, m = MAP.mat[i];
  if (m === MAT.VOID) return 'VOID';
  if (m === MAT.WATER) return 'WATER';
  if (m === MAT.ROAD) return 'ROAD';
  if (MAP.slope[i]) return 'SLOPE';
  if (MAP.cover[i]) return 'SNOW COVER';
  if (MAP.pond[i]) return 'POND';
  return null;
}
function bldCanPlaceAt(type, col, row) {
  const t = BLD_TYPES[type];
  if (!t) return { ok: false, reason: 'UNKNOWN TYPE', level: 0, cells: [] };
  const w = t.size[0], h = t.size[1];
  let level = -1, reason = null;
  const cells = [];
  for (let dr = 0; dr < h && !reason; dr++) {
    for (let dc = 0; dc < w && !reason; dc++) {
      const c = col + dc, r = row + dr;
      const rr = bldCellReason(c, r);
      if (rr) { reason = rr; break; }
      const i = r * MAP_COLS + c;
      if (level < 0) level = MAP.lvl[i];
      else if (MAP.lvl[i] !== level) { reason = 'LEVEL MISMATCH'; break; }
      cells.push(i);
    }
  }
  if (!reason) {
    for (const b of BUILDINGS) {
      if (col < b.col + b.size[0] && col + w > b.col && row < b.row + b.size[1] && row + h > b.row) { reason = 'OCCUPIED'; break; }
    }
  }
  return { ok: !reason, reason: reason || 'OK', level: level < 0 ? 0 : level, cells };
}
function bldGetBuildingAtCell(c, r) {
  for (const b of BUILDINGS) {
    if (c >= b.col && c < b.col + b.size[0] && r >= b.row && r < b.row + b.size[1]) return b;
  }
  return null;
}

/* ---------------- 物件自动清除（占地格上的树/灌木/石头） ---------------- */
function bldRemoveObjectsInCells(cells) {
  if (!cells || !cells.length || !objMesh) return 0;
  const set = new Set(cells);
  const objs = MAP.objects;
  const kept = [];
  let removed = 0;
  for (let k = 0; k < objs.length; k++) {
    const o = objs[k];
    if (set.has(o.row * MAP_COLS + o.col)) { removed++; continue; }
    kept.push(o);
  }
  if (!removed) return 0;
  objs.length = 0;
  for (const o of kept) objs.push(o);
  const attr = objMesh.geometry.getAttribute('aCell');
  objMesh.count = kept.length;
  for (let k = 0; k < kept.length; k++) {
    const o = kept[k];
    const cell = SPR[o.name];
    if (cell) { attr.array[k * 2] = cell[0]; attr.array[k * 2 + 1] = cell[1]; }
    placeObjectInstance(k);
  }
  attr.needsUpdate = true;
  objMesh.instanceMatrix.needsUpdate = true;
  rebuildObjCount();
  bldRemovedObjects += removed;
  return removed;
}

/* ---------------- 建筑实例刷新 ---------------- */
function rebuildBuildings() {
  const n = Math.min(BUILDINGS.length, BLD_CAP);
  for (let k = 0; k < n; k++) {
    const b = BUILDINGS[k];
    placeBldMatrix(bldLayer, k, b, bldSpriteId(b.type, b.state, b.accent));
  }
  bldMesh.count = n;
  bldMesh.instanceMatrix.needsUpdate = true;
  bldLayer.rectAttr.needsUpdate = true;
  bldGhostLayer.mesh.count = 0;
  updateBuildingStats();
}

/* ---------------- 放置 / 拆除 / 状态 ---------------- */
function placeBuilding(type, col, row, state, accent) {
  col = Math.round(col); row = Math.round(row);
  const res = bldCanPlaceAt(type, col, row);
  if (!res.ok) { setStatus(`PLACE FAILED · ${res.reason}`); return null; }
  const t = BLD_TYPES[type];
  const b = {
    uid: ++BLD_uid, type, name: t.name, nameZh: t.nameZh, category: t.category,
    size: [t.size[0], t.size[1]], col, row, level: res.level,
    state: state || bldGlobalState, accent: accent || 'blue',
  };
  BUILDINGS.push(b);
  bldRemoveObjectsInCells(res.cells);
  rebuildBuildings();
  setStatus(`BUILT · ${t.nameZh} @ ${col},${row}`);
  return b;
}
function removeBuilding(uid) {
  const k = BUILDINGS.findIndex((b) => b.uid === uid);
  if (k < 0) return false;
  const b = BUILDINGS[k];
  BUILDINGS.splice(k, 1);
  if (bldSelectedUid === uid) bldSelectedUid = null;
  if (bldHoverUid === uid) bldHoverUid = null;
  rebuildBuildings();
  setStatus(`DEMOLISHED · ${b.nameZh} @ ${b.col},${b.row}`);
  return true;
}
function demolishAt(col, row) {
  const b = bldGetBuildingAtCell(col, row);
  return b ? removeBuilding(b.uid) : false;
}
function setAllState(state) {
  bldGlobalState = state === 'damaged' ? 'damaged' : 'intact';
  for (const b of BUILDINGS) b.state = bldGlobalState;
  const btn = document.getElementById('btn-state');
  if (btn) btn.textContent = `STATE · ${bldGlobalState === 'intact' ? 'INTACT' : 'DAMAGED'}`;
  rebuildBuildings();
}
function setBuildingState(uid, state) {
  const b = BUILDINGS.find((x) => x.uid === uid);
  if (!b) return false;
  b.state = state === 'damaged' ? 'damaged' : 'intact';
  rebuildBuildings();
  return true;
}
function clearAllBuildings() {
  BUILDINGS.length = 0; bldSelectedUid = null; bldHoverUid = null;
  rebuildBuildings();
}
const PRESET_LAYOUT = [
  ['radar', 0, 0], ['hq', 6, 0], ['power_plant', 3, 1], ['refinery', 0, 2],
  ['depot', 6, 3], ['helipad', 9, 3], ['barracks', 5, 4], ['turret', 8, 5],
  ['extractor', 1, 6], ['factory', 4, 6], ['repair_bay', 7, 6], ['missile_turret', 0, 7],
];
function restoreBase() {
  clearAllBuildings();
  bldGlobalState = 'intact';
  const btn = document.getElementById('btn-state'); if (btn) btn.textContent = 'STATE · INTACT';
  cancelBuildMode(); setDemolishMode(false);
  const placed = [];
  for (const [type, dc, dr] of PRESET_LAYOUT) {
    const b = placeBuilding(type, bldBaseSite.col + dc, bldBaseSite.row + dr, 'intact', 'blue');
    if (b) placed.push(b);
  }
  rebuildBuildings();
  setStatus(`BASE RESTORED · ${placed.length} STRUCTURES`);
  return placed.length;
}

/* ---------------- 预置基地选址（确定性扫描：10×6 全可建，靠近地图中心、尽量少压物件） ---------------- */
function bldFindBaseSite() {
  const SW = 11, SH = 8, W = MAP_COLS, H = MAP_ROWS;
  const bad = new Int32Array((W + 1) * (H + 1));
  const obj = new Int32Array((W + 1) * (H + 1));
  const objCnt = new Int32Array(W * H);
  for (const o of MAP.objects) objCnt[o.row * W + o.col]++;
  for (let r = 0; r < H; r++) {
    let rb = 0, ro = 0;
    for (let c = 0; c < W; c++) {
      const i = r * W + c;
      let badc = 0;
      const m = MAP.mat[i];
      if (!(m === MAT.GRASS || m === MAT.DIRT || m === MAT.ROCK || m === MAT.SAND || m === MAT.SNOW) || MAP.slope[i] || MAP.cover[i] || MAP.pond[i] || MAP.lvl[i] !== 0) badc = 1;
      rb += badc; ro += objCnt[i];
      bad[(r + 1) * (W + 1) + (c + 1)] = bad[r * (W + 1) + (c + 1)] + rb;
      obj[(r + 1) * (W + 1) + (c + 1)] = obj[r * (W + 1) + (c + 1)] + ro;
    }
  }
  function sum(P, c, r, w, h) {
    const x0 = c, y0 = r, x1 = c + w, y1 = r + h;
    return P[y1 * (W + 1) + x1] - P[y0 * (W + 1) + x1] - P[y1 * (W + 1) + x0] + P[y0 * (W + 1) + x0];
  }
  let best = null, bestScore = Infinity;
  for (let r = 14; r <= H - SH - 14; r++) {
    for (let c = 14; c <= W - SW - 14; c++) {
      if (sum(bad, c, r, SW, SH) !== 0) continue;
      const nObj = sum(obj, c, r, SW, SH);
      const distC = Math.abs(c + SW / 2 - 128), distR = Math.abs(r + SH / 2 - 96);
      // 偏好靠近地图中心、少物件；同时避开紧邻水/路/陡坡的边角（视野干净）
      const score = distC + distR + nObj * 0.18;
      if (score < bestScore) { bestScore = score; best = { col: c, row: r }; }
    }
  }
  if (!best) best = { col: 116, row: 84 };   // 理论兜底（不应发生）
  bldBaseSite.col = best.col; bldBaseSite.row = best.row; bldBaseSite.cols = SW; bldBaseSite.rows = SH; bldBaseSite.score = Math.round(bestScore * 100) / 100;
  return bldBaseSite;
}
function focusBase() {
  // 按基地全部建筑精灵包围盒（屏幕逻辑 px）求中心，令基地整体居中（含高建筑顶部）
  if (!BUILDINGS.length) {
    panTarget.set(bldBaseSite.col + bldBaseSite.cols / 2 - HALF_W, 0, bldBaseSite.row + bldBaseSite.rows / 2 - HALF_D);
    updateCamera(); return;
  }
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const b of BUILDINGS) {
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    const cx = (b.col - bldBaseSite.col) + b.size[0] / 2, cz = (b.row - bldBaseSite.row) + b.size[1] / 2;
    const sx = 32 * (cx - cz), sy = 16 * (cx + cz);
    const top = sy - sp.topPx / 2;
    x0 = Math.min(x0, sx - 32 * b.size[0]); x1 = Math.max(x1, sx + 32 * b.size[0]);
    y0 = Math.min(y0, top); y1 = Math.max(y1, sy + 16 * b.size[1]);
  }
  const bcx = (x0 + x1) / 2, bcy = (y0 + y1) / 2;
  const px = bcx / 64 + bcy / 32, pz = -bcx / 64 + bcy / 32;
  panTarget.set(bldBaseSite.col + px - HALF_W - 0.18, 0, bldBaseSite.row + pz - HALF_D - 0.18);
  updateCamera();
}
function setZoom(z) {
  z = Math.min(1.6, Math.max(0.45, Number(z) || 1));
  camera.zoom = z;
  camera.updateProjectionMatrix();
  setText('ro-zoom', `${(11.75 * z).toFixed(2)}×`);
  return z;
}

/* ---------------- 蓝图 / 幽灵预览 ---------------- */
const BLD_BP_GEO = new THREE.BufferGeometry();
BLD_BP_GEO.setAttribute('position', new THREE.BufferAttribute(new Float32Array([
  -0.5, 0, -0.5, 0.5, 0, -0.5, 0.5, 0, 0.5, -0.5, 0, 0.5,
]), 3));
BLD_BP_GEO.setIndex([0, 1, 2, 0, 2, 3]);
const bldBpMat = new THREE.MeshBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.22, depthTest: false, depthWrite: false, side: THREE.DoubleSide });
const bldBpMesh = new THREE.Mesh(BLD_BP_GEO, bldBpMat);
bldBpMesh.renderOrder = 1100; bldBpMesh.visible = false; bldBpMesh.frustumCulled = false;
scene.add(bldBpMesh);
const bldBpLineMat = new THREE.LineBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.95, depthTest: false, depthWrite: false });
const bldBpLine = new THREE.LineLoop(BLD_BP_GEO, bldBpLineMat);
bldBpLine.renderOrder = 1101; bldBpLine.visible = false; bldBpLine.frustumCulled = false;
scene.add(bldBpLine);

function hideBldGhost() {
  bldGhostMesh.count = 0;
  bldBpMesh.visible = false; bldBpLine.visible = false;
  bldGhostState = null;
}
function refreshBldGhost(tile) {
  if (!bldBuildMode || !tile) { hideBldGhost(); return null; }
  const type = bldBuildMode.type, t = BLD_TYPES[type];
  const col = tile.c, row = tile.r;
  const res = bldCanPlaceAt(type, col, row);
  const b = { col, row, size: [t.size[0], t.size[1]], level: res.level };
  const tint = res.ok ? BLD_TINT_OK : BLD_TINT_BAD;
  // 蓝图地面菱形（占满 w×h 格）
  const wx = col + t.size[0] / 2 - HALF_W, wz = row + t.size[1] / 2 - HALF_D, wy = res.level * HEIGHT_STEP + 0.055;
  bldBpMesh.position.set(wx, wy, wz); bldBpMesh.scale.set(t.size[0], 1, t.size[1]);
  bldBpLine.position.set(wx, wy, wz); bldBpLine.scale.set(t.size[0], 1.06, t.size[1]);
  bldBpMat.color.copy(tint); bldBpLineMat.color.copy(tint);
  bldBpMat.opacity = res.ok ? 0.24 : 0.26;
  bldBpMesh.visible = true; bldBpLine.visible = true;
  // 幽灵建筑
  const sid = bldSpriteId(type, bldGlobalState, 'blue');
  placeBldMatrix(bldGhostLayer, 0, b, sid, 0.05);
  bldGhostLayer.mat.uniforms.uTint.value.copy(tint);
  bldGhostMesh.count = 1;
  bldGhostMesh.instanceMatrix.needsUpdate = true;
  bldGhostLayer.rectAttr.needsUpdate = true;
  bldGhostState = { type, col, row, ok: res.ok, reason: res.reason, level: res.level, spriteId: sid };
  return bldGhostState;
}

/* ---------------- 屏幕空间建筑拾取（按图集 alpha，从近到远） ---------------- */
const _pickV = new THREE.Vector3();
function bldAlphaAt(spriteId, u, v) {
  if (!bldAtlasReady) return true;
  const sp = BLD_SPR[spriteId]; if (!sp) return false;
  const r = sp.atlasRect;
  const px = Math.min(r[2] - 1, Math.max(0, Math.floor(u * r[2])));
  const py = Math.min(r[3] - 1, Math.max(0, Math.floor(v * r[3])));
  try {
    const ctx = bldCanvas.getContext('2d');
    return ctx.getImageData(r[0] + px, r[1] + py, 1, 1).data[3] > 96;
  } catch (_) { return true; }
}
function pickBuildingAt(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  const mx = clientX - rect.left, my = clientY - rect.top;
  const cands = []; const loose = [];
  for (const b of BUILDINGS) {
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    if (!sp) continue;
    const W = sp.atlasRect[2], H = sp.atlasRect[3];
    const [gx, gy, gz] = bldGroundAnchor(b);
    _pickV.set(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX)
      .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX);
    const depth = _pickV.dot(camOffset);
    _pickV.project(camera);
    const sx = (_pickV.x * 0.5 + 0.5) * rect.width, sy = (-_pickV.y * 0.5 + 0.5) * rect.height;
    const hw = W * BLD_S_PX * 0.5 * PPU * camera.zoom, hh = H * BLD_S_PX * 0.5 * PPU * camera.zoom;
    if (mx < sx - hw || mx > sx + hw || my < sy - hh || my > sy + hh) continue;
    const u = (mx - (sx - hw)) / (2 * hw), v = (my - (sy - hh)) / (2 * hh);
    const sid = bldSpriteId(b.type, b.state, b.accent);
    if (!bldAlphaAt(sid, u, v)) { loose.push({ b, depth }); continue; }
    cands.push({ b, depth });
  }
  cands.sort((a, b) => b.depth - a.depth);
  if (cands.length) return cands[0].b;
  // 镂空/细长结构（如采集井塔身中心）在包围盒内无实心像素时，退回最近的包围盒命中
  loose.sort((a, b) => b.depth - a.depth);
  return loose.length ? loose[0].b : null;
}

/* ---------------- 屏幕坐标工具（截图 / 自检用） ---------------- */
function bldScreenOf(b) {
  const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
  if (!sp) return null;
  const rect = renderer.domElement.getBoundingClientRect();
  const W = sp.atlasRect[2], H = sp.atlasRect[3];
  const [gx, gy, gz] = bldGroundAnchor(b);
  const v = new THREE.Vector3(gx, gy, gz)
    .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX)
    .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX).project(camera);
  const sx = rect.left + (v.x * 0.5 + 0.5) * rect.width, sy = rect.top + (-v.y * 0.5 + 0.5) * rect.height;
  const hw = W * BLD_S_PX * 0.5 * PPU * camera.zoom, hh = H * BLD_S_PX * 0.5 * PPU * camera.zoom;
  return { x: sx - hw, y: sy - hh, w: 2 * hw, h: 2 * hh, cx: sx, cy: sy };
}
function bldTileToScreen(col, row, level) {
  const rect = renderer.domElement.getBoundingClientRect();
  let L = level;
  if (L === undefined) { const i = row * MAP_COLS + col; L = MAP.lvl[i]; }
  const v = new THREE.Vector3(col + 0.5 - HALF_W, L * HEIGHT_STEP + 0.01, row + 0.5 - HALF_D).project(camera);
  return { x: rect.left + (v.x * 0.5 + 0.5) * rect.width, y: rect.top + (-v.y * 0.5 + 0.5) * rect.height };
}

/* ---------------- TARGET 读数 / 统计 / BUILD 面板 ---------------- */
const origUpdateTargetReadout = updateTargetReadout;
const BEL = {
  bld: document.getElementById('r-bld'), state: document.getElementById('r-bldstate'), fp: document.getElementById('r-bldfp'),
};
const BLD_ROW_TERRAIN = ['r-type', 'r-walk', 'r-obj'].map((id) => { const e = document.getElementById(id); return e ? e.closest('.kv') : null; });
const BLD_ROW_CARD = ['r-bld', 'r-bldstate', 'r-bldfp'].map((id) => { const e = document.getElementById(id); return e ? e.closest('.kv') : null; });
function bldShowTargetRows(mode) {
  // mode: 'terrain' → 原版地形读数（TYPE/HEIGHT/OBJECTS）；'building' → 建筑卡片（BUILDING/STATE/FOOTPRINT）
  for (const r of BLD_ROW_TERRAIN) if (r) r.style.display = mode === 'terrain' ? '' : 'none';
  for (const r of BLD_ROW_CARD) if (r) r.style.display = mode === 'building' ? '' : 'none';
}
function bldSetTargetRows(bld, tile, ghost) {
  const bldEl = document.getElementById('r-bld'), stEl = document.getElementById('r-bldstate'), fpEl = document.getElementById('r-bldfp');
  if (ghost) {
    const t = BLD_TYPES[ghost.type];
    bldShowTargetRows('building');
    if (bldEl) bldEl.textContent = `${t.nameZh} · ${t.name}`;
    if (stEl) { stEl.textContent = ghost.ok ? 'BLUEPRINT · OK' : `BLOCKED · ${ghost.reason}`; stEl.style.color = ghost.ok ? '#00e5ff' : '#ff7a4d'; }
    if (fpEl) fpEl.textContent = `${t.size[0]}×${t.size[1]} @ ${ghost.col},${ghost.row}`;
    return;
  }
  if (bld) {
    const t = BLD_TYPES[bld.type];
    bldShowTargetRows('building');
    if (bldEl) { bldEl.textContent = `${bld.nameZh} · ${bld.name}`; bldEl.style.color = bld.accent === 'red' ? '#ff8a7a' : '#00e5ff'; }
    if (stEl) {
      stEl.textContent = `${bld.state.toUpperCase()} · ${BLD_STATE_CN[bld.state]}`;
      stEl.style.color = bld.state === 'damaged' ? '#ff8a5c' : '#00e5ff';
    }
    if (fpEl) fpEl.textContent = `${bld.size[0]}×${bld.size[1]} @ ${bld.col},${bld.row} · LV${bld.level}`;
    return;
  }
  bldShowTargetRows('terrain');
  for (const id of ['r-bld', 'r-bldstate', 'r-bldfp']) { const e = document.getElementById(id); if (e) { e.textContent = '--'; e.style.color = ''; } }
}
function bldUpdateTarget(tile, bld, ghost) {
  if (bld) {
    origUpdateTargetReadout({ c: bld.col, r: bld.row });
    if (tile) { const cEl = document.getElementById('r-col'), rEl = document.getElementById('r-row'); if (cEl) cEl.textContent = tile.c; if (rEl) rEl.textContent = tile.r; }
    bldSetTargetRows(bld, tile, null);
  } else if (ghost) {
    origUpdateTargetReadout(tile);
    bldSetTargetRows(null, tile, ghost);
  } else if (tile && bldBuildMode) {
    origUpdateTargetReadout(tile);
    bldSetTargetRows(null, tile, null);
  } else {
    const cellBld = tile ? bldGetBuildingAtCell(tile.c, tile.r) : null;
    if (cellBld) { origUpdateTargetReadout(tile); bldSetTargetRows(cellBld, tile, null); }
    else { origUpdateTargetReadout(tile); bldSetTargetRows(null, tile, null); }
  }
}
function buildingStats() {
  let intact = 0, damaged = 0, cells = 0, red = 0;
  const byType = {};
  for (const b of BUILDINGS) {
    if (b.state === 'damaged') damaged++; else intact++;
    if (b.accent === 'red') red++;
    cells += b.size[0] * b.size[1];
    byType[b.type] = (byType[b.type] || 0) + 1;
  }
  return { total: BUILDINGS.length, intact, damaged, cells, red, types: Object.keys(byType).length, byType, removedObjects: bldRemovedObjects };
}
function updateBuildingStats() {
  const st = buildingStats();
  const e1 = document.getElementById('ro-buildings'), e2 = document.getElementById('ro-bldstates');
  if (e1) e1.textContent = `${st.total} · ${st.cells} CELLS`;
  if (e2) e2.textContent = `${st.intact} INTACT · ${st.damaged} DMG`;
}

/* ---------------- BUILD 面板交互 ---------------- */
function drawBuildIcons() {
  if (!bldAtlasReady) return;
  document.querySelectorAll('#build-grid canvas.bi-ic').forEach((cv) => {
    const sid = cv.dataset.sid;
    const sp = BLD_SPR[sid]; if (!sp) return;
    const r = sp.atlasRect;
    const side = Math.min(r[2], 200);
    const sx = r[0] + (r[2] - side) / 2, sy = r[1] + 1;
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(bldImg, sx, sy, side, side, 1, 1, cv.width - 2, cv.height - 2);
  });
}
function createBuildList() {
  const grid = document.getElementById('build-grid');
  if (!grid) return;
  grid.innerHTML = '';
  for (const t of BLD_TYPE_LIST) {
    const btn = document.createElement('button');
    btn.className = 'build-item';
    btn.dataset.type = t.type;
    btn.title = `${t.nameZh} ${t.name} · ${t.size[0]}×${t.size[1]}`;
    const cv = document.createElement('canvas');
    cv.className = 'bi-ic'; cv.width = 30; cv.height = 30; cv.dataset.sid = t.sprites.intact;
    const tx = document.createElement('span'); tx.className = 'bi-tx';
    const nm = document.createElement('b'); nm.textContent = BLD_SHORT[t.type] || t.nameZh;
    const sub = document.createElement('i'); sub.textContent = `${t.size[0]}×${t.size[1]} · ${BLD_CAT_SHORT[t.category] || t.category}`;
    tx.append(nm, sub);
    btn.append(cv, tx);
    btn.addEventListener('click', (e) => { e.preventDefault(); if (bldBuildMode && bldBuildMode.type === t.type) cancelBuildMode(); else setBuildMode(t.type); });
    grid.appendChild(btn);
  }
  drawBuildIcons();
}
function syncBuildPanel() {
  document.querySelectorAll('#build-grid .build-item').forEach((el) => {
    el.classList.toggle('active', !!(bldBuildMode && bldBuildMode.type === el.dataset.type));
  });
  const dbtn = document.getElementById('btn-demolish');
  if (dbtn) dbtn.classList.toggle('active', bldDemolishMode);
  const tag = document.getElementById('build-mode-tag');
  if (tag) tag.textContent = bldBuildMode ? '· PLACING' : (bldDemolishMode ? '· DEMOLISH' : '');
  renderer.domElement.style.cursor = bldBuildMode ? 'crosshair' : (bldDemolishMode ? 'cell' : 'default');
}
function setBuildMode(type) {
  if (!BLD_TYPES[type]) return;
  bldBuildMode = { type };
  setDemolishMode(false, true);
  bldHoverUid = null;
  syncBuildPanel();
  setStatus(`BLUEPRINT · ${BLD_TYPES[type].nameZh} · 左键放置 · 右键/Esc 取消`);
  if (bldHoverTile) { const g = refreshBldGhost(bldHoverTile); bldUpdateTarget(bldHoverTile, null, g); }
}
function cancelBuildMode() {
  if (!bldBuildMode) return;
  bldBuildMode = null; hideBldGhost();
  syncBuildPanel();
  setStatus('SYSTEM READY');
}
function setDemolishMode(v, silent) {
  bldDemolishMode = !!v;
  if (bldDemolishMode) { bldBuildMode = null; hideBldGhost(); }
  if (!silent) { syncBuildPanel(); if (bldDemolishMode) setStatus('DEMOLISH MODE · 左键/右键点击建筑拆除 · Esc 取消'); else setStatus('SYSTEM READY'); }
}

/* ---------------- 小地图建筑标记（包装 drawMinimap） ---------------- */
const origDrawMinimapBld = drawMinimap;
drawMinimap = function () {
  origDrawMinimapBld();
  if (!BUILDINGS.length || !mmPx) return;
  for (const b of BUILDINGS) {
    const x = mmOx + (b.col + b.size[0] / 2 + HALF_W) * mmPx;
    const y = mmOy + (b.row + b.size[1] / 2 + HALF_D) * mmPx;
    const s = b.size[0] >= 2 ? 3.2 : 2.2;
    mmCtx.fillStyle = b.state === 'damaged' ? '#ff8a3d' : (b.accent === 'red' ? '#ff5a44' : '#00e5ff');
    mmCtx.fillRect(x - s / 2, y - s / 2, s, s);
    mmCtx.fillStyle = 'rgba(0,0,0,0.55)';
    mmCtx.fillRect(x - s / 2 - 0.6, y - s / 2 - 0.6, s + 1.2, 1.0);
  }
};

/* ---------------- 画布指针 / 右键 / 键盘 ---------------- */
function bldDomReady() { return !!(bldMesh && renderer && renderer.domElement); }
renderer.domElement.addEventListener('pointermove', (e) => {
  if (e.pointerType === 'touch') return;
  bldHoverTile = pickTile(e.clientX, e.clientY);
  if (bldBuildMode) {
    hoverBox.visible = false;
    bldHoverUid = null;
    const g = refreshBldGhost(bldHoverTile);
    bldUpdateTarget(bldHoverTile, null, g);
    return;
  }
  hideBldGhost();
  const b = pickBuildingAt(e.clientX, e.clientY);
  bldHoverUid = b ? b.uid : null;
  if (b) {
    hoverBox.visible = false;
    bldUpdateTarget(bldHoverTile, b, null);
  } else if (bldHoverTile) {
    bldUpdateTarget(bldHoverTile, null, null);
  } else {
    bldUpdateTarget(null, null, null);
  }
});
renderer.domElement.addEventListener('pointerdown', (e) => {
  if (e.button === 2) return;
  if (e.pointerType === 'touch' && !bldBuildMode && !bldDemolishMode) return;
  bldHoverTile = pickTile(e.clientX, e.clientY);
  if (bldBuildMode) {
    e.preventDefault();
    if (!bldHoverTile) return;
    const res = bldCanPlaceAt(bldBuildMode.type, bldHoverTile.c, bldHoverTile.r);
    if (!res.ok) {
      if (e.pointerType !== 'touch') { refreshBldGhost(bldHoverTile); bldUpdateTarget(bldHoverTile, null, bldGhostState); }
      setStatus(`BLOCKED · ${res.reason}`);
      return;
    }
    const t = bldBuildMode.type;
    const b = placeBuilding(t, bldHoverTile.c, bldHoverTile.r, bldGlobalState, 'blue');
    if (b) {
      if (e.pointerType === 'touch') { cancelBuildMode(); updateBuildingStats(); return; }
      const g = refreshBldGhost(bldHoverTile);
      bldUpdateTarget(bldHoverTile, null, g);
    }
    return;
  }
  const b = pickBuildingAt(e.clientX, e.clientY);
  if (b) {
    e.preventDefault();
    if (bldDemolishMode) { removeBuilding(b.uid); bldHoverUid = null; return; }
    bldSelectedUid = b.uid;
    bldHoverTile = { c: b.col, r: b.row };
    updateTargetReadout(bldHoverTile);
    bldSetTargetRows(b, bldHoverTile, null);
    setStatus(`SELECTED · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除`);
  }
});
renderer.domElement.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  if (bldBuildMode) { cancelBuildMode(); setStatus('BLUEPRINT CANCELLED'); return; }
  const b = pickBuildingAt(e.clientX, e.clientY);
  if (b) { removeBuilding(b.uid); hideBldGhost(); return; }
  if (bldDemolishMode) { setDemolishMode(false); }
});
renderer.domElement.addEventListener('pointerleave', (e) => {
  if (e.pointerType === 'touch') return;
  bldHoverTile = null; bldHoverUid = null;
  hideBldGhost();
  bldSetTargetRows(null, null, null);
});
window.addEventListener('keydown', (e) => {
  if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName)) return;
  if (e.key === 'Escape') { if (bldBuildMode) { cancelBuildMode(); setStatus('BLUEPRINT CANCELLED'); } else if (bldDemolishMode) setDemolishMode(false); }
  else if (e.key === 'r' || e.key === 'R') { focusBase(); }
  else if (e.key === 'x' || e.key === 'X') { if (bldSelectedUid) { const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) { setBuildingState(b.uid, b.state === 'intact' ? 'damaged' : 'intact'); updateTargetReadout(bldHoverTile || { c: b.col, r: b.row }); } } }
});
// 阻止 canvas 长按菜单（移动端）
renderer.domElement.addEventListener('touchstart', () => {}, { passive: true });

// TARGET 默认重写入口（供截图 / 自检脚本直接调用）
function updateTargetReadoutBld(tile) {
  if (!tile) { origUpdateTargetReadout(null); bldSetTargetRows(null, null, null); return; }
  if (bldBuildMode) { origUpdateTargetReadout(tile); const g = refreshBldGhost(tile); bldSetTargetRows(null, tile, g); return; }
  origUpdateTargetReadout(tile);
  const b = bldGetBuildingAtCell(tile.c, tile.r);
  bldSetTargetRows(b, tile, null);
}

/* ---------------- 启动：选址 → 预置基地 → 默认视角 ---------------- */
function initBuildings() {
  createBuildList();
  const btnState = document.getElementById('btn-state');
  if (btnState) btnState.addEventListener('click', () => setAllState(bldGlobalState === 'intact' ? 'damaged' : 'intact'));
  const btnDem = document.getElementById('btn-demolish');
  if (btnDem) btnDem.addEventListener('click', () => { if (bldBuildMode) cancelBuildMode(); setDemolishMode(!bldDemolishMode); });
  const btnReset = document.getElementById('btn-reset');
  if (btnReset) btnReset.addEventListener('click', () => { restoreBase(); focusBase(); });
  bldFindBaseSite();
  const n = restoreBase();
  focusBase();
  syncBuildPanel();
  updateBuildingStats();
  bldSetTargetRows(null, null, null);
  window.__BUILD_INFO__ = { base: bldBaseSite, placed: n };
}

/* ---------------- 调试 / 自检钩子 ---------------- */
const BLD_API = {
  meta: BLD_META, types: BLD_TYPES, typeList: BLD_TYPE_LIST, sprites: BLD_SPR,
  buildings: BUILDINGS, baseSite: bldBaseSite, presetLayout: PRESET_LAYOUT,
  canPlaceAt: bldCanPlaceAt, cellReason: bldCellReason, place: placeBuilding, placeBuilding,
  remove: removeBuilding, demolishAt, demolishAtCell: demolishAt, removeBuildingAt: demolishAt,
  getBuildingAtCell: bldGetBuildingAtCell, pickBuildingAt,
  clearAll: clearAllBuildings, restoreBase, resetBase: restoreBase, focusBase, findBaseSite: bldFindBaseSite,
  setAllState, setBuildingState, stats: buildingStats, updateStats: updateBuildingStats,
  setBuildMode, cancelBuildMode, setDemolishMode, refreshGhost: refreshBldGhost, hideGhost: hideBldGhost, setZoom,
  get buildMode() { return bldBuildMode; }, get demolishMode() { return bldDemolishMode; },
  get selectedUid() { return bldSelectedUid; }, get ghostState() { return bldGhostState; },
  get globalState() { return bldGlobalState; },
  mesh: bldMesh, ghostMesh: bldGhostMesh, bpMesh: bldBpMesh, bpLine: bldBpLine,
  atlas: { w: BLD_AW, h: BLD_AH, ready: () => bldAtlasReady },
  updateTarget: updateTargetReadoutBld,
  screenOf: bldScreenOf, tileToScreen: bldTileToScreen,
  setZoom,
  spriteId: bldSpriteId,
};
window.__BUILDINGS = BLD_API;
Object.assign(window.__TACTICAL, {
  buildings: BUILDINGS, BUILD: BLD_API, BUILD_TYPES: BLD_TYPES, BUILD_SPR: BLD_SPR,
  placeBuilding, demolishAt, removeBuilding, canPlaceAt: bldCanPlaceAt, getBuildingAtCell: bldGetBuildingAtCell,
  pickBuildingAt, setAllState, setBuildingState, buildingStats, restoreBase, clearAllBuildings, focusBase,
  setBuildMode, cancelBuildMode, setDemolishMode, bldMesh, bldGhostMesh, bldBpMesh,
  updateTargetReadout: updateTargetReadoutBld, _origUpdateTargetReadout: origUpdateTargetReadout, setZoom, screenOf: bldScreenOf, tileToScreen: bldTileToScreen,
});
initBuildings();