/* =====================================================================
 *  TACTICAL GRID // TERRAIN v5  —  demo runtime
 *  地形 = 材质 × 高度等级(0..5) 的台地柱体精灵 + 自然搭接边缘 + 坡(slope)斜顶精灵 + 覆雪 cover + 地块积水状态 pond(潮湿/浅积水/积水)
 *  v5：每类地块多风格（style）+ 邻接感知样式选择 styleAt(c,r)（Voronoi 分区 + 共享边缘哈希）+ 相邻积水随机合并（4 邻连接掩码 m0..m15）
 *  树木/灌木/巨石 = 独立物件层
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
const ATLAS_COLS = ATLAS_META.cols || 8, ATLAS_ROWS = ATLAS_META.rows || 23;
const CELL_PX = 128, CELL_PY = 288;          // v3：逻辑 64×144 → 图集 128×288（2×）

const HEIGHT_STEP = ATLAS_META.heightStep;   // 每级高度对应的世界单位（0.4082）
const MAX_LEVEL = ATLAS_META.maxLevel || 5;  // 高度等级 LV0..LV5

const MAT = { VOID: 0, GRASS: 1, WATER: 2, ROCK: 3, ROAD: 4, SAND: 5, DIRT: 6, SNOW: 7 };
const SLOPE_MATS = (ATLAS_META.slopes && ATLAS_META.slopes.materials) || ['GRASS', 'ROCK', 'SNOW'];
// v4：两个互斥的地形格附加状态（不改材质/等级/坡/几何，只换精灵）：
//   ① 覆雪 cover：0 无 / 1 覆雪（snowcover_*，GRASS/DIRT/ROCK，L 0..5）
//   ② 地块积水状态 pond：0 干燥 / 1 潮湿 / 2 浅积水 / 3 积水（pond_<mat>_s<1..3>_f<fringe>，GRASS/DIRT/SAND，仅 LV0 平地非坡）
const COVER = { NONE: 0, SNOW: 1 };
const COVER_SNOW_MATS = (ATLAS_META.cover && ATLAS_META.cover.snowMaterials) || ['GRASS', 'DIRT', 'ROCK'];
const POND = { DRY: 0, DAMP: 1, SHALLOW: 2, FLOODED: 3 };
const POND_MATS = (ATLAS_META.cover && ATLAS_META.cover.pondMaterials) || ['GRASS', 'DIRT', 'SAND'];
const POND_CN = ['', '潮湿', '浅积水', '积水'];
// v5：邻接感知样式与积水合并
const POND_CONNECT_P = (ATLAS_META.merge && ATLAS_META.merge.connectProbability) || 0.68;   // 相邻 pond≥2 格的连通概率（共享边缘哈希 < P）
const STYLE_INFO = ATLAS_META.styles || {};   // 各族 styleName（来自 JSON styles 块）
const VARIANT_INFO = ATLAS_META.variants || {};   // v6：每风格图案变体（counts / names / thresholds，来自 JSON variants 块）
const SNOW_OBJ_MAP = (ATLAS_META.cover && ATLAS_META.cover.snowObjectMap) ||
  { pine_s: 'pine_snow_s', pine_m: 'pine_snow_m', pine_l: 'pine_snow_l', bush_a: 'bush_snow_a', boulder_a: 'boulder_snow_a', boulder_b: 'boulder_snow_b' };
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
  slope: new Uint8Array(MAP_COLS * MAP_ROWS),   // v3：0=无坡，1=N 2=E 3=S 4=W（抬升方向）；格 lvl 为低边 L
  cover: new Uint8Array(MAP_COLS * MAP_ROWS),   // v4：覆雪 0=无，1=覆雪（只换精灵，不改 mat/lvl/slope）
  pond: new Uint8Array(MAP_COLS * MAP_ROWS),    // v4：地块积水状态 0=干燥 1=潮湿 2=浅积水 3=积水（仅 LV0 平地；与 cover 互斥）
  pmask: new Uint8Array(MAP_COLS * MAP_ROWS),   // v5：pond≥2 格的 4 邻连接掩码 N=1 E=2 S=4 W=8（由 pondMaskAt 计算并缓存）
  pvari: new Uint8Array(MAP_COLS * MAP_ROWS),   // v6：每格图案变体编号（variantAt(c,r,n)；单变体族 = 0），由 cellForTile 写入
  objects: [],
};
const idx = (c, r) => r * MAP_COLS + c;
const inBounds = (c, r) => c >= 0 && r >= 0 && c < MAP_COLS && r < MAP_ROWS;

function generateMap() {
  const C = MAP_COLS, R = MAP_ROWS, N = C * R;
  const mat = MAP.mat, lvl = MAP.lvl, slp = MAP.slope;
  const elevA = makeFbm(1337, [[3, 2, 0.45], [6, 5, 0.30], [12, 10, 0.25]]);
  const ridgA = makeFbm(4242, [[5, 4, 0.50], [10, 8, 0.30], [20, 16, 0.20]]);
  const rockN = makeFbm(777, [[6, 4, 0.50], [12, 8, 0.30], [24, 16, 0.20]]);
  const snowN = makeFbm(3030, [[5, 4, 0.50], [10, 7, 0.30], [20, 14, 0.20]]);
  const moist = makeFbm(2024, [[4, 3, 0.55], [9, 7, 0.45]]);
  const forN = makeFbm(909, [[6, 4, 0.60], [12, 8, 0.40]]);
  const DIRS = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  mat.fill(MAT.VOID); lvl.fill(0); slp.fill(0);

  // ---- 1) 高度场：fBm + ridged noise 造山脉/山脊；分位数阈值保证 LV0..LV5 金字塔比例 ----
  const raw = new Float32Array(N);
  let emin = Infinity, emax = -Infinity;
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const u = c / C, v = r / R;
      const b = elevA(u, v);
      const rg = 1 - Math.abs(2 * ridgA(u, v) - 1);
      const e = 0.52 * b + 0.48 * rg;
      raw[idx(c, r)] = e;
      if (e < emin) emin = e;
      if (e > emax) emax = e;
    }
  }
  for (let i = 0; i < N; i++) raw[i] = (raw[i] - emin) / (emax - emin);
  const sorted = Float32Array.from(raw); sorted.sort();
  const quant = (p) => sorted[Math.min(N - 1, Math.floor(p * (N - 1)))];
  const waterCut = quant(0.105);
  const q1 = quant(0.625), q2 = quant(0.775), q3 = quant(0.875), q4 = quant(0.945), q5 = quant(0.985);
  for (let i = 0; i < N; i++) {
    const e = raw[i];
    if (e < waterCut) { mat[i] = MAT.WATER; lvl[i] = 0; continue; }
    lvl[i] = e > q5 ? 5 : e > q4 ? 4 : e > q3 ? 3 : e > q2 ? 2 : e > q1 ? 1 : 0;
  }
  // 河流：沿谷地取窗口内最低 raw 的列，蜿蜒而下（水只在低处）
  for (let r = 10; r < R - 10; r++) {
    const fade = Math.min(1, (r - 10) / 16, (R - 10 - r) / 16);
    const tx = Math.round(C * (0.56 + 0.085 * Math.sin(r * 0.068 + 0.6) + 0.045 * Math.sin(r * 0.021 + 2.1)));
    let bc = tx, be = Infinity;
    for (let c = tx - 7; c <= tx + 7; c++) {
      if (c < 4 || c >= C - 4) continue;
      const e = raw[idx(c, r)];
      if (e < be) { be = e; bc = c; }
    }
    if (be > q2) continue;   // 窗口内全是高山则跳过，不把河爬上山
    const half = 1.15 * fade + 0.25;
    for (let c = Math.floor(bc - half); c <= Math.ceil(bc + half); c++) {
      if (inBounds(c, r)) { const i = idx(c, r); mat[i] = MAT.WATER; lvl[i] = 0; }
    }
  }
  const isW = (c, r) => inBounds(c, r) && mat[idx(c, r)] === MAT.WATER;
  // 高度平滑（2 遍 3×3 多数）：去掉 1 格大小的高低噪点
  for (let pass = 0; pass < 2; pass++) {
    const snap = lvl.slice();
    for (let r = 1; r < R - 1; r++) for (let c = 1; c < C - 1; c++) {
      const i = idx(c, r);
      if (mat[i] === MAT.WATER) continue;
      const cnt = [0, 0, 0, 0, 0, 0];
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const j = idx(c + dx, r + dy);
        if (mat[j] === MAT.WATER) cnt[0]++; else cnt[snap[j]]++;
      }
      if (cnt[snap[i]] <= 3) {
        let best = snap[i], bn = 0;
        for (let k = 0; k < 6; k++) if (cnt[k] > bn) { bn = cnt[k]; best = k; }
        lvl[i] = best;
      }
    }
  }

  // ---- 2) 沙滩：水边 1 圈必选 + 2 圈随机；填沙滩内 ≤6 格小孔；去孤立沙格 ----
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

  // ---- 3) 材质：雪线（LV4+ 渐转 SNOW，LV5 全雪）/ 高海拔与陡坡出露 ROCK / 低地湿润 DIRT / 其余 GRASS ----
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      if (mat[i] === MAT.WATER || mat[i] === MAT.SAND) continue;
      const u = c / C, v = r / R;
      const L = lvl[i];
      const snowScore = L + (snowN(u, v) - 0.5) * 1.9 + (elevA(u, v) - 0.5) * 0.6;
      if (L === 5 || snowScore > 3.75) { mat[i] = MAT.SNOW; continue; }
      let steep = 0;
      if (c > 0) steep = Math.max(steep, Math.abs(lvl[i - 1] - L));
      if (c < C - 1) steep = Math.max(steep, Math.abs(lvl[i + 1] - L));
      if (r > 0) steep = Math.max(steep, Math.abs(lvl[i - C] - L));
      if (r < R - 1) steep = Math.max(steep, Math.abs(lvl[i + C] - L));
      if (L >= 3 || rockN(u, v) > 0.700 - 0.035 * L || (steep >= 2 && L >= 1 && rockN(u, v) > 0.46)) { mat[i] = MAT.ROCK; continue; }
      if (moist(u, v) < 0.372 && L <= 1) { mat[i] = MAT.DIRT; continue; }
      mat[i] = MAT.GRASS;
    }
  }
  // 雪线下方（LV3 紧邻 LV4/5 的草地）一律改为岩石，让雪线出现 ROCK→SNOW 坡
  {
    const snap = mat.slice();
    for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
      const i = idx(c, r);
      if (lvl[i] !== 3 || snap[i] !== MAT.GRASS) continue;
      for (const [dc, dr] of DIRS) {
        const nc = c + dc, nr = r + dr;
        if (inBounds(nc, nr) && lvl[idx(nc, nr)] >= 4) { mat[i] = MAT.ROCK; break; }
      }
    }
  }
  // 小连通域清理：ROCK(<10) / DIRT(<14) → GRASS；SNOW(<12) → ROCK
  {
    const MIN_SIZE = {};
    MIN_SIZE[MAT.ROCK] = 10;
    MIN_SIZE[MAT.DIRT] = 14;
    MIN_SIZE[MAT.SNOW] = 12;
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
      if (cells.length < MIN_SIZE[t]) {
        const rep = t === MAT.SNOW ? MAT.ROCK : MAT.GRASS;
        for (const k of cells) mat[k] = rep;
      }
    }
  }

  // ---- 4) 道路：A*（代价 = 步长 + 高度惩罚 + 水/山坡惩罚）沿谷地连接航点，避开 LV4/LV5 大山 ----
  const wp0 = [
    [28, 152], [92, 160], [168, 144], [214, 100], [206, 38],
    [140, 24], [62, 34], [26, 84], [118, 92], [150, 110],
  ];
  const wp = wp0.map(([c, r]) => {
    for (let rad = 0; rad < 48; rad++) {
      for (let dy = -rad; dy <= rad; dy++) for (let dx = -rad; dx <= rad; dx++) {
        if (Math.max(Math.abs(dx), Math.abs(dy)) !== rad) continue;
        const cc = c + dx, rr = r + dy;
        if (cc < 5 || rr < 5 || cc >= C - 5 || rr >= R - 5) continue;
        const i = idx(cc, rr);
        if (lvl[i] <= 1 && mat[i] !== MAT.WATER && mat[i] !== MAT.ROAD) return [cc, rr];
      }
    }
    return [c, r];
  });
  const pairs = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 0], [8, 1], [8, 5], [8, 3], [9, 2], [9, 8]];
  const penL = [0, 2.5, 7, 26, 900, 3000];
  function astar(s, t) {
    const gs = new Float32Array(N); gs.fill(Infinity);
    const par = new Int32Array(N); par.fill(-1);
    const closed = new Uint8Array(N);
    const hf = [], hi = [];
    const push = (f, i) => {
      hf.push(f); hi.push(i); let k = hf.length - 1;
      while (k > 0) { const p = (k - 1) >> 1; if (hf[p] <= hf[k]) break;
        const tf = hf[p]; hf[p] = hf[k]; hf[k] = tf; const ti = hi[p]; hi[p] = hi[k]; hi[k] = ti; k = p; }
    };
    const pop = () => {
      const top = hi[0]; const lf = hf.pop(), li = hi.pop();
      if (hf.length) { hf[0] = lf; hi[0] = li; let k = 0;
        for (;;) { const a = 2 * k + 1, b = a + 1; let m = k;
          if (a < hf.length && hf[a] < hf[m]) m = a;
          if (b < hf.length && hf[b] < hf[m]) m = b;
          if (m === k) break;
          const tf = hf[m]; hf[m] = hf[k]; hf[k] = tf; const ti = hi[m]; hi[m] = hi[k]; hi[k] = ti; k = m; }
      }
      return top;
    };
    const tc = t % C, tr = (t / C) | 0;
    const H = (i) => Math.abs((i % C) - tc) + Math.abs(((i / C) | 0) - tr);
    gs[s] = 0; push(H(s), s);
    while (hf.length) {
      const cur = pop();
      if (closed[cur]) continue;
      closed[cur] = 1;
      if (cur === t) break;
      const cc = cur % C, cr = (cur / C) | 0;
      for (let d = 0; d < 4; d++) {
        const nc = cc + DIRS[d][0], nr = cr + DIRS[d][1];
        if (nc < 1 || nr < 1 || nc >= C - 1 || nr >= R - 1) continue;
        const j = idx(nc, nr);
        if (closed[j]) continue;
        const mj = mat[j], Lj = lvl[j];
        let cost;
        if (roadSet.has(j)) {
          cost = 0.35;                       // 已有路段：几乎免费，使后修的路并入主干而不是并排重复
        } else {
          cost = 1 + penL[Lj];
          if (mj === MAT.WATER) cost += 45;
          if (mj === MAT.SNOW) cost += 6;
          if (Lj > lvl[cur]) cost += 1.2 * (Lj - lvl[cur]);
          if (slp[j]) cost += 30;
        }
        const ng = gs[cur] + cost;
        if (ng < gs[j]) { gs[j] = ng; par[j] = cur; push(ng + H(j), j); }
      }
    }
    if (t !== s && par[t] < 0) return null;
    const path = []; let k = t, guard = 0;
    while (k >= 0) { path.push(k); if (k === s) break; k = par[k]; if (++guard > N) return null; }
    return path;
  }
  const roadSet = new Set();
  for (const [a, b] of pairs) {
    const pth = astar(idx(wp[a][0], wp[a][1]), idx(wp[b][0], wp[b][1]));
    if (pth) for (const i of pth) roadSet.add(i);
  }
  for (const p of wp) {
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      if (Math.abs(dx) + Math.abs(dy) > 1) continue;
      const c = p[0] + dx, r = p[1] + dy;
      if (inBounds(c, r) && lvl[idx(c, r)] <= 2) roadSet.add(idx(c, r));
    }
  }
  for (const i of roadSet) { mat[i] = MAT.ROAD; lvl[i] = 0; slp[i] = 0; }

  // 山脚岩石裙：LV2 的草格若紧邻 LV3 岩石则改为岩石（GRASS 坡不能接 ROCK 高邻格 → 让 LV2→LV3 的坡为 ROCK）
  for (let r = 1; r < R - 1; r++) {
    for (let c = 1; c < C - 1; c++) {
      const i = idx(c, r);
      if (lvl[i] !== 2 || mat[i] !== MAT.GRASS) continue;
      for (let d = 0; d < 4; d++) {
        const j = idx(c + DIRS[d][0], r + DIRS[d][1]);
        if (lvl[j] === 3 && mat[j] === MAT.ROCK) { mat[i] = MAT.ROCK; break; }
      }
    }
  }

  // ---- 5) 坡：唯一上坡方向邻格 = L+1、材质兼容、非水/路/坡、相邻坡不冲突；按 L 取不同比例 ----
  const slopeP = [0.62, 0.66, 0.62, 0.52, 0.46];
  for (let r = 1; r < R - 1; r++) {
    for (let c = 1; c < C - 1; c++) {
      const i = idx(c, r);
      const m = mat[i], L = lvl[i];
      if (slp[i] || L >= 5 || (m !== MAT.GRASS && m !== MAT.ROCK && m !== MAT.SNOW)) continue;
      let upDir = -1, upCnt = 0;
      for (let d = 0; d < 4; d++) {
        const nc = c + DIRS[d][0], nr = r + DIRS[d][1];
        if (lvl[idx(nc, nr)] > L) { upCnt++; upDir = d; }
      }
      if (upCnt !== 1) continue;
      const nc = c + DIRS[upDir][0], nr = r + DIRS[upDir][1];
      if (lvl[idx(nc, nr)] !== L + 1) continue;
      if (hash2(c, r, 7331) > slopeP[L]) continue;
      slp[i] = upDir + 1;
      if (!slopeValidAt(c, r)) slp[i] = 0;
    }
  }
  // 统一校验：任何不合法的坡清除（兜底）
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    if (slp[idx(c, r)] && !slopeValidAt(c, r)) slp[idx(c, r)] = 0;
  }

  // ---- 5b) 覆雪 cover（雪线附近/高海拔斑块，密度随海拔递增；L>=1）+ 地块积水状态 pond（低地近水/洼地/湿度）----
  const cov = MAP.cover; cov.fill(0);
  {
    const covN = makeFbm(5150, [[5, 4, 0.50], [11, 8, 0.30], [22, 16, 0.20]]);   // 覆雪斑块噪声
    for (let r = 1; r < R - 1; r++) {
      for (let c = 1; c < C - 1; c++) {
        const i = idx(c, r);
        const m = mat[i], L = lvl[i];
        if (slp[i] || L === 0 || L > 5) continue;           // 覆雪仅 L>=1；水/路/雪/沙/虚空材质下方 continue
        if (m !== MAT.GRASS && m !== MAT.DIRT && m !== MAT.ROCK) continue;
        let nearSnow = false;
        for (let d = 0; d < 4; d++) if (mat[idx(c + DIRS[d][0], r + DIRS[d][1])] === MAT.SNOW) { nearSnow = true; break; }
        const cn = covN(c / C, r / R);                      // 0..1 斑块噪声（< 阈值 → 该格覆雪）
        let pool = -1;                                      // 覆雪阈值（越小越难）
        // 阈值：对 covN(5150) 在各候选类 (材质×海拔) 内按目标占比取分位（越靠雪线/海拔越高，阈值越高 → 覆雪越密）
        if (m === MAT.ROCK) pool = L === 4 ? 0.72 : L === 3 ? (nearSnow ? 0.66 : 0.625) : L === 2 ? (nearSnow ? 0.42 : 0.39)
                            : L === 1 ? (nearSnow ? 0.33 : 0.318) : (L === 0 ? 0.244 : -1);
        else if (m === MAT.GRASS) pool = L === 3 ? (nearSnow ? 0.60 : 0.30) : L === 2 ? (nearSnow ? 0.42 : 0.41) : L === 1 ? (nearSnow ? 0.25 : 0.24) : -1;
        else if (m === MAT.DIRT) pool = L === 2 ? (nearSnow ? 0.20 : 0.05) : L === 1 ? 0.331 : -1;
        if (pool > 0 && cn < pool) cov[i] = 1;
      }
    }
    // 去 1 格孤立雪斑（四周无覆雪邻格）；保留少量高海拔孤立点
    {
      const snap = cov.slice();
      for (let r = 1; r < R - 1; r++) for (let c = 1; c < C - 1; c++) {
        const i = idx(c, r);
        if (snap[i] !== 1) continue;
        const nb = (snap[i - 1] === 1) + (snap[i + 1] === 1) + (snap[i - C] === 1) + (snap[i + C] === 1)
                 + (snap[i - C - 1] === 1) + (snap[i - C + 1] === 1) + (snap[i + C - 1] === 1) + (snap[i + C + 1] === 1);
        if (nb === 0 && lvl[i] < 4) cov[i] = 0;
      }
    }
    // ---- 5b-2) 地块积水状态 pond（0 干 / 1 潮湿 / 2 浅积水 / 3 积水）：仅 LV0、非坡、GRASS/DIRT/SAND，与覆雪互斥 ----
    const pnd = MAP.pond; pnd.fill(0);
    {
      const wetN = makeFbm(6260, [[4, 3, 0.50], [9, 7, 0.30], [18, 14, 0.20]]);   // 湿度噪声
      const lowN = makeFbm(7171, [[3, 2, 0.50], [6, 4, 0.30], [12, 9, 0.20]]);    // 地势低洼噪声（低值 = 洼地）
      // 距水距离场（4 邻 BFS，封顶 4 步；dw=0 为湖/河本身）
      const dw = new Uint8Array(TILE_COUNT).fill(9);
      let frontier = [];
      for (let i = 0; i < TILE_COUNT; i++) if (mat[i] === MAT.WATER) { dw[i] = 0; frontier.push(i); }
      for (let step = 1; step <= 4; step++) {
        const next = [];
        for (let k = 0; k < frontier.length; k++) {
          const i = frontier[k], c = i % C, r = (i / C) | 0;
          for (let d = 0; d < 4; d++) {
            const nc = c + DIRS[d][0], nr = r + DIRS[d][1];
            if (nc < 0 || nr < 0 || nc >= C || nr >= R) continue;
            const j = nr * C + nc;
            if (dw[j] > step) { dw[j] = step; next.push(j); }
          }
        }
        frontier = next;
      }
      // 湿度指数 W = 0.40*湿度噪声 + 0.26*低洼 + 0.16*基底湿润 + 0.18*近水(1/0.6/0.3/0) + 材质偏置（泥地 +0.08 更湿，沙地 −0.10 更干）
      // 阈值按候选格上的目标占比取分位：>0.477 潮湿(s1)，>0.510 浅积水(s2)，>0.535 积水(s3)；沙地封顶 s2（沙滩仅近水潮湿/浅积水）
      for (let r = 1; r < R - 1; r++) {
        for (let c = 1; c < C - 1; c++) {
          const i = idx(c, r);
          if (lvl[i] !== 0 || slp[i] || cov[i]) continue;
          const m = mat[i];
          if (m !== MAT.GRASS && m !== MAT.DIRT && m !== MAT.SAND) continue;
          const u = c / C, v = r / R;
          const dd = dw[i];
          const nwt = dd <= 1 ? 1.0 : dd === 2 ? 0.6 : dd === 3 ? 0.3 : 0.0;
          const W = 0.40 * wetN(u, v) + 0.26 * lowN(u, v) + 0.16 * moist(u, v) + 0.18 * nwt
                  + (m === MAT.DIRT ? 0.08 : m === MAT.SAND ? -0.10 : 0.0);
          let st = W > 0.535 ? 3 : W > 0.510 ? 2 : W > 0.477 ? 1 : 0;
          if (m === MAT.SAND && st > 2) st = 2;
          pnd[i] = st;
        }
      }
    }
  }

  // ---- 6) 物件层：按海拔分带散布（低地混交林+灌木；中山松为主+灌木/碎石；岩石/雪→巨石/碎石；雪地稀疏）----
  const objs = MAP.objects;
  objs.length = 0;
  for (let r = 2; r < R - 2; r++) {
    for (let c = 2; c < C - 2; c++) {
      const i = idx(c, r);
      const m = mat[i], L = lvl[i];
      if (slp[i]) continue;   // 坡格不放物件（坡面倾斜，锚点不在地块顶面中心高度）
      const u = c / C, v = r / R;
      const h1 = hash2(c, r, 9001), h2 = hash2(c, r, 9002), h3 = hash2(c, r, 9003), h4 = hash2(c, r, 9004);
      const cov1 = cov[i] === 1;
      const pushTree = (name, k, ox, oz) => {
        // 覆雪替换：SNOW 高海拔格或 cover==1 格上，松/灌木/巨石按 噪声 + 海拔 概率换成带雪变体（数量不变，仅换名）
        const sb = SNOW_OBJ_MAP[name];
        if (sb && (cov1 || m === MAT.SNOW)) {
          const ps = m === MAT.SNOW ? Math.min(0.95, 0.70 + 0.05 * L) : Math.min(0.90, 0.30 + 0.11 * L);
          if (hash2(c, r, 9300 + k) < ps) name = sb;
        }
        objs.push({ col: c, row: r, name, dx: ox, dz: oz, k });
      };
      if ((m === MAT.GRASS || m === MAT.DIRT) && L <= 1) {
        // 低地：阔叶/松混合 + 灌木
        let p = 0.885 * smoothstep(0.500, 0.640, forN(u, v));
        if (L === 1) p *= 0.80;
        const oakShare = 0.22 + 0.35 * smoothstep(0.45, 0.62, moist(u, v));
        if (h1 < p) {
          const n = h2 < p * 0.42 ? 2 : 1;
          for (let k = 0; k < n; k++) {
            const isOak = hash2(c, r, 9100 + k) < oakShare;
            const sz = hash2(c, r, 9200 + k);
            let name;
            if (isOak) name = sz < 0.42 ? 'oak_a' : sz < 0.78 ? 'oak_b' : 'oak_s';
            else name = sz < 0.30 ? 'pine_s' : sz < 0.72 ? 'pine_m' : 'pine_l';
            const ox = k === 0 ? (h3 - 0.5) * 0.36 : (h4 - 0.5) * 0.5;
            const oz = k === 0 ? (h4 - 0.5) * 0.36 : (h3 - 0.5) * 0.5;
            pushTree(name, k, ox, oz);
          }
        } else if (h1 < p + 0.042 && L <= 1) {
          pushTree(h3 < 0.55 ? 'bush_a' : 'bush_b', 0, (h2 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
        } else if (m === MAT.DIRT && h1 < p + 0.058) {
          pushTree('pebbles', 0, (h2 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
        }
      } else if (m === MAT.GRASS && L >= 2 && L <= 3) {
        // 中山：松为主 + 灌木/碎石
        const p = (L === 2 ? 0.150 : 0.060) * (0.55 + 0.9 * smoothstep(0.45, 0.65, forN(u, v)));
        if (h1 < p) {
          const sz = h2;
          const name = sz < 0.46 ? 'pine_s' : sz < 0.88 ? 'pine_m' : 'pine_l';
          pushTree(name, 0, (h3 - 0.5) * 0.36, (h4 - 0.5) * 0.36);
        } else if (h1 < p + (L === 2 ? 0.034 : 0.018)) {
          pushTree(h3 < 0.55 ? 'bush_a' : 'bush_b', 0, (h2 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
        } else if (h1 < p + (L === 2 ? 0.055 : 0.034)) {
          pushTree('pebbles', 0, (h2 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
        }
      } else if (m === MAT.ROCK) {
        if (h1 < 0.080) {
          const name = h2 < 0.40 ? 'boulder_a' : h2 < 0.72 ? 'boulder_b' : 'pebbles';
          pushTree(name, 0, (h3 - 0.5) * 0.42, (h4 - 0.5) * 0.42);
        }
      } else if (m === MAT.SNOW) {
        // 雪地稀疏：巨石/碎石
        if (h1 < 0.030) {
          const name = h2 < 0.56 ? 'pebbles' : h2 < 0.86 ? 'boulder_b' : 'boulder_a';
          pushTree(name, 0, (h3 - 0.5) * 0.42, (h4 - 0.5) * 0.42);
        }
      } else if (m === MAT.DIRT && L === 0) {
        if (h1 < 0.030) pushTree('pebbles', 0, (h3 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
      } else if (m === MAT.SAND) {
        if (h1 < 0.015) pushTree('boulder_b', 0, (h3 - 0.5) * 0.4, (h4 - 0.5) * 0.4);
      }
    }
  }
}

/* =====================================================================
 *  四、精灵选择规则（含坡）与邻格校验
 * ===================================================================== */
