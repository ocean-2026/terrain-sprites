#!/usr/bin/env python3
"""打包 terrain-sprites 全部交付物 → 项目根 units-arm-vehicle-v1.zip
（排除体素帧序列大目录，printer_frames 只保留 frames_meta.json + 6 张代表帧）。"""
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # terrain-sprites
PROJ = ROOT.parent                                     # 会话项目根
OUT = PROJ / "units-arm-vehicle-v2.zip"
KEEP_FRAMES = {"f_000.png", "f_020.png", "f_070.png", "f_097.png", "f_118.png", "frames_meta.json"}
SKIP_DIRS = {"grasp_frames", "vehicle_frames", "vf_frames", "unfold_yard_frames", "unfold_printer_frames", "unfold_game_yard_frames", "unfold_game_printer_frames", "__pycache__", ".preview", "source"}
STORE_EXT = {".png", ".gif", ".mp4", ".jpg", ".webp", ".zip"}


def keep(p: Path):
    rel = str(p.relative_to(ROOT))
    parts = p.parts
    if any(d in SKIP_DIRS for d in parts) or p.suffix == ".pyc":
        return False
    if "printer_frames" in parts:
        return p.name in KEEP_FRAMES
    if p.name in ("printer_anim.gif", "printer_anim.mp4", "printer_print_sheet.png"):
        return False   # v1 坦克旧版，被 printer_anim_tank.* / printer_print_sheet_tank.png 取代
    if p.name.startswith("printer_anim_viewer_") and p.name.endswith(".html"):
        return False   # 单目标在线页（与多目标 printer_anim_viewer.html 同源）
    if rel.startswith("concept_ai_v3/units/"):
        return True
    if rel.startswith("build/alien/"):
        return True
    if rel in ("tactical_grid_alien.html", "README_alien.md"):
        return True
    if rel == "tactical_grid_v3.html":
        return True
    if rel.startswith("build/units_game/"):
        return True
    if rel == "tools/build_units_game.py" or rel == "tools/shot_units_game.py":
        return True
    if rel.startswith("tools/") and p.name in ("gen_alien_atlas.py", "build_alien_demo.py", "gen_alien_atlas_v2.py", "build_alien_demo_v2.py", "pack_units_zip.py"):
        return True
    if rel.startswith("shots/") and (p.name.startswith("printer_") or p.name.startswith("alien_grid") or p.name.startswith("alien_v2_") or p.name.startswith("vehicle_factory_") or p.name.startswith("vf_") or "container" in p.name or p.name.startswith("unfold_") or p.name.startswith("units_game_")):
        return True
    return False


def main():
    files = []
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and keep(p):
            files.append(p)
    extra = [PROJ / "history.md"]
    total = 0
    with zipfile.ZipFile(OUT, "w", allowZip64=True) as z:
        for p in files + [e for e in extra if e.exists()]:
            rel = ("terrain-sprites/" + str(p.relative_to(ROOT))) if p.is_relative_to(ROOT) else p.name
            comp = zipfile.ZIP_STORED if p.suffix.lower() in STORE_EXT else zipfile.ZIP_DEFLATED
            z.write(p, rel, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
            total += p.stat().st_size
    print("zip", OUT, OUT.stat().st_size, "files", len(files) + len(extra), "uncompressed", total)


if __name__ == "__main__":
    main()