#!/usr/bin/env python3
"""独立载具单位 · 六轮装甲运输车展示动画：360° 转台（相机绕车一圈）+ 六轮滚动 + 灯光呼吸。

12 fps × 96 帧 = 8.0 s，每帧转 3.75°；车轮每帧转 45°（胎纹/辐条/青色轴心灯跟着转）。
用法： python3 render_vehicle_anim.py --frames DIR [--test DIR] [--only i]
"""
import argparse, math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from unit_render import load_rig, render_scene, camera_extent  # noqa: E402

RIGS = HERE.parent / "rigs"
OUT = HERE.parent / "anim"
FPS = 12
N = 96
PITCH = 30.0
SQ = math.sin(math.radians(PITCH))
YAW0 = -30.0
S = 8.0
PAD = 26
CENTER = (47.5, 20.5, 0.0)      # vehicle_unit_rig 的 center
WHEEL_STEP = 45.0               # 每帧车轮转角（正 = 向前滚）
N_WHEELS = ["wheel_front_l", "wheel_front_r", "wheel_mid_l", "wheel_mid_r", "wheel_rear_l", "wheel_rear_r"]


class Rig:
    def __init__(self):
        self.veh = load_rig(RIGS / "vehicle_unit_rig" / "rig.json")

    def yaw(self, f):
        return YAW0 + 360.0 * f / N

    def items(self, f):
        ang = {k: (f * WHEEL_STEP) % 360.0 for k in N_WHEELS}
        # pos=(0,0,0)：世界 = 局部 − center → 车体正好落在世界原点，相机绕车转台
        return [{"loaded": self.veh, "angles": ang, "pos": (0.0, 0.0, 0.0)}]


def compute_fit(rig):
    mnx = mny = 1e9
    mxx = mxy = -1e9
    for f in range(0, N, 2):
        a = camera_extent(rig.items(f), rig.yaw(f), PITCH)
        mnx, mxx = min(mnx, a[0]), max(mxx, a[1])
        mny, mxy = min(mny, a[2]), max(mxy, a[3])
    # 正方形画幅（转台四向对称），以中心对齐
    cx = (mnx + mxx) / 2; cy = (mny + mxy) / 2
    half = max(mxx - mnx, (mxy - mny)) / 2 + 2.0
    return (cx - half, cx + half, cy - half - 2.0, cy + half - 2.0)


def draw_shadow(img, mapper, center3, a_vox, b_vox, heading_rad, alpha=120, sigma=7.0):
    """地面椭圆阴影：在地面平面内定义椭圆（沿车头方向 a_vox、横向 b_vox），再按俯角压扁投影到屏幕。"""
    import cv2
    Wd, Hd = img.size
    cx, cy = mapper(center3)
    yy, xx = np.mgrid[0:Hd, 0:Wd].astype(np.float32)
    gx = (xx - cx) / S
    gy = (yy - cy) / (S * SQ)
    c, s = math.cos(heading_rad), math.sin(heading_rad)
    u = gx * c + gy * s
    v = -gx * s + gy * c
    m = (((u / a_vox) ** 2 + (v / b_vox) ** 2) <= 1.0).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), sigma) * alpha
    m = np.clip(m, 0, 255).astype(np.uint8)
    arr = np.array(img, dtype=np.float32)
    k = m.astype(np.float32)[..., None] / 255.0
    for i, c0 in enumerate((4, 6, 12)):
        arr[..., i] = arr[..., i] * (1 - k[..., 0]) + c0 * k[..., 0]
    return Image.fromarray(np.clip(np.rint(arr), 0, 255).astype(np.uint8), "RGB")


def make_backdrop(w, h, mapper):
    bg = np.zeros((h, w, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.50, h * 0.54
    r = np.sqrt(((xx - cx) / (w * 0.62)) ** 2 + ((yy - cy) / (h * 0.62)) ** 2)
    t = np.clip(1.0 - r, 0, 1)
    for i, (c0, c1) in enumerate(zip((11, 15, 21), (26, 36, 48))):
        bg[..., i] = c0 + (c1 - c0) * (t ** 1.4)
    img = Image.fromarray(np.clip(np.rint(bg), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    c0 = mapper((0.0, 0.0, 0.0))
    ax, bx = 62.0 * S, 62.0 * S * SQ * 0.62
    dr.ellipse([c0[0] - ax, c0[1] - bx, c0[0] + ax, c0[1] + bx], fill=(20, 30, 42, 120), outline=(52, 78, 98, 200), width=2)
    ax2, bx2 = ax * 0.90, bx * 0.90
    dr.ellipse([c0[0] - ax2, c0[1] - bx2, c0[0] + ax2, c0[1] + bx2], outline=(40, 62, 80, 170), width=1)
    for ang in range(0, 360, 10):
        rr = math.radians(ang)
        x0 = c0[0] + math.cos(rr) * ax * 0.955
        y0 = c0[1] + math.sin(rr) * bx * 0.955
        x1 = c0[0] + math.cos(rr) * ax
        y1 = c0[1] + math.sin(rr) * bx
        dr.line([x0, y0, x1, y1], fill=(84, 128, 150, 160), width=2 if ang % 30 == 0 else 1)
    img = Image.alpha_composite(img, ov).convert("RGB")
    return img


def cam_heading(yaw):
    """world +x（车头方向）在屏幕上的方向角（度）。"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return math.degrees(math.atan2(s * SQ, c))


def render_frame(rig, f, fit):
    t = f / FPS
    yaw = rig.yaw(f)
    items = rig.items(f)
    g = 0.86 + 0.34 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 1.0)) + 0.10 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 0.4))
    buf, mapper = render_scene(items, yaw, PITCH, S, pad=PAD, fit=fit, emi_gain=g)
    h, w = buf.shape[:2]
    img = make_backdrop(w, h, mapper)
    # 车体地面阴影：沿车头方向的长椭圆（车长 76 体素 / 车宽 33 体素）
    img = draw_shadow(img, mapper, (1.0, 0.0, 0.0), 42.0, 20.0, math.radians(yaw), alpha=150, sigma=8)
    fg = Image.fromarray(buf, "RGBA")
    img = Image.alpha_composite(img.convert("RGBA"), fg).convert("RGB")
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, default=None)
    ap.add_argument("--test", type=Path, default=None)
    ap.add_argument("--only", type=int, default=None)
    ap.add_argument("--stride", type=int, default=1)
    a = ap.parse_args()
    rig = Rig()
    fit = compute_fit(rig)
    print("fit", [round(float(v), 2) for v in fit], "size ~", int((fit[1] - fit[0]) * S) + 2 * PAD)
    if a.test:
        a.test.mkdir(parents=True, exist_ok=True)
        for f in (0, 16, 32, 48, 64, 80):
            render_frame(rig, f, fit).save(a.test / ("v_%03d.png" % f))
            print("  test frame", f, "yaw %.1f" % rig.yaw(f))
        return
    a.frames.mkdir(parents=True, exist_ok=True)
    for f in range(0, N, a.stride):
        if a.only is not None and f != a.only:
            continue
        render_frame(rig, f, fit).save(a.frames / ("f_%03d.png" % f))
        if f % 12 == 0:
            print("  frame", f, "done", flush=True)
    print("done", N, "frames ->", a.frames)


if __name__ == "__main__":
    main()