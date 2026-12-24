#!/usr/bin/env python3
"""产品 130「红色雷暴」坦克转台动画装配：sheet / gif / mp4（+ web 逐帧 seek 版）。"""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "anim"
FR = OUT / "p79_frames"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FPS = 12
N = 96
YAW0 = -32.0

KEYS = [0, 12, 24, 36, 48, 60, 72, 84, 95]
LABEL = {
    0: "左前 3/4（yaw −32°）· 发射筒 5°",
    12: "yaw 13° · 聚变舱俄文警示牌 + 警示条纹",
    24: "yaw 58° · 白漆发射筒「为了祖国」+ 红星",
    36: "yaw 103° · 车首正面（观察窗百叶 + 机枪架）",
    48: "yaw 148° · 左侧 · 百叶散热器热辉光",
    60: "yaw 193° · 车尾「79」大红字 + 油桶 / 驻锄",
    72: "yaw 238° · 车尾另一侧 · 液压支腿撑地",
    84: "yaw 283° · 右侧 · 发射筒升至 16°",
    95: "回正循环（yaw ≈ 325°）",
}


def sheet():
    cols = 3
    keys = KEYS
    src0 = Image.open(FR / "f_000.png")
    cw = 560
    ch = int(round(src0.height * cw / src0.width))
    pad, cap = 14, 40
    rows = (len(keys) + cols - 1) // cols
    Wd = cols * cw + (cols + 1) * pad
    Hd = rows * (ch + cap) + (rows + 1) * pad
    im = Image.new("RGB", (Wd, Hd), (14, 18, 26))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 21)
    for i, fi in enumerate(keys):
        r, c = divmod(i, cols)
        x = pad + c * (cw + pad)
        y = pad + r * (ch + cap + pad)
        im.paste(Image.open(FR / f"f_{fi:03d}.png").resize((cw, ch), Image.LANCZOS), (x, y))
        d.text((x + 6, y + ch + 7), f"f{fi:02d} {fi / FPS:.2f}s  {LABEL.get(fi, '')}", font=f, fill=(236, 220, 150))
    im.save(OUT / "tank_p79_sheet.png")
    print("sheet", im.size)


def gif(width=480, colors=224, name="tank_p79_anim.gif"):
    src0 = Image.open(FR / "f_000.png")
    h = int(round(src0.height * width / src0.width / 2)) * 2
    frames = [Image.open(FR / f"f_{fi:03d}.png").convert("RGB").resize((width, h), Image.LANCZOS) for fi in range(N)]
    pal = frames[16].quantize(colors=colors, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
    q[0].save(OUT / name, save_all=True, append_images=q[1:], duration=int(1000 / FPS), loop=0, optimize=False)
    print("gif", name, (OUT / name).stat().st_size, (width, h))


def mp4(width, name, crf=18):
    src0 = Image.open(FR / "f_000.png")
    width = int(width) // 2 * 2
    height = int(round(src0.height * width / src0.width / 2)) * 2
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0",
           "-i", str(FR / "f_%03d.png"),
           "-vf", f"scale={width}:{height}:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
           "-g", "12", "-bf", "0", "-movflags", "+faststart", str(OUT / name)]
    subprocess.run(cmd, check=True)
    print("mp4", name, (OUT / name).stat().st_size, (width, height))


if __name__ == "__main__":
    what = sys.argv[1:] or ["sheet", "gif", "mp4"]
    if "sheet" in what:
        sheet()
    if "gif" in what:
        gif()
    if "mp4" in what:
        src0 = Image.open(FR / "f_000.png")
        mp4(src0.width, "tank_p79_anim.mp4")
        mp4(480, "tank_p79_anim_web.mp4", crf=20)
