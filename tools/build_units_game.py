#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID // UNITS v3.4 构建脚本（建造场 / 打印工厂 + 2 折叠集装箱 + 游戏内展开动画 + 空投建造场箱）。

基座：git 5793d10:tactical_grid_v3_yard.html（SMOOTH v3 运行时 + 地形 v6 + three.js 0.160.0）。
改动（全部为确定性字符串替换，每处断言唯一命中）：
  1) __BUILDING_META__ / __BUILDINGS_ATLAS_URL__  → 新 5 类 30 精灵（build/units_game/）
  2) __ANIM_META__ / __ANIM_ATLAS_URL__            → 80 帧折叠→展开动画图集（8 列网格 webp）
  3) 动画层着色器：aFrame → (col,row) 网格寻址（uFrameCols）；去掉占位色实时换色（帧为蓝方整帧）
  4) 状态机：容器 b.unfoldT != null 时静态层隐藏（零缩放矩阵）、动画层播 unfold 序列、
     播完（frames/fps 秒）在 v3Tick 内把容器就地「升级」为目标建筑类型并重建；容器放置即自动展开
  5) 预置/重置基地 = [载具装配厂(2×2), 建造场·折叠集装箱(4×4), 打印厂·折叠集装箱(2×2)]（加载即演示展开）
  6) #animctl 改为：▶ 重播展开 / + 放置集装箱一对 / STATE 完好↔受损；window.__UNITS 自检 API
