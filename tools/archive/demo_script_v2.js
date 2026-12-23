/* =====================================================================
 *  TACTICAL GRID // TERRAIN v2  —  demo runtime
 *  地形 = 材质 × 高度等级(0..3) 的台地柱体精灵 + 自然搭接边缘；树木/灌木/巨石 = 独立物件层
 *  投影与原版一致：OrthographicCamera, ISO 2:1, PITCH 30°, YAW 45°, PPU 73.2
 * ===================================================================== */
import * as THREE from 'three';

/* =====================================================================
 *  一、常量
 * ===================================================================== */
const ATLAS_META = __ATLAS_META__;
const SPR = ATLAS_META.index;

const PPU = 73.2;
const PX = 1 / PPU;
const MAP_COLS = 256, MAP_ROWS = 192;
const HALF_W = MAP_COLS / 2, HALF_D = MAP_ROWS / 2;
const ATLAS_COLS = 8, ATLAS_ROWS = 8;
const CELL_PX = 128, CELL_PY = 192;

const HEIGHT_STEP = ATLAS_META.heightStep;   // 每级高度对应的世界单位（0.4082）
const MAX_LEVEL = 3;

const MAT = { VOID: 0, GRASS: 1, WATER: 2, ROCK: 3, ROAD: 4, SAND: 5, DIRT: 6 };
const MAT_INFO = {};
ATLAS_META.materials.forEach((m) => { MAT_INFO[m.id] = m; });
const MAT_COLOR = {};
ATLAS_META.materials.forEach((m) => { MAT_COLOR[m.id] = hexToRgb(m.color); });
const ATLAS_URL = window.__ATLAS_URL__ || '';

/* ---- Mobile 自检测（与原版一致：UA / pointer:coarse / iPadOS 触摸点） ---- */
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

/* =====================================================================
 *  二、工具函数
 * ===================================================================== */
