import sys
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import unit_render as UR
import render_units_game_sprites as UGS

RIGS = HERE.parent / "rigs"
ld = UR.load_rig(RIGS / "war_factory_rig" / "rig.json")
ld["center"] = np.zeros(3, dtype=np.float64)
fit = UR.camera_extent([{"loaded": ld}], UGS.YAW, UGS.PITCH)
S = 2.78
buf, _ = UR.render_scene([{"loaded": ld, "pos": (0.0, 0.0, 0.0)}], UGS.YAW, UGS.PITCH, S, pad=8, fit=fit, outline=True)
out = HERE.parent / "sprites" / "game_units" / "war_factory_preview.png"
Image.fromarray(buf, "RGBA").save(out)
print("saved", out, buf.shape)
