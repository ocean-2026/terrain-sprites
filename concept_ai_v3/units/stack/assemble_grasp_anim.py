#!/usr/bin/env python3
"""机械臂抓取动画装配：sheet / gif / mp4。"""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "anim"
FR = OUT / "grasp_frames"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FPS = 12
N = 96

KEYS = [0, 24, 30, 44, 56, 64, 72, 84, 95]
LABEL = {0: "待机（夹爪张开）", 24: "悬停对准货箱", 30: "双指合拢 · 夹紧", 44: "抬升", 56: "底座回转 34°",
         64: "下降就位 · 松开", 72: "抬离货箱", 84: "回转复位", 95: "待机（货箱已搬运）"}


def sheet():
    cell_w, cell_h, pad, cap, cols = 500, 542, 14, 40, 3
    rows = (len(KEYS) + cols - 1) // cols
    Wd = cols * cell_w + (cols + 1) * pad
    Hd = rows * (cell_h + cap) + (rows + 1) * pad
    im = Image.new("RGB", (Wd, Hd), (14, 18, 26))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 24)
    for i, fi in enumerate(KEYS):
        r, c = divmod(i, cols)
        x = pad + c * (cell_w + pad); y = pad + r * (cell_h + cap + pad)
        t = fi / FPS
        im.paste(Image.open(FR / f"f_{fi:03d}.png").resize((cell_w, cell_h), Image.LANCZOS), (x, y))
        d.text((x + 6, y + cell_h + 6), f"t={t:.2f}s  {LABEL.get(fi, '')}", font=f, fill=(235, 220, 150))
    im.save(OUT / "arm_grasp_sheet.png")
    print("sheet", im.size)


def gif(width=480, colors=224, name="arm_grasp_anim.gif"):
    src0 = Image.open(FR / "f_000.png")
    h = int(round(src0.height * width / src0.width / 2)) * 2
    frames = [Image.open(FR / f"f_{fi:03d}.png").convert("RGB").resize((width, h), Image.LANCZOS) for fi in range(N)]
    pal = frames[30].quantize(colors=colors, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
    q[0].save(OUT / name, save_all=True, append_images=q[1:], duration=int(1000 / FPS), loop=0, optimize=False)
    print("gif", name, (OUT / name).stat().st_size, (width, h))


def mp4(width=748, height=810, name="arm_grasp_anim.mp4"):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0",
           "-i", str(FR / "f_%03d.png"),
           "-vf", f"scale={width}:{height}:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
           "-movflags", "+faststart", str(OUT / name)]
    subprocess.run(cmd, check=True)
    print("mp4", name, (OUT / name).stat().st_size)


if __name__ == "__main__":
    what = sys.argv[1:] or ["sheet", "gif", "mp4"]
    if "sheet" in what: sheet()
    if "gif" in what: gif()
    if "mp4" in what:
        mp4(748, 810, "arm_grasp_anim.mp4")
        mp4(1496, 1620, "arm_grasp_anim_2x.mp4")