function hexToRgb(h) {
  h = h.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function makeRng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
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
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const smoothstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

/* =====================================================================
 *  三、地图数据 & 程序化生成（材质 + 高度 + 物件）
 * ===================================================================== */
const MAP = {
  cols: MAP_COLS, rows: MAP_ROWS,
  mat: new Uint8Array(MAP_COLS * MAP_ROWS),
  lvl: new Uint8Array(MAP_COLS * MAP_ROWS),
  fringe: new Uint8Array(MAP_COLS * MAP_ROWS),
  variant: new Uint16Array(MAP_COLS * MAP_ROWS),
  objects: [],
};
const idx = (c, r) => r * MAP_COLS + c;
const inBounds = (c, r) => c >= 0 && r >= 0 && c < MAP_COLS && r < MAP_ROWS;

function generateMap() {
  const C = MAP_COLS, R = MAP_ROWS;
  const mat = MAP.mat, lvl = MAP.lvl;
  const elev = makeFbm(1337, [[4, 3, 0.55], [9, 7, 0.30], [18, 12, 0.15]]);
  const rockN = makeFbm(777, [[6, 4, 0.50], [12, 8, 0.30], [24, 16, 0.20]]);
  const moist = makeFbm(2024, [[4, 3, 0.55], [9, 7, 0.45]]);
  const forN = makeFbm(909, [[6, 4, 0.60], [12, 8, 0.40]]);
  mat.fill(MAT.VOID); lvl.fill(0);

  // ---- 1) 高度场 + 水体：低洼处成湖，蜿蜒河流 ----
  const H1 = 0.575, H2 = 0.640, H3 = 0.700;
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const u = c / C, v = r / R;
      const e = elev(u, v);
      const i = idx(c, r);
      if (e < 0.405) { mat[i] = MAT.WATER; lvl[i] = 0; continue; }
      lvl[i] = e > H3 ? 3 : e > H2 ? 2 : e > H1 ? 1 : 0;
    }
  }
  for (let r = 12; r < R - 12; r++) {
    const fade = Math.min(1, (r - 12) / 14, (R - 12 - r) / 14);
    const rx = C * (0.565 + 0.080 * Math.sin(r * 0.070 + 0.6) + 0.040 * Math.sin(r * 0.019 + 2.1));
    const half = 1.55 * fade + 0.2;
    for (let c = Math.floor(rx - half); c <= Math.ceil(rx + half); c++) {
      if (inBounds(c, r)) { const i = idx(c, r); mat[i] = MAT.WATER; lvl[i] = 0; }
    }
  }
  const isW = (c, r) => inBounds(c, r) && mat[idx(c, r)] === MAT.WATER;
  // 高度平滑：去掉 1 格大小的高低噪点（3×3 邻域同高不足 3 格则取邻域多数）
  for (let pass = 0; pass < 2; pass++) {
    const snap = lvl.slice();
    for (let r = 1; r < R - 1; r++) for (let c = 1; c < C - 1; c++) {
      const i = idx(c, r);
      if (mat[i] === MAT.WATER) continue;
      const cnt = [0, 0, 0, 0];
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const j = idx(c + dx, r + dy);
        if (mat[j] === MAT.WATER) cnt[0]++; else cnt[snap[j]]++;
      }
      if (cnt[snap[i]] <= 3) {
        let best = snap[i], bn = 0;
        for (let k = 0; k < 4; k++) if (cnt[k] > bn) { bn = cnt[k]; best = k; }
        lvl[i] = best;
      }
    }
  }

  // ---- 2) 沙滩：水边 1 圈必选 + 2 圈随机；并把沙滩里的孤立小孔填成沙 ----
  const sandMark = new Uint8Array(C * R);
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    if (mat[idx(c, r)] === MAT.WATER) continue;
    let near = false;
    for (let dy = -1; dy <= 1 && !near; dy++) for (let dx = -1; dx <= 1; dx++) {
      if ((dx || dy) && isW(c + dx, r + dy)) { near = true; break; }
    }
    if (near) sandMark[idx(c, r)] = 1;
  }
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    const i = idx(c, r);
    if (mat[i] === MAT.WATER || sandMark[i]) continue;
    let near = false;
    for (let dy = -1; dy <= 1 && !near; dy++) for (let dx = -1; dx <= 1; dx++) {
      if ((dx || dy) && inBounds(c + dx, r + dy) && sandMark[idx(c + dx, r + dy)] === 1) { near = true; break; }
    }
    if (near && hash2(c, r, 51) < 0.42) sandMark[i] = 2;
  }
  for (let i = 0; i < C * R; i++) {
    if (sandMark[i]) { mat[i] = MAT.SAND; lvl[i] = Math.min(lvl[i], 1); }
  }
  {
    const reach = new Uint8Array(C * R);
    const q = [];
    const push = (c, r) => {
      const i = idx(c, r);
      if (reach[i] || mat[i] === MAT.SAND) return;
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
    const done = new Uint8Array(C * R);
    for (let i0 = 0; i0 < C * R; i0++) {
      if (reach[i0] || done[i0]) continue;
      const t = mat[i0];
      if (t === MAT.SAND || t === MAT.WATER) continue;
      const comp = [i0]; done[i0] = 1;
      for (let k = 0; k < comp.length; k++) {
        const i = comp[k]; const c = i % C, r = (i / C) | 0;
        const cand = [c > 0 ? i - 1 : -1, c < C - 1 ? i + 1 : -1, r > 0 ? i - C : -1, r < R - 1 ? i + C : -1];
        for (const j of cand) {
          if (j < 0 || done[j] || reach[j]) continue;
          const tj = mat[j];
          if (tj === MAT.SAND || tj === MAT.WATER) continue;
          done[j] = 1; comp.push(j);
        }
      }
      if (comp.length <= 6) for (const j of comp) { mat[j] = MAT.SAND; lvl[j] = Math.min(lvl[j], 1); }
    }
  }

  // 去掉孤立的沙格（4 邻中沙/水不足 2 格）：避免草地/岩石里出现单格沙斑
  {
    const snap = mat.slice();
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      if (snap[i] !== MAT.SAND) continue;
      let n = 0;
      if (c > 0 && (snap[i - 1] === MAT.SAND || snap[i - 1] === MAT.WATER)) n++;
      if (c < C - 1 && (snap[i + 1] === MAT.SAND || snap[i + 1] === MAT.WATER)) n++;
      if (r > 0 && (snap[i - C] === MAT.SAND || snap[i - C] === MAT.WATER)) n++;
      if (r < R - 1 && (snap[i + C] === MAT.SAND || snap[i + C] === MAT.WATER)) n++;
      if (n < 2) mat[i] = MAT.GRASS;
    }
  }

  // ---- 3) 材质：草地 / 岩石 / 泥土（高度越高越容易出露岩石）----
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      if (mat[i] === MAT.WATER || mat[i] === MAT.SAND) continue;
      const u = c / C, v = r / R;
      const L = lvl[i];
      if (rockN(u, v) > 0.672 - 0.036 * L) { mat[i] = MAT.ROCK; continue; }
      if (moist(u, v) < 0.372 && L <= 1) { mat[i] = MAT.DIRT; continue; }
      mat[i] = MAT.GRASS;
    }
  }
  {
    const MIN_SIZE = {};
    MIN_SIZE[MAT.ROCK] = 10;
    MIN_SIZE[MAT.DIRT] = 14;
    const seen = new Uint8Array(C * R);
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = idx(c, r); const t = mat[i];
      if (seen[i] || !MIN_SIZE[t]) continue;
      const stack = [i]; seen[i] = 1; const cells = [i];
      while (stack.length) {
        const j = stack.pop(); const jc = j % C, jr = (j / C) | 0;
        const cand = [jc + 1 < C ? j + 1 : -1, jc > 0 ? j - 1 : -1, jr + 1 < R ? j + C : -1, jr > 0 ? j - C : -1];
        for (const k of cand) {
          if (k < 0 || seen[k] || mat[k] !== t) continue;
          seen[k] = 1; stack.push(k); cells.push(k);
        }
      }
      if (cells.length < MIN_SIZE[t]) for (const k of cells) mat[k] = MAT.GRASS;
    }
  }

  // ---- 4) 道路：Bresenham 阶梯式四邻接路径；路口小广场；路经之处铲平为高度 0 ----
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
    let ix = 0, iy = 0, err = nx - ny;
    roadSet.add(idx(x, y));
    while (ix < nx || iy < ny) {
      const e2 = 2 * err;
      if (e2 > -ny && ix < nx) { err -= ny; x += sx; ix++; roadSet.add(idx(x, y)); }
      else if (iy < ny) { err += nx; y += sy; iy++; roadSet.add(idx(x, y)); }
    }
  }
  for (const [a, b] of pairs) route(wp[a], wp[b]);
  for (const p of wp) {
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const c = p[0] + dx, r = p[1] + dy;
      if (inBounds(c, r) && Math.abs(dx) + Math.abs(dy) <= 1) roadSet.add(idx(c, r));
    }
  }
  for (const i of roadSet) { mat[i] = MAT.ROAD; lvl[i] = 0; }

  // ---- 5) 物件层：树木（松/阔叶）、灌木、巨石 —— 独立物件，不改变地形材质 ----
  const objs = MAP.objects;
  objs.length = 0;
  for (let r = 2; r < R - 2; r++) {
    for (let c = 2; c < C - 2; c++) {
      const i = idx(c, r);
      const m = mat[i], L = lvl[i];
      const u = c / C, v = r / R;
      const h1 = hash2(c, r, 9001), h2 = hash2(c, r, 9002), h3 = hash2(c, r, 9003), h4 = hash2(c, r, 9004);
      if (m === MAT.GRASS && L <= 2) {
        let p = smoothstep(0.500, 0.640, forN(u, v));
        if (L === 1) p *= 0.80; else if (L === 2) p *= 0.45;
        const oakShare = 0.22 + 0.35 * smoothstep(0.45, 0.62, moist(u, v));
        if (h1 < p) {
          const n = h2 < p * 0.42 ? 2 : 1;
          for (let k = 0; k < n; k++) {
            const isOak = hash2(c, r, 9100 + k) < oakShare;
            let name;
            const sz = hash2(c, r, 9200 + k);
            if (isOak) name = sz < 0.42 ? 'oak_a' : sz < 0.78 ? 'oak_b' : 'oak_s';
            else name = sz < 0.30 ? 'pine_s' : sz < 0.72 ? 'pine_m' : 'pine_l';
            if (L === 2 && sz < 0.5) name = h3 < 0.5 ? 'pine_s' : 'bush_a';
            const ox = k === 0 ? (h3 - 0.5) * 0.36 : (h4 - 0.5) * 0.5;
            const oz = k === 0 ? (h4 - 0.5) * 0.36 : (h3 - 0.5) * 0.5;
            objs.push({ col: c, row: r, name, dx: ox, dz: oz, k });
          }
        } else if (h1 < p + 0.045 && L <= 1) {
          objs.push({ col: c, row: r, name: h3 < 0.55 ? 'bush_a' : 'bush_b', dx: (h2 - 0.5) * 0.4, dz: (h4 - 0.5) * 0.4, k: 0 });
        }
      } else if (m === MAT.ROCK) {
        if (h1 < 0.085) {
          const name = h2 < 0.4 ? 'boulder_a' : h2 < 0.72 ? 'boulder_b' : 'pebbles';
          objs.push({ col: c, row: r, name, dx: (h3 - 0.5) * 0.42, dz: (h4 - 0.5) * 0.42, k: 0 });
        }
      } else if (m === MAT.DIRT) {
        if (h1 < 0.035) objs.push({ col: c, row: r, name: 'pebbles', dx: (h3 - 0.5) * 0.4, dz: (h4 - 0.5) * 0.4, k: 0 });
      } else if (m === MAT.SAND) {
        if (h1 < 0.015) objs.push({ col: c, row: r, name: 'boulder_b', dx: (h3 - 0.5) * 0.4, dz: (h4 - 0.5) * 0.4, k: 0 });
      }
    }
  }
}

