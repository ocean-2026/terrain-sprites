/* =====================================================================
 *  TACTICAL GRID // FUSION v1 — fusion extension（追加在 buildings_ext.js 之后，同一 module 作用域）
 *  职责：把两台聚变电站接入既有建筑运行时（零改动 buildings_ext.js）：
 *    - BLD_SHORT / BLD_CAT_SHORT 补全（BUILD 列表用短名、category=power → PWR）
 *    - 多级损坏态：fusion_* 支持 intact / damaged_l1 / damaged_l2 / damaged（L0..L3）
 *      bldSpriteId 包装：fusion 类型无 intact_red 时忽略红方 accent；其余类型透传原实现
 *    - API：setBuildingDamage(uid, state)、setFusionDamage(state)、fusionStats()
 *    - 重建 BUILD 列表（含两台聚变电站图标）、刷新统计 / 小地图 / 初始 TARGET 行
 * ===================================================================== */
(function () {
  'use strict';

  /* ---- 短名 / 分类 ---- */
  BLD_SHORT.fusion_ring = '聚变·环';
  BLD_SHORT.fusion_titan = '聚变·泰坦';
  BLD_CAT_SHORT.power = 'PWR';
  BLD_STATE_CN.damaged_l1 = '受损 L1';
  BLD_STATE_CN.damaged_l2 = '受损 L2';

  const FUSION_STATES = ['intact', 'damaged_l1', 'damaged_l2', 'damaged'];
  const FUSION_DAMAGE_CN = { intact: 'L0 完好', damaged_l1: 'L1 轻度', damaged_l2: 'L2 中度', damaged: 'L3 严重' };
  const FUSION_TYPES = ['fusion_ring', 'fusion_titan'];

  /* ---- 多级损坏态 sprite 解析（包装 bldSpriteId） ---- */
  const _fusionOrigSpriteId = bldSpriteId;
  bldSpriteId = function (type, state, accent) {
    const t = BLD_TYPES[type];
    if (t && t.damageLevels) {
      if (state && t.sprites[state]) return t.sprites[state];
      return t.sprites.damaged;
    }
    return _fusionOrigSpriteId(type, state, accent);
  };

  /* ---- 单座 / 全部聚变电站的损坏等级切换 ---- */
  function normFusionState(state) {
    if (typeof state === 'number') return FUSION_STATES[Math.max(0, Math.min(3, state | 0))];
    if (FUSION_STATES.indexOf(state) >= 0) return state;
    if (state === 'l1') return 'damaged_l1';
    if (state === 'l2') return 'damaged_l2';
    return 'intact';
  }
  function setBuildingDamage(uid, state) {
    const b = BUILDINGS.find((x) => x.uid === uid);
    if (!b) return false;
    const t = BLD_TYPES[b.type];
    if (!t || !t.damageLevels) return false;
    b.state = normFusionState(state);
    rebuildBuildings();
    if (bldHoverUid === uid || (bldSelectedUid === uid && bldHoverTile)) bldSetTargetRows(b, bldHoverTile, null);
    setStatus(`FUSION STATE · ${t.nameZh} → ${FUSION_DAMAGE_CN[b.state]}`);
    return true;
  }
  function setFusionDamage(state) {
    const s = normFusionState(state);
    let n = 0;
    for (const b of BUILDINGS) {
      const t = BLD_TYPES[b.type];
      if (t && t.damageLevels) { b.state = s; n++; }
    }
    rebuildBuildings();
    const hov = bldHoverUid ? BUILDINGS.find((x) => x.uid === bldHoverUid) : null;
    if (hov) bldSetTargetRows(hov, bldHoverTile, null);
    setStatus(`FUSION STATE × ${n} → ${FUSION_DAMAGE_CN[s]}`);
    return n;
  }
  function fusionStats() {
    const st = { total: 0, byState: { intact: 0, damaged_l1: 0, damaged_l2: 0, damaged: 0 }, byType: {} };
    for (const b of BUILDINGS) {
      const t = BLD_TYPES[b.type];
      if (!t || !t.damageLevels) continue;
      st.total++;
      st.byState[b.state] = (st.byState[b.state] || 0) + 1;
      st.byType[b.type] = (st.byType[b.type] || 0) + 1;
    }
    return st;
  }

  /* ---- 恢复 base 后（RESET / 初始）重绘图标与统计 ---- */
  createBuildList();
  drawBuildIcons();
  syncBuildPanel();
  updateBuildingStats();
  bldSetTargetRows(null, null, null);

  /* ---- 小地图：多级损坏色（damaged_l1/l2 也显示橙；保持与既有包装兼容） ---- */
  const _fusionOrigMM = drawMinimap;
  drawMinimap = function () {
    _fusionOrigMM();
    if (!mmPx) return;
    for (const b of BUILDINGS) {
      const t = BLD_TYPES[b.type];
      if (!t || !t.damageLevels) continue;
      if (b.state === 'intact') continue;
      /* 小地图坐标：drawMinimap 的像素映射是 mmOx + worldX+mmPx·(…+HALF_W)，格 (col,row) 中心 = mmOx+(col+0.5)·mmPx；
         这里按格坐标直接换算（与 demo_script 的 world 约定一致，不再加 HALF_W/HALF_D，否则落点会跑出画布） */
      const x = mmOx + (b.col + b.size[0] / 2) * mmPx;
      const y = mmOy + (b.row + b.size[1] / 2) * mmPx;
      const s = b.size[0] >= 2 ? 3.2 : 2.2;
      mmCtx.fillStyle = b.state === 'damaged' ? '#ff8a3d' : (b.state === 'damaged_l2' ? '#ffb347' : '#ffd25c');
      mmCtx.fillRect(x - s / 2, y - s / 2, s, s);
    }
  };

  /* ---- 调试 / 自检钩子 ---- */
  const FUSION_API = {
    types: FUSION_TYPES,
    states: FUSION_STATES,
    damageCn: FUSION_DAMAGE_CN,
    meta: BLD_META.fusion || null,
    setBuildingDamage,
    setFusionDamage,
    stats: fusionStats,
    normState: normFusionState,
    preset: PRESET_LAYOUT.filter((p) => String(p[0]).startsWith('fusion_')),
  };
  window.__FUSION = FUSION_API;
  Object.assign(BLD_API, { FUSION: FUSION_API, setBuildingDamage, setFusionDamage, fusionStats, setFusionDamageAll: setFusionDamage, spriteId: bldSpriteId });
  Object.assign(window.__TACTICAL, { FUSION: FUSION_API, setBuildingDamage, setFusionDamage, fusionStats });

  /* ---- 底栏状态文案：等图集 onload 的 'ATLAS ONLINE · BUILDINGS' 之后改写成聚变版 ---- */
  /* 桌面：完整文案；窄屏（<=600px）用短文案，配合 40vw 上限避免底栏被截成半词（审美评审 N4） */
  const fusionOnlineText = () => (window.innerWidth <= 600 ? 'FUSION · 14 UNITS' : 'FUSION ATLAS ONLINE · 12 BUILDINGS + 2 REACTORS');
  const FUSION_ONLINE_TEXT = fusionOnlineText();
  if (bldAtlasReady) {
    setStatus(FUSION_ONLINE_TEXT);
  } else {
    const _fusionImgOnload = bldImg.onload;
    bldImg.onload = function () {
      if (typeof _fusionImgOnload === 'function') _fusionImgOnload.call(this);
      setStatus(FUSION_ONLINE_TEXT);
    };
  }
})();