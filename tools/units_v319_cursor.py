#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.19 补丁（build_units_game.py 第 31 步，叠在 v318 之后）：红警（RA2）风格光标系统。

内容：
  1) 把 32x32 像素光标（tools/gen_ra2_cursors.py 产物 build/units_game/cursors/cursors_meta.json）
     以 data URI 注入 CSS 变量 + JS 状态机；
  2) 停用 base `syncBuildPanel()` 里写死的 `style.cursor = 'crosshair'/'cell'/'default'`，改成刷新 __CURSOR；
  3) 光标状态机（优先级）：
       右键长按/拖拽平移(pan) > 左键框选拖拽(area) > 窗口边缘滚屏 8 向(edge-*) >
       建造放置 place / place-bad（读 bldGhostState.ok）> 拆除 demolish >
       悬停可选单位/建筑(select) > 默认(default)
     UI 按钮/卡片/输入控件用 link 手型（CSS）。
  4) 右键新手势：右键按下 → 按住 260ms 或拖动 >6px 进入「平移视图」并显示 pan 光标
     （按 CAM_R/CAM_U 地面投影反算 panTarget，clampPan + updateCamera）；
     右键「快速点一下（未拖动）」仍执行原语义：取消蓝图 / 右键拆除建筑 / 退出拆除模式。
     base 的 contextmenu 监听被 capture 阶段拦截（preventDefault + stopImmediatePropagation），
     触摸长按/合成 contextmenu 走 legacy 分支。
  5) 底部提示条文案补充：RMB HOLD/DRAG · PAN VIEW、LMB DRAG · BOX SELECT。
  6) 暴露 window.__CURSOR（version/names/current/state/css/hotspot/raw/refresh）供自检。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
META_PATH = ROOT / "build" / "units_game" / "cursors" / "cursors_meta.json"

FALLBACK = {
    "default": "auto", "select": "pointer", "pan": "move",
    "edge-n": "n-resize", "edge-ne": "ne-resize", "edge-e": "e-resize", "edge-se": "se-resize",
    "edge-s": "s-resize", "edge-sw": "sw-resize", "edge-w": "w-resize", "edge-nw": "nw-resize",
    "place": "crosshair", "place-bad": "not-allowed", "demolish": "crosshair",
    "area": "crosshair", "link": "pointer", "wait": "wait", "deploy": "pointer",
}


def _build_css(repo):
    vars_ = []
    for name, m in repo.items():
        hx, hy = m["hotspot"]
        vars_.append('  --ra2-cur-%s: url("%s") %d %d;' % (name, m["data_uri"], hx, hy))
    return (
        '<style id="ra2-cursor-css">\n'
        ':root {\n' + "\n".join(vars_) + "\n}\n"
        'html, body { cursor: var(--ra2-cur-default), auto; }\n'
        'button, a, label, select, summary, input[type="checkbox"], input[type="range"], input[type="button"],\n'
        '.build-item, .prod-item, .fui-btn, .ra-tab, .tab, .bi-ic, [role="button"] {\n'
        '  cursor: var(--ra2-cur-link), pointer;\n'
        '}\n'
        'input[type="text"], input[type="number"], textarea { cursor: var(--ra2-cur-default), text; }\n'
        '#viewport canvas, canvas.ra2-default { cursor: var(--ra2-cur-default), auto; }\n'
        'body.ra2-dragging { user-select: none; -webkit-user-select: none; }\n'
        '</style>\n'
    )


