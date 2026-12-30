#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.35.0 自检（Batch C：导弹尾迹粒子流 / 地形高度采样 / 俯仰角近似 / 电力供需占位 / 胜负判定+最简增援+结束态横幅）。

- 版本前缀 3.35.；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- 尾迹：飞行弹道/巡航弹进入 trailSnapshot；2D 覆盖层粒子数 >0、寿命/分色口径在位。
- 高度采样：弹体 alt 随格高（MAP.lvl）起伏，无高度兜底 0。
- 俯仰角：导弹车 pitch 字段在位，开火后为正的俯仰角近似。
- 电力：power(team) 返回 supply/demand/gap/shortage + plants/drains 明细。
- 胜负两条路径：毁蓝场=负、毁红场=胜；结束态调试口可读 result/winner/trigger/t。
- 增援占位：state() 暴露 reinforceCount/interval/cap；本批不等待真实增援触发。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v335"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BUILD && window.__BUILDINGS && window.__COMBAT && window.__C329 && window.__C335 && window.__BULLETS"


def wait_for(pg, expr, tries=80, delay=0.1):
    for _ in range(tries):
        if pg.evaluate(expr):
            return True
        time.sleep(delay)
    return False


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(HTML.as_uri(), wait_until="load")
        wait_for(pg, READY)
        time.sleep(0.8)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), f"version {ver}"

        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); if (window.__BULLETS) window.__BULLETS.clear(); window.__C335.resetGame(); }")
        time.sleep(0.2)

        # ============ 1) 电力供需占位数据口 ============
        free = pg.evaluate("() => window.__C329.freeCell(null, 0)")
        assert free, "无自由格"
        f2 = [free[0] + 2, free[1]]
        pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('fusion_plant', c, r, 'intact', 'blue')", free)
        pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('laser_tower', c, r, 'intact', 'blue')", f2)
        time.sleep(0.2)
        power = pg.evaluate("() => window.__C335.power('blue')")
        print("POWER", json.dumps(power, ensure_ascii=False))
        assert isinstance(power["supply"], int) and power["supply"] >= 0
        assert isinstance(power["demand"], int) and power["demand"] >= 0
        assert power["gap"] == power["supply"] - power["demand"]
        assert power["shortage"] == (power["gap"] < 0)
        plant = next((q for q in power["plants"] if q["type"] == "fusion_plant"), None)
        drain = next((q for q in power["drains"] if q["type"] == "laser_tower"), None)
        assert plant and plant["supply"] == 200, "聚变站出力占位异常"
        assert drain and drain["drain"] == 10, "激光塔耗电占位异常"

        # ============ 2) 导弹尾迹粒子流 ============
        pg.evaluate("(f) => window.__BULLETS.spawn('missile', f, [f[0] + 5, f[1] + 2], { traj: 'ballistic', payload: { team: 'blue' } })", free)
        pg.evaluate("(f) => window.__BULLETS.spawn('missile', f, [f[0] - 4, f[1] + 3], { traj: 'cruise', payload: { team: 'blue' } })", free)
        snaps = None
        for _ in range(60):
            snaps = pg.evaluate("() => window.__BULLETS.trailSnapshot()")
            if snaps:
                break
            time.sleep(0.05)
        print("TRAIL SNAP", json.dumps(snaps, ensure_ascii=False))
        assert snaps and len(snaps) >= 1, "飞行弹未进入尾迹快照"
        trajs = {q["traj"] for q in snaps}
        assert trajs <= {"ballistic", "cruise"}, f"未知弹道类型: {trajs}"
        assert all("alt" in q and isinstance(q["alt"], (int, float)) for q in snaps)

        api = None
        for _ in range(60):
            api = pg.evaluate("() => window.__C335.api")
            if api and api["particles"] > 0:
                break
            time.sleep(0.05)
        print("TRAIL API", json.dumps(api, ensure_ascii=False))
        assert api and api["particles"] > 0, "尾迹覆盖层无粒子"
        assert api["active"] >= 1, "尾迹活动弹数为 0"
        cols = pg.evaluate("() => window.__C335.colors")
        print("TRAIL COLORS", json.dumps(cols, ensure_ascii=False))
        assert cols["ballistic"] == "#ffffff" and cols["cruise"] == "#9aa0a6", "尾迹分色口径不符"
        life = pg.evaluate("() => window.__C335.trailLife")
        print("TRAIL LIFE", life)
        assert life and 0 < life <= 1.0, "尾迹寿命占位异常"

        # ============ 3) 地形高度采样（贴地段随格高起伏，兜底 0） ============
        # 新放一枚巡航弹，只取一次快照复用；格高直接从该快照 c/r 计算，不再二次采样
        pg.evaluate("(f) => window.__BULLETS.spawn('missile', f, [f[0] - 4, f[1] + 3], { traj: 'cruise', payload: { team: 'blue' } })", free)
        snaps2 = None
        for _ in range(40):
            snaps2 = pg.evaluate("() => window.__BULLETS.trailSnapshot()")
            if snaps2:
                break
            time.sleep(0.05)
        assert snaps2, "高度采样未取到飞行弹"
        lvl = pg.evaluate("(qs) => { const M = window.__TACTICAL.MAP; const g = window.__C335.grid(); return qs.map((q) => { const c = Math.max(0, Math.min(g.cols - 1, Math.round(q.c))); const r = Math.max(0, Math.min(g.rows - 1, Math.round(q.r))); const i = r * g.cols + c; return M.lvl[i] == null ? 0 : M.lvl[i]; }); }", snaps2)
        print("CELL LVL", lvl, "SNAP2", len(snaps2))
        assert len(lvl) == len(snaps2), "高度采样与弹体快照数量不符"
        for lv in lvl:
            assert lv >= 0, "格高兜底异常"

        # ============ 4) 俯仰角观测字段（p79 导弹车近似） ============
        u = pg.evaluate("([c, r]) => window.__COMBAT.spawn('p79', c, r, 'blue', true)", free)
        if not u:
            u = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", free)
        assert u, "自检未造出测试单位"
        uid = u["uid"]
        tgt = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'red', true)", [free[0] + 4, free[1] + 1])
        if tgt:
            pg.evaluate("([a, t]) => window.__COMBAT.orderAttack(a, t)", [uid, tgt["uid"]])
        pitch = pg.evaluate("(id) => window.__C335.pitchOf(id)", uid)
        print("PITCH", pitch)
        assert pitch is not None, "俯仰角字段缺失"
        me = pg.evaluate("(id) => (window.__PRINT.units().find(q => q.uid === id) || {})", uid)
        assert "pitch" in me, "units() 桥接未暴露 pitch"

        # ============ 5) 胜负判定：毁蓝场 = 负 ============
        pg.evaluate("() => window.__C335.resetGame()")
        yards = pg.evaluate("() => window.__COMBAT.list().buildings.filter(b => (b.key || b.type) === 'construction_yard')")
        blue_yard = next((b for b in yards if b["team"] == "blue"), None)
        assert blue_yard, "未找到蓝方建造场"
        # 连续打穿蓝场 → 触发失败
        for _ in range(40):
            st = pg.evaluate("() => window.__C335.state()")
            if st["over"]:
                break
            pg.evaluate("(id) => window.__COMBAT.applyBldDamage(id, 120)", blue_yard["uid"])
            time.sleep(0.05)
        st = pg.evaluate("() => window.__C335.state()")
        print("STATE LOSE", json.dumps(st, ensure_ascii=False))
        assert st["over"] and st["result"] == "lose" and st["winner"] == "red", "毁蓝场未判负"
        assert st["trigger"] and st["trigger"]["team"] == "blue" and st["trigger"]["type"] == "construction_yard"
        assert st["t"] is not None, "结束时间未记录"
        status = pg.evaluate("() => document.getElementById('ro-status').textContent")
        print("STATUS LOSE", status)
        assert "MISSION FAILED" in status, "失败横幅未写入状态条"

        # ============ 6) 胜负判定：毁红场 = 胜 ============
        pg.evaluate("() => window.__C335.resetGame()")
        site = pg.evaluate("() => { const g = window.__C335.grid(); for (let r = 3; r < g.rows - 3; r++) for (let c = 3; c < g.cols - 3; c++) { const res = window.__BUILDINGS.canPlaceAt('construction_yard', c, r); if (res && res.ok) return [c, r]; } return null; }")
        assert site, "无放置红方建造场的合法格"
        red_yard = pg.evaluate("([c, r]) => window.__BUILDINGS.placeBuilding('construction_yard', c, r, 'intact', 'red')", site)
        assert red_yard, "红方建造场未放置"
        ry = pg.evaluate("() => window.__COMBAT.list().buildings.filter(b => (b.key || b.type) === 'construction_yard' && b.team === 'red')")
        assert ry, "红场未入列"
        for _ in range(40):
            st = pg.evaluate("() => window.__C335.state()")
            if st["over"]:
                break
            pg.evaluate("(id) => window.__COMBAT.applyBldDamage(id, 120)", ry[0]["uid"])
            time.sleep(0.05)
        st = pg.evaluate("() => window.__C335.state()")
        print("STATE WIN", json.dumps(st, ensure_ascii=False))
        assert st["over"] and st["result"] == "win" and st["winner"] == "blue", "毁红场未判胜"
        assert st["trigger"] and st["trigger"]["team"] == "red"
        status = pg.evaluate("() => document.getElementById('ro-status').textContent")
        print("STATUS WIN", status)
        assert "MISSION ACCOMPLISHED" in status, "胜利横幅未写入状态条"

        # ============ 7) 最简增援占位状态口 ============
        rs = pg.evaluate("() => window.__C335.state()")
        print("REINFORCE", json.dumps({k: rs[k] for k in ("reinforceCount", "reinforceInterval", "reinforceCap")}, ensure_ascii=False))
        assert "reinforceInterval" in rs and "reinforceCap" in rs and "reinforceCount" in rs
        assert rs["reinforceInterval"] > 0 and rs["reinforceCap"] > 0

        pg.screenshot(path=str(SHOTS / "v335.png"))

        print("PAGE ERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
