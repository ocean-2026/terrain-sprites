#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图（v6）。

用法:
  python3 tools/shot_demo.py                  # 批量重拍 shots/ 全部演示截图（推荐）
  python3 tools/shot_demo.py <out.png> [pan "x,z"] [hover "col,row"]   # 单张（兼容旧用法，pan 为世界坐标）

批量视角（坐标为 tile (col,row)，脚本换算成 panTarget = (col+0.5-128, row+0.5-96)）:
  demo_center    (128, 96)   默认视角：湖岸/沙滩/泥地/草地 fringe 衔接 + 切沟道路
  demo_junction  (140, 26)   A* 道路十字路口 + 阶梯台地与草坡
  demo_highland  (220, 112)  LV5 雪峰 + 雪/岩/草坡群
  demo_coast     (135, 113)  大湖岸线：水→沙→草自然衔接
  demo_forest    (172, 76)   低地混交林 + 蜿蜒切沟道路
  demo_hover     (220, 114)  悬停雪坡 slope_SNOW_N_b4：倾斜高亮框 + TARGET "LV 4→5 · 坡↑N"
  demo_slope     (220, 114)  悬停岩坡 slope_ROCK_N_b3：展示坡面/坡向读数
  demo_snowcover (202, 20)   v4 雪线覆雪：LV4 岩石雪线覆雪 + LV3 雪线下缘覆雪（snowcover_<MAT>_h<L>），悬停 (197,21) 为 cover==1 的 ROCK L3，TARGET 读数 "· 覆雪"
  demo_pond      (240, 136)  v4 地块积水状态：同一片低地里 潮湿(s1) → 浅积水(s2) → 积水(s3) → 湖水(WATER) 过渡，TARGET 读数 "· 积水 · 连通/孤立"
  demo_styles    (自动选点)  v5 多风格平地：同一屏内尽量多的 平地 (材质 × style 0/1/2) 片区（Voronoi 风格分区 + 边缘参差过渡）
  demo_pondmerge (自动选点)  v5 积水随机合并：相邻 pond≥2 的格按共享边缘哈希 68% 连通 → 连片水洼(mask≠0) 与 孤立水坑(m0) 同屏
  demo_snowrock_variants (自动选点)  v6 覆雪岩石高原：同屏多风格(0/1) × 多图案变体(薄雪斑/疏斑露岩/整片厚雪·零星露岩/大块露岩)，悬停 variant>0 覆雪岩石格
  demo_variants          (自动选点)  v6 多族图案变体并现（平地/柱体/覆雪/潮湿/水），悬停 variant>0 的平地格
