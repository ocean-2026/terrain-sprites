#!/usr/bin/env python3
"""产品 490M「铁幕-天启」独立透明底精灵（RGBA）→ ../sprites/tank_490m_sprite.png。"""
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
    tank = U.load_rig(R / "tank_490m_rig" / "rig.json")
    angles = {"turret": 0.0, "gun_l": 0.0, "gun_r": 0.0, "aa_mount": 24.0, "aa_barrel": -38.0,
              "sprocket_front_l": 18.0, "sprocket_rear_l": 18.0,
              "sprocket_front_r": 18.0, "sprocket_rear_r": 18.0}
    buf, _ = U.render_scene([{"loaded": tank, "angles": angles, "pos": (0, 0, 0)}], -34, 26, 4.2, pad=22, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "tank_490m_sprite.png")
    print("tank sprite", buf.shape, (O / "tank_490m_sprite.png").stat().st_size)


if __name__ == "__main__":
    main()
