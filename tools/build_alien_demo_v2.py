#!/usr/bin/env python3
"""把 build/alien 的异星地表图集 v2 打包成单文件演示页 tactical_grid_alien.html。

v2 变化：
  · 主题切换：异星·生物荧光（xmoss/xcrys/xash/xbio/xsand/xice） / 荒芜异星（xrock/xdust/xrust/xbone/xslag/xice）
  · 水体：xwater（异星水体）+ xacid（酸液池），4 帧循环
  · 水岸过渡：陆地侧 <mat>_sh_<edge>（湿岸带 + 浪沫线 + 材质碎屑，xice = 碎冰屑）；
              水侧 xwater_ice_<edge>（浮冰/碎冰） 与 xwater_foam_<edge>（浪沫）
  · 夜间修复：不再整屏压黑 82%（那样只剩发光点），改为暗蓝月色薄罩（地形保持可见）+ screen/lighter 叠发光
"""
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
const COL_MATS = new Set(["xmoss", "xash", "xcrys", "xbio", "xice", "xrock", "xrust", "xbone", "xslag"]);
const DIRS = [["ne", 0, -1], ["se", 1, 0], ["sw", 0, 1], ["nw", -1, 0]];
let map = null, seed = 7, theme = location.hash.includes("barren") ? "barren" : "alien";
let labMode = location.hash.includes("lab");

function pickMat(th, n, iceN) {
  if (iceN > 0.655) return "xice";            // 寒带冰层（独立噪声，约 12% 地块）
  if (th === "alien") {
    if (n < 0.25) return "xmoss"; else if (n < 0.42) return "xcrys"; else if (n < 0.56) return "xash";
    else if (n < 0.72) return "xbio"; else return "xsand";
  }
  if (n < 0.25) return "xrock"; else if (n < 0.42) return "xdust"; else if (n < 0.58) return "xrust";
  else if (n < 0.74) return "xbone"; else return "xslag";
}

function genMap(sd, th) {
  seed = sd; theme = th;
  const cells = [];
  for (let r = 0; r < ROWS; r++) { cells.push([]); for (let c = 0; c < COLS; c++) cells[r].push({ r, c }); }
  const at = (c, r) => (r >= 0 && r < ROWS && c >= 0 && c < COLS) ? cells[r][c] : null;
  // 材质分区
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const u = (c + 0.5) / COLS, v = (r + 0.5) / ROWS;
    let n = vnoise(u, v, 3, sd * 31 + 5) * 0.68 + vnoise(u, v, 6, sd * 31 + 9) * 0.32;
    n += (hash2(c, r, sd + 3) - 0.5) * 0.10;
    const iceN = vnoise(u, v, 3, sd * 41 + 13) * 0.65 + vnoise(u, v, 7, sd * 41 + 17) * 0.35;
    cells[r][c].mat = pickMat(th, n, iceN);
  }
  // 高度：fbm 阶梯化，边缘压低
  const hb = fbm(0.37 + sd * 0.11, 0.61 + sd * 0.07, sd * 13 + 2);
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const nx = c / (COLS - 1) * 2 - 1, ny = r / (ROWS - 1) * 2 - 1;
    const edge = Math.max(Math.abs(nx), Math.abs(ny));
    let h = fbm((c + 0.5 + hb * 3) / COLS, (r + 0.5 + hb * 2) / ROWS, sd * 17 + 9) - Math.pow(edge, 1.6) * 0.30;
    h += (hash2(c, r, sd + 21) - 0.5) * 0.05;
    let lv = h < 0.30 ? 0 : h < 0.385 ? 1 : h < 0.455 ? 2 : h < 0.52 ? 3 : h < 0.575 ? 4 : 5;
    if (!COL_MATS.has(cells[r][c].mat) && lv > 0) lv = 0;      // xsand / xdust 只出平地
    if (edge > 0.86 && lv > 2) lv = 2;
    cells[r][c].lv = lv;
  }
  // 水体：低洼 + basin 噪声低 + 不允许紧邻抬升地块（保证岸线叠加层对齐）
  const want = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const ce = cells[r][c];
    const basin = fbm(c / COLS * 1.3 + 0.2, r / ROWS * 1.3 + 0.6, sd * 5 + 44);
    want.push([c, r, ce.lv === 0 && basin < 0.375 && ce.mat !== "xsand" && ce.mat !== "xdust"]);
  }
  for (const [c, r, ok] of want) {
    if (!ok) continue;
    let allow = true;
    for (const [e, dc, dr] of DIRS) { const nb = at(c + dc, r + dr); if (nb && nb.lv > 0) { allow = false; break; } }
    cells[r][c].liquid = allow;
    if (allow) {
      const wt = fbm(c / COLS * 0.9 + 0.5, r / ROWS * 0.9 + 0.1, sd * 7 + 3);
      cells[r][c].water = (th === "alien" && wt > 0.54) ? "xacid" : "xwater";
    }
  }
  // tile / 变体 / 物件
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const ce = cells[r][c];
    ce.var = Math.floor(hash2(c, r, sd + 77) * 4);
    ce.obj = null; ce.sh = [];
    if (ce.liquid) continue;
    if (ce.lv === 0) ce.tile = ce.mat + "_v" + ce.var; else ce.tile = ce.mat + "_h" + ce.lv;
    const o = objFor(ce.mat, hash2(c, r, sd + 131));
    if (o) ce.obj = o;
  }
  applyShores(cells);
  map = { cells, sd, theme: th };
  return map;
}

