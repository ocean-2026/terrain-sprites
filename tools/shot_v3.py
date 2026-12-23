#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 无头截图 + 运行时自检：TACTICAL GRID // SMOOTH v3.1（tactical_grid_v3.html）。

用法: python3 tools/shot_v3.py [名字 ...]   # 默认重拍全部
产物 (shots/):
  v3_base.png            首屏默认视角（预置基地 17 类全阵容 / 待机动画）
  v3_overview.png        全基地总览（zoom 0.62）
  v3_teams.png           阵营对照总览：左列 4 座红方 + 其余蓝方（占位带换色）
  v3_red_anim.png        红方动画：激光塔 / 轨道炮 / 无人机巢 切红方 + 工作循环（动画层着色器实时换色，附像素校验）
  v3_printer.png         3D 打印工厂 2×2 特写
  v3_anim_laser.png      激光塔 ACTION（蓄能 → 发射）
  v3_anim_railgun.png    轨道炮 ACTION（蓄力 → 开火）
  v3_anim_skyhook.png    天钩 ACTION（空投舱弹射升空）
  v3_anim_silo.png       核弹井 ACTION（开井 → 导弹升起）
  v3_anim_drone.png      无人机巢 ACTION（依次放出）
  v3_anim_active.png     全部建筑切 ACTIVE 工作循环（总览）
  v3_damaged.png         全部受损（STATE 切换；聚变 L2 动画 + 其他 dmg 循环）
  v3_levels.png          聚变·泰坦 四级损坏 L0→L3 并排（蓝方）
  v3_mobile.png          手机 390×844 默认视角
