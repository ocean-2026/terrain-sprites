#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // SMOOTH v2 全量回归：离线断言 + HTML 静态 + 干净副本复现 + 无头浏览器桌面/手机交互 + 截图。

A. 离线（独立实现，不 import 生成器；仅读 build/ 产物与 json）：
   A01 v1 全部受保护产物 md5 未变（聚变 v1 / 建筑 v1 / terrain v6 / README / 工具脚本）
   A02 旧 zip（v2..v6 / buildings-v1 / fusion-v1）md5 未变
   A03 聚变 v2 JSON 契约（version 2.0.0 / smooth.level=light / 8 精灵 id·顺序·anchor·footprint·atlasRect 尺寸与 v1 全等）
   A04 建筑 v2 JSON 契约（version 2.0.0 / smooth.level=light / 36 精灵 id 集合与 v1 全等 / 12 类型·tags·sprite 映射一致）
   A05 图集 PNG 自洽：RGBA、尺寸 == JSON、md5 == JSON、精灵矩形在界内不重叠、精灵外区域全透明、spriteCount 一致
   A06 alpha 非空 / 无背景残留：锚点不透明、四角透明、透明占比≥20%、底菱形覆盖率≥0.40、不透明占比 0.25~0.85
   A07 锚点 / footprint 几何：anchor==footprint.center；rect 宽 == cols*128；rect 高 == anchor.y + rows*32；topPx 合法
   A08 v1→v2 差分统计：轮廓 IoU（≥0.94 聚变 / ≥0.85 建筑）、AA 边缘像素数（v2 显著多于 v1）、聚变明度下降（不过白）
   A09 平滑定标：DEFAULT_LEVEL == light；盲评 blind_pick.json picked_level == light；候选样张齐全
   A10 ply2d_v2：8 条 stack（png+json）+ index.json，格式 2.0.0
   A11 标注 / 预览 / 对比图 / 候选样张文件存在且非空
B. HTML 静态：标题 / BUILD 2.2.0 / __BUILDING_META__ 44 精灵·14 类型·smooth.level=light；
   内嵌合成图集 2048×1640 md5 一致、像素 == building_atlas_v2@(0,0) + fusion_atlas_v2@(0,1248)；fusion rect.y 偏移与 atlasCanvasY
C. 干净副本复现：仅复制必要输入 → gen_fusion_atlas_v2 + gen_building_atlas_v2 + build_v2_html → 11 产物逐字节 md5 一致
D. 桌面 1440×820 交互（见各 D0x 断言）
E. 手机 390×844 触摸
F. 截图产物
G. zip 校验（存在时）：unzip -t、无 __pycache__/日志、含关键文件

