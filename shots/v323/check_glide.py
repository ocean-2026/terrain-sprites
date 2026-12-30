#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.23 自检（已被 v3.25 取代）：近程弹道导弹抛物线；远程旧 glide 弹道在 v3.25 重命名为 cruise 巡航导弹。
本脚本仅回归：近距 ballistic 抛物线、远距 cruise 合法；巡航剖面细节以 shots/v325/check_missiles.py 为准。"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v323"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BULLETS"

US = [0.0, 0.125, 0.25, 0.55, 0.8, 0.9, 1.0]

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
    short = pg.evaluate("() => window.__BULLETS.spawn('missile', [2,2], [6,2], { hp: 2, dur: 30 })")
    long = pg.evaluate("() => window.__BULLETS.spawn('missile', [2,2], [14,2], { hp: 2, dur: 30 })")
    print("SPAWN", json.dumps({"short": short, "long": long}, ensure_ascii=False))

    def prof(uid):
        return {str(u): round(pg.evaluate("( [uid,u] ) => window.__BULLETS.profile(uid, u)", [uid, u]), 3) for u in US}

    pb = prof(short["uid"])
    pg_ = prof(long["uid"])
    print("BALLISTIC", json.dumps(pb, ensure_ascii=False))
    print("CRUISE", json.dumps(pg_, ensure_ascii=False))

    # 等两发飞行结束
    for _ in range(30):
        L = pg.evaluate("() => window.__BULLETS.list().map(x => ({kind: x.kind, traj: x.traj, state: x.state}))")
        if all(x["state"] != "flying" for x in L):
            break
        time.sleep(0.2)
    print("FINAL", json.dumps(L, ensure_ascii=False))
    pg.screenshot(path=str(SHOTS / "glide.png"))

    # 断言
    assert short["traj"] == "ballistic", short
    assert long["traj"] == "cruise", long
    # 抛物线：中点最高，两端接近 0
    assert pb["0.55"] > pb["0.125"] and pb["0.55"] > pb["0.9"] and abs(pb["1.0"]) < 1e-6
    # cruise：起点/终点归零，巡航段贴地（低高度），末段有一次跃升后回落归零
    assert abs(pg_["0.0"]) < 1e-6 and abs(pg_["1.0"]) < 1e-6
    assert pg_["0.25"] < 1.2 and pg_["0.55"] < 1.2
    assert pg_["0.9"] < pg_["0.55"] or pg_["0.9"] < 1.2
    print("ASSERT OK")
    print("PAGEERRORS", errs)
    b.close()
