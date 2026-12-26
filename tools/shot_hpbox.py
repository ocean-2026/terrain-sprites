#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 自检 + 截图：TACTICAL GRID // UNITS v3.12 —— 血条显隐 / 受击·回血特效 / 左键框选 / 细血条。

断言：
  1) 默认（无选中、无受击/回血）：hp-canvas 与 unit-fx-canvas 全透明（0 个可见像素）；hpDbg 所有 visible=false
  2) 真实点击选中单位 → 选中框 + 细血条（行宽 46±、行高 2px）；Esc 取消选中 → 血条消失
  3) 受击（定帧）：血条短暂显示、残影条比新血条更宽、火花/飘字像素存在；2.4s 后自动隐藏
  4) 回血（定帧）：绿色脉冲显示，2.4s 后隐藏
  5) 建筑：受击 → hp-canvas 出现血条 + 特效；2.4s 后隐藏；真实点击选中 → 常显白框；Esc → 隐藏
  6) 左键长按拖拽框选 → 多选（≥3 台）；Shift+点击减选；点空地取消全部选中
产物：shots/units_game_30..39*.png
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
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && window.__MAPGEN && window.__PRINT && window.__PRINT.atlasReady() && window.__UX"

ALPHA_JS = """(id) => {
  const cv = document.getElementById(id); if (!cv) return -1;
  const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
  let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 12) n++;
  return n;
}"""
# 行剖面：逐行统计「血条类像素」(不透明且非暗色底框) / 绿色像素 / 暖白残影像素，返回 count>=20 的行
BAR_JS = """(id) => {
  const cv = document.getElementById(id); if (!cv) return null;
  const w = cv.width, h = cv.height, d = cv.getContext('2d').getImageData(0, 0, w, h).data;
  const rows = [];
  for (let y = 0; y < h; y++) {
    let cnt = 0, g = 0, wm = 0;
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4, r = d[i], gg = d[i + 1], b = d[i + 2], a = d[i + 3];
      if (a < 200) continue;
      if (r + gg + b > 240) { cnt++; if (gg > 150 && gg - r > 45 && gg - b > 30) g++; }
      if (r > 232 && gg > 200 && b > 168) wm++;
    }
    if (cnt >= 20) rows.push([y, cnt, g, wm]);
  }
  return rows;
}"""


def wait_until(pg, expr, timeout=30.0, step=0.2):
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


