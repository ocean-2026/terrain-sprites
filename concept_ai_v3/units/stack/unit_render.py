#!/usr/bin/env python3
"""units 计划 · 多物体场景渲染器（精灵切片 rig 共用同一深度缓冲）。

render_rgba 只能画单个 rig；这里把「机械臂 rig + 货箱 rig」等多个物体放进同一场景：
每个物体 = dict(loaded=load_rig(...), angles={...}, pos=(x,y,z))；pos 是该 rig 坐标原点在世界里的位置。
相机与 compose_on_plate 一致：yaw 绕 z，pitch 俯角 squash=sin / lift=cos；屏幕 sx=cx+S*wx, sy=cy+S*(wy*squash − wz*lift)。
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
import articulate as A  # noqa: E402

OUT_INK = (14, 15, 22)


def load_rig(rig_path: Path) -> dict:
    rig_path = Path(rig_path)
    rig = __import__("json").loads(rig_path.read_text(encoding="utf-8"))
    rig_dir = rig_path.parent
    vols = {}
    for p in rig["parts"]:
        w, l, h = int(p["w"]), int(p["l"]), int(p["h"])
        v = A._decode_strip_vol(rig_dir / p["slices"], w, l, h)
        occ = v[..., 3] > 127
        rgb = v[..., :3]
        if p.get("normals") and (rig_dir / p["normals"]).exists():
            nv = A._decode_strip_vol(rig_dir / p["normals"], w, l, h)[..., :3].astype(np.float32) / 127.5 - 1.0
        else:
            nv = A.compute_normals(v)[..., :3].astype(np.float32) / 127.5 - 1.0
        if p.get("materials") and (rig_dir / p["materials"]).exists():
            mv = np.clip(np.rint(A._decode_strip_vol(rig_dir / p["materials"], w, l, h)[..., 0] / 85.0), 0, 3).astype(np.uint8)
        else:
            mv = np.zeros((h, l, w), dtype=np.uint8)
        if p.get("emissive") and (rig_dir / p["emissive"]).exists():
            ev = A._decode_strip_vol(rig_dir / p["emissive"], w, l, h)[..., 3] > 127
        else:
            ev = np.zeros((h, l, w), dtype=bool)
        # 阵营色掩码（team strip：0=非阵营色 1=BL 2=BL_L 3=BL_D；见 team_color.py）
        if p.get("team") and (rig_dir / p["team"]).exists():
            tv = A._decode_strip_vol(rig_dir / p["team"], w, l, h)[..., 0].astype(np.uint8)
        else:
            tv = np.zeros((h, l, w), dtype=np.uint8)
        vols[p["name"]] = {"occ": occ, "rgb": rgb, "norm": nv, "mat": mv, "emi": ev, "team": tv}
    return {"bounds": rig["bounds"], "center": np.asarray(rig["center"], dtype=np.float64), "parts": rig["parts"], "vols": vols}


def camera_extent(items, yaw_deg, pitch_deg):
    """相机正投影坐标下的包围盒 (minx, maxx, miny, maxy)，不含 S。"""
    pitch = math.radians(pitch_deg)
    squash, lift = math.sin(pitch), math.cos(pitch)
    R_cam = A._rot_axis("z", math.radians(yaw_deg))
    mnx = mny = 1e9
    mxx = mxy = -1e9
    for it in items:
        loaded = it["loaded"]
        center = loaded["center"]
        pos = np.asarray(it.get("pos", (0.0, 0.0, 0.0)), dtype=np.float64)
        Rz = A._rot_axis("z", math.radians(it.get("yaw_deg", 0.0)))
        xforms = A._compose_rig_transforms(loaded["parts"], center, angles_deg=it.get("angles"))
        for xf in xforms:
            p = xf["part"]
            w, l, h = float(p["w"]), float(p["l"]), float(p["h"])
            R = Rz @ xf["R"]
            b = Rz @ xf["base"] + pos
            for dx in (0.0, w):
                for dy in (0.0, l):
                    for dz in (0.0, h):
                        world = b + R @ np.array([dx, dy, dz])
                        wv = R_cam @ world
                        px, py = wv[0], wv[1] * squash - wv[2] * lift
                        mnx = min(mnx, px); mxx = max(mxx, px)
                        mny = min(mny, py); mxy = max(mxy, py)
    return mnx, mxx, mny, mxy


def render_scene(items, yaw_deg, pitch_deg, S, pad=24, fit=None, emi_gain=1.0, outline=True):
    """把若干 rig 渲染进同一张 RGBA。fit=(minx,maxx,miny,maxy) 固定画幅（用于动画序列），返回 (buf, mapper)。"""
    pitch = math.radians(pitch_deg)
    squash, lift = math.sin(pitch), math.cos(pitch)
    cos_e, sin_e = lift, squash
    R_cam = A._rot_axis("z", math.radians(yaw_deg))
    if fit is None:
        fit = camera_extent(items, yaw_deg, pitch_deg)
    minx, maxx, miny, maxy = fit
    aw = int(math.ceil((maxx - minx) * S)) + 2 * pad
    ah = int(math.ceil((maxy - miny) * S)) + 2 * pad
    cx = pad - S * minx
    cy = pad - S * miny

    buf = np.zeros((ah, aw, 4), dtype=np.uint8)
    zbuf = np.full((ah, aw), -1e9, dtype=np.float32)
    idbuf = np.zeros((ah, aw), dtype=np.int32)

    def mapper(p):
        w = R_cam @ np.asarray(p, dtype=np.float64)
        return (cx + S * w[0], cy + S * (w[1] * squash - w[2] * lift))

    lx_v, ly_v, lz_v = -0.52, -0.40, 0.75
    n = math.hypot(lx_v, ly_v, lz_v); lx_v, ly_v, lz_v = lx_v / n, ly_v / n, lz_v / n
    hx_v, hy_v, hz_v = lx_v, ly_v + cos_e, lz_v + sin_e
    n = math.hypot(hx_v, hy_v, hz_v); hx_v, hy_v, hz_v = hx_v / n, hy_v / n, hz_v / n

    def shade(rgb, nn, mat, emi, M):
        wnx = nn[:, 0] * M[0, 0] + nn[:, 1] * M[0, 1] + nn[:, 2] * M[0, 2]
        wny = nn[:, 0] * M[1, 0] + nn[:, 1] * M[1, 1] + nn[:, 2] * M[1, 2]
        wnz = nn[:, 0] * M[2, 0] + nn[:, 1] * M[2, 1] + nn[:, 2] * M[2, 2]
        ndl = np.clip(wnx * lx_v + wny * ly_v + wnz * lz_v, -1.0, 1.0)
        cel = np.where(ndl > 0.52, 1.14, np.where(ndl > 0.12, 1.02, np.where(ndl > -0.34, 0.87, 0.73)))
        ndh = np.clip(wnx * hx_v + wny * hy_v + wnz * hz_v, 0.0, 1.0)
        spec = np.where(mat == A.MAT_CHROME, np.where(ndh > 0.88, 52.0, np.where(ndh > 0.78, 22.0, 0.0)),
                        np.where(mat == A.MAT_GLASS, np.where(ndh > 0.88, 48.0, 0.0),
                                 np.where((mat == A.MAT_SATIN) & (ndh > 0.84), 16.0, 0.0)))
        lit = rgb.astype(np.float32) * cel[:, None] + spec[:, None]
        if emi.any():
            lit = np.where(emi[:, None], rgb.astype(np.float32) * (1.12 * emi_gain) + 16.0 * min(emi_gain, 1.5), lit)
        return np.clip(np.rint(lit), 0, 255).astype(np.uint8)

    for it_i, it in enumerate(items):
        loaded = it["loaded"]
        center = loaded["center"]
        pos = np.asarray(it.get("pos", (0.0, 0.0, 0.0)), dtype=np.float64)
        Rz = A._rot_axis("z", math.radians(it.get("yaw_deg", 0.0)))
        xforms = A._compose_rig_transforms(loaded["parts"], center, angles_deg=it.get("angles"))
        for xf in xforms:
            p = xf["part"]
            pv = loaded["vols"][p["name"]]
            w, l, h = int(p["w"]), int(p["l"]), int(p["h"])
            occ, rgb, norm, mat, emi = pv["occ"], pv["rgb"], pv["norm"], pv["mat"], pv["emi"]
            R = R_cam @ Rz @ xf["R"]
            b0 = S * (R_cam @ (Rz @ xf["base"] + pos))
            M = S * R
            pid = it_i * 32 + xf["partId"]
            det_xy = M[0, 0] * (M[1, 1] * squash - M[2, 1] * lift) - M[0, 1] * (M[1, 0] * squash - M[2, 0] * lift)
            det_xz = M[0, 0] * (M[1, 2] * squash - M[2, 2] * lift) - M[0, 2] * (M[1, 0] * squash - M[2, 0] * lift)
            det_yz = M[0, 1] * (M[1, 2] * squash - M[2, 2] * lift) - M[0, 2] * (M[1, 1] * squash - M[2, 1] * lift)
            use_xy = abs(det_xy) >= abs(det_xz) and abs(det_xy) >= abs(det_yz) and abs(det_xy) >= 0.14 * S * S
            use_xz = (not use_xy) and abs(det_xz) >= abs(det_yz) and abs(det_xz) >= 0.14 * S * S
            use_yz = (not use_xy) and (not use_xz) and abs(det_yz) >= 0.14 * S * S

            if use_xy:
                A11, A12 = M[0, 0], M[0, 1]
                A21, A22 = M[1, 0] * squash - M[2, 0] * lift, M[1, 1] * squash - M[2, 1] * lift
                inv_det = 1.0 / det_xy
                zf = 0.0
                while zf < h - 0.01:
                    z = min(h - 1, int(math.floor(zf)))
                    if occ[z].any():
                        wx0 = b0[0] + M[0, 2] * zf; wy0 = b0[1] + M[1, 2] * zf; wz0 = b0[2] + M[2, 2] * zf
                        sx0, sy0 = cx + wx0, cy + wy0 * squash - wz0 * lift
                        cxs = (sx0, sx0 + A11 * (w - 1), sx0 + A12 * (l - 1), sx0 + A11 * (w - 1) + A12 * (l - 1))
                        cys = (sy0, sy0 + A21 * (w - 1), sy0 + A22 * (l - 1), sy0 + A21 * (w - 1) + A22 * (l - 1))
                        x0 = max(1, int(math.floor(min(cxs)))); x1 = min(aw - 2, int(math.ceil(max(cxs))))
                        y0 = max(1, int(math.floor(min(cys)))); y1 = min(ah - 2, int(math.ceil(max(cys))))
                        if x0 <= x1 and y0 <= y1:
                            py_g, px_g = np.mgrid[y0:y1 + 1, x0:x1 + 1]
                            dx_g, dy_g = px_g - sx0, py_g - sy0
                            vx = np.rint((A22 * dx_g - A12 * dy_g) * inv_det).astype(np.int32)
                            vy = np.rint((-A21 * dx_g + A11 * dy_g) * inv_det).astype(np.int32)
                            inb = (vx >= 0) & (vx < w) & (vy >= 0) & (vy < l)
                            iy, ix = np.nonzero(inb)
                            if len(iy):
                                vx_i, vy_i = vx[iy, ix], vy[iy, ix]
                                hit = occ[z, vy_i, vx_i]
                                if hit.any():
                                    iy, ix, vx_i, vy_i = iy[hit], ix[hit], vx_i[hit], vy_i[hit]
                                    py_h, px_h = y0 + iy, x0 + ix
                                    wy_h = wy0 + M[1, 0] * vx_i + M[1, 1] * vy_i
                                    wz_h = wz0 + M[2, 0] * vx_i + M[2, 1] * vy_i
                                    depth = (wy_h * cos_e + wz_h * sin_e - (0.25 * S if (zf - z) > 0.25 else 0.0)).astype(np.float32)
                                    front = depth > zbuf[py_h, px_h]
                                    if front.any():
                                        py_f, px_f = py_h[front], px_h[front]
                                        vx_f, vy_f = vx_i[front], vy_i[front]
                                        zbuf[py_f, px_f] = depth[front]
                                        buf[py_f, px_f, :3] = shade(rgb[z, vy_f, vx_f], norm[z, vy_f, vx_f], mat[z, vy_f, vx_f], emi[z, vy_f, vx_f], M)
                                        buf[py_f, px_f, 3] = 255
                                        idbuf[py_f, px_f] = pid
                    zf += 0.5
            elif use_xz:
                A11, A12 = M[0, 0], M[0, 2]
                A21, A22 = M[1, 0] * squash - M[2, 0] * lift, M[1, 2] * squash - M[2, 2] * lift
                inv_det = 1.0 / det_xz
                yf = 0.0
                while yf < l - 0.01:
                    y = min(l - 1, int(math.floor(yf)))
                    if occ[:, y, :].any():
                        wx0 = b0[0] + M[0, 1] * yf; wy0 = b0[1] + M[1, 1] * yf; wz0 = b0[2] + M[2, 1] * yf
                        sx0, sy0 = cx + wx0, cy + wy0 * squash - wz0 * lift
                        cxs = (sx0, sx0 + A11 * (w - 1), sx0 + A12 * (h - 1), sx0 + A11 * (w - 1) + A12 * (h - 1))
                        cys = (sy0, sy0 + A21 * (w - 1), sy0 + A22 * (h - 1), sy0 + A21 * (w - 1) + A22 * (h - 1))
                        x0, x1 = max(1, int(math.floor(min(cxs)))), min(aw - 2, int(math.ceil(max(cxs))))
                        y0, y1 = max(1, int(math.floor(min(cys)))), min(ah - 2, int(math.ceil(max(cys))))
                        if x0 <= x1 and y0 <= y1:
                            py_g, px_g = np.mgrid[y0:y1 + 1, x0:x1 + 1]
                            dx_g, dy_g = px_g - sx0, py_g - sy0
                            vx = np.rint((A22 * dx_g - A12 * dy_g) * inv_det).astype(np.int32)
                            vz = np.rint((-A21 * dx_g + A11 * dy_g) * inv_det).astype(np.int32)
                            inb = (vx >= 0) & (vx < w) & (vz >= 0) & (vz < h)
                            iy, ix = np.nonzero(inb)
                            if len(iy):
                                vx_i, vz_i = vx[iy, ix], vz[iy, ix]
                                hit = occ[vz_i, y, vx_i]
                                if hit.any():
                                    iy, ix, vx_i, vz_i = iy[hit], ix[hit], vx_i[hit], vz_i[hit]
                                    py_h, px_h = y0 + iy, x0 + ix
                                    wy_h = wy0 + M[1, 0] * vx_i + M[1, 2] * vz_i
                                    wz_h = wz0 + M[2, 0] * vx_i + M[2, 2] * vz_i
                                    depth = (wy_h * cos_e + wz_h * sin_e).astype(np.float32)
                                    front = depth > zbuf[py_h, px_h]
                                    if front.any():
                                        py_f, px_f = py_h[front], px_h[front]
                                        vx_f, vz_f = vx_i[front], vz_i[front]
                                        zbuf[py_f, px_f] = depth[front]
                                        buf[py_f, px_f, :3] = shade(rgb[vz_f, y, vx_f], norm[vz_f, y, vx_f], mat[vz_f, y, vx_f], emi[vz_f, y, vx_f], M); buf[py_f, px_f, 3] = 255
                                        idbuf[py_f, px_f] = pid
                    yf += 0.5
            elif use_yz:
                A11, A12 = M[0, 1], M[0, 2]
                A21, A22 = M[1, 1] * squash - M[2, 1] * lift, M[1, 2] * squash - M[2, 2] * lift
                inv_det = 1.0 / det_yz
                xf_i = 0.0
                while xf_i < w - 0.01:
                    x = min(w - 1, int(math.floor(xf_i)))
                    if occ[:, :, x].any():
                        wx0 = b0[0] + M[0, 0] * xf_i; wy0 = b0[1] + M[1, 0] * xf_i; wz0 = b0[2] + M[2, 0] * xf_i
                        sx0, sy0 = cx + wx0, cy + wy0 * squash - wz0 * lift
                        cxs = (sx0, sx0 + A11 * (l - 1), sx0 + A12 * (h - 1), sx0 + A11 * (l - 1) + A12 * (h - 1))
                        cys = (sy0, sy0 + A21 * (l - 1), sy0 + A22 * (h - 1), sy0 + A21 * (l - 1) + A22 * (h - 1))
                        x0, x1 = max(1, int(math.floor(min(cxs)))), min(aw - 2, int(math.ceil(max(cxs))))
                        y0, y1 = max(1, int(math.floor(min(cys)))), min(ah - 2, int(math.ceil(max(cys))))
                        if x0 <= x1 and y0 <= y1:
                            py_g, px_g = np.mgrid[y0:y1 + 1, x0:x1 + 1]
                            dx_g, dy_g = px_g - sx0, py_g - sy0
                            vy = np.rint((A22 * dx_g - A12 * dy_g) * inv_det).astype(np.int32)
                            vz = np.rint((-A21 * dx_g + A11 * dy_g) * inv_det).astype(np.int32)
                            inb = (vy >= 0) & (vy < l) & (vz >= 0) & (vz < h)
                            iy, ix = np.nonzero(inb)
                            if len(iy):
                                vy_i, vz_i = vy[iy, ix], vz[iy, ix]
                                hit = occ[vz_i, vy_i, x]
                                if hit.any():
                                    iy, ix, vy_i, vz_i = iy[hit], ix[hit], vy_i[hit], vz_i[hit]
                                    py_h, px_h = y0 + iy, x0 + ix
                                    wy_h = wy0 + M[1, 1] * vy_i + M[1, 2] * vz_i
                                    wz_h = wz0 + M[2, 1] * vy_i + M[2, 2] * vz_i
                                    depth = (wy_h * cos_e + wz_h * sin_e).astype(np.float32)
                                    front = depth > zbuf[py_h, px_h]
                                    if front.any():
                                        py_f, px_f = py_h[front], px_h[front]
                                        vy_f, vz_f = vy_i[front], vz_i[front]
                                        zbuf[py_f, px_f] = depth[front]
                                        buf[py_f, px_f, :3] = shade(rgb[vz_f, vy_f, x], norm[vz_f, vy_f, x], mat[vz_f, vy_f, x], emi[vz_f, vy_f, x], M); buf[py_f, px_f, 3] = 255
                                        idbuf[py_f, px_f] = pid
                    xf_i += 0.5

    solid = idbuf > 0
    if not solid.any():
        return buf, mapper
    pad_s = np.pad(solid, 1)
    ring = ~solid & (pad_s[:-2, 1:-1] | pad_s[2:, 1:-1] | pad_s[1:-1, :-2] | pad_s[1:-1, 2:])
    buf[ring, :3] = OUT_INK; buf[ring, 3] = 255
    # 部件接缝暗线（同 compose_on_plate）
    cr = (idbuf[:, :-1] > 0) & (idbuf[:, 1:] > 0) & (idbuf[:, :-1] != idbuf[:, 1:]) & ((zbuf[:, :-1] - zbuf[:, 1:]) > 3.5 * S)
    cb = (idbuf[:-1, :] > 0) & (idbuf[1:, :] > 0) & (idbuf[:-1, :] != idbuf[1:, :]) & ((zbuf[:-1, :] - zbuf[1:, :]) > 3.5 * S)
    buf[:, :-1][cr, :3] = (20, 22, 30)
    buf[:-1, :][cb, :3] = (20, 22, 30)
    return buf, mapper


def add_shadow(buf: np.ndarray, mapper, center3, a, b, angle_px=0.0, alpha=110, sigma=6.0):
    """在 RGBA 缓冲上叠柔和椭圆接触阴影：center3 世界坐标 → 屏幕像素；a/b 为屏幕像素半轴。"""
    import cv2
    ah, aw = buf.shape[:2]
    cx_, cy_ = mapper(center3)
    yy, xx = np.mgrid[0:ah, 0:aw].astype(np.float32)
    dx, dy = xx - cx_, yy - cy_
    c, sn = math.cos(math.radians(angle_px)), math.sin(math.radians(angle_px))
    u = dx * c + dy * sn
    v = -dx * sn + dy * c
    m = (((u / a) ** 2 + (v / b) ** 2) <= 1.0).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), sigma) * alpha
    m = np.clip(m, 0, 255).astype(np.uint8)
    sh = np.zeros((ah, aw, 4), dtype=np.uint8)
    sh[..., 0], sh[..., 1], sh[..., 2] = 4, 6, 12
    sh[..., 3] = m
    base = Image.fromarray(buf, "RGBA")
    base.alpha_composite(Image.fromarray(sh, "RGBA"))
    buf[:] = np.array(base)
    return buf