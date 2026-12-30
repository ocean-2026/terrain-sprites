#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.28 自检（D1–D5）。

- 版本 3.32.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- D3：抽 ≥2 型坦克（不同 key）走打印完成，断言进入 DRIVES（__DRIVES316 /
  __PRINT.driving）并最终到格 spawn 出现在 UNITS；运输车类型 / 调试口不回归。
- D4：选中打印厂状态文案无「T 打印运输车」；DOM 无 #print-btn；T 键不再生成运输车。
- D5：DOM 无 .bi-prog / .bi-pct 节点；状态栏无 PRODUCING · nn% 进度文案。
- D1/D2：__ANIM328 观测到完工触发标记 / idle 相位；截图存 shots/v328/。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v328"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__COMBAT && window.__BUILDINGS && window.__ANIM328"

JS_PLACE_PRINTER = r"""
() => {
  const B = window.__BUILDINGS, T = window.__TACTICAL, C = window.__COMBAT;
  C.reset(); window.__BULLETS && window.__BULLETS.clear();
  const anchor = C.freeCell(128, 96);
  let site = null;
  outer:
  for (let r = anchor[1] - 6; r <= anchor[1] + 6; r++)
    for (let c = anchor[0] - 6; c <= anchor[0] + 6; c++) {
      const i = C.cellInfo(c, r);
      if (i.land && i.unit && i.bld && T.canPlaceAt('printer_factory', c, r).ok) { site = [c, r]; break outer; }
    }
  if (!site) return { error: 'no free printer site', anchor };
  const b = T.placeBuilding('printer_factory', site[0], site[1], 'intact', 'blue');
  if (!b) return { error: 'place printer failed', site };
  return { uid: b.uid, col: b.col, row: b.row };
}
"""

JS_D5_DOM = r"""
() => {
  return {
    progNodes: document.querySelectorAll('.bi-prog').length,
    pctNodes: document.querySelectorAll('.bi-pct').length,
    printBtn: !!document.querySelector('#print-btn'),
    status: (document.getElementById('ro-status') || {}).textContent || '',
  };
}
"""

