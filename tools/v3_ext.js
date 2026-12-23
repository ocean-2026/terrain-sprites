/* =====================================================================
 *  TACTICAL GRID // v3 — FULL ROSTER REPLACEMENT + ANIMATION extension
 *  追加在 demo_script.js → buildings_ext.js → fusion_ext.js → v2_ext.js 之后（同一 module 作用域）。
 *  职责：
 *   1) 17 类新建筑短名 / 分类；预置基地布局（17 类全部上场：8×2×2 + 9×1×1 = 41 格 / 11×8 基地）。
 *   2) 静态建筑层改用软 alpha 混合材质（保留 v3 精灵的柔光、蒸汽、半透明玻璃幕墙）。
 *   3) 动画层：第二张 InstancedMesh（动画图集帧序列）—— 逐建筑按状态选序列（idle / active / action / dmg），
 *      逐帧写 aFrame，叠在静态底图之上（同锚点同尺寸，整帧重绘无残影）。
 *   4) 动画控制条（#animctl，浮于视口顶部）：播放/暂停、待机/工作、速度、全部动作、激光发射/轨道炮蓄力/天钩弹射/开井发射/机械花展开/无人机放出。
 *   5) BUILD 图标按内容包围盒等比适配（17 项，含 2×2 高塔）；小地图 17 类点位；状态文案。
 *   不改动 buildings_ext.js / fusion_ext.js / v2_ext.js 源文件，也不改任何 v1/v2 产物。
 * ===================================================================== */
