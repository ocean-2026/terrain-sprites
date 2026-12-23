#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID v3.1 // 5 座初版（新美术方向：统一调色板 + 阵营色预留区 + 理论化造型）

运行：python3 tools/gen_v3_draft.py
输出（build/draft_v1/）：
  draft_atlas_v1.png / draft_atlas_v1.json      —— 5 座 × 4~8 精灵（占位色版 / 蓝方 / 红方 / 受损 蓝 / 受损 红）
  sprites/<id>.png                              —— 单精灵（blue / red / 占位色 placeholder 三套）
  draft_preview_v1.png                          —— 对照板（AI 概念图 vs 占位色/蓝/红/受损）
  draft_preview_v1_2x.png                       —— 2× 放大版（目检）
  draft_teamcolor_check.json                    —— 阵营色替换逐字节验证结果（占位区识别 / 仅 team 像素变化 / 像素数 / 区域）
"""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import smooth_v2 as S
from v3_lib import IsoArt
from v3_art import St
from v3_types import TMAP
import v3_pal as PM
import v3_b_draft  # noqa: F401  (注册 DRAFT_BUILDERS)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(BUILD, "draft_v1")
SPR = os.path.join(OUT, "sprites")
CONCEPT = os.path.join(ROOT, "concept_ai_v3")
CONCEPT_FILE = {"laser_tower": "draft_v2/laser_tower.png", "mobile_base": "draft_v2/mobile_base.png", "printer_factory": "draft_v2/laser_printer.png",
                "railgun": "draft_v2/railgun.png", "containment_ring": "draft_v2/collider_field.png", "fusion_titan": "draft_v1/fusion_titan.png"}
VERSION = "3.1.0-draft1"
SCALE = 2
PAD = 6

DRAFT_ORDER = ["laser_tower", "mobile_base", "printer_factory", "railgun", "containment_ring", "fusion_titan"]

THEORY = {
    "mobile_base": {
        "zh": "机动基地",
        "basis": "模块化六边形远征平台（可拼接的战区前进基地）：六边形对称受力框架＋磁悬浮/液压缓冲支脚隔离地形冲击；C2 指挥塔顶置相控阵/通讯桅杆保证视线覆盖；甲板内嵌无人机停机坪；液压折叠臂用于现场组装/展开。",
        "structures": ["六边形厚平台（六瓣对称）", "磁悬浮缓冲支脚 ×4（平台角下磁垫）", "液压折叠建造臂（机械花展开）", "C2 指挥塔 + 通讯桅杆 + 顶部指挥灯带", "甲板右侧无人机停机坪（青色环）"],
    },
    "fusion_titan": {
        "zh": "核聚变电站",
        "basis": "球形托卡马克（Spherical Tokamak）：低长径比球形真空室更利于高比压约束；环向场线圈（TF）绕球壳纵切、极向场线圈（PF）水平环绕约束等离子体；中心螺线管柱感应出等离子体电流；底部偏滤器排出热量与灰渣；冷却塔将一次回路余热以淡青水蒸气排出。",
        "structures": ["球形真空室（浅合金白球壳 + 中央主等离子窗）", "环向场线圈（两条倾斜纵环）", "极向场主环（水平大环）", "中心螺线管柱 / 反应堆基座（环向灯带）", "冷却塔 ×3（分节散热鳍环 + 淡青热雾）", "冷却回路管道"],
    },
    "laser_tower": {
        "zh": "II 型激光武器（塔台式）",
        "basis": "塔台式高能激光炮塔（机场塔台 / 城楼挑台式布局）：厚重圆形齿轮回转座 + 液压支撑脚完成 360° 方位回转与后坐承载；较细竖直方形塔柱内置竖向散热鳍片并把发射点抬高（视距 d≈√(2Rh) 增大、射界越过障碍），柱面青色棱线灯带兼作状态标识；顶部外挑环形塔台形成 360° 射界并承载一具大型可旋转激光主发射器（深色镜筒 + 大口径聚焦镜片，共孔径输出）与两具小辅助口（测距/指示）。",
        "structures": ["厚重圆形底座（齿轮回转圈 + 分节圆柱基座 + 环形青色灯带）", "液压支撑脚 ×4（斜撑活塞 + 地面脚垫 + 琥珀端头）", "细长方柱塔身（竖向散热鳍片 + 中线青色棱线灯带 + 斜撑柱脚）", "顶部外挑环形塔台（挑檐 + 外沿青色灯珠 + 琥珀警示弧线）", "大型可旋转主发射器（回转座 + 摇架 + 深色镜筒 + 青色大镜片）", "两个小辅助发射口（前左 / 前右）"],
    },
    "printer_factory": {
        "zh": "3D 激光打印工厂",
        "basis": "开放式方形龙门式 3D 激光打印厂（X-Y 龙门 + 振镜扫描）：四角格构立柱与顶部桁架梁组成方形龙门框架；顶部框内平贴青色激光扫描网格（振镜扫描平面）；中置横梁上的打印头可沿 X/Y 移动并 Z 向升降，喷嘴当前关闭（仅指示灯）；四周材料卷轴供粉/丝 + 待命机械臂上下料；半透明玻璃墙维持恒温洁净工况；内部中空，留待成型件（初版按用户要求不放车辆/线框/打印光束）。",
        "structures": ["方形厚基座平台（地板拼缝 + 前缘琥珀警示短条）", "四角格构立柱（交叉斜撑）+ 顶部桁架梁 ×4", "顶部框内平贴的青色激光扫描网格", "中置横梁（阵营色宽带）+ 悬吊打印头（滑座 + 机头 + 收拢喷嘴 + 小指示灯）", "材料卷轴 ×5 + 待命机械臂 ×3", "后侧两面半透明玻璃墙（竖框 + 高光）"],
    },
    "railgun": {
        "zh": "中程电磁轨道炮",
        "basis": "双轨电磁轨道炮：两根平行导轨通过脉冲成形网络（PFN）电容组逐格放电，在电枢上形成洛伦兹力加速弹丸；导轨间绝缘炮膛；电感储能；炮尾电容组逐格亮起表征充能进度；液压后坐缓冲吸收反冲；炮口电弧即残余等离子体。",
        "structures": ["两根平行导轨 + 导轨间能量槽（蓄力发光）", "炮尾电容组（5 格逐格亮起）+ 散热片", "回转底座（齿轮环）+ 液压支撑腿 ×3", "炮耳摇架", "液压后坐缓冲（发射时后移）", "炮口电弧"],
    },
    "containment_ring": {
        "zh": "约束环反应场",
        "basis": "环形加速器 / 磁约束装置：同心环形束流管道（主对撞环）由成串分块超导偶极磁体弯转；水平极向场环与两道倾斜约束环提供聚焦；中央真空球容纳反物质/量子态（紫色光效）；低温冷却管线与隔离沟、防爆墙构成安全壳。",
        "structures": ["同心主磁体环（前弧分块 + 环上警示块 + 紫灯）", "倾斜约束环 ×2（绕球）+ 上层小环", "中央真空球（紫白等离子盘）", "中央基座（两级圆柱）", "隔离沟（地面暗环）+ 防爆墙（带黄黑警示）+ 四角隔离装甲块"],
    },
}


def draft_states(tid):
    """返回 [(stateKey, dmg, seq)] —— 占位色渲染一次，再派生 blue/red。"""
    if TMAP[tid]["kind"] == "fusion":
        return [("intact", 0, None), ("damaged_l2", 2, None)]
    return [("intact", 0, None), ("damaged", 1, None)]


def render_draft(tid, dmg=0, seed=None, top=None, seq=None, shadow=True):
    m = TMAP[tid]; s = m["size"]
    if top is None:
        top = m["top"]
    if seed is None:
        seed = 2000 + DRAFT_ORDER.index(tid) * 41 + dmg * 13
    a = IsoArt(s, s, top, seed=seed)
    a.tm = PM.TeamMask(a)
    v3_b_draft.DRAFT_BUILDERS[tid](a, St(accent="blue", dmg=dmg, seq=seq))
    img, mask, shades = PM.finalize(a, a.tm, shadow="diamond" if shadow else None)
    return img, mask, shades, a.ay, a


def measure_top(tid, dmg, top_extra=72):
    img, _, _, ay, a = render_draft(tid, dmg=dmg, top=TMAP[tid]["top"] + top_extra, shadow=False)
    arr = np.array(img)
    ys, xs = np.where(arr[..., 3] > 0)
    return int(ay - ys.min()), int(xs.min()), int(xs.max()) + 1, a.W


def font(sz):
    for p in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/truetype/arphic/ukai.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    os.makedirs(SPR, exist_ok=True)
    # ---------- 1) 顶部留白 ----------
    tops = {}
    for tid in DRAFT_ORDER:
        need = TMAP[tid]["top"]
        for (_, dmg, _) in draft_states(tid):
            t_need, x0, x1, W = measure_top(tid, dmg)
            need = max(need, t_need + 3)
            if x0 <= 1 or x1 >= W - 1:
                print("WARN horizontal-edge", tid, dmg, x0, x1, W)
        tops[tid] = int(math.ceil(need / 4.0) * 4)

    # ---------- 2) 渲染 ----------
    sprites = []   # dict with img variants
    checks = {}
    for ti, tid in enumerate(DRAFT_ORDER):
        spec = TMAP[tid]; size = spec["size"]
        for si, (skey, dmg, seq) in enumerate(draft_states(tid)):
            seed = 2000 + ti * 41 + dmg * 13
            ph, mask, shades, ay, a = render_draft(tid, dmg=dmg, seed=seed, top=tops[tid], seq=seq)
            blue, nb = PM.apply_faction(ph, "blue")
            red, nr = PM.apply_faction(ph, "red")
            a_ph = np.array(ph); a_b = np.array(blue); a_r = np.array(red)
            diff_b = np.any(a_ph != a_b, axis=-1)
            diff_r = np.any(a_ph != a_r, axis=-1)
            diff_br = np.any(a_b != a_r, axis=-1)
            outside = ~mask
            chk = {
                "type": tid, "stateKey": skey, "dmg": dmg,
                "teamPx": int(mask.sum()),
                "blueReplacedPx": int(nb), "redReplacedPx": int(nr),
                "blueDiffOutsideTeamMask": int((diff_b & outside).sum()),
                "redDiffOutsideTeamMask": int((diff_r & outside).sum()),
                "blueRedDiffOutsideMask": int((diff_br & outside).sum()),
                "blueRedDiffInsideMask": int((diff_br & mask).sum()),
                "placeholderIdenticalToBlueOutsideTeam": bool(int((diff_b & outside).sum()) == 0),
                "ok": bool(int((diff_b & outside).sum()) == 0 and int((diff_r & outside).sum()) == 0 and int(nb) == int(mask.sum()) and int(nr) == int(mask.sum())),
                "team": PM.team_json(mask, shades),
            }
            # 占位色像素必须全部是三个占位 key 之一
            arr_ph = a_ph
            keymask = np.zeros(mask.shape, bool)
            for key in PM.TEAM_KEYS:
                keymask |= (arr_ph[..., 0] == key[0]) & (arr_ph[..., 1] == key[1]) & (arr_ph[..., 2] == key[2]) & (arr_ph[..., 3] == 255)
            chk["placeholderKeyPixelsMatchMask"] = bool(int((keymask ^ mask).sum()) == 0)
            chk["ok"] = bool(chk["ok"] and chk["placeholderKeyPixelsMatchMask"])
            checks[f"{tid}_{skey}"] = chk
            sprites.append(dict(tid=tid, spec=spec, stateKey=skey, dmg=dmg, size=size, ay=ay, img=ph, blue=blue, red=red,
                                seed=seed, team=chk["team"]))

    # ---------- 3) 单精灵写出 + 图集 ----------
    def shelf_pack(items, max_w=4096, pad=PAD):
        order = sorted(items, key=lambda it: (-it[2], -it[1], it[0]))
        x = pad; y = pad; row_h = 0; pos = {}; wmax = 0
        for (iid, w, h) in order:
            if x + w + pad > max_w and x > pad:
                x = pad; y += row_h + pad; row_h = 0
            pos[iid] = (x, y); x += w + pad; row_h = max(row_h, h); wmax = max(wmax, x)
        return pos, max(wmax, pad * 2), y + row_h + pad

    all_items = []   # (id, img, kind, sprite_ref)
    for sp in sprites:
        tid, sk = sp["tid"], sp["stateKey"]
        for variant, im in (("placeholder", sp["img"]), ("blue", sp["blue"]), ("red", sp["red"])):
            if variant == "placeholder":
                iid = f"{tid}_{sk}_ph"
            else:
                iid = f"{tid}_{sk}_{variant}"
            fn = f"{iid}.png"
            im.save(os.path.join(SPR, fn), optimize=True)
            all_items.append((iid, im, variant, sp))
    pos, AW, AH = shelf_pack([(i[0], i[1].size[0], i[1].size[1]) for i in all_items])
    atlas = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    for (iid, im, variant, sp) in all_items:
        atlas.paste(im, pos[iid])
    atlas_p = os.path.join(OUT, "draft_atlas_v1.png")
    atlas.save(atlas_p, optimize=True)
    atlas_md5 = hashlib.md5(open(atlas_p, "rb").read()).hexdigest()

    # ---------- 4) JSON ----------
    world_per_atlas_px = round(math.sqrt(2) / 128.0, 8)
    entries = []
    types_meta = []
    for tid in DRAFT_ORDER:
        spec = TMAP[tid]; size = spec["size"]
        sp_of = {}
        for (iid, im, variant, sp) in all_items:
            if sp["tid"] != tid:
                continue
            x, y = pos[iid]; W, H = im.size
            ax, ay = W // 2, sp["ay"]
            arr = np.array(im)
            ys, xs = np.where(arr[..., 3] > 0)
            bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
            top_px = int(ay - bbox[1])
            hw, hh = 64 * size, 32 * size
            st_name = sp["stateKey"] + ("" if variant == "blue" else ("_red" if variant == "red" else "_placeholder"))
            accent = variant if variant in ("blue", "red") else "placeholder"
            tags = ["draft-v1", spec["category"], "2x2" if size == 2 else "1x1", "teamcolor", f"team-{variant}"] + (["damaged"] if sp["dmg"] > 0 else ["intact"])
            e = {
                "id": iid, "type": tid, "name": spec["name"], "nameZh": spec["nameZh"], "category": spec["category"],
                "size": [size, size], "state": "intact" if sp["dmg"] == 0 else "damaged", "stateKey": st_name,
                "dmgLevel": sp["dmg"], "accent": accent, "variant": variant, "tags": tags,
                "atlasRect": [x, y, W, H], "anchor": [ax, ay],
                "footprint": {"cols": size, "rows": size, "w": 2 * hw, "h": 2 * hh, "top": [ax, ay - hh], "right": [ax + hw, ay],
                              "bottom": [ax, ay + hh], "left": [ax - hw, ay], "center": [ax, ay]},
                "topPx": top_px, "height": round(top_px / SCALE, 1), "worldHeight": round(top_px * world_per_atlas_px, 4),
                "localBBox": bbox,
                "file": f"sprites/{iid}.png",
            }
            e.update(sp["team"])
            entries.append(e)
            sp_of.setdefault(sp["stateKey"], {})[variant] = iid
        types_meta.append({
            "type": tid, "name": spec["name"], "nameZh": spec["nameZh"], "short": spec["short"], "category": spec["category"],
            "size": [size, size], "kind": spec["kind"], "desc": spec["desc"], "theory": THEORY[tid],
            "sprites": sp_of,
            "teamColorKey": PM.TEAM_KEY,
        })
    meta = {
        "version": VERSION,
        "name": "TACTICAL GRID // BUILDINGS v3.1 DRAFT-1 (5 BUILDINGS · UNIFIED PALETTE · TEAM COLOR SLOTS · THEORY-DRIVEN SILHOUETTES)",
        "generator": "tools/gen_v3_draft.py",
        "status": "draft_v1_for_user_review",
        "atlas": {"image": "draft_atlas_v1.png", "width": AW, "height": AH, "scale": SCALE, "packing": "shelf", "padPx": PAD,
                  "spriteCount": len(entries), "typeCount": len(types_meta), "md5": atlas_md5},
        "projection": {"type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2, "logicalCell": [64, 32], "atlasScale": SCALE,
                       "atlasCell": [128, 64], "worldPerAtlasPx": world_per_atlas_px,
                       "note": "与 terrain v6 / building v1-v2 / v3 同投影同契约；anchor=底菱形中心。"},
        "palette": PM.palette_json(),
        "teamColor": {
            "teamColorKey": PM.TEAM_KEY,
            "teamColorKeys": [v for _, v in PM.TEAM_SHADES],
            "teamShades": {k: v for k, v in PM.TEAM_SHADES},
            "factions": PM.FACTIONS,
            "policy": "占位色像素 = 纯平涂离散色块（#e6eaec 主占位 + #eef1f2 light + #d0d6da dark）；蓝/红方版本 = 仅替换这三色为 factions[blue|red] 对应三档，其余像素逐字节相同。",
            "minRegionsPerSprite": 2,
        },
        "shading": {"contactShadow": "diamond-analytic", "paletteSnap": "post-quantize (族内最近欧氏距离)",
                    "note": "先 finish()（阴影+柔光）→ quantize_palette → 写入团队占位色。"},
        "smooth": {"version": S.SMOOTH_VERSION, "level": S.DEFAULT_LEVEL, "pipeline": "tools/smooth_v2.py + tools/v3_lib.py + tools/v3_pal.py + tools/v3_b_draft.py"},
        "types": types_meta,
        "sprites": entries,
        "draftOrder": DRAFT_ORDER,
        "concepts": {tid: "concept_ai_v3/draft_v1/" + CONCEPT_FILE[tid] for tid in DRAFT_ORDER},
    }
    with open(os.path.join(OUT, "draft_atlas_v1.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "draft_teamcolor_check.json"), "w", encoding="utf-8") as f:
        json.dump({"version": VERSION, "allOk": all(c["ok"] for c in checks.values()), "checks": checks}, f, ensure_ascii=False, indent=1)

    # ---------- 5) 对照板 ----------
    make_preview(sprites, AW, AH, atlas_md5, checks)
    bad = [k for k, c in checks.items() if not c["ok"]]
    print("draft OK: types=%d sprites=%d atlas=%dx%d md5=%s checks=%d bad=%s" % (len(types_meta), len(entries), AW, AH, atlas_md5, len(checks), bad or "none"))
    for k in checks:
        c = checks[k]
        print("  %-26s teamPx=%5d regions=%d primary=%d ok=%s" % (k, c["teamPx"], c["team"]["teamRegionCount"], c["team"]["primaryRegions"], c["ok"]))
    for tid in DRAFT_ORDER:
        print("  top %-18s %d" % (tid, tops[tid]))


def make_preview(sprites, AW, AH, atlas_md5, checks):
    """对照板：每行一座建筑：AI 概念图 | 占位色 | 蓝方 | 红方 | 受损(蓝) | 受损(红) [+ 2× 放大行]。"""
    rows = []
    for tid in DRAFT_ORDER:
        sps = [s for s in sprites if s["tid"] == tid]
        rows.append((tid, sps))
    CELL = 300
    LBL = 26
    W = CELL * 6 + 20
    Y0 = 72
    H = Y0 + len(rows) * (CELL + LBL + 4) + 10
    board = Image.new("RGBA", (W, H), (16, 19, 23, 255))
    d = ImageDraw.Draw(board)
    f_t = font(22); f_s = font(15); f_h = font(14)
    d.text((14, 12), "TACTICAL GRID v3.1 DRAFT-1 // 6 buildings · unified palette + team-color slots + theory-driven silhouettes", font=f_t, fill=(230, 236, 240, 255))
    d.text((14, 40), "row: [AI concept draft_v1]  [team placeholder #e6eaec]  [BLUE faction #2f8fd8]  [RED faction #d84a3a]  [damaged (dmg) BLUE]  [damaged (dmg) RED]", font=f_s, fill=(139, 148, 156, 255))
    heads = ["AI concept (draft_v1)", "placeholder team key", "BLUE faction", "RED faction", "damaged · BLUE", "damaged · RED"]
    y = Y0
    for (tid, sps) in rows:
        for ci in range(6):
            x = 10 + ci * CELL
            d.rectangle([x, y, x + CELL - 6, y + CELL - 6], fill=(26, 31, 37, 255), outline=(52, 60, 68, 255))
            d.text((x + 6, y + CELL - 22), heads[ci], font=f_h, fill=(150, 158, 166, 255))
        # col0: concept
        cp = os.path.join(CONCEPT, CONCEPT_FILE.get(tid, tid + ".png"))
        if os.path.exists(cp):
            im = Image.open(cp).convert("RGBA")
            im.thumbnail((CELL - 14, CELL - 30), Image.LANCZOS)
            board.alpha_composite(im, (10 + (CELL - 6 - im.size[0]) // 2, y + (CELL - 26 - im.size[1]) // 2))
        # col1: placeholder intact
        s_int = next((s for s in sps if s["dmg"] == 0), None)
        s_dmg = next((s for s in sps if s["dmg"] > 0), None)
        cols = [None, s_int["img"] if s_int else None, s_int["blue"] if s_int else None, s_int["red"] if s_int else None,
                s_dmg["blue"] if s_dmg else None, s_dmg["red"] if s_dmg else None]
        for ci in range(1, 6):
            im = cols[ci]
            if im is None:
                continue
            sc = min((CELL - 14) / float(im.size[0]), (CELL - 30) / float(im.size[1]))
            im2 = im.resize((max(1, int(im.size[0] * sc)), max(1, int(im.size[1] * sc))), Image.LANCZOS) if abs(sc - 1.0) > 0.001 else im
            # 贴底对齐
            px = 10 + ci * CELL + (CELL - 6 - im2.size[0]) // 2
            py = y + CELL - 26 - im2.size[1]
            board.alpha_composite(im2, (px, py))
        d.text((14, y - 2), f"{tid} · {THEORY[tid]['zh']} · {TMAP[tid]['size']}×{TMAP[tid]['size']}", font=f_s, fill=(79, 216, 232, 255))
        y += CELL + LBL
    board.save(os.path.join(OUT, "draft_preview_v1.png"), optimize=True)
    # 2× 放大版（仅 4 列：placeholder / blue / red / damaged blue）—— 每行一座
    Z = 1.0
    W2 = 4 * 760 + 20
    H2 = 60 + len(rows) * 580
    b2 = Image.new("RGBA", (W2, H2), (18, 22, 27, 255))
    d2 = ImageDraw.Draw(b2)
    d2.text((14, 12), "DRAFT-1 · 2.5× zoom inspection (placeholder | BLUE | RED | damaged BLUE)", font=f_t, fill=(230, 236, 240, 255))
    y2 = 56
    for (tid, sps) in rows:
        s_int = next((s for s in sps if s["dmg"] == 0), None)
        s_dmg = next((s for s in sps if s["dmg"] > 0), None)
        ims = [s_int["img"] if s_int else None, s_int["blue"] if s_int else None, s_int["red"] if s_int else None, s_dmg["blue"] if s_dmg else None]
        for ci, im in enumerate(ims):
            if im is None:
                continue
            x = 10 + ci * 760
            d2.rectangle([x, y2, x + 750, y2 + 560], fill=(26, 31, 37, 255), outline=(52, 60, 68, 255))
            z = int(im.size[0] * 2.4)
            im2 = im.resize((z, int(im.size[1] * 2.4)), Image.NEAREST)
            # 居中对齐 anchor（水平中心 = W/2，垂直 anchor = ay）
            sp0 = s_int or s_dmg
            ax = sp0["blue"].size[0] // 2; ay = sp0["ay"]
            px = x + 375 - int(ax * 2.4); py = y2 + 420 - int(ay * 2.4)
            b2.alpha_composite(im2, (px, py))
        d2.text((14, y2 - 2), f"{tid} · {THEORY[tid]['zh']}", font=f_s, fill=(79, 216, 232, 255))
        y2 += 580
    b2.save(os.path.join(OUT, "draft_preview_v1_2x.png"), optimize=True)


if __name__ == "__main__":
    main()