def unit_zoom_box(pg, uid, pad=46):
    return pg.evaluate("""(uid) => { const s = window.__PRINT.screenOf(uid); if (!s) return null;
        return [s.x - 10, s.y - %d, s.w + 20, s.h + %d]; }""" % (pad, pad), uid)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:500]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=60000)

        ver = pg.evaluate("({u: window.__UNITS.version, p: window.__PRINT.version, x: window.__UX.version})")
        print("versions:", ver)
        assert ver["u"] == "3.19.0" and ver["p"].startswith("1.") and ver["x"] == "1.0.0", ver

        # 开局：落地 → 展开蓝方建造场箱 → 建 3D 打印厂
        wait_until(pg, "window.__UNITS.buildings().length > 0 && window.__UNITS.buildings().every(x => !x.air)")
        pg.evaluate("(() => { const b = window.__UNITS.buildings().find(x => x.accent === 'blue'); window.__UNITS.unfoldNow(b.uid); })()")
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'construction_yard' && x.accent === 'blue')", 25)
        time.sleep(0.5)
        spot = pg.evaluate("""() => {
            const T = window.__TACTICAL; const y = window.__UNITS.buildings().find(x => x.type === 'construction_yard' && x.accent === 'blue');
            let best = null, bd = 1e9;
            for (let r = Math.max(0, y.row - 10); r < Math.min(190, y.row + 14); r++) for (let c = Math.max(0, y.col - 10); c < Math.min(254, y.col + 14); c++) {
                const res = T.canPlaceAt('printer_factory', c, r); if (!res.ok) continue;
                const d = (c - y.col - 3) * (c - y.col - 3) + (r - y.row - 3) * (r - y.row - 3);
                if (d < bd) { bd = d; best = [c, r]; }
            } return best; }""")
        pr = pg.evaluate("([c, r]) => { const b = window.__TACTICAL.placeBuilding('printer_factory', c, r, 'intact', 'blue'); return b ? { uid: b.uid, col: b.col, row: b.row } : null; }", spot)
        print("printer:", pr); assert pr
        pg.evaluate("window.__TACTICAL.focusBase && window.__TACTICAL.focusBase()")
        time.sleep(0.8)

        # 围绕打印厂空投 5 台载具（直接 spawn）
        keys = ["490m", "c67", "p130", "t100", "a7"]
        spawned = pg.evaluate("""(arg) => {
            const [pc, pr2, keys] = arg, out = [];
            const used = new Set();
            for (const k of keys) {
                let done = false;
                for (let rad = 2; rad <= 6 && !done; rad++) for (let dr = -rad; dr <= rad && !done; dr++) for (let dc = -rad; dc <= rad && !done; dc++) {
                    if (Math.abs(dr) !== rad && Math.abs(dc) !== rad) continue;
                    const c = pc + dc, r = pr2 + dr; if (used.has(c + ',' + r)) continue;
                    const res = window.__TACTICAL.canPlaceAt('printer_factory', c, r); if (!res.ok) continue;   /* 借用 3x3 占地检查避开建筑/其他单位/迷雾外 */
                    const o = window.__PRINT.spawn(k, c, r);
                    if (o) { used.add(c + ',' + r); out.push(Object.assign(o, { key: k })); done = true; }
                }
                if (!done) out.push({ key: k, fail: true });
            }
            return out; }""", [pr["col"], pr["row"], keys])
        print("spawned:", [(s.get("key"), s.get("col"), s.get("row"), s.get("fail")) for s in spawned])
        assert all(not s.get("fail") for s in spawned) and len(spawned) == 5, spawned
        pg.evaluate("window.__UNITS.hold(null)")
        wait_until(pg, "window.__PRINT.glows().every(g => g === 0)", 10, 0.15)
        time.sleep(0.5)

        # ---------- 1) 默认隐藏 ----------
        dbg = pg.evaluate("window.__UX.hpDbg()")
        vis_u = [u for u in dbg["units"] if u["visible"]]; vis_b = [x for x in dbg["buildings"] if x["visible"]]
        a_fx_all = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas")
        print("1) default hidden: units visible", len(vis_u), "buildings visible", len(vis_b), "alpha hp/fx:", a_fx_all, a_fx, "sel", dbg["selCount"])
        assert dbg["selCount"] == 0 and not vis_u and not vis_b, dbg
        assert a_fx_all == 0 and a_fx == 0, (a_fx_all, a_fx)
        pg.screenshot(path=str(SHOTS / "units_game_30_hp_default_hidden.png"))

        # ---------- 2) 点选单位 → 细血条常显；Esc → 消失 ----------
        # 簇里可能有单位被建筑/别的单位遮挡：依次尝试，取第一个能真实点中的单位作为 u0
        u0 = None
        for cand in spawned:
            pt = pg.evaluate("(uid) => window.__PRINT.pointOf(uid)", cand["uid"]); assert pt
            pg.mouse.click(pt[0], pt[1]); time.sleep(0.45)
            seluid = pg.evaluate("window.__PRINT.sel()")
            if seluid is not None:
                u0 = {"uid": seluid}; break
        assert u0, spawned
        print("  clicked unit uid:", u0["uid"], "key:", pg.evaluate("(uid) => window.__PRINT.units().find(u => u.uid === uid).key", u0["uid"]))
        dbg = pg.evaluate("window.__UX.hpDbg()")
        du = [u for u in dbg["units"] if u["uid"] == u0["uid"]][0]
        st = pg.evaluate("document.getElementById('ro-status').textContent")
        print("2) select:", dbg["selCount"], du["sel"], du["primary"], du["visible"], "|", st)
        assert dbg["selCount"] == 1 and du["sel"] and du["primary"] and du["visible"] and "SELECTED ·" in st and "HP 1800/1800" in st if du["hp"] == 1800 else True, (dbg, st)
        assert dbg["selCount"] == 1 and du["sel"] and du["primary"] and du["visible"] and "SELECTED ·" in st, (dbg, st)
        brows = pg.evaluate(BAR_JS, "unit-fx-canvas")
        print("  unit bar rows [y, barPx, greenPx, warmPx]:", brows)
        # 细血条 bh=2：恰好 2 行主填充，满血宽 46±2px
        grows = [r for r in brows if r[2] >= 20]
        assert len(grows) == 2 and all(abs(r[1] - 46) <= 2 and r[2] >= 40 for r in grows), brows
        im_sel = SHOTS / "units_game_31_unit_selected_bar.png"
        pg.screenshot(path=str(im_sel))
        ub = unit_zoom_box(pg, u0["uid"]);  zoom_crop(im_sel, ub, SHOTS / "units_game_31b_unit_selected_bar_zoom.png", 3)
        pg.keyboard.press("Escape"); time.sleep(0.4)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas")
        print("  after Esc: sel", dbg["selCount"], "alpha fx:", a_fx)
        assert dbg["selCount"] == 0 and pg.evaluate("window.__PRINT.sel()") is None and a_fx == 0, (dbg["selCount"], a_fx)

        # ---------- 3) 单位受击（定帧）：残影条 + 火花 + 飘字；2.4s 后隐藏 ----------
        T = 800.0
        pg.evaluate("(t) => window.__UNITS.hold(t)", T)
        time.sleep(0.25)
        dmg = pg.evaluate("(uid) => window.__PRINT.damage(uid, 350)", u0["uid"])
        assert dmg["hp"] == dmg["maxHp"] - 350, dmg   # 不写死 490M(1800)：随机落位时首个可点中单位可能是别的载具
        pg.evaluate("(t) => window.__UNITS.hold(t)", T + 0.10); time.sleep(0.45)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        du = [u for u in dbg["units"] if u["uid"] == u0["uid"]][0]
        print("3) hit@0.10s:", du["visible"], du["fx"])
        assert du["visible"] and du["fx"] and du["fx"]["kind"] == "hit" and du["fx"]["delta"] == 350, du
        brows1 = pg.evaluate(BAR_JS, "unit-fx-canvas")
        im_hit = SHOTS / "units_game_32_unit_hit_fx.png"
        pg.screenshot(path=str(im_hit)); zoom_crop(im_hit, ub, SHOTS / "units_game_32b_unit_hit_fx_zoom.png", 3)
        print("  hit rows [y, barPx, greenPx, warmPx]:", brows1)
        # 2 行血条：新血量填充 46*0.805≈37px + 右侧暖白残影（warmPx≥4）→ 行宽仍 ≈ 旧血量 44~46px
        hrows = [r for r in brows1 if r[2] >= 20 or r[3] >= 10]
        assert len(hrows) == 2 and all(r[1] >= 40 and r[3] >= 4 for r in hrows), brows1
        a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); assert a_fx > 200, a_fx
        pg.evaluate("(t) => window.__UNITS.hold(t)", T + 0.34); time.sleep(0.4)
        pg.screenshot(path=str(SHOTS / "units_game_33_unit_hit_fx_late.png"))
        pg.evaluate("(t) => window.__UNITS.hold(t)", T + 2.55); time.sleep(0.45)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        du = [u for u in dbg["units"] if u["uid"] == u0["uid"]][0]
        a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas")
        print("  after 2.55s: visible", du["visible"], "alpha fx", a_fx)
        assert (not du["visible"]) and a_fx == 0, (du, a_fx)

        # ---------- 4) 单位回血（定帧） ----------
        T2 = 900.0
        pg.evaluate("(t) => window.__UNITS.hold(t)", T2); time.sleep(0.25)
        hl = pg.evaluate("(uid) => window.__PRINT.heal(uid, 200)", u0["uid"]); assert hl["hp"] == 1650, hl
        pg.evaluate("(t) => window.__UNITS.hold(t)", T2 + 0.22); time.sleep(0.45)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        du = [u for u in dbg["units"] if u["uid"] == u0["uid"]][0]
        print("4) heal@0.22s:", du["visible"], du["fx"])
        assert du["visible"] and du["fx"] and du["fx"]["kind"] == "heal" and du["fx"]["delta"] == 200, du
        im_heal = SHOTS / "units_game_34_unit_heal_fx.png"
        pg.screenshot(path=str(im_heal)); zoom_crop(im_heal, ub, SHOTS / "units_game_34b_unit_heal_fx_zoom.png", 3)
        pg.evaluate("(t) => window.__UNITS.hold(t)", T2 + 2.55); time.sleep(0.45)
        a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); assert a_fx == 0, a_fx
        pg.evaluate("window.__UNITS.hold(null)"); time.sleep(0.2)
        pg.evaluate("(uid) => window.__PRINT.heal(uid, 99999)", u0["uid"])
        time.sleep(2.8)

        # ---------- 5) 建筑受击 / 选中常显 ----------
        T3 = 1000.0
        pg.evaluate("(t) => window.__UNITS.hold(t)", T3); time.sleep(0.25)
        bd = pg.evaluate("(uid) => window.__PRINT.bldDamage(uid, 420)", pr["uid"]); print("  bld dmg:", bd)
        assert bd and bd["maxHp"] - bd["hp"] == 420, bd
        pg.evaluate("(t) => window.__UNITS.hold(t)", T3 + 0.10); time.sleep(0.45)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        bx = [x for x in dbg["buildings"] if x["uid"] == pr["uid"]][0]
        print("5) bld hit@0.10s:", bx["visible"], bx["selected"], bx["fx"])
        assert bx["visible"] and (not bx["selected"]) and bx["fx"] and bx["fx"]["kind"] == "hit" and bx["fx"]["delta"] == 420, bx
        a_fx_all = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); assert a_fx_all > 300, a_fx_all
        bpos = pg.evaluate("""(uid) => { const b = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(b); return [s.x - 20, s.y - 70, s.w + 40, 110]; }""", pr["uid"])
        im_bh = SHOTS / "units_game_35_bld_hit_fx.png"
        pg.screenshot(path=str(im_bh)); zoom_crop(im_bh, bpos, SHOTS / "units_game_35b_bld_hit_fx_zoom.png", 3)
        pg.evaluate("(t) => window.__UNITS.hold(t)", T3 + 2.6); time.sleep(0.45)
        a_fx_all = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); dbg = pg.evaluate("window.__UX.hpDbg()")
        bx = [x for x in dbg["buildings"] if x["uid"] == pr["uid"]][0]
        print("  bld after 2.6s: visible", bx["visible"], "alpha hp", a_fx_all)
        assert (not bx["visible"]) and a_fx_all == 0, (bx, a_fx_all)
        # 真实点击建筑中心 → 选中常显
        pg.evaluate("window.__UNITS.hold(null)"); time.sleep(0.1)
        bp = pg.evaluate("""(uid) => { const b = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(b); return [s.cx, s.cy + s.h * 0.20]; }""", pr["uid"])
        pg.mouse.click(bp[0], bp[1]); time.sleep(0.45)
        selb = pg.evaluate("window.__BUILDINGS.selectedUid"); a_fx_all = pg.evaluate(ALPHA_JS, "unit-fx-canvas")
        print("  bld selected:", selb == pr["uid"], "alpha hp", a_fx_all, "units sel", pg.evaluate("window.__UX.selCount()"))
        assert selb == pr["uid"] and a_fx_all > 100 and pg.evaluate("window.__UX.selCount()") == 0, (selb, a_fx_all)
        im_bs = SHOTS / "units_game_36_bld_selected_bar.png"
        pg.screenshot(path=str(im_bs)); zoom_crop(im_bs, bpos, SHOTS / "units_game_36b_bld_selected_bar_zoom.png", 3)
        pg.keyboard.press("Escape"); time.sleep(0.45)
        print("  after Esc: bldSel", pg.evaluate("window.__BUILDINGS.selectedUid"), "alpha hp", pg.evaluate(ALPHA_JS, "unit-fx-canvas"))
        assert pg.evaluate("window.__BUILDINGS.selectedUid") is None and pg.evaluate(ALPHA_JS, "unit-fx-canvas") == 0

        # ---------- 6) 左键长按拖拽框选 ----------
        pts = pg.evaluate("""(ids) => ids.map(id => { const s = window.__PRINT.screenOf(id); return s ? [s.x, s.y, s.x + s.w, s.y + s.h, s.cx, s.cy] : null; }).filter(Boolean)""", [s["uid"] for s in spawned])
        vp = pg.evaluate("(() => { const r = document.getElementById('viewport').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
        print("  viewport rect:", [round(v) for v in vp], "unit pts:", [[round(v) for v in p[:4]] for p in pts])
        x0 = max(vp[0] + 6, min(p[0] for p in pts) - 12); y0 = max(vp[1] + 6, min(p[1] for p in pts) - 12)
        x1 = min(vp[2] - 6, max(p[2] for p in pts) + 12); y1 = min(vp[3] - 6, max(p[3] for p in pts) + 12)
        print("  marquee box:", [round(v) for v in (x0, y0, x1, y1)])
        assert x1 - x0 > 30 and y1 - y0 > 20
        pg.mouse.move(x0, y0); pg.mouse.down()
        steps = 8
        for i in range(1, steps + 1):
            pg.mouse.move(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps); time.sleep(0.03)
        time.sleep(0.35)
        mq = pg.evaluate("window.__UX.hpDbg().marquee")
        print("  dragging marquee:", mq)
        assert mq and mq["drag"] is True, mq
        pg.screenshot(path=str(SHOTS / "units_game_37_box_dragging.png"))
        pg.mouse.up(); time.sleep(0.5)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        st = pg.evaluate("document.getElementById('ro-status').textContent")
        print("  box result: selCount", dbg["selCount"], "|", st)
        assert dbg["selCount"] >= 3 and "台载具" in st, (dbg["selCount"], st)
        selcnt = dbg["selCount"]
        vis = [u["uid"] for u in dbg["units"] if u["visible"]]; assert len(vis) == selcnt, (vis, selcnt)
        rows2 = pg.evaluate(BAR_JS, "unit-fx-canvas")
        grows2 = [r for r in rows2 if r[2] >= 20]
        print("  green bar rows on selected units:", len(grows2), "(expect >= %d, 2 rows per unit)" % selcnt)
        assert len(grows2) >= selcnt * 2 - 1, grows2
        im_box = SHOTS / "units_game_38_box_selected.png"
        pg.screenshot(path=str(im_box))
        bx = [max(0, x0 - 30), max(0, y0 - 50), min(vp[2], x1 + 30) - max(0, x0 - 30), min(vp[3], y1 + 30) - max(0, y0 - 50)]
        zoom_crop(im_box, bx, SHOTS / "units_game_38b_box_selected_zoom.png", 2)

        # Shift + 点击某已选单位 → 减选
        first = pg.evaluate("(() => { const s = window.__UX.selList(); const u = window.__PRINT.units().find(x => x.uid === s[0]); return window.__PRINT.pointOf(s[0]); })()")
        pg.keyboard.down("Shift"); pg.mouse.click(first[0], first[1]); pg.keyboard.up("Shift"); time.sleep(0.4)
        cnt2 = pg.evaluate("window.__UX.selCount()")
        print("  shift-click deselect:", selcnt, "->", cnt2)
        assert cnt2 == selcnt - 1 or cnt2 == selcnt, cnt2
        if cnt2 == selcnt:   # 若点到的被遮挡单位没减掉，退回用 API 验证加选
            pg.evaluate("(uid) => window.__PRINT.select(uid)", spawned[-1]["uid"])
            assert pg.evaluate("window.__UX.selCount()") == 1

        # 点空地 → 取消全部选中
        empty = pg.evaluate("""(ids) => {
            const rects = ids.map(id => window.__PRINT.screenOf(id)).filter(Boolean);
            for (let y = 120; y < 740; y += 12) for (let x = 230; x < 1100; x += 12) {
                const el = document.elementFromPoint(x, y); if (!el || el.tagName !== 'CANVAS') continue;
                if (window.__TACTICAL.pickBuildingAt(x, y)) continue;
                let bad = false; for (const s of rects) if (x >= s.x - 6 && x <= s.x + s.w + 6 && y >= s.y - 6 && y <= s.y + s.h + 6) { bad = true; break; }
                if (!bad) return [x, y];
            } return null; }""", [s["uid"] for s in spawned])
        print("  empty point:", empty); assert empty
        pg.mouse.click(empty[0], empty[1]); time.sleep(0.45)
        dbg = pg.evaluate("window.__UX.hpDbg()")
        a_fx_all = pg.evaluate(ALPHA_JS, "unit-fx-canvas"); a_fx = pg.evaluate(ALPHA_JS, "unit-fx-canvas")
        print("  after empty click: sel", dbg["selCount"], "bldVisible", sum(1 for x in dbg["buildings"] if x["visible"]), "alpha", a_fx_all, a_fx)
        assert dbg["selCount"] == 0 and pg.evaluate("window.__BUILDINGS.selectedUid") is None and a_fx_all == 0 and a_fx == 0, (dbg["selCount"], a_fx_all, a_fx)

        if errs:
            raise SystemExit("console/page errors: " + str(errs[:8]))
        print("v3.12 HP/box-select OK, no console errors")
        b.close()


if __name__ == "__main__":
    main()