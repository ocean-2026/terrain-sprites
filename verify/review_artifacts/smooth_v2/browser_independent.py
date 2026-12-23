#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立浏览器复测（不复用 verify 断言）：桌面 1440×820 + 手机 390×844。
加载解压副本 tactical_grid_v2.html；检查 console、预置、BUILD 列表、level、图集、
放置/拦截/拆除/损坏 API、小地图标记、手机触摸落子。证据写入 evidence/。"""
import os, json, time
from playwright.sync_api import sync_playwright

CLEAN = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review/cleanroom/terrain-sprites"
HTML = "file://" + os.path.join(CLEAN, "tactical_grid_v2.html")
WORK = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review"
SHOTS = os.path.join(WORK, "evidence", "shots")
os.makedirs(SHOTS, exist_ok=True)
CHROME = "/opt/vm/preinstall/ms-playwright/chromium-1169/chrome-linux/chrome"
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
os.environ.pop("PLAYWRIGHT_DRIVER_PATH", None)

report = {"desktop": {}, "mobile": {}, "console_errors": []}
checks = []

def check(tag, ok, detail=""):
    checks.append({"tag": tag, "ok": bool(ok), "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + tag + " — " + str(detail)[:220])

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, args=ARGS)
    # ---------- desktop ----------
    ctx = browser.new_context(viewport={"width": 1440, "height": 820})
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:200]))
    pg.goto(HTML)
    pg.wait_for_function("window.__TACTICAL && window.__TACTICAL.MAP && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH", timeout=30000)
    time.sleep(1.2)
    E = lambda js, arg=None: pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)

    meta = E("""() => { const B=window.__BUILDINGS, S=window.__SMOOTH, F=window.__FUSION;
      const items=[...document.querySelectorAll('#build-grid .build-item')].map(e=>e.dataset.type);
      return {level:S.level, ver:S.version, pipeline:S.pipeline, fixed:S.fixedMinimap,
        metaVer:B.meta.version, metaLevel:B.meta.smooth&&B.meta.smooth.level,
        atlasW:B.atlas.w, atlasH:B.atlas.h, tcount:B.typeList.length, items,
        stats:B.stats(), fstats:F.stats(), types:B.typeList.map(t=>t.type||t),
        style:document.getElementById('ro-style').textContent,
        status:document.getElementById('ro-status').textContent,
        ro:[document.getElementById('ro-buildings').textContent, document.getElementById('ro-bldstates').textContent]}; }""")
    report["desktop"]["meta"] = meta
    check("d.console_errors", len(errs) == 0, errs)
    check("d.smooth_level_light", meta["level"] == "light" and meta["metaLevel"] == "light" and meta["metaVer"] == "2.0.0",
          f"level={meta['level']} metaLevel={meta['metaLevel']} ver={meta['metaVer']}")
    check("d.atlas_size", meta["atlasW"] == 2048 and meta["atlasH"] == 1640, f"{meta['atlasW']}x{meta['atlasH']}")
    check("d.type_list_14", meta["tcount"] == 14 and len(meta["items"]) == 14, f"types={meta['tcount']} items={len(meta['items'])}")
    want = sorted(['turret','missile_turret','radar','power_plant','barracks','depot','repair_bay','extractor','hq','factory','helipad','refinery','fusion_ring','fusion_titan'])
    check("d.build_items_match", sorted(meta["items"]) == want, f"items={meta['items']}")
    check("d.preset_base", meta["stats"]["total"] == 14 and meta["stats"]["cells"] == 29 and meta["stats"]["types"] == 14
          and meta["stats"]["intact"] == 14 and meta["stats"]["damaged"] == 0, meta["stats"])
    check("d.fusion_preset", meta["fstats"]["total"] == 2 and meta["fstats"]["byType"] == {"fusion_titan":1,"fusion_ring":1}, meta["fstats"])
    check("d.style_text", meta["style"] == "SMOOTH v2 · light", meta["style"])
    check("d.footer_text", "12 BUILDINGS + 2 REACTORS" in meta["status"], meta["status"])

    # minimap intact
    mm = E("""() => { const cv=document.getElementById('minimap'); const d=cv.getContext('2d').getImageData(0,0,cv.width,cv.height).data;
      const W=cv.width,H=cv.height; let cyan=0,orange=0,yellow=0,border=0; let minx=W,maxx=0,miny=H,maxy=0;
      for(let y=0;y<H;y++)for(let x=0;x<W;x++){const i=(y*W+x)*4; if(d[i+3]<200) continue; const r=d[i],g=d[i+1],b=d[i+2]; let hit=false;
        if(r<90&&g>170&&b>200){cyan++;hit=true;} else if(r>220&&g>=100&&g<=200&&b<130){orange++;hit=true;} else if(r>220&&g>=190&&b<120){yellow++;hit=true;}
        if(hit){ if(x===0||y===0||x===W-1||y===H-1) border++; if(x<minx)minx=x; if(x>maxx)maxx=x; if(y<miny)miny=y; if(y>maxy)maxy=y; }}
      return {W,H,cyan,orange,yellow,border,bbox:[minx,miny,maxx,maxy],n:window.__BUILDINGS.buildings.length}; }""")
    report["desktop"]["minimap_intact"] = mm
    check("d.minimap_markers", mm["n"] == 14 and mm["cyan"] >= 14 and mm["orange"] == 0 and mm["border"] == 0, mm)
    pg.screenshot(path=os.path.join(SHOTS, "desktop_initial.png"))
    # minimap crop
    mm_box = E("""() => { const cv=document.getElementById('minimap'); const r=cv.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height}; }""")
    pg.screenshot(path=os.path.join(SHOTS, "desktop_minimap.png"), clip=mm_box)

    # ---- place fusion_titan 2x2 ----
    pg.click('#build-grid .build-item[data-type="fusion_titan"]'); time.sleep(0.35)
    spot = E("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
      for(let r=60;r<150;r++) for(let c=95;c<170;c++){ if(!B.canPlaceAt('fusion_titan',c,r).ok) continue; const p=B.tileToScreen(c,r);
        if(p.x<rect.left+120||p.x>rect.right-240||p.y<rect.top+200||p.y>rect.bottom-160) continue;
        const s=B.screenOf({type:'fusion_titan',state:'intact',accent:'blue',col:c,row:r,level:0,size:[2,2]}); let clash=false;
        for(const b of B.buildings){const q=B.screenOf(b); if(s.x<q.x+q.w&&q.x<s.x+s.w&&s.y<q.y+q.h&&q.y<s.y+s.h) clash=true;}
        if(!clash) out.push({c,r,x:p.x,y:p.y}); }
      out.sort((a,b)=>Math.abs(a.x-(rect.left+360))+Math.abs(a.y-(rect.top+430))-Math.abs(b.x-(rect.left+360))-Math.abs(b.y-(rect.top+430))); return out[0]||null; }""")
    check("d.free_spot_found", spot is not None, spot)
    if spot:
        pg.mouse.move(spot["x"], spot["y"]); time.sleep(0.6)
        g = E("""() => ({ghost:window.__BUILDINGS.ghostState, bp:window.__BUILDINGS.bpMesh.visible,
          tgt:document.getElementById('r-bld').textContent, st:document.getElementById('r-bldstate').textContent,
          fp:document.getElementById('r-bldfp').textContent})""")
        check("d.ghost_blueprint", bool(g["ghost"]) and g["ghost"]["ok"] and g["ghost"]["spriteId"]=="fusion_titan_intact"
              and g["bp"] and "OK" in g["st"] and "BLUEPRINT" in g["st"], g)
        pg.screenshot(path=os.path.join(SHOTS, "desktop_blueprint.png"), clip=E("""()=>{const r=window.__TACTICAL.renderer.domElement.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height};}"""))
        n0 = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot["x"], spot["y"]); time.sleep(0.6)
        pl = E("""() => { const B=window.__BUILDINGS; const b=B.buildings[B.buildings.length-1];
          return {n:B.buildings.length, type:b.type, col:b.col, row:b.row, size:b.size, state:b.state,
            stats:B.stats(), fstats:window.__FUSION.stats(), sid:B.spriteId(b.type,b.state,b.accent)}; }""")
        check("d.place_2x2", pl["n"] == n0+1 and pl["type"]=="fusion_titan" and pl["stats"]["total"]==15 and pl["stats"]["cells"]==33
              and pl["fstats"]["total"]==3 and pl["sid"]=="fusion_titan_intact", pl)
        # occupied re-click
        pg.mouse.move(spot["x"], spot["y"]); time.sleep(0.5)
        occ = E("() => ({ghost:window.__BUILDINGS.ghostState, st:document.getElementById('r-bldstate').textContent, status:document.getElementById('ro-status').textContent})")
        n1 = E("() => window.__BUILDINGS.buildings.length")
        pg.mouse.click(spot["x"], spot["y"]); time.sleep(0.4)
        n2 = E("() => window.__BUILDINGS.buildings.length")
        check("d.occupied_blocked", bool(occ["ghost"]) and not occ["ghost"]["ok"] and occ["ghost"]["reason"]=="OCCUPIED"
              and "OCCUPIED" in occ["st"] and n2==n1, {"ghost":occ["ghost"],"st":occ["st"],"n":f"{n1}->{n2}"})
        # demolish placed titan via API
        dem = E("""() => { const B=window.__BUILDINGS; const b=B.buildings.find(x=>x.type==='fusion_titan'&&x.col===%d&&x.row===%d);
          if(!b) return {found:false}; B.demolishAt(b.col,b.row); return {found:true, stats:B.stats(), fstats:window.__FUSION.stats()}; }""" % (spot["c"], spot["r"]))
        check("d.demolish_restores", dem["found"] and dem["stats"]["total"]==14 and dem["stats"]["cells"]==29 and dem["fstats"]["total"]==2, dem)
        pg.keyboard.press("Escape"); time.sleep(0.3)

    # damage API
    dmg = E("""() => { const B=window.__BUILDINGS, F=window.__FUSION;
      const t=B.buildings.find(x=>x.type==='fusion_titan');
      F.setBuildingDamage(t.uid,'damaged_l1'); const l1=B.spriteId('fusion_titan', B.buildings.find(x=>x.uid===t.uid).state, 'blue');
      F.setBuildingDamage(t.uid,'damaged'); const l3=B.spriteId('fusion_titan', B.buildings.find(x=>x.uid===t.uid).state, 'blue');
      F.setBuildingDamage(t.uid,'intact'); const ok=B.spriteId('fusion_titan', B.buildings.find(x=>x.uid===t.uid).state, 'blue');
      return {l1,l3,ok}; }""")
    check("d.damage_api_levels", dmg["l1"]=="fusion_titan_damaged_l1" and dmg["l3"]=="fusion_titan_damaged" and dmg["ok"]=="fusion_titan_intact", dmg)

    # legality reasons
    leg = E("""() => { const B=window.__BUILDINGS; const seen={};
      for(let r=0;r<192;r++) for(let c=0;c<256;c++){ const res=B.canPlaceAt('fusion_ring',c,r); if(!res.ok&&!seen[res.reason]) seen[res.reason]=[c,r]; }
      const out=B.canPlaceAt('fusion_ring',255,192); return {seen, out:out.reason}; }""")
    check("d.legality_reasons", {"WATER","ROAD"} <= set(leg["seen"]) and leg["out"]=="OUT OF MAP", {k:leg["seen"][k] for k in sorted(leg["seen"])})

    # ---------- mobile ----------
    mctx = browser.new_context(viewport={"width":390,"height":844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mpg = mctx.new_page()
    merr = []
    mpg.on("console", lambda m: merr.append(m.text[:200]) if m.type == "error" else None)
    mpg.on("pageerror", lambda e: merr.append("PAGEERROR " + str(e)[:200]))
    mpg.goto(HTML)
    mpg.wait_for_function("window.__TACTICAL && window.__BUILDINGS && window.__BUILDINGS.atlas.ready() && window.__FUSION && window.__SMOOTH", timeout=30000)
    time.sleep(1.2)
    m0 = mpg.evaluate("""() => { const B=window.__BUILDINGS; const items=[...document.querySelectorAll('#build-grid .build-item')].map(e=>e.dataset.type);
      return {items:items.length, stats:B.stats(), style:document.getElementById('ro-style').textContent,
        docW:document.scrollingElement.scrollWidth, inner:innerWidth, bodyW:document.body.scrollWidth}; }""")
    report["mobile"]["initial"] = m0
    check("m.no_horizontal_overflow", m0["docW"] <= 390 and m0["bodyW"] <= 390, m0)
    check("m.items_14", m0["items"]==14 and m0["stats"]["total"]==14, m0)
    check("m.style", m0["style"]=="SMOOTH v2 · light", m0["style"])
    # touch place ring
    mpg.click('#build-grid .build-item[data-type="fusion_ring"]'); time.sleep(0.35)
    mspot = mpg.evaluate("""() => { const B=window.__BUILDINGS, T=window.__TACTICAL; const rect=T.renderer.domElement.getBoundingClientRect(); const out=[];
      for(let r=55;r<150;r++) for(let c=90;c<170;c++){ if(!B.canPlaceAt('fusion_ring',c,r).ok) continue; const p=B.tileToScreen(c,r);
        if(p.x<rect.left+40||p.x>rect.right-40||p.y<rect.top+120||p.y>rect.bottom-100) continue; out.push({c,r,x:p.x,y:p.y}); }
      return out[0]||null; }""")
    if mspot:
        mpg.touchscreen.tap(mspot["x"], mspot["y"]); time.sleep(0.6)
        m1 = mpg.evaluate("""() => { const B=window.__BUILDINGS; return {n:B.buildings.length, stats:B.stats(), mode:B.buildMode, fstats:window.__FUSION.stats()}; }""")
        check("m.touch_place_ring", m1["n"]==15 and m1["stats"]["cells"]==30 and m1["fstats"]["total"]==3 and m1["mode"] is None, m1)
    else:
        check("m.touch_place_ring", False, "no free ring spot")
    check("m.console_errors", len(merr)==0, merr)
    mpg.screenshot(path=os.path.join(SHOTS, "mobile.png"))
    report["mobile"]["errors"] = merr
    report["desktop"]["errors"] = errs
    browser.close()

report["checks"] = checks
report["passed"] = sum(1 for c in checks if c["ok"])
report["total"] = len(checks)
report["failed"] = [c["tag"] for c in checks if not c["ok"]]
out = os.path.join(WORK, "evidence", "browser_review.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
print(f"\n=== browser independent: {report['passed']}/{report['total']} passed; failed={report['failed']} ===")
print("evidence:", out)
