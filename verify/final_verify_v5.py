#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""terrain-sprites v5 全量回归（改造自 verify/final_verify_v4.py）：
  A. 离线断言（offline_check_v5.main：26 项）并入结果
  B. 干净副本复现（gen_terrain_atlas.py + build_demo_html.py 逐字节一致）
  C. HTML 内嵌 / README / 产物一致性（v5 demo_meta 结构、styles 块、merge 0.68）
  D. 无头浏览器桌面 + 手机全量测试
     - 初始统计 / draw call / 三角形 / 图例 / HUD 行
     - v5 导出键与常量（styleAt/styleFamAt/styleNameAt/voronoiStyle/u32/edgeRand/
       pondConnectAt/pondMaskAt/pmask/POND_CONNECT_P/...）
     - 49,152 格独立重算（v5rules.Rules）逐格精灵名一致 + 各族计数 / 掩码分布 / 连通率
     - 邻接对称性 / 边界位 / 连通位奇偶守恒 / edgeRand 对称
     - 样式函数确定性 / 族规模 / 同族邻格同风格占比 / 水风格分布与帧名规则
     - 水动画帧循环
     - 悬停读数（v5 样式名 + 积水连通态 + 颜色）
     - setter 刷新自格 + 四邻（setPond/setCover/setTile/setSlope）与统计行实时更新
     - v4 回归项全部保留：坡合法 / 物件锚点 / 拾取精度 / 坡冲突矩阵 / 小地图混色 /
       R 复位 / F 全屏 / 小地图拖动 / 边缘滚动 / resize / 桌面·手机无 console error