// 岸线叠加层：陆地侧 <mat>_sh_<edge>；水侧 xwater_ice_<edge>（邻居是 xice）/ xwater_foam_<edge>
function applyShores(cells) {
  const at = (c, r) => (r >= 0 && r < ROWS && c >= 0 && c < COLS) ? cells[r][c] : null;
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const ce = cells[r][c];
    for (const [e, dc, dr] of DIRS) {
      const nb = at(c + dc, r + dr);
      if (ce.liquid) {
        if (!nb) ce.sh.push("xwater_foam_" + e);
        else if (!nb.liquid && nb.lv === 0) ce.sh.push((nb.mat === "xice" ? "xwater_ice_" : "xwater_foam_") + e);
      } else if (ce.lv === 0) {
        if (nb && nb.liquid) ce.sh.push(ce.mat + "_sh_" + e);
      }
    }
  }
}

// 岸线样张：3×3 小块 —— 中心 1 格陆地、周围 8 格水；24 个材质岛铺满全图，一眼看全 11 种岸线 × 4 边 + 冰岸碎冰
const LAB_MATS = ["xmoss", "xash", "xcrys", "xsand", "xbio", "xice",
                  "xrock", "xdust", "xrust", "xbone", "xslag", "xice",
                  "xice", "xmoss", "xrock", "xcrys", "xbio", "xice",
                  "xice", "xrock", "xbone", "xrust", "xslag", "xice"];
function genLab() {
  const cells = [];
  for (let r = 0; r < ROWS; r++) { cells.push([]); for (let c = 0; c < COLS; c++) cells[r].push({ r, c }); }
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const ce = cells[r][c]; const br = Math.floor(r / 3), bc = Math.floor(c / 3);
    ce.lv = 0; ce.obj = null; ce.sh = []; ce.var = (c + r) % 4;
    if (r % 3 === 1 && c % 3 === 1) {
      ce.mat = LAB_MATS[(br * 6 + bc) % LAB_MATS.length]; ce.liquid = false; ce.tile = ce.mat + "_v" + ce.var;
    } else { ce.liquid = true; ce.water = ((br + bc) % 2 === 0) ? "xwater" : "xacid"; }
  }
  applyShores(cells);
  map = { cells, sd: 0, theme: "lab" };
  return map;
}