/* =====================================================================
 *  四、精灵选择规则
 * ===================================================================== */
function fringeAt(c, r) {
  const i = idx(c, r);
  const m = MAP.mat[i], L = MAP.lvl[i];
  const diff = (mc, mr) => {
    if (!inBounds(mc, mr)) return false;
    const j = idx(mc, mr);
    return MAP.mat[j] !== m || MAP.lvl[j] !== L;
  };
  return (diff(c, r - 1) ? 1 : 0) | (diff(c - 1, r) ? 2 : 0);
}
function roadMaskAt(c, r) {
  const isR = (cc, rr) => inBounds(cc, rr) && MAP.mat[idx(cc, rr)] === MAT.ROAD;
  return (isR(c, r - 1) ? 1 : 0) | (isR(c + 1, r) ? 2 : 0) | (isR(c, r + 1) ? 4 : 0) | (isR(c - 1, r) ? 8 : 0);
}
function cellForTile(c, r) {
  const i = idx(c, r);
  const m = MAP.mat[i], L = MAP.lvl[i];
  if (m === MAT.VOID) return SPR.void;
  if (m === MAT.WATER) return SPR['water_' + (MAP.variant[i] % 4)];
  if (m === MAT.ROAD) { const mask = roadMaskAt(c, r); MAP.variant[i] = mask; return SPR['road_' + mask]; }
  const key = MAT_INFO[m].key.toLowerCase();
  if (L === 0) { const f = fringeAt(c, r); MAP.fringe[i] = f; return SPR[`${key}_f${f}`]; }
  return SPR[`${key}_h${L}`];
}

/* =====================================================================
 *  五、Three.js 场景 / 相机
 * ===================================================================== */
const viewport = document.getElementById('viewport');
const scene = new THREE.Scene();
scene.background = new THREE.Color('#020a0f');

const DIST = 100;
const PITCH = 30 * Math.PI / 180;
const YAW = 45 * Math.PI / 180;
const camOffset = new THREE.Vector3(
  Math.cos(PITCH) * Math.sin(YAW),
  Math.sin(PITCH),
  Math.cos(PITCH) * Math.cos(YAW)
).multiplyScalar(DIST);

const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 1000);
const panTarget = new THREE.Vector3(0, 0, 0);
function updateCamera() {
  camera.position.copy(panTarget).add(camOffset);
  camera.lookAt(panTarget);
  camera.updateMatrixWorld(true);
}
updateCamera();

const CAM_R = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
const CAM_U = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
const CAM_N = new THREE.Vector3().crossVectors(CAM_R, CAM_U);   // 朝向相机

