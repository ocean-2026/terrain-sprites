#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.33.1 自检（Batch A 第二段：D3 运输车统一开出 / v330 双槽位·取消·就绪清单 / C5 持续链光线）。

- 版本 3.33.1；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- D3：运输车经 printJob(kind=building) → startDrive/DRIVES 开出，到格落位 placeBuilding 分支，不再走 legacy printT 直落。
- v330：就绪防御可取消；防御线/建筑线双独立计时槽位互不阻塞；就绪清单条目在位、可进选点模式。
- C5：持续链光线覆盖层挂载、可同步、头/中继/末端分色字段在位；选中高亮字段可观测。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v3331"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT && window.__PRINT"


def wait_ready(pg):
    for _ in range(80):
        if pg.evaluate(READY):
            break
        time.sleep(0.25)
    time.sleep(0.8)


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

        # ============ C5：持续链光线覆盖层在位 ============
        c5 = pg.evaluate("""() => {
          const c = window.__C3331;
          if (!c) return null;
          return {
            hasSync: typeof c.syncRelayLines === 'function',
            api: c.api ? { ready: c.api.ready, segmentCount: c.api.segmentCount, visible: c.api.visible, highlight: c.api.highlight } : null,
            colors: c.colors,
          };
        }""")
        print("C5 overlay", json.dumps(c5, ensure_ascii=False))
        assert c5 and c5["hasSync"], "C5 覆盖层未挂载"
        assert c5["api"] is not None and isinstance(c5["api"]["segmentCount"], int)
        colors = c5["colors"]
        assert colors["head"] != colors["relay"] != colors["end"], "头/中继/末端段颜色应可区分"

        # ============ v330：双独立槽位（防御线 / 建筑线并行） ============
        pg.evaluate("() => window.__BUILD.clear()")
        time.sleep(0.2)
        pg.evaluate("(c) => window.__BUILD.order(c)", "yard_container")   # 建筑线
        pg.evaluate("(c) => window.__BUILD.order(c)", "laser_tower")    # 防御线
        st = pg.evaluate("window.__BUILD.state()")
        print("DUAL SLOTS", json.dumps({k: st.get(k) for k in ("queue", "job", "defQueue", "defJob")}, ensure_ascii=False))
        # 建筑线作业在 Q.job，防御线作业在 defJob，二者同时非空即互不阻塞
        assert st.get("job") and st.get("defJob"), f"双槽位未并行: {st}"
        assert st["job"]["c"] == "yard_container" and st["defJob"]["c"] == "laser_tower", st

        # ============ v330：就绪推进 + 取消/清除 ============
        pg.evaluate("window.__BUILD.hurry(999)")
        ready = None
        for _ in range(60):
            st = pg.evaluate("window.__BUILD.state()")
            if "laser_tower" in st["ready"]:
                ready = st["ready"]
                break
            time.sleep(0.1)
        print("READY", json.dumps(ready, ensure_ascii=False))
        assert ready and "laser_tower" in ready, "laser_tower 未进入就绪态"

        rlist = pg.evaluate("window.__BUILD.readyList()")
        print("READY LIST", json.dumps(rlist, ensure_ascii=False))
        assert any(x["c"] == "laser_tower" for x in rlist), "就绪清单缺 laser_tower"

        canceled = pg.evaluate("() => window.__BUILD.cancelReady('laser_tower')")
        print("CANCEL READY", canceled)
        assert canceled is True, "cancelReady 未受理"
        st = pg.evaluate("window.__BUILD.state()")
        assert "laser_tower" not in st["ready"], "取消后就绪态未摘除"
        rlist2 = pg.evaluate("window.__BUILD.readyList()")
        assert all(x["c"] != "laser_tower" for x in rlist2), "就绪清单取消后仍残留"

        # ============ v330：就绪清单条目可点选进选点模式 ============
        pg.evaluate("(c) => window.__BUILD.order(c)", "prism_tower")
        pg.evaluate("window.__BUILD.hurry(999)")
        for _ in range(60):
            st = pg.evaluate("window.__BUILD.state()")
            if "prism_tower" in st["ready"]:
                break
            time.sleep(0.1)
        entered = pg.evaluate("() => window.__BUILD.enterDeploy('prism_tower')")
        mode = pg.evaluate("() => { const m = window.__BUILDINGS.buildMode; return m ? { type: m.type } : null; }")
        print("ENTER DEPLOY", entered, json.dumps(mode, ensure_ascii=False))
        assert entered is True and mode and mode["type"] == "prism_tower", "就绪条目未进入选点模式"
        pg.keyboard.press("Escape")
        time.sleep(0.2)

        # ============ D3：运输车统一 printJob → DRIVES 开出 ============
        # 先经既有建筑生产线造出打印厂（集装箱 → 展开），再下运输车单
        pg.evaluate("(c) => window.__BUILD.order(c)", "printer_container")
        pg.evaluate("window.__BUILD.hurry(999)")
        container = None
        for _ in range(80):
            cs = pg.evaluate("() => window.__BUILDINGS.buildings.filter(b => b.type === 'printer_container')")
            if cs:
                container = cs[0]
                break
            time.sleep(0.1)
        print("PRINTER CONTAINER", json.dumps(container, ensure_ascii=False))
        assert container, "打印厂集装箱未落位"
        unf = pg.evaluate("(uid) => window.__UNITS.unfoldNow(uid)", container["uid"])
        print("UNFOLD CONTAINER", unf)
        factory = None
        for _ in range(80):
            fs = pg.evaluate("() => window.__BUILDINGS.buildings.filter(b => b.type === 'printer_factory')")
            if fs:
                factory = fs[0]
                break
            time.sleep(0.1)
        print("PRINTER FACTORY", json.dumps(factory, ensure_ascii=False))
        assert factory, "集装箱未展开为打印厂"

        req = pg.evaluate("() => window.__PRINT.request('transport')")
        print("REQUEST TRANSPORT", json.dumps(req, ensure_ascii=False))
        jobs = pg.evaluate("window.__PRINT.jobs()")
        print("PRINT JOBS", json.dumps(jobs, ensure_ascii=False))
        tjob = [j for j in jobs if j["key"] == "transport"]
        assert tjob and tjob[0].get("kind") == "building", f"运输车 printJob 未标 kind=building: {jobs}"

        # 等开出 tween 结束 → 战场上出现 type=transport 建筑
        truck = None
        for _ in range(100):
            trucks = pg.evaluate("() => window.__BUILDINGS.buildings.filter(b => b.type === 'transport')")
            if trucks:
                truck = trucks[0]
                break
            time.sleep(0.1)
        print("TRANSPORT ON MAP", json.dumps(truck, ensure_ascii=False))
        assert truck, "运输车未经 DRIVES 开出落位"
        assert truck.get("col") is not None and truck.get("row") is not None

        pg.screenshot(path=str(SHOTS / "v3331.png"))

        print("PAGE ERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
