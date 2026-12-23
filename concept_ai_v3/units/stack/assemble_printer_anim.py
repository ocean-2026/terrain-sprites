#!/usr/bin/env python3
"""3D 激光打印工厂 · 逐层打印动画 装配：
  sheet  → printer_print_sheet.png（10 关键帧联系表，带舞台+HUD）
  gif    → printer_anim.gif（560 宽，暗底舞台 + 烘焙 HUD）
  mp4    → printer_anim.mp4（1120×994 @12fps h264）
  web    → printer_anim_viewer.html（单文件自包含：RGBA 帧 webp 内嵌 + DOM HUD + 播放/拖动/倍速/阶段跳转）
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
FR = ANIM / "printer_frames"
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

META = json.load(open(FR / "frames_meta.json", encoding="utf-8"))
N = META["n"]
FPS = META["fps"]
CELL_TOTAL = META["cell_total"]
LAYERS = META["layers"]
FW, FH = 1120, 994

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
            # 中央顶部柔光
            dx = (x - w * 0.5) / (w * 0.62); dy = (y - h * 0.18) / (h * 0.72)
            d = math.exp(-(dx * dx + dy * dy) * 1.6)
            rr = min(255, r + int(18 * d)); gg = min(255, g + int(34 * d)); bb = min(255, b + int(50 * d))
            # 暗角
            vx = (x - w * 0.5) / (w * 0.5); vy = (y - h * 0.5) / (h * 0.5)
            v = max(0.0, 1.0 - 0.28 * (vx * vx + vy * vy) ** 1.3)
            px[x, y] = (int(rr * v), int(gg * v), int(bb * v))
    d = ImageDraw.Draw(stage, "RGBA")
    # 蓝图网格（细 46px，粗 184px）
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


def draw_hud(img, fi, m):
    """在 RGB 图上烘焙 HUD（左上标题、右上阶段徽章、底部进度）。"""
    img.paste(SCRIM, (0, 0), SCRIM)
    d = ImageDraw.Draw(img, "RGBA")
    ph = m["phase"]; layer = m["layer"]; ns = m["n_solid"]
    pc = PHASE_C[ph]
    fb = ImageFont.truetype(FONT_B, 27)
    fs = ImageFont.truetype(FONT_R, 15)
    fm = ImageFont.truetype(FONT_B, 22)
    fst = ImageFont.truetype(FONT_B, 15)
    # 左上标题
    d.rectangle([34, 30, 41, 74], fill=(91, 224, 234, 255))
    d.text((56, 24), "3D LASER PRINT FACTORY", font=fb, fill=(236, 248, 252, 255))
    d.text((56, 58), "逐层激光打印动画 · printer_factory_rig · 96×96×72 vx · 6 层 rig · 目标：小坦克（2,199 外壳体素）", font=fs, fill=(140, 172, 192, 255))
    # 右上阶段徽章
    pz = PHASE_ZH.get(ph, ph)
    if ph == "print":
        pz = f"逐层打印  z={layer}"
    tw = d.textlength(pz, font=fm)
    bx1 = FW - 34; bx0 = bx1 - int(tw) - 44
    rrect(d, [bx0, 28, bx1, 66], 8, fill=(8, 18, 28, 215), outline=pc + (220,), width=2)
    d.ellipse([bx0 + 13, 41, bx0 + 25, 53], fill=pc + (255,))
    d.text((bx0 + 33, 33), pz, font=fm, fill=pc + (255,))
    # 底部：进度条
    pr = ns / CELL_TOTAL
    d.text((36, 934), f"LAYER {max(layer - 5, 0):02d} / {len(LAYERS)}" + (f"  (z={layer})" if layer else ""), font=fst, fill=(190, 225, 236, 255))
    rt = f"{ns:,} / {CELL_TOTAL:,} voxels · {int(round(pr * 100)):3d}%   f{fi:03d}/{N - 1}  {fi / FPS:4.1f}s"
    d.text((FW - 36 - d.textlength(rt, font=fs), 935), rt, font=fs, fill=(150, 182, 200, 255))
    x0, y0, x1, y1 = 36, 960, FW - 36, 970
    rrect(d, [x0, y0, x1, y1], 5, fill=(18, 34, 48, 230), outline=(30, 60, 82, 255), width=1)
    fx = x0 + int((x1 - x0) * pr)
    if fx > x0 + 4:
        rrect(d, [x0, y0, fx, y1], 5, fill=(91, 224, 234, 255))
        d.ellipse([fx - 9, y0 - 5, fx + 9, y1 + 5], fill=(230, 252, 255, 255), outline=(91, 224, 234, 255), width=2)
    # 阶段刻度（打印阶段各层边界）
    for f in META["frames"]:
        if f["phase"] == "print" and f["layer"] == 6 and f["i"] > 0 and META["frames"][f["i"] - 1]["phase"] != "print":
            tx = x0 + int((x1 - x0) * f["n_solid"] / CELL_TOTAL)
            d.line([(tx, y0 - 3), (tx, y0)], fill=(255, 190, 90, 200), width=1)
    return img


def comp_frame(fi, with_hud=True):
    im = STAGE.copy()
    fr = Image.open(FR / f"f_{fi:03d}.png").convert("RGBA")
    im.paste(fr, (0, 0), fr)
    if with_hud:
        draw_hud(im, fi, META["frames"][fi])
    return im


# ---------------- sheet ----------------
KEYS = [0, 11, 20, 30, 50, 65, 75, 90, 102, 118]


def key_label(fi):
    m = META["frames"][fi]
    ph = m["phase"]; lz = m["layer"]
    if ph == "idle": return "待机：横梁停在原位，扫描网休眠"
    if ph == "calib": return "校准：喷头降至首层 z=6，十字点亮"
    if ph == "print": return f"逐层打印 z={lz}：蛇形走位，体素逐颗吐出"
    if ph == "hop": return f"抬层：横梁上抬，拖链随行"
    if ph == "finish": return "固化扫描：抬头回位，青色固化带扫过"
    return "完成：余热冷却为成品色，定格"


def sheet():
    cols, pad, cw, ch, cap = 4, 16, 560, 497, 40
    rows = (len(KEYS) + cols - 1) // cols
    W = cols * cw + (cols + 1) * pad
    H = rows * (ch + cap) + (rows + 1) * pad
    im = Image.new("RGB", (W, H), (10, 14, 22))
    d = ImageDraw.Draw(im)
    for i, fi in enumerate(KEYS):
        r, c = divmod(i, cols)
        x = pad + c * (cw + pad); y = pad + r * (ch + cap + pad)
        im.paste(comp_frame(fi).resize((cw, ch), Image.LANCZOS), (x, y))
        txt = f"f{fi:03d} {fi / FPS:4.1f}s  {key_label(fi)}"
        fs = 19
        f = ImageFont.truetype(FONT_B, fs)
        while d.textlength(txt, font=f) > cw - 6 and fs > 13:
            fs -= 1; f = ImageFont.truetype(FONT_B, fs)
        d.text((x + 4, y + ch + 8), txt, font=f, fill=(235, 220, 150))
    out = ANIM / "printer_print_sheet.png"
    im.save(out)
    print("sheet", out.name, im.size)


# ---------------- gif ----------------
def gif(width=480, colors=160):
    h = int(round(FH * width / FW / 2)) * 2
    frames = [comp_frame(fi).resize((width, h), Image.LANCZOS) for fi in range(N)]
    pal = frames[70].quantize(colors=colors, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.NONE) for f in frames]
    out = ANIM / "printer_anim.gif"
    q[0].save(out, save_all=True, append_images=q[1:], duration=int(1000 / FPS), loop=0, optimize=False)
    print("gif", out.name, out.stat().st_size, (width, h))


# ---------------- mp4 ----------------
def mp4():
    out = ANIM / "printer_anim.mp4"
    tmp = ANIM / "_printer_tmp_frames"
    tmp.mkdir(exist_ok=True)
    for fi in range(N):
        comp_frame(fi).save(tmp / f"c_{fi:03d}.png")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0",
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


def web():
    # 舞台背景（无 HUD）一张 + 每帧 RGBA webp
    stage_url = b64w(STAGE, quality=86, method=5)
    FW2, FH2 = 896, 795
    frames = [b64w(Image.open(FR / f"f_{fi:03d}.png").convert("RGBA").resize((FW2, FH2), Image.LANCZOS), quality=66, method=6) for fi in range(N)]
    meta = {
        "n": N, "fps": FPS, "cellTotal": CELL_TOTAL, "layers": LAYERS,
        "frames": [{"i": m["i"], "phase": m["phase"], "layer": m["layer"], "n": m["n_solid"]} for m in META["frames"]],
        "phaseZh": PHASE_ZH, "phaseC": {k: "#%02x%02x%02x" % v for k, v in PHASE_C.items()},
    }
    html = HTML_TMPL.replace("__STAGE__", stage_url).replace("__META__", json.dumps(meta, ensure_ascii=False)).replace("__FRAMES__", json.dumps(frames))
    out = ANIM / "printer_anim_viewer.html"
    out.write_text(html, encoding="utf-8")
    print("web", out.name, out.stat().st_size)


HTML_TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>3D 激光打印工厂 · 逐层打印动画</title>
<style>
  :root { --bg:#05090f; --panel:#0a141f; --line:#1a3044; --cy:#5be0ea; --pk:#ff78be; --am:#ffbe5a; --gr:#78f0aa; --txt:#d5e6ef; --dim:#7d9bb0; }
  * { box-sizing:border-box; }
  html,body { margin:0; background:var(--bg); color:var(--txt); font-family: ui-monospace,"SFMono-Regular",Menlo,Consolas,"Noto Sans Mono CJK SC",monospace; }
  body { background: radial-gradient(1100px 520px at 50% -8%, #0d2030 0%, #05090f 62%); min-height:100vh; padding: 18px 14px 40px; }
  .wrap { max-width: 1140px; margin: 0 auto; }
  h1 { font-size: 18px; letter-spacing:.06em; margin: 0 0 4px; color:#effaff; }
  h1 small { color: var(--cy); margin-left: 8px; font-weight: 600; }
  .sub { color: var(--dim); font-size: 12px; margin-bottom: 12px; }
  .stageWrap { position: relative; width: 100%; aspect-ratio: 1120 / 994; border: 1px solid #17364c; border-radius: 10px; overflow: hidden;
    background: #070b12 url(__STAGE__) center/100% 100% no-repeat; box-shadow: 0 18px 60px rgba(0,0,0,.6), 0 0 0 1px rgba(91,224,234,.07); }
  #frame { position:absolute; inset:0; width:100%; height:100%; image-rendering: auto; display:block; }
  .hud { position:absolute; inset:0; pointer-events:none; }
  .hud .scrimTop { position:absolute; left:0; right:0; top:0; height:15%; background: linear-gradient(180deg, rgba(5,10,16,.84), rgba(5,10,16,0)); }
  .hud .scrimBot { position:absolute; left:0; right:0; bottom:0; height:11%; background: linear-gradient(0deg, rgba(5,10,16,.88), rgba(5,10,16,0)); }
  .hud .bar { position:absolute; left:3.1%; top:2.6%; width:5px; height:4.6%; background:var(--cy); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .title { position:absolute; left:5%; top:2.2%; font-size: clamp(13px, 2.1vw, 27px); font-weight: 700; letter-spacing:.04em; color:#eefaff; text-shadow: 0 2px 10px rgba(0,0,0,.7); }
  .hud .sub2 { position:absolute; left:5%; top:6.4%; font-size: clamp(8px, 1.12vw, 14px); color:#8fb4c8; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .badge { position:absolute; right:3%; top:2.8%; display:flex; align-items:center; gap:8px; padding: .45em .85em; border-radius: 8px;
    background: rgba(8,18,28,.82); border: 1.5px solid var(--pc, #5be0ea); color: var(--pc, #5be0ea); font-weight:700; font-size: clamp(10px, 1.6vw, 20px);
    box-shadow: 0 0 18px -6px var(--pc, #5be0ea); }
  .hud .dot { width:.62em; height:.62em; border-radius:50%; background: var(--pc, #5be0ea); box-shadow: 0 0 10px var(--pc, #5be0ea); animation: pulse 1s infinite alternate; }
  @keyframes pulse { from { opacity:.45; transform: scale(.86);} to { opacity:1; transform: scale(1.08);} }
  .hud .plabel { position:absolute; left:3.2%; bottom:5.2%; font-size: clamp(8px, 1.12vw, 14px); font-weight:700; color:#c2e2ee; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .pnum { position:absolute; right:3.2%; bottom:5.2%; font-size: clamp(8px, 1.05vw, 13px); color:#93b6ca; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .track { position:absolute; left:3.2%; right:3.2%; bottom:1.6%; height: 1.1%; min-height: 6px; border-radius: 99px; background: rgba(18,34,48,.92);
    border: 1px solid rgba(40,80,110,.85); overflow: visible; }
  .hud .fill { position:absolute; left:0; top:0; bottom:0; border-radius: 99px; background: linear-gradient(90deg, #2fb4c4, #5be0ea); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .head { position:absolute; top:50%; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius:50%; background:#eefdff; border: 2px solid var(--cy); box-shadow: 0 0 14px var(--cy); }
  .hud .tick { position:absolute; top:-4px; width:1.5px; height:4px; background: rgba(255,190,90,.8); }
  .hud .tick span { display:none; }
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
</style>
</head>
<body>
<div class="wrap">
  <h1>3D LASER PRINT FACTORY <small>逐层激光打印动画</small></h1>
  <div class="sub">printer_factory_rig · 96×96×72 vx · 6 层 rig（L5 龙门在该动画中由程序重建，L4 扫描网随喷头点亮十字高亮）· 121 帧 @12 fps ≈ 10.1 s · 打印物：小坦克 2,199 外壳体素（z=6..19）</div>
  <div class="stageWrap" id="stage">
    <img id="frame" alt="printer anim frame">
    <div class="hud">
      <div class="scrimTop"></div><div class="scrimBot"></div>
      <div class="bar"></div>
      <div class="title">3D LASER PRINT FACTORY</div>
      <div class="sub2">逐层激光打印动画 · printer_factory_rig · 96×96×72 vx · 6 层 rig · 目标：小坦克（2,199 外壳体素）</div>
      <div class="badge" id="badge"><span class="dot"></span><span id="badgeTxt">待机</span></div>
      <div class="plabel" id="plabel">LAYER 00 / 14</div>
      <div class="pnum" id="pnum">0 / 2,199 voxels · 0%</div>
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
    <div class="note">
      <b>动画说明：</b>待机 8 帧 → 校准 8 帧（喷头降至首层并点亮 z=51 扫描网十字）→ 逐层打印 53 帧（喷头按蛇形顺序在 14 层 z=6..19 上逐颗吐出 2,199 个外壳体素，新体素炽热发光并带火花）→ 层间抬层 26 帧（横梁上抬 1 层、拖链随行）→ 固化扫描 14 帧（打印头回位、青色固化带自下而上扫过全件）→ 完成 10 帧（余热冷却为成品色并定格）。<br>
      快捷键：<kbd>空格</kbd> 播放/暂停 · <kbd>←</kbd>/<kbd>→</kbd> 逐帧 · <kbd>1</kbd>–<kbd>6</kbd> 跳阶段
    </div>
  </div>
</div>
<script>
const META = __META__;
const SRC = __FRAMES__;
const N = META.n, FPS = META.fps, TOT = META.cellTotal;
const img = document.getElementById("frame"); let cur = -1;
const $ = (id) => document.getElementById(id);
const imgs = [];
let loaded = 0;
// 预加载（解码到 Image 对象数组，逐帧用时零等待）
SRC.forEach((u, i) => { const im = new Image(); im.onload = () => { loaded++; if (i === 0) show(0); }; im.src = u; imgs.push(im); });
function show(i) {
  cur = (i % N + N) % N;
  img.src = SRC[cur];
  const m = META.frames[cur];
  const pc = META.phaseC[m.phase];
  $("badge").style.setProperty("--pc", pc);
  let pz = META.phaseZh[m.phase]; if (m.phase === "print") pz = "逐层打印  z=" + m.layer;
  $("badgeTxt").textContent = pz;
  const lz = Math.max(m.layer - 5, 0);
  $("plabel").textContent = "LAYER " + String(lz).padStart(2, "0") + " / " + META.layers.length + (m.layer ? "  (z=" + m.layer + ")" : "");
  const pr = m.n / TOT;
  $("pnum").textContent = m.n.toLocaleString() + " / " + TOT.toLocaleString() + " voxels · " + Math.round(pr * 100) + "%   f" + String(cur).padStart(3, "0") + " " + (cur / FPS).toFixed(1) + "s";
  $("fill").style.width = (pr * 100) + "%";
  $("phead").style.left = (pr * 100) + "%";
  $("scrub").value = cur;
  $("fno").textContent = "f" + String(cur).padStart(3, "0") + " / " + (N - 1) + "   " + (cur / FPS).toFixed(2) + " s";
}
// 阶段 chips + 刻度
const segs = [];
META.frames.forEach((f, i) => {
  const key = f.phase;
  if (!segs.length || segs[segs.length - 1].phase !== key) segs.push({ phase: key, a: i, b: i });
  else segs[segs.length - 1].b = i;
});
const jump = [
  { name: "待机", color: META.phaseC.idle, i: 0 },
  { name: "校准", color: META.phaseC.calib, i: 8 },
  { name: "打印 z6", color: META.phaseC.print, i: 16 },
  { name: "打印 z14", color: META.phaseC.print, i: 67 },
  { name: "打印 z19", color: META.phaseC.print, i: 94 },
  { name: "固化扫描", color: META.phaseC.finish, i: 97 },
  { name: "完成", color: META.phaseC.done, i: 111 },
];
jump.forEach((j, k) => {
  const b = document.createElement("button");
  b.innerHTML = '<span class="c" style="background:' + j.color + '"></span>' + j.name;
  b.onclick = () => { show(j.i); last = performance.now(); };
  $("chips").appendChild(b);
});
META.frames.forEach((f, i) => {
  if (f.phase === "print" && i > 0 && META.frames[i - 1].phase !== "print") {
    const t = document.createElement("div"); t.className = "tick";
    t.style.left = (f.layer - 6) / META.layers.length * 100 + "%";
    t.title = "z" + f.layer;
    $("ticks").appendChild(t);
  }
});

// 播放控制
const state = { playing: true, speed: 1, loop: true, acc: 0 };
let last = performance.now();
function tick(now) {
  const dt = Math.min(now - last, 120); last = now;
  if (state.playing && loaded >= N) {
    state.acc += dt;
    const dur = 1000 / FPS / state.speed;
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
$("scrub").max = N - 1;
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
  const k = +e.key;
  if (k >= 1 && k <= jump.length) { show(jump[k - 1].i); }
});
// 截图锚点：#f=NN 停在该帧；#paused
if (location.hash.includes("paused")) { state.playing = false; $("play").textContent = "▶ 播放"; }
const fm = location.hash.match(/f=(\d+)/);
if (fm) { state.playing = false; $("play").textContent = "▶ 播放"; window.addEventListener("load", () => show(+fm[1])); setTimeout(() => show(+fm[1]), 400); }
</script>
</body>
</html>
"""

if __name__ == "__main__":
    what = sys.argv[1:] or ["sheet", "gif", "mp4", "web"]
    if "sheet" in what: sheet()
    if "gif" in what: gif()
    if "mp4" in what: mp4()
    if "web" in what: web()