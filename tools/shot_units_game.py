#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 自检 + 截图：TACTICAL GRID // UNITS v3.9。

覆盖（2026-12-24 新要求）：
  1) 战争迷雾：未探索（全黑）/ 已探索（压暗记忆）/ 可见 三态；地形/物件/建筑/动画/降落伞着色器 aShade；
     小地图叠雾；拆除后留下「已探索」记忆区
  2) 地图生成器：🗺 新地图（随机 seed → 新地形）+ n 出生点（2/3/4/6，最远点采样分散全图）
     + 每个出生点空投基地集装箱；导出 JSON / 导入 JSON（文件选择器 & API，含 seed-only / terrain 全量 / 非法校验）
  3) 集装箱落地不自动展开：选中后按 D（或点浮动按钮）展开；开局无 3D 打印厂（玩家自建）
  4) 血条：集装箱细（3px）、建筑粗（6px）、受损 40% 变橙/红；STATE 切换同步 HP
  5) v3.7：三座全新能源建筑（核聚变发电站 4×4 HP2200 / 约束环装置 2×2 HP900 / 反物质发电站 4×4 HP2600）
     从 BUILD 面板出现 → 落位 → HP/血条上限 → 视野扩大（战争迷雾）→ 截图
  6) v3.8：三只能源「折叠集装箱」（fusion/ring/antimatter_container）→ 落位仍为集装箱不自动展开 → 选中按 D → 展开成对应建筑（HP 1000/500/1100 → 2200/900/2600）
  7) v3.9：去掉「选中格子」（hoverBox 恒隐藏）/ 集装箱归「载具·单位」页签（建筑栏只 5 座建筑；统计 BUILDINGS 不含单位、新增 UNITS 行）
  8) v3.9.1：修正归类——折叠集装箱 = 建筑（建筑页签 10 项、计入 BUILDINGS），载具页签只列运输车（由打印厂制造，不可购买）
     / 3D 打印厂选中后按 T（或浮动按钮）→ 逐层打印运输车（print 帧序列）→ 完成在旁边空地生成 transport 单位（1×1，HP320）
