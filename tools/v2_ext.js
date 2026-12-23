/* =====================================================================
 *  TACTICAL GRID // SMOOTH v2 — v2 extension（追加在 fusion_ext.js 之后，同一 module 作用域）
 *  1) 小地图建筑标记统一修正：v1 的 12 类建筑点位公式多加 HALF_W/HALF_D（落点跑出画布）；
 *     v2 直接从原始地形小地图（origDrawMinimapBld）出发，为全部 14 类 / 所有损坏等级统一画点。
 *  2) 底栏状态文案 / STYLE 读数（SMOOTH v2 · level）。
 *  3) 调试钩子 window.__SMOOTH。不改动 buildings_ext.js / fusion_ext.js 源文件。
 * ===================================================================== */
(function () {
  'use strict';

  const SMOOTH_LEVEL = (BLD_META.smooth && BLD_META.smooth.level) || 'light';
  const SMOOTH_VERSION = BLD_META.version || '2.0.0';

  /* ---- 1) 小地图：14 类建筑 + 四级损坏配色 ---- */
  drawMinimap = function () {
    origDrawMinimapBld();
    if (!BUILDINGS.length || !mmPx) return;
    for (const b of BUILDINGS) {
      const x = mmOx + (b.col + b.size[0] / 2) * mmPx;
      const y = mmOy + (b.row + b.size[1] / 2) * mmPx;
      const s = b.size[0] >= 2 ? 3.2 : 2.2;
      let c = '#00e5ff';
      if (b.state === 'damaged') c = '#ff8a3d';
      else if (b.state === 'damaged_l2') c = '#ffb347';
      else if (b.state === 'damaged_l1') c = '#ffd25c';
      else if (b.accent === 'red') c = '#ff5a44';
      mmCtx.fillStyle = c;
      mmCtx.fillRect(x - s / 2, y - s / 2, s, s);
      mmCtx.fillStyle = 'rgba(0,0,0,0.55)';
      mmCtx.fillRect(x - s / 2 - 0.6, y - s / 2 - 0.6, s + 1.2, 1.0);
    }
  };
  drawMinimap();

  /* ---- 2) 底栏文案 / STYLE 读数 ---- */
  const smoothOnlineText = () => (window.innerWidth <= 600 ? 'SMOOTH v2 · 14 UNITS' : 'SMOOTH v2 ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS');
  const applySmoothStatus = () => {
    setStatus(smoothOnlineText());
    const el = document.getElementById('ro-style');
    if (el) el.textContent = 'SMOOTH v2 · ' + SMOOTH_LEVEL;
  };
  if (bldAtlasReady) {
    applySmoothStatus();
  } else {
    const _prevOnload = bldImg.onload;
    bldImg.onload = function () {
      if (typeof _prevOnload === 'function') _prevOnload.call(this);
      applySmoothStatus();
    };
  }

  /* ---- 3) 调试 / 自检钩子 ---- */
  const SMOOTH_API = {
    version: SMOOTH_VERSION,
    level: SMOOTH_LEVEL,
    pipeline: 'tools/smooth_v2.py',
    meta: BLD_META.smooth || null,
    fixedMinimap: true,
  };
  window.__SMOOTH = SMOOTH_API;
  Object.assign(BLD_API, { SMOOTH: SMOOTH_API });
  Object.assign(window.__TACTICAL, { SMOOTH: SMOOTH_API });
})();
