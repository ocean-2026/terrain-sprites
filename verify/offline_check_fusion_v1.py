#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // FUSION v1 离线断言（独立实现，不 import 生成器）。

覆盖：产物存在、图集尺寸/alpha/打包不重叠、JSON 1.0.0 字段自洽、
2 类型 × {intact, damaged_l1, damaged_l2, damaged} 清单、等距投影几何与 anchor/footprint 对齐、
紧包围盒、四级损坏像素差异 / 暖色火焰 / 暗色核心 / 完好态冰蓝青、标注图与 1×/2× 预览、
ply2d 切片条、terrain v6 / buildings v1 / 旧 zip 未改动校验。

用法：python3 verify/offline_check_fusion_v1.py
（退出码 0 = 全部通过；结果写回 offline_fusion_results_v1.json）
"""
import os, sys, json, hashlib, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, 'build')
PNG = os.path.join(BUILD, 'fusion_atlas.png')
JS = os.path.join(BUILD, 'fusion_atlas.json')
LABELED = os.path.join(BUILD, 'fusion_atlas_labeled.png')
PRE1 = os.path.join(BUILD, 'fusion_preview_1x.png')
PRE2 = os.path.join(BUILD, 'fusion_preview_2x.png')
PLY = os.path.join(BUILD, 'ply2d')
RESULTS = os.path.join(HERE, 'offline_fusion_results_v1.json')

FUSION_TYPES = ['fusion_ring', 'fusion_titan']
STATES = ['intact', 'damaged_l1', 'damaged_l2', 'damaged']
DAMAGE_LEVEL = {'intact': 0, 'damaged_l1': 1, 'damaged_l2': 2, 'damaged': 3}
REQUIRED = ['id', 'type', 'name', 'nameZh', 'category', 'size', 'state', 'accent', 'tags',
            'damageLevel', 'atlasRect', 'anchor', 'footprint', 'topPx', 'height', 'worldHeight', 'localBBox']

# 旧产物基线（本版本不得改动）
PIN_V6 = {
    'build/terrain_atlas.png': '2a7d7b2e6914b9a7080065697f38b0bc',
    'tactical_grid_sprites.html': 'a42956e09d52fa2050b1771121aaa015',
    'README.md': '46ff05b7770e59c04cdf0af5e6807f86',
}
PIN_BLD = {
    'build/building_atlas.png': '115576625cb171fe88c36bb257e3dfe3',
    'build/building_atlas.json': 'b0b1866149417db1ac3df86209941b06',
    'build/building_atlas_labeled.png': '88ab9d86fb78741b10f4d99fb8d1d906',
    'build/building_preview_1x.png': '7c8528c1bbb1e2ee1bee204b3b7b8898',
    'build/building_preview_2x.png': '4266d95692f4541632df9c0f2b472e8f',
    'tactical_grid_buildings.html': 'cb5735719d688008f3daed9f083dd8f8',
    'tools/buildings_ext.js': '8b8ac14ff3503ce4e74c123faca88b30',
    'tools/build_buildings_html.py': '58a57a0ccb17b48357056748df13f0e6',
    'tools/gen_building_atlas.py': 'a12dc8f1f2f00797b9884df580767059',
}
PIN_ZIP = {
    '../terrain-sprites-v6.zip': '15b6b0ac06bc904eab0f8d2942348960',
    '../terrain-sprites-buildings-v1.zip': '84821c0f8c8c7de2a8d2134aec8affd5',
}

results = []


def rec(key, ok, detail=''):
    results.append({'id': key, 'ok': bool(ok), 'detail': str(detail)})
    print(('PASS ' if ok else 'FAIL ') + key + ((' — ' + str(detail)) if detail else ''))
    return bool(ok)


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    results.clear()

    # ---------- T01 产物存在 ----------
    core = [PNG, JS, LABELED, PRE1, PRE2, os.path.join(PLY, 'index.json')]
    missing = [p for p in core if not os.path.isfile(p)]
    for tid in FUSION_TYPES:
        for st in STATES:
            sid = f'{tid}_{st}'
            for ext in ('png', 'json'):
                p = os.path.join(PLY, f'{sid}.stack.{ext}')
                if not os.path.isfile(p):
                    missing.append(p)
    rec('T01.artifacts_exist', not missing, f'missing={missing[:5]}' if missing else 'atlas/labeled/previews/ply2d present')
    if missing:
        return write_results()

    # ---------- T02 PNG 基本属性 / md5 ----------
    img = Image.open(PNG)
    A = np.array(img.convert('RGBA'))
    meta = json.load(open(JS, encoding='utf-8'))
    at = meta['atlas']
    rec('T02.png_rgba', img.mode == 'RGBA', f'mode={img.mode}')
    rec('T02.png_dims', (img.width, img.height) == (at['width'], at['height']) == (A.shape[1], A.shape[0]),
        f'png={img.width}x{img.height} json={at["width"]}x{at["height"]}')
    rec('T02.md5_matches', md5(PNG) == at['md5'], f'file={md5(PNG)} json={at["md5"]}')

    # ---------- T03 元数据 / 投影 / 明暗约定 ----------
    pr = meta.get('projection', {})
    okp = (meta.get('version') == '1.0.0' and meta.get('name') == 'TACTICAL GRID // FUSION'
           and pr.get('type') == 'isometric-2:1' and pr.get('pitchDeg') == 30 and pr.get('yawDeg') == 45
           and pr.get('ppu') == 73.2 and pr.get('logicalCell') == [64, 32]
           and pr.get('atlasScale') == 2 and pr.get('atlasCell') == [128, 64])
    rec('T03.meta_projection', okp, f'version={meta.get("version")} name={meta.get("name")} proj={pr.get("type")}')
    rec('T03.scale_2x', at.get('scale') == 2, f'scale={at.get("scale")}')
    rec('T03.world_per_atlas_px', abs(pr.get('worldPerAtlasPx', 0) - math.sqrt(2) / 128) < 1e-6,
        f'{pr.get("worldPerAtlasPx")}')
    shd = meta.get('shading', {})
    rec('T03.shading_convention', shd.get('topLuma') == 1.13 and shd.get('wallSW') == 0.84
        and shd.get('wallSE') == 0.60 and shd.get('contactShadow') is True,
        f'top={shd.get("topLuma")} SW={shd.get("wallSW")} SE={shd.get("wallSE")} shadow={shd.get("contactShadow")}')

    # ---------- T04 类别 / 类型清单 / 命名 ----------
    rec('T04.categories', meta.get('categories') == ['power'], f'{meta.get("categories")}')
    sprites = meta['sprites']
    S = {s['id']: s for s in sprites}
    types = meta['types']
    got_types = [t['type'] for t in types]
    rec('T04.sprite_count', len(sprites) == 8 and at['spriteCount'] == 8, f'sprites={len(sprites)}')
    rec('T04.type_list_exact', got_types == FUSION_TYPES, f'{got_types}')
    tmap = {t['type']: t for t in types}
    good = True
    detail = []
    for tid in FUSION_TYPES:
        t = tmap[tid]
        exp_size = [1, 1] if tid == 'fusion_ring' else [2, 2]
        if t['size'] != exp_size:
            good = False; detail.append(f'{tid} size {t["size"]}')
        if t['category'] != 'power' or '聚变' not in t['nameZh']:
            good = False; detail.append(f'{tid} cat/zh {t["category"]} {t["nameZh"]}')
        if not ({'fusion', 'reactor', 'power'} <= set(t['tags'])):
            good = False; detail.append(f'{tid} tags {t["tags"]}')
        if list(t['sprites'].keys()) != STATES:
            good = False; detail.append(f'{tid} sprites {list(t["sprites"].keys())}')
        if t.get('damageLevels') != DAMAGE_LEVEL:
            good = False; detail.append(f'{tid} damageLevels {t.get("damageLevels")}')
        for st in STATES:
            sid = f'{tid}_{st}'
            s = S.get(sid)
            if not s or s['type'] != tid or s['state'] != st or s['size'] != exp_size \
                    or s['damageLevel'] != DAMAGE_LEVEL[st] or s['category'] != 'power':
                good = False; detail.append(f'{sid} mismatch')
            if s and ('fusion' not in s['tags'] or 'reactor' not in s['tags'] or 'power' not in s['tags']):
                good = False; detail.append(f'{sid} tags')
    rec('T04.every_type_has_4_states', good, f'2 types x 4 states = 8; bad={detail[:3]}')
    ids = [s['id'] for s in sprites]
    rec('T04.ids_unique', len(ids) == len(set(ids)), f'{len(ids)} ids')
    bad_fields = [(s.get('id'), k) for s in sprites for k in REQUIRED if k not in s]
    empty_name = [s.get('id') for s in sprites if not s.get('name') or not s.get('nameZh')]
    rec('T04.required_fields', not bad_fields and not empty_name, f'{bad_fields[:3]} empty={empty_name[:3]}')

    # ---------- T05 图集打包 / 几何 / 锚点 ----------
    rects = []
    inside = True
    for s in sprites:
        x, y, W, H = s['atlasRect']
        if x < 0 or y < 0 or x + W > img.width or y + H > img.height:
            inside = False
        rects.append((s['id'], x, y, x + W, y + H))
    rec('T05.rects_inside_atlas', inside, f'{len(rects)} rects')
    overlaps = []
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            _, ax0, ay0, ax1, ay1 = rects[i]
            _, bx0, by0, bx1, by1 = rects[j]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                overlaps.append((rects[i][0], rects[j][0]))
    rec('T05.rects_no_overlap', not overlaps, f'overlaps={overlaps[:3]}')
    min_gap = 999
    for i in range(len(rects)):
        for j in range(len(rects)):
            if i == j:
                continue
            _, ax0, ay0, ax1, ay1 = rects[i]
            _, bx0, by0, bx1, by1 = rects[j]
            dx = max(bx0 - ax1, ax0 - bx1)
            dy = max(by0 - ay1, ay0 - by1)
            if dy < 0 and dx >= 0:
                min_gap = min(min_gap, dx)
    rec('T05.rect_padding_ge_4', min_gap >= 4, f'min horizontal gap={min_gap}px')

    geo_bad = []
    for s in sprites:
        x, y, W, H = s['atlasRect']
        ax, ay = s['anchor']
        cols, rows = s['size']
        fp = s['footprint']
        e = []
        if W != 128 * cols:
            e.append(f'W={W}!={128*cols}')
        if H != ay + 32 * rows:
            e.append(f'H={H}!={ay+32*rows}')
        if ax != W // 2:
            e.append(f'ax={ax}!=W//2')
        exp_fp = {'cols': cols, 'rows': rows, 'w': 128 * cols, 'h': 64 * rows,
                  'top': [ax, ay - 32 * rows], 'right': [ax + 64 * cols, ay],
                  'bottom': [ax, ay + 32 * rows], 'left': [ax - 64 * cols, ay],
                  'center': [ax, ay]}
        for k, v in exp_fp.items():
            if fp.get(k) != v:
                e.append(f'fp.{k}={fp.get(k)}!={v}')
        if fp.get('center') != [ax, ay]:
            e.append('anchor!=footprint.center')
        lx0, ly0, lx1, ly1 = s['localBBox']
        top_px = ay - ly0
        if top_px <= 0:
            e.append(f'topPx={top_px}<=0')
        if s['topPx'] != top_px:
            e.append(f'topPx={s["topPx"]}!={top_px}')
        if abs(s['height'] - round(top_px / 2, 1)) > 1e-9:
            e.append(f'height={s["height"]}!=round({top_px}/2,1)')
        if abs(s['worldHeight'] - round(top_px * math.sqrt(2) / 128, 4)) > 1e-9:
            e.append(f'worldHeight={s["worldHeight"]}')
        if e:
            geo_bad.append((s['id'], e))
    rec('T05.geometry_anchor_footprint', not geo_bad, f'{geo_bad[:3]}')

    # ---------- T06 像素 / alpha / 紧包围盒 ----------
    alpha_bad, bbox_bad = [], []
    min_cover = 1.0
    for s in sprites:
        x, y, W, H = s['atlasRect']
        a = A[y:y + H, x:x + W]
        al = a[..., 3]
        ys, xs = np.where(al > 0)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        cover = float((al > 0).mean())
        min_cover = min(min_cover, cover)
        if cover < 0.10:
            alpha_bad.append((s['id'], 'cover', round(cover, 3)))
        if bbox != s['localBBox']:
            bbox_bad.append((s['id'], bbox, s['localBBox']))
        if al[0, 0] or al[0, W - 1] or al[H - 1, 0] or al[H - 1, W - 1]:
            alpha_bad.append((s['id'], 'corner not transparent'))
    rec('T06.non_empty_coverage', not alpha_bad, f'min cover={min_cover:.3f}; bad={alpha_bad[:3]}')
    rec('T06.localBBox_tight', not bbox_bad, f'{bbox_bad[:2]}')

    # 8 个 rect 拼合后与 PNG alpha 非零像素一致：图集 alpha 像素不得落在任何 rect 之外
    mask = np.zeros(A.shape[:2], bool)
    for s in sprites:
        x, y, W, H = s['atlasRect']
        mask[y:y + H, x:x + W] = True
    outside = int(((A[..., 3] > 0) & ~mask).sum())
    rec('T06.alpha_union_consistent', outside == 0, f'alpha px outside rects={outside}')

    # ---------- T07 四级损坏差异 / 强调色 / 暗色核心 ----------
    def crop(sid):
        x, y, W, H = S[sid]['atlasRect']
        return A[y:y + H, x:x + W]

    def frac(a, pred):
        al = a[..., 3] > 128
        return float((pred(a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)) & al).sum())

    def luma_mean(a):
        al = a[..., 3] > 128
        return float((0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[al].mean())

    state_bad, color_bad, dark_bad = [], [], []
    for tid in FUSION_TYPES:
        ai = crop(f'{tid}_intact')
        ad = crop(f'{tid}_damaged')
        h = min(ai.shape[0], ad.shape[0]); w = min(ai.shape[1], ad.shape[1])
        df = float((np.abs(ai[:h, :w, :3].astype(int) - ad[:h, :w, :3].astype(int)).sum(-1) > 30).mean())
        if df < 0.20:
            state_bad.append((tid, 'intact~damaged diff', round(df, 3)))
        if luma_mean(ad) >= luma_mean(ai) - 2:
            color_bad.append((tid, 'damaged darker', round(luma_mean(ai), 1), round(luma_mean(ad), 1)))
        fire_i = frac(ai, lambda r, g, b: (r > g) & (g >= b) & (r > 120))
        fire_d = frac(ad, lambda r, g, b: (r > g) & (g >= b) & (r > 120))
        if not fire_d > fire_i:
            color_bad.append((tid, 'warm fire', fire_i, fire_d))
        dark_d = frac(ad, lambda r, g, b: (r < 70) & (g < 70) & (b < 70))
        if dark_d < 0.05:
            dark_bad.append((tid, 'dark core', round(dark_d, 3)))
        # L1/L2/L3 两两不同（>2%）
        for a, b in [('damaged_l1', 'damaged_l2'), ('damaged_l2', 'damaged'), ('intact', 'damaged_l1')]:
            aa, bb = crop(f'{tid}_{a}'), crop(f'{tid}_{b}')
            hh = min(aa.shape[0], bb.shape[0]); ww = min(aa.shape[1], bb.shape[1])
            dd = float((np.abs(aa[:hh, :ww, :3].astype(int) - bb[:hh, :ww, :3].astype(int)).sum(-1) > 30).mean())
            if dd < 0.02:
                state_bad.append((tid, f'{a}~{b}', round(dd, 3)))
        ice_i = frac(ai, lambda r, g, b: (b - r > 25) & (g - r > 15))
        if ice_i < 0.15:
            color_bad.append((tid, 'intact ice cyan', round(ice_i, 3)))
    rec('T07.intact_vs_damaged_distinct', not state_bad, f'diff>=20% intact~L3; L1/L2/L3 pairwise>2%; bad={state_bad[:3]}')
    rec('T07.damaged_darker_and_warm', not color_bad, f'damaged darker + fire>intact + ice>15%; bad={color_bad[:3]}')
    rec('T07.damaged_dark_core', not dark_bad, f'dark neutral px>=5%; bad={dark_bad[:3]}')

    # ---------- T08 标注图 / 预览 ----------
    lb = Image.open(LABELED)
    rec('T08.labeled_png', lb.mode == 'RGB' and lb.width >= 800 and lb.height >= 1000, f'{lb.size} {lb.mode}')
    p1 = Image.open(PRE1); p2 = Image.open(PRE2)
    rec('T08.preview_1x', p1.mode == 'RGB' and p1.size == img.size, f'{p1.size} {p1.mode}')
    rec('T08.preview_2x', p2.mode == 'RGB' and p2.size == (img.width * 2, img.height * 2), f'{p2.size} {p2.mode}')

    # ---------- T09 ply2d 切片条 ----------
    idx = json.load(open(os.path.join(PLY, 'index.json'), encoding='utf-8'))
    stacks = idx.get('stacks', [])
    ply_bad = []
    if len(stacks) != 8:
        ply_bad.append(f'index stacks={len(stacks)}!=8')
    for st in stacks:
        png_p = st['file'] if os.path.isabs(st['file']) else os.path.join(ROOT, st['file']); json_p = st['json'] if os.path.isabs(st['json']) else os.path.join(ROOT, st['json'])
        if not os.path.isfile(png_p) or not os.path.isfile(json_p):
            ply_bad.append((os.path.basename(png_p), 'missing'))
            continue
        sj = json.load(open(json_p, encoding='utf-8'))
        sid = sj['type'] + '_' + sj['state']
        sp = S.get(sid)
        frames = sj['frames']; zlv = sj['zLevels']
        if len(frames) != len(zlv):
            ply_bad.append((sid, f'frames={len(frames)}!=zLevels={len(zlv)}'))
        exp_h = sum(f['h'] for f in frames)
        if sj['sheetHeight'] != exp_h:
            ply_bad.append((sid, f'sheetHeight={sj["sheetHeight"]}!=sum {exp_h}'))
        if sj['frameWidth'] != sj['sheetWidth']:
            ply_bad.append((sid, 'frameWidth!=sheetWidth'))
        if sp and sj['sheetWidth'] != sp['atlasRect'][2]:
            ply_bad.append((sid, f'sheetWidth={sj["sheetWidth"]}!=sprite W={sp["atlasRect"][2]}'))
        sim = Image.open(png_p)
        if sim.size != (sj['sheetWidth'], sj['sheetHeight']):
            ply_bad.append((sid, f'png size={sim.size}!={(sj["sheetWidth"], sj["sheetHeight"])}'))
        sa = np.array(sim.convert('RGBA'))
        if int((sa[..., 3] > 0).sum()) == 0:
            ply_bad.append((sid, 'stack png empty'))
    rec('T09.ply2d_stacks', not ply_bad, f'{len(stacks)} stacks; bad={ply_bad[:3]}')

    # ---------- T10 旧产物未改动 ----------
    pin_bad = []
    for group, pins in (('v6', PIN_V6), ('bld', PIN_BLD), ('zip', PIN_ZIP)):
        for rel, want in pins.items():
            p = os.path.join(ROOT, rel)
            got = md5(p) if os.path.isfile(p) else 'MISSING'
            if got != want:
                pin_bad.append((group, rel, got, want))
    rec('T10.legacy_artifacts_untouched', not pin_bad, f'{pin_bad[:3]}' if pin_bad else 'v6 + buildings v1 + zips md5 unchanged')

    # ---------- T11 源 HTML 归档存在 ----------
    src = [os.path.join(ROOT, 'source', 'fusion-reactor-ring.html'),
           os.path.join(ROOT, 'source', 'fusion-reactor-titan.html')]
    src_missing = [p for p in src if not os.path.isfile(p)]
    rec('T11.source_archives_present', not src_missing, f'missing={src_missing}' if src_missing else 'ring/titan source html archived')

    return write_results()


def write_results():
    ok = sum(1 for r in results if r['ok'])
    out = {'suite': 'offline_check_fusion_v1', 'time': time_str(), 'passed': ok, 'total': len(results),
           'failed': [r['id'] for r in results if not r['ok']], 'items': results}
    with open(RESULTS, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f'\n=== offline fusion v1: {ok}/{len(results)} passed ===')
    return out


def time_str():
    import time as _t
    return _t.strftime('%Y-%m-%d %H:%M:%S')


if __name__ == '__main__':
    res = main()
    sys.exit(0 if res['passed'] == res['total'] else 1)
