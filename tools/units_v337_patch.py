# -*- coding: utf-8 -*-
"""v3.37.0 补丁（补丁链第 51 步，3.36.0 → 3.37.0，8 向朝向单位图集接入）。

本批范围：
  - 注入 window.__UNIT_DIR_META__（unit_dir_meta.json）与 window.__UNIT_DIR_ATLAS_URL__
    （unit_dir_atlas.png，data URL）；
  - 新增独立 InstancedMesh（DL）+ 复用既有 U_VERT/U_FRAG 着色器，按
    lastHeading（无则退 opt.heading）选 8 向帧、按 team / 受损比选 layer
    （blue→intact/damaged，red→red/red_damaged，placeholder→placeholder）；
  - 锚点偏移沿用既有单位口径：CAM_R 向 (W/2-anchor[0])*BLD_S_PX*sc，
    CAM_U 向 (anchor[1]-H/2)*BLD_S_PX*sc；基向量保持轴对齐（不扭转贴图平面）；
  - 硬性回退：缺台 / 缺 layer / 缺帧 / 缺 atlasRect / meta 或图集未就绪 → 旧
    unit_meta 的 sprites.intact 单帧直立显示，不抛错、不崩图、不出空白实例；
    transport 不在 dir meta 内，必然走回退。
  - v1 受损阈值 hp/maxHp < 0.5（既有建筑口径 0.4；单位此前无受损判定口径，
    本批先取 0.5，待调优）。

v1 明确不做（第二批增量，仅留接口 / 注释，禁止硬编码假动画）：炮塔独立回转、
炮管俯仰、履带 / 主动轮滚动、开火后坐 + 炮口焰、阵亡爆炸短帧；阵亡沿用既有
hp≤0 移出逻辑。cameo 图标 / 2D 像素拾取 v1 仍用旧 intact 单帧。

约定：确定性字符串替换，锚点命中 == 1；版本整串 replace；幂等；不手改产物 HTML。
"""
from __future__ import annotations

import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UG = ROOT / "build" / "units_game"


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


