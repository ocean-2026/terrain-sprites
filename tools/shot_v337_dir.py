#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.37.0 自检：8 向朝向单位图集接入。

检查项：
  - READY 全局就绪；console / pageerror 收集，PAGE ERRORS 必须为空；
  - window.__UNIT_DIR_META__ 存在且 units 长度 9；__UNIT_DIR_ATLAS_URL__ 非空 data URL；
  - window.__UNITS.version === '3.37.0'；
  - __UNIT_DIR__ 就绪后 keys 9 台；frameFor 对 transport / 未知台回退 null；
    blue/red × 完好/受损均能解析到帧（不抛错）；
  - spawn 一台 dir 单位 → dir 层实例数 ≥1，旧单位层实例数保持 0（未走旧单帧）；
  - 截图 shots/v337_dir_frames.png（全景）+ shots/v337_dir_unit.png（单位裁图）。
"""
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v337"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && window.__MAPGEN"


def wait_until(pg, expr, timeout=20.0, step=0.25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(expr):
            return True
        time.sleep(step)
    raise AssertionError("timeout waiting for: " + expr)


def main():
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:400]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)

        # ---- 1) meta / atlas / version ----
        info = pg.evaluate("""() => ({
          meta: !!(window.__UNIT_DIR_META__ && window.__UNIT_DIR_META__.units),
          nUnits: window.__UNIT_DIR_META__ ? window.__UNIT_DIR_META__.units.length : -1,
          url: window.__UNIT_DIR_ATLAS_URL__ || '',
          ver: window.__UNITS.version,
          dirApi: !!window.__UNIT_DIR__,
        })""")
        print("init:", json.dumps(info, ensure_ascii=False))
        assert info["meta"] is True and info["nUnits"] == 9, info
        assert info["url"].startswith("data:image/png;base64,") and len(info["url"]) > 100000, info["url"][:60]
        assert info["ver"] == "3.37.0", info["ver"]
        assert info["dirApi"] is True

        # ---- 2) dir 图集就绪 ----
        wait_until(pg, "window.__UNIT_DIR__ && window.__UNIT_DIR__.ready() === true", timeout=15.0)
        keys = pg.evaluate("window.__UNIT_DIR__.keys()")
        assert len(keys) == 9, keys
        print("dir keys:", keys)

        # ---- 3) 选帧 / 回退抽查 ----
        fb = pg.evaluate("""() => ({
          transport: window.__UNIT_DIR__.frameFor('transport', { team: 'blue', hp: 300, maxHp: 300 }, 0),
          missing: window.__UNIT_DIR__.frameFor('no_such_unit', { team: 'blue' }, 0),
          blueOk: !!window.__UNIT_DIR__.frameFor('p130', { team: 'blue', hp: 300, maxHp: 300 }, 0),
          blueDmg: !!window.__UNIT_DIR__.frameFor('p130', { team: 'blue', hp: 100, maxHp: 300 }, 2.2),
          redOk: !!window.__UNIT_DIR__.frameFor('c67', { team: 'red', hp: 400, maxHp: 400 }, 1.1),
          redDmg: !!window.__UNIT_DIR__.frameFor('c67', { team: 'red', hp: 90, maxHp: 400 }, 4.0),
        })""")
        print("frame fallback/layer:", json.dumps(fb, ensure_ascii=False))
        assert fb["transport"] is None and fb["missing"] is None, fb
        assert fb["blueOk"] and fb["blueDmg"] and fb["redOk"] and fb["redDmg"], fb

        # ---- 4) 找空地 spawn 一台 dir 单位 ----
        cell = pg.evaluate("""() => {
          const MAP = window.__TACTICAL.MAP;
          const occ = new Set();
          for (const x of window.__UNITS.buildings()) occ.add(x.col + ',' + x.row);
          for (const u of window.__PRINT.units()) occ.add(u.col + ',' + u.row);
          for (let r = 0; r < MAP.rows; r++) for (let c = 0; c < MAP.cols; c++) {
            const m = MAP.mat[r * MAP.cols + c];
            if (m === 0 || m === 2) continue;                 /* VOID / WATER */
            if (MAP.slope && MAP.slope[r * MAP.cols + c]) continue;
            if (occ.has(c + ',' + r)) continue;
            return [c, r];
          }
          return null;
        }""")
        assert cell, "no free cell"
        spawned = pg.evaluate("([c, r]) => window.__PRINT.spawn('p130', c, r)", cell)
        assert spawned and spawned["uid"], spawned
        time.sleep(0.6)

        layers = pg.evaluate("""() => ({
          dir: window.__UNIT_DIR__.layerCount(),
          old: window.__PRINT.layerCount(),
          units: window.__PRINT.units().map(u => ({ key: u.key, col: u.col, row: u.row, hp: u.hp, maxHp: u.maxHp })),
        })""")
        print("layers:", json.dumps(layers, ensure_ascii=False))
        assert layers["dir"] >= 1, layers
        assert layers["old"] == 0, layers      # dir 台不应落到旧单帧层

        # ---- 5) 截图：关 fog 遮罩，对准预置单位簇 ----
        pg.evaluate("""() => {
          window.__FOG_SHADE__ = () => 1;
          const T = window.__TACTICAL;
          const u = window.__PRINT.units().find(q => q.key === 'p130') || window.__PRINT.units()[0];
          const HW = T.MAP.cols / 2, HD = T.MAP.rows / 2;
          if (T.panTarget && u) { T.panTarget.set(u.col + 0.5 - HW, 0, u.row + 0.5 - HD); T.updateCamera && T.updateCamera(); }
        }""")
        time.sleep(0.8)
        pg.screenshot(path=str(SHOTS / "v337_dir_frames.png"))
        # 裁一台单位附近（屏幕坐标）
        pos = pg.evaluate("""() => {
          const T = window.__TACTICAL;
          const u = window.__PRINT.units().find(q => q.key === 'p130') || window.__PRINT.units()[0];
          const p = T.tileToScreen(u.col, u.row);
          return { x: p.x, y: p.y, vp: [innerWidth, innerHeight] };
        }""")
        print("unit screen pos:", pos)
        cx = max(0, min(pos["x"] - 110, pos["vp"][0] - 220))
        cy = max(0, min(pos["y"] - 90, pos["vp"][1] - 180))
        pg.screenshot(path=str(SHOTS / "v337_dir_unit.png"),
                      clip={"x": cx, "y": cy, "width": 220, "height": 180})

        # ---- 6) 错误断言 ----
        assert not errs, errs
        print("OK: v337 self-check passed, dir=%d old=%d" % (layers["dir"], layers["old"]))
        b.close()


if __name__ == "__main__":
    main()