用法：python3 tools/build_units_game.py [--base PATH]
"""
import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UG = ROOT / "build" / "units_game"
BUILD = ROOT / "build"
OUT = ROOT / "tactical_grid_v3.html"
BASE_REV = "5793d10:tactical_grid_v3_yard.html"


def rep(s, old, new, cnt=1, label=""):
    c = s.count(old)
    assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
    return s.replace(old, new)


def cut(s, a, b, new, label=""):
    i = s.find(a); assert i >= 0 and s.count(a) == 1, f"[{label}] start anchor"
    j = s.find(b, i); assert j > i, f"[{label}] end anchor"
    return s[:i] + new + s[j:]


def load_base(base):
    if base:
        return Path(base).read_text(encoding="utf-8")
    r = subprocess.run(["git", "show", BASE_REV], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise SystemExit("git show 失败: " + r.stderr.decode()[:200])
    return r.stdout.decode("utf-8")


def durl(p, mime):
    return f"data:{mime};base64," + base64.b64encode(Path(p).read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=None)
    args = ap.parse_args()
    s = load_base(args.base)
    bmj = json.loads((UG / "building_meta.json").read_text(encoding="utf-8"))
    # v3.3：丢弃载具装配厂（只保留 建造场 / 打印工厂 / 两套折叠集装箱 = 4 类 24 精灵）
    bmj["types"] = [t for t in bmj["types"] if t["type"] != "vehicle_factory"]
    bmj["sprites"] = [sp for sp in bmj["sprites"] if sp["type"] != "vehicle_factory"]
    bmj["atlas"]["spriteCount"] = len(bmj["sprites"]); bmj["atlas"]["typeCount"] = len(bmj["types"])
    bmj["atlas"]["blueSprites"] = sum(1 for sp in bmj["sprites"] if sp.get("variant") == "blue")
    bmj["atlas"]["redSprites"] = sum(1 for sp in bmj["sprites"] if sp.get("variant") == "red")
    bmj["atlas"]["placeholderSprites"] = sum(1 for sp in bmj["sprites"] if sp.get("variant") == "placeholder")
    bmeta = json.dumps(bmj, ensure_ascii=False)
    ameta = (UG / "unfold_game_anim_meta.json").read_text(encoding="utf-8")
    b_url = durl(UG / "building_atlas.png", "image/png")
    a_url = durl(UG / "unfold_game_atlas.webp", "image/webp")
    para_meta = json.dumps(json.loads((UG / "para_meta.json").read_text(encoding="utf-8")), ensure_ascii=False)
    para_url = durl(UG / "para_yard.png", "image/png")
    # 地形 v6 图集：随 gen_terrain_atlas.py 刷新（贴图 + 材质名义色）
    terr_url = durl(BUILD / "terrain_atlas.png", "image/png")
    terr_meta = json.loads((BUILD / "terrain_atlas.json").read_text(encoding="utf-8"))

    # ---------- 1) 数据块（各占一整行，行尾 </script>） ----------
    lines = s.split("\n")
    def repl_prefix(prefix, newline):
        idx = [i for i, l in enumerate(lines) if l.startswith("<script>" + prefix)]
        assert len(idx) == 1, f"{prefix} hits {len(idx)}"
        lines[idx[0]] = "<script>" + newline
    repl_prefix("window.__BUILDING_META__ = ", "window.__BUILDING_META__ = " + bmeta + ";</script>")
    repl_prefix("window.__BUILDINGS_ATLAS_URL__ = ", 'window.__BUILDINGS_ATLAS_URL__ = "' + b_url + '";</script>')
    repl_prefix("window.__ANIM_META__ = ", "window.__ANIM_META__ = " + ameta + ";</script>")
    repl_prefix("window.__ANIM_ATLAS_URL__ = ", 'window.__ANIM_ATLAS_URL__ = "' + a_url + '";</script>')
    repl_prefix("window.__ATLAS_URL__ = ", 'window.__ATLAS_URL__ = "' + terr_url + '";</script>')
    s = "\n".join(lines)

    # 同步地形材质名义色（小地图 / MAT_COLOR）：按 id 覆盖 base-yard ATLAS_META.materials.color
    _tc = {m["id"]: m["color"] for m in terr_meta["materials"]}
    _mi = s.find("const ATLAS_META =")
    assert _mi >= 0, "ATLAS_META anchor"
    _mj = s.find("{", _mi)
    _depth = 0; _mk = _mj
    while _mk < len(s):
        if s[_mk] == "{": _depth += 1
        elif s[_mk] == "}":
            _depth -= 1
            if _depth == 0: break
        _mk += 1
    _tmeta = json.loads(s[_mj:_mk + 1])
    for _m in _tmeta["materials"]:
        if _m["id"] in _tc: _m["color"] = _tc[_m["id"]]
    s = s[:_mj] + json.dumps(_tmeta, ensure_ascii=False, separators=(",", ":")) + s[_mk + 1:]

    # ---------- 2) UI 静态文案 ----------
    s = rep(s, "<title>TACTICAL GRID // SMOOTH v3 · ANIM</title>",
            "<title>TACTICAL GRID // UNITS v3.4 · FOLD-OUT + AIRDROP</title>", 1, "title")
    s = rep(s, 'title="恢复预置基地（18 类建筑全阵容：8×2×2 + 9×1×1 + 1×4×4 = 57 格）"',
            'title="恢复预置基地（折叠集装箱 ×2 落地自动展开：建造场 4×4 / 打印厂 2×2）"', 1, "reset-title")
    bm = bmj
    s = rep(s, '<span class="v">4096×2011 · 120 SPR</span>',
            f'<span class="v">{bm["atlas"]["width"]}×{bm["atlas"]["height"]} · {bm["atlas"]["spriteCount"]} SPR</span>', 1, "ro-atlas")
    s = rep(s, '· SMOOTH OPS · ANIM', '· UNITS v3.4 · FOLD-OUT + AIRDROP', 1, "brand-sub")
    s = rep(s, '<span class="v" id="ro-anim">68 SEQ · 408 FR</span>',
            '<span class="v" id="ro-anim">2 SEQ · 80 FR</span>', 1, "ro-anim")
    s = rep(s, '<span class="v" id="ro-style">SMOOTH v3 · light</span>',
            '<span class="v" id="ro-style">UNITS v3.4 · light</span>', 1, "ro-style")

    # ---------- 3) 动画层着色器（网格寻址；整帧蓝方色，无占位换色） ----------
    i = s.find("  const A_VERT = /* glsl */`"); assert i >= 0 and s.count("  const A_VERT = /* glsl */`") == 1
    j = s.find("  const animRectArr = new Float32Array(BLD_CAP * 4);", i); assert j > i
    shaders = '''  const A_VERT = /* glsl */`
  attribute vec4 aRect;
  attribute float aFrame;
  attribute float aFaction;
  uniform float uFrameCols;
  varying vec2 vUv;
  varying vec4 vRect;
  varying vec2 vFR;
  varying float vFac;
  void main() {
    vUv = uv;
    vRect = aRect;
    float cols = max(1.0, uFrameCols);
    vFR = vec2(mod(aFrame, cols), floor(aFrame / cols));
    vFac = aFaction;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;
  /* 展开动画帧：整帧为蓝方成品色（不再走占位换色）；图集按 cols×rows 网格排布，
     aFrame → (col,row) 在 aRect 指定的块内寻址。 */
  const A_FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uAtlasPx;
  uniform vec3 uTeamB[3];
  uniform vec3 uTeamR[3];
  varying vec2 vUv;
  varying vec4 vRect;
  varying vec2 vFR;
  varying float vFac;
  void main() {
    vec2 px = vRect.xy + vec2((vFR.x + vUv.x) * vRect.z, (vFR.y + (1.0 - vUv.y)) * vRect.w);
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.03) discard;
    gl_FragColor = c;
  }
`;
'''
    s = s[:i] + shaders + s[j:]
    s = rep(s, "      uAtlas: { value: animTex }, uAtlasPx: { value: new THREE.Vector2(ANIM_AW, ANIM_AH) },",
            "      uAtlas: { value: animTex }, uAtlasPx: { value: new THREE.Vector2(ANIM_AW, ANIM_AH) },\n      uFrameCols: { value: (AMETA && AMETA.atlas && AMETA.atlas.cols) || 8 },",
            1, "anim-uniforms")

    # ---------- 4) 常量 + 放置钩子 ----------
    s = rep(s, "  const ANIM_SEQ_TOTAL = (AMETA && AMETA.atlas && AMETA.atlas.sequences) || 68;",
            '''  const ANIM_SEQ_TOTAL = (AMETA && AMETA.atlas && AMETA.atlas.sequences) || 2;
  const ANIM_COLS = (AMETA && AMETA.atlas && AMETA.atlas.cols) || 8;
  const UNFOLD_TYPES = ['yard_container', 'printer_container'];
  let _uPlaceSeq = 0;
  let _uAirNext = false;                   /* 下一只放置的折叠集装箱走「空投」路径（airT：高空落下 → 触地收伞 → 展开） */
  let _uHold = null;                       /* 调试/截图：冻结时钟（秒）；null = 走墙钟 */
  const _uNow = () => (_uHold != null ? _uHold : performance.now() / 1000);
  /* 放置钩子（buildings_ext.placeBuilding 调用）：折叠集装箱落地后延迟 0.45s 自动展开（第二个错开 0.65s）；
     若 _uAirNext 置位则改走空投路径（先 airT，落地时由 v3Tick 再设 unfoldT） */
  window.__UNITS_ON_PLACE__ = function (b) {
    const A = ANIM_SEQ[b.type];
    if (!A || !A.unfold) return;
    if (_uAirNext) {
      _uAirNext = false;
      b.airT = _uNow(); b.airDur = AIR_DUR; delete b.unfoldT; b.state = 'intact';
      return;
    }
    b.unfoldT = performance.now() / 1000 + 0.45 + 0.65 * (_uPlaceSeq++ % 2);
    b.state = 'intact';
  };''', 1, "anim-consts")

    # ---------- 5) 短名 / 预置布局 ----------
    s = cut(s, "  const V3_SHORT = {", "  Object.assign(BLD_SHORT, V3_SHORT);",
            '''  const V3_SHORT = {
    construction_yard: '建造场', printer_factory: '打印工厂',
    yard_container: '建造场箱', printer_container: '打印厂箱',
  };
''', "V3_SHORT")
    s = cut(s, "  const V3_PRESET = [", "  PRESET_LAYOUT.length = 0;",
            '''  /* 预置基地（居中）：2 只折叠集装箱落地即自动展开 → 建造场 4×4 / 打印厂 2×2（已丢弃载具装配厂） */
  const V3_PRESET = [
    ['yard_container', 2, 1], ['printer_container', 7, 1],
  ];
''', "V3_PRESET")

    # ---------- 6) rebuildBuildings：展开中的建筑隐藏静态层 ----------
    s = rep(s, '''  for (let k = 0; k < n; k++) {
    const b = BUILDINGS[k];
    placeBldMatrix(bldLayer, k, b, bldSpriteId(b.type, b.state, b.accent));
  }''', '''  for (let k = 0; k < n; k++) {
    const b = BUILDINGS[k];
    if (b.unfoldT != null || b.airT != null) {
      /* 空投中 / 展开中：静态层用零缩放矩阵隐藏（动画层独占显示 空投箱 → 展开 → 建筑） */
      _m4.makeScale(0, 0, 0); _m4.setPosition(0, -9999, 0);
      bldMesh.setMatrixAt(k, _m4);
      continue;
    }
    placeBldMatrix(bldLayer, k, b, bldSpriteId(b.type, b.state, b.accent));
  }''', 1, "rebuild-hide")

    # ---------- 7) placeBuilding：插入放置钩子 ----------
    s = rep(s, '''  BUILDINGS.push(b);
  bldRemoveObjectsInCells(res.cells);''', '''  BUILDINGS.push(b);
  if (typeof window.__UNITS_ON_PLACE__ === 'function') window.__UNITS_ON_PLACE__(b);
  bldRemoveObjectsInCells(res.cells);''', 1, "place-hook")

    # ---------- 8) pickAnim：展开分支 ----------
    s = rep(s, '''    const t = BLD_TYPES[b.type], A = ANIM_SEQ[b.type];
    if (!A) return null;
    if (b.animActionStart != null) {''', '''    const t = BLD_TYPES[b.type], A = ANIM_SEQ[b.type];
    if (!A) return null;
    if (A.unfold) {
      /* 空投中（airT 已设、unfoldT 未设）：显示折叠态第 0 帧，位置由 placeAnimInstance 叠加坠落 / 摆动 / 摆角 */
      if (b.unfoldT == null) return { seq: 'unfold', frame: 0 };
      /* 折叠集装箱：按墙钟时间播 unfold（与 ANIM 暂停无关，保证一定播完）；播完在 v3Tick 里升级为建筑 */
      const el = _uNow() - b.unfoldT;
      const fr = Math.floor(el * A.unfold.fps);
      return { seq: 'unfold', frame: Math.max(0, Math.min(A.unfold.frames - 1, fr)) };
    }
    if (b.animActionStart != null) {''', 1, "pickAnim")

    # ---------- 9) v3Tick：播完 → 升级为建筑 ----------
    s = rep(s, '''    animState.lastWall = now;
    if (animState.playing) animState.time += dt * animState.speed;
    v3UpdateFrames();
  }''', '''    animState.lastWall = now;
    if (animState.playing) animState.time += dt * animState.speed;
    /* 空投：触地（el >= airDur）→ 设 unfoldT 交给既有展开；伞盖收拢（airDur + AIR_COLLAPSE）后移除 airT */
    let airLive = false;
    for (let i = 0; i < BUILDINGS.length; i++) {
      const b = BUILDINGS[i];
      if (b.airT == null) continue;
      const el = _uNow() - b.airT, dur = b.airDur || AIR_DUR;
      if (b.unfoldT == null && el >= dur) {
        b.unfoldT = _uNow() + 0.06;
        setStatus(`TOUCHDOWN · ${b.nameZh} @ ${b.col},${b.row}`);
      }
      if (el >= dur + AIR_COLLAPSE) { delete b.airT; v3SyncAnimLayer(); }
      else airLive = true;
    }
    if (airLive) v3SyncAnimLayer();
    /* 展开完成：容器就地升级为目标建筑（同占地 / 同锚点；末帧 == 静态精灵，无缝切换） */
    for (let i = 0; i < BUILDINGS.length; i++) {
      const b = BUILDINGS[i];
      if (b.unfoldT == null) continue;
      const A = ANIM_SEQ[b.type], u = A && A.unfold;
      if (!u || _uNow() - b.unfoldT < u.frames / u.fps) continue;
      const t2 = BLD_TYPES[u.unfoldTo] || {};
      b.type = u.unfoldTo; b.name = t2.name || b.name; b.nameZh = t2.nameZh || b.nameZh;
      b.category = t2.category || b.category;
      delete b.unfoldT;
      b._unfolded = (b._unfolded || 0) + 1;
      rebuildBuildings(); v3SyncAnimLayer();
      setStatus(`UNFOLDED · ${b.nameZh} @ ${b.col},${b.row}`);
    }
    v3UpdateFrames();
  }''', 1, "v3Tick")

    # ---------- 10) 动画控制条：重播展开 / 放置一对集装箱 / STATE ----------
    i = s.find("    bar.innerHTML ="); assert i >= 0 and s.count("    bar.innerHTML =") == 1
    j = s.find("    syncAnimUI();\n  }", i); assert j > i
    bar = '''    bar.innerHTML =
      '<span class="ac-tag">UNITS</span>' +
      '<button id="ac-unfold" class="ac-btn hot" title="重置基地并重播折叠集装箱展开动画">▶ 重播展开</button>' +
      '<button id="ac-place" class="ac-btn" title="在基地旁空地放置一对折叠集装箱（落地自动展开）">+ 放置集装箱</button>' +
      '<button id="ac-air" class="ac-btn hot2" title="空投一只建造场折叠集装箱：降落伞从高空落地 → 收伞 → 自动展开为建造场">✈ 空投建造场箱</button>' +
      '<button id="ac-state" class="ac-btn" title="全部建筑 完好 / 受损 切换">STATE · INTACT</button>';
    vp.appendChild(bar);
    const $ = (s2) => bar.querySelector(s2);
    $('#ac-unfold').addEventListener('click', (e) => { e.preventDefault(); restoreBase(); focusBase(); });
    $('#ac-place').addEventListener('click', (e) => {
      e.preventDefault();
      const placed = placeContainerPair();
      if (placed.length) focusBase();
      setStatus(placed.length ? `CONTAINERS DEPLOYED × ${placed.length} · AUTO UNFOLD` : 'NO FREE SITE FOR CONTAINERS');
    });
    $('#ac-air').addEventListener('click', (e) => {
      e.preventDefault();
      const b = airdropYard();
      if (b) { focusBase(); setStatus(`AIRDROP INBOUND · ${b.nameZh} → ${b.col},${b.row}`); }
      else setStatus('NO FREE SITE FOR AIRDROP');
    });
    $('#ac-state').addEventListener('click', (e) => {
      e.preventDefault();
      const nx = bldGlobalState === 'intact' ? 'damaged' : 'intact';
      setAllState(nx);
      e.currentTarget.textContent = `STATE · ${nx === 'intact' ? 'INTACT' : 'DAMAGED'}`;
    });
    syncAnimUI();
  }

  /* 在基地附近找空地放一对折叠集装箱（建造场箱 4×4 + 打印厂箱 2×2） */
  function placeContainerPair() {
    const out = [];
    const tries = [];
    for (let r = 0; r < MAP_ROWS; r++) for (let c = 0; c < MAP_COLS; c++) tries.push([c, r]);
    const bc = bldBaseSite.col + 5, br = bldBaseSite.row + 4;
    tries.sort((a, b) => ((a[0] - bc) ** 2 + (a[1] - br) ** 2) - ((b[0] - bc) ** 2 + (b[1] - br) ** 2));
    for (const tp of ['printer_container', 'yard_container']) {
      for (const [c, r] of tries) {
        if (bldCanPlaceAt(tp, c, r).ok) { const b = placeBuilding(tp, c, r, 'intact', 'blue'); if (b) { out.push(b); break; } }
      }
    }
    return out;
  }

  /* 空投一只建造场折叠集装箱：在基地附近找空地 → 标记「下一只」走空投路径（airT）→ 从高空带伞落到该地块 */
  function airdropYard(opt) {
    const o = opt || {};
    const tries = [];
    for (let r = 0; r < MAP_ROWS; r++) for (let c = 0; c < MAP_COLS; c++) tries.push([c, r]);
    const bc = bldBaseSite.col + 5, br = bldBaseSite.row + 4;
    tries.sort((a, b) => ((a[0] - bc) ** 2 + (a[1] - br) ** 2) - ((b[0] - bc) ** 2 + (b[1] - br) ** 2));
    let site = null;
    if (o.col != null && o.row != null && bldCanPlaceAt('yard_container', o.col, o.row).ok) site = [o.col, o.row];
    else for (const [c, r] of tries) { if (bldCanPlaceAt('yard_container', c, r).ok) { site = [c, r]; break; } }
    if (!site) return null;
    _uAirNext = true;
    const b = placeBuilding('yard_container', site[0], site[1], 'intact', 'blue');
    _uAirNext = false;
    if (!b) return null;
    if (o.t0 != null) b.airT = Number(o.t0);
    if (o.dur != null) b.airDur = Number(o.dur);
    v3SyncAnimLayer();
    return b;
  }
'''
    s = s[:i] + bar + s[j + len("    syncAnimUI();\n  }"):]

    # ---------- 11) 状态文案 ----------
    s = cut(s, "  const v3OnlineText = () =>", "  function v3ApplyStatus() {",
            '''  const v3OnlineText = () => (window.innerWidth <= 600 ? `UNITS v3.4 · ${BLD_META.types.length} TYPES` : `UNITS v3.4 ONLINE · ${BLD_META.types.length} TYPES · ${BLD_META.atlas.spriteCount} SPR · UNFOLD ${ANIM_SEQ_TOTAL} SEQ / ${ANIM_FRAME_TOTAL} FR · AIRDROP`);
''', "onlineText")
    s = rep(s, "    if (el) el.textContent = 'SMOOTH v3 · ' + V3_LEVEL;", "    if (el) el.textContent = 'UNITS v3.4 · ' + V3_LEVEL;", 1, "ro-style-js")

    # ---------- 12) 去掉 yard 的「额外找空地再放一座建造场」包装（新预置已含） ----------
    i = s.find("  /* ---------------- 9b) 盟军建造场（4×4）接入：随基地一起预置 ---------------- */")
    assert i >= 0
    j = s.find("  const v3Placed = restoreBase();", i); assert j > i
    s = s[:i] + s[j:]

    # ---------- 13) __UNITS API ----------
    s = rep(s, "  window.__ANIM = ANIM_API;\n  window.__V3 = V3_API;", '''  const UNITS_API = {
    version: '3.4.0', types: BLD_META.types.map((t) => t.type), unfoldTypes: UNFOLD_TYPES,
    seq: ANIM_SEQ, fps: GAME_FPS(), frames: ANIM_FRAME_TOTAL,
    containers: () => BUILDINGS.filter((b) => b.unfoldT != null).map((b) => ({ uid: b.uid, type: b.type, col: b.col, row: b.row, left: Math.max(0, ANIM_SEQ[b.type].unfold.frames / ANIM_SEQ[b.type].unfold.fps - (_uNow() - b.unfoldT)) })),
    buildings: () => BUILDINGS.map((b) => ({ uid: b.uid, type: b.type, state: b.state, col: b.col, row: b.row, unfolding: b.unfoldT != null, unfoldT: b.unfoldT == null ? null : b.unfoldT, unfolded: b._unfolded || 0 })),
    hold: (sec) => { _uHold = (sec == null || !isFinite(Number(sec))) ? null : Number(sec); v3SyncAnimLayer(); return _uHold; },
    replay: () => { _uHold = null; _uPlaceSeq = 0; restoreBase(); focusBase(); return BUILDINGS.length; },
    placePair: () => placeContainerPair().map((b) => ({ uid: b.uid, type: b.type, col: b.col, row: b.row })),
    unfoldAll: () => { for (const b of BUILDINGS) if (b.unfoldT == null && ANIM_SEQ[b.type]) window.__UNITS_ON_PLACE__(b); v3SyncAnimLayer(); return true; },
    clearUnfold: () => { for (const b of BUILDINGS) { delete b.unfoldT; delete b.airT; } rebuildBuildings(); v3SyncAnimLayer(); return true; },
    /* 空投：airdrop({col,row,t0,dur}) → 放一只建造场折叠集装箱走空投路径；airStart(t) 设绝对起飞时刻（配合 hold 定帧）；air() 查状态 */
    airdrop: (o) => { const b = airdropYard(o); return b ? { uid: b.uid, type: b.type, col: b.col, row: b.row, airT: b.airT, airDur: b.airDur } : null; },
    airStart: (t) => { for (const b of BUILDINGS) if (b.airT != null) b.airT = Number(t); v3SyncAnimLayer(); return true; },
    air: () => BUILDINGS.filter((b) => b.airT != null).map((b) => { const el = _uNow() - b.airT; return { uid: b.uid, col: b.col, row: b.row, el, dur: b.airDur || AIR_DUR, landed: b.unfoldT != null }; }),
    airParams: () => ({ AIR_H, AIR_DUR, AIR_SWAY, AIR_ROT, AIR_COLLAPSE }),
  };
  window.__UNITS = UNITS_API;
  window.__ANIM = ANIM_API;
  window.__V3 = V3_API;''', 1, "units-api")
    s = rep(s, "  Object.assign(window.__TACTICAL, { ANIM: ANIM_API, V3: V3_API, animMesh });",
            "  Object.assign(window.__TACTICAL, { ANIM: ANIM_API, V3: V3_API, UNITS: UNITS_API, animMesh });", 1, "tactical")
    # GAME_FPS 辅助（取自 ANIM_SEQ）
    s = rep(s, "  const UNITS_API = {", "  const GAME_FPS = () => { for (const k in ANIM_SEQ) if (ANIM_SEQ[k].unfold) return ANIM_SEQ[k].unfold.fps; return 14; };\n  const UNITS_API = {", 1, "gamefps")


    # ---------- 14) v3.3：右栏只留 小地图 + 建筑栏（MAP DATA / TARGET 收进 display:none，JS 读数仍可用） ----------
    i = s.find('    <div class="panel-title"><span class="tick"></span>MAP DATA</div>')
    j = s.find('  </aside>', i)
    assert i > 0 and j > i, (i, j)
    s = s[:i] + '<div id="rb-hidden" style="display:none">\n' + s[i:j] + '</div>\n' + s[j:]
    css = """<style>
  /* v3.3 右栏：只有 MINIMAP + BUILD（小地图放大到整栏宽，建筑卡片加大） */
  #rightbar #minimap-wrap { width: 100%; }
  #rightbar .build-item { padding: 5px 6px 5px 4px; }