function objFor(mat, a) {
  // 异星 · 生物荧光
  if (mat === "xmoss") return a < 0.045 ? "shroom_b" : a < 0.11 ? "shroom_a" : a < 0.21 ? "spore_grass" : a < 0.235 ? "tendril" : null;
  if (mat === "xbio") return a < 0.09 ? "pod" : a < 0.16 ? "tendril" : a < 0.20 ? "shroom_a" : a < 0.25 ? "spore_grass" : null;
  if (mat === "xcrys") return a < 0.13 ? "crystal_s" : a < 0.19 ? "crystal_l" : a < 0.205 ? "obelisk" : null;
  if (mat === "xsand") return a < 0.05 ? "crystal_s" : a < 0.07 ? "tendril" : a < 0.078 ? "obelisk" : a < 0.09 ? "spore_grass" : null;
  if (mat === "xash") return a < 0.035 ? "crystal_s" : a < 0.047 ? "obelisk" : a < 0.057 ? "crystal_l" : null;
  // 荒芜异星
  if (mat === "xrock") return a < 0.08 ? "hoodoo" : a < 0.14 ? "spire" : a < 0.175 ? "ribcage" : a < 0.195 ? "skull" : null;
  if (mat === "xdust") return a < 0.06 ? "drybush" : a < 0.10 ? "boneheap" : a < 0.14 ? "skull" : a < 0.16 ? "wreck" : null;
  if (mat === "xrust") return a < 0.07 ? "wreck" : a < 0.13 ? "spire" : a < 0.17 ? "deadtree" : a < 0.19 ? "hoodoo" : null;
  if (mat === "xbone") return a < 0.10 ? "ribcage" : a < 0.17 ? "boneheap" : a < 0.21 ? "skull" : a < 0.23 ? "deadtree" : null;
  if (mat === "xslag") return a < 0.07 ? "spire" : a < 0.11 ? "hoodoo" : a < 0.14 ? "wreck" : a < 0.16 ? "skull" : null;
  // 冰层
  if (mat === "xice") return a < 0.10 ? "ice_spike" : a < 0.17 ? "ice_boulder" : a < 0.21 ? "frozen_shrub" : a < 0.23 ? "skull" : null;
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
function liquidTile(ce) { return (ce.water || "xwater") + "_f" + state.frame; }
function eachCell(fn) {
  const cells = map.cells;
  for (let d = 0; d <= COLS + ROWS - 2; d++) {
    const r0 = Math.max(0, d - COLS + 1), r1 = Math.min(ROWS - 1, d);
    for (let r = r0; r <= r1; r++) fn(cells[r][d - r], d - r, r);
  }
}
function drawCell(img, name, ax, ay, lift) {
  const t = TILE[name]; if (!t) return;
  ctx.drawImage(img, t.cell[0], t.cell[1], 128, 288, Math.round(ax - 64), Math.round(ay - 256 - (lift || 0)), 128, 288);
}
function drawGround(night) {
  ctx.clearRect(0, 0, CW, CH);
  const g = ctx.createLinearGradient(0, 0, 0, CH);
  if (night) { g.addColorStop(0, "#040815"); g.addColorStop(1, "#0a1226"); }
  else { g.addColorStop(0, "#0a1420"); g.addColorStop(1, "#101c2a"); }
  ctx.fillStyle = g; ctx.fillRect(0, 0, CW, CH);
  if (night) {
    for (let i = 0; i < 150; i++) {
      const x = hash2(i, 1, 9) * CW, y = hash2(i, 2, 9) * CH * 0.55, a = 0.25 + hash2(i, 3, 9) * 0.6;
      ctx.fillStyle = `rgba(190,230,255,${a})`; ctx.fillRect(x, y, 1.6, 1.6);
    }
  }
  eachCell((ce, c, r) => {
    const [ax, ay] = cellAnchor(c, r);
    drawCell(IMG.atlas, ce.liquid ? liquidTile(ce) : ce.tile, ax, ay, 0);
    for (const s of ce.sh) drawCell(IMG.atlas, s, ax, ay, 0);           // 岸线过渡叠加层
    if (ce.obj) drawCell(IMG.atlas, ce.obj, ax, ay, ce.lv * 32);        // 物件（柱体上则抬到柱顶）
  });
}
function drawGlow() {
  // pass 1：地面 / 岸线 微光（screen 混合 + 压低透明度，避免满地"雪花噪点"盖过主体）
  ctx.save(); ctx.globalCompositeOperation = "screen"; ctx.globalAlpha = 0.62;
  eachCell((ce, c, r) => {
    const [ax, ay] = cellAnchor(c, r);
    drawCell(IMG.glow, ce.liquid ? liquidTile(ce) : ce.tile, ax, ay, 0);
    for (const s of ce.sh) drawCell(IMG.glow, s, ax, ay, 0);
  });
  ctx.restore();
  // pass 2：物件 / 液体 强自发光（lighter 叠亮）
  ctx.save(); ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 0.92;
  eachCell((ce, c, r) => {
    const [ax, ay] = cellAnchor(c, r);
    if (ce.liquid) drawCell(IMG.glow, liquidTile(ce), ax, ay, 0);
    if (ce.obj) drawCell(IMG.glow, ce.obj, ax, ay, ce.lv * 32);
  });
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
    // 月色薄罩：只压暗约 45% 并偏蓝，地形/材质/物件仍然清晰可辨（v1 曾压黑 82% → 只剩光点）
    ctx.fillStyle = "rgba(10,16,50,0.46)"; ctx.fillRect(0, 0, CW, CH);
    drawGlow();
  }
  const wrap = document.getElementById("stage");
  const targetW = Math.min(wrap.clientWidth - 8, CW);
  canvas.style.width = Math.round(targetW * state.zoom) + "px";
  canvas.style.height = Math.round(CH * (targetW * state.zoom) / CW) + "px";
}

