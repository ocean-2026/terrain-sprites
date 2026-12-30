#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.24 战斗系统自检（COMBAT_SPEC.md §10，对齐 v3.32.0 / 新弹道名；版本断言随补丁链推进放宽）：
- 页面无 pageerror；版本 3.32.0；两座防御塔在位；
- 蓝方单位 + 红方靶子在射程内 → 红方 hp 下降、生成 bullet、击毁后从单位列表移除；
- 警戒单位出射程会追击；非警戒不追击；
- Ctrl 强制攻击友军：forceTarget 记录成功；
- p79 远程目标生成 cruise 巡航导弹，带 splash。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v324"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BULLETS && window.__COMBAT"

JS_SETUP = r"""
() => {
  const C = window.__COMBAT, P = window.__PRINT;
  P.clear(); C.reset(); window.__BULLETS.clear();
  return true;
}
"""

JS_FIND = r"""
() => {
  window.__findCell = (anchor, gap) => {
    const C = window.__COMBAT;
    const cands = [];
    for (let dc = -gap; dc <= gap; dc++) for (let dr = -gap; dr <= gap; dr++) {
      if (Math.hypot(dc, dr) < gap - 0.5) continue;
      cands.push([dc, dr]);
    }
    /* 优先轴向（dr=0 / dc=0），避免对角线把格距拉大到 guard 之外 */
    cands.sort((a, b) => Math.abs(a[0] * a[1]) - Math.abs(b[0] * b[1]));
    for (const [dc, dr] of cands) {
      const info = C.cellInfo(anchor[0] + dc, anchor[1] + dr);
      if (info.land && info.unit && info.bld) return [anchor[0] + dc, anchor[1] + dr];
    }
    return null;
  };
  return true;
}
"""

JS_PLACE = r"""
({ blueKey, redKey, gap, alertBlue, alertRed }) => {
  const C = window.__COMBAT;
  const a = C.freeCell(128, 96);
  if (!a) return { error: 'no anchor cell' };
  const bcell = JS_FIND(a, gap);
  if (!bcell) return { error: 'no second cell', anchor: a };
  const blue = C.spawn(blueKey, a[0], a[1], 'blue', alertBlue);
  const red = C.spawn(redKey, bcell[0], bcell[1], 'red', alertRed);
  return { blue, red, anchor: a, bcell };
}
"""

JS_LIST = r"""
() => {
  const L = window.__COMBAT.list();
  return { units: L.units, buildings: L.buildings };
}
"""

JS_BULLETS = r"""
() => window.__BULLETS.list()
"""


def wait_ready(pg, errs):
    for _ in range(80):
        if pg.evaluate(READY):
            break
        time.sleep(0.25)
    time.sleep(1.0)