</style>
"""
    k = s.find('</head>'); assert k > 0
    s = s[:k] + css + s[k:]

    # ---------- 15) 缺角修复：4×4 大底座（512×297，anchor y=168 → 底部内容在锚点下方 124px）
    #   超出 BLD_BIAS 0.72 的深度补偿范围，会被前排地形格 billboard 盖住底角 → 按底部余量补偏置（静态层 + 动画层同步） ----------
    s = rep(s, "  const W = rect[2], H = rect[3];\n  const [gx, gy, gz] = bldGroundAnchor(b);",
            "  const W = rect[2], H = rect[3];\n  const biasDeep = Math.max(0, (H - ay) - 48) * BLD_S_PX * 1.34;   /* 大底座底角深度补偿（见 v3.3 缺角修复） */\n  const [gx, gy, gz] = bldGroundAnchor(b);",
            1, "bias-static-a")
    s = rep(s, "    .addScaledVector(CAM_N, BLD_BIAS + 0.0006 * (b.col + b.row) + biasExtra);",
            "    .addScaledVector(CAM_N, BLD_BIAS + 0.0006 * (b.col + b.row) + biasExtra + biasDeep);", 1, "bias-static-b")
    s = rep(s, "      .addScaledVector(CAM_N, BLD_BIAS + 0.0016 + 0.0006 * (b.col + b.row));",
            "      .addScaledVector(CAM_N, BLD_BIAS + 0.0016 + 0.0006 * (b.col + b.row) + Math.max(0, (H - ay) - 48) * BLD_S_PX * 1.34);",
            1, "bias-anim")

    def R(a, b, label):
        nonlocal s
        c = s.count(a)
        assert c == 1, f'[{label}] expect 1 hit, got {c}'
        s = s.replace(a, b)

    # ---------- 16) v3.4 空投建造场箱：降落伞精灵 + 空投状态（airT）----------
    #   数据：__PARA_META__ / __PARA_URL__（para_yard.png：体素穹顶伞衣 + 像素吊索）
    k = s.find('</head>'); assert k > 0
    s = s[:k] + '<script>window.__PARA_META__ = ' + para_meta + ';</script>\n<script>window.__PARA_URL__ = "' + para_url + '";</script>\n' + s[k:]

    #   (a) 伞层网格（InstancedMesh，容量 4；与建筑精灵同密度 BLD_S_PX，按容器飞行姿态 + 落地收伞逐帧摆位）
    R('''  scene.add(animMesh);
  const animLayer = { mesh: animMesh''', '''  scene.add(animMesh);
  /* ---- 3b) 降落伞层（空投建造场箱）：独立 ShaderMaterial（NoColorSpace 直出，与建筑精灵同管线） ---- */
  const PARA = window.__PARA_META__ || { w: 1, h: 1, anchor: [0, 0] };
  const paraTex = new THREE.Texture();
  const paraImg = new Image();
  paraImg.onload = () => {
    paraTex.image = paraImg; paraTex.flipY = true;
    paraTex.magFilter = THREE.NearestFilter; paraTex.minFilter = THREE.NearestFilter;
    paraTex.generateMipmaps = false; paraTex.colorSpace = THREE.NoColorSpace;
    paraTex.needsUpdate = true;
  };
  paraImg.src = window.__PARA_URL__ || '';
  const PARA_VERT = /* glsl */`
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;
  const PARA_FRAG = /* glsl */`
  uniform sampler2D uTex;
  varying vec2 vUv;
  void main() {
    vec4 c = texture2D(uTex, vec2(vUv.x, 1.0 - vUv.y));
    if (c.a < 0.03) discard;
    gl_FragColor = c;
  }
`;
  const paraMat = new THREE.ShaderMaterial({
    uniforms: { uTex: { value: paraTex } }, vertexShader: PARA_VERT, fragmentShader: PARA_FRAG,
    transparent: true, depthTest: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.NormalBlending,
  });
  const paraGeo = new THREE.PlaneGeometry(1, 1);
  const paraMesh = new THREE.InstancedMesh(paraGeo, paraMat, 4);
  paraMesh.frustumCulled = false; paraMesh.count = 0; paraMesh.renderOrder = 902;
  scene.add(paraMesh);
  const _paraA = new THREE.Vector3(), _paraB = new THREE.Vector3(), _paraC = new THREE.Vector3();
  const animLayer = { mesh: animMesh''', 'para-mesh')

    #   (b) 空投运动学 + 伞盖摆位（airOff / placeParaInstance）：插在 placeAnimInstance 之前
    R('''  function placeAnimInstance(slot, b, seqName, frame) {''', '''  /* ---- 3c) 空投运动学：集装箱沿 CAM_U 从 AIR_H 高空下落（末段 15% 拉平减速）＋ 左右钟摆摆动 + 摆动倾角 ---- */
  const AIR_H = 7.6, AIR_DUR = 1.7, AIR_SWAY = 0.5, AIR_ROT = 0.15, AIR_COLLAPSE = 0.6, AIR_CAP = 4;
  function airOff(b) {
    const el = _uNow() - b.airT, dur = b.airDur || AIR_DUR;
    const k = Math.max(0, Math.min(1, el / dur));
    const kk = k < 0.85 ? k : 0.85 + 0.15 * (1 - Math.pow(1 - (k - 0.85) / 0.15, 2));   /* 触地前拉平减速 */
    const w = Math.sin(k * Math.PI * 2) * Math.pow(1 - k, 0.55);                        /* 钟摆：起落两端归零 */
    return { lift: AIR_H * (1 - kk), sway: AIR_SWAY * w, phi: AIR_ROT * w, k };
  }
  /* 伞盖：底部挂点 = 集装箱帧 0 内容顶边中轴（sp.topPx）；飞行中随箱同摆；落地后 c:0→1 伞盖下坠、纵向折扁、被风带向一侧 */
  function placeParaInstance(slot, b) {
    const UF = ANIM_SEQ[b.type].unfold, W = UF.frameSize[0], H = UF.frameSize[1];
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    const ay = (sp && sp.anchor) ? sp.anchor[1] : (H - 32);
    const tp = (sp && sp.topPx) ? sp.topPx : H * 0.3;
    const [gx, gy, gz] = bldGroundAnchor(b);
    const o = airOff(b);
    const el = _uNow() - b.airT, dur = b.airDur || AIR_DUR;
    const c = Math.max(0, Math.min(1, (el - dur) / AIR_COLLAPSE));
    const baseBias = BLD_BIAS + 0.0016 + 0.0006 * (b.col + b.row) + Math.max(0, (H - ay) - 48) * BLD_S_PX * 1.34 + o.lift * 0.06;
    const cs = Math.cos(o.phi), sn = Math.sin(o.phi);
    _paraA.copy(CAM_R).multiplyScalar(cs).addScaledVector(CAM_U, sn);
    _paraB.copy(CAM_U).multiplyScalar(cs).addScaledVector(CAM_R, -sn);
    _bPos.set(gx, gy, gz)
      .addScaledVector(CAM_U, (ay - H / 2) * BLD_S_PX)
      .addScaledVector(CAM_N, baseBias)
      .addScaledVector(CAM_R, o.sway).addScaledVector(CAM_U, o.lift);
    _paraC.copy(_bPos).addScaledVector(_paraB, (H / 2 - (ay - tp)) * BLD_S_PX);        /* 挂点（世界坐标） */
    const PW = PARA.w, PH = PARA.h, PAX = PARA.anchor[0], PAY = PARA.anchor[1];
    const sy = 1 - 0.95 * c, sx = 1 - 0.40 * c;
    const phi2 = o.phi + 0.24 * c;
    const cs2 = Math.cos(phi2), sn2 = Math.sin(phi2);
    _paraA.copy(CAM_R).multiplyScalar(cs2).addScaledVector(CAM_U, sn2);
    _paraB.copy(CAM_U).multiplyScalar(cs2).addScaledVector(CAM_R, -sn2);
    _bPos.copy(_paraC)
      .addScaledVector(_paraA, (PW / 2 - PAX) * BLD_S_PX * sx)
      .addScaledVector(_paraB, (PAY - PH / 2) * BLD_S_PX * sy)
      .addScaledVector(CAM_U, -0.10 * c)
      .addScaledVector(CAM_R, 0.30 * c)
      .addScaledVector(CAM_N, 0.004 * (1 - c) - 0.030 * c);                          /* 收伞：落回箱顶堆叠并被箱体前沿遮住 */
    _bRight.copy(_paraA).multiplyScalar(PW * BLD_S_PX * sx);
    _bUp.copy(_paraB).multiplyScalar(PH * BLD_S_PX * sy);
    _m4.makeBasis(_bRight, _bUp, CAM_N);
    _m4.setPosition(_bPos.x, _bPos.y, _bPos.z);
    paraMesh.setMatrixAt(slot, _m4);
  }
  function placeAnimInstance(slot, b, seqName, frame) {''', 'air-kine')

    #   (c) placeAnimInstance：空投偏移 / 摆角
    R('''    _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX);
    _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX);
    _m4.makeBasis(_bRight, _bUp, CAM_N);
    _m4.setPosition(_bPos.x, _bPos.y, _bPos.z);
    animMesh.setMatrixAt(slot, _m4);
    const r = A.atlasRect;''', '''    let _arot = 0;
    if (b.airT != null) {
      /* 空投中：叠加 沿 CAM_U 的升空高度 + CAM_R 摆动 + 屏幕平面内摆角（基向量旋转），深度随高度前移盖过地面物体 */
      const ao = airOff(b); _arot = ao.phi;
      _bPos.addScaledVector(CAM_R, ao.sway).addScaledVector(CAM_U, ao.lift).addScaledVector(CAM_N, ao.lift * 0.06);
    }
    if (_arot) {
      const _cs = Math.cos(_arot), _sn = Math.sin(_arot);
      _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX * _cs).addScaledVector(CAM_U, W * BLD_S_PX * _sn);
      _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX * _cs).addScaledVector(CAM_R, -H * BLD_S_PX * _sn);
    } else {
      _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX);
      _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX);
    }
    _m4.makeBasis(_bRight, _bUp, CAM_N);
    _m4.setPosition(_bPos.x, _bPos.y, _bPos.z);
    animMesh.setMatrixAt(slot, _m4);
    const r = A.atlasRect;''', 'air-quad')

    #   (d) v3SyncAnimLayer：挂伞实例
    R('''    animFacAttr.needsUpdate = true;
    return slot;
  }''', '''    animFacAttr.needsUpdate = true;
    /* 降落伞：仅空投中的集装箱挂伞（飞行 + 触地收伞 AIR_COLLAPSE 秒） */
    let pc = 0;
    for (const b of BUILDINGS) {
      if (b.airT == null || pc >= AIR_CAP) continue;
      const el = _uNow() - b.airT;
      if (el > (b.airDur || AIR_DUR) + AIR_COLLAPSE) continue;
      placeParaInstance(pc++, b);
    }
    paraMesh.count = pc;
    if (pc > 0) paraMesh.instanceMatrix.needsUpdate = true;
    return slot;
  }''', 'para-sync')

    #   (e) 空投按钮强调色
    k = s.find('</head>'); assert k > 0
    s = s[:k] + '<style>\n  #ac-air.hot2 { border-color: rgba(94,196,255,.85); color: #d7f0ff; background: rgba(38,110,170,.42); }\n</style>\n' + s[k:]
# ---------- 17) v3.4.1 修正：① 伞盖上下翻转（flipY 已翻转，uv 不再二次取反）② 降落更慢 + 风摆仿真 ③ 右栏增设 VEHICLE / DEFENSE 空白栏 ----------
    # ① 伞盖朝向：paraTex.flipY = true（默认）→ 直接采 vUv；此前再取 1.0 - vUv.y 导致上下颠倒（穹顶朝下）
    R("    vec4 c = texture2D(uTex, vec2(vUv.x, 1.0 - vUv.y));", "    vec4 c = texture2D(uTex, vUv);", "para-uv")

    # ② 运动学：AIR_DUR 1.7 → 2.9 s；1.35 个摆动周期 + 阵风扰动；摆幅 0.5 → 0.8 世界单位，倾角随「摆速」相位（cos）领先位移 90°
    R("  const AIR_H = 7.6, AIR_DUR = 1.7, AIR_SWAY = 0.5, AIR_ROT = 0.15, AIR_COLLAPSE = 0.6, AIR_CAP = 4;",
      "  const AIR_H = 8.2, AIR_DUR = 2.9, AIR_SWAY = 0.8, AIR_ROT = 0.16, AIR_COLLAPSE = 0.6, AIR_CAP = 4;", "air-consts2")
    R("""  function airOff(b) {
    const el = _uNow() - b.airT, dur = b.airDur || AIR_DUR;
    const k = Math.max(0, Math.min(1, el / dur));
    const kk = k < 0.85 ? k : 0.85 + 0.15 * (1 - Math.pow(1 - (k - 0.85) / 0.15, 2));   /* 触地前拉平减速 */
    const w = Math.sin(k * Math.PI * 2) * Math.pow(1 - k, 0.55);                        /* 钟摆：起落两端归零 */
    return { lift: AIR_H * (1 - kk), sway: AIR_SWAY * w, phi: AIR_ROT * w, k };
  }""", """  function airOff(b) {
    const el = _uNow() - b.airT, dur = b.airDur || AIR_DUR;
    const k = Math.max(0, Math.min(1, el / dur));
    const kk = k < 0.85 ? k : 0.85 + 0.15 * (1 - Math.pow(1 - (k - 0.85) / 0.15, 2));   /* 触地前拉平减速 */
    /* 风摆：钟摆位移 sin(ph) 摆 1.35 个周期 + 阵风扰动 sin(2.3ph)（振幅 28%）；包络 (1−k)^0.42 越近地面越收敛 */
    const env = Math.pow(1 - k, 0.42);
    const ph = k * Math.PI * 2 * 1.35;
    const gust = 0.28 * Math.min(1, k * 5) * Math.sin(ph * 2.3 + 0.7);
    const w = (Math.sin(ph) + gust) * env;
    /* 摆角随「摆速」cos(ph)（领先位移 90°，像被风推着摆的伞）；起摆瞬间限幅渐入 */
    const wv = (Math.cos(ph) + 0.28 * 2.3 * Math.cos(ph * 2.3 + 0.7)) * env;
    const cap = Math.max(-1.5, Math.min(1.5, wv));
    return { lift: AIR_H * (1 - kk), sway: AIR_SWAY * w, phi: AIR_ROT * cap * Math.min(1, k * 6 + 0.25), k };
  }""", "air-kine2")

    # ③ 右栏：VEHICLE / DEFENSE 两个空栏（与 BUILD 并列；目前均为空，后续接入实体时替换 .build-empty）
    R("""    <div class="bld-stats">
      <div class="kv"><span class="k">BUILDINGS</span><span class="v" id="ro-buildings">--</span></div>
      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>
