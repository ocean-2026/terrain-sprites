#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // FUSION v1 全量回归：离线断言 + HTML 静态 + 干净副本复现 + 无头浏览器桌面/手机交互 + 截图。

A. offline_check_fusion_v1.main()（图集/JSON/几何/alpha/四级损坏/预览/ply2d/旧产物未改动）
B. HTML 静态：标题/版本；__BUILDING_META__ 解析（44 SPR / 14 TYPES / fusion 8）；内嵌合成图集
   尺寸 2048×1644、md5 一致、像素 == building_atlas@(0,0) + fusion_atlas@(0,1252)；fusion rect.y 偏移与 atlasCanvasY
C. 干净副本复现：仅复制必要输入 → gen_fusion_atlas.py + build_fusion_html.py → 6 个产物逐字节 md5 一致
D. 桌面 1440×820：零报错、导出齐全、预置基地 14 栋（12 建筑 + 2 聚变）统计/占格/占格等级一致、
   悬停泰坦/环/空、多级损坏 API（L1/L2/L3 + 全局 + 非法拦截）、STATE 全量切换、2×2 蓝图放置与 OCCUPIED 拦截、
   非法地形拦截（水/路/坡/越界/占用）、1×1 放置与右键拆除、缩放拾取、损坏全局态下放置
E. 手机 390×844（is_mobile+has_touch）：无横向溢出、触摸点选聚变·环并自动退出放置模式、零报错
F. 截图产物存在、非空、md5 互异、尺寸正确

