#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v5rules — v5 演示页规则的 Python 逐位镜像（供 verify 独立重算；与 tools/demo_script.js 的 u32 / edgeRand /
voronoiStyle / styleAt / pondConnectAt / pondMaskAt / cellForTile 一一对应）。

  · u32 / edge_rand / voronoi_style：整数运算全部 & 0xFFFFFFFF，浮点运算同序（IEEE double）。
  · 样式族：FLAT(1,3 风格) COLUMN(2,2) WATER(3,3) ROAD(4,2) SNOWF(5,2) SNOWC(6,2) POND1(7,2)；VOID/坡/合并水格为单一样式族。
  · salt = famCode*1000003 + matId*7919（不同族/材质各自独立 Voronoi 分区）。
  · 共享边缘哈希 edge_rand 对称：A 看 B 的 N 边 == B 看 A 的 S 边；连通概率 POND_CONNECT_P = 0.68。
"""
MASK32 = 0xFFFFFFFF
POND_CONNECT_P = 0.68
POND_DIR_BITS = [1, 2, 4, 8]
POND_DIR_NAMES = ['N', 'E', 'S', 'W']
POND_DC = [0, 1, 0, -1]
POND_DR = [-1, 0, 1, 0]
SF = {'FLAT': 1, 'COLUMN': 2, 'WATER': 3, 'ROAD': 4, 'SNOWF': 5, 'SNOWC': 6, 'POND1': 7}
STYLE_N = {1: 3, 2: 2, 3: 3, 4: 2, 5: 2, 6: 2, 7: 2}
MAT_KEY = {0: 'VOID', 1: 'GRASS', 2: 'WATER', 3: 'ROCK', 4: 'ROAD', 5: 'SAND', 6: 'DIRT', 7: 'SNOW'}
MAT_ID = {v: k for k, v in MAT_KEY.items()}


def u32(a, b, c):
    """32 位整数雪崩哈希（与 JS u32 逐位一致）。"""
    h = ((a & MASK32) ^ (((b & MASK32) * 0x9e3779b1) & MASK32) ^ (((c & MASK32) * 0x85ebca6b) & MASK32)) & MASK32
    h = ((h ^ (h >> 15)) * 0x2c1b3c6d) & MASK32
    h = ((h ^ (h >> 12)) * 0x297a2d39) & MASK32
    return (h ^ (h >> 15)) & MASK32


def edge_rand(c1, r1, c2, r2):
    """共享边缘哈希（对称）：水平相邻对（r 相同）kind=0,a=min(c1,c2),b=r；垂直相邻对 kind=1,a=c1,b=min(r1,r2)。∈[0,1)"""
    if r1 == r2:
        kind, a, b = 0, min(c1, c2), r1
    else:
        kind, a, b = 1, c1, min(r1, r2)
    return (u32(a * 8 + kind, b, 0x3c6ef372) >> 8) / 16777216


def voronoi_style(c, r, salt, n):
    """抖动格点 Voronoi（9×7 tile）+ 边界带（d2−d1<4）共享边缘哈希抖动 → style ∈ 0..n-1。"""
    SX, SY = 9, 7
    gi, gj = c // SX, r // SY
    d1 = d2 = 1e18
    k1 = k2 = 0
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            I, J = gi + di, gj + dj
            h1 = u32(I, J, (salt ^ 0x51ed270b) & MASK32) / 4294967296
            h2 = u32(I, J, (salt ^ 0x2f6bb1d3) & MASK32) / 4294967296
            sx = (I + 0.5) * SX + (h1 - 0.5) * 0.8 * SX
            sy = (J + 0.5) * SY + (h2 - 0.5) * 0.8 * SY
            dx = (c + 0.5) - sx
            dy = (r + 0.5) - sy
            d = dx * dx + dy * dy
            key = (I + 1024) * 4096 + (J + 1024)
            if d < d1:
                d2, k2, d1, k1 = d1, k1, d, key
            elif d < d2:
                d2, k2 = d, key
    region = k1
    if d2 - d1 < 4.0:
        lo, hi = (k1, k2) if k1 < k2 else (k2, k1)
        h = u32(lo, hi, ((c * 73856093) ^ (r * 19349663) ^ salt) & MASK32)
        if h & 1:
            region = k2
    return u32(region, (salt ^ 0x7a4c1f05) & MASK32, 17) % n


class Rules:
    """按 MAP 数组计算 fringe / road mask / pond mask / style / 精灵名（与 demo 的 cellForTile 一致）。"""

    def __init__(self, mat, lvl, slope, cover, pond, variant=None, cols=256, rows=192, connect_p=POND_CONNECT_P):
        self.mat, self.lvl, self.slope, self.cover, self.pond = mat, lvl, slope, cover, pond
        self.variant = variant
        self.cols, self.rows = cols, rows
        self.connect_p = connect_p

    def idx(self, c, r):
        return r * self.cols + c

    def inb(self, c, r):
        return 0 <= c < self.cols and 0 <= r < self.rows

    def fringe_at(self, c, r):
        i = self.idx(c, r)
        m, L = self.mat[i], self.lvl[i]

        def diff(mc, mr):
            if not self.inb(mc, mr):
                return False
            j = self.idx(mc, mr)
            return self.mat[j] != m or self.lvl[j] != L
        return (1 if diff(c, r - 1) else 0) | (2 if diff(c - 1, r) else 0)

    def road_mask_at(self, c, r):
        def isr(cc, rr):
            return self.inb(cc, rr) and self.mat[self.idx(cc, rr)] == 4
        return (1 if isr(c, r - 1) else 0) | (2 if isr(c + 1, r) else 0) | (4 if isr(c, r + 1) else 0) | (8 if isr(c - 1, r) else 0)

    def pond_connect_at(self, c1, r1, c2, r2):
        if not (self.inb(c1, r1) and self.inb(c2, r2)):
            return False
        if self.pond[self.idx(c1, r1)] < 2 or self.pond[self.idx(c2, r2)] < 2:
            return False
        return edge_rand(c1, r1, c2, r2) < self.connect_p

    def pond_mask_at(self, c, r):
        if not self.inb(c, r):
            return 0
        if self.pond[self.idx(c, r)] < 2:
            return 0
        m = 0
        for d in range(4):
            if self.pond_connect_at(c, r, c + POND_DC[d], r + POND_DR[d]):
                m |= POND_DIR_BITS[d]
        return m

    def style_fam_at(self, c, r):
        i = self.idx(c, r)
        m, L = self.mat[i], self.lvl[i]
        if m == 2:
            return SF['WATER'], STYLE_N[SF['WATER']], m
        if m == 4:
            return SF['ROAD'], STYLE_N[SF['ROAD']], m
        if m == 0:
            return 0, 1, 0
        if self.slope[i]:
            return 0, 1, m
        if L == 0:
            p = self.pond[i]
            if p == 1:
                return SF['POND1'], STYLE_N[SF['POND1']], m
            if p >= 2:
                return 0, 1, m
            if self.cover[i] == 1:
                return SF['SNOWF'], STYLE_N[SF['SNOWF']], m
            return SF['FLAT'], STYLE_N[SF['FLAT']], m
        if self.cover[i] == 1:
            return SF['SNOWC'], STYLE_N[SF['SNOWC']], m
        return SF['COLUMN'], STYLE_N[SF['COLUMN']], m

    def style_at(self, c, r):
        if not self.inb(c, r):
            return 0
        fam, n, m = self.style_fam_at(c, r)
        if not fam:
            return 0
        salt = (fam * 1000003 + m * 7919) & MASK32
        return voronoi_style(c, r, salt, n)

    @staticmethod
    def water_name(style, frame):
        return f'water_{frame}' if style == 0 else f'water_st{style}_f{frame}'

    def cell_for_tile(self, c, r):
        """返回 (spriteName, style, pondMask, fringe)。"""
        i = self.idx(c, r)
        m, L = self.mat[i], self.lvl[i]
        key = MAT_KEY[m].lower()
        if m == 0:
            return 'void', 0, 0, 0
        if m == 2:
            st = self.style_at(c, r)
            fr = (self.variant[i] % 4) if self.variant is not None else 0
            return self.water_name(st, fr), st, 0, 0
        if m == 4:
            mask = self.road_mask_at(c, r)
            st = self.style_at(c, r)
            return (f'road_{mask}' if st == 0 else f'road_st{st}_{mask}'), st, 0, 0
        sd = self.slope[i]
        if sd:
            return f'slope_{MAT_KEY[m]}_{POND_DIR_NAMES[sd - 1]}_b{L}', 0, 0, 0
        cov = self.cover[i]
        st = self.style_at(c, r)
        tag = '' if st == 0 else f'st{st}_'
        if L == 0:
            f = self.fringe_at(c, r)
            p = self.pond[i]
            if p >= 2:
                mk = self.pond_mask_at(c, r)
                return f'pond_{key}_s{p}_m{mk}', 0, mk, f
            if p == 1:
                return f'pond_{key}_{tag}s1_f{f}', st, 0, f
            if cov == 1:
                return f'snowcover_{key}_{tag}f{f}', st, 0, f
            return f'{key}_{tag}f{f}', st, 0, f
        if cov == 1:
            return f'snowcover_{key}_{tag}h{L}', st, 0, 0
        return f'{key}_{tag}h{L}', st, 0, 0


def expected_names():
    """v5 全部 406 个精灵名（族 → 名单），供校验图集/JSON 完整性与命名一致。"""
    strata = ['GRASS', 'DIRT', 'ROCK', 'SAND', 'SNOW']
    cover_mats = ['GRASS', 'DIRT', 'ROCK']
    pond_mats = ['GRASS', 'DIRT', 'SAND']
    g = {}
    g['void'] = ['void']
    g['flat'] = [f'{m.lower()}_st{s}_f{k}' if s else f'{m.lower()}_f{k}'
                 for m in strata for s in range(3) for k in range(4)]
    g['column'] = [f'{m.lower()}_st{s}_h{L}' if s else f'{m.lower()}_h{L}'
                   for m in strata for s in range(2) for L in range(1, 6)]
    g['slope'] = [f'slope_{m}_{d}_b{L}' for m in ('GRASS', 'ROCK', 'SNOW') for d in ('N', 'E', 'S', 'W') for L in range(5)]
    g['water'] = ['water_0', 'water_1', 'water_2', 'water_3'] + [f'water_st{s}_f{k}' for s in (1, 2) for k in range(4)]
    g['road'] = [f'road_{i}' for i in range(16)] + [f'road_st1_{i}' for i in range(16)]
    g['snowcover_flat'] = [f'snowcover_{m.lower()}_f{k}' for m in cover_mats for k in range(4)] + \
                          [f'snowcover_{m.lower()}_st1_f{k}' for m in cover_mats for k in range(4)]
    g['snowcover_column'] = [f'snowcover_{m.lower()}_h{L}' for m in cover_mats for L in range(1, 6)] + \
                            [f'snowcover_{m.lower()}_st1_h{L}' for m in cover_mats for L in range(1, 6)]
    g['pond_damp'] = [f'pond_{m.lower()}_s1_f{k}' for m in pond_mats for k in range(4)] + \
                     [f'pond_{m.lower()}_st1_s1_f{k}' for m in pond_mats for k in range(4)]
    g['pond_shallow'] = [f'pond_{m.lower()}_s2_m{i}' for m in pond_mats for i in range(16)]
    g['pond_flooded'] = [f'pond_{m.lower()}_s3_m{i}' for m in pond_mats for i in range(16)]
    g['objects'] = ['pine_s', 'pine_m', 'pine_l', 'oak_a', 'oak_b', 'oak_s', 'bush_a', 'bush_b', 'boulder_a', 'boulder_b',
                    'pebbles', 'pine_snow_s', 'pine_snow_m', 'pine_snow_l', 'bush_snow_a', 'boulder_snow_a', 'boulder_snow_b']
    return g


if __name__ == '__main__':
    g = expected_names()
    tot = sum(len(v) for v in g.values())
    print({k: len(v) for k, v in g.items()})
    print('total', tot)
    # 自检：对称性
    rs = Rules([1] * 16, [0] * 16, [0] * 16, [0] * 16, [2] * 16, cols=4, rows=4)
    for c in range(3):
        assert rs.pond_connect_at(c, 1, c + 1, 1) == rs.pond_connect_at(c + 1, 1, c, 1)
        assert rs.pond_connect_at(1, c, 1, c + 1) == rs.pond_connect_at(1, c + 1, 1, c)
    print('symmetry ok; sample style', [rs.style_at(c, 0) for c in range(4)])