// 悬停拾取
canvas.addEventListener("pointermove", (e) => {
  const rect = canvas.getBoundingClientRect();
  const x = (e.clientX - rect.left) * CW / rect.width, y = (e.clientY - rect.top) * CH / rect.height;
  let best = null;
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    const [ax, ay] = cellAnchor(c, r);
    const dd = Math.abs(x - ax) / 64 + Math.abs(y - (ay - map.cells[r][c].lv * 0)) / 32;
    if (dd < 1.0 && (c + r) > (best ? best.c + best.r : -1)) best = { c, r };
  }
  const prev = state.hover;
  state.hover = best ? { c: best.c, r: best.r } : null;
  const info = document.getElementById("hover");
  if (state.hover) {
    const ce = map.cells[state.hover.r][state.hover.c];
    const t = TILE[ce.liquid ? (ce.water || "xwater") + "_f0" : ce.tile];
    const matZh = ce.liquid ? `${META.liquid[ce.water || "xwater"].zh}（4 帧循环动画）`
      : `${META.materials[ce.mat].zh} ${META.materials[ce.mat].en}`;
    const ot = ce.obj ? TILE[ce.obj] : null;
    info.innerHTML = `<b>(${ce.c}, ${ce.r})</b> ${t.name} · ${matZh}` + (ce.lv ? ` · LV${ce.lv}` : "") +
      (ot ? ` · 物件 <span class="pk">${ot.zh}</span>（${ot.desc}）` : "") +
      (ce.sh.length ? ` · 岸线 <span class="cy">${ce.sh.map((x) => x).join(" + ")}</span>` : "");
  } else info.textContent = "把光标移到地块上查看：材质 / 高度 / 物件 / 岸线";
  if (!prev || !state.hover || prev.c !== state.hover.c || prev.r !== state.hover.r || state.grid) render();
});
canvas.addEventListener("pointerleave", () => { state.hover = null; render(); });

// ---------------- 控件 ----------------
function refreshHud() {
  document.getElementById("bNight").classList.toggle("on", state.night);
  document.getElementById("bAnim").classList.toggle("on", state.anim);
  document.getElementById("bGrid").classList.toggle("on", state.grid);
  document.getElementById("bThAlien").classList.toggle("on", theme === "alien");
  document.getElementById("bThBarren").classList.toggle("on", theme === "barren" && !labMode);
  document.getElementById("bLab").classList.toggle("on", labMode);
  document.getElementById("bThAlien").classList.toggle("on", theme === "alien" && !labMode);
  document.body.classList.toggle("night", state.night);
}
document.getElementById("bNight").onclick = () => { state.night = !state.night; refreshHud(); render(); };
document.getElementById("bAnim").onclick = () => { state.anim = !state.anim; refreshHud(); };
document.getElementById("bGrid").onclick = () => { state.grid = !state.grid; refreshHud(); render(); };
document.getElementById("bThAlien").onclick = () => { if (theme !== "alien" || labMode) newMap(seed, "alien", false); };
document.getElementById("bThBarren").onclick = () => { if (theme !== "barren" || labMode) newMap(seed, "barren", false); };
document.getElementById("bLab").onclick = () => { newMap(seed, theme, !labMode); };
document.getElementById("bZoom").onclick = (e) => { state.zoom = state.zoom === 1 ? 1.5 : 1; e.target.classList.toggle("on", state.zoom !== 1); render(); };
document.getElementById("bSeed").onclick = () => newMap(seed, theme, false);
document.getElementById("seedIn").onchange = () => newMap(Number(document.getElementById("seedIn").value) || 1, theme, false);
function newMap(s, th, lab) {
  s = Number(s) || 1;
  labMode = !!lab;
  document.getElementById("seedIn").value = s;
  if (labMode) genLab(); else genMap(s, th || theme);
  refreshHud(); render();
}

setInterval(() => {
  if (!state.anim) return;
  state.frame = (state.frame + 1) % 4;
  render();
}, 170);

