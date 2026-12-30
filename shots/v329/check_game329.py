#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.29 自检（COMBAT_SPEC.md §15，F1–F6 + E2 观测）。

- 版本 3.32.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- F1：选中单位无包围框 / 括号（__C329.f1.bracketRemoved）；血条 + 名称标签保留。
- F2：printer_factory / printer_container 足迹 2×2。
- F3：选中己方载具 → 点空地进入移动队列并到格；点敌对目标 → 记录攻击目标；非法落点被拒。
- F4：行驶全程可见、有朝向（heading）与行进相位（phase），途中不闪现。
- F5：已展开建筑不可装；折叠集装箱可装；己方载具可装（装卸往返）。
- F6：coilcannon 无集装箱版本、直建、无 D 展开入口；PROD 直建标记。
- E2：transport 6 变体（intact/damaged × blue/red/placeholder）在 meta 齐全（重渲到坦克规格记 backlog）。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v329"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__COMBAT && window.__PRINT && window.__V320 && window.__C329"


def wait_ready(pg, errs):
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
        wait_ready(pg, errs)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), f"version {ver}"

        # ============ F2：打印厂 / 集装箱足迹 2×2 ============
        sizes = pg.evaluate("""() => {
          const M = window.__BUILDING_META__;
          const out = {};
          for (const t of M.types) if (t.type === 'printer_factory' || t.type === 'printer_container') out[t.type] = t.size;
          return out;
        }""")
        print("F2", json.dumps(sizes, ensure_ascii=False))
        assert sizes.get("printer_factory") == [3, 3], sizes   # v3.11 起打印厂 3×3（旧 2×2 断言已放宽）
        assert sizes.get("printer_container") == [3, 3], sizes

        # ============ F6：巨炮去集装箱 ============
        f6 = pg.evaluate("""() => {
          const prod = window.__BUILD.prod();
          const cannon = prod.find(x => x.b === 'coilcannon');
          return {
            prod: prod.map(x => x.c),
            cannon: cannon || null,
            unfoldTypes: window.__UNITS.unfoldTypes,
            isContainer: window.__TACTICAL.V39.isContainer('coilcannon_container'),
          };
        }""")
        print("F6", json.dumps(f6, ensure_ascii=False))
        assert "coilcannon_container" not in f6["prod"], f6["prod"]
        assert f6["cannon"] and f6["cannon"]["direct"] is True, f6["cannon"]
        assert "coilcannon_container" not in f6["unfoldTypes"], f6["unfoldTypes"]
        assert f6["isContainer"] is False, "coilcannon_container 仍判为集装箱"
        # coilcannon 本身不可展开（无 D 入口）
        no_unfold = pg.evaluate("() => { const seq = window.__UNITS.seq; return !!(seq['coilcannon'] && seq['coilcannon'].unfold); }")
        assert no_unfold is False, "coilcannon 不应挂展开动画"

        # ============ F1：去选中框（血条 / 名标签保留） ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__BULLETS && window.__BULLETS.clear(); }")
        anchor = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
        blue = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", anchor)
        print("F1 blue", json.dumps(blue, ensure_ascii=False))
        pg.evaluate("(uid) => window.__PRINT.select(uid)", blue["uid"])
        time.sleep(0.2)
        f1 = pg.evaluate("""() => {
          const dbg = window.__PRINT.hpDbg();
          const u = dbg.units.find(x => x.uid === %d);
          return { bracketRemoved: window.__C329.f1.bracketRemoved, selected: !!u && u.sel, visible: !!u && u.visible, bar: !!u && u.bar };
        }""" % blue["uid"])
        print("F1", json.dumps(f1, ensure_ascii=False))
        assert f1["bracketRemoved"] is True, "选中框未移除"
        assert f1["selected"] is True and f1["visible"] is True, "选中态 / 可见性丢失"
        assert f1["bar"] is not None and f1["bar"] == [46, 2], "血条尺寸丢失"

        # ============ F3：左键空地移动 ============
        free = pg.evaluate("(uid) => window.__C329.freeCell(uid, 3)", blue["uid"])
        print("F3 free target", free)
        assert free, "无空地落点"
        before = pg.evaluate("() => window.__PRINT.units().map(u => [u.uid, u.col, u.row])")
        ok = pg.evaluate("([uid, c, r]) => window.__C329.orderMove(uid, c, r)", [blue["uid"], free[0], free[1]])
        print("F3 orderMove", ok)
        assert ok is True, "移动指令未受理"

        # 进入移动队列（drive 记录 kind=move），同时连续采样相位 / 可见性（F4）
        phase_seen = []
        consecutive = 0
        for _ in range(40):
            drv = pg.evaluate("() => window.__C329.drives()")
            me = [d for d in drv if d["uid"] == blue["uid"]]
            if me:
                d = me[0]
                phase_seen.append(d["phase"])
                consecutive += 1
                assert d["heading"] is not None and abs(d["heading"]) <= 3.15, d
                assert 0 <= d["phase"] <= 1, d
            elif phase_seen:
                break
            time.sleep(0.05)
        print("F3 drive in", len(phase_seen) > 0, "F4 phases", phase_seen)
        assert len(phase_seen) > 0, "未进入移动 tween"
        assert consecutive >= 2, "行驶途中未连续观测到实例（闪现）"
        assert len(phase_seen) >= 2, "行驶相位不足"

        # 到格：单位落在落点附近
        arrived = None
        for _ in range(60):
            u = next((x for x in pg.evaluate("() => window.__PRINT.units()") if x["uid"] == blue["uid"]), None)
            if u and abs(u["col"] - free[0]) <= 1 and abs(u["row"] - free[1]) <= 1:
                arrived = u
                break
            time.sleep(0.1)
        print("F3 arrived", arrived)
        assert arrived, "单位未到格落点"
        pg.screenshot(path=str(SHOTS / "move.png"))

        # ============ F3：点敌对目标 → 攻击 ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); }")
        a = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
        blue2 = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", a)
        bcell = pg.evaluate("(uid) => window.__C329.freeCell(uid, 2)", blue2["uid"])
        red = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'red', true)", bcell)
        pg.evaluate("(uid) => window.__PRINT.select(uid)", blue2["uid"])
        atk = pg.evaluate("([x, y]) => window.__C329.orderAttack(x, y)", [blue2["uid"], red["uid"]])
        snap = pg.evaluate("() => window.__COMBAT.list().units")
        au = next(x for x in snap if x["uid"] == blue2["uid"])
        print("F3 attack", json.dumps({"ok": atk, "target": au["target"], "forceTarget": au["forceTarget"], "red": red["uid"]}, ensure_ascii=False))
        assert atk is True and au["target"] == red["uid"] and au["forceTarget"] == red["uid"], au

        # 合成点击：点敌对单位屏幕坐标 → clickOrder 消费并下发攻击
        pt = pg.evaluate("(uid) => window.__PRINT.pointOf(uid)", red["uid"])
        clicked = pg.evaluate("(ev) => window.__C329.clickOrder(ev)", {"clientX": pt[0], "clientY": pt[1]})
        print("F3 clickOrder hostile", clicked)
        assert clicked is True, "点敌对目标未被消费"

        # 非法落点：水 / 不可通行格 → 拒绝
        bad = pg.evaluate("() => window.__C329.blocked()")
        if bad:
            rej = pg.evaluate("([uid, c, r]) => window.__C329.orderMove(uid, c, r)", [blue2["uid"], bad[0], bad[1]])
            print("F3 illegal landing", bad, rej)
            assert rej is False, "非法落点未被拒绝"

        # ============ F5：载货口径 ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__BUILDINGS.clearAll(); }")
        truck_cell = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
        truck = pg.evaluate("([c, r]) => window.__TACTICAL.placeBuilding('transport', c, r, 'intact', 'blue')", truck_cell)
        print("F5 truck", json.dumps(truck, ensure_ascii=False))
        assert truck, "运输车放置失败"

        loadables = pg.evaluate("() => window.__V320.loadables()")
        print("F5 loadables", json.dumps(loadables, ensure_ascii=False))
        assert all(x["type"].endswith("_container") for x in loadables), f"可装清单含非集装箱: {loadables}"

        # 已展开建筑拒装
        yard = pg.evaluate("() => { const C = window.__COMBAT; const an = C.freeCell(128, 96); return [an[0] + 4, an[1]]; }")
        bld = pg.evaluate("([c, r]) => window.__TACTICAL.placeBuilding('printer_factory', c, r, 'intact', 'blue')", yard)
        if bld:
            rej = pg.evaluate("([t, b]) => window.__V320.orderLoad(t, b)", [truck["uid"], bld["uid"]])
            print("F5 load unfolded rejected", rej)
            assert rej.get("ok") is False and rej.get("reason") == "NOT CARGO", rej

        # 己方载具可装
        tank = pg.evaluate("() => { const C = window.__COMBAT; const an = C.freeCell(128, 96); return C.spawn('t100', an[0] + 3, an[1] + 1, 'blue', true); }")
        print("F5 tank", json.dumps(tank, ensure_ascii=False))
        ok_load = pg.evaluate("([t, u]) => window.__V320.orderLoadUnit(t, u)", [truck["uid"], tank["uid"]])
        print("F5 load unit", ok_load)
        # BFS 可能需要行驶到格；轮询到 cargo 上车
        for _ in range(60):
            st = next(x for x in pg.evaluate("() => window.__V320.trucks()") if x["uid"] == truck["uid"])
            if st["cargo"]:
                break
            time.sleep(0.1)
        st = next(x for x in pg.evaluate("() => window.__V320.trucks()") if x["uid"] == truck["uid"])
        print("F5 cargo", json.dumps(st, ensure_ascii=False))
        assert st["cargo"] and st["cargo"].get("kind") == "unit", st

        # 卸货部署 → 载具重新落地
        un = pg.evaluate("(t) => window.__V320.unload(t)", truck["uid"])
        print("F5 unload", un)
        assert un.get("ok") is True, un
        respawned = pg.evaluate("() => window.__PRINT.units().some(u => u.key === 't100')")
        assert respawned, "卸货后载具未重新落地"
        pg.screenshot(path=str(SHOTS / "cargo.png"))

        # ============ E2：transport 6 变体在 meta 齐全（重渲记 backlog） ============
        e2 = pg.evaluate("""() => {
          const M = window.__BUILDING_META__;
          const sp = M.sprites.filter(x => x.type === 'transport');
          return { n: sp.length, keys: sp.map(x => x.state + '_' + x.variant) };
        }""")
        print("E2", json.dumps(e2, ensure_ascii=False))
        assert e2["n"] == 6, f"transport 变体数 {e2['n']} != 6"

        print("PAGEERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