用法：python3 verify/verify_smooth_v2.py   （环境变量 SMOOTH_VERIFY_PHASE=all|offline|html|cleanroom|desktop|mobile|shots|zip）
结果写 verify/verify_smooth_v2_results.json；日志 verify/verify_smooth_v2.log。
"""
import os, sys, json, time, shutil, subprocess, hashlib, base64, re, io
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(ROOT)
HERE = os.path.join(ROOT, 'verify')
sys.path.insert(0, HERE)
HTML_PATH = os.path.join(ROOT, 'tactical_grid_v2.html')
HTML_URL = 'file://' + HTML_PATH
WORK = '/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/o_000DkqeTfPO/v2work'
REPRO_BASE = os.path.join(WORK, 'cleanroom_smooth_v2')
CHROME = '/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome'
ARGS = ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
LOG_PATH = os.path.join(HERE, 'verify_smooth_v2.log')
RES_PATH = os.path.join(HERE, 'verify_smooth_v2_results.json')
CLEAN_PATH = os.path.join(HERE, 'cleanroom_smooth_v2.json')
ZIP_PATH = os.path.join(PARENT, 'terrain-sprites-fusion-v2.zip')
os.environ.pop('PLAYWRIGHT_DRIVER_PATH', None)

# v1 / terrain v6 受保护产物（来自 KEY_FACTS 与 README_fusion.md §11）
V1_PROTECTED = OrderedDict([
    ('build/fusion_atlas.png', 'a64302c2d0ebe53bca01d680c42aa4b5'),
    ('build/fusion_atlas.json', '36fdff641717f358b66485a03971ca38'),
    ('build/fusion_atlas_labeled.png', 'dcc16c7b58c86cd84d88b4cab987ba46'),
    ('build/fusion_preview_1x.png', 'dac0f26cea94beb9c75cefee279c65ec'),
    ('build/fusion_preview_2x.png', '68abe0779fb797f80d9241b8f377b406'),
    ('build/ply2d/index.json', '9bfa176f04aee9c925f4f070f5b374cc'),
    ('tactical_grid_fusion.html', 'c92679be1a7cb3176b1acdf0b732dd22'),
    ('tools/gen_fusion_atlas.py', '796855def979d0117c01d4912a6081b5'),
    ('tools/build_fusion_html.py', 'cdbaa087afd62e673b52dccb812d086a'),
    ('tools/fusion_ext.js', 'e45dec152f5da998920733b0628a0354'),
    ('tools/shot_fusion.py', '8517ed3c39bcaa173f4bc448409f059c'),
    ('source/fusion-reactor-ring.html', '92f2f92babc01484a1a9c5348bc5aa96'),
    ('source/fusion-reactor-titan.html', '5f73506bb4cf3f02f111420dda74d30e'),
    ('build/building_atlas.png', '115576625cb171fe88c36bb257e3dfe3'),
    ('build/building_atlas.json', 'b0b1866149417db1ac3df86209941b06'),
    ('build/building_atlas_labeled.png', '88ab9d86fb78741b10f4d99fb8d1d906'),
    ('build/building_preview_1x.png', '7c8528c1bbb1e2ee1bee204b3b7b8898'),
    ('build/building_preview_2x.png', '4266d95692f4541632df9c0f2b472e8f'),
    ('tactical_grid_buildings.html', 'cb5735719d688008f3daed9f083dd8f8'),
    ('tools/buildings_ext.js', '8b8ac14ff3503ce4e74c123faca88b30'),
    ('tools/build_buildings_html.py', '58a57a0ccb17b48357056748df13f0e6'),
    ('tools/gen_building_atlas.py', 'a12dc8f1f2f00797b9884df580767059'),
    ('build/terrain_atlas.png', '2a7d7b2e6914b9a7080065697f38b0bc'),
    ('tactical_grid_sprites.html', 'a42956e09d52fa2050b1771121aaa015'),
    ('README.md', '46ff05b7770e59c04cdf0af5e6807f86'),
])
OLD_ZIPS = OrderedDict([
    ('terrain-sprites-v2.zip', '4330b7552d7bad8faccbb341888d5014'),
    ('terrain-sprites-v3.zip', '484bb0b4254e9474816271de87cca456'),
    ('terrain-sprites-v4.zip', 'f49b3231d91f064574e366c08a3ec914'),
    ('terrain-sprites-v5.zip', '639feecd198f43fd08a0c582d1461753'),
    ('terrain-sprites-v6.zip', '15b6b0ac06bc904eab0f8d2942348960'),
    ('terrain-sprites-buildings-v1.zip', '84821c0f8c8c7de2a8d2134aec8affd5'),
    ('terrain-sprites-fusion-v1.zip', '3660f30fd2a9356394c5e6837b442cff'),
])

results = OrderedDict()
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
        json.dump({'suite': 'verify_smooth_v2', 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'passed': passed, 'total': len(results), 'failed': failed, 'items': results},
                  f, ensure_ascii=False, indent=1)
    return passed, failed


def out(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    logf.write(s + '\n')
    logf.flush()


def rec(key, ok, detail=''):
    results[key] = {'ok': bool(ok), 'detail': str(detail)[:700]}
    out(('PASS ' if ok else 'FAIL ') + key + ((' — ' + str(detail)[:420]) if detail else ''))
    return bool(ok)


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def _rgba(path):
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert('RGBA')
    return im, np.array(im)


def _crop(arr, e):
    x, y, w, h = e['atlasRect']
    return arr[y:y + h, x:x + w]


def _anchor_canvas(crop, anc, W=440, H=600, AY=400):
    import numpy as np
    c = np.zeros((H, W, 4), np.uint8)
    h, w = crop.shape[:2]
    ox = (W - w) // 2
    oy = AY - anc[1]
    c[oy:oy + h, ox:ox + w] = crop
    return c


def _iou(a, b):
    import numpy as np
    ma = a[..., 3] >= 128
    mb = b[..., 3] >= 128
    return float((ma & mb).sum() / max(1, (ma | mb).sum()))


def _aa_edges(c):
    import numpy as np
    al = c[..., 3].astype(int)
    pad = np.pad(al, 1, mode='edge')
    mx = np.maximum.reduce([pad[1:-1, :-2], pad[1:-1, 2:], pad[:-2, 1:-1], pad[2:, 1:-1]])
    mn = np.minimum.reduce([pad[1:-1, :-2], pad[1:-1, 2:], pad[:-2, 1:-1], pad[2:, 1:-1]])
    return int(((al >= 30) & (al <= 225) & (mx >= 240) & (mn <= 10)).sum())


def _luma(c):
    m = c[..., 3] >= 200
    rgb = c[..., :3][m].astype(float)
    return float((0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]).mean())


# =====================================================================
def section_a():
    import numpy as np
    out('--- A. offline contract ---')
    # A01 v1 受保护产物
    bad = []
    for rel, want in V1_PROTECTED.items():
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            bad.append((rel, 'missing'))
        else:
            got = md5(p)
            if got != want:
                bad.append((rel, got[:10], want[:10]))
    rec('A01.v1_artifacts_immutable', not bad, f'{len(V1_PROTECTED)} protected files; mismatches={bad}')
    # A02 旧 zip（旧 zip 位于项目父目录；在解压副本中运行时不存在 → 记 SKIP，不算失败）
    present_z = [(n, w) for n, w in OLD_ZIPS.items() if os.path.isfile(os.path.join(PARENT, n))]
    if not present_z:
        rec('A02.old_zips_immutable', True, 'SKIP: 7 old zips not beside ROOT (unpacked copy) — 在项目目录运行才校验')
    else:
        badz = [(n, md5(os.path.join(PARENT, n))[:10], w[:10]) for n, w in present_z if md5(os.path.join(PARENT, n)) != w]
        missz = [n for n, _ in OLD_ZIPS.items() if not os.path.isfile(os.path.join(PARENT, n))]
        rec('A02.old_zips_immutable', not badz and not missz, f'{len(present_z)}/{len(OLD_ZIPS)} zips present; mismatches={badz}; missing={missz}')

    f1 = json.load(open(os.path.join(ROOT, 'build', 'fusion_atlas.json'), encoding='utf-8'))
    f2 = json.load(open(os.path.join(ROOT, 'build', 'fusion_atlas_v2.json'), encoding='utf-8'))
    b1 = json.load(open(os.path.join(ROOT, 'build', 'building_atlas.json'), encoding='utf-8'))
    b2 = json.load(open(os.path.join(ROOT, 'build', 'building_atlas_v2.json'), encoding='utf-8'))

    # A03 聚变 v2 JSON 契约
    s1 = {s['id']: s for s in f1['sprites']}
    s2 = {s['id']: s for s in f2['sprites']}
    shared = ['type', 'name', 'nameZh', 'category', 'size', 'state', 'accent', 'damageLevel', 'anchor', 'footprint']
    diffs = []
    for sid, a in s1.items():
        if sid not in s2:
            diffs.append((sid, 'missing')); continue
        b = s2[sid]
        for k in shared:
            if a.get(k) != b.get(k):
                diffs.append((sid, k, a.get(k), b.get(k)))
        if abs(a.get('topPx', 0) - b.get('topPx', 0)) > 1 or abs(b['height'] - b['topPx'] / 2.0) > 1e-6:
            diffs.append((sid, 'topPx/height', a.get('topPx'), b.get('topPx'), b.get('height')))
        if a['atlasRect'][2:] != b['atlasRect'][2:]:
            diffs.append((sid, 'rectWH', a['atlasRect'][2:], b['atlasRect'][2:]))
        if 'smooth-v2' not in b.get('tags', []):
            diffs.append((sid, 'tag'))
    ok = (f2['version'] == '2.0.0' and f2['smooth']['version'] == '2.0.0' and f2['smooth']['level'] == 'light'
          and f1['atlas']['width'] == f2['atlas']['width'] and f1['atlas']['height'] == f2['atlas']['height']
          and f2['atlas']['spriteCount'] == 8 and len(f2['sprites']) == 8 and [s['id'] for s in f2['sprites']] == [s['id'] for s in f1['sprites']]
          and len(f2['types']) == 2 and [t['type'] for t in f2['types']] == [t['type'] for t in f1['types']]
          and not diffs)
    rec('A03.fusion_v2_json_contract', ok, f'ids/order/anchor/footprint/rectWH ALL equal to v1 (8/8); topPx |Δ|<=1 (AA 顶裁取整); diffs={diffs[:4]}; smooth.level={f2["smooth"]["level"]}')

    # A04 建筑 v2 JSON 契约
    t1 = {s['id']: s for s in b1['sprites']}
    t2 = {s['id']: s for s in b2['sprites']}
    diffs = []
    if set(t1) != set(t2):
        diffs.append(('idset', sorted(set(t1) ^ set(t2))[:6]))
    andy = []
    for sid, a in t1.items():
        b = t2.get(sid)
        if not b:
            continue
        for k in ['type', 'name', 'nameZh', 'category', 'size', 'state', 'accent']:
            if a.get(k) != b.get(k):
                diffs.append((sid, k, a.get(k), b.get(k)))
        # v2 因超采样顶裁对齐，画布原点相对 v1 有 ≤2px 的 y 取整差（landing 公式不变，见 A07）
        if a['anchor'][0] != b['anchor'][0] or abs(a['anchor'][1] - b['anchor'][1]) > 2:
            diffs.append((sid, 'anchor_shift', a['anchor'], b['anchor']))
        andy.append(b['anchor'][1] - a['anchor'][1])
        if 'smooth-v2' not in b.get('tags', []):
            diffs.append((sid, 'tag'))
    for tag_, jm_ in (('fusion', f2), ('building', b2)):
        for e_ in jm_['sprites']:
            if abs(e_['worldHeight'] - e_['height'] * 0.0220967) > 0.0004:
                diffs.append((e_['id'], 'worldHeight/height', e_['worldHeight'], e_['height']))
    ty1 = {t['type']: t for t in b1['types']}
    ty2 = {t['type']: t for t in b2['types']}
    tydiff = []
    for ty, a in ty1.items():
        b = ty2.get(ty)
        if not b:
            tydiff.append((ty, 'missing')); continue
        for k in ['name', 'nameZh', 'category', 'size', 'sprites']:
            if a.get(k) != b.get(k):
                tydiff.append((ty, k, a.get(k), b.get(k)))
        if sorted(x for x in a.get('tags', []) if x != 'smooth-v2') != sorted(x for x in b.get('tags', []) if x != 'smooth-v2'):
            tydiff.append((ty, 'tags'))
    ok = (b2['version'] == '2.0.0' and b2['smooth']['version'] == '2.0.0' and b2['smooth']['level'] == 'light'
          and b2['atlas']['width'] == 2048 and b2['atlas']['height'] == 1248 and b2['atlas']['spriteCount'] == 36
          and len(b2['sprites']) == 36 and len(b2['types']) == 12 and not diffs and not tydiff
          and len(t2) == 36 and sum(1 for s in b2['sprites'] if s['state'] == 'intact') == 24
          and sum(1 for s in b2['sprites'] if s['id'].endswith('_intact_red')) == 12
          and sum(1 for s in b2['sprites'] if s['accent'] == 'red') == 12
          and sum(1 for s in b2['sprites'] if s['state'] == 'damaged') == 12)
    rec('A04.building_v2_json_contract', ok, f'sprites=36 types=12 (intact 24 incl. 12 red-accent, damaged 12); anchor dx=0, dy in [{min(andy)},{max(andy)}] px (canvas top-align rounding only); diffs={diffs[:4]} tydiff={tydiff[:3]}')

    # A05 图集 PNG 自洽
    probs = []
    for tag, jm, png in (('fusion', f2, 'build/fusion_atlas_v2.png'), ('building', b2, 'build/building_atlas_v2.png')):
        p = os.path.join(ROOT, png)
        im, arr = _rgba(p)
        if im.mode != 'RGBA':
            probs.append((tag, 'mode', im.mode))
        if im.size != (jm['atlas']['width'], jm['atlas']['height']):
            probs.append((tag, 'size', im.size, jm['atlas']))
        if md5(p) != jm['atlas']['md5']:
            probs.append((tag, 'md5', md5(p)[:10], jm['atlas']['md5'][:10]))
        if len(jm['sprites']) != jm['atlas']['spriteCount']:
            probs.append((tag, 'count'))
        H, W = arr.shape[:2]
        cover = np.zeros((H, W), bool)
        for e in jm['sprites']:
            x, y, w, h = e['atlasRect']
            if x < 0 or y < 0 or x + w > W or y + h > H:
                probs.append((tag, e['id'], 'oob', e['atlasRect']))
                continue
            if cover[y:y + h, x:x + w].any():
                probs.append((tag, e['id'], 'overlap'))
            cover[y:y + h, x:x + w] = True
        outside = int(arr[..., 3][~cover].sum())
        if outside != 0:
            probs.append((tag, 'pixels_outside_rects_alpha_sum', outside))
        probs_nonzero = int(((arr[..., 3] > 0) & (~cover)).sum())
        if probs_nonzero:
            probs.append((tag, 'outside_nonzero', probs_nonzero))
    rec('A05.atlas_png_selfconsistent', not probs, f'RGBA/dims/md5/rects in-bounds & disjoint/outside transparent; probs={probs[:5]}')

    # A06 alpha 非空 / 无背景残留
    probs = []
    stats = {}
    for tag, jm, png in (('fusion', f2, 'build/fusion_atlas_v2.png'), ('building', b2, 'build/building_atlas_v2.png')):
        im, arr = _rgba(os.path.join(ROOT, png))
        dmin, tmin, omin, dmax_o = 9, 9, 9, 0
        for e in jm['sprites']:
            c = _crop(arr, e)
            h, w = c.shape[:2]
            ax, ay = e['anchor']
            fp = e['footprint']
            if c[ay, ax, 3] < 128:
                probs.append((tag, e['id'], 'anchor_transparent', int(c[ay, ax, 3])))
            cr = [int(c[0, 0, 3]), int(c[0, w - 1, 3]), int(c[h - 1, 0, 3]), int(c[h - 1, w - 1, 3])]
            if any(cr):
                probs.append((tag, e['id'], 'corner_opaque', cr))
            tr = float((c[..., 3] == 0).mean())
            op = float((c[..., 3] >= 128).mean())
            yy, xx = np.mgrid[0:h, 0:w]
            dmask = (np.abs(xx - ax + 0.5) / (fp['w'] / 2) + np.abs(yy - ay + 0.5) / (fp['h'] / 2) <= 1.0) & (yy >= ay)
            dcov = float((c[..., 3][dmask] >= 128).mean())
            stats[e['id']] = (round(dcov, 3), round(tr, 3), round(op, 3))
            dmin = min(dmin, dcov); tmin = min(tmin, tr); omin = min(omin, op); dmax_o = max(dmax_o, op)
            if dcov < 0.40:
                probs.append((tag, e['id'], 'diamond_cov', round(dcov, 3)))
            if tr < 0.20:
                probs.append((tag, e['id'], 'transparent_share', round(tr, 3)))
            if not (0.20 <= op <= 0.85):
                probs.append((tag, e['id'], 'opaque_share', round(op, 3)))
            if tag == 'building' and not (c[h - 1, :, 3] > 0).any():
                probs.append((tag, e['id'], 'bottom_row_transparent'))
            if int((c[..., 3] >= 128).sum()) < 1500:
                probs.append((tag, e['id'], 'too_few_opaque'))
        stats[tag] = (round(dmin, 3), round(tmin, 3), round(omin, 3), round(dmax_o, 3))
    rec('A06.alpha_nonempty_no_background_residue', not probs,
        f'min diamond cov {stats["fusion"][0]}/{stats["building"][0]}; min transparent {stats["fusion"][1]}/{stats["building"][1]}; '
        f'opaque range {stats["fusion"][2]}~{stats["fusion"][3]} / {stats["building"][2]}~{stats["building"][3]}; probs={probs[:5]}')

    # A07 锚点 / footprint 几何（44 精灵）
    probs = []
    for tag, jm in (('fusion', f2), ('building', b2)):
        for e in jm['sprites']:
            fp = e['footprint']; ax, ay = e['anchor']; x, y, w, h = e['atlasRect']; cols, rows = fp['cols'], fp['rows']
            if fp['center'] != [ax, ay]:
                probs.append((e['id'], 'center!=anchor', fp['center'], e['anchor']))
            if fp['cols'] != e['size'][0] or fp['rows'] != e['size'][1]:
                probs.append((e['id'], 'cols/rows!=size'))
            if fp['top'] != [ax, ay - rows * 32] or fp['bottom'] != [ax, ay + rows * 32] or fp['left'] != [ax - cols * 64, ay] or fp['right'] != [ax + cols * 64, ay]:
                probs.append((e['id'], 'diamond_pts', fp['top'], fp['bottom'], fp['left'], fp['right']))
            if fp['w'] != cols * 128 or fp['h'] != rows * 64:
                probs.append((e['id'], 'footprint_wh', fp['w'], fp['h']))
            if w != cols * 128 or (h - (ay + rows * 32)) not in (0, 1) or ax != w // 2:
                probs.append((e['id'], 'rect_geometry', (w, h, ax, ay)))
            if not (0 < e['topPx'] <= ay):
                probs.append((e['id'], 'topPx', e['topPx'], ay))
        n1 = sum(1 for e in jm['sprites'] if e['size'] == [1, 1]); n2 = sum(1 for e in jm['sprites'] if e['size'] == [2, 2])
        out(f'   [{tag}] 1x1={n1} 2x2={n2}')
    rec('A07.anchor_footprint_geometry', not probs, f'44 sprites; probs={probs[:6]}')

    # A08 v1→v2 差分统计
    f1im, f1arr = _rgba(os.path.join(ROOT, 'build', 'fusion_atlas.png'))
    _, f2arr = _rgba(os.path.join(ROOT, 'build', 'fusion_atlas_v2.png'))
    b1im, b1arr = _rgba(os.path.join(ROOT, 'build', 'building_atlas.png'))
    _, b2arr = _rgba(os.path.join(ROOT, 'build', 'building_atlas_v2.png'))

    def diff_stats(sp1, arr1, sp2, arr2, min_iou):
        m1 = {s['id']: s for s in sp1['sprites']}
        m2 = {s['id']: s for s in sp2['sprites']}
        rows = []
        for sid, a in m1.items():
            if sid not in m2:
                continue
            ca = _anchor_canvas(_crop(arr1, a), a['anchor'])
            cb = _anchor_canvas(_crop(arr2, m2[sid]), m2[sid]['anchor'])
            rows.append({'id': sid, 'iou': round(_iou(ca, cb), 4), 'aa_v1': _aa_edges(ca), 'aa_v2': _aa_edges(cb),
                         'luma_v1': round(_luma(ca), 1), 'luma_v2': round(_luma(cb), 1)})
        return rows

    frows = diff_stats(f1, f1arr, f2, f2arr, 0.94)
    brows = diff_stats(b1, b1arr, b2, b2arr, 0.85)
    fmin = min(r['iou'] for r in frows); bmin = min(r['iou'] for r in brows)
    favg = sum(r['iou'] for r in frows) / len(frows); bavg = sum(r['iou'] for r in brows) / len(brows)
    faa1 = sum(r['aa_v1'] for r in frows); faa2 = sum(r['aa_v2'] for r in frows)
    baa1 = sum(r['aa_v1'] for r in brows); baa2 = sum(r['aa_v2'] for r in brows)
    fl1 = sum(r['luma_v1'] for r in frows) / len(frows); fl2 = sum(r['luma_v2'] for r in frows) / len(frows)
    bl1 = sum(r['luma_v1'] for r in brows) / len(brows); bl2 = sum(r['luma_v2'] for r in brows) / len(brows)
    ok = (fmin >= 0.94 and favg >= 0.96 and bmin >= 0.85 and bavg >= 0.93
          and faa2 >= 4 * max(1, faa1) and baa2 >= 4 * max(1, baa1)
          and fl2 <= fl1 * 0.93 and abs(bl2 - bl1) <= 4.0)
    rec('A08.v1_v2_diff_stats', ok,
        f'fusion IoU min {fmin:.3f}/avg {favg:.3f}, AA edges {faa1}->{faa2}, luma {fl1:.1f}->{fl2:.1f}; '
        f'building IoU min {bmin:.3f}/avg {bavg:.3f}, AA edges {baa1}->{baa2}, luma {bl1:.1f}->{bl2:.1f} (palette preserved ±4)')
    with open(os.path.join(HERE, 'smooth_v2_diff_stats.json'), 'w', encoding='utf-8') as fh:
        json.dump({'fusion': frows, 'building': brows,
                   'summary': {'fusion_iou_min': fmin, 'fusion_iou_avg': favg, 'building_iou_min': bmin, 'building_iou_avg': bavg,
                               'fusion_aa_edges': [faa1, faa2], 'building_aa_edges': [baa1, baa2],
                               'fusion_luma': [fl1, fl2], 'building_luma': [bl1, bl2]}}, fh, ensure_ascii=False, indent=1)

    # A09 平滑定标
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import smooth_v2 as S
    bp = json.load(open(os.path.join(ROOT, 'build', 'smooth_v2', 'blind_pick.json'), encoding='utf-8'))
    lv = S.LEVELS
    ok = (S.SMOOTH_VERSION == '2.0.0' and S.DEFAULT_LEVEL == 'light' and bp.get('picked') == 'A' and bp.get('picked_level') == 'light'
          and bp.get('blind', {}).get('A') == 'light' and set(lv.keys()) == {'light', 'medium'}
          and lv['light']['ss'] == 4 and lv['light']['rib_thr'] == 0.93 and lv['medium']['ss'] == 6
          and f2['smooth']['level'] == S.DEFAULT_LEVEL and b2['smooth']['level'] == S.DEFAULT_LEVEL
          and f2['smooth']['levels'] == json.loads(json.dumps(lv)) and b2['smooth']['levels'] == json.loads(json.dumps(lv)))
    rec('A09.smooth_level_calibration', ok, f'DEFAULT_LEVEL={S.DEFAULT_LEVEL} picked={bp.get("picked")}->{bp.get("picked_level")} ss(light)={lv["light"]["ss"]}')

    # A10 ply2d_v2
    pdir = os.path.join(ROOT, 'build', 'ply2d_v2')
    probs = []
    try:
        pidx = json.load(open(os.path.join(pdir, 'index.json'), encoding='utf-8'))
        if '2.0' not in str(pidx.get('format', '')):
            probs.append(('format', pidx.get('format')))
        stacks = pidx.get('stacks') or pidx.get('sprites') or []
        ids = [str(s.get('id') or s.get('sprite') or s.get('image', '')).replace('.stack.png', '') for s in stacks] if isinstance(stacks, list) else list(stacks.keys())
        if len(ids) != 8 or set(ids) != set(s2):
            probs.append(('ids', ids))
        for sid in s2:
            for ext in ('.stack.png', '.stack.json'):
                fp = os.path.join(pdir, sid + ext)
                if not os.path.isfile(fp) or os.path.getsize(fp) < 60:
                    probs.append((sid + ext, 'missing/empty'))
    except Exception as e:  # noqa
        probs.append(('exc', repr(e)))
    rec('A10.ply2d_v2', not probs, f'8 stacks + index.json format 2.0; probs={probs[:5]}')

    # A11 标注/预览/对比图/候选样张
    need = ['build/fusion_atlas_v2_labeled.png', 'build/fusion_preview_v2_1x.png', 'build/fusion_preview_v2_2x.png',
            'build/building_atlas_v2_labeled.png', 'build/building_preview_v2_1x.png', 'build/building_preview_v2_2x.png',
            'build/smooth_v2/candidates/candidate_A_1x.png', 'build/smooth_v2/candidates/candidate_A_2x.png',
            'build/smooth_v2/candidates/candidate_B_1x.png', 'build/smooth_v2/candidates/candidate_B_2x.png',
            'build/smooth_v2/candidates/candidate_A_vs_B_1x.png', 'build/smooth_v2/candidates/candidate_A_vs_B_2x.png',
            'build/smooth_v2/candidates/levels.json', 'build/smooth_v2/blind_pick.json',
            'shots/compare_fusion_v1_vs_v2_1x.png', 'shots/compare_fusion_v1_vs_v2_2x.png',
            'shots/compare_buildings_v1_vs_v2.png', 'shots/compare_building_zoom_v1_vs_v2.png',
            'shots/compare_scene_v1.png', 'shots/compare_scene_v2.png', 'shots/compare_scene_v1_vs_v2.png',
            'shots/smooth_candidate_A_scene.png', 'shots/smooth_candidate_A_scene_2x.png',
            'shots/smooth_candidate_B_scene.png', 'shots/smooth_candidate_B_scene_2x.png']
    def _ok(rel):
        fp = os.path.join(ROOT, rel)
        return os.path.isfile(fp) and os.path.getsize(fp) > (50 if rel.endswith('.json') else 2000)
    missing = [r for r in need if not _ok(r)]
    rec('A11.derived_artifacts_exist', not missing, f'{len(need) - len(missing)}/{len(need)} present; missing={missing}')


# =====================================================================
def section_b():
    out('--- B. html static ---')
    if not os.path.isfile(HTML_PATH):
        rec('B.html_exists', False, 'tactical_grid_v2.html missing'); return
    html = open(HTML_PATH, encoding='utf-8').read()
    rec('B.html_text', '<title>TACTICAL GRID // SMOOTH v2</title>' in html and 'BUILD 2.2.0' in html
        and 'SMOOTH OPS' in html and os.path.basename(HTML_PATH) == 'tactical_grid_v2.html',
        f'html={len(html)} B; title + BUILD 2.2.0 + brand-sub')
    mm = re.search(r'window\.__BUILDING_META__\s*=\s*(\{.*?\});\s*</script>', html, re.S)
    if not mm:
        rec('B.html_meta_parse', False, '__BUILDING_META__ not found'); return
    meta = json.loads(mm.group(1))
    sprites = meta.get('sprites', []); types = meta.get('types', [])
    fmeta = json.load(open(os.path.join(ROOT, 'build', 'fusion_atlas_v2.json'), encoding='utf-8'))
    bmeta = json.load(open(os.path.join(ROOT, 'build', 'building_atlas_v2.json'), encoding='utf-8'))
    fsp = {s['id']: s for s in fmeta['sprites']}
    fusion_types = [t['type'] for t in types if t['type'].startswith('fusion_')]
    fusion_sprites = [s for s in sprites if s['type'].startswith('fusion_')]
    legacy_sprites = [s for s in sprites if not s['type'].startswith('fusion_')]
    rec('B.html_meta_counts', len(sprites) == 44 and len(types) == 14 and meta['fusion']['spriteCount'] == 8
        and fusion_types == ['fusion_ring', 'fusion_titan'] and len(legacy_sprites) == 36 and len(fusion_sprites) == 8
        and meta['version'] == '2.0.0' and meta['smooth']['level'] == 'light' and meta['smooth']['version'] == '2.0.0'
        and meta['smooth']['pipeline'] == 'tools/smooth_v2.py'
        and meta['smooth']['building'].get('level') == 'light' and meta['smooth']['fusion'].get('level') == 'light'
        and 'power' in meta['categories'],
        f'sprites={len(sprites)} types={len(types)} fusion={meta["fusion"]["spriteCount"]} level={meta["smooth"]["level"]} cats={len(meta["categories"])}')
    dmg_ok = all(t.get('damageLevels') for t in types if t['type'].startswith('fusion_')) and \
        all(len([s for s in fusion_sprites if s['type'] == t]) == 4 for t in fusion_types)
    rec('B.html_fusion_damage_levels', dmg_ok, 'fusion types carry damageLevels L0..L3; 4 sprites each')
    # 合并元数据里的 legacy / fusion 精灵与源 JSON 一致
    bl = {s['id']: s for s in bmeta['sprites']}
    dif_b = [s['id'] for s in legacy_sprites if s != bl.get(s['id'])]
    dif_f = []
    for s in fusion_sprites:
        o = fsp.get(s['id'])
        if not o:
            dif_f.append((s['id'], 'missing')); continue
        s2 = dict(s); s2.pop('atlasCanvasY', None)
        o2 = json.loads(json.dumps(o)); o2['atlasRect'][1] += meta['fusion']['offsetY']
        if s2 != o2:
            dif_f.append((s['id'], 'diff'))
    rec('B.html_sprites_match_source_json', not dif_b and not dif_f, f'legacy diffs={dif_b[:3]} fusion diffs={dif_f[:3]}')
    am = re.search(r'window\.__BUILDINGS_ATLAS_URL__\s*=\s*"data:image/png;base64,([^"]+)"', html)
    if not am:
        rec('B.html_atlas_url', False, '__BUILDINGS_ATLAS_URL__ not found'); return
    raw = base64.b64decode(am.group(1))
    from PIL import Image
    import numpy as np
    comb = Image.open(io.BytesIO(raw)).convert('RGBA')
    OFF_Y = meta['fusion']['offsetY']
    rec('B.combined_atlas_size_offset', comb.size == (2048, 1640) and OFF_Y == 1248, f'{comb.size} OFF_Y={OFF_Y}')
    rec('B.combined_atlas_md5', hashlib.md5(raw).hexdigest() == meta['atlas']['md5']
        and meta['fusion']['atlasMd5'] == fmeta['atlas']['md5']
        and meta['atlas']['sources']['building']['md5'] == md5(os.path.join(ROOT, 'build', 'building_atlas_v2.png'))
        and meta['atlas']['sources']['fusion']['md5'] == md5(os.path.join(ROOT, 'build', 'fusion_atlas_v2.png')),
        f'combined={hashlib.md5(raw).hexdigest()[:12]} meta={meta["atlas"]["md5"][:12]} sources md5 ok')
    bld = Image.open(os.path.join(ROOT, 'build', 'building_atlas_v2.png')).convert('RGBA')
    fus = Image.open(os.path.join(ROOT, 'build', 'fusion_atlas_v2.png')).convert('RGBA')
    C = np.array(comb); B = np.array(bld); F = np.array(fus)
    top_ok = np.array_equal(C[:B.shape[0], :B.shape[1]], B)
    bot_ok = np.array_equal(C[OFF_Y:OFF_Y + F.shape[0], :F.shape[1]], F)
    rec('B.combined_pixels_match', top_ok and bot_ok, f'top==building_atlas_v2:{top_ok} bottom==fusion_atlas_v2:{bot_ok}')
    rect_bad = []
    for s in fusion_sprites:
        orig = fsp[s['id']]
        if s['atlasRect'][1] != orig['atlasRect'][1] + OFF_Y:
            rect_bad.append((s['id'], 'rectY', s['atlasRect'][1], orig['atlasRect'][1] + OFF_Y))
        if s.get('atlasCanvasY') != orig['atlasRect'][1]:
            rect_bad.append((s['id'], 'canvasY', s.get('atlasCanvasY'), orig['atlasRect'][1]))
    rec('B.fusion_rect_offset_canvasY', not rect_bad, f'8 fusion sprites; bad={rect_bad[:3]}')


# =====================================================================
def section_c():
    out('--- C. cleanroom repro ---')
    if os.path.isdir(REPRO_BASE):
        shutil.rmtree(REPRO_BASE)
    for sub in ('build', 'tools'):
        os.makedirs(os.path.join(REPRO_BASE, sub), exist_ok=True)
    copies = ['tools/smooth_v2.py', 'tools/gen_fusion_atlas.py', 'tools/gen_building_atlas.py',
              'tools/gen_fusion_atlas_v2.py', 'tools/gen_building_atlas_v2.py', 'tools/build_v2_html.py',
              'tools/demo_script.js', 'tools/buildings_ext.js', 'tools/fusion_ext.js', 'tools/v2_ext.js',
              'build/terrain_atlas.png', 'build/terrain_atlas.json', 'tactical_grid_original.html']
    for rel in copies:
        shutil.copy2(os.path.join(ROOT, rel), os.path.join(REPRO_BASE, rel))
    t0 = time.time()
    p1 = subprocess.run([sys.executable, 'tools/gen_fusion_atlas_v2.py'], cwd=REPRO_BASE, capture_output=True, text=True, timeout=600)
    p2 = subprocess.run([sys.executable, 'tools/gen_building_atlas_v2.py'], cwd=REPRO_BASE, capture_output=True, text=True, timeout=600) if p1.returncode == 0 else None
    p3 = subprocess.run([sys.executable, 'tools/build_v2_html.py'], cwd=REPRO_BASE, capture_output=True, text=True, timeout=300) if (p2 is not None and p2.returncode == 0) else None
    checks = OrderedDict()
    ok_run = p1.returncode == 0 and p2 is not None and p2.returncode == 0 and p3 is not None and p3.returncode == 0
    checks['run'] = {'ok': ok_run, 'gen_fusion_rc': p1.returncode, 'gen_building_rc': None if p2 is None else p2.returncode,
                     'build_html_rc': None if p3 is None else p3.returncode,
                     'gen_fusion_err_tail': p1.stderr[-300:], 'gen_building_err_tail': ('' if p2 is None else p2.stderr[-300:]),
                     'build_err_tail': ('' if p3 is None else p3.stderr[-300:])}
    if ok_run:
        for rel in ['build/fusion_atlas_v2.png', 'build/fusion_atlas_v2.json', 'build/fusion_atlas_v2_labeled.png',
                    'build/fusion_preview_v2_1x.png', 'build/fusion_preview_v2_2x.png',
                    'build/building_atlas_v2.png', 'build/building_atlas_v2.json', 'build/building_atlas_v2_labeled.png',
                    'build/building_preview_v2_1x.png', 'build/building_preview_v2_2x.png', 'tactical_grid_v2.html']:
            a = md5(os.path.join(ROOT, rel)); b = md5(os.path.join(REPRO_BASE, rel))
            checks[rel] = {'ok': a == b, 'project': a, 'repro': b}
        # ply2d_v2 index 也应一致
        a = md5(os.path.join(ROOT, 'build', 'ply2d_v2', 'index.json')); b = md5(os.path.join(REPRO_BASE, 'build', 'ply2d_v2', 'index.json'))
        checks['build/ply2d_v2/index.json'] = {'ok': a == b, 'project': a, 'repro': b}
    n_ok = sum(1 for k, v in checks.items() if k != 'run' and v.get('ok'))
    n_tot = len(checks) - 1
    all_ok = ok_run and n_tot > 0 and n_ok == n_tot
    rec('C.cleanroom_reproducible', all_ok, f'{n_ok}/{n_tot} identical; {time.time() - t0:.1f}s; run={checks["run"]}')
    with open(CLEAN_PATH, 'w', encoding='utf-8') as f:
        json.dump(checks, f, ensure_ascii=False, indent=1)


# =====================================================================
def _minimap_js():
    # 统计小地图上 14 栋建筑的标记像素（v2_ext 统一配色）：青 #00e5ff / 橙 #ff8a3d / 黄 #ffd25c
    # 并核对彩色像素质心包围盒是否落在「按建筑 (col,row,size) 推算的期望区域」内（v1 的旧标记多加 HALF_W/HALF_D 跑出画布，
    # 所以这里同时要求 border==0 且彩色像素都在期望区域内）。注意：地形小地图自身的相机视口标记也是 2×2 青色（panTarget 中心）。
    return """() => { const cv=document.getElementById('minimap'); const ctx=cv.getContext('2d'); const d=ctx.getImageData(0,0,cv.width,cv.height).data; const W=cv.width,H=cv.height;
      const B=window.__BUILDINGS; let ex0=1e9,ex1=-1e9,ey0=1e9,ey1=-1e9;
      for(const b of B.buildings){ ex0=Math.min(ex0,b.col*W/256); ex1=Math.max(ex1,(b.col+b.size[0])*W/256); ey0=Math.min(ey0,b.row*H/192); ey1=Math.max(ey1,(b.row+b.size[1])*H/192); }
      let cyan=0, orange=0, yellow=0, border=0; let minx=W,maxx=0,miny=H,maxy=0;
      for(let y=0;y<H;y++)for(let x=0;x<W;x++){const i=(y*W+x)*4; if(d[i+3]<200) continue; const r=d[i],g=d[i+1],b=d[i+2];
        let hit=false;
        if(r<90&&g>170&&b>200){cyan++;hit=true;} else if(r>220&&g>=100&&g<=200&&b<130){orange++;hit=true;} else if(r>220&&g>=190&&b<120){yellow++;hit=true;}
        if(hit){ if(x===0||y===0||x===W-1||y===H-1) border++; if(x<minx)minx=x; if(x>maxx)maxx=x; if(y<miny)miny=y; if(y>maxy)maxy=y; } }
      const T=3.5; const inside = minx>=ex0-T && maxx<=ex1+T && miny>=ey0-T && maxy<=ey1+T;
      return {W,H,cyan,orange,yellow,border,bbox:[minx,miny,maxx,maxy],exp:[+ex0.toFixed(1),+ey0.toFixed(1),+ex1.toFixed(1),+ey1.toFixed(1)],inside,
              n:B.buildings.length}; }"""


def section_d():
    out('--- D. desktop 1440x820 ---')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = browser.new_page(viewport={'width': 1440, 'height': 820})
        msgs = []
        pg.on('console', lambda m: msgs.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: msgs.append('pageerror: ' + str(e)[:400]))
        pg.goto(HTML_URL)
        pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH", timeout=30000)
        time.sleep(1.2)
        E = lambda js, arg=None: pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)

        def neutral():
            pg.mouse.move(60, 500); time.sleep(0.25)

        def read_card():
            return E("""() => ({bld:document.getElementById('r-bld').textContent, st:document.getElementById('r-bldstate').textContent,
                fp:document.getElementById('r-bldfp').textContent})""")

        def hover_point(ty):
            return E("""(ty) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type===ty); const s=B.screenOf(b);
              const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; const W=sp.atlasRect[2],H=sp.atlasRect[3];
              return {x:s.x+sp.anchor[0]/W*s.w, y:s.y+sp.anchor[1]/H*s.h, nameZh:b.nameZh, state:b.state, size:b.size, col:b.col,row:b.row}; }""", ty)

        # ---- D01 导出 / 全局对齐 / 平滑标记 ----
        ex = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL, F=window.__FUSION, S=window.__SMOOTH;
          const need=['meta','types','typeList','sprites','buildings','baseSite','presetLayout','canPlaceAt','cellReason','place','placeBuilding','remove','demolishAt','getBuildingAtCell','pickBuildingAt','clearAll','restoreBase','focusBase','setAllState','setBuildingState','stats','setBuildMode','cancelBuildMode','setDemolishMode','refreshGhost','hideGhost','setZoom','screenOf','tileToScreen','updateTarget','atlas','mesh','ghostMesh','bpMesh','bpLine'];
          const miss=need.filter(k=>!(k in B));
          const bt=B.typeList.map(t=>t.type||t);
          return {miss, same:T.BUILD===B, ready:B.atlas.ready(), ftypes:F.types, fapi:['setBuildingDamage','setFusionDamage','stats'].map(k=>k in F),
            smooth:{v:S.version, level:S.level, pipeline:S.pipeline, fixed:S.fixedMinimap===true, metaLevel:S.meta&&S.meta.level, ver:S.meta&&S.meta.version},
            metaLevel:B.meta.smooth&&B.meta.smooth.level, metaVer:B.meta.version, tcount:B.typeList.length, bt,
            aw:B.atlas.w, ah:B.atlas.h}; }""")
        want_types = ['turret', 'missile_turret', 'radar', 'power_plant', 'barracks', 'depot', 'repair_bay', 'extractor', 'hq', 'factory', 'helipad', 'refinery', 'fusion_ring', 'fusion_titan']
        rec('D01.api_exports', (not ex['miss']) and ex['same'] and ex['ready'] and ex['ftypes'] == ['fusion_ring', 'fusion_titan']
            and all(ex['fapi']), f'missing={ex["miss"]} atlas={ex["ready"]} ftypes={ex["ftypes"]} atlasWH={ex["aw"]}x{ex["ah"]}')
        rec('D01.smooth_hooks', ex['smooth']['level'] == 'light' and ex['smooth']['pipeline'] == 'tools/smooth_v2.py' and ex['smooth']['fixed']
            and ex['smooth']['metaLevel'] == 'light' and ex['smooth']['v'] == '2.0.0' and ex['metaLevel'] == 'light' and ex['metaVer'] == '2.0.0'
            and ex['tcount'] == 14 and sorted(ex['bt']) == sorted(want_types) and ex['aw'] == 2048 and ex['ah'] == 1640,
            f'{ex["smooth"]} tcount={ex["tcount"]} atlas={ex["aw"]}x{ex["ah"]}')

        # ---- D02 初始状态 + 预置基地 + 面板 ----
        ini = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
          const boxes=B.buildings.map(b=>{const s=B.screenOf(b); return {type:b.type, inX:s.x>=rect.left-2&&s.x+s.w<=rect.right+2, inY:s.y>=rect.top-2&&s.y+s.h<=rect.bottom+2};});
          const base=B.baseSite;
          const pres=B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>({type:b.type, dc:b.col-base.col, dr:b.row-base.row}));
          const con=[]; for(const b of B.buildings){for(let dr=0;dr<b.size[1];dr++)for(let dc=0;dc<b.size[0];dc++){const c=b.col+dc,r=b.row+dr;const h=B.getBuildingAtCell(c,r);if(!h||h.uid!==b.uid)con.push([b.type,c,r,'cell']);if(T.MAP.lvl[r*256+c]!==b.level)con.push([b.type,c,r,'lvl']);}}
          const items=[...document.querySelectorAll('#build-grid .build-item')].map(e=>e.dataset.type);
          return {stats:B.stats(), fstats:window.__FUSION.stats(), base, pres, off:boxes.filter(b=>!(b.inX&&b.inY)).map(b=>b.type), con, items,
                  calls:T.renderer.info.render.calls,
                  ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent,
                      document.getElementById('ro-style').textContent, document.getElementById('ro-status').textContent],
                  rb:[document.getElementById('rightbar').scrollHeight,document.getElementById('rightbar').clientHeight,document.getElementById('rightbar').scrollWidth,document.getElementById('rightbar').clientWidth],
                  docScroll:document.scrollingElement.scrollWidth, inner:innerWidth}; }""")
        st = ini['stats']; fs = ini['fstats']
        rec('D02.preset_base', st['total'] == 14 and st['intact'] == 14 and st['damaged'] == 0 and st['cells'] == 29 and st['types'] == 14
            and len(ini['items']) == 14 and sorted(ini['items']) == sorted(want_types),
            f'stats {st["total"]}/{st["intact"]}/{st["damaged"]} cells={st["cells"]} types={st["types"]} items={len(ini["items"])}')
        rec('D02.fusion_preset', fs['total'] == 2 and fs['byState']['intact'] == 2
            and ini['pres'] == [{'type': 'fusion_titan', 'dc': 8, 'dr': 6}, {'type': 'fusion_ring', 'dc': 10, 'dr': 5}],
            f'fstats={fs} pres={ini["pres"]}')
        rec('D02.first_view_all_visible', not ini['off'], f'outside={ini["off"]}')
        rec('D02.occupancy_map_consistent', not ini['con'], f'bad={ini["con"][:4]}')
        rec('D02.ro_stats_text', ini['ro'][0] == '14 · 29 CELLS' and ini['ro'][1] == '14 INTACT · 0 DMG'
            and ini['ro'][2] == 'SMOOTH v2 · light' and 'SMOOTH v2 ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS' in ini['ro'][3],
            f'{ini["ro"]}')
        rec('D02.draw_calls', 1 <= ini['calls'] <= 6, f'calls={ini["calls"]}')
        rb = ini['rb']
        rec('D02.rightbar_no_overflow', rb[0] <= rb[1] + 2 and rb[2] <= rb[3] + 2 and ini['docScroll'] <= ini['inner'],
            f'rb h={rb[0]}/{rb[1]} w={rb[2]}/{rb[3]} docScroll={ini["docScroll"]} inner={ini["inner"]}')

        # ---- D03 悬停：泰坦 / 环 / 机枪塔 / 空 ----
        hp = hover_point('fusion_titan'); pg.mouse.move(hp['x'], hp['y'])
        card = None
        for _ in range(14):
            time.sleep(0.15); card = read_card()
            if '泰坦' in card['bld']:
                break
        rec('D03.hover_titan', '聚变' in card['bld'] and '泰坦' in card['bld'] and 'INTACT' in card['st'] and '2×2' in card['fp'], f'{card}')
        hp = hover_point('fusion_ring'); pg.mouse.move(hp['x'], hp['y'])
        card = None
        for _ in range(14):
            time.sleep(0.15); card = read_card()
            if '环' in card['bld']:
                break
        rec('D03.hover_ring', '聚变' in card['bld'] and '环' in card['bld'] and 'INTACT' in card['st'] and '1×1' in card['fp'], f'{card}')
        hp = hover_point('turret'); pg.mouse.move(hp['x'], hp['y'])
        card = None
        for _ in range(14):
            time.sleep(0.15); card = read_card()
            if '机枪塔' in card['bld'] or 'TURRET' in card['bld'].upper():
                break
        rec('D03.hover_legacy_turret', ('机枪塔' in card['bld'] or 'TURRET' in card['bld'].upper()) and 'INTACT' in card['st'] and '1×1' in card['fp'], f'{card}')
        neutral(); empty = None
        for _ in range(14):
            time.sleep(0.15); empty = read_card()
            if empty['bld'] == '--':
                break
        rec('D03.hover_empty_restores', empty['bld'] == '--', f'{empty}')

        # ---- D04 多级损坏 API（泰坦 + 环） ----
        dmg = E("""() => { const B=window.__BUILDINGS, F=window.__FUSION; const titan=B.buildings.find(x=>x.type==='fusion_titan'); const ring=B.buildings.find(x=>x.type==='fusion_ring');
          const r1=F.setBuildingDamage(titan.uid,'damaged_l1'); const s1=B.spriteId(titan.type,titan.state,titan.accent);
          const r2=F.setBuildingDamage(titan.uid,'damaged_l2'); const s2=B.spriteId(titan.type,titan.state,titan.accent);
          const r3=F.setBuildingDamage(titan.uid,'damaged'); const s3=B.spriteId(titan.type,titan.state,titan.accent);
          const badUid=F.setBuildingDamage('nope-uid','damaged');
          const nonFusion=B.buildings.find(x=>!x.type.startsWith('fusion')); const badType=F.setBuildingDamage(nonFusion.uid,'damaged');
          const allL2=F.setFusionDamage('damaged_l2');
          const fusAfter=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          const allIntact=F.setFusionDamage('intact');
          const fusRestored=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          const ringIds=['intact','damaged_l1','damaged_l2','damaged'].map(st=>B.spriteId('fusion_ring',st,'blue'));
          const titanIds=['intact','damaged_l1','damaged_l2','damaged'].map(st=>B.spriteId('fusion_titan',st,'blue'));
          const turretIds=[B.spriteId('turret','intact','blue'),B.spriteId('turret','damaged','blue'),B.spriteId('turret','intact','red')];
          return {r1,s1,r2,s2,r3,s3,badUid,badType,allL2,fusAfter,allIntact,fusRestored,ringIds,titanIds,turretIds}; }""")
        rec('D04.damage_api_levels', dmg['r1'] and dmg['r2'] and dmg['r3'] and dmg['s1'] == 'fusion_titan_damaged_l1'
            and dmg['s2'] == 'fusion_titan_damaged_l2' and dmg['s3'] == 'fusion_titan_damaged',
            f"s1={dmg['s1']} s2={dmg['s2']} s3={dmg['s3']}")
        rec('D04.damage_api_illegal', dmg['badUid'] is False and dmg['badType'] is False, f"badUid={dmg['badUid']} badType={dmg['badType']}")
        rec('D04.set_fusion_damage', dmg['allL2'] == 2 and all(x['state'] == 'damaged_l2' for x in dmg['fusAfter'])
            and dmg['allIntact'] == 2 and all(x['state'] == 'intact' for x in dmg['fusRestored']),
            f"afterL2={dmg['fusAfter']} restored={dmg['fusRestored']}")
        rec('D04.sprite_ids', dmg['ringIds'] == ['fusion_ring_intact', 'fusion_ring_damaged_l1', 'fusion_ring_damaged_l2', 'fusion_ring_damaged']
            and dmg['titanIds'] == ['fusion_titan_intact', 'fusion_titan_damaged_l1', 'fusion_titan_damaged_l2', 'fusion_titan_damaged']
            and dmg['turretIds'] == ['turret_intact', 'turret_damaged', 'turret_intact_red'],
            f"ring={dmg['ringIds']} turret={dmg['turretIds']}")
        E("""() => { const B=window.__BUILDINGS, F=window.__FUSION; const t=B.buildings.find(x=>x.type==='fusion_titan'); F.setBuildingDamage(t.uid,'damaged_l1'); return true; }""")
        hp = hover_point('fusion_titan'); pg.mouse.move(hp['x'], hp['y']); time.sleep(0.5)
        card = read_card()
        rec('D04.hover_damaged_card', 'DAMAGED_L1' in card['st'] and '受损' in card['st'] and '2×2' in card['fp'], f'{card}')
        # 小地图（L1 泰坦：黄点 #ffd25c）→ intact 还原
        time.sleep(0.3)
        mm1 = E("""() => { const cv=document.getElementById('minimap'); const d=cv.getContext('2d').getImageData(0,0,cv.width,cv.height).data; let y=0,c=0; for(let i=0;i<d.length;i+=4){ if(d[i+3]<200) continue; const r=d[i],g=d[i+1],b=d[i+2]; if(r>220&&g>=190&&b<120) y++; if(r<90&&g>170&&b>200) c++; } return {yellow:y,cyan:c}; }""")
        E("() => { window.__FUSION.setFusionDamage('intact'); return true; }")
        neutral(); time.sleep(0.6)
        mm0 = E(_minimap_js())
        rec('D05.minimap_intact_cyan', mm0['cyan'] >= 14 and mm0['orange'] == 0 and mm0['border'] == 0 and mm0['inside'] and mm0['n'] == 14,
            f'{mm0}')
        rec('D05.minimap_l1_yellow', mm1['yellow'] > 0, f'l1 minimap yellow pixels={mm1["yellow"]} cyan={mm1["cyan"]}')

        # ---- D05 STATE 全量切换 ----
        pg.click('#btn-state'); time.sleep(0.8)
        ds = E("""() => { const B=window.__BUILDINGS; const samp=B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>[b.type,b.state,B.spriteId(b.type,b.state,b.accent)]);
          return {stats:B.stats(), btn:document.getElementById('btn-state').textContent, samp, ro:document.getElementById('ro-bldstates').textContent}; }""")
        mmD = E(_minimap_js())
        rec('D05.state_all_damaged', ds['stats']['damaged'] == 14 and ds['stats']['intact'] == 0
            and all(x[1] == 'damaged' and x[2].endswith('_damaged') for x in ds['samp']) and ds['ro'] == '0 INTACT · 14 DMG',
            f"damaged={ds['stats']['damaged']}/14 fusion={ds['samp']} ro={ds['ro']}")
        rec('D05.minimap_damaged_orange', mmD['orange'] >= 8 and mmD['cyan'] <= 9 and mmD['border'] == 0 and mmD['inside'],
            f'{mmD} (cyan<=9 仅剩地形相机视口标记；无 v1 旧蓝点残留)')
        pg.click('#btn-state'); time.sleep(0.8)
        di = E("""() => { const B=window.__BUILDINGS; return {stats:B.stats(), btn:document.getElementById('btn-state').textContent,
          samp:B.buildings.filter(x=>x.type.startsWith('fusion')).map(b=>B.spriteId(b.type,b.state,b.accent))}; }""")
        rec('D05.state_back_to_intact', di['stats']['intact'] == 14 and di['stats']['damaged'] == 0
            and all(s.endswith('_intact') for s in di['samp']), f"{di['stats']} samp={di['samp']}")

        # ---- D06 放置 2×2 泰坦：蓝图 / 幽灵 / 点击 / OCCUPIED / Esc ----
        pg.click('#build-grid .build-item[data-type="fusion_titan"]'); time.sleep(0.35)
        bm = E("() => ({mode: window.__BUILDINGS.buildMode, active: document.querySelectorAll('#build-grid .build-item.active').length})")
        rec('D06.build_item_selected', bool(bm['mode']) and bm['mode'].get('type') == 'fusion_titan' and bm['active'] == 1, f'{bm}')
        spot = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=60;r<150;r++) for(let c=95;c<170;c++){ if(!B.canPlaceAt('fusion_titan',c,r).ok) continue; const p=B.tileToScreen(c,r);
            if(p.x<rect.left+120||p.x>rect.right-240||p.y<rect.top+200||p.y>rect.bottom-160) continue;
            const s=B.screenOf({type:'fusion_titan',state:'intact',accent:'blue',col:c,row:r,level:0,size:[2,2]}); let clash=false;
            for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out[0]||null; }""")
        if not spot:
            rec('D06.ghost_and_blueprint', False, 'no legal free 2x2 spot found in view'); spot = {'c': 115, 'r': 103, 'x': 520, 'y': 470}
        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.6)
        g = E("""() => ({ghost: window.__BUILDINGS.ghostState, ghostCount: window.__BUILDINGS.ghostMesh.count, bp: window.__BUILDINGS.bpMesh.visible,
             calls: window.__TACTICAL.renderer.info.render.calls, tgt: document.getElementById('r-bld').textContent,
             st: document.getElementById('r-bldstate').textContent, fp: document.getElementById('r-bldfp').textContent})""")
        rec('D06.ghost_and_blueprint', bool(g['ghost']) and g['ghost']['ok'] and g['ghost']['col'] == spot['c'] and g['ghost']['row'] == spot['r']
            and g['ghost']['spriteId'] == 'fusion_titan_intact' and g['ghostCount'] == 1 and g['bp'] and 'OK' in g['st'] and 'BLUEPRINT' in g['st']
            and f'2×2 @ {spot["c"]},{spot["r"]}' in g['fp'] and '泰坦' in g['tgt'],
            f"ghost={g['ghost']} bp={g['bp']} tgt={g['tgt']}|{g['st']}|{g['fp']}")
        rec('D06.build_mode_draw_calls', 1 <= g['calls'] <= 9, f'calls={g["calls"]}')
        n_before = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.6)
        pl = E("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; const cells=[];
          for(let dr=0;dr<2;dr++) for(let dc=0;dc<2;dc++){ const h=B.getBuildingAtCell(b.col+dc,b.row+dr); cells.push({c:b.col+dc,r:b.row+dr,uid:h?h.uid:null}); }
          return {n:B.buildings.length, b, cells, stats:B.stats(), fstats:window.__FUSION.stats(), mode:B.buildMode,
                  ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent]}; }""")
        rec('D06.click_places_2x2', pl['n'] == n_before + 1 and pl['b']['type'] == 'fusion_titan' and pl['b']['col'] == spot['c']
            and pl['b']['row'] == spot['r'] and pl['b']['state'] == 'intact' and pl['b']['size'] == [2, 2]
            and pl['stats']['total'] == 15 and pl['stats']['cells'] == 33 and pl['fstats']['total'] == 3,
            f"n={pl['n']} last={[pl['b']['type'],pl['b']['col'],pl['b']['row'],pl['b']['size']]} stats={pl['stats']['total']}/{pl['stats']['cells']} fusion={pl['fstats']['total']}")
        allc = all(c['uid'] == pl['b']['uid'] for c in pl['cells'])
        rec('D06.placed_footprint_map_data', allc and pl['ro'][0] == '15 · 33 CELLS' and pl['ro'][1] == '15 INTACT · 0 DMG', f'cells={pl["cells"]} ro={pl["ro"]}')
        pg.mouse.move(spot['x'], spot['y']); time.sleep(0.6)
        occ = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent})")
        n_before2 = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot['x'], spot['y']); time.sleep(0.45)
        n_after2 = E("() => ({n: window.__BUILDINGS.buildings.length, status: document.getElementById('ro-status').textContent})")
        rec('D06.occupied_blocks_reclick', bool(occ['ghost']) and (not occ['ghost']['ok']) and occ['ghost']['reason'] == 'OCCUPIED'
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
        pg.click('#build-grid .build-item[data-type="fusion_ring"]'); time.sleep(0.35)
        road = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect();
          for(let r=60;r<140;r++) for(let c=100;c<160;c++){ if(!B.canPlaceAt('fusion_ring',c,r).ok && B.canPlaceAt('fusion_ring',c,r).reason==='ROAD'){
            const p=B.tileToScreen(c,r); if(p.x>rect.left+60&&p.x<rect.right-60&&p.y>rect.top+80&&p.y<rect.bottom-60) return {c,r,x:p.x,y:p.y}; } } return null; }""")
        if road:
            pg.mouse.move(road['x'], road['y']); time.sleep(0.6)
            rg = E("() => ({ghost: window.__BUILDINGS.ghostState, st: document.getElementById('r-bldstate').textContent})")
            n0 = E("() => window.__BUILDINGS.buildings.length")
            pg.mouse.click(road['x'], road['y']); time.sleep(0.45)
            n1 = E("() => ({n: window.__BUILDINGS.buildings.length, status: document.getElementById('ro-status').textContent})")
            rec('D07.road_hover_blocked_no_place', bool(rg['ghost']) and (not rg['ghost']['ok']) and rg['ghost']['reason'] == 'ROAD'
                and 'BLOCKED · ROAD' in rg['st'] and n1['n'] == n0 and 'ROAD' in n1['status'],
                f"ghost={rg['ghost']} st={rg['st']} click {n0}->{n1['n']} status={n1['status']}")
        else:
            rec('D07.road_hover_blocked_no_place', False, 'no road tile in view')

        # ---- D08 1×1 环放置 / 右键拆除 / 旧建筑拆除模式 / demolishAt / reset ----
        bm0 = E("() => window.__BUILDINGS.buildMode && window.__BUILDINGS.buildMode.type")
        if bm0 != 'fusion_ring':
            pg.click('#build-grid .build-item[data-type="fusion_ring"]'); time.sleep(0.35)
        cands = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=55;r<150;r++) for(let c=90;c<170;c++){ if(!B.canPlaceAt('fusion_ring',c,r).ok) continue; const p=B.tileToScreen(c,r);
            if(p.x<rect.left+60||p.x>rect.right-90||p.y<rect.top+130||p.y>rect.bottom-110) continue;
            const s=B.screenOf({type:'fusion_ring',state:'intact',accent:'blue',col:c,row:r,level:0,size:[1,1]}); let clash=false;
            for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out; }""")
        n0 = E("() => window.__BUILDINGS.buildings.length")
        f0 = E("() => window.__FUSION.stats().total")
        chosen = None
        dbg = []
        if cands:
            for c in cands[:12]:
                pg.mouse.move(c['x'], c['y']); time.sleep(0.3)
                gg = E("() => window.__BUILDINGS.ghostState")
                dbg.append(gg and {'c': c['c'], 'r': c['r'], 'ok': gg['ok'], 'reason': gg['reason']})
                if gg and gg['ok']:
                    chosen = c; break
        if chosen:
            pg.mouse.click(chosen['x'], chosen['y']); time.sleep(0.6)
        pr = E("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, last:[b.type,b.col,b.row,b.state],
          ftotal:window.__FUSION.stats().total, uid:b.uid, stats:B.stats()}; }""")
        rec('D08.place_ring_1x1', bool(chosen) and pr['n'] == n0 + 1 and pr['last'][0] == 'fusion_ring' and pr['ftotal'] == f0 + 1 and pr['stats']['cells'] == 34,
            f"chosen={chosen} ghosts={dbg[:4]} n={pr['n']} last={pr['last']} fusion={pr['ftotal']} cells={pr['stats']['cells']}")
        E("() => window.__BUILDINGS.cancelBuildMode()"); time.sleep(0.25)
        rp = E("""(uid) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.uid===uid); const s=B.screenOf(b);
          const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; return {x:s.x+sp.anchor[0]/sp.atlasRect[2]*s.w, y:s.y+sp.anchor[1]/sp.atlasRect[3]*s.h, uid:b.uid}; }""", pr['uid'])
        pg.mouse.move(rp['x'], rp['y']); time.sleep(0.35)
        pg.mouse.click(rp['x'], rp['y'], button='right'); time.sleep(0.6)
        rm = E("""(uid) => { const B=window.__BUILDINGS; return {n:B.buildings.length, exists:!!B.buildings.find(x=>x.uid===uid),
          ftotal:window.__FUSION.stats().total, stats:B.stats()}; }""", rp['uid'])
        rec('D08.right_click_demolishes_ring', rm['n'] == n0 and (not rm['exists']) and rm['ftotal'] == f0 and rm['stats']['cells'] == 33, f'{rm}')

        # 旧建筑 1×1 机枪塔：UI 放置 → DEMOLISH 按钮模式左键拆除
        pg.click('#build-grid .build-item[data-type="turret"]'); time.sleep(0.35)
        tspot = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
          for(let r=70;r<140;r++) for(let c=100;c<165;c++){ if(!B.canPlaceAt('turret',c,r).ok) continue; const p=B.tileToScreen(c,r);
            if(p.x<rect.left+60||p.x>rect.right-90||p.y<rect.top+140||p.y>rect.bottom-120) continue;
            const s=B.screenOf({type:'turret',state:'intact',accent:'blue',col:c,row:r,level:0,size:[1,1]}); let clash=false;
            for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
            if(!clash) out.push({c,r,x:p.x,y:p.y}); }
          out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out[0]||null; }""")
        nt0 = E("() => window.__BUILDINGS.buildings.length")
        if tspot:
            pg.mouse.move(tspot['x'], tspot['y']); time.sleep(0.55)
            tg = E("() => window.__BUILDINGS.ghostState")
            pg.mouse.click(tspot['x'], tspot['y']); time.sleep(0.6)
        else:
            tg = None
        tp = E("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, last:[b.type,b.col,b.row,b.state,b.accent], uid:b.uid,
           sid:B.spriteId(b.type,b.state,b.accent), stats:B.stats()}; }""")
        rec('D08.place_legacy_turret_ui', bool(tspot) and bool(tg) and tg.get('ok') and tp['n'] == nt0 + 1 and tp['last'][:4] == ['turret', tspot['c'], tspot['r'], 'intact']
            and tp['sid'] == 'turret_intact', f"spot={tspot} ghost={tg and {'ok': tg['ok'], 'sid': tg.get('spriteId')}} last={tp['last']} n={tp['n']}")
        E("() => window.__BUILDINGS.cancelBuildMode()"); time.sleep(0.25)
        pg.click('#btn-demolish'); time.sleep(0.3)
        dmode = E("() => ({dem: window.__BUILDINGS.demolishMode, active: document.querySelectorAll('#btn-demolish.active').length})")
        tpt = E("""(uid) => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.uid===uid); const s=B.screenOf(b);
          const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)]; return {x:s.x+sp.anchor[0]/sp.atlasRect[2]*s.w, y:s.y+sp.anchor[1]/sp.atlasRect[3]*s.h}; }""", tp['uid'])
        pg.mouse.move(tpt['x'], tpt['y']); time.sleep(0.35)
        pg.mouse.click(tpt['x'], tpt['y']); time.sleep(0.6)
        td = E("""(uid) => { const B=window.__BUILDINGS; return {gone:!B.buildings.find(x=>x.uid===uid), n:B.buildings.length, stats:B.stats(), dem:B.demolishMode}; }""", tp['uid'])
        rec('D08.demolish_button_mode_removes', dmode['dem'] is True and dmode['active'] == 1 and td['gone'] and td['n'] == nt0 and td['stats']['cells'] == 33,
            f'mode={dmode} after={td}')
        pg.keyboard.press('Escape'); time.sleep(0.3)
        # API：放 2×2 泰坦 → demolishAt
        t2 = E("""() => { const B=window.__BUILDINGS; for(let r=50;r<150;r++) for(let c=85;c<170;c++){ if(B.canPlaceAt('fusion_titan',c,r).ok){ const b=B.place('fusion_titan',c,r); return {uid:b.uid, col:b.col, row:b.row}; } } return null; }""")
        if t2:
            nb_api = E("() => window.__BUILDINGS.buildings.length")
            dem = E("""(t) => { const B=window.__BUILDINGS; const ok=B.demolishAt(t.col,t.row); const gone=!B.buildings.find(x=>x.uid===t.uid); return {ok:!!ok, gone, n:B.buildings.length}; }""", t2)
            rec('D08.api_place_titan_demolish', dem['ok'] and dem['gone'] and dem['n'] == nb_api - 1, f'before={nb_api} {dem}')
        else:
            rec('D08.api_place_titan_demolish', False, 'no legal 2x2 spot for API titan')
        pg.click('#btn-reset'); time.sleep(0.8)
        rb = E("() => ({n: window.__BUILDINGS.buildings.length, stats: window.__BUILDINGS.stats(), fstats: window.__FUSION.stats(), ro: document.getElementById('ro-buildings').textContent})")
        rec('D08.reset_base_restores', rb['n'] == 14 and rb['stats']['total'] == 14 and rb['stats']['intact'] == 14 and rb['stats']['cells'] == 29
            and rb['fstats']['total'] == 2 and rb['fstats']['byState']['intact'] == 2 and rb['ro'] == '14 · 29 CELLS',
            f"{rb['stats']} fusion={rb['fstats']} ro={rb['ro']}")

        # ---- D09 缩放拾取（聚变 + 旧建筑） ----
        zp = E("""() => { const B=window.__BUILDINGS; const one=t=>B.buildings.find(x=>x.type===t);
          function pt(b){const s=B.screenOf(b);const sp=B.sprites[B.spriteId(b.type,b.state,b.accent)];const W=sp.atlasRect[2],H=sp.atlasRect[3];return {x:s.x+sp.anchor[0]/W*s.w,y:s.y+sp.anchor[1]/H*s.h};}
          const res={};
          for(const z of [0.7,1.0,1.4]){ B.setZoom(z); res[String(z)]={titan:pt(one('fusion_titan')), ring:pt(one('fusion_ring')), turret:pt(one('turret'))};
            res[String(z)]={titan:(B.pickBuildingAt(res[String(z)].titan.x,res[String(z)].titan.y)||{}).type, ring:(B.pickBuildingAt(res[String(z)].ring.x,res[String(z)].ring.y)||{}).type, turret:(B.pickBuildingAt(res[String(z)].turret.x,res[String(z)].turret.y)||{}).type}; }
          B.setZoom(1.0); return res; }""")
        zok = all(v['titan'] == 'fusion_titan' and v['ring'] == 'fusion_ring' and v['turret'] == 'turret' for v in zp.values())
        rec('D09.zoom_pick', zok, f'{zp}')

        # ---- D10 全局损坏态下放置 ----
        d10 = E("""() => { const B=window.__BUILDINGS; B.setAllState('damaged');
          const spot=(()=>{for(let r=60;r<140;r++)for(let c=95;c<160;c++){if(B.canPlaceAt('fusion_ring',c,r).ok)return{c,r};}return null;})();
          const b=spot?B.place('fusion_ring',spot.c,spot.r):null;
          const after=b?{state:b.state,sid:B.spriteId(b.type,b.state,b.accent)}:null;
          const t2=(()=>{for(let r=60;r<140;r++)for(let c=95;c<160;c++){if(B.canPlaceAt('turret',c,r).ok){const x=B.place('turret',c,r);return {state:x.state,sid:B.spriteId(x.type,x.state,x.accent)};}}return null;})();
          B.restoreBase();
          const rest=B.buildings.filter(x=>x.type.startsWith('fusion')).map(x=>({type:x.type,state:x.state}));
          return {spot,after,t2,rest,stats:B.stats()}; }""")
        rec('D10.place_under_damaged_global', d10['after'] and d10['after']['state'] == 'damaged' and d10['after']['sid'] == 'fusion_ring_damaged'
            and d10['t2'] and d10['t2']['state'] == 'damaged' and d10['t2']['sid'] == 'turret_damaged'
            and all(x['state'] == 'intact' for x in d10['rest']) and d10['stats']['total'] == 14 and d10['stats']['cells'] == 29,
            f"after={d10['after']} legacy={d10['t2']} rest={d10['rest']} stats={d10['stats']}")

        rec('D11.console_zero_errors_desktop', not msgs, f'errors={msgs[:3]}')
        browser.close()


