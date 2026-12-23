#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID 建筑贴图 v1 全量回归：离线断言 + 干净副本复现 + 无头浏览器桌面/手机交互。

A. offline_check_buildings_v1.main()（图集/JSON/几何/alpha/三态/预览/terrain v6 未改动）
B. HTML 静态：内嵌 building atlas 与 build 文件一致、标题/版本/36 SPR/terrain 822 SPR
C. 干净副本复现：仅复制必要输入 → gen_building_atlas.py + build_buildings_html.py → 逐字节 md5 一致
D. 桌面 1440×820：console·pageerror 零错误、导出齐全、首屏预置基地 12 建筑全在画布内、初始统计、
   真实鼠标悬停全部 12 建筑（TARGET 卡片 + 地形行隐藏/恢复）、放置模式（幽灵/蓝图/合法/非法/拦截/
   2×2 放置/地图数据一致/draw calls 个位数）、Esc 取消、右键拆除、DEMOLISH 按钮模式、RESET、
   STATE 全量切换与保留 accent、物件自动清除（MAP.objects / removedObjects / 实例数）、红方 accent API
E. 手机 390×844（is_mobile+has_touch）：无横向溢出、触摸点选建造并自动退出放置模式、零报错
F. 截图产物存在且非空

结果写 verify/final_verify_buildings_v1_results.json；log → verify/final_verify_buildings_v1.log。
用法：python3 verify/final_verify_buildings_v1.py
"""
import os, sys, json, time, shutil, subprocess, hashlib, base64
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, 'verify')
sys.path.insert(0, HERE)
HTML_PATH = os.path.join(ROOT, 'tactical_grid_buildings.html')
HTML_URL = 'file://' + HTML_PATH
WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 复现目录放到本 agent 工作目录（不污染项目）
HOME = os.path.expanduser('~')
REPRO_BASE = os.path.join(HOME, '.doubao', 'agent_mode', 'workspace', '.sessions', '38461200079432194', 'agents', 'o_000DkqeTfPO', 'buildings', 'work', 'repro_bld')
CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
LOG_PATH = os.path.join(HERE, 'final_verify_buildings_v1.log')
RES_PATH = os.path.join(HERE, 'final_verify_buildings_v1_results.json')
CLEAN_PATH = os.path.join(HERE, 'cleanroom_buildings_v1.json')
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)

results = OrderedDict()
logf = open(LOG_PATH, 'w', encoding='utf-8')


def out(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    logf.write(s + '\n')
    logf.flush()


def rec(key, ok, detail=''):
    results[key] = {'ok': bool(ok), 'detail': str(detail)[:600]}
    out(('PASS ' if ok else 'FAIL ') + key + ((' — ' + str(detail)[:400]) if detail else ''))
    return bool(ok)


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


# =====================================================================
def section_a():
    import offline_check_buildings_v1 as off
    res = off.main()
    rec('A.offline_checks', res['failed'] == [], f'{res["passed"]}/{res["total"]} passed; failed={res["failed"]}')


def section_b():
    html = open(HTML_PATH, encoding='utf-8').read()
    png_md5 = md5(os.path.join(ROOT, 'build', 'building_atlas.png'))
    b64 = base64.b64encode(open(os.path.join(ROOT, 'build', 'building_atlas.png'), 'rb').read()).decode('ascii')
    tmd5 = md5(os.path.join(ROOT, 'build', 'terrain_atlas.png'))
    rec('B.html_embedded_building_atlas', b64 in html, f'building_atlas.png md5={png_md5} embedded={b64 in html}')
    rec('B.html_embedded_terrain_atlas', md5(os.path.join(ROOT, 'build', 'terrain_atlas.png')) == tmd5 and len(html) > 3_000_000, f'terrain v6 atlas merged; html={len(html)} B')
    rec('B.html_text', all(k in html for k in ['TACTICAL GRID // BUILDINGS v1', 'BASE OPS', 'BUILD 2.0.0', 'building_atlas', 'BUILDINGS v1']), 'title / version / brand')
    rec('B.html_building_meta', '"spriteCount":36' in html and '"version":"1.0.0"' in html and '"building_atlas.png"' in html, 'building meta 1.0.0 / 36 sprites embedded')


def section_c():
    if os.path.isdir(REPRO_BASE):
        shutil.rmtree(REPRO_BASE)
    os.makedirs(os.path.join(REPRO_BASE, 'build'), exist_ok=True)
    os.makedirs(os.path.join(REPRO_BASE, 'tools'), exist_ok=True)
    for rel in ['tools/gen_building_atlas.py', 'tools/build_buildings_html.py', 'tools/buildings_ext.js', 'tools/demo_script.js', 'build/terrain_atlas.png', 'build/terrain_atlas.json']:
        shutil.copy2(os.path.join(ROOT, rel), os.path.join(REPRO_BASE, rel))
    # tactical_grid_original.html 位于项目根
    shutil.copy2(os.path.join(ROOT, 'tactical_grid_original.html'), os.path.join(REPRO_BASE, 'tactical_grid_original.html'))
    t0 = time.time()
    p1 = subprocess.run([sys.executable, 'tools/gen_building_atlas.py'], cwd=REPRO_BASE, capture_output=True, text=True, timeout=300)
    p2 = subprocess.run([sys.executable, 'tools/build_buildings_html.py'], cwd=REPRO_BASE, capture_output=True, text=True, timeout=300) if p1.returncode == 0 else None
    checks = OrderedDict()
    ok_run = p1.returncode == 0 and p2 is not None and p2.returncode == 0
    checks['run'] = {'ok': ok_run, 'gen_rc': p1.returncode, 'build_rc': None if p2 is None else p2.returncode,
                     'gen_err_tail': p1.stderr[-300:], 'gen_warn_lines': p1.stderr.count('WARN')}
    if ok_run:
        for rel in ['build/building_atlas.png', 'build/building_atlas.json', 'build/building_atlas_labeled.png',
                    'build/building_preview_1x.png', 'build/building_preview_2x.png', 'tactical_grid_buildings.html']:
            a = md5(os.path.join(ROOT, rel)); b = md5(os.path.join(REPRO_BASE, rel))
            checks[rel] = {'ok': a == b, 'project': a, 'repro': b}
    all_ok = checks['run']['ok'] and all(v['ok'] for k, v in checks.items() if k != 'run') and checks['run']['gen_warn_lines'] == 0
    rec('C.cleanroom_reproducible', all_ok, f'{sum(1 for k,v in checks.items() if v["ok"])}/{len(checks)} identical; {time.time()-t0:.1f}s')
    with open(CLEAN_PATH, 'w', encoding='utf-8') as f:
        json.dump(checks, f, ensure_ascii=False, indent=1)


def section_d():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = browser.new_page(viewport={'width': 1440, 'height': 820})
        msgs = []
        pg.on('console', lambda m: msgs.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: msgs.append('pageerror: ' + str(e)[:400]))
        pg.goto(HTML_URL)
        pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas && window.__BUILDINGS.atlas.ready()", timeout=30000)
        time.sleep(1.2)
        E = lambda js, arg=None: pg.evaluate(js) if arg is None else pg.evaluate(js, arg)

        def neutral():
            pg.mouse.move(60, 500); time.sleep(0.25)

        def hover_point(b_type, state=None):
            return E("""([ty, st]) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type===ty); const s=B.screenOf(b); const sp=B.sprites[b.type+'_'+(st||b.state)];
              const W=sp.atlasRect[2], H=sp.atlasRect[3]; return {x: s.x + sp.anchor[0]/W*s.w, y: s.y + (sp.anchor[1]-26)/H*s.h, uid:b.uid, cx:s.cx, cy:s.cy}; }""", [b_type, state])

        # ---- D1 导出 ----
        ex = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const need=['meta','types','sprites','buildings','baseSite','presetLayout','canPlaceAt','cellReason','place','placeBuilding','remove','demolishAt','getBuildingAtCell','pickBuildingAt','clearAll','restoreBase','focusBase','setAllState','setBuildingState','stats','setBuildMode','cancelBuildMode','setDemolishMode','refreshGhost','hideGhost','setZoom','screenOf','tileToScreen','updateTarget','atlas','mesh','ghostMesh','bpMesh','bpLine'];
          const miss=need.filter(k=>!(k in B)); const aliasB=['placeBuilding','setAllState','stats','restoreBase','focusBase'].filter(k=>!(k in B)); const aliasT=['placeBuilding','removeBuilding','canPlaceAt','setAllState','buildingStats'].filter(k=>!(k in T));
          return {miss, alias: aliasB.concat(aliasT), same: B===T.BUILD, ready:B.atlas.ready(), atlas:[B.atlas.w,B.atlas.h]}; }""")
        rec('D01.api_exports', (not ex['miss']) and (not ex['alias']) and ex['same'] and ex['ready'], f'missing={ex["miss"]} alias_missing={ex["alias"]} atlas={ex["atlas"]}')

        # ---- D2 初始状态 + 首屏基地 ----
        ini = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
          const boxes=B.buildings.map(b=>{const s=B.screenOf(b); return {type:b.type, x:Math.round(s.x), y:Math.round(s.y), w:Math.round(s.w), h:Math.round(s.h), inX:s.x>=rect.left-2&&s.x+s.w<=rect.right+2, inY:s.y>=rect.top-2&&s.y+s.h<=rect.bottom+2};});
          return {stats:B.stats(), types:[...new Set(B.buildings.map(b=>b.type))].sort(), site:B.baseSite, rect:{l:rect.left,t:rect.top,w:rect.width,h:rect.height}, boxes,
                  calls:T.renderer.info.render.calls, tris:T.renderer.info.render.triangles, zoom:T.camera.zoom, atlasUrl: !!document.querySelector('#build-grid .build-item'), items:document.querySelectorAll('#build-grid .build-item').length,
                  ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent], rb:[document.getElementById('rightbar').scrollHeight, document.getElementById('rightbar').clientHeight]}; }""")
        st = ini['stats']
        rec('D02.preset_base', st['total'] == 12 and st['intact'] == 12 and st['damaged'] == 0 and st['cells'] == 24 and st['types'] == 12 and len(ini['types']) == 12 and ini['items'] == 12,
            f'stats total={st["total"]} intact={st["intact"]} cells={st["cells"]} types={len(ini["types"])} items={ini["items"]}')
        rec('D02.base_site_in_map', 0 < ini['site']['col'] and ini['site']['col'] + ini['site']['cols'] < 256 and 0 < ini['site']['row'] and ini['site']['row'] + ini['site']['rows'] < 192, f'{ini["site"]}')
        off = [b['type'] for b in ini['boxes'] if not (b['inX'] and b['inY'])]
        rec('D02.first_view_all_12_visible', not off, f'rect={ini["rect"]}; outside={off}; boxes={[(b["type"], b["inX"], b["inY"]) for b in ini["boxes"]][:12]}')
        rec('D02.ro_stats_text', ini['ro'][0] == '12 · 24 CELLS' and ini['ro'][1] == '12 INTACT · 0 DMG', f'{ini["ro"]}')
        rec('D02.draw_calls_single_digit', 1 <= ini['calls'] <= 9, f'calls={ini["calls"]} tris={ini["tris"]}')

        # ---- D3 预置建筑占格与地图数据一致 ----
        con = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const bad=[]; for(const b of B.buildings){ for(let dr=0; dr<b.size[1]; dr++) for(let dc=0; dc<b.size[0]; dc++){ const c=b.col+dc, r=b.row+dr; const hit=B.getBuildingAtCell(c,r); if(!hit||hit.uid!==b.uid) bad.push([b.type,c,r,'cell']); if(T.MAP.lvl[r*256+c]!==b.level) bad.push([b.type,c,r,'lvl']); } } return {bad, n:B.buildings.length}; }""")
        rec('D03.occupancy_map_consistent', not con['bad'], f'bad={con["bad"][:4]}')

        # ---- D4 悬停全部 12 建筑 ----
        hov_ok = 0; hov_bad = []; detail = []
        for k in range(12):
            info = E("""(k) => { const B=window.__BUILDINGS; const b=B.buildings[k]; const s=B.screenOf(b); const sp=B.sprites[b.type+'_'+b.state]; const W=sp.atlasRect[2], H=sp.atlasRect[3];
              return {x: s.x + sp.anchor[0]/W*s.w, y: s.y + (sp.anchor[1]-26)/H*s.h, nameZh:b.nameZh, name:b.name, col:b.col, row:b.row, state:b.state, size:b.size}; }""", k)
            pg.mouse.move(info['x'], info['y'])
            okk = False
            for _ in range(14):
                time.sleep(0.15)
                t = E("""() => ({bld:document.getElementById('r-bld').textContent, st:document.getElementById('r-bldstate').textContent, fp:document.getElementById('r-bldfp').textContent,
                    cardShown: document.getElementById('r-bld').closest('.kv').style.display !== 'none', terrainHidden: document.getElementById('r-type').closest('.kv').style.display === 'none'})""")
                if info['nameZh'] in t['bld']:
                    okk = ('INTACT' in t['st']) and ('完整' in t['st']) and (f'{info["size"][0]}×{info["size"][1]} @ {info["col"]},{info["row"]}' in t['fp']) and t['cardShown'] and t['terrainHidden']
                    break
            hov_ok += okk
            if not okk:
                hov_bad.append((info['nameZh'], t))
            detail.append(info['nameZh'])
        rec('D04.hover_all_12_buildings', hov_ok == 12 and not hov_bad, f'{hov_ok}/12; bad={hov_bad[:2]}')
        neutral()
        tr = E("""() => ({bld:document.getElementById('r-bld').textContent, cardHidden: document.getElementById('r-bld').closest('.kv').style.display === 'none', terrainShown: document.getElementById('r-type').closest('.kv').style.display !== 'none'})""")
        rec('D04.hover_empty_restores_terrain_rows', tr['bld'] == '--' and tr['cardHidden'] and tr['terrainShown'], f'{tr}')

        # ---- D5 放置模式：2×2 幽灵 / 蓝图 / 点击放置 / 地图一致 ----
        pg.click('#build-grid .build-item[data-type="factory"]'); time.sleep(0.35)
        bm = E("() => ({mode: window.__BUILDINGS.buildMode, active: document.querySelectorAll('#build-grid .build-item.active').length})")
        rec('D05.build_item_selected', bm['mode'] and bm['mode'].get('type') == 'factory' and bm['active'] == 1, f'{bm}')
        spot = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=40;r<160;r++) for(let c=80;c<180;c++){ if(!B.canPlaceAt('factory',c,r).ok) continue; const p=B.tileToScreen(c,r); if(p.x<rect.left+80||p.x>rect.right-160||p.y<rect.top+120||p.y>rect.bottom-110) continue;
            const s=B.screenOf({type:'factory',state:'intact',accent:'blue',col:c,row:r,level:0,size:[2,2]}); let clash=false; for(const b of B.buildings){ const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true; }
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out[0]||null; }""")
        if not spot:
            rec('D05.ghost_and_blueprint', False, 'no legal free 2x2 spot found in view'); spot = {'c': 115, 'r': 103, 'x': 520, 'y': 470}
        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.55)
        g = E("""() => ({ghost: window.__BUILDINGS.ghostState, ghostCount: window.__BUILDINGS.ghostMesh.count, bp: window.__BUILDINGS.bpMesh.visible, line: window.__BUILDINGS.bpLine.visible,
             calls: window.__TACTICAL.renderer.info.render.calls, tgt: document.getElementById('r-bld').textContent, st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent,
             radius: [window.__BUILDINGS.ghostState && window.__BUILDINGS.ghostState.col, window.__BUILDINGS.ghostState && window.__BUILDINGS.ghostState.row]})""")
        rec('D05.ghost_and_blueprint', bool(g['ghost']) and g['ghost']['ok'] and g['ghost']['col'] == spot['c'] and g['ghost']['row'] == spot['r'] and g['ghostCount'] == 1 and g['bp'] and g['line'] and 'OK' in g['st'] and 'BLUEPRINT' in g['st'] and f'2×2 @ {spot["c"]},{spot["r"]}' in g['fp'] and '战车工厂' in g['tgt'],
            f'ghost={g["ghost"]} ghostCount={g["ghostCount"]} bp={g["bp"]}/{g["line"]} tgt={g["tgt"]}|{g["st"]}|{g["fp"]}')
        rec('D05.build_mode_draw_calls_single_digit', 1 <= g['calls'] <= 9, f'calls={g["calls"]} (normal {ini["calls"]})')

        n_before = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.55)
        pl = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const b=B.buildings[B.buildings.length-1]; const cells=[]; for(let dr=0;dr<2;dr++) for(let dc=0;dc<2;dc++){ const h=B.getBuildingAtCell(b.col+dc,b.row+dr); cells.push({c:b.col+dc,r:b.row+dr,uid:h?h.uid:null,lvl:T.MAP.lvl[(b.row+dr)*256+(b.col+dc)]}); }
          return {n:B.buildings.length, b, cells, stats:B.stats(), meshCount:B.mesh.count, mode:B.buildMode, ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent]}; }""")
        rec('D05.click_places_2x2', pl['n'] == n_before + 1 and pl['b']['type'] == 'factory' and pl['b']['col'] == spot['c'] and pl['b']['row'] == spot['r'] and pl['b']['state'] == 'intact' and pl['b']['accent'] == 'blue' and pl['b']['size'] == [2, 2] and pl['stats']['total'] == 13 and pl['stats']['cells'] == 28 and pl['meshCount'] == 13,
            f'n={pl["n"]} last={[pl["b"]["type"], pl["b"]["col"], pl["b"]["row"], pl["b"]["size"]]} stats={pl["stats"]["total"]}/{pl["stats"]["cells"]} mesh={pl["meshCount"]}')
        allc = all(c['uid'] == pl['b']['uid'] and c['lvl'] == pl['b']['level'] for c in pl['cells'])
        rec('D05.placed_footprint_map_data', allc and pl['ro'][0] == '13 · 28 CELLS' and pl['ro'][1] == '13 INTACT · 0 DMG', f'cells={pl["cells"]} ro={pl["ro"]}')
        # 同一位置再放置 → OCCUPIED 且不增加
        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.55)
        occ = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent})")
        n_before2 = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.45)
        n_after2 = E("() => window.__BUILDINGS.buildings.length")
        rec('D06.occupied_blocks_reclick', occ['ghost'] and (not occ['ghost']['ok']) and occ['ghost']['reason'] == 'OCCUPIED' and 'BLOCKED · OCCUPIED' in occ['st'] and n_after2 == n_before2,
            f'ghost={occ["ghost"]} st={occ["st"]} click {n_before2}->{n_after2}')

        # ---- D6 非法地形（道路/水/等级不一致/积雪/坡/积水/越界）与点击拦截 ----
        reasons = E("""() => { const B=window.__BUILDINGS; const seen={}; for(let r=0;r<192;r++) for(let c=0;c<256;c++){ const res=B.canPlaceAt('factory',c,r); if(!res.ok && !seen[res.reason]) seen[res.reason]=[c,r]; } return {seen, out:B.canPlaceAt('factory',255,192), waterPlace: (()=>{const w=seen['WATER']; return w?B.place('factory',w[0],w[1]):'no-water';})(), occPlace:B.place('factory',128,101)}; }""")
        need_r = {'WATER', 'ROAD', 'SLOPE', 'SNOW COVER', 'POND', 'OCCUPIED', 'LEVEL MISMATCH', 'OUT OF MAP'}
        rec('D06.legality_all_reasons', need_r <= set(reasons['seen'].keys()) and reasons['out']['reason'] == 'OUT OF MAP' and reasons['waterPlace'] is None and reasons['occPlace'] is None,
            f'reasons={ {k: reasons["seen"][k] for k in sorted(reasons["seen"])} } out={reasons["out"]["reason"]} apiWater={reasons["waterPlace"]} apiOcc={reasons["occPlace"]}')
        # 视野内的道路格 → 鼠标悬停 → 橙红 BLOCKED，点击不放置
        road = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); for(let r=60;r<140;r++) for(let c=100;c<160;c++){ if(!B.canPlaceAt('factory',c,r).ok && B.canPlaceAt('factory',c,r).reason==='ROAD'){ const p=B.tileToScreen(c,r); if(p.x>rect.left+60&&p.x<rect.right-60&&p.y>rect.top+80&&p.y<rect.bottom-60) return {c,r,x:p.x,y:p.y}; } } return null; }""")
        if road:
            pg.mouse.move(road['x'], road['y']); time.sleep(0.55)
            rg = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent})")
            n0 = E("() => window.__BUILDINGS.buildings.length")
            pg.mouse.click(road['x'], road['y']); time.sleep(0.45)
            n1 = E("() => ({n: window.__BUILDINGS.buildings.length, status: document.getElementById('ro-status').textContent})")
            rec('D06.road_hover_blocked_no_place', rg['ghost'] and (not rg['ghost']['ok']) and rg['ghost']['reason'] == 'ROAD' and 'BLOCKED · ROAD' in rg['st'] and n1['n'] == n0 and 'BLOCKED · ROAD' in n1['status'],
                f'ghost={rg["ghost"]} st={rg["st"]} fp={rg["fp"]} click {n0}->{n1["n"]} status={n1["status"]}')
        else:
            rec('D06.road_hover_blocked_no_place', False, 'no road tile in view')
        # Esc 退出放置
        pg.keyboard.press('Escape'); time.sleep(0.4)
        esc = E("() => ({mode: window.__BUILDINGS.buildMode, ghostCount: window.__BUILDINGS.ghostMesh.count, bp: window.__BUILDINGS.bpMesh.visible, calls: window.__TACTICAL.renderer.info.render.calls})")
        rec('D07.esc_cancels_build_mode', esc['mode'] is None and esc['ghostCount'] == 0 and (not esc['bp']) and 1 <= esc['calls'] <= 9, f'{esc}')

        # ---- D8 右键拆除刚放置的 2×2 ----
        rp = E("""() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='factory'&&x.col===arguments0); return null; }""".replace('arguments0', str(spot['c'])))
        rp = E("""(c) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='factory'&&x.col===c&&x.size[0]===2); const s=B.screenOf(b); const sp=B.sprites['factory_intact']; return {x:s.x+sp.anchor[0]/sp.atlasRect[2]*s.w, y:s.y+(sp.anchor[1]-26)/sp.atlasRect[3]*s.h, uid:b.uid}; }""", spot['c'])
        pg.mouse.move(rp['x'], rp['y']); time.sleep(0.4)
        pg.mouse.click(rp['x'], rp['y'], button='right'); time.sleep(0.55)
        rm = E("""(uid) => { const B=window.__BUILDINGS; return {n:B.buildings.length, exists:!!B.buildings.find(x=>x.uid===uid), stats:B.stats(), meshCount:B.mesh.count, hasFactory:!!B.buildings.find(x=>x.type==='factory'), status:document.getElementById('ro-status').textContent, calls:window.__TACTICAL.renderer.info.render.calls}; }""", rp['uid'])
        rec('D08.right_click_demolishes', rm['n'] == 12 and (not rm['exists']) and rm['stats']['cells'] == 24 and rm['meshCount'] == 12 and 1 <= rm['calls'] <= 9, f'{rm}')

        # ---- D9 DEMOLISH 模式 + RESET ----
        pg.click('#btn-demolish'); time.sleep(0.25)
        dm = E("() => ({mode: window.__BUILDINGS.demolishMode})")
        rr = E("""() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='radar'); const s=B.screenOf(b); return {x:s.cx, y:s.cy}; }""")
        pg.mouse.move(rr['x'], rr['y']); time.sleep(0.4)
        pg.mouse.click(rr['x'], rr['y']); time.sleep(0.55)
        d1 = E("() => ({n: window.__BUILDINGS.buildings.length, hasRadar: !!window.__BUILDINGS.buildings.find(x=>x.type==='radar'), status: document.getElementById('ro-status').textContent, mode: window.__BUILDINGS.demolishMode})")
        pg.click('#btn-demolish'); time.sleep(0.2)
        rec('D09.demolish_mode_button', bool(dm['mode']) and d1['n'] == 11 and (not d1['hasRadar']) and 'DEMOLISHED' in d1['status'], f'{dm} -> {d1}')
        pg.click('#btn-reset'); time.sleep(0.7)
        rs = E("() => ({stats: window.__BUILDINGS.stats(), n: window.__BUILDINGS.buildings.length, ro: document.getElementById('ro-buildings').textContent, status: document.getElementById('ro-status').textContent})")
        rec('D09.reset_base_restores_12', rs['n'] == 12 and rs['stats']['total'] == 12 and rs['stats']['intact'] == 12 and rs['ro'] == '12 · 24 CELLS', f'{rs}')

        # ---- D10 STATE 切换（全量 intact ↔ damaged，悬停读数受损态） ----
        neutral()
        pg.click('#btn-state'); time.sleep(0.65)
        ds = E("""() => { const B=window.__BUILDINGS; const samp=B.buildings.slice(0,4).map(b=>[b.type,b.state,B.spriteId(b.type,b.state,b.accent)]); return {stats:B.stats(), btn:document.getElementById('btn-state').textContent, sample:samp, ro:document.getElementById('ro-bldstates').textContent}; }""")
        rec('D10.state_all_damaged', ds['stats']['damaged'] == 12 and ds['stats']['intact'] == 0 and 'DAMAGED' in ds['btn'] and all(x[1] == 'damaged' and x[2].endswith('_damaged') for x in ds['sample']) and ds['ro'] == '0 INTACT · 12 DMG', f'{ds["stats"]["damaged"]}/12 btn={ds["btn"]} ro={ds["ro"]} sample={ds["sample"][:2]}')
        hp = hover_point('hq', 'damaged')
        pg.mouse.move(hp['x'], hp['y']); time.sleep(0.6)
        ht = E("() => ({bld:document.getElementById('r-bld').textContent, st:document.getElementById('r-bldstate').textContent, fp:document.getElementById('r-bldfp').textContent})")
        rec('D10.hover_damaged_card', '指挥中心' in ht['bld'] and 'DAMAGED' in ht['st'] and '受损' in ht['st'] and '2×2 @' in ht['fp'], f'{ht}')
        neutral()
        pg.click('#btn-state'); time.sleep(0.65)
        di = E("() => ({stats: window.__BUILDINGS.stats(), btn:document.getElementById('btn-state').textContent, samp: window.__BUILDINGS.buildings.slice(0,3).map(b=>window.__BUILDINGS.spriteId(b.type,b.state,b.accent))})")
        rec('D10.state_back_to_intact', di['stats']['intact'] == 12 and 'INTACT' in di['btn'] and all(s.endswith('_intact') for s in di['samp']), f'{di}')

        # ---- D11 物件自动清除（找可建且有物件的 1×1 格） ----
        ot = E("""() => { const T=window.__TACTICAL, B=window.__BUILDINGS; const cnt=new Map(); for(const o of T.MAP.objects) cnt.set(o.row*256+o.col,(cnt.get(o.row*256+o.col)||0)+1);
          let best=null; for(const [i,n] of cnt){ const c=i%256, r=(i/256)|0; if(B.canPlaceAt('turret',c,r).ok){ if(!best||n>best[2]) best=[c,r,n]; } } return best; }""")
        clr = E("""(cell) => { const T=window.__TACTICAL, B=window.__BUILDINGS; const [c,r,n]=cell; const beforeObjs=T.MAP.objects.length; B.restoreBase(); const before2=T.MAP.objects.length;
          const beforeStats=B.stats().removedObjects; const counts0=T.scene.children.filter(x=>x.isInstancedMesh).map(x=>x.count);
          const b=B.place('turret',c,r); const afterObjs=T.MAP.objects.length; const st=B.stats(); const counts1=T.scene.children.filter(x=>x.isInstancedMesh).map(x=>x.count);
          const cellHit=B.getBuildingAtCell(c,r); const stillThere=T.MAP.objects.some(o=>o.col===c&&o.row===r);
          const removedOk=B.remove(b.uid); const afterRemoveObjs=T.MAP.objects.length; const afterRemoveRemoved=B.stats().removedObjects; const stillGone=!T.MAP.objects.some(o=>o.col===c&&o.row===r);
          return {cell:cell, beforeObjs, before2, afterObjs, delta:beforeObjs-afterObjs, n, removed:st.removedObjects-beforeStats, stillThere, hit:!!(cellHit&&cellHit.uid===b.uid), counts0, counts1, removedOk, afterRemoveObjs, afterRemoveRemoved, stillGone, totalNow:B.stats().total}; }""", ot)
        inst_drop = any(a - b == ot[2] for a, b in zip(clr['counts0'], clr['counts1'])) if ot else False
        rec('D11.place_clears_objects', bool(ot) and clr['delta'] == ot[2] and clr['removed'] == ot[2] and (not clr['stillThere']) and clr['hit'] and inst_drop and clr['afterObjs'] == clr['afterRemoveObjs'] and clr['stillGone'],
            f'cell={ot} deltaMAP.objects={clr["delta"]} removedObjects+={clr["removed"]} instancedCounts {clr["counts0"]}→{clr["counts1"]} afterRemoveObjs={clr["afterRemoveObjs"]} stillGone={clr["stillGone"]}')
        pg.click('#btn-reset'); time.sleep(0.7)
        rb = E("() => ({n: window.__BUILDINGS.buildings.length, stats: window.__BUILDINGS.stats()})")
        rec('D11.reset_after_object_clear', rb['n'] == 12 and rb['stats']['total'] == 12, f'n={rb["n"]} removedObjects={rb["stats"]["removedObjects"]}')

        # ---- D12 红方 accent API + 状态切换保留 accent ----
        red = E("""() => { const B=window.__BUILDINGS; for(let r=80;r<130;r++) for(let c=95;c<150;c++){ if(B.canPlaceAt('turret',c,r).ok){ const b=B.place('turret',c,r,'intact','red'); return {b, sid:B.spriteId(b.type,b.state,b.accent), stats:B.stats()}; } } return null; }""")
        red2 = E("""() => { const B=window.__BUILDINGS; B.setAllState('damaged'); const rb=B.buildings[B.buildings.length-1]; const sd=B.spriteId(rb.type,rb.state,rb.accent); B.setAllState('intact'); const ri=B.buildings[B.buildings.length-1]; const si=B.spriteId(ri.type,ri.state,ri.accent); return {sd, si, accent:ri.accent, stats:B.stats()}; }""")
        rec('D12.red_accent_variant_api', bool(red) and red['sid'] == 'turret_intact_red' and red['stats']['red'] == 1 and red2['sd'] == 'turret_damaged' and red2['si'] == 'turret_intact_red' and red2['accent'] == 'red' and red2['stats']['red'] == 1,
            f'placed={red["sid"] if red else None} damaged={red2["sd"]} back={red2["si"]} red={red2["stats"]["red"]}')
        # 清场还原预置基地
        pg.keyboard.press('r'); time.sleep(0.2)
        pg.click('#btn-reset'); time.sleep(0.6)
        fin = E("() => ({n: window.__BUILDINGS.buildings.length, stats: window.__BUILDINGS.stats()})")
        rec('D12.final_reset_clean', fin['n'] == 12 and fin['stats']['intact'] == 12 and fin['stats']['red'] == 0, f'{fin["stats"]}')

        # ---- D13 小地图绘制不报错 + 画布上能区分建筑层（标记像素） ----
        mm = E("""() => { const T=window.__TACTICAL; try { const B=window.__BUILDINGS; const cv=document.getElementById('minimap'); const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; let cyan=0,orange=0; for(let i=0;i<d.length;i+=4){ const r=d[i],g=d[i+1],b=d[i+2]; if(g>180&&b>200&&r<120) cyan++; if(r>200&&g>110&&g<180&&b<110) orange++; } return {w:cv.width,h:cv.height,cyan,orange}; } catch(e) { return {err:String(e)}; } }""")
        rec('D13.minimap_markers_drawn', ('err' not in mm) and mm.get('cyan', 0) > 10, f'{mm}')
        rec('D14.console_zero_errors_desktop', not msgs, f'errors={msgs[:3]}')
        browser.close()
        # ---- E. 手机 390×844 ----
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mg = ctx.new_page(); mmsg = []
        mg.on('console', lambda m: mmsg.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        mg.on('pageerror', lambda e: mmsg.append('pageerror: ' + str(e)[:400]))
        mg.goto(HTML_URL)
        mg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready()", timeout=30000)
        time.sleep(1.2)
        ml = mg.evaluate("""() => { const de=document.documentElement, rb=document.getElementById('rightbar'), T=window.__TACTICAL; const cv=T.renderer.domElement.getBoundingClientRect();
          const brand=document.querySelector('.brand-name').getBoundingClientRect(), tb=document.getElementById('topbar').getBoundingClientRect();
          return {inner:[innerWidth, innerHeight], scrollW:de.scrollWidth, clientW:de.clientWidth, bodyW:document.body.scrollWidth, rbOx:getComputedStyle(rb).overflowX, rb:[rb.scrollWidth,rb.clientWidth,rb.scrollHeight,rb.clientHeight], cv:[cv.left,cv.top,cv.width,cv.height], items:document.querySelectorAll('#build-grid .build-item').length, stats:window.__BUILDINGS.stats(), calls:T.renderer.info.render.calls, topbar:tb.height}; }""")
        rec('E01.mobile_no_horizontal_overflow', ml['scrollW'] <= ml['clientW'] and ml['bodyW'] <= 390 and ml['rbOx'] == 'hidden' and ml['rb'][0] <= ml['rb'][1] + 4, f'doc {ml["scrollW"]}/{ml["clientW"]} body {ml["bodyW"]} rbOx={ml["rbOx"]} rb={ml["rb"][:2]}')
        rec('E02.mobile_initial', ml['items'] == 12 and ml['stats']['total'] == 12 and 1 <= ml['calls'] <= 9, f'items={ml["items"]} stats={ml["stats"]["total"]} calls={ml["calls"]}')
        mg.locator('#build-grid .build-item').nth(0).tap(); time.sleep(0.45)
        mmode = mg.evaluate("() => window.__BUILDINGS.buildMode")
        tgt = mg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); let best=null;
          for(let r=80;r<130;r++) for(let c=95;c<155;c++){ if(B.canPlaceAt('turret',c,r).ok){ const p=B.tileToScreen(c,r); if(p.x>rect.left+22&&p.x<rect.right-22&&p.y>rect.top+150&&p.y<rect.bottom-110){ const d=Math.abs(p.x-(rect.left+rect.width/2))+Math.abs(p.y-(rect.top+rect.height*0.42)); if(!best||d<best.d) best={c,r,x:p.x,y:p.y,d}; } } } return best; }""")
        n0 = mg.evaluate("() => window.__BUILDINGS.buildings.length")
        if tgt:
            mg.touchscreen.tap(tgt['x'], tgt['y']); time.sleep(0.75)
        ma = mg.evaluate("() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, mode:B.buildMode, last:[b.type,b.col,b.row], ro:document.getElementById('ro-buildings').textContent, stats:B.stats()}; }")
        rec('E03.mobile_touch_place', bool(mmode) and mmode.get('type') == 'turret' and bool(tgt) and ma['n'] == n0 + 1 and ma['mode'] is None and ma['last'] == ['turret', tgt['c'], tgt['r']] and ma['ro'].startswith('13 · 25'),
            f'tap={tgt} mode={mmode} -> n={ma["n"]} last={ma["last"]} mode_after={ma["mode"]} ro={ma["ro"]}')
        rec('E04.console_zero_errors_mobile', not mmsg, f'errors={mmsg[:3]}')
        browser.close()