// 缩略图条（按 section 分组）
function buildStrip() {
  const strip = document.getElementById("strip");
  const bySec = {};
  for (const t of META.tiles) { (bySec[t.section || "其它"] = bySec[t.section || "其它"] || []).push(t); }
  for (const sec of META.sections || Object.keys(bySec)) {
    const list = bySec[sec]; if (!list) continue;
    const block = document.createElement("div"); block.className = "sec";
    const h = document.createElement("div"); h.className = "sech"; h.textContent = `${sec} · ${list.length}`; block.appendChild(h);
    const row = document.createElement("div"); row.className = "secrow";
    for (const t of list) {
      const el = document.createElement("div"); el.className = "tile";
      const cv = document.createElement("canvas"); cv.width = 60; cv.height = 94;
      const c2 = cv.getContext("2d");
      c2.fillStyle = "#0b1520"; c2.fillRect(0, 0, 60, 94);
      c2.imageSmoothingEnabled = false;
      c2.drawImage(IMG.atlas, t.cell[0], t.cell[1], 128, 288, 6, -2, 48, 108);
      el.appendChild(cv);
      const nm = document.createElement("span"); nm.className = "nm"; nm.textContent = t.name.replace(/^(xmoss|xash|xcrys|xsand|xbio|xice|xrock|xdust|xrust|xbone|xslag|xwater|xacid)_/, "$1·"); el.appendChild(nm);
      el.onclick = () => { document.getElementById("hover").innerHTML = `<b>${t.name}</b> · ${t.desc}`; };
      row.appendChild(el);
    }
    block.appendChild(row); strip.appendChild(block);
  }
}

