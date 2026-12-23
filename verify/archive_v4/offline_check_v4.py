#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4 回归（一）：图集/JSON/几何/像素/覆盖层离线断言。可单独运行：python3 offline_check_v4.py"""
import json, sys, math
import numpy as np
from PIL import Image, ImageDraw

ROOT = '/home/user/Doubao/chats/38461200079432194/terrain-sprites'
ATLAS = ROOT + '/build/terrain_atlas.png'
META = ROOT + '/build/terrain_atlas.json'

results = {}


def rec(k, ok, detail=''):
    results[k] = {'pass': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + k + (' | ' + str(detail) if detail != '' else ''), flush=True)


def erode(mask, r):
    out = mask.copy()
    for _ in range(r):
        m = out.copy()
        m[1:, :] &= out[:-1, :]; m[:-1, :] &= out[1:, :]
        m[:, 1:] &= out[:, :-1]; m[:, :-1] &= out[:, 1:]
        m[0, :] = False; m[-1, :] = False; m[:, 0] = False; m[:, -1] = False
        out = m
    return out


def dilate(mask, r):
    out = mask.copy()
    for _ in range(r):
        m = out.copy()
        m[1:, :] |= out[:-1, :]; m[:-1, :] |= out[1:, :]
        m[:, 1:] |= out[:, :-1]; m[:, :-1] |= out[:, 1:]
        out = m
    return out


def slope_corners_logical(d, L, k=16):
    hn, he, hs, hw = (1 if d in ('N', 'W') else 0, 1 if d in ('N', 'E') else 0,
                      1 if d in ('E', 'S') else 0, 1 if d in ('S', 'W') else 0)
    return {'N': (0, -16 - k * (L + hn)), 'E': (32, -k * (L + he)),
            'S': (0, 16 - k * (L + hs)), 'W': (-32, -k * (L + hw))}


# 设计文档给出的四角表（相对锚点逻辑 px）
DESIGN_CORNERS = {
    'N': lambda Lk: {'N': (0, -32 - Lk), 'E': (32, -16 - Lk), 'S': (0, 16 - Lk), 'W': (-32, -Lk)},
    'E': lambda Lk: {'N': (0, -16 - Lk), 'E': (32, -16 - Lk), 'S': (0, -Lk), 'W': (-32, -Lk)},
    'S': lambda Lk: {'N': (0, -16 - Lk), 'E': (32, -Lk), 'S': (0, -Lk), 'W': (-32, -16 - Lk)},
    'W': lambda Lk: {'N': (0, -32 - Lk), 'E': (32, -Lk), 'S': (0, 16 - Lk), 'W': (-32, -16 - Lk)},
}


def to_atlas(p):
    """逻辑相对锚点偏移 → 单元格 atlas 像素坐标（锚点 64,256；2×）"""
    return (64 + 2 * p[0], 256 + 2 * p[1])


def top_mask(corners, W=128, H=288, grow=0):
    img = Image.new('L', (W, H), 0)
    dr = ImageDraw.Draw(img)
    pts = [to_atlas(corners[k]) for k in ('N', 'E', 'S', 'W')]
    dr.polygon(pts, fill=255)
    return np.array(img) > 127


def walls_mask_dir(corners, d, L, k=16, W=128, H=288):
    """SE(+x) / SW(+z) 两面峭壁的期望覆盖多边形（逻辑四角 → atlas）。"""
    img = Image.new('L', (W, H), 0)
    dr = ImageDraw.Draw(img)
    eg, sg, wg = (32, 0), (0, 16), (-32, 0)   # 地面线顶点（逻辑相对锚点）
    dr.polygon([to_atlas(corners['E']), to_atlas(corners['S']), to_atlas(sg), to_atlas(eg)], fill=255)
    dr.polygon([to_atlas(corners['W']), to_atlas(corners['S']), to_atlas(sg), to_atlas(wg)], fill=255)
    return np.array(img) > 127