# 插在 v3.16 装配帧层（PL）创建之后：复用 mkLayer316 / U_VERT / U_FRAG / unitGround
# / fogShade / clamp01 / BLD_S_PX / CAM_R/U/N / HEIGHT_STEP / _uPos/_uR/_uU / _m4 等既有作用域。
DIR_JS = r"""
  /* ==================== v3.37.0：8 向朝向单位图集层 ==================== */
  const DMETA = window.__UNIT_DIR_META__ || null;
  const DMETA_BY_KEY = {};
  if (DMETA && DMETA.units) { for (const du of DMETA.units) DMETA_BY_KEY[du.key] = du; }
  const dTex = new THREE.Texture();
  const dImg = new Image();
  let dReady = false;
  if (DMETA && DMETA.atlas && window.__UNIT_DIR_ATLAS_URL__) {
    dTex.flipY = false; dTex.magFilter = THREE.NearestFilter; dTex.minFilter = THREE.NearestFilter;
    dTex.generateMipmaps = false; dTex.colorSpace = THREE.NoColorSpace;
    dImg.onload = () => { dTex.image = dImg; dTex.needsUpdate = true; dReady = true; };
    dImg.onerror = () => { dReady = false; };
    dImg.src = window.__UNIT_DIR_ATLAS_URL__;
  }
  const DIR_DMG_RATIO = 0.5;   /* v1 受损阈值：hp/maxHp < 0.5 判受损（既有建筑口径 0.4；单位此前无口径，待调优） */
  function dirLayerOf(u) {
    const team = u && u.team;
    const dmg = (u && u.maxHp && u.hp != null) ? (u.hp / u.maxHp) < DIR_DMG_RATIO : false;
    if (team === 'red') return dmg ? 'red_damaged' : 'red';
    if (team === 'placeholder') return 'placeholder';
    return dmg ? 'damaged' : 'intact';
  }
  function dirHeadingK(heading) {
    let h = Number(heading) || 0;
    h = h % (Math.PI * 2); if (h < 0) h += Math.PI * 2;
    return ((Math.round(h / (Math.PI / 4))) % 8 + 8) % 8;
  }
  /* 解析 dir 帧；任一缺台 / 缺 layer / 缺帧 / 缺 atlasRect / meta 未就绪 → null（回退旧单帧）。
     v1：炮塔回转 / 炮管俯仰 / 履带滚动 / 后坐炮焰 / 阵亡帧均未做，帧内仅车体 8 向。 */
  function dirFrameFor(key, u, heading) {
    if (!DMETA || !DMETA.units || !dReady) return null;
    const du = DMETA_BY_KEY[key]; if (!du || !du.dir) return null;
    const layer = du.dir[dirLayerOf(u)]; if (!layer) return null;
    const fr = layer[dirHeadingK(heading)];
    if (!fr || !fr.atlasRect || fr.atlasRect.length !== 4) return null;
    const fs = du.frameSize || [fr.atlasRect[2], fr.atlasRect[3]];
    const an = fr.anchor || du.anchor || [fs[0] / 2, fs[1] / 2];
    return { rect: fr.atlasRect, W: fs[0], H: fs[1], anchor: an, topPx: fr.topPx };
  }
  const dMat = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: dTex }, uAtlasPx: { value: new THREE.Vector2(
      (DMETA && DMETA.atlas && DMETA.atlas.width) || 1, (DMETA && DMETA.atlas && DMETA.atlas.height) || 1) } },
    vertexShader: U_VERT, fragmentShader: U_FRAG,
    transparent: true, depthTest: true, depthWrite: true,
  });
  const DL = mkLayer316(dMat, UCAP, 903);
  function putDirInstance(slot, fr, c, r, lvl, sc, reveal, glow, bump) {
    const W = fr.W, H = fr.H, ax = fr.anchor[0], ay = fr.anchor[1];
    const [gx, gy, gz] = unitGround(c, r, lvl);
    _uPos.set(gx, gy + (bump || 0) * HEIGHT_STEP, gz)
      .addScaledVector(CAM_R, (W / 2 - ax) * BLD_S_PX * sc)
      .addScaledVector(CAM_U, (ay - H / 2) * BLD_S_PX * sc)
      .addScaledVector(CAM_N, 0.46 + 0.0006 * (c + r));
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc);
    _m4.makeBasis(_uR, _uU, CAM_N);
    _m4.setPosition(_uPos.x, _uPos.y, _uPos.z);
    DL.mesh.setMatrixAt(slot, _m4);
    DL.rect[slot * 4] = fr.rect[0]; DL.rect[slot * 4 + 1] = fr.rect[1];
    DL.rect[slot * 4 + 2] = W; DL.rect[slot * 4 + 3] = H;
    DL.rev[slot] = reveal; DL.shd[slot] = fogShade(c, r); DL.glw[slot] = clamp01(glow);
  }
  /* 自检 / 调试观测口：meta 就绪态、dir 层实例数、帧解析（含回退 null） */
  window.__UNIT_DIR__ = {
    ready: () => dReady, meta: DMETA, layerCount: () => DL.mesh.count,
    frameFor: dirFrameFor, keys: () => Object.keys(DMETA_BY_KEY),
  };
"""


