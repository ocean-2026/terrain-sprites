#!/usr/bin/env python3
"""把 construction_yard_rig 按游戏内建筑投影渲染成精灵（atlas px, 2× 逻辑像素）。

游戏契约（tactical_grid_v3.html / __BUILDING_META__）：
  isometric-2:1 · pitch 30° · yaw 45° · 1 格 = 128×64 atlas px 底菱形
  4×4 格 → 底菱形 512×256 atlas px；anchor = 底菱形中心；sprite 画布高 = anchor_y + 128（半菱形）
输出：out/yard_sprite_{blue,red,placeholder,damaged,damaged_red,damaged_placeholder}.png
      out/yard_sprite_meta.json（每个变体的画布尺寸 / anchor / topPx / 文件）
"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import unit_render as UR  # noqa: E402

UNITS = HERE.parent
RIG_DIR = UNITS / "rigs" / "construction_yard_rig"
OUT = UNITS / "sprites" / "game_yard"
OUT.mkdir(parents=True, exist_ok=True)

YAW, PITCH = 45.0, 30.0
S = 2.78            # atlas px / voxel（130 vox 方基座 ≈ 507 atlas px ≈ 4×4 格 = 512）
CANVAS_W = 512      # 4 格 × 128
HALF_H = 128        # 4 格半菱形高 = 256/2

# 阵营蓝（rig 内的 BL / BL_L / BL_D）→ 各变体替换色
TEAM = {
    "blue":        None,  # 原始蓝色直接渲染
    "red":         [((47, 143, 216), (216, 74, 58)), ((74, 168, 236), (240, 112, 94)), ((32, 99, 158), (156, 47, 36))],
    "placeholder": [((47, 143, 216), (230, 234, 236)), ((74, 168, 236), (238, 241, 242)), ((32, 99, 158), (208, 214, 218))],
}


def recolor(loaded, mapping):
    if not mapping:
        return loaded
    for v in loaded["vols"].values():
        rgb = v["rgb"]
        for src, dst in mapping:
            m = (rgb[..., 0] == src[0]) & (rgb[..., 1] == src[1]) & (rgb[..., 2] == src[2])
            rgb[m] = dst
    return loaded


def render_variant(name):
    loaded = UR.load_rig(RIG_DIR / "rig.json")
    recolor(loaded, TEAM[name])
    items = [{"loaded": loaded, "pos": (0.0, 0.0, 0.0)}]
    mnx, mxx, mny, mxy = UR.camera_extent(items, YAW, PITCH)
    # 基座中心 (67.5, 67.5, 0) → cam 坐标
    cxw, cyw = 67.5, 67.5
    a_w0 = (cxw - cyw) / math.sqrt(2)          # 0
    a_wy = ((cxw + cyw) / math.sqrt(2)) * 0.5  # 47.73
    fit_minx = a_w0 - CANVAS_W / 2 / S
    fit_maxy = a_wy + HALF_H / S               # 画布底 = 底菱形下顶点
    fit_miny = mny - 1.5 / S                   # 顶部留 1.5px
    fit_maxx = a_w0 + CANVAS_W / 2 / S
    buf, mapper = UR.render_scene(items, YAW, PITCH, S, pad=0, fit=(fit_minx, fit_maxx, fit_miny, fit_maxy), outline=True)
    h = buf.shape[0]
    anchor_x = int(round(mapper((cxw, cyw, 0.0))[0]))
    anchor_y = int(round(mapper((cxw, cyw, 0.0))[1]))
    # 画布宽必须正好 512
    if buf.shape[1] != CANVAS_W:
        out = np.zeros((h, CANVAS_W, 4), np.uint8)
        w = min(CANVAS_W, buf.shape[1]); out[:, :w] = buf[:, :w]; buf = out
    # topPx: anchor 之上非透明像素的最高点
    a = buf[..., 3] > 24
    ys = np.nonzero(a.any(axis=1))[0]
    top_y = int(ys.min()) if len(ys) else 0
    topPx = int(anchor_y - top_y)
    meta = dict(variant=name, w=int(buf.shape[1]), h=int(h), anchor=[int(anchor_x), int(anchor_y)], topPx=topPx,
                footprint={"cols": 4, "rows": 4, "w": 512, "h": 256,
                           "top": [256, anchor_y - 128], "right": [512, anchor_y],
                           "bottom": [256, anchor_y + 128], "left": [0, anchor_y], "center": [256, anchor_y]})
    Image.fromarray(buf, "RGBA").save(OUT / f"yard_sprite_{name}.png")
    return buf, meta


def make_damaged(buf):
    """受损态：整体压暗 + 去饱和烟灰 + 局部焦黑斑 + 少量余烬。确定性（固定种子）。"""
    rng = np.random.default_rng(7)
    img = buf.astype(np.float32).copy()
    a = img[..., 3] > 24
    rgb = img[..., :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    rgb = lum[..., None] * 0.42 + rgb * 0.58 * 0.70   # 去饱和 + 0.70 压暗
    H, W = a.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 3 处烟熏焦黑斑（位置：机库侧墙 / 门楣 / 塔座附近）
    for (px, py, r, k) in [(W * 0.42, H * 0.62, 44, 0.62), (W * 0.62, H * 0.70, 36, 0.55), (W * 0.30, H * 0.52, 30, 0.45)]:
        d = np.sqrt((xx - px) ** 2 + ((yy - py) * 1.25) ** 2) / r
        blot = np.clip(1.0 - d, 0, 1) ** 1.4 * k
        rgb = rgb * (1 - blot[..., None]) + np.array([18, 16, 15], np.float32) * blot[..., None]
    # 余烬
    for _ in range(26):
        y0 = rng.integers(int(H * 0.45), int(H * 0.80)); x0 = rng.integers(int(W * 0.2), int(W * 0.8))
        if a[y0, x0]:
            r = int(rng.integers(1, 3))
            rgb[max(0, y0 - r):y0 + r, max(0, x0 - r):x0 + r] = np.array([255, 150, 40], np.float32)
    rgb = np.clip(rgb, 0, 255)
    out = buf.copy()
    out[..., :3] = np.rint(rgb).astype(np.uint8)
    # 两个变体：damaged(蓝) / damaged_red / damaged_placeholder 均从同一函数生成后换色
    return out


def recolor_png(buf, mapping):
    img = buf.copy()
    rgb = img[..., :3]
    for src, dst in mapping:
        m = (rgb[..., 0] == src[0]) & (rgb[..., 1] == src[1]) & (rgb[..., 2] == src[2])
        img[m, :3] = dst
    return img


def main():
    metas = {}
    bufs = {}
    for name in ("blue", "red", "placeholder"):
        buf, meta = render_variant(name)
        bufs[name] = buf
        metas[f"intact_{name}"] = meta
        print(name, meta)
    # 受损态：以蓝版渲染结果为底做烟火处理；红/占位版 = 原始红/占位渲染再同处理（保证阵营色正确）
    for name in ("blue", "red", "placeholder"):
        d = make_damaged(bufs[name])
        Image.fromarray(d, "RGBA").save(OUT / f"yard_sprite_damaged_{name}.png")
        m = dict(metas[f"intact_{name}"]); m["variant"] = f"damaged_{name}"
        metas[f"damaged_{name}"] = m
        print("damaged_" + name, d.shape)
    meta_path = OUT / "yard_sprite_meta.json"
    meta_path.write_text(json.dumps({"projection": {"yawDeg": YAW, "pitchDeg": PITCH, "atlasPxPerVoxel": S},
                                     "anchorWorldVoxel": [67.5, 67.5, 0.0], "variants": metas}, indent=2, ensure_ascii=False))
    print("->", meta_path)


if __name__ == "__main__":
    main()