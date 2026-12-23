#!/usr/bin/env python3
"""可抓握机械臂 · 抓取演示动画（units 计划）。

场景：机械臂（arm_grip_rig，6 零件含底座回转 joint）+ 补给货箱（crate_rig），共享深度缓冲渲染。
动作：待机 → 伸向货箱上方 → 垂直下降 → 双指合拢夹紧 → 抬升 → 底座回转 34° → 下降放到投放点 → 松开 → 抬升 → 回转复位 → 待机。
夹爪保持竖直向下（ψ=90°），肩/肘/腕用解析 2 连杆 IK 逐帧求解。
用法：
  python3 render_grasp_anim.py --test DIR          # 只渲染若干关键姿态用于目检
  python3 render_grasp_anim.py --frames DIR [--stride N] [--only i]
"""
import argparse, math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from unit_render import load_rig, render_scene, camera_extent  # noqa: E402

RIGS = HERE.parent / "rigs"
FPS = 12
T_END = 8.0
N = int(round(FPS * T_END))
PITCH = 34.0
SQ = math.sin(math.radians(PITCH))
LIFT = math.cos(math.radians(PITCH))
YAW_CAM = -24.0
S = 10.0
PAD = 26

# ---- 机械臂几何（rig 坐标）----
SH = (18.0, 16.0)        # 肩铰 (x, z)
L1, L2 = 30.0, 34.0      # 大臂 / 小臂
D_TIP = 26.5             # 腕铰 → 夹持点（两指胶垫中心，local x=108.5）
PIV_BASE = (15.0, 14.0)  # 底座回转轴 (x, y)
GRASP_DZ = 4.5           # 夹持时夹持点离箱底高度
CRATE_C = (6.0, 5.0)     # crate_rig 体素中心 xy（pos 即箱体中心）
CRATE_HALF = 6.5         # 货箱沿 x 半深（13 宽的一半）
CRATE_HW = 5.5           # 货箱沿 y 半宽（11 宽的一半）

JAW_L_OPEN, JAW_L_CLOSE = -16.0, 10.8
JAW_R_OPEN, JAW_R_CLOSE = 16.0, -10.8

R_PICK = 43.0            # 抓取点 / 投放点到回转轴的水平距离（58 - 15）
T_X = PIV_BASE[0] + R_PICK
BETA_PLACE = 34.0

# 关键帧：(t, T_x, T_z, psi_deg, beta_deg, jaw 0..1)
KEYS = [
    (0.00, 44.0, 24.0, 90.0, 0.0, 0.0),
    (0.55, 44.0, 24.0, 90.0, 0.0, 0.0),
    (1.40, T_X, 17.5, 90.0, 0.0, 0.0),
    (2.00, T_X, 4.5, 90.0, 0.0, 0.0),
    (2.45, T_X, 4.5, 90.0, 0.0, 1.0),
    (2.75, T_X, 4.5, 90.0, 0.0, 1.0),
    (3.55, T_X, 24.0, 90.0, 0.0, 1.0),
    (4.60, T_X, 24.0, 90.0, BETA_PLACE, 1.0),
    (5.20, T_X, 4.5, 90.0, BETA_PLACE, 1.0),
    (5.60, T_X, 4.5, 90.0, BETA_PLACE, 0.0),
    (6.30, 44.0, 24.0, 90.0, BETA_PLACE, 0.0),
    (7.40, 44.0, 24.0, 90.0, 0.0, 0.0),
    (8.00, 44.0, 24.0, 90.0, 0.0, 0.0),
]


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def sample(t):
    """关键帧间 smoothstep 插值 → (T_x, T_z, psi, beta, jaw)。"""
    if t <= KEYS[0][0]:
        return KEYS[0][1:]
    for a, b in zip(KEYS[:-1], KEYS[1:]):
        if a[0] <= t <= b[0]:
            u = smooth((t - a[0]) / max(1e-9, b[0] - a[0]))
            return tuple(a[i] + (b[i] - a[i]) * u for i in range(1, 6))
    return KEYS[-1][1:]


def ik(tx, tz, psi_deg):
    """夹持点目标 (tx,tz)、夹爪方向 psi（90=竖直向下）→ (th1, th2, th3)。"""
    psi = math.radians(psi_deg)
    wx = tx - D_TIP * math.cos(psi)
    wz = tz + D_TIP * math.sin(psi)
    dx, dz = wx - SH[0], wz - SH[1]
    D = math.hypot(dx, dz)
    D = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.5, D))
    phi = math.atan2(-dz, dx)
    ca = (D * D + L1 * L1 - L2 * L2) / (2 * D * L1)
    ca = max(-1.0, min(1.0, ca))
    alpha = math.acos(ca)
    th1 = phi - alpha                       # 肘上解
    ex = SH[0] + L1 * math.cos(th1)
    ez = SH[1] - L1 * math.sin(th1)
    a12 = math.atan2(-(wz - ez), wx - ex)
    th1d = math.degrees(th1)
    th2d = math.degrees(a12) - th1d
    th3d = psi_deg - th1d - th2d
    return th1d, th2d, th3d, wx, wz


