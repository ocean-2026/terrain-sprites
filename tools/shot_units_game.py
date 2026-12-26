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

# v3.12：迷雾子格（1/4 格 = 1024×768）自检 —— 既是「子格计数」，也是「非整格 + 平滑边界」的证据
SUB_JS = """(() => {
  const F = window.__FOG, s = F.sub, t = F.texData, W = F.SUB_W, H = F.SUB_H, N = F.SUB_N;
  if (!F.sub || W !== 1024 || H !== 768 || N !== 786432 || s.length !== N) return { bad: 'shape', W, H, N, len: s ? s.length : -1 };
  let u = 0, e = 0, v = 0;
  for (let i = 0; i < N; i++) { const q = s[i]; if (q === 0) u++; else if (q === 1) e++; else v++; }
  /* 同一整格里 4×4 子格「既有可见又有未探索」→ 证明粒度细于整格 */
  let mixed = 0;
  for (let r = 0; r < 192; r++) for (let c = 0; c < 256; c++) {
    let hv = false, hu = false; const b = c * 4;
    for (let sy = 0; sy < 4 && !(hv && hu); sy++) { const rb = (r * 4 + sy) * 1024 + b; for (let sx = 0; sx < 4; sx++) { const q = s[rb + sx]; if (q === 2) hv = true; else if (q === 0) hu = true; } }
    if (hv && hu) mixed++;
  }
  /* 纹理像素不是三档纯值（0.045→11 / 0.40→102 / 1.0→255，±4 容差）的个数：平滑核 + 双线性插值产生的过渡亮度像素数 */
  let mid = 0, mn = 255, mx = 0;
  for (let i = 0; i < t.length; i += 4) {
    const a = t[i]; if (a < mn) mn = a; if (a > mx) mx = a;
    if (Math.abs(a - 11) > 4 && Math.abs(a - 102) > 4 && Math.abs(a - 255) > 4) mid++;
  }
  return { sub: F.SUB, W, H, N, len: s.length, cnt: [u, e, v], mixed, on: F.on(), smooth: F.smooth,
           tex: !!F.tex, mf: F.tex ? F.tex.magFilter : -1, mid, mn, mx };
})()"""


def sub_fog(pg):
    """读取子格迷雾快照并做 v3.12 结构断言（1024×768 / 线性过滤 / 平滑已启用）。"""
    r = pg.evaluate(SUB_JS)
    assert r.get("bad") != "shape", r
    assert r["sub"] == 4 and r["W"] == 1024 and r["H"] == 768 and r["N"] == 786432 and r["len"] == 786432, r
    assert r["smooth"] is True and r["tex"] is True and r["mf"] == 1006, r      # THREE.LinearFilter
    return r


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
    return pg.evaluate("!!(window.__PRINT && window.__PRINT.roster().length === 9 && window.__PRINT.atlasReady())")


def center_on(pg, uid, wait=0.3):
    """把镜头中心平移到某建筑（模拟小地图平移），避免建筑落在视口之外导致真实点击落空"""
    pg.evaluate("""(uid) => { const b = window.__TACTICAL.buildings.find(q => q.uid === uid); if (!b) return;
        const sz = window.__TACTICAL.BUILD_TYPES[b.type].size;
        window.__TACTICAL.panTarget.set(b.col + sz[0] / 2 - 128, 0, b.row + sz[1] / 2 - 96);
        window.__TACTICAL.updateCamera(); }""", uid)
    time.sleep(wait)


def produce(pg, ctype, freeze=None):
    """v3.11：点建筑页签的生产卡下单 → hurry 跳过计时 → 等集装箱自动出现在建造场旁；返回 (新集装箱 dict, 下单后的 __BUILD.state)"""
    uids = [x["uid"] for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === %r)" % ctype)]
    pg.click('#build-grid .prod-item[data-type="%s"]' % ctype)
    time.sleep(0.3)
    st = pg.evaluate("window.__BUILD.state()")
    pg.evaluate("window.__BUILD.hurry(999)")
    wait_until(pg, "window.__UNITS.buildings().some(x => x.type === %r && !%s.includes(x.uid))" % (ctype, json.dumps(uids)), 15, 0.2)
    time.sleep(0.4)
    bl = [x for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === %r)" % ctype) if x["uid"] not in uids]
    return bl[-1], st