产物：shots/units_game_*.png
"""
import os
import sys
import time
import json
import tempfile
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
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && window.__MAPGEN"

FOG_JS = """(() => { const s = window.__FOG.state; let u = 0, e = 0, v = 0; for (let i = 0; i < s.length; i++) { if (s[i] === 0) u++; else if (s[i] === 1) e++; else v++; } return [u, e, v]; })()"""


def wait_until(pg, expr, timeout=20.0, step=0.25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(expr):
            return True
        time.sleep(step)
    raise AssertionError("timeout waiting for: " + expr)


def wait_landed(pg, timeout=25.0):
    wait_until(pg, "(() => { const b = window.__UNITS.buildings(); return b.length > 0 && b.every(x => !x.air); })()", timeout)


def pick_spot(pg, type_, near_c, near_r):
    """在基地附近找一个可建位置（返回 [c, r]）"""
    return pg.evaluate("""([t, bc, br]) => {
        const T = window.__TACTICAL; let best = null, bd = 1e9;
        for (let r = Math.max(0, br - 16); r < Math.min(192, br + 16); r++) for (let c = Math.max(0, bc - 16); c < Math.min(256, bc + 16); c++) {
            if (!T.canPlaceAt(t, c, r).ok) continue;
            const d = (c - bc) * (c - bc) + (r - br) * (r - br);
            if (d < bd) { bd = d; best = [c, r]; }
        }
        return best;
    }""", [type_, near_c, near_r])


def point_on_building(pg, uid):
    """在建筑屏幕包围盒内找一个能真正命中该建筑（pickBuildingAt）的像素点（v3.8 精灵对位修正后 cy+0.16h 可能落在脚下空地）"""
    return pg.evaluate("""(uid) => { const b = window.__TACTICAL.buildings.find(q => q.uid === uid); if (!b) return null;
        const s = window.__BUILDINGS.screenOf(b);
        for (let fy = 0.30; fy <= 0.86; fy += 0.04) for (let fx = 0.34; fx <= 0.66; fx += 0.04) {
            const x = s.x + s.w * fx, y = s.y + s.h * fy;
            if (x < 6 || y < 6 || x > window.innerWidth - 6 || y > window.innerHeight - 6) continue;   // v3.11：跳过视口外 / 被 HUD 盖住的点
            const el = document.elementFromPoint(x, y); if (!el || el.tagName !== 'CANVAS' || !el.parentElement || el.parentElement.id !== 'viewport') continue;
            const h = window.__TACTICAL.pickBuildingAt(x, y);
            if (h && h.uid === uid) return [x, y];
        }
        return null; }""", uid)


def window_print_ok(pg):
    return pg.evaluate("!!(window.__PRINT && window.__PRINT.roster().length === 7 && window.__PRINT.atlasReady())")


def center_on(pg, uid, wait=0.3):
    """把镜头中心平移到某建筑（模拟小地图平移），避免建筑落在视口之外导致真实点击落空"""
    pg.evaluate("""(uid) => { const b = window.__TACTICAL.buildings.find(q => q.uid === uid); if (!b) return;
        const sz = window.__TACTICAL.BUILD_TYPES[b.type].size;
        window.__TACTICAL.panTarget.set(b.col + sz[0] / 2 - 128, 0, b.row + sz[1] / 2 - 96);
        window.__TACTICAL.updateCamera(); }""", uid)
    time.sleep(wait)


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
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:400]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)

        # ---------- 0) 初始状态：2 出生点空投，开局无 3D 打印厂 ----------
        info = pg.evaluate("""() => ({
            units: window.__UNITS.types, buildButtons: [...document.querySelectorAll('#build-grid .build-item')].map(e => e.dataset.type),
            vehicleButtons: [...document.querySelectorAll('#vehicle-grid .build-item')].map(e => e.dataset.type || ('tank:' + e.dataset.unit)),
            nBuild: document.getElementById('ra-n-build').textContent, nVeh: document.getElementById('ra-n-vehicle').textContent,
            unitsRow: (document.getElementById('ro-units') || {}).textContent, bldRow: (document.getElementById('ro-buildings') || {}).textContent,
            unitTypes: window.__UNITS.unitTypes, printSeq: window.__UNITS.printSeq(),
            spawns: (window.__TACTICAL.MAP.spawns || []).length, players: window.__MAPGEN.players, seed: window.__MAPGEN.seed,
            b: window.__UNITS.buildings(), fog: """ + FOG_JS + """,
            air: window.__UNITS.air().length, ver: window.__UNITS.version,
        })""")
        print("init:", json.dumps({k: info[k] for k in ("units", "buildButtons", "vehicleButtons", "nBuild", "nVeh", "unitsRow", "bldRow", "unitTypes", "spawns", "players", "seed", "air", "ver")}, ensure_ascii=False))
        # v3.9.1：建筑页签 = 5 座建筑 + 5 种折叠集装箱（集装箱是建筑）；v3.10：载具页签 = 运输车 + 7 台已设计载具
        assert info["buildButtons"] == ["construction_yard", "printer_factory", "fusion_plant", "confinement_ring", "antimatter_plant", "yard_container", "printer_container", "fusion_container", "ring_container", "antimatter_container"], info["buildButtons"]
        assert info["vehicleButtons"] == ["transport", "tank:p130", "tank:t100", "tank:lancex", "tank:a7", "tank:p79", "tank:t09", "tank:490m"], info["vehicleButtons"]
        assert info["nBuild"] == "10" and info["nVeh"] == "8", (info["nBuild"], info["nVeh"])
        assert info["printSeq"] and info["printSeq"]["frames"] == 82 and info["printSeq"]["fps"] == 18, info["printSeq"]
        assert info["unitTypes"] == ["transport"], info["unitTypes"]          # v3.9.1：只有运输车是单位（载具），集装箱归建筑
        assert info["spawns"] == 2 and info["players"] == 2, info
        assert info["ver"].startswith("3.11"), info["ver"]
        assert window_print_ok(pg), "window.__PRINT missing" 
        # 载具页签只有运输车：默认说明写运输车来源；点它只显示说明、不进入放置模式
        pg.click('#ra-tabs .ra-tab[data-tab="vehicle"]'); time.sleep(0.3)
        vdesc = pg.evaluate("({desc: window.__RA.desc(), items: [...document.querySelectorAll('#vehicle-grid .build-item')].map(e => (e.dataset.type || e.dataset.unit) + '|' + e.textContent)})")
        print("vehicle tab:", json.dumps(vdesc, ensure_ascii=False)[:400])
        assert len(vdesc["items"]) == 8 and vdesc["items"][0].startswith("transport|运输车") and "打印" in vdesc["desc"]["b"], vdesc
        pg.click('#vehicle-grid .build-item[data-type="transport"]'); time.sleep(0.25)
        vd2 = pg.evaluate("({desc: window.__RA.desc(), m: window.__TACTICAL.buildMode || null, st: document.getElementById('ro-status').textContent})")
        print("vehicle item clicked:", json.dumps(vd2, ensure_ascii=False))
        assert "运输车" in vd2["desc"]["t"] and vd2["m"] is None and "BLUEPRINT" not in vd2["st"], vd2
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        assert len(info["b"]) == 2 and sorted(x["accent"] for x in info["b"]) == ["blue", "red"], info["b"]
        assert all(x["type"] == "yard_container" for x in info["b"]), info["b"]          # 开局没有 3D 打印厂 / 建造场

        # 重开 -> 抓空投中（带伞下落）
        pg.evaluate("window.__MAPGEN.startGame({players: 2})")
        time.sleep(0.75)
        air0 = pg.evaluate("({air: window.__UNITS.air().length, b: window.__UNITS.buildings().map(x => x.type + (x.air ? '~' : ''))})")
        print("airdrop in progress:", air0)
        assert air0["air"] >= 1, air0
        pg.screenshot(path=str(SHOTS / "units_game_01_airdrop_2p.png"))

        wait_landed(pg)
        time.sleep(0.5)
        st = pg.evaluate("""() => ({ b: window.__UNITS.buildings(), fog: """ + FOG_JS + """, air: window.__UNITS.air().length,
            status: (document.getElementById('ro-status') || {}).textContent })""")
        print("landed:", json.dumps(st, ensure_ascii=False))
        assert len(st["b"]) == 2 and all(x["type"] == "yard_container" and not x["unfolding"] for x in st["b"]), st["b"]
        assert st["fog"][0] > 45000 and st["fog"][1] == 0 and 60 < st["fog"][2] < 500, st["fog"]   # 未探索 / 已探索(0) / 可见
        # v3.9.1：折叠集装箱是建筑 → 开局 2 座建筑（共 32 格）/ 0 辆车
        stats0 = pg.evaluate("({b: document.getElementById('ro-buildings').textContent, u: document.getElementById('ro-units').textContent, un: window.__UNITS.units().length})")
        print("landed stats:", stats0)
        assert stats0["b"].startswith("2 · 32 CELLS") and stats0["u"] == "0 车" and stats0["un"] == 0, stats0
        pg.screenshot(path=str(SHOTS / "units_game_02_landed_fog.png"))
        pg.screenshot(path=str(SHOTS / "units_game_04_minimap_fog.png"), clip={"x": 1222, "y": 44, "width": 204, "height": 170})

        # ---------- 1) 选中集装箱 → 按 D 展开 ----------
        blue = [x for x in st["b"] if x["accent"] == "blue"][0]
        pos = pg.evaluate("""(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); return { x: s.cx, y: s.cy + s.h * 0.10, box: [s.cx - 70, s.cy - s.h * 0.5 - 8, 140, 56] }; }""", blue["uid"])
        bar_box_container = pos["box"]
        pg.mouse.click(pos["x"], pos["y"])
        time.sleep(0.4)
        sel = pg.evaluate("({sel: window.__BUILDINGS.selectedUid, btn: document.getElementById('unfold-btn').style.display, status: document.getElementById('ro-status').textContent})")
        print("selected:", sel)
        assert sel["sel"] == blue["uid"] and sel["btn"] == "block" and "D 展开" in sel["status"] and sel["status"].startswith("BUILDING · "), sel
        pg.screenshot(path=str(SHOTS / "units_game_03_selected_container.png"))
        zoom_crop(SHOTS / "units_game_02_landed_fog.png", bar_box_container, str(SHOTS / "units_game_05_hpbar_container_zoom.png"))

        pg.keyboard.press("d")
        time.sleep(0.5)
        u1 = pg.evaluate("window.__UNITS.buildings()")
        print("after D:", [(x["type"], x["unfolding"]) for x in u1])
        assert any(x["uid"] == blue["uid"] and x["unfolding"] for x in u1), u1
        pg.screenshot(path=str(SHOTS / "units_game_06_unfolding_a.png"))
        time.sleep(0.8)
        pg.screenshot(path=str(SHOTS / "units_game_07_unfolding_b.png"))
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'construction_yard' && x.col === %d && x.row === %d)" % (blue["col"], blue["row"]), 20)
        time.sleep(0.5)
        u2 = pg.evaluate("({b: window.__UNITS.buildings(), fog: " + FOG_JS + "})")
        print("after unfold:", json.dumps(u2, ensure_ascii=False))
        yard = [x for x in u2["b"] if x["type"] == "construction_yard"][0]
        assert yard["hp"] == 2000 and yard["maxHp"] == 2000 and yard["unfolded"] == 1, yard
        assert u2["fog"][2] > st["fog"][2] + 60, (u2["fog"], st["fog"])            # 建造场视野更大 → 可见区扩大
        pg.screenshot(path=str(SHOTS / "units_game_08_yard_built.png"))
        ypos = pg.evaluate("""(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); return [s.cx - 80, s.cy - s.h * 0.5 - 6, 160, 56]; }""", yard["uid"])
        zoom_crop(SHOTS / "units_game_08_yard_built.png", ypos, str(SHOTS / "units_game_09_hpbar_building_zoom.png"))

        # 血条粗细对比拼图（集装箱 3px vs 建筑 6px，×3 放大）
        c1 = Image.open(SHOTS / "units_game_05_hpbar_container_zoom.png"); c2 = Image.open(SHOTS / "units_game_09_hpbar_building_zoom.png")
        cmp_im = Image.new("RGB", (max(c1.width, c2.width), c1.height + c2.height + 6), (4, 16, 22))
        cmp_im.paste(c1, (0, 0)); cmp_im.paste(c2, (0, c1.height + 6)); cmp_im.save(SHOTS / "units_game_10_hpbar_compare.png")

        # ---------- 2) STATE ↔ HP 同步：x 切受损 → 40% 橙红条 ----------
        pg.evaluate("(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); window.__yc = [s.cx, s.cy + s.h * 0.18]; }", yard["uid"])
        cc = pg.evaluate("window.__yc"); pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)
        pg.keyboard.press("x"); time.sleep(0.5)
        dmg = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'construction_yard')")
        print("damaged:", dmg["state"], dmg["hp"], "/", dmg["maxHp"])
        assert dmg["state"] == "damaged" and dmg["hp"] == 800, dmg
        pg.screenshot(path=str(SHOTS / "units_game_11_damaged_bar.png"))
        pg.keyboard.press("x"); time.sleep(0.4)
        ok = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'construction_yard')")
        assert ok["state"] == "intact" and ok["hp"] == 2000, ok

        # ---------- 3) 玩家自建 3D 打印厂（BUILD 面板 → 点击地图） ----------
        pg.click('#build-grid .build-item[data-type="printer_factory"]')
        time.sleep(0.3)
        spot = pick_spot(pg, "printer_factory", yard["col"] + 4, yard["row"])
        print("printer spot:", spot)
        sxy = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", [spot[0], spot[1]])
        pg.mouse.click(sxy["x"], sxy["y"])
        time.sleep(0.6)
        pr = pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_factory')")
        print("printer built:", pr)
        assert len(pr) == 1 and pr[0]["hp"] == 1200 and pr[0]["maxHp"] == 1200, pr
        pg.evaluate("window.__TACTICAL.cancelBuildMode && window.__TACTICAL.cancelBuildMode()")
        time.sleep(0.3)
        pg.screenshot(path=str(SHOTS / "units_game_12_printer_built.png"))

        # ---------- 4) 战争迷雾「已探索」记忆：放置蓝方打印厂箱 → 拆除 → 露出压暗记忆区 ----------
        # 选一个在建造场视野外（切比雪夫距离 10~12 格）、但自身视野能照到新格子的合法位置
        pc_site = pg.evaluate("""([bc, br]) => { const T = window.__TACTICAL; let best = null, bd = 1e9;
            for (let r = Math.max(0, br - 14); r < Math.min(192, br + 14); r++) for (let c = Math.max(0, bc - 14); c < Math.min(256, bc + 14); c++) {
                const dc = Math.abs(c - bc), dr = Math.abs(r - br), cd = Math.max(dc, dr);
                if (cd < 10 || cd > 12) continue;
                if (!T.canPlaceAt('printer_container', c, r).ok) continue;
                const d = dc * dc + dr * dr; if (d < bd) { bd = d; best = [c, r]; }
            } return best; }""", [yard["col"], yard["row"]])
        print("memory container site:", pc_site)
        mem = pg.evaluate("""([c, r]) => { const T = window.__TACTICAL;
            const b = T.placeBuilding('printer_container', c, r, 'intact', 'blue');
            if (!b) return null;
            const s1 = (() => { const s = window.__FOG.state; let e = 0, v = 0; for (const x of s) { if (x === 1) e++; else if (x === 2) v++; } return [e, v]; })();
            T.removeBuilding(b.uid);
            const s2 = (() => { const s = window.__FOG.state; let e = 0, v = 0; for (const x of s) { if (x === 1) e++; else if (x === 2) v++; } return [e, v]; })();
            return { s1, s2 };
        }""", [pc_site[0], pc_site[1]])
        print("fog memory (before/after remove):", mem)
        assert mem and mem["s1"][1] > 0 and mem["s2"][0] >= 20 and mem["s2"][1] < mem["s1"][1], mem
        time.sleep(0.6)
        pg.screenshot(path=str(SHOTS / "units_game_13_fog_explored_memory.png"))

        # ---------- 5) 地图生成器：4 出生点新地图 ----------
        pg.select_option("#ac-players", "4")
        seedA = pg.evaluate("window.__MAPGEN.seed")
        matA = pg.evaluate("(() => { let s = 0; for (const v of window.__TACTICAL.MAP.mat) s += v; return s; })()")
        pg.click("#ac-map")
        wait_until(pg, "window.__UNITS.buildings().length === 4", 20, 0.3)
        nm = pg.evaluate("""() => ({ seed: window.__MAPGEN.seed, spawns: window.__TACTICAL.MAP.spawns,
            matSum: (() => { let s = 0; for (const v of window.__TACTICAL.MAP.mat) s += v; return s; })(),
            b: window.__UNITS.buildings().map(x => ({ a: x.accent, t: x.type, col: x.col, row: x.row, air: x.air })),
            fog: """ + FOG_JS + """, scr: window.__BUILDINGS.tileToScreen(window.__TACTICAL.MAP.spawns[0].col + 2, window.__TACTICAL.MAP.spawns[0].row + 2) })""")
        print("new map 4P:", json.dumps({k: nm[k] for k in ("seed", "spawns", "matSum", "b", "fog", "scr")}, ensure_ascii=False))
        assert nm["seed"] != seedA and nm["matSum"] != matA, (nm["seed"], seedA)
        assert len(nm["spawns"]) == 4 and sorted(x["a"] for x in nm["b"]) == ["blue", "red", "red", "red"], nm["b"]
        assert all(x["t"] == "yard_container" for x in nm["b"]), nm["b"]
        assert nm["fog"][0] > 45000 and nm["fog"][1] == 0 and 60 < nm["fog"][2] < 500, nm["fog"]
        assert abs(nm["scr"]["x"] - 710) < 260 and abs(nm["scr"]["y"] - 415) < 220, nm["scr"]   # 相机聚焦玩家出生点
        wait_landed(pg)
        time.sleep(0.6)
        pg.screenshot(path=str(SHOTS / "units_game_14_newmap_4p.png"))
        pg.screenshot(path=str(SHOTS / "units_game_15_minimap_4p.png"), clip={"x": 1222, "y": 44, "width": 204, "height": 170})

        # ---------- 6) 导出 → 再生成别的地图 → 导入恢复（terrain 全量 + seed-only + 非法） ----------
        exp = pg.evaluate("window.__MAPGEN.exportMapJson()")
        exp_txt = json.dumps(exp)
        print("export:", len(exp_txt), "bytes; terrain keys", list(exp["terrain"].keys()), "objects", len(exp["objects"]))
        pg.click("#ac-export"); time.sleep(0.4)
        assert "MAP EXPORTED" in pg.evaluate("document.getElementById('ro-status').textContent"), "export status"
        pg.click("#ac-map")
        wait_until(pg, "window.__MAPGEN.seed !== %d && window.__UNITS.buildings().length === 4" % nm["seed"], 20, 0.3)
        matB = pg.evaluate("(() => { let s = 0; for (const v of window.__TACTICAL.MAP.mat) s += v; return s; })()")
        assert matB != nm["matSum"], "second new map should differ"

        # 6a) 通过「⬆ 导入」文件选择器导入（真实 UI 路径）
        tmp = Path(tempfile.gettempdir()) / "tactical_grid_map_test.json"
        tmp.write_text(exp_txt, encoding="utf-8")
        pg.set_input_files("#ac-file", str(tmp))
        wait_until(pg, "document.getElementById('ro-status').textContent.includes('MAP IMPORTED')", 15, 0.25)
        im = pg.evaluate("""() => ({ seed: window.__MAPGEN.seed, matSum: (() => { let s = 0; for (const v of window.__TACTICAL.MAP.mat) s += v; return s; })(),
            spawns: window.__TACTICAL.MAP.spawns, b: window.__UNITS.buildings().map(x => [x.accent, x.col, x.row]), status: document.getElementById('ro-status').textContent })""")
        print("import via file:", json.dumps(im, ensure_ascii=False))
        assert im["matSum"] == nm["matSum"] and im["seed"] == nm["seed"], (im["matSum"], nm["matSum"])
        assert im["spawns"] == nm["spawns"] and sorted(x[0] for x in im["b"]) == ["blue", "red", "red", "red"], im["b"]
        wait_landed(pg)
        time.sleep(0.6)
        pg.screenshot(path=str(SHOTS / "units_game_16_imported.png"))

        # 6b) seed-only 导入（重新生成同 seed 地形） + 3 人出生点
        so = pg.evaluate("(seed) => { const r = window.__MAPGEN.importMapJson({ seed: seed, players: 3 }); return { seed: r.seed, placed: r.placed, nsp: (r.spawns || []).length, acc: window.__UNITS.buildings().map(x => x.accent) }; }", nm["seed"])
        print("seed-only import:", so)
        assert so["seed"] == nm["seed"] and so["placed"] == 3 and so["nsp"] == 3 and so["acc"].count("red") == 2, so
        bad = pg.evaluate("""() => { try { window.__MAPGEN.importMapJson({ foo: 1 }); return 'no-throw'; } catch (e) { return 'threw'; } }""")
        assert bad == "threw", bad
        bad2 = pg.evaluate("""() => { try { window.__MAPGEN.importMapJson({ terrain: { mat: 'AAAA' } }); return 'no-throw'; } catch (e) { return 'threw'; } }""")
        assert bad2 == "threw", bad2

        # ---------- 7) 落地不自展开：+ 放置集装箱 → 等 4.2s 仍是集装箱 → 选中按 D → 升级 ----------
        pg.evaluate("window.__MAPGEN.startGame({ players: 2 })")
        wait_landed(pg)
        n0 = pg.evaluate("window.__UNITS.buildings().length")
        pg.click("#ac-place")
        wait_until(pg, "window.__UNITS.buildings().length === %d" % (n0 + 2), 12, 0.25)
        wait_landed(pg)
        time.sleep(4.2)   # 远超旧版「落地 0.45s 自动展开」窗口
        pair = pg.evaluate("window.__UNITS.buildings().map(x => ({ t: x.type, u: x.unfolding, air: x.air }))")
        print("pair after 4.2s:", pair)
        assert pair.count({"t": "yard_container", "u": False, "air": False}) == 3 and pair.count({"t": "printer_container", "u": False, "air": False}) == 1 and len(pair) == 4, pair   # 仍为集装箱，未自动展开
        pc = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'printer_container' && !x.air)")
        # 选中（真实点击）并按 D
        pg.evaluate("(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); window.__pcC = [s.cx, s.cy + s.h * 0.12, B.col, B.row, B.uid]; }", pc["uid"])
        cc = pg.evaluate("window.__pcC"); pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)
        pg.keyboard.press("d")
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'printer_factory' && x.col === %d && x.row === %d)" % (pc["col"], pc["row"]), 20)
        time.sleep(0.5)
        fin = pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_factory').map(x => [x.hp, x.maxHp, x.unfolded])")
        print("printer_container --D--> printer_factory:", fin)
        assert fin and fin[0][0] == 1200 and fin[0][2] == 1, fin
        pg.screenshot(path=str(SHOTS / "units_game_17_pair_after_D.png"))

        # ---------- 8) 重开（RESET）= 回出生点空投，不再预置打印厂 ----------
        pg.evaluate("document.getElementById('btn-reset').click()")
        wait_until(pg, "window.__UNITS.buildings().length === 2", 10, 0.25)
        rs = pg.evaluate("window.__UNITS.buildings().map(x => x.type)")
        assert rs == ["yard_container", "yard_container"], rs
        wait_landed(pg)

        # ---------- 9) v3.7：三座全新能源建筑（BUILD 面板 → 落位 → HP / 视野 / 粗血条） ----------
        EN = [("fusion_plant", 2200, 4, "核聚变发电站"), ("confinement_ring", 900, 2, "约束环装置"), ("antimatter_plant", 2600, 4, "反物质发电站")]
        base = pg.evaluate("window.__UNITS.buildings().find(x => x.accent === 'blue')")
        bc, br = base["col"] + 2, base["row"] + 2
        f0 = pg.evaluate("(() => { const s = window.__FOG.state; let v = 0; for (const x of s) if (x === 2) v++; return v; })()")
        for (tp, hp, cells, zh) in EN:
            pg.click('#build-grid .build-item[data-type="%s"]' % tp); time.sleep(0.35)
            bm = pg.evaluate("({st: document.getElementById('ro-status').textContent, desc: window.__RA.desc()})")
            print("panel ->", tp, bm)
            assert ("BLUEPRINT" in bm["st"]) and (zh in bm["st"]), bm
            # 点击地图落位（真实 UI 路径）：选最近的可建格 → tileToScreen → 鼠标点击
            spot = pick_spot(pg, tp, bc, br)
            assert spot, tp
            sxy = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", [spot[0], spot[1]])
            pg.mouse.click(sxy["x"], sxy["y"]); time.sleep(0.65)
            bl = pg.evaluate("(t) => window.__UNITS.buildings().filter(x => x.type === t)", tp)
            if not bl:   # 该格点被面板遮挡/不在视口等情况：退回 API 落位（同一 placeBuilding 入口）
                pg.evaluate("([t, c, r]) => window.__TACTICAL.placeBuilding(t, c, r, 'intact', 'blue')", [tp, spot[0], spot[1]]); time.sleep(0.4)
                bl = pg.evaluate("(t) => window.__UNITS.buildings().filter(x => x.type === t)", tp)
            print("energy built:", tp, [(x["col"], x["row"], x["hp"], x["maxHp"], x["unfolding"], x["air"]) for x in bl])
            assert len(bl) == 1 and bl[0]["hp"] == hp and bl[0]["maxHp"] == hp and bl[0]["unfolding"] is False and bl[0]["air"] is False, (tp, bl)
            pg.evaluate("window.__TACTICAL.cancelBuildMode && window.__TACTICAL.cancelBuildMode()"); time.sleep(0.25)
            bc, br = spot[0] + cells, spot[1] + cells
        time.sleep(0.5)
        f1 = pg.evaluate("(() => { const s = window.__FOG.state; let v = 0; for (const x of s) if (x === 2) v++; return v; })()")
        print("energy fog visible:", f0, "->", f1)
        assert f1 > f0 + 30, (f0, f1)                     # 三座能源建筑提供视野 → 可见区扩大
        pg.screenshot(path=str(SHOTS / "units_game_19_energy_three.png"))
        # 反物质发电站特写（3× 放大裁切）+ 能源建筑受损态（x 切换 → 40% 血条）
        ap = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'antimatter_plant')")
        center_on(pg, ap["uid"])
        pg.screenshot(path=str(SHOTS / "units_game_19b_antimatter_center.png"))
        apbox = pg.evaluate("""(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); return [s.cx - 150, s.cy - s.h * 0.55, 300, 220]; }""", ap["uid"])
        zoom_crop(SHOTS / "units_game_19b_antimatter_center.png", apbox, str(SHOTS / "units_game_20_energy_zoom.png"), 2)
        cc = point_on_building(pg, ap["uid"]); assert cc, "antimatter plant not clickable"
        pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)
        assert pg.evaluate("window.__BUILDINGS.selectedUid") == ap["uid"], "antimatter plant not selected"
        pg.keyboard.press("x"); time.sleep(0.5)
        apd = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'antimatter_plant')")
        print("antimatter damaged:", apd["state"], apd["hp"], "/", apd["maxHp"])
        assert apd["state"] == "damaged" and apd["hp"] == 1040, apd
        pg.screenshot(path=str(SHOTS / "units_game_21_energy_damaged.png"))
        pg.keyboard.press("x"); time.sleep(0.4)

        # ---------- 10) v3.8：三只能源「折叠集装箱」→ 选中按 D → 展开成对应能源建筑 ----------
        CV = [("fusion_container", "fusion_plant", 1000, 2200, 4, "聚变"),
              ("ring_container", "confinement_ring", 500, 900, 2, "约束"),
              ("antimatter_container", "antimatter_plant", 1100, 2600, 4, "反物质")]
        base = pg.evaluate("window.__UNITS.buildings().find(x => x.accent === 'blue')")
        bc, br = base["col"] + 2, base["row"] + 2
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.3)        # v3.9.1：折叠集装箱在「建筑」页签
        for (ct, bt, chp, bhp, cells, zh) in CV:
            pg.click('#build-grid .build-item[data-type="%s"]' % ct); time.sleep(0.35)
            bm = pg.evaluate("({st: document.getElementById('ro-status').textContent, desc: window.__RA.desc()})")
            assert "BLUEPRINT" in bm["st"] and zh in (bm["st"] + json.dumps(bm["desc"], ensure_ascii=False)), (ct, bm)
            spot = pick_spot(pg, ct, bc, br)
            assert spot, ct
            sxy = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", [spot[0], spot[1]])
            pg.mouse.click(sxy["x"], sxy["y"]); time.sleep(0.65)
            bl = pg.evaluate("(t) => window.__UNITS.buildings().filter(x => x.type === t)", ct)
            if not bl:
                pg.evaluate("([t, c, r]) => window.__TACTICAL.placeBuilding(t, c, r, 'intact', 'blue')", [ct, spot[0], spot[1]]); time.sleep(0.45)
                bl = pg.evaluate("(t) => window.__UNITS.buildings().filter(x => x.type === t)", ct)
            pg.evaluate("window.__TACTICAL.cancelBuildMode && window.__TACTICAL.cancelBuildMode()"); time.sleep(0.25)
            print("container built:", ct, [(x["col"], x["row"], x["hp"], x["maxHp"], x["unfolding"], x["air"]) for x in bl])
            assert len(bl) == 1 and bl[0]["hp"] == chp and bl[0]["maxHp"] == chp and bl[0]["unfolding"] is False, (ct, bl)
            time.sleep(3.2)   # 不自动展开（v3.6 规则）
            still = pg.evaluate("(u) => { const b = window.__UNITS.buildings().find(x => x.uid === u); return b && {t: b.type, u: b.unfolding, hp: b.hp}; }", bl[0]["uid"])
            assert still and still["t"] == ct and still["u"] is False, (ct, still)
            if ct == "fusion_container":
                pg.screenshot(path=str(SHOTS / "units_game_22_energy_containers.png"))
            # 选中（真实点击）→ 按 D → 展开中 → 变建筑
            center_on(pg, bl[0]["uid"])
            cc = point_on_building(pg, bl[0]["uid"]); assert cc, ("container not clickable", ct)
            pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)
            selc = pg.evaluate("({sel: window.__BUILDINGS.selectedUid, btn: document.getElementById('unfold-btn').style.display})")
            assert selc["sel"] == bl[0]["uid"] and selc["btn"] == "block", (ct, selc)
            pg.keyboard.press("d")
            time.sleep(1.15)
            mid = pg.evaluate("(u) => { const b = window.__UNITS.buildings().find(x => x.uid === u); return b && {t: b.type, u: b.unfolding}; }", bl[0]["uid"])
            print("  unfolding mid:", ct, mid)
            assert mid and mid["t"] == ct and mid["u"] is True, (ct, mid)
            if ct == "antimatter_container":
                pg.screenshot(path=str(SHOTS / "units_game_23_energy_unfolding.png"))
            wait_until(pg, "window.__UNITS.buildings().some(x => x.type === '%s' && x.col === %d && x.row === %d && !x.unfolding)" % (bt, spot[0], spot[1]), 25)
            time.sleep(0.5)
            fin = pg.evaluate("([t, c, r]) => window.__UNITS.buildings().filter(x => x.type === t && x.col === c && x.row === r).map(x => [x.hp, x.maxHp, x.unfolded])", [bt, spot[0], spot[1]])
            print("  ", ct, "--D-->", bt, fin)
            assert fin and fin[0][0] == bhp and fin[0][1] == bhp and fin[0][2] == 1, (ct, fin)
            bc, br = spot[0] + cells, spot[1] + cells
        pg.screenshot(path=str(SHOTS / "units_game_24_energy_all_built.png"))

        # ---------- 11) v3.9：无格子高亮 / 打印厂逐层打印运输车 ----------
        # 11a) 「选中格子」已去掉：鼠标划过地面 / 点击空地，hoverBox 恒隐藏
        pg.evaluate("window.__TACTICAL.cancelBuildMode && window.__TACTICAL.cancelBuildMode()")
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        sp0 = pick_spot(pg, "transport", base["col"] + 6, base["row"] + 8) or [base["col"] + 6, base["row"] + 8]
        hx = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", [sp0[0], sp0[1]])
        pg.mouse.move(hx["x"], hx["y"]); time.sleep(0.25)
        pg.mouse.click(hx["x"], hx["y"]); time.sleep(0.3)
        hb = pg.evaluate("({vis: window.__TACTICAL.hoverBox ? window.__TACTICAL.hoverBox.visible : null, sel: window.__BUILDINGS.selectedUid, phase: window.__TACTICAL.phase ? window.__TACTICAL.phase() : null})")
        print("hoverBox after hover/click on ground:", hb)
        assert hb["vis"] is False, hb

        # 11b) 放置 3D 打印厂（建筑栏）→ 选中 → 状态提示 T / 打印按钮出现
        pg.click('#build-grid .build-item[data-type="printer_factory"]'); time.sleep(0.3)
        # 选一个落在视口中部（便于截图/看打印动画）且尽量靠近基地的合法位置
        spotp = pg.evaluate("""([bc, br]) => { const T = window.__TACTICAL; let best = null, bd = 1e9;
            for (let r = Math.max(0, br - 9); r < Math.min(192, br + 10); r++) for (let c = Math.max(0, bc - 9); c < Math.min(256, bc + 10); c++) {
                if (!T.canPlaceAt('printer_factory', c, r).ok) continue;
                const s = window.__BUILDINGS.tileToScreen(c + 1, r + 1);
                if (s.x < 430 || s.x > 960 || s.y < 250 || s.y > 560) continue;
                const d = (c - bc) * (c - bc) + (r - br) * (r - br);
                if (d < bd) { bd = d; best = [c, r]; }
            } return best; }""", [base["col"], base["row"]]) or pick_spot(pg, "printer_factory", base["col"] + 4, base["row"] + 2)
        assert spotp, "no spot for printer"
        print("printer spot (v3.9):", spotp)
        sxy = pg.evaluate("([c, r]) => window.__BUILDINGS.tileToScreen(c, r)", [spotp[0], spotp[1]])
        pg.mouse.click(sxy["x"], sxy["y"]); time.sleep(0.6)
        pg.evaluate("window.__TACTICAL.cancelBuildMode && window.__TACTICAL.cancelBuildMode()"); time.sleep(0.25)
        pf = pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_factory' && !x.air && !x.unfolding)")
        if not pf:
            pg.evaluate("([c, r]) => window.__TACTICAL.placeBuilding('printer_factory', c, r, 'intact', 'blue')", [spotp[0], spotp[1]]); time.sleep(0.4)
            pf = pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_factory')")
        assert pf and pf[-1]["hp"] == 1200, pf
        pf = pf[-1]
        center_on(pg, pf["uid"])                                       # v3.11：打印厂 3×3 更大，随机落点可能贴边 → 先居中再点
        cc = point_on_building(pg, pf["uid"])
        if not cc:
            pg.evaluate("window.__TACTICAL.setZoom && window.__TACTICAL.setZoom(9)"); time.sleep(0.5)
            cc = point_on_building(pg, pf["uid"])
        assert cc, "printer not clickable"
        pg.mouse.click(cc[0], cc[1]); time.sleep(0.4)
        selp = pg.evaluate("({sel: window.__BUILDINGS.selectedUid, status: document.getElementById('ro-status').textContent, pbtn: document.getElementById('print-btn').style.display, pbtnTxt: document.getElementById('print-btn').textContent})")
        print("printer selected:", selp)
        assert selp["sel"] == pf["uid"] and selp["status"].startswith("BUILDING · ") and "T 打印运输车" in selp["status"] and selp["pbtn"] == "block", selp
        pg.screenshot(path=str(SHOTS / "units_game_25_printer_selected.png"))

        # 11c) 按 T → 逐层打印动画（ANIM 层 seq = 'print'）→ 定帧截图 → 放开时钟自然播完 → 生成运输车
        #      用游戏自带时钟冻结（__UNITS.hold）定帧：软件渲染下 evaluate 往返有秒级抖动，不能靠 sleep 卡帧
        nt0 = len([u for u in pg.evaluate("window.__UNITS.units()") if u["type"] == "transport"])
        th = pg.evaluate("window.__UNITS.hold(window.__UNITS.holdClock())")      # 冻结当前时刻
        pg.keyboard.press("t"); time.sleep(0.3)
        pr0 = pg.evaluate("({printing: window.__UNITS.printing(), pbtn: document.getElementById('print-btn').textContent, st: document.getElementById('ro-status').textContent})")
        print("print started:", json.dumps(pr0, ensure_ascii=False))
        assert len(pr0["printing"]) == 1 and "PRINTING" in pr0["st"] and "打印中" in pr0["pbtn"], pr0
        # 冻结在 打印开始 + 0.55s（≈第 9 帧）：车体刚起步，打印头/扫描高亮在动
        pg.evaluate("(t) => window.__UNITS.hold(t)", th + 0.55); time.sleep(0.5)
        early = pg.evaluate("(() => { const s = window.__ANIM.snapshot().filter(x => x.type === 'printer_factory'); return s.map(x => ({seq: x.seq, frame: x.frame})); })()")
        print("print early:", early)
        assert early and early[-1]["seq"] == "print" and 4 <= early[-1]["frame"] <= 14, early
        pg.screenshot(path=str(SHOTS / "units_game_26_printing_early.png"))
        # 打印中再按 T 不重复触发
        pg.keyboard.press("t"); time.sleep(0.2)
        assert len(pg.evaluate("window.__UNITS.printing()")) == 1, "double print started"
        # 冻结在 打印开始 + 2.5s（≈第 44 帧，过半）：车体已成型大半、仍在逐层打印
        pg.evaluate("(t) => window.__UNITS.hold(t)", th + 2.5); time.sleep(0.5)
        anim_mid = pg.evaluate("(() => { const s = window.__ANIM.snapshot().filter(x => x.type === 'printer_factory'); return s.map(x => ({seq: x.seq, frame: x.frame})); })()")
        prmid = pg.evaluate("window.__UNITS.printing()")
        print("print mid: anim", anim_mid, "printing", prmid)
        assert anim_mid and anim_mid[-1]["seq"] == "print" and 30 <= anim_mid[-1]["frame"] <= 60 and len(prmid) == 1 and prmid[0]["left"] > 1.5, (anim_mid, prmid)
        pg.screenshot(path=str(SHOTS / "units_game_27_printing_mid.png"))
        # 打印厂局部放大（打印中：压暗扫描网格 + 打印头/横梁 + 逐层成型的运输车）
        pbox = pg.evaluate("""(uid) => { const B = window.__TACTICAL.buildings.find(q => q.uid === uid); const s = window.__BUILDINGS.screenOf(B); return [s.cx - 120, s.cy - s.h * 0.62, 240, 190]; }""", pf["uid"])
        zoom_crop(SHOTS / "units_game_27_printing_mid.png", pbox, str(SHOTS / "units_game_28_printing_zoom.png"), 3)
        zoom_crop(SHOTS / "units_game_26_printing_early.png", pbox, str(SHOTS / "units_game_26b_printing_early_zoom.png"), 3)
        # 放开时钟 → 自然播完 → 运输车出现在打印厂正面空地
        pg.evaluate("window.__UNITS.hold(null)")
        wait_until(pg, "window.__UNITS.units().filter(u => u.type === 'transport').length === %d" % (nt0 + 1), 15, 0.2)
        time.sleep(0.5)
        tr = pg.evaluate("(() => { const t = window.__UNITS.buildings().filter(x => x.type === 'transport'); return {n: t.length, t: t[t.length - 1], status: document.getElementById('ro-status').textContent, printing: window.__UNITS.printing().length, anim: window.__ANIM.snapshot().filter(x => x.type === 'printer_factory').map(x => ({seq: x.seq, frame: x.frame}))}; })()")
        print("truck built:", json.dumps(tr, ensure_ascii=False))
        tk = tr["t"]
        assert tk["hp"] == 320 and tk["maxHp"] == 320 and tk["unit"] is True and tr["printing"] == 0 and "PRINT COMPLETE" in tr["status"] and "运输车下线" in tr["status"], tr
        assert tr["anim"] and tr["anim"][-1]["seq"] is None, tr["anim"]                       # 打完回静态精灵
        assert abs(tk["col"] - pf["col"]) <= 4 and abs(tk["row"] - pf["row"]) <= 4, (tk, pf)   # 停在打印厂旁
        assert (tk["col"] >= pf["col"] + 2) or (tk["row"] >= pf["row"] + 2), (tk, pf)          # v3.9：优先停在正面（不被 2×2 画幅遮住）
        stats1 = pg.evaluate("({b: document.getElementById('ro-buildings').textContent, u: document.getElementById('ro-units').textContent})")
        print("stats after print:", stats1)
        assert stats1["u"] == "1 车" and stats1["b"].split(" · ")[0].isdigit(), stats1     # 运输车计入 VEHICLES，不计入 BUILDINGS
        # 选中运输车（真实点击）→ UNIT · 车辆
        tcc = point_on_building(pg, tk["uid"]); assert tcc, "transport not clickable"
        pg.mouse.click(tcc[0], tcc[1]); time.sleep(0.35)
        sel_t = pg.evaluate("({sel: window.__BUILDINGS.selectedUid, status: document.getElementById('ro-status').textContent})")
        print("transport selected:", sel_t)
        assert sel_t["sel"] == tk["uid"] and sel_t["status"].startswith("VEHICLE · 运输车"), sel_t
        pg.screenshot(path=str(SHOTS / "units_game_29_transport_built.png"))
        # 打印厂 + 运输车同框特写（×2）
        tbox = pg.evaluate("""([uid, tuid]) => { const A = window.__TACTICAL.buildings.find(q => q.uid === uid), B = window.__TACTICAL.buildings.find(q => q.uid === tuid);
            const sa = window.__BUILDINGS.screenOf(A), sb = window.__BUILDINGS.screenOf(B);
            const x0 = Math.min(sa.cx - sa.w * 0.5, sb.cx - sb.w * 0.5), y0 = Math.min(sa.cy - sa.h * 0.6, sb.cy - sb.h * 0.6);
            const x1 = Math.max(sa.cx + sa.w * 0.5, sb.cx + sb.w * 0.5), y1 = Math.max(sa.cy + sa.h * 0.3, sb.cy + sb.h * 0.3);
            return [x0, y0, x1 - x0, y1 - y0]; }""", [pf["uid"], tk["uid"]])
        zoom_crop(SHOTS / "units_game_29_transport_built.png", tbox, str(SHOTS / "units_game_30_printer_truck_zoom.png"), 2)
        # 11d) 再打一辆（第二次）：验证可重复制造 + 占位不重叠
        pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)                                          # 重新选中打印厂
        pg.click("#print-btn"); time.sleep(0.3)                                                # 点浮动按钮（真实 UI 路径）
        assert len(pg.evaluate("window.__UNITS.printing()")) == 1, "button print not started"
        wait_until(pg, "window.__UNITS.units().filter(u => u.type === 'transport').length === %d" % (nt0 + 2), 12, 0.2)
        tr2 = pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'transport').map(x => [x.col, x.row, x.hp])")
        print("two trucks:", tr2)
        assert len(tr2) == 2 and tr2[0][:2] != tr2[1][:2], tr2

        if errs:
            raise SystemExit("console/page errors: " + str(errs[:6]))
        print("desktop OK, no console errors")
        b.close()

        # ---------- 移动端 ----------
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        e2 = []
        pg.on("pageerror", lambda e: e2.append(str(e)[:300]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)
        wait_landed(pg)
        time.sleep(0.8)
        pg.screenshot(path=str(SHOTS / "units_game_18_mobile.png"))
        assert not e2, e2
        print("mobile OK")
        b.close()


if __name__ == "__main__":
    main()