def main():
    J = json.load(open(META, encoding='utf-8'))
    im = Image.open(ATLAS)
    A = np.array(im)
    sp = J['sprites']
    byname = {e['name']: e for e in sp}

    # ---------- 1. 尺寸 / 计数 ----------
    rec('atlas_png_1024x7488_RGBA', A.shape == (7488, 1024, 4), A.shape)
    rec('json_size_rows_cols', J['size'] == {'w': 1024, 'h': 7488} and J['columns'] == 8 and J['rows'] == 26,
        {'size': J['size'], 'columns': J['columns'], 'rows': J['rows']})
    rec('sprite_count_206_empty_2', J['spriteCount'] == 206 and J['emptyCells'] == 2 and len(sp) == 206,
        {'spriteCount': J['spriteCount'], 'emptyCells': J['emptyCells'], 'len': len(sp)})
    rec('version_4_0_0', J['version'] == '4.0.0', J['version'])
    rec('cell_128x288_logical_64x144', J['cell']['w'] == 128 and J['cell']['h'] == 288
        and J['cell']['logicalW'] == 64 and J['cell']['logicalH'] == 144, J['cell'])
    rec('anchor_and_footprint_in_cell', J['anchorInCell']['x'] == 64 and J['anchorInCell']['y'] == 256
        and J['footprintInCell'] == {'x': 0, 'y': 224, 'w': 128, 'h': 64},
        {'anchorInCell': J['anchorInCell'], 'footprintInCell': J['footprintInCell']})

    # ---------- 2. 网格布局 / 空位透明 ----------
    cells = {}
    lay_bad = 0
    for e in sp:
        c, r = e['col'], e['row']
        if (c, r) in cells or c < 0 or c >= 8 or r < 0 or r >= 26 or e['x'] != c * 128 or e['y'] != r * 288 or e['w'] != 128 or e['h'] != 288:
            lay_bad += 1
        cells[(c, r)] = e['name']
    occupied = {(e['col'], e['row']) for e in sp}
    empties = [(c, r) for r in range(26) for c in range(8) if (c, r) not in occupied]
    rec('layout_positions_match_col_row', lay_bad == 0 and len(occupied) == 206, {'bad': lay_bad, 'occupied': len(occupied)})
    rec('empty_cells_are_last_row_tail_2', empties == [(6, 25), (7, 25)], empties[:3])
    emp_max = max(int(A[r * 288:(r + 1) * 288, c * 128:(c + 1) * 128, 3].max()) for (c, r) in empties)
    rec('empty_cells_fully_transparent', emp_max == 0, {'maxAlpha': emp_max})
    # 每个精灵都有不透明像素
    empty_sprites = [e['name'] for e in sp if int(A[e['y']:e['y'] + 288, e['x']:e['x'] + 128, 3].max()) == 0]
    rec('every_sprite_has_opaque_pixels', not empty_sprites, empty_sprites[:5])

    # ---------- 3. 逐精灵条目 ----------
    bad_fp = [e['name'] for e in sp if e['footprint'] != {'x': e['col'] * 128, 'y': e['row'] * 288 + 224, 'w': 128, 'h': 64}]
    bad_an = [e['name'] for e in sp if e['anchor'] != {'x': 64, 'y': 256}]
    rec('footprint_y_row288_plus_224', not bad_fp, bad_fp[:5])
    rec('all_sprites_anchor_64_256', not bad_an, bad_an[:5])

    # ---------- 4. 精灵清单 / 计数 ----------
    flats = [e for e in sp if e.get('layer') == 'terrain' and 'fringeMask' in e]
    SOLID = ('GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW')
    cols = [e for e in sp if e.get('layer') == 'terrain' and e.get('material') in SOLID and e.get('heightLevel', 0) >= 1 and e.get('kind') != 'slope']
    slopes = [e for e in sp if e.get('kind') == 'slope']
    waters = [e for e in sp if e['name'].startswith('water_')]
    roads = [e for e in sp if e['name'].startswith('road_')]
    objs = [e for e in sp if e.get('layer') == 'object']
    cnt = {'flat': len(flats), 'column': len(cols), 'slope': len(slopes), 'water': len(waters), 'road': len(roads), 'object': len(objs)}
    rec('counts_flat68_col40_slope60_water4_road16_obj17', cnt == {'flat': 68, 'column': 40, 'slope': 60, 'water': 4, 'road': 16, 'object': 17}, cnt)

    # 材质表
    mats = {m['key']: m for m in J['materials']}
    rec('materials_8_ids_0_to_7_SNOW_id7',
        [m['key'] for m in J['materials']] == ['VOID', 'GRASS', 'WATER', 'ROCK', 'ROAD', 'SAND', 'DIRT', 'SNOW']
        and [m['id'] for m in J['materials']] == list(range(8)) and mats['SNOW']['id'] == 7,
        [(m['key'], m['id']) for m in J['materials']])
    rec('SNOW_fields', mats['SNOW']['color'] == '#d7e3ef' and mats['SNOW']['walkable'] and mats['SNOW']['elevatable']
        and mats['SNOW']['name'] == '雪地', mats['SNOW'])
    mat_bad = []
    for k in ('GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW'):
        m = mats[k]
        s = m['sprites']
        exp_flat = [f'{k.lower()}_f{i}' for i in range(4)]
        exp_h = [f'{k.lower()}_h{lv}' for lv in range(1, 6)]
        if m.get('elevatable') is not True or s.get('flat') != exp_flat or [s.get(f'h{i}') for i in range(1, 6)] != exp_h:
            mat_bad.append(k)
        if not all(n in byname for n in exp_flat + exp_h):
            mat_bad.append(k + ':missing')
        for i, n in enumerate(exp_flat):
            if byname[n].get('fringeMask') != i or byname[n].get('heightLevel') != 0:
                mat_bad.append(n)
        for lv in range(1, 6):
            e = byname[f'{k.lower()}_h{lv}']
            if e.get('heightLevel') != lv or e.get('elevation') != 32 * lv or e.get('material') != k:
                mat_bad.append(e['name'])
            # footprint 位置像素检查（脚底菱形中心应为 anchor）
    rec('five_solid_materials_flat_f0_f3_and_h1_h5_complete', not mat_bad, mat_bad[:8])
    rec('WATER_ROAD_not_elevatable', mats['WATER']['elevatable'] is False and mats['ROAD']['elevatable'] is False
        and mats['VOID']['elevatable'] is False and mats['WATER']['walkable'] is False, None)

    # 坡材质块
    slp_bad = []
    for k in ('GRASS', 'ROCK', 'SNOW'):
        sb = mats[k].get('slopes')
        if not sb:
            slp_bad.append(k); continue
        if sb['dirs'] != ['N', 'E', 'S', 'W'] or sb['baseLevels'] != [0, 1, 2, 3, 4]:
            slp_bad.append(k + ':meta')
        for d in 'NESW':
            if sb['sprites'][d] != [f'slope_{k}_{d}_b{L}' for L in range(5)]:
                slp_bad.append(k + d)
    if 'slopes' in mats['DIRT']['sprites'] or 'slopes' in mats['SAND']['sprites']:
        slp_bad.append('DIRT/SAND should not have slopes')
    rec('slopes_block_GRASS_ROCK_SNOW_only_4dirs_x_5L', not slp_bad, slp_bad)
    rec('slope_meta_block', J['slope']['materials'] == ['GRASS', 'ROCK', 'SNOW'] and J['slope']['dirs'] == ['N', 'E', 'S', 'W']
        and J['slope']['baseLevels'] == [0, 1, 2, 3, 4] and J['slope']['naming'] == 'slope_<MAT>_<dir>_b<L>'
        and J['slope']['dirOffsetsLogicalPx'] == {'N': [32, -16], 'E': [32, 16], 'S': [-32, 16], 'W': [-32, -16]}
        and J['slope']['riseStepLogicalPx'] == 16, J['slope'].get('dirOffsetsLogicalPx'))

    # 坡精灵条目
    bad_s = []
    names = [e['name'] for e in slopes]
    for k in ('GRASS', 'ROCK', 'SNOW'):
        for d in 'NESW':
            for L in range(5):
                n = f'slope_{k}_{d}_b{L}'
                if n not in byname:
                    bad_s.append('missing:' + n); continue
                e = byname[n]
                if not (e.get('layer') == 'terrain' and e.get('kind') == 'slope' and e.get('material') == k and e.get('heightLevel') == L
                        and e.get('baseLevel') == L and e.get('topLevel') == L + 1 and e.get('riseDir') == d and e.get('elevation') == 32 * L):
                    bad_s.append(e['name'])
    if len(set(names)) != 60:
        bad_s.append('dup/short')
    rec('slope_entries_60_fields', not bad_s, bad_s[:6])

    # 高度等级表
    hl = J['heightLevels']
    ok_h = (len(hl) == 6 and [h['level'] for h in hl] == list(range(6))
            and [h['liftLogicalPx'] for h in hl] == [0, 16, 32, 48, 64, 80]
            and [h['liftPx'] for h in hl] == [0, 32, 64, 96, 128, 160]
            and [round(h['elevationWorld'], 4) for h in hl] == [0.0, 0.4082, 0.8164, 1.2246, 1.6328, 2.041]
            and J['heightStepWorld'] == 0.4082 and J['heightTint'] == [1.0, 1.05, 1.1, 1.15, 1.2, 1.26])
    rec('heightLevels_6_LV5_2.041', ok_h, {'n': len(hl), 'last': hl[-1] if hl else None, 'tint': J.get('heightTint')})

    # 物件锚点
    bad_o = [o['name'] for o in J['objects'] if o['anchor'] != {'x': 64, 'y': 256}]
    rec('objects_17_anchor_64_256', len(J['objects']) == 17 and not bad_o, {'n': len(J['objects']), 'bad': bad_o})

    # notes 含坡拼接约定关键字
    notes = '\n'.join(J['notes'])
    keys = ['slope_<MAT>_<dir>_b<L>', 'lvl=L', 'slope=dir', 'L+1', 'N/W', 'S/E', 'SNOW']
    rec('notes_mention_slope_concat_rules', all(k in notes for k in keys), [k for k in keys if k not in notes])

    # ---------- 5. 坡四角公式 / 高边与高邻格对齐 ----------
    geo_bad = []
    for k in ('GRASS', 'ROCK', 'SNOW'):
        for d in 'NESW':
            for L in range(5):
                e = byname[f'slope_{k}_{d}_b{L}']
                c = slope_corners_logical(d, L)
                exp = DESIGN_CORNERS[d](16 * L)
                if c != exp:
                    geo_bad.append((e['name'], c, exp))
                for v in c.values():
                    ax, ay = to_atlas(v)
                    if not (0 <= ax <= 128 and 0 <= ay <= 288):   # 远边顶点落在单元格边界上（与邻格共享边界）
                        geo_bad.append((e['name'], 'out_of_cell', v, (ax, ay)))
    rec('slope_corners_match_design_table_and_inside_cell', not geo_bad, geo_bad[:4])

    # 高边两端点 == 高邻格 h_{L+1} 顶面菱形的对应两个顶点
    offs = {'N': (32, -16), 'E': (32, 16), 'S': (-32, 16), 'W': (-32, -16)}
    # 高边顶点对（按 dir）
    hi_edge = {'N': ('N', 'E'), 'E': ('E', 'S'), 'S': ('S', 'W'), 'W': ('W', 'N')}
    # 邻格顶面菱形中与高边重合的两个顶点：N 邻格（中心 +32,-16）的左/下顶点；E 邻格 左/下?? 由旋转对称给出
    # 统一用：高边两顶点(逻辑) == 邻格中心 + 邻格顶面顶点(±32,0)/(0,±16) − (0,16(L+1))
    ngb_vertex = {  # 邻格 h_{L+1} 顶面对应两顶点：按该邻格自身坐标（相对邻格中心）的逻辑偏移（未减高度）
        'N': [(-32, 0), (0, 16)],     # 邻格左、下顶点
        'E': [(0, 16), (32, 0)],      # hmm 直接做集合比较更稳：见下
        'S': [(0, -16), (-32, 0)],
        'W': [(32, 0), (0, -16)],
    }
    # 直接用"邻格 h_{L+1} 顶面四顶点集合"来比对高边端点集合
    def col_top_vertices(center_off, L2, k=16):
        cx, cy = center_off
        return {(cx + dx, cy + dy - k * L2) for dx, dy in ((0, -16), (32, 0), (0, 16), (-32, 0))}
    align_bad = []
    for d in 'NESW':
        for L in range(5):
            c = slope_corners_logical(d, L)
            edge = {c[a] for a in hi_edge[d]}
            nv = col_top_vertices(offs[d], L + 1)
            if not edge <= nv:
                align_bad.append((d, L, sorted(edge), sorted(nv)))
            # 另外：低边（不含高边顶点的另外两顶点）应落在高度 Lk 的"平铺菱形边界"上：
            # 连续的低边两端点逐像素重合：low 边 = 另外两顶点（若不为高边）→ 相对本格平铺菱形顶点下移 Lk
            base = {'N': (0, -16), 'E': (32, 0), 'S': (0, 16), 'W': (-32, 0)}
            low_edge = {c[a] for a in c if a not in hi_edge[d]}
            exp_low = {(base[a][0], base[a][1] - 16 * L) for a in c if a not in hi_edge[d]}
            if low_edge != exp_low:
                align_bad.append((d, L, 'low', sorted(low_edge), sorted(exp_low)))
    rec('slope_high_edge_equals_neighbor_h(L+1)_top_vertices', not align_bad, align_bad[:3])
    # 低边顶点数：高边 2 个顶点，另外 2 个顶点 = 低边（其中部分方向 N/E 低边两端分别是高边端点本身…）见上 align 检查已覆盖

    # ---------- 6. 坡精灵像素几何（顶面 + SE/SW 峭壁 多边形覆盖 vs alpha） ----------
    geo_px = {'slope_core_min': 1.0, 'slope_outside_max': 0, 'slope_worst': None, 'col_core_min': 1.0, 'col_outside_max': 0, 'col_worst': None}
    for e in slopes:
        d, L = e['riseDir'], e['baseLevel']
        c = slope_corners_logical(d, L)
        expm = top_mask(c) | walls_mask_dir(c, d, L)
        cell = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128, 3] > 127
        core = erode(expm, 2)
        cov = (cell & core).sum() / max(1, core.sum())
        outside = int((cell & ~dilate(expm, 3)).sum())
        # 还要：期望多边形之外但 alpha>0 的不允许；期望多边形内明显缺失不允许
        if cov < geo_px['slope_core_min']:
            geo_px['slope_core_min'] = cov; geo_px['slope_worst'] = e['name']
        geo_px['slope_outside_max'] = max(geo_px['slope_outside_max'], outside)
    for e in cols:   # 25 个柱体：顶面(上移 L*16) + SE/SW 墙(地面→顶面)
        L = e['heightLevel']
        c = {'N': (0, -16 - 16 * L), 'E': (32, -16 * L), 'S': (0, 16 - 16 * L), 'W': (-32, -16 * L)}
        expm = top_mask(c) | walls_mask_dir(c, None, L)
        cell = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128, 3] > 127
        core = erode(expm, 2)
        cov = (cell & core).sum() / max(1, core.sum())
        outside = int((cell & ~dilate(expm, 3)).sum())
        if cov < geo_px['col_core_min']:
            geo_px['col_core_min'] = cov; geo_px['col_worst'] = e['name']
        geo_px['col_outside_max'] = max(geo_px['col_outside_max'], outside)
    rec('slope_pixels_fill_top_and_SE_SW_walls_no_holes', geo_px['slope_core_min'] > 0.985 and geo_px['slope_outside_max'] <= 60,
        {k: (round(v, 4) if isinstance(v, float) else v) for k, v in geo_px.items()})
    rec('column_pixels_fill_top_and_walls_no_holes', geo_px['col_core_min'] > 0.985 and geo_px['col_outside_max'] <= 60,
        {'col_core_min': round(geo_px['col_core_min'], 4), 'col_worst': geo_px['col_worst'], 'col_outside_max': geo_px['col_outside_max']})

    # ---------- 7. SNOW 外观抽查：雪平铺/柱体亮、偏蓝白 ----------
    def mean_rgb(name):
        e = byname[name]
        reg = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128]
        m = reg[:, :, 3] > 127
        return [float(x) for x in reg[:, :, :3][m].mean(axis=0)]
    snow_f0 = mean_rgb('snow_f0'); grass_f0 = mean_rgb('grass_f0'); snow_h5 = mean_rgb('snow_h5'); snow_h1 = mean_rgb('snow_h1')
    def top_center_mean(name, lv):
        e = byname[name]
        cx0 = e['x'] + 64 - 10; cy0 = e['y'] + 256 - 32 * lv - 5
        reg = A[cy0:cy0 + 10, cx0:cx0 + 20]
        return [float(x) for x in reg[:, :, :3].reshape(-1, 3).mean(axis=0)]
    st1 = top_center_mean('snow_h1', 1); st5 = top_center_mean('snow_h5', 5); gt3 = top_center_mean('grass_h3', 3)
    ok_snow = (min(snow_f0) > 150 and snow_f0[2] >= snow_f0[0] and sum(snow_f0) / 3 > sum(grass_f0) / 3 + 60
               and sum(st1) / 3 > 150 and sum(st5) > sum(st1) and min(st1) > 140)
    rec('snow_flat_bright_bluish_white_and_top_tint_rises', ok_snow, {'snow_f0': snow_f0, 'grass_f0': grass_f0, 'top_h1': st1, 'top_h5': st5, 'grass_top_h3': gt3})
    # SNOW 柱体 5 个两两不同（高度可辨）
    hs = [A[byname[f'snow_h{i}']['y']:byname[f'snow_h{i}']['y'] + 288, byname[f'snow_h{i}']['x']:byname[f'snow_h{i}']['x'] + 128, 3] > 127 for i in range(1, 6)]
    area = [int(x.sum()) for x in hs]
    rec('snow_columns_h1_h5_area_grows_with_height', area == sorted(area) and len(set(area)) == 5, area)

    # =================== v4：覆雪 / 地块积水状态 / 覆雪物件 ===================
    # ---- 8. JSON 条目自洽：snowcover 27 / pond 36 / 覆雪物件 6 ----
    snow_flat = [e for e in sp if e['name'].startswith('snowcover_') and e.get('kind') == 'flat']
    snow_col = [e for e in sp if e['name'].startswith('snowcover_') and e.get('kind') == 'column']
    ponds = [e for e in sp if e.get('kind') == 'pond']
    snow_objs = [e for e in sp if e.get('layer') == 'object' and e.get('snow')]
    rec('v4_sprite_counts_snowcover27_pond36_snowobj6', (len(snow_flat), len(snow_col), len(ponds), len(snow_objs)) == (12, 15, 36, 6),
        {'snow_flat': len(snow_flat), 'snow_col': len(snow_col), 'pond': len(ponds), 'snow_objs': len(snow_objs)})
    bad = []
    for m in ('GRASS', 'DIRT', 'ROCK'):
        k = m.lower()
        for fm in range(4):
            n = f'snowcover_{k}_f{fm}'
            e = byname.get(n)
            if not e or not (e['layer'] == 'terrain' and e['kind'] == 'flat' and e['material'] == m and e['cover'] == 'snow'
                             and e['heightLevel'] == 0 and e['fringeMask'] == fm and e['elevation'] == 0):
                bad.append(n)
        for lv in range(1, 6):
            n = f'snowcover_{k}_h{lv}'
            e = byname.get(n)
            if not e or not (e['layer'] == 'terrain' and e['kind'] == 'column' and e['material'] == m and e['cover'] == 'snow'
                             and e['heightLevel'] == lv and e['elevation'] == 32 * lv):
                bad.append(n)
    rec('v4_snowcover_entries_fields', not bad, bad[:6])
    bad = []
    for m in ('GRASS', 'DIRT', 'SAND'):
        k = m.lower()
        for st in (1, 2, 3):
            for fm in range(4):
                n = f'pond_{k}_s{st}_f{fm}'
                e = byname.get(n)
                if not e or not (e['layer'] == 'terrain' and e['kind'] == 'pond' and e['material'] == m and e['pondState'] == st
                                 and e['stateName'] == {1: 'damp', 2: 'shallow', 3: 'flooded'}[st]
                                 and e['heightLevel'] == 0 and e['fringeMask'] == fm and e['elevation'] == 0):
                    bad.append(n)
    rec('v4_pond_entries_fields_36', not bad and len({e['name'] for e in ponds}) == 36, bad[:6])
    # 材质表 sprites.snowcover / pond / covers
    bad = []
    for m in ('GRASS', 'DIRT', 'ROCK'):
        k = m.lower(); sc = mats[m]['sprites'].get('snowcover')
        if not sc or sc.get('flat') != [f'snowcover_{k}_f{i}' for i in range(4)] or [sc.get(f'h{i}') for i in range(1, 6)] != [f'snowcover_{k}_h{i}' for i in range(1, 6)]:
            bad.append(m + ':snowcover')
        if any(n not in byname for n in sc['flat'] + [sc[f'h{i}'] for i in range(1, 6)]):
            bad.append(m + ':missing')
    for m in ('SAND', 'SNOW'):
        if 'snowcover' in mats[m]['sprites']:
            bad.append(m + ':should not snowcover')
    for m in ('GRASS', 'DIRT', 'SAND'):
        k = m.lower(); pd = mats[m]['sprites'].get('pond')
        if not pd or {st: pd.get(f's{st}') for st in (1, 2, 3)} != {st: [f'pond_{k}_s{st}_f{i}' for i in range(4)] for st in (1, 2, 3)}:
            bad.append(m + ':pond')
    if 'pond' in mats['ROCK']['sprites'] or 'pond' in mats['SNOW']['sprites'] or 'pond' in mats['WATER']['sprites']:
        bad.append('ROCK/SNOW/WATER should not pond')
    exp_covers = {'GRASS': ['snow', 'pond'], 'DIRT': ['snow', 'pond'], 'ROCK': ['snow'], 'SAND': ['pond'],
                  'SNOW': [], 'WATER': [], 'ROAD': [], 'VOID': []}
    for m, cv in exp_covers.items():
        if mats[m].get('covers') != cv:
            bad.append(f'{m}:covers={mats[m].get("covers")}')
    rec('v4_material_sprites_snowcover_pond_covers', not bad, bad[:8])
    # 覆雪物件：字段 + 与 base 物件 anchor/footprint 一致
    bad = []
    smap = {'pine_snow_s': 'pine_s', 'pine_snow_m': 'pine_m', 'pine_snow_l': 'pine_l',
            'bush_snow_a': 'bush_a', 'boulder_snow_a': 'boulder_a', 'boulder_snow_b': 'boulder_b'}
    jb = {o['name']: o for o in J['objects']}
    for n, b in smap.items():
        e = byname.get(n)
        if not e or b not in jb or b not in byname:
            bad.append('missing:' + n); continue
        if not (e.get('layer') == 'object' and e.get('snow') is True and e.get('cover') == 'snow' and e.get('base') == b):
            bad.append(n + ':fields')
        def rel_fp(x):
            return (x['footprint']['x'] - x['col'] * 128, x['footprint']['y'] - x['row'] * 288, x['footprint']['w'], x['footprint']['h'])
        if not (e['anchor'] == byname[b]['anchor'] and rel_fp(e) == rel_fp(byname[b]) and rel_fp(byname[b]) == (0, 224, 128, 64)
                and e['kind'] == byname[b]['kind'] and e['category'] == byname[b]['category']):
            bad.append(n + ':geometry')
        o = jb[n]
        if not (o.get('snow') is True and o.get('base') == b and o['anchor'] == jb[b]['anchor']
                and (o['footprint']['x'] - o['col'] * 128, o['footprint']['y'] - o['row'] * 288, o['footprint']['w'], o['footprint']['h']) == (0, 224, 128, 64)):
            bad.append(n + ':json-object')
    rec('v4_snow_objects_6_match_base_anchor_footprint', not bad, bad[:6])
    # cover meta 块
    cm = J.get('cover', {})
    ok_cm = (cm.get('states', {}).get('cover') == {'none': 0, 'snow': 1}
             and cm.get('states', {}).get('pond') == {'dry': 0, 'damp': 1, 'shallow': 2, 'flooded': 3}
             and cm.get('snow', {}).get('materials') == ['GRASS', 'DIRT', 'ROCK']
             and cm.get('pond', {}).get('materials') == ['GRASS', 'DIRT', 'SAND']
             and cm.get('pond', {}).get('naming') == 'pond_<MAT>_s<state>_f<fringeMask>'
             and cm.get('pond', {}).get('sprites', {}).get('s1') == [f'pond_{m.lower()}_s1_f{i}' for m in ('GRASS', 'DIRT', 'SAND') for i in range(4)]
             and cm.get('pond', {}).get('sprites', {}).get('s3') == [f'pond_{m.lower()}_s3_f{i}' for m in ('GRASS', 'DIRT', 'SAND') for i in range(4)]
             and cm.get('snow', {}).get('sprites', {}).get('flat') == [f'snowcover_{m.lower()}_f{i}' for m in ('GRASS', 'DIRT', 'ROCK') for i in range(4)]
             and cm.get('snow', {}).get('sprites', {}).get('columns') == [f'snowcover_{m.lower()}_h{lv}' for m in ('GRASS', 'DIRT', 'ROCK') for lv in range(1, 6)]
             and cm.get('snowObjects', {}).get('map') == {b: n for n, b in smap.items()}
             and all(k in cm for k in ('cellRule', 'autoClear', 'mutex', 'snowCoverLook', 'pondLook', 'snowObjectRule')))
    rec('v4_cover_meta_block_complete', ok_cm, sorted(cm.keys()))
    notes4 = '\n'.join(J['notes'])
    keys4 = ['MAP.cover', 'MAP.pond', 'snowcover_<MAT>_f0..f3', 'pond_<MAT>_s<1|2|3>_f0..f3', '互斥', 'pine_snow_s',
             '· 覆雪 / · 潮湿 / · 浅积水 / · 积水', 's1 微暗', '206']
    rec('v4_notes_mention_cover_rules', all(k in notes4 for k in keys4), [k for k in keys4 if k not in notes4])
    rec('v4_model_string_has_pond_state', 'pond state' in J['model'] and 'snow cover' in J['model'], J['model'][:120])

    # ---- 9. 像素：覆雪/积水与 base 轮廓完全一致（alpha 逐像素相等） ----
    def alpha_of(name):
        e = byname[name]
        return A[e['y']:e['y'] + 288, e['x']:e['x'] + 128, 3]
    bad = []
    for m in ('GRASS', 'DIRT', 'ROCK'):
        k = m.lower()
        for fm in range(4):
            if not np.array_equal(alpha_of(f'snowcover_{k}_f{fm}'), alpha_of(f'{k}_f{fm}')):
                bad.append(f'snowcover_{k}_f{fm}')
        for lv in range(1, 6):
            if not np.array_equal(alpha_of(f'snowcover_{k}_h{lv}'), alpha_of(f'{k}_h{lv}')):
                bad.append(f'snowcover_{k}_h{lv}')
    rec('v4_snowcover_alpha_identical_to_base_27', not bad, bad[:6])
    bad = []
    for m in ('GRASS', 'DIRT', 'SAND'):
        k = m.lower()
        for st in (1, 2, 3):
            for fm in range(4):
                if not np.array_equal(alpha_of(f'pond_{k}_s{st}_f{fm}'), alpha_of(f'{k}_f{fm}')):
                    bad.append(f'pond_{k}_s{st}_f{fm}')
    rec('v4_pond_alpha_identical_to_base_flat_36', not bad, bad[:6])
    # 覆雪物件 alpha 与 base 物件逐像素一致
    bad = [n for n, b in smap.items() if not np.array_equal(alpha_of(n), alpha_of(b))]
    rec('v4_snow_objects_alpha_identical_to_base', not bad, bad)

    # ---- 10. 像素：覆雪更亮更白；积水状态逐级变蓝变多水 ----
    def water_frac(name):
        e = byname[name]; reg = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128].astype(np.int32)
        m = reg[:, :, 3] > 127
        r, g, b = reg[:, :, 0][m], reg[:, :, 1][m], reg[:, :, 2][m]
        # 水色像素：蓝通道明显高于红且够亮（b>r+16：薄水层叠在沙/泥暖底上时仍显著偏蓝；不受背缘反光强度影响）
        return float(((b > r + 16) & (b > 70)).mean())
    def bright(name):
        e = byname[name]; reg = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128].astype(np.float32)
        m = reg[:, :, 3] > 127
        return float(reg[:, :, :3][m].mean())
    wf_snow = [water_frac(f'snowcover_rock_h{lv}') for lv in (3, 4)]
    snap_ok = water_frac('snow_f0') > 0.5     # SNOW 本身也是蓝白
    snow_rgb = []
    for fm in range(4):
        e = byname[f'snowcover_grass_f{fm}']; reg = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128]
        snow_rgb.append(float(reg[:, :, :3][reg[:, :, 3] > 127].mean()))
    rec('v4_snowcover_flat_brighter_than_base', all(b > bright('grass_f0') + 40 for b in snow_rgb), {'snow_rgb': [round(b, 1) for b in snow_rgb], 'grass': round(bright('grass_f0'), 1)})
    bad = []
    stats = {}
    for m in ('GRASS', 'DIRT', 'SAND'):
        k = m.lower()
        w1 = np.mean([water_frac(f'pond_{k}_s1_f{fm}') for fm in range(4)])
        w2 = np.mean([water_frac(f'pond_{k}_s2_f{fm}') for fm in range(4)])
        w3 = np.mean([water_frac(f'pond_{k}_s3_f{fm}') for fm in range(4)])
        b0 = np.mean([bright(f'{k}_f{fm}') for fm in range(4)])
        b1 = np.mean([bright(f'pond_{k}_s1_f{fm}') for fm in range(4)])
        stats[k] = {'wf': [round(w1, 3), round(w2, 3), round(w3, 3)], 'br': [round(b0, 1), round(b1, 1)]}
        if not (w1 < w2 < w3 and w3 > 0.70 and w2 > 0.30 and w1 < 0.15):
            bad.append(k + ':water_frac')
        if not (b1 < b0 - 6):
            bad.append(k + ':damp_darker')
    rec('v4_pond_states_water_fraction_and_damp_darker', not bad, stats)
    # s3 水色比湖 WATER 略浅（亮度更高），且保留材质色相（三种材质 s3 颜色互不相同）
    def mean_rgb(name):
        e = byname[name]; reg = A[e['y']:e['y'] + 288, e['x']:e['x'] + 128]
        m = reg[:, :, 3] > 127
        return [float(x) for x in reg[:, :, :3][m].mean(axis=0)]
    w_rgb = mean_rgb('water_0')
    s3m = {m: mean_rgb(f'pond_{m.lower()}_s3_f0') for m in ('GRASS', 'DIRT', 'SAND')}
    ok_l = (all(sum(v) / 3 > sum(w_rgb) / 3 + 8 for v in s3m.values())
            and all(abs(s3m['GRASS'][i] - s3m['DIRT'][i]) + abs(s3m['GRASS'][i] - s3m['SAND'][i]) > 6 for i in range(3)))
    rec('v4_pond_s3_lighter_than_lake_and_material_hue_kept', ok_l, {'water0': [round(x, 1) for x in w_rgb], 's3': {k: [round(x, 1) for x in v] for k, v in s3m.items()}})
    # 覆雪柱体：顶面有雪（比 base 柱体亮），峭壁保留基材（SE 暗面仍存在：底部亮面 < 顶部）
    def col_top_bottom(name, lv):
        e = byname[name]
        top = A[e['y'] + 256 - 32 * lv - 10:e['y'] + 256 - 32 * lv + 10, e['x'] + 44:e['x'] + 84, :3].reshape(-1, 3).mean()
        bot = A[e['y'] + 250:e['y'] + 284, e['x'] + 40:e['x'] + 110, :3].reshape(-1, 3).mean()
        return float(top), float(bot)
    bad = []
    for m in ('GRASS', 'DIRT', 'ROCK'):
        for lv in (1, 3, 5):
            t, b = col_top_bottom(f'snowcover_{m.lower()}_h{lv}', lv)
            t0, b0 = col_top_bottom(f'{m.lower()}_h{lv}', lv)
            if not (t > t0 + 25):
                bad.append(f'{m}_h{lv}:{t:.0f}/{t0:.0f}')
    rec('v4_snowcover_columns_top_snowier_than_base', not bad, bad[:6])

    npass = sum(1 for v in results.values() if v['pass'])
    print('\nOFFLINE SUMMARY %d/%d PASS' % (npass, len(results)))
    return results


if __name__ == '__main__':
    r = main()
    json.dump(r, open('/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/o_000DkqeTfPO/v4test/offline_results.json', 'w'), ensure_ascii=False, indent=2)
    sys.exit(0 if all(v['pass'] for v in r.values()) else 1)