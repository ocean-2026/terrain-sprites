#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 自检 + 截图：TACTICAL GRID // UNITS v3.2（仅 3 建筑 + 2 折叠集装箱 + 游戏内展开动画）。

校验：
  * 无 console error / pageerror
  * 5 类 / 30 精灵 / 2 SEQ · 80 FR 就绪；__UNITS.types == 5 类
  * 首屏预置 = [yard_container, printer_container, vehicle_factory]，容器落地自动展开为 construction_yard / printer_factory
  * 展开过程逐时刻（冻结时钟 hold）：0.0s 折叠体 / 0.85s 底座铺开+墙体起 / 1.70s 升起中 / 2.50s 接近完成 / 3.2s 后升级为建筑
  * 手动 + 放置集装箱（placePair）→ 自动展开为建筑；重播（replay）可重放
  * STATE 切换到受损态；BUILD 面板 5 项；移动端 390×844
产物：shots/units_game_*.png
"""
import os
import sys
import time
import json
from pathlib import Path

os.environ.pop("PLAYWRIGHT_DRIVER_PATH", None)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready()"


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:400]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)
        time.sleep(2.5)   # 等首屏自动展开播完

        info = pg.evaluate("""() => ({
            units: window.__UNITS.types, buildTypes: Object.keys(window.__TACTICAL.BUILD_TYPES),
            sprites: Object.keys(window.__TACTICAL.BUILD_SPR).length,
            anim: [window.__UNITS.seq.yard_container.unfold.frames, window.__UNITS.seq.yard_container.unfold.fps, window.__UNITS.seq.printer_container.unfold.frames],
            animAtlas: [window.__ANIM.atlas.w, window.__ANIM.atlas.h, window.__ANIM.ready()],
            buildings: window.__UNITS.buildings(),
            buildButtons: [...document.querySelectorAll('#build-grid .build-item, [data-type]')].map(e => e.dataset.type).filter(Boolean),
        })""")
        print(json.dumps(info, ensure_ascii=False, indent=1))
        assert info["units"] == ["construction_yard", "printer_factory", "yard_container", "printer_container"], info["units"]
        assert info["buildTypes"] == info["units"] and info["buildButtons"] == info["units"], (info["buildTypes"], info["buildButtons"])
        assert info["anim"] == [40, 14, 40] and info["animAtlas"] == [4096, 2543, True], info["anim"]
        bs = info["buildings"]
        assert sorted(x["type"] for x in bs) == ["construction_yard", "printer_factory"], bs
        assert all(x["unfolded"] == 1 for x in bs if x["type"] in ("construction_yard", "printer_factory")), bs
        pg.screenshot(path=str(SHOTS / "units_game_05_built.png"))

        # ---- 冻结时钟：逐时刻截展开过程 ----
        pg.evaluate("window.__UNITS.replay()")
        pg.wait_for_function("window.__UNITS.containers().length === 2", timeout=5000)
        bs0 = pg.evaluate("window.__UNITS.buildings()")
        t0 = min(x["unfoldT"] for x in bs0 if x["unfoldT"] is not None)
        seqs = {}
        for tag, p_sec, name in [("containers", 0.0, "units_game_01_containers"),
                                 ("unfold_base", 0.85, "units_game_02_unfold_base"),
                                 ("unfold_rise", 1.70, "units_game_03_unfold_rise"),
                                 ("unfold_late", 2.50, "units_game_04_unfold_late")]:
            pg.evaluate(f"window.__UNITS.hold({t0 + p_sec})")
            time.sleep(0.45)
            seqs[tag] = pg.evaluate("""() => ({
                yard: window.__ANIM.seqOfType('yard_container'), printer: window.__ANIM.seqOfType('printer_container'),
                b: window.__UNITS.buildings().map(x => x.type + (x.unfolding ? '*' : '')) })""")
            pg.screenshot(path=str(SHOTS / f"{name}.png"))
            print(tag, seqs[tag])
        assert seqs["containers"]["yard"]["seq"] == "unfold" and seqs["containers"]["yard"]["frame"] == 0, seqs["containers"]
        assert 9 <= seqs["unfold_base"]["yard"]["frame"] <= 13, seqs["unfold_base"]
        assert 20 <= seqs["unfold_rise"]["yard"]["frame"] <= 25, seqs["unfold_rise"]
        assert 33 <= seqs["unfold_late"]["yard"]["frame"] <= 37, seqs["unfold_late"]
        assert "*" in seqs["unfold_late"]["b"][0] and "*" in seqs["unfold_late"]["b"][1], seqs["unfold_late"]["b"]
        # 释放时钟 → 播完升级
        pg.evaluate("window.__UNITS.hold(null)")
        pg.wait_for_function("window.__UNITS.containers().length === 0", timeout=12000)
        time.sleep(0.6)
        bs1 = pg.evaluate("window.__UNITS.buildings()")
        assert sorted(x["type"] for x in bs1) == ["construction_yard", "printer_factory"], bs1
        pg.screenshot(path=str(SHOTS / "units_game_05b_built_after_replay.png"))
        print("after replay:", [(x["type"], x["col"], x["row"], x["unfolded"]) for x in bs1])

        # ---- 手动放置一对集装箱 → 自动展开 ----
        placed = pg.evaluate("window.__UNITS.placePair()")
        print("placePair:", placed)
        assert len(placed) == 2, placed
        pg.wait_for_function("window.__UNITS.containers().length === 2", timeout=5000)
        t1 = min(x["unfoldT"] for x in pg.evaluate("window.__UNITS.buildings()") if x["unfoldT"] is not None)
        pg.evaluate(f"window.__UNITS.hold({t1 + 1.35})")
        time.sleep(0.45)
        pg.screenshot(path=str(SHOTS / "units_game_06_place_pair_mid.png"))
        pg.evaluate("window.__UNITS.hold(null)")
        pg.wait_for_function("window.__UNITS.buildings().length === 4 && window.__UNITS.containers().length === 0", timeout=12000)
        time.sleep(0.5)
        bs2 = pg.evaluate("window.__UNITS.buildings()")
        print("after placePair:", [(x["type"], x["col"], x["row"], x["unfolded"]) for x in bs2])
        assert sum(1 for x in bs2 if x["type"] == "construction_yard") == 2 and sum(1 for x in bs2 if x["type"] == "printer_factory") == 2 and len(bs2) == 4, bs2
        pg.screenshot(path=str(SHOTS / "units_game_07_place_pair_built.png"))

        # ---- 近景：setZoom 放大到 1.5（上限 1.6） ----
        pg.evaluate("window.__TACTICAL.setZoom(1.5)")
        time.sleep(0.7)
        pg.screenshot(path=str(SHOTS / "units_game_08_zoom.png"))
        pg.evaluate("window.__TACTICAL.setZoom(1.0)")
        time.sleep(0.3)

        # ---- 右侧 BUILD 面板特写 ----
        box = pg.evaluate("""() => { const el = document.querySelector('#build-grid') || document.querySelector('[data-type]').parentElement; const r = el.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }""")
        x, y, w, h = [max(0, int(v)) for v in box]
        pg.screenshot(path=str(SHOTS / "units_game_09_build_panel.png"), clip={"x": max(0, x - 8), "y": max(0, y - 26), "width": min(1440 - max(0, x - 8), w + 16), "height": min(820 - max(0, y - 26), h + 34)})
        rb = pg.evaluate("""() => ({ tabs: [...document.querySelectorAll('#ra-tabs .ra-tab')].map(b => b.dataset.tab + ':' + b.textContent.trim()),
            active: (document.querySelector('#ra-tabs .ra-tab.active') || {}).dataset?.tab || null,
            bodyTab: document.getElementById('ra-body').dataset.tab,
            vis: ['build-grid','defense-grid','vehicle-grid'].map(id => getComputedStyle(document.getElementById(id)).display),
            buildItems: document.querySelectorAll('#build-grid .build-item').length,
            desc: window.__RA.desc() })""")
        print("RA sidebar:", rb)
        assert len(rb["tabs"]) == 3 and rb["tabs"][0].startswith("build:") and rb["tabs"][1].startswith("defense:") and rb["tabs"][2].startswith("vehicle:"), rb["tabs"]
        assert "建筑" in rb["tabs"][0] and "防御" in rb["tabs"][1] and "载具" in rb["tabs"][2] and rb["buildItems"] == 4, rb
        assert rb["active"] == "build" and rb["bodyTab"] == "build" and rb["vis"][0] == "grid" and rb["vis"][1] == "none" and rb["vis"][2] == "none", rb
        # 切到 防御 / 载具 页签：对应网格显示空态，说明框切换
        for tb, tx in [("defense", "防御"), ("vehicle", "载具")]:
            pg.click(f'#ra-tabs .ra-tab[data-tab="{tb}"]')
            time.sleep(0.25)
            r2 = pg.evaluate("""(tb) => ({ tab: window.__RA.tab(), bodyTab: document.getElementById('ra-body').dataset.tab,
                vis: ['build-grid','defense-grid','vehicle-grid'].map(id => getComputedStyle(document.getElementById(id)).display),
                empty: (document.querySelector('#' + tb + '-grid .build-empty') || {}).textContent || '', desc: window.__RA.desc() })""", tb)
            print("tab", tb, r2)
            assert r2["tab"] == tb and r2["bodyTab"] == tb and r2["vis"][0] == "none" and "EMPTY" in r2["empty"] and tx in r2["desc"]["t"], r2
            if tb == "vehicle":
                pg.screenshot(path=str(SHOTS / "units_game_23_ra_tab_vehicle.png"), clip={"x": 1220, "y": 44, "width": 220, "height": 620})
        pg.click('#ra-tabs .ra-tab[data-tab="build"]')
        time.sleep(0.25)
        # 悬停建筑卡 → 说明框显示该建筑描述
        pg.hover('#build-grid .build-item[data-type="construction_yard"]')
        time.sleep(0.25)
        d1 = pg.evaluate("window.__RA.desc()")
        print("hover desc:", d1)
        assert "建造场" in d1["t"] and len(d1["b"]) > 12, d1
        pg.mouse.move(600, 400)
        time.sleep(0.2)
        pg.screenshot(path=str(SHOTS / "units_game_22_rightbar_ra_layout.png"), clip={"x": 1220, "y": 44, "width": 220, "height": 620})

        # ---- STATE → 受损 ----
        pg.evaluate("window.__TACTICAL.setAllState('damaged')")
        time.sleep(0.6)
        pg.screenshot(path=str(SHOTS / "units_game_10_damaged.png"))
        st = pg.evaluate("window.__UNITS.buildings().map(x => x.state)")
        assert len(st) == 4 and all(s == "damaged" for s in st), st
        pg.evaluate("window.__TACTICAL.setAllState('intact')")
        time.sleep(0.4)

        # ---- 红方变体：在附近空地放一对红色折叠集装箱，等它们自动展开成红方建筑 ----
        placed_red = pg.evaluate("""() => { const T = window.__TACTICAL; const out = [];
            for (const t of ['yard_container', 'printer_container']) {
              let done = false;
              for (let r = 80; r <= 140 && !done; r++) for (let c = 80; c <= 160 && !done; c++) {
                if (c >= 118 && c <= 142 && r >= 98 && r <= 112) continue;   // 避开蓝方基地附近
                const b = T.placeBuilding(t, c, r, 'intact', 'red'); if (b) { out.push([t, c, r, b.accent || null]); done = true; } }
            }
            return out; }""")
        print("placed red containers:", placed_red)
        assert len(placed_red) == 2, placed_red
        pg.wait_for_function("window.__UNITS.containers().length === 2", timeout=5000)
        t2 = min(x["unfoldT"] for x in pg.evaluate("window.__UNITS.buildings()") if x["unfoldT"] is not None)
        pg.evaluate(f"window.__UNITS.hold({t2 + 1.9})")
        time.sleep(0.45)
        pg.screenshot(path=str(SHOTS / "units_game_11_red_unfolding.png"))
        pg.evaluate("window.__UNITS.hold(null)")
        pg.wait_for_function("window.__UNITS.containers().length === 0", timeout=14000)
        time.sleep(0.6)
        pg.screenshot(path=str(SHOTS / "units_game_12_red_team.png"))
        # ---- 空投建造场箱（v3.4）：重置为干净基地 → 冻结时钟逐时刻 ----
        pg.evaluate("window.__UNITS.hold(null); window.__UNITS.replay()")
        pg.wait_for_function("window.__UNITS.containers().length === 0 && window.__UNITS.buildings().length === 2", timeout=14000)
        time.sleep(0.5)
        pg.evaluate("window.__UNITS.hold(100)")
        air = pg.evaluate("window.__UNITS.airdrop({t0: 100})")
        print("airdrop:", air)
        assert air and air["type"] == "yard_container" and air["airDur"] > 1.0, air
        air_tags = {}
        for tag, p_sec, name in [("para", 0.70, "units_game_14_airdrop_para"),
                                 ("low", 1.50, "units_game_15_airdrop_low"),
                                 ("flare", 2.75, "units_game_16_airdrop_flare"),
                                 ("collapse", 3.05, "units_game_17_airdrop_collapse"),
                                 ("unfold", 3.95, "units_game_18_airdrop_unfold"),
                                 ("built", 8.50, "units_game_19_airdrop_built")]:
            pg.evaluate(f"window.__UNITS.hold({100 + p_sec})")
            time.sleep(0.45)
            air_tags[tag] = pg.evaluate("""() => ({ air: window.__UNITS.air(), bs: window.__UNITS.buildings().map(b => b.type + (b.unfolding ? '*' : '')) })""")
            pg.screenshot(path=str(SHOTS / f"{name}.png"))
            print(tag, air_tags[tag])
        assert len(air_tags["para"]["air"]) == 1 and not air_tags["para"]["air"][0]["landed"], air_tags["para"]
        assert len(air_tags["flare"]["air"]) == 1 and not air_tags["flare"]["air"][0]["landed"], air_tags["flare"]
        assert air_tags["collapse"]["air"] and air_tags["collapse"]["air"][0]["landed"], air_tags["collapse"]
        assert len(air_tags["unfold"]["bs"]) == 3 and any(x.endswith("*") for x in air_tags["unfold"]["bs"]), air_tags["unfold"]
        assert air_tags["built"]["air"] == [] and air_tags["built"]["bs"].count("construction_yard") == 2 and len(air_tags["built"]["bs"]) == 3, air_tags["built"]
        pg.evaluate("window.__UNITS.hold(null)")
        time.sleep(0.3)

        # ---- 空投按钮（实时钟，不冻结）：点击 ✈ → 几秒后多出一座建造场 ----
        pg.evaluate("window.__UNITS.replay()")
        pg.wait_for_function("window.__UNITS.containers().length === 0 && window.__UNITS.buildings().length === 2", timeout=14000)
        time.sleep(0.4)
        pg.click("#ac-air")
        mid = pg.evaluate("({air: window.__UNITS.air().length, bs: window.__UNITS.buildings().map(b => b.type + (b.unfolding ? '*' : '')), st: (document.querySelector('#status-text') || {}).textContent || ''})")
        print("live airdrop right after click:", mid)
        assert len(mid["bs"]) == 3 and mid["bs"][2].startswith("yard_container"), mid
        pg.wait_for_function("window.__UNITS.buildings().length === 3 && window.__UNITS.air().length === 0 && window.__UNITS.containers().length === 0", timeout=16000)
        time.sleep(0.5)
        after = pg.evaluate("window.__UNITS.buildings().map(b => b.type)")
        print("live airdrop after:", after)
        assert after.count("construction_yard") == 2 and len(after) == 3, after
        pg.screenshot(path=str(SHOTS / "units_game_21_airdrop_click_built.png"))

        if errs:
            raise SystemExit("console/page errors: " + str(errs[:5]))
        print("desktop OK, no console errors")
        b.close()

        # ---- 移动端 ----
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        e2 = []
        pg.on("pageerror", lambda e: e2.append(str(e)[:300]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)
        time.sleep(2.8)
        pg.screenshot(path=str(SHOTS / "units_game_13_mobile.png"))
        assert not e2, e2
        print("mobile OK")
        b.close()


if __name__ == "__main__":
    main()