def pose_at(t):
    """返回 (arm_angles, crate_item_state)。"""
    tx, tz, psi, beta, jaw = sample(t)
    th1, th2, th3, wx, wz = ik(tx, tz, psi)
    jl = JAW_L_OPEN + (JAW_L_CLOSE - JAW_L_OPEN) * jaw
    jr = JAW_R_OPEN + (JAW_R_CLOSE - JAW_R_OPEN) * jaw
    angles = {"base": beta, "upper": th1, "forearm": th2, "wrist": th3, "jaw_l": jl, "jaw_r": jr}
    # 货箱：抓取前在 A（local 43,0），夹紧后跟随夹持点，松开后留在 B
    t_grip, t_rel = 2.45, 5.20
    b = math.radians(beta)
    b_place = math.radians(BETA_PLACE)
    if t < t_grip:
        px, py, pz, cyaw = PIV_BASE[0] + R_PICK, PIV_BASE[1], 0.0, 0.0
    elif t <= t_rel:
        px = PIV_BASE[0] + math.cos(b) * R_PICK
        py = PIV_BASE[1] + math.sin(b) * R_PICK
        pz = tz - GRASP_DZ
        cyaw = beta
    else:
        # 放下后固定在投放点 B（投放角 BETA_PLACE），不随机械臂回转复位
        px = PIV_BASE[0] + math.cos(b_place) * R_PICK
        py = PIV_BASE[1] + math.sin(b_place) * R_PICK
        pz = 0.0
        cyaw = BETA_PLACE
    # 细微回弹：夹紧瞬间（2.45–2.75）与松开瞬间（5.20–5.60）箱体原地不动
    return angles, {"pos": (px, py, pz), "yaw": cyaw}, (tx, tz, psi, beta, jaw, wx, wz)


class Rig:
    def __init__(self):
        self.arm = load_rig(RIGS / "arm_grip_rig" / "rig.json")
        self.crate = load_rig(RIGS / "crate_rig" / "rig.json")

    def items(self, t):
        angles, cr, info = pose_at(t)
        # rig 渲染坐标 = 局部坐标 − center；pos 加上 center 让机械臂落在「世界=rig 局部坐标」上
        it_arm = {"loaded": self.arm, "angles": angles, "pos": tuple(float(v) for v in self.arm["center"])}
        it_crate = {"loaded": self.crate, "pos": cr["pos"], "yaw_deg": cr["yaw"]}
        return [it_arm, it_crate], info


def compute_fit(rig):
    mnx = mny = 1e9
    mxx = mxy = -1e9
    for f in range(N):
        items, _ = rig.items(f / FPS)
        a = camera_extent(items, YAW_CAM, PITCH)
        mnx, mxx = min(mnx, a[0]), max(mxx, a[1])
        mny, mxy = min(mny, a[2]), max(mxy, a[3])
    return (mnx - 1.0, mxx + 1.0, mny - 1.0, mxy + 3.0)


def draw_shadow(img, mapper, center3, a, b, alpha=110, sigma=6.0, ang=0.0):
    import cv2
    W, H = img.size
    cx, cy = mapper(center3)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    u = dx * c + dy * s
    v = -dx * s + dy * c
    m = (((u / a) ** 2 + (v / b) ** 2) <= 1.0).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), sigma) * alpha
    m = np.clip(m, 0, 255).astype(np.uint8)
    arr = np.array(img, dtype=np.float32)
    k = m.astype(np.float32)[..., None] / 255.0
    arr[..., 0] = arr[..., 0] * (1 - k[..., 0]) + 4 * k[..., 0]
    arr[..., 1] = arr[..., 1] * (1 - k[..., 0]) + 6 * k[..., 0]
    arr[..., 2] = arr[..., 2] * (1 - k[..., 0]) + 12 * k[..., 0]
    return Image.fromarray(np.clip(np.rint(arr), 0, 255).astype(np.uint8), "RGB")


_BG_CACHE = {}


