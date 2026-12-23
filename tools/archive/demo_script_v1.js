import * as THREE from 'three';

/* ============================================================
 *  一、Mobile 自检测（沿用原版）
 * ============================================================ */
function detectMobile() {
  const ua = navigator.userAgent || '';
  const uaMobile = /Android|iPhone|iPad|iPod|Mobile|Windows Phone|BlackBerry|Opera Mini|IEMobile|Kindle|Silk/i.test(ua);
  const iPadOS = /Macintosh/i.test(ua) && (navigator.maxTouchPoints || 0) > 1;
  let coarse = false;
  try { coarse = window.matchMedia('(pointer: coarse)').matches; } catch (_) {}
  return uaMobile || iPadOS || coarse;
}
function refreshMobileClass() {
  document.body.classList.toggle('mobile', detectMobile());
}
refreshMobileClass();


/* ============================================================
 *  二、地块类型定义（对应 build/terrain_atlas.json → types）
 * ============================================================ */
const TileType = {
  EMPTY: 0,
  GRASS: 1,
  WATER: 2,
  MOUNTAIN: 3,
  ROAD: 4,
  SAND: 5,
  FOREST: 6,
  ROCK: 7,
  DIRT: 8,
};

const TILE_TYPES = {
  [TileType.EMPTY]:    { name: '空',   color: '#1e1e22', walkable: true,  height: 0,    sprites: ['void'] },
  [TileType.GRASS]:    { name: '草地', color: '#3a7d44', walkable: true,  height: 0,    sprites: ['grass_a', 'grass_b', 'grass_c', 'grass_d'] },
  [TileType.WATER]:    { name: '水域', color: '#2b5d8a', walkable: false, height: 0,    sprites: ['water_0', 'water_1', 'water_2', 'water_3'], frames: 4, fps: 4 },
  [TileType.MOUNTAIN]: { name: '山地', color: '#6b6b6b', walkable: false, height: 0.94, sprites: ['mountain_a', 'mountain_b', 'mountain_c'] },
  [TileType.ROAD]:     { name: '道路', color: '#4a4a52', walkable: true,  height: 0,    autotile: true },
  [TileType.SAND]:     { name: '沙地', color: '#b09a68', walkable: true,  height: 0,    sprites: ['sand_a', 'sand_b', 'sand_c'] },
  [TileType.FOREST]:   { name: '森林', color: '#2f5e3a', walkable: false, height: 0,    sprites: ['forest_a', 'forest_b', 'forest_c'] },
  [TileType.ROCK]:     { name: '岩石', color: '#5a6068', walkable: true,  height: 0,    sprites: ['rock_a', 'rock_b', 'rock_c'] },
  [TileType.DIRT]:     { name: '泥土', color: '#6b563f', walkable: true,  height: 0,    sprites: ['dirt_a', 'dirt_b', 'dirt_c'] },
};

const DEFAULT_TILE_TYPE = TileType.EMPTY;

/* 图集元数据（由 tools/gen_terrain_atlas.py 写入 terrain_atlas.json） */
const ATLAS = {
  cols: 8, rows: 5,
  cellW: 128, cellH: 192,     // 物理 px（2× 导出）
  logicalW: 64, logicalH: 96, // 逻辑 px
  anchorX: 64, anchorY: 160,  // 脚下菱形中心（物理 px）
  // 精灵名 → [col,row]
  idx: __SPRITE_INDEX__,
};

const SPRITE_PX = Math.SQRT2 / 64;             // 1 逻辑 px = 0.022097 world units
const SPRITE_W = 64 * SPRITE_PX;               // 64 逻辑px = √2
const SPRITE_H = 96 * SPRITE_PX;               // 96 逻辑px = 1.5√2


/* ============================================================
 *  三、地图数据
 * ============================================================ */
const MAP = {
  cols: 256,
  rows: 192,
  tileSize: 1,
  tiles: new Uint8Array(256 * 192).fill(DEFAULT_TILE_TYPE),
  variant: new Uint8Array(256 * 192),
};
const HALF_W = (MAP.cols * MAP.tileSize) / 2;
const HALF_D = (MAP.rows * MAP.tileSize) / 2;
const SQRT1_2 = Math.SQRT1_2;

const LOCKED_ZOOM = 11.75;
const PIXELS_PER_UNIT = 73.2;

function idx(col, row) { return row * MAP.cols + col; }
function inBounds(col, row) { return col >= 0 && col < MAP.cols && row >= 0 && row < MAP.rows; }
function getTile(col, row) {
  if (!inBounds(col, row)) return DEFAULT_TILE_TYPE;
  return MAP.tiles[idx(col, row)];
}


/* ============================================================
 *  四、程序化示例地图（256×192，种子固定）
 * ============================================================ */
function makeRng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeGridNoise(seed, gw, gh) {
  const rng = makeRng(seed);
  const g = new Float32Array(gw * gh);
  for (let i = 0; i < g.length; i++) g[i] = rng();
  return function (x, y) {
    const fx = x * gw, fy = y * gh;
    let x0 = Math.floor(fx), y0 = Math.floor(fy);
    let tx = fx - x0, ty = fy - y0;
    tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
    const xa = ((x0 % gw) + gw) % gw, xb = (xa + 1) % gw;
    const ya = ((y0 % gh) + gh) % gh, yb = (ya + 1) % gh;
    const a = g[ya * gw + xa], b = g[ya * gw + xb], c = g[yb * gw + xa], d = g[yb * gw + xb];
    return (a + (b - a) * tx) * (1 - ty) + (c + (d - c) * tx) * ty;
  };
}

