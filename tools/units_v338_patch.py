# -*- coding: utf-8 -*-
"""v3.38.0 补丁（补丁链第 52 步，3.37.0 → 3.38.0，第二批分层接线：BODY 车体层 + TURRET 炮塔层）。

本批范围：
  - 注入 window.__UNIT_LAYER_META__（unit_layer_meta.json）与
    window.__UNIT_LAYER_ATLAS_URL__（unit_layer_atlas，data URL；PNG 直嵌约 22.09MB 超
    20MiB 硬上限，注入侧用 Pillow 转 webp q≈76，mime 随 webp；dir 图集保持 v337 PNG 不动）；
  - 新增两个独立 InstancedMesh：BL（车体，renderOrder 904）+ TL（炮塔，renderOrder 905），
    各自独立 ShaderMaterial（共用同一张 layer atlas 纹理），复用既有 U_VERT/U_FRAG；
  - BODY 选帧：variant 复用 dirLayerOf（blue→intact/damaged，red→red/red_damaged，
    placeholder→placeholder），body[variant][k]，k=dirHeadingK(heading)；定位 / 锚点口径
    照 v337 putDirInstance（CAM_R 向 (W/2-ax)*BLD_S_PX*sc，CAM_U 向 (ay-H/2)*BLD_S_PX*sc）；
  - TURRET：炮塔不按朝向切帧，运行时在屏幕平面绕枢轴 2D 旋转。aim = 目标方向
    atan2(t.row-u.row, t.col-u.col)，无目标退 lastHeading；俯仰档按 u.pitch 简单阈值
    （>0.15rad→up，<-0.15rad→down，其余 level），turret[variant][档位] 取单帧；
    枢轴世界 = 车体锚点 + turretPivot 偏移（沿 CAM_R/CAM_U * BLD_S_PX*sc）；CPU 旋转实例
    基向量 R'=cosθ·CAM_R+sinθ·CAM_U，U'=-sinθ·CAM_R+cosθ·CAM_U，不改 GLSL；炮塔自身
    anchor / pivot 偏移在旋转后的局部基向量内计算；
  - 回退链：layer 命中 → BL + TL；否则 v337 dirFrameFor → DL 整车帧；再不行旧 uMesh 单帧。
    任一缺台 / 缺 variant / 缺 body 帧 / 缺 turret 帧 / 缺 atlasRect / meta 或图集未就绪
    → 整台回退（炮塔不单独挂出，避免双影 / 悬空 / 空白实例）；不抛错、不崩图。
  - 回退台名单：dir 有而 layer 没有 = c67、p79；transport 两者都没有（继续走 v337 之前
    的旧 intact 单帧）。这 3 台必须走既有回退链，不得落到新层。

v1 明确不做（后续批次，仅留接口 / 注释，禁止硬编码假动画）：履带 / 主动轮滚动、开火后坐 +
炮口焰、阵亡爆炸残骸帧；炮管俯仰仅三档选帧，不做连续角度插值；炮塔屏幕旋转与等距投影的
匹配度待复核。装配帧 / 2D 像素拾取 v1 仍用旧 intact 单帧（沿用 v337 N1 遗留）。

约定：确定性字符串替换，锚点命中 == 1；版本整串 replace；幂等早退；不手改产物 HTML。
"""
from __future__ import annotations
import base64
import io
from pathlib import Path
from PIL import Image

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


