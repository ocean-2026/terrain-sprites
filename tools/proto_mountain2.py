# -*- coding: utf-8 -*-
"""手绘分面像素山体原型"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_terrain_atlas as G

W, H, CELL_W, CELL_H, DY0 = G.W, G.H, G.CELL_W, G.CELL_H, G.DY0

# 山体调色板（左亮右暗）
PAL = {
    "mid":   "#5c636d",
    "light": "#7b838e",
    "hi":    "#9aa2ad",
    "hi2":   "#bcc4ce",
    "dark":  "#454b54",
    "dark2": "#32373e",
    "deep":  "#24282e",
    "line":  "#1c2026",
    "snow":  "#eef4f8",
    "snow2": "#c9d6e0",
    "snow3": "#98acbd",
}
P = {k: G.C(v) for k, v in PAL.items()}


def draw_poly(im, pts, col, outline=None):
    d = ImageDraw.Draw(im)
    d.polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=col + (255,), outline=outline)


def make_mountain(seed=520, variant=0):
    # 底层：压暗的碎石地
    cv = G.new_canvas()
    gp = G.rock_topdown(seed + 900).astype(np.int16)
    gp = (gp * 0.78 + np.array(G.C("#2c3037"), np.int16) * 0.22).astype(np.uint8)
    G.warp(gp, cv)
    im = Image.fromarray(cv, "RGBA")
    d = ImageDraw.Draw(im)

    if variant == 2:   # 双峰
        outline = [(2, 80), (8, 74), (12, 68), (16, 58), (20, 49), (23, 46), (27, 52), (31, 58),
                   (33, 60), (37, 53), (41, 48), (44, 45), (47, 52), (51, 60), (56, 68), (60, 74),
                   (63, 80), (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    elif variant == 1: # 雪峰
        outline = [(2, 80), (9, 72), (14, 63), (18, 54), (23, 46), (27, 40), (30, 42), (33, 48),
                   (37, 52), (41, 55), (45, 54), (49, 61), (53, 67), (58, 74), (63, 80),
                   (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    else:
        outline = [(2, 80), (9, 73), (14, 65), (19, 56), (24, 48), (28, 43), (31, 47), (35, 52),
                   (41, 56), (45, 54), (49, 60), (53, 67), (58, 74), (63, 80),
                   (56, 83), (48, 87), (40, 91), (32, 95), (24, 91), (16, 87), (8, 83)]
    draw_poly(im, outline, P["mid"])

    if variant == 2:
        # 双峰：左峰(23,46) 右峰(44,45)，鞍部 (33,60)
        # 左峰亮面（左）
        draw_poly(im, [(2,80),(8,74),(12,68),(16,58),(20,49),(23,46),(29,56),(27,72),(29,90),(24,91),(16,87),(8,83)], P["light"])
        draw_poly(im, [(16,58),(20,49),(23,46),(25,52),(21,60),(17,64)], P["hi"])
        draw_poly(im, [(20,49),(23,46),(24,50),(22,55)], P["hi2"])
        # 中鞍暗部
        draw_poly(im, [(23,46),(29,56),(33,60),(31,72),(33,92),(32,95),(29,90),(27,72),(29,56)], P["dark"])
        # 右峰亮面（左半）
        draw_poly(im, [(33,60),(37,53),(41,48),(44,45),(45,52),(41,60),(38,68),(35,74),(34,86)], P["light"])
        draw_poly(im, [(37,53),(41,48),(44,45),(44,49),(40,55),(38,58)], P["hi"])
        draw_poly(im, [(41,48),(44,45),(44,48),(42,51)], P["hi2"])
        # 右峰暗面（右）
        draw_poly(im, [(44,45),(47,52),(51,60),(56,68),(60,74),(63,80),(56,83),(48,87),(40,91),(34,90),(35,74),(38,68),(41,60),(45,52)], P["dark"])
        draw_poly(im, [(47,52),(51,60),(56,68),(60,74),(63,80),(56,83),(48,87),(46,78),(44,68),(46,60),(49,60)], P["dark2"])
        draw_poly(im, [(51,60),(56,68),(60,74),(63,80),(56,83),(54,76),(51,68)], P["deep"])
        ridge_left = [(23,46),(24,54),(23,64),(24,76),(22,86)]
        ridge_right = [(44,45),(45,54),(43,64),(42,76),(40,86)]
    else:
        apex = (28, 43) if variant == 0 else (27, 40)
        r2 = (45, 54)
        # 主山脊线由顶点向下延伸到底部
        ridge = [apex, (28.5, 52), (27, 62), (28.5, 72), (26, 82), (28, 90)]
        # ---- 右侧暗面 ----
        if variant == 0:
            right_poly = [apex, (31,47), (35,52), (41,56), (45,54), (49,60), (53,67), (58,74), (63,80),
                          (56,83), (48,87), (40,91), (32,95), (28,90), (26,82), (28.5,72), (27,62), (28.5,52)]
        else:
            right_poly = [apex, (30,42), (33,48), (37,52), (41,55), (45,54), (49,61), (53,67), (58,74), (63,80),
                          (56,83), (48,87), (40,91), (32,95), (28,90), (26,82), (28.5,72), (27,62), (28.5,52)]
        draw_poly(im, right_poly, P["dark"])
        # 右侧次峰受光小面
        draw_poly(im, [(45,54),(41,56),(40,62),(43,60),(47,60)], P["mid"])
        # 右外缘深阴影
        if variant == 0:
            draw_poly(im, [(45,54),(49,60),(53,67),(58,74),(63,80),(56,83),(48,87),(45,80),(43,70),(45,62),(48,58)], P["dark2"])
            draw_poly(im, [(49,60),(53,67),(58,74),(63,80),(56,83),(53,76),(50,68)], P["deep"])
        else:
            draw_poly(im, [(45,54),(49,61),(53,67),(58,74),(63,80),(56,83),(48,87),(45,80),(43,70),(45,62),(48,58)], P["dark2"])
            draw_poly(im, [(49,61),(53,67),(58,74),(63,80),(56,83),(53,76),(50,68)], P["deep"])

        # ---- 左侧受光面 ----
        if variant == 0:
            left_poly = [(2,80),(9,73),(14,65),(19,56),(24,48),apex,(28.5,52),(27,62),(28.5,72),(26,82),(28,90),(24,91),(16,87),(8,83)]
        else:
            left_poly = [(2,80),(9,72),(14,63),(18,54),(23,46),apex,(28.5,52),(27,62),(28.5,72),(26,82),(28,90),(24,91),(16,87),(8,83)]
        draw_poly(im, left_poly, P["light"])
        # 左面高光区（靠近山脊/高处）
        if variant == 0:
            draw_poly(im, [(19,56),(24,48),apex,(25,52),(22,58),(18,64),(14,65)], P["hi"])
            draw_poly(im, [apex,(25,52),(26,48),(24,49)], P["hi2"])
            draw_poly(im, [(24,48),(27,44),(26,50),(23,52)], P["hi2"])
        else:
            draw_poly(im, [(18,54),(23,46),apex,(25,52),(22,58),(18,64),(14,63)], P["hi"])
            draw_poly(im, [apex,(25,52),(26,46),(24,46)], P["hi2"])
            draw_poly(im, [(23,46),(26,42),(25,49),(22,50)], P["hi2"])
        # 左下坡面折角次级暗面（增加立体感）
        draw_poly(im, [(9,73),(14,65),(18,66),(16,74),(12,80),(8,83),(2,80)], P["mid"])
        draw_poly(im, [(24,48),(25,60),(23,72),(22,82),(18,82),(20,70),(20,60)], P["mid"])

        # 山脊高光线（亮侧 1px）
        for i in range(len(ridge) - 1):
            d.line([ridge[i], ridge[i + 1]], fill=P["hi2"] + (255,), width=1)
        # 右侧山脊暗线
        d.line([apex, (30, 48), (30, 56), (29, 64)], fill=P["deep"] + (255,), width=1)

        # ---- 雪顶 ----
        if variant == 1:
            snow_pts = [(27, 40), (30, 42), (33, 48), (31, 52), (29, 48), (27, 54), (24, 50), (22, 55), (19, 58), (20, 52), (23, 46)]
            draw_poly(im, snow_pts, P["snow"])
            # 雪影（山脊右侧）
            draw_poly(im, [(27, 40), (30, 42), (33, 48), (31, 52), (29, 48), (27, 54), (26, 50), (26, 44)], P["snow2"])
            draw_poly(im, [(28, 42), (30, 42), (33, 48), (31, 52), (29, 48), (28, 45)], P["snow3"])
            # 次峰雪
            draw_poly(im, [(45, 54), (43, 57), (42, 60), (45, 58), (47, 60)], P["snow2"])
            draw_poly(im, [(45, 54), (47, 60), (48, 57)], P["snow3"])

    return cv_after_details(im, seed, variant)


def cv_after_details(im, seed, variant):
    """裂缝/岩层/山脚碎石细节（像素级）。"""
    arr = np.array(im)
    rng = np.random.default_rng(seed + 17)

    def put(x, y, col, only_opaque=True):
        if 0 <= x < CELL_W and 0 <= y < CELL_H:
            if only_opaque and arr[y, x, 3] == 0:
                return
            arr[y, x, :3] = col
            arr[y, x, 3] = 255

    # 右暗面：斜向岩层暗纹 + 少量碎石
    faces = {
        0: {"dark": [(34, 56, 8), (48, 68, 9), (40, 78, 8), (52, 78, 6), (30, 66, 6), (36, 86, 7)],
            "light": [(10, 76, 6), (16, 70, 6), (22, 62, 5), (12, 82, 5), (20, 78, 5)]},
        1: {"dark": [(33, 56, 8), (48, 68, 9), (40, 78, 8), (52, 78, 6), (30, 66, 6), (36, 86, 7)],
            "light": [(10, 76, 6), (15, 68, 6), (21, 60, 5), (11, 82, 5), (18, 78, 5)]},
        2: {"dark": [(38, 62, 7), (46, 62, 8), (50, 70, 8), (40, 78, 8), (52, 78, 6), (30, 62, 6), (35, 84, 7), (46, 84, 6)],
            "light": [(10, 76, 6), (15, 68, 6), (20, 58, 5), (11, 82, 5), (20, 78, 5), (36, 62, 5)]},
    }[variant]
    for (x, y, n) in faces["dark"]:
        cx, cy = x, y
        for i in range(n):
            put(cx, cy, P["deep"])
            if rng.random() < 0.6:
                cx += 1
            cy += 1
            if i % 2 == 0 and rng.random() < 0.5:
                put(cx + 1, cy, P["dark2"])
    for (x, y, n) in faces["light"]:
        cx, cy = x, y
        col = P["hi"] if rng.random() < 0.6 else P["mid"]
        for i in range(n):
            if rng.random() < 0.75:
                put(cx, cy, col)
            cx += 1 if rng.random() < 0.5 else 0
            cy += 1
    # 山脚散石（压在菱形内的地面区域）
    bedrock = [(6, 82), (10, 86), (14, 84), (52, 86), (57, 82), (46, 90), (20, 90), (38, 93)]
    for i, (x, y) in enumerate(bedrock[: 4 + variant]):
        if G.CELL_MASK[y, x] and arr[y, x, 3] == 0:
            arr[y, x, :3] = P["hi"]
            arr[y, x + 1, :3] = P["mid"]
            arr[min(95, y + 1), x, :3] = P["dark2"]
            arr[y, x, 3] = 255; arr[y, x + 1, 3] = 255; arr[min(95, y + 1), x, 3] = 255
    return arr


if __name__ == "__main__":
    outs = [make_mountain(s, v) for v, s in ((0, 520), (1, 560), (2, 580))]
    # 单张放大 + 拼到草地上看效果
    sheet = np.zeros((CELL_H * 2, CELL_W * 4, 4), np.uint8)
    # 上排：三座山放大对照
    for i, cv in enumerate(outs):
        sheet[0:CELL_H, i * CELL_W:(i + 1) * CELL_W] = cv
    # 下排：草地背景拼 3 座山
    grass = G.make_grass(101)
    for i in range(4):
        sheet[CELL_H:CELL_H * 2, i * CELL_W:(i + 1) * CELL_W] = grass
    # 在 (i,j) 位置叠山：简易直接贴（cell 内山体不含地面透明，这里直接覆盖）
    for i, cv in enumerate(outs):
        x0 = (i + 1) * CELL_W
        sheet[CELL_H:CELL_H * 2, x0 - CELL_W // 2: x0 + CELL_W // 2]  # 占位
    big = np.repeat(np.repeat(sheet, 4, axis=0), 4, axis=1)
    im = Image.fromarray(big, "RGBA")
    bg = Image.new("RGBA", im.size, (6, 20, 28, 255))
    bg.alpha_composite(im)
    bg.convert("RGB").save(os.path.join(G.ROOT, "shots", "proto_mountain2.png"))

    # 拼接场景：7x5 草地，中间放山
    rows, cols = 5, 8
    m = [["grass_a"] * cols for _ in range(rows)]
    for c, r in [(3, 2), (4, 2), (3, 1), (5, 2), (4, 1)]:
        m[r][c] = "__M%d" % ((c + r) % 3)
    # 自定义 blit
    canvas = Image.new("RGB", (cols * 64 + rows * 64, cols * 32 + rows * 32 + 160), (6, 20, 28))
    lut = {"__M0": outs[0], "__M1": outs[1], "__M2": outs[2], "grass_a": grass}
    order = sorted(((c, r) for r in range(rows) for c in range(cols)), key=lambda t: (t[0] + t[1], t[1]))
    ox = 120 + (rows - 1) * 32
    oy = 96
    for c, r in order:
        spr = lut[m[r][c]]
        pim = Image.fromarray(spr, "RGBA")
        canvas.paste(pim, (ox + (c - r) * 32, oy + (c + r) * 16 - 64), pim)
    canvas = canvas.resize((canvas.width * 3, canvas.height * 3), Image.NEAREST)
    canvas.save(os.path.join(G.ROOT, "shots", "proto_mountain2_scene.png"))
    print("ok")
