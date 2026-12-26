#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 自检 + 截图：TACTICAL GRID // UNITS v3.9 —— 全单位上打印线（3D 打印厂逐层打印 7 台载具）。

覆盖：
  1) 右栏「载具」页签：7 张单位卡（短名 / 打印耗时 / HP）、徽标 7、悬停 → 说明框、默认说明文案
  2) 无打印厂时下单被拒（NO PRINTER）
  3) 建 3D 打印厂后点卡下单（真实点击 490M 卡）→ 打印厂接单、前坪预留格；中途冻结时钟截「逐层显形」帧
  4) 打印完成 → 出厂成为单位（位置 = 预留格、HP 满、层里有它）；连打 7 台全部出厂（__PRINT.units().length == 7）
  5) 点击选中单位（真实点击）：选中框 / 名称 / 状态栏 SELECTED；建筑不可压单位格（canPlaceAt → UNIT OCCUPIES CELL）
  6) 新开一局（__MAPGEN.newMap）→ 单位清空
产物：shots/units_game_25_*.png .. units_game_29_*.png
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.pop("PLAYWRIGHT_DRIVER_PATH", None)
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && window.__MAPGEN && window.__PRINT && window.__PRINT.atlasReady()"


def wait_until(pg, expr, timeout=25.0, step=0.2):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(expr):
            return True
        time.sleep(step)
    raise AssertionError("timeout waiting for: " + expr)


