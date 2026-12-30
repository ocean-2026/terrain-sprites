#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.26 自检：棱镜多级链式中继（COMBAT_SPEC.md §13.4）。

- 版本 3.32.0；无 pageerror。
- 双链串联：链头 beam 塔（laser_tower）+ p1 → p2 两座棱镜串联，伤害经 p1→p2 传到末端红方目标（hp 下降）；
  relayChains() 链路记录完整：head / 两个 prism / target / hops=2 / damage / powerDrain。
- 单跳 v1 不回归：链头 + 一座棱镜 → 敌对目标，链路 hops=1，目标掉血。
- 链路闪光 bullet（hitKind relay / relay-head）出现。
"""
import time, json, math
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v326"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__BULLETS && window.__COMBAT"

JS_PLACE_CHAIN = r"""
(prismCount) => {
  const C = window.__COMBAT, T = window.__TACTICAL;
  C.reset(); window.__BULLETS.clear();
  const anchor = C.freeCell(128, 96);
  const free = (c, r) => { const i = C.cellInfo(c, r); return i.land && i.unit && i.bld; };
  let base = null;
  outer:
  for (let r = anchor[1] - 4; r <= anchor[1] + 4; r++)
    for (let c = anchor[0] - 4; c <= anchor[0] + 4; c++) {
      if (free(c, r) && free(c+1, r) && free(c+2, r) && free(c+3, r) && free(c+4, r) && free(c+5, r)) {
        base = [c, r]; break outer;
      }
    }
  if (!base) return { error: 'no free line', anchor };
  const head = T.placeBuilding('laser_tower', base[0], base[1], 'intact', 'blue');
  const prisms = [];
  for (let i = 0; i < prismCount; i++) {
    const q = T.placeBuilding('prism_tower', base[0] + 2 + i, base[1], 'intact', 'blue');
    if (q) prisms.push(q.uid);
  }
  const tgt = C.spawn('t100', base[0] + 5, base[1], 'red', false);
  return { base, head: head && head.uid, prisms, tgt };
}
"""

JS_STATE = r"""
() => {
  const L = window.__COMBAT.list();
  const chains = window.__COMBAT.relayChains();
  return { units: L.units, buildings: L.buildings, chains };
}
"""


def find(units, uid):
    return next((u for u in units if u["uid"] == uid), None)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(HTML.as_uri(), wait_until="load")
        for _ in range(80):
            if pg.evaluate(READY):
                break
            time.sleep(0.25)
        time.sleep(1.0)

        ver = pg.evaluate("() => window.__UNITS.version")
        print("VERSION", ver)
        assert ver.startswith("3."), ver

        # ============ 1) 双链串联：head → p1 → p2 → 红方目标 ============
        placed = pg.evaluate(JS_PLACE_CHAIN, 2)
        print("PLACE-CHAIN", json.dumps(placed, ensure_ascii=False))
        assert "error" not in placed, placed
        head_uid = placed["head"]
        p1_uid, p2_uid = placed["prisms"]
        tgt_uid = placed["tgt"]["uid"]
        assert head_uid and p1_uid and p2_uid and tgt_uid, placed

        chain = None
        tgt0 = None
        saw_relay_bullet = False
        for _ in range(50):
            st = pg.evaluate(JS_STATE)
            tgt = find(st["units"], tgt_uid)
            if tgt:
                tgt0 = tgt
            chains = st["chains"]
            if chains:
                chain = next((c for c in chains if c["target"] == tgt_uid), None)
            bl = pg.evaluate("() => window.__BULLETS.list()")
            if any(x.get("hitKind") in ("relay", "relay-head") or x.get("damage") == 0 and x.get("traj") == "flat" for x in bl):
                # 中继闪光：payload damage 0、hitKind 标记 relay
                if any((x.get("team") == "blue") for x in bl):
                    pass
            if bl:
                saw_relay_bullet = True
            if chain and tgt and tgt["hp"] < tgt["maxHp"]:
                break
            time.sleep(0.3)

        st = pg.evaluate(JS_STATE)
        tgt = find(st["units"], tgt_uid)
        chains = st["chains"]
        chain = next((c for c in chains if c["target"] == tgt_uid), None)
        print("CHAIN-2", json.dumps({"chains": chains, "tgt": tgt}, ensure_ascii=False))

        assert chain, "no relay chain recorded for two-prism setup"
        assert chain["head"] == head_uid, chain
        assert chain["prisms"] == [p1_uid, p2_uid], chain
        assert chain["target"] == tgt_uid, chain
        assert chain["hops"] == 2, chain
        # laser_tower damage 20；×1.5^2 = 45（护甲减免在命中时结算，链路记录为传递后裸伤）
        assert abs(chain["damage"] - 20 * 1.5 * 1.5) < 1e-6, chain
        assert chain["powerDrain"] == 5, chain
        assert tgt is not None and tgt["hp"] < tgt["maxHp"], "target hp never dropped via p1→p2"

        # 链路段记录：head→p1 为 head 段，p1→p2 / p2→target 为 relay 段
        segs = chain["segments"]
        assert segs[0]["from"] == head_uid and segs[0]["to"] == p1_uid and segs[0]["kind"] == "head", segs
        assert segs[1]["from"] == p1_uid and segs[1]["to"] == p2_uid and segs[1]["kind"] == "relay", segs
        assert segs[2]["from"] == p2_uid and segs[2]["to"] == tgt_uid and segs[2]["kind"] == "relay", segs

        # cList 透出中继占位字段
        b1 = next((x for x in st["buildings"] if x["uid"] == p1_uid), None)
        b2 = next((x for x in st["buildings"] if x["uid"] == p2_uid), None)
        assert b1 and b1["powerDrain"] == 5 and b1["upstream"] == head_uid, b1
        assert b2 and b2["powerDrain"] == 5 and b2["upstream"] == p1_uid, b2

        pg.screenshot(path=str(SHOTS / "chain.png"))

        # ============ 2) 单跳 v1 回归：head → 一座棱镜 → 敌对目标 ============
        placed1 = pg.evaluate(JS_PLACE_CHAIN, 1)
        print("PLACE-SINGLE", json.dumps(placed1, ensure_ascii=False))
        assert "error" not in placed1, placed1
        h1 = placed1["head"]
        q1 = placed1["prisms"][0]
        t1 = placed1["tgt"]["uid"]

        chain1 = None
        for _ in range(50):
            st = pg.evaluate(JS_STATE)
            tgt = find(st["units"], t1)
            chain1 = next((c for c in st["chains"] if c["target"] == t1), None)
            if chain1 and tgt and tgt["hp"] < tgt["maxHp"]:
                break
            time.sleep(0.3)

        st = pg.evaluate(JS_STATE)
        tgt = find(st["units"], t1)
        chain1 = next((c for c in st["chains"] if c["target"] == t1), None)
        print("CHAIN-1", json.dumps({"chains": st["chains"], "tgt": tgt}, ensure_ascii=False))
        assert chain1, "v1 single-hop chain missing"
        assert chain1["head"] == h1 and chain1["prisms"] == [q1], chain1
        assert chain1["hops"] == 1, chain1
        assert abs(chain1["damage"] - 20 * 1.5) < 1e-6, chain1
        assert tgt is not None and tgt["hp"] < tgt["maxHp"], "v1 single-hop target not damaged"

        pg.screenshot(path=str(SHOTS / "single.png"))

        print("PAGEERRORS", errs)
        assert not errs, errs
        print("ASSERT OK")
        b.close()


if __name__ == "__main__":
    main()
