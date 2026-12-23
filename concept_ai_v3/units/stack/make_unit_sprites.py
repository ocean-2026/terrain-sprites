#!/usr/bin/env python3
"""独立单位透明底精灵（RGBA）：机械臂 / 货箱 / 运输车。输出到 ../sprites/。"""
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
    arm = U.load_rig(R / "arm_grip_rig/rig.json")
    cr = U.load_rig(R / "crate_rig/rig.json")
    veh = U.load_rig(R / "vehicle_unit_rig/rig.json")
    buf, _ = U.render_scene([{"loaded": arm, "angles": {"jaw_l": -16, "jaw_r": 16}, "pos": tuple(arm["center"])}],
                            -24, 34, 10.0, pad=20, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "arm_unit_sprite.png"); print("arm", buf.shape)
    buf, _ = U.render_scene([{"loaded": cr, "angles": {}, "pos": (6.5, 5.5, 0.0)}], -24, 34, 10.0, pad=20, emi_gain=1.2)
    Image.fromarray(buf, "RGBA").save(O / "crate_unit_sprite.png"); print("crate", buf.shape)
    buf, _ = U.render_scene([{"loaded": veh, "angles": {}, "pos": (0, 0, 0)}], -30, 30, 8.5, pad=20, emi_gain=1.15)
    Image.fromarray(buf, "RGBA").save(O / "vehicle_unit_sprite.png"); print("vehicle", buf.shape)


if __name__ == "__main__":
    main()