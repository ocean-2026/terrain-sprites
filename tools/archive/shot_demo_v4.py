#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图（v4）。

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
  demo_pond      (240, 136)  v4 地块积水状态：同一片低地里 潮湿(s1) → 浅积水(s2) → 积水(s3) → 湖水(WATER) 过渡，TARGET 读数 "· 积水"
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
]


def main():
    batch_mode = len(sys.argv) <= 1
    if batch_mode:
        jobs = [(n, c, r, hv) for (n, c, r, hv) in BATCH]
        os.makedirs(SHOTS, exist_ok=True)
    else:
        out = sys.argv[1]
        pan = sys.argv[2] if len(sys.argv) > 2 else None
        hover = sys.argv[3] if len(sys.argv) > 3 else None
        jobs = [('__single__', out, pan, hover)]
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
        for name, a, bb, hv in jobs:
            if batch_mode:
                out = os.path.join(SHOTS, name + '.png')
                c, r = a, bb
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
          return {mat:mc, lvl:lc, slope:sc, objects:T.objects.length, water:T.waterInstances.length,
                  cover:T.coverCounts(), status:(document.getElementById('ro-status')||{}).textContent}; }""")
        print(json.dumps(info, ensure_ascii=False))
        if msgs:
            print('\n'.join(msgs[:10]))
            sys.exit(2)
        b.close()


if __name__ == '__main__':
    main()