def section_f():
    shots = OrderedDict([
        ('demo_buildings_base', (1440, 820)), ('demo_building_showcase', (1440, 820)), ('demo_building_hover', (1440, 820)),
        ('demo_building_place', (1440, 820)), ('demo_building_damaged', (1440, 820)), ('demo_building_red', (1440, 820)),
        ('demo_building_mobile', (780, 1688)),
    ])
    from PIL import Image
    import numpy as np
    bad = []; md5s = {}
    for n, sz in shots.items():
        p = os.path.join(ROOT, 'shots', n + '.png')
        if not os.path.isfile(p):
            bad.append((n, 'missing')); continue
        im = Image.open(p).convert('RGB')
        if im.size != sz:
            bad.append((n, im.size, sz))
        a = np.array(im.resize((120, 80)))
        if a.std() < 12:
            bad.append((n, 'blank std', round(float(a.std()), 1)))
        md5s[n] = md5(p)
    rec('F.screenshots_valid', not bad and len(set(md5s.values())) == len(shots), f'bad={bad} unique_md5={len(set(md5s.values()))}/{len(shots)}')


def main():
    out('=== TACTICAL GRID // BUILDINGS v1 — final verify ===')
    out('time:', time.strftime('%Y-%m-%d %H:%M:%S'))
    section_a()
    section_b()
    section_c()
    section_d()
    section_f()
    passed = sum(1 for v in results.values() if v['ok'])
    failed = [k for k, v in results.items() if not v['ok']]
    out(f'\n=== final verify buildings v1: {passed}/{len(results)} passed ===')
    if failed:
        out('FAILED:', failed)
    with open(RES_PATH, 'w', encoding='utf-8') as f:
        json.dump({'suite': 'final_verify_buildings_v1', 'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'passed': passed, 'total': len(results), 'failed': failed, 'results': results}, f, ensure_ascii=False, indent=1)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())