结果写 verify/final_verify_fusion_v1_results.json；log → verify/final_verify_fusion_v1.log。
用法：python3 verify/final_verify_fusion_v1.py
"""
import os, sys, json, time, shutil, subprocess, hashlib, base64, re, io
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, 'verify')
sys.path.insert(0, HERE)
HTML_PATH = os.path.join(ROOT, 'tactical_grid_fusion.html')
HTML_URL = 'file://' + HTML_PATH
# 复现目录放到本 agent 工作目录（不污染项目）
AGENT_WS = os.path.expanduser('~/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000DCkU8E17/work')
REPRO_BASE = os.path.join(AGENT_WS, 'repro_fusion')
CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
LOG_PATH = os.path.join(HERE, 'final_verify_fusion_v1.log')
RES_PATH = os.path.join(HERE, 'final_verify_fusion_v1_results.json')
CLEAN_PATH = os.path.join(HERE, 'cleanroom_fusion_v1.json')
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)

results = OrderedDict()
# 合并上一阶段（如 desktop 进程）已写入的结果，避免单进程内存/运行时长过长被回收
if os.path.isfile(RES_PATH):
    try:
        _prev = json.load(open(RES_PATH, encoding='utf-8'))
        for k, v in _prev.get('items', {}).items():
            results[k] = v
    except Exception:
        pass
logf = open(LOG_PATH, 'a', encoding='utf-8')


def save_results():
    passed = sum(1 for v in results.values() if v['ok'])
    failed = [k for k, v in results.items() if not v['ok']]
    with open(RES_PATH, 'w', encoding='utf-8') as f:
        json.dump({'suite': 'final_verify_fusion_v1', 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'passed': passed, 'total': len(results), 'failed': failed, 'items': results},
                  f, ensure_ascii=False, indent=1)
    return passed, failed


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
    import offline_check_fusion_v1 as off
    res = off.main()
    rec('A.offline_checks', res['failed'] == [], f'{res["passed"]}/{res["total"]} passed; failed={res["failed"]}')


def section_b():
    if not os.path.isfile(HTML_PATH):
        rec('B.html_exists', False, 'tactical_grid_fusion.html missing')
        return
    html = open(HTML_PATH, encoding='utf-8').read()
    rec('B.html_text', '<title>TACTICAL GRID // FUSION v1</title>' in html and 'BUILD 2.1.0' in html,
        f'html={len(html)} B; title + BUILD 2.1.0')

    mm = re.search(r'window\.__BUILDING_META__\s*=\s*(\{.*?\});\s*</script>', html, re.S)
    if not mm:
        rec('B.html_meta_parse', False, '__BUILDING_META__ not found')
        return
    meta = json.loads(mm.group(1))
    sprites = meta.get('sprites', [])
    types = meta.get('types', [])
    fmeta = json.load(open(os.path.join(ROOT, 'build', 'fusion_atlas.json'), encoding='utf-8'))
    fsprites = {s['id']: s for s in fmeta['sprites']}
    fusion_types = [t['type'] for t in types if t['type'].startswith('fusion_')]
    fusion_sprites = [s for s in sprites if s['type'].startswith('fusion_')]
    rec('B.html_meta_counts', len(sprites) == 44 and len(types) == 14 and meta['fusion']['spriteCount'] == 8
        and fusion_types == ['fusion_ring', 'fusion_titan'],
        f'sprites={len(sprites)} types={len(types)} fusion={meta["fusion"]["spriteCount"]} fusionTypes={fusion_types}')
    dmg_ok = all(t.get('damageLevels') for t in types if t['type'].startswith('fusion_'))
    rec('B.html_fusion_damage_levels', dmg_ok, 'fusion types carry damageLevels L0..L3')

    am = re.search(r'window\.__BUILDINGS_ATLAS_URL__\s*=\s*"data:image/png;base64,([^"]+)"', html)
    if not am:
        rec('B.html_atlas_url', False, '__BUILDINGS_ATLAS_URL__ not found')
        return
    raw = base64.b64decode(am.group(1))
    from PIL import Image
    import numpy as np
    comb = Image.open(io.BytesIO(raw)).convert('RGBA')
    OFF_Y = meta['fusion']['offsetY']
    rec('B.combined_atlas_size', comb.size == (2048, 1644), f'{comb.size} OFF_Y={OFF_Y}')
    rec('B.combined_atlas_md5', hashlib.md5(raw).hexdigest() == meta['atlas']['md5'],
        f'combined={hashlib.md5(raw).hexdigest()[:12]} meta={meta["atlas"]["md5"][:12]}')

    bld = Image.open(os.path.join(ROOT, 'build', 'building_atlas.png')).convert('RGBA')
    fus = Image.open(os.path.join(ROOT, 'build', 'fusion_atlas.png')).convert('RGBA')
    C = np.array(comb); B = np.array(bld); F = np.array(fus)
    top_ok = np.array_equal(C[:B.shape[0], :B.shape[1]], B)
    bot_ok = np.array_equal(C[OFF_Y:OFF_Y + F.shape[0], :F.shape[1]], F)
    rec('B.combined_pixels_match', top_ok and bot_ok, f'top==building_atlas:{top_ok} bottom==fusion_atlas:{bot_ok}')

    rect_bad = []
    for s in fusion_sprites:
        orig = fsprites[s['id']]
        if s['atlasRect'][1] != orig['atlasRect'][1] + OFF_Y:
            rect_bad.append((s['id'], 'rectY', s['atlasRect'][1], orig['atlasRect'][1] + OFF_Y))
        if s.get('atlasCanvasY') != orig['atlasRect'][1]:
            rect_bad.append((s['id'], 'canvasY', s.get('atlasCanvasY'), orig['atlasRect'][1]))
    rec('B.fusion_rect_offset_canvasY', not rect_bad, f'8 fusion sprites; bad={rect_bad[:3]}')


def section_c():
    if os.path.isdir(REPRO_BASE):
        shutil.rmtree(REPRO_BASE)
    for sub in ('build', 'tools', 'source'):
        os.makedirs(os.path.join(REPRO_BASE, sub), exist_ok=True)
    copies = [
        'tools/gen_fusion_atlas.py', 'tools/build_fusion_html.py', 'tools/fusion_ext.js',
        'tools/buildings_ext.js', 'tools/demo_script.js',
        'build/terrain_atlas.png', 'build/terrain_atlas.json',
        'build/building_atlas.png', 'build/building_atlas.json',
        'source/fusion-reactor-ring.html', 'source/fusion-reactor-titan.html',
        'tactical_grid_original.html',
    ]
    for rel in copies:
        shutil.copy2(os.path.join(ROOT, rel), os.path.join(REPRO_BASE, rel))
    t0 = time.time()
    p1 = subprocess.run([sys.executable, 'tools/gen_fusion_atlas.py'], cwd=REPRO_BASE,
                         capture_output=True, text=True, timeout=300)
    p2 = subprocess.run([sys.executable, 'tools/build_fusion_html.py'], cwd=REPRO_BASE,
                        capture_output=True, text=True, timeout=300) if p1.returncode == 0 else None
    checks = OrderedDict()
    ok_run = p1.returncode == 0 and p2 is not None and p2.returncode == 0
    checks['run'] = {'ok': ok_run, 'gen_rc': p1.returncode, 'build_rc': None if p2 is None else p2.returncode,
                     'gen_err_tail': p1.stderr[-300:], 'gen_warn_lines': p1.stderr.count('WARN')}
    if ok_run:
        for rel in ['build/fusion_atlas.png', 'build/fusion_atlas.json', 'build/fusion_atlas_labeled.png',
                    'build/fusion_preview_1x.png', 'build/fusion_preview_2x.png', 'tactical_grid_fusion.html']:
            a = md5(os.path.join(ROOT, rel)); b = md5(os.path.join(REPRO_BASE, rel))
            checks[rel] = {'ok': a == b, 'project': a, 'repro': b}
    all_ok = checks['run']['ok'] and all(v['ok'] for k, v in checks.items() if k != 'run')
    rec('C.cleanroom_reproducible', all_ok, f'{sum(1 for v in checks.values() if v.get("ok"))}/{len(checks)} identical; {time.time()-t0:.1f}s')
    with open(CLEAN_PATH, 'w', encoding='utf-8') as f:
        json.dump(checks, f, ensure_ascii=False, indent=1)


# =====================================================================
def section_d():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = browser.new_page(viewport={'width': 1440, 'height': 820})
        msgs = []
        pg.on('console', lambda m: msgs.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: msgs.append('pageerror: ' + str(e)[:400]))
        pg.goto(HTML_URL)
        pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION", timeout=30000)
        time.sleep(1.2)
        E = lambda js, arg=None: pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)

        def neutral():
            pg.mouse.move(60, 500); time.sleep(0.25)

        # ---- D01 导出 / 全局对齐 ----
        ex = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL, F=window.__FUSION;
          const need=['meta','types','sprites','buildings','baseSite','presetLayout','canPlaceAt','cellReason','place','placeBuilding','remove','demolishAt','getBuildingAtCell','pickBuildingAt','clearAll','restoreBase','focusBase','setAllState','setBuildingState','stats','setBuildMode','cancelBuildMode','setDemolishMode','refreshGhost','hideGhost','setZoom','screenOf','tileToScreen','updateTarget','atlas','mesh','ghostMesh','bpMesh','bpLine'];
          const miss=need.filter(k=>!(k in B));
          return {miss, same:T.BUILD===B, ready:B.atlas.ready(), ftypes:F.types, fapi:['setBuildingDamage','setFusionDamage','stats'].map(k=>k in F)}; }""")
        rec('D01.api_exports', (not ex['miss']) and ex['same'] and ex['ready'] and ex['ftypes'] == ['fusion_ring', 'fusion_titan']
            and all(ex['fapi']), f'missing={ex["miss"]} atlas={ex["ready"]} ftypes={ex["ftypes"]}')

        # ---- D02 初始状态 + 预置基地 + 占格一致 + 面板无溢出 ----
        ini = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
          const boxes=B.buildings.map(b=>{const s=B.screenOf(b); return {type:b.type, inX:s.x>=rect.left-2&&s.x+s.w<=rect.right+2, inY:s.y>=rect.top-2&&s.y+s.h<=rect.bottom+2};});
          const base=B.baseSite;
          const pres=B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>({type:b.type, dc:b.col-base.col, dr:b.row-base.row}));
          const con=[]; for(const b of B.buildings){for(let dr=0;dr<b.size[1];dr++)for(let dc=0;dc<b.size[0];dc++){const c=b.col+dc,r=b.row+dr;const h=B.getBuildingAtCell(c,r);if(!h||h.uid!==b.uid)con.push([b.type,c,r,'cell']);if(T.MAP.lvl[r*256+c]!==b.level)con.push([b.type,c,r,'lvl']);}}
          return {stats:B.stats(), fstats:window.__FUSION.stats(), base, pres, off:boxes.filter(b=>!(b.inX&&b.inY)).map(b=>b.type), con,
                  calls:T.renderer.info.render.calls, items:document.querySelectorAll('#build-grid .build-item').length,
                  ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent],
                  rb:[document.getElementById('rightbar').scrollHeight,document.getElementById('rightbar').clientHeight,document.getElementById('rightbar').scrollWidth,document.getElementById('rightbar').clientWidth],
                  docScroll:document.scrollingElement.scrollWidth, inner:innerWidth}; }""")
        st = ini['stats']; fs = ini['fstats']
        rec('D02.preset_base', st['total'] == 14 and st['intact'] == 14 and st['damaged'] == 0 and st['cells'] == 29 and st['types'] == 14
            and ini['items'] == 14, f'stats {st["total"]}/{st["intact"]}/{st["damaged"]} cells={st["cells"]} types={st["types"]} items={ini["items"]}')
        rec('D02.fusion_preset', fs['total'] == 2 and fs['byState']['intact'] == 2
            and ini['pres'] == [{'type': 'fusion_titan', 'dc': 8, 'dr': 6}, {'type': 'fusion_ring', 'dc': 10, 'dr': 5}],
            f'fstats={fs} pres={ini["pres"]}')
        rec('D02.first_view_all_visible', not ini['off'], f'outside={ini["off"]}')
        rec('D02.occupancy_map_consistent', not ini['con'], f'bad={ini["con"][:4]}')
        rec('D02.ro_stats_text', ini['ro'][0] == '14 · 29 CELLS' and ini['ro'][1] == '14 INTACT · 0 DMG', f'{ini["ro"]}')
        rec('D02.draw_calls', 1 <= ini['calls'] <= 4, f'calls={ini["calls"]}')
        rb = ini['rb']
        rec('D02.rightbar_no_overflow', rb[0] <= rb[1] + 2 and rb[2] <= rb[3] + 2 and ini['docScroll'] <= ini['inner'],
            f'rb h={rb[0]}/{rb[1]} w={rb[2]}/{rb[3]} docScroll={ini["docScroll"]} inner={ini["inner"]}')

        # ---- D03 悬停泰坦 / 环 / 移出 ----
        def hover_point(ty):
            return E("""(ty) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type===ty); const s=B.screenOf(b);
              const sp=B.sprites[b.type+'_'+b.state]; const W=sp.atlasRect[2],H=sp.atlasRect[3];
              return {x:s.x+sp.anchor[0]/W*s.w, y:s.y+sp.anchor[1]/H*s.h, nameZh:b.nameZh, state:b.state, size:b.size, col:b.col,row:b.row}; }""", ty)

        def read_card():
            return E("""() => ({bld:document.getElementById('r-bld').textContent, st:document.getElementById('r-bldstate').textContent,
                fp:document.getElementById('r-bldfp').textContent})""")

        hp = hover_point('fusion_titan')
        pg.mouse.move(hp['x'], hp['y'])
        titan_card = None
        for _ in range(14):
            time.sleep(0.15)
            titan_card = read_card()
            if '泰坦' in titan_card['bld']:
                break
        rec('D03.hover_titan', '聚变' in titan_card['bld'] and '泰坦' in titan_card['bld'] and 'INTACT' in titan_card['st']
            and '2×2' in titan_card['fp'], f'{titan_card}')

        hp = hover_point('fusion_ring')
        pg.mouse.move(hp['x'], hp['y'])
        ring_card = None
        for _ in range(14):
            time.sleep(0.15)
            ring_card = read_card()
            if '环' in ring_card['bld']:
                break
        rec('D03.hover_ring', '聚变' in ring_card['bld'] and '环' in ring_card['bld'] and 'INTACT' in ring_card['st']
            and '1×1' in ring_card['fp'], f'{ring_card}')

        neutral()
        empty = None
        for _ in range(14):
            time.sleep(0.15)
            empty = read_card()
            if empty['bld'] == '--':
                break
        rec('D03.hover_empty_restores', empty['bld'] == '--', f'{empty}')

        # ---- D04 多级损坏 API ----
        dmg = E("""() => { const B=window.__BUILDINGS, F=window.__FUSION; const titan=B.buildings.find(x=>x.type==='fusion_titan'); const ring=B.buildings.find(x=>x.type==='fusion_ring');
          const r1=F.setBuildingDamage(titan.uid,'damaged_l1'); const s1=B.spriteId(titan.type,titan.state,titan.accent);
          const card1=(()=>{const b=document.getElementById('r-bldstate').textContent;return b;})();
          const r2=F.setBuildingDamage(titan.uid,'damaged_l2'); const s2=B.spriteId(titan.type,titan.state,titan.accent);
          const r3=F.setBuildingDamage(titan.uid,'damaged'); const s3=B.spriteId(titan.type,titan.state,titan.accent);
          const badUid=F.setBuildingDamage('nope-uid','damaged');
          const nonFusion=B.buildings.find(x=>!x.type.startsWith('fusion')); const badType=F.setBuildingDamage(nonFusion.uid,'damaged');
          const allL2=F.setFusionDamage('damaged_l2');
          const fusAfter=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          const allIntact=F.setFusionDamage('intact');
          const fusRestored=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          const ringIds=['intact','damaged_l1','damaged_l2','damaged'].map(st=>B.spriteId('fusion_ring',st,'blue'));
          return {titanUid:titan.uid, ringUid:ring.uid, r1,s1,r2,s2,r3,s3,badUid,badType,allL2,fusAfter,allIntact,fusRestored,ringIds}; }""")
        rec('D04.damage_api_levels', dmg['r1'] and dmg['r2'] and dmg['r3'] and dmg['s1'] == 'fusion_titan_damaged_l1'
            and dmg['s2'] == 'fusion_titan_damaged_l2' and dmg['s3'] == 'fusion_titan_damaged',
            f"s1={dmg['s1']} s2={dmg['s2']} s3={dmg['s3']}")
        rec('D04.damage_api_illegal', dmg['badUid'] is False and dmg['badType'] is False,
            f"badUid={dmg['badUid']} badType(non-fusion)={dmg['badType']}")
        rec('D04.set_fusion_damage', dmg['allL2'] == 2 and all(x['state'] == 'damaged_l2' for x in dmg['fusAfter'])
            and dmg['allIntact'] == 2 and all(x['state'] == 'intact' for x in dmg['fusRestored']),
            f"afterL2={dmg['fusAfter']} restored={dmg['fusRestored']}")
        rec('D04.ring_sprite_ids', dmg['ringIds'] == ['fusion_ring_intact', 'fusion_ring_damaged_l1', 'fusion_ring_damaged_l2', 'fusion_ring_damaged'],
            f"{dmg['ringIds']}")

        # 悬停 L1 泰坦卡片（D04 流程里在 l1 状态读一次状态行）
        E("""() => { const B=window.__BUILDINGS, F=window.__FUSION; const t=B.buildings.find(x=>x.type==='fusion_titan'); F.setBuildingDamage(t.uid,'damaged_l1'); return true; }""")
        hp = hover_point('fusion_titan')
        pg.mouse.move(hp['x'], hp['y']); time.sleep(0.5)
        card = read_card()
        rec('D04.hover_damaged_card', 'DAMAGED_L1' in card['st'] and '受损' in card['st'], f'{card}')
        E("""() => { window.__FUSION.setFusionDamage('intact'); return true; }""")

        # ---- D05 STATE 全量切换 ----
        pg.click('#btn-state'); time.sleep(0.65)
        ds = E("""() => { const B=window.__BUILDINGS; const samp=B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>[b.type,b.state,B.spriteId(b.type,b.state,b.accent)]);
          return {stats:B.stats(), btn:document.getElementById('btn-state').textContent, samp, ro:document.getElementById('ro-bldstates').textContent}; }""")
        rec('D05.state_all_damaged', ds['stats']['damaged'] == 14 and ds['stats']['intact'] == 0
            and all(x[1] == 'damaged' and x[2].endswith('_damaged') for x in ds['samp']) and ds['ro'] == '0 INTACT · 14 DMG',
            f"damaged={ds['stats']['damaged']}/14 fusion={ds['samp']} ro={ds['ro']}")
        pg.click('#btn-state'); time.sleep(0.65)
        di = E("""() => { const B=window.__BUILDINGS; return {stats:B.stats(), btn:document.getElementById('btn-state').textContent,
          samp:B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>B.spriteId(b.type,b.state,b.accent))}; }""")
        rec('D05.state_back_to_intact', di['stats']['intact'] == 14 and di['stats']['damaged'] == 0
            and all(s.endswith('_intact') for s in di['samp']), f"{di['stats']} samp={di['samp']}")

        # ---- D06 放置 2×2 泰坦：蓝图 / 幽灵 / 点击 / OCCUPIED ----
        pg.click('#build-grid .build-item[data-type="fusion_titan"]'); time.sleep(0.35)
        bm = E("() => ({mode: window.__BUILDINGS.buildMode, active: document.querySelectorAll('#build-grid .build-item.active').length})")
        rec('D06.build_item_selected', bm['mode'] and bm['mode'].get('type') == 'fusion_titan' and bm['active'] == 1, f'{bm}')
        spot = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=40;r<160;r++) for(let c=80;c<180;c++){ if(!B.canPlaceAt('fusion_titan',c,r).ok) continue; const p=B.tileToScreen(c,r);
            if(p.x<rect.left+80||p.x>rect.right-160||p.y<rect.top+120||p.y>rect.bottom-110) continue;
            const s=B.screenOf({type:'fusion_titan',state:'intact',accent:'blue',col:c,row:r,level:0,size:[2,2]}); let clash=false;
            for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out[0]||null; }""")
        if not spot:
            rec('D06.ghost_and_blueprint', False, 'no legal free 2x2 spot found in view'); spot = {'c': 115, 'r': 103, 'x': 520, 'y': 470}
        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.55)
        g = E("""() => ({ghost: window.__BUILDINGS.ghostState, ghostCount: window.__BUILDINGS.ghostMesh.count, bp: window.__BUILDINGS.bpMesh.visible,
             calls: window.__TACTICAL.renderer.info.render.calls, tgt: document.getElementById('r-bld').textContent,
             st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent})""")
        rec('D06.ghost_and_blueprint', bool(g['ghost']) and g['ghost']['ok'] and g['ghost']['col'] == spot['c'] and g['ghost']['row'] == spot['r']
            and g['ghost']['spriteId'] == 'fusion_titan_intact' and g['ghostCount'] == 1 and g['bp'] and 'OK' in g['st'] and 'BLUEPRINT' in g['st']
            and f'2×2 @ {spot["c"]},{spot["r"]}' in g['fp'] and '泰坦' in g['tgt'],
            f"ghost={g['ghost']} bp={g['bp']} tgt={g['tgt']}|{g['st']}|{g['fp']}")
        rec('D06.build_mode_draw_calls', 1 <= g['calls'] <= 9, f'calls={g["calls"]}')

        n_before = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.55)
        pl = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const b=B.buildings[B.buildings.length-1]; const cells=[];
          for(let dr=0;dr<2;dr++) for(let dc=0;dc<2;dc++){ const h=B.getBuildingAtCell(b.col+dc,b.row+dr); cells.push({c:b.col+dc,r:b.row+dr,uid:h?h.uid:null}); }
          return {n:B.buildings.length, b, cells, stats:B.stats(), fstats:window.__FUSION.stats(), mode:B.buildMode,
                  ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent]}; }""")
        rec('D06.click_places_2x2', pl['n'] == n_before + 1 and pl['b']['type'] == 'fusion_titan' and pl['b']['col'] == spot['c']
            and pl['b']['row'] == spot['r'] and pl['b']['state'] == 'intact' and pl['b']['size'] == [2, 2]
            and pl['stats']['total'] == 15 and pl['stats']['cells'] == 33 and pl['fstats']['total'] == 3,
            f"n={pl['n']} last={[pl['b']['type'],pl['b']['col'],pl['b']['row'],pl['b']['size']]} stats={pl['stats']['total']}/{pl['stats']['cells']} fusion={pl['fstats']['total']}")
        allc = all(c['uid'] == pl['b']['uid'] for c in pl['cells'])
        rec('D06.placed_footprint_map_data', allc and pl['ro'][0] == '15 · 33 CELLS' and pl['ro'][1] == '15 INTACT · 0 DMG',
            f'cells={pl["cells"]} ro={pl["ro"]}')

        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.55)
        occ = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent})")
        n_before2 = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.45)
        n_after2 = E("() => ({n: window.__BUILDINGS.buildings.length, status: document.getElementById('ro-status').textContent})")
        rec('D06.occupied_blocks_reclick', occ['ghost'] and (not occ['ghost']['ok']) and occ['ghost']['reason'] == 'OCCUPIED'
            and 'OCCUPIED' in occ['st'] and n_after2['n'] == n_before2 and 'OCCUPIED' in n_after2['status'],
            f"ghost={occ['ghost']} st={occ['st']} status={n_after2['status']} click {n_before2}->{n_after2['n']}")

        pg.keyboard.press('Escape'); time.sleep(0.4)
        esc = E("() => ({mode: window.__BUILDINGS.buildMode, ghostCount: window.__BUILDINGS.ghostMesh.count, bp: window.__BUILDINGS.bpMesh.visible})")
        rec('D06.esc_cancels_build_mode', esc['mode'] is None and esc['ghostCount'] == 0 and (not esc['bp']), f'{esc}')

        # ---- D07 非法地形拦截 ----
        reasons = E("""() => { const B=window.__BUILDINGS; const seen={}; for(let r=0;r<192;r++) for(let c=0;c<256;c++){ const res=B.canPlaceAt('fusion_ring',c,r);
          if(!res.ok && !seen[res.reason]) seen[res.reason]=[c,r]; }
          const out=B.canPlaceAt('fusion_ring',255,192);
          const w=seen['WATER']; const waterPlace=w?B.place('fusion_ring',w[0],w[1]):null;
          const occ=B.buildings.find(x=>x.type==='fusion_ring'); const occPlace=occ?B.place('fusion_ring',occ.col,occ.row):null;
          return {seen, out:out.reason, waterPlace:waterPlace&&waterPlace.uid, occPlace:occPlace&&occPlace.uid}; }""")
        need_r = {'WATER', 'ROAD', 'SLOPE'}
        rec('D07.legality_reasons', need_r <= set(reasons['seen'].keys()) and reasons['out'] == 'OUT OF MAP'
            and reasons['waterPlace'] is None and reasons['occPlace'] is None,
            f"reasons={ {k: reasons['seen'][k] for k in sorted(reasons['seen'])} } out={reasons['out']}")
        # 进入聚变·环放置模式，再找视野内道路格
        pg.click('#build-grid .build-item[data-type="fusion_ring"]'); time.sleep(0.35)
        road = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
          for(let r=60;r<140;r++) for(let c=100;c<160;c++){ if(!B.canPlaceAt('fusion_ring',c,r).ok && B.canPlaceAt('fusion_ring',c,r).reason==='ROAD'){
            const p=B.tileToScreen(c,r); if(p.x>rect.left+60&&p.x<rect.right-60&&p.y>rect.top+80&&p.y<rect.bottom-60) return {c,r,x:p.x,y:p.y}; } } return null; }""")
        if road:
            pg.mouse.move(road['x'], road['y']); time.sleep(0.55)
            rg = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent})")
            n0 = E("() => window.__BUILDINGS.buildings.length")
            pg.mouse.click(road['x'], road['y']); time.sleep(0.45)
            n1 = E("() => ({n: window.__BUILDINGS.buildings.length, status: document.getElementById('ro-status').textContent})")
            rec('D07.road_hover_blocked_no_place', rg['ghost'] and (not rg['ghost']['ok']) and rg['ghost']['reason'] == 'ROAD'
                and 'BLOCKED · ROAD' in rg['st'] and n1['n'] == n0 and 'ROAD' in n1['status'],
                f"ghost={rg['ghost']} st={rg['st']} click {n0}->{n1['n']} status={n1['status']}")
        else:
            rec('D07.road_hover_blocked_no_place', False, 'no road tile in view')

        # ---- D08 1×1 环放置/拆除 + 2×2 泰坦 API 放置/拆除 ----
        bm0 = E("() => window.__BUILDINGS.buildMode && window.__BUILDINGS.buildMode.type")
        if bm0 != 'fusion_ring':
            pg.click('#build-grid .build-item[data-type="fusion_ring"]'); time.sleep(0.35)
        cands = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=50;r<150;r++) for(let c=85;c<170;c++){ if(!B.canPlaceAt('fusion_ring',c,r).ok) continue; const p=B.tileToScreen(c,r);
            if(p.x<rect.left+60||p.x>rect.right-60||p.y<rect.top+100||p.y>rect.bottom-90) continue;
            const s=B.screenOf({type:'fusion_ring',state:'intact',accent:'blue',col:c,row:r,level:0,size:[1,1]}); let clash=false;
            for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out; }""")
        n0 = E("() => window.__BUILDINGS.buildings.length")
        f0 = E("() => window.__FUSION.stats().total")
        chosen = None
        debug_ghosts = []
        if cands:
            for c in cands[:8]:
                pg.mouse.move(c['x'], c['y']); time.sleep(0.3)
                g = E("() => window.__BUILDINGS.ghostState")
                debug_ghosts.append(g and {'c': c['c'], 'r': c['r'], 'ok': g['ok'], 'reason': g['reason']})
                if g and g['ok']:
                    chosen = c
                    break
        if chosen:
            pg.mouse.click(chosen['x'], chosen['y']); time.sleep(0.55)
        pr = E("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, last:[b.type,b.col,b.row,b.state],
          ftotal:window.__FUSION.stats().total, uid:b.uid}; }""")
        rec('D08.place_ring_1x1', bool(chosen) and pr['n'] == n0 + 1 and pr['last'][0] == 'fusion_ring' and pr['ftotal'] == f0 + 1,
            f"chosen={chosen} ghosts={debug_ghosts[:4]} n={pr['n']} last={pr['last']} fusion={pr['ftotal']}")
        # 右键拆除该环。鼠标放置后放置模式会保留（可连续放置），先退出放置模式，
        # 否则右键 contextmenu 只会 cancelBuildMode（BLUEPRINT CANCELLED）。
        E("() => window.__BUILDINGS.cancelBuildMode()")
        time.sleep(0.2)
        rp = E("""(uid) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.uid===uid); const s=B.screenOf(b);
          const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; return {x:s.x+sp.anchor[0]/sp.atlasRect[2]*s.w, y:s.y+sp.anchor[1]/sp.atlasRect[3]*s.h, uid:b.uid}; }""", pr['uid'])
        pg.mouse.move(rp['x'], rp['y']); time.sleep(0.35)
        pg.mouse.click(rp['x'], rp['y'], button='right'); time.sleep(0.55)
        rm = E("""(uid) => { const B=window.__BUILDINGS; return {n:B.buildings.length, exists:!!B.buildings.find(x=>x.uid===uid),
          ftotal:window.__FUSION.stats().total, status:document.getElementById('ro-status').textContent}; }""", rp['uid'])
        rec('D08.right_click_demolishes_ring', rm['n'] == n0 and (not rm['exists']) and rm['ftotal'] == f0, f'{rm}')

        # API 放一座 2×2 泰坦 → demolishAt 拆除
        t2 = E("""() => { const B=window.__BUILDINGS; for(let r=50;r<150;r++) for(let c=85;c<170;c++){ if(B.canPlaceAt('fusion_titan',c,r).ok){ const b=B.place('fusion_titan',c,r); return {uid:b.uid, col:b.col, row:b.row}; } } return null; }""")
        if t2:
            dem = E("""(t) => { const B=window.__BUILDINGS; const ok=B.demolishAt(t.col,t.row); const gone=!B.buildings.find(x=>x.uid===t.uid); return {ok, gone, n:B.buildings.length}; }""", t2)
            rec('D08.api_place_titan_demolish', dem['ok'] and dem['gone'], f'{dem}')
        else:
            rec('D08.api_place_titan_demolish', False, 'no legal 2x2 spot for API titan')

        pg.click('#btn-reset'); time.sleep(0.7)
        rb = E("() => ({n: window.__BUILDINGS.buildings.length, stats: window.__BUILDINGS.stats(), fstats: window.__FUSION.stats(), ro: document.getElementById('ro-buildings').textContent})")
        rec('D08.reset_base_restores', rb['n'] == 14 and rb['stats']['total'] == 14 and rb['stats']['intact'] == 14 and rb['stats']['cells'] == 29
            and rb['fstats']['total'] == 2 and rb['fstats']['byState']['intact'] == 2 and rb['ro'] == '14 · 29 CELLS',
            f"{rb['stats']} fusion={rb['fstats']} ro={rb['ro']}")

        # ---- D09 缩放拾取 ----
        zp = E("""() => { const B=window.__BUILDINGS; const titan=B.buildings.find(x=>x.type==='fusion_titan'); const ring=B.buildings.find(x=>x.type==='fusion_ring');
          function pt(b){const s=B.screenOf(b);const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)];const W=sp.atlasRect[2],H=sp.atlasRect[3];return {x:s.x+sp.anchor[0]/W*s.w,y:s.y+sp.anchor[1]/H*s.h};}
          const res={};
          for(const z of [0.7,1.0,1.4]){ B.setZoom(z); const pT=pt(titan),pR=pt(ring); const hitT=B.pickBuildingAt(pT.x,pT.y),hitR=B.pickBuildingAt(pR.x,pR.y); res[String(z)]={titan:hitT&&hitT.type, ring:hitR&&hitR.type}; }
          B.setZoom(1.0); return res; }""")
        zok = all(v['titan'] == 'fusion_titan' and v['ring'] == 'fusion_ring' for v in zp.values())
        rec('D09.zoom_pick', zok, f'{zp}')

        # ---- D10 损坏全局态下放置 ----
        d10 = E("""() => { const B=window.__BUILDINGS; B.setAllState('damaged');
          const spot=(()=>{for(let r=60;r<140;r++)for(let c=95;c<160;c++){if(B.canPlaceAt('fusion_ring',c,r).ok)return{c,r};}return null;})();
          const b=spot?B.place('fusion_ring',spot.c,spot.r):null;
          const after=b?{state:b.state,sid:B.spriteId(b.type,b.state,b.accent)}:null;
          B.restoreBase();
          const rest=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          return {spot,after,rest,stats:B.stats()}; }""")
        rec('D10.place_under_damaged_global', d10['after'] and d10['after']['state'] == 'damaged' and d10['after']['sid'] == 'fusion_ring_damaged'
            and all(x['state'] == 'intact' for x in d10['rest']) and d10['stats']['total'] == 14 and d10['stats']['cells'] == 29,
            f"after={d10['after']} rest={d10['rest']} stats={d10['stats']}")

        rec('D11.console_zero_errors_desktop', not msgs, f'errors={msgs[:3]}')
        browser.close()


