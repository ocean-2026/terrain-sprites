#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.38.0 自检：分层 BODY / TURRET 双网格接线。

检查项：
  - READY 全局就绪；console.error / pageerror 必须为空（PAGE ERRORS = 0）；
  - __UNIT_LAYER_META__.units.length === 7；__UNIT_DIR_META__.units.length === 9；
    __UNITS.version === '3.38.0'；__UNIT_LAYER__.ready() === true；
  - 7 台分层单位 frameFor 非空（落 BL + TL）；c67 / p79 / transport frameFor 为 null
    （走 dir / 旧帧回退，不进新层）；
  - spawn 分层单位后 bodyCount === turretCount 且 ≥1；dir 层 / 旧单帧层不重复挂出；
  - layer meta 注入 JSON 与磁盘一致；图集解码后尺寸与 meta 一致（webp 重编码，记录 payload md5）；
  - 截图 shots/v338/ 全景 + 分层单位裁图。
"""
import base64
import hashlib
import io
import json
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
UG = ROOT / "build" / "units_game"
HTML = ROOT / "tactical_grid_v3.html"
SHOTS = ROOT / "shots" / "v338"
SHOTS.mkdir(parents=True, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
READY = "window.__TACTICAL && window.__UNITS && window.__ANIM && window.__ANIM.ready() && window.__FOG && window.__MAPGEN"

LAYER_KEYS = ["p130", "t100", "lancex", "a7", "t09", "490m", "coilgun"]
FALLBACK_KEYS = ["c67", "p79", "transport"]


def wait_until(pg, expr, timeout=20.0, step=0.25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pg.evaluate(expr):
            return True
        time.sleep(step)
    raise AssertionError("timeout waiting for: " + expr)


def main():
    errs = []
    # 磁盘 meta / 图集基准
    disk_meta = json.loads((UG / "unit_layer_meta.json").read_text(encoding="utf-8"))
    disk_png = (UG / "unit_layer_atlas.png").read_bytes()
    png_md5 = hashlib.md5(disk_png).hexdigest()
    im = Image.open(io.BytesIO(disk_png))
    w, h = im.size
    webp_buf = io.BytesIO()
    im.save(webp_buf, "WEBP", quality=76, lossless=False)
    webp_md5 = hashlib.md5(webp_buf.getvalue()).hexdigest()

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=ARGS)
        pg = b.new_page(viewport={"width": 1440, "height": 820})
        pg.on("console", lambda m: errs.append("console.error: " + m.text[:300]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:400]))
        pg.goto("file://" + str(HTML))
        pg.wait_for_function(READY, timeout=40000)

        # ---- 1) meta / version / ready ----
        info = pg.evaluate("""() => ({
          layerN: window.__UNIT_LAYER_META__ ? window.__UNIT_LAYER_META__.units.length : -1,
          dirN: window.__UNIT_DIR_META__ ? window.__UNIT_DIR_META__.units.length : -1,
          ver: window.__UNITS.version,
          layerApi: !!window.__UNIT_LAYER__,
          layerReady: !!(window.__UNIT_LAYER__ && window.__UNIT_LAYER__.ready()),
          dirApi: !!window.__UNIT_DIR__,
        })""")
        print("init:", json.dumps(info, ensure_ascii=False))
        assert info["layerN"] == 7, info
        assert info["dirN"] == 9, info
        assert info["ver"] == "3.38.0", info["ver"]
        assert info["layerApi"] and info["dirApi"], info
        wait_until(pg, "window.__UNIT_LAYER__.ready() === true", timeout=15.0)

        # ---- 2) meta JSON 与磁盘一致（深比较注入文本） ----
        injected = pg.evaluate("() => window.__UNIT_LAYER_META__")
        assert injected == disk_meta, "layer meta 注入与磁盘不一致"
        print("meta matches disk: OK")

        # ---- 3) 选帧 / 回退抽查 ----
        fb = pg.evaluate("""() => {
          const out = { layer: {}, fallback: {} };
          for (const k of %LAYER_KEYS%) out.layer[k] = !!window.__UNIT_LAYER__.frameFor(k, { team: 'blue', hp: 300, maxHp: 300 }, 0);
          for (const k of %FB_KEYS%) out.fallback[k] = window.__UNIT_LAYER__.frameFor(k, { team: 'blue', hp: 300, maxHp: 300 }, 0);
          return out;
        }""".replace("%LAYER_KEYS%", json.dumps(LAYER_KEYS)).replace("%FB_KEYS%", json.dumps(FALLBACK_KEYS)))
        print("frame layer:", json.dumps(fb["layer"], ensure_ascii=False))
        print("frame fallback:", json.dumps(fb["fallback"], ensure_ascii=False))
        for k in LAYER_KEYS:
            assert fb["layer"][k] is True, k
        for k in FALLBACK_KEYS:
            assert fb["fallback"][k] is None, k

        # ---- 4) 找空地 spawn 分层单位 ----
        cell = pg.evaluate("""() => {
          const MAP = window.__TACTICAL.MAP;
          const occ = new Set();
          for (const x of window.__UNITS.buildings()) occ.add(x.col + ',' + x.row);
          for (const u of window.__PRINT.units()) occ.add(u.col + ',' + u.row);
          for (let r = 0; r < MAP.rows; r++) for (let c = 0; c < MAP.cols; c++) {
            const m = MAP.mat[r * MAP.cols + c];
            if (m === 0 || m === 2) continue;
            if (MAP.slope && MAP.slope[r * MAP.cols + c]) continue;
            if (occ.has(c + ',' + r)) continue;
            return [c, r];
          }
          return null;
        }""")
        assert cell, "no free cell"
        spawned = []
        spawn_uids = []
        for k in LAYER_KEYS:
            r = pg.evaluate("([k, c, r]) => window.__PRINT.spawn(k, c, r)", [k, cell[0], cell[1]])
            if r and r.get("uid"):
                spawned.append(k); spawn_uids.append(r["uid"])
                # 换一块空地，避免叠格
                cell = pg.evaluate("""() => {
                  const MAP = window.__TACTICAL.MAP;
                  const occ = new Set();
                  for (const x of window.__UNITS.buildings()) occ.add(x.col + ',' + x.row);
                  for (const u of window.__PRINT.units()) occ.add(u.col + ',' + u.row);
                  for (let r = 0; r < MAP.rows; r++) for (let c = 0; c < MAP.cols; c++) {
                    if (occ.has(c + ',' + r)) continue;
                    const m = MAP.mat[r * MAP.cols + c];
                    if (m === 0 || m === 2) continue;
                    if (MAP.slope && MAP.slope[r * MAP.cols + c]) continue;
                    return [c, r];
                  }
                  return null;
                }""")
                if not cell:
                    break
        time.sleep(0.6)
        layers = pg.evaluate("""() => ({
          body: window.__UNIT_LAYER__.bodyCount(),
          turret: window.__UNIT_LAYER__.turretCount(),
          dir: window.__UNIT_DIR__.layerCount(),
          old: window.__PRINT.layerCount(),
          units: window.__PRINT.units().map(u => ({ key: u.key, col: u.col, row: u.row })),
        })""")
        print("layers:", json.dumps(layers, ensure_ascii=False))
        assert layers["body"] == layers["turret"], "body/turret 计数不一致"
        assert layers["body"] >= 1, layers
        # 分层单位不应落到旧单帧层
        assert layers["old"] == 0, layers

        # ---- 5) 图集解码尺寸核对（webp 注入） ----
        url = pg.evaluate("() => window.__UNIT_LAYER_ATLAS_URL__")
        assert url.startswith("data:image/webp;base64,"), url[:50]
        payload = base64.b64decode(url.split(",", 1)[1])
        payload_md5 = hashlib.md5(payload).hexdigest()
        dims = Image.open(io.BytesIO(payload)).size
        print(f"atlas png md5={png_md5} webp md5={webp_md5} payload md5={payload_md5} dims={dims} meta=({w},{h})")
        assert payload_md5 == webp_md5, "注入 webp payload 与重编码不一致"
        assert dims == (w, h), "图集解码尺寸与 meta 不一致"

        # ---- 6) 截图：揭开战争迷雾，对准首个 spawn 的分层单位，全景 + 裁图 ----
        pg.evaluate("""() => {
          window.__FOG_SHADE__ = () => 1;
          if (window.__FOG && window.__FOG.sub) { window.__FOG.sub.fill(2); window.__FOG.state.fill(2); window.__FOG.recompute && window.__FOG.recompute(); }
          const T = window.__TACTICAL;
          const uid = %UIDS%[0];
          const u = window.__PRINT.units().find(q => q.uid === uid) || window.__PRINT.units().find(q => %LAYER_KEYS%.includes(q.key)) || window.__PRINT.units()[0];
          const HW = T.MAP.cols / 2, HD = T.MAP.rows / 2;
          if (T.panTarget && u) { T.panTarget.set(u.col + 0.5 - HW, 0, u.row + 0.5 - HD); T.updateCamera && T.updateCamera(); }
        }""".replace("%UIDS%", json.dumps(spawn_uids)).replace("%LAYER_KEYS%", json.dumps(LAYER_KEYS)))
        time.sleep(0.8)
        pg.screenshot(path=str(SHOTS / "v338_layers_full.png"))
        pos = pg.evaluate("""() => {
          const T = window.__TACTICAL;
          const uid = %UIDS%[0];
          const u = window.__PRINT.units().find(q => q.uid === uid) || window.__PRINT.units().find(q => %LAYER_KEYS%.includes(q.key)) || window.__PRINT.units()[0];
          const p = T.tileToScreen(u.col, u.row);
          return { x: p.x, y: p.y, vp: [innerWidth, innerHeight] };
        }""".replace("%UIDS%", json.dumps(spawn_uids)).replace("%LAYER_KEYS%", json.dumps(LAYER_KEYS)))
        print("unit screen pos:", pos)
        cx = max(0, min(pos["x"] - 130, pos["vp"][0] - 260))
        cy = max(0, min(pos["y"] - 100, pos["vp"][1] - 200))
        pg.screenshot(path=str(SHOTS / "v338_layer_unit.png"),
                      clip={"x": cx, "y": cy, "width": 260, "height": 200})

        # ---- 7) 错误断言 ----
        assert not errs, errs
        print(f"OK: v338 self-check passed, body={layers['body']} turret={layers['turret']} dir={layers['dir']} old={layers['old']} spawned={spawned}")
        b.close()


if __name__ == "__main__":
    main()