function makeFbm(seed, layers) {
  const parts = layers.map((L, i) => [makeGridNoise(seed + i * 131, L[0], L[1]), L[2]]);
  let wsum = 0; for (const p of parts) wsum += p[1];
  return function (x, y) {
    let s = 0;
    for (const p of parts) s += p[0](x, y) * p[1];
    return s / wsum;
  };
}

function hash2(x, y, s) {
  let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s + 1, 1442695041)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h = h ^ (h >>> 16);
  return (h >>> 0) / 4294967296;
}

let MAP_MTN_FIELD = null;

function generateMap() {
  const C = MAP.cols, R = MAP.rows, T = MAP.tiles;
  const elev  = makeFbm(1337, [[6, 5, 0.55], [12, 9, 0.30], [24, 18, 0.15]]);
  const moist = makeFbm(2024, [[4, 3, 0.55], [9, 7, 0.45]]);
  const mtnN  = makeFbm(777,  [[6, 5, 0.50], [12, 9, 0.30], [24, 18, 0.20]]);
  const forN  = makeFbm(909,  [[7, 5, 0.55], [14, 10, 0.45]]);
  const rockN = makeFbm(4242, [[7, 5, 0.65], [14, 10, 0.35]]);
  const mtnField = new Float32Array(C * R);
  MAP_MTN_FIELD = mtnField;
  T.fill(TileType.EMPTY);

  // ---- 1) 水体：湖泊盆地 + 蜿蜒河流 ----
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const u = c / C, v = r / R;
      const e = elev(u, v);
      if (e < 0.405) { T[idx(c, r)] = TileType.WATER; continue; }
    }
  }
  for (let r = 12; r < R - 12; r++) {
    const fade = Math.min(1, (r - 12) / 14, (R - 12 - r) / 14);
    const rx = C * (0.565 + 0.080 * Math.sin(r * 0.070 + 0.6) + 0.040 * Math.sin(r * 0.019 + 2.1));
    const half = 1.55 * fade + 0.2;
    for (let c = Math.floor(rx - half); c <= Math.ceil(rx + half); c++) {
      if (inBounds(c, r)) T[idx(c, r)] = TileType.WATER;
    }
  }

  const isW = (c, r) => inBounds(c, r) && T[idx(c, r)] === TileType.WATER;

  // ---- 2) 沙滩：1 圈必选 + 2 圈渐隐 ----
  const sandMark = new Uint8Array(C * R);
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    if (T[idx(c, r)] === TileType.WATER) continue;
    let near = false;
    for (let dy = -1; dy <= 1 && !near; dy++) for (let dx = -1; dx <= 1; dx++) {
      if ((dx || dy) && isW(c + dx, r + dy)) { near = true; break; }
    }
    if (near) sandMark[idx(c, r)] = 1;
  }
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    if (T[idx(c, r)] === TileType.WATER || sandMark[idx(c, r)]) continue;
    let near = false;
    for (let dy = -1; dy <= 1 && !near; dy++) for (let dx = -1; dx <= 1; dx++) {
      if ((dx || dy) && inBounds(c + dx, r + dy) && sandMark[idx(c + dx, r + dy)]) { near = true; break; }
    }
    if (near && hash2(c, r, 51) < 0.42) sandMark[idx(c, r)] = 2;
  }
  for (let i = 0; i < C * R; i++) if (sandMark[i]) T[i] = TileType.SAND;
  // 沙滩封闭孔洞填充：从边界泛洪（只能走非沙非水格），到不了的陆格 = 被沙/水包围 → 填成沙
  {
    const reach = new Uint8Array(C * R);
    const q = [];
    const push = (c, r) => {
      const i = idx(c, r);
      const t = T[i];
      if (reach[i] || t === TileType.SAND) return;   // 仅沙格阻挡；水格可穿行，避免把湖中岛/河弯陆地误填
      reach[i] = 1; q.push(i);
    };
    for (let c = 0; c < C; c++) { push(c, 0); push(c, R - 1); }
    for (let r = 0; r < R; r++) { push(0, r); push(C - 1, r); }
    while (q.length) {
      const i = q.pop(); const c = i % C, r = (i / C) | 0;
      if (c > 0) push(c - 1, r);
      if (c < C - 1) push(c + 1, r);
      if (r > 0) push(c, r - 1);
      if (r < R - 1) push(c, r + 1);
    }
    // 只填“小孔”（封闭区域 ≤ 6 格）；被沙环围住的湖心岛等大块陆地保持原样
    const done = new Uint8Array(C * R);
    for (let i0 = 0; i0 < C * R; i0++) {
      if (reach[i0] || done[i0]) continue;
      const t = T[i0];
      if (t === TileType.SAND || t === TileType.WATER) continue;
      const comp = [i0]; done[i0] = 1;
      for (let k = 0; k < comp.length; k++) {
        const i = comp[k]; const c = i % C, r = (i / C) | 0;
        const cand = [c > 0 ? i - 1 : -1, c < C - 1 ? i + 1 : -1, r > 0 ? i - C : -1, r < R - 1 ? i + C : -1];
        for (const j of cand) {
          if (j < 0 || done[j] || reach[j]) continue;
          const tj = T[j];
          if (tj === TileType.SAND || tj === TileType.WATER) continue;
          done[j] = 1; comp.push(j);
        }
      }
      if (comp.length <= 6) for (const j of comp) T[j] = TileType.SAND;
    }
  }

  // ---- 3) 山地 / 岩石 / 森林 / 泥土 / 草地 ----
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      if (T[i] === TileType.WATER || T[i] === TileType.SAND) continue;
      const u = c / C, v = r / R;
      const m = mtnN(u, v);
      mtnField[i] = m;
      if (m > 0.606) { T[i] = TileType.MOUNTAIN; continue; }
      if (m > 0.574) { T[i] = TileType.ROCK; continue; }
      if (rockN(u, v) > 0.665) { T[i] = TileType.ROCK; continue; }
      const f = forN(u, v);
      if (f > 0.610) { T[i] = TileType.FOREST; continue; }
      const mo = moist(u, v);
      if (mo < 0.375) { T[i] = TileType.DIRT; continue; }
      T[i] = TileType.GRASS;
    }
  }

  // ---- 3b) 清理椒盐孤立斑块：非草地格若 8 邻域无同类，则回归邻域多数 ----
  for (let pass = 0; pass < 4; pass++) {
    const src = T.slice();
    for (let r = 1; r < R - 1; r++) {
      for (let c = 1; c < C - 1; c++) {
        const i = idx(c, r);
        const t = src[i];
        if (t === TileType.GRASS || t === TileType.WATER || t === TileType.SAND) continue;
        let same = 0;
        const nb = {};
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          const v = src[idx(c + dx, r + dy)];
          if (v === t) same++;
          nb[v] = (nb[v] || 0) + 1;
        }
        if (same < 2) {
          // 零散小斑块（<3 格）回归邻域多数绿地类
          let best = TileType.GRASS, bestN = 0;
          for (const k of [TileType.GRASS, TileType.DIRT, TileType.ROCK, TileType.FOREST]) {
            if ((nb[k] || 0) > bestN) { bestN = nb[k]; best = k; }
          }
          T[i] = best;
        }
      }
    }
  }

  // ---- 3c) 连通域过滤：过小的 DIRT/ROCK/FOREST 斑块整体回归草地 ----
  {
    const MIN_SIZE = {};
    MIN_SIZE[TileType.FOREST] = 6;
    MIN_SIZE[TileType.ROCK] = 6;
    MIN_SIZE[TileType.DIRT] = 14;
    const seen = new Uint8Array(C * R);
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = idx(c, r); const t = T[i];
      if (seen[i] || !MIN_SIZE[t]) continue;
      const stack = [i]; seen[i] = 1; const cells = [i];
      while (stack.length) {
        const j = stack.pop(); const jc = j % C, jr = (j / C) | 0;
        const cand = [jc + 1 < C ? j + 1 : -1, jc > 0 ? j - 1 : -1, jr + 1 < R ? j + C : -1, jr > 0 ? j - C : -1];
        for (const k of cand) {
          if (k < 0 || seen[k] || T[k] !== t) continue;
          seen[k] = 1; stack.push(k); cells.push(k);
        }
      }
      if (cells.length < MIN_SIZE[t]) for (const k of cells) T[k] = TileType.GRASS;
    }
  }

  // ---- 4) 道路网：Bresenham 阶梯式四邻接路径（保证共边连通 → 自动拼接 16 向掩码）----
  const wp = [
    [28, 152], [92, 160], [168, 144], [214, 100], [206, 38],
    [140, 24], [62, 34], [26, 84], [118, 92], [150, 110],
  ];
  const pairs = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 0], [8, 1], [8, 5], [8, 3], [9, 2], [9, 8]];
  const roadSet = new Set();
  function route(a, b) {
    let x = a[0], y = a[1];
    const x1 = b[0], y1 = b[1];
    const nx = Math.abs(x1 - x), ny = Math.abs(y1 - y);
    const sx = Math.sign(x1 - x), sy = Math.sign(y1 - y);
    let ix = 0, iy = 0;
    let err = nx - ny;
    roadSet.add(idx(x, y));
    while (ix < nx || iy < ny) {
      const e2 = 2 * err;
      if (e2 > -ny && ix < nx) { err -= ny; x += sx; ix++; roadSet.add(idx(x, y)); }
      else if (iy < ny) { err += nx; y += sy; iy++; roadSet.add(idx(x, y)); }
    }
  }
  for (const [a, b] of pairs) route(wp[a], wp[b]);
  // 每个路口放一个小广场（3×3 里面清掉山石林地）
  for (const p of wp) {
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const c = p[0] + dx, r = p[1] + dy;
      if (inBounds(c, r) && Math.abs(dx) + Math.abs(dy) <= 1) roadSet.add(idx(c, r));
    }
  }
  for (const i of roadSet) T[i] = TileType.ROAD;

  // ---- 5) 变体选择（打破重复）----
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      const t = T[i];
      const def = TILE_TYPES[t];
      if (!def || !def.sprites) continue;
      let v = Math.floor(hash2(c, r, t * 17) * def.sprites.length);
      if (t === TileType.GRASS) {
        // 加权：草地以干净变体为主，磨损土斑（c）仅少量点缀，避免满地棕点
        const gh = hash2(c, r, 471);
        v = gh < 0.50 ? 0 : gh < 0.78 ? 1 : gh < 0.88 ? 2 : 3;
      }
      if (t === TileType.MOUNTAIN) {
        // 山体深处用雪峰 / 双峰，边缘用岩石主峰
        const m = mtnField[i];
        if (m > 0.648) v = hash2(c, r, 99) < 0.55 ? 1 : 2;
        else v = hash2(c, r, 98) < 0.5 ? 0 : 2;
      }
      MAP.variant[i] = v % def.sprites.length;
    }
  }
}


