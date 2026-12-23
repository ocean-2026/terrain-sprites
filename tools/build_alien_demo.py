#!/usr/bin/env python3
"""把 build/alien 的异星地表图集打包成单文件演示页 tactical_grid_alien.html
（内嵌 alien_atlas.png / alien_atlas_glow.png / alien_atlas.json 的 base64 + canvas 2D 等距渲染器）。"""
import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "build", "alien")
OUT = os.path.join(ROOT, "tactical_grid_alien.html")


def durl(name):
    with open(os.path.join(A, name), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


JS = r"""
const META = __META__;
const IMG = { atlas: new Image(), glow: new Image() };
let ready = 0;
function loadAll() {
  return new Promise((res) => {
    const done = () => { ready++; if (ready === 2) res(); };
    IMG.atlas.onload = done; IMG.atlas.src = __ATLAS__;
    IMG.glow.onload = done; IMG.glow.src = __GLOW__;
  });
}
const TILE = {}; META.tiles.forEach((t) => (TILE[t.name] = t));

// ---------------- 随机 & 噪声 ----------------
function hash2(x, y, s) {
  let h = (x * 374761393 + y * 668265263 + s * 2147483647) >>> 0;
  h = (h ^ (h >>> 13)) >>> 0; h = Math.imul(h, 1274126177) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}
function smooth(t) { return t * t * (3 - 2 * t); }
function vnoise(x, y, cells, seed) {
  const fx = x * cells, fy = y * cells;
  const x0 = Math.floor(fx), y0 = Math.floor(fy);
  const tx = smooth(fx - x0), ty = smooth(fy - y0);
  const w = (i, j) => hash2(((i % cells) + cells) % cells, ((j % cells) + cells) % cells, seed);
  const a = w(x0, y0), b = w(x0 + 1, y0), c = w(x0, y0 + 1), d = w(x0 + 1, y0 + 1);
  return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty;
}
function fbm(x, y, seed) {
  return vnoise(x, y, 4, seed) * 0.55 + vnoise(x, y, 8, seed + 7) * 0.30 + vnoise(x, y, 16, seed + 13) * 0.15;
}

// ---------------- 地图生成 ----------------
const COLS = 18, ROWS = 12;
const MATS = ["xmoss", "xash", "xcrys", "xsand", "xbio"];
const COL_MATS = new Set(["xmoss", "xash", "xcrys", "xbio"]);
let map = null, seed = 7;

function genMap(sd) {
  seed = sd;
  const cells = [];
  for (let r = 0; r < ROWS; r++) {
    cells.push([]);
    for (let c = 0; c < COLS; c++) {
      cells[r].push({ r, c });
    }
  }
  // 材质分区：大尺度噪声（cells=3 + 6 叠加）→ 连续成片的地貌带 + 少量逐格抖动
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const u = (c + 0.5) / COLS, v = (r + 0.5) / ROWS;
    let n = vnoise(u, v, 3, sd * 31 + 5) * 0.68 + vnoise(u, v, 6, sd * 31 + 9) * 0.32;
    n += (hash2(c, r, sd + 3) - 0.5) * 0.10;
    let mi;
    if (n < 0.25) mi = 0;        // xmoss 紫苔原
    else if (n < 0.42) mi = 2;   // xcrys 晶岩地
    else if (n < 0.56) mi = 1;   // xash 灰烬壳（火山带，收窄）
    else if (n < 0.72) mi = 4;   // xbio 菌毯
    else mi = 3;                 // xsand 赤砂
    cells[r][c].mat = MATS[mi];
  }
  // 高度：fbm 阶梯化，边缘压低，中心抬升
  const hb = fbm(0.37 + sd * 0.11, 0.61 + sd * 0.07, sd * 13 + 2);
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const nx = c / (COLS - 1) * 2 - 1, ny = r / (ROWS - 1) * 2 - 1;
    const edge = Math.max(Math.abs(nx), Math.abs(ny));
    let h = fbm((c + 0.5 + hb * 3) / COLS, (r + 0.5 + hb * 2) / ROWS, sd * 17 + 9) - Math.pow(edge, 1.6) * 0.30;
    h += (hash2(c, r, sd + 21) - 0.5) * 0.05;
    let lv = h < 0.30 ? 0 : h < 0.385 ? 1 : h < 0.455 ? 2 : h < 0.52 ? 3 : h < 0.575 ? 4 : 5;
    if (!COL_MATS.has(cells[r][c].mat) && lv > 0) lv = 0;           // xsand 只出平地
    if (edge > 0.86 && lv > 2) lv = 2;
    cells[r][c].lv = lv;
  }
  // 酸液池：低洼且 basin 噪声低处
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const ce = cells[r][c];
    const basin = fbm(c / COLS * 1.3 + 0.2, r / ROWS * 1.3 + 0.6, sd * 5 + 44);
    ce.liquid = ce.lv === 0 && basin < 0.36 && ce.mat !== "xsand" && ce.mat !== "xash";
    // 平地变体
    ce.var = Math.floor(hash2(c, r, sd + 77) * 4);
    // 物件
    ce.obj = null;
    if (ce.liquid) continue;
    const hh = hash2(c, r, sd + 131);
    const o = objFor(ce.mat, hh, hash2(c, r, sd + 150));
    if (o) ce.obj = o;
    // 平地 / 柱体 tile
    if (ce.lv === 0) ce.tile = ce.mat + "_v" + ce.var;
    else ce.tile = ce.mat + "_h" + ce.lv;
  }
  // 确保至少 2 个异星碑 & 若干晶柱群
  map = { cells, sd };
  return map;
}
function objFor(mat, a, b) {
  if (mat === "xmoss") return a < 0.045 ? "shroom_b" : a < 0.11 ? "shroom_a" : a < 0.21 ? "spore_grass" : a < 0.235 ? "tendril" : null;
  if (mat === "xbio") return a < 0.09 ? "pod" : a < 0.16 ? "tendril" : a < 0.20 ? "shroom_a" : a < 0.25 ? "spore_grass" : null;
  if (mat === "xcrys") return a < 0.13 ? "crystal_s" : a < 0.19 ? "crystal_l" : a < 0.205 ? "obelisk" : null;
  if (mat === "xsand") return a < 0.05 ? "crystal_s" : a < 0.07 ? "tendril" : a < 0.078 ? "obelisk" : a < 0.09 ? "spore_grass" : null;
  if (mat === "xash") return a < 0.035 ? "crystal_s" : a < 0.047 ? "obelisk" : a < 0.057 ? "crystal_l" : null;
  return null;
}

// ---------------- 渲染 ----------------
const canvas = document.getElementById("map");
const ctx = canvas.getContext("2d");
const PAD = 96;
const CW = (COLS + ROWS) * 64 + PAD * 2;
const CH = (COLS + ROWS) * 32 + 288 + PAD * 2;
canvas.width = CW; canvas.height = CH;
const state = { night: location.hash.includes("night"), anim: !location.hash.includes("still"), grid: false, frame: 0, hover: null, zoom: location.hash.includes("zoom") ? 1.5 : 1 };

function cellAnchor(c, r) {
  return [PAD + (c - r) * 64 + ROWS * 64, PAD + 224 + (c + r) * 32];
}
function drawGround(night) {
  ctx.clearRect(0, 0, CW, CH);
  // 背景
  const g = ctx.createLinearGradient(0, 0, 0, CH);
  if (night) { g.addColorStop(0, "#03060f"); g.addColorStop(1, "#070b1c"); }
  else { g.addColorStop(0, "#0a1420"); g.addColorStop(1, "#101c2a"); }
  ctx.fillStyle = g; ctx.fillRect(0, 0, CW, CH);
  // 远景星点
  if (night) {
    for (let i = 0; i < 140; i++) {
      const x = hash2(i, 1, 9) * CW, y = hash2(i, 2, 9) * CH * 0.55, a = 0.25 + hash2(i, 3, 9) * 0.6;
      ctx.fillStyle = `rgba(190,230,255,${a})`; ctx.fillRect(x, y, 1.6, 1.6);
    }
  }
  const cells = map.cells;
  for (let d = 0; d <= COLS + ROWS - 2; d++) {
    const r0 = Math.max(0, d - COLS + 1), r1 = Math.min(ROWS - 1, d);
    for (let r = r0; r <= r1; r++) {
      const c = d - r, ce = cells[r][c];
      const [ax, ay] = cellAnchor(c, r);
      let name = ce.tile;
      if (ce.liquid) name = "xacid_f" + state.frame;
      const t = TILE[name]; if (!t) continue;
      ctx.drawImage(IMG.atlas, t.cell[0], t.cell[1], 128, 288, Math.round(ax - 64), Math.round(ay - 256), 128, 288);
      if (ce.obj) {
        const ot = TILE[ce.obj];
        ctx.drawImage(IMG.atlas, ot.cell[0], ot.cell[1], 128, 288, Math.round(ax - 64), Math.round(ay - 256), 128, 288);
      }
    }
  }
}
function drawGlow() {
  const cells = map.cells;
  // pass 1：地面微光（screen 混合 + 压低透明度，避免满地"雪花噪点"盖过主体）
  ctx.save(); ctx.globalCompositeOperation = "screen"; ctx.globalAlpha = 0.55;
  for (let d = 0; d <= COLS + ROWS - 2; d++) {
    const r0 = Math.max(0, d - COLS + 1), r1 = Math.min(ROWS - 1, d);
    for (let r = r0; r <= r1; r++) {
      const c = d - r, ce = cells[r][c];
      const [ax, ay] = cellAnchor(c, r);
      const nm = ce.liquid ? "xacid_f" + state.frame : ce.tile;
      const t = TILE[nm]; if (!t) continue;
      ctx.drawImage(IMG.glow, t.cell[0], t.cell[1], 128, 288, Math.round(ax - 64), Math.round(ay - 256), 128, 288);
    }
  }
  ctx.restore();
  // pass 2：物件 / 酸液 强自发光（lighter 叠亮）
  ctx.save(); ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 0.92;
  for (let d = 0; d <= COLS + ROWS - 2; d++) {
    const r0 = Math.max(0, d - COLS + 1), r1 = Math.min(ROWS - 1, d);
    for (let r = r0; r <= r1; r++) {
      const c = d - r, ce = cells[r][c];
      const [ax, ay] = cellAnchor(c, r);
      const nm = ce.liquid ? "xacid_f" + state.frame : ce.obj;
      if (!nm) continue;
      const t = TILE[nm]; if (!t) continue;
      ctx.drawImage(IMG.glow, t.cell[0], t.cell[1], 128, 288, Math.round(ax - 64), Math.round(ay - 256), 128, 288);
    }
  }
  ctx.restore();
}
function drawGrid() {
  if (!state.grid) return;
  ctx.save(); ctx.strokeStyle = "rgba(91,224,234,0.28)"; ctx.lineWidth = 1;
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const [ax, ay] = cellAnchor(c, r);
    ctx.beginPath();
    ctx.moveTo(ax, ay - 32); ctx.lineTo(ax + 64, ay); ctx.lineTo(ax, ay + 32); ctx.lineTo(ax - 64, ay); ctx.closePath(); ctx.stroke();
  }
  if (state.hover) {
    const { c, r } = state.hover; const [ax, ay] = cellAnchor(c, r);
    ctx.strokeStyle = "rgba(255,140,210,0.95)"; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(ax, ay - 32); ctx.lineTo(ax + 64, ay); ctx.lineTo(ax, ay + 32); ctx.lineTo(ax - 64, ay); ctx.closePath(); ctx.stroke();
  }
  ctx.restore();
}
function render() {
  drawGround(state.night);
  drawGrid();
  if (state.night) {
    ctx.fillStyle = "rgba(3,6,24,0.82)"; ctx.fillRect(0, 0, CW, CH);
    drawGlow();
  }
  // 画布缩放（CSS）
  const wrap = document.getElementById("stage");
  const targetW = Math.min(wrap.clientWidth - 8, CW);
  canvas.style.width = Math.round(targetW * state.zoom) + "px";
  canvas.style.height = Math.round(CH * (targetW * state.zoom) / CW) + "px";
}

// 悬停拾取
canvas.addEventListener("pointermove", (e) => {
  const rect = canvas.getBoundingClientRect();
  const x = (e.clientX - rect.left) * CW / rect.width, y = (e.clientY - rect.top) * CH / rect.height;
  let best = null, bd = 1e9;
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const [ax, ay] = cellAnchor(c, r);
    // 从最上层（大 d）往下找
    const dd = Math.abs(x - ax) / 64 + Math.abs(y - ay) / 32;
    if (dd < 1.0 && (c + r) > (best ? best.c + best.r : -1)) best = { c, r, dd };
  }
  const prev = state.hover;
  state.hover = best ? { c: best.c, r: best.r } : null;
  const info = document.getElementById("hover");
  if (state.hover) {
    const ce = map.cells[state.hover.r][state.hover.c];
    const t = TILE[ce.liquid ? "xacid_f0" : ce.tile];
    const matZh = ce.liquid ? "酸液池 · 强腐蚀性发光液体（4 帧循环）" : `${META.materials[ce.mat].zh} ${META.materials[ce.mat].en}`;
    const ot = ce.obj ? TILE[ce.obj] : null;
    info.innerHTML = `<b>(${ce.c}, ${ce.r})</b> ${t.name} · ${matZh}` + (ce.lv ? ` · LV${ce.lv}` : "") +
      (ot ? ` · 物件 <span class="pk">${ot.zh}</span>（${ot.desc}）` : "");
  } else info.textContent = "把光标移到地块上查看：材质 / 高度 / 物件";
  if (!prev || !state.hover || prev.c !== state.hover.c || prev.r !== state.hover.r || state.grid) render();
});
canvas.addEventListener("pointerleave", () => { state.hover = null; render(); });

// ---------------- 控件 ----------------
function refreshHud() {
  document.getElementById("bNight").classList.toggle("on", state.night);
  document.getElementById("bAnim").classList.toggle("on", state.anim);
  document.getElementById("bGrid").classList.toggle("on", state.grid);
  document.body.classList.toggle("night", state.night);
}
document.getElementById("bNight").onclick = () => { state.night = !state.night; refreshHud(); render(); };
document.getElementById("bAnim").onclick = () => { state.anim = !state.anim; refreshHud(); };
document.getElementById("bGrid").onclick = () => { state.grid = !state.grid; refreshHud(); render(); };
document.getElementById("bSeed").onclick = () => { newMap(); };
document.getElementById("bZoom").onclick = (e) => { state.zoom = state.zoom === 1 ? 1.5 : 1; e.target.classList.toggle("on", state.zoom !== 1); render(); };
function newMap() {
  let s = Number(document.getElementById("seedIn").value) || 1;
  document.getElementById("seedIn").value = s;
  genMap(s);
  document.getElementById("bSeed").textContent = "换一张（seed " + s + "）";
  document.getElementById("bSeed").onclick = () => { document.getElementById("seedIn").value = s = s + 1; newMap(); };
  refreshHud(); render();
}

// 液面动画
setInterval(() => {
  if (!state.anim) return;
  state.frame = (state.frame + 1) % 4;
  render();
}, 170);

// 缩略图条
function buildStrip() {
  const strip = document.getElementById("strip");
  for (const t of META.tiles) {
    const el = document.createElement("div"); el.className = "tile";
    const cv = document.createElement("canvas"); cv.width = 72; cv.height = 112;
    const c2 = cv.getContext("2d");
    c2.fillStyle = "#0b1520"; c2.fillRect(0, 0, 72, 112);
    c2.imageSmoothingEnabled = false;
    c2.drawImage(IMG.atlas, t.cell[0], t.cell[1], 128, 288, 12, -2, 48, 109);
    el.appendChild(cv);
    const nm = document.createElement("span"); nm.className = "nm"; nm.textContent = t.name; el.appendChild(nm);
    el.onclick = () => { document.getElementById("hover").innerHTML = `<b>${t.name}</b> · ${t.desc}`; };
    strip.appendChild(el);
  }
}

window.addEventListener("resize", () => render());
loadAll().then(() => {
  buildStrip();
  const m = location.hash.match(/seed=(\d+)/);
  document.getElementById("seedIn").value = m ? m[1] : 7;
  newMap();
  refreshHud();
  document.body.classList.add("ready");
});
"""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TACTICAL GRID // XENO TERRAIN v1 · 异星地表</title>
<style>
  :root { --bg:#050a12; --panel:#0a1420; --line:#1a3044; --cy:#5be0ea; --pk:#ff6fb5; --txt:#c9dbe6; --dim:#6e8ba0; }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; background: var(--bg); color: var(--txt);
    font-family: ui-monospace, "SFMono-Regular", Menlo, Consolas, "Noto Sans Mono CJK SC", monospace; }
  body { background: radial-gradient(1200px 600px at 50% -10%, #0e2030 0%, #050a12 60%); }
  header { display:flex; align-items:center; gap:14px; padding:12px 18px; border-bottom:1px solid var(--line);
    background: linear-gradient(180deg, rgba(12,26,40,.95), rgba(8,16,26,.85)); flex-wrap: wrap; }
  h1 { font-size:16px; margin:0; letter-spacing:.08em; color:#e8f7fb; font-weight:700; }
  h1 small { color: var(--cy); font-weight:600; margin-left:8px; letter-spacing:.04em; }
  .meta { color: var(--dim); font-size:12px; }
  .spacer { flex:1; }
  button { font: inherit; font-size:12px; color:#bfe9f2; background:#0e2233; border:1px solid #23506a; border-radius:4px;
    padding:6px 10px; cursor:pointer; letter-spacing:.03em; }
  button:hover { border-color: var(--cy); color:#fff; }
  button.on { background: #123a4a; border-color: var(--cy); color:#e6fbff; box-shadow: 0 0 0 1px rgba(91,224,234,.35) inset; }
  #seedIn { width:64px; font:inherit; font-size:12px; background:#0a1a28; color:#cfeef6; border:1px solid #23506a; border-radius:4px; padding:5px 6px; }
  #stage { padding: 8px 12px 0; overflow:auto; text-align:center; }
  canvas#map { display:inline-block; border:1px solid #163045; border-radius:6px; box-shadow: 0 12px 40px rgba(0,0,0,.55), 0 0 0 1px rgba(91,224,234,.08); }
  body.night canvas#map { border-color:#2a2f66; box-shadow: 0 12px 50px rgba(40,30,110,.55), 0 0 0 1px rgba(255,111,181,.18); }
  #hover { padding:8px 18px; font-size:13px; color:#bcd3e0; min-height:34px; border-top:1px solid var(--line); border-bottom:1px solid var(--line);
    background: rgba(8,16,26,.7); }
  #hover b { color: var(--cy); } #hover .pk { color: var(--pk); }
  #stripWrap { padding:10px 14px 18px; }
  #stripTitle { font-size:12px; color: var(--dim); margin-bottom:6px; letter-spacing:.06em; }
  #strip { display:flex; gap:8px; overflow-x:auto; padding-bottom:8px; }
  .tile { flex:0 0 auto; width:72px; text-align:center; cursor:pointer; border:1px solid transparent; border-radius:4px; padding:2px 0; }
  .tile:hover { border-color:#2c5a74; background: rgba(20,40,60,.5); }
  .tile canvas { display:block; margin:0 auto; }
  .tile .nm { font-size:10px; color:#8fb2c6; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  footer { padding: 6px 18px 16px; color: var(--dim); font-size:11px; }
</style>
</head>
<body>
<header>
  <h1>TACTICAL GRID // XENO TERRAIN <small>v1 · 异星地表图集</small></h1>
  <span class="meta">52 tiles · atlas 1024×2016 · iso 2:1 128×64 diamond · LV0–LV5</span>
  <span class="spacer"></span>
  <button id="bNight" title="切换白昼 / 夜间生物荧光（快捷键 N）">☾ 夜 · 生物荧光</button>
  <button id="bAnim" class="on" title="酸液池 4 帧循环动画（快捷键 A）">◉ 液面动画</button>
  <button id="bGrid" title="显示等距网格与悬停格（快捷键 G）"># 网格</button>
  <button id="bZoom" title="放大 / 还原">⤢ 放大</button>
  <input id="seedIn" value="7" title="地图 seed">
  <button id="bSeed">换一张</button>
</header>
<div id="stage"><canvas id="map"></canvas></div>
<div id="hover">把光标移到地块上查看：材质 / 高度 / 物件</div>
<div id="stripWrap">
  <div id="stripTitle">TILE INDEX · 52 个地块（点击查看说明）：</div>
  <div id="strip"></div>
</div>
<footer>XENO TERRAIN v1 —— 平地（xmoss 紫苔原 / xash 灰烬壳 / xcrys 晶岩地 / xsand 赤砂 / xbio 菌毯 × 4 变体）· 柱体（LV1–LV5）· 酸液池（4 帧）· 物件 8 种。投影契约与 v6 地形一致（菱形 64×32 逻辑 / 128×64 图集，锚点 (64,256)，每级抬升 32 图集 px）。</footer>
<script>
__SCRIPT__
document.addEventListener("keydown", (e) => {
  if (e.target && e.target.tagName === "INPUT") return;
  const k = e.key.toLowerCase();
  if (k === "n") document.getElementById("bNight").click();
  if (k === "a") document.getElementById("bAnim").click();
  if (k === "g") document.getElementById("bGrid").click();
});
</script>
</body>
</html>
"""


def main():
    meta = json.load(open(os.path.join(A, "alien_atlas.json"), encoding="utf-8"))
    js = JS.replace("__META__", json.dumps(meta, ensure_ascii=False))
    js = js.replace("__ATLAS__", '"' + durl("alien_atlas.png") + '"').replace("__GLOW__", '"' + durl("alien_atlas_glow.png") + '"')
    html = HTML.replace("__SCRIPT__", js)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print("html", OUT, os.path.getsize(OUT))


if __name__ == "__main__":
    main()