def _build_js(repo):
    items = []
    for name, m in repo.items():
        items.append("    %s: { uri: %s, hot: [%d, %d], fb: %s }" % (
            json.dumps(name), json.dumps(m["data_uri"]), m["hotspot"][0], m["hotspot"][1], json.dumps(FALLBACK.get(name, "auto"))))
    repo_js = "{\n" + ",\n".join(items) + "\n  }"
    return r"""
/* =====================================================================
 * UNITS v3.19 · RA2 风格光标系统（tools/units_v319_cursor.py）
 * 普通 / 悬停可选 / 右键长按·拖拽平移 / 边缘滚屏 8 向 / 放置(可·不可) / 拆除 / 框选 / UI 手型
 * ===================================================================== */
(() => {
  'use strict';
  const REPO = __CUR_REPO__;
  const FALLBACK = { 'default': 'auto', 'select': 'pointer', 'pan': 'move', 'edge-n': 'n-resize', 'edge-ne': 'ne-resize', 'edge-e': 'e-resize', 'edge-se': 'se-resize', 'edge-s': 's-resize', 'edge-sw': 'sw-resize', 'edge-w': 'w-resize', 'edge-nw': 'nw-resize', 'place': 'crosshair', 'place-bad': 'not-allowed', 'demolish': 'crosshair', 'area': 'crosshair', 'link': 'pointer', 'wait': 'wait' };
  const cv = renderer.domElement;
  let EDGE = 24; try { EDGE = EDGE_MARGIN; } catch (err) { /* base 未暴露则用 24 */ }
  const DRAG_PX = 6, HOLD_MS = 260;
  const S = {
    name: '', x: -1, y: -1, onCanvas: false,
    rDown: false, rMoved: false, rHold: false, rActive: false, rId: null, rBtn: -1, rT0: 0, rTimer: 0,
    lCand: null, lDrag: false,
    hover: null, justRcT: -1e9,
  };

  function cssVal(name) {
    const c = REPO[name] || REPO.default;
    return 'url("' + c.uri + '") ' + c.hot[0] + ' ' + c.hot[1] + ', ' + (FALLBACK[name] || c.fb || 'auto');
  }
  function apply(name) {
    if (!REPO[name]) name = 'default';
    if (name === S.name) return;
    const prev = S.name || 'default';
    S.name = name;
    cv.style.cursor = cssVal(name);
    if (document.body) document.body.dataset.cur = name;
    try { window.dispatchEvent(new CustomEvent('ra2cursor', { detail: { name: name, prev: prev } })); } catch (err) { /* noop */ }
  }

  const rectOf = () => cv.getBoundingClientRect();
  function overCanvas(x, y) {
    const r = rectOf();
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  }
  function hoverTarget(x, y) {
    if (!overCanvas(x, y)) return null;
    try {
      const P = window.__PRINT;
      if (P && typeof P.pickUnitAt === 'function') {
        const uid = P.pickUnitAt(x, y);
        if (uid != null) return { kind: 'unit', uid: uid };
      }
    } catch (err) { /* noop */ }
    try {
      const b = pickBuildingAt(x, y);
      if (b) return { kind: 'building', uid: b.uid, type: b.type };
    } catch (err) { /* noop */ }
    return null;
  }
  function edgeMask(x, y) {
    if (x < 0 || y < 0 || x > window.innerWidth || y > window.innerHeight) return 0;
    let m = 0;
    if (x <= EDGE) m |= 1; else if (x >= window.innerWidth - EDGE) m |= 2;
    if (y <= EDGE) m |= 4; else if (y >= window.innerHeight - EDGE) m |= 8;
    return m;
  }
  const EDGE_NAME = { 1: 'edge-w', 2: 'edge-e', 4: 'edge-n', 8: 'edge-s', 5: 'edge-nw', 9: 'edge-sw', 6: 'edge-ne', 10: 'edge-se' };

  function pickName() {
    if (S.rActive) return 'pan';
    if (S.lDrag) return 'area';
    if (S.x >= 0 && S.y >= 0) {                      /* 边缘滚屏：按 base 语义覆盖整个窗口（含侧栏边缘） */
      const em = edgeMask(S.x, S.y);
      if (em && EDGE_NAME[em]) return EDGE_NAME[em];
    }
    if (S.onCanvas) {
      if (bldBuildMode) return (bldGhostState && bldGhostState.ok === false) ? 'place-bad' : 'place';
      if (bldDemolishMode) return 'demolish';
      if (S.hover) return 'select';
    }
    return 'default';
  }
  function refresh() { apply(pickName()); }

  /* ---------- 相机拖拽平移：屏幕像素位移 → 地面世界位移（按 CAM_R / CAM_U 反算） ---------- */
  function panByPx(dx, dy) {
    if (!dx && !dy) return;
    const rx = CAM_R.x, rz = CAM_R.z;
    const ux = CAM_U.x, uz = CAM_U.z;
    const u2 = (ux * ux + uz * uz) || 1;
    const a = dx * PX;                 // 屏幕右方向的地面分量
    const b = -dy * PX / u2;           // 屏幕上下方向的地面投影（按屏幕 y 量纲反算）
    panTarget.x -= (a * rx + b * ux);
    panTarget.z -= (a * rz + b * uz);
    try { clampPan(); updateCamera(); } catch (err) { /* noop */ }
  }

  /* ---------- 右键原语义（快速点按，不拖动时） ---------- */
  function legacyRightClick(e) {
    if (bldBuildMode) { cancelBuildMode(); setStatus('BLUEPRINT CANCELLED'); return; }
    let b = null;
    try { b = pickBuildingAt(e.clientX, e.clientY); } catch (err) { /* noop */ }
    if (b) { removeBuilding(b.uid); hideBldGhost(); return; }
    if (bldDemolishMode) setDemolishMode(false);
  }

  function endPan(commit) {
    if (S.rTimer) { clearTimeout(S.rTimer); S.rTimer = 0; }
    const wasActive = S.rActive || S.rMoved || S.rHold;
    S.rDown = false; S.rMoved = false; S.rHold = false; S.rActive = false; S.rId = null; S.rBtn = -1;
    if (document.body) document.body.classList.remove('ra2-dragging');
    refresh();
    return wasActive;
  }

  /* ---------- 右键：按下 ---------- */
  function onRightDown(e) {
    if (e.button !== 2 || e.pointerType === 'touch') return;
    S.rDown = true; S.rMoved = false; S.rHold = false; S.rActive = false;
    S.rId = e.pointerId; S.rBtn = e.button;
    S.rSX = e.clientX; S.rSY = e.clientY; S.rLX = e.clientX; S.rLY = e.clientY;
    S.x = e.clientX; S.y = e.clientY; S.onCanvas = true;
    if (S.rTimer) clearTimeout(S.rTimer);
    S.rTimer = setTimeout(() => {
      S.rTimer = 0;
      if (S.rDown && !S.rMoved) {
        S.rHold = true; S.rActive = true;
        if (document.body) document.body.classList.add('ra2-dragging');
        try { setStatus('VIEW PAN · 拖拽平移视图'); } catch (err) { /* noop */ }
        refresh();
      }
    }, HOLD_MS);
  }

  window.addEventListener('pointermove', (e) => {
    S.x = e.clientX; S.y = e.clientY;
    S.onCanvas = (e.target === cv) || (S.rActive && S.rDown);
    if (S.rDown && (e.pointerId === S.rId || S.rId == null)) {
      const ddx = e.clientX - S.rLX, ddy = e.clientY - S.rLY;
      if (!S.rMoved && Math.hypot(e.clientX - S.rSX, e.clientY - S.rSY) > DRAG_PX) S.rMoved = true;
      if (S.rMoved) {
        if (!S.rActive) S.rActive = true;
        if (document.body) document.body.classList.add('ra2-dragging');
        panByPx(ddx, ddy);
        S.rLX = e.clientX; S.rLY = e.clientY;
      }
    }
    if (S.lCand && !S.lDrag) {
      if (Math.hypot(e.clientX - S.lCand.x, e.clientY - S.lCand.y) > DRAG_PX) S.lDrag = true;
    }
    if (S.onCanvas && !S.rActive && !S.lDrag) {
      S.hover = (bldBuildMode || bldDemolishMode) ? null : hoverTarget(e.clientX, e.clientY);
    } else {
      S.hover = null;
    }
    refresh();
  }, { passive: true });

  window.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'touch') return;
    if (e.button === 2) {
      S.x = e.clientX; S.y = e.clientY;
      onRightDown(e);
      refresh();
      return;
    }
    if (e.button === 0 && e.target === cv && !bldBuildMode && !bldDemolishMode) {
      S.lCand = { x: e.clientX, y: e.clientY }; S.lDrag = false;
    }
  }, true);

  window.addEventListener('pointerup', (e) => {
    if (e.pointerType === 'touch') return;
    if (e.button === 2 && (S.rDown || S.rActive)) {
      const wasDrag = S.rActive || S.rMoved || S.rHold;
      endPan();
      if (!wasDrag) {
        S.justRcT = performance.now();
        legacyRightClick(e);
      } else {
        try { setStatus('VIEW · PAN READY'); } catch (err) { /* noop */ }
      }
      refresh();
      return;
    }
    if (e.button === 0) { S.lCand = null; S.lDrag = false; refresh(); }
  }, true);

  window.addEventListener('pointercancel', (e) => {
    if (e.pointerType === 'touch') return;
    if (e.button === 2 || S.rDown) endPan();
    S.lCand = null; S.lDrag = false; refresh();
  }, true);

  window.addEventListener('blur', () => { endPan(); S.lCand = null; S.lDrag = false; refresh(); });
  document.addEventListener('mouseleave', () => { S.onCanvas = false; S.hover = null; refresh(); });

  /* ---------- 拦截 base 的 contextmenu（右键语义由本模块统一调度） ---------- */
  cv.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (S.rDown || S.rActive) return;                          /* 右键按住中：等 pointerup 判定 */
    if (performance.now() - S.justRcT < 500) return;            /* 刚在 pointerup 里处理过 */
    legacyRightClick(e);                                        /* 触摸长按 / 合成 contextmenu */
    refresh();
  }, true);

  /* ---------- 其他状态变化源：模式切换 / 键盘 / 滚轮 / 尺寸变化 ---------- */
  window.addEventListener('keyup', () => setTimeout(refresh, 0));
  window.addEventListener('resize', () => setTimeout(refresh, 0));
  cv.addEventListener('wheel', () => setTimeout(refresh, 30), { passive: true });

  /* 低频兜底轮询（捕捉面板点击等不经过 canvas 的模式切换；hover 仅在指针移动时更新） */
  setInterval(() => { if (S.onCanvas) refresh(); else if (S.name !== 'default') refresh(); }, 140);

  /* 暴露自检 / 手动放置入口（v3.11+ 建造卡改为生产队列，bldBuildMode 走此入口） */
  try {
    Object.assign(window.__TACTICAL, {
      setBuildMode: (t) => setBuildMode(t),
      cancelBuildMode: () => cancelBuildMode(),
      buildMode: () => (bldBuildMode ? (bldBuildMode.type || true) : null),
      demolishMode: () => !!bldDemolishMode,
    });
  } catch (err) { /* noop */ }

  /* 暴露自检 API */
  window.__CURSOR = {
    version: '1.0.0',
    names: Object.keys(REPO),
    current: () => S.name || 'default',
    css: (n) => cssVal(n),
    hotspot: (n) => (REPO[n] ? REPO[n].hot.slice() : null),
    dataUri: (n) => (REPO[n] ? REPO[n].uri : null),
    refresh: () => { refresh(); return S.name; },
    state: () => ({
      name: S.name, x: S.x, y: S.y, onCanvas: S.onCanvas,
      rDown: S.rDown, rHold: S.rHold, rMoved: S.rMoved, rActive: S.rActive,
      lDrag: S.lDrag, edge: edgeMask(S.x, S.y), hover: S.hover,
      build: bldBuildMode ? (bldBuildMode.type || true) : null,
      ghostOk: bldGhostState ? !!bldGhostState.ok : null,
      demolish: !!bldDemolishMode,
    }),
    _panByPx: panByPx,
    _probe: (x, y) => hoverTarget(x, y),
  };
  refresh();
})();
""".replace("__CUR_REPO__", repo_js)


