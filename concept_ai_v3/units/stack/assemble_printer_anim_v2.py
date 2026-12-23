#!/usr/bin/env python3
"""3D 激光打印工厂 · 逐层打印动画装配 v2（多打印内容）：
  每个目标（tank 小坦克 / vehicle 运输车 / crate 补给货箱）：
    sheet → printer_print_sheet_{t}.png（10 关键帧联系表，带舞台+HUD）
    gif   → printer_anim_{t}.gif（480 宽，烘焙 HUD）
    mp4   → printer_anim_{t}.mp4（1120×994 @12fps h264）
  交互页 → printer_anim_viewer.html（单文件自包含：三目标切换 + DOM HUD + 播放/拖动/倍速/阶段跳转）
用法：python3 assemble_printer_anim_v2.py [sheet|gif|mp4|web] [--target tank,vehicle,crate]
"""
import base64
import io
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ANIM = HERE.parent / "anim"
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FW, FH = 1120, 994
FW2, FH2 = 768, 681

TARGETS = [
    dict(key="tank", zh="小坦克", dir="printer_frames"),
    dict(key="vehicle", zh="运输车", dir="printer_frames_vehicle"),
    dict(key="crate", zh="补给货箱", dir="printer_frames_crate"),
]

PHASE_ZH = {"idle": "待机", "calib": "校准归零", "print": "逐层打印", "hop": "抬层", "finish": "固化扫描", "done": "打印完成"}
PHASE_C = {"idle": (110, 140, 160), "calib": (255, 190, 90), "print": (91, 224, 234), "hop": (70, 150, 170),
           "finish": (255, 120, 190), "done": (120, 240, 170)}


# ---------------- 舞台背景 ----------------
def make_stage():
    w, h = FW, FH
    stage = Image.new("RGB", (w, h), (7, 11, 18))
    px = stage.load()
    for y in range(h):
        t = y / (h - 1)
        r = int(12 + 6 * (1 - t)); g = int(19 + 12 * (1 - t)); b = int(30 + 22 * (1 - t))
        for x in range(w):
            dx = (x - w * 0.5) / (w * 0.62); dy = (y - h * 0.18) / (h * 0.72)
            d = math.exp(-(dx * dx + dy * dy) * 1.6)
            rr = min(255, r + int(18 * d)); gg = min(255, g + int(34 * d)); bb = min(255, b + int(50 * d))
            vx = (x - w * 0.5) / (w * 0.5); vy = (y - h * 0.5) / (h * 0.5)
            v = max(0.0, 1.0 - 0.28 * (vx * vx + vy * vy) ** 1.3)
            px[x, y] = (int(rr * v), int(gg * v), int(bb * v))
    d = ImageDraw.Draw(stage, "RGBA")
    for x in range(0, w, 46):
        a = 16 if (x % 184) else 30
        d.line([(x, 0), (x, h)], fill=(90, 180, 210, a), width=1)
    for y in range(0, h, 46):
        a = 16 if (y % 184) else 30
        d.line([(0, y), (w, y)], fill=(90, 180, 210, a), width=1)
    return stage


STAGE = make_stage()


def rrect(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)


def make_scrim():
    sc = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    px = sc.load()
    for y in range(150):
        a = int(158 * (1 - y / 150) ** 1.25)
        for x in range(FW): px[x, y] = (5, 10, 16, a)
    for y in range(FH - 110, FH):
        a = int(182 * ((y - (FH - 110)) / 110) ** 1.1)
        for x in range(FW): px[x, y] = (5, 10, 16, a)
    return sc


SCRIM = make_scrim()

_FONTS = {}


def font(name, size):
    k = (name, size)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(name, size)
    return _FONTS[k]