def section_e():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        # ---- E. 手机 390×844 ----
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mg = ctx.new_page(); mmsg = []
        mg.on('console', lambda m: mmsg.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        mg.on('pageerror', lambda e: mmsg.append('pageerror: ' + str(e)[:400]))
        mg.goto(HTML_URL)
        mg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION", timeout=30000)
        time.sleep(1.2)
        ml = mg.evaluate("""() => { const de=document.documentElement, rb=document.getElementById('rightbar'), T=window.__TACTICAL;
          return {scrollW:de.scrollWidth, clientW:de.clientWidth, bodyW:document.body.scrollWidth, rbOx:getComputedStyle(rb).overflowX,
                  rb:[rb.scrollWidth,rb.clientWidth], items:document.querySelectorAll('#build-grid .build-item').length,
                  stats:window.__BUILDINGS.stats(), calls:T.renderer.info.render.calls}; }""")
        rec('E01.mobile_no_horizontal_overflow', ml['scrollW'] <= 390 and ml['bodyW'] <= 390 and (ml['rbOx'] == 'hidden' or ml['rb'][0] <= ml['rb'][1] + 4),
            f"doc {ml['scrollW']}/{ml['clientW']} body {ml['bodyW']} rbOx={ml['rbOx']} rb={ml['rb']}")
        rec('E02.mobile_initial', ml['items'] == 14 and ml['stats']['total'] == 14 and 1 <= ml['calls'] <= 9,
            f"items={ml['items']} stats={ml['stats']['total']} calls={ml['calls']}")
        mg.locator('#build-grid .build-item[data-type="fusion_ring"]').tap(); time.sleep(0.45)
        mmode = mg.evaluate("() => window.__BUILDINGS.buildMode")
        tgt = mg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); let best=null;
          for(let r=80;r<130;r++) for(let c=95;c<155;c++){ if(B.canPlaceAt('fusion_ring',c,r).ok){ const p=B.tileToScreen(c,r);
            if(p.x>rect.left+22&&p.x<rect.right-22&&p.y>rect.top+150&&p.y<rect.bottom-110){ const d=Math.abs(p.x-(rect.left+rect.width/2))+Math.abs(p.y-(rect.top+rect.height*0.42));
            if(!best||d<best.d) best={c,r,x:p.x,y:p.y,d}; } } } return best; }""")
        n0 = mg.evaluate("() => window.__BUILDINGS.buildings.length")
        if tgt:
            mg.touchscreen.tap(tgt['x'], tgt['y']); time.sleep(0.75)
        ma = mg.evaluate("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, mode:B.buildMode,
          last:[b.type,b.col,b.row], ro:document.getElementById('ro-buildings').textContent, ftotal:window.__FUSION.stats().total, stats:B.stats()}; }""")
        rec('E03.mobile_touch_place', bool(mmode) and mmode.get('type') == 'fusion_ring' and bool(tgt) and ma['n'] == n0 + 1
            and ma['mode'] is None and ma['last'] == ['fusion_ring', tgt['c'], tgt['r']] and ma['ftotal'] == 3 and ma['stats']['cells'] == 30,
            f"tap={tgt} mode={mmode} -> n={ma['n']} last={ma['last']} mode_after={ma['mode']} ro={ma['ro']} fusion={ma['ftotal']}")
        rec('E04.console_zero_errors_mobile', not mmsg, f'errors={mmsg[:3]}')
        browser.close()


