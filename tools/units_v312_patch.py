#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.12 补丁（叠在 apply_v311 之后）：
  A) 战争迷雾 1/4 格细化：整格(256×192) → 子格(1024×768，每格 4×4)
     - 子格三态 sub[SUB_N]（0 未探索 / 1 已探索记忆 / 2 可见），蓝方建筑视野半径按 ×4 子格圆盘计算
     - 地形/物件着色器改用 1024×768 迷雾纹理（RGBA 存 shade 亮度，LinearFilter 双线性 + 生成时 [1,2,1]/4 平滑）
       → 迷雾边界是平滑渐变，不再是整格硬方块
     - 小地图同步：mmFog 画布升到 1024×768 子格，先平滑缩到 512×384 再叠画（mmCtx 平滑）
     - 兼容层：__FOG.state 保留整格汇总（任一子格可见→2 / 任一子格已探索→1 / 否则 0），
               __FOG.sub / SUB / SUB_W / SUB_H / SUB_N / subShadeAt / tex / texData / smooth / on 为新增
     - 建筑/动画/降落伞/单位层仍为 per-instance aShade，但取「中心子格」→ 比整格更准
"""
from __future__ import annotations

V312_VERT = r'''const VERT = /* glsl */`
  attribute vec2 aCell;
  attribute float aShade;
  varying vec2 vUv;
  varying vec2 vCell;
  varying float vShade;
  varying vec3 vFogW;
  void main() {
    vUv = uv;
    vCell = aCell;
    vShade = aShade;
    vec4 fw = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vFogW = fw.xyz;
    gl_Position = projectionMatrix * viewMatrix * fw;
  }
`;'''

V312_FRAG = r'''const FRAG = /* glsl */`
  uniform sampler2D uAtlas;
  uniform vec2 uGrid;
  uniform sampler2D uFogTex;
  uniform vec4 uFogMap;
  uniform vec2 uFogSkew;
  uniform float uFogOn;
  varying vec2 vUv;
  varying vec2 vCell;
  varying float vShade;
  varying vec3 vFogW;
  void main() {
    vec2 cuv = vec2((vCell.x + vUv.x) / uGrid.x, (vCell.y + 1.0 - vUv.y) / uGrid.y);
    vec4 c = texture2D(uAtlas, cuv);
    if (c.a < 0.5) discard;
    vec2 g = vFogW.xz - vFogW.y * uFogSkew;
    vec2 fuv = clamp((g + vec2(uFogMap.z, uFogMap.w)) / vec2(uFogMap.x, uFogMap.y), 0.0, 1.0);
    float fs = texture2D(uFogTex, fuv).r;
    float sh = mix(vShade, fs, uFogOn);
    gl_FragColor = vec4(c.rgb * sh, c.a);
  }
`;'''

V312_FOG = r'''  /* ---------------- 1) 战争迷雾：1/4 格子格状态机 + 平滑纹理（v3.12） ---------------- */
  const FOG_SUB = 4;                                   /* 每格 4×4 子格 → 1024×768 */
  const SUB_W = MAP_COLS * FOG_SUB, SUB_H = MAP_ROWS * FOG_SUB, SUB_N = SUB_W * SUB_H;
  const mmFog = document.createElement('canvas'); mmFog.width = SUB_W; mmFog.height = SUB_H;
  const mmFogCtx = mmFog.getContext('2d');
  const mmFogLo = document.createElement('canvas'); mmFogLo.width = SUB_W >> 1; mmFogLo.height = SUB_H >> 1;
  const mmFogLoCtx = mmFogLo.getContext('2d');
  const fogShadeByte = new Uint8Array(SUB_N);
  const fogBlurTmp = new Uint8Array(SUB_N);
  const fogTexData = new Uint8Array(SUB_N * 4);
  const fogTex = new THREE.DataTexture(fogTexData, SUB_W, SUB_H, THREE.RGBAFormat, THREE.UnsignedByteType);
  fogTex.magFilter = THREE.LinearFilter; fogTex.minFilter = THREE.LinearFilter; fogTex.generateMipmaps = false;
  fogTex.flipY = false; fogTex.wrapS = THREE.ClampToEdgeWrapping; fogTex.wrapT = THREE.ClampToEdgeWrapping;
  fogTex.needsUpdate = true;
  shaderMat.uniforms.uFogTex = { value: fogTex };
  shaderMat.uniforms.uFogMap = { value: new THREE.Vector4(MAP_COLS, MAP_ROWS, HALF_W, HALF_D) };
  (function () { const d = new THREE.Vector3(); camera.getWorldDirection(d); const dy = d.y || -1; shaderMat.uniforms.uFogSkew = { value: new THREE.Vector2(d.x / dy, d.z / dy) }; })();
  shaderMat.uniforms.uFogOn = { value: 0 };
  const FOG = {
    ready: false,
    SUB: FOG_SUB, SUB_W: SUB_W, SUB_H: SUB_H, SUB_N: SUB_N, smooth: true, tex: fogTex,
    state: new Uint8Array(TILE_COUNT),               /* 兼容：整格汇总 0 未探索 / 1 已探索（记忆压暗） / 2 可见 */
    sub: new Uint8Array(SUB_N),                      /* 子格：0 未探索 / 1 已探索（记忆压暗） / 2 可见 */
    vis: new Uint8Array(SUB_N),
    reset() { this.sub.fill(0); this.state.fill(0); this.vis.fill(0); this.paintTex(); this.paintMinimap(); this.refreshObj(); },
    shadeAtCell(cx, cy) {
      const sx = Math.min(SUB_W - 1, Math.max(0, Math.floor(cx * FOG_SUB)));
      const sy = Math.min(SUB_H - 1, Math.max(0, Math.floor(cy * FOG_SUB)));
      return FOG_SHADE[this.sub[sy * SUB_W + sx]];
    },
    shadeAt(c, r) { return (c < 0 || r < 0 || c >= MAP_COLS || r >= MAP_ROWS) ? FOG_SHADE[0] : this.shadeAtCell(c + 0.5, r + 0.5); },
    refreshObj() {
      if (!objMesh || !objShadeArr || !objShadeAttr) return;
      const objs = MAP.objects;
      for (let k = 0; k < objs.length; k++) { const o = objs[k]; objShadeArr[k] = this.shadeAtCell(o.col + 0.5, o.row + 0.5); }
      objShadeAttr.needsUpdate = true;
    },
    paintTex() {
      const sub = this.sub, sb = fogShadeByte, tmp = fogBlurTmp, td = fogTexData;
      for (let i = 0; i < SUB_N; i++) sb[i] = Math.round(FOG_SHADE[sub[i]] * 255);
      /* 可分离 [1,2,1]/4 平滑一遍 → 1/4 格边界再柔化（着色器里还有双线性） */
      for (let y = 0; y < SUB_H; y++) {
        const row = y * SUB_W;
        for (let x = 0; x < SUB_W; x++) {
          const i = row + x;
          tmp[i] = (sb[x > 0 ? i - 1 : i] + 2 * sb[i] + sb[x < SUB_W - 1 ? i + 1 : i] + 2) >> 2;
        }
      }
      for (let y = 0; y < SUB_H; y++) {
        const row = y * SUB_W, ru = (y > 0 ? y - 1 : y) * SUB_W, rd = (y < SUB_H - 1 ? y + 1 : y) * SUB_W;
        for (let x = 0; x < SUB_W; x++) {
          const i = row + x, v = (tmp[ru + x] + 2 * tmp[i] + tmp[rd + x] + 2) >> 2, j = i * 4;
          td[j] = v; td[j + 1] = v; td[j + 2] = v; td[j + 3] = 255;
        }
      }
      fogTex.needsUpdate = true;
      shaderMat.uniforms.uFogOn.value = 1;
    },
    paintMinimap() {
      const img = mmFogCtx.createImageData(SUB_W, SUB_H), d = img.data, sub = this.sub;
      for (let i = 0; i < SUB_N; i++) {
        const v = sub[i];
        if (v === 2) continue;                        /* 可见：透明（露出小地图底色） */
        d[i * 4] = 2; d[i * 4 + 1] = 8; d[i * 4 + 2] = 14;
        d[i * 4 + 3] = v === 0 ? 255 : 150;
      }
      mmFogCtx.putImageData(img, 0, 0);
      mmFogLoCtx.clearRect(0, 0, mmFogLo.width, mmFogLo.height);
      mmFogLoCtx.imageSmoothingEnabled = true; mmFogLoCtx.imageSmoothingQuality = 'high';
      mmFogLoCtx.drawImage(mmFog, 0, 0, mmFogLo.width, mmFogLo.height);
    },
    apply() {
      this.paintTex();                                /* 子格 → 平滑迷雾纹理 */
      const st = this.state, sub = this.sub;          /* 兼容：整格汇总（任一子格 2→2；否则任一 1→1；否则 0） */
      for (let r = 0; r < MAP_ROWS; r++) {
        for (let c = 0; c < MAP_COLS; c++) {
          let v = 0; const base = (r * FOG_SUB) * SUB_W + c * FOG_SUB;
          for (let sy = 0; sy < FOG_SUB && v < 2; sy++) {
            const rb = base + sy * SUB_W;
            for (let sx = 0; sx < FOG_SUB; sx++) { const q = sub[rb + sx]; if (q === 2) { v = 2; break; } if (q === 1) v = 1; }
          }
          st[r * MAP_COLS + c] = v;
        }
      }
      for (let i = 0; i < TILE_COUNT; i++) tileShadeArr[i] = FOG_SHADE[st[i]];   /* 旧 aShade 兜底（uFogOn=0 时用） */
      tileShadeAttr.needsUpdate = true;
      this.refreshObj();
      this.paintMinimap();
      rebuildBuildings();                             /* 包装版：静态层 + 动画层 + 降落伞层同步 aShade */
    },
    recompute() {
      if (!this.ready) return false;
      const vis = this.vis; vis.fill(0);
      const S = FOG_SUB;
      for (const b of BUILDINGS) {
        if (b.accent === 'red') continue;             /* 仅玩家（蓝方）设施提供视野 */
        const R = (FOG_R[b.type] || 6) * S, hw = b.size[0] * S / 2, hh = b.size[1] * S / 2;
        const cx = (b.col + b.size[0] / 2) * S, cy = (b.row + b.size[1] / 2) * S, R2 = R * R;
        const x0 = Math.max(0, Math.floor(cx - hw - R)), x1 = Math.min(SUB_W - 1, Math.ceil(cx + hw + R));
        const y0 = Math.max(0, Math.floor(cy - hh - R)), y1 = Math.min(SUB_H - 1, Math.ceil(cy + hh + R));
        for (let y = y0; y <= y1; y++) {
          const dy = Math.max(0, Math.abs(y + 0.5 - cy) - hh);
          for (let x = x0; x <= x1; x++) {
            const dx = Math.max(0, Math.abs(x + 0.5 - cx) - hw);
            if (dx * dx + dy * dy <= R2) vis[y * SUB_W + x] = 1;
          }
        }
      }
      let dirty = false; const sub = this.sub;
      for (let i = 0; i < SUB_N; i++) {
        const v = vis[i] ? 2 : Math.min(sub[i], 1);
        if (v !== sub[i]) { sub[i] = v; dirty = true; }
      }
      if (dirty) this.apply();
      return dirty;
    },
  };
  window.__FOG_SHADE__ = (b) => { if (!FOG.ready) return 1; const cr = cellOf(b); return FOG.shadeAtCell(cr[0] + 0.5, cr[1] + 0.5); };
  window.__FOG_OBJ_REFRESH__ = () => FOG.refreshObj();
  window.__V36_ON_UPGRADE__ = (b) => { initBldHp(b); FOG.recompute(); };'''


def apply_v312(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:90]!r}"
        s = s.replace(old, new)

    # ---------------- A) 迷雾 1/4 格 + 平滑 ----------------
    # A1) 地形/物件着色器：VERT 多传世界坐标，FRAG 采样迷雾纹理（双线性）
    i0 = s.index("const VERT = /* glsl */`")
    i1 = s.index("const texture = new THREE.Texture();", i0)
    old_vf = s[i0:i1]
    assert "varying float vShade;" in old_vf and "gl_FragColor = vec4(c.rgb * vShade, c.a);" in old_vf, "VERT/FRAG anchor"
    s = s[:i0] + V312_VERT + "\n" + V312_FRAG + "\n\n" + s[i1:]

    # A2) 替换 v3.6 的整格 FOG 状态机为子格实现（mmFog 建画布 → __V36_ON_UPGRADE__）
    a = "  /* ---------------- 1) 战争迷雾：状态机 ---------------- */\n  const mmFog = document.createElement('canvas'); mmFog.width = MAP_COLS; mmFog.height = MAP_ROWS;"
    b = "  window.__V36_ON_UPGRADE__ = (b) => { initBldHp(b); FOG.recompute(); };"
    ia = s.find(a); assert ia >= 0, "fog block start"
    ib = s.find(b, ia); assert ib > ia, "fog block end"
    s = s[:ia] + V312_FOG + s[ib + len(b):]

    # A3) 小地图叠雾：用 1024×768 子格雾 → 512×384 平滑缩略图，再平滑 drawImage
    rep("    mmCtx.drawImage(mmFog, mmOx, mmOy, MAP_COLS * mmPx, MAP_ROWS * mmPx);",
        "    mmCtx.imageSmoothingEnabled = true;\n    mmCtx.drawImage(mmFogLo, mmOx, mmOy, MAP_COLS * mmPx, MAP_ROWS * mmPx);",
        "v312-minimap")

    # A4) 开局 / 换图 / 导入：clear 子格 + 纹理
    rep("    FOG.ready = true; FOG.state.fill(0);", "    FOG.ready = true; FOG.reset();", "v312-startgame")
    rep("    FOG.ready = false; FOG.state.fill(0);\n    const placed = startGame({ seed, players: o.players || PLAYERS, spawns: o.spawns });",
        "    FOG.ready = false; FOG.reset();\n    const placed = startGame({ seed, players: o.players || PLAYERS, spawns: o.spawns });", "v312-newmap")
    rep("      FOG.ready = false; FOG.state.fill(0);\n      const placed = startGame({ seed: MAP_SEED, players, spawns: sp0 });",
        "      FOG.ready = false; FOG.reset();\n      const placed = startGame({ seed: MAP_SEED, players, spawns: sp0 });", "v312-importmap")

    # A5) window.__FOG：保留整格 state，新增子格 API
    rep("  window.__FOG = { state: FOG.state, ready: () => FOG.ready, recompute: () => FOG.recompute(), shadeAt: (c, r) => FOG.shadeAt(c, r), SHADE: FOG_SHADE };",
        "  window.__FOG = { state: FOG.state, sub: FOG.sub, SUB: FOG_SUB, SUB_W: SUB_W, SUB_H: SUB_H, SUB_N: SUB_N, smooth: true, "
        "tex: fogTex, texData: fogTexData, on: () => shaderMat.uniforms.uFogOn.value, reset: () => FOG.reset(), "
        "subShadeAt: (sx, sy) => (sx < 0 || sy < 0 || sx >= SUB_W || sy >= SUB_H) ? FOG_SHADE[0] : FOG_SHADE[FOG.sub[sy * SUB_W + sx]], "
        "ready: () => FOG.ready, recompute: () => FOG.recompute(), shadeAt: (c, r) => FOG.shadeAt(c, r), SHADE: FOG_SHADE };",
        "v312-api")

    # ---------------- B) 「建筑莫名受伤」根因修复 ----------------
    # 根因：全仓无任何 tick / 计时扣血，HP 只由 state 经 initBldHp/syncHp 重算（damaged → 0.4·maxHp）。
    #   「莫名掉血」= state 被切 damaged 后的两条传播缺陷：
    #     (1) 受损折叠箱展开沿用旧 state → 新建筑一落地就是 damaged / 40% 血（v3Tick 展开完成块）；
    #     (2) placeBuilding 默认 state || bldGlobalState；点了顶栏 #ac-state / 右栏 #btn-state 全场 STATE 切换后
    #         bldGlobalState 粘住为 damaged → 之后点击放置的新建筑也带伤。
    #   修复：展开完成复位为 intact（新建筑满血）；新建默认恒为 intact，bldGlobalState 只服务于全场切换。
    rep("""      b.type = u.unfoldTo; b.name = t2.name || b.name; b.nameZh = t2.nameZh || b.nameZh;
      b.category = t2.category || b.category;
      delete b.unfoldT; delete b._touch;
