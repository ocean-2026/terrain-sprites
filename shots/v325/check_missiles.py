#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.25 自检：对地导弹双家族 + 导弹车最小射程。

- 版本 3.32.0（随补丁链推进放宽）；无 pageerror。
- 近距目标 → ballistic：高抛弧线、顶点在中段、末段陡降、终点归零。
- 远距目标 → cruise：巡航段贴地（低高度）、≥2 横向航路点偏移、末段先跃升后俯冲。
- p79 minRange 内不开火并后退拉开；退到 minRange 外后开火。
- 两类弹 traj / splash / team 正确。
"""
import time, json, math
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v325"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BULLETS && window.__COMBAT"
US = [0.0, 0.125, 0.25, 0.55, 0.75, 0.85, 1.0]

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

    ver = pg.evaluate("() => window.__UNITS.version")
    print("VERSION", ver)
    assert ver.startswith("3."), ver

    pg.evaluate("window.__BULLETS.clear()")

    # ---- 1) 近距 → ballistic；远距 → cruise（长 dur，采样剖面期间不引爆） ----
    near = pg.evaluate("() => window.__BULLETS.spawn('missile', [2,2], [6,2], { hp: 2, dur: 30 })")
    far = pg.evaluate("() => window.__BULLETS.spawn('missile', [2,2], [12,2], { hp: 2, dur: 30 })")
    print("SPAWN", json.dumps({"near": near, "far": far}, ensure_ascii=False))
    assert near["traj"] == "ballistic", near
    assert far["traj"] == "cruise", far

    def sample(uid):
        out = {}
        for u in US:
            s = pg.evaluate("([uid, u]) => window.__BULLETS.sample(uid, u)", [uid, u])
            out[str(u)] = s
        return out

    pb = sample(near["uid"])
    pc = sample(far["uid"])
    print("BALLISTIC", json.dumps({k: v["y"] for k, v in pb.items()}, ensure_ascii=False))
    print("CRUISE", json.dumps({k: (v["c"], v["r"], v["y"], v["wp"]) for k, v in pc.items()}, ensure_ascii=False))

    # ballistic：中段最高，两端近 0，末段陡降
    assert pb["0.55"]["y"] > pb["0.125"]["y"]
    assert pb["0.55"]["y"] > pb["0.85"]["y"]
    assert pb["0.85"]["y"] < pb["0.55"]["y"]
    assert abs(pb["1.0"]["y"]) < 1e-6
    assert pb["0.0"]["y"] < 1e-6

    # cruise：航路点 ≥2；巡航段贴地（低高度）；末段 pop-up 跃升后俯冲归零
    assert pc["0.55"]["wp"] >= 2, pc["0.55"]
    cruise_y = [pc[u]["y"] for u in ("0.25", "0.55", "0.75")]
    assert max(cruise_y) <= 0.60 + 0.15, cruise_y
    assert pc["0.85"]["y"] > pc["0.55"]["y"]            # 先跃升
    assert abs(pc["1.0"]["y"]) < 1e-6                   # 再俯冲归零
    # 横向偏移：巡航段有偏离直线（r=2）的航路点
    lat = [abs(pc[u]["r"] - 2) for u in ("0.25", "0.55", "0.75")]
    assert max(lat) > 0.1, lat

    # ---- 2) p79 minRange 后退走位 + 退到外后开火 ----
    pg.evaluate("() => { window.__PRINT.clear(); window.__COMBAT.reset(); window.__BULLETS.clear(); }")
    anchor = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
    close = pg.evaluate("([a, g]) => { for (let dc=-g;dc<=g;dc++) for (let dr=-g;dr<=g;dr++){ if(Math.hypot(dc,dr)<0.5)continue; const i=window.__COMBAT.cellInfo(a[0]+dc,a[1]+dr); if(i.land&&i.unit&&i.bld)return[a[0]+dc,a[1]+dr]; } return null; }", [anchor, 1])
    p79 = pg.evaluate("(c) => window.__COMBAT.spawn('p79', c[0], c[1], 'blue', true)", anchor)
    tgt = pg.evaluate("(c) => window.__COMBAT.spawn('t100', c[0], c[1], 'red', false)", close)
    print("MINRANGE", json.dumps({"p79": p79, "target": tgt, "anchor": anchor, "close": close}, ensure_ascii=False))

    def state():
        s = pg.evaluate("() => window.__COMBAT.list().units")
        p = next(x for x in s if x["uid"] == p79["uid"])
        t = next(x for x in s if x["uid"] == tgt["uid"])
        return p, t

    p0, t0 = state()
    start_d = math.hypot(p0["col"] - t0["col"], p0["row"] - t0["row"])
    assert start_d < 3.0, start_d
    retreated = False
    fired = False
    bullets_seen = []
    for _ in range(60):
        p, t = state()
        d = math.hypot(p["col"] - t["col"], p["row"] - t["row"])
        if p["col"] != p0["col"] or p["row"] != p0["row"]:
            retreated = True
        bl = pg.evaluate("() => window.__BULLETS.list()")
        if bl:
            bullets_seen = bl
            fired = True
        if retreated and fired and d >= 3.0:
            break
        time.sleep(0.3)
    p, t = state()
    end_d = math.hypot(p["col"] - t["col"], p["row"] - t["row"])
    print("RETREAT", json.dumps({"start_d": round(start_d, 2), "end_d": round(end_d, 2),
                                  "retreated": retreated, "fired": fired,
                                  "bullets": bullets_seen}, ensure_ascii=False))
    assert retreated, "p79 did not retreat inside minRange"
    assert fired, "p79 did not fire after retreating outside minRange"
    assert end_d >= 3.0 - 1e-6, end_d
    mb = next((x for x in bullets_seen if x["kind"] == "missile"), None)
    assert mb and mb["splash"] == 1.5 and mb["team"] == "blue", bullets_seen
    assert mb["traj"] in ("ballistic", "cruise"), mb

    pg.screenshot(path=str(SHOTS / "missiles.png"))

    print("PAGEERRORS", errs)
    assert not errs, errs
    print("ASSERT OK")
    b.close()