def section_f():
    shots = OrderedDict([
        ('demo_fusion_base', (1440, 820)), ('demo_fusion_showcase', (1440, 820)),
        ('demo_fusion_damaged', (1440, 820)), ('demo_fusion_levels', (1440, 820)),
        ('demo_fusion_place', (1440, 820)), ('demo_fusion_mobile', (780, 1688)),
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
    cp = os.path.join(ROOT, 'shots', 'fusion_source_compare.png')
    if not os.path.isfile(cp):
        bad.append(('fusion_source_compare', 'missing'))
    else:
        cim = Image.open(cp).convert('RGB')
        if cim.width != 1000 or cim.height <= 400:
            bad.append(('fusion_source_compare', cim.size, '1000 x >400'))
        md5s['fusion_source_compare'] = md5(cp)
    rec('F.screenshots_valid', not bad and len(set(md5s.values())) == len(shots) + 1,
        f'bad={bad} unique_md5={len(set(md5s.values()))}/{len(shots)+1}')


def main():
    phase = os.environ.get('FUSION_VERIFY_PHASE', 'all').lower()
    out('=== TACTICAL GRID // FUSION v1 — final verify ===')
    out('time:', time.strftime('%Y-%m-%d %H:%M:%S'), 'phase:', phase)
    if phase in ('all', 'desktop'):
        section_a()
        section_b()
        section_c()
        section_d()
        section_f()
        save_results()
    if phase in ('all', 'mobile'):
        section_e()
        save_results()
    passed, failed = save_results()
    out(f'\n=== final verify fusion v1: {passed}/{len(results)} passed ===')
    if failed:
        out('FAILED:', failed)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