const renderer = new THREE.WebGLRenderer({ antialias: false, alpha: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
renderer.domElement.style.display = 'block';
renderer.domElement.style.width = '100%';
renderer.domElement.style.height = '100%';
viewport.insertBefore(renderer.domElement, viewport.firstChild);

function resize() {
  const w = Math.max(1, viewport.clientWidth), h = Math.max(1, viewport.clientHeight);
  renderer.setSize(w, h, false);
  camera.left = -w * PX / 2; camera.right = w * PX / 2;
  camera.top = h * PX / 2; camera.bottom = -h * PX / 2;
  camera.updateProjectionMatrix();
  resizeMinimap();
}
new ResizeObserver(resize).observe(viewport);
window.addEventListener('resize', () => { refreshMobileClass(); resize(); });
window.addEventListener('orientationchange', () => { refreshMobileClass(); resize(); });

/* =====================================================================
 *  六、图集纹理 & 实例化渲染
 * ===================================================================== */
const SPRITE_W = Math.SQRT2;          // √2 世界单位 = 128 atlas px
const SPRITE_H = 1.5 * Math.SQRT2;    // 1.5√2 世界单位 = 192 atlas px
const ANCHOR_LIFT = Math.SQRT2 / 2;   // 0.7071

const VERT = /* glsl */`
  attribute vec2 aCell;
  varying vec2 vUv;
  varying vec2 vCell;
  void main() {
    vUv = uv;
    vCell = aCell;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;
const FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uGrid;
  varying vec2 vUv;
  varying vec2 vCell;
  void main() {
    vec2 cuv = vec2((vCell.x + vUv.x) / uGrid.x, (vCell.y + 1.0 - vUv.y) / uGrid.y);
    vec4 c = texture2D(uAtlas, cuv);
    if (c.a < 0.5) discard;
    gl_FragColor = c;
  }
`;

const texture = new THREE.Texture();
const atlasImg = new Image();
atlasImg.onload = () => {
  texture.image = atlasImg;
  texture.flipY = false;
  texture.magFilter = THREE.NearestFilter;
  texture.minFilter = THREE.NearestFilter;
  texture.generateMipmaps = false;
  texture.colorSpace = THREE.NoColorSpace;
  texture.needsUpdate = true;
  buildTypeSwatches(atlasImg);
  setStatus('ATLAS ONLINE');
};
atlasImg.src = ATLAS_URL;

const shaderMat = new THREE.ShaderMaterial({
  uniforms: { uAtlas: { value: texture }, uGrid: { value: new THREE.Vector2(ATLAS_COLS, ATLAS_ROWS) } },
  vertexShader: VERT,
  fragmentShader: FRAG,
});

const TILE_COUNT = MAP_COLS * MAP_ROWS;
const cellArray = new Float32Array(TILE_COUNT * 2);
const waterInstances = [];
const tileGeo = new THREE.PlaneGeometry(1, 1);
const cellAttr = new THREE.InstancedBufferAttribute(cellArray, 2);
tileGeo.setAttribute('aCell', cellAttr);
const tileMesh = new THREE.InstancedMesh(tileGeo, shaderMat, TILE_COUNT);
tileMesh.frustumCulled = false;
scene.add(tileMesh);

const _m4 = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _bR = CAM_R.clone().multiplyScalar(SPRITE_W);
const _bU = CAM_U.clone().multiplyScalar(SPRITE_H);
function placeInstance(mesh, i, wx, wy, wz) {
  _pos.set(wx, wy, wz).addScaledVector(CAM_U, ANCHOR_LIFT);
  _m4.makeBasis(_bR, _bU, CAM_N);
  _m4.setPosition(_pos.x, _pos.y, _pos.z);
  mesh.setMatrixAt(i, _m4);
}

let objMesh = null;
const OBJ_EPS = 0.035;   // 物件朝相机方向多抬的深度，稳定压在自己地块的地形之上

// 物件锚点必须落在所在格的「顶面中心」= 地面中心 + 世界竖直高度 L × HEIGHT_STEP，
// 否则台地上的树/石会掉到山脚（比顶面低 32/64/96 图集 px）。
function placeObjectInstance(k) {
  const o = MAP.objects[k];
  const L = MAP.lvl[idx(o.col, o.row)];
  _pos.set(o.col + 0.5 - HALF_W + o.dx, L * HEIGHT_STEP, o.row + 0.5 - HALF_D + o.dz)
      .addScaledVector(CAM_U, ANCHOR_LIFT)
      .addScaledVector(CAM_N, OBJ_EPS * (1 + (o.k || 0) * 0.6));
  _m4.makeBasis(_bR, _bU, CAM_N);
  _m4.setPosition(_pos.x, _pos.y, _pos.z);
  objMesh.setMatrixAt(k, _m4);
}

function initInstances() {
  for (let r = 0; r < MAP_ROWS; r++) {
    for (let c = 0; c < MAP_COLS; c++) {
      const i = idx(c, r);
      placeInstance(tileMesh, i, c + 0.5 - HALF_W, 0, r + 0.5 - HALF_D);
      const cell = cellForTile(c, r);
      cellArray[i * 2] = cell[0];
      cellArray[i * 2 + 1] = cell[1];
      if (MAP.mat[i] === MAT.WATER) waterInstances.push(i);
    }
  }
  tileMesh.instanceMatrix.needsUpdate = true;
  cellAttr.needsUpdate = true;

  // ---- 物件层 InstancedMesh（独立于地形网格）----
  const objs = MAP.objects;
  const oc = new Float32Array(Math.max(objs.length, 1) * 2);
  const geo = new THREE.PlaneGeometry(1, 1);
  const attr = new THREE.InstancedBufferAttribute(oc, 2);
  geo.setAttribute('aCell', attr);
  objMesh = new THREE.InstancedMesh(geo, shaderMat, Math.max(objs.length, 1));
  objMesh.frustumCulled = false;
  objMesh.count = objs.length;
  for (let k = 0; k < objs.length; k++) {
    const o = objs[k];
    const cell = SPR[o.name];
    oc[k * 2] = cell[0]; oc[k * 2 + 1] = cell[1];
    placeObjectInstance(k);
  }
  objMesh.instanceMatrix.needsUpdate = true;
  scene.add(objMesh);
}

/* =====================================================================
 *  七、悬停高亮框 & 地面拾取
 * ===================================================================== */
const hoverGeo = new THREE.BufferGeometry();
const hoverPts = new Float32Array([-0.5, 0, -0.5, 0.5, 0, -0.5, 0.5, 0, 0.5, -0.5, 0, 0.5]);
hoverGeo.setAttribute('position', new THREE.BufferAttribute(hoverPts, 3));
const hoverBox = new THREE.LineLoop(hoverGeo, new THREE.LineBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.95, depthTest: false, depthWrite: false }));
hoverBox.renderOrder = 999;
hoverBox.visible = false;
scene.add(hoverBox);

