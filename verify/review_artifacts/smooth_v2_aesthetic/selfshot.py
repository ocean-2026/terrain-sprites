#!/usr/bin/env python3
"""Self-shot high-zoom demo close-up for aesthetic review. Saves only to evidence dir."""
import os, time
from playwright.sync_api import sync_playwright

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
HTML = os.path.join(ROOT, "tactical_grid_v2.html")
OUT = os.path.dirname(os.path.abspath(__file__))
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
os.environ.pop("PLAYWRIGHT_DRIVER_PATH", None)
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=ARGS)
    pg = b.new_page(viewport={"width": 1440, "height": 820})
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    pg.goto("file://" + HTML)
    pg.wait_for_function(
        "window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH",
        timeout=30000)
    time.sleep(1.0)

    # high-zoom base close-up on grass/road
    pg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL, s=B.baseSite;
      B.setZoom(1.7); T.panTarget.set(s.col + s.cols/2 - 128, 0, s.row + s.rows/2 - 96); T.updateCamera(); }""")
    time.sleep(0.7)
    pg.screenshot(path=os.path.join(OUT, "selfshot_base_zoom17.png"))

    # damaged close-up
    pg.evaluate("() => { window.__BUILDINGS.setAllState('damaged'); }")
    time.sleep(0.6)
    pg.screenshot(path=os.path.join(OUT, "selfshot_damaged_zoom17.png"))

    print("console errors:", errs)
    b.close()