(function () {
  'use strict';

  const AMETA = window.__ANIM_META__ || null;
  const ANIM_ATLAS_URL = window.__ANIM_ATLAS_URL__ || '';
  const ANIM_SEQ = (AMETA && AMETA.sequences) || {};
  const ANIM_AW = AMETA ? AMETA.atlas.width : 1, ANIM_AH = AMETA ? AMETA.atlas.height : 1;
  const ANIM_VERSION = (AMETA && AMETA.version) || BLD_META.version || '3.0.0';
  const ANIM_FRAME_TOTAL = (AMETA && AMETA.atlas && AMETA.atlas.frames) || 408;
  const ANIM_SEQ_TOTAL = (AMETA && AMETA.atlas && AMETA.atlas.sequences) || 68;

  /* ---------------- 0) 精灵解析：v3.1 变体（blue / red / placeholder）+ 红方损坏态 ----------------
   * buildings_ext.js 的 bldSpriteId 只认 intact / intact_red / damaged；fusion_ext.js 的覆盖只认无后缀档位。
   * v3.1 图集为每档同时提供 <key>（蓝）/ <key>_red（红）/ <key>_placeholder（占位），这里统一解析：
   *   蓝：stateKey = 'damaged'（std）或 damageLevels 档位（fusion）；红：stateKey + '_red'；缺失时回退到无后缀。 */
  bldSpriteId = function (type, state, accent) {
    const t = BLD_TYPES[type];
    if (!t) return null;
    let key;
    if (t.damageLevels) key = (state && t.sprites[state]) ? state : 'damaged';
    else key = state === 'damaged' ? 'damaged' : 'intact';
    if (accent === 'red') {
      if (t.sprites[key + '_red']) return t.sprites[key + '_red'];
      if (t.sprites.intact_red) return t.sprites.intact_red;
    }
    return t.sprites[key] || null;
  };
  const V3_TC = (AMETA && AMETA.teamColor) || (BLD_META && BLD_META.teamColor) || null;
  

  /* ---------------- 1) 短名 / 分类 / 预置基地布局 ---------------- */
  const V3_SHORT = {
    mobile_base: '机动基地', fusion_ring: '聚变·环', fusion_titan: '聚变·泰坦', comms_station: '通讯站', quantum_center: '量子中心',
    resource_plant: '资源处理', printer_factory: '打印工厂', laser_tower: '激光塔', railgun: '轨道炮', drone_nest: '无人机巢',
    repair_dome: '修复仓', emp_tower: '干扰仪', containment_ring: '约束环场', skyhook: '天钩基地', silo: '核弹井',
    molecular_cracker: '分子裂解', antimatter_reactor: '反物质堆',
  };
  Object.assign(BLD_SHORT, V3_SHORT);
  BLD_CAT_SHORT.tech = 'TECH';

  /* 11×8 基地：后排 4 座 2×2（高塔/核心），中排 4 座 2×2，中巷 3 座 1×1，前排 6 座 1×1 —— 17 类全阵容 41 格 */
  const V3_PRESET = [
    ['skyhook', 0, 0], ['quantum_center', 3, 0], ['fusion_titan', 6, 0], ['containment_ring', 9, 0],
    ['mobile_base', 0, 3], ['printer_factory', 3, 3], ['resource_plant', 6, 3], ['antimatter_reactor', 9, 3],
    ['comms_station', 2, 2], ['repair_dome', 5, 2], ['drone_nest', 8, 2],
    ['emp_tower', 1, 5], ['laser_tower', 3, 5], ['railgun', 5, 5], ['molecular_cracker', 7, 5], ['fusion_ring', 9, 5],
    ['silo', 2, 6],
  ];
  PRESET_LAYOUT.length = 0;
  for (const p of V3_PRESET) PRESET_LAYOUT.push(p.slice());

  /* ---------------- 2) 静态建筑层：软 alpha 材质 ---------------- */
  const V3_BLD_FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uAtlasPx;
  varying vec2 vUv;
  varying vec4 vRect;
  void main() {
    vec2 px = vRect.xy + vec2(vUv.x, 1.0 - vUv.y) * vRect.zw;
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.03) discard;
    gl_FragColor = c;
  }
`;
  bldLayer.mat = new THREE.ShaderMaterial({
    uniforms: { uAtlas: { value: bldTex }, uAtlasPx: { value: new THREE.Vector2(BLD_AW, BLD_AH) } },
    vertexShader: BLD_VERT, fragmentShader: V3_BLD_FRAG,
    transparent: true, depthTest: true, depthWrite: true, blending: THREE.NormalBlending,
  });
  bldLayer.mesh.material = bldLayer.mat;
  bldLayer.mesh.renderOrder = 900;

  /* ---------------- 3) 动画图集纹理 + 动画层（第二张 InstancedMesh） ---------------- */
  const animTex = new THREE.Texture();
  const animImg = new Image();
  let animTexReady = false;
  animImg.onload = () => {
    animTex.image = animImg;
    animTex.flipY = false;
    animTex.magFilter = THREE.NearestFilter;
    animTex.minFilter = THREE.NearestFilter;
    animTex.generateMipmaps = false;
    animTex.colorSpace = THREE.NoColorSpace;
    animTex.needsUpdate = true;
    animTexReady = true;
    v3ApplyStatus();
  };
  animImg.src = ANIM_ATLAS_URL;

  const A_VERT = /* glsl */`
  attribute vec4 aRect;
  attribute float aFrame;
  attribute float aFaction;
  varying vec2 vUv;
  varying vec4 vRect;
  varying float vFrame;
  varying float vFac;
  void main() {
    vUv = uv;
    vRect = aRect;
    vFrame = aFrame;
    vFac = aFaction;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
  }
`;
  /* 动画帧只存占位色整帧（#e6eaec / #eef1f2 / #d0d6da）；片元着色器按实例 aFaction 把这三档不透明像素
   * 实时替换为蓝/红方对应三档（uTeamB / uTeamR，来自 meta.teamColor.factions），与静态层 apply_faction 逐字节等价。 */
  const A_FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uAtlasPx;
  uniform vec3 uTeamB[3];
  uniform vec3 uTeamR[3];
  varying vec2 vUv;
  varying vec4 vRect;
  varying float vFrame;
  varying float vFac;
  vec3 v3TeamSwap(vec3 c, float fac) {
    float d0 = distance(c, vec3(0.9019608, 0.9176471, 0.9254902));   /* base  #e6eaec */
    float d1 = distance(c, vec3(0.9333333, 0.9450980, 0.9490196));   /* light #eef1f2 */
    float d2 = distance(c, vec3(0.8156863, 0.8392157, 0.8549020));   /* dark  #d0d6da */
    if (d0 < 0.006) return fac < 0.5 ? uTeamB[0] : uTeamR[0];
    if (d1 < 0.006) return fac < 0.5 ? uTeamB[1] : uTeamR[1];
    if (d2 < 0.006) return fac < 0.5 ? uTeamB[2] : uTeamR[2];
    return c;
  }
  void main() {
    vec2 px = vRect.xy + vec2((vFrame + vUv.x) * vRect.z, (1.0 - vUv.y) * vRect.w);
    vec4 c = texture2D(uAtlas, px / uAtlasPx);
    if (c.a < 0.03) discard;
    if (c.a > 0.996) c.rgb = v3TeamSwap(c.rgb, vFac);
    gl_FragColor = c;
  }
`;
  const animRectArr = new Float32Array(BLD_CAP * 4);
  const animFrameArr = new Float32Array(BLD_CAP);
  const animFacArr = new Float32Array(BLD_CAP);
  const animGeo = new THREE.PlaneGeometry(1, 1);
  const animRectAttr = new THREE.InstancedBufferAttribute(animRectArr, 4);
  animRectAttr.setUsage(THREE.DynamicDrawUsage);
  animGeo.setAttribute('aRect', animRectAttr);
  const animFrameAttr = new THREE.InstancedBufferAttribute(animFrameArr, 1);
  animFrameAttr.setUsage(THREE.DynamicDrawUsage);
  animGeo.setAttribute('aFrame', animFrameAttr);
  const animFacAttr = new THREE.InstancedBufferAttribute(animFacArr, 1);
  animFacAttr.setUsage(THREE.DynamicDrawUsage);
  animGeo.setAttribute('aFaction', animFacAttr);
  const hexV3 = (h) => new THREE.Vector3(parseInt(h.slice(1, 3), 16) / 255, parseInt(h.slice(3, 5), 16) / 255, parseInt(h.slice(5, 7), 16) / 255);
  const _fb = (V3_TC && V3_TC.factions && V3_TC.factions.blue) || { base: '#2f8fd8', light: '#4aa8ec', dark: '#20639e' };
  const _fr = (V3_TC && V3_TC.factions && V3_TC.factions.red) || { base: '#d84a3a', light: '#f0705e', dark: '#9c2f24' };
  const animMat = new THREE.ShaderMaterial({
    uniforms: {
      uAtlas: { value: animTex }, uAtlasPx: { value: new THREE.Vector2(ANIM_AW, ANIM_AH) },
      uTeamB: { value: [hexV3(_fb.base), hexV3(_fb.light), hexV3(_fb.dark)] },
      uTeamR: { value: [hexV3(_fr.base), hexV3(_fr.light), hexV3(_fr.dark)] },
    },
    vertexShader: A_VERT, fragmentShader: A_FRAG,
    transparent: true, depthTest: true, depthWrite: true, blending: THREE.NormalBlending,
  });
  const animMesh = new THREE.InstancedMesh(animGeo, animMat, BLD_CAP);
  animMesh.frustumCulled = false;
  animMesh.count = 0;
  animMesh.renderOrder = 901;
  scene.add(animMesh);
  const animLayer = { mesh: animMesh, rectArr: animRectArr, frameArr: animFrameArr, facArr: animFacArr, rectAttr: animRectAttr, frameAttr: animFrameAttr, facAttr: animFacAttr, mat: animMat };

  /* ---------------- 4) 动画状态机 ---------------- */
  const animState = { playing: true, mode: 'idle', speed: 1, time: 0, lastWall: performance.now() / 1000 };
  const SPEEDS = [0.5, 1, 2];

  function pickAnim(b) {
    /* 返回 { seq, frame }；null = 该建筑此刻显示静态精灵（聚变 L1 / L3 等精确损坏档位）。
     * 蓝/红方共用同一套占位帧序列，阵营色由动画层着色器按 aFaction 实时替换。 */
    const t = BLD_TYPES[b.type], A = ANIM_SEQ[b.type];
    if (!A) return null;
    if (b.animActionStart != null) {
      const a = A.action, el = animState.time - b.animActionStart;
      if (el >= 0 && el < a.frames / a.fps) return { seq: 'action', frame: Math.min(a.frames - 1, Math.floor(el * a.fps)) };
      b.animActionStart = null;      // 一次性动作播完 → 回到循环序列
    }
    if (t && t.damageLevels) {
      if (b.state === 'intact') {
        const s = animState.mode === 'active' ? 'active' : 'idle', d = A[s];
        return { seq: s, frame: Math.floor(animState.time * d.fps) % d.frames };
      }
      if (b.state === 'damaged_l2') { const d = A.dmg; return { seq: 'dmg', frame: Math.floor(animState.time * d.fps) % d.frames }; }
      return null;                   // L1 / L3 → 静态精灵（精确损坏档位）
    }
    if (b.state === 'damaged') { const d = A.dmg; return { seq: 'dmg', frame: Math.floor(animState.time * d.fps) % d.frames }; }
    const s = animState.mode === 'active' ? 'active' : 'idle', d = A[s];
    return { seq: s, frame: Math.floor(animState.time * d.fps) % d.frames };
  }
  function placeAnimInstance(slot, b, seqName, frame) {
    const A = ANIM_SEQ[b.type][seqName];
    const W = A.frameSize[0], H = A.frameSize[1];
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    const ax = W / 2, ay = (sp && sp.anchor) ? sp.anchor[1] : (H - 32 * b.size[1]);
    const [gx, gy, gz] = bldGroundAnchor(b);
    _bPos.set(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - ax) * BLD_S_PX)
      .addScaledVector(CAM_U, (ay - H / 2) * BLD_S_PX)
      .addScaledVector(CAM_N, BLD_BIAS + 0.0016 + 0.0006 * (b.col + b.row));
    _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX);
    _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX);
    _m4.makeBasis(_bRight, _bUp, CAM_N);
    _m4.setPosition(_bPos.x, _bPos.y, _bPos.z);
    animMesh.setMatrixAt(slot, _m4);
    const r = A.atlasRect;
    animRectArr[slot * 4] = r[0]; animRectArr[slot * 4 + 1] = r[1]; animRectArr[slot * 4 + 2] = W; animRectArr[slot * 4 + 3] = H;
    animFrameArr[slot] = frame;
    animFacArr[slot] = b.accent === 'red' ? 1.0 : 0.0;
  }
  function v3SyncAnimLayer() {
    let slot = 0;
    for (const b of BUILDINGS) {
      b._animSlot = -1; b._animSeq = null; b._animFrame = -1;
      const pk = pickAnim(b);
      if (!pk) continue;
      b._animSlot = slot; b._animSeq = pk.seq; b._animFrame = pk.frame;
      placeAnimInstance(slot, b, pk.seq, pk.frame);
      slot++;
    }
    animMesh.count = slot;
    animMesh.instanceMatrix.needsUpdate = true;
    animRectAttr.needsUpdate = true;
    animFrameAttr.needsUpdate = true;
    animFacAttr.needsUpdate = true;
    return slot;
  }
  function v3UpdateFrames() {
    if (!animTexReady) return false;
    let changed = false;
    for (const b of BUILDINGS) {
      if (b._animSlot == null || b._animSlot < 0) continue;
      const pk = pickAnim(b);
      if (!pk || pk.seq !== b._animSeq) { v3SyncAnimLayer(); return true; }
      if (pk.frame !== b._animFrame) { b._animFrame = pk.frame; animFrameArr[b._animSlot] = pk.frame; changed = true; }
    }
    if (changed) animFrameAttr.needsUpdate = true;
    return changed;
  }
  function v3Tick(tMs) {
    const now = (typeof tMs === 'number' && tMs > 0) ? tMs / 1000 : performance.now() / 1000;
    let dt = now - animState.lastWall;
    if (!(dt > 0)) dt = 0;
    if (dt > 0.25) dt = 0.25;           // 低帧率（headless swiftshader）时不让时间跳跃
    animState.lastWall = now;
    if (animState.playing) animState.time += dt * animState.speed;
    v3UpdateFrames();
  }

  /* 挂接主循环与建筑重建（module 级函数声明可重赋值，全部既有调用点自动走新实现） */
  const _v3OrigAnimate = animate;
  animate = function (t) { v3Tick(t); _v3OrigAnimate(t); };
  const _v3OrigRebuild = rebuildBuildings;
  rebuildBuildings = function () { _v3OrigRebuild(); v3SyncAnimLayer(); };

  /* ---------------- 5) 控制 API ---------------- */
  function syncAnimUI() {
    const bp = document.getElementById('ac-play'), bi = document.getElementById('ac-idle'), ba = document.getElementById('ac-active'), bs = document.getElementById('ac-speed');
    if (bp) { bp.textContent = animState.playing ? '❚❚ 暂停' : '▶ 播放'; bp.classList.toggle('on', animState.playing); }
    if (bi) bi.classList.toggle('on', animState.mode === 'idle');
    if (ba) ba.classList.toggle('on', animState.mode === 'active');
    if (bs) bs.textContent = animState.speed + '×';
  }
  function setPlaying(v) { animState.playing = !!v; animState.lastWall = performance.now() / 1000; syncAnimUI(); setStatus(animState.playing ? 'ANIM · PLAY' : 'ANIM · PAUSED'); return animState.playing; }
  function togglePlay() { return setPlaying(!animState.playing); }
  function setMode(mode) {
    animState.mode = mode === 'active' ? 'active' : 'idle';
    syncAnimUI(); v3SyncAnimLayer();
    setStatus(`ANIM MODE · ${animState.mode.toUpperCase()}`);
    return animState.mode;
  }
  function setSpeed(v) {
    const s = Number(v);
    animState.speed = (s > 0 && isFinite(s)) ? Math.max(0.1, Math.min(4, s)) : 1;
    syncAnimUI(); return animState.speed;
  }
  function cycleSpeed() { const i = SPEEDS.indexOf(animState.speed); return setSpeed(SPEEDS[(i + 1) % SPEEDS.length]); }
  function triggerAction(uid, opts) {
    opts = opts || {};
    const types = opts.types || null;
    let n = 0;
    for (const b of BUILDINGS) {
      if (uid != null && b.uid !== uid) continue;
      if (types && types.indexOf(b.type) < 0) continue;
      if (!ANIM_SEQ[b.type]) continue;
      if (b.state !== 'intact') continue;   // 只有完好建筑执行动作（蓝/红方均可）
      b.animActionStart = animState.time - (opts.offset || 0);
      n++;
    }
    v3SyncAnimLayer();
    if (n) setStatus(`ANIM · ACTION ▶ × ${n}${opts.label ? ' · ' + opts.label : ''}`);
    else setStatus('ANIM · ACTION SKIPPED · NO INTACT TARGET');
    return n;
  }
  function clearAction() { for (const b of BUILDINGS) b.animActionStart = null; v3SyncAnimLayer(); return true; }
  function setTime(t) { animState.time = Math.max(0, Number(t) || 0); animState.lastWall = performance.now() / 1000; v3UpdateFrames(); return animState.time; }
  function animSnapshot() {
    return BUILDINGS.map((b) => ({ uid: b.uid, type: b.type, state: b.state, accent: b.accent, seq: b._animSeq || null, frame: b._animFrame == null ? -1 : b._animFrame, slot: b._animSlot == null ? -1 : b._animSlot }));
  }

  /* ---------------- 6) 动画控制条（浮于视口顶部） ---------------- */
  function buildAnimUI() {
    const vp = document.getElementById('viewport');
    if (!vp || document.getElementById('animctl')) return;
    const bar = document.createElement('div');
    bar.id = 'animctl';
    bar.innerHTML =
      '<span class="ac-tag">ANIM</span>' +
      '<button id="ac-play" class="ac-btn on" title="播放 / 暂停 全部建筑动画">❚❚ 暂停</button>' +
      '<button id="ac-idle" class="ac-btn on" title="待机循环（IDLE）">待机</button>' +
      '<button id="ac-active" class="ac-btn" title="工作 / 强化循环（ACTIVE）">工作</button>' +
      '<button id="ac-speed" class="ac-btn" title="动画速度（0.5× / 1× / 2×）">1×</button>' +
      '<span class="ac-sep"></span>' +
      '<button id="ac-all" class="ac-btn hot" title="全部完好建筑播放一次 ACTION 动作">▶ 全部动作</button>' +
      '<button class="ac-btn ac-opt" data-act="laser_tower" title="II型激光武器：蓄能 → 五束合一发射">激光发射</button>' +
      '<button class="ac-btn" data-act="railgun" title="中程电磁轨道炮：蓄力电弧 → 开火 → 反物质涂层弹">轨道炮蓄力</button>' +
      '<button class="ac-btn ac-opt" data-act="skyhook" title="天钩航天基地：空投舱沿轨加速 → 弹射升空">天钩弹射</button>' +
      '<button class="ac-btn hot" data-act="silo" title="地基核弹井：井盖滑开 → 导弹升起 → 尾焰">开井发射</button>' +
      '<button class="ac-btn ac-opt" data-act="mobile_base" title="机动基地：机械花展开">机械花展开</button>' +
      '<button class="ac-btn ac-opt" data-act="drone_nest" title="无人机巢：1–5 号无人机依次放出">无人机放出</button>';
    vp.appendChild(bar);
    const $ = (s) => bar.querySelector(s);
    $('#ac-play').addEventListener('click', (e) => { e.preventDefault(); togglePlay(); });
    $('#ac-idle').addEventListener('click', (e) => { e.preventDefault(); setMode('idle'); });
    $('#ac-active').addEventListener('click', (e) => { e.preventDefault(); setMode('active'); });
    $('#ac-speed').addEventListener('click', (e) => { e.preventDefault(); cycleSpeed(); });
    $('#ac-all').addEventListener('click', (e) => { e.preventDefault(); triggerAction(null, { label: 'ALL' }); });
    bar.querySelectorAll('[data-act]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const tp = btn.dataset.act;
        triggerAction(null, { types: [tp], label: (BLD_SHORT[tp] || tp) });
      });
    });
    syncAnimUI();
  }

  /* ---------------- 7) BUILD 图标（按内容包围盒等比适配，任意宽高比不变形） ---------------- */
  drawBuildIcons = function () {
    if (!bldAtlasReady) return;
    document.querySelectorAll('#build-grid canvas.bi-ic').forEach((cv) => {
      const sid = cv.dataset.sid;
      const sp = BLD_SPR[sid]; if (!sp) return;
      const r = sp.atlasRect, bb = sp.localBBox || [0, 0, r[2], r[3]];
      const x0 = Math.max(0, bb[0] - 1), y0 = Math.max(0, bb[1] - 1), x1 = Math.min(r[2], bb[2] + 1), y1 = Math.min(r[3], bb[3] + 1);
      const sw = Math.max(1, x1 - x0), sh_ = Math.max(1, y1 - y0);
      const ctx = cv.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      ctx.clearRect(0, 0, cv.width, cv.height);
      const cw = cv.width - 2, ch = cv.height - 2;
      const k = Math.min(cw / sw, ch / sh_);
      const dw = sw * k, dh = sh_ * k;
      ctx.drawImage(bldImg, r[0] + x0, r[1] + y0, sw, sh_, 1 + (cw - dw) / 2, 1 + (ch - dh) / 2, dw, dh);
    });
  };

  /* ---------------- 8) 小地图（17 类 + 四级损坏配色；基于原始地形小地图重画） ---------------- */
  drawMinimap = function () {
    origDrawMinimapBld();
    if (!BUILDINGS.length || !mmPx) return;
    for (const b of BUILDINGS) {
      const x = mmOx + (b.col + b.size[0] / 2) * mmPx;
      const y = mmOy + (b.row + b.size[1] / 2) * mmPx;
      const s = b.size[0] >= 2 ? 3.4 : 2.3;
      let c = '#00e5ff';
      if (b.state === 'damaged') c = '#ff8a3d';
      else if (b.state === 'damaged_l2') c = '#ffb347';
      else if (b.state === 'damaged_l1') c = '#ffd25c';
      else if (b.accent === 'red') c = '#ff5a44';
      mmCtx.fillStyle = 'rgba(0,0,0,0.62)';
      mmCtx.fillRect(x - s / 2 - 0.7, y - s / 2 - 0.7, s + 1.4, s + 1.4);
      mmCtx.fillStyle = c;
      mmCtx.fillRect(x - s / 2, y - s / 2, s, s);
    }
  };
  drawMinimap();

  /* ---------------- 9) 状态文案 / STYLE 读数 ---------------- */
  const V3_LEVEL = (BLD_META.smooth && BLD_META.smooth.level) || 'light';
  const v3OnlineText = () => (window.innerWidth <= 600 ? 'SMOOTH v3 · 17 UNITS · ANIM' : `SMOOTH v3 ATLAS ONLINE · 17 TYPES · ${BLD_META.atlas.spriteCount} SPR · ANIM ${ANIM_SEQ_TOTAL} SEQ / ${ANIM_FRAME_TOTAL} FR`);
  function v3ApplyStatus() {
    setStatus(v3OnlineText());
    const el = document.getElementById('ro-style');
    if (el) el.textContent = 'SMOOTH v3 · ' + V3_LEVEL;
    const ae = document.getElementById('ro-anim');
    if (ae) ae.textContent = animTexReady ? `${ANIM_SEQ_TOTAL} SEQ · ${ANIM_FRAME_TOTAL} FR · LIVE` : 'LOADING…';
  }
  if (bldAtlasReady) v3ApplyStatus();
  else {
    const _v3PrevOnload = bldImg.onload;
    bldImg.onload = function () {
      if (typeof _v3PrevOnload === 'function') _v3PrevOnload.call(this);
      v3ApplyStatus();
    };
  }

  /* ---------------- 10) 启动：17 类全阵容基地 + 动画层同步 + UI ---------------- */
  createBuildList();
  drawBuildIcons();
  const v3Placed = restoreBase();
  focusBase();
  syncBuildPanel();
  updateBuildingStats();
  bldSetTargetRows(null, null, null);
  window.__BUILD_INFO__ = { base: bldBaseSite, placed: v3Placed, roster: 'v3', preset: V3_PRESET };
  buildAnimUI();
  v3SyncAnimLayer();
  if (animTexReady) v3ApplyStatus();

  /* ---------------- 11) 调试 / 自检钩子 ---------------- */
  const ANIM_API = {
    version: ANIM_VERSION, meta: AMETA, layer: animLayer, mesh: animMesh, sequences: ANIM_SEQ,
    ready: () => animTexReady && bldAtlasReady,
    atlas: { w: ANIM_AW, h: ANIM_AH, ready: () => animTexReady },
    play: () => setPlaying(true), pause: () => setPlaying(false), toggle: togglePlay,
    get playing() { return animState.playing; },
    setMode, getMode: () => animState.mode,
    setSpeed, cycleSpeed, get speed() { return animState.speed; },
    triggerAction, triggerTypes: (types, opts) => triggerAction(null, Object.assign({ types }, opts || {})),
    clearAction, setTime, getTime: () => animState.time,
    seqOf: (uid) => { const b = BUILDINGS.find((x) => x.uid === uid); return b ? { seq: b._animSeq || null, frame: b._animFrame == null ? -1 : b._animFrame, slot: b._animSlot == null ? -1 : b._animSlot } : null; },
    seqOfType: (type, accent) => { const b = BUILDINGS.find((x) => x.type === type && (!accent || x.accent === accent)); return b ? { uid: b.uid, seq: b._animSeq || null, frame: b._animFrame == null ? -1 : b._animFrame, state: b.state, accent: b.accent } : null; },
    snapshot: animSnapshot,
    frameOfSlot: (slot) => animFrameArr[slot],
    tick: (dt) => { if (animState.playing) animState.time += Number(dt) || 0; v3UpdateFrames(); return animState.time; },
    factionOfSlot: (slot) => animFacArr[slot],
  };
  const V3_API = { version: BLD_META.version, roster: BLD_META.roster, anim: ANIM_API, preset: V3_PRESET, short: V3_SHORT, placed: v3Placed, texReady: () => animTexReady };
  window.__ANIM = ANIM_API;
  window.__V3 = V3_API;
  Object.assign(BLD_API, { ANIM: ANIM_API, V3: V3_API, animMesh, presetLayout: PRESET_LAYOUT });
  Object.assign(window.__TACTICAL, { ANIM: ANIM_API, V3: V3_API, animMesh });
})();