const _ray = new THREE.Raycaster();
const _ndc = new THREE.Vector2();
// 精确拾取：对候选格的抬升顶面与朝前两面峭壁（+x / +z）做解析求交，取离相机最近（t 最小）的可见表面。
// 旧版迭代「地面交点 → 按该格高度重投影」对抬升格会收敛到身后的邻格（约 5–8% 采样错误）。
function pickTile(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  _ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  _ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  _ray.setFromCamera(_ndc, camera);
  const o = _ray.ray.origin, d = _ray.ray.direction;
  if (Math.abs(d.y) < 1e-6) return null;
  const t0 = -o.y / d.y;
  if (t0 <= 0) return null;
  // 抬升最高 3 级 → 顶面在地面上的投影最多偏移 1.5 格；用地面交点锁定 5×5（略放宽）候选范围
  const gc = Math.floor(o.x + d.x * t0 + HALF_W);
  const gr = Math.floor(o.z + d.z * t0 + HALF_D);
  let best = null, bestT = Infinity;
  for (let r = Math.max(0, gr - 2); r <= Math.min(MAP_ROWS - 1, gr + 3); r++) {
    for (let c = Math.max(0, gc - 2); c <= Math.min(MAP_COLS - 1, gc + 3); c++) {
      const i = idx(c, r), L = MAP.lvl[i];
      const cx = c + 0.5 - HALF_W, cz = r + 0.5 - HALF_D;
      const top = L * HEIGHT_STEP;
      // 顶面：y = top 平面，命中格内方形 x,z ∈ [center ± 0.5]
      let t = (top - o.y) / d.y;
      if (t > 0 && t < bestT) {
        const x = o.x + d.x * t, z = o.z + d.z * t;
        if (Math.abs(x - cx) <= 0.5 + 1e-6 && Math.abs(z - cz) <= 0.5 + 1e-6) { bestT = t; best = { c, r }; }
      }
      if (L === 0) continue;
      // 峭壁 +x（SE 暗面）：x = cx+0.5, z ∈ [cz-0.5, cz+0.5], y ∈ [0, top]
      if (Math.abs(d.x) > 1e-9) {
        t = (cx + 0.5 - o.x) / d.x;
        if (t > 0 && t < bestT) {
          const y = o.y + d.y * t, z = o.z + d.z * t;
          if (y >= 0 && y <= top && z >= cz - 0.5 - 1e-6 && z <= cz + 0.5 + 1e-6) { bestT = t; best = { c, r }; }
        }
      }
      // 峭壁 +z（SW 亮面）：z = cz+0.5, x ∈ [cx-0.5, cx+0.5], y ∈ [0, top]
      if (Math.abs(d.z) > 1e-9) {
        t = (cz + 0.5 - o.z) / d.z;
        if (t > 0 && t < bestT) {
          const y = o.y + d.y * t, x = o.x + d.x * t;
          if (y >= 0 && y <= top && x >= cx - 0.5 - 1e-6 && x <= cx + 0.5 + 1e-6) { bestT = t; best = { c, r }; }
        }
      }
    }
  }
  return best;
}
function placeHover(tile) {
  if (!tile) { hoverBox.visible = false; return; }
  const L = MAP.lvl[idx(tile.c, tile.r)];
  hoverBox.position.set(tile.c + 0.5 - HALF_W, L * HEIGHT_STEP + 0.03, tile.r + 0.5 - HALF_D);
  hoverBox.visible = true;
}

const rEl = {
  col: document.getElementById('r-col'), row: document.getElementById('r-row'),
  type: document.getElementById('r-type'), lvl: document.getElementById('r-walk'),
  obj: document.getElementById('r-obj'),
};
const OBJ_CNT = new Map();
const OBJ_INDICES = new Map();
function updateTargetReadout(tile) {
  if (!tile) {
    for (const k in rEl) if (rEl[k]) rEl[k].textContent = '--';
    if (rEl.lvl) rEl.lvl.style.color = '';
    return;
  }
  const i = idx(tile.c, tile.r);
  const m = MAP.mat[i], L = MAP.lvl[i];
  if (rEl.col) rEl.col.textContent = tile.c;
  if (rEl.row) rEl.row.textContent = tile.r;
  if (rEl.type) rEl.type.textContent = `${MAT_INFO[m].name} · ${MAT_INFO[m].key}`;
  if (rEl.lvl) { rEl.lvl.textContent = `LV ${L} · ${(L * HEIGHT_STEP).toFixed(2)} u`; rEl.lvl.style.color = L === 0 ? '' : '#ffb347'; }
  if (rEl.obj) rEl.obj.textContent = OBJ_CNT.has(i) ? OBJ_CNT.get(i) : 0;
}
function rebuildObjCount() {
  OBJ_CNT.clear();
  OBJ_INDICES.clear();
  MAP.objects.forEach((o, k) => {
    const i = idx(o.col, o.row);
    OBJ_CNT.set(i, (OBJ_CNT.get(i) || 0) + 1);
    if (!OBJ_INDICES.has(i)) OBJ_INDICES.set(i, []);
    OBJ_INDICES.get(i).push(k);
  });
}

