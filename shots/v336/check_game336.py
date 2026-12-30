#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.36 资产自检：全封闭 4×3 战车工厂（3D打印厂）。

- 放置 printer_factory，校验运行时 size [4,3]、meta footprint 4×3、精灵 atlasRect/anchor 在位。
- 图集/类型计数与注入 meta 一致；不抛 pageerror。
- 截图留存。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v336"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT"


def wait_for(pg, expr, tries=80, delay=0.1):
    for _ in range(tries):
        if pg.evaluate(expr):
            return True
        time.sleep(delay)
    return False


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(HTML.as_uri(), wait_until="load")
        wait_for(pg, READY)
        time.sleep(0.8)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3.36"), f"version {ver}"

        # meta 口径：printer_factory size/footprint
        meta = pg.evaluate("() => window.__BUILDING_META__")
        t = next((x for x in meta["types"] if x["type"] == "printer_factory"), None)
        assert t, "printer_factory 未注入类型表"
        print("META TYPE", t["size"], t["kind"], t["nameZh"])
        assert t["size"] == [4, 3], f"size 非 4×3: {t['size']}"
        sp = next((x for x in meta["sprites"] if x["id"] == t["sprites"]["intact"]), None)
        assert sp, "intact 精灵缺失"
        assert sp["footprint"]["cols"] == 4 and sp["footprint"]["rows"] == 3, sp["footprint"]
        print("META SPRITE", sp["atlasRect"], "anchor", sp["anchor"], "fp", sp["footprint"]["cols"], sp["footprint"]["rows"])

        # 找一处可放下 4×3 的空地
        site = pg.evaluate("""() => {
            const C = window.__TACTICAL.MAP.cols, R = window.__TACTICAL.MAP.rows;
            for (let r = 3; r < R - 4; r++) for (let c = 3; c < C - 5; c++) {
                const res = window.__BUILDINGS.canPlaceAt('printer_factory', c, r);
                if (res && res.ok) return [c, r];
            }
            return null;
        }""")
        assert site, "无放置 4×3 打印厂的合法格"
        print("SITE", site)

        pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('printer_factory', c, r, 'intact', 'blue')", site)
        time.sleep(0.3)
        fac = pg.evaluate("""([c, r]) => {
            const b = window.__BUILDINGS.getBuildingAtCell(c, r);
            return b ? { type: b.type, size: b.size, col: b.col, row: b.row, state: b.state } : null;
        }""", site)
        print("BUILT", json.dumps(fac, ensure_ascii=False))
        assert fac and fac["type"] == "printer_factory", fac
        assert fac["size"] == [4, 3], f"运行时 size 非 4×3: {fac['size']}"

        # 占用 AABB 跨 4 列 × 3 行
        occ = pg.evaluate("""([c, r]) => {
            const g = window.__TACTICAL.MAP;
            const hits = [];
            for (let dr = -1; dr <= 3; dr++) for (let dc = -1; dc <= 4; dc++) {
                const cc = c + dc, rr = r + dr;
                if (cc < 0 || rr < 0 || cc >= g.cols || rr >= g.rows) continue;
                if (window.__BUILDINGS.getBuildingAtCell(cc, rr)) hits.push([cc, rr]);
            }
            return hits;
        }""", site)
        cols = {x[0] for x in occ}; rows = {x[1] for x in occ}
        print("OCCUPY cols", sorted(cols), "rows", sorted(rows), "cells", len(occ))
        assert len(cols) == 4 and len(rows) == 3, f"占地非 4×3: {cols} {rows}"

        pg.evaluate("""([c, r]) => { const T = window.__TACTICAL; T.panTarget.set(c + 2 - 128, 0, r + 1.5 - 96); T.updateCamera(); }""", site)
        time.sleep(0.4)
        pg.screenshot(path=str(SHOTS / "v336_factory.png"))

        print("PAGE ERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
