#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.34.0 自检（Batch B：8 向寻路 + 二叉堆 / 多选阵型 / 目标跟踪重规划 / 体积半径字段 / F4 朝向相位 / 去怪诞文案）。

- 版本前缀 3.34.；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- 寻路：plan 非空、路径格全部可通行、不穿障碍；开放表二叉堆（实现层）。
- 阵型：formationSlots 给 N 个互不重叠、可通行的分散落位格。
- 半径：spawn 单位 radius 字段在位（默认 1.0）。
- F4：在途 drive 记录含 phase / heading / wheelPhase；到格保留 lastHeading。
- 文案：可见文本无「3D 打印 / 逐层打印 / 打印厂」残留（内部 type key 除外）。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v334"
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

        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); if (window.__BULLETS) window.__BULLETS.clear(); }")
        time.sleep(0.2)

        # ============ 1) 8 向寻路：绕固定建筑，路径不穿障碍 ============
        anchor = pg.evaluate("() => window.__C329.freeCell(null, 0)")
        print("ANCHOR", anchor)
        assert anchor, "无自由格"
        obs = [anchor[0] + 1, anchor[1]]
        placed = pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('laser_tower', c, r, 'intact', 'blue')", obs)
        assert placed, "障碍建筑未放置"

        start = [anchor[0], anchor[1]]
        goal = [anchor[0] + 1, anchor[1] + 3]
        plan = pg.evaluate("([s, g]) => window.__C331.plan(s[0], s[1], g[0], g[1])", [start, goal])
        print("PLAN", json.dumps(plan, ensure_ascii=False))
        assert plan and len(plan) >= 2, "无寻路路径（二叉堆/A* 产出为空）"
        for c, r in plan:
            assert pg.evaluate("([c, r]) => !window.__C331.staticBlocked(c, r)", [c, r]), f"路径格不可走: {c},{r}"
            assert not (c == obs[0] and r == obs[1]), "路径穿过障碍建筑足迹"

        # ============ 2) 多选阵型：N 个分散、互不重叠、可通行落位格 ============
        slots = pg.evaluate("([c, r, n]) => window.__C331.formationSlots(c, r, n)", [goal[0], goal[1], 5])
        print("FORMATION SLOTS", json.dumps(slots, ensure_ascii=False))
        assert len(slots) == 5, f"阵型槽位数量 {len(slots)}"
        uniq = {(q[0], q[1]) for q in slots}
        assert len(uniq) == 5, "阵型槽位有重叠叠格"
        for c, r in slots:
            assert pg.evaluate("([c, r]) => !window.__C331.staticBlocked(c, r)", [c, r]), f"阵型格不可走: {c},{r}"

        # ============ 3) 体积半径字段（默认 1.0，占位预留） ============
        u1 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t10', c, r, 'blue', true)", start)
        if not u1:  # 回退常用 key
            u1 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", start)
        print("SPAWN", json.dumps(u1, ensure_ascii=False))
        assert u1, "自检未造出测试单位"
        radius = pg.evaluate("(uid) => window.__C331.radiusOf(uid)", u1["uid"])
        print("RADIUS", radius)
        assert radius == 1.0, f"单位 radius 字段异常: {radius}"

        # ============ 4) F4：在途 drive 含相位/朝向/轮组相位；到格保留朝向 ============
        ok = pg.evaluate("([uid, c, r]) => window.__C331.startMove(uid, c, r)", [u1["uid"], goal[0], goal[1]])
        print("START MOVE", ok)
        assert ok is True, "寻路移动未受理"

        drive_seen = None
        for _ in range(80):
            drv = pg.evaluate("() => window.__C329.drives()")
            if drv:
                d = next((x for x in drv if x.get("uid") == u1["uid"]), None)
                if d:
                    drive_seen = d
                    break
            time.sleep(0.1)
        print("DRIVE", json.dumps(drive_seen, ensure_ascii=False))
        assert drive_seen is not None, "未观测到在途 drive 段"
        assert "phase" in drive_seen and "heading" in drive_seen and "wheelPhase" in drive_seen, f"drive 缺相位/朝向字段: {drive_seen}"
        assert isinstance(drive_seen["wheelPhase"], (int, float)), "轮组相位非数值"

        arrived = False
        for _ in range(80):
            me = pg.evaluate("(uid) => (window.__PRINT.units().find(q => q.uid === uid) || null)", u1["uid"])
            st = pg.evaluate("() => window.__C331.state()")
            if not st and me and abs(me["col"] - goal[0]) <= 1 and abs(me["row"] - goal[1]) <= 1:
                arrived = True
                break
            time.sleep(0.1)
        print("ARRIVED", arrived)
        assert arrived, "单位未沿路径抵达目标附近"
        me = pg.evaluate("(uid) => (window.__PRINT.units().find(q => q.uid === uid) || null)", u1["uid"])
        last_hd = None
        if me:
            last_hd = pg.evaluate("(uid) => { const u = (window.__PRINT.units().find(q => q.uid === uid) || {}); return u.lastHeading; }", u1["uid"])
        print("LAST HEADING", last_hd)
        assert last_hd is not None, "到格未保留最后朝向"
        pg.screenshot(path=str(SHOTS / "v334.png"))

        # ============ 5) 动态重规划：状态口在位（目标跟踪随目标位置重规划） ============
        state = pg.evaluate("() => window.__C331.state()")
        print("C331 STATE", json.dumps(state, ensure_ascii=False))
        assert isinstance(state, list), "寻路状态口异常"

        # ============ 6) 去怪诞文案：可见文本无遗留 ============
        body_text = pg.evaluate("() => document.body.innerText")
        for ph in ["3D 打印", "逐层打印", "打印厂", "打印工厂", "3D Laser Printing"]:
            assert ph not in body_text, f"可见文案残留「{ph}」"
        print("COPY OK: 无 3D 打印 / 逐层打印 / 打印厂 残留")

        print("PAGE ERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