def zoom_crop(src, box, dst, scale=3):
    im = Image.open(src).convert("RGB")
    x, y, w, h = [int(v) for v in box]
    x = max(0, min(im.width - 8, x)); y = max(0, min(im.height - 8, y))
    w = min(w, im.width - x); h = min(h, im.height - y)
    cr = im.crop((x, y, x + w, y + h)).resize((w * scale, h * scale), Image.NEAREST)
    cr.save(dst)
    return cr


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:500]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=60000)

        # ---------- 1) 初始：ROSTER / 页签 / 卡片 ----------
        info = pg.evaluate("""() => ({
            ver: window.__UNITS.version, pver: window.__PRINT.version,
            roster: window.__PRINT.roster(),
            items: [...document.querySelectorAll('#vehicle-grid .unit-item')].map(e => ({ k: e.dataset.unit || null, t: e.textContent, ic: !!e.querySelector('canvas.bi-ic') })),
            badge: (document.getElementById('ra-n-vehicle') || {}).textContent,
            empty: document.getElementById('vehicle-grid').classList.contains('is-empty'),
            tab: (document.getElementById('ra-body') || {}).dataset.tab,
            status: (document.getElementById('ro-status') || {}).textContent,
        })""")
        print("init:", json.dumps({k: info[k] for k in ("ver", "pver", "badge", "empty", "tab")}, ensure_ascii=False))
        print("  roster:", [(u["key"], u["short"], u["time"], u["hp"]) for u in info["roster"]])
        assert info["ver"].startswith("3.19"), info["ver"]
        assert info["pver"] == "1.2.0", info["pver"]
        # v3.16：9 台载具逐层打印帧图集已就绪（print_units_atlas.webp，48 帧/台）
        pfk = pg.evaluate("({ready: window.__PRINT.printFramesReady(), keys: Object.keys((window.__PRINT_FRAMES__ || {}).units || {}), n: ((window.__PRINT_FRAMES__ || {}).units || {})['490m'], atlas: (window.__PRINT_FRAMES__ || {}).atlas})")
        print("print frames:", json.dumps(pfk, ensure_ascii=False)[:260])
        assert pfk["ready"] is True and pfk["keys"] == ["p130", "t100", "lancex", "a7", "p79", "t09", "490m", "c67", "coilgun"], pfk
        assert pfk["n"]["n"] == 48 and pfk["n"]["cols"] == 8 and pfk["atlas"]["width"] == 4096, pfk
        assert len(info["roster"]) == 9 and [u["key"] for u in info["roster"]] == ["p130", "t100", "lancex", "a7", "p79", "t09", "490m", "c67", "coilgun"], info["roster"]
        # v3.10：载具页签 = v3.9.1 的「运输车」卡 + 7 张已设计载具卡
        assert len(info["items"]) == 10 and info["items"][0]["k"] is None and all(i["ic"] for i in info["items"]), info["items"]
        assert [i["k"] for i in info["items"][1:]] == ["p130", "t100", "lancex", "a7", "p79", "t09", "490m", "c67", "coilgun"], info["items"]
        assert info["badge"] == "10" and info["empty"] is False, info

        # ---------- 2) 无打印厂 → 下单被拒 ----------
        r0 = pg.evaluate("window.__PRINT.request('p130')")
        print("no printer:", r0)
        assert r0 and r0["ok"] is False and r0["reason"] == "NO PRINTER", r0
        # v3.12（载具页签下单排查回归）：无打印厂时真实点击坦克卡 → 不接单 / 不进放置模式，状态栏给出「打印厂箱 → D 展开」指引 + 建造场不造车
        pg.click('#ra-tabs .ra-tab[data-tab="vehicle"]'); time.sleep(0.25)
        pg.click('#vehicle-grid .build-item[data-unit="p130"]'); time.sleep(0.2)
        r0s = pg.evaluate("({jobs: window.__PRINT.jobs().length, u: window.__UNITS.units().length, m: window.__TACTICAL.buildMode || null, st: document.getElementById('ro-status').textContent})")
        print("no printer click:", r0s["jobs"], r0s["u"], r0s["m"], r0s["st"][:90])
        assert r0s["jobs"] == 0 and r0s["u"] == 0 and r0s["m"] is None, r0s
        assert "打印厂箱" in r0s["st"] and "建造场不生产载具" in r0s["st"], r0s["st"]

        # 开局：落地 → 展开蓝方建造场箱（API 展开）
        wait_until(pg, "window.__UNITS.buildings().length > 0 && window.__UNITS.buildings().every(x => !x.air)")
        uid_yard = pg.evaluate("(() => { const b = window.__UNITS.buildings().find(x => x.accent === 'blue'); window.__UNITS.unfoldNow(b.uid); return b.uid; })()")
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'construction_yard' && x.accent === 'blue')", 25)
        time.sleep(0.5)

        # 建 3D 打印厂（靠近蓝方建造场）
        spot = pg.evaluate("""() => {
            const T = window.__TACTICAL; const y = window.__UNITS.buildings().find(x => x.type === 'construction_yard' && x.accent === 'blue');
            let best = null, bd = 1e9;
            for (let r = Math.max(0, y.row - 10); r < Math.min(190, y.row + 14); r++) for (let c = Math.max(0, y.col - 10); c < Math.min(254, y.col + 14); c++) {
                const res = T.canPlaceAt('printer_factory', c, r); if (!res.ok) continue;
                const d = (c - y.col - 3) * (c - y.col - 3) + (r - y.row - 3) * (r - y.row - 3);
                if (d < bd) { bd = d; best = [c, r]; }
            } return best; }""")
        assert spot, "no printer spot"
        pr = pg.evaluate("([c, r]) => { const b = window.__TACTICAL.placeBuilding('printer_factory', c, r, 'intact', 'blue'); return b ? { uid: b.uid, col: b.col, row: b.row } : null; }", spot)
        print("printer placed:", pr)
        assert pr, "printer placement failed"
        time.sleep(0.3)

        # ---------- 3) 点「载具」页签 → 悬停卡片 → 说明框 ----------
        pg.click('#ra-tabs .ra-tab[data-tab="vehicle"]')
        time.sleep(0.25)
        tab = pg.evaluate("({tab: document.getElementById('ra-body').dataset.tab, desc: [document.getElementById('ra-desc-t').textContent, document.getElementById('ra-desc-b').textContent], vis: getComputedStyle(document.getElementById('vehicle-grid')).display})")
        print("vehicle tab:", json.dumps(tab, ensure_ascii=False))
        assert tab["tab"] == "vehicle" and tab["vis"] == "grid" and "打印厂" in tab["desc"][1], tab
        # 运输车卡（v3.9.1）仍在，且不与坦克卡的说明/下单互相干扰
        pg.hover('#vehicle-grid .unit-item[data-type="transport"]'); time.sleep(0.25)
        dtr = pg.evaluate("[document.getElementById('ra-desc-t').textContent, document.getElementById('ra-desc-b').textContent]")
        print("  hover transport desc:", dtr)
        assert "运输车" in dtr[0] and "打印厂" in dtr[1] and not pg.evaluate("!!window.__PRINT.jobs().length"), dtr
        pg.hover('#vehicle-grid .unit-item[data-unit="490m"]')
        time.sleep(0.25)
        d490 = pg.evaluate("[document.getElementById('ra-desc-t').textContent, document.getElementById('ra-desc-b').textContent]")
        print("  hover 490m desc:", d490)
        assert "铁幕-天启" in d490[0] and "P490M" in d490[0] and "1800" in d490[1], d490
        pg.hover('#vehicle-grid .unit-item[data-unit="c67"]')
        time.sleep(0.25)
        d67 = pg.evaluate("[document.getElementById('ra-desc-t').textContent, document.getElementById('ra-desc-b').textContent]")
        print("  hover c67 desc:", d67)
        assert "卡戎" in d67[0] and "C-67" in d67[0] and "1200" in d67[1] and "曲率" in d67[1], d67
        pg.hover('#vehicle-grid .unit-item[data-unit="coilgun"]')      # v3.13：第 9 台 K-90「雷枷」电磁线圈巨炮
        time.sleep(0.25)
        dcg = pg.evaluate("[document.getElementById('ra-desc-t').textContent, document.getElementById('ra-desc-b').textContent]")
        print("  hover coilgun desc:", dcg)
        assert "雷枷" in dcg[0] and "K-90" in dcg[0] and "850" in dcg[1] and "12" in dcg[1] and "线圈" in dcg[1], dcg
        pg.hover('#vehicle-grid .unit-item[data-unit="490m"]')
        time.sleep(0.15)
        pg.screenshot(path=str(SHOTS / "units_game_25_vehicle_tab.png"))

        # ---------- 4) 点卡下单（真实点击 490M），冻结时钟看「逐层显形」 ----------
        t0 = 500.0
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 - 0.5)
        time.sleep(0.2)
        pg.click('#vehicle-grid .unit-item[data-unit="490m"]')
        time.sleep(0.3)
        st = pg.evaluate("({jobs: window.__PRINT.jobs(), status: document.getElementById('ro-status').textContent, active: [...document.querySelectorAll('#vehicle-grid .unit-item.active')].map(e => e.dataset.unit)})")
        print("after click:", json.dumps(st, ensure_ascii=False))
        assert len(st["jobs"]) == 1 and st["jobs"][0]["key"] == "490m" and st["jobs"][0]["dur"] == 11.0, st
        assert "PRINT ▶" in st["status"] and st["active"] == ["490m"], st
        cell = st["jobs"][0]["cell"]
        assert cell and abs(st["jobs"][0]["t0"] - (t0 - 0.5)) < 0.05, st
        # 再点一次（打印厂忙）→ BUSY
        busy = pg.evaluate("window.__PRINT.request('p130')")
        assert busy["ok"] is False and busy["reason"] == "BUSY", busy

        # 打印 40% 帧（时钟推到 t0 + 4.4s）
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 + 4.4)
        time.sleep(0.45)
        mid = pg.evaluate("({job: window.__PRINT.jobs()[0], layer: window.__PRINT.layerCount(), pl: window.__PRINT.printLayer(), pf: window.__PRINT.printFrame()[0], units: window.__PRINT.units().length})")
        print("mid:", json.dumps(mid, ensure_ascii=False))
        # v3.16：打印中 = 打印帧层（pl==1）播 490m 的逐层打印帧（48 帧，p≈0.4 → k≈19），uMesh 里没有静态单位（layer==0）
        assert 0.35 < mid["job"]["p"] < 0.45 and mid["units"] == 0 and mid["layer"] == 0 and mid["pl"] == 1, mid
        assert mid["pf"]["key"] == "490m" and mid["pf"]["n"] == 48 and 17 <= mid["pf"]["k"] <= 21, mid
        pg.screenshot(path=str(SHOTS / "units_game_26_print_mid.png"))
        # 打印厂屏幕位置（裁剪放大）
        box = pg.evaluate("""([c, r]) => { const T = window.__TACTICAL; const bs = window.__BUILDINGS; if (!bs || !bs.screenOf) return null;
            const b = window.__TACTICAL.buildings.find(x => x.type === 'printer_factory'); const s = bs.screenOf(b); return s ? [s.x - 250, s.y - 40, s.w + 330, s.h + 220] : null; }""", cell)
        if box:
            zoom_crop(SHOTS / "units_game_26_print_mid.png", box, SHOTS / "units_game_26b_print_mid_zoom.png", 2)

        # v3.16：再推一帧（p≈0.7）看打印帧高度继续增长（逐层堆叠）
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 + 7.6)
        time.sleep(0.45)
        mid2 = pg.evaluate("({pf: window.__PRINT.printFrame()[0], pl: window.__PRINT.printLayer(), layer: window.__PRINT.layerCount()})")
        print("mid2:", json.dumps(mid2, ensure_ascii=False))
        assert mid2["pl"] == 1 and mid2["layer"] == 0 and mid2["pf"]["k"] > mid["pf"]["k"] + 10 and mid2["pf"]["hPct"] > mid["pf"]["hPct"] + 15, mid2
        pg.screenshot(path=str(SHOTS / "units_game_26c_print_mid_67pct.png"))
        if box:
            zoom_crop(SHOTS / "units_game_26c_print_mid_67pct.png", box, SHOTS / "units_game_26d_print_mid_67pct_zoom.png", 2)

        # v3.16：打印完成 → 「开出」tween（1.0s ease-out，出口位 → 落位格；期间不可选中、units 仍 0）→ 到格才 spawn
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 + 11.1)
        time.sleep(0.5)
        drv0 = pg.evaluate("({jobs: window.__PRINT.jobs().length, drv: window.__PRINT.driving(), units: window.__PRINT.units().length, layer: window.__PRINT.layerCount(), pl: window.__PRINT.printLayer(), status: document.getElementById('ro-status').textContent})")
        print("drive start:", json.dumps(drv0, ensure_ascii=False))
        assert drv0["jobs"] == 0 and drv0["units"] == 0 and len(drv0["drv"]) == 1, drv0
        assert drv0["drv"][0]["key"] == "490m" and drv0["drv"][0]["to"] == cell and drv0["layer"] == 1 and drv0["pl"] == 0, drv0
        assert "开出中" in drv0["status"] and "开出" in drv0["status"], drv0["status"]
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 + 11.1 + 0.5)
        time.sleep(0.5)
        drv1 = pg.evaluate("({drv: window.__PRINT.driving()[0], units: window.__PRINT.units().length, layer: window.__PRINT.layerCount(), sel: window.__PRINT.sel()})")
        print("drive mid:", json.dumps(drv1, ensure_ascii=False))
        assert drv1["units"] == 0 and drv1["layer"] == 1 and 0.3 < drv1["drv"]["p"] < 0.8 and drv1["sel"] is None, drv1
        pg.screenshot(path=str(SHOTS / "units_game_27_print_drive_mid.png"))
        if box:
            zoom_crop(SHOTS / "units_game_27_print_drive_mid.png", box, SHOTS / "units_game_27a_print_drive_mid_zoom.png", 2)

        # tween 结束 → 单位落在预留格（同原逻辑：位置 / HP / 可选中 / glow 衰减一致）
        pg.evaluate("(t) => window.__UNITS.hold(t)", t0 + 11.1 + 1.3)
        time.sleep(0.5)
        done = pg.evaluate("({jobs: window.__PRINT.jobs(), units: window.__PRINT.units(), status: document.getElementById('ro-status').textContent, layer: window.__PRINT.layerCount(), pl: window.__PRINT.printLayer(), drv: window.__PRINT.driving().length})")
        print("done:", json.dumps(done, ensure_ascii=False))
        assert len(done["jobs"]) == 0 and len(done["units"]) == 1 and done["drv"] == 0 and done["pl"] == 0, done
        u0 = done["units"][0]
        assert u0["key"] == "490m" and [u0["col"], u0["row"]] == cell and u0["hp"] == 1800 and u0["maxHp"] == 1800, (u0, cell)
        assert "PRINTED ✓" in done["status"] and done["layer"] == 1, done
        # v3.11.1：先放开定帧时钟让出厂热亮（0.5s 前沿闪光）自然衰减，再截图 —— 否则会停在亮带顶上像「白帽子」
        pg.evaluate("window.__UNITS.hold(null)")
        wait_until(pg, "window.__PRINT.glows().every(g => g === 0)", 8, 0.15)
        time.sleep(0.15)
        print("  glows after settle:", pg.evaluate("window.__PRINT.glows()"))
        pg.screenshot(path=str(SHOTS / "units_game_27_print_done.png"))
        if box:
            zoom_crop(SHOTS / "units_game_27_print_done.png", box, SHOTS / "units_game_27b_print_done_zoom.png", 2)

        # ---------- 5) 点击选中单位 ----------
        pt = pg.evaluate("(u) => window.__PRINT.pointOf(u)", u0["uid"])
        assert pt, "unit not on screen"
        pg.mouse.click(pt[0], pt[1])
        time.sleep(0.35)
        sel = pg.evaluate("({sel: window.__PRINT.sel(), status: document.getElementById('ro-status').textContent, u: window.__PRINT.units()[0]})")
        print("select:", json.dumps(sel, ensure_ascii=False))
        assert sel["sel"] == u0["uid"] and sel["u"]["selected"] is True and "SELECTED · 产品 490M" in sel["status"], sel
        # 建筑不可压单位格
        blk = pg.evaluate("""([c, r]) => { const out = []; for (const dc of [-1, 0]) for (const dr of [-1, 0]) { const res = window.__TACTICAL.canPlaceAt('printer_factory', c + dc, r + dr); out.push([dc, dr, res.ok, res.reason]); } return out; }""", [u0["col"], u0["row"]])
        print("  canPlaceAt 2x2 covering unit cell:", blk)
        # 打印厂旁若是水/坑，基础地形检查先拒（原因 WATER/POND…）；只有基础可放格才应报 UNIT OCCUPIES CELL
        if any(x[3] not in ("UNIT OCCUPIES CELL", "PRINT APRON RESERVED") and x[3] not in ("OUT OF MAP", "MAP") for x in blk) or any(x[3] == "UNIT OCCUPIES CELL" for x in blk):
            pass
        assert not any(x[2] is True for x in blk), blk
        if not any(x[3] in ("WATER", "POND", "SLOPE", "ROCK", "TREE", "OBJECT", "SNOW", "CLIFF") for x in blk):
            assert any(x[2] is False and x[3] == "UNIT OCCUPIES CELL" for x in blk), blk
        pg.screenshot(path=str(SHOTS / "units_game_29_unit_selected.png"))

        # ---------- 6) 依次打印其余 6 台 ----------
        rest = ["p79", "a7", "t09", "p130", "t100", "lancex", "c67", "coilgun"]
        tt = t0 + 20.0
        for k in rest:
            pg.evaluate("(t) => window.__UNITS.hold(t)", tt)
            time.sleep(0.12)
            r = pg.evaluate("(k) => window.__PRINT.request(k)", k)
            assert r and r["ok"], (k, r)
            pg.evaluate("(t) => window.__UNITS.hold(t)", tt + r["dur"] + 0.2)     # v3.16：打印到点 → 开出 tween
            time.sleep(0.3)
            pg.evaluate("(t) => window.__UNITS.hold(t)", tt + r["dur"] + 1.35)    # tween 1.0s 结束 → 落位 spawn
            time.sleep(0.35)
            tt += r["dur"] + 2.0
        fin = pg.evaluate("({units: window.__PRINT.units(), jobs: window.__PRINT.jobs(), layer: window.__PRINT.layerCount(), pl: window.__PRINT.printLayer(), drv: window.__PRINT.driving().length, status: document.getElementById('ro-status').textContent})")
        print("all:", [(u["key"], u["col"], u["row"], u["hp"], u["level"]) for u in fin["units"]], "layer", fin["layer"])
        assert len(fin["units"]) == 9 and len(fin["jobs"]) == 0 and fin["layer"] == 9 and fin["pl"] == 0 and fin["drv"] == 0, fin
        assert sorted(u["key"] for u in fin["units"]) == sorted(["p130", "t100", "lancex", "a7", "p79", "t09", "490m", "c67", "coilgun"]), fin
        pg.evaluate("window.__UNITS.hold(null)")
        # v3.11.1：hold(null) 后墙钟 < 定帧时的 born（520~610s）→ 修复前 now-born<0 导致 vGlow 爆表、每台车顶残留纯白热亮带
        wait_until(pg, "window.__PRINT.glows().every(g => g === 0)", 8, 0.15)
        gl = pg.evaluate("window.__PRINT.glows()")
        print("glows after release:", gl)
        assert len(gl) == 9 and all(g == 0 for g in gl), gl
        time.sleep(0.15)
        pg.screenshot(path=str(SHOTS / "units_game_28_all_units.png"))
        # 围绕打印厂的放大图
        box2 = pg.evaluate("""() => { const bs = window.__BUILDINGS; const b = window.__TACTICAL.buildings.find(x => x.type === 'printer_factory'); if (!bs || !bs.screenOf || !b) return null;
            const s = bs.screenOf(b); return [s.x - 200, s.y - 60, s.w + 400, s.h + 330]; }""")
        if box2:
            zoom_crop(SHOTS / "units_game_28_all_units.png", box2, SHOTS / "units_game_28b_all_units_zoom.png", 2)

        # ---------- 7) 新开一局 → 单位清空 ----------
        pg.evaluate("window.__MAPGEN.newMap({players: 2, silent: true})")
        time.sleep(0.5)
        cl = pg.evaluate("({units: window.__PRINT.units().length, layer: window.__PRINT.layerCount(), pl: window.__PRINT.printLayer(), jobs: window.__PRINT.jobs().length, drv: window.__PRINT.driving().length})")
        print("after newMap:", cl)
        assert cl["units"] == 0 and cl["layer"] == 0 and cl["pl"] == 0 and cl["jobs"] == 0 and cl["drv"] == 0, cl

        if errs:
            raise SystemExit("console/page errors: " + str(errs[:8]))
        print("desktop OK, no console errors")
        b.close()

        # ---------- 移动端 ----------
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page(); e2 = []
        pg.on("pageerror", lambda e: e2.append(str(e)[:300]))
        pg.on("console", lambda m: e2.append("console.error: " + m.text[:200]) if m.type == "error" else None)
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=60000)
        pg.tap('#ra-tabs .ra-tab[data-tab="vehicle"]')
        time.sleep(0.4)
        pg.screenshot(path=str(SHOTS / "units_game_25b_vehicle_tab_mobile.png"))
        assert not e2, e2
        print("mobile OK")
        b.close()


if __name__ == "__main__":
    main()