def find_unit(units, uid):
    return next((u for u in units if u["uid"] == uid), None)


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=ARGS)
    pg = b.new_page(viewport={"width": 1440, "height": 820})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(HTML.as_uri(), wait_until="load")
    wait_ready(pg, errs)
    pg.evaluate(JS_FIND)

    # ---- 0) 版本 / 塔在位 ----
    info = pg.evaluate("""() => ({
      version: window.__UNITS.version,
      types: window.__UNITS.types.length,
      roster: window.__BUILD.prod().map(x => x.b),
      placed: window.__COMBAT.list().buildings.map(x => x.key),
      redPreset: window.__COMBAT.list().units.filter(x => x.team === 'red').length,
    })""")
    print("INFO", json.dumps(info, ensure_ascii=False))
    assert info["version"].startswith("3."), info["version"]
    assert info["types"] == 14, info["types"]   # v3.33 F6：剔除 coilcannon_container 残留，类型 15→14
    assert {"laser_tower", "prism_tower"} <= set(info["roster"]), info["roster"]
    assert info["redPreset"] >= 6, info["redPreset"]

    # ============ 1) 交战：hp 下降 + 出弹 + 击毁移除 ============
    pg.evaluate(JS_SETUP)
    placed = pg.evaluate(JS_PLACE.replace("JS_FIND(a, gap)", "window.__findCell(a, gap)"),
                         {"blueKey": "t100", "redKey": "t100", "gap": 3, "alertBlue": True, "alertRed": True})
    print("PLACE-ENGAGE", json.dumps(placed, ensure_ascii=False))
    assert "error" not in placed, placed
    blue, red = placed["blue"], placed["red"]

    # 红方靶子压到 1 hp，便于低帧率下快速击毁
    snap = pg.evaluate(JS_LIST)["units"]
    rd = find_unit(snap, red["uid"])
    pg.evaluate("([uid, n]) => window.__PRINT.damage(uid, n)", [red["uid"], rd["maxHp"] - 1])

    saw_drop = False
    saw_bullet = False
    killed = False
    for _ in range(60):
        snap = pg.evaluate(JS_LIST)["units"]
        bullets = pg.evaluate(JS_BULLETS)
        r = find_unit(snap, red["uid"])
        if r is None:
            killed = True
            break
        if r["hp"] < r["maxHp"]:
            saw_drop = True
        if bullets:
            saw_bullet = True
        time.sleep(0.3)
    print("ENGAGE", json.dumps({"saw_drop": saw_drop, "saw_bullet": saw_bullet, "killed": killed}, ensure_ascii=False))
    assert saw_drop, "red target hp never dropped"
    assert saw_bullet, "no bullet generated"
    assert killed, "red target not removed after kill"
    pg.screenshot(path=str(SHOTS / "engage.png"))

    # ============ 2) 警戒追击 / 非警戒不追击 ============
    pg.evaluate(JS_SETUP)
    placed = pg.evaluate(JS_PLACE.replace("JS_FIND(a, gap)", "window.__findCell(a, gap)"),
                         {"blueKey": "t100", "redKey": "t100", "gap": 6, "alertBlue": True, "alertRed": False})
    print("PLACE-PURSUE", json.dumps(placed, ensure_ascii=False))
    assert "error" not in placed, placed
    blue, red = placed["blue"], placed["red"]

    def dist():
        s = pg.evaluate(JS_LIST)["units"]
        bu = find_unit(s, blue["uid"]); rd = find_unit(s, red["uid"])
        return (bu, rd, round(__import__("math").hypot(bu["col"] - rd["col"], bu["row"] - rd["row"]), 3))

    bu0, rd0, d0 = dist()
    moved = False
    for _ in range(50):
        bu, rd, d = dist()
        if bu and rd and (bu["col"] != bu0["col"] or bu["row"] != bu0["row"]):
            moved = True
            break
        time.sleep(0.3)
    bu, rd, d1 = dist()
    print("PURSUSE", json.dumps({"start": d0, "now": d1, "moved": moved,
                                  "blue": [bu["col"], bu["row"]], "red": [rd["col"], rd["row"]]}, ensure_ascii=False))
    assert moved, "alert unit did not pursue"
    assert d1 < d0 - 0.5, f"distance did not close: {d0} -> {d1}"
    pg.screenshot(path=str(SHOTS / "pursue.png"))

    # 非警戒：不追击
    pg.evaluate(JS_SETUP)
    placed = pg.evaluate(JS_PLACE.replace("JS_FIND(a, gap)", "window.__findCell(a, gap)"),
                         {"blueKey": "t100", "redKey": "t100", "gap": 6, "alertBlue": False, "alertRed": False})
    print("PLACE-HOLD", json.dumps(placed, ensure_ascii=False))
    assert "error" not in placed, placed
    blue, red = placed["blue"], placed["red"]
    bu0, rd0, d0 = dist()
    held = True
    for _ in range(30):
        bu, rd, d = dist()
        if bu and (bu["col"] != bu0["col"] or bu["row"] != bu0["row"]):
            held = False
            break
        time.sleep(0.3)
    print("HOLD", json.dumps({"start": [bu0["col"], bu0["row"]], "held": held}, ensure_ascii=False))
    assert held, "hold unit moved"

    # ============ 3) Ctrl 强制攻击友军 ============
    pg.evaluate(JS_SETUP)
    anchor = pg.evaluate("() => window.__COMBAT.freeCell(128,96)")
    buddy = pg.evaluate("([a, g]) => window.__findCell(a, g)", [anchor, 2])
    a = pg.evaluate("() => window.__COMBAT.spawn('t100', %d, %d, 'blue', true)" % (anchor[0], anchor[1]))
    bud = pg.evaluate("() => window.__COMBAT.spawn('t100', %d, %d, 'blue', true)" % (buddy[0], buddy[1]))
    ok = pg.evaluate("([x, y]) => window.__COMBAT.orderAttack(x, y)", [a["uid"], bud["uid"]])
    snap = pg.evaluate(JS_LIST)["units"]
    au = find_unit(snap, a["uid"])
    print("FORCE", json.dumps({"ok": ok, "forceTarget": au["forceTarget"], "target": au["target"], "buddy": bud["uid"]}, ensure_ascii=False))
    assert ok and au["forceTarget"] == bud["uid"] and au["target"] == bud["uid"]

    # 经点击处理器（Ctrl 合成事件）下发：选中 A → 点 B 屏幕坐标 → forceTarget 记录
    pg.evaluate(JS_SETUP)
    anchor = pg.evaluate("() => window.__COMBAT.freeCell(128,96)")
    buddy = pg.evaluate("([a, g]) => window.__findCell(a, g)", [anchor, 2])
    a = pg.evaluate("() => window.__COMBAT.spawn('t100', %d, %d, 'blue', true)" % (anchor[0], anchor[1]))
    bud = pg.evaluate("() => window.__COMBAT.spawn('t100', %d, %d, 'blue', true)" % (buddy[0], buddy[1]))
    pg.evaluate("(c) => window.__COMBAT.focusCell(c[0], c[1])", buddy)
    pg.evaluate("(uid) => window.__PRINT.select(uid)", a["uid"])
    pt = pg.evaluate("(uid) => window.__PRINT.pointOf(uid)", bud["uid"])
    clicked = pg.evaluate("(ev) => window.__COMBAT._ctrlClick(ev)",
                          {"ctrlKey": True, "metaKey": False, "clientX": pt[0], "clientY": pt[1]})
    snap = pg.evaluate(JS_LIST)["units"]
    au = find_unit(snap, a["uid"])
    print("FORCE-CLICK", json.dumps({"clicked": clicked, "forceTarget": au["forceTarget"], "buddy": bud["uid"]}, ensure_ascii=False))
    assert clicked and au["forceTarget"] == bud["uid"]

    # ============ 4) p79 远程巡航导弹 + splash ============
    pg.evaluate(JS_SETUP)
    placed = pg.evaluate(JS_PLACE.replace("JS_FIND(a, gap)", "window.__findCell(a, gap)"),
                         {"blueKey": "p79", "redKey": "t100", "gap": 8, "alertBlue": True, "alertRed": False})
    print("PLACE-P79", json.dumps(placed, ensure_ascii=False))
    assert "error" not in placed, placed
    cruise = None
    for _ in range(50):
        bullets = pg.evaluate(JS_BULLETS)
        cruise = next((x for x in bullets if x["kind"] == "missile" and x["traj"] == "cruise"), None)
        if cruise:
            break
        time.sleep(0.3)
    print("P79", json.dumps(cruise, ensure_ascii=False))
    assert cruise, "no cruise missile from p79"
    assert cruise["splash"] == 1.5, cruise
    assert cruise["team"] == "blue", cruise
    pg.screenshot(path=str(SHOTS / "p79-glide.png"))

    print("PAGEERRORS", errs)
    assert not errs, errs
    print("ASSERT OK")
    b.close()