def unfold_click(pg, uid, bt, timeout=25):
    """v3.11：真实点击选中集装箱 → 断言展开按钮出现 → 按 D → 断言进入展开中 → 等展开完成成 bt，返回建筑 dict"""
    center_on(pg, uid)
    cc = point_on_building(pg, uid); assert cc, ("container not clickable", uid)
    pg.mouse.click(cc[0], cc[1]); time.sleep(0.35)
    sel = pg.evaluate("({sel: window.__BUILDINGS.selectedUid, btn: document.getElementById('unfold-btn').style.display, st: document.getElementById('ro-status').textContent})")
    assert sel["sel"] == uid and sel["btn"] == "block" and "D 展开" in sel["st"], sel
    pg.keyboard.press("d"); time.sleep(0.5)
    mid = pg.evaluate("(u) => { const b = window.__UNITS.buildings().find(x => x.uid === u); return b && {t: b.type, u: b.unfolding, col: b.col, row: b.row}; }", uid)
    assert mid and mid["t"] != bt or (mid and mid["u"] is True), mid
    assert mid["u"] is True, mid
    wait_until(pg, "window.__UNITS.buildings().some(x => x.type === %r && x.col === %d && x.row === %d && !x.unfolding)" % (bt, mid["col"], mid["row"]), timeout)
    time.sleep(0.45)
    return pg.evaluate("([t, c, r]) => window.__UNITS.buildings().find(x => x.type === t && x.col === c && x.row === r)", [bt, mid["col"], mid["row"]])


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
            cards: [...document.querySelectorAll('#build-grid .prod-item')].map(e => ({ c: e.dataset.type, prod: e.dataset.prod, name: (e.querySelector('.bi-tx b') || {}).textContent, price: (e.querySelector('.bi-pr') || {}).textContent, cw: (e.querySelector('canvas.bi-ic') || {}).width })),
            vcards: [...document.querySelectorAll('#vehicle-grid .build-item')].map(e => ({ c: e.dataset.type || ('tank:' + e.dataset.unit), price: (e.querySelector('.bi-pr') || {}).textContent, cw: (e.querySelector('canvas.bi-ic') || {}).width })),
            fusionSize: window.__TACTICAL.BUILD_TYPES.fusion_plant.size, fusionKitSize: window.__TACTICAL.BUILD_TYPES.fusion_container.size,
            buildDesc: window.__RA.desc(),
            unitTypes: window.__UNITS.unitTypes, printSeq: window.__UNITS.printSeq(),
            spawns: (window.__TACTICAL.MAP.spawns || []).length, players: window.__MAPGEN.players, seed: window.__MAPGEN.seed,
            b: window.__UNITS.buildings(), fog: """ + FOG_JS + """,
            air: window.__UNITS.air().length, ver: window.__UNITS.version,
        })""")
        print("init:", json.dumps({k: info[k] for k in ("units", "buildButtons", "vehicleButtons", "nBuild", "nVeh", "unitsRow", "bldRow", "unitTypes", "spawns", "players", "seed", "air", "ver")}, ensure_ascii=False))
        # v3.11：建筑页签只 5 张「集装箱生产」卡（不能直接建造建筑）；载具页签 = 运输车 + 7 台载具卡
        assert info["buildButtons"] == ["yard_container", "printer_container", "fusion_container", "ring_container", "antimatter_container"], info["buildButtons"]
        assert not (set(info["buildButtons"]) & {"construction_yard", "printer_factory", "fusion_plant", "confinement_ring", "antimatter_plant"}), info["buildButtons"]
        assert info["vehicleButtons"] == ["transport", "tank:p130", "tank:t100", "tank:lancex", "tank:a7", "tank:p79", "tank:t09", "tank:490m", "tank:c67", "tank:coilgun"], info["vehicleButtons"]
        assert info["nBuild"] == "5" and info["nVeh"] == "10", (info["nBuild"], info["nVeh"])
        # v3.11 卡片改版：大图标（canvas 56px）+ 下方换行小字名（5 张生产卡）+ 下方小字价格（$ — 占位）
        assert [c["name"] for c in info["cards"]] == ["建造场箱", "打印厂箱", "聚变站箱", "约束环箱", "反物质箱"], info["cards"]
        assert [c["prod"] for c in info["cards"]] == ["construction_yard", "printer_factory", "fusion_plant", "confinement_ring", "antimatter_plant"], info["cards"]
        assert all(c["price"] == "$ —" and c["cw"] == 56 for c in info["cards"]), info["cards"]
        assert all(c["price"] == "$ —" and c["cw"] == 56 for c in info["vcards"]), info["vcards"]
        assert "只能造集装箱" in info["buildDesc"]["b"], info["buildDesc"]
        # v3.11：聚变电厂（及其折叠箱）改为 2×2 格
        assert info["fusionSize"] == [2, 2] and info["fusionKitSize"] == [2, 2], (info["fusionSize"], info["fusionKitSize"])
        assert info["printSeq"] and info["printSeq"]["frames"] == 82 and info["printSeq"]["fps"] == 18, info["printSeq"]
        assert info["unitTypes"] == ["transport"], info["unitTypes"]          # v3.9.1：只有运输车是单位（载具），集装箱归建筑
        assert info["spawns"] == 2 and info["players"] == 2, info
        assert info["ver"].startswith("3.19"), info["ver"]
        assert pg.evaluate("window.__PRINT && window.__PRINT.printFramesReady && window.__PRINT.printFramesReady() === true && window.__PRINT.version === '1.2.0'"), "v3.16 print frames / __PRINT 1.2.0"
        assert pg.evaluate("window.__PRINT.driving && window.__PRINT.driving().length === 0 && window.__PRINT.printFrame().length === 0"), "v3.16 print/drive API"
        assert window_print_ok(pg), "window.__PRINT missing" 
        # 载具页签只有运输车：默认说明写运输车来源；点它只显示说明、不进入放置模式
        pg.click('#ra-tabs .ra-tab[data-tab="vehicle"]'); time.sleep(0.3)
        vdesc = pg.evaluate("({desc: window.__RA.desc(), items: [...document.querySelectorAll('#vehicle-grid .build-item')].map(e => (e.dataset.type || e.dataset.unit) + '|' + e.textContent)})")
        print("vehicle tab:", json.dumps(vdesc, ensure_ascii=False)[:400])
        assert len(vdesc["items"]) == 10 and vdesc["items"][0].startswith("transport|运输车") and "打印" in vdesc["desc"]["b"], vdesc
        pg.click('#vehicle-grid .build-item[data-type="transport"]'); time.sleep(0.25)
        vd2 = pg.evaluate("({desc: window.__RA.desc(), m: window.__TACTICAL.buildMode || null, st: document.getElementById('ro-status').textContent})")
        print("vehicle item clicked:", json.dumps(vd2, ensure_ascii=False))
        assert "运输车" in vd2["desc"]["t"] and vd2["m"] is None and "BLUEPRINT" not in vd2["st"], vd2
        # v3.12（载具页签下单排查回归）：无打印厂时点 8 张坦克卡（含 C-67） → 一律不接单 / 不进放置模式，状态栏明确指引「打印厂箱 → D 展开」+ 建造场不造车
        tks = []
        for k in ["p130", "t100", "lancex", "a7", "p79", "t09", "490m", "c67", "coilgun"]:
            pg.click('#vehicle-grid .build-item[data-unit="%s"]' % k); time.sleep(0.12)
            tk = pg.evaluate("({jobs: window.__PRINT.jobs().length, u: window.__UNITS.units().length, m: window.__TACTICAL.buildMode || null, st: document.getElementById('ro-status').textContent})")
            tks.append((k, tk["jobs"], tk["u"], tk["m"], tk["st"][:24]))
            assert tk["jobs"] == 0 and tk["u"] == 0 and tk["m"] is None, (k, tk)
            assert "打印厂箱" in tk["st"] and "建造场不生产载具" in tk["st"], (k, tk["st"])
        print("no-printer tank clicks (9):", tks[0], "...", tks[-1])
        # v3.14：防御页签（2×2 电磁线圈巨炮）—— 1 张卡「线圈巨炮箱」+ 真实说明（不再 EMPTY）
        pg.click('#ra-tabs .ra-tab[data-tab="defense"]'); time.sleep(0.25)
        dfn = pg.evaluate("({tab: window.__RA.tab(), desc: window.__RA.desc(), items: [...document.querySelectorAll('#defense-grid .build-item')].map(e => e.dataset.type), n: document.getElementById('ra-n-defense').textContent, cls: document.getElementById('defense-grid').className, vis: getComputedStyle(document.getElementById('defense-grid')).display})")
        print("defense tab:", json.dumps(dfn, ensure_ascii=False)[:300])
        assert dfn["tab"] == "defense" and dfn["items"] == ["coilcannon_container"] and dfn["n"] == "1" and "is-empty" not in dfn["cls"] and dfn["vis"] == "grid", dfn
        assert "电磁线圈巨炮" in dfn["desc"]["b"], dfn
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        bd0 = pg.evaluate("window.__RA.desc()")
        assert "建造场不生产载具" in bd0["b"] and "3D 打印厂" in bd0["b"], bd0   # 建筑页签默认说明写清载具归属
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
        # v3.12：迷雾 1/4 格子格 —— 子格计数 ~16× 整格；同一整格内出现「部分可见」的混合格；纹理含中间亮度（平滑）
        sf = sub_fog(pg)
        print("landed fog sub:", json.dumps({k: sf[k] for k in ("cnt", "mixed", "mid", "mn", "mx", "on", "mf")}, ensure_ascii=False))
        assert sf["on"] == 1, sf
        assert sf["cnt"][0] > 700000 and sf["cnt"][1] == 0 and sf["cnt"][2] > st["fog"][2] * 4, (sf["cnt"], st["fog"])
        assert sf["cnt"][2] < 500 * 16, sf["cnt"]
        assert sf["mixed"] > 8, sf["mixed"]                     # 圆盘边缘的整格被 1/4 子格切开 → 不再是硬方块
        assert sf["mid"] > 100, (sf["mid"], sf["mn"], sf["mx"])  # 0.045/0.40/1.0 之外存在插值中间值
        assert sf["mn"] >= 8 and sf["mx"] >= 250, (sf["mn"], sf["mx"])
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
        sf2 = sub_fog(pg)
        print("after unfold fog sub:", json.dumps({k: sf2[k] for k in ("cnt", "mixed", "mid")}, ensure_ascii=False))
        assert sf2["cnt"][2] > sf["cnt"][2] + 60 * 8, (sf2["cnt"], sf["cnt"])        # 子格口径：可见区随建造场圆盘扩大
        assert sf2["mixed"] > 0 and sf2["mid"] > 100, (sf2["mixed"], sf2["mid"])
        pg.screenshot(path=str(SHOTS / "units_game_02b_fog_subcell_boundary.png"))   # v3.12：迷雾边界平滑（1/4 格 + 插值）证据图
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

        # ---------- 3) v3.11：不能直建建筑 —— 点「打印厂箱」生产卡 → 计时生产（%进度）→ 完工自动出现在建造场旁 → 选中按 D 展开 ----------
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        th = pg.evaluate("window.__UNITS.hold(window.__UNITS.holdClock())")     # 冻结时钟：给生产进度定帧
        uids0 = [x["uid"] for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_container')")]
        pg.click('#build-grid .prod-item[data-type="printer_container"]'); time.sleep(0.4)
        st1 = pg.evaluate("({b: window.__BUILD.state(), st: document.getElementById('ro-status').textContent, desc: window.__RA.desc(), bm: window.__TACTICAL.buildMode || null})")
        print("order printer kit:", json.dumps({k: st1[k] for k in ("st", "bm", "desc")}, ensure_ascii=False), "job:", st1["b"]["job"])
        assert st1["b"]["job"] and st1["b"]["job"]["c"] == "printer_container" and "PRODUCING" in st1["st"] and "打印厂箱" in st1["st"] and st1["bm"] is None, st1
        assert "打印厂箱" in st1["desc"]["t"] and "生产 8s" in st1["desc"]["b"], st1["desc"]
        pg.evaluate("(t) => window.__UNITS.hold(t)", th + 3.2); time.sleep(0.5)
        st2 = pg.evaluate("window.__BUILD.state()")
        pcard = [c for c in st2["cards"] if c["c"] == "printer_container"][0]
        print("printer kit @3.2s:", st2["job"], pcard["pct"], pcard["cls"])
        assert st2["job"] and 30 <= round(st2["job"]["p"] * 100) <= 50 and "prod-active" in pcard["cls"] and pcard["pct"].endswith("%"), (st2["job"], pcard)
        pg.screenshot(path=str(SHOTS / "units_game_12a_producing.png"))
        pbox_s = [0, 44, 204, 560]
        pg.screenshot(path=str(SHOTS / "units_game_12b_producing_sidebar.png"), clip={"x": 1224, "y": 40, "width": 202, "height": 400})
        pg.evaluate("window.__UNITS.hold(null)")
        pg.evaluate("window.__BUILD.hurry(999)")
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'printer_container' && !%s.includes(x.uid))" % json.dumps(uids0), 15, 0.2)
        time.sleep(0.45)
        pc0 = [x for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === 'printer_container')") if x["uid"] not in uids0][0]
        yard_now = [x for x in pg.evaluate("window.__UNITS.buildings()") if x["type"] == "construction_yard" and x["accent"] == "blue"][0]
        dc = max(0, max(yard_now["col"] - pc0["col"], pc0["col"] - (yard_now["col"] + 3)))
        dr = max(0, max(yard_now["row"] - pc0["row"], pc0["row"] - (yard_now["row"] + 3)))
        ring = max(dc, dr)
        print("printer kit delivered:", {k: pc0[k] for k in ("col", "row", "hp", "maxHp", "unfolding")}, "vs yard", (yard_now["col"], yard_now["row"]), "ring", ring)
        assert pc0["hp"] == 600 and pc0["maxHp"] == 600 and pc0["unfolding"] is False and 1 <= ring <= 8, (pc0, yard_now)
        assert "DELIVERED" in pg.evaluate("document.getElementById('ro-status').textContent")
        # 选中集装箱（真实点击）→ 按 D 展开 → printer_factory
        pr = unfold_click(pg, pc0["uid"], "printer_factory")
        print("printer built:", pr)
        assert pr and pr["hp"] == 1200 and pr["maxHp"] == 1200 and pr["unfolded"] == 1, pr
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
            const sbc = () => { const s = window.__FOG.sub; let e = 0, v = 0; for (const x of s) { if (x === 1) e++; else if (x === 2) v++; } return [e, v]; };
            const sub0 = sbc();
            const b = T.placeBuilding('printer_container', c, r, 'intact', 'blue');
            if (!b) return null;
            const s1 = (() => { const s = window.__FOG.state; let e = 0, v = 0; for (const x of s) { if (x === 1) e++; else if (x === 2) v++; } return [e, v]; })();
            const sub1 = sbc();
            T.removeBuilding(b.uid);
            const s2 = (() => { const s = window.__FOG.state; let e = 0, v = 0; for (const x of s) { if (x === 1) e++; else if (x === 2) v++; } return [e, v]; })();
            const sub2 = sbc();
            return { s1, s2, sub0, sub1, sub2 };
        }""", [pc_site[0], pc_site[1]])
        print("fog memory (before/after remove):", mem)
        assert mem and mem["s1"][1] > 0 and mem["s2"][0] >= 20 and mem["s2"][1] < mem["s1"][1], mem
        # v3.12：子格口径的「已探索记忆」—— 放置放宽视野 / 拆除后可见回落到原值、新增已探索子格记忆（1/4 格精度）
        assert mem["sub1"][1] > mem["sub0"][1] + 100 and mem["sub1"][0] == mem["sub0"][0], mem
        assert mem["sub2"][1] == mem["sub0"][1] and mem["sub2"][0] >= mem["sub0"][0] + 100 and mem["sub2"][0] == mem["sub1"][1] - mem["sub0"][1] + mem["sub0"][0], mem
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
        # v3.12：换图后子格迷雾已重置并重算（无上一张图的残留视野）
        sfn = sub_fog(pg)
        print("new map fog sub:", json.dumps({k: sfn[k] for k in ("cnt", "mixed", "mid")}, ensure_ascii=False))
        assert sfn["cnt"][0] > 700000 and sfn["cnt"][1] == 0 and sfn["cnt"][2] > nm["fog"][2] * 4 and sfn["mixed"] > 0, (sfn["cnt"], sfn["mixed"], nm["fog"])
        assert sfn["on"] == 1 and sfn["mid"] > 100, (sfn["on"], sfn["mid"])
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

        # ---------- 9) v3.11：D 展开蓝方建造场 → 生产三只能源集装箱（计时/自动落位）→ D 展开；聚变电厂 2×2 ----------
        blue0 = pg.evaluate("window.__UNITS.buildings().find(x => x.accent === 'blue' && x.type === 'yard_container')")
        base = unfold_click(pg, blue0["uid"], "construction_yard")
        print("yard (sec9):", {k: base[k] for k in ("uid", "col", "row", "hp", "maxHp", "unfolded")})
        assert base["hp"] == 2000 and base["maxHp"] == 2000 and base["unfolded"] == 1, base
        assert pg.evaluate("window.__TACTICAL.BUILD_TYPES.fusion_plant.size") == [2, 2], "fusion_plant must be 2x2"
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        f0 = pg.evaluate("(() => { const s = window.__FOG.state; let v = 0; for (const x of s) if (x === 2) v++; return v; })()")
        EN = [("fusion_container", "fusion_plant", 1000, 2200, 2, "聚变"),
              ("ring_container", "confinement_ring", 500, 900, 2, "约束"),
              ("antimatter_container", "antimatter_plant", 1100, 2600, 4, "反物质")]
        for (ct, bt, chp, bhp, cells, zh) in EN:
            if ct == "fusion_container":
                th = pg.evaluate("window.__UNITS.hold(window.__UNITS.holdClock())")
                uidsE = [x["uid"] for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === %r)" % ct)]
                pg.click('#build-grid .prod-item[data-type="%s"]' % ct); time.sleep(0.35)
                bm = pg.evaluate("({st: document.getElementById('ro-status').textContent, desc: window.__RA.desc()})")
                print("panel ->", ct, bm["st"][:80])
                assert "PRODUCING" in bm["st"] and zh in bm["st"] and zh in json.dumps(bm["desc"], ensure_ascii=False), (ct, bm)
                pg.evaluate("(t) => window.__UNITS.hold(t)", th + 2.7); time.sleep(0.5)
                cdi = pg.evaluate("window.__BUILD.state()")
                card = [c for c in cdi["cards"] if c["c"] == ct][0]
                print("  fusion kit @2.7s:", cdi["job"], card["pct"], card["cls"])
                assert cdi["job"] and 18 <= round(cdi["job"]["p"] * 100) <= 55 and "prod-active" in card["cls"] and card["pct"].endswith("%"), (cdi["job"], card)
                pg.screenshot(path=str(SHOTS / "units_game_22a_producing_energy.png"))
                pg.evaluate("window.__UNITS.hold(null)")
                pg.evaluate("window.__BUILD.hurry(999)")
                wait_until(pg, "window.__UNITS.buildings().some(x => x.type === %r && !%s.includes(x.uid))" % (ct, json.dumps(uidsE)), 15, 0.2)
                time.sleep(0.45)
                bl = [x for x in pg.evaluate("window.__UNITS.buildings().filter(x => x.type === %r)" % ct) if x["uid"] not in uidsE]
            else:
                kc, _ = produce(pg, ct); bl = [kc]
            kc = bl[0]
            dcc = max(0, max(base["col"] - kc["col"], kc["col"] - (base["col"] + 3)))
            drr = max(0, max(base["row"] - kc["row"], kc["row"] - (base["row"] + 3)))
            print("energy kit delivered:", ct, (kc["col"], kc["row"]), "ring", max(dcc, drr))
            assert kc["hp"] == chp and kc["maxHp"] == chp and kc["unfolding"] is False and 1 <= max(dcc, drr) <= 8, (ct, kc, base)
            time.sleep(2.2)   # 不自动展开（v3.6 规则）
            still = pg.evaluate("(u) => { const b = window.__UNITS.buildings().find(x => x.uid === u); return b && {t: b.type, u: b.unfolding, hp: b.hp}; }", kc["uid"])
            assert still and still["t"] == ct and still["u"] is False, (ct, still)
            if ct == "fusion_container":
                pg.screenshot(path=str(SHOTS / "units_game_22_energy_containers.png"))
            # 选中（真实点击）→ 按 D → 展开中 → 变建筑
            if ct == "antimatter_container":
                center_on(pg, kc["uid"])
                acc = point_on_building(pg, kc["uid"]); assert acc, "antimatter kit not clickable"
                pg.mouse.click(acc[0], acc[1]); time.sleep(0.35)
                assert pg.evaluate("window.__BUILDINGS.selectedUid") == kc["uid"], "antimatter kit not selected"
                pg.keyboard.press("d"); time.sleep(1.15)
                mid = pg.evaluate("(u) => { const b = window.__UNITS.buildings().find(x => x.uid === u); return b && {t: b.type, u: b.unfolding}; }", kc["uid"])
                print("  unfolding mid:", ct, mid)
                assert mid and mid["t"] == ct and mid["u"] is True, (ct, mid)
                pg.screenshot(path=str(SHOTS / "units_game_23_energy_unfolding.png"))
                wait_until(pg, "window.__UNITS.buildings().some(x => x.type === %r && x.col === %d && x.row === %d && !x.unfolding)" % (bt, kc["col"], kc["row"]), 25)
                time.sleep(0.5)
                finB = pg.evaluate("([t, c, r]) => window.__UNITS.buildings().find(x => x.type === t && x.col === c && x.row === r)", [bt, kc["col"], kc["row"]])
            else:
                finB = unfold_click(pg, kc["uid"], bt)
            szb = pg.evaluate("(u) => (window.__TACTICAL.buildings.find(q => q.uid === u) || {}).size", finB["uid"])
            print("  ", ct, "--D-->", bt, finB and [finB["col"], finB["row"], finB["hp"], finB["maxHp"], finB["unfolded"]], "size", szb)
            assert finB and finB["hp"] == bhp and finB["maxHp"] == bhp and finB["unfolded"] == 1, (ct, finB)
            assert szb == [cells, cells], (bt, szb, cells)          # 聚变 2×2、约束环 2×2、反物质 4×4
            if ct == "fusion_container":
                # 2×2 实测：展开后的聚变电厂只占 (col..col+1, row..row+1) —— (col+1,row) 必被压住；(col+2,row) 的放置判定不应是「被聚变电厂占地」
                occl = pg.evaluate("""([uid, c, r]) => { const T = window.__TACTICAL, B = T.buildings.find(q => q.uid === uid);
                    const inA = T.canPlaceAt('transport', c + 1, r), inB = T.canPlaceAt('transport', c + 2, r);
                    return { inA, inB, b: [B.col, B.row, B.size] }; }""", [finB["uid"], finB["col"], finB["row"]])
                print("   fusion 2x2 footprint probe:", occl)
                assert occl["inA"]["ok"] is False and occl["b"][2] == [2, 2], occl
        time.sleep(0.5)
        f1 = pg.evaluate("(() => { const s = window.__FOG.state; let v = 0; for (const x of s) if (x === 2) v++; return v; })()")
        print("energy fog visible:", f0, "->", f1)
        assert f1 > f0 + 30, (f0, f1)                     # 三座能源建筑提供视野 → 可见区扩大
        sf3 = sub_fog(pg)                                 # v3.12：子格口径 —— 能源建筑视野圆盘同样细到 1/4 格
        print("energy fog sub:", json.dumps({k: sf3[k] for k in ("cnt", "mixed", "mid")}, ensure_ascii=False))
        assert sf3["cnt"][2] > f1 * 4 and sf3["mixed"] > 0 and sf3["mid"] > 100, (sf3, f1)
        pg.screenshot(path=str(SHOTS / "units_game_19_energy_three.png"))
        # 反物质发电站特写（2× 放大裁切）+ 能源建筑受损态（x 切换 → 40% 血条）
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

        # ---------- 10) v3.11：生产队列（排队/取消/进度）、等待态（完工但建造场旁无空位 → 卡变灰「等待」+ 阻塞队列 + 空位释放后自动落位） ----------
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        # 10a) 点生产卡不进入地图放置模式（不能直建建筑）
        th = pg.evaluate("window.__UNITS.hold(window.__UNITS.holdClock())")
        pg.click('#build-grid .prod-item[data-type="ring_container"]'); time.sleep(0.3)
        sA = pg.evaluate("({st: window.__BUILD.state(), bm: window.__TACTICAL.buildMode || null})")
        print("10a order:", sA["st"]["job"], sA["st"]["queue"], "buildMode", sA["bm"])
        assert sA["st"]["job"] and sA["st"]["job"]["c"] == "ring_container" and sA["st"]["queue"] == [] and sA["bm"] is None, sA
        # 10b) 再点另一张卡 → 排队（队列 = [antimatter_container]），卡上出现「排队」
        pg.click('#build-grid .prod-item[data-type="antimatter_container"]'); time.sleep(0.3)
        sB = pg.evaluate("({st: window.__BUILD.state(), q: (document.querySelector('#build-grid .prod-item[data-type=\"antimatter_container\"]') || {}).className, qt: (document.querySelector('#build-grid .prod-item[data-type=\"antimatter_container\"] .bi-q-t') || {}).textContent})")
        print("10b queued:", sB["st"]["job"]["c"], sB["st"]["queue"], sB["q"], sB["qt"])
        assert sB["st"]["job"]["c"] == "ring_container" and sB["st"]["queue"] == ["antimatter_container"] and "prod-queued" in sB["q"] and sB["qt"] == "排队", sB
        pg.screenshot(path=str(SHOTS / "units_game_31_prod_queue.png"))
        # 再点排队中的卡 → 移出队列；再点生产中的卡 → 取消生产
        pg.click('#build-grid .prod-item[data-type="antimatter_container"]'); time.sleep(0.25)
        assert pg.evaluate("window.__BUILD.state().queue.length") == 0, "queue item not removed"
        pg.click('#build-grid .prod-item[data-type="ring_container"]'); time.sleep(0.25)
        sC = pg.evaluate("window.__BUILD.state()")
        assert sC["job"] is None and sC["queue"] == [], sC
        print("10b cancel ok:", sC["job"], sC["queue"])
        pg.evaluate("window.__UNITS.hold(null)")

        # 10c) 等待态：__BUILD.radius = 2，并把建造场四周 7×7 环带（偏移 -2..4，2×2 集装箱的全部候选顶左格都落在这条带上）用 1×1 运输车占满
        #      → 约束环箱（2×2）完工后无处落位 → WAITING + 卡变灰「等待」+ 阻塞队列；再腾出一整块 2×2 角空地 → 自动落位
        yd = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'construction_yard' && x.accent === 'blue')")
        ycol, yrow = yd["col"], yd["row"]
        blockers = pg.evaluate("""([yc, yr]) => { const T = window.__TACTICAL, out = [];
            for (let r = yr - 2; r <= yr + 4; r++) for (let c = yc - 2; c <= yc + 4; c++) {
                if (c >= yc && c <= yc + 3 && r >= yr && r <= yr + 3) continue;
                if (!T.canPlaceAt('transport', c, r).ok) continue;
                const b = T.placeBuilding('transport', c, r, 'intact', 'blue');
                if (b) out.push({ uid: b.uid, c: c, r: r, dc: c - yc, dr: r - yr });
            } return out; }""", [ycol, yrow])
        corners = [[-2, -2], [3, -2], [-2, 3], [3, 3]]      # 2×2 候选顶左（相对建造场左上角）的四个角
        def sq(cor):
            return [b for b in blockers if cor[0] <= b["dc"] <= cor[0] + 1 and cor[1] <= b["dr"] <= cor[1] + 1]
        pick = next((cor for cor in corners if len(sq(cor)) == 4), None)
        print("10c blockers placed around yard:", len(blockers), "radius -> 2; free corner:", pick)
        assert len(blockers) >= 20 and pick, (len(blockers), pick)
        pg.evaluate("window.__BUILD.radius = 2")
        pg.click('#build-grid .prod-item[data-type="ring_container"]'); time.sleep(0.4)
        wait_until(pg, "window.__BUILD.state().wait === 'ring_container'", 25, 0.3)   # 真实计时 6s → 完工但无空位 → WAITING
        time.sleep(0.4)
        w0 = pg.evaluate("""() => { const st = window.__BUILD.state(); const el = document.querySelector('#build-grid .prod-item[data-type="ring_container"]');
            return { wait: st.wait, job: st.job, q: st.queue, cls: el.className, wt: (el.querySelector('.bi-wait-t') || {}).textContent, wvis: getComputedStyle(el.querySelector('.bi-wait-t')).display, st: document.getElementById('ro-status').textContent, cards: st.cards }; }""")
        print("10c waiting:", json.dumps({k: w0[k] for k in ("wait", "job", "q", "cls", "wt", "wvis", "st")}, ensure_ascii=False))
        assert w0["wait"] == "ring_container" and w0["job"] is None and w0["st"].startswith("WAITING") and "没有空位" in w0["st"], w0
        assert "prod-wait" in w0["cls"] and w0["wt"] == "等待" and w0["wvis"] != "none", w0
        rgc = [c for c in w0["cards"] if c["c"] == "ring_container"][0]
        assert "prod-wait" in rgc["cls"], rgc
        # 等待期间队列被阻塞：再排一张打印厂箱 → 只进 queue 不开工
        pg.click('#build-grid .prod-item[data-type="printer_container"]'); time.sleep(0.3)
        w1 = pg.evaluate("window.__BUILD.state()")
        assert w1["wait"] == "ring_container" and w1["job"] is None and w1["queue"] == ["printer_container"], w1
        print("10c queue blocked while waiting:", w1["wait"], w1["queue"])
        pg.screenshot(path=str(SHOTS / "units_game_32_prod_wait.png"))
        pg.screenshot(path=str(SHOTS / "units_game_32b_prod_wait_sidebar.png"), clip={"x": 1224, "y": 40, "width": 202, "height": 400})
        # 腾出一整块 2×2 角空地 → 等待的约束环箱自动落位；队列里的打印厂箱随后开工
        rm1 = pg.evaluate("(us) => us.map(u => window.__TACTICAL.removeBuilding(u))", [b["uid"] for b in sq(pick)])
        want = [ycol + pick[0], yrow + pick[1]]
        wait_until(pg, "window.__UNITS.buildings().some(x => x.type === 'ring_container')", 10, 0.2)
        time.sleep(0.45)
        w2 = pg.evaluate("({st: window.__BUILD.state(), ring: window.__UNITS.buildings().filter(x => x.type === 'ring_container').map(x => [x.col, x.row, x.hp]), cls: document.querySelector('#build-grid .prod-item[data-type=\"ring_container\"]').className})")
        print("10c freed 2x2 -> delivered:", w2["ring"], "want", want, "job now:", w2["st"]["job"], "wait:", w2["st"]["wait"], "cls:", w2["cls"])
        assert w2["st"]["wait"] is None and w2["ring"] and w2["ring"][0][:2] == want and w2["ring"][0][2] == 500 and "prod-wait" not in w2["cls"], (w2, want, len(rm1))
        assert w2["st"]["job"] and w2["st"]["job"]["c"] == "printer_container", w2["st"]
        pg.screenshot(path=str(SHOTS / "units_game_33_wait_resolved.png"))
        # 取消队列里的打印厂箱；拆掉占位运输车；恢复 radius；清掉测试用的约束环箱
        pg.click('#build-grid .prod-item[data-type="printer_container"]'); time.sleep(0.25)
        assert pg.evaluate("window.__BUILD.state().job") is None
        rest = [b["uid"] for b in blockers if not (pick[0] <= b["dc"] <= pick[0] + 1 and pick[1] <= b["dr"] <= pick[1] + 1)]
        rm = pg.evaluate("(us) => us.map(u => window.__TACTICAL.removeBuilding(u))", rest)
        pg.evaluate("window.__BUILD.radius = 8")
        time.sleep(0.4)
        left = pg.evaluate("({t: window.__UNITS.buildings().filter(x => x.type === 'transport').length, ring: window.__UNITS.buildings().filter(x => x.type === 'ring_container').map(x => x.uid), all: window.__UNITS.buildings().map(x => x.type)})")
        print("cleanup:", len(rm), left)
        assert left["t"] == 0, left
        pg.evaluate("(us) => us.forEach(u => window.__TACTICAL.removeBuilding(u))", left["ring"])
        pg.evaluate("window.__BUILD.clear()")
        time.sleep(0.3)
        print("after cleanup buildings:", pg.evaluate("window.__UNITS.buildings().map(x => x.type)"))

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

        # 11b) v3.11：生产「打印厂箱」→ 自动落位 → 选中按 D 展开成 3D 打印厂 → 选中 → 状态提示 T / 打印按钮出现
        pg.click('#ra-tabs .ra-tab[data-tab="build"]'); time.sleep(0.25)
        kc11, _ = produce(pg, "printer_container")
        print("printer kit (sec11):", (kc11["col"], kc11["row"]), kc11["hp"], kc11["maxHp"])
        assert kc11["hp"] == 600 and kc11["maxHp"] == 600 and kc11["unfolding"] is False, kc11
        pf = unfold_click(pg, kc11["uid"], "printer_factory")
        print("printer (sec11):", pf and {k: pf[k] for k in ("col", "row", "hp", "maxHp", "unfolded")})
        assert pf and pf["hp"] == 1200 and pf["maxHp"] == 1200 and pf["unfolded"] == 1, pf
        center_on(pg, pf["uid"]); time.sleep(0.45)
        cc = point_on_building(pg, pf["uid"]); assert cc, "printer not clickable"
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

        # ---------- 12) v3.12 回归：「建筑莫名受伤」根因 ----------
        # 根因：代码里没有任何 tick/计时扣血，HP 只由 state 经 initBldHp/syncHp 重算（damaged → 0.4·maxHp）；
        #   「莫名掉血」= state 被切 damaged 后的两条传播缺陷（① 受损折叠箱展开 → 新建筑继承 damaged/40%；② placeBuilding
        #   默认 state||bldGlobalState，全场 STATE 切 DAMAGED 后新建建筑也带伤）。v3.12 已修，下面逐条锁死。
        # 12a) 干净流程全程：所有建筑必须 intact 且满血（若存在 tick 误扣 / 展开归零，这里会挂）
        sn0 = pg.evaluate("window.__UNITS.buildings().map(b => ({u: b.uid, t: b.type, s: b.state, hp: b.hp, mx: b.maxHp}))")
        bad0 = [b for b in sn0 if b["s"] != "intact" or b["hp"] != b["mx"]]
        print("12a clean flow intact/full:", len(sn0), "bad:", bad0)
        assert len(sn0) >= 4 and not bad0, bad0
        # 12b) x 键只切选中那一座：点选打印厂 → x → 仅它 damaged(40%)，其它建筑不受影响 → 再 x 复原满血
        cc2 = point_on_building(pg, pf["uid"]); assert cc2, "printer not clickable (12b)"
        pg.mouse.click(cc2[0], cc2[1]); time.sleep(0.35)
        assert pg.evaluate("window.__BUILDINGS.selectedUid") == pf["uid"], "printer not selected (12b)"
        pg.keyboard.press("x"); time.sleep(0.45)
        sn1 = pg.evaluate("window.__UNITS.buildings().map(b => ({u: b.uid, t: b.type, s: b.state, hp: b.hp, mx: b.maxHp}))")
        dm1 = [b for b in sn1 if b["s"] == "damaged"]
        print("12b after x on printer:", [(b["t"], b["hp"], b["mx"]) for b in dm1], "others bad:", [b for b in sn1 if b["u"] != pf["uid"] and (b["s"] != "intact" or b["hp"] != b["mx"])])
        assert len(dm1) == 1 and dm1[0]["u"] == pf["uid"] and dm1[0]["hp"] == 480 and dm1[0]["mx"] == 1200, dm1
        assert all(b["s"] == "intact" and b["hp"] == b["mx"] for b in sn1 if b["u"] != pf["uid"]), sn1
        pg.keyboard.press("x"); time.sleep(0.45)
        sn2 = pg.evaluate("window.__UNITS.buildings().map(b => ({u: b.uid, s: b.state, hp: b.hp, mx: b.maxHp}))")
        assert all(b["s"] == "intact" and b["hp"] == b["mx"] for b in sn2), sn2
        # 12c) 受损集装箱展开 → 新建筑必须 intact 满血（修复①：展开完成复位 state='intact'；修复前继承箱体 damaged → 40% 血）
        yb2 = pg.evaluate("window.__UNITS.buildings().find(x => x.type === 'construction_yard' && x.accent === 'blue')")
        spt = pg.evaluate("""([yc, yr]) => { const T = window.__TACTICAL; for (let d = 3; d <= 14; d++) for (let r = yr - d; r <= yr + d; r++) for (let c = yc - d; c <= yc + d; c++) { if (T.canPlaceAt('ring_container', c, r).ok) return [c, r]; } return null; }""", [yb2["col"], yb2["row"]])
        assert spt, "no spot for ring_container (12c)"
        rc0 = pg.evaluate("""([c, r]) => { const T = window.__TACTICAL; const b = T.placeBuilding('ring_container', c, r, 'intact', 'blue'); if (!b) return null;
            T.setBuildingState(b.uid, 'damaged'); const q = T.buildings.find(x => x.uid === b.uid); return { uid: b.uid, state: q.state, hp: q.hp, mx: q.maxHp }; }""", spt)
        print("12c damaged container:", rc0)
        assert rc0 and rc0["state"] == "damaged" and rc0["hp"] == 200 and rc0["mx"] == 500, rc0
        pg.evaluate("(u) => { window.__v312rc = u; window.__UNITS.unfoldNow(u); }", rc0["uid"])
        wait_until(pg, "(() => { const b = window.__UNITS.buildings().find(x => x.uid === window.__v312rc); return b && b.type === 'confinement_ring'; })()", 20, 0.2)
        time.sleep(0.4)
        rc1 = pg.evaluate("(() => { const b = window.__UNITS.buildings().find(x => x.uid === window.__v312rc); return { type: b.type, state: b.state, hp: b.hp, mx: b.maxHp }; })()")
        print("12c unfolded from damaged:", rc1)
        assert rc1["type"] == "confinement_ring" and rc1["state"] == "intact" and rc1["hp"] == 900 and rc1["mx"] == 900, rc1
        # 12d) 全局 STATE 切换（真实点顶栏 #ac-state → DAMAGED）：全场 40%；此时新落位/展开的建筑仍必须 intact 满血（修复②：不再继承 bldGlobalState）
        pg.evaluate("document.getElementById('ac-state').click()"); time.sleep(0.4)
        g0 = pg.evaluate("({lab: document.getElementById('ac-state').textContent, b: window.__UNITS.buildings().map(x => [x.state, x.hp, x.maxHp])})")
        print("12d global STATE:", g0["lab"], g0["b"][:3], "...")
        assert "DAMAGED" in g0["lab"] and all(s == "damaged" and hp == round(mx * 0.4) for s, hp, mx in g0["b"]), g0
        spt2 = pg.evaluate("""([yc, yr]) => { const T = window.__TACTICAL; for (let d = 3; d <= 14; d++) for (let r = yr + d; r >= yr - d; r--) for (let c = yc - d; c <= yc + d; c++) { if (T.canPlaceAt('printer_container', c, r).ok) return [c, r]; } return null; }""", [yb2["col"], yb2["row"]])
        assert spt2, "no spot for printer_container (12d)"
        nc = pg.evaluate("""([c, r]) => { const T = window.__TACTICAL; const b = T.placeBuilding('printer_container', c, r); if (!b) return null; const q = T.buildings.find(x => x.uid === b.uid); return { uid: b.uid, state: q.state, hp: q.hp, mx: q.maxHp }; }""", spt2)
        print("12d new container while global DAMAGED:", nc)
        assert nc and nc["state"] == "intact" and nc["hp"] == 600 and nc["mx"] == 600, nc
        pg.evaluate("(u) => { window.__v312pc = u; window.__UNITS.unfoldNow(u); }", nc["uid"])
        wait_until(pg, "(() => { const b = window.__UNITS.buildings().find(x => x.uid === window.__v312pc); return b && b.type === 'printer_factory'; })()", 20, 0.2)
        time.sleep(0.4)
        pf2 = pg.evaluate("(() => { const b = window.__UNITS.buildings().find(x => x.uid === window.__v312pc); return { type: b.type, state: b.state, hp: b.hp, mx: b.maxHp }; })()")
        print("12d unfolded while global DAMAGED:", pf2)
        assert pf2["type"] == "printer_factory" and pf2["state"] == "intact" and pf2["hp"] == 1200 and pf2["mx"] == 1200, pf2
        pg.screenshot(path=str(SHOTS / "units_game_34_v312_state_switch.png"))
        # 再点一次 → 恢复 INTACT：全场复原满血；清掉 12c/12d 的测试建筑
        pg.evaluate("document.getElementById('ac-state').click()"); time.sleep(0.45)
        g1 = pg.evaluate("({lab: document.getElementById('ac-state').textContent, b: window.__UNITS.buildings().map(x => [x.type, x.state, x.hp, x.maxHp])})")
        print("12d restored:", g1["lab"], "bad:", [x for x in g1["b"] if x[1] != "intact" or x[2] != x[3]])
        assert "INTACT" in g1["lab"] and all(s == "intact" and hp == mx for _, s, hp, mx in g1["b"]), g1
        for u in (rc0["uid"], nc["uid"]):
            pg.evaluate("(u) => window.__TACTICAL.removeBuilding(u)", u)
        time.sleep(0.3)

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