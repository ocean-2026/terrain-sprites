#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""terrain-sprites v6 全量回归（离线断言并入 + 干净副本复现 + 无头浏览器桌面/手机）。

  A. offline_check_v6.main()：图集/JSON 结构、命名元数据、v0 白名单回归、SEAM 新公式、
     变体多样性/alpha、variant_at 纯位置规则、源码常量核对。
  B. 干净副本复现：复制到 work/repro_v6（排除 __pycache__/*.pyc/.git），跑 gen + build_demo_html，
     与项目 build/ 逐字节 md5 比对；结果写 verify/cleanroom_v6.json。
  C. HTML 静态：title / BUILD 1.1.0 / ATLAS 32×26·822 SPR / 内嵌当前图集。
  D. 浏览器：console·pageerror、__TACTICAL 导出齐全、variantStats 文本与接口一致、
     初始统计（材质/层级/坡/物件/覆雪/积水/掩码/连通/水·路·覆雪柱·潮湿 风格分布）、
     49152 格独立重算（v6rules oracle）逐格精灵名一致、悬停读数后缀、setter 刷新、
     桌面视口不裁切、手机竖屏无横向溢出。

结果写 verify/final_verify_v6_results.json；stdout/stderr tee 到 verify/final_verify_v6.log。
"""
import os, sys, json, time, math, re, shutil, subprocess, hashlib, io
from collections import OrderedDict, Counter

ROOT = '/home/user/Doubao/chats/38461200079432194/terrain-sprites'
WORK = '/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000DQdrYQSc/work'
REPRO = WORK + '/repro_v6'
os.makedirs(WORK, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HTML = 'file://' + ROOT + '/tactical_grid_sprites.html'
COLS, ROWS = 256, 192
results = OrderedDict()

LOG_PATH = ROOT + '/verify/final_verify_v6.log'
RESULTS_PATH = ROOT + '/verify/final_verify_v6_results.json'
CLEAN_PATH = ROOT + '/verify/cleanroom_v6.json'


class Tee(io.TextIOWrapper):
    def __init__(self, *streams):
        super().__init__(streams[0].buffer, encoding='utf-8')
        self._streams = streams

    def write(self, data):
        for s in self._streams:
            try:
                s.write(data); s.flush()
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
    # 增量落盘：即便进程被外部信号终止，已完成的检查仍持久化在结果文件中
    json.dump(results, open(RESULTS_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=2, default=str)


def _salt_eq(salt):
    try:
        if isinstance(salt, str):
            salt = int(salt, 16) if salt.lower().startswith('0x') else int(salt)
        return int(salt) == 0x76AF31C3
    except Exception:
        return False


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# 期望统计（v5 不变量 + v6 新增族风格分布；来源见任务契约与实测）
EXP_MC = {'1': 30285, '2': 5579, '3': 6041, '4': 978, '5': 1888, '6': 1854, '7': 2527}
EXP_LC = {'0': 30967, '1': 7323, '2': 4781, '3': 3404, '4': 1976, '5': 701}
EXP_SL = 1755; EXP_OBJ = 9614; EXP_COVER = 2092
EXP_POND = {'1': 1524, '2': 820, '3': 350}
EXP_MASK = {'0': 161, '1': 84, '2': 71, '3': 56, '4': 89, '5': 67, '6': 64, '7': 69,
            '8': 76, '9': 63, '10': 49, '11': 65, '12': 50, '13': 71, '14': 65, '15': 70}
EXP_CONN = {2: 690, 3: 319}
EXP_WATER = [1871, 1652, 2056]; EXP_ROAD = [468, 510]
EXP_SNOWCOL = [956, 1136]; EXP_DAMP = [827, 697]
EXP_FLAT_STYLE = [6297, 7195, 7657]; EXP_COL_STYLE = [6932, 7973]
EXP_VARIANT = [16591, 16607, 6407, 5644]
EXP_CALLS = 2; EXP_TRIS = 117532

# =====================================================================
# A. 离线断言
# =====================================================================
import offline_check_v6
off_results = offline_check_v6.main()
results.update(off_results)

# =====================================================================
# B. 干净副本复现（独立实现，不 import 生成器）
# =====================================================================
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

REPRO_RELS = ['build/terrain_atlas.png', 'build/terrain_atlas.json', 'build/terrain_atlas_labeled.png',
              'build/terrain_map_preview.png', 'build/terrain_map_preview_2x.png', 'tactical_grid_sprites.html']
same = {}
for rel in REPRO_RELS:
    pa, pb = ROOT + '/' + rel, REPRO + '/' + rel
    same[rel] = os.path.exists(pb) and md5(pa) == md5(pb)
clean = {
    'gen_returncode': r1.returncode, 'build_returncode': r2.returncode,
    'gen_sec': round(t1 - t0, 2), 'build_sec': round(t2 - t1, 2),
    'md5': {rel: md5(ROOT + '/' + rel) for rel in REPRO_RELS},
    'byte_identical': same,
    'stderr_tail': (r1.stderr or r2.stderr)[-300:],
}
json.dump(clean, open(CLEAN_PATH, 'w'), ensure_ascii=False, indent=2)
rec('repro_gen_and_build_byte_identical',
    r1.returncode == 0 and r2.returncode == 0 and all(same.values()),
    {'gen_sec': clean['gen_sec'], 'build_sec': clean['build_sec'], 'same': same, 'stderr': clean['stderr_tail']})

# =====================================================================
# C. HTML 静态
# =====================================================================
J = json.load(open(ROOT + '/build/terrain_atlas.json', encoding='utf-8'))
html = open(ROOT + '/tactical_grid_sprites.html', encoding='utf-8').read()
import base64
atlas_b64 = base64.b64encode(open(ROOT + '/build/terrain_atlas.png', 'rb').read()).decode('ascii')
rec('html_embeds_current_atlas_png_base64', ('data:image/png;base64,' + atlas_b64) in html, len(atlas_b64))
rec('html_title_build_atlas_row',
    '<title>TACTICAL GRID // TERRAIN v6</title>' in html and 'BUILD 1.1.0' in html
    and '32×26 · 822 SPR' in html and '128 × 288' in html, None)
spr_names = [e['name'] for e in J['sprites']]
missing_in_html = [n for n in spr_names if n not in html]
rec('html_lists_all_822_sprite_names', len(spr_names) == 822 and not missing_in_html,
    {'n': len(spr_names), 'missing': missing_in_html[:8]})

# =====================================================================
# D. 浏览器
# =====================================================================
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)
from playwright.sync_api import sync_playwright
import v6rules as V

CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
EXPECTED_EXPORTS = ['variantAt', 'variantCountFor', 'variantCountAt', 'variantNameFor', 'variantNameAt',
                    'variantSpriteName', 'variantStats', 'updateVariantStats', 'pvari', 'VAR_SALT',
                    'VARIANT_INFO', 'styleNameFor']

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME,
                          args=['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=swiftshader',
                                '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 1440, 'height': 820}, device_scale_factor=1)
    errs, cerr = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:400]))
    pg.on('console', lambda m: cerr.append(m.text[:300]) if m.type == 'error' else None)
    pg.goto(HTML)
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__TACTICAL.MAP.objects.length>0", timeout=40000)
    time.sleep(2.2)

    # ---- 1. 导出键 / 常量 ----
    exp = pg.evaluate("""(keys) => { const T=window.__TACTICAL; const miss=keys.filter(k=>!(k in T));
      return {miss, salt: T.VAR_SALT, nSpr: Object.keys(T.SPR).length,
        pvariIsArr: T.pvari instanceof Uint8Array, pvariLen: T.pvari.length}; }""", EXPECTED_EXPORTS)
    rec('v6_exports_present_and_pvari',
        not exp['miss'] and exp['nSpr'] == 822 and exp['pvariIsArr'] and exp['pvariLen'] == COLS * ROWS
        and _salt_eq(exp['salt']),
        {'miss': exp['miss'], 'salt': exp['salt'], 'nSpr': exp['nSpr'], 'pvariLen': exp['pvariLen']})

    # ---- 2. 初始统计 ----
    st = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP; const mc={},lc={},cov={},pond={};
      let sc=0;
      for(let i=0;i<M.mat.length;i++){ mc[M.mat[i]]=(mc[M.mat[i]]||0)+1; lc[M.lvl[i]]=(lc[M.lvl[i]]||0)+1;
        if(M.slope[i])sc++; if(M.cover[i])cov[M.cover[i]]=(cov[M.cover[i]]||0)+1; if(M.pond[i])pond[M.pond[i]]=(pond[M.pond[i]]||0)+1; }
      const objs=T.objects.length;
      const v=T.variantStats();
      const rovar=document.getElementById('ro-variants').textContent;
      return {mc,lc,slope:sc,cov,pond,objs,v,rovar,
        calls:T.renderer.info.render.calls,tris:T.renderer.info.render.triangles,
        status:document.getElementById('ro-status').textContent,
        slopeRow:document.getElementById('ro-slope').textContent,
        coverRow:document.getElementById('ro-cover').textContent,
        stylesRow:document.getElementById('ro-styles').textContent}; }""")
    rec('initial_map_stats_v6_invariants',
        st['mc'] == EXP_MC and st['lc'] == EXP_LC and st['slope'] == EXP_SL and st['objs'] == EXP_OBJ
        and st['cov'] == {'1': EXP_COVER} and st['pond'] == EXP_POND,
        {'mat': st['mc'], 'lvl': st['lc'], 'slope': st['slope'], 'objects': st['objs'], 'cover': st['cov'], 'pond': st['pond']})
    rec('drawcalls_2_and_triangles_117532', st['calls'] == EXP_CALLS and st['tris'] == EXP_TRIS,
        {'calls': st['calls'], 'tris': st['tris']})
    rec('variantStats_text_matches_interface',
        st['v'] == EXP_VARIANT and st['rovar'] == f'v0 {EXP_VARIANT[0]} · v1 {EXP_VARIANT[1]}\nv2 {EXP_VARIANT[2]} · v3 {EXP_VARIANT[3]}',
        {'v': st['v'], 'rovar': repr(st['rovar'])})

    # ---- 3. 全图 49152 格独立重算（v6rules oracle）----
    pull = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP;
      return {mat:Array.from(M.mat),lvl:Array.from(M.lvl),slope:Array.from(M.slope),cover:Array.from(M.cover),
        pond:Array.from(M.pond),variant:Array.from(M.variant),cellArray:Array.from(T.cellArray),
        SPR:Object.fromEntries(Object.entries(T.SPR)), objects:T.objects.map(o=>[o.col,o.row,o.name])}; }""")
    rules = V.Rules(pull['mat'], pull['lvl'], pull['slope'], pull['cover'], pull['pond'], variant=pull['variant'])
    rev = {(v[0], v[1]): k for k, v in pull['SPR'].items()}
    bad, by_kind = [], Counter()
    mask_cnt, conn = Counter(), {2: 0, 3: 0}
    water_st, road_st, snowcol_st, damp_st = [0, 0, 0], [0, 0], [0, 0], [0, 0]
    flat_st, col_st = [0, 0, 0], [0, 0]
    for r in range(ROWS):
        for c in range(COLS):
            i = r * COLS + c
            exp_name, exp_style, exp_mask, exp_fringe, exp_pv = rules.cell_for_tile(c, r)
            got = rev.get((pull['cellArray'][i * 2], pull['cellArray'][i * 2 + 1]), '?')
            if exp_name != got:
                if len(bad) < 8: bad.append([c, r, got, exp_name])
            m = pull['mat'][i]
            if exp_name.startswith('snowcover_'):
                by_kind['snowcover'] += 1
            elif exp_name.startswith('pond_'):
                by_kind['pond'] += 1
            elif m == 0:
                by_kind['void'] += 1
            else:
                by_kind['base'] += 1
            if pull['pond'][i] >= 2:
                mk = rules.pond_mask_at(c, r)
                mask_cnt[str(mk)] += 1
                if mk != 0: conn[pull['pond'][i]] += 1
            # 风格族/风格以 v6rules 的 style_fam_at/style_at 为准（与页面 styleFamAt/styleAt 同口径）
            fam, _, fm = rules.style_fam_at(c, r)
            st_n = rules.style_at(c, r)
            if fam == V.SF['FLAT']:
                flat_st[st_n] += 1
            elif fam == V.SF['COLUMN']:
                col_st[st_n] += 1
            elif fam == V.SF['WATER']:
                water_st[exp_style] += 1
            elif fam == V.SF['ROAD']:
                road_st[exp_style] += 1
            elif fam == V.SF['POND1']:
                damp_st[exp_style] += 1
            elif fam == V.SF['SNOWC']:
                snowcol_st[exp_style] += 1
    rec('all_49152_tile_sprites_consistent_v6rules',
        len(bad) == 0 and by_kind['snowcover'] == EXP_COVER and by_kind['pond'] == sum(EXP_POND.values()),
        {'bad': bad, 'byKind': dict(by_kind)})
    rec('v6_pond_mask_distribution_and_conn_counts',
        dict(mask_cnt) == EXP_MASK and conn[2] == EXP_CONN[2] and conn[3] == EXP_CONN[3],
        {'mask': dict(mask_cnt), 'conn': dict(conn)})
    rec('v6_water_road_snowcol_damp_style_distribution',
        water_st == EXP_WATER and road_st == EXP_ROAD and snowcol_st == EXP_SNOWCOL and damp_st == EXP_DAMP,
        {'water': water_st, 'road': road_st, 'snowcol': snowcol_st, 'damp': damp_st})
    # 页面侧 styleFamAt/styleAt 同口径复算，与 v6rules 互校（防规则镜像漂移）
    page_flatcol = pg.evaluate("""() => { const T=window.__TACTICAL;
      const flat=[0,0,0], col=[0,0];
      for(let r=0;r<192;r++) for(let c=0;c<256;c++){
        const f=T.styleFamAt(c,r), st=T.styleAt(c,r);
        if(f.fam===T.SF.FLAT) flat[st]++; else if(f.fam===T.SF.COLUMN) col[st]++;
      }
      return {flat, col}; }""")
    rec('v6_flat_column_style_distribution',
        flat_st == EXP_FLAT_STYLE and col_st == EXP_COL_STYLE
        and page_flatcol['flat'] == flat_st and page_flatcol['col'] == col_st,
        {'flat': flat_st, 'column': col_st, 'page_flat': page_flatcol['flat'],
         'page_col': page_flatcol['col'], 'exp_flat': EXP_FLAT_STYLE, 'exp_col': EXP_COL_STYLE})

    # ---- 4. 悬停读数一致性：相机矩阵投影到若干中央格 → 真实鼠标 → DOM 读数与 API/规则互校 ----
    hover_points = [(128, 96), (122, 92), (134, 100), (118, 100), (138, 92), (126, 104), (130, 88)]
    proj = pg.evaluate("""(pts) => { const T=window.__TACTICAL, M=T.MAP;
      const ci=T.camera.matrixWorldInverse.elements, cp=T.camera.projectionMatrix.elements;
      function mm(a,b){const o=[0,0,0,0];for(let i=0;i<4;i++)for(let j=0;j<4;j++)o[i]+=a[i*4+j]*b[j];return o;}
      const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
      for(const [c,r] of pts){ const i=r*256+c, L=M.lvl[i]; const v=[c+0.5-128, L*0.4082+0.02, r+0.5-96];
        const vi=mm(ci,[v[0],v[1],v[2],1]); const vc=mm(cp,vi);
        const ndcX=vc[0]/vc[3], ndcY=vc[1]/vc[3];
        const x=rect.left+(ndcX+1)/2*rect.width, y=rect.top+(1-ndcY)/2*rect.height;
        out.push({x,y,in: rect.left+8<x<rect.right-8 && rect.top+8<y<rect.bottom-8}); }
      return out; }""", hover_points)

    readout_bad, seen = [], {}
    for idx, (c, r) in enumerate(hover_points):
        pr = proj[idx]
        if not pr or not pr['in']:
            continue
        pg.mouse.move(pr['x'], pr['y']); time.sleep(0.05)
        d = pg.evaluate("""() => { const T=window.__TACTICAL;
          const col=+document.getElementById('r-col').textContent, row=+document.getElementById('r-row').textContent;
          const i=row*256+col, ci=T.cellArray[i*2], cj=T.cellArray[i*2+1]; let nm='?';
          for(const k in T.SPR){ if(T.SPR[k][0]===ci&&T.SPR[k][1]===cj){nm=k;break;} }
          return {col,row,nm,walk:document.getElementById('r-walk').textContent,
            sn:T.styleNameAt(col,row), vn:T.variantNameAt(col,row)}; }""")
        key = f"{d['col']},{d['row']}"
        seen[key] = d
        exp_name = rules.cell_for_tile(d['col'], d['row'])[0]
        # 水面帧 f 会随动画循环，比对时去掉帧号 _f\d，只校验族/材质/风格/变体一致
        _strip_f = lambda s: re.sub(r'_f\d+', '', s)
        if _strip_f(d['nm']) != _strip_f(exp_name):
            readout_bad.append(['sprite', key, d['nm'], exp_name])
        # DOM 读数：变体名非空时 walk 应含变体短名；变体名为空时 walk 不得追加变式/露岩后缀
        if d['vn'] and d['vn'] != d['sn']:
            short = d['vn'][len(d['sn']) + 1:] if d['vn'].startswith(d['sn'] + '·') else d['vn']
            if short not in d['walk']:
                readout_bad.append(['suffix', key, d['walk'], short])
        elif not d['vn'] and ('变式' in d['walk'] or '露岩' in d['walk']):
            readout_bad.append(['unexpected_suffix', key, d['walk']])
    rec('hover_readout_api_dom_consistent',
        not readout_bad and len(seen) >= 3,
        {'bad': readout_bad[:8], 'seen': {k: v['walk'] for k, v in seen.items()}})

    # ---- 5. setter 刷新：改材质后 pvari / variantStats / 文本 / 渲染同步 ----
    setter = pg.evaluate("""() => { const T=window.__TACTICAL, M=T.MAP, C=256, MAT=T.MAT;
      const idx=(c,r)=>r*C+c; const rev=new Map(); for(const k in T.SPR) rev.set(T.SPR[k][0]+','+T.SPR[k][1],k);
      const nameOf=(i)=>rev.get(T.cellArray[i*2]+','+T.cellArray[i*2+1])||'?';
      let t=null;
      outer: for(let r=3;r<189;r++) for(let c=3;c<253;c++){ const i=idx(c,r);
        if(M.mat[i]===MAT.GRASS&&M.lvl[i]===0&&!M.slope[i]&&!M.cover[i]&&!M.pond[i]){t={c,r};break outer;} }
      const {c,r}=t, I=idx(c,r);
      const before={pvari:M.pvari[I], v:T.variantStats(), rovar:document.getElementById('ro-variants').textContent, nm:nameOf(I)};
      T.setTile(c,r,MAT.DIRT,0);
      const after1={pvari:M.pvari[I], v:T.variantStats(), rovar:document.getElementById('ro-variants').textContent, nm:nameOf(I)};
      T.setCover(c,r,1);
      const after2={pvari:M.pvari[I], v:T.variantStats(), nm:nameOf(I)};
      T.setCover(c,r,0); T.setTile(c,r,MAT.GRASS,0);
      const after3={pvari:M.pvari[I], v:T.variantStats(), nm:nameOf(I)};
      return {t, before, after1, after2, after3}; }""")
    # 用 v6rules 对改后各态独立重算期望 pvari / 精灵名（JS 内各步已快照；MAP 末尾已复原）
    pull2 = pg.evaluate("""() => { const M=window.__TACTICAL.MAP; return {mat:Array.from(M.mat),lvl:Array.from(M.lvl),
      slope:Array.from(M.slope),cover:Array.from(M.cover),pond:Array.from(M.pond),variant:Array.from(M.variant)}; }""")
    rr = V.Rules(pull2['mat'], pull2['lvl'], pull2['slope'], pull2['cover'], pull2['pond'], variant=pull2['variant'])
    c0, r0 = setter['t']['c'], setter['t']['r']
    exp_restored = rr.cell_for_tile(c0, r0)
    ROVAR_TEXT = f'v0 {EXP_VARIANT[0]} · v1 {EXP_VARIANT[1]}\nv2 {EXP_VARIANT[2]} · v3 {EXP_VARIANT[3]}'
    setter_ok = (
        setter['after1']['nm'] != setter['before']['nm']
        and setter['after1']['v'] == EXP_VARIANT and setter['after1']['rovar'] == ROVAR_TEXT
        and setter['after3']['nm'] == exp_restored[0] and setter['after3']['pvari'] == exp_restored[4]
        and setter['after3']['nm'] == setter['before']['nm'] and setter['after3']['pvari'] == setter['before']['pvari']
        and setter['after3']['v'] == EXP_VARIANT)
    rec('setter_refreshes_pvari_stats_text_render', setter_ok,
        {'before': setter['before'], 'after1': setter['after1'], 'after2': setter['after2'], 'after3': setter['after3'],
         'exp_restored': exp_restored})

    # ---- 6. 桌面视口：TARGET 全部 kv 可见，VARIANTS 行不横向裁切 ----
    vp = pg.evaluate("""() => { const bar=document.querySelector('.rightbar')||document.getElementById('rightbar');
      const br=bar.getBoundingClientRect();
      const kvs=[...document.querySelectorAll('.kv')].map(e=>{const r=e.getBoundingClientRect();return {t:e.textContent.trim(),b:r.bottom,r:r.right};});
      const last=kvs[kvs.length-1];
      const rovar=document.getElementById('ro-variants').getBoundingClientRect();
      return {bar:{x:br.x,y:br.y,w:br.width,h:br.height,bottom:br.bottom}, kvs, last,
        rovar:{right:rovar.right,width:rovar.width}, clipped: last.b>br.bottom+1 || rovar.right>br.right+1}; }""")
    rec('desktop_target_kvs_all_visible_no_clip', not vp['clipped'],
        {'bar': vp['bar'], 'last': vp['last'], 'rovar': vp['rovar'], 'nKv': len(vp['kvs'])})

    # ---- 7. 手机竖屏：无横向溢出，面板可滚动/可见 ----
    pm = b.new_page(viewport={'width': 390, 'height': 844})
    merr = []
    pm.on('pageerror', lambda e: merr.append(str(e)[:300]))
    pm.goto(HTML)
    pm.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP.objects.length>0", timeout=40000)
    time.sleep(1.5)
    mob = pm.evaluate("""() => { const bar=document.querySelector('.rightbar')||document.getElementById('rightbar');
      const br=bar?bar.getBoundingClientRect():null;
      return {sw:document.documentElement.scrollWidth, iw:window.innerWidth,
        barVisible: br?br.height>0:false, barScroll: bar?bar.scrollHeight>br.clientHeight:false,
        bodyScroll: document.body.scrollWidth>window.innerWidth}; }""")
    rec('mobile_portrait_no_horizontal_overflow_panel_visible',
        mob['sw'] <= mob['iw'] + 2 and mob['barVisible'] and not mob['bodyScroll'], mob)
    pm.close()

    # ---- 8. 无 console / pageerror ----
    rec('no_console_error_or_pageerror', not errs and not cerr, {'pageerror': errs[:5], 'console': cerr[:5]})

    b.close()

# ---- 汇总 ----
npass = sum(1 for v in results.values() if v['pass'])
print('\nFINAL SUMMARY %d/%d PASS' % (npass, len(results)))
json.dump(results, open(RESULTS_PATH, 'w'), ensure_ascii=False, indent=2, default=str)
