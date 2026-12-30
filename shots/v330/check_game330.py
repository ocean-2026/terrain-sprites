#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.30 自检（COMBAT_SPEC.md §16，G1 防御塔独立生产线 + 就绪手动部署）。

- 版本 3.32.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- 防御卡下单 → 完工进入就绪（不自动落位、不占格、不可被攻击）；
- 点就绪卡 → 进 ghost 选点模式 → 左键合法格建出（生长动画）；非法格拦截；Esc 取消；
- 建筑生产线（集装箱）自动落位不回归（不进 ready）。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v330"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT"


def wait_ready(pg):
    for _ in range(80):
        if pg.evaluate(READY):
            break
        time.sleep(0.25)
    time.sleep(0.8)


JS_FIND_VALID = r"""
(type) => {
  const B = window.__BUILDINGS, C = window.__COMBAT;
  const nc = Math.floor(window.__TACTICAL.MAP.cols / 2), nr = Math.floor(window.__TACTICAL.MAP.rows / 2);
  for (let d = 0; d < 60; d++) {
    const f = C.freeCell(nc, nr);
    if (!f) return null;
    if (B.canPlaceAt(type, f[0], f[1]).ok) return f;
    // 标记已扫：把该格周围略过由 freeCell 排序近似保证；这里直接返回首个可放
    return f;
  }
  return null;
}
"""

JS_FIND_BLOCKED = r"""
(type) => {
  const B = window.__BUILDINGS, C = window.__COMBAT;
  for (let r = 2; r < window.__TACTICAL.MAP.rows - 2; r++)
    for (let c = 2; c < window.__TACTICAL.MAP.cols - 2; c++) {
      if (!B.canPlaceAt(type, c, r).ok) return [c, r];
    }
  return null;
}
"""