/* ============================================================
 *  五、场景与相机（与原版一致：ISO 2:1 / PITCH 30° / YAW 45°）
 * ============================================================ */
const viewport = document.getElementById('viewport');

const scene = new THREE.Scene();
scene.background = new THREE.Color('#020a0f');

const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 1000);

const DIST  = 100;
const PITCH = THREE.MathUtils.degToRad(30);
const YAW   = THREE.MathUtils.degToRad(45);

const camOffset = new THREE.Vector3(
  DIST * Math.cos(PITCH) * Math.sin(YAW),
  DIST * Math.sin(PITCH),
  DIST * Math.cos(PITCH) * Math.cos(YAW)
);

const panTarget = new THREE.Vector3(0, 0, 0);

function updateCamera() {
  camera.position.copy(panTarget).add(camOffset);
  camera.lookAt(panTarget);
  camera.updateMatrixWorld(true);
}
updateCamera();

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
viewport.appendChild(renderer.domElement);


/* ============================================================
 *  六、精灵图集实例化渲染（1 个 draw call）
 * ============================================================ */
generateMap();

// 相机基向量（平移不改变朝向，取一次即可）
const CAM_R = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).normalize();
const CAM_U = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1).normalize();
const CAM_N = new THREE.Vector3().crossVectors(CAM_R, CAM_U).normalize();