""",
        """      b.type = u.unfoldTo; b.name = t2.name || b.name; b.nameZh = t2.nameZh || b.nameZh;
      b.category = t2.category || b.category;
      b.state = 'intact';                                /* v3.12：折叠箱展开 = 全新建筑（满血），不继承箱体的 damaged / 40% 血 */
      delete b.unfoldT; delete b._touch;
""", "v312-unfold-intact")
    rep("    state: state || bldGlobalState, accent: accent || 'blue',",
        "    state: state || 'intact', accent: accent || 'blue',   /* v3.12：新建默认完好，不再继承全局 STATE（bldGlobalState 只用于全场切换） */",
        "v312-place-default-intact")
    rep("    const b = placeBuilding(t, bldHoverTile.c, bldHoverTile.r, bldGlobalState, 'blue');",
        "    const b = placeBuilding(t, bldHoverTile.c, bldHoverTile.r, 'intact', 'blue');   /* v3.12：点击放置恒为完好 */",
        "v312-clickplace-intact")
    # (3) 复位/换图后同步两个 STATE 按钮文案：此前顶栏 #ac-state 复位后仍停在 DAMAGED（右栏 #btn-state 由 restoreBase 自己复位），误导演示态
    rep("  restoreBase = function () { const p = _startGame36({ players: PLAYERS }); focusBase(); return p.length; };",
        "  restoreBase = function () { const p = _startGame36({ players: PLAYERS }); focusBase(); "
        "const _a312 = document.getElementById('ac-state'); if (_a312) _a312.textContent = 'STATE · INTACT'; "
        "const _b312 = document.getElementById('btn-state'); if (_b312) _b312.textContent = 'STATE · INTACT'; return p.length; };",
        "v312-restorebase-state-label")

    # ---------------- C) 载具页签 / 建造场文案澄清（排查结论：载具下单+打印链路完好，问题是「建造场能不能造车」说不清） ----------------
    # C1) 无打印厂拒绝语：指向 v3.11 现行流程（建筑页签 → 打印厂箱 → 按 D 展开），并写明建造场不造车
    rep("NO PRINTER · 需要先建造 3D 打印厂（建筑 → 打印工厂）",
        "NO PRINTER · 载具只能由 3D 打印厂制造：先在「建筑」页签生产「打印厂箱」，落地后选中按 D 展开为打印厂；建造场不生产载具",
        "v312-no-printer")
    # C2) 建筑页签默认说明（HTML 初始 / DESC.build / DB_DEFAULT 共 3 处）补一句载具归属
    rep("集装箱落地后选中按 D 展开为建筑。",
        "集装箱落地后选中按 D 展开为建筑。载具（运输车 / 坦克）只能由 3D 打印厂制造，建造场不生产载具。",
        "v312-build-desc", cnt=3)
    # C3) 建造场箱卡悬停说明：写明只造集装箱 / 落位，不造车
    rep("落地后选中按 D 展开为 ${bt.nameZh}（${bt.size[0]}×${bt.size[1]}）。价格：待实装。`);",
        "落地后选中按 D 展开为 ${bt.nameZh}（${bt.size[0]}×${bt.size[1]}）。价格：待实装。` + (p.c === 'yard_container' ? ' 建造场仅生产集装箱 / 落位，不制造载具（载具 = 3D 打印厂）。' : ''));",
        "v312-yard-card-desc")

    # ---------------- D) 版本号 → v3.12.0（远端 v3.12 线（C-67 / 血条显隐 / 框选）已把 v310 升到 3.12.0：已升过就跳过，只做兜底断言） ----------------
    s = s.replace("UNITS v3.11.1", "UNITS v3.12.0")
    for old, new in (("version: '3.11.1'", "version: '3.12.0'"), ("U.version = '3.11.1';", "U.version = '3.12.0';"),
                     ("window.__UNITS.version = '3.11.1';", "window.__UNITS.version = '3.12.0';")):
        s = s.replace(old, new)
    assert s.count("UNITS v3.12.0") >= 4, "v312 title version not applied"
    assert "version: '3.12.0', types: BLD_META.types" in s and "U.version = '3.12.0';" in s and "window.__UNITS.version = '3.12.0'" in s, "v312 version not applied"

    return s