# 紧跟 v337 DIR 层观测口之后：复用 mkLayer316 / U_VERT / U_FRAG / unitGround / fogShade /
# clamp01 / BLD_S_PX / CAM_R/CAM_U/CAM_N / HEIGHT_STEP / _uPos/_uR/_uU/_m4 / dirLayerOf /
# dirHeadingK / UCAP 等既有作用域。
LAYER_JS = r"""
  /* ==================== v3.38.0：分层 BODY / TURRET 双网格 ==================== */
  const LMETA = window.__UNIT_LAYER_META__ || null;
  const LMETA_BY_KEY = {};
  if (LMETA && LMETA.units) { for (const lu of LMETA.units) LMETA_BY_KEY[lu.key] = lu; }
  const lTex = new THREE.Texture();
  const lImg = new Image();
  let lReady = false;
  if (LMETA && LMETA.atlas && window.__UNIT_LAYER_ATLAS_URL__) {
    lTex.flipY = false; lTex.magFilter = THREE.NearestFilter; lTex.minFilter = THREE.NearestFilter;
    lTex.generateMipmaps = false; lTex.colorSpace = THREE.NoColorSpace;
    lImg.onload = () => { lTex.image = lImg; lTex.needsUpdate = true; lReady = true; };
    lImg.onerror = () => { lReady = false; };
    lImg.src = window.__UNIT_LAYER_ATLAS_URL__;
  }
  /* v1 俯仰档阈值（弧度）：u.pitch > 0.15 → up，< -0.15 → down，其余 level；无目标 /
     平坦目标不推高低角。阈值为占位口径，待后续按炮管实际 limits 调优。 */
  function layerPoseOf(u) {
    const p = Number(u && u.pitch) || 0;
    if (p > 0.15) return 'up';
    if (p < -0.15) return 'down';
    return 'level';
  }
  /* 解析分层帧：body 8 向 + turret 中性帧（屏幕平面回转）；任一缺失 → null 整台回退 dir/旧帧。
     炮塔帧缺失时不单独挂出，避免车体 / 炮塔错位双影。 */
  function layerFrameFor(key, u, heading) {
    if (!LMETA || !LMETA.units || !lReady) return null;
    const lu = LMETA_BY_KEY[key]; if (!lu) return null;
    const variant = dirLayerOf(u);
    const bodyV = lu.body && lu.body[variant];
    const bfr = bodyV ? bodyV[dirHeadingK(heading)] : null;
    if (!bfr || !bfr.atlasRect || bfr.atlasRect.length !== 4) return null;
    const tv = lu.turret && lu.turret[variant];
    let tfr = null;
    if (tv) {
      const pose = layerPoseOf(u);
      tfr = tv[pose] || tv.level || null;
      if (!tfr || !tfr.atlasRect || tfr.atlasRect.length !== 4) tfr = null;
    }
    if (!tfr) return null;
    const W = lu.frameSize[0], H = lu.frameSize[1];
    return {
      lu: lu, variant: variant, W: W, H: H, pose: layerPoseOf(u),
      pivot: lu.turretPivot || [W / 2, H / 2],
      bodyRect: bfr.atlasRect, bodyAnchor: bfr.anchor || lu.anchor,
      turretRect: tfr.atlasRect, turretAnchor: tfr.anchor || lu.anchor,
    };
  }
  const lMatB = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: lTex }, uAtlasPx: { value: new THREE.Vector2(
      (LMETA && LMETA.atlas && LMETA.atlas.width) || 1, (LMETA && LMETA.atlas && LMETA.atlas.height) || 1) } },
    vertexShader: U_VERT, fragmentShader: U_FRAG,
    transparent: true, depthTest: true, depthWrite: true,
  });
  const lMatT = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: lTex }, uAtlasPx: { value: new THREE.Vector2(
      (LMETA && LMETA.atlas && LMETA.atlas.width) || 1, (LMETA && LMETA.atlas && LMETA.atlas.height) || 1) } },
    vertexShader: U_VERT, fragmentShader: U_FRAG,
    transparent: true, depthTest: true, depthWrite: true,
  });
  const BL = mkLayer316(lMatB, UCAP, 904);
  const TL = mkLayer316(lMatT, UCAP, 905);
  const _lP = new THREE.Vector3();
  function putBodyInstance(slot, fr, c, r, lvl, sc, reveal, glow, bump) {
    const W = fr.W, H = fr.H, ax = fr.bodyAnchor[0], ay = fr.bodyAnchor[1];
    const [gx, gy, gz] = unitGround(c, r, lvl);
    _uPos.set(gx, gy + (bump || 0) * HEIGHT_STEP, gz)
      .addScaledVector(CAM_R, (W / 2 - ax) * BLD_S_PX * sc)
      .addScaledVector(CAM_U, (ay - H / 2) * BLD_S_PX * sc)
      .addScaledVector(CAM_N, 0.46 + 0.0006 * (c + r));
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc);
    _m4.makeBasis(_uR, _uU, CAM_N);
    _m4.setPosition(_uPos.x, _uPos.y, _uPos.z);
    BL.mesh.setMatrixAt(slot, _m4);
    BL.rect[slot * 4] = fr.bodyRect[0]; BL.rect[slot * 4 + 1] = fr.bodyRect[1];
    BL.rect[slot * 4 + 2] = W; BL.rect[slot * 4 + 3] = H;
    BL.rev[slot] = reveal; BL.shd[slot] = fogShade(c, r); BL.glw[slot] = clamp01(glow);
  }
  function putTurretInstance(slot, fr, aim, c, r, lvl, sc, reveal, glow, bump) {
    const W = fr.W, H = fr.H, ax = fr.turretAnchor[0], ay = fr.turretAnchor[1];
    const px = fr.pivot[0], py = fr.pivot[1];
    const s = BLD_S_PX * sc;
    const [gx, gy, gz] = unitGround(c, r, lvl);
    /* 车体锚点世界 A（未旋转） */
    _uPos.set(gx, gy + (bump || 0) * HEIGHT_STEP, gz)
      .addScaledVector(CAM_R, (W / 2 - ax) * s)
      .addScaledVector(CAM_U, (ay - H / 2) * s)
      .addScaledVector(CAM_N, 0.46 + 0.0006 * (c + r));
    /* 枢轴世界 P = A + pivot（中性姿态偏移） */
    _lP.copy(_uPos).addScaledVector(CAM_R, px * s).addScaledVector(CAM_U, py * s);
    /* 屏幕平面绕枢轴 2D 旋转：R'=cosθ·R+sinθ·U，U'=-sinθ·R+cosθ·U */
    const cs = Math.cos(aim), sn = Math.sin(aim);
    _uR.copy(CAM_R).multiplyScalar(cs).addScaledVector(CAM_U, sn);
    _uU.copy(CAM_U).multiplyScalar(cs).addScaledVector(CAM_R, -sn);
    /* 四角锚点在旋转后局部基内：Q = P + R'*(W/2-ax-px)*s + U'*(ay-H/2-py)*s */
    _uPos.copy(_lP)
      .addScaledVector(_uR, (W / 2 - ax - px) * s)
      .addScaledVector(_uU, (ay - H / 2 - py) * s);
    _uR.multiplyScalar(W * s); _uU.multiplyScalar(H * s);
    _m4.makeBasis(_uR, _uU, CAM_N);
    _m4.setPosition(_uPos.x, _uPos.y, _uPos.z);
    TL.mesh.setMatrixAt(slot, _m4);
    TL.rect[slot * 4] = fr.turretRect[0]; TL.rect[slot * 4 + 1] = fr.turretRect[1];
    TL.rect[slot * 4 + 2] = W; TL.rect[slot * 4 + 3] = H;
    TL.rev[slot] = reveal; TL.shd[slot] = fogShade(c, r); TL.glw[slot] = clamp01(glow);
  }
  /* 自检 / 调试观测口：meta 就绪态、车体 / 炮塔实例数、帧解析（含回退 null） */
  window.__UNIT_LAYER__ = {
    ready: () => lReady, meta: LMETA,
    bodyCount: () => BL.mesh.count, turretCount: () => TL.mesh.count,
    frameFor: layerFrameFor, keys: () => Object.keys(LMETA_BY_KEY),
  };
"""