// 脚底菱形中心 → 单元格中心的竖向偏移：(80-48)=32 逻辑px
const ANCHOR_LIFT = 32 * SPRITE_PX; // = 0.7071

const tileGeo = new THREE.PlaneGeometry(1, 1);
const TILE_COUNT = MAP.cols * MAP.rows;
const cellArray = new Float32Array(TILE_COUNT * 2);
const cellAttr = new THREE.InstancedBufferAttribute(cellArray, 2);
tileGeo.setAttribute('aCell', cellAttr);

const atlasUniform = { value: null };
const tileMat = new THREE.ShaderMaterial({
  uniforms: {
    uAtlas: atlasUniform,
    uGrid: { value: new THREE.Vector2(ATLAS.cols, ATLAS.rows) },
  },
  vertexShader: /* glsl */`
    attribute vec2 aCell;
    varying vec2 vUv;
    varying vec2 vCell;
    void main() {
      vUv = uv;
      vCell = aCell;
      vec4 wp = instanceMatrix * vec4(position, 1.0);
      gl_Position = projectionMatrix * modelViewMatrix * wp;
    }
  `,
  fragmentShader: /* glsl */`
    uniform sampler2D uAtlas;
    uniform vec2 uGrid;
    varying vec2 vUv;
    varying vec2 vCell;
    void main() {
      vec2 cuv = vec2((vCell.x + vUv.x) / uGrid.x, (vCell.y + 1.0 - vUv.y) / uGrid.y);
      vec4 c = texture2D(uAtlas, cuv);
      if (c.a < 0.5) discard;
      gl_FragColor = vec4(c.rgb, 1.0);
    }
  `,
  depthTest: true,
  depthWrite: true,
});

const tileMesh = new THREE.InstancedMesh(tileGeo, tileMat, TILE_COUNT);
tileMesh.frustumCulled = false;
scene.add(tileMesh);

// 载入内嵌图集
(function loadAtlas() {
  const img = new Image();
  img.onload = function () {
    const tex = new THREE.Texture(img);
    tex.flipY = false;
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.NearestFilter;
    tex.generateMipmaps = false;
    tex.colorSpace = THREE.NoColorSpace;
    tex.needsUpdate = true;
    atlasUniform.value = tex;
    buildTypeSwatches(img);
    document.getElementById('ro-status') && (document.getElementById('ro-status').textContent = 'ATLAS ONLINE');
  };
  img.src = ATLAS_URL;
})();

const _m4 = new THREE.Matrix4();
const _vx = new THREE.Vector3(), _vy = new THREE.Vector3();
const _pos = new THREE.Vector3();

function setInstanceTransform(i, col, row) {
  const x = (col + 0.5) * MAP.tileSize - HALF_W;
  const z = (row + 0.5) * MAP.tileSize - HALF_D;
  _vx.copy(CAM_R).multiplyScalar(SPRITE_W);
  _vy.copy(CAM_U).multiplyScalar(SPRITE_H);
  _m4.makeBasis(_vx, _vy, CAM_N);
  _pos.set(x + CAM_U.x * ANCHOR_LIFT, CAM_U.y * ANCHOR_LIFT, z + CAM_U.z * ANCHOR_LIFT);
  _m4.setPosition(_pos);
  tileMesh.setMatrixAt(i, _m4);
}

const SPRITE = ATLAS.idx;
const waterInstances = [];

