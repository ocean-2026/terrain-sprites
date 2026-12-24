#!/usr/bin/env python3
"""产品 130「红色雷暴」坦克独立透明底精灵（RGBA）→ ../sprites/tank_p130_sprite.png。"""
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
    tank = U.load_rig(R / "tank_p130_rig" / "rig.json")
    angles = {"turret": 12.0, "gun": -8.0, "aa_mount": 30.0, "aa_barrel": -14.0, "searchlight": 14.0,
              "fan_l": 25.0, "fan_r": 70.0, "sprocket_front_l": 20.0, "sprocket_rear_l": 20.0,
              "sprocket_front_r": 20.0, "sprocket_rear_r": 20.0}
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 28, 8.2, pad=22, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "tank_p130_sprite.png")
    print("tank sprite", buf.shape, (O / "tank_p130_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()