window.addEventListener("resize", () => render());
loadAll().then(() => {
  buildStrip();
  const m = location.hash.match(/seed=(\d+)/);
  const sd = m ? Number(m[1]) : 7;
  document.getElementById("seedIn").value = sd;
  newMap(sd, theme, labMode);
  refreshHud();
  document.body.classList.add("ready");
});
"""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TACTICAL GRID // XENO TERRAIN v2 · 异星 / 荒芜异星地表</title>
<style>
  :root { --bg:#050a12; --panel:#0a1420; --line:#1a3044; --cy:#5be0ea; --pk:#ff6fb5; --txt:#c9dbe6; --dim:#6e8ba0; }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; background: var(--bg); color: var(--txt);
    font-family: ui-monospace, "SFMono-Regular", Menlo, Consolas, "Noto Sans Mono CJK SC", monospace; }
  body { background: radial-gradient(1200px 600px at 50% -10%, #0e2030 0%, #050a12 60%); }
  header { display:flex; align-items:center; gap:10px; padding:12px 18px; border-bottom:1px solid var(--line);
    background: linear-gradient(180deg, rgba(12,26,40,.95), rgba(8,16,26,.85)); flex-wrap: wrap; }
  h1 { font-size:16px; margin:0; letter-spacing:.08em; color:#e8f7fb; font-weight:700; }
  h1 small { color: var(--cy); font-weight:600; margin-left:8px; letter-spacing:.04em; }
  .meta { color: var(--dim); font-size:12px; }
  .spacer { flex:1; }
  button { font: inherit; font-size:12px; color:#bfe9f2; background:#0e2233; border:1px solid #23506a; border-radius:4px;
    padding:6px 10px; cursor:pointer; letter-spacing:.03em; }
  button:hover { border-color: var(--cy); color:#fff; }
  button.on { background: #123a4a; border-color: var(--cy); color:#e6fbff; box-shadow: 0 0 0 1px rgba(91,224,234,.35) inset; }
  button.th { border-color:#3a4a2a; color:#e6e0b8; background:#1d2414; }
  button.th.on { background:#3a3416; border-color:#e0c060; color:#fff4cf; box-shadow: 0 0 0 1px rgba(224,192,96,.35) inset; }
  #seedIn { width:64px; font:inherit; font-size:12px; background:#0a1a28; color:#cfeef6; border:1px solid #23506a; border-radius:4px; padding:5px 6px; }
  #stage { padding: 8px 12px 0; overflow:auto; text-align:center; }
  canvas#map { display:inline-block; border:1px solid #163045; border-radius:6px; box-shadow: 0 12px 40px rgba(0,0,0,.55), 0 0 0 1px rgba(91,224,234,.08); }
  body.night canvas#map { border-color:#2a2f66; box-shadow: 0 12px 50px rgba(40,30,110,.55), 0 0 0 1px rgba(255,111,181,.18); }
  #hover { padding:8px 18px; font-size:13px; color:#bcd3e0; min-height:34px; border-top:1px solid var(--line); border-bottom:1px solid var(--line);
    background: rgba(8,16,26,.7); }
  #hover b { color: var(--cy); } #hover .pk { color: var(--pk); } #hover .cy { color:#8ef0d8; }
  #stripWrap { padding:10px 14px 18px; }
  #stripTitle { font-size:12px; color: var(--dim); margin-bottom:6px; letter-spacing:.06em; }
  #strip { max-height: 420px; overflow-y:auto; padding-right:6px; }
  .sec { margin-bottom: 8px; }
  .sech { font-size:11px; color:#7fe6f2; letter-spacing:.08em; padding:4px 2px; border-bottom:1px dashed #1c3a50; margin-bottom:4px; }
  .secrow { display:flex; flex-wrap:wrap; gap:4px; }
  .tile { flex:0 0 auto; width:64px; text-align:center; cursor:pointer; border:1px solid transparent; border-radius:4px; padding:2px 0; }
  .tile:hover { border-color:#2c5a74; background: rgba(20,40,60,.5); }
  .tile canvas { display:block; margin:0 auto; }
  .tile .nm { font-size:9px; color:#8fb2c6; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  footer { padding: 6px 18px 16px; color: var(--dim); font-size:11px; line-height:1.6; }
</style>
</head>
<body>
<header>
  <h1>TACTICAL GRID // XENO TERRAIN <small>v2 · 异星 / 荒芜异星</small></h1>
  <span class="meta">173 tiles · atlas 1024×6336 · iso 2:1 128×64 · LV0–LV5 · 水岸过渡</span>
  <span class="spacer"></span>
  <button id="bThAlien" class="th on" title="异星 · 生物荧光主题（xmoss/xcrys/xash/xbio/xsand/xice）">◈ 异星·生物荧光</button>
  <button id="bThBarren" class="th" title="荒芜异星主题（xrock/xdust/xrust/xbone/xslag/xice）">◇ 荒芜异星</button>
  <button id="bLab" title="岸线样张：24 个材质岛铺在水里，一眼看全 11 种岸线 × 4 边 + 冰岸碎冰">⌗ 岸线样张</button>
  <button id="bNight" title="切换白昼 / 夜间（快捷键 N）">☾ 夜 · 生物荧光</button>
  <button id="bAnim" class="on" title="液面 4 帧循环动画（快捷键 A）">◉ 液面动画</button>
  <button id="bGrid" title="显示等距网格与悬停格（快捷键 G）"># 网格</button>
  <button id="bZoom" title="放大 / 还原">⤢ 放大</button>
  <input id="seedIn" value="7" title="地图 seed">
  <button id="bSeed">换一张</button>
</header>
<div id="stage"><canvas id="map"></canvas></div>
<div id="hover">把光标移到地块上查看：材质 / 高度 / 物件 / 岸线</div>
<div id="stripWrap">
  <div id="stripTitle">TILE INDEX · 173 个地块（按分区；点击查看说明）：</div>
  <div id="strip"></div>
</div>
<footer>XENO TERRAIN v2 —— 异星平地（xmoss 紫苔原 / xash 灰烬壳 / xcrys 晶岩地 / xsand 赤砂 / xbio 菌毯）· 荒芜平地（xrock 风蚀岩漠 / xdust 尘漠 / xrust 锈壤 / xbone 骨原 / xslag 熔渣地）· 冰层 xice · 柱体 LV1–LV5 · 水体（xwater 异星水体 / xacid 酸液池，各 4 帧）· 物件 19 种 · 岸线过渡（11 材质 × 4 边陆地侧 + 水侧泡沫/碎冰 × 4 边）。</footer>
<script>
__SCRIPT__
document.addEventListener("keydown", (e) => {
  if (e.target && e.target.tagName === "INPUT") return;
  const k = e.key.toLowerCase();
  if (k === "n") document.getElementById("bNight").click();
  if (k === "a") document.getElementById("bAnim").click();
  if (k === "g") document.getElementById("bGrid").click();
  if (k === "t") (theme === "alien" ? document.getElementById("bThBarren") : document.getElementById("bThAlien")).click();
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