function roadMaskAt(col, row) {
  let mask = 0;
  if (getTile(col, row - 1) === TileType.ROAD) mask |= 1; // N
  if (getTile(col + 1, row) === TileType.ROAD) mask |= 2; // E
  if (getTile(col, row + 1) === TileType.ROAD) mask |= 4; // S
  if (getTile(col - 1, row) === TileType.ROAD) mask |= 8; // W
  return mask;
}

function cellForTile(col, row) {
  const i = idx(col, row);
  const type = MAP.tiles[i];
  const def = TILE_TYPES[type] || TILE_TYPES[DEFAULT_TILE_TYPE];
  if (type === TileType.ROAD) {
    const mask = roadMaskAt(col, row);
    MAP.variant[i] = mask;
    return SPRITE['road_' + mask];
  }
  if (type === TileType.WATER) return SPRITE['water_0'];
  const v = MAP.variant[i] % def.sprites.length;
  return SPRITE[def.sprites[v]];
}

// 初始化全部实例
for (let row = 0; row < MAP.rows; row++) {
  for (let col = 0; col < MAP.cols; col++) {
    const i = idx(col, row);
    setInstanceTransform(i, col, row);
    const cell = cellForTile(col, row);
    cellArray[i * 2] = cell[0];
    cellArray[i * 2 + 1] = cell[1];
    if (MAP.tiles[i] === TileType.WATER) waterInstances.push(i);
  }
}
tileMesh.instanceMatrix.needsUpdate = true;
cellAttr.needsUpdate = true;

// 水域帧动画
let waterFrame = 0;
let waterAcc = 0;
function stepWater(dt) {
  waterAcc += dt;
  const period = 1 / (TILE_TYPES[TileType.WATER].fps || 4);
  if (waterAcc < period) return;
  waterAcc = waterAcc % period;
  waterFrame = (waterFrame + 1) % (TILE_TYPES[TileType.WATER].frames || 4);
  const cell = SPRITE['water_' + waterFrame];
  for (let k = 0; k < waterInstances.length; k++) {
    const i = waterInstances[k];
    cellArray[i * 2] = cell[0];
    cellArray[i * 2 + 1] = cell[1];
  }
  cellAttr.needsUpdate = true;
}

function setTile(col, row, type) {
  if (!inBounds(col, row)) return;
  const i = idx(col, row);
  const prev = MAP.tiles[i];
  MAP.tiles[i] = type;
  let cell = cellForTile(col, row);
  // 维护水域动画成员表，避免「改走的水格被水帧动画覆写 / 新水格停在第 0 帧」
  if (type === TileType.WATER) {
    cell = SPRITE['water_' + waterFrame];
    if (prev !== TileType.WATER && waterInstances.indexOf(i) < 0) waterInstances.push(i);
  } else if (prev === TileType.WATER) {
    const k = waterInstances.indexOf(i);
    if (k >= 0) waterInstances.splice(k, 1);
  }
  cellArray[i * 2] = cell[0];
  cellArray[i * 2 + 1] = cell[1];
  cellAttr.needsUpdate = true;
  // 相邻道路掩码可能变化
  const nbrs = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  for (const [dx, dy] of nbrs) {
    const c = col + dx, r = row + dy;
    if (inBounds(c, r) && MAP.tiles[idx(c, r)] === TileType.ROAD) {
      const j = idx(c, r);
      const cc = cellForTile(c, r);
      cellArray[j * 2] = cc[0];
      cellArray[j * 2 + 1] = cc[1];
    }
  }
  cellAttr.needsUpdate = true;
  updateMinimapPixel(col, row);
}


/* ============================================================
 *  七、网格分界线（FUI 战术网格叠层）
 * ============================================================ */
const gridVerts = [];
const yLine = 0.005;

for (let c = 0; c <= MAP.cols; c++) {
  const x = c * MAP.tileSize - HALF_W;
  gridVerts.push(x, yLine, -HALF_D, x, yLine, HALF_D);
}
for (let r = 0; r <= MAP.rows; r++) {
  const z = r * MAP.tileSize - HALF_D;
  gridVerts.push(-HALF_W, yLine, z, HALF_W, yLine, z);
}

const gridGeo = new THREE.BufferGeometry();
gridGeo.setAttribute('position', new THREE.Float32BufferAttribute(gridVerts, 3));

const gridLines = new THREE.LineSegments(
  gridGeo,
  new THREE.LineBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.085, depthWrite: false })
);
gridLines.renderOrder = 2;
scene.add(gridLines);


/* ============================================================
 *  八、格子高亮框
 * ============================================================ */
function makeTileBox(color, opacity) {
  const s = MAP.tileSize / 2;
  const verts = [
    -s, 0, -s,  s, 0, -s,
     s, 0, -s,  s, 0,  s,
     s, 0,  s, -s, 0,  s,
    -s, 0,  s, -s, 0, -s,
  ];
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
  const mat = new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthTest: false });
  const box = new THREE.LineSegments(geo, mat);
  box.position.y = 0.02;
  box.visible = false;
  box.renderOrder = 5;
  box.frustumCulled = false;
  scene.add(box);
  return box;
}

const hoverBox = makeTileBox(0x00e5ff, 0.6);

function placeBox(box, tile) {
  if (!tile) { box.visible = false; return; }
  box.visible = true;
  const x = (tile.col + 0.5) * MAP.tileSize - HALF_W;
  const z = (tile.row + 0.5) * MAP.tileSize - HALF_D;
  box.position.set(x, 0.02, z);
}


