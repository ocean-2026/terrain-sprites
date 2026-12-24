#!/usr/bin/env python3
"""产品 130「红色雷暴」坦克独立透明底精灵（RGBA）→ ../sprites/tank_p79_sprite.png。"""
import sys
from pathlib import Path
import unit_render as U
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
R = HERE.parent / "rigs"
O = HERE.parent / "sprites"
O.mkdir(exist_ok=True)


def main():
    tank = U.load_rig(R / "tank_p79_rig" / "rig.json")
    angles = {"launcher": 9.0}
    for i in range(1, 6):
        angles["wheel_l%d" % i] = 18.0
        angles["wheel_r%d" % i] = 18.0
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 26, 6.6, pad=22, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "tank_p79_sprite.png")
    print("tank sprite", buf.shape, (O / "tank_p79_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()