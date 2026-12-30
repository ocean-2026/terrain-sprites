#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.31 自检（COMBAT_SPEC.md §17，H1 寻路规划 + 自主避让让路）。

- 版本 3.32.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- 静态寻路：A* 绕固定建筑，路径不穿建筑足迹 / 不可通行格；目标被占取最近可达邻格。
- 对头两车：不卡死、不叠单位，最终至少一方避让 / 到位；路径格全部可走。
- v329 移动 / 攻击 / 框选分流口径 API 不回归。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v331"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT && window.__C329 && window.__C331"


def main():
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
        time.sleep(0.8)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), f"version {ver}"

        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__BULLETS && window.__BULLETS.clear(); }")
        time.sleep(0.2)

        # ============ 1) 静态寻路：绕固定建筑，路径不穿障碍 ============
        anchor = pg.evaluate("() => window.__C329.freeCell(null, 0)")
        print("ANCHOR", anchor)
        assert anchor, "无自由格"
        obs = [anchor[0] + 1, anchor[1]]
        placed = pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('laser_tower', c, r, 'intact', 'blue')", obs)
        print("OBSTACLE", json.dumps(placed, ensure_ascii=False))
        assert placed, "障碍建筑未放置"

        start = [anchor[0], anchor[1]]
        goal = [anchor[0] + 1, anchor[1] + 3]
        plan = pg.evaluate("([s, g]) => window.__C331.plan(s[0], s[1], g[0], g[1])", [start, goal])
        print("PLAN", json.dumps(plan, ensure_ascii=False))
        assert plan and len(plan) >= 2, "无寻路路径"
        for c, r in plan:
            assert not pg.evaluate("([c, r]) => window.__C331.staticBlocked(c, r)", [c, r]), f"路径格不可走: {c},{r}"
            assert not (c == obs[0] and r == obs[1]), "路径穿过障碍建筑足迹"

        u1 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", start)
        print("SPAWN", json.dumps(u1, ensure_ascii=False))
        ok = pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [u1["uid"], goal[0], goal[1]])
        print("START MOVE", ok)
        assert ok is True, "寻路移动未受理"

        arrived = False
        for _ in range(100):
            st = pg.evaluate("() => window.__C331.state()")
            for entry in st:
                for c, r in entry["cells"]:
                    assert not pg.evaluate("([c, r]) => window.__C331.staticBlocked(c, r)", [c, r]), f"在途路径格不可走: {c},{r}"
            me = pg.evaluate("(uid) => (window.__PRINT.units().find(q => q.uid === uid) || null)", u1["uid"])
            if me is None:
                break
            if not st and abs(me["col"] - goal[0]) <= 1 and abs(me["row"] - goal[1]) <= 1:
                arrived = True
                break
            time.sleep(0.1)
        print("ARRIVED", arrived, "pos", me)
        assert arrived, "单位未沿路径抵达目标附近"
        pg.screenshot(path=str(SHOTS / "path-around.png"))

        # ============ 2) 目标格被占：取最近可达邻格 ============
        occ = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", goal)
        time.sleep(0.2)
        near_plan = pg.evaluate("([s, g]) => window.__C331.plan(s[0], s[1], g[0], g[1])", [start, goal])
        print("NEAR PLAN", json.dumps(near_plan, ensure_ascii=False))
        assert near_plan and len(near_plan) >= 2, "被占目标无可达回退路径"
        end = near_plan[-1]
        assert not pg.evaluate("([c, r]) => window.__C331.staticBlocked(c, r)", end), "回退终点不可走"
        # 终点不应压在被占格（最近可达邻格）
        assert not (end[0] == goal[0] and end[1] == goal[1]), "回退终点仍为被占格"

        # ============ 3) 对头两车：不卡死、不叠单位 ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); }")
        time.sleep(0.2)
        a = [anchor[0] - 2, anchor[1]]
        cell_b = [anchor[0] + 2, anchor[1]]
        ua = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", a)
        ub = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", cell_b)
        print("HEAD-ON", json.dumps(ua, ensure_ascii=False), json.dumps(ub, ensure_ascii=False))
        pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [ua["uid"], cell_b[0], cell_b[1]])
        pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [ub["uid"], a[0], a[1]])

        pos_a, pos_b = None, None
        replans = 0
        for _ in range(80):
            st = pg.evaluate("() => window.__C331.state()")
            replans = max(replans, max((e["replans"] for e in st), default=0))
            us = pg.evaluate("() => window.__PRINT.units()")
            pos_a = next((u for u in us if u["uid"] == ua["uid"]), None)
            pos_b = next((u for u in us if u["uid"] == ub["uid"]), None)
            if not st and pos_a and pos_b:
                break
            time.sleep(0.1)
        print("HEAD-ON FINAL", json.dumps(pos_a, ensure_ascii=False), json.dumps(pos_b, ensure_ascii=False), "replans", replans)
        assert pos_a and pos_b, "对头单位丢失"
        assert not (pos_a["col"] == pos_b["col"] and pos_a["row"] == pos_b["row"]), "两车叠在同一格"
        moved_a = abs(pos_a["col"] - a[0]) + abs(pos_a["row"] - a[1]) > 0
        moved_b = abs(pos_b["col"] - cell_b[0]) + abs(pos_b["row"] - cell_b[1]) > 0
        assert moved_a or moved_b, "对头两车均未避让 / 未移动，疑似死锁"
        pg.screenshot(path=str(SHOTS / "head-on.png"))

        # ============ 4) v329 分流口径 API 不回归 ============
        api = pg.evaluate("""() => ({
          orderMove: typeof window.__C329.orderMove,
          orderAttack: typeof window.__C329.orderAttack,
          clickOrder: typeof window.__C329.clickOrder,
          c331: typeof window.__C331.startMove,
        })""")
        print("API", json.dumps(api, ensure_ascii=False))
        assert api["orderMove"] == "function" and api["orderAttack"] == "function"
        assert api["clickOrder"] == "function" and api["c331"] == "function"

        print("PAGE ERRORS", errs)
        assert errs == [], f"pageerror: {errs}"
        b.close()


if __name__ == "__main__":
    main()