/* ============================================================
 *  九、拾取（仅读数）
 * ============================================================ */
const raycaster = new THREE.Raycaster();
const pointerNDC = new THREE.Vector2();
const groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const hitPoint = new THREE.Vector3();

function screenToGround(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

  raycaster.setFromCamera(pointerNDC, camera);
  const ok = raycaster.ray.intersectPlane(groundPlane, hitPoint);
  return ok ? hitPoint.clone() : null;
}

function groundToTile(p) {
  if (!p) return null;
  const col = Math.floor((p.x + HALF_W) / MAP.tileSize);
  const row = Math.floor((p.z + HALF_D) / MAP.tileSize);
  if (!inBounds(col, row)) return null;
  return { col, row };
}

function setText(id, txt) {
  const el = document.getElementById(id);
  if (el) el.textContent = txt;
}

function updateTargetReadout(tile) {
  if (!tile) {
    setText('r-col', '--'); setText('r-row', '--');
    setText('r-type', '--'); setText('r-walk', '--');
    return;
  }
  const type = getTile(tile.col, tile.row);
  const def = TILE_TYPES[type] || TILE_TYPES[DEFAULT_TILE_TYPE];

  setText('r-col', tile.col);
  setText('r-row', tile.row);
  setText('r-type', def.name);
  setText('r-walk', def.walkable ? 'YES' : 'NO');

  const walkEl = document.getElementById('r-walk');
  if (walkEl) walkEl.classList.toggle('warn', !def.walkable);
}


/* ============================================================
 *  十、小地图
 * ============================================================ */
const minimapCanvas = document.getElementById('minimap');
const minimapCtx = minimapCanvas.getContext('2d');
const minimapWrap = document.getElementById('minimap-wrap');

const minimapStatic = document.createElement('canvas');
const minimapStaticCtx = minimapStatic.getContext('2d');

let minimapW = 0, minimapH = 0;

function buildMinimapStatic() {
  const iw = MAP.cols, ih = MAP.rows;
  minimapStatic.width = iw;
  minimapStatic.height = ih;

  const img = minimapStaticCtx.createImageData(iw, ih);
  const data = img.data;

  for (let r = 0; r < ih; r++) {
    for (let c = 0; c < iw; c++) {
      const def = TILE_TYPES[MAP.tiles[idx(c, r)]] || TILE_TYPES[DEFAULT_TILE_TYPE];
      const col = new THREE.Color(def.color);
      const i = (r * iw + c) * 4;
      data[i]     = Math.round(col.r * 255);
      data[i + 1] = Math.round(col.g * 255);
      data[i + 2] = Math.round(col.b * 255);
      data[i + 3] = 255;
    }
  }
  minimapStaticCtx.putImageData(img, 0, 0);
}

function updateMinimapPixel(col, row) {
  if (!minimapStatic.width) return;
  const def = TILE_TYPES[MAP.tiles[idx(col, row)]] || TILE_TYPES[DEFAULT_TILE_TYPE];
  minimapStaticCtx.fillStyle = def.color;
  minimapStaticCtx.fillRect(col, row, 1, 1);
}

function resizeMinimap() {
  const dpr = Math.min(window.devicePixelRatio, 2);
  const cssW = minimapWrap.clientWidth;
  if (!cssW) return;

  const cssH = Math.round(cssW * (MAP.rows / MAP.cols));

  minimapCanvas.style.width  = cssW + 'px';
  minimapCanvas.style.height = cssH + 'px';
  minimapCanvas.width  = Math.round(cssW * dpr);
  minimapCanvas.height = Math.round(cssH * dpr);

  minimapCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  minimapW = cssW;
  minimapH = cssH;
}

function drawMinimap() {
  if (!minimapW || !minimapH) return;

  minimapCtx.clearRect(0, 0, minimapW, minimapH);
  minimapCtx.imageSmoothingEnabled = false;
  minimapCtx.drawImage(minimapStatic, 0, 0, minimapW, minimapH);

  const ndcCorners = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  const pts = [];

  for (const [nx, ny] of ndcCorners) {
    pointerNDC.set(nx, ny);
    raycaster.setFromCamera(pointerNDC, camera);
    if (raycaster.ray.intersectPlane(groundPlane, hitPoint)) {
      const col = (hitPoint.x + HALF_W) / MAP.tileSize;
      const row = (hitPoint.z + HALF_D) / MAP.tileSize;
      pts.push([
        col * minimapW / MAP.cols,
        row * minimapH / MAP.rows,
      ]);
    }
  }

  if (pts.length === 4) {
    minimapCtx.beginPath();
    minimapCtx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < 4; i++) minimapCtx.lineTo(pts[i][0], pts[i][1]);
    minimapCtx.closePath();

    minimapCtx.fillStyle = 'rgba(0,229,255,0.14)';
    minimapCtx.fill();

    minimapCtx.strokeStyle = '#00e5ff';
    minimapCtx.lineWidth = 1.5;
    minimapCtx.stroke();
  }
}

minimapCanvas.addEventListener('pointerdown', (e) => {
  e.preventDefault();
  e.stopPropagation();

  const rect = minimapCanvas.getBoundingClientRect();
  const mx = (e.clientX - rect.left) / rect.width;
  const my = (e.clientY - rect.top) / rect.height;

  const x = mx * MAP.cols * MAP.tileSize - HALF_W;
  const z = my * MAP.rows * MAP.tileSize - HALF_D;

  panTarget.x = x;
  panTarget.z = z;
  clampPan();
  updateCamera();
});

