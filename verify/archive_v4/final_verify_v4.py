#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4 全量回归（v3 的 74 项等效断言全部保留 + v4 覆雪/积水状态/覆雪物件新断言）：
  A. 离线断言（offline_check_v4.main：44 项）
  B. 干净副本复现（gen_terrain_atlas.py + build_demo_html.py 逐字节一致）
  C. HTML 内嵌一致性 + README/JSON/产物一致性
  D. 无头浏览器桌面 + 手机全量测试
结果写 final_verify_v4_results.json；全过退出码 0。
"""
import os, sys, json, time, math, shutil, subprocess, hashlib, base64, re
from collections import OrderedDict

ROOT = '/home/user/Doubao/chats/38461200079432194/terrain-sprites'
WORK = '/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/o_000DkqeTfPO'
V4T = WORK + '/v4test'
sys.path.insert(0, V4T)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # verify/ 自带 offline_check_v4.py，优先于工作副本
HTML = 'file://' + ROOT + '/tactical_grid_sprites.html'
PPU = 73.2; HS = 0.4082; COLS, ROWS = 256, 192
results = OrderedDict()


def rec(k, ok, detail=''):
    results[k] = {'pass': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + k + (' | ' + str(detail) if detail != '' else ''), flush=True)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# =====================================================================
# A. 离线断言
# =====================================================================
import offline_check_v4
off_results = offline_check_v4.main()
results.update(off_results)

# =====================================================================
# B. 干净副本复现
# =====================================================================
REPRO = WORK + '/repro_v4'
if os.path.exists(REPRO):
    shutil.rmtree(REPRO)
os.makedirs(REPRO + '/tools')
for fn in ('gen_terrain_atlas.py', 'demo_script.js', 'build_demo_html.py'):
    shutil.copy2(ROOT + '/tools/' + fn, REPRO + '/tools/' + fn)
shutil.copy2(ROOT + '/tactical_grid_original.html', REPRO + '/tactical_grid_original.html')
t0 = time.time()
r1 = subprocess.run([sys.executable, 'tools/gen_terrain_atlas.py'], cwd=REPRO, capture_output=True, text=True)
t1 = time.time()
r2 = subprocess.run([sys.executable, 'tools/build_demo_html.py'], cwd=REPRO, capture_output=True, text=True)
t2 = time.time()
same = {}
for rel in ('build/terrain_atlas.png', 'build/terrain_atlas.json', 'build/terrain_atlas_labeled.png',
            'build/terrain_map_preview.png', 'build/terrain_map_preview_2x.png', 'tactical_grid_sprites.html'):
    pa, pb = ROOT + '/' + rel, REPRO + '/' + rel
    same[rel] = os.path.exists(pb) and md5(pa) == md5(pb)
rec('repro_gen_and_build_byte_identical', r1.returncode == 0 and r2.returncode == 0 and all(same.values()),
    {'gen_sec': round(t1 - t0, 2), 'build_sec': round(t2 - t1, 2), 'same': same,
     'stderr': (r1.stderr or r2.stderr)[-300:]})

# =====================================================================
# C. HTML 内嵌 / README / JSON 一致性
# =====================================================================
J = json.load(open(ROOT + '/build/terrain_atlas.json', encoding='utf-8'))
html = open(ROOT + '/tactical_grid_sprites.html', encoding='utf-8').read()
atlas_b64 = base64.b64encode(open(ROOT + '/build/terrain_atlas.png', 'rb').read()).decode('ascii')
rec('html_embeds_current_atlas_png_base64', ('data:image/png;base64,' + atlas_b64) in html, len(atlas_b64))
index = {e['name']: [e['col'], e['row']] for e in J['sprites']}
mats = []
for m in J['materials']:
    sp = m.get('sprites', {})
    flat = sp.get('flat') or ([sp['any']] if 'any' in sp else [])
    mats.append({
        'key': m['key'], 'id': m['id'], 'name': m['name'], 'color': m['color'], 'walkable': m['walkable'],
        'elevatable': bool(m.get('elevatable', False)), 'flat': flat,
        'h': [sp.get('h1'), sp.get('h2'), sp.get('h3'), sp.get('h4'), sp.get('h5')],
        'slopes': ([sp['slopes']['sprites'][d][L] for d in ('N', 'E', 'S', 'W') for L in range(5)] if 'slopes' in sp else []),
      # v4：覆盖层精灵（覆雪 / 积水）
      'snowcover': ({'flat': sp['snowcover']['flat'], 'h': [sp['snowcover'].get(f'h{i}') for i in range(1, 6)]}
                    if 'snowcover' in sp else None),
      'pond': ({'s1': sp['pond']['s1'], 's2': sp['pond']['s2'], 's3': sp['pond']['s3']} if 'pond' in sp else None),
    })
demo_meta = {
    'index': index, 'materials': mats, 'objects': [o['name'] for o in J['objects']],
    'heightStep': J['heightStepWorld'], 'maxLevel': len(J['heightLevels']) - 1,
    'cols': J['columns'], 'rows': J['rows'], 'heightTint': J.get('heightTint'),
    'slopes': {'materials': J['slope']['materials'], 'dirs': J['slope']['dirs'], 'baseLevels': J['slope']['baseLevels']},
    'cover': {'snowMaterials': J['cover']['snow']['materials'], 'pondMaterials': J['cover']['pond']['materials'],
              'states': J['cover']['states'], 'snowObjectMap': J['cover']['snowObjects']['map'],
              'snowObjects': J['cover']['snowObjects']['sprites']},
}
rec('html_embeds_meta_matching_json', json.dumps(demo_meta, separators=(',', ':'), ensure_ascii=False) in html,
    {'index': len(index), 'mats': len(mats)})
rec('html_title_v4_and_build_090', '<title>TACTICAL GRID // TERRAIN v4</title>' in html and 'BUILD 0.9.0' in html
    and 'id="ro-slope"' in html and 'id="ro-cover"' in html and '8×26 · 206 SPR' in html and '128 × 288' in html and '0.41 u · LV 0–5' in html, None)
rec('html_no_stale_v3_headline', 'TERRAIN v3' not in html and 'BUILD 0.8.0' not in html and '8×18 · 137 SPR' not in html, None)

# README 一致性
readme = open(ROOT + '/README.md', encoding='utf-8').read()
# 期望的演示地图统计（下方浏览器实测后还会再断言一次）
README_FACTS = ['206', '1024×7488', '8×26', 'LV0..LV5', 'BUILD 0.9.0', 'slope_<MAT>_<dir>_b<L>', 'SNOW', '4.0.0',
                '30,285', '5,579', '6,041', '2,527', '1,888', '1,854', '978',
                '30,967', '7,323', '4,781', '3,404', '1,976', '701', '1,755', '9,614', '567', '548', '341', '232', '67',
                'snowcover_<MAT>_f0..f3', 'snowcover_<MAT>_h1..h5', 'pond_<MAT>_s<1|2|3>_f0..f3',
                'pine_snow_s', 'pine_snow_m', 'pine_snow_l', 'bush_snow_a', 'boulder_snow_a', 'boulder_snow_b',
                'MAP.cover', 'MAP.pond', 'setCover', 'setPond', 'coverValidAt', 'pondValidAt', 'cellForTile',
                '2,092', '1,524', '820', '350',
                'demo_slope.png', 'demo_hover.png', 'demo_highland.png', 'demo_center.png', 'demo_junction.png', 'demo_coast.png',
                'demo_forest.png', 'demo_snowcover.png', 'demo_pond.png']
rec('README_has_v4_facts', all(f in readme for f in README_FACTS), [f for f in README_FACTS if f not in readme])
rec('README_has_no_stale_v2_or_v3_headline', ('TERRAIN SPRITES v2' not in readme) and ('8×8 · 60 SPR' not in readme)
    and ('TERRAIN v3' not in readme) and ('1024×5184' not in readme) and ('8×18' not in readme), None)

# =====================================================================
# D. 浏览器
# =====================================================================
from playwright.sync_api import sync_playwright


def norm(v):
    l = math.sqrt(sum(x * x for x in v)); return tuple(x / l for x in v)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


DIST = 100; PITCH = math.radians(30); YAW = math.radians(45)
N = norm((DIST * math.cos(PITCH) * math.sin(YAW), DIST * math.sin(PITCH), DIST * math.cos(PITCH) * math.cos(YAW)))
R = norm(cross((0, 1, 0), N)); U = cross(N, R)


def wallX(d, L, z):
    c = HS * (L + 0.5)
    return {1: c - HS * z, 2: HS * (L + 1), 3: c + HS * z, 4: HS * L}[d]


def wallZ(d, L, x):
    c = HS * (L + 0.5)
    return {1: HS * L, 2: c + HS * x, 3: HS * (L + 1), 4: c - HS * x}[d]


def ground_truth(px, py, rect, pan, lvl, slp):
    """解析射线：顶面（水平/斜面）+ 朝前两面峭壁，取最小 t；返回 (best, tie)。"""
    cx = rect['x'] + rect['width'] / 2; cy = rect['y'] + rect['height'] / 2
    sx = (px - cx) / PPU; sy = -(py - cy) / PPU; p0 = (pan[0], 0, pan[1])
    o = [p0[i] + R[i] * sx + U[i] * sy + N[i] * 50 for i in range(3)]
    d = [-N[i] for i in range(3)]
    t0 = -o[1] / d[1]; gx = o[0] + d[0] * t0; gz = o[2] + d[2] * t0
    gc = int(math.floor(gx + 128)); gr = int(math.floor(gz + 96))
    best = None; bt = 1e9; tie = False
    for r in range(max(0, gr - 4), min(ROWS, gr + 5)):
        for c in range(max(0, gc - 4), min(COLS, gc + 5)):
            i = r * COLS + c; L = lvl[i]; sd = slp[i]; cxw = c + 0.5 - 128; czw = r + 0.5 - 96
            if sd:
                bx, bz = {1: (0, -HS), 2: (HS, 0), 3: (0, HS), 4: (-HS, 0)}[sd]
                C = HS * (L + 0.5); den = d[1] - bx * d[0] - bz * d[2]
                if abs(den) > 1e-12:
                    t = (C - o[1] + bx * (o[0] - cxw) + bz * (o[2] - czw)) / den
                    if t > 0:
                        x = o[0] + d[0] * t - cxw; z = o[2] + d[2] * t - czw
                        if abs(x) <= 0.5 + 1e-9 and abs(z) <= 0.5 + 1e-9:
                            if t < bt - 1e-7: bt = t; best = (c, r); tie = False
                            elif abs(t - bt) <= 1e-7: tie = True
            else:
                top = L * HS; t = (top - o[1]) / d[1]
                if t > 0:
                    x = o[0] + d[0] * t - cxw; z = o[2] + d[2] * t - czw
                    if abs(x) <= 0.5 + 1e-9 and abs(z) <= 0.5 + 1e-9:
                        if t < bt - 1e-7: bt = t; best = (c, r); tie = False
                        elif abs(t - bt) <= 1e-7: tie = True
            if L > 0 or sd:
                if abs(d[0]) > 1e-9:
                    t = (cxw + 0.5 - o[0]) / d[0]
                    if t > 0:
                        y = o[1] + d[1] * t; z = o[2] + d[2] * t - czw
                        ht = wallX(sd, L, z) if sd else L * HS
                        if -1e-9 <= y <= ht + 1e-9 and -0.5 - 1e-9 <= z <= 0.5 + 1e-9:
                            if t < bt - 1e-7: bt = t; best = (c, r); tie = False
                            elif abs(t - bt) <= 1e-7: tie = True
                if abs(d[2]) > 1e-9:
                    t = (czw + 0.5 - o[2]) / d[2]
                    if t > 0:
                        y = o[1] + d[1] * t; x = o[0] + d[0] * t - cxw
                        ht = wallZ(sd, L, x) if sd else L * HS
                        if -1e-9 <= y <= ht + 1e-9 and -0.5 - 1e-9 <= x <= 0.5 + 1e-9:
                            if t < bt - 1e-7: bt = t; best = (c, r); tie = False
                            elif abs(t - bt) <= 1e-7: tie = True
    return best, tie


EXP_MC = {'1': 30285, '2': 5579, '3': 6041, '4': 978, '5': 1888, '6': 1854, '7': 2527}
EXP_LC = {'0': 30967, '1': 7323, '2': 4781, '3': 3404, '4': 1976, '5': 701}
EXP_SL = 1755; EXP_SLL = {'0': 567, '1': 548, '2': 341, '3': 232, '4': 67}
EXP_OBJ = 9614; EXP_WATER = 5579

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/local/bin/chromium',
                          args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 1440, 'height': 820}, device_scale_factor=1)
    errs = []; cerr = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:400]))
    pg.on('console', lambda m: cerr.append(m.text[:300]) if m.type == 'error' else None)
    pg.goto(HTML)
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__TACTICAL.MAP.objects.length>0", timeout=40000)
    time.sleep(2.2)
    rect = pg.evaluate("() => { const r=window.__TACTICAL.renderer.domElement.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height}; }")
    pg.mouse.move(60, 520); time.sleep(0.3)   # 停在左侧面板上（不悬停画布 → 无悬停框，draw call=2）

    # ---------- 1. 初始统计 / 界面 ----------
    st = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP; const mc={},lc={},sll={},sm={},oc={}; let sc=0;
      for(let i=0;i<M.mat.length;i++){ mc[M.mat[i]]=(mc[M.mat[i]]||0)+1; lc[M.lvl[i]]=(lc[M.lvl[i]]||0)+1; }
      for(let i=0;i<M.slope.length;i++){ if(M.slope[i]){ sc++; sll[M.lvl[i]]=(sll[M.lvl[i]]||0)+1; sm[M.mat[i]]=(sm[M.mat[i]]||0)+1; } }
      const objs=T.objects; objs.forEach(o=>{ oc[o.name]=(oc[o.name]||0)+1; });
      const kv=[...document.querySelectorAll('.kv')].map(e=>e.textContent.replace(/\\s+/g,' ').trim());
      const legend=[...document.querySelectorAll('#type-list .type-row')].map(r=>r.querySelector('.tname').textContent+'#'+r.querySelector('.tid').textContent.replace('#',''));
      return {mc,lc,slope:sc,sll,sm,objs:objs.length,objNames:oc,water:T.waterInstances.length,
              calls:T.renderer.info.render.calls,tris:T.renderer.info.render.triangles,
              status:document.getElementById('ro-status').textContent, slopeRow:document.getElementById('ro-slope').textContent,
              title:document.title, ver:(document.querySelector('.ver')||{}).textContent||'',
              legend, typeCount:document.getElementById('type-count').textContent, body:document.body.className,
              kv, hasSlopeArr: M.slope instanceof Uint8Array && M.slope.length===49152,
              hasSetSlope: typeof T.setSlope==='function', hasValid: typeof T.slopeValidAt==='function',
              coverRow:document.getElementById('ro-cover').textContent,
              hasCoverArr: M.cover instanceof Uint8Array && M.cover.length===49152,
              hasPondArr: M.pond instanceof Uint8Array && M.pond.length===49152,
              hasCoverFns: typeof T.setCover==='function' && typeof T.coverValidAt==='function' && typeof T.coverCounts==='function',
              hasPondFns: typeof T.setPond==='function' && typeof T.pondValidAt==='function' && Array.isArray(T.POND_CN) && T.POND_CN.length===4,
              hasMM: Array.isArray(T.MM_COVER_SNOW) && Array.isArray(T.MM_POND_WATER) && Array.isArray(T.MM_POND_MIX) && typeof T.mmLerp==='function',
              hasObjMap: !!T.SNOW_OBJ_MAP && Object.keys(T.SNOW_OBJ_MAP).length===6 }; }""")
    rec('initial_map_stats_match_README',
        st['mc'] == EXP_MC and st['lc'] == EXP_LC and st['slope'] == EXP_SL and st['sll'] == EXP_SLL and st['objs'] == EXP_OBJ and st['water'] == EXP_WATER,
        {'mat': st['mc'], 'lvl': st['lc'], 'slope': st['slope'], 'slopeLvl': st['sll'], 'slopeMat': st['sm'], 'objects': st['objs'], 'water': st['water']})
    lvlpct = {k: round(v / 491.52, 2) for k, v in st['lc'].items()}
    rec('level_distribution_in_design_ranges',
        (1.0 <= lvlpct['5'] <= 2.0) and (3.0 <= lvlpct['4'] <= 5.0) and (6.0 <= lvlpct['3'] <= 8.0)
        and (8.5 <= lvlpct['2'] <= 12.0) and (13.0 <= lvlpct['1'] <= 17.0),
        {'pct': lvlpct, 'slopeMat': st['sm']})
    rec('drawcalls_2_and_triangles_117532', st['calls'] == 2 and st['tris'] == 117532, {'calls': st['calls'], 'tris': st['tris']})
    rec('atlas_online_and_legend_11_with_snow_pond',
        st['status'] == 'ATLAS ONLINE' and st['typeCount'] == '11'
        and st['legend'] == ['草地#1', '水域#2', '岩石#3', '道路#4', '沙地#5', '泥土#6', '雪地#7', '覆雪#S', '潮湿#P1', '浅积水#P2', '积水#P3'],
        {'legend': st['legend'], 'typeCount': st['typeCount']})
    rec('fui_v4_title_build_slope_row_cover_row_kv',
        st['title'] == 'TACTICAL GRID // TERRAIN v4' and 'BUILD 0.9.0' in st['ver'] and st['slopeRow'] == '1755 TILES'
        and st['coverRow'] == '覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350'
        and any(('ATLAS' in k and '8×26 · 206 SPR' in k) for k in st['kv']) and any(('SPRITE CELL' in k and '128 × 288' in k) for k in st['kv'])
        and any(('HEIGHT STEP' in k and '0.41 u · LV 0–5' in k) for k in st['kv']) and any(('SLOPE' in k and '1755 TILES' in k) for k in st['kv'])
        and any(('COVER' in k and '覆雪 2092' in k and '积水 350' in k) for k in st['kv']),
        {'ver': st['ver'], 'slopeRow': st['slopeRow'], 'coverRow': st['coverRow']})
    rec('desktop_no_mobile_class', st['body'] == '', st['body'])
    rec('tactical_api_v4_exports',
        st['hasSlopeArr'] and st['hasSetSlope'] and st['hasValid'] and st['hasCoverArr'] and st['hasPondArr']
        and st['hasCoverFns'] and st['hasPondFns'] and st['hasMM'] and st['hasObjMap'], None)
    obj_names_expected = {'oak_s': 714, 'oak_a': 1354, 'oak_b': 1187, 'pine_s': 1405, 'pine_m': 1916, 'pine_l': 1184,
                          'bush_a': 688, 'bush_b': 526, 'pebbles': 267, 'boulder_a': 131, 'boulder_b': 132,
                          'pine_snow_s': 13, 'pine_snow_m': 13, 'pine_snow_l': 1, 'bush_snow_a': 7,
                          'boulder_snow_a': 37, 'boulder_snow_b': 39}
    rec('object_names_match_README_17_with_snow_variants', st['objNames'] == obj_names_expected, st['objNames'])

    # ---------- 2. 全图逐格精灵映射一致性 ----------
    cons = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT; const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R; const idx=(c,r)=>r*C+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const DIRS=['N','E','S','W'], KEY={1:'GRASS',3:'ROCK',7:'SNOW'}, CVK={1:1,3:1,6:1}, PDK={1:1,6:1,5:1};
      const fringe=(c,r,m,L)=>{ const diff=(mc,mr)=>{ if(!inB(mc,mr)) return false; const j=idx(mc,mr); return M.mat[j]!==m||M.lvl[j]!==L; }; return (diff(c,r-1)?1:0)|(diff(c-1,r)?2:0); };
      const exp=(c,r)=>{ const i=idx(c,r), m=M.mat[i], L=M.lvl[i], sd=M.slope[i];
        if(m===MAT.VOID) return 'void';
        if(m===MAT.WATER) return 'water_';
        if(m===MAT.ROAD){ const isR=(cc,rr)=>inB(cc,rr)&&M.mat[idx(cc,rr)]===MAT.ROAD; return 'road_'+((isR(c,r-1)?1:0)|(isR(c+1,r)?2:0)|(isR(c,r+1)?4:0)|(isR(c-1,r)?8:0)); }
        const key={1:'grass',3:'rock',5:'sand',6:'dirt',7:'snow'}[m];
        if(sd && KEY[m] && L<5) return 'slope_'+KEY[m]+'_'+DIRS[sd-1]+'_b'+L;
        if(L===0){ const f=fringe(c,r,m,L); const pv=M.pond[i];
          if(pv>0 && PDK[m] && T.SPR['pond_'+key+'_s'+pv+'_f'+f]!==undefined) return 'pond_'+key+'_s'+pv+'_f'+f;
          if(M.cover[i]===1 && CVK[m] && T.SPR['snowcover_'+key+'_f'+f]!==undefined) return 'snowcover_'+key+'_f'+f;
          return key+'_f'+f; }
        if(M.cover[i]===1 && T.SPR['snowcover_'+key+'_h'+L]!==undefined) return 'snowcover_'+key+'_h'+L;
        return key+'_h'+L; };
      let bad=0, samples=[], byKind={snowcover:0, pond:0, base:0};
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=idx(c,r); const nm=nameOf(i), e=exp(c,r);
        if(!(e==='water_'?nm.startsWith('water_'):nm===e)){ bad++; if(samples.length<5) samples.push([c,r,nm,e]); }
        if(nm.startsWith('snowcover_')) byKind.snowcover++; else if(nm.startsWith('pond_')) byKind.pond++; else byKind.base++; }
      return {bad, samples, byKind};
    }""")
    rec('all_49152_tile_sprites_consistent', cons['bad'] == 0 and cons['byKind']['snowcover'] == 2092 and cons['byKind']['pond'] == 2694, cons)

    # ---------- 3. 坡合法性全量校验 + 抬升邻格 = L+1 ----------
    slv = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT; const D=[[0,-1],[1,0],[0,1],[-1,0]];
      let n=0, invalid=0, neighborBad=0, byMat={}; let slopeObjs=0;
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=r*C+c; const sd=M.slope[i]; if(!sd) continue; n++;
        if(!T.slopeValidAt(c,r)) invalid++;
        const nc=c+D[sd-1][0], nr=r+D[sd-1][1]; if(nc<0||nr<0||nc>=C||nr>=R || M.lvl[nr*C+nc]!==M.lvl[i]+1) neighborBad++;
        const k=M.mat[i]; byMat[k]=(byMat[k]||0)+1; }
      T.objects.forEach(o=>{ if(M.slope[o.row*C+o.col]) slopeObjs++; });
      return {n, invalid, neighborBad, byMat, slopeObjs}; }""")
    rec('all_1755_slopes_valid_and_lift_neighbor_eq_L_plus_1', slv['n'] == EXP_SL and slv['invalid'] == 0 and slv['neighborBad'] == 0 and slv['slopeObjs'] == 0, slv)

    # ---------- 4. 物件锚点（普通格 L×HS / 坡格 (L+0.5)×HS）+ 不落坡格 ----------
    obj = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256; const HS=0.4082, UY=0.8660254037844388, AA=0.875*Math.SQRT2;
      let om=null; T.scene.traverse(o=>{ if(o.isInstancedMesh && o.count===T.objects.length) om=o; });
      const arr=om.instanceMatrix.array; let bad=0, cnt={}; const ex=[];
      T.objects.forEach((o,k)=>{ const i=o.row*C+o.col; const L=M.lvl[i]+(M.slope[i]?0.5:0); cnt[L]=(cnt[L]||0)+1;
        const ey=L*HS+UY*AA+0.5*0.035*(1+(o.k||0)*0.6); if(Math.abs(arr[k*16+13]-ey)>1e-4){ bad++; if(ex.length<3) ex.push([o.col,o.row,L,arr[k*16+13],ey]); } });
      return {bad, byCenterLevel:cnt, ex, omCount: om?om.count:-1}; }""")
    rec('all_9614_objects_anchored_on_top_face', obj['bad'] == 0 and obj['omCount'] == EXP_OBJ, obj)

    # ---------- 4b. v4 覆盖层：全图只读审计（覆雪 / 地块积水状态 / 合法性 / 精灵名 / 统计行） ----------
    cov = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT;
      const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R; const idx=(c,r)=>r*C+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const KEY={1:'grass',3:'rock',5:'sand',6:'dirt',7:'snow'};
      const fringe=(c,r,m,L)=>{ const diff=(mc,mr)=>{ if(!inB(mc,mr)) return false; const j=idx(mc,mr); return M.mat[j]!==m||M.lvl[j]!==L; }; return (diff(c,r-1)?1:0)|(diff(c-1,r)?2:0); };
      let badCov=0,badPond=0,both=0,badSprite=0,leak=0,covN=0,pondN=0; const covByMat={},covByLvl={},pondByState={},pondByMat={},covSprite={},pondSprite={},samples=[];
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=idx(c,r), m=M.mat[i], L=M.lvl[i], sd=M.slope[i], cv=M.cover[i], pv=M.pond[i], nm=nameOf(i);
        if(cv>0 && pv>0) both++;
        if(cv>0){ covN++; covByMat[m]=(covByMat[m]||0)+1; covByLvl[L]=(covByLvl[L]||0)+1;
          if(!T.coverValidAt(c,r,cv) || sd || cv!==1 || !(m===1||m===3||m===6)) badCov++;
          const nmx = L===0 ? ('snowcover_'+KEY[m]+'_f'+fringe(c,r,m,L)) : ('snowcover_'+KEY[m]+'_h'+L);
          if(!(nmx in T.SPR) || nm!==nmx){ badSprite++; if(samples.length<6) samples.push(['cov',c,r,nm,nmx]); } else covSprite[nm]=(covSprite[nm]||0)+1; }
        if(pv>0){ pondN++; pondByState[pv]=(pondByState[pv]||0)+1; pondByMat[pv+':'+m]=(pondByMat[pv+':'+m]||0)+1;
          if(!T.pondValidAt(c,r,pv) || sd || L!==0 || !(m===1||m===6||m===5) || pv<1 || pv>3) badPond++;
          const nmx='pond_'+KEY[m]+'_s'+pv+'_f'+fringe(c,r,m,L);
          if(!(nmx in T.SPR) || nm!==nmx){ badSprite++; if(samples.length<6) samples.push(['pond',c,r,nm,nmx]); } else pondSprite[nm]=(pondSprite[nm]||0)+1; }
        if(cv===0 && pv===0 && (nm.startsWith('pond_')||nm.startsWith('snowcover_'))) leak++;
      }
      return {badCov,badPond,both,badSprite,leak,covN,pondN,covByMat,covByLvl,pondByState,pondByMat,covSprite,pondSprite,samples:samples.slice(0,6),
              coverRow:document.getElementById('ro-cover').textContent, cc:T.coverCounts(),
              covSpriteN:Object.keys(covSprite).length, pondSpriteN:Object.keys(pondSprite).length};
    }""")
    rec('v4_all_cover_pond_states_valid_and_sprite_names_match',
        cov['badCov'] == 0 and cov['badPond'] == 0 and cov['both'] == 0 and cov['badSprite'] == 0 and cov['leak'] == 0,
        {k: cov[k] for k in ('badCov', 'badPond', 'both', 'badSprite', 'leak', 'samples')})
    rec('v4_cover_counts_2092_by_mat_and_level_match_README',
        cov['covN'] == 2092 and cov['covByMat'] == {'1': 681, '3': 1379, '6': 32} and cov['covByLvl'] == {'1': 332, '2': 523, '3': 1104, '4': 133},
        {'covN': cov['covN'], 'byMat': cov['covByMat'], 'byLvl': cov['covByLvl']})
    rec('v4_pond_state_counts_1524_820_350_and_material_mix_match_README',
        cov['pondN'] == 2694 and cov['pondByState'] == {'1': 1524, '2': 820, '3': 350}
        and cov['pondByMat'] == {'1:1': 839, '1:6': 421, '1:5': 264, '2:1': 360, '2:6': 224, '2:5': 236, '3:1': 225, '3:6': 125},
        {'pondN': cov['pondN'], 'byState': cov['pondByState'], 'byMat': cov['pondByMat']})
    rec('v4_cover_sprites_used_sum_and_variety',
        sum(cov['covSprite'].values()) == 2092 and sum(cov['pondSprite'].values()) == 2694
        and sorted(cov['covSprite']) == ['snowcover_dirt_h1', 'snowcover_grass_h1', 'snowcover_grass_h2', 'snowcover_rock_h1', 'snowcover_rock_h2', 'snowcover_rock_h3', 'snowcover_rock_h4']
        and cov['pondSpriteN'] == 32 and 'pond_sand_s3_f0' not in cov['pondSprite']
        and all(n in {e['name'] for e in J['sprites']} for n in list(cov['covSprite']) + list(cov['pondSprite'])),
        {'covSpriteN': cov['covSpriteN'], 'pondSpriteN': cov['pondSpriteN'], 'covSprites': sorted(cov['covSprite'])})
    rec('v4_cover_row_text_and_coverCounts_live',
        cov['coverRow'] == '覆雪 2092 · 潮湿 1524 · 浅积水 820 · 积水 350' and cov['cc'] == {'snow': 2092, 'damp': 1524, 'shallow': 820, 'flooded': 350, 'pond': 2694},
        {'row': cov['coverRow'], 'cc': cov['cc']})

    # ---------- 4c. v4 悬停 TARGET 读数：真实鼠标逐类悬停（潮湿/浅积水/积水/覆雪/普通/抬升/坡），DOM 与 MAP 状态对照 ----------
    def proj(wx, wy, wz, pan):
        dx = wx - pan[0]; dz = wz - pan[1]
        return (rect['x'] + rect['width'] / 2 + PPU * (dx * R[0] + wy * R[1] + dz * R[2]),
                rect['y'] + rect['height'] / 2 - PPU * (dx * U[0] + wy * U[1] + dz * U[2]))

    def in_view(hx, hy, m=6):
        return rect['x'] + m < hx < rect['x'] + rect['width'] - m and rect['y'] + m < hy < rect['y'] + rect['height'] - m

    pg.mouse.move(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2); time.sleep(0.2)
    hs = pg.evaluate("""() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope), cov:Array.from(M.cover), pond:Array.from(M.pond), mat:Array.from(M.mat)}; }""")
    CN = ['', '潮湿', '浅积水', '积水']; COL = {'1': 'rgb(207, 233, 200)', '2': 'rgb(143, 216, 240)', '3': 'rgb(143, 216, 240)', 'snow': 'rgb(191, 227, 255)'}
    MATN = {1: 'GRASS', 2: 'WATER', 3: 'ROCK', 4: 'ROAD', 5: 'SAND', 6: 'DIRT', 7: 'SNOW'}
    wants = {'damp': 4, 'shallow': 4, 'flooded': 4, 'snow': 4, 'plain': 3, 'elev': 2, 'slope': 2}
    sweep = {'n': 0, 'bad': 0, 'ex': [], 'seen': {k: 0 for k in wants}, 'colorBad': 0, 'pondMat': {}, 'snowMat': {}}
    for panv in [(0.0, 0.0), (112.0, 40.0), (74.0, -76.0)]:
        if all(v <= 0 for v in wants.values()):
            break
        pg.evaluate("([x,z]) => { const T=window.__TACTICAL; T.panTarget.set(x,0,z); T.updateCamera(); }", list(panv)); time.sleep(0.2)
        pc, pr = int(panv[0] + 128), int(panv[1] + 96)
        for r in range(max(0, pr - 26), min(ROWS, pr + 27)):
            for c in range(max(0, pc - 32), min(COLS, pc + 33)):
                i = r * COLS + c; L = hs['lvl'][i]; pv = hs['pond'][i]; cv = hs['cov'][i]
                if hs['slp'][i]: cat = 'slope'
                elif pv: cat = {1: 'damp', 2: 'shallow', 3: 'flooded'}[pv]
                elif cv == 1: cat = 'snow'
                elif L == 0: cat = 'plain'
                else: cat = 'elev'
                if wants[cat] <= 0:
                    continue
                hx, hy = proj(c + 0.5 - 128, L * HS + 0.004, r + 0.5 - 96, panv)
                if not in_view(hx, hy, 12):
                    continue
                if ground_truth(hx, hy, rect, panv, hs['lvl'], hs['slp']) != ((c, r), False):
                    continue
                pg.mouse.move(hx, hy); time.sleep(0.03)
                d = pg.evaluate("() => { const T=window.__TACTICAL; return [document.getElementById('r-col').textContent, document.getElementById('r-row').textContent, document.getElementById('r-walk').textContent, document.getElementById('r-walk').style.color, document.getElementById('r-type').textContent]; }")
                sweep['n'] += 1; sweep['seen'][cat] += 1; wants[cat] -= 1
                if cat == 'slope':
                    okp = (d[0] == str(c) and d[1] == str(r) and d[2].startswith('LV %d→%d · 坡↑' % (L, L + 1)) and d[3] == 'rgb(255, 179, 71)')
                    exp = 'slope LV %d→%d' % (L, L + 1)
                else:
                    suf = (' · ' + CN[pv]) if pv > 0 else (' · 覆雪' if cv == 1 else '')
                    exp = 'LV %d · %.2f u%s' % (L, L * HS, suf)
                    # 与 demo_script updateTargetReadout 一致：L>=1 一律橙色；L==0 时 s1 淡绿 / s2,s3 水蓝 / 覆雪 雪蓝 / 其余默认
                    exp_col = ('rgb(255, 179, 71)' if L >= 1 else (COL[str(pv)] if pv > 0 else (COL['snow'] if cv == 1 else '')))
                    okp = (d[0] == str(c) and d[1] == str(r) and d[2] == exp)
                    if okp and d[3] != exp_col:
                        sweep['colorBad'] += 1; okp = False
                        if len(sweep['ex']) < 6: sweep['ex'].append([c, r, 'color', d[3], exp_col])
                    if pv > 0:
                        sweep['pondMat']['%s:%s' % (cat, MATN[hs['mat'][i]])] = sweep['pondMat'].get('%s:%s' % (cat, MATN[hs['mat'][i]]), 0) + 1
                    if cv == 1:
                        sweep['snowMat']['L%d:%s' % (L, MATN[hs['mat'][i]])] = sweep['snowMat'].get('L%d:%s' % (L, MATN[hs['mat'][i]]), 0) + 1
                if not okp:
                    sweep['bad'] += 1
                    if len(sweep['ex']) < 6: sweep['ex'].append([panv, c, r, d[2], exp, d[3]])
    pan_after = pg.evaluate("() => [window.__TACTICAL.panTarget.x, window.__TACTICAL.panTarget.z]")
    pg.evaluate("() => { const T=window.__TACTICAL; T.panTarget.set(0,0,0); T.updateCamera(); }"); time.sleep(0.15)
    rec('v4_hover_readout_suffix_cover_pond_and_color_by_real_hover',
        sweep['bad'] == 0 and sweep['colorBad'] == 0 and sweep['n'] >= 20 and all(v == 0 for v in wants.values())
        and sweep['seen']['damp'] == 4 and sweep['seen']['shallow'] == 4 and sweep['seen']['flooded'] == 4 and sweep['seen']['snow'] == 4,
        dict(sweep, remaining=wants, panAfter=pan_after))

    # ---------- 4d. v4 setPond / setCover 规则矩阵、互斥、自动清 0、小地图混色 ----------
    v4r = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, MAT=T.MAT; const idx=(c,r)=>r*C+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const out={}; let t=null;
      for(let r=5;r<187&&!t;r++) for(let c=5;c<251;c++){ let ok=true; for(let dy=-1;dy<=1&&ok;dy++) for(let dx=-1;dx<=1;dx++){ const j=idx(c+dx,r+dy); if(M.mat[j]!==MAT.GRASS||M.lvl[j]!==0||M.slope[j]){ok=false;break;} } if(ok){t={c,r};break;} }
      const {c,r}=t; const I=idx(c,r); out.t=t;
      T.setCover(c,r,0); T.setPond(c,r,0); out.clean={pv:M.pond[I], cv:M.cover[I], nm:nameOf(I)};
      out.p1={ok:T.setPond(c,r,1), pv:M.pond[I], nm:nameOf(I)};
      out.p2={ok:T.setPond(c,r,2), nm:nameOf(I)};
      out.p3={ok:T.setPond(c,r,3), nm:nameOf(I)};
      out.p3valid=T.pondValidAt(c,r,3);
      out.covWhilePond={ok:T.setCover(c,r,1), cv:M.cover[I], pv:M.pond[I], rv:T.coverValidAt(c,r,1)};
      out.zero={ok:T.setPond(c,r,0), nm:nameOf(I), pv:M.pond[I]};
      out.cov={ok:T.setCover(c,r,1), cv:M.cover[I], nm:nameOf(I)};
      out.pondWhileCov={ok:T.setPond(c,r,2), pv:M.pond[I], nm:nameOf(I), rv:T.pondValidAt(c,r,2)};
      out.range={p5:T.setPond(c,r,5), pm:T.setPond(c,r,-1), c2:T.setCover(c,r,2), cm:T.setCover(c,r,-1), cvStill:M.cover[I], pvStill:M.pond[I]};
      T.setCover(c,r,0); out.clear2={cv:M.cover[I], nm:nameOf(I)};
      // 材质限制（远处独立格）
      T.setTile(12,12,MAT.SAND,0); T.setCover(12,12,0); T.setPond(12,12,0);
      out.sand={covOk:T.setCover(12,12,1), covValid:T.coverValidAt(12,12,1), nm0:nameOf(idx(12,12)), p1:T.setPond(12,12,1), nm1:nameOf(idx(12,12)), p2:T.setPond(12,12,2), nm2:nameOf(idx(12,12)), p3:T.setPond(12,12,3), nm3:nameOf(idx(12,12))};
      T.setTile(12,14,MAT.ROCK,0); out.rock={cov:T.setCover(12,14,1), nmCov:nameOf(idx(12,14)), p:T.setPond(12,14,1), pvValid:T.pondValidAt(12,14,1), pv:M.pond[idx(12,14)]};
      T.setTile(12,16,MAT.SNOW,0); out.snow={cov:T.setCover(12,16,1), p:T.setPond(12,16,1), cvValid:T.coverValidAt(12,16,1), pvValid:T.pondValidAt(12,16,1)};
      T.setTile(12,18,MAT.ROAD,0); out.road={cov:T.setCover(12,18,1), p:T.setPond(12,18,1)};
      T.setTile(12,20,MAT.WATER,0); out.water={cov:T.setCover(12,20,1), p:T.setPond(12,20,1)};
      T.setTile(12,22,MAT.VOID,0); out.void={cov:T.setCover(12,22,1), p:T.setPond(12,22,1)};
      T.setTile(12,24,MAT.GRASS,1); T.setCover(12,24,0); out.grassL1={pValid:T.pondValidAt(12,24,2), p:T.setPond(12,24,2), cov:T.setCover(12,24,1), nmCov:nameOf(idx(12,24))};
      T.setTile(12,26,MAT.DIRT,0); T.setPond(12,26,0); out.dirt={covOk:T.setCover(12,26,1), covValid:T.coverValidAt(12,26,1), nmCov:nameOf(idx(12,26))};
      // 自动清 0
      T.setPond(c,r,2); T.setTile(c,r,MAT.GRASS,1); out.autoRaise={pv:M.pond[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setPond(c,r,2); T.setTile(c,r,MAT.ROCK,0); out.autoRock={pv:M.pond[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setPond(c,r,1); T.setTile(c,r,MAT.WATER,0); out.autoWater={pv:M.pond[I]};
      T.setTile(c,r,MAT.GRASS,0); T.setPond(c,r,3); T.setTile(c,r,MAT.ROAD,0); out.autoRoad={pv:M.pond[I]};
      T.setTile(c,r,MAT.GRASS,0); T.setPond(c,r,2); T.setTile(c,r,MAT.SAND,0); out.keepSand={pv:M.pond[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setPond(c,r,0); T.setCover(c,r,1); out.covSetBeforeSand=M.cover[I]; T.setTile(c,r,MAT.SAND,0); out.autoCovSand={cv:M.cover[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setCover(c,r,1); T.setTile(c,r,MAT.WATER,0); out.autoCovWater={cv:M.cover[I]};
      T.setTile(c,r,MAT.GRASS,0); T.setCover(c,r,1); T.setTile(c,r,MAT.GRASS,2); out.covKeepsRaise={cv:M.cover[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setCover(c,r,1); out.covBeforeSlope=M.cover[I];
      T.setTile(c,r-1,MAT.GRASS,1,undefined,0); out.covAfterNeighborRaise=M.cover[I]; out.slopeOk=T.setSlope(c,r,1); out.autoCovSlope={slope:M.slope[I], cv:M.cover[I], nm:nameOf(I)};
      T.setTile(c,r,MAT.GRASS,0); T.setTile(c,r-1,MAT.GRASS,0); T.setPond(c,r,0); T.setCover(c,r,0);
      // 小地图混色（GRASS L0 干→s1→s2→s3→覆雪）
      const base=T.mmColor(MAT.GRASS,0); const mm={base, baseSum:base[0]+base[1]+base[2]};
      T.setPond(c,r,1); mm.s1=T.mmTileRGB(I); T.setPond(c,r,2); mm.s2=T.mmTileRGB(I); T.setPond(c,r,3); mm.s3=T.mmTileRGB(I);
      T.setPond(c,r,0); T.setCover(c,r,1); mm.snow=T.mmTileRGB(I); T.setCover(c,r,0); mm.back=T.mmTileRGB(I);
      mm.exp={s1:[Math.round(base[0]*0.80),Math.round(base[1]*0.80),Math.round(base[2]*0.84)], s2:T.mmLerp(base,T.MM_POND_WATER,0.45), s3:T.mmLerp(base,T.MM_POND_WATER,0.70), snow:T.mmLerp(base,T.MM_COVER_SNOW,0.62)};
      mm.water=T.MM_POND_WATER; mm.mix=T.MM_POND_MIX; mm.fSnow=T.MM_COVER_SNOW;
      const sbase=T.mmColor(MAT.SAND,0); mm.sand={s3:T.mmTileRGB(idx(12,12)), exp:T.mmLerp(sbase,T.MM_POND_WATER,0.70), base:sbase};
      T.setCover(12,26,0); const dbase=T.mmColor(MAT.DIRT,0); mm.dirt={base:dbase, s1:(T.setPond(12,26,1), T.mmTileRGB(idx(12,26)))};
      out.mm=mm; out.finalClean={pv:M.pond[I], cv:M.cover[I], nm:nameOf(I)};
      return out; }""")
    ok_v4r_a = (v4r['clean'] == {'pv': 0, 'cv': 0, 'nm': 'grass_f0'} and v4r['p1'] == {'ok': True, 'pv': 1, 'nm': 'pond_grass_s1_f0'}
                and v4r['p2'] == {'ok': True, 'nm': 'pond_grass_s2_f0'} and v4r['p3'] == {'ok': True, 'nm': 'pond_grass_s3_f0'} and v4r['p3valid']
                and v4r['covWhilePond'] == {'ok': False, 'cv': 0, 'pv': 3, 'rv': False}
                and v4r['zero'] == {'ok': True, 'nm': 'grass_f0', 'pv': 0}
                and v4r['cov'] == {'ok': True, 'cv': 1, 'nm': 'snowcover_grass_f0'}
                and v4r['pondWhileCov'] == {'ok': False, 'pv': 0, 'nm': 'snowcover_grass_f0', 'rv': False}
                and v4r['range'] == {'p5': False, 'pm': False, 'c2': False, 'cm': False, 'cvStill': 1, 'pvStill': 0}
                and v4r['clear2'] == {'cv': 0, 'nm': 'grass_f0'})
    rec('v4_setPond_1_2_3_and_setCover_1_sprites_mutex_and_strict_range', ok_v4r_a, {k: v4r[k] for k in ('clean', 'p1', 'p2', 'p3', 'p3valid', 'covWhilePond', 'zero', 'cov', 'pondWhileCov', 'range', 'clear2')})
    sb = v4r['sand']; rk = v4r['rock']
    ok_v4r_b = (sb['covOk'] is False and sb['covValid'] is False and sb['nm0'].startswith('sand_f')
                and sb['p1'] and sb['nm1'].startswith('pond_sand_s1_') and sb['p2'] and sb['nm2'].startswith('pond_sand_s2_')
                and sb['p3'] and sb['nm3'].startswith('pond_sand_s3_')
                and rk['cov'] is True and rk['nmCov'].startswith('snowcover_rock_f') and rk['p'] is False and rk['pvValid'] is False and rk['pv'] == 0
                and v4r['snow'] == {'cov': False, 'p': False, 'cvValid': False, 'pvValid': False}
                and v4r['road'] == {'cov': False, 'p': False} and v4r['water'] == {'cov': False, 'p': False} and v4r['void'] == {'cov': False, 'p': False}
                and v4r['grassL1'] == {'pValid': False, 'p': False, 'cov': True, 'nmCov': 'snowcover_grass_h1'}
                and v4r['dirt']['covOk'] is True and v4r['dirt']['covValid'] is True and v4r['dirt']['nmCov'].startswith('snowcover_dirt_f'))
    rec('v4_validity_by_material_and_level_sand_pond_only_rock_cover_only_l1_cover', ok_v4r_b, {k: v4r[k] for k in ('sand', 'rock', 'snow', 'road', 'water', 'void', 'grassL1', 'dirt')})
    ok_v4r_c = (v4r['autoRaise'] == {'pv': 0, 'nm': 'grass_h1'} and v4r['autoRock']['pv'] == 0 and v4r['autoRock']['nm'].startswith('rock_f')
                and v4r['autoWater'] == {'pv': 0} and v4r['autoRoad'] == {'pv': 0}
                and v4r['keepSand']['pv'] == 2 and v4r['keepSand']['nm'].startswith('pond_sand_s2_')
                and v4r['autoCovSand']['cv'] == 0 and v4r['autoCovSand']['nm'].startswith('sand_f') and v4r['autoCovWater'] == {'cv': 0}
                and v4r['covKeepsRaise'] == {'cv': 1, 'nm': 'snowcover_grass_h2'}
                and v4r['covBeforeSlope'] == 1 and v4r['covAfterNeighborRaise'] == 1 and v4r['slopeOk'] is True
                and v4r['autoCovSlope'] == {'slope': 1, 'cv': 0, 'nm': 'slope_GRASS_N_b0'}
                and v4r['finalClean'] == {'pv': 0, 'cv': 0, 'nm': 'grass_f0'})
    rec('v4_setTile_setSlope_auto_clear_invalid_pond_and_cover_keep_valid', ok_v4r_c, {k: v4r[k] for k in ('autoRaise', 'autoRock', 'autoWater', 'autoRoad', 'keepSand', 'autoCovSand', 'autoCovWater', 'covKeepsRaise', 'covBeforeSlope', 'covAfterNeighborRaise', 'slopeOk', 'autoCovSlope', 'finalClean')})
    mmv = v4r['mm']; b0 = mmv['base']
    ok_mm_v4 = (mmv['s1'] == mmv['exp']['s1'] and mmv['s2'] == mmv['exp']['s2'] and mmv['s3'] == mmv['exp']['s3'] and mmv['snow'] == mmv['exp']['snow']
                and mmv['back'] == b0
                and sum(mmv['s1']) < sum(b0) < sum(mmv['s2']) and (mmv['s3'][2] - mmv['s3'][0]) > (mmv['s2'][2] - mmv['s2'][0]) > (b0[2] - b0[0])
                and (mmv['s1'] == [40, 86, 49]) and mmv['sand']['s3'] == mmv['sand']['exp'] and mmv['sand']['s3'] != mmv['s3']
                and mmv['dirt']['s1'] == [int(mmv['dirt']['base'][0]*0.80+0.5), int(mmv['dirt']['base'][1]*0.80+0.5), int(mmv['dirt']['base'][2]*0.84+0.5)])
    rec('v4_minimap_mix_s1_dim_s2_s3_water_blue_snow_white_material_hue_kept', ok_mm_v4, mmv)

    # ---------- 5. 真实鼠标悬停：普通抬升格 / 坡面 / 坡墙 / pointerleave ----------
    def proj(wx, wy, wz, pan):
        dx = wx - pan[0]; dz = wz - pan[1]
        return (rect['x'] + rect['width'] / 2 + PPU * (dx * R[0] + wy * R[1] + dz * R[2]),
                rect['y'] + rect['height'] / 2 - PPU * (dx * U[0] + wy * U[1] + dz * U[2]))

    def in_view(hx, hy, m=6):
        return rect['x'] + m < hx < rect['x'] + rect['width'] - m and rect['y'] + m < hy < rect['y'] + rect['height'] - m

    data = pg.evaluate("() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope), mat:Array.from(M.mat), cov:Array.from(M.cover), pond:Array.from(M.pond)}; }")
    lvl = data['lvl']; slp = data['slp']; mat = data['mat']; covA = data['cov']; pondA = data['pond']
    HOVER_DOM = """() => { const T=window.__TACTICAL; const hb=T.hoverBox, pa=T.hoverGeo.attributes.position;
      return {col:document.getElementById('r-col').textContent,row:document.getElementById('r-row').textContent,
        type:document.getElementById('r-type').textContent,lvl:document.getElementById('r-walk').textContent,
        lvlColor:document.getElementById('r-walk').style.color,obj:document.getElementById('r-obj').textContent,
        hb:hb.visible,hbpos:[hb.position.x,hb.position.y,hb.position.z],calls:T.renderer.info.render.calls,
        quad:[0,1,2,3].map(k=>[pa.getX(k),pa.getY(k),pa.getZ(k)])}; }"""

    # 5a 普通抬升格（LV≥2，非坡）顶面（pan 到雪山视角 (92,16)：tile (220,112) 居中）
    pan = [92.0, 16.0]; pg.evaluate("([x,z]) => { const T=window.__TACTICAL; T.panTarget.set(x,0,z); T.updateCamera(); }", pan); time.sleep(0.25)
    reg = None
    for r in range(92, 132):
        if reg: break
        for c in range(200, 240):
            i = r * COLS + c
            if slp[i] or lvl[i] < 2 or mat[i] not in (1, 3, 7) or covA[i] or pondA[i]: continue
            for fx, fz in ((-0.15, 0.0), (0.15, 0.0), (0.0, 0.15), (0.0, -0.15)):
                wx = c + 0.5 - 128 + fx; wz = r + 0.5 - 96 + fz; wy = lvl[i] * HS + 0.004
                hx, hy = proj(wx, wy, wz, pan)
                if in_view(hx, hy) and ground_truth(hx, hy, rect, pan, lvl, slp) == ((c, r), False):
                    reg = {'c': c, 'r': r, 'L': lvl[i], 'mat': mat[i], 'hx': hx, 'hy': hy}; break
            if reg: break
    pg.mouse.move(reg['hx'], reg['hy']); time.sleep(0.3)
    dom = pg.evaluate(HOVER_DOM)
    ok_reg = (dom['col'] == str(reg['c']) and dom['row'] == str(reg['r'])
              and dom['lvl'] == f"LV {reg['L']} · {reg['L'] * HS:.2f} u" and dom['lvlColor'] == 'rgb(255, 179, 71)'
              and dom['hb'] and abs(dom['hbpos'][1] - (reg['L'] * HS + 0.03)) < 1e-6 and dom['calls'] == 3
              and all(abs(dom['quad'][k][1]) < 1e-9 for k in range(4))
              and dom['type'].startswith({1: '草地', 3: '岩石', 7: '雪地'}[reg['mat']]))
    rec('hover_regular_elevated_tile_readout_and_flat_box', ok_reg, {'tile': reg, 'dom': dom})

    # 5b 坡面（同一雪山视角）
    DIRS = ['N', 'E', 'S', 'W']
    slp_top = None
    for r in range(92, 132):
        if slp_top: break
        for c in range(200, 240):
            i = r * COLS + c; sd = slp[i]
            if not sd: continue
            L = lvl[i]
            bx, bz = {1: (0, -HS), 2: (HS, 0), 3: (0, HS), 4: (-HS, 0)}[sd]
            for fx, fz in ((0.0, 0.0), (-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)):
                wx = c + 0.5 - 128 + fx; wz = r + 0.5 - 96 + fz
                wy = HS * (L + 0.5) + bx * fx + bz * fz + 0.004
                hx, hy = proj(wx, wy, wz, pan)
                if in_view(hx, hy, 14) and ground_truth(hx, hy, rect, pan, lvl, slp) == ((c, r), False):
                    slp_top = {'c': c, 'r': r, 'L': L, 'dir': sd, 'mat': mat[i], 'hx': hx, 'hy': hy, 'fx': fx, 'fz': fz}; break
            if slp_top: break
    pg.mouse.move(slp_top['hx'], slp_top['hy']); time.sleep(0.3)
    dom_s = pg.evaluate(HOVER_DOM)
    L = slp_top['L']; dd = DIRS[slp_top['dir'] - 1]
    cxw = slp_top['c'] + 0.5 - 128; czw = slp_top['r'] + 0.5 - 96
    bx, bz = {1: (0, -HS), 2: (HS, 0), 3: (0, HS), 4: (-HS, 0)}[slp_top['dir']]
    quad_exp = []
    for qx, qz in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
        quad_exp.append((qx, HS * (L + 0.5) + bx * qx + bz * qz + 0.03, qz))
    quad_ok = all(abs(dom_s['quad'][k][0] - quad_exp[k][0]) < 1e-6 and abs(dom_s['quad'][k][1] - quad_exp[k][1]) < 1e-6
                  and abs(dom_s['quad'][k][2] - quad_exp[k][2]) < 1e-6 for k in range(4))
    ok_st = (dom_s['col'] == str(slp_top['c']) and dom_s['row'] == str(slp_top['r'])
             and dom_s['lvl'] == f"LV {L}→{L + 1} · 坡↑{dd}" and dom_s['lvlColor'] == 'rgb(255, 179, 71)'
             and dom_s['hb'] and abs(dom_s['hbpos'][0] - cxw) < 1e-6 and abs(dom_s['hbpos'][1]) < 1e-9 and abs(dom_s['hbpos'][2] - czw) < 1e-6
             and dom_s['calls'] == 3 and quad_ok)
    rec('hover_slope_top_readout_and_tilted_box', ok_st, {'tile': slp_top, 'dom': {k: v for k, v in dom_s.items() if k != 'quad'}, 'quadOk': quad_ok})

    # 5c 坡墙（SE/SW 可见墙）
    wall_pt = None
    for r in range(92, 132):
        if wall_pt: break
        for c in range(200, 240):
            i = r * COLS + c; sd = slp[i]
            if not sd or lvl[i] < 1: continue
            L = lvl[i]; cxw = c + 0.5 - 128; czw = r + 0.5 - 96
            cands = []
            for zr in (-0.25, 0.0, 0.25):
                h = wallX(sd, L, zr)
                if h > 0.08:
                    cands += [(cxw + 0.5, h * yf, czw + zr) for yf in (0.92, 0.8, 0.66, 0.5)]
            for xr in (-0.25, 0.0, 0.25):
                h = wallZ(sd, L, xr)
                if h > 0.08:
                    cands += [(cxw + xr, h * yf, czw + 0.5) for yf in (0.92, 0.8, 0.66, 0.5)]
            for (wx, wy, wz) in cands:
                hx, hy = proj(wx, wy, wz, pan)
                if in_view(hx, hy, 14) and ground_truth(hx, hy, rect, pan, lvl, slp) == ((c, r), False):
                    wall_pt = {'c': c, 'r': r, 'L': L, 'dir': sd, 'hx': hx, 'hy': hy}; break
            if wall_pt: break
    pg.mouse.move(wall_pt['hx'], wall_pt['hy']); time.sleep(0.3)
    dom_w = pg.evaluate(HOVER_DOM)
    ok_w = (dom_w['col'] == str(wall_pt['c']) and dom_w['row'] == str(wall_pt['r']) and dom_w['hb']
            and dom_w['lvl'] == f"LV {wall_pt['L']}→{wall_pt['L'] + 1} · 坡↑{DIRS[wall_pt['dir'] - 1]}" and abs(dom_w['hbpos'][1]) < 1e-9)
    rec('hover_slope_wall_picks_slope_tile', ok_w, {'target': wall_pt, 'dom': {k: v for k, v in dom_w.items() if k != 'quad'}})

    # 5d pointerleave 清空 + 颜色复位
    pg.mouse.move(5, 5); time.sleep(0.3)
    leave = pg.evaluate("""() => ({col:document.getElementById('r-col').textContent,type:document.getElementById('r-type').textContent,lvlColor:document.getElementById('r-walk').style.color,hb:window.__TACTICAL.hoverBox.visible,lvl:document.getElementById('r-walk').textContent})""")
    rec('pointerleave_clears_readout_and_color', leave['col'] == '--' and leave['type'] == '--' and leave['lvlColor'] == '' and not leave['hb'], leave)

    # ---------- 6. pickTile 解析求交精度（含坡面 / 坡墙 / LV4-LV5）----------
    total = 0; mismatch = 0; ties = 0; ex = []; slope_hits = 0; lv5_hits = 0
    # 注意：上面的 setTile/setSlope 测试已改动地图，必须重新取 MAP 数组再做解析真值对照
    data = pg.evaluate("() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope), mat:Array.from(M.mat)}; }")
    lvl = data['lvl']; slp = data['slp']; mat = data['mat']
    pg.mouse.move(60, 520); time.sleep(0.3)   # 鼠标移离窗口边缘（<24px 会触发边缘滚屏，导致 pan 漂移）
    for panv in [(0.0, 0.0), (92.0, 16.0)]:
        pg.evaluate("([x,z]) => { const T=window.__TACTICAL; T.panTarget.set(x,0,z); T.updateCamera(); }", list(panv)); time.sleep(0.2)
        pnow = pg.evaluate("() => [window.__TACTICAL.panTarget.x, window.__TACTICAL.panTarget.z]")
        assert abs(pnow[0] - panv[0]) < 1e-9 and abs(pnow[1] - panv[1]) < 1e-9, ('pan drifted', panv, pnow)
        pts = []
        for py in range(int(rect['y'] + 14), int(rect['y'] + rect['height'] - 10), 23):
            for px in range(int(rect['x'] + 14), int(rect['x'] + rect['width'] - 10), 23):
                pts.append((px, py))
        pc = int(panv[0] + 128); pr = int(panv[1] + 96)
        # 显式采样：坡面（4 点 + 墙）、LV4/LV5 普通格顶面
        for r in range(max(0, pr - 20), min(ROWS, pr + 21)):
            for c in range(max(0, pc - 26), min(COLS, pc + 27)):
                i = r * COLS + c; L = lvl[i]; sd = slp[i]
                cxw = c + 0.5 - 128; czw = r + 0.5 - 96
                if sd:
                    bx, bz = {1: (0, -HS), 2: (HS, 0), 3: (0, HS), 4: (-HS, 0)}[sd]
                    for fx, fz in ((-0.3, -0.2), (0.25, -0.3), (0.2, 0.3), (-0.25, 0.2)):
                        y = HS * (L + 0.5) + bx * fx + bz * fz + 0.008
                        hx, hy = proj(cxw + fx, y, czw + fz, panv)
                        if in_view(hx, hy, 4): pts.append((hx, hy))
                    for zz in (-0.25, 0.25):
                        h = wallX(sd, L, zz) * 0.5
                        hx, hy = proj(cxw + 0.5, h, czw + zz, panv)
                        if in_view(hx, hy, 4): pts.append((hx, hy))
                    for xx in (-0.25, 0.25):
                        h = wallZ(sd, L, xx) * 0.5
                        hx, hy = proj(cxw + xx, h, czw + 0.5, panv)
                        if in_view(hx, hy, 4): pts.append((hx, hy))
                elif L >= 4:
                    for fx, fz in ((-0.3, -0.2), (0.25, -0.3), (0.2, 0.3), (-0.25, 0.2)):
                        hx, hy = proj(cxw + fx, L * HS + 0.008, czw + fz, panv)
                        if in_view(hx, hy, 4): pts.append((hx, hy))
        got = pg.evaluate("(pts) => pts.map(([x,y]) => { const t=window.__TACTICAL.pickTile(x,y); return t?[t.c,t.r]:null; })", [[q[0], q[1]] for q in pts])
        for q, g in zip(pts, got):
            e, tie = ground_truth(q[0], q[1], rect, panv, lvl, slp); total += 1
            if g:
                gi = g[1] * COLS + g[0]
                if slp[gi]: slope_hits += 1
                if lvl[gi] == 5: lv5_hits += 1
            if (e is None) != (g is None) or (e is not None and e != tuple(g)):
                if tie: ties += 1
                else:
                    mismatch += 1
                    if len(ex) < 6: ex.append((panv, q, e, g))
    rec('picktile_accuracy_vs_analytic_raycast_v4', mismatch == 0 and slope_hits > 300 and lv5_hits > 100 and total > 2000,
        {'samples': total, 'mismatch': mismatch, 'shared_edge_ties': ties, 'slope_hits': slope_hits, 'lv5_hits': lv5_hits, 'examples': ex})

    # ---------- 7. setTile / setSlope 规则矩阵 + 全局一致性 + 物件重锚 + SLOPE 计数 ----------
    pg.evaluate("() => { const T=window.__TACTICAL; T.panTarget.set(0,0,0); T.updateCamera(); }"); time.sleep(0.15)
    stile = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT; const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R; const idx=(c,r)=>r*C+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const DIRS=['N','E','S','W'], KEY={1:'GRASS',3:'ROCK',7:'SNOW'};
      const maskAt=(c,r)=>{ const isR=(cc,rr)=>inB(cc,rr)&&M.mat[idx(cc,rr)]===MAT.ROAD; return (isR(c,r-1)?1:0)|(isR(c+1,r)?2:0)|(isR(c,r+1)?4:0)|(isR(c-1,r)?8:0); };
      const CVK={1:1,3:1,6:1}, PDK={1:1,6:1,5:1};
      const fringeX=(c,r,m,L)=>{ const diff=(mc,mr)=>{ if(!inB(mc,mr)) return false; const j=idx(mc,mr); return M.mat[j]!==m||M.lvl[j]!==L; }; return (diff(c,r-1)?1:0)|(diff(c-1,r)?2:0); };
      const exp=(c,r)=>{ const i=idx(c,r), m=M.mat[i], L=M.lvl[i], sd=M.slope[i];
        if(m===MAT.VOID) return 'void'; if(m===MAT.WATER) return 'water_'; if(m===MAT.ROAD) return 'road_'+maskAt(c,r);
        const key={1:'grass',3:'rock',5:'sand',6:'dirt',7:'snow'}[m];
        if(sd && KEY[m] && L<5) return 'slope_'+KEY[m]+'_'+DIRS[sd-1]+'_b'+L;
        if(L===0){ const f=fringeX(c,r,m,L); const pv=M.pond[i];
          if(pv>0 && PDK[m] && T.SPR['pond_'+key+'_s'+pv+'_f'+f]!==undefined) return 'pond_'+key+'_s'+pv+'_f'+f;
          if(M.cover[i]===1 && CVK[m] && T.SPR['snowcover_'+key+'_f'+f]!==undefined) return 'snowcover_'+key+'_f'+f;
          return key+'_f'+f; }
        if(M.cover[i]===1 && T.SPR['snowcover_'+key+'_h'+L]!==undefined) return 'snowcover_'+key+'_h'+L;
        return key+'_h'+L; };
      const checkAll=()=>{ let bad=0, byType={}, badSlope=0, badCov=0, badPond=0; for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=idx(c,r); const nm=nameOf(i), e=exp(c,r); if(!(e==='water_'?nm.startsWith('water_'):nm===e)){ bad++; const t=M.mat[i]; byType[t]=(byType[t]||0)+1; } if(M.slope[i] && !T.slopeValidAt(c,r)) badSlope++; if(M.cover[i] && !T.coverValidAt(c,r,M.cover[i])) badCov++; if(M.pond[i] && !T.pondValidAt(c,r,M.pond[i])) badPond++; } return {bad,byType,badSlope,badCov,badPond}; };
      const out={}; const S=()=>document.getElementById('ro-slope').textContent;
      out.slopeRow0=S();
      // (a) 非法坡：抬升邻格不是 L+1 → setTile 带 slopeDir 被清
      let t=null; for(let r=5;r<R-5&&!t;r++) for(let c=5;c<C-5;c++){ let ok=true; for(let dy=-1;dy<=1;dy++) for(let dx=-1;dx<=1;dx++){ const j=idx(c+dx,r+dy); if(M.mat[j]!==MAT.GRASS||M.lvl[j]!==0||M.slope[j]||M.pond[j]||M.cover[j]) ok=false; } if(ok){t={c,r};break;} }
      const {c,r}=t; out.t=t; const I0=idx(c,r);
      T.setTile(c,r,MAT.GRASS,0,undefined,1); out.invalidSlope={slope:M.slope[I0], name:nameOf(I0)};
      T.setTile(c,r-1,MAT.GRASS,1,undefined,0); out.afterRaiseN={nameN:nameOf(idx(c,r-1)), nameS:nameOf(idx(c,r))};
      out.setSlopeOK=T.setSlope(c,r,1); out.slopeN={slope:M.slope[I0], name:nameOf(I0), row:S()};
      out.conflict1=T.setSlope(c+1,r,1);
      T.setTile(c+1,r-1,MAT.GRASS,1,undefined,0);
      out.conflictE=T.setSlope(c+1,r,2); out.conflictN=T.setSlope(c+1,r,1);
      out.consAfterConflict=checkAll();
      T.setTile(c,r,MAT.GRASS,0); out.clearBySetTile={slope:M.slope[I0], name:nameOf(I0)};
      T.setSlope(c,r,1); const before=M.slope[I0]; T.setTile(c,r-1,MAT.GRASS,0);
      out.autoClear={before, after:M.slope[I0], name:nameOf(I0)};
      T.setTile(c,r,MAT.GRASS,5,undefined,1); out.lvl5slope={slope:M.slope[I0], lvl:M.lvl[I0], name:nameOf(I0)};
      T.setTile(c,r,MAT.DIRT,0,undefined,1); out.dirtSlope={slope:M.slope[I0], name:nameOf(I0)};
      T.setTile(c,r,MAT.SAND,0,undefined,1); out.sandSlope={slope:M.slope[I0], name:nameOf(I0)};
      // (b) 兼容矩阵：ROCK→SNOW 可、SNOW→ROCK 可、GRASS→ROCK 不可；SNOW E 坡
      T.setTile(20,20,MAT.ROCK,0); T.setTile(20,19,MAT.SNOW,1,undefined,0); out.rockToSnow={ok:T.setSlope(20,20,1), name:nameOf(idx(20,20))};
      T.setTile(30,30,MAT.GRASS,0); T.setTile(30,29,MAT.ROCK,1,undefined,0); out.grassToRock={ok:T.setSlope(30,30,1), name:nameOf(idx(30,30))};
      T.setTile(40,40,MAT.SNOW,0); T.setTile(40,39,MAT.ROCK,1,undefined,0); out.snowToRock={ok:T.setSlope(40,40,1), name:nameOf(idx(40,40))};
      T.setTile(45,40,MAT.SNOW,1); T.setTile(46,40,MAT.SNOW,2,undefined,0); out.snowE={ok:T.setSlope(45,40,2), name:nameOf(idx(45,40))};
      // (c) 邻格变水 / 变路 / 变坡 / 跳级 自动清坡
      T.setTile(50,50,MAT.GRASS,0,undefined,0); T.setTile(50,49,MAT.GRASS,1,undefined,0); const a1=T.setSlope(50,50,1);
      T.setTile(50,49,MAT.WATER); out.waterKills={added:a1, slope:M.slope[idx(50,50)]};
      T.setTile(60,50,MAT.GRASS,0,undefined,0); T.setTile(60,49,MAT.GRASS,1,undefined,0); const a2=T.setSlope(60,50,1);
      T.setTile(60,49,MAT.ROAD); out.roadKills={added:a2, slope:M.slope[idx(60,50)]};
      T.setTile(70,50,MAT.GRASS,0,undefined,0); T.setTile(70,49,MAT.GRASS,1,undefined,0); T.setTile(71,49,MAT.GRASS,2,undefined,0);
      out.neighborSlope={s1:T.setSlope(70,50,1), s2:T.setSlope(70,49,2), slopeLow:M.slope[idx(70,50)], nameLow:nameOf(idx(70,50))};
      T.setTile(80,50,MAT.GRASS,0); T.setTile(80,49,MAT.GRASS,2,undefined,0); out.jump={ok:T.setSlope(80,50,1)};
      // (d) v2 旧行为：道路移除/新增同步四邻掩码、fringe 传播、非抬升固定 0、无效材质忽略
      out.cons_before_road=checkAll();
      // (e) 物件重锚：找一棵在普通低地格上的物件，抬高其地块
      let okObj=null; const HS=0.4082, UY=0.8660254037844388, AA=0.875*Math.SQRT2;
      let om=null; T.scene.traverse(o=>{ if(o.isInstancedMesh && o.count===T.objects.length) om=o; });
      for(let k=0;k<T.objects.length;k++){ const o=T.objects[k]; const i=idx(o.col,o.row); if(M.mat[i]===MAT.GRASS && M.lvl[i]===0 && !M.slope[i]){ const oldY=om.instanceMatrix.array[k*16+13]; T.setTile(o.col,o.row,MAT.GRASS,2); const L2=M.lvl[i]+(M.slope[i]?0.5:0); const ey=L2*HS+UY*AA+0.5*0.035*(1+(o.k||0)*0.6); okObj={col:o.col,row:o.row,oldY,newY:om.instanceMatrix.array[k*16+13],ey,bad:Math.abs(om.instanceMatrix.array[k*16+13]-ey)>1e-4}; break; } }
      out.objReanchor=okObj;
      out.cons_after_all=checkAll();
      out.rowAfter=S();
      return out; }""")
    ok_a = (stile['invalidSlope']['slope'] == 0 and stile['invalidSlope']['name'] == 'grass_f0' and stile['setSlopeOK']
            and stile['slopeN']['name'] == 'slope_GRASS_N_b0' and stile['conflict1'] is False and stile['conflictE'] is False
            and stile['conflictN'] is True and stile['consAfterConflict']['bad'] == 0 and stile['consAfterConflict']['badSlope'] == 0
            and stile['consAfterConflict']['badCov'] == 0 and stile['consAfterConflict']['badPond'] == 0)
    rec('setSlope_conflict_rules_and_invalid_cleared', ok_a, {k: stile[k] for k in ('invalidSlope', 'setSlopeOK', 'slopeN', 'conflict1', 'conflictE', 'conflictN')})
    ok_b = (stile['clearBySetTile']['slope'] == 0 and stile['clearBySetTile']['name'] == 'grass_f1' and stile['autoClear']['before'] == 1
            and stile['autoClear']['after'] == 0 and stile['autoClear']['name'] == 'grass_f0' and stile['lvl5slope']['slope'] == 0
            and stile['lvl5slope']['lvl'] == 5 and stile['lvl5slope']['name'] == 'grass_h5' and stile['dirtSlope']['slope'] == 0
            and stile['sandSlope']['slope'] == 0)
    rec('setTile_no_slopeDir_clears_auto_clears_on_neighbor_change_and_limits', ok_b, {k: stile[k] for k in ('clearBySetTile', 'autoClear', 'lvl5slope', 'dirtSlope', 'sandSlope')})
    ok_c = (stile['rockToSnow'] == {'ok': True, 'name': 'slope_ROCK_N_b0'} and stile['grassToRock']['ok'] is False
            and stile['snowToRock'] == {'ok': True, 'name': 'slope_SNOW_N_b0'} and stile['snowE'] == {'ok': True, 'name': 'slope_SNOW_E_b1'})
    rec('slope_material_compat_matrix_rock_snow_cross_allowed_grass_rock_denied', ok_c, {k: stile[k] for k in ('rockToSnow', 'grassToRock', 'snowToRock', 'snowE')})
    ok_d = (stile['waterKills'] == {'added': True, 'slope': 0} and stile['roadKills'] == {'added': True, 'slope': 0}
            and stile['neighborSlope'] == {'s1': True, 's2': False, 'slopeLow': 1, 'nameLow': 'slope_GRASS_N_b0'} and stile['jump'] == {'ok': False})
    rec('slope_auto_cleared_when_neighbor_becomes_water_road_slope_or_jumps_level', ok_d, {k: stile[k] for k in ('waterKills', 'roadKills', 'neighborSlope', 'jump')})
    rec('setTile_global_consistency_after_edits', stile['cons_after_all']['bad'] == 0 and stile['cons_after_all']['badSlope'] == 0
        and stile['cons_after_all']['badCov'] == 0 and stile['cons_after_all']['badPond'] == 0, stile['cons_after_all'])
    rec('objects_reanchored_after_edits', stile['objReanchor'] and not stile['objReanchor']['bad'], stile['objReanchor'])
    # 注意：v4 的 4d / setTile 规则测试在前面编辑过若干格（其合法的自动清坡/清状态属预期行为），所以这里用相对增量校验实时计数
    n0 = int(stile['slopeRow0'].split()[0]); n1 = int(stile['slopeN']['row'].split()[0]); n2 = int(stile['rowAfter'].split()[0])
    rec('slope_row_counter_live_updates', stile['slopeRow0'] != stile['rowAfter'] and stile['rowAfter'].endswith(' TILES')
        and stile['slopeN']['row'].endswith(' TILES') and n1 == n0 + 1 and n2 == n0 + 5 and 1750 <= n0 <= 1755,
        {'start': stile['slopeRow0'], 'afterSetSlope': stile['slopeN']['row'], 'final': stile['rowAfter']})

    # setTile 旧行为（v2 回归项）：道路移除/新增掩码、fringe 传播、非抬升材质
    stile2 = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, MAT=T.MAT; const idx=(c,r)=>r*256+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const out={}; let t=null; for(let r=2;r<190&&!t;r++) for(let c=2;c<254;c++){ const i=idx(c,r); if(M.mat[i]===MAT.GRASS&&M.lvl[i]===0&&!M.slope[i]&&M.mat[idx(c+1,r)]===MAT.GRASS&&M.lvl[idx(c+1,r)]===0&&!M.slope[idx(c+1,r)]&&M.mat[idx(c,r+1)]===MAT.GRASS&&M.lvl[idx(c,r+1)]===0&&!M.slope[idx(c,r+1)]){t={c,r};break;} }
      const ti=idx(t.c,t.r); T.setTile(t.c,t.r,MAT.GRASS,2);
      out.raise={pos:t,lvl:M.lvl[ti],self:nameOf(ti),E:nameOf(idx(t.c+1,t.r)),S:nameOf(idx(t.c,t.r+1))};
      T.setTile(t.c,t.r,MAT.WATER,3); out.water3={self:nameOf(ti),lvl:M.lvl[ti],inList:T.waterInstances.includes(ti)};
      T.setTile(t.c,t.r,MAT.ROAD,3); out.road3={self:nameOf(ti),lvl:M.lvl[ti],inList:T.waterInstances.includes(ti)};
      T.setTile(t.c,t.r,MAT.VOID,3); out.void3={self:nameOf(ti),lvl:M.lvl[ti]};
      const mb=M.mat[ti]; T.setTile(t.c,t.r,99,0); out.invalid={unchanged:M.mat[ti]===mb};
      T.setTile(t.c,t.r,MAT.SNOW,4); out.snow4={self:nameOf(ti),lvl:M.lvl[ti]};
      out.slopeRow=document.getElementById('ro-slope').textContent;
      return out; }""")
    rec('setTile_fringe_propagates_on_height_change', stile2['raise']['lvl'] == 2 and stile2['raise']['self'] == 'grass_h2'
        and stile2['raise']['E'] in ('grass_f2', 'grass_f3') and stile2['raise']['S'] in ('grass_f1', 'grass_f3'), stile2['raise'])
    rec('setTile_elevatable_non_elevatable_and_snow_h4', stile2['water3']['lvl'] == 0 and not stile2['water3']['inList'] is False and stile2['road3']['lvl'] == 0
        and stile2['void3']['lvl'] == 0 and stile2['invalid']['unchanged'] and stile2['snow4'] == {'self': 'snow_h4', 'lvl': 4},
        {k: stile2[k] for k in ('water3', 'road3', 'void3', 'invalid', 'snow4')})

    # ---------- 8. 小地图：ROCK 5×5 色块 + 坡格中间明度 ----------
    mmcheck = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, MAT=T.MAT;
      let cx=200, cy=40, found=false;
      for(let r=20;r<172&&!found;r++) for(let c=20;c<236;c++){ let ok=true;
        for(let dy=-3;dy<=3&&ok;dy++) for(let dx=-3;dx<=3;dx++){ const i=(r+dy)*256+c+dx; if(M.mat[i]!==MAT.GRASS||M.lvl[i]!==0||M.slope[i]){ok=false;break;} }
        if(ok){ cx=c; cy=r; found=true; break; } }
      const wrap=document.getElementById('minimap-wrap').getBoundingClientRect(); const cv=document.getElementById('minimap'); const cw=cv.width, ch=cv.height;
      const w=wrap.width,h=wrap.height; const dpr=cw/w; const px=Math.min(w/256,h/192), ox=(w-256*px)/2, oy=(h-192*px)/2;
      const sampleAt=(tx,ty,r=2)=>{ const img=cv.getContext('2d').getImageData(0,0,cw,ch).data; const set=new Set();
        for(let y=Math.round((oy+(ty-r)*px)*dpr); y<=Math.round((oy+(ty+r)*px)*dpr); y++) for(let x=Math.round((ox+(tx-r)*px)*dpr); x<=Math.round((ox+(tx+r)*px)*dpr); x++){ const j=(y*cw+x)*4; set.add(img[j]+','+img[j+1]+','+img[j+2]); }
        return [...set]; };
      const before=sampleAt(cx,cy);
      for(let dy=-2;dy<=2;dy++) for(let dx=-2;dx<=2;dx++) T.setTile(cx+dx,cy+dy,MAT.ROCK,3);
      const after=sampleAt(cx,cy);
      // 坡格中间明度：tile (210,50) GRASS L0 + N 邻 (210,49) GRASS L1 → slope N（先清掉可能的覆盖状态）
      T.setCover(210,49,0); T.setCover(210,50,0); T.setPond(210,49,0); T.setPond(210,50,0);
      T.setTile(210,49,MAT.GRASS,1,undefined,0); T.setTile(210,50,MAT.GRASS,0,undefined,1);
      const i=50*256+210; const slpOk = M.slope[i]===1;
      const rgb = T.mmTileRGB(i); const expMid = T.mmColor(MAT.GRASS, 0.5); const c0=T.mmColor(MAT.GRASS,0), c1=T.mmColor(MAT.GRASS,1);
      // SNOW 蓝白渐变
      const snow0=T.mmColor(MAT.SNOW,0), snow5=T.mmColor(MAT.SNOW,5), snow45=T.mmColor(MAT.SNOW,4.5);
      const slopeSet = sampleAt(210,50,2);
      return {before, after, hasRock: after.includes('119,127,137'), hadRock: before.includes('119,127,137'),
              slpOk, rgb, expMid, c0, c1, midColor: expMid.join(','), slopeHasMid: slopeSet.includes(expMid.join(',')), slopeHasL0: slopeSet.includes(c0.join(',')), slopeHasL1: slopeSet.includes(c1.join(',')),
              snow0, snow5, snow45}; }""")
    rec('minimap_pixels_update_after_setTile', mmcheck['hasRock'] and not mmcheck['hadRock'], {'hasRock': mmcheck['hasRock'], 'hadRock': mmcheck['hadRock'], 'afterSample': mmcheck['after'][:6]})
    ok_mm = (mmcheck['slpOk'] and mmcheck['rgb'] == mmcheck['expMid'] and mmcheck['expMid'] != mmcheck['c0'] and mmcheck['expMid'] != mmcheck['c1']
             and mmcheck['slopeHasMid'] and not mmcheck['slopeHasL0'] and not mmcheck['slopeHasL1']
             and mmcheck['snow0'] == [158, 188, 220] and mmcheck['snow5'] == [228, 242, 252] and mmcheck['snow0'] != mmcheck['snow5'])
    rec('minimap_slope_mid_brightness_and_snow_blue_white', ok_mm, {k: mmcheck[k] for k in ('slpOk', 'rgb', 'expMid', 'c0', 'c1', 'slopeHasMid', 'snow0', 'snow5', 'snow45')})

    # ---------- 9. R / F / 小地图拖动 / 边缘滚动 / 水帧 / resize ----------
    pg.mouse.move(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2)
    pg.evaluate("() => { const T=window.__TACTICAL; T.panTarget.set(33,0,-17); T.updateCamera(); }")
    pg.keyboard.press('r'); time.sleep(0.15)
    panr = pg.evaluate("() => { const T=window.__TACTICAL; return [T.panTarget.x,T.panTarget.z]; }")
    rec('R_resets_pan', panr == [0, 0], panr)
    pg.evaluate("""() => { window.__fs=[]; document.documentElement.requestFullscreen=()=>{window.__fs.push('req');return Promise.resolve();}; document.exitFullscreen=()=>{window.__fs.push('exit');return Promise.resolve();}; }""")
    pg.keyboard.press('f'); time.sleep(0.15)
    fs1 = pg.evaluate("() => window.__fs")
    pg.evaluate("() => { window.dispatchEvent(new KeyboardEvent('keydown',{key:'f',repeat:true,bubbles:true})); }")
    fs2 = pg.evaluate("() => window.__fs")
    rec('F_fullscreen_and_ignores_repeat', fs1 == ['req'] and fs2 == ['req'], {'press': fs1, 'repeat': fs2})
    mm = pg.evaluate("() => { const r=document.getElementById('minimap').getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height}; }")
    pg.mouse.move(mm['x'] + mm['w'] * 0.3, mm['y'] + mm['h'] * 0.3); pg.mouse.down(); pg.mouse.move(mm['x'] + mm['w'] * 0.6, mm['y'] + mm['h'] * 0.6, steps=4); pg.mouse.up(); time.sleep(0.2)
    pand = pg.evaluate("() => { const T=window.__TACTICAL; return [T.panTarget.x,T.panTarget.z]; }")
    rec('minimap_drag_pans', abs(pand[0] - 38.4) < 1.0 and abs(pand[1] - 19.2) < 1.0, pand)
    pg.keyboard.press('r'); pg.mouse.move(2, 400); time.sleep(1.0)
    pane = pg.evaluate("() => { const T=window.__TACTICAL; return [T.panTarget.x,T.panTarget.z]; }")
    rec('edge_scroll_moves_pan', abs(pane[0] + 0.55) < 0.3 and abs(pane[1] - 0.55) < 0.3, pane)
    pg.mouse.move(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2)
    frames = set()
    for k in range(14):
        fr = pg.evaluate("""() => { const T=window.__TACTICAL; const i=T.waterInstances[Math.min(10,T.waterInstances.length-1)]; const col=T.cellArray[i*2],row=T.cellArray[i*2+1]; for(const k in T.SPR) if(k.startsWith('water_')&&T.SPR[k][0]===col&&T.SPR[k][1]===row) return [k,T.MAP.variant[i]]; return null; }""")
        frames.add(tuple(fr)); time.sleep(0.3)
    rec('water_animation_cycles_frames_and_variant', len({f[0] for f in frames}) >= 3 and all(f[0] == 'water_' + str(f[1]) for f in frames), sorted(frames))
    pg.set_viewport_size({'width': 1000, 'height': 680}); time.sleep(0.7)
    rz = pg.evaluate("""() => { const T=window.__TACTICAL; const c=T.renderer.domElement, v=document.getElementById('viewport'); return {buf:[c.width,c.height],css:[c.clientWidth,c.clientHeight],vp:[v.clientWidth,v.clientHeight],cam:[T.camera.left,T.camera.right,T.camera.top,T.camera.bottom],body:document.body.className}; }""")
    okrz = rz['buf'] == rz['css'] == rz['vp'] and abs(rz['cam'][1] - rz['vp'][0] / 73.2 / 2) < 1e-6 and abs(rz['cam'][2] - rz['vp'][1] / 73.2 / 2) < 1e-6 and rz['body'] == ''
    rec('resize_updates_canvas_and_camera', okrz, rz)
    rec('no_console_errors_desktop', len(errs) == 0 and len(cerr) == 0, {'pageerror': errs[:3], 'console': cerr[:3]})
    pg.close()

    # ---------- 10. 手机端 ----------
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    mp = ctx.new_page(); merrs = []; mcerr = []
    mp.on('pageerror', lambda e: merrs.append(str(e)[:400]))
    mp.on('console', lambda m: mcerr.append(m.text[:300]) if m.type == 'error' else None)
    mp.goto(HTML); mp.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__TACTICAL.MAP.objects.length>0", timeout=40000); time.sleep(2.2)
    ms = mp.evaluate("""() => { const T=window.__TACTICAL; const c=T.renderer.domElement; const v=document.getElementById('viewport');
      const pads=[...document.querySelectorAll('.pad-btn')].map(el=>{const r=el.getBoundingClientRect(); return {dir:el.dataset.dir,display:getComputedStyle(el).display,rect:[r.x,r.y,r.width,r.height]};});
      return {body:document.body.className, vp:[v.clientWidth,v.clientHeight], canvas:[c.width,c.height], css:[c.clientWidth,c.clientHeight], dpr:devicePixelRatio, pads, scrollW:document.documentElement.scrollWidth, clientW:document.documentElement.clientWidth}; }""")
    pads_ok = ms['body'] == 'mobile' and all(p['display'] == 'flex' and p['rect'][2] >= 36 for p in ms['pads'])
    pads_in_vp = all(p['rect'][0] >= 90 - 1 and p['rect'][0] + p['rect'][2] <= 268 + 1 for p in ms['pads'])
    rec('mobile_class_and_dpad_visible', pads_ok and pads_in_vp and ms['canvas'] == [ms['vp'][0] * 2, ms['vp'][1] * 2],
        {'body': ms['body'], 'viewport': ms['vp'], 'canvasBuf': ms['canvas'], 'pads': [p['rect'] for p in ms['pads']]})
    mp.evaluate("""() => { window.__padbtn=document.querySelector('.pad-btn[data-dir="right"]'); window.__padbtn.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerId:11,pointerType:'touch'})); }""")
    time.sleep(1.0)
    held = mp.evaluate("() => { const T=window.__TACTICAL; return {pan:[T.panTarget.x,T.panTarget.z],active:window.__padbtn.classList.contains('active')}; }")
    mp.evaluate("""() => { window.__padbtn.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,pointerId:11,pointerType:'touch'})); }""")
    time.sleep(0.5); p1 = mp.evaluate("() => { const T=window.__TACTICAL; return [T.panTarget.x,T.panTarget.z]; }")
    time.sleep(0.5); p2 = mp.evaluate("() => { const T=window.__TACTICAL; return [T.panTarget.x,T.panTarget.z]; }")
    rec('mobile_dpad_pans_and_stops', held['active'] and abs(held['pan'][0]) > 0.05 and abs(held['pan'][1]) > 0.05 and p1 == p2, {'held': held, 'afterRelease': p1, 'still': p2})
    c0 = mp.evaluate("() => { const r=window.__TACTICAL.renderer.domElement.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2}; }")
    mp.touchscreen.tap(c0['x'], c0['y']); time.sleep(0.8)
    tap = mp.evaluate("""() => { const T=window.__TACTICAL; return {col:document.getElementById('r-col').textContent,row:document.getElementById('r-row').textContent,type:document.getElementById('r-type').textContent,lvl:document.getElementById('r-walk').textContent,obj:document.getElementById('r-obj').textContent,hb:T.hoverBox.visible}; }""")
    rec('mobile_touch_tap_keeps_target_readout', tap['col'].isdigit() and tap['row'].isdigit() and tap['type'] != '--' and tap['lvl'].startswith('LV ') and not tap['hb'], tap)
    mp.set_viewport_size({'width': 844, 'height': 390})
    try:
        mp.wait_for_function("() => { const T=window.__TACTICAL; const c=T.renderer.domElement, v=document.getElementById('viewport'); return c.width===v.clientWidth*2 && c.height===v.clientHeight*2; }", timeout=6000)
    except Exception as ee:
        print('rotate wait note:', ee)
    time.sleep(0.2)
    rot = mp.evaluate("""() => { const T=window.__TACTICAL; const c=T.renderer.domElement; const v=document.getElementById('viewport'); return {body:document.body.className, vp:[v.clientWidth,v.clientHeight], canvas:[c.width,c.height], pads:[...document.querySelectorAll('.pad-btn')].map(el=>getComputedStyle(el).display)}; }""")
    rec('mobile_rotate_keeps_dpad_and_canvas', rot['body'] == 'mobile' and all(x == 'flex' for x in rot['pads']) and rot['canvas'] == [rot['vp'][0] * 2, rot['vp'][1] * 2], rot)
    rec('no_console_errors_mobile', len(merrs) == 0 and len(mcerr) == 0, {'pageerror': merrs[:3], 'console': mcerr[:3]})
    b.close()

n = len(results); npass = sum(1 for v in results.values() if v['pass'])
print('\nSUMMARY %d/%d PASS' % (npass, n))
json.dump(results, open(WORK + '/final_verify_v4_results.json', 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if npass == n else 1)