/* =====================================================================
 *  八、tile 编辑：改材质/高度后同步邻格 fringe、道路掩码、水帧表
 * ===================================================================== */
function setTile(col, row, material, level = 0, variant) {
  if (!inBounds(col, row)) return;
  const info = MAT_INFO[material];
  if (!info) return;
  const i = idx(col, row);
  MAP.mat[i] = material;
  // 仅 GRASS / ROCK / SAND / DIRT 可抬升；WATER / ROAD / VOID 固定高度 0
  MAP.lvl[i] = info.elevatable ? clamp(level | 0, 0, MAX_LEVEL) : 0;
  if (variant !== undefined) MAP.variant[i] = variant;
  const isW = material === MAT.WATER;
  const wi = waterInstances.indexOf(i);
  if (isW) {
    if (variant === undefined) MAP.variant[i] = waterFrame;
    if (wi < 0) waterInstances.push(i);
  } else if (wi >= 0) {
    waterInstances.splice(wi, 1);
  }
  // 同步本格与四邻：fringe 依赖 N/W 邻，道路掩码依赖四邻（N/W 邻的 S/E 位也要跟着变）
  for (const [dc, dr] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const c = col + dc, r = row + dr;
    if (!inBounds(c, r)) continue;
    const j = idx(c, r);
    const cell = cellForTile(c, r);
    cellArray[j * 2] = cell[0];
    cellArray[j * 2 + 1] = cell[1];
  }
  cellAttr.needsUpdate = true;
  // 地形高度变化时，把该格上的独立物件重新锚到新顶面
  if (objMesh) {
    const olist = OBJ_INDICES.get(i);
    if (olist) {
      for (const k of olist) placeObjectInstance(k);
      objMesh.instanceMatrix.needsUpdate = true;
    }
  }
  updateMinimapPixel(col, row);
}

/* =====================================================================
 *  九、小地图（材质本色 × 高度明度）
 * ===================================================================== */
const minimapWrap = document.getElementById('minimap-wrap');
const minimap = document.getElementById('minimap');
const mmCtx = minimap.getContext('2d');
const mmOff = document.createElement('canvas');
mmOff.width = MAP_COLS; mmOff.height = MAP_ROWS;
const mmOffCtx = mmOff.getContext('2d');
let mmScale = 3, mmOx = 0, mmOy = 0, mmPx = 3;

