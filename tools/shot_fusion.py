#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图：TACTICAL GRID // FUSION v1。

用法: python3 tools/shot_fusion.py [名字 ...]   # 默认重拍全部
产物 (shots/):
  demo_fusion_base.png       首屏默认视角（预置基地 12 建筑 + 2 聚变电站 intact）
  demo_fusion_showcase.png   两台聚变电站同屏完整态特写（fusion_titan + fusion_ring，zoom 1.6）
  demo_fusion_damaged.png    受损态特写（STATE 切换后两台均 L3：焦黑/缺口/断塔/熄灭核心/火焰；TARGET 悬停 Titan）
  demo_fusion_levels.png     聚变电站·环 四级损坏 L0→L3 并排对照（API 放置 4 座演示）
  demo_fusion_place.png      选「聚变·泰坦 2×2」蓝图：半透明幽灵 + 菱形蓝图 + TARGET BLUEPRINT·OK
  demo_fusion_mobile.png     手机 390×844 默认视角
  fusion_source_compare.png  源 HTML 运行态截图对照（ring / titan 的 L0 与 L3，原 canvas 裁切拼合）
"""
import os, sys, time, json, io
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, 'tactical_grid_fusion.html')
SRC_RING = os.path.join(ROOT, 'source', 'fusion-reactor-ring.html')
SRC_TITAN = os.path.join(ROOT, 'source', 'fusion-reactor-titan.html')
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
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION", timeout=30000)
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


def pan_fusion(pg, zoom=1.6):
    """把镜头对到两台聚变电站（titan @ base+8,6 2×2；ring @ base+10,5 1×1）的中点。"""
    pg.evaluate("""(zoom) => { const B=window.__BUILDINGS, T=window.__TACTICAL;
      const a=B.buildings.find(x=>x.type==='fusion_titan'), b=B.buildings.find(x=>x.type==='fusion_ring');
      const gx=(a.col+a.size[0]/2+b.col+b.size[0]/2)/2 - 128, gz=(a.row+a.size[1]/2+b.row+b.size[1]/2)/2 - 96;
      B.setZoom(zoom); T.panTarget.set(gx, 0, gz + 0.55); T.updateCamera(); }""", zoom)
    settle(pg, 0.6)


def pt_on(pg, type):
    return pg.evaluate("""(type) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type===type); const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; const s=B.screenOf(b);
      return {x: s.x + sp.anchor[0]/sp.atlasRect[2]*s.w, y: s.y + (sp.anchor[1]-20)/sp.atlasRect[3]*s.h}; }""", type)


def shoot_source(p, path, wait_s):
    """打开源 HTML，等建造完成进入运行态，依次截 L0 与 L3 的 canvas。"""
    b = p.chromium.launch(executable_path=CHROME, args=ARGS)
    pg = b.new_page(viewport={'width': 1000, 'height': 860})
    pg.goto('file://' + path)
    pg.wait_for_selector('#cv', timeout=15000)
    time.sleep(wait_s)
    cv = pg.locator('#cv')
    img0 = Image.open(io.BytesIO(cv.screenshot())).convert('RGB')
    pg.click('#dmgBtns button[data-d="3"]')
    time.sleep(1.6)
    img3 = Image.open(io.BytesIO(cv.screenshot())).convert('RGB')
    b.close()
    return img0, img3


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        if not WANT or 'base' in WANT:
            save(pg, 'demo_fusion_base', errs)

        if not WANT or 'showcase' in WANT:
            pan_fusion(pg, 1.6)
            save(pg, 'demo_fusion_showcase', errs)

        if not WANT or 'damaged' in WANT:
            # 停在特写机位；STATE 切全部受损（两台聚变电站 → L3）
            pg.evaluate("() => { if (window.__BUILDINGS.globalState !== 'damaged') document.getElementById('btn-state').click(); }")
            settle(pg, 0.8)
            st = pg.evaluate("() => [window.__BUILDINGS.stats(), window.__FUSION.stats()]")
            assert st[1]['byState']['damaged'] == 2, st[1]
            r = pt_on(pg, 'fusion_titan')
            pg.mouse.move(r['x'], r['y']); settle(pg, 0.6)
            t = pg.evaluate("() => [document.getElementById('r-bld').textContent, document.getElementById('r-bldstate').textContent, document.getElementById('r-bldfp').textContent]")
            print('damaged hover', t)
            assert '聚变' in t[0] and 'DAMAGED' in t[1], t
            save(pg, 'demo_fusion_damaged', errs)
            # 复原
            pg.evaluate("() => { document.getElementById('btn-state').click(); }")
            settle(pg, 0.6)
            pg.mouse.move(60, 500); settle(pg, 0.2)

        if not WANT or 'place' in WANT:
            pg.evaluate("() => { const B=window.__BUILDINGS; B.setZoom(1.0); B.focusBase(); }")
            settle(pg, 0.6)
            pg.mouse.move(60, 500); settle(pg, 0.2)
            pg.click('#build-grid .build-item[data-type="fusion_titan"]'); settle(pg, 0.4)
            spot = pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
              const boxes=B.buildings.map(b=>B.screenOf(b));
              const out=[]; for(let r=94;r<128;r++) for(let c=104;c<156;c++){ if(!B.canPlaceAt('fusion_titan',c,r).ok) continue; const p=B.tileToScreen(c,r);
                if(p.x<rect.left+210||p.x>rect.right-250||p.y<rect.top+150||p.y>rect.bottom-220) continue;
                let clash=false; for(const q of boxes){ if(p.x>q.x-30 && p.x<q.x+q.w+30 && p.y>q.y-20 && p.y<q.y+q.h+20) clash=true; } if(!clash) out.push({c,r,x:p.x,y:p.y}); }
              out.sort((a,b)=>Math.abs(a.x-(rect.left+430))-Math.abs(b.x-(rect.left+430))); return out[0]||null; }""")
            if not spot:
                raise SystemExit('no free 2x2 spot for fusion place screenshot')
            pg.mouse.move(spot['x'], spot['y']); settle(pg, 0.6)
            g = pg.evaluate("() => ({ghost: window.__BUILDINGS.ghostState, bld: document.getElementById('r-bld').textContent, st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent, calls: window.__TACTICAL.renderer.info.render.calls})")
            print('place ghost', json.dumps(g, ensure_ascii=False), spot)
            assert g['ghost'] and g['ghost']['ok'] and 'OK' in g['st'] and '泰坦' in g['bld'] and g['calls'] < 10, g
            save(pg, 'demo_fusion_place', errs)
            pg.keyboard.press('Escape'); settle(pg, 0.3)
            pg.mouse.move(60, 500); settle(pg, 0.2)

        if not WANT or 'levels' in WANT:
            # 另找一块干净草地，横排 4 座 fusion_ring，分别设 L0/L1/L2/L3；镜头对过去拍对照
            res = pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const base=B.baseSite;
              const states=['intact','damaged_l1','damaged_l2','damaged']; const placed=[];
              // 在基地正南方的草地上找一行连续 4 个合法格
              for (let r=base.row+base.rows+1; r<base.row+base.rows+12 && placed.length<4; r++) {
                for (let c=base.col-6; c<base.col+base.cols-3 && placed.length<4; c++) {
                  let ok=true; const cells=[]; for(let k=0;k<4;k++){ const s=B.canPlaceAt('fusion_ring',c+k,r); if(!s.ok){ok=false;break;} cells.push(c+k); }
                  if(!ok) continue;
                  for(let k=0;k<4;k++){ const b=B.place('fusion_ring',cells[k],r,'intact','blue'); if(b){ window.__FUSION.setBuildingDamage(b.uid, states[k]); placed.push([b.uid,cells[k],r,states[k]]); } }
                }
              }
              if (placed.length===4) { const cx=(placed[0][1]+placed[3][1]+1)/2-128, cz=placed[0][2]+0.5-96; B.setZoom(1.62); T.panTarget.set(cx,0,cz+0.3); T.updateCamera(); }
              return {placed, n:B.buildings.length}; }""")
            print('levels', res)
            if res['placed'] and len(res['placed']) == 4:
                settle(pg, 0.8)
                save(pg, 'demo_fusion_levels', errs)
            else:
                print('WARN: no 4 consecutive free cells for levels shot; skipped')
            # 恢复预置基地
            pg.evaluate("() => { window.__BUILDINGS.restoreBase(); window.__BUILDINGS.setZoom(1.0); window.__BUILDINGS.focusBase(); }")
            settle(pg, 0.5)
        b.close()

        if not WANT or 'mobile' in WANT:
            b, pg, errs = open_page(p, mobile=True)
            save(pg, 'demo_fusion_mobile', errs)
            b.close()

        if not WANT or 'srccmp' in WANT:
            r0, r3 = shoot_source(p, SRC_RING, 11.6)
            t0, t3 = shoot_source(p, SRC_TITAN, 19.6)
            W = 1000
            gap = 10
            rows = [(r0, r3), (t0, t3)]
            cellw = (W - gap * 3) // 2
            imgs = []
            for a, c in rows:
                imgs.append((a.resize((cellw, int(a.size[1] * cellw / a.size[0])), Image.LANCZOS), c.resize((cellw, int(c.size[1] * cellw / c.size[0])), Image.LANCZOS)))
            H = gap + sum(max(a.size[1], c.size[1]) + gap for a, c in imgs)
            out = Image.new('RGB', (W, H), (8, 13, 20))
            y = gap
            for a, c in imgs:
                out.paste(a, (gap, y)); out.paste(c, (gap * 2 + cellw, y))
                y += max(a.size[1], c.size[1]) + gap
            outp = os.path.join(SHOTS, 'fusion_source_compare.png')
            out.save(outp)
            print('wrote', outp, os.path.getsize(outp), 'B')


if __name__ == '__main__':
    main()