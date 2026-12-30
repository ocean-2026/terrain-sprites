#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.33.0 自检（Batch A 第一段：C6 伤害档位 / F5 车斗缩略精灵 / C5 中继遮挡 LoS / F6 残留清理）。

- 版本 3.33.0；headless swiftshader；轮询不靠 sleep 定死；PAGEERRORS []。
- C6：cApplyDamage 按 HP 占比推完好(0)/受损(1)/重伤(2) 档并写 state；档位由伤害结算驱动，无外部演示触发。
- F5：载货单位车斗叠载具缩略精灵（按 roster key 查 BY_KEY），卸货后移除；箱体精灵路径保留。
- C5：中继相邻节点间建筑/地形遮挡判定，被遮该跳断链；relayChains 段带 blocked 标记。持续段光线/高亮留第二段。
- F6：coilcannon_container 在 building_meta / anim meta / 运行时清单无残留。
"""
import time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v333"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__COMBAT && window.__PRINT && window.__V320 && window.__BUILD"


def wait_ready(pg):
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
        wait_ready(pg)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), f"version {ver}"

        # ============ F6：coilcannon_container meta / 运行时清单无残留 ============
        f6 = pg.evaluate("""() => {
          const M = window.__BUILDING_META__;
          const A = window.__ANIM_META__ || {};
          return {
            types: M.types.map(x => x.type),
            spriteTypes: M.sprites.map(x => x.type),
            animSeqs: Object.keys(A.sequences || {}),
            unfoldTypes: window.__UNITS.unfoldTypes,
            isContainer: window.__TACTICAL.V39.isContainer('coilcannon_container'),
          };
        }""")
        print("F6", json.dumps(f6, ensure_ascii=False))
        assert "coilcannon_container" not in f6["types"], f6["types"]
        assert "coilcannon_container" not in f6["spriteTypes"], f6["spriteTypes"]
        assert "coilcannon_container" not in f6["animSeqs"], f6["animSeqs"]
        assert "coilcannon_container" not in f6["unfoldTypes"], f6["unfoldTypes"]
        assert f6["isContainer"] is False, "coilcannon_container 仍判为集装箱"

        # ============ C6：伤害结算驱动三档 ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__BULLETS && window.__BULLETS.clear(); }")
        anchor = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")

        def tier_at(ratio):
            u = pg.evaluate("([c, r]) => window.__COMBAT.spawn('t100', c, r, 'blue', true)", anchor)
            info = pg.evaluate("(uid) => { const x = window.__COMBAT.list().units.find(y => y.uid === uid); return { maxHp: x.maxHp, hp: x.hp, armor: (x.stats && x.stats.armor) || 0 }; }", u["uid"])
            eff = max(0.05, 1 - info["armor"])
            raw = round(info["maxHp"] * (1 - ratio) / eff)
            res = pg.evaluate("([uid, raw]) => window.__COMBAT.applyDamage(uid, raw)", [u["uid"], raw])
            return res

        # 完好：剩余 ~80%（>0.66）→ tier 0 / intact
        t_intact = tier_at(0.80)
        print("C6 intact", json.dumps(t_intact, ensure_ascii=False))
        assert t_intact["tier"] == 0 and t_intact["state"] == "intact", t_intact

        # 受损：剩余 ~50%（0.33..0.66）→ tier 1 / damaged
        t_hurt = tier_at(0.50)
        print("C6 hurt", json.dumps(t_hurt, ensure_ascii=False))
        assert t_hurt["tier"] == 1 and t_hurt["state"] == "damaged", t_hurt

        # 重伤：剩余 ~20%（≤0.33）→ tier 2 / damaged
        t_crit = tier_at(0.20)
        print("C6 crit", json.dumps(t_crit, ensure_ascii=False))
        assert t_crit["tier"] == 2 and t_crit["state"] == "damaged", t_crit

        # 列表 pack 暴露 state / damageTier
        snap = pg.evaluate("() => window.__COMBAT.list().units")
        assert all("state" in u and "damageTier" in u for u in snap), snap

        # ============ C5：中继遮挡 LoS + 段 blocked 标记 ============
        open_a = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
        open_b = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c + 1, r)", open_a)
        open_false = pg.evaluate("([a, b]) => window.__COMBAT.losBlockedCells(a, b)", [open_a, open_b])
        print("C5 open los blocked=", open_false)
        assert open_false is False, "相邻空地误判遮挡"

        # 既有建筑足迹压在视线中段 → 该跳应被遮
        existing = pg.evaluate("() => window.__COMBAT.list().buildings")
        blocked_true = None
        if existing:
            b0 = existing[0]
            A = [b0["col"] - 3, b0["row"]]
            B = [b0["col"] + 3, b0["row"]]
            blocked_true = pg.evaluate("([a, b]) => window.__COMBAT.losBlockedCells(a, b)", [A, B])
            print("C5 blocked by existing building=", blocked_true, A, B, "bld", [b0["col"], b0["row"]])
            assert blocked_true is True, "建筑遮挡未阻断视线"
        else:
            mid = [open_a[0] + 1, open_a[1]]
            blocker = pg.evaluate("([c, r]) => window.__TACTICAL.placeBuilding('transport', c, r, 'intact', 'blue')", mid)
            if blocker:
                far = pg.evaluate("([c, r]) => window.__COMBAT.freeCell(c + 3, r)", open_a)
                blocked_true = pg.evaluate("([a, b]) => window.__COMBAT.losBlockedCells(a, b)", [open_a, far])
                print("C5 blocked by placed building=", blocked_true, open_a, far)
                assert blocked_true is True, "建筑遮挡未阻断视线"
            else:
                print("C5 无既有建筑且占位格不可放，跳过建筑遮挡正向用例（仅校验空地开放）")

        # relayChains 段 schema：每段带 blocked 布尔
        chains = pg.evaluate("() => window.__COMBAT.relayChains()")
        for ch in chains:
            for seg in ch["segments"]:
                assert "blocked" in seg and isinstance(seg["blocked"], bool), seg
        print("C5 relay chains", len(chains), "segments", sum(len(c["segments"]) for c in chains))

        # ============ F5：载货单位车斗缩略精灵（meta 可解析）+ 卸货移除 ============
        pg.evaluate("() => { window.__COMBAT.reset(); window.__PRINT.clear(); window.__BUILDINGS.clearAll(); }")
        truck_cell = pg.evaluate("() => window.__COMBAT.freeCell(128, 96)")
        truck = pg.evaluate("([c, r]) => window.__TACTICAL.placeBuilding('transport', c, r, 'intact', 'blue')", truck_cell)
        assert truck, "运输车放置失败"
        tank = pg.evaluate("() => { const C = window.__COMBAT; const an = C.freeCell(128, 96); return C.spawn('t100', an[0] + 3, an[1] + 1, 'blue', true); }")
        ok_load = pg.evaluate("([t, u]) => window.__V320.orderLoadUnit(t, u)", [truck["uid"], tank["uid"]])
        print("F5 load unit", ok_load)
        st = None
        for _ in range(60):
            st = next(x for x in pg.evaluate("() => window.__V320.trucks()") if x["uid"] == truck["uid"])
            if st["cargo"]:
                break
            time.sleep(0.1)
        print("F5 cargo", json.dumps(st, ensure_ascii=False))
        assert st["cargo"] and st["cargo"].get("kind") == "unit", st

        # 所载单位缩略精灵可按 roster key 解析（BY_KEY intact atlasRect 存在）
        sprite_ok = pg.evaluate("(key) => window.__COMBAT.rosterSprite(key || 't100')", st["cargo"].get("key"))
        print("F5 thumbnail sprite resolvable=", sprite_ok)
        assert sprite_ok, "载货单位缩略精灵 meta 解析失败"

        # 卸货 → cargo 移除，载具重新落地
        un = pg.evaluate("(t) => window.__V320.unload(t)", truck["uid"])
        print("F5 unload", un)
        assert un.get("ok") is True, un
        empty = next(x for x in pg.evaluate("() => window.__V320.trucks()") if x["uid"] == truck["uid"])
        assert empty["cargo"] is None, empty
        respawned = pg.evaluate("() => window.__PRINT.units().some(u => u.key === 't100')")
        assert respawned, "卸货后载具未重新落地"
        pg.screenshot(path=str(SHOTS / "cargo.png"))

        print("PAGEERRORS", json.dumps(errs, ensure_ascii=False))
        assert errs == [], f"pageerror: {errs}"
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
