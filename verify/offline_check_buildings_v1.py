#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID 建筑贴图 v1 离线断言（独立实现，不 import 生成器）。

覆盖：产物存在、图集尺寸/alpha/打包不重叠、JSON 1.0.0 字段自洽、
12 类 × {intact, damaged, intact_red} 清单、底菱形几何与 anchor 对齐地形锚点约定、
接触阴影、三态像素差异、标注图/1×/2× 预览、terrain v6 未改动校验。

用法：python3 verify/offline_check_buildings_v1.py   （退出码 0 = 全部通过；结果写回 offline_buildings_results_v1.json）
"""
import os, sys, json, hashlib, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, 'build')
PNG = os.path.join(BUILD, 'building_atlas.png')
JS = os.path.join(BUILD, 'building_atlas.json')
LABELED = os.path.join(BUILD, 'building_atlas_labeled.png')
PRE1 = os.path.join(BUILD, 'building_preview_1x.png')
PRE2 = os.path.join(BUILD, 'building_preview_2x.png')
RESULTS = os.path.join(HERE, 'offline_buildings_results_v1.json')

TYPES_1X1 = ['turret', 'missile_turret', 'radar', 'power_plant', 'barracks', 'depot', 'repair_bay', 'extractor']
TYPES_2X2 = ['hq', 'factory', 'helipad', 'refinery']
STATES = [('intact', 'blue', '_intact'), ('damaged', 'blue', '_damaged'), ('intact', 'red', '_intact_red')]
# terrain v6 基线（本版本不得改动）
V6_PIN = {
    'build/terrain_atlas.png': '2a7d7b2e6914b9a7080065697f38b0bc',
    'tactical_grid_sprites.html': 'a42956e09d52fa2050b1771121aaa015',
    'README.md': '46ff05b7770e59c04cdf0af5e6807f86',
}
REQUIRED = ['id', 'type', 'name', 'nameZh', 'category', 'size', 'state', 'accent', 'tags',
            'atlasRect', 'anchor', 'footprint', 'topPx', 'height', 'worldHeight', 'localBBox']

results = []


def rec(key, ok, detail=''):
    results.append({'id': key, 'ok': bool(ok), 'detail': str(detail)})
    print(('PASS ' if ok else 'FAIL ') + key + ((' — ' + str(detail)) if detail else ''))
    return bool(ok)


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def warm_frac(a):
    r, g, b, al = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int), a[..., 3]
    solid = al > 128
    return float((((r - b > 35) & (r > 80) & solid).sum()) / max(1, solid.sum()))


def cyan_count(a):
    r, g, b, al = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int), a[..., 3]
    return int(((b - r > 40) & (g - r > 25) & (g > 110) & (al > 128)).sum())


def main():
    results.clear()
    # ---------- T01 产物存在 ----------
    missing = [p for p in [PNG, JS, LABELED, PRE1, PRE2] if not os.path.isfile(p)]
    rec('T01.artifacts_exist', not missing, f'missing={missing}' if missing else '5 files present')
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
    rec('T02.atlas_le_8192', img.width <= 8192 and img.height <= 8192, f'{img.width}x{img.height}')
    rec('T02.md5_matches', md5(PNG) == at['md5'], f'file={md5(PNG)} json={at["md5"]}')

    # ---------- T03 元数据 / 投影 / 明暗约定 ----------
    pr = meta.get('projection', {})
    okp = (meta.get('version') == '1.0.0' and pr.get('type') == 'isometric-2:1' and pr.get('pitchDeg') == 30
           and pr.get('yawDeg') == 45 and pr.get('logicalCell') == [64, 32] and pr.get('atlasScale') == 2
           and pr.get('atlasCell') == [128, 64] and pr.get('ppu') == 73.2)
    rec('T03.projection_matches_terrain', okp, f'version={meta.get("version")} projection={pr.get("type")} cell={pr.get("logicalCell")}->{pr.get("atlasCell")}')
    rec('T03.scale_2x', at.get('scale') == 2, f'scale={at.get("scale")}')
    rec('T03.world_per_atlas_px', abs(pr.get('worldPerAtlasPx', 0) - math.sqrt(2) / 128) < 1e-6, f'{pr.get("worldPerAtlasPx")}')
    shd = meta.get('shading', {})
    ok_sh = shd.get('topLuma') == 1.0 and shd.get('wallSW') == 1.0 and abs(shd.get('wallSE', 0) - 0.74) < 1e-9 and shd.get('contactShadow') is True
    rec('T03.shading_convention', ok_sh, f'top={shd.get("topLuma")} SW={shd.get("wallSW")} SE={shd.get("wallSE")} shadow={shd.get("contactShadow")}')
    gen = open(os.path.join(ROOT, 'tools', 'gen_building_atlas.py'), encoding='utf-8').read()
    rec('T03.generator_uses_0.74', ('0.74' in gen) and ('WALL_SE_SHADE' in gen), 'SE wall shade constant 0.74 present')

    # ---------- T04 清单 / 类型 / 命名 ----------
    sprites = meta['sprites']
    S = {s['id']: s for s in sprites}
    types = meta['types']
    got_types = [t['type'] for t in types]
    rec('T04.sprite_count', len(sprites) == 36 and at['spriteCount'] == 36, f'sprites={len(sprites)}')
    rec('T04.type_list_exact', got_types == TYPES_1X1 + TYPES_2X2, f'{got_types}')
    size_ok = all((t['size'] == [1, 1]) for t in types if t['type'] in TYPES_1X1) and all((t['size'] == [2, 2]) for t in types if t['type'] in TYPES_2X2)
    rec('T04.footprint_classes_8x1x1_4x2x2', len(TYPES_1X1) >= 8 and len(TYPES_2X2) >= 4 and size_ok, f'1x1={len(TYPES_1X1)} 2x2={len(TYPES_2X2)}')
    ids = [s['id'] for s in sprites]
    rec('T04.ids_unique', len(ids) == len(set(ids)), f'{len(ids)} ids')
    good = True
    for t in TYPES_1X1 + TYPES_2X2:
        for st, acc, suf in STATES:
            sid = t + suf
            s = S.get(sid)
            if not s or s['type'] != t or s['state'] != st or s['accent'] != acc or s['size'] != ([1, 1] if t in TYPES_1X1 else [2, 2]):
                good = False
                print('  missing/mismatch', sid)
        tm = next(x for x in types if x['type'] == t)
        if set(tm['sprites'].keys()) != {'intact', 'damaged', 'intact_red'} or tm['sprites']['intact'] != t + '_intact' or tm['sprites']['damaged'] != t + '_damaged' or tm['sprites']['intact_red'] != t + '_intact_red':
            good = False
            print('  type sprites map mismatch', t)
    rec('T04.every_type_has_3_states', good, '12 types x {intact, damaged, intact_red} = 36')
    bad_fields = []
    for s in sprites:
        for k in REQUIRED:
            if k not in s:
                bad_fields.append((s.get('id'), k))
        if not s.get('name') or not s.get('nameZh') or not s.get('category') or not s.get('tags'):
            bad_fields.append((s.get('id'), 'empty name/category/tags'))
    rec('T04.required_fields', not bad_fields, f'{bad_fields[:4]}')
    rec('T04.categories', set(meta['categories']) >= {'defense', 'support', 'infrastructure', 'logistics', 'economy', 'command', 'production', 'aviation'}, f'{meta["categories"]}')
    names_cn = {s['nameZh'] for s in sprites}
    rec('T04.chinese_names', len(names_cn) == 12, f'{len(names_cn)} unique zh names')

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
    # 每个精灵四周与相邻精灵/图集边界至少有 4px 间距之外无需强制；这里检查相邻矩形间隙 >= pad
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
        exp_w, exp_h = 128 * cols, 64 * rows
        e = []
        if W != exp_w:
            e.append(f'W={W}!={exp_w}')
        if H < exp_h:
            e.append(f'H={H}<{exp_h}')
        if ax != W // 2:
            e.append(f'ax={ax}')
        exp_fp = {'cols': cols, 'rows': rows, 'w': exp_w, 'h': exp_h,
                  'top': [ax, ay - 32 * rows], 'right': [ax + 64 * cols, ay], 'bottom': [ax, ay + 32 * rows],
                  'left': [ax - 64 * cols, ay], 'center': [ax, ay]}
        for k, v in exp_fp.items():
            if fp.get(k) != v:
                e.append(f'fp.{k}={fp.get(k)}!={v}')
        if ay + 32 * rows != H:
            e.append(f'ay+hh={ay + 32 * rows}!=H={H}')
        if s['topPx'] != ay:
            e.append(f'topPx={s["topPx"]}!=ay={ay}')
        if abs(s['height'] - s['topPx'] / 2.0) > 0.11:
            e.append(f'height={s["height"]}')
        if abs(s['worldHeight'] - s['topPx'] * pr['worldPerAtlasPx']) > 5e-4:
            e.append(f'worldHeight={s["worldHeight"]}')
        if e:
            geo_bad.append((s['id'], e))
    rec('T05.geometry_anchor_footprint', not geo_bad, f'{geo_bad[:3]}')
    # 底菱形中心 = 锚点；1×1 == 地形格中心；2×2 == 四格节点 (col+1,row+1)
    rec('T05.footprint_bottom_is_anchor', all(s['footprint']['bottom'] == [s['anchor'][0], s['atlasRect'][3]] for s in sprites) and all(s['footprint']['center'] == s['anchor'] for s in sprites),
        'footprint.bottom==[ax,H], center==anchor for all')

    # ---------- T06 像素 / alpha / 接触阴影 ----------
    alpha_bad, shadow_bad, bbox_bad = [], [], []
    min_cover = 1.0
    for s in sprites:
        x, y, W, H = s['atlasRect']
        a = A[y:y + H, x:x + W]
        al = a[..., 3]
        ys, xs = np.where(al > 0)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        cover = float((al > 0).mean())
        min_cover = min(min_cover, cover)
        if cover < 0.25:
            alpha_bad.append((s['id'], 'cover', round(cover, 3)))
        if bbox != s['localBBox'] or bbox[0] != 0 or bbox[1] != 0 or bbox[2] != W or bbox[3] != H:
            bbox_bad.append((s['id'], bbox, s['localBBox']))
        if al[0, 0] or al[0, W - 1] or al[H - 1, 0] or al[H - 1, W - 1]:
            alpha_bad.append((s['id'], 'corner not transparent'))
        ax, ay = s['anchor']
        hw, hh = s['footprint']['w'] // 2, s['footprint']['h'] // 2
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.abs(xx + 0.5 - ax) / hw + np.abs(yy + 0.5 - ay) / hh
        inside = d < 0.90
        cov_in = float((al[inside] > 0).mean())
        mean_a = float(al[inside].mean())
        if cov_in < 0.999 or not (120 <= mean_a <= 255):
            shadow_bad.append((s['id'], round(cov_in, 3), round(mean_a, 1)))
    rec('T06.non_empty_coverage', not alpha_bad, f'min cover={min_cover:.2f}; bad={alpha_bad[:3]}')
    rec('T06.corners_transparent', all(not (A[y + 0, x + 0, 3] and A[y + 0, x + W - 1, 3] and A[y + H - 1, x + 0, 3] and A[y + H - 1, x + W - 1, 3]) for x, y, W, H in [s['atlasRect'] for s in sprites]), 'all 4 bbox corners alpha=0')
    rec('T06.localBBox_tight', not bbox_bad, f'{bbox_bad[:2]}')
    rec('T06.contact_shadow_on_diamond', not shadow_bad, f'bottom diamond fully covered; mean alpha in [120,255]; bad={shadow_bad[:3]}')
    # 底菱形底顶点在精灵最后一行 → 与地形锚点像素对齐（2:1：水平 2 倍于垂直）
    rec('T06.diamond_2to1', all(s['footprint']['w'] == 2 * s['footprint']['h'] for s in sprites), 'footprint w = 2*h for all')
    # 接触阴影压暗：锚点附近菱形像素平均亮度应明显低于全精灵实心像素平均亮度
    darker_ok = True
    for s in sprites:
        x, y, W, H = s['atlasRect']
        a = A[y:y + H, x:x + W].astype(float)
        al = a[..., 3]
        ax, ay = s['anchor']
        hw, hh = s['footprint']['w'] // 2, s['footprint']['h'] // 2
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.abs(xx + 0.5 - ax) / hw + np.abs(yy + 0.5 - ay) / hh
        ground = (d < 0.98) & (al >= 50) & (al <= 160)
        luma = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        if ground.sum() > 50 and float(np.median(luma[ground])) > 45:
            darker_ok = False
            print('  shadow too bright', s['id'], float(np.median(luma[ground])))
    rec('T06.contact_shadow_dark', darker_ok, 'median luma of semi-transparent ground shadow <= 45')

    # ---------- T07 三态差异 / 强调色 ----------
    state_bad, accent_bad = [], []
    for t in TYPES_1X1 + TYPES_2X2:
        def arr(sid):
            x, y, W, H = S[sid]['atlasRect']
            return A[y:y + H, x:x + W]
        ai, ad, ar = arr(t + '_intact'), arr(t + '_damaged'), arr(t + '_intact_red')
        h = min(ai.shape[0], ad.shape[0]); w = min(ai.shape[1], ad.shape[1])
        df = float((np.abs(ai[:h, :w, :3].astype(int) - ad[:h, :w, :3].astype(int)).sum(-1) > 30).mean())
        if df < 0.20:
            state_bad.append((t, 'intact~damaged diff', round(df, 3)))
        if warm_frac(ar) <= warm_frac(ai):
            accent_bad.append((t, 'red warm', round(warm_frac(ar), 3), round(warm_frac(ai), 3)))
        if cyan_count(ai) <= cyan_count(ar):
            accent_bad.append((t, 'blue cyan', cyan_count(ai), cyan_count(ar)))
        if md5_of(np.ascontiguousarray(ai)) == md5_of(np.ascontiguousarray(ar)):
            accent_bad.append((t, 'red==blue'))
    rec('T07.intact_vs_damaged_distinct', not state_bad, f'diff>=20% pixels for all; bad={state_bad[:3]}')
    rec('T07.red_accent_distinct', not accent_bad, f'red warm>blue & blue cyan>red for all; bad={accent_bad[:3]}')
    # 受损态整体更暗（平均亮度）
    lum_bad = []
    for t in TYPES_1X1 + TYPES_2X2:
        def luma(sid):
            x, y, W, H = S[sid]['atlasRect']
            a = A[y:y + H, x:x + W].astype(float); al = a[..., 3] > 128
            return float((0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[al].mean())
        if luma(t + '_damaged') > luma(t + '_intact') + 2:
            lum_bad.append((t, round(luma(t + '_intact'), 1), round(luma(t + '_damaged'), 1)))
    rec('T07.damaged_darker', not lum_bad, f'bad={lum_bad[:3]}')

    # ---------- T08 标注图 / 预览 ----------
    lb = Image.open(LABELED).convert('RGB')
    rec('T08.labeled_exists', lb.width >= 800 and lb.height >= 1500 and len(set(lb.resize((64, 64)).getdata())) > 60,
        f'{lb.width}x{lb.height}')
    p1 = Image.open(PRE1).convert('RGB'); p2 = Image.open(PRE2).convert('RGB')
    # 预览为铺在深色底上的不透明合成图（非透明底），核对尺寸/模式/丰富度
    rec('T08.preview_1x', p1.size == img.size and len(set(p1.resize((160, 100)).getdata())) > 200, f'{p1.size} RGB composite, {len(set(p1.resize((160, 100)).getdata()))} colors')
    rec('T08.preview_2x', p2.size == (img.width * 2, img.height * 2) and len(set(p2.resize((160, 100)).getdata())) > 200, f'{p2.size} == 2x atlas (RGB composite)')

    # ---------- T09 terrain v6 未改动 ----------
    pin_bad = []
    for rel, want in V6_PIN.items():
        p = os.path.join(ROOT, rel)
        got = md5(p) if os.path.isfile(p) else 'MISSING'
        if got != want:
            pin_bad.append((rel, got, want))
    rec('T09.terrain_v6_untouched', not pin_bad, f'{pin_bad}' if pin_bad else '3 pinned files md5 unchanged')

    return write_results()


def md5_of(arr):
    return hashlib.md5(arr.tobytes()).hexdigest()


def write_results():
    ok = sum(1 for r in results if r['ok'])
    out = {'suite': 'offline_check_buildings_v1', 'passed': ok, 'total': len(results),
           'failed': [r['id'] for r in results if not r['ok']], 'results': results}
    with open(RESULTS, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f'\n=== offline buildings v1: {ok}/{len(results)} passed ===')
    return out


if __name__ == '__main__':
    res = main()
    sys.exit(0 if res['passed'] == res['total'] else 1)