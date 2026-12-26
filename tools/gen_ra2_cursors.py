#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 RA2（红色警戒2）风格像素光标 32x32 PNG 集 + 元数据 JSON + 预览拼图。

产出：
  build/units_game/cursors/cur_<name>.png     单光标（透明底，32x32）
  build/units_game/cursors/cursors_meta.json  [{name, hotspot:[x,y], data_uri, png}]
  shots/cursor_sheet_ra2.png                  预览拼图（4x 放大 + 名称 + 热点十字）
风格：琥珀金主体 + 深棕描边 + 自动倒角高光/暗部；按用途换强调色
  （绿=可选/放置，红=不可放置/拆除，白=框选准星，蓝=边缘滚屏）。
"""
import base64
import io
import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "units_game" / "cursors"
SHOTS = ROOT / "shots"
OUT.mkdir(parents=True, exist_ok=True)
SHOTS.mkdir(exist_ok=True)

N = 32
OUT_C = (22, 14, 5, 255)
GOLD_HI = (255, 240, 156, 255)
GOLD = (245, 190, 46, 255)
GOLD_D = (176, 108, 16, 255)
INK = (34, 22, 10, 255)
WHITE = (250, 248, 236, 255)

ACC = {
    "green": ((116, 240, 98, 255), (164, 255, 148, 255), (32, 118, 40, 255)),
    "red": ((255, 86, 62, 255), (255, 150, 116, 255), (146, 26, 14, 255)),
    "cyan": ((92, 224, 255, 255), (176, 244, 255, 255), (18, 104, 140, 255)),
}
# 画布标签码：0 空 1 GOLD 2 GOLD_HI 3 GOLD_D 4 ACC 5 ACC_D 6 WHITE 7 ACC_HI 8 描边 9 INK
PAL = {
    1: GOLD, 2: GOLD_HI, 3: GOLD_D, 6: WHITE, 8: OUT_C, 9: INK,
}


class Canvas:
    def __init__(self, accent="green"):
        self.a = ACC[accent]
        self.px = [[0] * N for _ in range(N)]

    def put(self, x, y, v, over=True):
        if 0 <= x < N and 0 <= y < N and (over or self.px[y][x] == 0):
            self.px[y][x] = v

    def poly(self, pts, v):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys)) - 1), min(N, int(max(ys)) + 2)):
            for x in range(max(0, int(min(xs)) - 1), min(N, int(max(xs)) + 2)):
                px, py = x + 0.5, y + 0.5
                inside = False
                j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]; xj, yj = pts[j]
                    if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
                        inside = not inside
                    j = i
                if inside:
                    self.put(x, y, v)

    def rect(self, x0, y0, x1, y1, v):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], v)

    def circle(self, cx, cy, r, v):
        for y in range(N):
            for x in range(N):
                if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                    self.px[y][x] = v

    def ring(self, cx, cy, r0, r1, v):
        for y in range(N):
            for x in range(N):
                d = (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2
                if r0 * r0 <= d <= r1 * r1:
                    self.px[y][x] = v

    def line(self, x0, y0, x1, y1, w, v):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy + 1e-12
        for y in range(N):
            for x in range(N):
                px, py = x + 0.5, y + 0.5
                t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
                ddx, ddy = px - (x0 + t * dx), py - (y0 + t * dy)
                if ddx * ddx + ddy * ddy <= (w * 0.5) ** 2:
                    self.px[y][x] = v

    def rotate_frame(self, cx, cy, ang_deg):
        """返回局部(u,v) -> 全局像素中心的映射。"""
        import math
        c, s = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
        return lambda px, py: ((px - cx) * c + (py - cy) * s, -(px - cx) * s + (py - cy) * c)

    def arrow_dir(self, cx, cy, ang_deg, r_tail, r_head, r_tip, half_s, half_h):
        """在局部坐标 (u 指向 ang 方向) 画一支粗箭头。ang: 0=右(E) 45=右下(SE) ..."""
        inv = self.rotate_frame(cx, cy, ang_deg)
        for y in range(N):
            for x in range(N):
                u, v = inv(x + 0.5, y + 0.5)
                inside = False
                if r_tail <= u <= r_head and abs(v) <= half_s:
                    inside = True
                elif r_head < u <= r_tip and abs(v) <= half_h * (r_tip - u) / (r_tip - r_head):
                    inside = True
                if inside:
                    self.px[y][x] = 1

    def finish(self):
        p = [row[:] for row in self.px]
        acc, acc_hi, acc_d = self.a
        # 1) 自动倒角：金色 / 强调色 的上·左边缘提亮，下·右边缘压暗
        for y in range(N):
            for x in range(N):
                c = p[y][x]
                if c not in (1, 4):
                    continue
                up = p[y - 1][x] if y > 0 else 0
                lf = p[y][x - 1] if x > 0 else 0
                dn = p[y + 1][x] if y < N - 1 else 0
                rt = p[y][x + 1] if x < N - 1 else 0
                if up in (0, 8, 9) or lf in (0, 8, 9):
                    p[y][x] = 2 if c == 1 else 7
                elif dn in (0, 8, 9) or rt in (0, 8, 9):
                    p[y][x] = 3 if c == 1 else 5
        # 2) 描边：空白像素满足「有正交邻居」或「≥2 个斜向邻居」→ 深棕描边
        out = [[0] * N for _ in range(N)]
        for y in range(N):
            for x in range(N):
                c = p[y][x]
                if c:
                    out[y][x] = c
                    continue
                orth = 0; diag = 0
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= x + dx < N and 0 <= y + dy < N and p[y + dy][x + dx]:
                        orth += 1
                for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                    if 0 <= x + dx < N and 0 <= y + dy < N and p[y + dy][x + dx]:
                        diag += 1
                if orth or diag >= 2:
                    out[y][x] = 8
        im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        for y in range(N):
            for x in range(N):
                c = out[y][x]
                if not c:
                    continue
                if c == 4:
                    im.putpixel((x, y), acc)
                elif c == 5:
                    im.putpixel((x, y), acc_d)
                elif c == 7:
                    im.putpixel((x, y), acc_hi)
                else:
                    im.putpixel((x, y), PAL[c])
        return im


# ---------------------------------------------------------------- 光标造型
def make_default():
    c = Canvas()
    c.poly([(2, 2), (2, 21.5), (7.6, 16.6), (11.6, 26.2), (16.2, 24.4), (12.3, 15.2), (20.4, 15.2)], 1)
    return c.finish()


def make_select():
    c = Canvas("green")
    c.poly([(2, 2), (2, 19.5), (6.6, 15.4), (10.0, 23.0), (13.6, 21.4), (10.4, 14.2), (16.6, 14.2)], 1)
    # 绿色四角括号框 (17..28)
    for (ox, oy, sx, sy) in ((17, 17, 1, 1), (28, 17, -1, 1), (17, 28, 1, -1), (28, 28, -1, -1)):
        c.rect(min(ox, ox + sx * 4.4), min(oy, oy + sy * 2.0), max(ox, ox + sx * 4.4), max(oy, oy + sy * 2.0), 4)
        c.rect(min(ox, ox + sx * 2.0), min(oy, oy + sy * 4.4), max(ox, ox + sx * 2.0), max(oy, oy + sy * 4.4), 4)
    c.circle(23.2, 23.2, 1.6, 4)
    return c.finish()


def make_pan():
    c = Canvas("cyan")
    for ang in (0, 90, 180, 270):
        c.arrow_dir(16, 16, ang, 5.0, 9.4, 15.4, 2.3, 5.8)
    c.rect(12.4, 12.4, 19.6, 19.6, 9)
    c.rect(14.2, 14.2, 17.8, 17.8, 7)
    return c.finish()


def make_edge(ang):
    c = Canvas("cyan")
    c.arrow_dir(16, 16, ang, -13.4, 6.0, 15.4, 2.5, 7.4)
    return c.finish()


def make_place(bad=False):
    c = Canvas("red" if bad else "green")
    ac = 4
    for (ox, oy, sx, sy) in ((3.5, 3.5, 1, 1), (28.5, 3.5, -1, 1), (3.5, 28.5, 1, -1), (28.5, 28.5, -1, -1)):
        c.rect(min(ox, ox + sx * 8.5), min(oy, oy + sy * 2.8), max(ox, ox + sx * 8.5), max(oy, oy + sy * 2.8), ac)
        c.rect(min(ox, ox + sx * 2.8), min(oy, oy + sy * 8.5), max(ox, ox + sx * 2.8), max(oy, oy + sy * 8.5), ac)
    if bad:
        c.line(10.0, 10.0, 22.0, 22.0, 3.0, 1)
        c.line(22.0, 10.0, 10.0, 22.0, 3.0, 1)
    else:
        c.rect(13.2, 8.0, 18.8, 24.0, 1)
        c.rect(8.0, 13.2, 24.0, 18.8, 1)
        c.rect(14.8, 14.8, 17.2, 17.2, 6)
    return c.finish()


def make_demolish():
    c = Canvas("red")
    c.ring(16, 16, 8.6, 12.2, 4)
    c.line(11.2, 11.2, 20.8, 20.8, 2.8, 1)
    c.line(20.8, 11.2, 11.2, 20.8, 2.8, 1)
    c.circle(16, 16, 1.8, 6)
    return c.finish()


def make_area():
    c = Canvas("green")
    for (a, b) in ((4, 9), (13.5, 18.5), (23, 28)):
        c.rect(a, 4.2, b, 6.0, 1)
        c.rect(a, 26.0, b, 27.8, 1)
        c.rect(4.2, a, 6.0, b, 1)
        c.rect(26.0, a, 27.8, b, 1)
    c.line(16, 10.5, 16, 21.5, 1.4, 6)
    c.line(10.5, 16, 21.5, 16, 1.4, 6)
    return c.finish()


def make_link():
    c = Canvas()
    c.rect(13.0, 2.0, 17.0, 17.0, 1)                 # 食指
    c.circle(16.0, 16.0, 6.2, 1)                     # 掌根
    c.circle(19.4, 15.6, 2.6, 1)                     # 中指节
    c.circle(21.8, 17.2, 2.6, 1)
    c.circle(19.2, 19.6, 2.7, 1)
    c.circle(21.6, 20.6, 2.7, 1)
    c.circle(19.6, 23.2, 2.7, 1)
    c.rect(11.4, 17.0, 22.6, 26.4, 1)
    c.line(12.6, 17.4, 7.6, 13.6, 3.6, 1)            # 拇指
    return c.finish()


def make_wait():
    c = Canvas("cyan")
    c.rect(7.0, 3.5, 25.0, 6.4, 1)
    c.rect(7.0, 25.6, 25.0, 28.5, 1)
    # 上下三角玻璃
    c.poly([(9.6, 6.4), (22.4, 6.4), (16, 15.6)], 6)
    c.poly([(9.6, 25.6), (22.4, 25.6), (16, 16.6)], 6)
    c.poly([(12.4, 25.0), (19.6, 25.0), (16, 20.0)], 1)   # 落砂
    return c.finish()


def make_deploy():
    """v3.20：部署光标（选中可部署单位悬停自身时）—— 金色向下箭头落入绿色托底（卸货 / 展开到位）"""
    c = Canvas("green")
    c.rect(13.4, 3.0, 18.6, 16.5, 1)                    # 箭杆
    c.poly([(7.6, 14.6), (24.4, 14.6), (16.0, 25.4)], 1)  # 箭头
    c.rect(4.0, 26.2, 28.0, 28.6, 4)                    # 托底
    c.rect(3.2, 22.6, 5.6, 28.6, 4)                     # 左翼括
    c.rect(26.4, 22.6, 28.8, 28.6, 4)                   # 右翼括
    return c.finish()


SPECS = [
    ("default", (2, 2), make_default),
    ("select", (2, 2), make_select),
    ("pan", (16, 16), make_pan),
    ("edge-e", (16, 16), lambda: make_edge(0)),
    ("edge-se", (16, 16), lambda: make_edge(45)),
    ("edge-s", (16, 16), lambda: make_edge(90)),
    ("edge-sw", (16, 16), lambda: make_edge(135)),
    ("edge-w", (16, 16), lambda: make_edge(180)),
    ("edge-nw", (16, 16), lambda: make_edge(225)),
    ("edge-n", (16, 16), lambda: make_edge(270)),
    ("edge-ne", (16, 16), lambda: make_edge(315)),
    ("place", (16, 16), lambda: make_place(False)),
    ("place-bad", (16, 16), lambda: make_place(True)),
    ("demolish", (16, 16), make_demolish),
    ("area", (16, 16), make_area),
    ("link", (15, 2), make_link),
    ("wait", (16, 16), make_wait),
    ("deploy", (16, 16), make_deploy),          # v3.20：部署光标
]

# 图上标注（中文名/用途）
LABELS = {
    "default": "默认 · 普通箭头", "select": "悬停可选单位/建筑", "pan": "右键长按/拖拽 · 平移视图",
    "edge-n": "边缘滚屏 北", "edge-ne": "边缘滚屏 东北", "edge-e": "边缘滚屏 东", "edge-se": "边缘滚屏 东南",
    "edge-s": "边缘滚屏 南", "edge-sw": "边缘滚屏 西南", "edge-w": "边缘滚屏 西", "edge-nw": "边缘滚屏 西北",
    "place": "建造放置 · 可放", "place-bad": "建造放置 · 不可放", "demolish": "拆除模式",
    "area": "左键框选 · 拖拽中", "link": "UI 按钮 · 手型", "wait": "等待（预留）",
    "deploy": "部署（D）· 选中可部署单位悬停自身 / 再点自身",
}


def main():
    metas = []
    imgs = {}
    for name, hot, fn in SPECS:
        im = fn()
        p = OUT / ("cur_%s.png" % name)
        im.save(p)
        buf = io.BytesIO(); im.save(buf, "PNG")
        uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        metas.append({"name": name, "hotspot": list(hot), "data_uri": uri, "png": p.name})
        imgs[name] = im
    (OUT / "cursors_meta.json").write_text(json.dumps(metas, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- 预览拼图：深色 RA2 侧栏底 + 浅底各一块 ----------
    S = 3
    cols = 6
    cell_w, cell_h = 150, 172
    rows = (len(SPECS) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell_w + 20, rows * cell_h + 76), (26, 32, 38, 255))
    dr = ImageDraw.Draw(sheet)
    dr.rectangle([0, 0, sheet.width, 46], fill=(14, 24, 34, 255))
    dr.text((16, 8), "TACTICAL GRID // RA2-STYLE CURSORS  (32x32, 3x zoom, hotspot = red dot)", fill=(255, 214, 92, 255))
    dr.text((16, 26), "gold body + dark outline | green=select/place-ok  red=bad/demolish  cyan=pan/edge-scroll  white=area", fill=(150, 200, 215, 255))
    for i, (name, hot, _fn) in enumerate(SPECS):
        cx = 10 + (i % cols) * cell_w
        cy = 56 + (i // cols) * cell_h
        dr.rectangle([cx, cy, cx + cell_w - 8, cy + cell_h - 8], fill=(18, 28, 38, 255), outline=(48, 78, 96, 255))
        # 棋盘浅底区域（让描边可见）
        dr.rectangle([cx + 12, cy + 8, cx + 12 + 32 * S, cy + 8 + 32 * S], fill=(118, 132, 120, 255), outline=(40, 60, 70, 255))
        big = imgs[name].resize((32 * S, 32 * S), Image.NEAREST)
        sheet.alpha_composite(big, (cx + 12, cy + 8))
        hx = cx + 12 + int(hot[0] * S + S * 0.5); hy = cy + 8 + int(hot[1] * S + S * 0.5)
        dr.ellipse([hx - 3, hy - 3, hx + 3, hy + 3], fill=(255, 40, 40, 255), outline=(255, 255, 255, 255))
        dr.text((cx + 12, cy + 112), name, fill=(255, 214, 92, 255))
        dr.text((cx + 12, cy + 130), "hot %d,%d" % (hot[0], hot[1]), fill=(130, 170, 185, 255))
    sheet.convert("RGB").save(SHOTS / "cursor_sheet_ra2.png")
    print("cursors:", len(metas), "sizes:", [imgs[n].getbbox() for n, _, _ in SPECS][:3])
    print("meta:", OUT / "cursors_meta.json", "sheet:", SHOTS / "cursor_sheet_ra2.png")


if __name__ == "__main__":
    main()