def apply_v337(s: str, R=None, cut=None) -> str:
    # 幂等早退：本补丁已施加过（meta 脚本已在串内）→ 直接返回，不重复注入、不重复版本 replace。
    if "window.__UNIT_DIR_META__" in s:
        return s
    # 1) 注入 dir meta + 图集（data URL）
    meta_text = (UG / "unit_dir_meta.json").read_text(encoding="utf-8")
    atlas_b64 = base64.b64encode((UG / "unit_dir_atlas.png").read_bytes()).decode()
    inject = ('<script>window.__UNIT_DIR_META__ = ' + meta_text + '</script>\n'
              '<script>window.__UNIT_DIR_ATLAS_URL__ = "data:image/png;base64,' + atlas_b64 + '";</script>\n</head>')
    s = _rep_once(s, "</head>", inject, "v337-dir-meta-inject")

    # 2) DIR 层定义（紧跟 v3.16 PL 层之后）
    s = _rep_once(
        s,
        "  const PL = mkLayer316(pMat, PCAP, 902);",
        "  const PL = mkLayer316(pMat, PCAP, 902);" + DIR_JS,
        "v337-dir-layer",
    )

    # 3) syncUnitLayer：dir 帧优先，回退旧 mesh
    s = _rep_once(
        s,
        "    let slot = 0, pslot = 0;",
        "    let slot = 0, pslot = 0, dslot = 0;",
        "v337-sync-counters",
    )

    s = _rep_once(
        s,
        """      const glow = clamp01(1 - (now - u.born) / 0.5);
      u._glow = glow;
      putInstance(slot++, u.key, u.col, u.row, u.level, 1, 1, glow);""",
        """      const glow = clamp01(1 - (now - u.born) / 0.5);
      u._glow = glow;
      const _dFr = dirFrameFor(u.key, u, (u.lastHeading != null) ? u.lastHeading : (u.heading || 0));
      if (_dFr) { if (dslot < UCAP) putDirInstance(dslot++, _dFr, u.col, u.row, u.level, 1, 1, glow); }
      else if (slot < UCAP) putInstance(slot++, u.key, u.col, u.row, u.level, 1, 1, glow);""",
        "v337-sync-units",
    )

    s = _rep_once(
        s,
        """      const hd = Math.atan2(d.to[1] - d.from[1], d.to[0] - d.from[0]);
      putInstance(slot++, d.key, cf, rf, d.lvl, 1, 1, 0, bump, { heading: hd, phase: fr });""",
        """      const hd = Math.atan2(d.to[1] - d.from[1], d.to[0] - d.from[0]);
      const _dTeam = (d.unit && d.unit.team) || d.accent || 'blue';
      const _dHd = (d.unit && d.unit.lastHeading != null) ? d.unit.lastHeading : hd;
      const _dFrD = dirFrameFor(d.key, { team: _dTeam, hp: (d.unit && d.unit.hp), maxHp: (d.unit && d.unit.maxHp) }, _dHd);
      if (_dFrD) { if (dslot < UCAP) putDirInstance(dslot++, _dFrD, cf, rf, d.lvl, 1, 1, 0, bump); }
      else if (slot < UCAP) putInstance(slot++, d.key, cf, rf, d.lvl, 1, 1, 0, bump, { heading: hd, phase: fr });""",
        "v337-sync-drives",
    )

    s = _rep_once(
        s,
        """    uMesh.count = slot;
    uMesh.instanceMatrix.needsUpdate = true;
    uRectAttr.needsUpdate = true; uRevealAttr.needsUpdate = true; uShadeAttr.needsUpdate = true; uGlowAttr.needsUpdate = true;""",
        """    uMesh.count = slot;
    uMesh.instanceMatrix.needsUpdate = true;
    uRectAttr.needsUpdate = true; uRevealAttr.needsUpdate = true; uShadeAttr.needsUpdate = true; uGlowAttr.needsUpdate = true;
    DL.mesh.count = dslot;
    DL.mesh.instanceMatrix.needsUpdate = true;
    DL.rectAttr.needsUpdate = true; DL.revAttr.needsUpdate = true; DL.shdAttr.needsUpdate = true; DL.glwAttr.needsUpdate = true;""",
        "v337-sync-counts",
    )

    # 4) 版本整串 replace 3.36.0 → 3.37.0（幂等）
    if "3.36.0" in s:
        s = s.replace("3.36.0", "3.37.0")
    assert "3.36.0" not in s, "版本 3.36.0 残留"

    return s