def apply_v319(s: str) -> str:
    repo = {m["name"]: m for m in json.loads(META_PATH.read_text(encoding="utf-8"))}

    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # 1) CSS（</head> 前，晚于 base 样式表）
    assert 'id="ra2-cursor-css"' not in s, "v315 css already applied"
    rep("\n</head>", "\n" + _build_css(repo) + "</head>", "v319-css")

    # 2) 停用 base 写死的 canvas 光标（改由 __CURSOR 状态机接管）
    rep("  renderer.domElement.style.cursor = bldBuildMode ? 'crosshair' : (bldDemolishMode ? 'cell' : 'default');",
        "  if (window.__CURSOR) window.__CURSOR.refresh();   /* v3.19: canvas 光标交给 __CURSOR 状态机 */",
        "v319-base-cursor-line")

    # 3) 底部提示条
    old_hint = ('<span class="hint">EDGE · SCROLL　　R · RESET VIEW　　F · FULLSCREEN　　CLICK · PLACE　　'
                'RMB · DEMOLISH　　ESC · CANCEL</span>')
    new_hint = ('<span class="hint">EDGE · SCROLL　　RMB HOLD/DRAG · PAN VIEW　　RMB CLICK · DEMOLISH　　'
                'LMB DRAG · BOX SELECT　　R · RESET VIEW　　F · FULLSCREEN　　ESC · CANCEL</span>')
    rep(old_hint, new_hint, "v319-hint")

    # 4) 追加 JS 模块（脚本末尾、</script> 前）
    rep("\n</script>\n</body>\n</html>\n", _build_js(repo) + "\n</script>\n</body>\n</html>\n", "v319-module")

    # 5) 版本号 3.18.0 → 3.19.0（title / 副标 / ro-style / v3OnlineText / __UNITS.version / U.version）
    n18 = s.count("3.18.0")
    assert n18 >= 10, n18
    s = s.replace("3.18.0", "3.19.0")
    assert s.count("UNITS v3.19.0") >= 5 and "U.version = '3.19.0'" in s and "version: '3.19.0'" in s
    return s