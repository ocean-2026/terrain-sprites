#!/usr/bin/env python3
"""产品 130「红色雷暴」聚变电磁突击坦克展示动画：360° 转台 + 关节联动 + 灯光呼吸。

12 fps × 96 帧 = 8.0 s，相机绕车一圈（每帧 3.75°，yaw0=-32°，pitch 28°）：
  · 炮塔左右扫视 ±34°（sin 2π t/8）
  · 电磁轨道炮仰角在 -16°（抬起）与 +5°（压平）之间缓慢俯仰
  · 高射机枪随动：枪座 ±55° 回旋 + 枪管 -8°..-22° 俯仰
  · 红外探照灯左右小幅摆动 ±25°
  · 炮塔尾部两组散热风扇 40°/帧 与 -55°/帧 反向旋转
  · 四个主动/诱导轮各 18°/帧 滚动
  · 红色示廓灯 / 黄色反应堆灯 / 超导线圈青色辉光统一呼吸（emi_gain）
用法： python3 render_tank_anim.py --frames DIR [--test DIR] [--only i] [--stride n]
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
RIG = RIGS / "tank_p130_rig" / "rig.json"
FPS = 12
N = 96
PITCH = 28.0
SQ = math.sin(math.radians(PITCH))
YAW0 = -32.0
S = 4.6
PAD = 26
SPROCKETS = ["sprocket_front_l", "sprocket_rear_l", "sprocket_front_r", "sprocket_rear_r"]


class Rig:
    def __init__(self):
        self.tank = load_rig(RIG)

    def yaw(self, f):
        return YAW0 + 360.0 * f / N

    def angles(self, f):
        t = f / FPS
        w = 2.0 * math.pi
        a = {
            "turret": 34.0 * math.sin(w * t / 8.0),
            "gun": -5.5 - 10.5 * math.cos(w * t / 8.0),
            "aa_mount": 55.0 * math.sin(w * t / 3.2 + 0.5),
            "aa_barrel": -15.0 - 7.0 * math.sin(w * t / 2.4),
            "searchlight": 25.0 * math.sin(w * t / 4.0 + 1.0),
            "fan_l": (40.0 * f) % 360.0,
            "fan_r": (-55.0 * f) % 360.0,
        }
        for k in SPROCKETS:
            a[k] = (18.0 * f) % 360.0
        return a

    def items(self, f):
        return [{"loaded": self.tank, "angles": self.angles(f), "pos": (0.0, 0.0, 0.0)}]


def compute_fit(rig):
    mnx = mny = 1e9
    mxx = mxy = -1e9
    for f in range(0, N, 2):
        a = camera_extent(rig.items(f), rig.yaw(f), PITCH)
        mnx, mxx = min(mnx, a[0]), max(mxx, a[1])
        mny, mxy = min(mny, a[2]), max(mxy, a[3])
    cx = (mnx + mxx) / 2
    cy = (mny + mxy) / 2
    half = max(mxx - mnx, (mxy - mny)) / 2 + 2.0
    return (cx - half, cx + half, cy - half - 2.0, cy + half - 2.0)


def draw_shadow(img, mapper, center3, a_vox, b_vox, heading_rad, alpha=155, sigma=9.0):
    """地面椭圆阴影：地面平面内沿车头方向的长椭圆按俯角压扁投影。"""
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
    for i, (c0, c1) in enumerate(zip((11, 15, 21), (30, 38, 44))):
        bg[..., i] = c0 + (c1 - c0) * (t ** 1.4)
    img = Image.fromarray(np.clip(np.rint(bg), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    c0 = mapper((0.0, 0.0, 0.0))
    ax, bx = 74.0 * S, 74.0 * S * SQ * 0.62
    dr.ellipse([c0[0] - ax, c0[1] - bx, c0[0] + ax, c0[1] + bx], fill=(18, 26, 34, 120), outline=(72, 94, 112, 200), width=2)
    ax2, bx2 = ax * 0.90, bx * 0.90
    dr.ellipse([c0[0] - ax2, c0[1] - bx2, c0[0] + ax2, c0[1] + bx2], outline=(48, 64, 62, 170), width=1)
    for ang in range(0, 360, 10):
        rr = math.radians(ang)
        x0 = c0[0] + math.cos(rr) * ax * 0.955
        y0 = c0[1] + math.sin(rr) * bx * 0.955
        x1 = c0[0] + math.cos(rr) * ax
        y1 = c0[1] + math.sin(rr) * bx
        dr.line([x0, y0, x1, y1], fill=(102, 124, 142, 160), width=2 if ang % 30 == 0 else 1)
    img = Image.alpha_composite(img, ov).convert("RGB")
    return img


def render_frame(rig, f, fit):
    t = f / FPS
    yaw = rig.yaw(f)
    items = rig.items(f)
    g = 0.92 + 0.20 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 1.0)) + 0.08 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 0.35))
    buf, mapper = render_scene(items, yaw, PITCH, S, pad=PAD, fit=fit, emi_gain=g)
    h, w = buf.shape[:2]
    img = make_backdrop(w, h, mapper)
    img = draw_shadow(img, mapper, (1.0, 0.0, 0.0), 66.0, 36.0, math.radians(yaw), alpha=150, sigma=9)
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
            render_frame(rig, f, fit).save(a.test / ("tank_%03d.png" % f))
            print("  test frame", f, "yaw %.1f" % rig.yaw(f))
        return
    a.frames.mkdir(parents=True, exist_ok=True)
    for f in range(0, N, a.stride):
        if a.only is not None and f != a.only:
            continue
        render_frame(rig, f, fit).save(a.frames / ("f_%03d.png" % f))
        if f % 8 == 0:
            print("  frame", f, "done", flush=True)
    print("done", N, "frames ->", a.frames)


if __name__ == "__main__":
    main()