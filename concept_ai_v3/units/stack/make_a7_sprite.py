#!/usr/bin/env python3
"""产品 130「红色雷暴」坦克独立透明底精灵（RGBA）→ ../sprites/tank_a7_sprite.png。"""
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
    tank = U.load_rig(R / "tank_a7_rig" / "rig.json")
    angles = {"turret": 14.0, "optic": -6.0, "eo_mast": 24.0, "wing_r": 16.0, "wing_l": -16.0,
              "sprocket_front_l": 20.0, "sprocket_rear_l": 20.0, "sprocket_front_r": 20.0, "sprocket_rear_r": 20.0}
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 27, 6.3, pad=22, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "tank_a7_sprite.png")
    print("tank sprite", buf.shape, (O / "tank_a7_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()