# ---------------- 单目标数据 ----------------
class Job:
    def __init__(self, key, zh, dirname):
        self.key = key; self.zh = zh
        self.dir = ANIM / dirname
        self.meta = json.load(open(self.dir / "frames_meta.json", encoding="utf-8"))
        m = self.meta
        self.n = m["n"]; self.fps = m["fps"]; self.layers = m["layers"]
        self.cell_total = m["cell_total"]
        self.per_layer = m.get("per_layer") or []
        self.frames = m["frames"]
        self.zh = m.get("zh", zh)
        self.l0 = self.layers[0]; self.l1 = self.layers[-1]
        self.sub2 = (f"逐层激光打印动画 · printer_factory_rig · 96×96×72 vx · 6 层 rig · "
                     f"目标：{self.zh}（{self.cell_total:,} 外壳体素 · {len(self.layers)} 层 z={self.l0}..{self.l1}）")
        # 阶段边界
        self.seg = {}
        for i, f in enumerate(self.frames):
            self.seg.setdefault(f["phase"], [i, i])[1] = i
        # 各打印层起始帧
        self.layer_start = {}
        for i, f in enumerate(self.frames):
            if f["phase"] == "print" and f["layer"] not in self.layer_start:
                self.layer_start[f["layer"]] = i

    def layer_cnt(self, layer):
        if layer in self.layers and self.per_layer:
            k = layer - self.l0
            if 0 <= k < len(self.per_layer):
                return self.per_layer[k]
        return 0


JOBS = {}


def job(key):
    if key not in JOBS:
        t = next(t for t in TARGETS if t["key"] == key)
        JOBS[key] = Job(t["key"], t["zh"], t["dir"])
    return JOBS[key]


# ---------------- HUD ----------------
def draw_hud(img, fi, j: Job):
    ctx = j.frames[fi]
    img.paste(SCRIM, (0, 0), SCRIM)
    d = ImageDraw.Draw(img, "RGBA")
    ph = ctx["phase"]; layer = ctx["layer"]; ns = ctx["n_solid"]
    pc = PHASE_C[ph]
    fb = font(FONT_B, 27); fs = font(FONT_R, 15); fm = font(FONT_B, 22); fst = font(FONT_B, 15)
    d.rectangle([34, 30, 41, 74], fill=(91, 224, 234, 255))
    d.text((56, 24), "3D LASER PRINT FACTORY", font=fb, fill=(236, 248, 252, 255))
    d.text((56, 58), j.sub2, font=fs, fill=(140, 172, 192, 255))
    pz = PHASE_ZH.get(ph, ph)
    if ph == "print":
        pz = f"逐层打印  z={layer} · 本层 {j.layer_cnt(layer)} 颗"
    tw = d.textlength(pz, font=fm)
    bx1 = FW - 34; bx0 = bx1 - int(tw) - 44
    rrect(d, [bx0, 28, bx1, 66], 8, fill=(8, 18, 28, 215), outline=pc + (220,), width=2)
    d.ellipse([bx0 + 13, 41, bx0 + 25, 53], fill=pc + (255,))
    d.text((bx0 + 33, 33), pz, font=fm, fill=pc + (255,))
    pr = ns / j.cell_total
    li = max(layer - j.l0, 0) if layer else 0
    d.text((36, 934), f"LAYER {li:02d} / {len(j.layers)}" + (f"  (z={layer})" if layer else ""), font=fst, fill=(190, 225, 236, 255))
    rt = f"{ns:,} / {j.cell_total:,} voxels · {int(round(pr * 100)):3d}%   f{fi:03d}/{j.n - 1}  {fi / j.fps:4.1f}s"
    d.text((FW - 36 - d.textlength(rt, font=fs), 935), rt, font=fs, fill=(150, 182, 200, 255))
    x0, y0, x1, y1 = 36, 960, FW - 36, 970
    rrect(d, [x0, y0, x1, y1], 5, fill=(18, 34, 48, 230), outline=(30, 60, 82, 255), width=1)
    fx = x0 + int((x1 - x0) * pr)
    if fx > x0 + 4:
        rrect(d, [x0, y0, fx, y1], 5, fill=(91, 224, 234, 255))
        d.ellipse([fx - 9, y0 - 5, fx + 9, y1 + 5], fill=(230, 252, 255, 255), outline=(91, 224, 234, 255), width=2)
    for i, f in enumerate(j.frames):
        if f["phase"] == "print" and (i == 0 or j.frames[i - 1]["layer"] != f["layer"]):
            tx = x0 + int((x1 - x0) * f["n_solid"] / j.cell_total)
            d.line([(tx, y0 - 3), (tx, y0)], fill=(255, 190, 90, 200), width=1)
    return img


