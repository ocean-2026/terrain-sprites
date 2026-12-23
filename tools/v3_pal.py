#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID v3.1 // 统一调色板 + 阵营色预留区（team color）机制

设计要点（对应 v3 美术方向追加约束）：
  1) 统一调色板 PALETTE：
       - 结构金属仅三档中性色：石墨灰 graphite / 钢灰 steel / 浅合金白 alloy，各 6 级柔和色带；
       - 能量/光学统一青色 cyan（#4fd8e8）6 级色带 + 近白核心；
       - 琥珀黄 amber（#e8a33a）仅警示；紫色 purple（#9a6bf0）仅反物质/量子小面积光效；
       - 旧 v1/v2 橄榄绿军用色不再进入 v3 调色板（任何偏绿颜色在 quantize 时归入 cyan 族）。
     所有 v3.1 精灵在 finish 之后调用 quantize_palette(img)：逐像素按「色族分类 + 族内最近欧氏距离」
     吸附到调色板条目（alpha 保持不变；极暗像素 = 接触阴影保留原样）。
  2) 阵营色预留区 TeamMask：
       builder 在绘制完主体后，用 tm.poly / team_face_y / team_face_x / team_cyl_band 等在
       4× 超采样坐标里画「平整的色块」（不画纹理/图案），颜色只记录档位 shade：
           shade 0 = base  (#e6eaec)   —— 主占位色 teamColorKey
           shade 1 = light (#eef1f2)
           shade 2 = dark  (#d0d6da)
       下采样后 coverage ≥ 0.5 的像素写入精确占位色（硬边、像素精确、纯平涂）。
  3) 阵营替换 apply_faction(img, faction)：只把三个占位色的像素精确替换为阵营色（blue / red），
     其余像素逐字节不变 → 「同一精灵蓝方/红方版本仅 team 像素不同」可被 verify 逐字节证明。
"""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import smooth_v2 as S
from v3_lib import SD, hx

PAL_VERSION = "3.1-draft1"

# ---------------------------------------------------------------------------
# 调色板定义（全部 16 类共用）
# ---------------------------------------------------------------------------
NEUTRALS = {
    "graphite": ["#1c2126", "#252b31", "#2b3138", "#333a42", "#3d454e", "#48515b"],  # 暗面（~#2b3138 为主）
    "steel":    ["#5f6870", "#6f7880", "#7d868e", "#8b949c", "#99a2a9", "#a6aeb5"],  # 中面（~#8b949c 为主）
    "alloy":    ["#aab2b8", "#b6bec4", "#c2c9ce", "#c9d0d4", "#d5dade", "#dfe3e6"],  # 亮面（~#c9d0d4 为主）
}
ENERGY = {"cyan": ["#0e5f73", "#1b90a8", "#2fb7cc", "#4fd8e8", "#8fe9f3", "#d8f8fc", "#f4fdff"]}      # 主色 #4fd8e8
WARN = {"amber": ["#8a5a1c", "#c4842a", "#e8a33a", "#f6c26a", "#ffe2a8"]}                            # 主色 #e8a33a
ANTI = {"purple": ["#4b2f96", "#7048c8", "#9a6bf0", "#bfa0f8", "#e4d6ff"]}                            # 主色 #9a6bf0

# 阵营色占位（纯平涂、离散 palette key；三档 shade）
TEAM_KEY = "#e6eaec"
TEAM_SHADES = [("base", "#e6eaec"), ("light", "#eef1f2"), ("dark", "#d0d6da")]
FACTIONS = {
    "blue": {"base": "#2f8fd8", "light": "#4aa8ec", "dark": "#20639e"},
    "red":  {"base": "#d84a3a", "light": "#f0705e", "dark": "#9c2f24"},
}
# 4× 超采样下 TeamMask 的编码色（R 通道 = 60 * (shade+1)）
SHADE_CODES = [(60, 0, 0, 255), (120, 0, 0, 255), (180, 0, 0, 255)]


def _ramp(d):
    out = []
    for fam, lst in d.items():
        for i, h in enumerate(lst):
            out.append((fam, i, h, hx(h)))
    return out


NEU_R = _ramp(NEUTRALS)
CYA_R = _ramp(ENERGY)
AMB_R = _ramp(WARN)
PUR_R = _ramp(ANTI)
_PALS = [
    np.array([x[3] for x in NEU_R], np.float32),
    np.array([x[3] for x in CYA_R], np.float32),
    np.array([x[3] for x in AMB_R], np.float32),
    np.array([x[3] for x in PUR_R], np.float32),
]
TEAM_KEYS = [hx(v) for _, v in TEAM_SHADES]
CYAN = "#4fd8e8"
AMBER = "#e8a33a"
PURPLE = "#9a6bf0"


def palette_json():
    """写入图集 JSON 的 palette 字段。"""
    return {
        "version": PAL_VERSION,
        "neutrals": NEUTRALS,
        "energy": ENERGY,
        "warning": WARN,
        "antimatter": ANTI,
        "teamColorKey": TEAM_KEY,
        "teamShades": {k: v for k, v in TEAM_SHADES},
        "factions": FACTIONS,
        "allColors": [h for _, _, h, _ in NEU_R + CYA_R + AMB_R + PUR_R] + [v for _, v in TEAM_SHADES],
        "rules": {
            "neutrals": "结构金属仅三档中性色：graphite(~#2b3138 暗面) / steel(~#8b949c 中面) / alloy(~#c9d0d4 亮面)，各 6 级柔和色带",
            "energy": "等离子体/光束/电弧/灯带/指示灯统一青色 ~#4fd8e8（带柔光晕）",
            "warning": "琥珀黄 ~#e8a33a 仅用于警示条/警示灯",
            "antimatter": "紫色 ~#9a6bf0 仅限反物质/量子相关小面积光效，不做大面积色",
            "team": "每座建筑 ≥2 处平整阵营色面：占位色 #e6eaec（+ light #eef1f2 / dark #d0d6da 两档），纯平涂无纹理；正式出图仅把占位色替换为 faction 色",
            "legacy_olive": "旧 v1/v2 橄榄绿军用色（0x4a5a3a 系）不再用于 v3 新建筑",
        },
    }


# ---------------------------------------------------------------------------
# 1) 调色板吸附 quantize_palette
# ---------------------------------------------------------------------------
def _classify(rgb, mx, mn, d, h, s):
    """像素 → 色族：0 neutral / 1 cyan / 2 amber / 3 purple。

    判定用「绝对色度 d=mx-mn + 相对饱和度 s」双阈值：冷灰/钢蓝灰（d≤34 或 s<0.20）归中性族，
    避免建筑本体的蓝灰金属被误判成紫/青；高色度才进入发光色族（绿→并入 cyan，红→并入 amber）。
    """
    cat = np.zeros(mx.shape, np.int32)
    sat = (d > 34.0) & (s >= 0.20)
    cyan = sat & (h >= 68.0) & (h < 235.0)
    purple = sat & (h >= 235.0) & (h < 330.0)
    amber = sat & ((h >= 330.0) | (h < 68.0))
    cat[cyan] = 1
    cat[amber] = 2
    cat[purple] = 3
    return cat


def quantize_palette(img):
    """把 RGBA 精灵逐像素吸附到统一调色板（alpha 不变；极暗像素 = 接触阴影保留）。"""
    arr = np.array(img).astype(np.float32)
    a = arr[..., 3]
    rgb = arr[..., :3]
    mx = rgb.max(-1); mn = rgb.min(-1); d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-3), 0.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.zeros_like(mx)
    m = (d > 0) & (mx == r)
    h[m] = (60.0 * ((g - b) / np.maximum(d, 1e-3)))[m] % 360.0
    m = (d > 0) & (mx == g) & (mx != r)
    h[m] = (60.0 * ((b - r) / np.maximum(d, 1e-3)) + 120.0)[m]
    m = (d > 0) & (mx == b) & (mx != r) & (mx != g)
    h[m] = (60.0 * ((r - g) / np.maximum(d, 1e-3)) + 240.0)[m]
    cat = _classify(rgb, mx, mn, d, h, s)
    out = rgb.copy()
    skip = (a <= 0) | (mx < 26) | ((mx < 34) & (s < 35.0 / 255.0))
    for k, pal in enumerate(_PALS):
        sel = (~skip) & (cat == k)
        if not sel.any():
            continue
        px = rgb[sel]
        dist = ((px[:, None, :] - pal[None, :, :]) ** 2).sum(-1)
        out[sel] = pal[dist.argmin(1)]
    res = np.concatenate([out, a[..., None]], -1)
    return Image.fromarray(np.clip(np.round(res), 0, 255).astype(np.uint8), "RGBA")


def snap_rgb(c):
    """单个 RGB 颜色 → 调色板最近色（供预览/标注用）。"""
    return tuple(int(v) for v in quantize_palette(Image.new("RGBA", (1, 1), (int(c[0]), int(c[1]), int(c[2]), 255))).getpixel((0, 0))[:3])


# ---------------------------------------------------------------------------
# 2) 阵营色预留区 TeamMask（4× 超采样，颜色只编码 shade 档位）
# ---------------------------------------------------------------------------
class TeamMask:
    def __init__(self, a):
        self.a = a
        self.ss = a.ss
        self.used = False
        self.img = Image.new("RGBA", (a.W * a.ss, a.H * a.ss), (0, 0, 0, 0))
        self._d = ImageDraw.Draw(self.img)

    def poly(self, pts, shade=0):
        self.used = True
        s = self.ss
        self._d.polygon([(float(x) * s, float(y) * s) for x, y in pts], fill=SHADE_CODES[int(shade) % 3])

    def ell(self, x, y, rx, ry, shade=0):
        self.used = True
        s = self.ss
        self._d.ellipse([(x - rx) * s, (y - ry) * s, (x + rx) * s, (y + ry) * s], fill=SHADE_CODES[int(shade) % 3])


def team_face_y(tm, a, x0, x1, y, z0, z1, shade=0):
    """等距盒体 y=const 立面（+y 面，朝左前）上的平整横带。"""
    tm.poly([a.iso(x0, y, z1), a.iso(x1, y, z1), a.iso(x1, y, z0), a.iso(x0, y, z0)], shade)


def team_face_x(tm, a, x, y0, y1, z0, z1, shade=2):
    """等距盒体 x=const 立面（+x 面，朝右前）上的平整横带。"""
    tm.poly([a.iso(x, y0, z1), a.iso(x, y1, z1), a.iso(x, y1, z0), a.iso(x, y0, z0)], shade)


def team_cyl_band(tm, a, cx, cy, r, z_lo, z_hi, shade=0, t0=0.0, t1=180.0, n=24, r_add=0.5, ry_ratio=0.5):
    """圆柱侧面（前半圈，角度 t0..t1 度）上的水平宽带：z_lo..z_hi 为世界高度。"""
    x0, y0 = a.iso(cx, cy, 0.0)
    top = []; bot = []
    for i in range(n + 1):
        th = math.radians(t0 + (t1 - t0) * i / n)
        px = x0 + (r + r_add) * math.cos(th)
        py = y0 + (r + r_add) * ry_ratio * math.sin(th)
        top.append((px, py - z_hi))
        bot.append((px, py - z_lo))
    tm.poly(top + bot[::-1], shade)


def team_arc_band(tm, a, cx, cy, z, r_in, r_out, t0=0.0, t1=180.0, n=26, shade=0, dy=0.0, ry_ratio=0.5):
    """等距水平圆环前弧上的平整环带（用于约束环磁体带）：r_in..r_out 为屏幕半径(px)，z 为环高度，dy 额外上移。"""
    x0, y0 = a.iso(cx, cy, z)
    y0 -= dy
    for i in range(n):
        a0 = math.radians(t0 + (t1 - t0) * i / n)
        a1 = math.radians(t0 + (t1 - t0) * (i + 1) / n)
        tm.poly([(x0 + r_in * math.cos(a0), y0 + r_in * ry_ratio * math.sin(a0)),
                 (x0 + r_out * math.cos(a0), y0 + r_out * ry_ratio * math.sin(a0)),
                 (x0 + r_out * math.cos(a1), y0 + r_out * ry_ratio * math.sin(a1)),
                 (x0 + r_in * math.cos(a1), y0 + r_in * ry_ratio * math.sin(a1))], shade)


# ---------------------------------------------------------------------------
# 3) 收尾 finalize：finish → 调色板吸附 → 写入阵营占位色
# ---------------------------------------------------------------------------
def finalize(a, tm=None, shadow="diamond", glows=True):
    """返回 (img, team_mask_bool(HxW), shade_idx(int8 HxW, 0/1/2；非 team 处为 0))。"""
    img = a.finish(shadow=shadow, glows=glows)
    img = quantize_palette(img)
    mask = np.zeros((img.height, img.width), bool)
    shades = np.zeros((img.height, img.width), np.int8)
    if tm is not None and tm.used:
        t = S.premul_box_downsample(np.array(tm.img), a.ss)
        ta = np.array(t).astype(np.float32)
        cov = ta[..., 3] / 255.0
        m = cov >= 0.5
        sidx = np.clip(np.round(ta[..., 0] / 60.0) - 1.0, 0, 2).astype(np.int8)
        arr = np.array(img).copy()
        for k, key in enumerate(TEAM_KEYS):
            sel = m & (sidx == k)
            if sel.any():
                arr[sel, 0] = key[0]; arr[sel, 1] = key[1]; arr[sel, 2] = key[2]; arr[sel, 3] = 255
        mask = m
        shades = np.where(m, sidx, 0).astype(np.int8)
        img = Image.fromarray(arr, "RGBA")
    return img, mask, shades


def apply_faction(img, faction):
    """只替换占位色像素 → 阵营色；其余像素逐字节相同。返回 (新 img, 替换像素数)。"""
    arr = np.array(img).copy()
    total = 0
    for (name, _), key in zip(TEAM_SHADES, TEAM_KEYS):
        dst = hx(FACTIONS[faction][name])
        sel = (arr[..., 0] == key[0]) & (arr[..., 1] == key[1]) & (arr[..., 2] == key[2]) & (arr[..., 3] == 255)
        n = int(sel.sum())
        if n:
            arr[sel, 0] = dst[0]; arr[sel, 1] = dst[1]; arr[sel, 2] = dst[2]
        total += n
    return Image.fromarray(arr, "RGBA"), total


def team_pixel_count(img):
    arr = np.array(img)
    n = 0
    for key in TEAM_KEYS:
        n += int(((arr[..., 0] == key[0]) & (arr[..., 1] == key[1]) & (arr[..., 2] == key[2]) & (arr[..., 3] == 255)).sum())
    return n


def team_regions(mask, shades, min_px=10):
    """把 team 像素按 shade 档位 + 8 连通域切分成区域列表（bbox = [x,y,w,h]，px 像素数）。"""
    regs = []
    for k, (name, _) in enumerate(TEAM_SHADES):
        m = mask & (shades == k)
        lab, n = ndimage.label(m, structure=np.ones((3, 3), int))
        for i in range(1, n + 1):
            ys, xs = np.where(lab == i)
            if len(ys) < min_px:
                continue
            regs.append({"shade": name, "key": TEAM_SHADES[k][1],
                         "bbox": [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)],
                         "px": int(len(ys))})
    regs.sort(key=lambda r: (-r["px"], r["bbox"][1], r["bbox"][0]))
    return regs


def team_json(mask, shades):
    regs = team_regions(mask, shades)
    return {
        "teamColorKey": TEAM_KEY,
        "teamShades": {k: v for k, v in TEAM_SHADES},
        "teamRegions": regs,
        "teamRegionCount": len(regs),
        "teamPx": int(mask.sum()),
        "primaryRegions": sum(1 for r in regs if r["px"] >= 40),
    }


if __name__ == "__main__":
    # 自检：调色板条目唯一、不含 team 占位色冲突
    allc = [h for _, _, h, _ in NEU_R + CYA_R + AMB_R + PUR_R]
    assert len(set(allc)) == len(allc), "palette duplicate"
    assert TEAM_KEY not in [k for _, k in TEAM_SHADES][1:], "team key conflict"
    assert not (set(allc) & set(v for _, v in TEAM_SHADES)), "palette overlaps team keys"
    print("v3_pal OK · neutrals=%d cyan=%d amber=%d purple=%d team=%d" % (
        len(NEU_R), len(CYA_R), len(AMB_R), len(PUR_R), len(TEAM_SHADES)))