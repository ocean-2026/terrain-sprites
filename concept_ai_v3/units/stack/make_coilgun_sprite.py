#!/usr/bin/env python3
"""K-90「雷枷」电磁线圈巨炮独立透明底精灵（RGBA）→ ../sprites/tank_coilgun_sprite.png。"""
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
    tank = U.load_rig(R / "tank_coilgun_rig" / "rig.json")
    angles = {"turret": 16.0, "gun": 12.0,
              "sprocket_front_l": 18.0, "sprocket_rear_l": 18.0,
              "sprocket_front_r": 18.0, "sprocket_rear_r": 18.0}
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 27, 4.2, pad=22, emi_gain=1.12)
    Image.fromarray(buf, "RGBA").save(O / "tank_coilgun_sprite.png")
    print("tank sprite", buf.shape, (O / "tank_coilgun_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()