new ResizeObserver(resizeMinimap).observe(minimapWrap);
window.addEventListener('resize', resizeMinimap);


/* ============================================================
 *  十一、画布交互：仅 hover / 触摸读数
 * ============================================================ */
renderer.domElement.addEventListener('pointermove', (e) => {
  const tile = groundToTile(screenToGround(e));
  if (e.pointerType !== 'touch') {
    placeBox(hoverBox, tile);
  }
  updateTargetReadout(tile);
});

renderer.domElement.addEventListener('pointerdown', (e) => {
  const tile = groundToTile(screenToGround(e));
  updateTargetReadout(tile);
  if (e.pointerType !== 'touch') {
    placeBox(hoverBox, tile);
  }
});

renderer.domElement.addEventListener('pointerleave', () => {
  placeBox(hoverBox, null);
  updateTargetReadout(null);
});

renderer.domElement.addEventListener('pointercancel', () => {
  placeBox(hoverBox, null);
  updateTargetReadout(null);
});

renderer.domElement.addEventListener('wheel', (e) => e.preventDefault(), { passive: false });


/* ============================================================
 *  十二、边缘滚动
 * ============================================================ */
const edge = { top: false, bottom: false, left: false, right: false };
const padEdge = { top: false, bottom: false, left: false, right: false };
const EDGE_MARGIN = 24;

const egTop    = document.getElementById('eg-top');
const egBottom = document.getElementById('eg-bottom');
const egLeft   = document.getElementById('eg-left');
const egRight  = document.getElementById('eg-right');

function dirState() {
  return {
    top:    edge.top    || padEdge.top,
    bottom: edge.bottom || padEdge.bottom,
    left:   edge.left   || padEdge.left,
    right:  edge.right  || padEdge.right,
  };
}

function refreshEdgeIndicators() {
  const d = dirState();
  egTop.classList.toggle('active',    d.top);
  egBottom.classList.toggle('active', d.bottom);
  egLeft.classList.toggle('active',   d.left);
  egRight.classList.toggle('active',  d.right);
}

function updateEdgeFromMouse(e) {
  const w = window.innerWidth;
  const h = window.innerHeight;

  edge.left   = e.clientX < EDGE_MARGIN;
  edge.right  = e.clientX > w - EDGE_MARGIN;
  edge.top    = e.clientY < EDGE_MARGIN;
  edge.bottom = e.clientY > h - EDGE_MARGIN;

  refreshEdgeIndicators();
}

function clearEdge() {
  edge.left = edge.right = edge.top = edge.bottom = false;
  refreshEdgeIndicators();
}

window.addEventListener('mousemove', updateEdgeFromMouse);
window.addEventListener('mouseleave', clearEdge);
document.documentElement.addEventListener('mouseleave', clearEdge);
document.addEventListener('pointerleave', clearEdge);
document.addEventListener('mouseout', (e) => {
  if (e.relatedTarget === null) clearEdge();
});
window.addEventListener('blur', clearEdge);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) clearEdge();
});

document.querySelectorAll('.pad-btn').forEach((btn) => {
  const dir = btn.dataset.dir;
  const set = (v) => {
    padEdge[dir] = v;
    btn.classList.toggle('active', v);
    refreshEdgeIndicators();
  };
  btn.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    e.stopPropagation();
    try { btn.setPointerCapture(e.pointerId); } catch (_) {}
    set(true);
  });
  btn.addEventListener('pointerup', (e) => { e.preventDefault(); set(false); });
  btn.addEventListener('pointercancel', () => set(false));
  btn.addEventListener('contextmenu', (e) => e.preventDefault());
  btn.addEventListener('touchstart', (e) => e.preventDefault(), { passive: false });
});

const EDGE_SPEED = 6;

function clampPan() {
  panTarget.x = Math.max(-HALF_W, Math.min(HALF_W, panTarget.x));
  panTarget.z = Math.max(-HALF_D, Math.min(HALF_D, panTarget.z));
}

function applyEdgeScroll(dt) {
  const d = dirState();
  if (!d.left && !d.right && !d.top && !d.bottom) return;

  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const up    = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
  const rightGround = new THREE.Vector3(right.x, 0, right.z).normalize();
  const upGround    = new THREE.Vector3(up.x,    0, up.z).normalize();

  const step = EDGE_SPEED * dt;

  if (d.left)   panTarget.addScaledVector(rightGround, -step);
  if (d.right)  panTarget.addScaledVector(rightGround,  step);
  if (d.top)    panTarget.addScaledVector(upGround,     step * 2);
  if (d.bottom) panTarget.addScaledVector(upGround,    -step * 2);

  clampPan();
  updateCamera();
}


/* ============================================================
 *  十三、尺寸适配
 * ============================================================ */
function resize() {
  const w = viewport.clientWidth;
  const h = viewport.clientHeight;
  if (!w || !h) return;

  const worldW = w / PIXELS_PER_UNIT;
  const worldH = h / PIXELS_PER_UNIT;

  camera.left   = -worldW / 2;
  camera.right  =  worldW / 2;
  camera.top    =  worldH / 2;
  camera.bottom = -worldH / 2;
  camera.zoom   = 1;
  camera.updateProjectionMatrix();

  renderer.setSize(w, h);
}