def comp_frame(j: Job, fi, with_hud=True):
    im = STAGE.copy()
    fr = Image.open(j.dir / f"f_{fi:03d}.png").convert("RGBA")
    im.paste(fr, (0, 0), fr)
    if with_hud:
        draw_hud(im, fi, j)
    return im


# ---------------- sheet ----------------
def key_frames(j: Job):
    """10 个关键帧：待机 / 校准 / 打印四段（首层、25%、50%、75%）/ 打印末段 / 固化 / 完成×2"""
    pr = [i for i, f in enumerate(j.frames) if f["phase"] == "print"]
    ks = [0, (j.seg["calib"][0] + j.seg["calib"][1]) // 2,
          pr[0], pr[len(pr) // 4], pr[len(pr) // 2], pr[(3 * len(pr)) // 4], pr[-1],
          (j.seg["finish"][0] + j.seg["finish"][1]) // 2, j.seg["finish"][1],
          (j.seg["done"][0] + j.seg["done"][1]) // 2]
    out = []
    for k in ks:
        if k not in out: out.append(k)
    return out


def key_label(j: Job, fi):
    m = j.frames[fi]
    ph = m["phase"]; lz = m["layer"]
    if ph == "idle": return "待机：横梁停在原位，扫描网休眠"
    if ph == "calib": return f"校准：喷头降至首层 z={j.l0}，十字点亮"
    if ph == "print": return f"逐层打印 z={lz}：蛇形走位，本层 {j.layer_cnt(lz)} 颗"
    if ph == "hop": return f"抬层：横梁上抬到 z={lz}"
    if ph == "finish": return "固化扫描：抬头回位，青色固化带扫过"
    return "完成：余热冷却为成品色，定格"


def sheet(j: Job):
    ks = key_frames(j)
    cols, pad, cw, ch, cap = 4, 16, 560, 497, 40
    rows = (len(ks) + cols - 1) // cols
    W = cols * cw + (cols + 1) * pad
    H = rows * (ch + cap) + (rows + 1) * pad
    im = Image.new("RGB", (W, H), (10, 14, 22))
    d = ImageDraw.Draw(im)
    for i, fi in enumerate(ks):
        r, c = divmod(i, cols)
        x = pad + c * (cw + pad); y = pad + r * (ch + cap + pad)
        im.paste(comp_frame(j, fi).resize((cw, ch), Image.LANCZOS), (x, y))
        txt = f"f{fi:03d} {fi / j.fps:4.1f}s  {key_label(j, fi)}"
        fs = 19
        f = font(FONT_B, fs)
        while d.textlength(txt, font=f) > cw - 6 and fs > 13:
            fs -= 1; f = font(FONT_B, fs)
        d.text((x + 4, y + ch + 8), txt, font=f, fill=(235, 220, 150))
    out = ANIM / f"printer_print_sheet_{j.key}.png"
    im.save(out)
    print("sheet", out.name, im.size)


# ---------------- gif ----------------
def gif(j: Job, width=480, colors=160):
    h = int(round(FH * width / FW / 2)) * 2
    frames = [comp_frame(j, fi).resize((width, h), Image.LANCZOS) for fi in range(j.n)]
    pal = frames[min(j.seg["print"][1], j.n - 1)].quantize(colors=colors, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.NONE) for f in frames]
    out = ANIM / f"printer_anim_{j.key}.gif"
    q[0].save(out, save_all=True, append_images=q[1:], duration=int(1000 / j.fps), loop=0, optimize=False)
    print("gif", out.name, out.stat().st_size, (width, h))


# ---------------- mp4 ----------------
def mp4(j: Job):
    out = ANIM / f"printer_anim_{j.key}.mp4"
    tmp = Path(f"/tmp/pt_v2_{j.key}")
    tmp.mkdir(parents=True, exist_ok=True)
    for fi in range(j.n):
        comp_frame(j, fi).save(tmp / f"c_{fi:03d}.png")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(j.fps), "-start_number", "0",
           "-i", str(tmp / "c_%03d.png"),
           "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
           "-g", "12", "-bf", "0", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    print("mp4", out.name, out.stat().st_size)


# ---------------- 交互 HTML ----------------
def b64w(im, **kw):
    bio = io.BytesIO(); im.save(bio, "WEBP", **kw)
    return "data:image/webp;base64," + base64.b64encode(bio.getvalue()).decode()


def web_job(j: Job):
    """帧以 STAGE 深底合成后压成 RGB webp（比 RGBA 省 ~25%）。"""
    frames = []
    for fi in range(j.n):
        im = STAGE.copy()
        fr = Image.open(j.dir / f"f_{fi:03d}.png").convert("RGBA")
        im.paste(fr, (0, 0), fr)
        frames.append(b64w(im.resize((FW2, FH2), Image.LANCZOS), quality=52, method=6))
    meta = {
        "key": j.key, "zh": j.zh, "n": j.n, "fps": j.fps, "cellTotal": j.cell_total,
        "layers": j.layers, "l0": j.l0, "l1": j.l1, "perLayer": j.per_layer,
        "sub2": j.sub2,
        "frames": [{"phase": m["phase"], "layer": m["layer"], "n": m["n_solid"]} for m in j.frames],
    }
    return meta, frames


def web(keys):
    metas = {}; frs = {}
    for k in keys:
        j = job(k)
        metas[k], frs[k] = web_job(j)
        print("  web frames", k, len(frs[k]))
    payload = {"order": keys, "meta": metas, "frames": frs,
               "phaseZh": PHASE_ZH, "phaseC": {k: "#%02x%02x%02x" % v for k, v in PHASE_C.items()}}
    html = HTML_TMPL.replace("__DATA__", json.dumps(payload, ensure_ascii=False))
    out = ANIM / "printer_anim_viewer.html"
    out.write_text(html, encoding="utf-8")
    print("web", out.name, out.stat().st_size)
    # 单目标页（用于在线发布：lark 单文件上限 10MB，多目标合并约 19MB）
    for k in keys:
        one = {"order": [k], "meta": {k: metas[k]}, "frames": {k: frs[k]},
               "phaseZh": PHASE_ZH, "phaseC": payload["phaseC"]}
        h1 = HTML_TMPL.replace("__DATA__", json.dumps(one, ensure_ascii=False))
        o1 = ANIM / f"printer_anim_viewer_{k}.html"
        o1.write_text(h1, encoding="utf-8")
        print("web", o1.name, o1.stat().st_size)


HTML_TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>3D 激光打印工厂 · 按打印内容逐层切片打印</title>
<style>
  :root { --bg:#05090f; --panel:#0a141f; --line:#1a3044; --cy:#5be0ea; --pk:#ff78be; --am:#ffbe5a; --gr:#78f0aa; --txt:#d5e6ef; --dim:#7d9bb0; }
  * { box-sizing:border-box; }
  html,body { margin:0; background:var(--bg); color:var(--txt); font-family: ui-monospace,"SFMono-Regular",Menlo,Consolas,"Noto Sans Mono CJK SC",monospace; }
  body { background: radial-gradient(1100px 520px at 50% -8%, #0d2030 0%, #05090f 62%); min-height:100vh; padding: 18px 14px 40px; }
  .wrap { max-width: 1140px; margin: 0 auto; }
  h1 { font-size: 18px; letter-spacing:.06em; margin: 0 0 4px; color:#effaff; }
  h1 small { color: var(--cy); margin-left: 8px; font-weight: 600; }
  .sub { color: var(--dim); font-size: 12px; margin-bottom: 10px; }
  .jobs { display:flex; gap:8px; flex-wrap:wrap; margin: 0 0 10px; align-items:stretch; }
  .job { font:inherit; text-align:left; color:#b9dcea; background:#0b1a28; border:1px solid #1d3d54; border-radius:8px; padding:7px 12px 6px; cursor:pointer; line-height:1.3; }
  .job b { display:block; font-size:13px; color:#e6f8fd; }
  .job span { font-size:11px; color:var(--dim); }
  .job:hover { border-color:#3a86a4; }
  .job.on { border-color: var(--cy); background:#0f2a3a; box-shadow: 0 0 0 1px rgba(91,224,234,.35) inset, 0 0 18px -6px var(--cy); }
  .job.on b { color:#fff; }
  .stageWrap { position: relative; width: 100%; aspect-ratio: 1120 / 994; border: 1px solid #17364c; border-radius: 10px; overflow: hidden;
    background: #070b12; box-shadow: 0 18px 60px rgba(0,0,0,.6), 0 0 0 1px rgba(91,224,234,.07); }
  #frame { position:absolute; inset:0; width:100%; height:100%; image-rendering: auto; display:block; background:#070b12; }
  .hud { position:absolute; inset:0; pointer-events:none; }
  .hud .scrimTop { position:absolute; left:0; right:0; top:0; height:15%; background: linear-gradient(180deg, rgba(5,10,16,.84), rgba(5,10,16,0)); }
  .hud .scrimBot { position:absolute; left:0; right:0; bottom:0; height:11%; background: linear-gradient(0deg, rgba(5,10,16,.88), rgba(5,10,16,0)); }
  .hud .bar { position:absolute; left:3.1%; top:2.6%; width:5px; height:4.6%; background:var(--cy); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .title { position:absolute; left:5%; top:2.2%; font-size: clamp(13px, 2.1vw, 27px); font-weight: 700; letter-spacing:.04em; color:#eefaff; text-shadow: 0 2px 10px rgba(0,0,0,.7); }
  .hud .sub2 { position:absolute; left:5%; top:6.4%; font-size: clamp(8px, 1.12vw, 14px); color:#8fb4c8; text-shadow: 0 1px 6px rgba(0,0,0,.8); white-space:nowrap; }
  .hud .badge { position:absolute; right:3%; top:2.8%; display:flex; align-items:center; gap:8px; padding: .45em .85em; border-radius: 8px;
    background: rgba(8,18,28,.82); border: 1.5px solid var(--pc, #5be0ea); color: var(--pc, #5be0ea); font-weight:700; font-size: clamp(10px, 1.6vw, 20px);
    box-shadow: 0 0 18px -6px var(--pc, #5be0ea); white-space: nowrap; }
  .hud .dot { width:.62em; height:.62em; border-radius:50%; background: var(--pc, #5be0ea); box-shadow: 0 0 10px var(--pc, #5be0ea); animation: pulse 1s infinite alternate; }
  @keyframes pulse { from { opacity:.45; transform: scale(.86);} to { opacity:1; transform: scale(1.08);} }
  .hud .plabel { position:absolute; left:3.2%; bottom:5.2%; font-size: clamp(8px, 1.12vw, 14px); font-weight:700; color:#c2e2ee; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .pnum { position:absolute; right:3.2%; bottom:5.2%; font-size: clamp(8px, 1.05vw, 13px); color:#93b6ca; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .track { position:absolute; left:3.2%; right:3.2%; bottom:1.6%; height: 1.1%; min-height: 6px; border-radius: 99px; background: rgba(18,34,48,.92);
    border: 1px solid rgba(40,80,110,.85); overflow: visible; }
  .hud .fill { position:absolute; left:0; top:0; bottom:0; border-radius: 99px; background: linear-gradient(90deg, #2fb4c4, #5be0ea); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .head { position:absolute; top:50%; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius:50%; background:#eefdff; border: 2px solid var(--cy); box-shadow: 0 0 14px var(--cy); }
  .hud .tick { position:absolute; top:-4px; width:1.5px; height:4px; background: rgba(255,190,90,.8); }
  .controls { margin-top: 12px; background: rgba(10,20,32,.85); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; display:flex; flex-direction: column; gap: 10px; }
  .row { display:flex; align-items:center; gap: 10px; flex-wrap: wrap; }
  button { font:inherit; font-size: 13px; color:#c4ebf4; background:#0e2233; border:1px solid #23506a; border-radius: 6px; padding: 7px 12px; cursor:pointer; }
  button:hover { border-color: var(--cy); color:#fff; }
  button.on { background:#123a4a; border-color:var(--cy); color:#eafcff; box-shadow: 0 0 0 1px rgba(91,224,234,.35) inset; }
  #play { min-width: 92px; font-weight: 700; }
  #scrub { flex: 1; min-width: 180px; accent-color: var(--cy); height: 26px; }
  .chips { gap: 6px; }
  .chips button { padding: 5px 9px; font-size: 12px; }
  .chips button .c { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }
  .note { color: var(--dim); font-size: 12px; line-height: 1.65; }
  .note b { color:#bfe6f0; font-weight:600; }
  kbd { background:#102838; border:1px solid #26506a; border-radius:4px; padding: 1px 5px; font-size: 11px; color:#b8e2ee; }
  .layerbar { display:flex; gap:2px; align-items:flex-end; height: 22px; }
  .layerbar i { display:block; width: 7px; background:#1d4a5e; border-radius: 1px 1px 0 0; }
  .layerbar i.on { background: var(--cy); }
  .layerbar i.done { background:#2f8ea0; }
</style>
</head>
<body>
<div class="wrap">
  <h1>3D LASER PRINT FACTORY <small>按打印内容切片 · 逐层打印动画</small></h1>
  <div class="sub" id="subline"></div>
  <div class="jobs" id="jobs"></div>
  <div class="stageWrap" id="stage">
    <img id="frame" alt="printer anim frame">
    <div class="hud">
      <div class="scrimTop"></div><div class="scrimBot"></div>
      <div class="bar"></div>
      <div class="title">3D LASER PRINT FACTORY</div>
      <div class="sub2" id="sub2"></div>
      <div class="badge" id="badge"><span class="dot"></span><span id="badgeTxt">待机</span></div>
      <div class="plabel" id="plabel">LAYER 00 / 14</div>
      <div class="pnum" id="pnum">0 / 0 voxels · 0%</div>
      <div class="track"><div class="fill" id="fill"></div><div class="head" id="phead"></div><div id="ticks"></div></div>
    </div>
  </div>
  <div class="controls">
    <div class="row">
      <button id="play">⏸ 暂停</button>
      <input id="scrub" type="range" min="0" max="0" value="0" step="1">
      <span id="fno" style="min-width:150px;text-align:right;color:#9dbfd1;font-size:12px"></span>
    </div>
    <div class="row">
      <span style="color:var(--dim);font-size:12px">速度</span>
      <button class="spd" data-s="0.5">0.5×</button><button class="spd on" data-s="1">1×</button><button class="spd" data-s="2">2×</button>
      <span style="width:14px"></span>
      <span style="color:var(--dim);font-size:12px">跳转阶段</span>
      <span class="chips row" id="chips"></span>
      <span style="flex:1"></span>
      <button id="loop" class="on">↻ 循环</button>
    </div>
    <div class="row">
      <span style="color:var(--dim);font-size:12px">每层体素数（切片高度）</span>
      <span class="layerbar" id="layerbar"></span>
      <span style="color:var(--dim);font-size:12px" id="layertip"></span>
    </div>
    <div class="note" id="note"></div>
  </div>
</div>
<script>
const DATA = __DATA__;
const $ = (id) => document.getElementById(id);
const img = $("frame");
let jobKey = DATA.order[0], M, SRC, N, FPS, TOT, L0, jump = [];
let cur = -1, loaded = false;
const state = { playing: true, speed: 1, loop: true, acc: 0 };
let last = performance.now();

function segOf(phase) {
  let a = -1, b = -1;
  M.frames.forEach((f, i) => { if (f.phase === phase) { if (a < 0) a = i; b = i; } });
  return [a, b];
}
function layerCnt(layer) { const k = layer - L0; return (M.perLayer && M.perLayer[k] != null) ? M.perLayer[k] : 0; }

function buildJobUI() {
  // 打印内容按钮
  const jb = $("jobs"); jb.innerHTML = "";
  DATA.order.forEach((k) => {
    const m = DATA.meta[k];
    const b = document.createElement("button");
    b.className = "job" + (k === jobKey ? " on" : "");
    b.innerHTML = "<b>" + m.zh + "</b><span>" + m.cellTotal.toLocaleString() + " 体素 · " + m.layers.length + " 层 · " + m.n + " 帧</span>";
    b.onclick = () => selectJob(k);
    jb.appendChild(b);
  });
  $("sub2").textContent = M.sub2;
  $("subline").textContent = "printer_factory_rig · 96×96×72 vx · 6 层 rig · " + M.n + " 帧 @12 fps ≈ " + (M.n / M.fps).toFixed(1) + " s · 当前打印内容：" + M.zh + "（" + M.cellTotal.toLocaleString() + " 外壳体素 · " + M.layers.length + " 层 z=" + L0 + ".." + M.l1 + "）";
  // 阶段 chips
  const pr = segOf("print"), ci = segOf("calib"), fi = segOf("finish"), dn = segOf("done");
  const prStart = pr[0], prEnd = pr[1];
  const midLayer = M.layers[Math.floor(M.layers.length / 2)];
  const lastLayer = M.layers[M.layers.length - 1];
  const startOf = (layer) => { for (let i = 0; i < M.frames.length; i++) if (M.frames[i].phase === "print" && M.frames[i].layer === layer) return i; return prStart; };
  jump = [
    { name: "待机", color: DATA.phaseC.idle, i: 0 },
    { name: "校准", color: DATA.phaseC.calib, i: ci[0] },
    { name: "首层 z" + L0, color: DATA.phaseC.print, i: startOf(L0) },
    { name: "中层 z" + midLayer, color: DATA.phaseC.print, i: startOf(midLayer) },
    { name: "顶层 z" + lastLayer, color: DATA.phaseC.print, i: startOf(lastLayer) },
    { name: "固化扫描", color: DATA.phaseC.finish, i: fi[0] },
    { name: "完成", color: DATA.phaseC.done, i: dn[0] },
  ];
  $("chips").innerHTML = "";
  jump.forEach((j) => {
    const b = document.createElement("button");
    b.innerHTML = '<span class="c" style="display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:' + j.color + '"></span>' + j.name;
    b.onclick = () => { show(j.i); last = performance.now(); };
    $("chips").appendChild(b);
  });
  // 刻度
  $("ticks").innerHTML = "";
  const lstart = {};
  M.frames.forEach((f, i) => { if (f.phase === "print" && lstart[f.layer] == null) { lstart[f.layer] = i;
    const t = document.createElement("div"); t.className = "tick";
    t.style.left = ((f.layer - L0) / M.layers.length * 100) + "%"; t.title = "z" + f.layer; $("ticks").appendChild(t); } });
  // 每层体素数柱状条（切片高度）
  const maxC = Math.max(...M.layers.map(layerCnt), 1);
  const lb = $("layerbar"); lb.innerHTML = "";
  M.layers.forEach((lz) => {
    const e = document.createElement("i");
    e.style.height = Math.max(3, Math.round(layerCnt(lz) / maxC * 22)) + "px";
    e.dataset.z = lz; e.title = "z=" + lz + " · " + layerCnt(lz) + " 颗";
    lb.appendChild(e);
  });
  $("layertip").textContent = M.layers.map(lz => layerCnt(lz)).join(" / ");
  $("scrub").max = N - 1;
  // 说明
  $("note").innerHTML = "<b>动画说明：</b>不同打印内容走各自的精灵切片体素卷：待机 → 校准（喷头降至首层 z=" + L0 + " 点亮 z=51 扫描网十字）→ 按切片逐层打印（共 " + M.layers.length + " 层 z=" + L0 + ".." + M.l1 + "，" + M.cellTotal.toLocaleString() + " 个外壳体素按蛇形顺序逐颗吐出，新体素炽热发光并带火花）→ 层间抬层 → 固化扫描（青色固化带自下而上扫过）→ 完成（余热冷却为成品色并定格）。<br>快捷键：<kbd>空格</kbd> 播放/暂停 · <kbd>←</kbd>/<kbd>→</kbd> 逐帧 · <kbd>1</kbd>–<kbd>7</kbd> 跳阶段 · <kbd>T</kbd> 切换打印内容";
}

function selectJob(k) {
  jobKey = k; M = DATA.meta[k]; SRC = DATA.frames[k];
  N = M.n; FPS = M.fps; TOT = M.cellTotal; L0 = M.l0;
  cur = -1; loaded = false; state.acc = 0;
  buildJobUI();
  show(0);
}

function show(i) {
  cur = (i % N + N) % N;
  img.src = SRC[cur];
  const m = M.frames[cur];
  const pc = DATA.phaseC[m.phase];
  $("badge").style.setProperty("--pc", pc);
  let pz = DATA.phaseZh[m.phase];
  if (m.phase === "print") pz = "逐层打印  z=" + m.layer + " · 本层 " + layerCnt(m.layer) + " 颗";
  $("badgeTxt").textContent = pz;
  const li = m.layer ? Math.max(m.layer - L0, 0) : 0;
  $("plabel").textContent = "LAYER " + String(li).padStart(2, "0") + " / " + M.layers.length + (m.layer ? "  (z=" + m.layer + ")" : "");
  const pr = m.n / TOT;
  $("pnum").textContent = m.n.toLocaleString() + " / " + TOT.toLocaleString() + " voxels · " + Math.round(pr * 100) + "%   f" + String(cur).padStart(3, "0") + " " + (cur / FPS).toFixed(1) + "s";
  $("fill").style.width = (pr * 100) + "%";
  $("phead").style.left = (pr * 100) + "%";
  $("scrub").value = cur;
  $("fno").textContent = "f" + String(cur).padStart(3, "0") + " / " + (N - 1) + "   " + (cur / FPS).toFixed(2) + " s";
  // 柱状条高亮
  const bars = $("layerbar").children;
  for (let k = 0; k < bars.length; k++) {
    const lz = +bars[k].dataset.z;
    bars[k].classList.toggle("done", m.layer > lz || m.phase === "finish" || m.phase === "done");
    bars[k].classList.toggle("on", m.layer === lz && m.phase === "print");
  }
}

function tick(now) {
  const dt = Math.min(now - last, 120); last = now;
  if (state.playing) {
    state.acc += dt * state.speed;
    const dur = 1000 / FPS;
    if (state.acc >= dur) {
      const step = Math.floor(state.acc / dur); state.acc -= step * dur;
      let nx = cur + step;
      if (nx >= N) {
        if (state.loop) nx = nx % N;
        else { nx = N - 1; state.playing = false; $("play").textContent = "▶ 播放"; }
      }
      if (nx !== cur) show(nx);
    }
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);
$("play").onclick = () => { state.playing = !state.playing; state.acc = 0; $("play").textContent = state.playing ? "⏸ 暂停" : "▶ 播放"; last = performance.now(); };
$("scrub").oninput = (e) => { state.playing = false; $("play").textContent = "▶ 播放"; show(+e.target.value); };
document.querySelectorAll(".spd").forEach((b) => b.onclick = () => {
  state.speed = +b.dataset.s; document.querySelectorAll(".spd").forEach((x) => x.classList.toggle("on", x === b));
});
$("loop").onclick = () => { state.loop = !state.loop; $("loop").classList.toggle("on", state.loop); };
document.addEventListener("keydown", (e) => {
  if (e.target && e.target.tagName === "INPUT") return;
  if (e.code === "Space") { e.preventDefault(); $("play").click(); }
  if (e.key === "ArrowRight") { state.playing = false; $("play").textContent = "▶ 播放"; show(cur + 1); }
  if (e.key === "ArrowLeft") { state.playing = false; $("play").textContent = "▶ 播放"; show(cur - 1); }
  if (e.key === "t" || e.key === "T") { const ks = DATA.order; selectJob(ks[(ks.indexOf(jobKey) + 1) % ks.length]); }
  const k = +e.key;
  if (k >= 1 && k <= jump.length) { show(jump[k - 1].i); }
});
// 截图锚点：#t=vehicle&f=60&paused
(function () {
  const h = location.hash.replace(/^#/, "");
  let wantKey = null, wantF = 0;
  const ht = h.match(/t=([a-z]+)/), hf = h.match(/f=(\d+)/);
  if (ht && DATA.order.includes(ht[1])) wantKey = ht[1];
  if (hf) wantF = +hf[1];
  if (h.includes("paused") || hf) { state.playing = false; $("play").textContent = "▶ 播放"; }
  if (wantKey) jobKey = wantKey;
  selectJob(jobKey);
  if (hf) setTimeout(() => show(wantF), 300);
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    args = sys.argv[1:]
    keys = [t["key"] for t in TARGETS]
    if "--target" in args:
        i = args.index("--target"); keys = args[i + 1].split(","); args = args[:i] + args[i + 2:]
    what = args or ["sheet", "gif", "mp4", "web"]
    for k in keys:
        j = job(k)
        if "sheet" in what: sheet(j)
        if "gif" in what: gif(j)
        if "mp4" in what: mp4(j)
    if "web" in what: web([t["key"] for t in TARGETS])