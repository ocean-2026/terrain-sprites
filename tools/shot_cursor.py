#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 自检 + 合成截图：TACTICAL GRID // UNITS v3.13 —— RA2 风格光标系统。

断言：
  1) __CURSOR.version == '1.0.0'，17 个光标资源齐全；canvas 内联 cursor 为 data:image/png 光标
  2) 空地 → default；悬停单位 → select；悬停建筑 → select
  3) 窗口边缘 8 向 → edge-n/ne/e/se/s/sw/w/nw；且边缘滚屏仍生效（panTarget 变化）
  4) 右键按住 260ms → pan 光标；拖拽 → panTarget 精确按 CAM_R/CAM_U 地面投影平移；松开后不触发拆除/取消
  5) 右键快速点按建筑 → 拆除原语义保留（建筑数 -1）
  6) 建造模式 → place / place-bad 跟随 bldGhostState.ok；右键快速点按 → 取消蓝图
  7) 拆除模式 → demolish；按钮切换退出
  8) 左键拖拽 → area 光标
  9) UI 按钮/建造卡 → link 手型光标（getComputedStyle）
 10) 0 条 console error / pageerror
产物：shots/units_game_40..47_cursor_*.png（截图里把真实光标 PNG 按热点贴到鼠标位置）
"""
import json
import os
import time
from pathlib import Path

os.environ.pop("PLAYWRIGHT_DRIVER_PATH", None)
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)
CURDIR = ROOT / "build" / "units_game" / "cursors"
CURMETA = {m["name"]: m for m in json.loads((CURDIR / "cursors_meta.json").read_text(encoding="utf-8"))}
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = ("window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && "
         "window.__MAPGEN && window.__PRINT && window.__PRINT.atlasReady() && window.__UX && window.__CURSOR")


def wait_until(pg, expr, timeout=30.0, step=0.2):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(expr):
            return True
        time.sleep(step)
    raise AssertionError("timeout waiting for: " + expr)


def shot(pg, name, cur, xy, dst_name=None):
    """截屏并把真实光标 PNG 按热点贴到鼠标位置（Playwright 截图不含系统光标）。"""
    raw = SHOTS / ("_raw_cur_%s.png" % name)
    pg.screenshot(path=str(raw))
    im = Image.open(raw).convert("RGBA")
    m = CURMETA[cur]
    c = Image.open(CURDIR / m["png"]).convert("RGBA")
    hx, hy = m["hotspot"]
    px = int(round(xy[0] - hx)); py = int(round(xy[1] - hy))
    if 0 <= px <= im.width - 32 and 0 <= py <= im.height - 32:
        im.alpha_composite(c, (px, py))
    out = SHOTS / (dst_name or ("units_game_%s_cursor_%s.png" % ("40" if cur == "default" else "41", cur)))
    im.convert("RGB").save(out)
    raw.unlink(missing_ok=True)
    print("  shot ->", out.name, "cursor:", cur, "at", xy)
    return out


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:500]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=60000)

        info = pg.evaluate("({cur: window.__CURSOR.version, names: window.__CURSOR.names, u: window.__UNITS.version})")
        print("versions:", info["cur"], info["u"], "cursors:", len(info["names"]), info["names"])
        assert info["cur"] == "1.0.0" and len(info["names"]) == 18, info
        assert info["u"] == "3.20.0", info

        # 投影工具：格子 (c,r) 世界点 → client 像素（供选点用）
        pg.evaluate("""() => { window.__PROJ = (c, r, ey) => {
            const T = window.__TACTICAL, cam = T.camera, M = T.MAP, rect = T.renderer.domElement.getBoundingClientRect();
            const x = c - M.cols / 2, z = r - M.rows / 2, y = (ey == null ? 0.6 : ey);
            const P = cam.projectionMatrix.elements, V = cam.matrixWorldInverse.elements;
            const vx = V[0]*x+V[4]*y+V[8]*z+V[12], vy = V[1]*x+V[5]*y+V[9]*z+V[13], vz = V[2]*x+V[6]*y+V[10]*z+V[14], vw = V[3]*x+V[7]*y+V[11]*z+V[15];
            const cx = P[0]*vx+P[4]*vy+P[8]*vz+P[12]*vw, cy = P[1]*vx+P[5]*vy+P[9]*vz+P[13]*vw, cw = P[3]*vx+P[7]*vy+P[11]*vz+P[15]*vw;
            return [rect.left + (cx / cw * 0.5 + 0.5) * rect.width, rect.top + (-cy / cw * 0.5 + 0.5) * rect.height]; }; }""")

        # ---------- 开局：展开建造场 → 3D 打印厂 → 空投 3 台载具 ----------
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
        keys = ["490m", "c67", "t100"]
        spawned = pg.evaluate("""(arg) => {
            const [pc, pr2, keys] = arg, out = []; const used = new Set();
            for (const k of keys) {
                let done = false;
                for (let rad = 2; rad <= 6 && !done; rad++) for (let dr = -rad; dr <= rad && !done; dr++) for (let dc = -rad; dc <= rad && !done; dc++) {
                    if (Math.abs(dr) !== rad && Math.abs(dc) !== rad) continue;
                    const c = pc + dc, r = pr2 + dr; if (used.has(c + ',' + r)) continue;
                    const res = window.__TACTICAL.canPlaceAt('printer_factory', c, r); if (!res.ok) continue;
                    const o = window.__PRINT.spawn(k, c, r);
                    if (o) { used.add(c + ',' + r); out.push(Object.assign(o, { key: k })); done = true; }
                }
                if (!done) out.push({ key: k, fail: true });
            } return out; }""", [pr["col"], pr["row"], keys])
        print("spawned:", [(s.get("key"), s.get("col"), s.get("row"), s.get("fail")) for s in spawned])
        assert all(not s.get("fail") for s in spawned) and len(spawned) == 3, spawned
        pg.evaluate("window.__UNITS.hold(null)")
        wait_until(pg, "window.__PRINT.glows().every(g => g === 0)", 10, 0.15)
        time.sleep(0.4)

        st = lambda: pg.evaluate("window.__CURSOR.state()")
        cur_style = lambda: pg.evaluate("window.__TACTICAL.renderer.domElement.style.cursor")
        uri = lambda n: pg.evaluate("(n) => window.__CURSOR.dataUri(n)", n)

        def has_cur(n):
            return uri(n) in cur_style()

        # 找一块空地（无 hover、非边缘，画布内）
        safe = pg.evaluate("""() => {
            const cv = window.__TACTICAL.renderer.domElement, r = cv.getBoundingClientRect();
            for (let y = r.top + 140; y < r.bottom - 110; y += 36) for (let x = r.left + 60; x < r.right - 60; x += 36) {
                if (x <= 40 || x >= innerWidth - 40 || y <= 40 || y >= innerHeight - 40) continue;
                if (!window.__CURSOR._probe(x, y)) return [Math.round(x), Math.round(y)];
            } return null; }""")
        assert safe, "no safe point"
        print("safe point:", safe)

        # ---------- 1) 默认光标 ----------
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.12)
        s = st(); print("1) default:", s["name"], "| onCanvas", s["onCanvas"], "hover", s["hover"])
        assert s["name"] == "default" and s["onCanvas"] and has_cur("default"), s
        assert cur_style().startswith('url("data:image/png;base64,'), cur_style()[:60]
        shot(pg, "40", "default", safe, "units_game_40_cursor_default.png")

        # ---------- 2) 悬停单位 → select ----------
        u_pt = None
        for cand in spawned:
            pt = pg.evaluate("(uid) => window.__PRINT.pointOf(uid)", cand["uid"])
            pg.mouse.move(pt[0], pt[1]); time.sleep(0.15)
            s = st()
            if s["name"] == "select" and s["hover"] and s["hover"].get("kind") == "unit" and s["hover"].get("uid") == cand["uid"]:
                u_pt = pt; break
        assert u_pt, st()
        print("2a) hover unit -> select:", st()["hover"], "style has select uri:", has_cur("select"))
        assert has_cur("select")
        shot(pg, "41", "select", u_pt, "units_game_41_cursor_select.png")

        # 悬停建筑 → select
        bld_pt = pg.evaluate("([pc, pr2]) => window.__PROJ(pc + 1.5, pr2 + 1.5, 1.2)", [pr["col"], pr["row"]])
        hit = None
        for dx, dy in ((0, 0), (0, -16), (0, 16), (18, 0), (-18, 0), (0, -34), (0, 34)):
            pg.mouse.move(bld_pt[0] + dx, bld_pt[1] + dy); time.sleep(0.1)
            s = st()
            if s["name"] == "select" and s["hover"] and s["hover"].get("kind") == "building":
                hit = (bld_pt[0] + dx, bld_pt[1] + dy); break
        print("2b) hover building -> select:", bool(hit), st()["hover"])
        assert hit, st()

        # ---------- 3) 边缘 8 向 ----------
        edges = [((6, 412), "edge-w"), ((1434, 412), "edge-e"), ((720, 6), "edge-n"), ((720, 814), "edge-s"),
                 ((6, 6), "edge-nw"), ((1434, 6), "edge-ne"), ((1434, 814), "edge-se"), ((6, 814), "edge-sw")]
        for xy, nm in edges:
            pg.mouse.move(*xy); time.sleep(0.1)
            s = st(); assert s["name"] == nm and has_cur(nm), (xy, nm, s)
        print("3a) 8 edge cursors OK")
        # 边缘滚屏仍生效 + 截图（edge-w）
        pg.mouse.move(*edges[0][0]); time.sleep(0.1)
        before = pg.evaluate("({x: window.__TACTICAL.panTarget.x, z: window.__TACTICAL.panTarget.z})")
        shot(pg, "43", "edge-w", edges[0][0], "units_game_43_cursor_edge_w.png")
        time.sleep(0.5)
        after = pg.evaluate("({x: window.__TACTICAL.panTarget.x, z: window.__TACTICAL.panTarget.z})")
        moved = abs(after["x"] - before["x"]) + abs(after["z"] - before["z"])
        print("3b) edge scroll moved panTarget by", round(moved, 3))
        assert moved > 0.05, (before, after)
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.15)
        assert st()["name"] == "default", st()

        # ---------- 4) 右键长按 → pan 光标；拖拽平移 ----------
        pg.evaluate("window.__TACTICAL.focusBase && window.__TACTICAL.focusBase()"); time.sleep(0.3)
        # 重新定位安全点（focusBase 后相机归位）
        safe = pg.evaluate("""() => {
            const cv = window.__TACTICAL.renderer.domElement, r = cv.getBoundingClientRect();
            for (let y = r.top + 140; y < r.bottom - 110; y += 36) for (let x = r.left + 60; x < r.right - 60; x += 36) {
                if (x <= 40 || x >= innerWidth - 40 || y <= 40 || y >= innerHeight - 40) continue;
                if (!window.__CURSOR._probe(x, y)) return [Math.round(x), Math.round(y)];
            } return null; }""")
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.12)
        n_bld0 = pg.evaluate("window.__UNITS.buildings().length")
        cam = pg.evaluate("""() => { const T = window.__TACTICAL, c = T.camera;
            const R = new (T.panTarget.constructor)().setFromMatrixColumn(c.matrixWorld, 0);
            const U = new (T.panTarget.constructor)().setFromMatrixColumn(c.matrixWorld, 1);
            const cut = document.getElementById('ra-status'); return { R: [R.x, R.z], U: [U.x, U.y, U.z] }; }""")
        # PX = 1/PPU；从相机投影宽度反算：left/right
        pxw = pg.evaluate("(() => { const c = window.__TACTICAL.camera, r = window.__TACTICAL.renderer.domElement.getBoundingClientRect(); return (c.right - c.left) / r.width; })()")
        p0 = pg.evaluate("({x: window.__TACTICAL.panTarget.x, z: window.__TACTICAL.panTarget.z})")
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.05)
        pg.mouse.down(button="right")
        wait_until(pg, "window.__CURSOR.state().rHold === true", 4.0, 0.05)   # 软件渲染下帧耗时可到数百 ms，等计时器落地
        s = st(); print("4a) right hold:", s["name"], "rHold", s["rHold"], "rActive", s["rActive"])
        assert s["name"] == "pan" and s["rHold"] and s["rActive"] and has_cur("pan"), s
        dx, dy = 72, 38
        pg.mouse.move(safe[0] + dx, safe[1] + dy, steps=8); time.sleep(0.12)
        s = st(); print("4b) right drag:", s["name"], "rMoved", s["rMoved"])
        assert s["name"] == "pan" and s["rMoved"], s
        shot(pg, "42", "pan", (safe[0] + dx, safe[1] + dy), "units_game_42_cursor_pan_drag.png")
        p1 = pg.evaluate("({x: window.__TACTICAL.panTarget.x, z: window.__TACTICAL.panTarget.z})")
        rx, rz = cam["R"]; ux, uy, uz = cam["U"]; u2 = ux * ux + uz * uz
        a = dx * pxw; bb = -dy * pxw / u2
        ex = a * rx + bb * ux; ez = a * rz + bb * uz
        gotx = p0["x"] - p1["x"]; gotz = p0["z"] - p1["z"]
        err = abs(gotx - ex) + abs(gotz - ez)
        print("4c) pan delta got=(%.4f, %.4f) expect=(%.4f, %.4f) err=%.2e" % (gotx, gotz, ex, ez, err))
        assert abs(ex) + abs(ez) > 0.1 and err < 1e-3, (gotx, gotz, ex, ez, err)
        pg.mouse.up(button="right"); time.sleep(0.25)
        s = st(); print("4d) after right up:", s["name"], "rActive", s["rActive"])
        assert s["name"] != "pan" and not s["rActive"], s
        assert pg.evaluate("window.__UNITS.buildings().length") == n_bld0, "right drag must not demolish"

        # ---------- 5) 右键快速点按建筑 → 拆除（原语义） ----------
        spot2 = pg.evaluate("""() => {
            const T = window.__TACTICAL; const b = window.__UNITS.buildings().find(x => x.type === 'printer_factory');
            const rect = T.renderer.domElement.getBoundingClientRect(); let fallback = null;
            for (let rad = 5; rad <= 16; rad++) for (let dr = -rad; dr <= rad; dr++) for (let dc = -rad; dc <= rad; dc++) {
                if (Math.abs(dr) !== rad && Math.abs(dc) !== rad) continue;
                const c = b.col + dc, r = b.row + dr; if (!T.canPlaceAt('printer_factory', c, r).ok) continue;
                if (!fallback) fallback = [c, r];
                const pt = window.__PROJ(c + 1.5, r + 1.5, 1.2);
                if (pt[0] > rect.left + 70 && pt[0] < rect.right - 70 && pt[1] > rect.top + 130 && pt[1] < rect.bottom - 120) return [c, r];
            } return fallback; }""")
        assert spot2, "no spare spot"
        spare = pg.evaluate("([c, r]) => { const b = window.__TACTICAL.placeBuilding('printer_factory', c, r, 'intact', 'blue'); return b ? { uid: b.uid, col: b.col, row: b.row } : null; }", spot2)
        assert spare
        n_bld1 = pg.evaluate("window.__UNITS.buildings().length")
        sp_pt = pg.evaluate("([c, r]) => window.__PROJ(c + 1.5, r + 1.5, 1.2)", [spare["col"], spare["row"]])
        target_pt = None
        for dx, dy in ((0, 0), (0, -18), (0, 18), (-20, 0), (20, 0), (0, -36), (0, 36), (-22, -18), (22, -18)):
            pg.mouse.move(sp_pt[0] + dx, sp_pt[1] + dy); time.sleep(0.1)
            s = st()
            if s["hover"] and s["hover"].get("kind") == "building" and s["hover"].get("uid") == spare["uid"]:
                target_pt = (sp_pt[0] + dx, sp_pt[1] + dy); break
        assert target_pt, (sp_pt, st())
        pg.mouse.move(*target_pt); time.sleep(0.1)
        pg.mouse.click(target_pt[0], target_pt[1], button="right"); time.sleep(0.35)
        n_bld2 = pg.evaluate("window.__UNITS.buildings().length")
        alive = pg.evaluate("(uid) => window.__UNITS.buildings().some(b => b.uid === uid)", spare["uid"])
        print("5) right-click demolish: buildings", n_bld1, "->", n_bld2, "spare alive:", alive)
        assert n_bld2 == n_bld1 - 1 and not alive, (n_bld1, n_bld2, alive)

        # ---------- 6) 建造模式 place / place-bad；右键快速点按取消蓝图 ----------
        # v3.11+ 建造卡点击=红警式生产队列（自动落位），bldBuildMode 走 v3.13 暴露的手动入口
        assert pg.evaluate("typeof window.__TACTICAL.setBuildMode === 'function'")
        pg.evaluate("window.__TACTICAL.setBuildMode('printer_factory')"); time.sleep(0.2)
        assert pg.evaluate("!!(window.__CURSOR.state().build)"), st()
        picks = pg.evaluate("""([pc, pr2]) => {
            const T = window.__TACTICAL, rect = T.renderer.domElement.getBoundingClientRect();
            const vis = (pt) => pt[0] > rect.left + 70 && pt[0] < rect.right - 70 && pt[1] > rect.top + 130 && pt[1] < rect.bottom - 120;
            let okP = null, badP = null;
            for (let rad = 2; rad <= 6 && !(okP && badP); rad++) for (let dr = -rad; dr <= rad; dr++) for (let dc = -rad; dc <= rad; dc++) {
                const c = pc + dc, r = pr2 + dr; const res = T.canPlaceAt('printer_factory', c, r);
                const ey = (res.level || 0) * T.HEIGHT_STEP + 0.12;
                const pt = window.__PROJ(c + 0.5, r + 0.5, ey);
                if (!vis(pt)) continue;
                if (res.ok && !okP) okP = { pt: pt, cell: [c, r] };
                if (!res.ok && !badP) badP = { pt: pt, cell: [c, r] };
            }
            if (!badP) badP = { pt: window.__PROJ(pc + 1.5, pr2 + 1.5, 1.5), cell: [pc, pr2] };
            return { ok: okP, bad: badP }; }""", [pr["col"], pr["row"]])
        ok_pt, bad_pt = picks["ok"]["pt"], picks["bad"]["pt"]
        print("   place cells:", picks["ok"]["cell"], picks["bad"]["cell"])
        assert ok_pt and bad_pt, picks
        pg.mouse.move(ok_pt[0], ok_pt[1]); time.sleep(0.2)
        s = st(); print("6a) place:", s["name"], "ghostOk", s["ghostOk"], "at", [round(v) for v in ok_pt])
        assert s["name"] == "place" and s["ghostOk"] is True and has_cur("place"), (s, pg.evaluate("([x, y]) => window.__TACTICAL.pickTile(x, y)", ok_pt))
        pg.mouse.move(ok_pt[0], ok_pt[1]); time.sleep(0.12)
        s = st(); assert s["name"] == "place" and s["ghostOk"] is True and has_cur("place"), s
        shot(pg, "44", "place", ok_pt, "units_game_44_cursor_place.png")
        pg.mouse.move(bad_pt[0], bad_pt[1]); time.sleep(0.2)
        s = st(); print("6a-bad) place-bad:", s["name"], "ghostOk", s["ghostOk"], "at", [round(v) for v in bad_pt])
        assert s["name"] == "place-bad" and s["ghostOk"] is False and has_cur("place-bad"), s
        shot(pg, "45", "place-bad", bad_pt, "units_game_45_cursor_place_bad.png")
        # 右键快速点按 → 取消蓝图（不拆除任何建筑）
        nb = pg.evaluate("window.__UNITS.buildings().length")
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.12)
        pg.mouse.click(safe[0], safe[1], button="right"); time.sleep(0.3)
        s = st(); print("6b) right-click in build mode -> build:", s["build"], "name:", s["name"])
        assert s["build"] is None and s["name"] == "default" and pg.evaluate("window.__UNITS.buildings().length") == nb, s

        # ---------- 7) 拆除模式 → demolish ----------
        pg.evaluate("document.getElementById('btn-demolish').click()"); time.sleep(0.2)
        assert pg.evaluate("!!(window.__CURSOR.state().demolish)")
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.12)
        s = st(); print("7a) demolish mode:", s["name"], "demolish:", s["demolish"])
        assert s["name"] == "demolish" and has_cur("demolish"), s
        shot(pg, "46", "demolish", safe, "units_game_46_cursor_demolish.png")
        # 悬停单位仍是 demolish
        pg.mouse.move(u_pt[0], u_pt[1]); time.sleep(0.12); assert st()["name"] == "demolish", st()
        pg.evaluate("document.getElementById('btn-demolish').click()"); time.sleep(0.2)
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.15)
        s = st(); print("7b) demolish off:", s["name"], "demolish:", s["demolish"])
        assert s["demolish"] is False and s["name"] == "default", s

        # ---------- 8) 左键拖拽 → area 光标 ----------
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.1)
        pg.mouse.down(button="left")
        pg.mouse.move(safe[0] + 64, safe[1] + 56, steps=6); time.sleep(0.12)
        s = st(); print("8a) left drag:", s["name"], "lDrag", s["lDrag"])
        assert s["name"] == "area" and s["lDrag"] and has_cur("area"), s
        shot(pg, "47", "area", (safe[0] + 64, safe[1] + 56), "units_game_47_cursor_area.png")
        pg.mouse.up(button="left"); time.sleep(0.25)
        s = st(); assert s["name"] != "area" and not s["lDrag"], s
        pg.evaluate("window.__PRINT.clearSel && window.__PRINT.clearSel()")
        pg.mouse.move(safe[0], safe[1]); time.sleep(0.12)

        # ---------- 9) UI 手型光标 ----------
        for sel in ("#btn-demolish", "#build-grid .build-item"):
            cs = pg.evaluate("(s) => { const el = document.querySelector(s); return el ? getComputedStyle(el).cursor : null; }", sel)
            ok = cs is not None and uri("link") in cs
            print("9) UI", sel, "link cursor:", ok)
            assert ok, (sel, (cs or "")[:80])

        # ---------- 10) 无报错 ----------
        print("console errors:", len(errs), errs[:3])
        assert not errs, errs[:5]
        b.close()
    print("ALL CURSOR CHECKS PASSED")


if __name__ == "__main__":
    main()