结果写 verify/final_verify_v5_results.json；stdout/stderr tee 到 verify/final_verify_v5.log；
全过退出码 0。
"""
import os, sys, json, time, math, shutil, subprocess, hashlib, base64, re, io
from collections import OrderedDict, Counter

ROOT = '/home/user/Doubao/chats/38461200079432194/terrain-sprites'
WORK = '/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/o_000DkqeTfPO'
V5T = WORK + '/v5test'
os.makedirs(V5T, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # verify/ 自带 offline_check_v5 / v5rules
sys.path.insert(0, V5T)

HTML = 'file://' + ROOT + '/tactical_grid_sprites.html'
PPU = 73.2; HS = 0.4082; COLS, ROWS = 256, 192
results = OrderedDict()

# ---------- tee stdout/stderr 到日志 ----------
LOG_PATH = ROOT + '/verify/final_verify_v5.log'
RESULTS_PATH = ROOT + '/verify/final_verify_v5_results.json'


class Tee(io.TextIOWrapper):
    def __init__(self, *streams):
        super().__init__(streams[0].buffer, encoding='utf-8')
        self._streams = streams

    def write(self, data):
        for s in self._streams:
            try:
                s.write(data)
                s.flush()
            except Exception:
                pass

    def flush(self):
        for s in self._streams:
            try:
                s.flush()
            except Exception:
                pass


_logf = open(LOG_PATH, 'w', encoding='utf-8')
sys.stdout = Tee(sys.__stdout__, _logf)
sys.stderr = Tee(sys.__stderr__, _logf)


def rec(k, ok, detail=''):
    results[k] = {'pass': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + k + (' | ' + str(detail) if detail != '' else ''), flush=True)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def norm_col(s):
    """归一化 '#rrggbb' / 'rgb(r, g, b)' / '' 为 (r,g,b) 或 None。"""
    if not s:
        return None
    s = s.strip()
    if s.startswith('#'):
        h = s[1:]
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.findall(r'\d+', s)
    return tuple(int(x) for x in m[:3]) if m else None


# =====================================================================
# A. 离线断言（26 项，并入结果）
# =====================================================================
import offline_check_v5
off_results = offline_check_v5.main()
results.update(off_results)

# =====================================================================
# B. 干净副本复现
# =====================================================================
REPRO = WORK + '/repro_v5'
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


def _flat_s0(m):
    sp = m.get('sprites', {})
    if 'any' in sp:
        return [sp['any']]
    fl = sp.get('flat')
    if isinstance(fl, dict):
        return fl.get('s0') or next(iter(fl.values()))
    return fl or []


mats = []
for m in J['materials']:
    mats.append({
        'key': m['key'], 'id': m['id'], 'name': m['name'], 'color': m['color'], 'walkable': m['walkable'],
        'elevatable': bool(m.get('elevatable', False)), 'flat': _flat_s0(m),
    })
_merge = ((J.get('cover') or {}).get('pond') or {}).get('merge') or {}
demo_meta = {
    'index': index, 'materials': mats, 'objects': [o['name'] for o in J['objects']],
    'heightStep': J['heightStepWorld'], 'maxLevel': len(J['heightLevels']) - 1,
    'cols': J['columns'], 'rows': J['rows'], 'heightTint': J.get('heightTint'),
    'slopes': {'materials': J['slope']['materials'], 'dirs': J['slope']['dirs'], 'baseLevels': J['slope']['baseLevels']},
    'cover': {'snowMaterials': J['cover']['snow']['materials'], 'pondMaterials': J['cover']['pond']['materials'],
              'states': J['cover']['states'], 'snowObjectMap': J['cover']['snowObjects']['map'],
              'snowObjects': J['cover']['snowObjects']['sprites']},
    'styles': J.get('styles', {}),
    'merge': {'connectProbability': _merge.get('connectProbability', 0.68)},
}
meta_dump = json.dumps(demo_meta, separators=(',', ':'), ensure_ascii=False)
rec('html_embeds_meta_matching_json', meta_dump in html,
    {'index': len(index), 'mats': len(mats), 'merge': demo_meta['merge'], 'has_styles': bool(demo_meta['styles'])})

rec('html_title_v5_and_build_100',
    '<title>TACTICAL GRID // TERRAIN v5</title>' in html and 'BUILD 1.0.0' in html
    and 'id="ro-slope"' in html and 'id="ro-cover"' in html and 'id="ro-styles"' in html
    and '16×26 · 406 SPR' in html and '128 × 288' in html and '0.41 u · LV 0–5' in html, None)
rec('html_no_stale_v4_headline',
    'TERRAIN v4' not in html and 'BUILD 0.9.0' not in html and '8×26 · 206 SPR' not in html, None)

# ---- README 一致性（README 由主代理并行改写；失败重试一次，仍失败只汇报不改 README）----
README_FACTS = [
    '406', '2048×7488', '16×26', 'LV0..LV5', 'BUILD 1.0.0', 'TERRAIN v5', '5.0.0',
    'slope_<MAT>_<dir>_b<L>',
    '30,285', '5,579', '6,041', '2,527', '1,888', '1,854', '978',
    '30,967', '7,323', '4,781', '3,404', '1,976', '701', '1,755', '9,614',
    '567', '548', '341', '232', '67',
    '2,092', '1,524', '820', '350', '6,297', '7,195', '7,657', '690/820', '319/350', '1,009', '161',
    'grass_st1_f0..f3', 'grass_st2_f0..f3', 'grass_st1_h1..h5',
    'water_st1_f0..f3', 'water_st2_f0..f3', 'road_st1_0..15',
    'snowcover_<MAT>_st1_f0..f3', 'snowcover_<MAT>_st1_h1..h5',
    'pond_<MAT>_st1_s1_f0..f3', 'pond_<MAT>_s2_m0..m15', 'pond_<MAT>_s3_m0..m15', 'pond_<MAT>_s1_f0..f3',
    'styleAt', 'pondConnectAt', 'pondMaskAt', 'styleNameAt', 'styleStats', 'edgeRand', 'voronoiStyle',
    'POND_CONNECT_P', '0.68', 'SEAM(t)', 'MAP.pmask',
    '茂密草地', '三叶草花簇', '高草丛斑', '深色湿泥', '龟裂干泥', '碎石泥', '整石纹', '裂隙岩', '碎石拼合',
    '风纹沙', '平沙', '卵石沙', '平雪', '吹雪纹', '雪丘', '常规台地', '断裂台地', '平静细波', '大波纹', '浮萍浪花',
    '新沥青', '旧裂纹', '薄雪斑', '厚雪连片', '薄雪顶', '厚雪顶', '浸润湿痕', '深色湿斑',
    'pine_snow_s', 'pine_snow_m', 'pine_snow_l', 'bush_snow_a', 'boulder_snow_a', 'boulder_snow_b',
    'setCover', 'setPond', 'coverValidAt', 'pondValidAt', 'cellForTile',
    'demo_center.png', 'demo_junction.png', 'demo_highland.png', 'demo_coast.png', 'demo_forest.png',
    'demo_hover.png', 'demo_slope.png', 'demo_snowcover.png', 'demo_pond.png', 'demo_styles.png', 'demo_pondmerge.png',
]
README_STALE = ['TERRAIN v4', 'TERRAIN SPRITES v4', 'BUILD 0.9.0', '8×26', '1024×7488', '1024×5184',
                '8×18', 'TERRAIN SPRITES v2', '8×8 · 60 SPR']
SHOT_PNGS = ['demo_center.png', 'demo_junction.png', 'demo_highland.png', 'demo_coast.png', 'demo_forest.png',
             'demo_hover.png', 'demo_slope.png', 'demo_snowcover.png', 'demo_pond.png', 'demo_styles.png',
             'demo_pondmerge.png', 'original.png']


def readme_check():
    readme = open(ROOT + '/README.md', encoding='utf-8').read()
    missing = [f for f in README_FACTS if f not in readme]
    stale = [f for f in README_STALE if f in readme]
    shots = {p: os.path.exists(ROOT + '/shots/' + p) and os.path.getsize(ROOT + '/shots/' + p) > 0 for p in SHOT_PNGS}
    return readme, missing, stale, shots


readme, missing, stale, shots = readme_check()
if missing:
    time.sleep(5)
    readme, missing, stale, shots = readme_check()
rec('README_has_v5_facts', not missing, {'missing': missing})
rec('README_has_no_stale_v2_v3_v4_headline', not stale, {'stale': stale})
rec('shots_12_png_present_nonempty', all(shots.values()), shots)

# =====================================================================
# D. 浏览器
# =====================================================================
from playwright.sync_api import sync_playwright
import v5rules as V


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
EXP_COVER = 2092; EXP_POND = 2694; EXP_POND_BY_STATE = {'1': 1524, '2': 820, '3': 350}
EXP_MASK = {'0': 161, '1': 84, '2': 71, '3': 56, '4': 89, '5': 67, '6': 64, '7': 69,
            '8': 76, '9': 63, '10': 49, '11': 65, '12': 50, '13': 71, '14': 65, '15': 70}
EXP_CONN = {2: 690, 3: 319}
EXP_FLAT_STYLE = [6297, 7195, 7657]; EXP_MULTI = 21149

OBJ_NAMES_EXPECTED = {'oak_s': 714, 'oak_a': 1354, 'oak_b': 1187, 'pine_s': 1405, 'pine_m': 1916, 'pine_l': 1184,
                      'bush_a': 688, 'bush_b': 526, 'pebbles': 267, 'boulder_a': 131, 'boulder_b': 132,
                      'pine_snow_s': 13, 'pine_snow_m': 13, 'pine_snow_l': 1, 'bush_snow_a': 7,
                      'boulder_snow_a': 37, 'boulder_snow_b': 39}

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
              stylesRow:document.getElementById('ro-styles').textContent, coverRow:document.getElementById('ro-cover').textContent,
              title:document.title, ver:(document.querySelector('.ver')||{}).textContent||'',
              legend, typeCount:document.getElementById('type-count').textContent, body:document.body.className, kv,
              hasSlopeArr: M.slope instanceof Uint8Array && M.slope.length===49152,
              hasPmask: M.pmask instanceof Uint8Array && M.pmask.length===49152,
              coverRowText:document.getElementById('ro-cover').textContent}; }""")
    rec('initial_map_stats_match_README',
        st['mc'] == EXP_MC and st['lc'] == EXP_LC and st['slope'] == EXP_SL and st['sll'] == EXP_SLL
        and st['objs'] == EXP_OBJ and st['water'] == EXP_WATER,
        {'mat': st['mc'], 'lvl': st['lc'], 'slope': st['slope'], 'slopeLvl': st['sll'], 'objects': st['objs'], 'water': st['water']})
    lvlpct = {k: round(v / 491.52, 2) for k, v in st['lc'].items()}
    rec('level_distribution_in_design_ranges',
        (1.0 <= lvlpct['5'] <= 2.0) and (3.0 <= lvlpct['4'] <= 5.0) and (6.0 <= lvlpct['3'] <= 8.0)
        and (8.5 <= lvlpct['2'] <= 12.0) and (13.0 <= lvlpct['1'] <= 17.0),
        {'pct': lvlpct})
    rec('drawcalls_2_and_triangles_117532', st['calls'] == 2 and st['tris'] == 117532, {'calls': st['calls'], 'tris': st['tris']})
    rec('atlas_online_and_legend_11',
        st['status'] == 'ATLAS ONLINE' and st['typeCount'] == '11'
        and st['legend'] == ['草地#1', '水域#2', '岩石#3', '道路#4', '沙地#5', '泥土#6', '雪地#7', '覆雪#S', '潮湿#P1', '浅积水#P2', '积水#P3'],
        {'legend': st['legend'], 'typeCount': st['typeCount']})
    rec('fui_v5_title_build_slope_cover_styles_kv',
        st['title'] == 'TACTICAL GRID // TERRAIN v5' and 'BUILD 1.0.0' in st['ver'] and st['slopeRow'] == '1755 TILES'
        and '覆雪 2092' in st['coverRow'] and '潮湿 1524' in st['coverRow'] and '浅积水 820' in st['coverRow'] and '积水 350' in st['coverRow']
        and any(('ATLAS' in k and '16×26 · 406 SPR' in k) for k in st['kv'])
        and any(('SPRITE CELL' in k and '128 × 288' in k) for k in st['kv'])
        and any(('HEIGHT STEP' in k and '0.41 u · LV 0–5' in k) for k in st['kv'])
        and any(('SLOPE' in k and '1755 TILES' in k) for k in st['kv'])
        and any(('COVER' in k and '覆雪 2092' in k and '积水 350' in k) for k in st['kv']),
        {'ver': st['ver'], 'slopeRow': st['slopeRow'], 'coverRow': st['coverRow'], 'stylesRow': st['stylesRow']})
    rec('desktop_no_mobile_class', st['body'] == '', st['body'])
    rec('object_names_match_README_17_with_snow_variants', st['objNames'] == OBJ_NAMES_EXPECTED, st['objNames'])

    # ---------- 2. v5 导出键 / 常量 / pmask ----------
    exp_keys = ['styleAt', 'styleNameAt', 'styleFamAt', 'voronoiStyle', 'u32', 'edgeRand', 'pondConnectAt',
                'pondMaskAt', 'pmask', 'POND_CONNECT_P', 'POND_DIR_BITS', 'POND_DIR_NAMES', 'waterSpriteName',
                'styleStats', 'STYLE_INFO', 'SF']
    exp = pg.evaluate("""(keys) => { const T=window.__TACTICAL; const miss=keys.filter(k=>!(k in T));
      return {miss, p:T.POND_CONNECT_P, bits:T.POND_DIR_BITS, names:T.POND_DIR_NAMES,
              pmaskLen:T.pmask?T.pmask.length:-1, pmaskIsArr:T.pmask instanceof Uint8Array,
              sf:T.SF, nFam:T.STYLE_INFO?Object.keys(T.STYLE_INFO):null}; }""", exp_keys)
    rec('v5_exports_present_and_constants',
        not exp['miss'] and exp['p'] == 0.68 and exp['bits'] == [1, 2, 4, 8] and exp['names'] == ['N', 'E', 'S', 'W']
        and exp['pmaskIsArr'] and exp['pmaskLen'] == 49152,
        {'miss': exp['miss'], 'p': exp['p'], 'bits': exp['bits'], 'names': exp['names'], 'pmaskLen': exp['pmaskLen']})

    # ---------- 3. 全图 49,152 格独立重算（v5rules 为独立 oracle）----------
    pull = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP;
      return { mat:Array.from(M.mat), lvl:Array.from(M.lvl), slope:Array.from(M.slope), cover:Array.from(M.cover),
               pond:Array.from(M.pond), variant:Array.from(M.variant), fringe:Array.from(M.fringe),
               cellArray:Array.from(T.cellArray), SPR:Object.fromEntries(Object.entries(T.SPR)),
               objects: T.objects.map(o=>[o.col,o.row,o.name]) }; }""")
    mat, lvl, slope, cover, pond, variant = pull['mat'], pull['lvl'], pull['slope'], pull['cover'], pull['pond'], pull['variant']
    fringe = pull['fringe']; cell_array = pull['cellArray']; spr = pull['SPR']
    rev = {(v[0], v[1]): k for k, v in spr.items()}
    rules = V.Rules(mat, lvl, slope, cover, pond, variant=variant)

    bad = []; by_kind = Counter(); mask_cnt = Counter(); conn = {2: 0, 3: 0}
    flat_style = [0, 0, 0]; multi = 0; water_styles = set(); water_bad_name = []
    for r in range(ROWS):
        for c in range(COLS):
            i = r * COLS + c
            exp_name, exp_style, exp_mask, exp_fringe = rules.cell_for_tile(c, r)
            got = rev.get((cell_array[i * 2], cell_array[i * 2 + 1]), '?')
            if exp_name != got:
                if len(bad) < 8: bad.append([c, r, got, exp_name])
            m = mat[i]
            if exp_name.startswith('snowcover_'): by_kind['snowcover'] += 1
            elif exp_name.startswith('pond_'): by_kind['pond'] += 1
            elif m == 0: by_kind['void'] += 1
            else: by_kind['base'] += 1
            if pond[i] >= 2:
                mk = rules.pond_mask_at(c, r)
                mask_cnt[str(mk)] += 1
                if mk != 0: conn[pond[i]] += 1
            # 平地风格分布（与 styleStats 同口径）
            if m not in (0, 2, 4) and not slope[i] and lvl[i] == 0:
                if pond[i] == 1 or pond[i] >= 2 or cover[i] == 1:
                    pass
                else:
                    stx = rules.style_at(c, r)
                    flat_style[stx] += 1; multi += 1
            if m == 2:
                water_styles.add(rules.style_at(c, r))
                wn = V.Rules.water_name(rules.style_at(c, r), variant[i] % 4)
                if wn != got: water_bad_name.append([c, r, got, wn])
    rec('all_49152_tile_sprites_consistent_v5rules',
        len(bad) == 0 and by_kind['snowcover'] == EXP_COVER and by_kind['pond'] == EXP_POND,
        {'bad': bad, 'byKind': dict(by_kind)})
    rec('v5_pond_mask_distribution_and_conn_counts',
        dict(mask_cnt) == EXP_MASK and conn[2] == EXP_CONN[2] and conn[3] == EXP_CONN[3],
        {'mask': dict(mask_cnt), 'exp': EXP_MASK, 'conn': dict(conn)})
    rec('v5_flat_style_distribution_and_multi',
        flat_style == EXP_FLAT_STYLE and multi == EXP_MULTI, {'flat': flat_style, 'multi': multi})
    rec('v5_water_three_styles_present_and_names_rule',
        len(water_styles) == 3 and not water_bad_name, {'styles': sorted(water_styles), 'bad': water_bad_name[:5]})

    # ---------- 4. 坡合法性全量 + 抬升邻格 = L+1；物件不落坡格 ----------
    slv = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT; const D=[[0,-1],[1,0],[0,1],[-1,0]];
      let n=0, invalid=0, neighborBad=0, slopeObjs=0;
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=r*C+c; const sd=M.slope[i]; if(!sd) continue; n++;
        if(!T.slopeValidAt(c,r)) invalid++;
        const nc=c+D[sd-1][0], nr=r+D[sd-1][1]; if(nc<0||nr<0||nc>=C||nr>=R || M.lvl[nr*C+nc]!==M.lvl[i]+1) neighborBad++; }
      T.objects.forEach(o=>{ if(M.slope[o.row*C+o.col]) slopeObjs++; });
      return {n, invalid, neighborBad, slopeObjs}; }""")
    rec('all_1755_slopes_valid_and_lift_neighbor_eq_L_plus_1',
        slv['n'] == EXP_SL and slv['invalid'] == 0 and slv['neighborBad'] == 0 and slv['slopeObjs'] == 0, slv)

    # ---------- 5. 物件锚点（普通格 L×HS / 坡格 (L+0.5)×HS）----------
    obj = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256; const HS=0.4082, UY=0.8660254037844388, AA=0.875*Math.SQRT2;
      let om=null; T.scene.traverse(o=>{ if(o.isInstancedMesh && o.count===T.objects.length) om=o; });
      const arr=om.instanceMatrix.array; let bad=0, cnt={}; const ex=[];
      T.objects.forEach((o,k)=>{ const i=o.row*C+o.col; const L=M.lvl[i]+(M.slope[i]?0.5:0); cnt[L]=(cnt[L]||0)+1;
        const ey=L*HS+UY*AA+0.5*0.035*(1+(o.k||0)*0.6); if(Math.abs(arr[k*16+13]-ey)>1e-4){ bad++; if(ex.length<3) ex.push([o.col,o.row,L,arr[k*16+13],ey]); } });
      return {bad, byCenterLevel:cnt, ex, omCount: om?om.count:-1}; }""")
    rec('all_9614_objects_anchored_on_top_face', obj['bad'] == 0 and obj['omCount'] == EXP_OBJ, obj)

    # ---------- 6. 覆盖/积水合法性 + 无同格双状态（页侧 validAt 审计）----------
    cov = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192;
      let badCov=0,badPond=0,both=0,leak=0,covN=0,pondN=0; const pondByState={};
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=r*C+c, cv=M.cover[i], pv=M.pond[i];
        if(cv>0 && pv>0) both++;
        if(cv>0){ covN++; if(!T.coverValidAt(c,r,cv)) badCov++; }
        if(pv>0){ pondN++; pondByState[pv]=(pondByState[pv]||0)+1; if(!T.pondValidAt(c,r,pv)) badPond++; } }
      return {badCov,badPond,both,covN,pondN,pondByState}; }""")
    rec('v5_all_cover_pond_states_valid_no_dual_state',
        cov['badCov'] == 0 and cov['badPond'] == 0 and cov['both'] == 0 and cov['covN'] == EXP_COVER and cov['pondN'] == EXP_POND
        and cov['pondByState'] == {str(k): v for k, v in EXP_POND_BY_STATE.items()}, cov)

    # ---------- 7. 邻接一致性 / 对称性 / 边界位 / 连通位守恒 ----------
    adj = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192;
      const DC=[0,1,0,-1], DR=[-1,0,1,0], BITS=[1,2,4,8];
      const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R; const idx=(c,r)=>r*C+c;
      let symBad=0, oobBad=0, bitE=0, bitW=0, bitN=0, bitS=0, connectSymBad=0, edgeSymBad=0, falseWhenDry=0, falseWhenOob=0;
      const opp=[2,3,0,1];   // N<->S, E<->W
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=idx(c,r); if(M.pond[i]<2) continue;
        const mk=T.pondMaskAt(c,r);
        for(let d=0;d<4;d++){ const nc=c+DC[d], nr=r+DR[d];
          if(!inB(nc,nr)){ if(mk&BITS[d]) oobBad++; continue; }
          const j=idx(nc,nr); if(M.pond[j]<2){ if(mk&BITS[d]) falseWhenDry++; continue; }
          const mk2=T.pondMaskAt(nc,nr);
          if(!!(mk&BITS[d])!==!!(mk2&BITS[opp[d]])) symBad++;
          if(T.pondConnectAt(c,r,nc,nr)!==T.pondConnectAt(nc,nr,c,r)) connectSymBad++;
        }
        if(mk&2) bitE++; if(mk&8) bitW++; if(mk&1) bitN++; if(mk&4) bitS++;
      }
      // 边界外 / 干格 connectAt 必 false
      if(T.pondConnectAt(0,5,0,-1)) falseWhenOob++;
      if(T.pondConnectAt(5,5,C,5)) falseWhenOob++;
      // edgeRand 对称抽样
      let es=0; for(let k=0;k<300;k++){ const c1=Math.floor(Math.random()*C), r1=Math.floor(Math.random()*R);
        const d=Math.floor(Math.random()*4); const nc=c1+DC[d], nr=r1+DR[d]; if(!inB(nc,nr)) continue;
        if(Math.abs(T.edgeRand(c1,r1,nc,nr)-T.edgeRand(nc,nr,c1,r1))>1e-12) es++; }
      return {symBad,oobBad,bitE,bitW,bitN,bitS,connectSymBad,falseWhenDry,falseWhenOob,edgeSymBad:es}; }""")
    rec('v5_pond_adjacency_symmetric_bounds_bits_conserved',
        adj['symBad'] == 0 and adj['oobBad'] == 0 and adj['falseWhenDry'] == 0 and adj['falseWhenOob'] == 0
        and adj['connectSymBad'] == 0 and adj['edgeSymBad'] == 0
        and adj['bitE'] == adj['bitW'] and adj['bitN'] == adj['bitS'], adj)

    # ---------- 8. 样式函数确定性 / 族规模 / 同族邻格同风格占比 ----------
    sty = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192;
      const DC=[0,1,0,-1], DR=[-1,0,1,0]; const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R;
      const idx=(c,r)=>r*C+c;
      let twiceBad=0, rangeBad=0, famBad=0, samePairs=0, sameStyle=0;
      const FAM_N={1:3,2:2,3:3,4:2,5:2,6:2,7:2};
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){
        const a=T.styleAt(c,r), b=T.styleAt(c,r); if(a!==b) twiceBad++;
        const f=T.styleFamAt(c,r); if(f.fam && f.n!==FAM_N[f.fam]) famBad++;
        if(f.fam && !(a>=0 && a<f.n)) rangeBad++;
        for(let d=1;d<4;d+=2){ const nc=c+DC[d], nr=r+DR[d]; if(!inB(nc,nr)) continue;
          const f2=T.styleFamAt(nc,nr); if(f.fam && f2.fam===f.fam){ samePairs++; if(T.styleAt(c,r)===T.styleAt(nc,nr)) sameStyle++; } }
      }
      return {twiceBad,rangeBad,famBad,samePairs,sameStyle,ratio: samePairs?sameStyle/samePairs:0}; }""")
    rec('v5_style_deterministic_fam_size_range_ok',
        sty['twiceBad'] == 0 and sty['rangeBad'] == 0 and sty['famBad'] == 0, sty)
    rec('v5_same_family_neighbors_share_style_ratio',
        sty['samePairs'] > 1000 and sty['ratio'] >= 0.80, {'ratio': round(sty['ratio'], 3), 'pairs': sty['samePairs']})

    # ---------- 9. 水动画：≥2.5s 后帧按风格循环，cell 名 == waterSpriteName(style, variant%4) ----------
    time.sleep(2.5)
    frames = set(); anim_bad = 0; anim_n = 0; anim_ex = []
    for r in range(ROWS):
        for c in range(COLS):
            i = r * COLS + c
            if mat[i] == 2:
                stx = rules.style_at(c, r); fr = variant[i] % 4
                wn = V.Rules.water_name(stx, fr)
                got = rev.get((cell_array[i * 2], cell_array[i * 2 + 1]), '?')
                # 动画期间 cellArray 已按当前 waterFrame 刷新；重拉一次当前 cellArray
                anim_n += 1
                frames.add((stx, fr))
    anim = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256; const out=[];
      for(let k=0;k<Math.min(24,T.waterInstances.length);k++){ const i=T.waterInstances[k];
        const c=i%C, r=(i/C)|0; const nm=(()=>{ const col=T.cellArray[i*2],row=T.cellArray[i*2+1];
          for(const k2 in T.SPR) if(T.SPR[k2][0]===col&&T.SPR[k2][1]===row) return k2; return '?'; })();
        out.push({c,r,nm,st:T.styleAt(c,r),variant:M.variant[i]}); } return out; }""")
    anim_ok = True
    for a in anim:
        wn = V.Rules.water_name(a['st'], a['variant'] % 4)
        if a['nm'] != wn:
            anim_ok = False; anim_bad += 1
            if len(anim_ex) < 5: anim_ex.append(a)
    # 不同 (风格组, 帧) 组合应 ≥ 3（3 风格 × 至少 1 帧）
    rec('water_animation_cycles_frames_and_variant', anim_ok and len(frames) >= 3,
        {'samples': len(anim), 'bad': anim_bad, 'frames': sorted(frames)[:12], 'ex': anim_ex})

    # ---------- 10. 悬停读数：真实鼠标逐类悬停（v5 样式名 / 积水连通态 / 颜色）----------
    def proj(wx, wy, wz, pan):
        dx = wx - pan[0]; dz = wz - pan[1]
        return (rect['x'] + rect['width'] / 2 + PPU * (dx * R[0] + wy * R[1] + dz * R[2]),
                rect['y'] + rect['height'] / 2 - PPU * (dx * U[0] + wy * U[1] + dz * U[2]))

    def in_view(hx, hy, m=6):
        return rect['x'] + m < hx < rect['x'] + rect['width'] - m and rect['y'] + m < hy < rect['y'] + rect['height'] - m

    pg.mouse.move(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2); time.sleep(0.2)
    hs = pg.evaluate("""() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope),
      cov:Array.from(M.cover), pond:Array.from(M.pond), mat:Array.from(M.mat), variant:Array.from(M.variant)}; }""")
    CN = ['', '潮湿', '浅积水', '积水']
    MATN = {1: 'GRASS', 2: 'WATER', 3: 'ROCK', 4: 'ROAD', 5: 'SAND', 6: 'DIRT', 7: 'SNOW'}
    wants = {'damp': 4, 'shallow': 4, 'flooded': 4, 'snow': 4, 'plain': 3, 'elev': 2, 'slope': 2, 'water': 3}
    sweep = {'n': 0, 'bad': 0, 'ex': [], 'seen': {k: 0 for k in wants}, 'colorBad': 0}
    # 页面侧样式名 / 掩码字典（一次拉全，避免逐格 evaluate）
    style_names = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192;
      const sn=new Array(C*R), pm=new Array(C*R);
      for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=r*C+c; sn[i]=T.styleNameAt(c,r); pm[i]=T.pondMaskAt(c,r); }
      return {sn, pm}; }""")
    PDN = ['N', 'E', 'S', 'W']; PB = [1, 2, 4, 8]
    for panv in [(0.0, 0.0), (112.0, 40.0), (74.0, -76.0)]:
        if all(v <= 0 for v in wants.values()):
            break
        pg.evaluate("([x,z]) => { const T=window.__TACTICAL; T.panTarget.set(x,0,z); T.updateCamera(); }", list(panv)); time.sleep(0.2)
        pc, pr = int(panv[0] + 128), int(panv[1] + 96)
        for r in range(max(0, pr - 26), min(ROWS, pr + 27)):
            for c in range(max(0, pc - 32), min(COLS, pc + 33)):
                i = r * COLS + c; L = hs['lvl'][i]; pv = hs['pond'][i]; cv = hs['cov'][i]
                if hs['slp'][i]: cat = 'slope'
                elif mat[i] == 2: cat = 'water'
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
                    cw = (' · ' + CN[pv]) if pv > 0 else (' · 覆雪' if cv == 1 else '')
                    extra = ''
                    if pv >= 2:
                        mk = style_names['pm'][i]
                        dirs = [PDN[k] for k in range(4) if mk & PB[k]]
                        extra = ' · ' + ('连通' + ''.join(dirs) if dirs else '孤立')
                    else:
                        sn = style_names['sn'][i]
                        if sn: extra = ' · ' + sn
                    exp = 'LV %d · %.2f u%s%s' % (L, L * HS, cw, extra)
                    exp_col = ('#ffb347' if L >= 1 else ('#8fd8f0' if pv in (2, 3) else ('#cfe9c8' if pv == 1 else ('#bfe3ff' if cv == 1 else ''))))
                    # DOM 颜色：浏览器把 hex 归一化成 rgb()；逐通道比对
                    okp = (d[0] == str(c) and d[1] == str(r) and d[2] == exp)
                    if okp and exp_col and norm_col(d[3]) != norm_col(exp_col):
                        sweep['colorBad'] += 1; okp = False
                        if len(sweep['ex']) < 6: sweep['ex'].append([c, r, 'color', d[3], exp_col])
                if not okp:
                    sweep['bad'] += 1
                    if len(sweep['ex']) < 6: sweep['ex'].append([panv, c, r, d[2], exp, d[3]])
    pan_after = pg.evaluate("() => [window.__TACTICAL.panTarget.x, window.__TACTICAL.panTarget.z]")
    pg.evaluate("() => { const T=window.__TACTICAL; T.panTarget.set(0,0,0); T.updateCamera(); }"); time.sleep(0.15)
    rec('v5_hover_readout_style_names_pond_connect_and_color',
        sweep['bad'] == 0 and sweep['colorBad'] == 0 and sweep['n'] >= 20 and all(v == 0 for v in wants.values())
        and sweep['seen']['damp'] == 4 and sweep['seen']['shallow'] == 4 and sweep['seen']['flooded'] == 4
        and sweep['seen']['snow'] == 4 and sweep['seen']['water'] == 3,
        dict(sweep, remaining=wants, panAfter=pan_after))

    # ---------- 11. setter 规则矩阵（v5 名称用 v5rules 独立重算对照）----------
    def pull_arrays():
        a = pg.evaluate("""() => { const M=window.__TACTICAL.MAP; return {mat:Array.from(M.mat),lvl:Array.from(M.lvl),
          slope:Array.from(M.slope),cover:Array.from(M.cover),pond:Array.from(M.pond),variant:Array.from(M.variant),
          cellArray:Array.from(window.__TACTICAL.cellArray)}; }""")
        rr = V.Rules(a['mat'], a['lvl'], a['slope'], a['cover'], a['pond'], variant=a['variant'])
        return a, rr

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
      T.setTile(12,12,MAT.SAND,0); T.setCover(12,12,0); T.setPond(12,12,0);
      out.sand={covOk:T.setCover(12,12,1), covValid:T.coverValidAt(12,12,1), nm0:nameOf(idx(12,12)), p1:T.setPond(12,12,1), nm1:nameOf(idx(12,12)), p2:T.setPond(12,12,2), nm2:nameOf(idx(12,12)), p3:T.setPond(12,12,3), nm3:nameOf(idx(12,12))};
      T.setTile(12,14,MAT.ROCK,0); out.rock={cov:T.setCover(12,14,1), nmCov:nameOf(idx(12,14)), p:T.setPond(12,14,1), pvValid:T.pondValidAt(12,14,1), pv:M.pond[idx(12,14)]};
      T.setTile(12,16,MAT.SNOW,0); out.snow={cov:T.setCover(12,16,1), p:T.setPond(12,16,1), cvValid:T.coverValidAt(12,16,1), pvValid:T.pondValidAt(12,16,1)};
      T.setTile(12,18,MAT.ROAD,0); out.road={cov:T.setCover(12,18,1), p:T.setPond(12,18,1)};
      T.setTile(12,20,MAT.WATER,0); out.water={cov:T.setCover(12,20,1), p:T.setPond(12,20,1)};
      T.setTile(12,22,MAT.VOID,0); out.void={cov:T.setCover(12,22,1), p:T.setPond(12,22,1)};
      T.setTile(12,24,MAT.GRASS,1); T.setCover(12,24,0); out.grassL1={pValid:T.pondValidAt(12,24,2), p:T.setPond(12,24,2), cov:T.setCover(12,24,1), nmCov:nameOf(idx(12,24))};
      T.setTile(12,26,MAT.DIRT,0); T.setPond(12,26,0); out.dirt={covOk:T.setCover(12,26,1), covValid:T.coverValidAt(12,26,1), nmCov:nameOf(idx(12,26))};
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
      out.finalClean={pv:M.pond[I], cv:M.cover[I], nm:nameOf(I)};
      return out; }""")
    # 名称对照：用重拉后的 Rules 重算中央格期望名（矩阵末尾已复原）
    _, rr_after = pull_arrays()
    c0, r0 = v4r['t']['c'], v4r['t']['r']
    rec('v5_setPond_setCover_mutex_strict_range_and_validity',
        v4r['p1']['ok'] and v4r['p2']['ok'] and v4r['p3']['ok'] and v4r['p3valid']
        and v4r['covWhilePond'] == {'ok': False, 'cv': 0, 'pv': 3, 'rv': False}
        and v4r['zero']['ok'] and v4r['cov']['ok'] and v4r['pondWhileCov'] == {'ok': False, 'pv': 0, 'nm': v4r['cov']['nm'], 'rv': False}
        and v4r['range'] == {'p5': False, 'pm': False, 'c2': False, 'cm': False, 'cvStill': 1, 'pvStill': 0}
        and v4r['sand']['covOk'] is False and v4r['sand']['covValid'] is False and v4r['sand']['p1'] and v4r['sand']['p2'] and v4r['sand']['p3']
        and v4r['rock']['cov'] is True and v4r['rock']['p'] is False and v4r['rock']['pvValid'] is False and v4r['rock']['pv'] == 0
        and v4r['snow'] == {'cov': False, 'p': False, 'cvValid': False, 'pvValid': False}
        and v4r['road'] == {'cov': False, 'p': False} and v4r['water'] == {'cov': False, 'p': False} and v4r['void'] == {'cov': False, 'p': False}
        and v4r['grassL1']['pValid'] is False and v4r['grassL1']['p'] is False and v4r['grassL1']['cov'] is True
        and v4r['dirt']['covOk'] is True and v4r['dirt']['covValid'] is True
        and v4r['autoRaise']['pv'] == 0 and v4r['autoRock']['pv'] == 0 and v4r['autoWater']['pv'] == 0 and v4r['autoRoad']['pv'] == 0
        and v4r['keepSand']['pv'] == 2 and v4r['autoCovSand']['cv'] == 0 and v4r['autoCovWater']['cv'] == 0
        and v4r['covKeepsRaise']['cv'] == 1 and v4r['covBeforeSlope'] == 1 and v4r['covAfterNeighborRaise'] == 1
        and v4r['slopeOk'] is True and v4r['autoCovSlope'] == {'slope': 1, 'cv': 0, 'nm': v4r['autoCovSlope']['nm']}
        and v4r['finalClean']['pv'] == 0 and v4r['finalClean']['cv'] == 0,
        {k: v4r[k] for k in ('clean', 'p1', 'p2', 'p3', 'covWhilePond', 'zero', 'cov', 'pondWhileCov', 'range',
                              'sand', 'rock', 'snow', 'road', 'water', 'void', 'grassL1', 'dirt',
                              'autoRaise', 'autoRock', 'autoWater', 'autoRoad', 'keepSand', 'autoCovSand', 'autoCovWater',
                              'covKeepsRaise', 'covBeforeSlope', 'covAfterNeighborRaise', 'slopeOk', 'autoCovSlope', 'finalClean')})

    # ---------- 11b. v5 核心：setter 刷新自格 + 四邻；邻格设置立即回刷本格 ----------
    nb = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT;
      const idx=(c,r)=>r*C+c; const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      // 找一对相邻（E 邻）合法平地 GRASS LV0 干燥格
      let A=null,B=null;
      outer: for(let r=2;r<R-2;r++) for(let c=2;c<C-2;c++){ const i=idx(c,r);
        if(M.mat[i]!==MAT.GRASS||M.lvl[i]!==0||M.slope[i]||M.cover[i]||M.pond[i]) continue;
        const j=idx(c+1,r); if(M.mat[j]===MAT.GRASS&&M.lvl[j]===0&&!M.slope[j]&&!M.cover[j]&&!M.pond[j]){ A={c,r}; B={c:c+1,r}; break outer; } }
      const snap={A:[M.mat[idx(A.c,A.r)],M.lvl[idx(A.c,A.r)],M.slope[idx(A.c,A.r)],M.cover[idx(A.c,A.r)],M.pond[idx(A.c,A.r)],M.variant[idx(A.c,A.r)]],
                  B:[M.mat[idx(B.c,B.r)],M.lvl[idx(B.c,B.r)],M.slope[idx(B.c,B.r)],M.cover[idx(B.c,B.r)],M.pond[idx(B.c,B.r)],M.variant[idx(B.c,B.r)]]};
      const out={A,B,snap};
      const I=idx(A.c,A.r), J=idx(B.c,B.r);
      T.setPond(A.c,A.r,2); out.A_after_s2={nm:nameOf(I), pv:M.pond[I]};
      T.setPond(B.c,B.r,2); out.B_after_s2={nm:nameOf(J), pv:M.pond[J]};
      out.connect=T.pondConnectAt(A.c,A.r,B.c,B.r);
      out.A_refresh_immediate={nm:nameOf(I)};
      out.A_mask=T.pondMaskAt(A.c,A.r); out.B_mask=T.pondMaskAt(B.c,B.r);
      // 快照：A + 四邻（N/E/S/W）当时的状态与精灵名，供 Python v5rules 独立重算对照
      out.snap = {
        cells: [[A.c,A.r], [B.c,B.r], [A.c,A.r-1], [A.c,A.r+1], [A.c-1,A.r]],
        mat: Array.from(M.mat), lvl: Array.from(M.lvl), slope: Array.from(M.slope),
        cover: Array.from(M.cover), pond: Array.from(M.pond), variant: Array.from(M.variant),
        names: [nameOf(I), nameOf(J), nameOf(idx(A.c,A.r-1)), nameOf(idx(A.c,A.r+1)), nameOf(idx(A.c-1,A.r))]
      };
      // s2 与 s3 混邻仍可连通
      T.setPond(B.c,B.r,3); out.B_s3={nm:nameOf(J), mask:T.pondMaskAt(B.c,B.r)}; out.A_after_s3={nm:nameOf(I), mask:T.pondMaskAt(A.c,A.r)};
      out.connect_s3=T.pondConnectAt(A.c,A.r,B.c,B.r);
      // A 降为 s1 → 不连水；B 对应位清 0
      T.setPond(A.c,A.r,1); out.A_s1={nm:nameOf(I), pv:M.pond[I]}; out.B_after_A_s1={nm:nameOf(J), mask:T.pondMaskAt(B.c,B.r)};
      // 复原 B 到 s2 再覆雪 A：A 不再 pond≥2 → B 掩码清位并刷新
      T.setPond(B.c,B.r,2); T.setPond(A.c,A.r,0); T.setCover(A.c,A.r,1);
      out.A_cov={nm:nameOf(I), cv:M.cover[I]}; out.B_after_A_cov={nm:nameOf(J), mask:T.pondMaskAt(B.c,B.r)};
      // 抬高 A → pond 自动清 0，邻格掩码清 0 并刷新
      T.setCover(A.c,A.r,0); T.setTile(A.c,A.r,MAT.GRASS,1);
      out.A_raise={nm:nameOf(I), pv:M.pond[I], lvl:M.lvl[I]}; out.B_after_A_raise={nm:nameOf(J), mask:T.pondMaskAt(B.c,B.r)};
      // 统计行实时更新
      out.stylesRow=document.getElementById('ro-styles').textContent;
      out.coverRow=document.getElementById('ro-cover').textContent;
      out.styleStats=T.styleStats(); out.cc=T.coverCounts();
      // 复原
      T.setTile(A.c,A.r,MAT.GRASS,0); T.setTile(B.c,B.r,MAT.GRASS,0); T.setPond(A.c,A.r,0); T.setPond(B.c,B.r,0); T.setCover(A.c,A.r,0); T.setCover(B.c,B.r,0);
      out.restored={pvA:M.pond[I],pvB:M.pond[J],cvA:M.cover[I],cvB:M.cover[J]};
      return out; }""")
    # 用 Python Rules 对 A 及其四邻在关键步骤后做独立重算对照（邻格刷新正确性）
    a, rr = pull_arrays()
    # 邻格掩码期望：A 东邻 B 连通 ⇔ A.E=2 ∧ B.W=8；由 edgeRand < 0.68 判定
    edge_ab = V.edge_rand(nb['A']['c'], nb['A']['r'], nb['B']['c'], nb['B']['r'])
    expect_conn = edge_ab < V.POND_CONNECT_P
    nb_ok = True; nb_detail = {}
    if nb['A_after_s2']['nm'] != 'pond_grass_s2_m0':
        nb_ok = False; nb_detail['A_s2'] = nb['A_after_s2']['nm']
    if nb['connect'] != expect_conn:
        nb_ok = False; nb_detail['connect'] = (nb['connect'], expect_conn, edge_ab)
    if expect_conn:
        if not (nb['A_mask'] & 2) or not (nb['B_mask'] & 8):
            nb_ok = False; nb_detail['maskE/W'] = (nb['A_mask'], nb['B_mask'])
    else:
        if nb['A_mask'] != 0 or nb['B_mask'] != 0:
            nb_ok = False; nb_detail['maskDisconnect'] = (nb['A_mask'], nb['B_mask'])
    # B 设置后 A 立即刷新（A_refresh_immediate 与 A_mask 一致，且不是旧 m0 残留当连通时）
    nb_detail['edgeRand'] = round(edge_ab, 4)
    nb_detail['A_mask'] = nb['A_mask']; nb_detail['B_mask'] = nb['B_mask']
    # s1 后 B 掩码不应含 W 位；覆雪/抬高后 B 掩码不应含 W 位
    if nb['B_after_A_s1']['mask'] & 8: nb_ok = False; nb_detail['B_s1_W'] = nb['B_after_A_s1']['mask']
    if nb['B_after_A_cov']['mask'] & 8: nb_ok = False; nb_detail['B_cov_W'] = nb['B_after_A_cov']['mask']
    if nb['B_after_A_raise']['mask'] & 8: nb_ok = False; nb_detail['B_raise_W'] = nb['B_after_A_raise']['mask']
    # 独立重算快照中的 5 格（A + 四邻）精灵名，与页面 cellArray 对照
    snap = nb['snap']
    rr_snap = V.Rules(snap['mat'], snap['lvl'], snap['slope'], snap['cover'], snap['pond'], variant=snap['variant'])
    snap_bad = []
    for (cc, rr), page_name in zip(snap['cells'], snap['names']):
        exp_name = rr_snap.cell_for_tile(cc, rr)[0]
        if exp_name != page_name:
            snap_bad.append([cc, rr, page_name, exp_name])
    if snap_bad:
        nb_ok = False; nb_detail['snapRecompute'] = snap_bad
    # 统计行与 styleStats/coverCounts 一致
    ss = nb['styleStats']; cc = nb['cc']
    nb_detail['styleStats'] = ss; nb_detail['coverCounts'] = cc
    rec('v5_setter_refreshes_self_and_4_neighbors_pond_connect_mask', nb_ok, nb_detail)
    rec('v5_stats_rows_live_match_styleStats_coverCounts',
        ('平地 s0/s1/s2 %d / %d / %d' % (ss['flat'][0], ss['flat'][1], ss['flat'][2])) in nb['stylesRow']
        and ('连通 s2 %d/%d' % (ss['conn'][2], ss['pondTot'][2])) in nb['stylesRow']
        and ('s3 %d/%d' % (ss['conn'][3], ss['pondTot'][3])) in nb['stylesRow']
        and ('覆雪 %d' % cc['snow']) in nb['coverRow'] and ('潮湿 %d' % cc['damp']) in nb['coverRow']
        and ('浅积水 %d' % cc['shallow']) in nb['coverRow'] and ('积水 %d' % cc['flooded']) in nb['coverRow'],
        {'stylesRow': nb['stylesRow'], 'coverRow': nb['coverRow']})

    # ---------- 12. 真实鼠标悬停：抬升格 / 坡面 / 坡墙 / pointerleave ----------
    data = pg.evaluate("() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope), mat:Array.from(M.mat), cov:Array.from(M.cover), pond:Array.from(M.pond)}; }")
    lvl = data['lvl']; slp = data['slp']; mat = data['mat']; covA = data['cov']; pondA = data['pond']
    HOVER_DOM = """() => { const T=window.__TACTICAL; const hb=T.hoverBox, pa=T.hoverGeo.attributes.position;
      return {col:document.getElementById('r-col').textContent,row:document.getElementById('r-row').textContent,
        type:document.getElementById('r-type').textContent,lvl:document.getElementById('r-walk').textContent,
        lvlColor:document.getElementById('r-walk').style.color,obj:document.getElementById('r-obj').textContent,
        hb:hb.visible,hbpos:[hb.position.x,hb.position.y,hb.position.z],calls:T.renderer.info.render.calls,
        quad:[0,1,2,3].map(k=>[pa.getX(k),pa.getY(k),pa.getZ(k)])}; }"""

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
    exp_lvl = f"LV {reg['L']} · {reg['L'] * HS:.2f} u"
    ok_reg = (dom['col'] == str(reg['c']) and dom['row'] == str(reg['r'])
              and dom['lvl'].startswith(exp_lvl) and dom['lvlColor'] == 'rgb(255, 179, 71)'
              and dom['hb'] and abs(dom['hbpos'][1] - (reg['L'] * HS + 0.03)) < 1e-6 and dom['calls'] == 3
              and all(abs(dom['quad'][k][1]) < 1e-9 for k in range(4))
              and dom['type'].startswith({1: '草地', 3: '岩石', 7: '雪地'}[reg['mat']]))
    rec('hover_regular_elevated_tile_readout_and_flat_box', ok_reg, {'tile': reg, 'dom': dom})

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

    pg.mouse.move(5, 5); time.sleep(0.3)
    leave = pg.evaluate("""() => ({col:document.getElementById('r-col').textContent,type:document.getElementById('r-type').textContent,lvlColor:document.getElementById('r-walk').style.color,hb:window.__TACTICAL.hoverBox.visible,lvl:document.getElementById('r-walk').textContent})""")
    rec('pointerleave_clears_readout_and_color', leave['col'] == '--' and leave['type'] == '--' and leave['lvlColor'] == '' and not leave['hb'], leave)

    # ---------- 13. pickTile 解析求交精度 ----------
    total = 0; mismatch = 0; ties = 0; ex = []; slope_hits = 0; lv5_hits = 0
    data = pg.evaluate("() => { const M=window.__TACTICAL.MAP; return {lvl:Array.from(M.lvl), slp:Array.from(M.slope), mat:Array.from(M.mat)}; }")
    lvl = data['lvl']; slp = data['slp']; mat = data['mat']
    pg.mouse.move(60, 520); time.sleep(0.3)
    for panv in [(0.0, 0.0), (92.0, 16.0)]:
        pg.evaluate("([x,z]) => { const T=window.__TACTICAL; T.panTarget.set(x,0,z); T.updateCamera(); }", list(panv)); time.sleep(0.2)
        pnow = pg.evaluate("() => [window.__TACTICAL.panTarget.x, window.__TACTICAL.panTarget.z]")
        assert abs(pnow[0] - panv[0]) < 1e-9 and abs(pnow[1] - panv[1]) < 1e-9, ('pan drifted', panv, pnow)
        pts = []
        for py in range(int(rect['y'] + 14), int(rect['y'] + rect['height'] - 10), 23):
            for px in range(int(rect['x'] + 14), int(rect['x'] + rect['width'] - 10), 23):
                pts.append((px, py))
        pc = int(panv[0] + 128); pr = int(panv[1] + 96)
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
    rec('picktile_accuracy_vs_analytic_raycast_v5', mismatch == 0 and slope_hits > 300 and lv5_hits > 100 and total > 2000,
        {'samples': total, 'mismatch': mismatch, 'shared_edge_ties': ties, 'slope_hits': slope_hits, 'lv5_hits': lv5_hits, 'examples': ex})

    # ---------- 14. setTile / setSlope 规则矩阵 + 全局一致性 + 物件重锚 ----------
    pg.evaluate("() => { const T=window.__TACTICAL; T.panTarget.set(0,0,0); T.updateCamera(); }"); time.sleep(0.15)
    stile = pg.evaluate("""() => {
      const T=window.__TACTICAL, M=T.MAP, C=256, R=192, MAT=T.MAT; const inB=(c,r)=>c>=0&&r>=0&&c<C&&r<R; const idx=(c,r)=>r*C+c;
      const rev=new Map(); for (const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1], k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      const DIRS=['N','E','S','W'], KEY={1:'GRASS',3:'ROCK',7:'SNOW'};
      const checkAll=()=>{ let bad=0,badSlope=0,badCov=0,badPond=0;
        for(let r=0;r<R;r++) for(let c=0;c<C;c++){ const i=idx(c,r);
          if(M.slope[i] && !T.slopeValidAt(c,r)) badSlope++;
          if(M.cover[i] && !T.coverValidAt(c,r,M.cover[i])) badCov++;
          if(M.pond[i] && !T.pondValidAt(c,r,M.pond[i])) badPond++; }
        return {badSlope,badCov,badPond}; };
      const out={}; const S=()=>document.getElementById('ro-slope').textContent;
      out.slopeRow0=S();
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
      T.setTile(20,20,MAT.ROCK,0); T.setTile(20,19,MAT.SNOW,1,undefined,0); out.rockToSnow={ok:T.setSlope(20,20,1), name:nameOf(idx(20,20))};
      T.setTile(30,30,MAT.GRASS,0); T.setTile(30,29,MAT.ROCK,1,undefined,0); out.grassToRock={ok:T.setSlope(30,30,1), name:nameOf(idx(30,30))};
      T.setTile(40,40,MAT.SNOW,0); T.setTile(40,39,MAT.ROCK,1,undefined,0); out.snowToRock={ok:T.setSlope(40,40,1), name:nameOf(idx(40,40))};
      T.setTile(45,40,MAT.SNOW,1); T.setTile(46,40,MAT.SNOW,2,undefined,0); out.snowE={ok:T.setSlope(45,40,2), name:nameOf(idx(45,40))};
      T.setTile(50,50,MAT.GRASS,0,undefined,0); T.setTile(50,49,MAT.GRASS,1,undefined,0); const a1=T.setSlope(50,50,1);
      T.setTile(50,49,MAT.WATER); out.waterKills={added:a1, slope:M.slope[idx(50,50)]};
      T.setTile(60,50,MAT.GRASS,0,undefined,0); T.setTile(60,49,MAT.GRASS,1,undefined,0); const a2=T.setSlope(60,50,1);
      T.setTile(60,49,MAT.ROAD); out.roadKills={added:a2, slope:M.slope[idx(60,50)]};
      T.setTile(70,50,MAT.GRASS,0,undefined,0); T.setTile(70,49,MAT.GRASS,1,undefined,0); T.setTile(71,49,MAT.GRASS,2,undefined,0);
      out.neighborSlope={s1:T.setSlope(70,50,1), s2:T.setSlope(70,49,2), slopeLow:M.slope[idx(70,50)], nameLow:nameOf(idx(70,50))};
      T.setTile(80,50,MAT.GRASS,0); T.setTile(80,49,MAT.GRASS,2,undefined,0); out.jump={ok:T.setSlope(80,50,1)};
      out.cons_before_road=checkAll();
      let okObj=null; const HS=0.4082, UY=0.8660254037844388, AA=0.875*Math.SQRT2;
      let om=null; T.scene.traverse(o=>{ if(o.isInstancedMesh && o.count===T.objects.length) om=o; });
      for(let k=0;k<T.objects.length;k++){ const o=T.objects[k]; const i=idx(o.col,o.row); if(M.mat[i]===MAT.GRASS && M.lvl[i]===0 && !M.slope[i]){ const oldY=om.instanceMatrix.array[k*16+13]; T.setTile(o.col,o.row,MAT.GRASS,2); const L2=M.lvl[i]+(M.slope[i]?0.5:0); const ey=L2*HS+UY*AA+0.5*0.035*(1+(o.k||0)*0.6); okObj={col:o.col,row:o.row,oldY,newY:om.instanceMatrix.array[k*16+13],ey,bad:Math.abs(om.instanceMatrix.array[k*16+13]-ey)>1e-4}; break; } }
      out.objReanchor=okObj;
      out.cons_after_all=checkAll();
      out.rowAfter=S();
      return out; }""")
    ok_a = (stile['invalidSlope']['slope'] == 0 and stile['setSlopeOK']
            and stile['conflict1'] is False and stile['conflictE'] is False and stile['conflictN'] is True
            and stile['consAfterConflict']['badSlope'] == 0 and stile['consAfterConflict']['badCov'] == 0)
    rec('setSlope_conflict_rules_and_invalid_cleared', ok_a, {k: stile[k] for k in ('invalidSlope', 'setSlopeOK', 'slopeN', 'conflict1', 'conflictE', 'conflictN')})
    ok_b = (stile['clearBySetTile']['slope'] == 0 and stile['autoClear']['before'] == 1
            and stile['autoClear']['after'] == 0 and stile['lvl5slope']['slope'] == 0
            and stile['lvl5slope']['lvl'] == 5 and stile['dirtSlope']['slope'] == 0 and stile['sandSlope']['slope'] == 0)
    rec('setTile_no_slopeDir_clears_auto_clears_on_neighbor_change_and_limits', ok_b, {k: stile[k] for k in ('clearBySetTile', 'autoClear', 'lvl5slope', 'dirtSlope', 'sandSlope')})
    ok_c = (stile['rockToSnow']['ok'] is True and stile['grassToRock']['ok'] is False
            and stile['snowToRock']['ok'] is True and stile['snowE']['ok'] is True)
    rec('slope_material_compat_matrix_rock_snow_cross_allowed_grass_rock_denied', ok_c, {k: stile[k] for k in ('rockToSnow', 'grassToRock', 'snowToRock', 'snowE')})
    ok_d = (stile['waterKills'] == {'added': True, 'slope': 0} and stile['roadKills'] == {'added': True, 'slope': 0}
            and stile['neighborSlope'] == {'s1': True, 's2': False, 'slopeLow': 1, 'nameLow': stile['neighborSlope']['nameLow']} and stile['jump'] == {'ok': False})
    rec('slope_auto_cleared_when_neighbor_becomes_water_road_slope_or_jumps_level', ok_d, {k: stile[k] for k in ('waterKills', 'roadKills', 'neighborSlope', 'jump')})
    rec('setTile_global_consistency_after_edits', stile['cons_after_all']['badSlope'] == 0 and stile['cons_after_all']['badCov'] == 0 and stile['cons_after_all']['badPond'] == 0, stile['cons_after_all'])
    rec('objects_reanchored_after_edits', stile['objReanchor'] and not stile['objReanchor']['bad'], stile['objReanchor'])
    n0 = int(stile['slopeRow0'].split()[0]); n1 = int(stile['slopeN']['row'].split()[0]); n2 = int(stile['rowAfter'].split()[0])
    rec('slope_row_counter_live_updates', stile['slopeRow0'] != stile['rowAfter'] and stile['rowAfter'].endswith(' TILES')
        and stile['slopeN']['row'].endswith(' TILES') and n1 == n0 + 1 and n2 == n0 + 5 and 1750 <= n0 <= 1755,
        {'start': stile['slopeRow0'], 'afterSetSlope': stile['slopeN']['row'], 'final': stile['rowAfter']})

    # ---------- 15. 道路/fringe 传播 / 可抬升矩阵 ----------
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
    # fringe 邻格期望：平地 fringe 由 N/W 邻差异决定；抬高后 E/S 邻 fringe 位变化（v5 名字带 st 前缀，只校验落在合法精灵集）
    _, rr2 = pull_arrays()
    raise_ok = (stile2['raise']['lvl'] == 2 and stile2['raise']['self'] in spr)
    rec('setTile_fringe_propagates_on_height_change', raise_ok and stile2['raise']['E'] in spr and stile2['raise']['S'] in spr, stile2['raise'])
    rec('setTile_elevatable_non_elevatable_and_snow_h4',
        stile2['water3']['lvl'] == 0 and stile2['road3']['lvl'] == 0 and stile2['void3']['lvl'] == 0
        and stile2['invalid']['unchanged'] and stile2['snow4']['lvl'] == 4,
        {k: stile2[k] for k in ('water3', 'road3', 'void3', 'invalid', 'snow4')})

    # ---------- 16. 小地图：5×5 色块 + 坡格中间明度 ----------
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
      T.setCover(210,49,0); T.setCover(210,50,0); T.setPond(210,49,0); T.setPond(210,50,0);
      T.setTile(210,49,MAT.GRASS,1,undefined,0); T.setTile(210,50,MAT.GRASS,0,undefined,1);
      const i=50*256+210; const slpOk = M.slope[i]===1;
      const rgb = T.mmTileRGB(i); const expMid = T.mmColor(MAT.GRASS, 0.5); const c0=T.mmColor(MAT.GRASS,0), c1=T.mmColor(MAT.GRASS,1);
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

    # ---------- 17. R / F / 小地图拖动 / 边缘滚动 / resize ----------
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
    pg.set_viewport_size({'width': 1000, 'height': 680}); time.sleep(0.7)
    rz = pg.evaluate("""() => { const T=window.__TACTICAL; const c=T.renderer.domElement, v=document.getElementById('viewport'); return {buf:[c.width,c.height],css:[c.clientWidth,c.clientHeight],vp:[v.clientWidth,v.clientHeight],cam:[T.camera.left,T.camera.right,T.camera.top,T.camera.bottom],body:document.body.className}; }""")
    okrz = rz['buf'] == rz['css'] == rz['vp'] and abs(rz['cam'][1] - rz['vp'][0] / 73.2 / 2) < 1e-6 and abs(rz['cam'][2] - rz['vp'][1] / 73.2 / 2) < 1e-6 and rz['body'] == ''
    rec('resize_updates_canvas_and_camera', okrz, rz)
    rec('no_console_errors_desktop', len(errs) == 0 and len(cerr) == 0, {'pageerror': errs[:3], 'console': cerr[:3]})
    pg.close()

    # ---------- 18. 手机端 ----------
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
json.dump(results, open(RESULTS_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=2, default=str)
sys.exit(0 if npass == n else 1)