function mmColor(mat, L) {
  const c = MAT_COLOR[mat];
  const f = [0.86, 1.0, 1.16, 1.32][L] || 1;
  return [clamp(Math.round(c[0] * f), 0, 255), clamp(Math.round(c[1] * f), 0, 255), clamp(Math.round(c[2] * f), 0, 255)];
}
function mmTileRGB(i) {
  if (MAP.mat[i] === MAT.VOID) return [18, 20, 26];
  if (MAP.mat[i] === MAT.WATER) return [40, 96, 140];
  return mmColor(MAP.mat[i], MAP.lvl[i]);
}
function buildMinimapStatic() {
  const img = mmOffCtx.createImageData(MAP_COLS, MAP_ROWS);
  for (let i = 0; i < MAP_COLS * MAP_ROWS; i++) {
    const rgb = mmTileRGB(i);
    img.data[i * 4] = rgb[0]; img.data[i * 4 + 1] = rgb[1]; img.data[i * 4 + 2] = rgb[2]; img.data[i * 4 + 3] = 255;
  }
  mmOffCtx.putImageData(img, 0, 0);
}
function updateMinimapPixel(col, row) {
  const rgb = mmTileRGB(idx(col, row));
  mmOffCtx.fillStyle = `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
  mmOffCtx.fillRect(col, row, 1, 1);
  drawMinimap();
}
function resizeMinimap() {
  const w = minimapWrap.clientWidth, h = minimapWrap.clientHeight;
  if (w < 2 || h < 2) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  minimap.width = Math.round(w * dpr); minimap.height = Math.round(h * dpr);
  minimap.style.width = w + 'px'; minimap.style.height = h + 'px';
  mmPx = Math.min(w / MAP_COLS, h / MAP_ROWS);
  mmScale = mmPx; mmOx = (w - MAP_COLS * mmPx) / 2; mmOy = (h - MAP_ROWS * mmPx) / 2;
}
function drawMinimap() {
  const w = minimap.clientWidth, h = minimap.clientHeight;
  if (w < 2) return;
  const dpr = minimap.width / w;
  mmCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  mmCtx.clearRect(0, 0, w, h);
  mmCtx.fillStyle = '#031018';
  mmCtx.fillRect(0, 0, w, h);
  mmCtx.imageSmoothingEnabled = false;
  mmCtx.drawImage(mmOff, mmOx, mmOy, MAP_COLS * mmPx, MAP_ROWS * mmPx);
  // 视野框：地面矩形经等距投影后在 (x,z) 平面是旋转矩形，取其四角
  const vw = viewport.clientWidth, vh = viewport.clientHeight;
  const A = (vw / 2) / (PPU * Math.SQRT1_2);
  const B = (vh / 2) / (PPU * 0.5 * Math.SQRT1_2);
  const corners = [[A, B], [A, -B], [-A, -B], [-A, B]].map(([sx, sy]) => {
    const dx = (sx + sy) / 2, dz = (sy - sx) / 2;
    const wx = panTarget.x + dx, wz = panTarget.z + dz;
    return [mmOx + (wx + HALF_W) * mmPx, mmOy + (wz + HALF_D) * mmPx];
  });
  mmCtx.strokeStyle = 'rgba(0,229,255,0.95)';
  mmCtx.lineWidth = 1.25;
  mmCtx.beginPath();
  corners.forEach((p, i) => (i ? mmCtx.lineTo(p[0], p[1]) : mmCtx.moveTo(p[0], p[1])));
  mmCtx.closePath();
  mmCtx.stroke();
  mmCtx.fillStyle = '#00e5ff';
  mmCtx.fillRect(mmOx + (panTarget.x + HALF_W) * mmPx - 1, mmOy + (panTarget.z + HALF_D) * mmPx - 1, 2, 2);
}
let mmDragging = false;
function mmPanTo(e) {
  const rect = minimap.getBoundingClientRect();
  const x = (e.clientX - rect.left - mmOx) / mmPx, y = (e.clientY - rect.top - mmOy) / mmPx;
  panTarget.set(clamp(x - HALF_W, -HALF_W, HALF_W), 0, clamp(y - HALF_D, -HALF_D, HALF_D));
  clampPan();
  updateCamera();
}
minimap.addEventListener('pointerdown', (e) => { mmDragging = true; try { minimap.setPointerCapture(e.pointerId); } catch (_) {} mmPanTo(e); });
minimap.addEventListener('pointermove', (e) => { if (mmDragging) mmPanTo(e); });
minimap.addEventListener('pointerup', () => { mmDragging = false; });
minimap.addEventListener('pointercancel', () => { mmDragging = false; });

/* =====================================================================
 *  十、画布交互：悬停读数
 * ===================================================================== */
renderer.domElement.addEventListener('pointermove', (e) => {
  const tile = pickTile(e.clientX, e.clientY);
  if (e.pointerType !== 'touch') placeHover(tile);
  updateTargetReadout(tile);
});
renderer.domElement.addEventListener('pointerdown', (e) => {
  const tile = pickTile(e.clientX, e.clientY);
  updateTargetReadout(tile);
  if (e.pointerType !== 'touch') placeHover(tile);
});
renderer.domElement.addEventListener('pointerleave', (e) => {
  if (e.pointerType === 'touch') return;   // 触摸抬起后浏览器也会发 pointerleave，不能清掉刚点选的 TARGET 读数
  placeHover(null); updateTargetReadout(null);
});
renderer.domElement.addEventListener('pointercancel', (e) => {
  if (e.pointerType === 'touch') return;
  placeHover(null); updateTargetReadout(null);
});
renderer.domElement.addEventListener('wheel', (e) => e.preventDefault(), { passive: false });

/* =====================================================================
 *  十一、边缘滚动 / 触摸方向盘 / 键盘 / 全屏
 * ===================================================================== */
const edge = { top: false, bottom: false, left: false, right: false };
const padEdge = { top: false, bottom: false, left: false, right: false };
const EDGE_MARGIN = 24;
const egTop = document.getElementById('eg-top'), egBottom = document.getElementById('eg-bottom');
const egLeft = document.getElementById('eg-left'), egRight = document.getElementById('eg-right');
function dirState() {
  return { top: edge.top || padEdge.top, bottom: edge.bottom || padEdge.bottom, left: edge.left || padEdge.left, right: edge.right || padEdge.right };
}
function refreshEdgeIndicators() {
  const d = dirState();
  if (egTop) egTop.classList.toggle('active', d.top);
  if (egBottom) egBottom.classList.toggle('active', d.bottom);
  if (egLeft) egLeft.classList.toggle('active', d.left);
  if (egRight) egRight.classList.toggle('active', d.right);
}
function updateEdgeFromMouse(e) {
  const w = window.innerWidth, h = window.innerHeight;
  edge.left = e.clientX < EDGE_MARGIN;
  edge.right = e.clientX > w - EDGE_MARGIN;
  edge.top = e.clientY < EDGE_MARGIN;
  edge.bottom = e.clientY > h - EDGE_MARGIN;
  refreshEdgeIndicators();
}
function clearEdge() { edge.left = edge.right = edge.top = edge.bottom = false; refreshEdgeIndicators(); }
window.addEventListener('mousemove', updateEdgeFromMouse);
window.addEventListener('mouseleave', clearEdge);
document.addEventListener('mouseout', (e) => { if (e.relatedTarget === null) clearEdge(); });
window.addEventListener('blur', clearEdge);
document.addEventListener('visibilitychange', () => { if (document.hidden) clearEdge(); });

document.querySelectorAll('.pad-btn').forEach((btn) => {
  const dir = btn.dataset.dir;
  const set = (v) => { padEdge[dir] = v; btn.classList.toggle('active', v); refreshEdgeIndicators(); };
  btn.addEventListener('pointerdown', (e) => {
    e.preventDefault(); e.stopPropagation();
    try { btn.setPointerCapture(e.pointerId); } catch (_) {}
    set(true);
  });
  btn.addEventListener('pointerup', (e) => { e.preventDefault(); set(false); });
  btn.addEventListener('pointercancel', () => set(false));
  btn.addEventListener('contextmenu', (e) => e.preventDefault());
  btn.addEventListener('touchstart', (e) => e.preventDefault(), { passive: false });
});

const EDGE_SPEED = 11;
function clampPan() {
  panTarget.x = clamp(panTarget.x, -HALF_W, HALF_W);
  panTarget.z = clamp(panTarget.z, -HALF_D, HALF_D);
}
function applyEdgeScroll(dt) {
  const d = dirState();
  if (!d.left && !d.right && !d.top && !d.bottom) return;
  const sx = (d.right ? 1 : 0) - (d.left ? 1 : 0);
  const sy = (d.bottom ? 1 : 0) - (d.top ? 1 : 0);
  const k = EDGE_SPEED * dt;
  panTarget.x += (sx + sy) * k * 0.5;
  panTarget.z += (sy - sx) * k * 0.5;
  clampPan();
  updateCamera();
}

function toggleFullscreen() {
  const el = document.documentElement;
  if (!document.fullscreenElement) { if (el.requestFullscreen) el.requestFullscreen().catch(() => {}); }
  else if (document.exitFullscreen) document.exitFullscreen().catch(() => {});
}
const btnFs = document.getElementById('btn-fullscreen');
if (btnFs) btnFs.addEventListener('click', toggleFullscreen);
window.addEventListener('keydown', (e) => {
  if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName)) return;
  if (e.key === 'r' || e.key === 'R') { panTarget.set(0, 0, 0); updateCamera(); }
  else if (e.key === 'f' || e.key === 'F') { if (!e.repeat) toggleFullscreen(); }
});

/* =====================================================================
 *  十二、FUI：状态 / 时钟 / 类型缩略图
 * ===================================================================== */
function setStatus(t) { const el = document.getElementById('ro-status'); if (el) el.textContent = t; }
function setText(id, t) { const el = document.getElementById(id); if (el) el.textContent = t; }
function updateClock() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  setText('ro-time', `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}:${p(d.getUTCSeconds())}`);
}
updateClock();
setInterval(updateClock, 1000);
setText('ro-zoom', '11.75×');

function createTypeRows() {
  const listEl = document.getElementById('type-list');
  if (!listEl) return;
  listEl.innerHTML = '';
  for (const def of ATLAS_META.materials) {
    const row = document.createElement('div');
    row.className = 'type-row';
    const sw = document.createElement('canvas');
    sw.className = 'swatch';
    sw.width = 32; sw.height = 48;
    sw.dataset.matId = def.id;
    sw.dataset.color = def.color;
    const name = document.createElement('span');
    name.className = 'tname';
    name.textContent = def.name;
    const tid = document.createElement('span');
    tid.className = 'tid';
    tid.textContent = '#' + def.id;
    row.append(sw, name, tid);
    listEl.appendChild(row);
  }
  const tc = document.getElementById('type-count');
  if (tc) tc.textContent = ATLAS_META.materials.length;
}
function buildTypeSwatches(atlasImg) {
  document.querySelectorAll('#type-list canvas.swatch').forEach((cv) => {
    const id = Number(cv.dataset.matId);
    const def = MAT_INFO[id];
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, cv.width, cv.height);
    let sname = null;
    if (def.key === 'VOID') sname = 'void';
    else if (def.key === 'WATER') sname = 'water_0';
    else if (def.key === 'ROAD') sname = 'road_5';
    else sname = def.flat[0];
    if (!sname || !SPR[sname]) { ctx.fillStyle = def.color; ctx.fillRect(8, 16, 16, 16); return; }
    const [sc, sr] = SPR[sname];
    ctx.drawImage(atlasImg, sc * CELL_PX, sr * CELL_PY, CELL_PX, CELL_PY, 0, 0, 32, 48);
  });
}

/* =====================================================================
 *  十三、水域帧动画
 * ===================================================================== */
let waterFrame = 0, waterAcc = 0;
const WATER_FPS = 4;
function stepWater(dt) {
  waterAcc += dt;
  const period = 1 / WATER_FPS;
  if (waterAcc < period) return;
  waterAcc = waterAcc % period;
  waterFrame = (waterFrame + 1) % 4;
  const cell = SPR['water_' + waterFrame];
  for (let k = 0; k < waterInstances.length; k++) {
    const i = waterInstances[k];
    MAP.variant[i] = waterFrame;   // 保持帧表与当前显示帧同步，编辑邻格刷新时不会跳回旧帧
    cellArray[i * 2] = cell[0];
    cellArray[i * 2 + 1] = cell[1];
  }
  cellAttr.needsUpdate = true;
}

/* =====================================================================
 *  十四、启动 & 渲染循环
 * ===================================================================== */
generateMap();
initInstances();
rebuildObjCount();
createTypeRows();
buildMinimapStatic();
refreshMobileClass();
resize();
setStatus('LOADING ATLAS');

let frameCount = 0, fpsTimer = performance.now(), lastTime = performance.now();
function animate(t) {
  requestAnimationFrame(animate);
  const dt = Math.min((t - lastTime) / 1000, 0.05);
  lastTime = t;
  applyEdgeScroll(dt);
  stepWater(dt);
  frameCount++;
  if (t - fpsTimer > 500) {
    setText('ro-fps', Math.round(frameCount * 1000 / (t - fpsTimer)));
    frameCount = 0; fpsTimer = t;
  }
  renderer.render(scene, camera);
  drawMinimap();
}
requestAnimationFrame(animate);

// 调试钩子（截图 / 自检用）
window.__TACTICAL = {
  MAP, MAT, SPR, camera, panTarget, updateCamera, setTile, cellArray, waterInstances,
  objects: MAP.objects, pickTile, placeHover, updateTargetReadout, renderer, scene,
};