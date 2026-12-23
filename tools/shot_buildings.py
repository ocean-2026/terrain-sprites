#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图：TACTICAL GRID // BUILDINGS v1。

用法: python3 tools/shot_buildings.py [名字 ...]   # 默认重拍全部
产物 (shots/):
  demo_buildings_base.png      首屏默认视角：预置基地 12 建筑（intact）
  demo_building_showcase.png   基地全景俯瞰（zoom 0.88，12 建筑同屏）
  demo_building_hover.png      鼠标悬停 HQ：TARGET 显示建筑名 / INTACT / 占地
  demo_building_place.png      选「战车工厂 2×2」蓝图：半透明幽灵 + 菱形蓝图 + TARGET BLUEPRINT·OK
  demo_building_damaged.png    STATE 切换全部受损态 + 冒烟/焦痕；TARGET 悬停受损 HQ
  demo_building_red.png        红方 accent 变体（API place(...,'red')）在基地南侧草地的展示
  demo_building_mobile.png     手机 390×844 默认视角
"""
import os, sys, time, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, 'tactical_grid_buildings.html')
SHOTS = os.path.join(ROOT, 'shots')
CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)
ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
WANT = set(sys.argv[1:])


def open_page(p, mobile=False):
    b = p.chromium.launch(executable_path=CHROME, args=ARGS)
    if mobile:
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
    else:
        pg = b.new_page(viewport={'width': 1440, 'height': 820})
    errs = []
    pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)[:200]))
    pg.goto('file://' + HTML)
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready()", timeout=30000)
    time.sleep(1.1)
    return b, pg, errs


def settle(pg, t=0.35):
    time.sleep(t)


def save(pg, name, errs):
    if errs:
        raise SystemExit(f'console/page errors before {name}: {errs[:3]}')
    out = os.path.join(SHOTS, name + '.png')
    pg.screenshot(path=out)
    print('wrote', out, os.path.getsize(out), 'B')


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        if not WANT or 'base' in WANT or 'base'.join(['demo_buildings_']) in WANT:
            save(pg, 'demo_buildings_base', errs)

        if not WANT or 'showcase' in WANT:
            pg.evaluate("() => { const B=window.__BUILDINGS; B.setZoom(0.88); B.focusBase(); }")
            settle(pg, 0.6)
            save(pg, 'demo_building_showcase', errs)
            pg.evaluate("() => { const B=window.__BUILDINGS; B.setZoom(1.0); B.focusBase(); }")
            settle(pg, 0.5)

        if not WANT or 'hover' in WANT:
            r = pg.evaluate("() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='hq'); const s=B.screenOf(b); const sp=B.sprites['hq_intact']; return {x: s.x + sp.anchor[0]/sp.atlasRect[2]*s.w, y: s.y + (sp.anchor[1]-26)/sp.atlasRect[3]*s.h}; }")
            pg.mouse.move(r['x'], r['y']); settle(pg, 0.5)
            assert '指挥中心' in pg.evaluate("() => document.getElementById('r-bld').textContent"), 'HQ hover failed'
            save(pg, 'demo_building_hover', errs)

        if not WANT or 'place' in WANT:
            pg.mouse.move(60, 500); settle(pg, 0.2)  # 左栏空白处（勿贴近屏幕边缘，避免触发地形引擎的边缘滚动）
            pg.click('#build-grid .build-item[data-type="factory"]'); settle(pg, 0.3)
            # 在基地左下方草地找一块 2×2 合法且不与现有建筑屏幕包围盒重叠的空地
            spot = pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
              const boxes=B.buildings.map(b=>B.screenOf(b));
              const out=[]; for(let r=92;r<126;r++) for(let c=100;c<152;c++){ if(!B.canPlaceAt('factory',c,r).ok) continue; const p=B.tileToScreen(c,r); if(p.x<rect.left+230||p.x>rect.left+470||p.y<rect.top+330||p.y>rect.top+560) continue;
                let clash=false; for(const q of boxes){ if(p.x>q.x-20 && p.x<q.x+q.w+20 && p.y>q.y-40 && p.y<q.y+q.h+10) clash=true; } if(!clash) out.push({c,r,x:p.x,y:p.y}); }
              out.sort((a,b)=>Math.abs(a.x-(rect.left+350))-Math.abs(b.x-(rect.left+350))); return out[0]||null; }""")
            if not spot:
                raise SystemExit('no free 2x2 spot for place screenshot')
            pg.mouse.move(spot['x'], spot['y']); settle(pg, 0.5)
            g = pg.evaluate("() => ({ghost: window.__BUILDINGS.ghostState, tgt: document.getElementById('r-bld').textContent, st: document.getElementById('r-bldstate').textContent, calls: window.__TACTICAL.renderer.info.render.calls})")
            print('place ghost', json.dumps(g, ensure_ascii=False), spot)
            assert g['ghost'] and g['ghost']['ok'] and 'OK' in g['st'] and g['calls'] < 10, g
            save(pg, 'demo_building_place', errs)
            pg.keyboard.press('Escape'); settle(pg, 0.3)

        if not WANT or 'damaged' in WANT:
            pg.click('#btn-state'); settle(pg, 0.6)
            st = pg.evaluate("() => window.__BUILDINGS.stats()")
            assert st['damaged'] == st['total'] == 12, st
            r = pg.evaluate("() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='hq'); const s=B.screenOf(b); const sp=B.sprites['hq_damaged']; return {x: s.x + sp.anchor[0]/sp.atlasRect[2]*s.w, y: s.y + (sp.anchor[1]-26)/sp.atlasRect[3]*s.h}; }")
            pg.mouse.move(r['x'], r['y']); settle(pg, 0.5)
            t = pg.evaluate("() => [document.getElementById('r-bld').textContent, document.getElementById('r-bldstate').textContent, document.getElementById('r-bldfp').textContent]")
            print('damaged hover', t)
            assert '指挥中心' in t[0] and 'DAMAGED' in t[1], t
            save(pg, 'demo_building_damaged', errs)
            pg.click('#btn-state'); settle(pg, 0.5)

        if not WANT or 'red' in WANT:
            # 在基地南侧空地摆一排红方 intact 变体（1×1 4 种 + 2×2 2 种），API 放置后 focus 回基地
            res = pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const placed=[];
              const want=[['turret',0],['missile_turret',0],['radar',0],['depot',0],['hq',2],['factory',2]];
              for(const [ty,off] of want){ let done=false; for(let r=110;r<124&&!done;r++) for(let c=112;c<140&&!done;c++){ if(r%2===off && B.canPlaceAt(ty,c,r).ok){ const p=B.tileToScreen(c,r); const rect=T.renderer.domElement.getBoundingClientRect(); if(p.x<rect.left+90||p.x>rect.right-140||p.y<rect.top+210||p.y>rect.bottom-120) continue; const b=B.place(ty,c,r,'intact','red'); if(b){placed.push([ty,c,r]); done=true;} } } }
              return placed; }""")
            print('red placed', res)
            settle(pg, 0.5)
            save(pg, 'demo_building_red', errs)
        b.close()

        if not WANT or 'mobile' in WANT:
            b, pg, errs = open_page(p, mobile=True)
            save(pg, 'demo_building_mobile', errs)
            b.close()


if __name__ == '__main__':
    main()
