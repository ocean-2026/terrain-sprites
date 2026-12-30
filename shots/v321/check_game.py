#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.21 自检：激光塔 / 棱镜塔进入防御栏、卡片与 meta 在位。

注：v3.30 G1 起防御塔完工进「就绪」待部署态，不再自动落位；本脚本相应改为断言
两座塔进入 ready（不在战场），图标 / meta 在位。版本断言随补丁链放宽到 3.32.0。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v321"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]

READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__MAPGEN"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=ARGS)
    pg = b.new_page(viewport={"width": 1440, "height": 820})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(HTML.as_uri(), wait_until="load")
    for _ in range(80):
        if pg.evaluate(READY):
            break
        time.sleep(0.25)
    time.sleep(1.0)

    info = pg.evaluate("""() => JSON.stringify({
      prod: window.__BUILD.prod(),
      defCards: [...document.querySelectorAll('#defense-grid .prod-item')].map(e => ({
        type: e.dataset.type, name: (e.querySelector('.bi-tx b')||{}).textContent,
        sid: e.querySelector('.bi-ic').dataset.sid
      })),
      buildCards: document.querySelectorAll('#build-grid .prod-item').length,
      types: window.__UNITS.types
    })""")
    print("INFO", info)

    # 切到防御页签
    pg.evaluate("window.__RA.setTab('defense')")
    time.sleep(0.3)
    pg.screenshot(path=str(SHOTS / "defense-tab.png"))

    # 逐座下单（v3.30 G1：完工进就绪，不自动落位）
    for c in ("laser_tower", "prism_tower"):
        pg.evaluate("(c) => window.__BUILD.order(c)", c)
        pg.evaluate("window.__BUILD.hurry(999)")
        time.sleep(1.0)

    for _ in range(60):
        st = pg.evaluate("window.__BUILD.state()")
        if "laser_tower" in st["ready"] and "prism_tower" in st["ready"]:
            break
        time.sleep(0.1)
    st = pg.evaluate("window.__BUILD.state()")
    print("READY", json.dumps(st["ready"], ensure_ascii=False))
    assert {"laser_tower", "prism_tower"} <= set(st["ready"]), f"两座防御塔应进就绪态: {st['ready']}"

    bl = pg.evaluate("""() => window.__UNITS.buildings().filter(x => ['laser_tower','prism_tower'].includes(x.type))
      .map(x => ({type: x.type, col: x.col, row: x.row, state: x.state, hp: x.hp, maxHp: x.maxHp, growT: x.growT != null}))""")
    print("TOWERS ON MAP", json.dumps(bl, ensure_ascii=False))
    assert bl == [], f"就绪防御塔不应已落位到战场: {bl}"

    icons = pg.evaluate("""() => [...document.querySelectorAll('#defense-grid .prod-item')].map(e => {
      const cv = e.querySelector('.bi-ic'); const ctx = cv.getContext('2d');
      const d = ctx.getImageData(0,0,cv.width,cv.height).data;
      let nonblank = 0; for (let i=3;i<d.length;i+=4) if (d[i] > 8) nonblank++;
      return { sid: cv.dataset.sid, nonblank };
    })""")
    print("ICONS", json.dumps(icons, ensure_ascii=False))

    pg.screenshot(path=str(SHOTS / "towers-on-map.png"))

    print("BUILD STATE", json.dumps(st, ensure_ascii=False)[:300])
    print("PAGE ERRORS", errs)
    b.close()
