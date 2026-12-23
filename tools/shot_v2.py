#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图：TACTICAL GRID // SMOOTH v2（tactical_grid_v2.html）。

用法: python3 tools/shot_v2.py [名字 ...]   # 默认重拍全部
产物 (shots/):
  demo_v2_base.png           首屏默认视角（预置 14 类 intact：12 建筑 + 2 聚变）
  demo_v2_overview.png       全基地总览（zoom 0.62）
  demo_v2_showcase.png       两台聚变电站同屏特写（zoom 1.7，intact）
  demo_v2_damaged.png        全部受损（STATE 切换）特写 + TARGET 悬停泰坦 L3
  demo_v2_levels.png         聚变·环 四级损坏 L0→L3 并排
  demo_v2_titan_levels.png   聚变·泰坦 四级损坏 L0→L3 并排
  demo_v2_place.png          选「聚变·泰坦 2×2」蓝图：幽灵 + BLUEPRINT · OK
  demo_v2_blocked.png        选「指挥中心 2×2」压在既有建筑上：BLOCKED 拦截读数
  demo_v2_demolish.png       拆除一座建筑后的统计（14 → 13）
  demo_v2_mobile.png         手机 390×844 默认视角
"""
import os, sys, time, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, 'tactical_grid_v2.html')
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
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH", timeout=30000)
    time.sleep(1.2)
    return b, pg, errs


def settle(pg, t=0.45):
    time.sleep(t)


def save(pg, name, errs):
    if errs:
        raise SystemExit(f'console/page errors before {name}: {errs[:3]}')
    out = os.path.join(SHOTS, name + '.png')
    pg.screenshot(path=out)
    print('wrote', out, os.path.getsize(out), 'B')


def pan_base(pg, zoom=1.0):
    pg.evaluate("""(zoom) => { const B=window.__BUILDINGS, T=window.__TACTICAL, s=B.baseSite;
      B.setZoom(zoom); T.panTarget.set(s.col + s.cols/2 - 128, 0, s.row + s.rows/2 - 96); T.updateCamera(); }""", zoom)
    settle(pg, 0.6)


def pan_fusion(pg, zoom=1.7):
    pg.evaluate("""(zoom) => { const B=window.__BUILDINGS, T=window.__TACTICAL;
      const a=B.buildings.find(x=>x.type==='fusion_titan'), b=B.buildings.find(x=>x.type==='fusion_ring');
      const gx=(a.col+a.size[0]/2+b.col+b.size[0]/2)/2 - 128, gz=(a.row+a.size[1]/2+b.row+b.size[1]/2)/2 - 96;
      B.setZoom(zoom); T.panTarget.set(gx, 0, gz + 0.55); T.updateCamera(); }""", zoom)
    settle(pg, 0.6)


def pt_on(pg, type):
    return pg.evaluate("""(type) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type===type); const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; const s=B.screenOf(b);
      return {x: s.x + sp.anchor[0]/sp.atlasRect[2]*s.w, y: s.y + (sp.anchor[1]-20)/sp.atlasRect[3]*s.h}; }""", type)


def row_levels(pg, typ, states=('intact', 'damaged_l1', 'damaged_l2', 'damaged')):
    """在基地以南找一行连续合法格，横排 4 座 typ 并设 L0..L3；拍完恢复。返回是否成功。"""
    res = pg.evaluate("""([typ, states]) => { const B=window.__BUILDINGS, T=window.__TACTICAL; const base=B.baseSite; const w=B.types[typ].size[0];
      const placed=[];
      for (let r=base.row+base.rows+1; r<base.row+base.rows+22 && placed.length<4; r++) {
        for (let c=base.col-8; c<base.col+base.cols-w+4 && placed.length<4; c++) {
          let ok=true; const cells=[]; for(let k=0;k<4;k++){ const s=B.canPlaceAt(typ,c+k*w,r); if(!s.ok){ok=false;break;} cells.push(c+k*w); }
          if(!ok) continue;
          let clean=true; for(let k=0;k<4;k++){ const g=B.getBuildingAtCell(cells[k], r); if(g && placed.indexOf(g)<0){ } }
          for(let k=0;k<4;k++){ const b=B.place(typ,cells[k],r,'intact','blue'); if(b){ window.__FUSION.setBuildingDamage(b.uid, states[k]); placed.push([b.uid,cells[k],r,states[k]]); } }
        }
      }
      if (placed.length===4) { const cx=(placed[0][1]+placed[3][1]+w)/2-128, cz=placed[0][2]+w/2-96; B.setZoom(1.62); T.panTarget.set(cx,0,cz+0.35); T.updateCamera(); }
      return {placed, n:B.buildings.length}; }""", [typ, list(states)])
    return res


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        st = pg.evaluate("() => [window.__BUILDINGS.stats(), window.__SMOOTH.level, window.__BUILDINGS.typeList.length, window.__BUILDINGS.atlas.w, window.__BUILDINGS.atlas.h]")
        print('initial', st)
        assert st[0]['total'] == 14 and len(st[0]['byType']) == 14 and st[2] == 14, st
        assert st[1] == 'light', st

        if not WANT or 'base' in WANT:
            save(pg, 'demo_v2_base', errs)

        if not WANT or 'overview' in WANT:
            pan_base(pg, 0.62)
            save(pg, 'demo_v2_overview', errs)

        if not WANT or 'showcase' in WANT:
            pan_fusion(pg, 1.7)
            save(pg, 'demo_v2_showcase', errs)

        if not WANT or 'damaged' in WANT:
            pg.evaluate("() => { if (window.__BUILDINGS.globalState !== 'damaged') document.getElementById('btn-state').click(); }")
            settle(pg, 0.8)
            st2 = pg.evaluate("() => [window.__BUILDINGS.stats(), window.__FUSION.stats()]")
            assert st2[1]['byState']['damaged'] == 2, st2
            r = pt_on(pg, 'fusion_titan')
            pg.mouse.move(r['x'], r['y']); settle(pg, 0.6)
            t = pg.evaluate("() => [document.getElementById('r-bld').textContent, document.getElementById('r-bldstate').textContent, document.getElementById('r-bldfp').textContent]")
            print('damaged hover', t)
            assert '泰坦' in t[0] and 'DAMAGED' in t[1], t
            save(pg, 'demo_v2_damaged', errs)
            pg.evaluate("() => { document.getElementById('btn-state').click(); }")
            settle(pg, 0.6)
            pg.mouse.move(60, 500); settle(pg, 0.2)

        if not WANT or 'levels' in WANT:
            res = row_levels(pg, 'fusion_ring')
            print('ring levels', res)
            if len(res['placed']) == 4:
                settle(pg, 0.8)
                save(pg, 'demo_v2_levels', errs)
            else:
                print('WARN: ring levels skipped')
            pg.evaluate("() => { window.__BUILDINGS.restoreBase(); window.__BUILDINGS.setZoom(1.0); window.__BUILDINGS.focusBase(); }")
            settle(pg, 0.6)

        if not WANT or 'titan_levels' in WANT:
            res = row_levels(pg, 'fusion_titan')
            print('titan levels', res)
            if len(res['placed']) == 4:
                settle(pg, 0.8)
                save(pg, 'demo_v2_titan_levels', errs)
            else:
                print('WARN: titan levels skipped')
            pg.evaluate("() => { window.__BUILDINGS.restoreBase(); window.__BUILDINGS.setZoom(1.0); window.__BUILDINGS.focusBase(); }")
            settle(pg, 0.6)

        if not WANT or 'place' in WANT:
            pg.evaluate("() => { const B=window.__BUILDINGS; B.setZoom(1.0); B.focusBase(); }")
            settle(pg, 0.6)
            pg.mouse.move(60, 500); settle(pg, 0.2)
            pg.click('#build-grid .build-item[data-type="fusion_titan"]'); settle(pg, 0.4)
            spot = pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
              const boxes=B.buildings.map(b=>B.screenOf(b));
              const out=[]; for(let r=90;r<132;r++) for(let c=100;c<160;c++){ if(!B.canPlaceAt('fusion_titan',c,r).ok) continue; const p=B.tileToScreen(c,r);
                if(p.x<rect.left+210||p.x>rect.right-250||p.y<rect.top+150||p.y>rect.bottom-220) continue;
                let clash=false; for(const q of boxes){ if(p.x>q.x-30 && p.x<q.x+q.w+30 && p.y>q.y-20 && p.y<q.y+q.h+20) clash=true; } if(!clash) out.push({c,r,x:p.x,y:p.y}); }
              out.sort((a,b)=>Math.abs(a.x-(rect.left+430))-Math.abs(b.x-(rect.left+430))); return out[0]||null; }""")
            if not spot:
                raise SystemExit('no free 2x2 spot for fusion place screenshot')
            pg.mouse.move(spot['x'], spot['y']); settle(pg, 0.6)
            g = pg.evaluate("() => ({ghost: window.__BUILDINGS.ghostState, bld: document.getElementById('r-bld').textContent, st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent, calls: window.__TACTICAL.renderer.info.render.calls})")
            print('place ghost', json.dumps(g, ensure_ascii=False), spot)
            assert g['ghost'] and g['ghost']['ok'] and 'OK' in g['st'] and '泰坦' in g['bld'] and g['calls'] < 10, g
            save(pg, 'demo_v2_place', errs)
            pg.keyboard.press('Escape'); settle(pg, 0.3)
            pg.mouse.move(60, 500); settle(pg, 0.2)

        if not WANT or 'blocked' in WANT:
            pg.evaluate("() => { const B=window.__BUILDINGS; B.setZoom(1.0); B.focusBase(); }")
            settle(pg, 0.6)
            pg.click('#build-grid .build-item[data-type="hq"]'); settle(pg, 0.4)
            # 悬停到既有「指挥中心」(hq, 2×2) 占用的格子上 → 蓝图非法拦截（OCCUPIED）
            target = pg.evaluate("""() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='hq'); const p=B.tileToScreen(b.col, b.row); return {x:p.x, y:p.y, col:b.col, row:b.row}; }""")
            pg.mouse.move(target['x'], target['y']); settle(pg, 0.6)
            g = pg.evaluate("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent, bld: document.getElementById('r-bld').textContent})")
            print('blocked', json.dumps(g, ensure_ascii=False), target)
            assert g['ghost'] and (not g['ghost']['ok']) and 'BLOCKED' in g['st'], g
            save(pg, 'demo_v2_blocked', errs)
            pg.keyboard.press('Escape'); settle(pg, 0.3)
            pg.mouse.move(60, 500); settle(pg, 0.2)

        if not WANT or 'demolish' in WANT:
            res = pg.evaluate("""() => { const B=window.__BUILDINGS; const before=B.stats().total;
              const t=B.buildings.find(x=>x.type==='turret'); if(!t) return {before, after:before, ok:false};
              const removed=B.demolishAt(t.col, t.row); B.setZoom(1.0); B.focusBase();
              return {before, after:B.stats().total, ok:!!removed, removedType: removed && removed.type}; }""")
            print('demolish', res)
            assert res['ok'] and res['after'] == res['before'] - 1, res
            settle(pg, 0.7)
            save(pg, 'demo_v2_demolish', errs)
            pg.evaluate("() => { window.__BUILDINGS.restoreBase(); window.__BUILDINGS.focusBase(); }")
            settle(pg, 0.6)

        if errs:
            raise SystemExit(f'console/page errors: {errs[:5]}')
        print('console errors: 0')
        b.close()

        if not WANT or 'mobile' in WANT:
            b, pg, errs = open_page(p, mobile=True)
            save(pg, 'demo_v2_mobile', errs)
            if errs:
                raise SystemExit(f'mobile console/page errors: {errs[:5]}')
            print('mobile console errors: 0')
            b.close()


if __name__ == '__main__':
    main()