"""
import os, sys, time, json
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, 'tactical_grid_v3.html')
SHOTS = os.path.join(ROOT, 'shots')
CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)
ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
WANT = set(sys.argv[1:])
READY = ("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() "
         "&& window.__FUSION && window.__SMOOTH && window.__V3 && window.__ANIM && window.__ANIM.ready()")

BLUE_BASE = np.array([47, 143, 216]); RED_BASE = np.array([216, 74, 58])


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
    pg.wait_for_function(READY, timeout=30000)
    time.sleep(1.6)
    return b, pg, errs


def save(pg, name, errs, clip=None):
    if errs:
        raise SystemExit(f'console/page errors before {name}: {errs[:3]}')
    out = os.path.join(SHOTS, name + '.png')
    pg.screenshot(path=out, clip=clip) if clip else pg.screenshot(path=out)
    print('wrote', out, os.path.getsize(out), 'B', ('clip=' + json.dumps(clip)) if clip else '')
    return out


def count_color(png, rgb, tol=14, clip=None):
    im = Image.open(png).convert('RGB')
    if clip:
        im = im.crop((int(clip['x']), int(clip['y']), int(clip['x'] + clip['width']), int(clip['y'] + clip['height'])))
    a = np.array(im).astype(int)
    d = np.abs(a - np.array(rgb)[None, None, :]).max(axis=2)
    return int((d <= tol).sum())


def center_type(pg, typ, zoom, accent=None, dy=0.0, vshift=0.0):
    """把某建筑居中（迭代平移，屏幕坐标闭环）。"""
    pg.evaluate("""([typ, zoom, accent, dy]) => { const B=window.__BUILDINGS, T=window.__TACTICAL;
      const b=B.buildings.find(x=>x.type===typ && (!accent || x.accent===accent)); if(!b) return null;
      B.setZoom(1.0); T.panTarget.set(b.col+b.size[0]/2-128, 0, b.row+b.size[1]/2-96+dy); T.updateCamera();
      T.camera.zoom = zoom; T.camera.updateProjectionMatrix(); return b.uid; }""", [typ, zoom, accent, dy])
    time.sleep(0.45)
    for _ in range(5):
        d = pg.evaluate("""([typ, accent, vshift]) => { const B=window.__BUILDINGS, T=window.__TACTICAL;
          const b=B.buildings.find(x=>x.type===typ && (!accent || x.accent===accent)); if(!b) return null;
          const s=B.screenOf(b); const rect=T.renderer.domElement.getBoundingClientRect();
          const ex=s.cx-(rect.left+rect.width/2), ey=s.cy-(rect.top+rect.height/2) - vshift*rect.height; const k=(1/73.2)/T.camera.zoom;
          if (Math.abs(ex)<3 && Math.abs(ey)<3) return {done:true, ex, ey};
          T.panTarget.x += ex*k*0.7071 - ey*k*0.35355; T.panTarget.y += -ey*k*0.86603; T.panTarget.z += -ex*k*0.7071 - ey*k*0.35355; T.updateCamera();
          return {done:false, ex, ey}; }""", [typ, accent, vshift])
        time.sleep(0.25)
        if not d or d.get('done'):
            break
    time.sleep(0.3)


def anim_action(pg, typ, dt, zoom, accent=None, vshift=0.0, dy=0.0):
    """暂停时间 → 归零 → 触发一次性 ACTION → 推进到 dt 秒。"""
    center_type(pg, typ, zoom, accent=accent, dy=dy, vshift=vshift)
    pg.evaluate("""([typ, dt, accent]) => { const A=window.__ANIM;
      A.pause(); A.clearAction(); A.setTime(0); A.setMode('idle'); A.setTime(0);
      const n = A.triggerAction(null, { types: [typ] });
      A.setTime(dt); return n; }""", [typ, dt, accent])
    time.sleep(1.5)
    pg.evaluate("([dt]) => { window.__ANIM.setTime(dt); }", [dt])
    time.sleep(1.2)
    return pg.evaluate("([typ, accent]) => window.__ANIM.seqOfType(typ, accent)", [typ, accent])


def pan_base(pg, zoom=1.0):
    pg.evaluate("""(zoom) => { const B=window.__BUILDINGS, T=window.__TACTICAL, s=B.baseSite;
      B.setZoom(zoom); T.panTarget.set(s.col + s.cols/2 - 128, 0, s.row + s.rows/2 - 96); T.updateCamera(); }""", zoom)
    time.sleep(0.7)


def row_levels(pg, typ, states=('intact', 'damaged_l1', 'damaged_l2', 'damaged')):
    res = pg.evaluate("""([typ, states]) => { const B=window.__BUILDINGS, T=window.__TACTICAL; const base=B.baseSite; const w=B.types[typ].size[0];
      const placed=[];
      for (let r=base.row+base.rows+1; r<base.row+base.rows+24 && placed.length<4; r++) {
        for (let c=base.col-8; c<base.col+base.cols-w+4 && placed.length<4; c++) {
          let ok=true; for(let k=0;k<4;k++){ if(!B.canPlaceAt(typ,c+k*w,r).ok){ok=false;break;} }
          if(!ok) continue;
          for(let k=0;k<4;k++){ const b=B.place(typ,c+k*w,r,'intact','blue'); if(b){ window.__FUSION.setBuildingDamage(b.uid, states[k]); placed.push([b.uid,c+k*w,r,states[k]]); } }
        }
      }
      if (placed.length===4) { const cx=(placed[0][1]+placed[3][1]+w)/2-128, cz=placed[0][2]+w/2-96; B.setZoom(1.0); T.panTarget.set(cx,0,cz+0.35); T.updateCamera(); T.camera.zoom=1.62; T.camera.updateProjectionMatrix(); }
      return {placed, n:B.buildings.length}; }""", [typ, list(states)])
    return res


def main():
    os.makedirs(SHOTS, exist_ok=True)
    have = lambda n: (not WANT) or (n in WANT)
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        st = pg.evaluate("() => [window.__BUILDINGS.stats(), window.__V3.version, window.__BUILDINGS.typeList.length, window.__BUILDINGS.atlas.w, window.__BUILDINGS.atlas.h, window.__ANIM.atlas.w, window.__ANIM.atlas.h, document.getElementById('ro-anim').textContent, window.__TACTICAL.renderer.info.render.calls]")
        print('initial', st)
        assert st[0]['total'] == 17 and len(st[0]['byType']) == 17 and st[2] == 17, st
        assert st[1] == '3.1.0', st
        snap = pg.evaluate("() => window.__ANIM.snapshot()")
        blue_anim = [s for s in snap if s['seq']]
        print('anim slots at start:', len(blue_anim), 'of', len(snap), 'seqs:', sorted(set(s['seq'] for s in blue_anim)))
        assert len(blue_anim) == 17 and set(s['seq'] for s in blue_anim) <= {'idle', 'active'}, blue_anim[:3]

        if have('base'):
            out = save(pg, 'v3_base', errs)
            nb, nr = count_color(out, BLUE_BASE), count_color(out, RED_BASE)
            print('base team pixels  blue≈', nb, ' red≈', nr)
            assert nb > 2000 and nr < nb * 0.05, (nb, nr)

        if have('overview'):
            pan_base(pg, 0.62)
            save(pg, 'v3_overview', errs)
            pan_base(pg, 1.0)

        if have('teams'):
            n_red = pg.evaluate("""() => { const B=window.__BUILDINGS; const red=['skyhook','mobile_base','emp_tower','comms_station','fusion_titan'];
              for (const b of B.buildings) b.accent = red.indexOf(b.type) >= 0 ? 'red' : 'blue';
              B.setAllState(B.globalState); panBaseShot(); return B.buildings.filter(x=>x.accent==='red').length;
              function panBaseShot(){ const T=window.__TACTICAL, s=B.baseSite; B.setZoom(0.90); T.panTarget.set(s.col+s.cols/2-128,0,s.row+s.rows/2-96-0.4); T.updateCamera(); } }""")
            print('red buildings:', n_red)
            time.sleep(1.6)
            out = save(pg, 'v3_teams', errs)
            nb, nr = count_color(out, BLUE_BASE), count_color(out, RED_BASE)
            print('teams team pixels  blue≈', nb, ' red≈', nr)
            assert nr > 700 and nb > 700, (nb, nr)
            snapr = pg.evaluate("() => window.__ANIM.snapshot().filter(s=>s.accent==='red')")
            print('red anim slots:', len(snapr), [(s['type'], s['seq']) for s in snapr][:6])
            assert len(snapr) == 5 and all(s['seq'] in ('idle', 'active') for s in snapr), snapr

        if have('red_anim'):
            r = pg.evaluate("""() => { const B=window.__BUILDINGS, A=window.__ANIM;
              for (const b of B.buildings) b.accent = 'red';
              B.setAllState(B.globalState); A.pause(); A.clearAction(); A.setMode('active'); A.setTime(0.33); return B.buildings.length; }""")
            time.sleep(1.4)
            center_type(pg, 'laser_tower', 3.3, accent='red', vshift=-0.02)
            pg.evaluate("() => { window.__ANIM.setTime(0.42); }")
            time.sleep(1.5)
            sq = pg.evaluate("() => window.__ANIM.seqOfType('laser_tower','red')")
            fac = pg.evaluate("() => { const s=window.__ANIM.snapshot().find(x=>x.type==='laser_tower'&&x.accent==='red'); return s ? window.__ANIM.factionOfSlot(s.slot) : null; }")
            print('red anim laser_tower:', sq, 'slot faction=', fac)
            assert sq and sq['seq'] == 'active' and sq['accent'] == 'red' and fac == 1.0, (sq, fac)
            out = save(pg, 'v3_red_anim', errs)
            clip = pg.evaluate("""() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='laser_tower'&&x.accent==='red'); const s=B.screenOf(b);
              return {x: Math.max(0,s.x), y: Math.max(0,s.y), width: s.w, height: s.h}; }""")
            nr, nb = count_color(out, RED_BASE, clip=clip), count_color(out, BLUE_BASE, clip=clip)
            print('red_anim laser_tower rect team pixels  red≈', nr, ' blue≈', nb, 'clip=', {k: round(v) for k, v in clip.items()})
            assert nr > 300 and nb < 200, (nr, nb, clip)

        if have('printer'):
            pg.evaluate("() => { const B=window.__BUILDINGS; for (const b of B.buildings) b.accent='blue'; B.setAllState(B.globalState); window.__ANIM.setMode('idle'); window.__ANIM.play(); }")
            time.sleep(1.2)
            center_type(pg, 'printer_factory', 1.95, vshift=0.0)
            save(pg, 'v3_printer', errs)

        if have('anim_laser'):
            sq = anim_action(pg, 'laser_tower', 0.56, 3.3, dy=0.0, vshift=0.06)
            print('anim laser:', sq)
            assert sq and sq['seq'] == 'action', sq
            save(pg, 'v3_anim_laser', errs)
        if have('anim_railgun'):
            sq = anim_action(pg, 'railgun', 0.50, 3.3, vshift=0.04)
            print('anim railgun:', sq)
            assert sq and sq['seq'] == 'action', sq
            save(pg, 'v3_anim_railgun', errs)
        if have('anim_skyhook'):
            sq = anim_action(pg, 'skyhook', 0.52, 1.95, vshift=0.09)
            print('anim skyhook:', sq)
            assert sq and sq['seq'] == 'action', sq
            save(pg, 'v3_anim_skyhook', errs)
        if have('anim_silo'):
            sq = anim_action(pg, 'silo', 0.75, 3.3, vshift=0.04)
            print('anim silo:', sq)
            assert sq and sq['seq'] == 'action', sq
            save(pg, 'v3_anim_silo', errs)
        if have('anim_drone'):
            sq = anim_action(pg, 'drone_nest', 0.50, 3.3, vshift=0.04)
            print('anim drone_nest:', sq)
            assert sq and sq['seq'] == 'action', sq
            save(pg, 'v3_anim_drone', errs)

        if have('anim_active'):
            pg.evaluate("() => { const A=window.__ANIM; A.clearAction(); A.play(); A.setMode('active'); A.setTime(0.3); }")
            pan_base(pg, 0.80)
            time.sleep(1.6)
            snap_ = pg.evaluate("() => window.__ANIM.snapshot().filter(s=>s.seq)")
            print('active seqs:', len(snap_), sorted(set((s['accent'], s['seq']) for s in snap_)))
            save(pg, 'v3_anim_active', errs)

        if have('damaged'):
            pg.evaluate("() => { const A=window.__ANIM; A.setMode('idle'); A.play(); }")
            pg.evaluate("() => { if (window.__BUILDINGS.globalState !== 'damaged') document.getElementById('btn-state').click(); }")
            pan_base(pg, 0.80)
            time.sleep(1.8)
            st2 = pg.evaluate("() => [window.__BUILDINGS.stats(), window.__FUSION.stats(), window.__ANIM.snapshot().filter(s=>s.seq).map(s=>[s.type,s.state,s.seq,s.accent])]")
            print('damaged stats:', st2[0]['total'], 'intact', st2[0]['intact'], 'damaged', st2[0]['damaged'], 'fusion:', st2[1]['byState'])
            assert st2[0]['damaged'] == 17 and st2[0]['intact'] == 0, st2[0]
            dseq = st2[2]
            n_dmg = sum(1 for x in dseq if x[2] == 'dmg')
            print('damaged anim slots:', len(dseq), 'dmg seq:', n_dmg, 'others:', [x for x in dseq if x[2] != 'dmg'])
            assert n_dmg >= 15, dseq
            save(pg, 'v3_damaged', errs)
            pg.evaluate("() => { document.getElementById('btn-state').click(); }")
            time.sleep(1.2)

        if have('levels'):
            res = row_levels(pg, 'fusion_titan')
            print('titan levels', res)
            assert len(res['placed']) == 4, res
            time.sleep(1.4)
            save(pg, 'v3_levels', errs)
            pg.evaluate("() => { window.__BUILDINGS.restoreBase(); window.__BUILDINGS.setZoom(1.0); window.__BUILDINGS.focusBase(); window.__ANIM.setMode('idle'); window.__ANIM.play(); }")
            time.sleep(1.2)

        if errs:
            raise SystemExit(f'console/page errors: {errs[:5]}')
        print('console errors: 0')
        b.close()

        if have('mobile'):
            b, pg, errs = open_page(p, mobile=True)
            save(pg, 'v3_mobile', errs)
            if errs:
                raise SystemExit(f'mobile console/page errors: {errs[:5]}')
            print('mobile console errors: 0')
            b.close()


if __name__ == '__main__':
    main()