new ResizeObserver(resize).observe(viewport);
window.addEventListener('resize', () => {
  refreshMobileClass();
  resize();
  resizeMinimap();
});
window.addEventListener('orientationchange', () => {
  setTimeout(() => {
    refreshMobileClass();
    resize();
    resizeMinimap();
  }, 120);
});
resize();


/* ============================================================
 *  十四、全屏
 * ============================================================ */
const btnFullscreen = document.getElementById('btn-fullscreen');

function isFullscreen() {
  return !!(document.fullscreenElement || document.webkitFullscreenElement);
}

function toggleFullscreen() {
  if (!isFullscreen()) {
    const el = document.documentElement;
    const req = el.requestFullscreen || el.webkitRequestFullscreen;
    if (req) {
      try {
        const p = req.call(el);
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } catch (_) {}
    }
  } else {
    const exit = document.exitFullscreen || document.webkitExitFullscreen;
    if (exit) {
      try {
        const p = exit.call(document);
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } catch (_) {}
    }
  }
}

function refreshFullscreenButton() {
  if (!btnFullscreen) return;
  const fs = isFullscreen();
  btnFullscreen.textContent = fs ? '⛶ EXIT FULLSCREEN' : '⛶ FULLSCREEN';
  btnFullscreen.classList.toggle('active', fs);
  requestAnimationFrame(() => {
    refreshMobileClass();
    resize();
    resizeMinimap();
  });
}

btnFullscreen.addEventListener('click', toggleFullscreen);
document.addEventListener('fullscreenchange', refreshFullscreenButton);
document.addEventListener('webkitfullscreenchange', refreshFullscreenButton);
refreshFullscreenButton();


/* ============================================================
 *  十五、键盘：R 重置 / F 全屏
 * ============================================================ */
window.addEventListener('keydown', (e) => {
  if (e.key === 'r' || e.key === 'R') {
    panTarget.set(0, 0, 0);
    updateCamera();
  } else if (e.key === 'f' || e.key === 'F') {
    if (!e.repeat) toggleFullscreen();
  }
});


/* ============================================================
 *  十六、渲染循环
 * ============================================================ */
let frameCount = 0;
let fpsTimer = 0;
let lastTime = performance.now();

function animate(t) {
  requestAnimationFrame(animate);

  const dt = Math.min((t - lastTime) / 1000, 0.05);
  lastTime = t;

  applyEdgeScroll(dt);
  stepWater(dt);

  frameCount++;
  if (t - fpsTimer > 500) {
    const fps = Math.round(frameCount * 1000 / (t - fpsTimer));
    setText('ro-fps', fps);
    frameCount = 0;
    fpsTimer = t;
  }

  renderer.render(scene, camera);
  drawMinimap();
}
requestAnimationFrame(animate);


/* ============================================================
 *  十七、初始化 & FUI 读数
 * ============================================================ */
buildMinimapStatic();
resizeMinimap();

// 左侧 TILE TYPES 列表（用图集缩略图作为色块）
function createTypeRows() {
  const listEl = document.getElementById('type-list');
  listEl.innerHTML = '';
  const entries = Object.entries(TILE_TYPES);

  for (const [id, def] of entries) {
    const row = document.createElement('div');
    row.className = 'type-row';

    const sw = document.createElement('canvas');
    sw.className = 'swatch';
    sw.width = 32;
    sw.height = 48;
    sw.dataset.typeId = id;
    sw.dataset.color = def.color;

    const name = document.createElement('span');
    name.className = 'tname';
    name.textContent = def.name;

    const tid = document.createElement('span');
    tid.className = 'tid';
    tid.textContent = '#' + id;

    row.append(sw, name, tid);
    listEl.appendChild(row);
  }
  document.getElementById('type-count').textContent = entries.length;
  return listEl;
}

function buildTypeSwatches(atlasImg) {
  document.querySelectorAll('#type-list canvas.swatch').forEach((cv) => {
    const id = Number(cv.dataset.typeId);
    const def = TILE_TYPES[id];
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, cv.width, cv.height);
    let sname = null;
    if (def.sprites) sname = def.sprites[0];
    else if (def.autotile) sname = 'road_5'; // 直路（N|S）展示
    if (!sname || !SPRITE[sname]) {
      ctx.fillStyle = cv.dataset.color;
      ctx.fillRect(8, 16, 16, 16);
      return;
    }
    const [sc, sr] = SPRITE[sname];
    ctx.drawImage(atlasImg, sc * ATLAS.cellW, sr * ATLAS.cellH, ATLAS.cellW, ATLAS.cellH, 0, 0, 32, 48);
  });
}

createTypeRows();
setText('ro-zoom', LOCKED_ZOOM.toFixed(2) + '×');

function updateClock() {
  const d = new Date();
  const hh = String(d.getUTCHours()).padStart(2, '0');
  const mm = String(d.getUTCMinutes()).padStart(2, '0');
  const ss = String(d.getUTCSeconds()).padStart(2, '0');
  setText('ro-time', `${hh}:${mm}:${ss}`);
}
updateClock();
setInterval(updateClock, 1000);

// 调试钩子（截图自检用）
window.__TACTICAL = { MAP, TILE_TYPES, SPRITE, camera, panTarget, updateCamera, setTile, cellArray, waterInstances };