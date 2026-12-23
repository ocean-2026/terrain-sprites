#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""terrain-sprites v6 离线断言（独立实现，不 import 生成器）：图集/JSON 结构、命名与元数据一致性、
v0 像素回归（白名单）、SEAM 新规格、变体多样性/alpha、variant_at 纯位置规则、源码常量核对。

用法：python3 verify/offline_check_v6.py  （退出码 0 = 全部通过；结果写回 offline_results_v6.json）
"""
import os, sys, json, re, math, hashlib
import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import v6rules as V

BUILD = os.path.join(ROOT, 'build')
ATLAS_PNG = os.path.join(BUILD, 'terrain_atlas.png')
ATLAS_JSON = os.path.join(BUILD, 'terrain_atlas.json')
REF_V5_JSON = os.path.join(HERE, 'ref_v5', 'terrain_atlas.json')
REF_V5_PNG = os.path.join(HERE, 'ref_v5', 'terrain_atlas.png')
WHITELIST = os.path.join(HERE, 'v6_changed_vs_v5.json')

COLS, ROWS, CELL_W, CELL_H = 32, 26, 128, 288
CW, VC = 0.17, 0.36
SEAM_W, SEAM_BLEND = 0.028, 0.10
GEN = os.path.join(ROOT, 'tools', 'gen_terrain_atlas.py')

# R1 数量表（族 → 期望精灵数）
EXP_FAMILY = {
    'FLAT': 240, 'COLUMN': 100, 'WATER': 24,
    'SNOWF_ROCK': 32, 'SNOWF_GD': 48, 'SNOWC_ROCK': 40, 'SNOWC_GD': 60,
    'POND1': 72, 'SLOPE': 60, 'ROAD': 32, 'MERGED': 96, 'OBJECT': 17, 'VOID': 1,
}
EXP_VARIANT = {0: 406, 1: 200, 2: 138, 3: 78}
THRESH = {'FLAT': 0.25, 'SNOWF': 0.18, 'SNOWC': 0.18, 'COLUMN': 0.10, 'WATER': 0.10, 'POND1': 0.12}

MAT_LIST = ['GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW']


def C(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64)


def mix(a, b, t):
    return a * (1 - t) + b * t


def seam_rgb(t):
    """R1.2 新公式：base=mix(#3f7f9c,#2f7492,0.50)；col=round(base*(0.97+0.06*rip))。"""
    s = np.clip(t / CW, -1.0, 1.0)
    base = mix(C('#3f7f9c'), C('#2f7492'), 0.50)
    rip = 0.5 + 0.5 * np.sin(2 * math.pi * (s * 1.5 + 0.15))
    col = base * (0.97 + 0.06 * rip)[..., None]
    return np.clip(np.round(col), 0, 255).astype(np.uint8)


def uv_grid():
    yy, xx = np.mgrid[0:144, 0:64]
    dx = xx + 0.5 - 32.0
    dy = yy + 0.5 - 128.0
    dia = (np.abs(dx) / 32.0 + np.abs(dy) / 16.0) < 1.0
    un = ((dx / 32.0) + (dy / 16.0)) / 2.0 + 0.5
    vn = ((dy / 16.0) - (dx / 32.0)) / 2.0 + 0.5
    return dia, un, vn


def dir_coords(un, vn, d):
    if d == 1:
        return un - 0.5, vn
    if d == 2:
        return vn - 0.5, 1.0 - un
    if d == 4:
        return un - 0.5, 1.0 - vn
    return vn - 0.5, un


def fam_of(e):
    if e['layer'] == 'object':
        return 'OBJECT'
    if e.get('kind') == 'slope':
        return 'SLOPE'
    if e.get('kind') == 'pond':
        return 'MERGED' if e['pondState'] >= 2 else 'POND1'
    m = e['material']
    if m == 'VOID':
        return 'VOID'
    if m == 'WATER':
        return 'WATER'
    if m == 'ROAD':
        return 'ROAD'
    if e.get('cover') == 'snow':
        return 'SNOWF' if e['heightLevel'] == 0 else 'SNOWC'
    return 'FLAT' if e['heightLevel'] == 0 else 'COLUMN'


# 名称解析：返回 (family, mat, style, level, fringe/frame/mask, variant) 或 None
RE_SLOPE = re.compile(r'^slope_(GRASS|ROCK|SNOW)_(N|E|S|W)_b(\d+)$')
RE_ROAD = re.compile(r'^road(?:_st1)?_(\d+)$')
RE_WATER = re.compile(r'^water(?:_st([12]))?_f?(\d+)$')
RE_POND1 = re.compile(r'^pond_(grass|dirt|sand)(?:_st1)?_s1_f(\d+)$')
RE_MERGED = re.compile(r'^pond_(grass|dirt|sand)_s([23])_m(\d+)$')
RE_SNOWF = re.compile(r'^snowcover_(grass|dirt|rock)(?:_st1)?_f(\d+)$')
RE_SNOWC = re.compile(r'^snowcover_(grass|dirt|rock)(?:_st1)?_h(\d+)$')
RE_FLAT = re.compile(r'^(grass|dirt|rock|sand|snow)(?:_st([12]))?_f(\d+)$')
RE_COL1 = re.compile(r'^(grass|dirt|rock|sand|snow)_st1_h(\d+)$')
RE_COL0 = re.compile(r'^(grass|dirt|rock|sand|snow)_h(\d+)$')
RE_OBJECT = re.compile(r'^(pine_snow_[sml]|bush_snow_[ab]|boulder_snow_[ab]|pine_[sml]|oak_[abs]|bush_[ab]|boulder_[ab]|pebbles)$')
KEYUP = {'grass': 'GRASS', 'dirt': 'DIRT', 'rock': 'ROCK', 'sand': 'SAND', 'snow': 'SNOW'}


def parse_name(name):
    v = 0
    base = name
    m = re.match(r'^(.*)_v(\d+)$', name)
    if m:
        base, v = m.group(1), int(m.group(2))
    if base == 'void':
        return 'VOID', 'VOID', 0, 0, 0, v
    if RE_OBJECT.match(base):
        return 'OBJECT', 'OBJECT', 0, 0, 0, v
    m = RE_SLOPE.match(base)
    if m:
        return 'SLOPE', m.group(1), 0, int(m.group(3)), m.group(2), v
    m = RE_ROAD.match(base)
    if m:
        return 'ROAD', 'ROAD', 1 if '_st1' in base else 0, 0, int(m.group(1)), v
    m = RE_WATER.match(base)
    if m:
        return 'WATER', 'WATER', int(m.group(1) or 0), 0, int(m.group(2)), v
    m = RE_POND1.match(base)
    if m:
        return 'POND1', KEYUP[m.group(1)], 1 if '_st1' in base else 0, 0, int(m.group(2)), v
    m = RE_MERGED.match(base)
    if m:
        return 'MERGED', KEYUP[m.group(1)], int(m.group(2)), 0, int(m.group(3)), v
    m = RE_SNOWF.match(base)
    if m:
        return 'SNOWF', KEYUP[m.group(1)], 1 if '_st1' in base else 0, 0, int(m.group(2)), v
    m = RE_SNOWC.match(base)
    if m:
        return 'SNOWC', KEYUP[m.group(1)], 1 if '_st1' in base else 0, int(m.group(2)), 0, v
    m = RE_FLAT.match(base)
    if m:
        return 'FLAT', KEYUP[m.group(1)], int(m.group(2) or 0), 0, int(m.group(3)), v
    m = RE_COL1.match(base)
    if m:
        return 'COLUMN', KEYUP[m.group(1)], 1, int(m.group(2)), 0, v
    m = RE_COL0.match(base)
    if m:
        return 'COLUMN', KEYUP[m.group(1)], 0, int(m.group(2)), 0, v
    return None


def main():
    results = {}

    def rec(k, ok, detail=''):
        results[k] = {'pass': bool(ok), 'detail': detail}
        print(('PASS ' if ok else 'FAIL ') + k + (' | ' + str(detail) if detail != '' else ''), flush=True)

    with open(ATLAS_JSON, encoding='utf-8') as f:
        J = json.load(f)
    A = np.array(Image.open(ATLAS_PNG).convert('RGBA'))
    S = J['sprites']
    byname = {e['name']: e for e in S}

    def reg(name):
        e = byname[name]
        return A[e['y']:e['y'] + CELL_H, e['x']:e['x'] + CELL_W]

    # ---- 1. 图集 / JSON 规模与布局 ----
    rec('atlas_png_rgba_4096x7488', A.shape == (ROWS * CELL_H, COLS * CELL_W, 4), str(A.shape))
    ok = (J.get('version') == '6.0.0' and J.get('columns') == 32 and J.get('rows') == 26
          and J.get('spriteCount') == 822 and J.get('emptyCells') == 10
          and J.get('size') == {'w': 4096, 'h': 7488}
          and J.get('cell', {}).get('w') == 128 and J.get('cell', {}).get('h') == 288)
    rec('json_version_6_0_0_layout_822_32x26', ok,
        {'v': J.get('version'), 'cols': J.get('columns'), 'rows': J.get('rows'), 'n': J.get('spriteCount'),
         'empty': J.get('emptyCells'), 'size': J.get('size')})

    names = [e['name'] for e in S]
    dup = [n for n in set(names) if names.count(n) > 1]
    pos_ok = all(e['x'] == e['col'] * CELL_W and e['y'] == e['row'] * CELL_H and 0 <= e['col'] < COLS and 0 <= e['row'] < ROWS
                 for e in S)
    occ = np.zeros((ROWS, COLS), int)
    for e in S:
        occ[e['row'], e['col']] += 1
    rec('sprite_names_unique_layout_no_overlap', not dup and pos_ok and occ.max() == 1 and len(set(names)) == 822,
        {'n': len(names), 'dup': dup[:6], 'pos_ok': pos_ok})

    free = [(r, c) for r in range(ROWS) for c in range(COLS) if occ[r, c] == 0]
    exp_free = [(25, c) for c in range(22, 32)]
    bad_free = [(r, c) for (r, c) in free if A[r * CELL_H:(r + 1) * CELL_H, c * CELL_W:(c + 1) * CELL_W, 3].max() != 0]
    rec('last_10_cells_row25_col22_31_transparent', free == exp_free and not bad_free, {'free': free[:12], 'bad': bad_free})

    # ---- 2. 族数量表 ----
    fam_count = {}
    unparsed = []
    for e in S:
        f = fam_of(e)
        if f in ('SNOWF', 'SNOWC'):
            key = f + ('_ROCK' if e['material'] == 'ROCK' else '_GD')
        else:
            key = f
        fam_count[key] = fam_count.get(key, 0) + 1
        if parse_name(e['name']) is None:
            unparsed.append(e['name'])
    fam_ok = all(fam_count.get(k) == v for k, v in EXP_FAMILY.items()) and len(unparsed) == 0
    rec('family_count_table_R1', fam_ok, {'got': fam_count, 'exp': EXP_FAMILY, 'unparsed': unparsed[:8]})

    # ---- 3. 变体分布 ----
    vc = {v: sum(1 for e in S if e.get('variant', 0) == v) for v in range(4)}
    rec('variant_distribution_v0_406_v1_200_v2_138_v3_78', vc == EXP_VARIANT, vc)

    # ---- 4. 命名 / 元数据一致性 ----
    VINFO = J.get('variants', {})
    generic = VINFO.get('names', {}).get('generic', [])
    SN_TBL = VINFO.get('names', {})
    bad_name, bad_variant, bad_style, bad_vname = [], [], [], []
    styles = J.get('styles', {})
    for e in S:
        p = parse_name(e['name'])
        if p is None:
            bad_name.append(e['name']); continue
        pf, pmat, pst, plvl, pframe, pv = p
        if e.get('variant', 0) != pv:
            bad_variant.append((e['name'], e.get('variant'), pv))
        # style / styleName 与 styles 块一致
        f = fam_of(e)
        sn = e.get('styleName')
        if f == 'void':
            want_sn = styles.get('object', [''])[0]
        elif f == 'SLOPE':
            want_sn = styles.get('slope', [''])[0]
        elif f == 'MERGED':
            want_sn = styles.get('pondMerged', [''])[0]
        elif f == 'ROAD':
            want_sn = styles['road'][e['style']]
        elif f == 'WATER':
            want_sn = styles['water'][e['style']]
        elif f == 'FLAT':
            want_sn = styles['flat'][e['material']][e['style']]
        elif f == 'COLUMN':
            want_sn = styles['column'][e['style']]
        elif f == 'SNOWF':
            want_sn = styles['snowcoverFlat'][e['style']]
        elif f == 'SNOWC':
            want_sn = styles['snowcoverColumn'][e['style']]
        elif f == 'POND1':
            want_sn = styles['pondDamp'][e['style']]
        else:
            want_sn = sn
        if sn != want_sn:
            bad_style.append((e['name'], sn, want_sn))
        # variantName：单变体族 = ''；多族 v0 = styleName；v≥1 = styleName·generic[k] / 覆雪表
        vname = e.get('variantName', '')
        single = f in ('SLOPE', 'ROAD', 'MERGED', 'OBJECT', 'VOID')
        if single:
            want_vn = ''
        elif f in ('SNOWF', 'SNOWC'):
            tbl = SN_TBL.get('snowcoverFlat' if f == 'SNOWF' else 'snowcoverColumn', {})
            arr = tbl.get(e['material'], {}).get('s' + str(e['style']))
            want_vn = arr[pv] if arr and pv < len(arr) else sn
        else:
            want_vn = sn if pv == 0 else (sn + '·' + generic[pv] if pv < len(generic) else sn)
        if vname != want_vn:
            bad_vname.append((e['name'], vname, want_vn))
    rec('names_parseable_and_variant_suffix_match', not bad_name and not bad_variant,
        {'bad_name': bad_name[:8], 'bad_variant': bad_variant[:8]})
    rec('style_styleName_match_styles_block', not bad_style, bad_style[:8])
    rec('variantName_consistent_with_variants_metadata', not bad_vname, bad_vname[:8])

    # ---- 5. materials[].sprites 叶子：变体分层；pond s2/s3 {m0..15}；ROAD 掩码；VOID ----
    bad_leaf = []
    for m in J['materials']:
        sp = m.get('sprites', {})
        k = m['key']
        if k == 'VOID':
            if sp.get('any') != 'void':
                bad_leaf.append((k, 'void'))
            continue
        if k in MAT_LIST:
            for st in range(3):
                fl = sp.get('flat', {}).get(f's{st}')
                if not (isinstance(fl, list) and all(isinstance(row, list) for row in fl)
                        and len(fl) == V.variant_count('FLAT', k, st)):
                    bad_leaf.append((k, f'flat.s{st}'))
            hh = sp.get('h', {})
            for st in range(2):
                hl = hh.get(f's{st}')
                if not (isinstance(hl, list) and all(isinstance(row, list) for row in hl)
                        and len(hl) == V.variant_count('COLUMN', k, st)):
                    bad_leaf.append((k, f'h.s{st}'))
        if k in ('GRASS', 'DIRT', 'ROCK'):
            sc = sp.get('snowcover', {})
            for st in range(2):
                nf = V.variant_count('SNOWF', k, st)
                hc = V.variant_count('SNOWC', k, st)
                fl = sc.get('flat', {}).get(f's{st}')
                hl = sc.get('h', {}).get(f's{st}')
                if not (isinstance(fl, list) and len(fl) == nf and all(isinstance(x, list) for x in fl)):
                    bad_leaf.append((k, f'snow.flat.s{st}'))
                if not (isinstance(hl, list) and len(hl) == hc and all(isinstance(x, list) for x in hl)):
                    bad_leaf.append((k, f'snow.h.s{st}'))
        if k in ('GRASS', 'DIRT', 'SAND'):
            pd = sp.get('pond', {})
            for st in ('s2', 's3'):
                blk = pd.get(st, {})
                if len(blk) != 16 or any(blk.get(f'm{i}') != f'pond_{k.lower()}_{st}_m{i}' for i in range(16)):
                    bad_leaf.append((k, 'pond.' + st))
            for st in ('s0', 's1'):
                blk = pd.get('s1', {}).get(st)
                if not (isinstance(blk, list) and all(isinstance(x, list) for x in blk)
                        and len(blk) == V.variant_count('POND1', k, int(st[1]))):
                    bad_leaf.append((k, 'pond.s1.' + st))
        if k == 'ROAD':
            flat = sp.get('flat', {})
            for st in ('s0', 's1'):
                masks = flat.get(st)
                if not (isinstance(masks, list) and len(masks) == 16):
                    bad_leaf.append((k, 'road.' + st))
    rec('materials_sprites_variant_layered_leaves', not bad_leaf, {'bad': bad_leaf[:10]})

    # ---- 6. v0 回归 vs ref_v5（白名单） ----
    J5 = json.load(open(REF_V5_JSON, encoding='utf-8'))
    A5 = np.array(Image.open(REF_V5_PNG).convert('RGBA'))
    b5 = {e['name']: e for e in J5['sprites']}
    ref_names = [e['name'] for e in J5['sprites']]
    missing = [n for n in ref_names if n not in byname]
    v0_bad = [n for n in ref_names if n in byname and byname[n].get('variant', 0) != 0]
    rec('ref_v5_406_names_present_and_variant0', len(ref_names) == 406 and not missing and not v0_bad,
        {'ref': len(ref_names), 'missing': missing[:8], 'v0_bad': v0_bad[:8]})

    WL = json.load(open(WHITELIST, encoding='utf-8'))
    changed = {x['name']: x for x in WL['changed']}
    wl_names = set(changed)
    actual_diff, nonwl_diff = {}, []
    for n in ref_names:
        e5 = b5[n]
        c5 = A5[e5['y']:e5['y'] + e5['h'], e5['x']:e5['x'] + e5['w']]
        c6 = reg(n)
        if c5.shape != c6.shape:
            actual_diff[n] = -1.0
            (nonwl_diff if n not in wl_names else []).append(n)
            continue
        d = float((c5 != c6).any(axis=2).mean())
        actual_diff[n] = d
        if n not in wl_names and d > 0:
            nonwl_diff.append(n)
    diff_set = {n for n, d in actual_diff.items() if d > 0}
    rec('non_whitelist_v0_pixel_identical', not nonwl_diff, {'nonwl_diff': nonwl_diff[:10], 'count': len(nonwl_diff)})
    # 白名单允许差异；ratio 0 的白名单条目（如 m0 接缝未变）属 NOTE，不算超范围
    missing_in_wl = sorted(diff_set - wl_names)
    extra_in_wl = sorted(wl_names - diff_set)
    rec('whitelist_set_covers_actual_diff_set', not missing_in_wl,
        {'missing_in_wl': missing_in_wl[:8], 'extra_in_wl_zero_ratio': extra_in_wl[:10]})
    tag_exp = WL['counts']
    tag_got = {}
    ratio_bad = []
    for n, x in changed.items():
        tag_got[x['tag']] = tag_got.get(x['tag'], 0) + 1
        ar = actual_diff.get(n, -1.0)
        if abs(ar - x['diffRatio']) > 0.01:
            ratio_bad.append((n, round(ar, 4), x['diffRatio']))
    tag_got_full = {t: tag_got.get(t, 0) for t in tag_exp}
    rec('whitelist_tag_counts_match', tag_got_full == tag_exp, {'got': tag_got_full, 'exp': tag_exp})
    rec('whitelist_diffRatio_consistent_with_measure', not ratio_bad, {'bad': ratio_bad[:10]})

    # ---- 7. 变体 alpha == v0 alpha（416 个新变体）----
    new = [e for e in S if e.get('variant', 0) > 0]
    alpha_bad = []
    for e in new:
        base = re.match(r'^(.*)_v(\d+)$', e['name']).group(1)
        if base not in byname:
            alpha_bad.append((e['name'], 'base-missing')); continue
        if not np.array_equal(reg(e['name'])[..., 3], reg(base)[..., 3]):
            alpha_bad.append((e['name'], 'alpha'))
    rec('new_variant_alpha_equal_to_v0_alpha', not alpha_bad, {'new': len(new), 'bad': alpha_bad[:8]})

    # ---- 8. 变体多样性（导出图集，union alpha>0 掩码内任意通道不同）----
    def cell_diff(a, b):
        mask = (a[..., 3] > 0) | (b[..., 3] > 0)
        if mask.sum() == 0:
            return 0.0
        return float(((a != b).any(axis=2) & mask).sum() / mask.sum())

    groups = {}
    for e in S:
        p = parse_name(e['name'])
        if p is None:
            continue
        pf, pmat, pst, plvl, pframe, pv = p
        groups.setdefault((pf, pmat, pst, plvl, pframe), {})[pv] = e['name']
    bad_diff, diff_report, min_diff = [], {}, {}
    for key, members in groups.items():
        vs = sorted(members)
        if len(vs) < 2:
            continue
        ds = [cell_diff(reg(members[vs[i]]), reg(members[vs[j]])) for i in range(len(vs)) for j in range(i + 1, len(vs))]
        fam = key[0]
        th = THRESH.get(fam, 0.10)
        diff_report[key] = (len(members), round(min(ds), 4), round(float(np.mean(ds)), 4))
        min_diff[key] = min(ds)
        if min(ds) < th - 1e-9:
            bad_diff.append((key, round(min(ds), 4), th))
    rec('variant_diversity_above_threshold', not bad_diff,
        {'thresholds': THRESH, 'bad': bad_diff[:10], 'min_by_group': {str(k): v[1] for k, v in diff_report.items()}})

    # ---- 8b. 帧/掩码/级别齐全 + 非全透明（按族/材质/风格/级别聚合，忽略单帧维度）----
    frame_bad, empty_bad = [], []
    agg = {}
    for e in S:
        p = parse_name(e['name'])
        if p is None:
            continue
        pf, pmat, pst, plvl, pframe, pv = p
        frame = plvl if pf in ('COLUMN', 'SNOWC') else pframe
        agg.setdefault((pf, pmat, pst), {}).setdefault(pv, set()).add(frame)
    for key, pvmap in agg.items():
        pf = key[0]
        if pf in ('FLAT', 'POND1', 'SNOWF', 'WATER'):
            want = {0, 1, 2, 3}
        elif pf in ('COLUMN', 'SNOWC'):
            want = {1, 2, 3, 4, 5}
        elif pf == 'ROAD':
            want = set(range(16))
        else:
            want = None
        if want is not None:
            for pv, frames in pvmap.items():
                if frames != want:
                    frame_bad.append((key, pv, sorted(frames)))
        if reg(e['name'])[..., 3].max() == 0:
            empty_bad.append(e['name'])
    rec('fringe_frame_mask_level_complete_and_nonempty', not frame_bad and not empty_bad,
        {'frame_bad': frame_bad[:8], 'empty': empty_bad[:8]})

    # ---- 9. ROCK 4 变体露岩团块可区分（FLAT ROCK st0 f0）----
    profiles = []
    for v in range(4):
        n = 'snowcover_rock_f0' + (f'_v{v}' if v else '')
        if n not in byname:
            profiles.append((v, -1, -1, -1, -1, -1)); continue
        c = reg(n)
        op = c[..., 3] > 127
        lum = c[..., :3].astype(np.float32).mean(2)
        rock = op & (lum < 150)
        lab, nlab = ndimage.label(rock)
        tot = int(rock.sum())
        if nlab:
            ys, xs = np.where(lab > 0)
            cu, cv = float(xs.mean()) / CELL_W, float(ys.mean()) / CELL_H
            sizes = ndimage.sum(rock, lab, range(1, nlab + 1))
            largest = float(max(sizes) / tot)
        else:
            cu = cv = largest = 0.0; nlab = 0
        profiles.append((v, round(cu, 3), round(cv, 3), nlab, round(largest, 3), tot))

    def rock_dist(a, b):
        return ((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
    rock_same = []
    for i in range(4):
        for j in range(i + 1, 4):
            a, b = profiles[i], profiles[j]
            if rock_dist(a, b) < 0.05 and a[3] == b[3] and abs(a[4] - b[4]) < 0.05:
                rock_same.append((a[0], b[0]))
    rec('snowrock_4_variants_rock_profiles_distinguishable', not rock_same,
        {'profiles': profiles, 'same': rock_same})

    # ---- 10. variant_at 规则：分布 / 邻接冲突 / 抽样 ----
    dist, conflicts = {}, {}
    for n in (2, 3, 4):
        cnt = {k: 0 for k in range(n)}
        conf = 0
        for r in range(102):
            for c in range(256):
                k = V.variant_at(c, r, n)
                cnt[k] += 1
                if c > 0 and V.variant_at(c - 1, r, n) == k:
                    conf += 1
                if r > 0 and V.variant_at(c, r - 1, n) == k:
                    conf += 1
        tot = 256 * 102
        dist[n] = {k: round(cnt[k] / tot, 3) for k in range(n)}
        conflicts[n] = conf
    dist_ok = all(abs(frac - 1 / n) <= 0.05 / n for n, d in dist.items() for frac in d.values())
    rec('variant_at_distribution_near_equal', dist_ok, {'dist': dist})
    rec('variant_at_neighbor_conflict_zero_n3_n4', conflicts[3] == 0 and conflicts[4] == 0,
        {'conflicts': conflicts, 'note': 'n=2 被迫冲突允许，见 conflicts[2]'})
    samples = [(0, 0, 4, 1), (1, 0, 4, 2), (0, 3, 4, 2), (1, 3, 4, 3),
               (5, 7, 3, 1), (10, 12, 2, 1), (20, 30, 4, 2)]
    samp_bad = [(c, r, n, V.variant_at(c, r, n), exp) for c, r, n, exp in samples
                if V.variant_at(c, r, n) != exp]
    rec('variant_at_sample_values_match', not samp_bad, samp_bad)

    # ---- 11. SEAM 新规格：图集接缝带公式复算 + 无近白亮线 + merged alpha=255 ----
    dia, un, vn = uv_grid()
    bad_seam, bad_open, nearwhite, alpha_bad_m = [], [], [], []
    n_pix = 0; maxdev = 0.0
    for e in S:
        if not (e.get('kind') == 'pond' and e['pondState'] >= 2):
            continue
        c = reg(e['name'])
        c2 = c[0::2, 0::2]
        for d in (1, 2, 4, 8):
            t, w = dir_coords(un, vn, d)
            span_t = np.abs(t) <= CW
            if int(e['connectMask'] & d) == 0:
                continue
            sel = dia & span_t & (w <= SEAM_W)
            n_pix += int(sel.sum())
            if int(c2[sel][:, 3].min()) != 255:
                bad_open.append((e['name'], d, 'alpha'))
            want = seam_rgb(t[sel])
            got = c2[sel][:, :3].astype(np.float64)
            dev = np.abs(got - np.round(want)).max() if len(got) else 0.0
            maxdev = max(maxdev, float(dev))
            if dev > 2.0001:
                bad_seam.append((e['name'], d, round(float(dev), 2)))
        # merged 钻石区 alpha=255；近白（≥230）只允许零星高光点
        diamond = dia & (c2[..., 3] > 127)
        if (c2[..., 3][dia] != 255).any():
            alpha_bad_m.append(e['name'])
        mch = c2[..., :3].max(axis=2)
        nearwhite.append(float((mch[dia] >= 230).mean()))
    rec('seam_band_color_equals_new_formula', not bad_seam and not bad_open,
        {'pixels': n_pix, 'maxdev': round(maxdev, 2), 'bad': bad_seam[:8], 'open': bad_open[:8]})
    rec('merged_diamond_alpha_255_and_no_nearwhite_line', not alpha_bad_m and max(nearwhite) <= 0.01,
        {'alpha_bad': alpha_bad_m[:6], 'nearwhite_min_mean_max': [round(min(nearwhite), 4), round(float(np.mean(nearwhite)), 4), round(max(nearwhite), 4)]})

    # ---- 12. 源码常量核对（正则从生成器提取，独立实现不 import）----
    src = open(GEN, encoding='utf-8').read()
    def grab(pat, default=None):
        m = re.search(pat, src)
        return m.group(1) if m else default
    src_check = {
        'SEAM_W': grab(r'SEAM_W\s*=\s*([0-9.]+)'),
        'SEAM_BLEND': grab(r'SEAM_BLEND\s*=\s*([0-9.]+)'),
        'VAR_SALT': grab(r'VAR_SALT\s*=\s*0x([0-9a-fA-F]+)'),
        'base_a': '#3f7f9c' in src, 'base_b': '#2f7492' in src,
        'mix_t_0.50': '0.50' in src, 'factor_0.97': '0.97' in src, 'factor_0.06': '0.06' in src,
        'CW_0.17': grab(r'CW\s*=\s*([0-9.]+)'), 'VC_0.36': grab(r'VC\s*=\s*([0-9.]+)'),
    }
    src_ok = (src_check['SEAM_W'] == '0.028' and src_check['SEAM_BLEND'] == '0.10'
              and src_check['VAR_SALT'].lower() == '76af31c3' and src_check['base_a'] and src_check['base_b']
              and src_check['factor_0.97'] and src_check['factor_0.06'] and src_check['CW_0.17'] == '0.17'
              and src_check['VC_0.36'] == '0.36')
    rec('generator_source_constants_match_R1', src_ok, src_check)

    # ---- 13. README v6 事实（未更新则记 SKIP/NOTE）----
    README = os.path.join(ROOT, 'README.md')
    readme = open(README, encoding='utf-8').read() if os.path.exists(README) else ''
    facts = ['822', '32×26', '4096×7488', '6.0.0', 'v6']
    stale = ['406 SPR', '16×26', '5.0.0']
    missing_facts = [f for f in facts if f not in readme]
    stale_facts = [f for f in stale if f in readme]
    readme_ok = not missing_facts and not stale_facts
    rec('README_v6_facts_present_no_stale_v5', readme_ok,
        {'missing': missing_facts, 'stale': stale_facts, 'note': 'README 未更新时本项为 NOTE/FAIL，待主代理写完复跑'})

    npass = sum(1 for v in results.values() if v['pass'])
    print('\nOFFLINE SUMMARY %d/%d PASS' % (npass, len(results)))
    json.dump(results, open(os.path.join(HERE, 'offline_results_v6.json'), 'w'), ensure_ascii=False, indent=2, default=str)
    return results


if __name__ == '__main__':
    r = main()
    sys.exit(0 if all(v['pass'] for v in r.values()) else 1)