def apply_v338(s: str, R=None, cut=None) -> str:
    # 幂等早退：本补丁已施加过（layer meta 脚本已在串内）→ 直接返回，不重复注入、不重复版本 replace。
    if "window.__UNIT_LAYER_META__" in s:
        return s

    # 1) 注入 layer meta + 图集（data URL；PNG 直嵌超 20MiB，转 webp q76，mime 随 webp）
    meta_text = (UG / "unit_layer_meta.json").read_text(encoding="utf-8")
    im = Image.open(UG / "unit_layer_atlas.png")
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=76, lossless=False)
    atlas_b64 = base64.b64encode(buf.getvalue()).decode()
    inject = ('<script>window.__UNIT_LAYER_META__ = ' + meta_text + '</script>\n'
              '<script>window.__UNIT_LAYER_ATLAS_URL__ = "data:image/webp;base64,' + atlas_b64 + '";</script>\n</head>')
    s = _rep_once(s, "</head>", inject, "v338-layer-meta-inject")

    # 2) LAYER 双网格定义（紧跟 v337 DIR 观测口之后）
    v337_tail = (
        "  window.__UNIT_DIR__ = {\n"
        "    ready: () => dReady, meta: DMETA, layerCount: () => DL.mesh.count,\n"
        "    frameFor: dirFrameFor, keys: () => Object.keys(DMETA_BY_KEY),\n"
        "  };"
    )
    s = _rep_once(s, v337_tail, v337_tail + LAYER_JS, "v338-layer-mesh")

    # 3) syncUnitLayer：计数器加 bslot / tslot
    s = _rep_once(
        s,
        "    let slot = 0, pslot = 0, dslot = 0;",
        "    let slot = 0, pslot = 0, dslot = 0, bslot = 0, tslot = 0;",
        "v338-sync-counters",
    )

    # 4) UNITS 循环：layer 优先（BL + TL），否则 v337 dir 整车帧，再不行旧单帧
    s = _rep_once(
        s,
        """      const _dFr = dirFrameFor(u.key, u, (u.lastHeading != null) ? u.lastHeading : (u.heading || 0));
      if (_dFr) { if (dslot < UCAP) putDirInstance(dslot++, _dFr, u.col, u.row, u.level, 1, 1, glow); }
      else if (slot < UCAP) putInstance(slot++, u.key, u.col, u.row, u.level, 1, 1, glow);""",
        """      const _hd = (u.lastHeading != null) ? u.lastHeading : (u.heading || 0);
      const _lFr = layerFrameFor(u.key, u, _hd);
      if (_lFr) {
        if (bslot < UCAP) putBodyInstance(bslot++, _lFr, u.col, u.row, u.level, 1, 1, glow);
        let _aim = _hd;
        if (u.target != null) {
          const _t = UNITS.find(q => q.uid === u.target) || BUILDINGS.find(q => q.uid === u.target);
          if (_t && _t.col != null && _t.row != null) _aim = Math.atan2(_t.row - u.row, _t.col - u.col);
        }
        if (tslot < UCAP) putTurretInstance(tslot++, _lFr, _aim, u.col, u.row, u.level, 1, 1, glow);
      } else {
        const _dFr = dirFrameFor(u.key, u, _hd);
        if (_dFr) { if (dslot < UCAP) putDirInstance(dslot++, _dFr, u.col, u.row, u.level, 1, 1, glow); }
        else if (slot < UCAP) putInstance(slot++, u.key, u.col, u.row, u.level, 1, 1, glow);
      }""",
        "v338-sync-units",
    )

    # 5) 帧末刷新：BL / TL 计数 + 四个 attribute（DRIVES 循环沿用 v337 dir 回退，不进分层，避免双影）
    s = _rep_once(
        s,
        """    DL.mesh.count = dslot;
    DL.mesh.instanceMatrix.needsUpdate = true;
    DL.rectAttr.needsUpdate = true; DL.revAttr.needsUpdate = true; DL.shdAttr.needsUpdate = true; DL.glwAttr.needsUpdate = true;""",
        """    DL.mesh.count = dslot;
    DL.mesh.instanceMatrix.needsUpdate = true;
    DL.rectAttr.needsUpdate = true; DL.revAttr.needsUpdate = true; DL.shdAttr.needsUpdate = true; DL.glwAttr.needsUpdate = true;
    BL.mesh.count = bslot;
    BL.mesh.instanceMatrix.needsUpdate = true;
    BL.rectAttr.needsUpdate = true; BL.revAttr.needsUpdate = true; BL.shdAttr.needsUpdate = true; BL.glwAttr.needsUpdate = true;
    TL.mesh.count = tslot;
    TL.mesh.instanceMatrix.needsUpdate = true;
    TL.rectAttr.needsUpdate = true; TL.revAttr.needsUpdate = true; TL.shdAttr.needsUpdate = true; TL.glwAttr.needsUpdate = true;""",
        "v338-sync-counts",
    )

    # 6) 版本整串 replace 3.37.0 → 3.38.0（幂等）
    if "3.37.0" in s:
        s = s.replace("3.37.0", "3.38.0")
    assert "3.37.0" not in s, "版本 3.37.0 残留"

    return s