const SLOPE_DIR_NAMES = ['N', 'E', 'S', 'W'];
const SLOPE_DC = [0, 1, 0, -1];   // dir 1..4 = N,E,S,W
const SLOPE_DR = [-1, 0, 1, 0];
function matKeyOf(m) { return MAT_INFO[m] ? MAT_INFO[m].key : ''; }
function isSlopeMat(m) { return SLOPE_MATS.indexOf(matKeyOf(m)) >= 0; }
function slopeCompat(m1, m2) {
  if (m1 === m2) return true;
  return (m1 === MAT.SNOW && m2 === MAT.ROCK) || (m1 === MAT.ROCK && m2 === MAT.SNOW);
}
// 坡合法性：本格材质/等级可出坡；抬升邻格 = L+1、非水/路/虚空/沙/泥/坡、材质兼容；相邻坡不冲突
function slopeValidAt(c, r) {
  const i = idx(c, r);
  const dir = MAP.slope[i];
  if (!dir) return false;
  const m = MAP.mat[i], L = MAP.lvl[i];
  if (!isSlopeMat(m) || L < 0 || L >= MAX_LEVEL) return false;
  const nc = c + SLOPE_DC[dir - 1], nr = r + SLOPE_DR[dir - 1];
  if (!inBounds(nc, nr)) return false;
  const j = idx(nc, nr);
  const nm = MAP.mat[j];
  if (nm !== MAT.GRASS && nm !== MAT.ROCK && nm !== MAT.SNOW) return false;
  if (MAP.slope[j] !== 0) return false;
  if (MAP.lvl[j] !== L + 1) return false;
  if (!slopeCompat(m, nm)) return false;
  // 相邻坡冲突：4 邻中已有坡时，必须同方向、同等级、同材质（可并排成宽带）
  for (let d = 0; d < 4; d++) {
    const cc = c + SLOPE_DC[d], rr = r + SLOPE_DR[d];
    if (!inBounds(cc, rr)) continue;
    const jj = idx(cc, rr);
    if (MAP.slope[jj] !== 0 && (MAP.slope[jj] !== dir || MAP.lvl[jj] !== L || MAP.mat[jj] !== m)) return false;
  }
  return true;
}
// v4 覆雪合法性：mat∈{GRASS,DIRT,ROCK} 且 slope==0 且 L∈0..5 且该格无积水（pond==0）；cv=0 恒合法（表示清除）。
// 水 / 路 / 雪地 / 沙地 / 虚空 / 坡 不可覆雪。
function coverValidAt(c, r, cv) {
  if (!inBounds(c, r)) return false;
  const v = cv | 0;
  if (v === 0) return true;
  if (v !== 1) return false;
  const i = idx(c, r);
  if (MAP.slope[i] || MAP.pond[i]) return false;
  const m = MAP.mat[i], L = MAP.lvl[i], k = matKeyOf(m).toLowerCase();
  if (COVER_SNOW_MATS.indexOf(matKeyOf(m)) < 0 || L < 0 || L > MAX_LEVEL) return false;
  return L === 0 ? !!SPR[`snowcover_${k}_f0`] : !!SPR[`snowcover_${k}_h${L}`];
}
// v4 地块积水状态合法性：state 0=干燥（恒合法）；1..3 需 mat∈{GRASS,DIRT,SAND} 且 slope==0 且 L==0 且 cover==0。
// 水 / 路 / 岩 / 雪地 / 虚空 / 坡格不可有积水；与覆雪互斥。
function pondValidAt(c, r, state) {
  if (!inBounds(c, r)) return false;
  const v = state | 0;
  if (v === 0) return true;
  if (v < 1 || v > 3) return false;
  const i = idx(c, r);
  if (MAP.slope[i] || MAP.lvl[i] !== 0 || MAP.cover[i]) return false;
  const m = MAP.mat[i], k = matKeyOf(m).toLowerCase();
  if (POND_MATS.indexOf(matKeyOf(m)) < 0) return false;
  // v5：s1 潮湿 = pond_<mat>_s1_f0；s2/s3 为 16 掩码精灵 pond_<mat>_s<2|3>_m0..m15，用 m0 作存在性探针
  return v === 1 ? !!SPR[`pond_${k}_s1_f0`] : !!SPR[`pond_${k}_s${v}_m0`];
}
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
/* ---- v5：确定性哈希 / 共享边缘哈希 / 邻接感知样式（Voronoi 分区 + 边缘抖动哈希）/ 积水合并掩码 ---- */
function u32(a, b, c) {
  let h = ((a >>> 0) ^ Math.imul(b | 0, 0x9e3779b1) ^ Math.imul(c | 0, 0x85ebca6b)) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d) >>> 0;
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39) >>> 0;
  return (h ^ (h >>> 15)) >>> 0;
}
const POND_DIR_BITS = [1, 2, 4, 8];             // N, E, S, W
const POND_DC = [0, 1, 0, -1], POND_DR = [-1, 0, 1, 0];
const POND_DIR_NAMES = ['N', 'E', 'S', 'W'];
// 共享边缘哈希（对称）：同一对相邻格无论从哪一侧调用都得到同一个值
//   水平相邻对（r 相同）：kind=0, a=min(c1,c2), b=r；垂直相邻对：kind=1, a=c1, b=min(r1,r2)
function edgeRand(c1, r1, c2, r2) {
  let kind, a, b;
  if (r1 === r2) { kind = 0; a = Math.min(c1, c2); b = r1; } else { kind = 1; a = c1; b = Math.min(r1, r2); }
  return (u32(a * 8 + kind, b, 0x3c6ef372) >>> 8) / 16777216;
}
// 两格是否为“可连通积水对”：均在界内、pond 都 ≥ 2（浅积水 / 积水；s2 与 s3 相邻亦可连通）、且 edgeRand < POND_CONNECT_P（约 68% 连通 → 随机合并 / 随机断开）
function pondConnectAt(c1, r1, c2, r2) {
  if (!inBounds(c1, r1) || !inBounds(c2, r2)) return false;
  if (MAP.pond[idx(c1, r1)] < 2 || MAP.pond[idx(c2, r2)] < 2) return false;
  return edgeRand(c1, r1, c2, r2) < POND_CONNECT_P;
}
// 4 邻连接掩码：N=1 E=2 S=4 W=8（仅 pond≥2 的格有掩码；干燥 / s1 潮湿恒为 0）；结果缓存到 MAP.pmask
function pondMaskAt(c, r) {
  if (!inBounds(c, r)) return 0;
  const i = idx(c, r);
  if (MAP.pond[i] < 2) return 0;
  let m = 0;
  for (let d = 0; d < 4; d++) {
    if (pondConnectAt(c, r, c + POND_DC[d], r + POND_DR[d])) m |= POND_DIR_BITS[d];
  }
  MAP.pmask[i] = m;
  return m;
}
// 样式族码（salt = famCode*1000003 + matId*7919 → 不同族/材质独立 Voronoi 分区）
const SF = { FLAT: 1, COLUMN: 2, WATER: 3, ROAD: 4, SNOWF: 5, SNOWC: 6, POND1: 7 };
const STYLE_N = { 1: 3, 2: 2, 3: 3, 4: 2, 5: 2, 6: 2, 7: 2 };
// 低频区域分区：抖动格点 Voronoi（格 9×7 tile）+ 边界带（d2−d1<4）由共享边缘哈希抖动 → 自然参差片区边界；
// 纯位置/状态函数（不含方向），因此恒确定且对称。
function voronoiStyle(c, r, salt, n) {
  const SX = 9, SY = 7;
  const gi = Math.floor(c / SX), gj = Math.floor(r / SY);
  let d1 = 1e18, d2 = 1e18, k1 = 0, k2 = 0;
  for (let dj = -1; dj <= 1; dj++) {
    for (let di = -1; di <= 1; di++) {
      const I = gi + di, J = gj + dj;
      const h1 = u32(I, J, salt ^ 0x51ed270b) / 4294967296;
      const h2 = u32(I, J, salt ^ 0x2f6bb1d3) / 4294967296;
      const sx = (I + 0.5) * SX + (h1 - 0.5) * 0.8 * SX;
      const sy = (J + 0.5) * SY + (h2 - 0.5) * 0.8 * SY;
      const dx = (c + 0.5) - sx, dy = (r + 0.5) - sy, d = dx * dx + dy * dy;
      const key = (I + 1024) * 4096 + (J + 1024);
      if (d < d1) { d2 = d1; k2 = k1; d1 = d; k1 = key; } else if (d < d2) { d2 = d; k2 = key; }
    }
  }
  let region = k1;
  if (d2 - d1 < 4.0) {
    const lo = Math.min(k1, k2), hi = Math.max(k1, k2);
    const h = u32(lo, hi, ((c * 73856093) ^ (r * 19349663) ^ salt) | 0);
    if (h & 1) region = k2;
  }
  return u32(region, (salt ^ 0x7a4c1f05) | 0, 17) % n;
}
// 当前格的样式族：与 cellForTile 优先级一致（VOID/坡/合并水格 = 单一样式族，返回 fam 0）
function styleFamAt(c, r) {
  const i = idx(c, r), m = MAP.mat[i], L = MAP.lvl[i];
  if (m === MAT.WATER) return { fam: SF.WATER, n: STYLE_N[SF.WATER], mat: m };
  if (m === MAT.ROAD) return { fam: SF.ROAD, n: STYLE_N[SF.ROAD], mat: m };
  if (m === MAT.VOID) return { fam: 0, n: 1, mat: 0 };
  if (MAP.slope[i]) return { fam: 0, n: 1, mat: m };
  if (L === 0) {
    const p = MAP.pond[i];
    if (p === 1) return { fam: SF.POND1, n: STYLE_N[SF.POND1], mat: m };
    if (p >= 2) return { fam: 0, n: 1, mat: m };
    if (MAP.cover[i] === 1) return { fam: SF.SNOWF, n: STYLE_N[SF.SNOWF], mat: m };
    return { fam: SF.FLAT, n: STYLE_N[SF.FLAT], mat: m };
  }
  if (MAP.cover[i] === 1) return { fam: SF.SNOWC, n: STYLE_N[SF.SNOWC], mat: m };
  return { fam: SF.COLUMN, n: STYLE_N[SF.COLUMN], mat: m };
}
// v5 邻接感知样式：返回该格当前精灵族的 style 编号（0 = 单一样式族：VOID / 坡 / 合并水格 / 越界）
//   平地 0..2、柱体 0..1、水 0..2、路 0..1、覆雪平地 0..1、覆雪柱体 0..1、潮湿 s1 0..1
function styleAt(c, r) {
  if (!inBounds(c, r)) return 0;
  const f = styleFamAt(c, r);
  if (!f.fam) return 0;
  const salt = (f.fam * 1000003 + f.mat * 7919) | 0;
  return voronoiStyle(c, r, salt, f.n);
}
function waterSpriteName(style, frame) { return style === 0 ? `water_${frame}` : `water_st${style}_f${frame}`; }
// 某族/材质/风格下的样式中文名（来自 JSON styles 块）
function styleNameFor(fam, mat, st) {
  const key = matKeyOf(mat), S = STYLE_INFO;
  if (fam === SF.FLAT) return (S.flat && S.flat[key] && S.flat[key][st]) || '';
  if (fam === SF.COLUMN) return (S.column && S.column[st]) || '';
  if (fam === SF.WATER) return (S.water && S.water[st]) || '';
  if (fam === SF.ROAD) return (S.road && S.road[st]) || '';
  if (fam === SF.SNOWF) return (S.snowcoverFlat && S.snowcoverFlat[st]) || '';
  if (fam === SF.SNOWC) return (S.snowcoverColumn && S.snowcoverColumn[st]) || '';
  if (fam === SF.POND1) return (S.pondDamp && S.pondDamp[st]) || '';
  return '';
}
// 当前格样式中文名（TARGET 读数用；来自 JSON styles 块）
function styleNameAt(c, r) {
  if (!inBounds(c, r)) return '';
  const f = styleFamAt(c, r);
  if (!f.fam) return '';
  return styleNameFor(f.fam, f.mat, styleAt(c, r));
}
/* ---- v6：每格图案变体（逐格 u32 哈希 + 邻居微调：逐格伪随机、左/上邻不同变体；纯位置函数，memo 缓存） ---- */
const VAR_SALT = 0x76af31c3;
const VAR_MEMO = new Int8Array(MAP_COLS * MAP_ROWS * 4).fill(-1);
function variantAt(c, r, n) {
  if (!(n > 1)) return 0;
  if (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) return -1;   // 无左邻/上邻
  const mi = (r * MAP_COLS + c) * 4 + (n - 1);
  const mv = VAR_MEMO[mi];
  if (mv >= 0) return mv;
  let k = u32(c, r, VAR_SALT) % n;
  const kw = c > 0 ? variantAt(c - 1, r, n) : -1;
  const kn = r > 0 ? variantAt(c, r - 1, n) : -1;
  if (k === kw || k === kn) k = (k + 1) % n;                          // 第一次微调
  if (n >= 3 && (k === kw || k === kn)) k = (k + 1) % n;              // n≥3 再微调一次 → 必与左/上邻不同；n==2 且两邻不同时接受一次冲突
  VAR_MEMO[mi] = k;
  return k;
}
// 某族/材质/风格下的变体总数 n（JSON variants.counts；单变体族 = 1）
function variantCountFor(fam, mat, st) {
  const C = VARIANT_INFO.counts || {};
  const key = fam === SF.FLAT ? 'flat' : fam === SF.COLUMN ? 'column' : fam === SF.WATER ? 'water' :
    fam === SF.SNOWF ? 'snowcoverFlat' : fam === SF.SNOWC ? 'snowcoverColumn' : fam === SF.POND1 ? 'pondDamp' :
    fam === SF.ROAD ? 'road' : '';
  const v = key ? C[key] : null;
  if (v == null) return 1;
  if (typeof v === 'number') return v;
  const per = v[matKeyOf(mat)];
  if (per == null) return 1;
  if (typeof per === 'number') return per;
  return per['s' + st] != null ? per['s' + st] : 1;
}
function variantCountAt(c, r) {
  if (!inBounds(c, r)) return 1;
  const f = styleFamAt(c, r);
  if (!f.fam) return 1;
  return variantCountFor(f.fam, f.mat, styleAt(c, r));
}
// 变体精灵名：k=0 → 基名（v5 原名）；k≥1 → 基名 + "_v<k>"
function variantSpriteName(base, k) { return k > 0 ? `${base}_v${k}` : base; }
// 变体中文名（= JSON 每个精灵的 variantName）：平地/柱体/水/潮湿 v0 = styleName，v≥1 = styleName+"·变式B/C/D"；覆雪族查 variants.names 表
function variantNameFor(fam, mat, st, k) {
  const N = VARIANT_INFO.names || {};
  const sn = styleNameFor(fam, mat, st);
  if (fam === SF.SNOWF || fam === SF.SNOWC) {
    const tbl = fam === SF.SNOWF ? N.snowcoverFlat : N.snowcoverColumn;
    const arr = tbl && tbl[matKeyOf(mat)] && tbl[matKeyOf(mat)]['s' + st];
    if (arr && arr[k] != null) return arr[k];
    return sn;
  }
  if (k === 0) return sn;
  const g = N.generic && N.generic[k];
  return g ? `${sn}·${g}` : sn;
}
// 当前格变体名（单变体族返回 ""；v0 返回 styleName）
function variantNameAt(c, r) {
  if (!inBounds(c, r)) return '';
  const f = styleFamAt(c, r);
  if (!f.fam) return '';
  const st = styleAt(c, r), n = variantCountFor(f.fam, f.mat, st);
  if (n <= 1) return '';
  return variantNameFor(f.fam, f.mat, st, variantAt(c, r, n));
}
// 坡格顶面中心高度（等级单位）：普通格 = L；坡格 = L + 0.5
function centerLevel(i) { return MAP.lvl[i] + (MAP.slope[i] ? 0.5 : 0); }
function cellForTile(c, r) {
  const i = idx(c, r);
  const m = MAP.mat[i], L = MAP.lvl[i];
  if (m === MAT.VOID) { MAP.pvari[i] = 0; return SPR.void; }
  const key = matKeyOf(m).toLowerCase();
  const sd = MAP.slope[i];
  if (m === MAT.ROAD) {
    const mask = roadMaskAt(c, r); MAP.variant[i] = mask; MAP.pvari[i] = 0;
    const st = styleAt(c, r);
    return SPR[st === 0 ? `road_${mask}` : `road_st${st}_${mask}`];                      // 2 套铺装风格（单变体）
  }
  if (sd) {
    const nm = `slope_${matKeyOf(m)}_${SLOPE_DIR_NAMES[sd - 1]}_b${L}`;
    if (SPR[nm] && L < MAX_LEVEL) { MAP.pvari[i] = 0; return SPR[nm]; }
  }
  const st = styleAt(c, r);
  const stTag = st === 0 ? '' : `st${st}_`;
  // 取变体精灵：k = variantAt(c,r,n)；缺失时退回 v0
  const pick = (base, k) => {
    const nm = variantSpriteName(base, k);
    return SPR[nm] || SPR[base];
  };
  if (m === MAT.WATER) {
    const k = variantAt(c, r, variantCountFor(SF.WATER, m, st)); MAP.pvari[i] = k;
    return pick(waterSpriteName(st, MAP.variant[i] % 4), k);                              // v6：3 风格 × 4 帧 × 2 变体
  }
  const cov = MAP.cover[i];
  if (L === 0) {
    const f = fringeAt(c, r); MAP.fringe[i] = f;
    const pst = MAP.pond[i];
    if (pst >= 2) {                                       // 相邻积水随机合并 → 4 邻连接掩码精灵（单变体）
      MAP.pvari[i] = 0;
      const nm = `pond_${key}_s${pst}_m${pondMaskAt(c, r)}`;
      if (SPR[nm]) return SPR[nm];
    }
    if (pst === 1) {                                      // 潮湿 s1：2 风格 × 2 变体
      const k = variantAt(c, r, variantCountFor(SF.POND1, m, st)); MAP.pvari[i] = k;
      return pick(`pond_${key}_${stTag}s1_f${f}`, k);
    }
    if (cov === 1) {                                      // 覆雪平地：2 风格 × 3|4 变体
      const k = variantAt(c, r, variantCountFor(SF.SNOWF, m, st)); MAP.pvari[i] = k;
      return pick(`snowcover_${key}_${stTag}f${f}`, k);
    }
    const k = variantAt(c, r, variantCountFor(SF.FLAT, m, st)); MAP.pvari[i] = k;
    return pick(`${key}_${stTag}f${f}`, k);               // 平地：3 风格 × 4 变体 × fringe
  }
  if (cov === 1) {                                        // 覆雪柱体：2 风格 × 3|4 变体
    const k = variantAt(c, r, variantCountFor(SF.SNOWC, m, st)); MAP.pvari[i] = k;
    return pick(`snowcover_${key}_${stTag}h${L}`, k);
  }
  const k = variantAt(c, r, variantCountFor(SF.COLUMN, m, st)); MAP.pvari[i] = k;
  return pick(`${key}_${stTag}h${L}`, k);                 // 柱体：2 风格 × 2 变体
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
const SPRITE_W = Math.SQRT2;              // √2 世界单位 = 128 atlas px（逻辑 64）
const SPRITE_H = 2.25 * Math.SQRT2;       // 2.25√2 世界单位 = 288 atlas px（逻辑 144）
const ANCHOR_LIFT = 0.875 * Math.SQRT2;   // 0.875√2 ≈ 1.2374 = 56 逻辑 px（锚点在脚底菱形中心上方 56 逻辑 px）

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
  const L = centerLevel(idx(o.col, o.row));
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

/* ---- 坡面几何（世界单位，相对坡格中心）----
 * 坡格 lvl = L（低边），slope 1..4 = N/E/S/W（抬升方向）。
 * 顶面高度 y(x,z) = HS*(L+0.5) + bx*(x-cx) + bz*(z-cz)：N(0,-HS) E(+HS,0) S(0,+HS) W(-HS,0)
 * 朝前两面峭壁顶缘：hSE(z)（+x 面，x=cx+0.5）与 hSW(x)（+z 面，z=cz+0.5） */
function slopeTopRel(dir, L, x, z) {
  const S = HEIGHT_STEP, c = S * (L + 0.5);
  if (dir === 1) return c - S * z;
  if (dir === 2) return c + S * x;
  if (dir === 3) return c + S * z;
  return c - S * x;
}
function slopeWallXRel(dir, L, z) {   // +x (SE) 面顶缘高度
  const S = HEIGHT_STEP, c = S * (L + 0.5);
  if (dir === 1) return c - S * z;
  if (dir === 2) return S * (L + 1);
  if (dir === 3) return c + S * z;
  return S * L;
}
function slopeWallZRel(dir, L, x) {   // +z (SW) 面顶缘高度
  const S = HEIGHT_STEP, c = S * (L + 0.5);
  if (dir === 1) return S * L;
  if (dir === 2) return c + S * x;
  if (dir === 3) return S * (L + 1);
  return c - S * x;
}

// 精确拾取：对候选格的顶面（水平或斜坡面）与朝前两面峭壁（+x / +z）做解析求交，取离相机最近（t 最小）的可见表面。
// 旧版迭代「地面交点 → 按该格高度重投影」对抬升格会收敛到身后的邻格（约 5–8% 采样错误）。
// v3：最高 LV5（2.04 世界单位）顶面在地面的投影最大偏移 ≈ 2.5 格 → 用 7×7 候选窗；坡格顶面为斜面、峭壁顶缘随另一轴线性变化。
function pickTile(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  _ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  _ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  _ray.setFromCamera(_ndc, camera);
  const o = _ray.ray.origin, d = _ray.ray.direction;
  if (Math.abs(d.y) < 1e-6) return null;
  const t0 = -o.y / d.y;
  if (t0 <= 0) return null;
  const gc = Math.floor(o.x + d.x * t0 + HALF_W);
  const gr = Math.floor(o.z + d.z * t0 + HALF_D);
  const S = HEIGHT_STEP, EPS = 1e-6;
  let best = null, bestT = Infinity;
  const cLo = Math.max(0, gc - 3), cHi = Math.min(MAP_COLS - 1, gc + 3);
  const rLo = Math.max(0, gr - 3), rHi = Math.min(MAP_ROWS - 1, gr + 3);
  for (let r = rLo; r <= rHi; r++) {
    for (let c = cLo; c <= cHi; c++) {
      const i = idx(c, r), L = MAP.lvl[i], sd = MAP.slope[i];
      const cx = c + 0.5 - HALF_W, cz = r + 0.5 - HALF_D;
      // ---- 顶面 ----
      let t;
      if (sd) {
        // 斜面：o.y + d.y t = C + bx (o.x + d.x t - cx) + bz (o.z + d.z t - cz)
        let bx = 0, bz = 0;
        if (sd === 1) bz = -S; else if (sd === 2) bx = S; else if (sd === 3) bz = S; else bx = -S;
        const C = S * (L + 0.5);
        const den = d.y - bx * d.x - bz * d.z;
        if (Math.abs(den) > 1e-9) {
          t = (C - o.y + bx * (o.x - cx) + bz * (o.z - cz)) / den;
          if (t > 0 && t < bestT) {
            const x = o.x + d.x * t - cx, z = o.z + d.z * t - cz;
            if (Math.abs(x) <= 0.5 + EPS && Math.abs(z) <= 0.5 + EPS) { bestT = t; best = { c, r }; }
          }
        }
      } else {
        const top = L * S;
        t = (top - o.y) / d.y;
        if (t > 0 && t < bestT) {
          const x = o.x + d.x * t, z = o.z + d.z * t;
          if (Math.abs(x - cx) <= 0.5 + EPS && Math.abs(z - cz) <= 0.5 + EPS) { bestT = t; best = { c, r }; }
        }
      }
      if (L === 0 && !sd) continue;
      // ---- 峭壁 +x（SE 暗面）：x = cx+0.5, z ∈ [cz-0.5, cz+0.5], y ∈ [0, hSE(z)] ----
      if (Math.abs(d.x) > 1e-9) {
        t = (cx + 0.5 - o.x) / d.x;
        if (t > 0 && t < bestT) {
          const y = o.y + d.y * t, zr = o.z + d.z * t - cz;
          const hTop = sd ? slopeWallXRel(sd, L, zr) : L * S;
          if (y >= 0 && y <= hTop + EPS && zr >= -0.5 - EPS && zr <= 0.5 + EPS) { bestT = t; best = { c, r }; }
        }
      }
      // ---- 峭壁 +z（SW 亮面）：z = cz+0.5, x ∈ [cx-0.5, cx+0.5], y ∈ [0, hSW(x)] ----
      if (Math.abs(d.z) > 1e-9) {
        t = (cz + 0.5 - o.z) / d.z;
        if (t > 0 && t < bestT) {
          const y = o.y + d.y * t, xr = o.x + d.x * t - cx;
          const hTop = sd ? slopeWallZRel(sd, L, xr) : L * S;
          if (y >= 0 && y <= hTop + EPS && xr >= -0.5 - EPS && xr <= 0.5 + EPS) { bestT = t; best = { c, r }; }
        }
      }
    }
  }
  return best;
}
const HOVER_FLAT = [-0.5, 0, -0.5, 0.5, 0, -0.5, 0.5, 0, 0.5, -0.5, 0, 0.5];
function placeHover(tile) {
  if (!tile) { hoverBox.visible = false; return; }
  const i = idx(tile.c, tile.r);
  const L = MAP.lvl[i], sd = MAP.slope[i];
  const cx = tile.c + 0.5 - HALF_W, cz = tile.r + 0.5 - HALF_D;
  const posAttr = hoverGeo.attributes.position;
  if (sd) {
    // 坡格：贴合坡面的倾斜四边形（四角为坡面四角在各自 (x,z) 处的局部高度）
    const sx = [-0.5, 0.5, 0.5, -0.5], sz = [-0.5, -0.5, 0.5, 0.5];
    for (let k = 0; k < 4; k++) posAttr.setXYZ(k, sx[k], slopeTopRel(sd, L, sx[k], sz[k]) + 0.03, sz[k]);
    hoverBox.position.set(cx, 0, cz);
  } else {
    for (let k = 0; k < 4; k++) posAttr.setXYZ(k, HOVER_FLAT[k * 3], 0, HOVER_FLAT[k * 3 + 2]);
    hoverBox.position.set(cx, L * HEIGHT_STEP + 0.03, cz);
  }
  posAttr.needsUpdate = true;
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
  const sd = MAP.slope[i];
  if (rEl.lvl) {
    if (sd) {
      rEl.lvl.textContent = `LV ${L}→${L + 1} · 坡↑${SLOPE_DIR_NAMES[sd - 1]}`;
      rEl.lvl.style.color = '#ffb347';
    } else {
      const pv = MAP.pond[i];
      const cw = pv > 0 ? ` · ${POND_CN[pv]}` : (MAP.cover[i] === 1 ? ' · 覆雪' : '');
      let extra = '';
      if (pv >= 2) {                                      // v5：合并水格读数追加连接态（连通 N/E/S/W 或 孤立）
        const mk = pondMaskAt(tile.c, tile.r);
        const dirs = POND_DIR_NAMES.filter((_, d) => mk & POND_DIR_BITS[d]);
        extra = ' · ' + (dirs.length ? '连通' + dirs.join('') : '孤立');
      } else if (!sd) {                                   // v5：追加样式名；v6：多图案族再追加变体名（"茂密草地 · 变式B" / "薄雪顶 · 疏斑露岩"）
        const sn = styleNameAt(tile.c, tile.r);
        if (sn) {
          extra = ' · ' + sn;
          const vn = variantNameAt(tile.c, tile.r);
          if (vn && vn !== sn) extra += ' · ' + (vn.indexOf(sn + '·') === 0 ? vn.slice(sn.length + 1) : vn);
        }
      }
      rEl.lvl.textContent = `LV ${L} · ${(L * HEIGHT_STEP).toFixed(2)} u${cw}${extra}`;
      rEl.lvl.style.color = L === 0 ? (pv === 2 || pv === 3 ? '#8fd8f0' : pv === 1 ? '#cfe9c8' : (cw ? '#bfe3ff' : '')) : '#ffb347';
    }
  }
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
function refreshTilesAround(col, row) {
  // 本格 + 四邻：fringe 依赖 N/W 邻、道路掩码依赖四邻、坡校验依赖四邻、v5 积水连通掩码依赖四邻；
  // 样式 styleAt 只依赖自身位置与自身状态（邻格材质/状态变化不改变本格样式族）
  for (const [dc, dr] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const c = col + dc, r = row + dr;
    if (!inBounds(c, r)) continue;
    const j = idx(c, r);
    if (MAP.slope[j] && !slopeValidAt(c, r)) MAP.slope[j] = 0;   // 邻格变化导致坡不再合法 → 自动清掉
    if (MAP.cover[j] && !coverValidAt(c, r, MAP.cover[j])) MAP.cover[j] = 0;   // v4：覆雪不再合法（材质/高度/坡变化）→ 自动清 cover
    if (MAP.pond[j] && !pondValidAt(c, r, MAP.pond[j])) MAP.pond[j] = 0;       // v4：积水状态不再合法（材质/高度/坡变化）→ 自动清 pond
    const cell = cellForTile(c, r);
    cellArray[j * 2] = cell[0];
    cellArray[j * 2 + 1] = cell[1];
    if (objMesh && OBJ_INDICES.has(j)) {
      for (const k of OBJ_INDICES.get(j)) placeObjectInstance(k);
      objMesh.instanceMatrix.needsUpdate = true;
    }
    updateMinimapPixel(c, r);
  }
  cellAttr.needsUpdate = true;
  updateSlopeCount();
  updateCoverCount();
  updateStyleStats();
}
function updateSlopeCount() {
  let sc = 0;
  for (let i = 0; i < TILE_COUNT; i++) if (MAP.slope[i]) sc++;
  setText('ro-slope', `${sc} TILES`);
}
function coverCounts() {
  let snow = 0, damp = 0, shallow = 0, flooded = 0;
  for (let i = 0; i < TILE_COUNT; i++) {
    if (MAP.cover[i] === 1) snow++;
    const v = MAP.pond[i]; if (v === 1) damp++; else if (v === 2) shallow++; else if (v === 3) flooded++;
  }
  return { snow, damp, shallow, flooded, pond: damp + shallow + flooded };
}
function updateCoverCount() {
  const c = coverCounts();
  // 四项各自 white-space:nowrap：折行只发生在状态项之间，不会把“标签 数值”拆到两行（textContent 与纯文本一致）
  const _wrap = (t) => `<span style="white-space:nowrap">${t}</span>`;
  const _cov = document.getElementById('ro-cover');
  if (_cov) _cov.innerHTML = [_wrap(`覆雪 ${c.snow}`), _wrap(`潮湿 ${c.damp}`), _wrap(`浅积水 ${c.shallow}`), _wrap(`积水 ${c.flooded}`)].join(' · ');
}
// v5：样式分布 & 积水连通统计（STYLE 行）
function styleStats() {
  const flat = [0, 0, 0], pondTot = [0, 0, 0, 0], conn = [0, 0, 0, 0];
  let multi = 0;
  for (let r = 0; r < MAP_ROWS; r++) {
    for (let c = 0; c < MAP_COLS; c++) {
      const i = idx(c, r), m = MAP.mat[i], L = MAP.lvl[i];
      if (m === MAT.VOID || m === MAT.WATER || m === MAT.ROAD || MAP.slope[i]) continue;
      if (L === 0) {
        const p = MAP.pond[i];
        if (p === 1) continue;
        if (p >= 2) { pondTot[p]++; if (pondMaskAt(c, r)) conn[p]++; continue; }
        if (MAP.cover[i] === 1) continue;
        flat[styleAt(c, r)]++; multi++;
      }
    }
  }
  return { flat, multi, pondTot, conn };
}
function updateStyleStats() {
  const el = document.getElementById('ro-styles');
  if (!el) return;
  const s = styleStats();
  const w = (t) => `<span style="white-space:nowrap">${t}</span>`;
  const pc = (a, b) => (b ? Math.round(a * 100 / b) + '%' : '0%');
  el.innerHTML = [
    w(`平地 s0/s1/s2 ${s.flat[0]} / ${s.flat[1]} / ${s.flat[2]}`),
    w(`连通 s2 ${s.conn[2]}/${s.pondTot[2]} (${pc(s.conn[2], s.pondTot[2])})`),
    w(`s3 ${s.conn[3]}/${s.pondTot[3]} (${pc(s.conn[3], s.pondTot[3])})`),
  ].join(' · ');
  updateVariantStats();
}
// v6：多图案族的变体分布（VARIANTS 行；只统计 n>1 的格）
function variantStats() {
  const cnt = [0, 0, 0, 0];
  for (let r = 0; r < MAP_ROWS; r++) {
    for (let c = 0; c < MAP_COLS; c++) {
      if (variantCountAt(c, r) <= 1) continue;
      const k = MAP.pvari[idx(c, r)];
      if (k < 4) cnt[k]++;
    }
  }
  return cnt;
}
function updateVariantStats() {
  const el = document.getElementById('ro-variants');
  if (!el) return;
  const v = variantStats();
  // 两行 2×2 排版：右栏宽度只够 ~30 个等宽字符，单行会被裁切
  el.style.whiteSpace = 'pre-line';
  el.textContent = `v0 ${v[0]} · v1 ${v[1]}\nv2 ${v[2]} · v3 ${v[3]}`;
}
// 兼容 v2 旧签名 setTile(col, row, material, level, variant)；新增可选第 6 参 slopeDir（0=无坡，1..4=N/E/S/W）。
// 不传 slopeDir 时该格视作普通台地/平铺（清掉旧坡）；要保留/设置坡请传 slopeDir 或随后调用 setSlope。
function setTile(col, row, material, level = 0, variant, slopeDir) {
  if (!inBounds(col, row)) return;
  const info = MAT_INFO[material];
  if (!info) return;
  const i = idx(col, row);
  MAP.mat[i] = material;
  // 仅 elevatable 材质（GRASS / ROCK / SAND / DIRT / SNOW）可抬升；WATER / ROAD / VOID 固定高度 0
  MAP.lvl[i] = info.elevatable ? clamp(level | 0, 0, MAX_LEVEL) : 0;
  if (variant !== undefined) MAP.variant[i] = variant;
  // 坡：只有 GRASS / ROCK / SNOW（SLOPE_MATS）可出坡，且 L ∈ 0..MAX_LEVEL-1
  MAP.slope[i] = (slopeDir !== undefined && isSlopeMat(material) && MAP.lvl[i] < MAX_LEVEL) ? clamp(slopeDir | 0, 0, 4) : 0;
  const isW = material === MAT.WATER;
  const wi = waterInstances.indexOf(i);
  if (isW) {
    if (variant === undefined) MAP.variant[i] = waterFrame;
    if (wi < 0) waterInstances.push(i);
  } else if (wi >= 0) {
    waterInstances.splice(wi, 1);
  }
  refreshTilesAround(col, row);
  // 若传入的坡不合法（抬升邻格不是 L+1 / 材质不兼容 / 相邻坡冲突），slopeValidAt 已在 refresh 中把它清掉
}
// 单独设坡：dir 0=清除，1..4=N/E/S/W；返回是否生效（不合法的坡不会写入并返回 false）
function setSlope(col, row, dir) {
  if (!inBounds(col, row)) return false;
  const i = idx(col, row);
  const d = clamp(dir | 0, 0, 4);
  if (d === 0) { MAP.slope[i] = 0; refreshTilesAround(col, row); return true; }
  MAP.slope[i] = d;
  if (!slopeValidAt(col, row)) { MAP.slope[i] = 0; refreshTilesAround(col, row); return false; }
  refreshTilesAround(col, row);
  return true;
}
// v4 覆雪：setCover(col, row, cover)  cover 0=清除 1=覆雪；返回是否生效（不合法时保持原状并返回 false）。
// setTile / setSlope 改变材质/高度/坡后，不合法的状态由 refreshTilesAround 自动清除（并同步邻格精灵与小地图）。
function setCover(col, row, cover) {
  if (!inBounds(col, row)) return false;
  const i = idx(col, row);
  const v = Math.trunc(Number(cover));
  if (!(v >= 0 && v <= 1)) return false;          // 越界值返回 false（不静默截断）
  if (v !== 0 && !coverValidAt(col, row, v)) return false;
  MAP.cover[i] = v;
  refreshTilesAround(col, row);
  return true;
}
// v4 地块积水状态：setPond(col, row, state)  state 0=干燥 1=潮湿 2=浅积水 3=积水；返回是否生效。
// 仅 LV0、slope==0 的 GRASS/DIRT/SAND；与覆雪互斥（该格 cover==1 时返回 false）。
function setPond(col, row, state) {
  if (!inBounds(col, row)) return false;
  const i = idx(col, row);
  const v = Math.trunc(Number(state));
  if (!(v >= 0 && v <= 3)) return false;          // 越界值返回 false（不静默截断）
  if (v !== 0 && !pondValidAt(col, row, v)) return false;
  MAP.pond[i] = v;
  refreshTilesAround(col, row);
  return true;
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

// 高度明度系数（LV0..LV5）；坡格用 L+0.5 取中间明度
const MM_F = [0.86, 1.0, 1.16, 1.32, 1.46, 1.62];
const MM_SNOW_LO = [158, 188, 220], MM_SNOW_HI = [228, 242, 252];
function mmColor(mat, L) {
  if (mat === MAT.SNOW) {
    const t = clamp(L / MAX_LEVEL, 0, 1);
    return [
      Math.round(MM_SNOW_LO[0] + (MM_SNOW_HI[0] - MM_SNOW_LO[0]) * t),
      Math.round(MM_SNOW_LO[1] + (MM_SNOW_HI[1] - MM_SNOW_LO[1]) * t),
      Math.round(MM_SNOW_LO[2] + (MM_SNOW_HI[2] - MM_SNOW_LO[2]) * t),
    ];
  }
  const c = MAT_COLOR[mat];
  const l0 = clamp(Math.floor(L), 0, MAX_LEVEL), l1 = Math.min(MAX_LEVEL, l0 + 1), fr = L - l0;
  const f = MM_F[l0] + (MM_F[l1] - MM_F[l0]) * fr;
  return [clamp(Math.round(c[0] * f), 0, 255), clamp(Math.round(c[1] * f), 0, 255), clamp(Math.round(c[2] * f), 0, 255)];
}
const MM_COVER_SNOW = [232, 243, 252], MM_POND_WATER = [46, 110, 150];   // v4：覆雪→雪白；积水→水蓝（s2/s3 混合目标色）
const MM_POND_MIX = [0, 0, 0.45, 0.70];      // 积水状态 0..3 向水蓝混合比例（s1 不混色，仅微暗）
function mmLerp(a, b, t) {
  return [Math.round(a[0] + (b[0] - a[0]) * t), Math.round(a[1] + (b[1] - a[1]) * t), Math.round(a[2] + (b[2] - a[2]) * t)];
}
function mmTileRGB(i) {
  if (MAP.mat[i] === MAT.VOID) return [18, 20, 26];
  if (MAP.mat[i] === MAT.WATER) return [40, 96, 140];
  const base = mmColor(MAP.mat[i], centerLevel(i));
  const pv = MAP.pond[i];
  if (pv === 1) return [Math.round(base[0] * 0.80), Math.round(base[1] * 0.80), Math.round(base[2] * 0.84)];   // 潮湿：微暗（略偏冷）
  if (pv >= 2) return mmLerp(base, MM_POND_WATER, MM_POND_MIX[pv]);      // 浅积水 45% / 积水 70% 向水蓝混合（保留材质色相）
  if (MAP.cover[i] === 1) return mmLerp(base, MM_COVER_SNOW, 0.62);      // 覆雪：向雪白混合 62%
  return base;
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
    if (def.key === 'VOID') continue;   // 图例只列 7 种可见材质（虚空不是地块材质）
    const row = document.createElement('div');
    row.className = 'type-row';
    const sw = document.createElement('canvas');
    sw.className = 'swatch';
    sw.width = 32; sw.height = 24;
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
  // v4：图例追加 2 项覆盖形态（覆雪 / 积水）
  for (const def of [{ flag: 'snow', name: '覆雪', tid: '#S', sw: 'snowcover_grass_f0', color: '#bfe3ff' },
                     { flag: 'pond', name: '潮湿', tid: '#P1', sw: 'pond_grass_s1_f0', color: '#cfe9c8' },
                     { flag: 'pond', name: '浅积水', tid: '#P2', sw: 'pond_grass_s2_m0', color: '#7fc6dd' },
                     { flag: 'pond', name: '积水', tid: '#P3', sw: 'pond_grass_s3_m0', color: '#4fa8cc' }]) {
    const row = document.createElement('div');
    row.className = 'type-row';
    const sw = document.createElement('canvas');
    sw.className = 'swatch';
    sw.width = 32; sw.height = 24;
    sw.dataset.flag = def.flag;
    sw.dataset.sw = def.sw;
    sw.dataset.color = def.color;
    const name = document.createElement('span');
    name.className = 'tname';
    name.textContent = def.name;
    const tid = document.createElement('span');
    tid.className = 'tid';
    tid.textContent = def.tid;
    row.append(sw, name, tid);
    listEl.appendChild(row);
  }
  const tc = document.getElementById('type-count');
  if (tc) tc.textContent = String(ATLAS_META.materials.filter((m) => m.key !== 'VOID').length + 4);
}
function buildTypeSwatches(atlasImg) {
  document.querySelectorAll('#type-list canvas.swatch').forEach((cv) => {
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, cv.width, cv.height);
    let sname = null, def = null;
    if (cv.dataset.flag) {
      sname = cv.dataset.sw;                       // v4：覆雪 / 潮湿 / 浅积水 / 积水 图例直接取对应精灵缩略图
      def = { color: cv.dataset.color };
    } else {
      const id = Number(cv.dataset.matId);
      def = MAT_INFO[id];
      // 图例缩略图：取精灵格底部菱形足迹区（atlas 128×64，位于格底 y=224..288）→ 32×16 居中
      if (def.key === 'VOID') sname = 'void';
      else if (def.key === 'WATER') sname = 'water_0';
      else if (def.key === 'ROAD') sname = 'road_5';
      else sname = def.flat[0];
    }
    if (!sname || !SPR[sname]) { ctx.fillStyle = def.color; ctx.fillRect(4, 4, 24, 16); return; }
    const [sc, sr] = SPR[sname];
    ctx.drawImage(atlasImg, sc * CELL_PX, sr * CELL_PY + (CELL_PY - 64), 128, 64, 0, 4, 32, 16);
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
  for (let k = 0; k < waterInstances.length; k++) {
    const i = waterInstances[k];
    const c = i % MAP_COLS, r = (i / MAP_COLS) | 0;
    MAP.variant[i] = waterFrame;   // 保持帧表与当前显示帧同步，编辑邻格刷新时不会跳回旧帧
    const stW = styleAt(c, r), kW = variantAt(c, r, variantCountFor(SF.WATER, MAP.mat[i], stW));   // v6：按该格水风格 + 图案变体取帧
    MAP.pvari[i] = kW;
    const cell = SPR[variantSpriteName(waterSpriteName(stW, waterFrame), kW)];
    if (!cell) continue;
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
updateSlopeCount();
updateCoverCount();
updateStyleStats();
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
  // v3 新增：坡
  slope: MAP.slope, setSlope, slopeValidAt, cellForTile, hoverBox, hoverGeo, mmColor, mmTileRGB,
  SLOPE_MATS, SLOPE_DIR_NAMES, centerLevel, slopeTopRel, slopeWallXRel, slopeWallZRel,
  MAX_LEVEL, HEIGHT_STEP, ATLAS_COLS, ATLAS_ROWS, CELL_PX, CELL_PY, SPRITE_H, ANCHOR_LIFT,
  // v4 新增：覆盖层（覆雪 / 积水）
  cover: MAP.cover, setCover, coverValidAt, coverCounts, updateCoverCount, COVER, COVER_SNOW_MATS,
  pond: MAP.pond, setPond, pondValidAt, POND, POND_MATS, POND_CN,
  SNOW_OBJ_MAP, mmLerp, MM_COVER_SNOW, MM_POND_WATER, MM_POND_MIX,
  // v5 新增：多风格 + 邻接感知样式 + 积水合并
  styleAt, styleNameAt, styleFamAt, voronoiStyle, u32, edgeRand, pondConnectAt, pondMaskAt, pmask: MAP.pmask,
  POND_CONNECT_P, POND_DIR_BITS, POND_DIR_NAMES, waterSpriteName, styleStats, STYLE_INFO, SF,
  // v6 新增：每风格图案变体
  variantAt, variantCountFor, variantCountAt, variantNameFor, variantNameAt, variantSpriteName,
  variantStats, updateVariantStats, pvari: MAP.pvari, VAR_SALT, VARIANT_INFO, styleNameFor,
};