"""
import os, sys, time, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, 'tactical_grid_sprites.html')
SHOTS = os.path.join(ROOT, 'shots')
BATCH = [
    # name, tile col, tile row, hover (col,row) or None
    ('demo_center',   128, 96,  None),
    ('demo_junction', 140, 26,  None),
    ('demo_highland', 220, 112, None),
    ('demo_coast',    135, 113, None),
    ('demo_forest',   172, 76,  None),
    ('demo_hover',    220, 114, (220, 114)),
    ('demo_slope',    220, 114, (216, 115)),
    ('demo_snowcover', 202, 20, (197, 21)),
    ('demo_pond',      240, 136, (240, 136)),
    # v5 新增：坐标与悬停点在运行时扫描 MAP + styleAt/pondMaskAt 自动选取（值为 None）
    ('demo_styles',    None, None, None),
    ('demo_pondmerge', None, None, None),
    # v6 新增：自动选点
    ('demo_snowrock_variants', None, None, None),
    ('demo_variants',          None, None, None),
]

# v5：运行时扫描 MAP，为 demo_styles / demo_pondmerge 自动选相机中心与悬停点
FINDER_JS = r"""() => {
  const T = window.__TACTICAL, M = T.MAP, COLS = M.cols, ROWS = M.rows, MAT = T.MAT;
  const RX = 8, RY = 5, TOT = (2 * RX + 1) * (2 * RY + 1);
  const isPlain = (i) => !M.slope[i] && M.lvl[i] === 0 && !M.pond[i] && !M.cover[i];
  const FLAT = [MAT.GRASS, MAT.DIRT, MAT.ROCK, MAT.SAND, MAT.SNOW];
  let bestS = {score: -1, c: 128, r: 96, hover: null, mats: 0, plain: 0};
  let bestM = {score: -1, c: 240, r: 136, hover: null, conn: 0, iso: 0, s2: 0, s3: 0};
  // ---- demo_styles：窗口以"纯平地"为主（≥55%），主材质 3 个风格齐全且风格边界尽量穿过画面中心 ----
  for (let r = 22; r < ROWS - 22; r += 2) {
    for (let c = 22; c < COLS - 22; c += 2) {
      const perMat = {}; const cnt = {}; let plain = 0;
      for (let dr = -RY; dr <= RY; dr++) for (let dc = -RX; dc <= RX; dc++) {
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
        if (!isPlain(i)) continue;
        const m = M.mat[i];
        if (m < 1 || m > 7 || MAT.WATER === m || MAT.ROAD === m) continue;
        plain++; cnt[m] = (cnt[m] || 0) + 1;
        (perMat[m] = perMat[m] || new Set()).add(T.styleAt(cc, rr));
      }
      if (plain < TOT * 0.55) continue;
      let ns = 0, m3 = 0, m2 = 0, topMat = 0, topN = 0;
      for (const k in perMat) { const n = perMat[k].size; ns += n; if (n >= 3) m3++; if (n >= 2) m2++; }
      for (const k in cnt) if (cnt[k] > topN) { topN = cnt[k]; topMat = +k; }
      const ci = r * COLS + c;
      const cplain = isPlain(ci) ? 1 : 0;
      let near = 0; const nearS = new Set();
      for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
        if (isPlain(i)) { near++; nearS.add(M.mat[i] + ':' + T.styleAt(cc, rr)); }
      }
      const sc = plain / TOT * 100 + ns * 10 + m3 * 20 + m2 * 4 + cplain * 12
               + (near === 9 && nearS.size >= 2 ? 18 : 0) + (topN / TOT) * 30;
      if (sc > bestS.score) {
        let hv = null;
        outer: for (let rad = 0; rad <= 6; rad++) for (let dr = -rad; dr <= rad; dr++) for (let dc = -rad; dc <= rad; dc++) {
          if (Math.max(Math.abs(dr), Math.abs(dc)) !== rad) continue;
          const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
          if (isPlain(i) && M.mat[i] === topMat) { hv = [cc, rr]; break outer; }
        }
        bestS = {score: sc, c: c, r: r, hover: hv, mats: Object.keys(perMat).length, plain: plain, topMat: topMat,
                 styles: Object.fromEntries(Object.entries(perMat).map(([k, v]) => [k, v.size]))};
      }
    }
  }
  // ---- demo_pondmerge：积水窗口（周围尽量纯积水/平地），连通成片 + 可见孤立水坑（m0）对照，s2/s3 都有 ----
  const RX2 = 7, RY2 = 4, TOT2 = (2 * RX2 + 1) * (2 * RY2 + 1);
  for (let r = 26; r < ROWS - 22; r += 2) {
    for (let c = 26; c < COLS - 22; c += 2) {
      let conn = 0, iso = 0, s2 = 0, s3 = 0, s1 = 0, other = 0, hv = null, hvBits = 0, hvOk = 0;
      for (let dr = -RY2; dr <= RY2; dr++) for (let dc = -RX2; dc <= RX2; dc++) {
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc, p = M.pond[i];
        if (p === 1) { s1++; continue; }
        if (p >= 2) {
          const mk = T.pondMaskAt(cc, rr);
          if (mk) {
            conn++; if (p === 2) s2++; else s3++;
            const nb = ((mk & 1) ? 1 : 0) + ((mk & 2) ? 1 : 0) + ((mk & 4) ? 1 : 0) + ((mk & 8) ? 1 : 0);
            // 悬停点：靠中心、连接方向多（≥2）的格 → TARGET 读数展示 "连通 N,E,..."
            if (Math.abs(dc) <= 3 && Math.abs(dr) <= 2 && nb >= 2 && (nb > hvBits || (nb === hvBits && hvOk === 0))) {
              hv = [cc, rr]; hvBits = nb; hvOk = 1;
            }
          } else iso++;
        } else if (M.slope[i] || M.lvl[i] > 0 || M.mat[i] === MAT.WATER) other++;
      }
      if (conn + iso < 12 || other > TOT2 * 0.12) continue;
      if (!hv) {   // 退化：窗口内没有多向连通的格 → 取任一靠中心的连通格
        for (let dr = -2; dr <= 2 && !hv; dr++) for (let dc = -3; dc <= 3 && !hv; dc++) {
          const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
          if (M.pond[i] >= 2 && T.pondMaskAt(cc, rr)) { hv = [cc, rr]; hvBits = 1; }
        }
      }
      const msc = conn + iso * 1.6 + Math.min(iso, 8) * 3 + (s2 > 4 ? 12 : 0) + (s3 > 4 ? 12 : 0)
                + (s2 > 0 && s3 > 0 ? 8 : 0) - other * 3 + (hv ? 5 : 0);
      if (msc > bestM.score) bestM = {score: msc, c: c, r: r, hover: hv, conn: conn, iso: iso, s2: s2, s3: s3, hvBits: hvBits};
    }
  }
  // ---- v6 demo_snowrock_variants：覆雪岩石高原窗口 —— snowcover_ROCK 柱体为主，尽量 4 个变体 + 2 个风格同屏 ----
  const RX3 = 7, RY3 = 5, TOT3 = (2 * RX3 + 1) * (2 * RY3 + 1);
  let bestR = {score: -1, c: 220, r: 112, hover: null, snowrock: 0, variants: 0, styles: 0};
  for (let r = 24; r < ROWS - 22; r += 2) {
    for (let c = 24; c < COLS - 22; c += 2) {
      let sr = 0, okVar = {}, stSet = {}, other = 0;
      for (let dr = -RY3; dr <= RY3; dr++) for (let dc = -RX3; dc <= RX3; dc++) {
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
        if (M.cover[i] === 1 && M.mat[i] === MAT.ROCK && M.lvl[i] >= 1 && !M.slope[i]) {
          sr++; const n = T.variantCountAt(cc, rr), k = T.variantAt(cc, rr, n);
          okVar[k] = (okVar[k] || 0) + 1; stSet[T.styleAt(cc, rr)] = 1;
        } else other++;
      }
      if (sr < TOT3 * 0.45) continue;
      let dk = 0, mn = 1e9; for (let k = 0; k < 4; k++) { const v = okVar[k] || 0; if (v > 0) dk++; if (v < mn) mn = v; }
      const ns = Object.keys(stSet).length;
      let hv = null;
      for (let rad = 0; rad <= 5 && !hv; rad++) for (let dr = -rad; dr <= rad && !hv; dr++) for (let dc = -rad; dc <= rad; dc++) {
        if (Math.max(Math.abs(dr), Math.abs(dc)) !== rad) continue;
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
        if (M.cover[i] === 1 && M.mat[i] === MAT.ROCK && M.lvl[i] >= 1 && !M.slope[i]) {
          const k = T.variantAt(cc, rr, T.variantCountAt(cc, rr));
          if (k > 0) { hv = [cc, rr]; break; }
        }
      }
      const sc = sr / TOT3 * 100 + dk * 26 + Math.min(mn, 6) * 6 + ns * 12 + (hv ? 6 : 0);
      if (sc > bestR.score) bestR = {score: sc, c: c, r: r, hover: hv, snowrock: sr, variants: dk, styles: ns};
    }
  }
  // ---- v6 demo_variants：多族变体并现（平地/柱体/覆雪/潮湿/水 的 variant>0 尽量多，v0..v3 齐全） ----
  const RX4 = 8, RY4 = 5, TOT4 = (2 * RX4 + 1) * (2 * RY4 + 1);
  const famName = (cc, rr) => { const i = rr * COLS + cc;
    if (M.pond[i] === 1) return 'pond'; if (M.cover[i] === 1) return 'snow';
    if (M.mat[i] === MAT.WATER) return 'water'; if (M.lvl[i] >= 1) return 'col'; if (!M.slope[i]) return 'flat'; return ''; };
  let bestV = {score: -1, c: 128, r: 96, hover: null, multi: 0, variants: 0, fams: 0};
  for (let r = 22; r < ROWS - 22; r += 2) {
    for (let c = 22; c < COLS - 22; c += 2) {
      let multi = 0, nz = 0, okVar = {}, fams = {}, famNz = {};
      for (let dr = -RY4; dr <= RY4; dr++) for (let dc = -RX4; dc <= RX4; dc++) {
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc;
        const n = T.variantCountAt(cc, rr); if (n <= 1) continue;
        multi++; const k = T.variantAt(cc, rr, n); okVar[k] = (okVar[k] || 0) + 1;
        const fn = famName(cc, rr); if (fn) fams[fn] = 1;
        if (k > 0) { nz++; if (fn) famNz[fn] = (famNz[fn] || 0) + 1; }
      }
      if (multi < TOT4 * 0.66) continue;
      let dk = 0; for (let k = 0; k < 4; k++) if (okVar[k]) dk++;
      let nf = 0; for (const k in famNz) if (famNz[k] >= 3) nf++;
      let hv = null;
      for (let rad = 0; rad <= 4 && !hv; rad++) for (let dr = -rad; dr <= rad && !hv; dr++) for (let dc = -rad; dc <= rad; dc++) {
        if (Math.max(Math.abs(dr), Math.abs(dc)) !== rad) continue;
        const cc = c + dc, rr = r + dr, i = rr * COLS + cc, n = T.variantCountAt(cc, rr);
        if (n > 1 && T.variantAt(cc, rr, n) > 0 && famName(cc, rr) === 'flat') { hv = [cc, rr]; break; }
      }
      const sc = multi / TOT4 * 100 + dk * 14 + nf * 16 + nz * 0.35 + (hv ? 8 : 0);
      if (sc > bestV.score) bestV = {score: sc, c: c, r: r, hover: hv, multi: multi, variants: dk, fams: nf};
    }
  }
  return {styles: bestS, pondmerge: bestM, snowrock: bestR, variants: bestV};
}"""


def main():
    batch_mode = len(sys.argv) <= 1
    if batch_mode:
        jobs = [(n, c, r, hv) for (n, c, r, hv) in BATCH]
        os.makedirs(SHOTS, exist_ok=True)
    else:
        out = sys.argv[1]
        pan = sys.argv[2] if len(sys.argv) > 2 else None
        hover = sys.argv[3] if len(sys.argv) > 3 else None
        jobs = [('__single__', pan, hover, None)]   # (name, pan x,z, hover c,r, _)；out 用 sys.argv[1] 作截图输出路径
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/local/bin/chromium',
                              args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = b.new_page(viewport={'width': 1440, 'height': 820}, device_scale_factor=1)
        msgs = []
        pg.on('console', lambda m: msgs.append('console.' + m.type + ': ' + m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: msgs.append('PAGEERROR: ' + str(e)[:500]))
        pg.goto('file://' + HTML)
        pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP", timeout=30000)
        pg.mouse.move(720, 410)
        time.sleep(2.2)
        dyn = pg.evaluate(FINDER_JS)
        if batch_mode:
            print('auto:', json.dumps(dyn, ensure_ascii=False))
        for name, a, bb, hv in jobs:
            if batch_mode:
                out = os.path.join(SHOTS, name + '.png')
                c, r = a, bb
                if name == 'demo_styles':
                    d = dyn['styles']; c, r, hv = d['c'], d['r'], d['hover']
                elif name == 'demo_pondmerge':
                    d = dyn['pondmerge']; c, r, hv = d['c'], d['r'], d['hover']
                elif name == 'demo_snowrock_variants':
                    d = dyn['snowrock']; c, r, hv = d['c'], d['r'], d['hover']
                elif name == 'demo_variants':
                    d = dyn['variants']; c, r, hv = d['c'], d['r'], d['hover']
                pg.evaluate("([c,r,hv]) => { const T=window.__TACTICAL; T.panTarget.set(c+0.5-128, 0, r+0.5-96); T.updateCamera();"
                            " if(hv){ T.placeHover({c:hv[0],r:hv[1]}); T.updateTargetReadout({c:hv[0],r:hv[1]}); }"
                            " else { T.placeHover(null); T.updateTargetReadout(null); } }", [c, r, list(hv) if hv else None])
                time.sleep(0.7)
            else:
                if a:
                    x, z = [float(v) for v in a.split(',')]
                    pg.evaluate("([x,z]) => { window.__TACTICAL.panTarget.set(x,0,z); window.__TACTICAL.updateCamera(); }", [x, z])
                    time.sleep(0.4)
                if bb:
                    c, r = [int(v) for v in bb.split(',')]
                    pg.evaluate("([c,r]) => { const T=window.__TACTICAL; T.panTarget.set(c+0.5-128, 0, r+0.5-96); T.updateCamera(); T.placeHover({c,r}); T.updateTargetReadout({c,r}); }", [c, r])
                    time.sleep(0.4)
                time.sleep(0.6)
            pg.screenshot(path=out)
            print('wrote', out)
        info = pg.evaluate("""() => { const T = window.__TACTICAL, M = T.MAP; const mc = {}, lc = {};
          for (let i=0;i<M.mat.length;i++){ mc[M.mat[i]]=(mc[M.mat[i]]||0)+1; lc[M.lvl[i]]=(lc[M.lvl[i]]||0)+1; }
          let sc=0; for (let i=0;i<M.slope.length;i++) if(M.slope[i]) sc++;
          const ss = T.styleStats(); const vs = T.variantStats();
          return {mat:mc, lvl:lc, slope:sc, objects:T.objects.length, water:T.waterInstances.length,
                  cover:T.coverCounts(), flatStyles:ss.flat, conn:{s2:ss.conn[2], s2tot:ss.pondTot[2], s3:ss.conn[3], s3tot:ss.pondTot[3]},
                  stylesRow:(document.getElementById('ro-styles')||{}).textContent, variantsRow:(document.getElementById('ro-variants')||{}).textContent, variantStats:vs, status:(document.getElementById('ro-status')||{}).textContent}; }""")
        print(json.dumps(info, ensure_ascii=False))
        if msgs:
            print('\n'.join(msgs[:10]))
            sys.exit(2)
        b.close()


if __name__ == '__main__':
    main()