def make_backdrop(w, h, mapper):
    bg = np.zeros((h, w, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # 暗色径向渐变
    cx, cy = w * 0.50, h * 0.56
    r = np.sqrt(((xx - cx) / (w * 0.62)) ** 2 + ((yy - cy) / (h * 0.62)) ** 2)
    t = np.clip(1.0 - r, 0, 1)
    for i, (c0, c1) in enumerate(zip((11, 15, 21), (26, 36, 48))):
        bg[..., i] = c0 + (c1 - c0) * (t ** 1.4)
    img = Image.fromarray(np.clip(np.rint(bg), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # 地面平台：以底座为中心的椭圆盘 + 外圈刻线 + 网格点
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    c0 = mapper((PIV_BASE[0], PIV_BASE[1], 0.0))
    ax, bx = 24.0 * S, 24.0 * S * SQ
    # 平台盘面
    dr.ellipse([c0[0] - ax, c0[1] - bx, c0[0] + ax, c0[1] + bx], fill=(20, 30, 42, 150), outline=(52, 78, 98, 200), width=2)
    ax2, bx2 = 19.5 * S, 19.5 * S * SQ
    dr.ellipse([c0[0] - ax2, c0[1] - bx2, c0[0] + ax2, c0[1] + bx2], outline=(40, 62, 80, 170), width=1)
    # 平台上的十字刻线与四角刻度
    for ang in range(0, 360, 15):
        rr = math.radians(ang)
        x0 = c0[0] + math.cos(rr) * ax * 0.93
        y0 = c0[1] + math.sin(rr) * bx * 0.93
        x1 = c0[0] + math.cos(rr) * ax
        y1 = c0[1] + math.sin(rr) * bx
        dr.line([x0, y0, x1, y1], fill=(84, 128, 150, 160), width=2 if ang % 45 == 0 else 1)
    img = Image.alpha_composite(img, ov).convert("RGB")
    return img


def render_frame(rig, f, fit):
    t = f / FPS
    items, info = rig.items(t)
    tx, tz, psi, beta, jaw, wx, wz = info
    # 发光增益：待机呼吸 + 夹紧期间传感灯增强
    g = 0.90 + 0.22 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 0.9))
    if 2.0 <= t <= 3.0:
        g += 0.45 * smooth((t - 2.0) / 0.45)          # 合拢时夹爪传感灯亮起
    elif 3.0 < t <= 5.25:
        g += 0.45
    elif 5.25 < t <= 5.9:
        g += 0.45 * (1 - smooth((t - 5.25) / 0.5))
    buf, mapper = render_scene(items, YAW_CAM, PITCH, S, pad=PAD, fit=fit, emi_gain=g)
    h, w = buf.shape[:2]
    key = (w, h, tuple(round(v, 3) for v in mapper((0, 0, 0))))
    if key not in _BG_CACHE:
        _BG_CACHE[key] = make_backdrop(w, h, mapper)
    img = _BG_CACHE[key].copy()
    # 接触阴影：底座 + 货箱（抬高时变淡变小）
    bc = mapper((PIV_BASE[0], PIV_BASE[1], 0.0))
    img = draw_shadow(img, mapper, (PIV_BASE[0] + 2.0, PIV_BASE[1], 0.0), 15.5 * S, 15.5 * S * SQ * 0.92, alpha=125, sigma=9)
    cr_pos = items[1]["pos"]
    lift_k = max(0.0, cr_pos[2])
    sa = (8.0 + lift_k * 0.06) * S
    img = draw_shadow(img, mapper, (cr_pos[0], cr_pos[1], 0.0), sa, sa * SQ, alpha=int(125 * max(0.35, 1 - lift_k / 42.0)), sigma=6)
    fg = Image.fromarray(buf, "RGBA")
    img = Image.alpha_composite(img.convert("RGBA"), fg).convert("RGB")
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, default=None)
    ap.add_argument("--only", type=int, default=None)
    ap.add_argument("--stride", type=int, default=1)
    ap.add_argument("--test", type=Path, default=None)
    a = ap.parse_args()
    rig = Rig()
    fit = compute_fit(rig)
    print("fit", fit, "size ~", int((fit[1] - fit[0]) * S) + 2 * PAD, "x", int((fit[3] - fit[2]) * S) + 2 * PAD)
    if a.test:
        a.test.mkdir(parents=True, exist_ok=True)
        for f in (0, 30, 24, 31, 44, 56, 63, 70, 95):
            img = render_frame(rig, f, fit)
            img.save(a.test / ("t_%03d.png" % f))
            ang, cr, info = pose_at(f / FPS)
            print("  f%03d th1=%.1f th2=%.1f th3=%.1f beta=%.1f jaw=%.1f crate=%s" % (
                f, ang["upper"], ang["forearm"], ang["wrist"], ang["base"], ang["jaw_l"],
                tuple(round(v, 2) for v in cr["pos"])))
        return
    a.frames.mkdir(parents=True, exist_ok=True)
    for f in range(0, N, a.stride):
        if a.only is not None and f != a.only:
            continue
        img = render_frame(rig, f, fit)
        img.save(a.frames / ("f_%03d.png" % f))
        if f % 12 == 0:
            print("  frame", f, "done", flush=True)
    print("done", N, "frames ->", a.frames)


if __name__ == "__main__":
    main()