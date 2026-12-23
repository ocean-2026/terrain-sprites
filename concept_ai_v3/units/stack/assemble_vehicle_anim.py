#!/usr/bin/env python3
"""放大版运输车（独立载具单位）转台动画装配：sheet / gif / mp4。"""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "anim"
FR = OUT / "vehicle_frames"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FPS = 12
N = 96
YAW0 = -30.0

KEYS = [0, 12, 24, 36, 48, 60, 72, 84, 95]
LABEL = {0: "左前 3/4（yaw −30°）· 车头灯/顶灯亮", 12: "yaw 15° · 六轮滚动",
         24: "yaw 60° · 侧前视角", 36: "yaw 105° · 车头正前（前灯 + 雾灯）", 48: "yaw 150° · 右前 3/4",
         60: "yaw 195° · 右后 3/4（尾门 + 尾灯）", 72: "yaw 240° · 尾门斜后视",
         84: "yaw 285° · 左后视角", 95: "回正循环（yaw ≈ 326°）"}


def sheet():
    cell_w, cell_h, pad, cap, cols = 500, 500, 14, 40, 3
    rows = (len(KEYS) + cols - 1) // cols
    Wd = cols * cell_w + (cols + 1) * pad
    Hd = rows * (cell_h + cap) + (rows + 1) * pad
    im = Image.new("RGB", (Wd, Hd), (14, 18, 26))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 22)
    for i, fi in enumerate(KEYS):
        r, c = divmod(i, cols)
        x = pad + c * (cell_w + pad); y = pad + r * (cell_h + cap + pad)
        im.paste(Image.open(FR / f"f_{fi:03d}.png").resize((cell_w, cell_h), Image.LANCZOS), (x, y))
        d.text((x + 6, y + cell_h + 6), f"f{fi:02d} {fi / FPS:.2f}s  {LABEL.get(fi, '')}", font=f, fill=(235, 220, 150))
    im.save(OUT / "vehicle_unit_sheet.png")
    print("sheet", im.size)


def gif(width=480, colors=224, name="vehicle_unit_anim.gif"):
    src0 = Image.open(FR / "f_000.png")
    h = int(round(src0.height * width / src0.width / 2)) * 2
    frames = [Image.open(FR / f"f_{fi:03d}.png").convert("RGB").resize((width, h), Image.LANCZOS) for fi in range(N)]
    pal = frames[12].quantize(colors=colors, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
    q[0].save(OUT / name, save_all=True, append_images=q[1:], duration=int(1000 / FPS), loop=0, optimize=False)
    print("gif", name, (OUT / name).stat().st_size, (width, h))


def mp4(width, height, name):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0",
           "-i", str(FR / "f_%03d.png"),
           "-vf", f"scale={width}:{height}:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
           "-g", "12", "-bf", "0", "-movflags", "+faststart", str(OUT / name)]
    subprocess.run(cmd, check=True)
    print("mp4", name, (OUT / name).stat().st_size)


if __name__ == "__main__":
    what = sys.argv[1:] or ["sheet", "gif", "mp4"]
    if "sheet" in what: sheet()
    if "gif" in what: gif()
    if "mp4" in what:
        mp4(798, 798, "vehicle_unit_anim.mp4")
        mp4(1596, 1596, "vehicle_unit_anim_2x.mp4")