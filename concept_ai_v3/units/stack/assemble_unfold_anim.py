#!/usr/bin/env python3
"""折叠集装箱展开动画装配（yard / printer 双目标）：
  sheet → unfold_<t>_anim_sheet.png（10 关键帧联系表）
  gif   → unfold_<t>_anim.gif（480 宽，烘焙 HUD）
  mp4   → unfold_<t>_anim.mp4（1124×914 @12fps h264）
  web   → unfold_<t>_anim_viewer.html（单文件自包含：DOM HUD + 播放/拖动/倍速/阶段跳转）
用法：python3 assemble_unfold_anim.py yard|printer [sheet|gif|mp4|web]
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

ORDER = ["idle", "unlock", "lid", "wall", "morph", "rise", "done"]

TARGETS = {
    "yard": dict(prefix="unfold_yard", src="unfold_yard_frames", en="ALLIED CONSTRUCTION YARD",
                 zh="盟军建造场 · 折叠集装箱展开动画",
                 line="盟军建造场 · yard_container_rig（11 铰接件，箱体 28×52×28 vx < 运输车 78×33×54）→ construction_yard_rig（6 层 136×136×64）",
                 sub2="20×52×28 vx 折叠集装箱（小于运输车）→ 四壁外翻 + 顶盖下折 → 溶解 → 基座铺开 → 逐层生长成 6 层盟军建造场",
                 done="盟军建造场建成",
                 note="<b>动画说明：</b>折叠集装箱静置（闭合，四角扭转锁锁住；体型 28×52×28 vx，明显小于运输车 78×33×54 vx）→ 四角扭转锁绕 z 轴旋转 75° 解锁（琥珀锁灯亮起）→ 顶盖双扇绕长边铰链下折 100°（parent 跟随长边壁）→ 四壁绕底边铰链外翻 90°（wall_l −90° / wall_r +90° / wall_f +90° / wall_b −90°），顶盖随 parent 一同平铺落地 → 集装箱体素全息溶解的同时，建筑 L1 基座自中心向外径向铺开（前沿体素热色发光）→ 主体自下而上逐层生长（前沿 3% 体素置热色 + emissive 发光）→ 建成定格，灯光呼吸。<br>快捷键：<kbd>空格</kbd> 播放/暂停 · <kbd>←</kbd>/<kbd>→</kbd> 逐帧 · <kbd>1</kbd>–<kbd>7</kbd> 跳阶段"),
    "printer": dict(prefix="unfold_printer", src="unfold_printer_frames", en="3D LASER PRINTING FACTORY",
                    zh="3D 打印厂 · 折叠集装箱展开动画",
                    line="3D 打印厂 · printer_container_rig（11 铰接件，箱体 28×52×28 vx < 运输车 78×33×54）→ printer_factory_rig（6 层 96×96×72）",
                    sub2="28×52×28 vx 折叠集装箱（小于运输车）→ 四壁外翻 + 顶盖下折 → 溶解 → 基座铺开 → 逐层生长成 6 层 3D 打印厂",
                    done="3D 打印厂建成",
                    note="<b>动画说明：</b>折叠集装箱静置（闭合，四角扭转锁锁住；体型 28×52×28 vx，明显小于运输车 78×33×54 vx）→ 四角扭转锁绕 z 轴旋转 75° 解锁（琥珀锁灯亮起）→ 顶盖双扇绕长边铰链下折 100°（parent 跟随长边壁）→ 四壁绕底边铰链外翻 90°，顶盖随 parent 一同平铺落地 → 集装箱体素全息溶解的同时，打印厂 L1 基座自中心向外径向铺开（前沿体素青色热光）→ 四角格构立柱 / 玻璃幕墙 / 顶部桁架 / 中置横梁 / 细节自下而上逐层生长（前沿体素发光）→ 建成定格，打印厂灯光呼吸。<br>快捷键：<kbd>空格</kbd> 播放/暂停 · <kbd>←</kbd>/<kbd>→</kbd> 逐帧 · <kbd>1</kbd>–<kbd>7</kbd> 跳阶段"),
}


class Ctx:
    def __init__(self, tgt):
        self.tg = TARGETS[tgt]
        self.src_dir = ANIM / self.tg["src"]
        self.meta = json.load(open(self.src_dir / "frames_meta.json", encoding="utf-8"))
        self.frames = self.meta["frames"]
        self.N = self.meta["n"]; self.FPS = self.meta["fps"]; self.FW = self.meta["fw"]; self.FH = self.meta["fh"]
        self.phase_zh = self.meta["phase_zh"]
        self.phase_c = {k: tuple(v) for k, v in self.meta["phase_c"].items()}
        self.seg = {}
        for i, f in enumerate(self.frames):
            self.seg.setdefault(f["phase"], [i, i])[1] = i
        self.sub2 = f"{self.tg['zh']} · {self.N} 帧 @12 fps ≈ {self.N / self.FPS:.1f} s"
        # 状态栏宽（4px 额外边距由渲染画布给出）

    def detail_txt(self, m):
        ph = m["phase"]
        if ph == "idle": return "集装箱闭合（28×52×28 vx，小于运输车）· 四角锁锁定"
        if ph == "unlock": return f"四角扭转锁 {m['locks'][0]:.0f}° / 75°（绕 z 轴）"
        if ph == "lid": return f"顶盖双扇下折 {m['lid']:.0f}° / 100°"
        if ph == "wall": return f"四壁外翻 {m['wall']:.0f}° / 90° · 顶盖随 parent 落地"
        if ph == "morph": return f"溶解 {m['dis'] * 100:.0f}% ⇄ 基座径向铺开 {m['base_p'] * 100:.0f}%"
        if ph == "rise": return f"逐层生长 {m['rise_q'] * 100:.0f}% · 前沿体素发光"
        return self.tg["done"] + " · 灯火呼吸定格"

    def key_labels(self, fi):
        m = self.frames[fi]; ph = m["phase"]
        if ph == "idle": return "静置：闭合集装箱（28×52×28 vx）"
        if ph == "unlock": return "解锁：四角扭转锁绕 z 轴转 75°"
        if ph == "lid": return f"顶盖下折 {m['lid']:.0f}°/100°（随长边壁）"
        if ph == "wall": return f"四壁外翻 {m['wall']:.0f}°/90°：平铺为十字底板"
        if ph == "morph": return f"溶解 {m['dis'] * 100:.0f}% ⇄ 基座铺开 {m['base_p'] * 100:.0f}%"
        if ph == "rise": return f"逐层生长 {m['rise_q'] * 100:.0f}%：前沿发光"
        return self.tg["done"] + "：全部六层完成"


def make_stage(w, h, cell=46):
    stage = Image.new("RGB", (w, h), (7, 11, 18))
    px = stage.load()
    for y in range(h):
        t = y / (h - 1)
        r = int(12 + 6 * (1 - t)); gg0 = int(19 + 12 * (1 - t)); b = int(30 + 22 * (1 - t))
        for x in range(w):
            dx = (x - w * 0.5) / (w * 0.62); dy = (y - h * 0.18) / (h * 0.72)
            d = math.exp(-(dx * dx + dy * dy) * 1.6)
            rr = min(255, r + int(18 * d)); gg = min(255, gg0 + int(34 * d)); bb = min(255, b + int(50 * d))
            vx = (x - w * 0.5) / (w * 0.5); vy = (y - h * 0.5) / (h * 0.5)
            v = max(0.0, 1.0 - 0.28 * (vx * vx + vy * vy) ** 1.3)
            px[x, y] = (int(rr * v), int(gg * v), int(bb * v))
    d = ImageDraw.Draw(stage, "RGBA")
    for x in range(0, w, cell):
        a = 16 if (x % (cell * 4)) else 30
        d.line([(x, 0), (x, h)], fill=(90, 180, 210, a), width=1)
    for y in range(0, h, cell):
        a = 16 if (y % (cell * 4)) else 30
        d.line([(0, y), (w, y)], fill=(90, 180, 210, a), width=1)
    return stage


def make_scrim(w, h):
    sc = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = sc.load()
    th = int(h * 0.126)
    for y in range(th):
        a = int(158 * (1 - y / th) ** 1.25)
        for x in range(w): px[x, y] = (5, 10, 16, a)
    bh = int(h * 0.092)
    for y in range(h - bh, h):
        a = int(182 * ((y - (h - bh)) / bh) ** 1.1)
        for x in range(w): px[x, y] = (5, 10, 16, a)
    return sc


_FONTS = {}


def font(name, size):
    k = (name, size)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(name, size)
    return _FONTS[k]


def rrect(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)


class Assembler:
    def __init__(self, tgt):
        self.C = Ctx(tgt)
        C = self.C
        self.stage = make_stage(C.FW, C.FH)
        self.scrim = make_scrim(C.FW, C.FH)

    def draw_hud(self, img, fi):
        C = self.C
        ctx = C.frames[fi]
        img.paste(self.scrim, (0, 0), self.scrim)
        d = ImageDraw.Draw(img, "RGBA")
        ph = ctx["phase"]
        pc = C.phase_c[ph]
        fb = font(FONT_B, 27); fs = font(FONT_R, 15); fm = font(FONT_B, 22); fst = font(FONT_B, 15)
        d.rectangle([34, 30, 41, 74], fill=(91, 224, 234, 255))
        d.text((56, 24), C.tg["en"], font=fb, fill=(236, 248, 252, 255))
        d.text((56, 58), C.sub2, font=fs, fill=(140, 172, 192, 255))
        pz = C.phase_zh.get(ph, ph)
        tw = d.textlength(pz, font=fm)
        bx1 = C.FW - 34; bx0 = bx1 - int(tw) - 44
        rrect(d, [bx0, 28, bx1, 66], 8, fill=(8, 18, 28, 215), outline=pc + (220,), width=2)
        d.ellipse([bx0 + 13, 41, bx0 + 25, 53], fill=pc + (255,))
        d.text((bx0 + 33, 33), pz, font=fm, fill=pc + (255,))
        st = ORDER.index(ph) + 1
        d.text((36, C.FH - 105), f"STAGE {st:02d} / {len(ORDER):02d}   {C.detail_txt(ctx)}", font=fst, fill=(190, 225, 236, 255))
        pr = ctx["prog"]
        rt = f"{int(round(pr * 100)):3d}%   f{fi:03d}/{C.N - 1}  {fi / C.FPS:4.1f}s"
        d.text((C.FW - 36 - d.textlength(rt, font=fs), C.FH - 104), rt, font=fs, fill=(150, 182, 200, 255))
        x0, y0, x1, y1 = 36, C.FH - 76, C.FW - 36, C.FH - 66
        rrect(d, [x0, y0, x1, y1], 5, fill=(18, 34, 48, 230), outline=(30, 60, 82, 255), width=1)
        fx = x0 + int((x1 - x0) * pr)
        if fx > x0 + 4:
            rrect(d, [x0, y0, fx, y1], 5, fill=(91, 224, 234, 255))
            d.ellipse([fx - 9, y0 - 5, fx + 9, y1 + 5], fill=(230, 252, 255, 255), outline=(91, 224, 234, 255), width=2)
        for phz in ORDER:
            a, b = C.seg[phz]
            tx = x0 + int((x1 - x0) * a / (C.N - 1))
            d.line([(tx, y0 - 4), (tx, y0 - 1)], fill=C.phase_c[phz] + (230,), width=2)
        return img

    def comp_frame(self, fi, with_hud=True):
        C = self.C
        im = self.stage.copy()
        fr = Image.open(C.src_dir / f"f_{fi:03d}.png").convert("RGBA")
        im.paste(fr, (0, 0), fr)
        if with_hud:
            self.draw_hud(im, fi)
        return im

    # ---------------- sheet ----------------
    def key_frames(self):
        s = self.C.seg
        def mid(p):
            a, b = s[p]; return (a + b) // 2
        ks = [mid("idle"), mid("unlock"), mid("lid"), mid("wall"), s["wall"][1], mid("morph"), s["morph"][1],
              mid("rise"), s["rise"][1], mid("done")]
        out = []
        for k in ks:
            if k not in out: out.append(k)
        return out

    def sheet(self):
        C = self.C
        ks = self.key_frames()
        cols = 5; pad, cw = 16, 400
        ch = int(round(cw * C.FH / C.FW)); cap = 44
        rows = (len(ks) + cols - 1) // cols
        W = cols * cw + (cols + 1) * pad
        H = rows * (ch + cap) + (rows + 1) * pad
        im = Image.new("RGB", (W, H), (10, 14, 22))
        d = ImageDraw.Draw(im)
        for i, fi in enumerate(ks):
            r, c = divmod(i, cols)
            x = pad + c * (cw + pad); y = pad + r * (ch + cap + pad)
            im.paste(self.comp_frame(fi).resize((cw, ch), Image.LANCZOS), (x, y))
            txt = f"f{fi:03d} {fi / C.FPS:4.1f}s  {C.key_labels(fi)}"
            fs = 18; f = font(FONT_B, fs)
            while d.textlength(txt, font=f) > cw - 6 and fs > 12:
                fs -= 1; f = font(FONT_B, fs)
            d.text((x + 2, y + ch + 9), txt, font=f, fill=(235, 220, 150))
        out = ANIM / f"{C.tg['prefix']}_anim_sheet.png"
        im.save(out)
        print("sheet", out.name, im.size)

    # ---------------- gif ----------------
    def gif(self, width=480, colors=160):
        C = self.C
        h = int(round(C.FH * width / C.FW / 2)) * 2
        frames = [self.comp_frame(fi).resize((width, h), Image.LANCZOS) for fi in range(C.N)]
        pal = frames[C.seg["rise"][0] + 10].quantize(colors=colors, method=Image.MEDIANCUT)
        q = [f.quantize(palette=pal, dither=Image.NONE) for f in frames]
        out = ANIM / f"{C.tg['prefix']}_anim.gif"
        q[0].save(out, save_all=True, append_images=q[1:], duration=int(1000 / C.FPS), loop=0, optimize=False)
        print("gif", out.name, out.stat().st_size, (width, h))

    # ---------------- mp4 ----------------
    def mp4(self):
        C = self.C
        out = ANIM / f"{C.tg['prefix']}_anim.mp4"
        tmp = Path(f"/tmp/{C.tg['prefix']}_comp")
        tmp.mkdir(parents=True, exist_ok=True)
        for fi in range(C.N):
            self.comp_frame(fi).save(tmp / f"c_{fi:03d}.png")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(C.FPS), "-start_number", "0",
               "-i", str(tmp / "c_%03d.png"), "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-c:v", "libx264",
               "-preset", "slow", "-crf", "18", "-g", "12", "-bf", "0", "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
        for p in tmp.iterdir():
            p.unlink()
        tmp.rmdir()
        print("mp4", out.name, out.stat().st_size)

    # ---------------- 交互 HTML ----------------
    def web(self, W2=760, q=60):
        C = self.C
        H2 = int(round(W2 * C.FH / C.FW / 2)) * 2
        frames = []
        for fi in range(C.N):
            im = self.stage.copy()
            fr = Image.open(C.src_dir / f"f_{fi:03d}.png").convert("RGBA")
            im.paste(fr, (0, 0), fr)
            bio = io.BytesIO(); im.resize((W2, H2), Image.LANCZOS).save(bio, "WEBP", quality=q, method=6)
            frames.append("data:image/webp;base64," + base64.b64encode(bio.getvalue()).decode())
        fm = []
        for m in C.frames:
            fm.append({"phase": m["phase"], "k": round(m["k"], 3), "lock": round(m["locks"][0], 0), "lid": round(m["lid"], 0),
                       "wall": round(m["wall"], 0), "dis": round(m["dis"], 3), "bp": round(m["base_p"], 3), "rq": round(m["rise_q"], 3)})
        meta = {"n": C.N, "fps": C.FPS, "sub2": C.sub2, "order": ORDER, "frames": fm, "done": C.tg["done"], "line": C.tg["line"]}
        payload = {"meta": meta, "frames": frames, "phaseZh": C.phase_zh,
                   "phaseC": {k: "#%02x%02x%02x" % v for k, v in C.phase_c.items()},
                   "titleEn": C.tg["en"], "titleZh": C.tg["zh"], "note": C.tg["note"]}
        html = (HTML_TMPL.replace("__CW__", str(C.FW)).replace("__CH__", str(C.FH))
                .replace("__TITLE__", C.tg["zh"]).replace("__DATA__", json.dumps(payload, ensure_ascii=False)))
        out = ANIM / f"{C.tg['prefix']}_anim_viewer.html"
        out.write_text(html, encoding="utf-8")
        print("web", out.name, round(out.stat().st_size / 1e6, 2), "MB", "frame", (W2, H2))


HTML_TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --bg:#05090f; --panel:#0a141f; --line:#1a3044; --cy:#5be0ea; --pk:#ff78be; --am:#ffbe5a; --gr:#78f0aa; --txt:#d5e6ef; --dim:#7d9bb0; }
  * { box-sizing:border-box; }
  html,body { margin:0; background:var(--bg); color:var(--txt); font-family: ui-monospace,"SFMono-Regular",Menlo,Consolas,"Noto Sans Mono CJK SC",monospace; }
  body { background: radial-gradient(1100px 520px at 50% -8%, #0d2030 0%, #05090f 62%); min-height:100vh; padding: 18px 14px 40px; }
  .wrap { max-width: 1040px; margin: 0 auto; }
  h1 { font-size: 18px; letter-spacing:.06em; margin: 0 0 4px; color:#effaff; }
  h1 small { color: var(--cy); margin-left: 8px; font-weight: 600; }
  .sub { color: var(--dim); font-size: 12px; margin-bottom: 10px; }
  .stageWrap { position: relative; width: 100%; max-width: calc((100vh - 250px) * __CW__ / __CH__); min-width: 300px; margin: 0 auto; aspect-ratio: __CW__ / __CH__; border: 1px solid #17364c; border-radius: 10px; overflow: hidden;
    background: #070b12; box-shadow: 0 18px 60px rgba(0,0,0,.6), 0 0 0 1px rgba(91,224,234,.07); }
  #frame { position:absolute; inset:0; width:100%; height:100%; display:block; background:#070b12; }
  .hud { position:absolute; inset:0; pointer-events:none; }
  .hud .scrimTop { position:absolute; left:0; right:0; top:0; height:12.6%; background: linear-gradient(180deg, rgba(5,10,16,.84), rgba(5,10,16,0)); }
  .hud .scrimBot { position:absolute; left:0; right:0; bottom:0; height:9.2%; background: linear-gradient(0deg, rgba(5,10,16,.88), rgba(5,10,16,0)); }
  .hud .bar { position:absolute; left:3.1%; top:2.5%; width:0.45%; height:3.8%; background:var(--cy); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .title { position:absolute; left:5%; top:1.7%; font-size: clamp(10px, 1.5vw, 19px); font-weight: 700; letter-spacing:.04em; color:#eefaff; text-shadow: 0 2px 10px rgba(0,0,0,.7); white-space:nowrap; }
  .hud .sub2 { position:absolute; left:5%; top:5.4%; font-size: clamp(7px, 0.92vw, 11px); color:#8fb4c8; text-shadow: 0 1px 6px rgba(0,0,0,.8); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:68%; }
  .hud .badge { position:absolute; right:3%; top:2.6%; display:flex; align-items:center; gap:8px; padding: .45em .85em; border-radius: 8px;
    background: rgba(8,18,28,.82); border: 1.5px solid var(--pc, #5be0ea); color: var(--pc, #5be0ea); font-weight:700; font-size: clamp(10px, 1.6vw, 20px);
    box-shadow: 0 0 18px -6px var(--pc, #5be0ea); white-space: nowrap; }
  .hud .dot { width:.62em; height:.62em; border-radius:50%; background: var(--pc, #5be0ea); box-shadow: 0 0 10px var(--pc, #5be0ea); animation: pulse 1s infinite alternate; }
  @keyframes pulse { from { opacity:.45; transform: scale(.86);} to { opacity:1; transform: scale(1.08);} }
  .hud .plabel { position:absolute; left:3.2%; bottom:5.6%; font-size: clamp(8px, 1.1vw, 14px); font-weight:700; color:#c2e2ee; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .pnum { position:absolute; right:3.2%; bottom:5.6%; font-size: clamp(8px, 1.05vw, 13px); color:#93b6ca; text-shadow: 0 1px 6px rgba(0,0,0,.8); }
  .hud .track { position:absolute; left:3.2%; right:3.2%; bottom:1.9%; height: 1.0%; min-height: 6px; border-radius: 99px; background: rgba(18,34,48,.92);
    border: 1px solid rgba(40,80,110,.85); overflow: visible; }
  .hud .fill { position:absolute; left:0; top:0; bottom:0; border-radius: 99px; background: linear-gradient(90deg, #2fb4c4, #5be0ea); box-shadow: 0 0 12px rgba(91,224,234,.7); }
  .hud .head { position:absolute; top:50%; width: 13px; height: 13px; margin: -6.5px 0 0 -6.5px; border-radius:50%; background:#eefdff; border: 2px solid var(--cy); box-shadow: 0 0 14px var(--cy); }
  .hud .tick { position:absolute; top:-5px; width:2px; height:5px; }
  .controls { margin: 12px auto 0; max-width: 1040px; background: rgba(10,20,32,.85); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; display:flex; flex-direction: column; gap: 10px; }
  .row { display:flex; align-items:center; gap: 10px; flex-wrap: wrap; }
  button { font:inherit; font-size: 13px; color:#c4ebf4; background:#0e2233; border:1px solid #23506a; border-radius: 6px; padding: 7px 12px; cursor:pointer; }
  button:hover { border-color: var(--cy); color:#fff; }
  button.on { background:#123a4a; border-color:var(--cy); color:#eafcff; box-shadow: 0 0 0 1px rgba(91,224,234,.35) inset; }
  #play { min-width: 92px; font-weight: 700; }
  #scrub { flex: 1; min-width: 160px; accent-color: var(--cy); height: 26px; }
  .chips { gap: 6px; }
  .chips button { padding: 5px 9px; font-size: 12px; }
  .note { color: var(--dim); font-size: 12px; line-height: 1.65; }
  .note b { color:#bfe6f0; font-weight:600; }
  kbd { background:#102838; border:1px solid #26506a; border-radius:4px; padding: 1px 5px; font-size: 11px; color:#b8e2ee; }
</style>
</head>
<body>
<div class="wrap">
  <h1 id="h1"></h1>
  <div class="sub" id="subline"></div>
  <div class="stageWrap">
    <img id="frame" alt="unfold anim frame">
    <div class="hud">
      <div class="scrimTop"></div><div class="scrimBot"></div>
      <div class="bar"></div>
      <div class="title" id="tEn"></div>
      <div class="sub2" id="sub2"></div>
      <div class="badge" id="badge"><span class="dot"></span><span id="badgeTxt">待机</span></div>
      <div class="plabel" id="plabel"></div>
      <div class="pnum" id="pnum"></div>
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
    <div class="note" id="note"></div>
  </div>
</div>
<script>
const DATA = __DATA__;
const M = DATA.meta, SRC = DATA.frames, N = M.n, FPS = M.fps, ORDER = M.order;
const $ = (id) => document.getElementById(id);
const img = $("frame");
let cur = -1, jump = [];
const state = { playing: true, speed: 1, loop: true, acc: 0 };
let last = performance.now();
function segOf(p) { let a = -1, b = -1; M.frames.forEach((f, i) => { if (f.phase === p) { if (a < 0) a = i; b = i; } }); return [a, b]; }
function detail(m) {
  switch (m.phase) {
    case "idle": return "集装箱闭合（28×52×28 vx，小于运输车）· 四角锁锁定";
    case "unlock": return "四角扭转锁 " + m.lock + "° / 75°（绕 z 轴解锁）";
    case "lid": return "顶盖双扇下折 " + m.lid + "° / 100°";
    case "wall": return "四壁外翻 " + m.wall + "° / 90° · 顶盖随 parent 落地";
    case "morph": return "溶解 " + Math.round(m.dis * 100) + "% ⇄ 基座径向铺开 " + Math.round(m.bp * 100) + "%";
    case "rise": return "逐层生长 " + Math.round(m.rq * 100) + "% · 前沿体素发光";
    default: return M.done + " · 灯火呼吸定格";
  }
}
function init() {
  $("h1").innerHTML = DATA.titleEn + ' <small>' + DATA.titleZh + '</small>';
  $("tEn").textContent = DATA.titleEn;
  $("sub2").textContent = M.sub2;
  $("subline").textContent = M.line + " · " + N + " 帧 @12 fps ≈ " + (N / FPS).toFixed(1) + " s";
  jump = ORDER.map((p) => ({ name: DATA.phaseZh[p], color: DATA.phaseC[p], i: segOf(p)[0] }));
  $("chips").innerHTML = "";
  jump.forEach((j) => {
    const b = document.createElement("button");
    b.innerHTML = '<span style="display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:' + j.color + '"></span>' + j.name;
    b.onclick = () => { show(j.i); last = performance.now(); };
    $("chips").appendChild(b);
  });
  $("ticks").innerHTML = "";
  ORDER.forEach((p) => {
    const a = segOf(p)[0];
    const t = document.createElement("div"); t.className = "tick";
    t.style.left = (a / (N - 1) * 100) + "%"; t.style.background = DATA.phaseC[p]; t.title = DATA.phaseZh[p];
    $("ticks").appendChild(t);
  });
  $("scrub").max = N - 1;
  $("note").innerHTML = DATA.note;
  show(0);
}
function show(i) {
  cur = (i % N + N) % N;
  img.src = SRC[cur];
  const m = M.frames[cur];
  const pc = DATA.phaseC[m.phase];
  $("badge").style.setProperty("--pc", pc);
  $("badgeTxt").textContent = DATA.phaseZh[m.phase];
  $("plabel").textContent = "STAGE " + String(ORDER.indexOf(m.phase) + 1).padStart(2, "0") + " / " + ORDER.length + "   " + detail(m);
  const pr = cur / (N - 1);
  $("pnum").textContent = Math.round(pr * 100) + "%   f" + String(cur).padStart(3, "0") + " " + (cur / FPS).toFixed(1) + "s";
  $("fill").style.width = (pr * 100) + "%";
  $("phead").style.left = (pr * 100) + "%";
  $("scrub").value = cur;
  $("fno").textContent = "f" + String(cur).padStart(3, "0") + " / " + (N - 1) + "   " + (cur / FPS).toFixed(2) + " s";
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
  const k = +e.key;
  if (k >= 1 && k <= jump.length) { show(jump[k - 1].i); }
});
init();
(function () {
  const h = location.hash.replace(/^#/, "");
  const hf = h.match(/f=(\d+)/);
  if (h.includes("paused") || hf) { state.playing = false; $("play").textContent = "▶ 播放"; }
  if (hf) setTimeout(() => show(+hf[1]), 200);
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    tgt = sys.argv[1] if len(sys.argv) > 1 else "yard"
    what = sys.argv[2:] or ["sheet", "gif", "mp4", "web"]
    A = Assembler(tgt)
    if "sheet" in what: A.sheet()
    if "gif" in what: A.gif()
    if "mp4" in what: A.mp4()
    if "web" in what: A.web()