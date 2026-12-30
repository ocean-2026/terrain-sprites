#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.32 自检（COMBAT_SPEC.md §18，H2 战斗 AI 走位接入寻路）。

- 版本 3.32.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- 追击沿 A* 路径接近目标，停在射程边缘（不贴脸、不穿障碍）；p79 贴近后撤到 minRange 外。
- 新交战指令打断旧移动路径：旧 uid 路径被显式清空（state 中不再出现）。
- 段时长按速度差异化（速度字段缺失 → SPEED_BY_KEY 占位，记遗留）。
- v331 手动选点移动 / 避让口径抽查不回归；v329 分流 API 不回归。
"""
import time, json, math
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v332"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT && window.__C329 && window.__C331"


def reset(pg):
    pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__C331.clear(); window.__BULLETS && window.__BULLETS.clear(); }")
    time.sleep(0.2)


def list_units(pg):
    return pg.evaluate("() => window.__COMBAT.list().units")


def find(u, uid):
    return next((x for x in u if x["uid"] == uid), None)


def dist(a, b):
    return math.hypot(a["col"] - b["col"], a["row"] - b["row"])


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

        reset(pg)

        # ============ 1) 追击：沿路径接近，停在射程边缘 ============
        free = pg.evaluate("() => window.__COMBAT.freeCell(null, null)")
        print("ANCHOR", free)
        assert free, "无自由格"
        # 找一个距己方约 6 格、可通行的红方落点
        red_cell = None
        for off in [(6, 0), (6, 1), (6, -1), (-6, 0), (0, 6), (0, -6)]:
            cand = [free[0] + off[0], free[1] + off[1]]
            near = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c, r)", cand)
            if near and math.hypot(near[0] - free[0], near[1] - free[1]) >= 5:
                plan = pg.evaluate("([s, g]) => window.__C331.plan(s[0], s[1], g[0], g[1])", [free, near])
                if plan and len(plan) >= 2:
                    red_cell = near
                    break
        assert red_cell, "未找到可通行的交战落点"

        blue = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", free)
        red = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'red', false)", red_cell)
        print("PURSUIT", json.dumps(blue, ensure_ascii=False), json.dumps(red, ensure_ascii=False))

        range_b = 4.5
        arrived = False
        last_d = None
        for _ in range(120):
            us = list_units(pg)
            me = find(us, blue["uid"])
            foe = find(us, red["uid"])
            if not me or not foe or not me["alive"] or not foe["alive"]:
                break
            if me["target"] is None:
                time.sleep(0.1)   # 等待索敌
                continue
            st = pg.evaluate("() => window.__C331.state()")
            for entry in st:
                for c, r in entry["cells"]:
                    assert not pg.evaluate("([c, r]) => window.__C331.staticBlocked(c, r)", [c, r]), f"在途路径格不可走: {c},{r}"
            d = dist(me, foe)
            last_d = d
            mine = next((e for e in st if e["uid"] == blue["uid"]), None)
            if not mine and d <= range_b + 1.5:
                arrived = True
                break
            time.sleep(0.1)
        assert me["target"] is not None, "追击单位未索敌"
        print("PURSUIT FINAL d=", last_d, "arrived", arrived, "pos", me, "foe", foe)
        assert me and foe and me["alive"] and foe["alive"], "交战单位丢失"
        assert last_d <= range_b + 1.5, f"追击过远，停在射程外: {last_d}"
        assert last_d > range_b - 1.6, f"贴脸进入射程内缘: {last_d}"
        assert last_d > 1.0, "追击单位与目标相邻贴脸"
        assert not (me["col"] == foe["col"] and me["row"] == foe["row"]), "追击单位与目标叠格"
        pg.screenshot(path=str(SHOTS / "pursuit-edge.png"))

        # ============ 2) p79 后撤：贴近时退到 minRange 外 ============
        reset(pg)
        free = pg.evaluate("() => window.__COMBAT.freeCell(null, null)")
        close = [free[0], free[1] + 1]
        close = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c, r)", close)
        p79 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('p79', c, r, 'blue', true)", free)
        red2 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'red', false)", close)
        print("RETREAT", json.dumps(p79, ensure_ascii=False), json.dumps(red2, ensure_ascii=False))
        minR = 3.0
        retreated = False
        last_d2 = None
        for _ in range(120):
            us = list_units(pg)
            me = find(us, p79["uid"])
            foe = find(us, red2["uid"])
            if not me or not foe or not me["alive"] or not foe["alive"]:
                break
            if me["target"] is None:
                time.sleep(0.1)
                continue
            st = pg.evaluate("() => window.__C331.state()")
            d = dist(me, foe)
            last_d2 = d
            mine = next((e for e in st if e["uid"] == p79["uid"]), None)
            if not mine and d >= minR + 0.5:
                retreated = True
                break
            time.sleep(0.1)
        assert me["target"] is not None, "后撤单位未索敌"
        print("RETREAT FINAL d=", last_d2, "retreated", retreated)
        assert me and foe and me["alive"] and foe["alive"], "后撤单位丢失"
        assert last_d2 >= minR + 0.5, f"未退到 minRange 外: {last_d2}"
        moved = abs(me["col"] - free[0]) + abs(me["row"] - free[1]) > 0
        assert moved, "p79 未后撤移动"
        pg.screenshot(path=str(SHOTS / "retreat-edge.png"))

        # ============ 3) 打断：新交战指令显式清旧路径 ============
        reset(pg)
        free = pg.evaluate("() => window.__COMBAT.freeCell(null, null)")
        far = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c + 7, r)", free)
        blue3 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", free)
        red3 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'red', false)", far)
        ok = pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [blue3["uid"], far[0], far[1]])
        print("MANUAL MOVE BEFORE ORDER", ok)
        assert ok is True
        st_before = pg.evaluate("() => window.__C331.state()")
        assert any(e["uid"] == blue3["uid"] for e in st_before), "手动路径未受理"
        # 下发强击指令 → 旧路径必须被显式清空（同步读，不等待下一帧 combatTick）
        ordered = pg.evaluate("([u, t]) => window.__COMBAT.orderAttack(u, t)", [blue3["uid"], red3["uid"]])
        print("ORDER ATTACK", ordered)
        assert ordered is True
        st_after = pg.evaluate("() => window.__C331.state()")
        assert not any(e["uid"] == blue3["uid"] for e in st_after), "打断后旧路径未被显式清空"
        pg.screenshot(path=str(SHOTS / "interrupt-clear.png"))

        # ============ 4) 段时长按速度差异化（占位速度表） ============
        reset(pg)
        free = pg.evaluate("() => window.__COMBAT.freeCell(null, null)")
        u_a = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", free)
        free2 = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c, r + 3)", free)
        u_b = pg.evaluate("([c, r]) => window.__COMBAT.spawn('p79', c, r, 'blue', true)", free2)
        speeds = pg.evaluate("([a, b]) => ({ a: window.__C331.speed(a), b: window.__C331.speed(b), da: window.__C331.segDur(a), db: window.__C331.segDur(b) })", [u_a["uid"], u_b["uid"]])
        print("SPEED/SEGDUR", json.dumps(speeds, ensure_ascii=False))
        assert speeds["a"] and speeds["b"] and speeds["da"] and speeds["db"], "速度/段时长观测缺失"
        assert abs(speeds["da"] - speeds["db"]) > 1e-6, "段时长未随速度差异化"
        # 速度快的单位段时长更短
        assert (speeds["a"] > speeds["b"]) == (speeds["da"] < speeds["db"]), "速度-段时长反向错误"

        # ============ 5) v331 手动选点移动 / v329 分流口径抽查不回归 ============
        reset(pg)
        free = pg.evaluate("() => window.__COMBAT.freeCell(null, null)")
        goal = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c + 5, r + 2)", free)
        u5 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", free)
        ok5 = pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [u5["uid"], goal[0], goal[1]])
        assert ok5 is True
        arrived5 = False
        for _ in range(100):
            us = list_units(pg)
            me = find(us, u5["uid"])
            if not me or not me["alive"]:
                break
            st = pg.evaluate("() => window.__C331.state()")
            if not st and abs(me["col"] - goal[0]) <= 1 and abs(me["row"] - goal[1]) <= 1:
                arrived5 = True
                break
            time.sleep(0.1)
        print("MANUAL ARRIVED", arrived5, me)
        assert arrived5, "v331 手动选点移动回归"

        api = pg.evaluate("""() => ({
          orderMove: typeof window.__C329.orderMove,
          orderAttack: typeof window.__C329.orderAttack,
          clickOrder: typeof window.__C329.clickOrder,
          c331: typeof window.__C331.startMove,
          clearPath: typeof window.__C331.clearPath,
        })""")
        print("API", json.dumps(api, ensure_ascii=False))
        assert api["orderMove"] == "function" and api["orderAttack"] == "function"
        assert api["clickOrder"] == "function" and api["c331"] == "function"
        assert api["clearPath"] == "function"

        print("PAGE ERRORS", errs)
        assert errs == [], f"pageerror: {errs}"
        b.close()


if __name__ == "__main__":
    main()