def section_e():
    out('--- E. mobile 390x844 ---')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mg = ctx.new_page(); mmsg = []
        mg.on('console', lambda m: mmsg.append('console.error: ' + m.text[:300]) if m.type == 'error' else None)
        mg.on('pageerror', lambda e: mmsg.append('pageerror: ' + str(e)[:400]))
        mg.goto(HTML_URL)
        mg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH", timeout=30000)
        time.sleep(1.2)
        ml = mg.evaluate("""() => { const de=document.documentElement, rb=document.getElementById('rightbar'), T=window.__TACTICAL;
          return {scrollW:de.scrollWidth, clientW:de.clientWidth, bodyW:document.body.scrollWidth, rbOx:getComputedStyle(rb).overflowX,
                  rb:[rb.scrollWidth,rb.clientWidth], items:document.querySelectorAll('#build-grid .build-item').length,
                  stats:window.__BUILDINGS.stats(), calls:T.renderer.info.render.calls, style:document.getElementById('ro-style').textContent,
                  fps:document.getElementById('ro-fps') ? document.getElementById('ro-fps').textContent : ''}; }""")
        rec('E01.mobile_no_horizontal_overflow', ml['scrollW'] <= 390 and ml['bodyW'] <= 390 and (ml['rbOx'] == 'hidden' or ml['rb'][0] <= ml['rb'][1] + 4),
            f"doc {ml['scrollW']}/{ml['clientW']} body {ml['bodyW']} rbOx={ml['rbOx']} rb={ml['rb']}")
        rec('E02.mobile_initial', ml['items'] == 14 and ml['stats']['total'] == 14 and 1 <= ml['calls'] <= 9 and ml['style'] == 'SMOOTH v2 · light',
            f"items={ml['items']} stats={ml['stats']['total']} calls={ml['calls']} style={ml['style']}")
        mg.locator('#build-grid .build-item[data-type="fusion_ring"]').tap(); time.sleep(0.5)
        mmode = mg.evaluate("() => window.__BUILDINGS.buildMode")
        tgt = mg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); let best=null;
          for(let r=80;r<130;r++) for(let c=95;c<155;c++){ if(B.canPlaceAt('fusion_ring',c,r).ok){ const p=B.tileToScreen(c,r);
            if(p.x>rect.left+22&&p.x<rect.right-22&&p.y>rect.top+150&&p.y<rect.bottom-110){ const d=Math.abs(p.x-(rect.left+rect.width/2))+Math.abs(p.y-(rect.top+rect.height*0.42));
            if(!best||d<best.d) best={c,r,x:p.x,y:p.y,d}; } } } return best; }""")
        n0 = mg.evaluate("() => window.__BUILDINGS.buildings.length")
        if tgt:
            mg.touchscreen.tap(tgt['x'], tgt['y']); time.sleep(0.8)
        ma = mg.evaluate("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1]; return {n:B.buildings.length, mode:B.buildMode,
          last:[b.type,b.col,b.row], ro:document.getElementById('ro-buildings').textContent, ftotal:window.__FUSION.stats().total, stats:B.stats()}; }""")
        rec('E03.mobile_touch_place', bool(mmode) and mmode.get('type') == 'fusion_ring' and bool(tgt) and ma['n'] == n0 + 1
            and ma['mode'] is None and ma['last'] == ['fusion_ring', tgt['c'], tgt['r']] and ma['ftotal'] == 3 and ma['stats']['cells'] == 30,
            f"tap={tgt} mode={mmode} -> n={ma['n']} last={ma['last']} mode_after={ma['mode']} ro={ma['ro']} fusion={ma['ftotal']}")
        rec('E04.mobile_smooth_and_console', not mmsg, f'errors={mmsg[:3]}')
        browser.close()