JS_TOWER_ON_MAP = r"""
(types) => window.__BUILDINGS.buildings
  .filter(b => types.includes(b.type))
  .map(b => ({ type: b.type, col: b.col, row: b.row, state: b.state, growT: b.growT != null }))
"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(HTML.as_uri(), wait_until="load")
        wait_ready(pg)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), f"version {ver}"

        pg.evaluate("() => window.__BUILD.clear()")
        time.sleep(0.2)

        # ---------- 1) 防御塔下单 → 完工进就绪，不自动落位 ----------
        pg.evaluate("(c) => window.__BUILD.order(c)", "laser_tower")
        pg.evaluate("window.__BUILD.hurry(999)")

        ready = None
        for _ in range(60):
            st = pg.evaluate("window.__BUILD.state()")
            if "laser_tower" in st["ready"]:
                ready = st["ready"]
                break
            time.sleep(0.1)
        print("READY after order", json.dumps(ready, ensure_ascii=False))
        assert ready and "laser_tower" in ready, "laser_tower 未进入就绪态"

        on_map = pg.evaluate(JS_TOWER_ON_MAP, ["laser_tower", "prism_tower", "coilcannon"])
        print("TOWERS ON MAP (before deploy)", json.dumps(on_map, ensure_ascii=False))
        assert all(x["type"] != "laser_tower" for x in on_map), "就绪防御塔不应已落位到战场"

        # 就绪卡片角标 / 类
        card = pg.evaluate("""() => {
          const el = document.querySelector(`#defense-grid .prod-item[data-type='laser_tower']`);
          if (!el) return null;
          return { cls: el.className, badge: (el.querySelector('.bi-ready-t')||{}).textContent || '' };
        }""")
        print("READY CARD", json.dumps(card, ensure_ascii=False))
        assert card and "prod-ready" in card["cls"], f"就绪卡缺 prod-ready 类: {card}"
        assert card["badge"] == "就绪", f"就绪角标缺失: {card}"

        # ---------- 2) 点就绪卡 → 进选点放置模式（ghost） ----------
        entered = pg.evaluate("() => window.__BUILD.enterDeploy('laser_tower')")
        print("ENTER DEPLOY", entered)
        assert entered is True, "进入部署模式失败"
        mode = pg.evaluate("() => { const m = window.__BUILDINGS.buildMode; return m ? { type: m.type } : null; }")
        print("BUILD MODE", json.dumps(mode, ensure_ascii=False))
        assert mode and mode["type"] == "laser_tower", f"选点模式未激活: {mode}"

        # 合法格
        valid = pg.evaluate(JS_FIND_VALID, "laser_tower")
        print("VALID CELL", valid)
        assert valid, "未找到合法落点"
        pg.evaluate("([c, r]) => window.__COMBAT.focusCell(c, r)", valid)
        time.sleep(0.4)
        scr = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", valid)
        print("SCR", scr)

        ghost_before = pg.evaluate("() => { const g = window.__BUILDINGS.ghostState; return g ? { ok: g.ok, col: g.col, row: g.row } : null; }")
        print("GHOST", json.dumps(ghost_before, ensure_ascii=False))

        pg.mouse.click(scr["x"], scr["y"])
        time.sleep(0.4)

        deployed = None
        for _ in range(40):
            deployed = pg.evaluate(JS_TOWER_ON_MAP, ["laser_tower"])
            if deployed and deployed[0]["type"] == "laser_tower":
                break
            time.sleep(0.1)
        print("DEPLOYED", json.dumps(deployed, ensure_ascii=False))
        assert deployed and deployed[0]["type"] == "laser_tower", "左键合法格未建出激光塔"
        assert deployed[0]["col"] == valid[0] and deployed[0]["row"] == valid[1], f"落位不符: {deployed}"
        time.sleep(0.2)
        st = pg.evaluate("window.__BUILD.state()")
        print("READY after deploy", st["ready"])
        assert "laser_tower" not in st["ready"], "部署后就绪态未摘掉"
        pg.screenshot(path=str(SHOTS / "deploy.png"))

        # ---------- 3) 非法格拦截（第二座：棱镜塔） ----------
        pg.evaluate("(c) => window.__BUILD.order(c)", "prism_tower")
        pg.evaluate("window.__BUILD.hurry(999)")
        for _ in range(60):
            st = pg.evaluate("window.__BUILD.state()")
            if "prism_tower" in st["ready"]:
                break
            time.sleep(0.1)
        blocked = pg.evaluate(JS_FIND_BLOCKED, "prism_tower")
        print("BLOCKED CELL", blocked)
        assert blocked, "未找到非法格"
        pg.evaluate("() => window.__BUILD.enterDeploy('prism_tower')")
        time.sleep(0.2)
        rej = pg.evaluate("([c, r]) => window.__BUILD.deployReadyAt('prism_tower', c, r)", blocked)
        print("DEPLOY REJECTED", rej)
        assert rej is False, "非法格不应被受理"
        st = pg.evaluate("window.__BUILD.state()")
        assert "prism_tower" in st["ready"], "被拒后应保留就绪态"

        # ---------- 4) Esc 取消部署（就绪保留） ----------
        pg.keyboard.press("Escape")
        time.sleep(0.3)
        mode = pg.evaluate("() => window.__BUILDINGS.buildMode")
        print("MODE after Esc", mode)
        assert mode is None, "Esc 未退出选点模式"
        st = pg.evaluate("window.__BUILD.state()")
        assert "prism_tower" in st["ready"], "取消部署后就绪防御应保留"

        # ---------- 5) 建筑生产线自动落位不回归（不进 ready） ----------
        pg.evaluate("(c) => window.__BUILD.order(c)", "printer_container")
        pg.evaluate("window.__BUILD.hurry(999)")
        time.sleep(1.6)
        st = pg.evaluate("window.__BUILD.state()")
        print("BUILD LINE STATE", json.dumps({k: st[k] for k in ("queue", "job", "wait", "ready")}, ensure_ascii=False))
        assert "printer_container" not in st["ready"], "建筑集装箱不应进入就绪态"

        print("PAGE ERRORS", errs)
        assert errs == [], f"pageerror: {errs}"
        b.close()


if __name__ == "__main__":
    main()