""", """    <div class="bld-stats">
      <div class="kv"><span class="k">BUILDINGS</span><span class="v" id="ro-buildings">--</span></div>
      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>

    <!-- v3.4.1 右栏：与 BUILD 并列的 VEHICLE / DEFENSE 两个空栏（当前无条目） -->
    <div class="panel-title" id="vehicle-title"><span class="tick"></span>VEHICLE<span class="tag">0</span></div>
    <div class="build-grid unit-grid is-empty" id="vehicle-grid" data-empty="true"><div class="build-empty">— 暂无载具 · EMPTY —</div></div>

    <div class="panel-title" id="defense-title"><span class="tick"></span>DEFENSE<span class="tag">0</span></div>
    <div class="build-grid unit-grid is-empty" id="defense-grid" data-empty="true"><div class="build-empty">— 暂无防御 · EMPTY —</div></div>
""", "rb-vehicle-defense")

    k = s.find('</head>'); assert k > 0
    s = s[:k] + '<style>\n  /* v3.4.1 右栏 VEHICLE / DEFENSE 空栏：与 BUILD 同宽，沿用 .build-grid / .build-empty */\n  #rightbar .bld-stats + .panel-title, #rightbar #vehicle-grid + .panel-title { margin-top: 10px; }\n  #rightbar .panel-title .tag { margin-left: 6px; padding: 0 5px; font-size: 9px; letter-spacing: .08em; border: 1px solid var(--fui-line); border-radius: 2px; color: var(--fui-text-dim); }\n  #rightbar .unit-grid .build-empty { min-height: 44px; padding: 8px 6px; line-height: 1.5; }\n</style>\n' + s[k:]

    # 版本文案 → v3.4.1
    s = s.replace('UNITS v3.4 · FOLD-OUT + AIRDROP</title>', 'UNITS v3.4.1 · FOLD-OUT + AIRDROP</title>')
    s = s.replace('· UNITS v3.4 · FOLD-OUT + AIRDROP', '· UNITS v3.4.1 · FOLD-OUT + AIRDROP')
    s = s.replace('id="ro-style">UNITS v3.4 · light', 'id="ro-style">UNITS v3.4.1 · light')
    s = s.replace("const v3OnlineText = () => (window.innerWidth <= 600 ? `UNITS v3.4 · ", "const v3OnlineText = () => (window.innerWidth <= 600 ? `UNITS v3.4.1 · ")
    s = s.replace("`UNITS v3.4 ONLINE · ", "`UNITS v3.4.1 ONLINE · ")
    s = s.replace("if (el) el.textContent = 'UNITS v3.4 · ' + V3_LEVEL;", "if (el) el.textContent = 'UNITS v3.4.1 · ' + V3_LEVEL;")
    s = s.replace("version: '3.4.0', types: BLD_META.types", "version: '3.4.1', types: BLD_META.types")
# ---------- 18) v3.5 右栏改为「红警」风格：动作条 → 页签（建筑/防御/载具）→ 图标网格 → 说明框 → 统计 ----------
    i = s.find('    <div class="panel-title"><span class="tick"></span>BUILD<span id="build-mode-tag"></span></div>')
    jmark = '    <div class="build-grid unit-grid is-empty" id="defense-grid" data-empty="true"><div class="build-empty">— 暂无防御 · EMPTY —</div></div>\n'
    j = s.find(jmark, i); assert i > 0 and j > i, (i, j)
    ra_html = '''    <!-- v3.5 RA2 风格右栏（红警布局）：动作条 → 页签（建筑 / 防御 / 载具）→ 图标网格 → 说明框 → 统计 -->
    <div class="build-ctrl ra-acts">
      <button id="btn-state" class="fui-btn" title="切换全部建筑 intact / damaged">STATE · INTACT</button>
      <button id="btn-demolish" class="fui-btn" title="拆除模式：点击建筑拆除（或直接右键建筑）">DEMOLISH</button>
      <button id="btn-reset" class="fui-btn" title="恢复预置基地（折叠集装箱 ×2 落地自动展开：建造场 4×4 / 打印厂 2×2）">RESET BASE</button>
    </div>
    <div id="ra-tabs" class="ra-tabs" role="tablist">
      <button class="ra-tab active" data-tab="build" role="tab" title="建筑 BUILD"><i>▦</i><b>建筑</b><span class="n" id="ra-n-build">4</span></button>
      <button class="ra-tab" data-tab="defense" role="tab" title="防御 DEFENSE"><i>◈</i><b>防御</b><span class="n" id="ra-n-defense">0</span></button>
      <button class="ra-tab" data-tab="vehicle" role="tab" title="载具 VEHICLE"><i>⚙</i><b>载具</b><span class="n" id="ra-n-vehicle">0</span></button>
    </div>
    <div class="ra-body" id="ra-body" data-tab="build">
      <div class="build-grid" id="build-grid"></div>
      <div class="build-grid unit-grid is-empty" id="defense-grid" data-empty="true"><div class="build-empty">— 暂无防御 · EMPTY —</div></div>
      <div class="build-grid unit-grid is-empty" id="vehicle-grid" data-empty="true"><div class="build-empty">— 暂无载具 · EMPTY —</div></div>
    </div>
    <div class="ra-desc" id="ra-desc">
      <div class="d-t"><span id="ra-desc-t">建筑 · BUILD</span><span id="build-mode-tag"></span></div>
      <div class="d-b" id="ra-desc-b">选择一项建筑后点击地图放置；右键 / Esc 取消。</div>
    </div>
    <div class="bld-stats">
      <div class="kv"><span class="k">BUILDINGS</span><span class="v" id="ro-buildings">--</span></div>
      <div class="kv"><span class="k">STATES</span><span class="v" id="ro-bldstates">--</span></div>
    </div>
'''
    s = s[:i] + ra_html + s[j + len(jmark):]

    k = s.find('</head>'); assert k > 0
    s = s[:k] + '''<style>
  /* ---- v3.5 红警（RA2）风格右栏：动作条 → 页签 → 图标网格 → 说明框 → 统计 ---- */
  #rightbar { overflow: hidden; }
  #rightbar .ra-acts { margin-top: 0; }
  #rightbar .ra-tabs { display: flex; gap: 2px; margin-top: 2px; flex-shrink: 0; }
  #rightbar .ra-tab {
    flex: 1 1 0; min-width: 0; position: relative; display: flex; flex-direction: column; align-items: center; gap: 0;
    padding: 3px 0 2px; cursor: pointer; font: inherit; line-height: 1.05;
    background: linear-gradient(180deg, rgba(0,40,54,.72), rgba(0,14,22,.78));
    border: 1px solid var(--fui-line); border-bottom-color: rgba(0,229,255,.45); border-radius: 3px 3px 0 0;
    color: var(--fui-text-dim); opacity: .7; transition: opacity .12s, background .12s, color .12s, border-color .12s;
  }
  #rightbar .ra-tab i { font-style: normal; font-size: 11px; line-height: 1.1; }
  #rightbar .ra-tab b { font-weight: 600; font-size: 9px; letter-spacing: .12em; }
  #rightbar .ra-tab .n { position: absolute; top: 1px; right: 3px; font-size: 7.5px; color: var(--fui-text-dim); }
  #rightbar .ra-tab:hover { opacity: 1; }
  #rightbar .ra-tab.active {
    opacity: 1; color: var(--fui-cyan);
    background: linear-gradient(180deg, rgba(0,132,164,.55), rgba(0,34,48,.72));
    border-color: rgba(0,229,255,.68); border-bottom-color: rgba(0,34,48,.9);
    box-shadow: inset 0 1px 0 rgba(0,229,255,.40), 0 0 10px rgba(0,229,255,.16);
    transform: translateY(1px);
  }
  #rightbar .ra-tab.active .n { color: var(--fui-cyan); }
  #rightbar .ra-body { flex: 1 1 auto; min-height: 0; overflow-y: auto; overflow-x: hidden; padding: 3px 1px 2px 0; }
  #rightbar .ra-body .build-grid { display: none; }
  #rightbar .ra-body[data-tab="build"] #build-grid,
  #rightbar .ra-body[data-tab="defense"] #defense-grid,
  #rightbar .ra-body[data-tab="vehicle"] #vehicle-grid { display: grid; }
  #rightbar .ra-desc {
    flex-shrink: 0; margin-top: 3px; padding: 5px 7px 6px; min-height: 64px;
    border: 1px solid var(--fui-line); background: rgba(0,14,22,.66);
    font-size: 9.5px; line-height: 1.45; color: var(--fui-text);
  }
  #rightbar .ra-desc .d-t { display: flex; align-items: center; color: #ffd86a; font-size: 10.5px; letter-spacing: .05em; margin-bottom: 2px; }
  #rightbar .ra-desc .d-b { color: var(--fui-text-dim); display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; word-break: break-all; }
  #rightbar .bld-stats { margin-top: 2px; }
</style>
''' + s[k:]

    # JS：页签切换 + 说明框（悬停 / 选中建筑卡时显示其 desc）
    R('''  window.__UNITS = UNITS_API;
  window.__ANIM = ANIM_API;
  window.__V3 = V3_API;''', '''  window.__UNITS = UNITS_API;
  window.__ANIM = ANIM_API;
  window.__V3 = V3_API;

  /* ---------------- v3.5 红警（RA2）风格右栏：页签切换（建筑 / 防御 / 载具）+ 底部说明框 ---------------- */
  (function initRaSidebar() {
    const tabs = document.getElementById('ra-tabs'), body = document.getElementById('ra-body');
    if (!tabs || !body) return;
    const DESC = {
      build: { t: '建筑 · BUILD', b: '选择一项建筑后点击地图放置；右键 / Esc 取消。' },
      defense: { t: '防御 · DEFENSE', b: '防御栏位为空（EMPTY）：暂无防御设施。' },
      vehicle: { t: '载具 · VEHICLE', b: '载具栏位为空（EMPTY）：暂无载具单位。' },
    };
    const dT = document.getElementById('ra-desc-t'), dB = document.getElementById('ra-desc-b');
    let tab = 'build', cur = null;
    function showDesc() {
      const it = (tab === 'build' && cur) ? BLD_TYPES[cur] : null;
      if (it) {
        dT.textContent = (BLD_SHORT[cur] || it.nameZh) + ' · ' + (it.name || cur);
        dB.textContent = it.desc || (it.nameZh + ' ' + it.size[0] + '×' + it.size[1]);
      } else { dT.textContent = DESC[tab].t; dB.textContent = DESC[tab].b; }
    }
    function raCancel() { try { if (bldBuildMode) cancelBuildMode(); } catch (e) {} }
    function setTab(nx) {
      if (!DESC[nx]) return;
      tab = nx; body.dataset.tab = nx;
      tabs.querySelectorAll('.ra-tab').forEach((b) => b.classList.toggle('active', b.dataset.tab === nx));
      cur = null; showDesc();
      if (nx !== 'build') raCancel();
    }
    tabs.querySelectorAll('.ra-tab').forEach((b) => b.addEventListener('click', (e) => { e.preventDefault(); setTab(b.dataset.tab); }));
    const grid = document.getElementById('build-grid');
    if (grid) {
      const bind = () => {
        grid.querySelectorAll('.build-item').forEach((el) => {
          if (el._raBound) return; el._raBound = true;
          el.addEventListener('mouseenter', () => { if (tab === 'build') { cur = el.dataset.type; showDesc(); } });
          el.addEventListener('mouseleave', () => { if (tab === 'build') { cur = null; showDesc(); } });
          el.addEventListener('click', () => { cur = el.dataset.type; showDesc(); });
        });
      };
      bind();
      new MutationObserver(bind).observe(grid, { childList: true });
    }
    const nb = document.getElementById('ra-n-build');
    if (nb) nb.textContent = (document.querySelectorAll('#build-grid .build-item').length || BLD_TYPE_LIST.length);
    window.__RA = { tab: () => tab, setTab, desc: () => ({ t: dT.textContent, b: dB.textContent }) };
  })();''', 'ra-js')

    # 版本 → v3.5
    s = s.replace('UNITS v3.4.1 · FOLD-OUT + AIRDROP</title>', 'UNITS v3.5 · FOLD-OUT + AIRDROP</title>')
    s = s.replace('· UNITS v3.4.1 · FOLD-OUT + AIRDROP', '· UNITS v3.5 · FOLD-OUT + AIRDROP')
    s = s.replace('id="ro-style">UNITS v3.4.1 · light', 'id="ro-style">UNITS v3.5 · light')
    s = s.replace('`UNITS v3.4.1 · ', '`UNITS v3.5 · ')
    s = s.replace('`UNITS v3.4.1 ONLINE · ', '`UNITS v3.5 ONLINE · ')
    s = s.replace("if (el) el.textContent = 'UNITS v3.4.1 · ' + V3_LEVEL;", "if (el) el.textContent = 'UNITS v3.5 · ' + V3_LEVEL;")
    s = s.replace("version: '3.4.1', types: BLD_META.types", "version: '3.5.0', types: BLD_META.types")

    # ---------- 19) v3.6：战争迷雾 / 地图生成器+导入导出 / n 出生点空投 / 集装箱按 D 展开 / 血条 / 开局无打印厂 ----------
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from units_v36_patch import apply_v36
    s = apply_v36(s, R)

    # ---------- 20) v3.7：三座全新能源建筑接入（聚变 / 约束环 / 反物质）----------
    from units_v37_patch import apply_v37
    s = apply_v37(s, R, cut)

    # ---------- 21) v3.8：三座能源建筑的折叠集装箱形态 + 展开动画 ----------
    from units_v38_patch import apply_v38
    s = apply_v38(s)

    # ---------- 22) v3.9：集装箱=单位 / 去格子选中 / 打印厂逐层打印运输车 ----------
    from units_v39_patch import apply_v39
    s = apply_v39(s)

    # ---------- 23) v3.10：7 台已设计载具全部由 3D 打印厂逐层打印（叠加在 v3.9.1 运输车打印线之上） ----------
    from units_v310_patch import apply_v310
    s = apply_v310(s)

    # ---------- 24) v3.11：红警式集装箱生产队列 + 建造场旁自动落位 + 等待态 + 大图标卡片 ----------
    from units_v311_patch import apply_v311
    s = apply_v311(s)

    # ---------- 25) v3.12：战争迷雾 1/4 格细化（1024×768 子格 + 平滑边界 + 小地图同步）----------
    from units_v312_patch import apply_v312
    s = apply_v312(s)

    # ---------- 26) v3.13：第 9 台载具 K-90「雷枷」电磁线圈巨炮（coilgun）接入打印线 + 版本号 ----------
    from units_v313_patch import apply_v313
    s = apply_v313(s)

    # ---------- 27) v3.14：2×2 防御建筑「电磁线圈巨炮」（coilcannon）+ 折叠集装箱 coilcannon_container + 防御页签 ----------
    from units_v314_patch import apply_v314
    s = apply_v314(s)

    # ---------- 28) v3.16.0：9 台载具逐层打印帧 + 打印完成「开出」tween ----------
    from units_v316_patch import apply_v316
    s = apply_v316(s)

    # ---------- 29) v3.17.0：线圈巨炮「古斯塔夫式」重做（384 宽画幅 · 162 体素横贯身管前后穿出）+ 版本号 ----------
    from units_v317_patch import apply_v317
    s = apply_v317(s)

    # ---------- 30) v3.18.0：线圈巨炮「红警2 法国巨炮」式重做（方形装甲大炮塔 + 186 体素长身管 + 液压俯仰缸；L2 回转 / L3 俯仰枢轴）+ 版本号 ----------
    from units_v318_patch import apply_v318
    s = apply_v318(s)

    # ---------- 31) v3.19.0：RA2 风格光标系统（默认/悬停/右键拖拽平移/边缘滚屏/放置/拆除/框选/UI 手型） ----------
    from units_v319_cursor import apply_v319
    s = apply_v319(s)

    # ---------- 32) v3.19.0：线圈巨炮「俯角大、仰角小」——预置仰角 36°→22°（放平），L3 limits (-14, +32) = 俯角 10° ~ 仰角 36°；画幅 472×202 ----------
    # 注：叠在第 31 步（光标系统，已把版本号 3.18.0 提到 3.19.0）之后；本补丁对版本号幂等（若已是 3.19.0 则只改文案）
    from units_v319_patch import apply_v319 as apply_v319_coilcannon
    s = apply_v319_coilcannon(s)

    # ---------- 33) v3.20.0：开局按地图声明点 yards 直接展开建造场（无空投）；运输车「攻击」集装箱 = 装载 / D 卸货部署；
    #                    部署光标 deploy（第 18 个光标）+ 选中再点自身 = D；左键框选 = 地图平面矩形 → 屏幕平行四边形 / 菱形 ----------
    from units_v320_patch import apply_v320
    s = apply_v320(s)

    # ---------- 34) v3.21.0：两座 1×1 防御塔（激光塔 / 棱镜塔）接入防御栏；无集装箱、直接建造 + 生长式落地 ----------
    from units_v321_patch import apply_v321
    s = apply_v321(s)

    # ---------- 35) v3.22.0：Bullet 投射物类（炮弹平飞爆 / 导弹弹道空爆 + 拦截血量；机枪弹除外） ----------
    from units_v322_patch import apply_v322
    s = apply_v322(s)

    # ---------- 36) v3.23.0：远程导弹按距离切换钱学森滑翔弹道（助推爬升 → 高空滑翔 → 末端俯冲） ----------
    from units_v323_patch import apply_v323
    s = apply_v323(s)

    # ---------- 37) v3.24.0：战斗闭环（索敌 / 开火 / 命中击毁 / 警戒追击 / Ctrl 强击 / 红方 AI / 棱镜中继） ----------
    from units_v324_patch import apply_v324
    s = apply_v324(s)

    # ---------- 38) v3.25.0：对地导弹双家族（ballistic / cruise）+ 导弹车最小射程后退走位 ----------
    from units_v325_patch import apply_v325
    s = apply_v325(s)

    # ---------- 39) v3.26.0：棱镜多级链式中继（链头→棱镜逐级延伸，链路记录 / 闪光 / 占位耗电） ----------
    from units_v326_patch import apply_v326
    s = apply_v326(s)

    # ---------- 40) v3.27.0：Bug B1 建筑拾取修复（透明像素不再按整张贴图包围盒回退，改占地足迹 + 中心容差） ----------
    from units_v327_patch import apply_v327
    s = apply_v327(s)

    # ---------- 41) v3.28.0：D1–D5 完工反馈 / idle 动画 / 去 T 命令 / 去进度 UI / 开出路径核对 ----------
    from units_v328_patch import apply_v328
    s = apply_v328(s)

    # ---------- 42) v3.29.0：F1 去选中框 / F2 打印厂 2×2 / F3 左键移动攻击 / F4 行驶朝向动画 / F5 载货口径 / F6 巨炮直建 ----------
    from units_v329_patch import apply_v329
    s = apply_v329(s)

    # ---------- 43) v3.30.0：G1 防御塔独立生产线 + 就绪手动部署（完工进 ready，点卡选点建出） ----------
    from units_v330_patch import apply_v330
    s = apply_v330(s)

    # ---------- 44) v3.31.0：H1 A* 网格寻路 + 逐段推进 + 动态避让让路 ----------
    from units_v331_patch import apply_v331
    s = apply_v331(s)

    # ---------- 45) v3.32.0：H2 战斗 AI 走位接入寻路（追击/后撤走 A*、射程边缘格、显式清路径、段时长按速度） ----------
    from units_v332_patch import apply_v332
    s = apply_v332(s)

    # ---------- 46) v3.33.0：Batch A 第一段（C6 伤害档位 / F5 车斗精灵 / C5 中继遮挡 / F6 残留清理） ----------
    from units_v333_patch import apply_v333
    s = apply_v333(s)

    # ---------- 47) v3.33.1：Batch A 第二段（D3 运输车统一开出 / v330 双槽位·取消·就绪清单 / C5 持续链光线） ----------
    from units_v3331_patch import apply_v3331
    s = apply_v3331(s)

    # ---------- 48) v3.34.0：Batch B（8向寻路+二叉堆 / 多选阵型 / 目标跟踪重规划 / 体积半径字段 / F4 朝向相位 / 去怪诞文案） ----------
    from units_v334_patch import apply_v334
    s = apply_v334(s)

    # ---------- 49) v3.35.0：Batch C（导弹尾迹粒子流 / 地形高度采样 / 俯仰角近似 / 电力供需占位 / 胜负判定+最简增援+结束态横幅） ----------
    from units_v335_patch import apply_v335
    s = apply_v335(s)

    # ---------- 50) v3.36.0：现场反馈第一批（去常驻蓝框 / 去掉贴图平面整体旋转；装配不外显·进度条·朝向帧后续增量） ----------
    from units_v336_patch import apply_v336
    s = apply_v336(s)

    # ---------- 51) v3.37.0：8 向朝向单位图集（heading/阵营/受损选帧，缺帧回退旧单帧） ----------
    from units_v337_patch import apply_v337
    s = apply_v337(s)

    # ---------- 52) v3.38.0：分层 BODY/TURRET 双网格（车体 heading/阵营/受损，炮塔 aim 回转+俯仰三档） ----------
    from units_v338_patch import apply_v338
    s = apply_v338(s)

    OUT.write_text(s, encoding="utf-8")
    print(f"-> {OUT}  {OUT.stat().st_size / 1048576:.2f} MB")


if __name__ == "__main__":
    main()