def section_f():
    out('--- F. screenshots ---')
    shots = OrderedDict([
        ('demo_v2_base', (1440, 820)), ('demo_v2_overview', (1440, 820)), ('demo_v2_showcase', (1440, 820)),
        ('demo_v2_damaged', (1440, 820)), ('demo_v2_levels', (1440, 820)), ('demo_v2_titan_levels', (1440, 820)),
        ('demo_v2_place', (1440, 820)), ('demo_v2_blocked', (1440, 820)), ('demo_v2_demolish', (1440, 820)),
        ('demo_v2_mobile', (780, 1688)),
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
            bad.append((n, 'size', im.size, sz))
        a = np.array(im.resize((120, 80)))
        if a.std() < 12:
            bad.append((n, 'blank std', round(float(a.std()), 1)))
        md5s[n] = md5(p)
    rec('F.screenshots_valid', not bad and len(set(md5s.values())) == len(shots), f'bad={bad} unique_md5={len(set(md5s.values()))}/{len(shots)}')
    cmp = OrderedDict([
        ('compare_fusion_v1_vs_v2_1x', None), ('compare_fusion_v1_vs_v2_2x', None), ('compare_buildings_v1_vs_v2', None),
        ('compare_building_zoom_v1_vs_v2', None), ('compare_scene_v1', None), ('compare_scene_v2', None), ('compare_scene_v1_vs_v2', None),
    ])
    badc = []
    for n in cmp:
        p = os.path.join(ROOT, 'shots', n + '.png')
        if not os.path.isfile(p) or os.path.getsize(p) < 20000:
            badc.append((n, 'missing/small'))
        else:
            im = Image.open(p).convert('RGB')
            if im.width < 500 or im.height < 500:
                badc.append((n, im.size))
    rec('F.compare_sheets_valid', not badc, f'{len(cmp) - len(badc)}/{len(cmp)} present & >500px; bad={badc}')


def section_g():
    out('--- G. zip ---')
    if not os.path.isfile(ZIP_PATH):
        rec('G.zip_exists', False, f'{ZIP_PATH} missing'); return
    # 注：G 只断言内容性质，不把 zip 的 md5/大小写进结果 json —— 打包脚本会把最终 results json 再打进 zip，md5 必然随之变化；
    # 交付 zip 的 md5/大小/条目数见交付说明与 verify/zip_v2_info.json。
    t = subprocess.run(['unzip', '-t', ZIP_PATH], capture_output=True, text=True, timeout=300)
    rec('G01.zip_unzip_t', t.returncode == 0 and 'No errors detected' in t.stdout,
        f'tail={t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-120:]}')
    zl = subprocess.run(['unzip', '-Z1', ZIP_PATH], capture_output=True, text=True, timeout=300)
    names = [l for l in zl.stdout.splitlines() if l.strip()]
    bad = [n for n in names if '__pycache__' in n or n.endswith('.pyc') or n.endswith('.log') or '/v2work/' in n or n.endswith('.DS_Store')]
    rec('G02.zip_excludes_cache_logs', not bad, f'{len(names)} entries; bad={bad[:5]}')
    must = ['terrain-sprites/tactical_grid_v2.html', 'terrain-sprites/tools/smooth_v2.py', 'terrain-sprites/tools/gen_fusion_atlas_v2.py',
            'terrain-sprites/tools/gen_building_atlas_v2.py', 'terrain-sprites/tools/build_v2_html.py', 'terrain-sprites/tools/v2_ext.js',
            'terrain-sprites/tools/shot_v2.py', 'terrain-sprites/tools/make_v2_compare.py',
            'terrain-sprites/build/fusion_atlas_v2.png', 'terrain-sprites/build/fusion_atlas_v2.json',
            'terrain-sprites/build/building_atlas_v2.png', 'terrain-sprites/build/building_atlas_v2.json',
            'terrain-sprites/verify/verify_smooth_v2.py', 'terrain-sprites/verify/verify_smooth_v2_results.json',
            'terrain-sprites/tactical_grid_fusion.html', 'terrain-sprites/tactical_grid_buildings.html', 'terrain-sprites/tactical_grid_sprites.html',
            'terrain-sprites/README.md', 'terrain-sprites/README_v2.md', 'terrain-sprites/README_fusion.md', 'terrain-sprites/README_buildings.md']
    nset = set(names)
    miss = [m for m in must if m not in nset]
    rec('G03.zip_contains_required', not miss, f'missing={miss}')
    # 旧产物未覆盖：zip 内 v1 文件 md5 与磁盘一致
    chk = ['terrain-sprites/tactical_grid_fusion.html', 'terrain-sprites/build/fusion_atlas.png', 'terrain-sprites/tactical_grid_buildings.html',
           'terrain-sprites/build/building_atlas.png', 'terrain-sprites/README.md']
    import zipfile
    zbad = []
    with zipfile.ZipFile(ZIP_PATH) as z:
        for rel in chk:
            if rel not in nset:
                continue
            h = hashlib.md5(z.read(rel)).hexdigest()
            if h != md5(os.path.join(ROOT, rel.replace('terrain-sprites/', ''))):
                zbad.append(rel)
    rec('G04.zip_v1_files_match_disk', not zbad, f'checked={len(chk)}; mismatches={zbad}')


def main():
    phase = os.environ.get('SMOOTH_VERIFY_PHASE', 'all').lower()
    out('=== TACTICAL GRID // SMOOTH v2 — verify ===')
    out('time:', time.strftime('%Y-%m-%d %H:%M:%S'), 'phase:', phase)
    seq = {'all': ['offline', 'html', 'cleanroom', 'desktop', 'mobile', 'shots', 'zip']}.get(phase, [phase])
    for ph in seq:
        try:
            if ph == 'offline': section_a()
            elif ph == 'html': section_b()
            elif ph == 'cleanroom': section_c()
            elif ph == 'desktop': section_d()
            elif ph == 'mobile': section_e()
            elif ph == 'shots': section_f()
            elif ph == 'zip': section_g()
        except Exception as e:  # noqa
            import traceback
            rec(f'{ph}.exception', False, traceback.format_exc()[-500:])
        save_results()
    passed, failed = save_results()
    out(f'\n=== verify smooth v2: {passed}/{len(results)} passed ===')
    if failed:
        out('FAILED:', failed)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())