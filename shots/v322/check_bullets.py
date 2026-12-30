#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.22 自检：Bullet 类就位；shell 平飞到点落地爆；missile 抛物线空爆；HP 耗尽被拦截；无 pageerror。"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v322"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BULLETS"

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

    pg.evaluate("window.__BULLETS.clear()")

    # 1) 拦截血量：shell HP3，先吃 2 点仍在飞，再吃 1 点耗尽 → intercepted
    shell = pg.evaluate("() => window.__BULLETS.spawn('shell', [2,2], [7,2], { hp: 3, dur: 5, payload: { damage: 20, splash: 0 } })")
    r2 = pg.evaluate("() => window.__BULLETS.takeDamage(%d, 2)" % shell["uid"])
    r1 = pg.evaluate("() => window.__BULLETS.takeDamage(%d, 1)" % shell["uid"])
    print("INTERCEPT", json.dumps({"after2": r2, "after1": r1}, ensure_ascii=False))

    # 2) 导弹：抛物线弹道，到目标空爆
    missile = pg.evaluate("() => window.__BULLETS.spawn('missile', [2,2], [8,4], { hp: 2, dur: 1.2, payload: { damage: 30, splash: 1.2, burst: 'air' } })")
    print("SPAWN", json.dumps({"shell": shell, "missile": missile}, ensure_ascii=False))

    final = None
    for _ in range(30):
        final = pg.evaluate("() => window.__BULLETS.list().map(x => ({uid: x.uid, kind: x.kind, state: x.state, hp: x.hp, maxHp: x.maxHp, u: Math.round(x.u*100)/100}))")
        if all(x["state"] != "flying" for x in final):
            break
        time.sleep(0.2)
    print("FINAL", json.dumps(final, ensure_ascii=False))
    pg.screenshot(path=str(SHOTS / "bullets.png"))

    # 3) 炮弹落地爆（ground burst）
    pg.evaluate("window.__BULLETS.clear()")
    pg.evaluate("() => window.__BULLETS.spawn('shell', [3,3], [6,3], { hp: 1, dur: 0.6 })")
    for _ in range(15):
        L = pg.evaluate("() => window.__BULLETS.list().map(x => ({kind: x.kind, state: x.state}))")
        if all(x["state"] != "flying" for x in L):
            break
        time.sleep(0.2)
    print("SHELL-GROUND", json.dumps(L, ensure_ascii=False))
    pg.screenshot(path=str(SHOTS / "bursts.png"))

    print("PAGEERRORS", errs)
    b.close()
