#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""terrain-sprites v5 离线断言（不依赖浏览器）：图集/JSON 结构、v4 像素零回归、alpha 零回归、风格可辨、
积水合并掩码精灵几何与 SEAM(t) 接缝、覆盖/覆雪像素特征。
用法：python3 verify/offline_check_v5.py   （退出码 0 = 全部通过；结果写回本目录 offline_results_v5.json）"""
import os, sys, json, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import v5rules as V

BUILD = os.path.join(ROOT, 'build')
ATLAS_PNG = os.path.join(BUILD, 'terrain_atlas.png')
ATLAS_JSON = os.path.join(BUILD, 'terrain_atlas.json')
REF_V4_JSON = os.path.join(HERE, 'ref_v4', 'terrain_atlas.json')
REF_V4_PNG = os.path.join(HERE, 'ref_v4', 'terrain_atlas.png')
CW, VC, SEAM_W, SEAM_BLEND = 0.17, 0.36, 0.045, 0.16
COLS, ROWS, CELL_W, CELL_H = 16, 26, 128, 288


def C(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64)


def mix(a, b, t):
    return a * (1 - t) + b * t


def seam_rgb(t):
    """契约 §5 的 SEAM(t)：两侧共用、只依赖沿边坐标 t∈[−CW,CW]。"""
    base = mix(C('#4f97b2'), C('#2f7492'), 0.55)
    s = t / CW
    rip = 0.5 + 0.5 * math.sin(2 * math.pi * (s * 1.5 + 0.15))
    col = base * (0.94 + 0.10 * rip)
    if abs(s + 0.15) < 0.10:
        col = col * 0.45 + C('#eaf7fc') * 0.55
    return col


def uv_grid():
    """逻辑单元 64×144（相对锚点 (32,128)）每个逻辑像素的 (un, vn) 与是否在菱形内。"""
    yy, xx = np.mgrid[0:64, 0:144] if False else np.mgrid[0:144, 0:64]
    dx = xx + 0.5 - 32.0
    dy = yy + 0.5 - 128.0
    dia = (np.abs(dx) / 32.0 + np.abs(dy) / 16.0) < 1.0
    un = ((dx / 32.0) + (dy / 16.0)) / 2.0 + 0.5
    vn = ((dy / 16.0) - (dx / 32.0)) / 2.0 + 0.5
    return dia, un, vn


def dir_coords(un, vn, d):
    """方向局部坐标 (t, w)：N bit1 / E bit2 / S bit4 / W bit8。"""
    if d == 1:
        return un - 0.5, vn
    if d == 2:
        return vn - 0.5, 1.0 - un
    if d == 4:
        return un - 0.5, 1.0 - vn
    return vn - 0.5, un


def main():
    results = {}

    def rec(k, ok, detail=''):
        results[k] = {'pass': bool(ok), 'detail': detail}
        print(('PASS ' if ok else 'FAIL ') + k + (' | ' + str(detail) if detail != '' else ''), flush=True)

    with open(ATLAS_JSON, encoding='utf-8') as f:
        J = json.load(f)
    A = np.array(Image.open(ATLAS_PNG).convert('RGBA'))
    byname = {e['name']: e for e in J['sprites']}

    def reg(name):
        e = byname[name]
        return A[e['y']:e['y'] + CELL_H, e['x']:e['x'] + CELL_W]

    # ---- 1. 结构 ----
    rec('atlas_png_rgba_2048x7488', A.shape == (ROWS * CELL_H, COLS * CELL_W, 4), str(A.shape))
    ok = (J.get('version') == '5.0.0' and J.get('columns') == 16 and J.get('rows') == 26 and
          J.get('spriteCount') == 406 and J.get('emptyCells') == 10 and
          J.get('size') == {'w': 2048, 'h': 7488} and J.get('cell', {}).get('w') == 128 and J.get('cell', {}).get('h') == 288)
    rec('json_version_5_0_0_layout_406_16x26', ok, {'v': J.get('version'), 'cols': J.get('columns'), 'rows': J.get('rows'),
                                                    'n': J.get('spriteCount'), 'empty': J.get('emptyCells'), 'size': J.get('size')})

    exp = V.expected_names()
    exp_all = [n for v in exp.values() for n in v]
    names = [e['name'] for e in J['sprites']]
    bad = []
    if sorted(names) != sorted(exp_all):
        bad.append({'missing': sorted(set(exp_all) - set(names))[:8], 'extra': sorted(set(names) - set(exp_all))[:8]})
    pos_ok = all(e['x'] == e['col'] * CELL_W and e['y'] == e['row'] * CELL_H and 0 <= e['col'] < COLS and 0 <= e['row'] < ROWS
                 for e in J['sprites'])
    occ = np.zeros((ROWS, COLS), int)
    for e in J['sprites']:
        occ[e['row'], e['col']] += 1
    rec('sprite_names_exact_and_layout_no_overlap', not bad and pos_ok and occ.max() == 1 and len(set(names)) == 406,
        {'n': len(names), 'bad': bad, 'pos_ok': pos_ok, 'group_counts': {k: len(v) for k, v in exp.items()}})

    free = [(r, c) for r in range(ROWS) for c in range(COLS) if occ[r, c] == 0]
    bad = [(r, c) for (r, c) in free if A[r * CELL_H:(r + 1) * CELL_H, c * CELL_W:(c + 1) * CELL_W, 3].max() != 0]
    rec('empty_cells_10_transparent', len(free) == 10 and not bad, {'free': free[:12], 'non_empty': bad})

    # ---- 2. style/styleName 字段与 styles 块 ----
    S = J.get('styles', {})
    counts_exp = {'flat': 3, 'column': 2, 'slope': 1, 'water': 3, 'road': 2, 'snowcoverFlat': 2, 'snowcoverColumn': 2,
                  'pondDamp': 2, 'pondMerged': 1, 'object': 1}
    ok_cnt = S.get('counts') == counts_exp and all(len(S.get(k, [])) == counts_exp[k] if k != 'flat' else
                                                   (isinstance(S.get('flat'), dict) and all(len(S['flat'].get(m, [])) == 3 for m in ('GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW')))
                                                   for k in counts_exp)
    rec('styles_block_counts', ok_cnt, S.get('counts'))

    def fam_of(e):
        if e['layer'] == 'object':
            return 'object'
        if e.get('kind') == 'slope':
            return 'slope'
        if e.get('kind') == 'pond':
            return 'pondDamp' if e['pondState'] == 1 else 'pondMerged'
        m = e['material']
        if m == 'WATER':
            return 'water'
        if m == 'ROAD':
            return 'road'
        if m == 'VOID':
            return 'void'
        if e.get('cover') == 'snow':
            return 'snowcoverFlat' if e.get('heightLevel', 0) == 0 else 'snowcoverColumn'
        return 'flat' if e.get('heightLevel', 0) == 0 else 'column'

    bad = []
    for e in J['sprites']:
        st, sn = e.get('style'), e.get('styleName')
        if not isinstance(st, int) or not isinstance(sn, str) or sn == '':
            bad.append((e['name'], 'missing')); continue
        fam = fam_of(e)
        if fam == 'void':
            continue
        if fam == 'pondMerged':
            if st != 0: bad.append((e['name'], 'pm-style'))
            continue
        want_n = counts_exp[fam]
        if not (0 <= st < want_n):
            bad.append((e['name'], 'style-range')); continue
        if fam == 'flat':
            want = S['flat'][e['material']][st]
        else:
            want = S[fam][st]
        if sn != want:
            bad.append((e['name'], sn, want))
    rec('every_sprite_has_style_and_styleName_matching_styles_block', not bad, bad[:8])

    # ---- 3. 覆雪/积水元数据 ----
    bad = []
    for m in J['materials']:
        sp = m.get('sprites', {})
        k = m['key']
        if k in ('GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW'):
            fl = sp.get('flat', {})
            if not all(isinstance(fl.get(f's{i}'), list) and len(fl[f's{i}']) == 4 for i in range(3)):
                bad.append((k, 'flat'))
            hh = sp.get('h', {})
            if not (all(len(hh.get(f's{i}', [])) == 5 for i in range(2))):
                bad.append((k, 'h'))
        if k in ('GRASS', 'DIRT', 'ROCK'):
            sc = sp.get('snowcover', {})
            if not (len(sc.get('flat', {}).get('s0', [])) == 4 and len(sc.get('flat', {}).get('s1', [])) == 4 and
                    len(sc.get('h', {}).get('s0', [])) == 5 and len(sc.get('h', {}).get('s1', [])) == 5):
                bad.append((k, 'snowcover'))
        if k in ('GRASS', 'DIRT', 'SAND'):
            pd = sp.get('pond', {})
            if not (len(pd.get('s1', {}).get('s0', [])) == 4 and len(pd.get('s1', {}).get('s1', [])) == 4):
                bad.append((k, 'pond.s1'))
            for st in ('s2', 's3'):
                if len(pd.get(st, {})) != 16 or not all(pd[st].get(f'm{i}') == f'pond_{k.lower()}_s{st[1]}_m{i}' for i in range(16)):
                    bad.append((k, 'pond.' + st))
    covmap = {m['key']: m.get('covers', []) for m in J['materials']}
    cov_ok = (covmap['GRASS'] == ['snow', 'pond'] and covmap['DIRT'] == ['snow', 'pond'] and covmap['ROCK'] == ['snow'] and
              covmap['SAND'] == ['pond'] and covmap['WATER'] == [] and covmap['ROAD'] == [] and covmap['VOID'] == [] and covmap['SNOW'] == [])
    rec('materials_sprites_structure_and_covers', not bad and cov_ok, {'bad': bad[:8], 'covers': covmap})

    bad = []
    for e in J['sprites']:
        if e.get('kind') == 'pond' and e['pondState'] in (2, 3):
            mask = int(e['name'].rsplit('_m', 1)[1])
            conns = [n for b, n in ((1, 'N'), (2, 'E'), (4, 'S'), (8, 'W')) if mask & b]
            if not (e.get('connectMask') == mask and e.get('connects') == conns and e.get('outline') == 'f0' and
                    e.get('fringeMask') == 0 and e.get('heightLevel') == 0 and e.get('stateName') == ('shallow' if e['pondState'] == 2 else 'flooded')):
                bad.append(e['name'])
        if e.get('kind') == 'pond' and e['pondState'] == 1:
            k = int(e['name'].rsplit('_f', 1)[1])
            if not (e.get('fringeMask') == k and e.get('stateName') == 'damp' and e.get('style') in (0, 1)):
                bad.append(e['name'])
    rec('pond_merged_and_damp_fields', not bad, bad[:8])

    mg = J.get('cover', {}).get('pond', {}).get('merge', {})
    notes = '\n'.join(J.get('notes', [])) + '\n' + json.dumps(J.get('cover', {}), ensure_ascii=False)
    stale = [t for t in ('206 精灵', '1024×7488', '1024 × 7488', '8 列 × 26', '8×26') if t in notes]
    ok_notes = (mg.get('connectProbability') == 0.68 and mg.get('maskBits') == {'N': 1, 'E': 2, 'S': 4, 'W': 8} and
                ('406' in notes) and ('0.68' in notes or '68%' in notes) and not stale and
                'style' in J.get('model', '').lower() and 'merge' in J.get('model', '').lower())
    rec('merge_meta_block_and_notes_v5', ok_notes, {'p': mg.get('connectProbability'), 'stale': stale,
                                                    'notes_406': '406' in notes, 'model_ok': 'style' in J.get('model', '').lower()})

    # ---- 4. v4 冻结：style0 精灵与 v4 参考图集逐像素一致 ----
    J4 = json.load(open(REF_V4_JSON, encoding='utf-8'))
    A4 = np.array(Image.open(REF_V4_PNG).convert('RGBA'))
    b4 = {e['name']: e for e in J4['sprites']}
    common = [n for n in b4 if n in byname]
    removed = sorted(set(b4) - set(byname))
    bad = []
    for n in common:
        e4, e5 = b4[n], byname[n]
        c4 = A4[e4['y']:e4['y'] + 288, e4['x']:e4['x'] + 128]
        c5 = reg(n)
        if not np.array_equal(c4, c5):
            bad.append(n)
    rec('v4_style0_sprites_pixel_identical', not bad and len(common) == 182, {'common': len(common), 'bad': bad[:8], 'removed_v4_names': len(removed)})

    # ---- 5. alpha 零回归 ----
    pairs = []
    for m in ('grass', 'dirt', 'rock', 'sand', 'snow'):
        for k in range(4):
            pairs += [(f'{m}_st1_f{k}', f'{m}_f{k}'), (f'{m}_st2_f{k}', f'{m}_f{k}')]
        for L in range(1, 6):
            pairs.append((f'{m}_st1_h{L}', f'{m}_h{L}'))
    for s in (1, 2):
        for k in range(4):
            pairs.append((f'water_st{s}_f{k}', 'water_0'))
    for i in range(16):
        pairs.append((f'road_st1_{i}', f'road_{i}'))
    for m in ('grass', 'dirt', 'rock'):
        for k in range(4):
            pairs.append((f'snowcover_{m}_st1_f{k}', f'snowcover_{m}_f{k}'))
        for L in range(1, 6):
            pairs.append((f'snowcover_{m}_st1_h{L}', f'snowcover_{m}_h{L}'))
    for m in ('grass', 'dirt', 'sand'):
        for k in range(4):
            pairs.append((f'pond_{m}_st1_s1_f{k}', f'pond_{m}_s1_f{k}'))
        for st in (2, 3):
            for i in range(16):
                pairs.append((f'pond_{m}_s{st}_m{i}', f'{m}_f0'))
    bad = [a for a, b in pairs if not np.array_equal(reg(a)[:, :, 3], reg(b)[:, :, 3])]
    rec('alpha_zero_regression_new_styles', not bad and len(pairs) == 224, {'pairs': len(pairs), 'bad': bad[:8]})

    # ---- 6. 几何字段 ----
    bad = []
    for e in J['sprites']:
        if e['w'] != 128 or e['h'] != 288 or e['anchor'] != {'x': 64, 'y': 256}:
            bad.append((e['name'], 'geom'))
        fp = e['footprint']
        if not (fp['x'] == e['x'] and fp['y'] == e['y'] + 224 and fp['w'] == 128 and fp['h'] == 64):
            bad.append((e['name'], 'footprint'))
        if e['layer'] == 'terrain':
            want_el = 32 * e.get('heightLevel', 0)
            if e.get('elevation') != want_el:
                bad.append((e['name'], 'elev', e.get('elevation'), want_el))
        else:
            if e.get('elevation') != 0:
                bad.append((e['name'], 'obj-elev'))
            if e['name'].startswith(('pine_snow', 'bush_snow', 'boulder_snow')) and not (e.get('snow') is True and e.get('cover') == 'snow' and e.get('base')):
                bad.append((e['name'], 'snow-obj'))
    rec('geometry_anchor_footprint_elevation_objects', not bad, bad[:8])

    # ---- 7. 风格可辨性（像素差） ----
    def diffstat(a, b):
        ca, cb = reg(a).astype(np.int32), reg(b).astype(np.int32)
        m = (ca[:, :, 3] > 127) | (cb[:, :, 3] > 127)
        d = np.abs(ca[:, :, :3] - cb[:, :, :3]).max(axis=2)[m]
        return float((d > 16).mean()), float(d.mean()), int(m.sum())

    bad, stat = [], {}
    for m in ('grass', 'dirt', 'rock', 'sand', 'snow'):
        row = []
        for a, b in ((f'{m}_f0', f'{m}_st1_f0'), (f'{m}_f0', f'{m}_st2_f0'), (f'{m}_st1_f0', f'{m}_st2_f0')):
            fr, md, _ = diffstat(a, b)
            row.append([round(fr, 3), round(md, 1)])
            if not (fr >= 0.12 and md >= 4.0):
                bad.append((a, b, round(fr, 3), round(md, 1)))
        stat[m] = row
    rec('flat_three_styles_distinguishable', not bad, {'per_mat_[frac,meanabs]': stat, 'bad': bad})

    bad, stat = [], {}
    for m in ('grass', 'dirt', 'rock', 'sand', 'snow'):
        fr, md, _ = diffstat(f'{m}_h3', f'{m}_st1_h3')
        stat[m] = [round(fr, 3), round(md, 1)]
        if not fr >= 0.05:
            bad.append((m, round(fr, 3)))
    rec('column_two_styles_distinguishable', not bad, stat)

    bad, stat = [], {}
    for st in (1, 2):
        fr, md, _ = diffstat('water_0', f'water_st{st}_f0')
        stat[f's0_vs_s{st}'] = [round(fr, 3), round(md, 1)]
        if not (fr >= 0.15 and md >= 3):
            bad.append((st, round(fr, 3)))
    for st, pref in ((0, 'water'), (1, 'water_st1'), (2, 'water_st2')):
        for f in range(1, 4):
            a, b = (f'water_{f}', 'water_0') if st == 0 else (f'{pref}_f{f}', f'{pref}_f0')
            fr, md, _ = diffstat(a, b)
            if not fr >= 0.01:
                bad.append((st, f, round(fr, 3)))
    rec('water_three_styles_and_frames_distinct', not bad, stat)

    bad, stat = [], {}
    for i in (0, 5, 10, 15):
        fr, md, _ = diffstat(f'road_{i}', f'road_st1_{i}')
        stat[i] = [round(fr, 3), round(md, 1)]
        if not (fr >= 0.10 and md >= 3):
            bad.append((i, round(fr, 3)))
    rec('road_two_styles_distinguishable', not bad, stat)

    bad, stat = [], {}
    for m in ('grass', 'dirt', 'rock'):
        fr, md, _ = diffstat(f'snowcover_{m}_f0', f'snowcover_{m}_st1_f0')
        fr2, md2, _ = diffstat(f'snowcover_{m}_h3', f'snowcover_{m}_st1_h3')
        stat[m] = [[round(fr, 3), round(md, 1)], [round(fr2, 3), round(md2, 1)]]
        if fr < 0.06 or fr2 < 0.05:
            bad.append((m, round(fr, 3), round(fr2, 3)))
    rec('snowcover_two_styles_distinguishable', not bad, stat)

    bad, stat = [], {}
    for m in ('grass', 'dirt', 'sand'):
        fr, md, _ = diffstat(f'pond_{m}_s1_f0', f'pond_{m}_st1_s1_f0')
        stat[m] = [round(fr, 3), round(md, 1)]
        if not (fr >= 0.10 and md >= 2):
            bad.append((m, round(fr, 3)))
    rec('pond_damp_two_styles_distinguishable', not bad, stat)

    # ---- 8. 像素特征（v4 延续） ----
    def water_frac(name, th=16):
        c = reg(name).astype(np.int32)
        m = c[:, :, 3] > 127
        r, g, b = c[:, :, 0][m], c[:, :, 1][m], c[:, :, 2][m]
        return float(((b > r + th) & (b > 70)).mean())

    def bright(name):
        c = reg(name).astype(np.float32)
        return float(c[:, :, :3][c[:, :, 3] > 127].mean())

    def mean_rgb(name):
        c = reg(name).astype(np.float32)
        m = c[:, :, 3] > 127
        return [float(x) for x in c[:, :, :3][m].mean(axis=0)]

    okb = all(bright(f'snowcover_grass_f{k}') > bright('grass_f0') + 40 for k in range(4))
    okb2 = all(bright(f'snowcover_grass_st1_f{k}') > bright('grass_f0') + 40 for k in range(4))
    rec('snowcover_flats_brighter_than_base', okb and okb2,
        {'s0': round(bright('snowcover_grass_f0'), 1), 's1': round(bright('snowcover_grass_st1_f0'), 1), 'grass': round(bright('grass_f0'), 1)})

    def col_top_bottom(name, lv):
        e = byname[name]
        top = A[e['y'] + 256 - 32 * lv - 10:e['y'] + 256 - 32 * lv + 10, e['x'] + 44:e['x'] + 84, :3].reshape(-1, 3).mean()
        return float(top)
    bad = []
    for m in ('grass', 'dirt', 'rock'):
        for lv in (1, 3, 5):
            t, t0 = col_top_bottom(f'snowcover_{m}_h{lv}', lv), col_top_bottom(f'{m}_h{lv}', lv)
            if not t > t0 + 20:
                bad.append((m, lv, round(t), round(t0)))
    rec('snowcover_columns_top_snowier_than_base', not bad, bad[:6])

    w0 = bright('water_0')
    s3m = {m: mean_rgb(f'pond_{m}_s3_m0') for m in ('grass', 'dirt', 'sand')}
    ok_l = all(sum(v) / 3 > w0 + 4 for v in s3m.values()) and all(
        abs(s3m['grass'][i] - s3m['dirt'][i]) + abs(s3m['grass'][i] - s3m['sand'][i]) > 6 for i in range(3))
    rec('pond_s3_m0_lighter_than_lake_and_material_hue_kept', ok_l,
        {'water0': round(w0, 1), 's3': {k: [round(x, 1) for x in v] for k, v in s3m.items()}})

    bad, stat = [], {}
    for m in ('grass', 'dirt', 'sand'):
        w1 = float(np.mean([water_frac(f'pond_{m}_s1_f{k}') for k in range(4)]))
        w1b = float(np.mean([water_frac(f'pond_{m}_st1_s1_f{k}') for k in range(4)]))
        w2 = water_frac(f'pond_{m}_s2_m0')
        w3 = water_frac(f'pond_{m}_s3_m0')
        b0 = float(np.mean([bright(f'{m}_f{k}') for k in range(4)]))
        b1 = float(np.mean([bright(f'pond_{m}_s1_f{k}') for k in range(4)]))
        stat[m] = {'wf_s1': [round(w1, 3), round(w1b, 3)], 'wf_s2_m0': round(w2, 4), 'wf_s3_m0': round(w3, 4), 'br': [round(b0, 1), round(b1, 1)]}
        # 蓝色像素占比启发式：s2 水色向材质色混合 → sand/dirt 低于真实水体面积（实测 grass 0.53–0.67 / dirt 0.40–0.61 / sand 0.36–0.52）；
        # s3 水色不透明度高 → 0.67–0.92。阈值按实测标定（生成器 P 真值：s2 m0≈0.64–0.68, s3 m0≈0.675）。
        if not (w1 < 0.15 and w1b < 0.15 and 0.30 <= w2 <= 0.78 and w3 > 0.65 and w1 < w2 < w3):
            bad.append((m, 'water_frac'))
        if not (b1 < b0 - 6):
            bad.append((m, 'damp_darker'))
    rec('pond_states_water_fraction_and_damp_darker', not bad, stat)

    # ---- 9. 合并精灵：SEAM(t) 接缝 + 连通/未连通边 ----
    dia, un, vn = uv_grid()
    # 逻辑像素 → 导出 2× 像素（每个逻辑像素对应 2×2 块）：取逻辑像素中心
    bad_seam, bad_open, bad_blue = [], [], []
    n_pix = 0
    maxdev = 0.0
    for m in ('grass', 'dirt', 'sand'):
        for st in (2, 3):
            for mask in range(16):
                name = f'pond_{m}_s{st}_m{mask}'
                c = reg(name)
                # 导出是 (144*2, 64*2, 4) 的 2× 最近邻放大：逻辑像素 (ly,lx) 对应导出块 [2ly:2ly+2, 2lx:2lx+2]
                c2 = c[0::2, 0::2]                          # (144, 64, 4) 逻辑分辨率
                for d in (1, 2, 4, 8):
                    t, w = dir_coords(un, vn, d)             # (144,64)
                    span_t = np.abs(t) <= CW
                    if mask & d:
                        sel = dia & span_t & (w <= SEAM_W)
                        n_pix += int(sel.sum())
                        if int(c2[sel][:, 3].min()) != 255:
                            bad_open.append((name, d, 'alpha'))
                        want = np.stack([seam_rgb(float(tt)) for tt in t[sel]])
                        got = c2[sel][:, :3].astype(np.float64)
                        dev = np.abs(got - np.round(want)).max() if len(got) else 0.0
                        maxdev = max(maxdev, float(dev))
                        if dev > 2.0001:
                            bad_seam.append((name, d, float(dev)))
                    else:
                        sel = dia & span_t & (w < 0.03)
                        if sel.any():
                            px = c2[sel][:, :3].astype(np.int32)
                            blue = ((px[:, 2] > px[:, 0] + 16) & (px[:, 2] > 70))
                            frac = float(blue.mean())
                            if frac > 0.30:
                                bad_blue.append((name, d, round(frac, 3)))
    rec('pond_mask_seam_color_equals_SEAMt', not bad_seam, {'pixels': n_pix, 'maxdev': round(maxdev, 2), 'bad': bad_seam[:8]})
    rec('pond_mask_unconnected_dirs_keep_shore', not bad_blue, bad_blue[:8])

    # 接缝跨精灵一致性：SEAM(t) 只依赖 t，而 t 只依赖像素的 (un,vn)；把 m15（四向全连通）当作参照，
    # 任一含 bit d 的掩码精灵在该方向的接缝带像素必须与 m15 在同位置逐像素相同 → 任意两精灵接缝必然一致。
    bad_pair, ncmp = [], 0
    for m in ('grass', 'dirt', 'sand'):
        for st in (2, 3):
            ref = reg(f'pond_{m}_s{st}_m15')[0::2, 0::2]
            for mask in range(1, 16):
                cur = reg(f'pond_{m}_s{st}_m{mask}')[0::2, 0::2]
                for d in (1, 2, 4, 8):
                    if not (mask & d):
                        continue
                    t, w = dir_coords(un, vn, d)
                    sel = dia & (np.abs(t) <= CW) & (w <= SEAM_W)
                    a_ = cur[sel][:, :3].astype(np.int32)
                    b_ = ref[sel][:, :3].astype(np.int32)
                    ncmp += 1
                    if int(np.abs(a_ - b_).max()) != 0:
                        bad_pair.append((m, st, mask, d, int(np.abs(a_ - b_).max())))
    rec('pond_mask_cross_sprite_N_S_seam_consistent', not bad_pair, {'bands_compared': ncmp, 'bad': bad_pair[:6]})

    # 连通水面积（蓝色像素占比启发式）：m15 > m0（水延伸）；s2 各 mask 0.30–0.80；s3 各 mask ≥ 0.65（真实 P 真值见生成器自测）
    bad, stat = [], {}
    for m in ('grass', 'dirt', 'sand'):
        row = {}
        for st in (2, 3):
            wfs = [water_frac(f'pond_{m}_s{st}_m{mk}') for mk in range(16)]
            row[st] = [round(wfs[0], 3), round(min(wfs), 3), round(max(wfs), 3)]
            if not (wfs[15] > wfs[0] + 0.01):
                bad.append((m, st, 'm15_not_larger'))
            if st == 2 and not (min(wfs) >= 0.30 and max(wfs) <= 0.80):
                bad.append((m, st, round(min(wfs), 3), round(max(wfs), 3)))
            if st == 3 and (min(wfs) < 0.65 or max(wfs) > 0.98):
                bad.append((m, st, round(min(wfs), 3), round(max(wfs), 3)))
        stat[m] = row
    rec('pond_mask_water_area_ranges_and_m15_extends_m0', not bad, {'[m0,min,max]': stat, 'bad': bad[:8]})

    npass = sum(1 for v in results.values() if v['pass'])
    print('\nOFFLINE SUMMARY %d/%d PASS' % (npass, len(results)))
    json.dump(results, open(os.path.join(HERE, 'offline_results_v5.json'), 'w'), ensure_ascii=False, indent=2, default=str)
    return results


if __name__ == '__main__':
    r = main()
    sys.exit(0 if all(v['pass'] for v in r.values()) else 1)