JS_UNIT_SNAP = r"""
() => {
  const P = window.__PRINT;
  return {
    keys: P.units().map((u) => u.key),
    jobs: P.jobs(),
    driving: P.driving(),
  };
}
"""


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

        # ---- D5: 进度 UI 节点 / 文案 ----
        d5 = pg.evaluate(JS_D5_DOM)
        print("D5", json.dumps(d5, ensure_ascii=False))
        assert d5["progNodes"] == 0, f"bi-prog 节点残留 {d5['progNodes']}"
        assert d5["pctNodes"] == 0, f"bi-pct 节点残留 {d5['pctNodes']}"
        assert d5["printBtn"] is False, "#print-btn 残留"
        assert "PRODUCING" not in d5["status"], f"状态栏 PRODUCING 残留: {d5['status']}"
        assert "%" not in d5["status"] or "%" not in d5["status"].split("·")[-1], d5["status"]

        placed = pg.evaluate(JS_PLACE_PRINTER)
        print("PLACE", json.dumps(placed, ensure_ascii=False))
        assert "error" not in placed, placed
        printer_uid = placed["uid"]

        pg.evaluate("() => window.__PRINT.clear()")   # 清掉预设演示单位，避免污染 key 判定
        time.sleep(0.2)

        roster = pg.evaluate("() => window.__PRINT.roster().map(u => u.key)")
        print("ROSTER", roster)
        assert len(roster) >= 2, roster
        keys = roster[:2]
        assert keys[0] != keys[1]

        # ---- D3: 逐台下单 → DRIVES → spawn（两段式：先抓开出段，再抓到格） ----
        driving_seen = {k: False for k in keys}
        for key in keys:
            before = set(u["uid"] for u in pg.evaluate("() => window.__PRINT.units()"))
            req = pg.evaluate(f"() => window.__PRINT.request({json.dumps(key)})")
            print("REQUEST", key, json.dumps(req, ensure_ascii=False))
            assert req.get("ok"), req

            kj = json.dumps(key)
            def in_driving():
                return pg.evaluate(
                    "() => { const P = window.__PRINT; const raw = (window.__DRIVES316 || []).map(d => d.key);"
                    " return P.driving().some(d => d.key === " + kj + ") || raw.includes(" + kj + "); }")

            for _ in range(120):                       # 段一：进入开出 tween
                if in_driving():
                    driving_seen[key] = True
                    break
                time.sleep(0.1)
            assert driving_seen[key], f"{key} 未进入 DRIVES"

            spawned_uid = None
            for _ in range(120):                       # 段二：到格 spawn
                fresh = [u for u in pg.evaluate("() => window.__PRINT.units()")
                         if u["uid"] not in before and u["key"] == key]
                if fresh:
                    spawned_uid = fresh[0]["uid"]
                    break
                time.sleep(0.1)
            assert spawned_uid is not None, f"{key} 未到格 spawn"
            print("SPAWNED", key, "uid", spawned_uid, "driving_seen", driving_seen[key])
        assert all(driving_seen.values()), f"未进入 DRIVES: {driving_seen}"

        # 完工标记（D1）应已记录到 print 事件
        time.sleep(0.2)
        done = pg.evaluate("() => window.__ANIM328.done()")
        print("DONE", json.dumps(done, ensure_ascii=False))
        assert len(done) >= 1, "无完工触发标记"
        assert any(e["kind"] == "print" for e in done), "缺 print 完工事件"

        # ---- D4: 选中打印厂状态文案 ----
        scr = pg.evaluate(f"() => {{ const b = window.__BUILDINGS.buildings.find(q => q.uid === {printer_uid}); return window.__BUILDINGS.screenOf(b); }}")
        print("SCR", json.dumps(scr, ensure_ascii=False))
        pg.mouse.click(scr["cx"], scr["cy"])
        time.sleep(0.4)
        status = pg.evaluate("() => (document.getElementById('ro-status') || {}).textContent || ''")
        print("STATUS", status)
        assert "T 打印运输车" not in status, f"状态文案残留 T: {status}"
        assert "print-btn" not in status

        # T 键不再生成运输车
        before_tr = set(u["uid"] for u in pg.evaluate("() => window.__PRINT.units()") if u["key"] == "transport")
        pg.keyboard.press("t")
        pg.keyboard.press("T")
        time.sleep(0.5)
        after_tr = set(u["uid"] for u in pg.evaluate("() => window.__PRINT.units()") if u["key"] == "transport")
        print("TRANSPORT before/after", len(before_tr), len(after_tr))
        assert after_tr == before_tr, "T 键生成了运输车"

        # 运输车类型 / 调试口不回归
        types = pg.evaluate("() => window.__UNITS.types")
        assert "transport" in types, "transport 类型缺失"
        assert pg.evaluate("() => typeof window.__UNITS.printStart === 'function'"), "printStart 调试口缺失"

        # ---- D2: idle 相位可观测 ----
        idle = pg.evaluate("() => window.__ANIM328.idle()")
        running = pg.evaluate("() => window.__ANIM328.running()")
        print("IDLE n", len(idle), "RUNNING n", len(running))
        assert len(idle) >= 1, "idle 快照为空"
        assert any(x["running"] for x in idle), "无运行态建筑"
        assert all("phase" in x and "breath" in x for x in idle), "idle 缺相位/呼吸字段"

        # 主动触发一次完工标记（调试口）
        marked = pg.evaluate(f"() => window.__ANIM328.mark({printer_uid})")
        assert marked is True
        done2 = pg.evaluate("() => window.__ANIM328.done()")
        assert any(e["uid"] == printer_uid and e["kind"] == "api" for e in done2)

        pg.screenshot(path=str(SHOTS / "game328.png"))
        print("PAGEERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
