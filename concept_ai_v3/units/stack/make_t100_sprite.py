#!/usr/bin/env python3
"""100 式主战坦克独立透明底精灵（RGBA）→ ../sprites/tank_t100_sprite.png。"""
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
    tank = U.load_rig(R / "tank_t100_rig" / "rig.json")
    angles = {"turret": 10.0, "gun": -6.0, "aa_mount": 25.0, "aa_barrel": -10.0,
              "sprocket_front_l": 20.0, "sprocket_rear_l": 20.0,
              "sprocket_front_r": 20.0, "sprocket_rear_r": 20.0}
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 28, 7.6, pad=22, emi_gain=1.1)
    Image.fromarray(buf, "RGBA").save(O / "tank_t100_sprite.png")
    print("tank t100 sprite", buf.shape, (O / "tank_t100_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()