# -*- coding: utf-8 -*-
"""v3.22 补丁：新增 Bullet（投射物）类。

规则（用户既定）：
  - 除机枪弹之外，所有发射物都归 Bullet 类；机枪弹是另一类轻型弹（后续单独做）。
  - Bullet 带血量：血量耗尽即被拦截（intercepted）。目前没有任何单位主动攻击这些 bullet，
    血量 / takeDamage 先就位，留给后续防空 / 拦截单位接入。
  - 不同 bullet 飞行逻辑不同：
      · shell（坦克炮弹）：平直飞到目标格，到达后自动清空血量、落地爆炸（ground burst）。
      · missile（导弹车导弹）：按抛物线弹道飞行，抵达目标后空爆（air burst）。
      · bullet（通用直射弹）：平直飞行，落地爆；作为后续光束 / 直炮弹的占位基类。
  - 伤害 / 溅射半径先记在 payload 上；目标索敌与命中结算属于 C2/C3，本轮不接。

挂在 `apply_v321` 之后（build_units_game.py 第 35 步）。本补丁只改运行时 JS：
  1) BULLETS / BURSTS 状态 + Bullet 类（HP、takeDamage、update、detonate）
  2) 炮弹 / 导弹 / 爆炸精灵池，挂主循环 bulletTick()
  3) 调试 API window.__BULLETS（spawn / list / takeDamage / clear）
  4) 版本号 3.21.0 → 3.22.0
"""
from __future__ import annotations


def apply_v322(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) Bullet 子系统：状态 / 类 / 精灵池 / 主循环 tick（插在 DRIVES 尾尘块之后） ----
    anchor = "  window.__DRIVES316 = DRIVES;\n"
    bullet_block = r"""  window.__DRIVES316 = DRIVES;

  /* ================= v3.22 · Bullet 投射物系统 =================
   * 除机枪弹外的所有发射物归此类。Bullet 自带拦截血量：血量耗尽 → 被拦截。
   * 飞行模型：
   *   shell   平直飞行，到目标落地爆（ground burst）
   *   missile 抛物线弹道，到目标空爆（air burst）
   *   bullet  通用直射弹，平直飞行落地爆（光束 / 直射弹占位基类）
   * 伤害与溅射半径先记在 payload；索敌 / 命中结算后续接入。 */
  const BULLET_UID = { n: 0 };
  const BULLETS = [];          /* 飞行中 / 已拦截 / 已引爆的 bullet */
  const BURSTS = [];           /* 引爆 / 拦截后的短暂爆点特效 */

  function _bulletTex(inner, mid, edge) {
    const cv = document.createElement('canvas'); cv.width = cv.height = 32;
    const g = cv.getContext('2d');
    const rg = g.createRadialGradient(16, 16, 1, 16, 16, 15);
    rg.addColorStop(0, inner); rg.addColorStop(0.55, mid); rg.addColorStop(1, edge);
    g.fillStyle = rg; g.fillRect(0, 0, 32, 32);
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  const shellTex = _bulletTex('rgba(210,214,222,0.98)', 'rgba(120,128,140,0.7)', 'rgba(70,76,88,0)');
  const missileTex = _bulletTex('rgba(255,226,170,0.98)', 'rgba(255,138,61,0.75)', 'rgba(200,70,30,0)');

  class Bullet {
    constructor(opts) {
      this.uid = ++BULLET_UID.n;
      this.kind = opts.kind || 'bullet';                 /* shell | missile | bullet */
      this.faction = opts.faction || 'blue';
      this.from = opts.from || [0, 0];
      this.to = opts.to || [0, 0];
      this.t0 = opts.t0;
      this.dur = Math.max(0.01, opts.dur || (this.kind === 'missile' ? 1.6 : 0.8));
      this.maxHp = Math.max(1, opts.hp || 1);
      this.hp = this.maxHp;
      this.payload = opts.payload || { damage: 10, splash: 0, burst: this.kind === 'missile' ? 'air' : 'ground' };
      this.state = 'flying';                            /* flying | intercepted | detonated | detonated-air */
      this.u = 0;
      this.pos = [0, 0, 0];
      this.altitude = opts.altitude != null ? opts.altitude : (this.kind === 'missile' ? 0.9 : 0.25);
      this.arcH = opts.arcH != null ? opts.arcH : (this.kind === 'missile' ? 1.4 : 0);
      this.burstT = null;
    }
    /* 受拦截火力打击：血量耗尽 → 被拦截。当前无单位主动攻击 bullet。 */
    takeDamage(n) {
      if (this.state !== 'flying') return false;
      this.hp = Math.max(0, this.hp - Math.max(0, Number(n) || 0));
      if (this.hp <= 0) this.state = 'intercepted';
      return this.state === 'intercepted';
    }
    update(now) {
      if (this.state !== 'flying') return;
      this.u = clamp01((now - this.t0) / this.dur);
      const [fc, fr] = this.from, [tc, tr] = this.to;
      const c = fc + (tc - fc) * this.u;
      const r = fr + (tr - fr) * this.u;
      const [gx, gy, gz] = unitGround(c, r, 0);
      let y = gy + this.altitude;
      if (this.kind === 'missile') y += this.arcH * 4 * this.u * (1 - this.u);   /* 抛物线：中点最高 */
      this.pos = [gx, y, gz];
      if (this.u >= 1) this.detonate();
    }
    detonate() {
      if (this.state !== 'flying') return;
      this.state = this.payload.burst === 'air' ? 'detonated-air' : 'detonated';
      this.burstT = clockNow();
      BURSTS.push({ pos: this.pos.slice(), t0: this.burstT, kind: this.payload.burst, payload: this.payload });
    }
  }

  const BULLET_SPRITES = [];
  for (let i = 0; i < 12; i++) {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: shellTex, transparent: true, opacity: 0, depthWrite: false, depthTest: true }));
    sp.visible = false; sp.renderOrder = 904; scene.add(sp); BULLET_SPRITES.push(sp);
  }
  const BURST_SPRITES = [];
  for (let i = 0; i < 8; i++) {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: dustTex, transparent: true, opacity: 0, depthWrite: false, depthTest: true }));
    sp.visible = false; sp.renderOrder = 905; scene.add(sp); BURST_SPRITES.push(sp);
  }

  function syncBulletSprites() {
    let k = 0;
    for (const b of BULLETS) {
      if (k >= BULLET_SPRITES.length) break;
      const sp = BULLET_SPRITES[k++];
      sp.visible = true;
      sp.position.set(b.pos[0], b.pos[1], b.pos[2]);
      sp.material.map = b.kind === 'missile' ? missileTex : shellTex;
      sp.material.color.set(0xffffff);
      const s = b.kind === 'missile' ? 0.34 : 0.26;
      sp.scale.set(s, s, 1);
      sp.material.opacity = b.state === 'flying' ? 0.95 : 0.5;
    }
    for (; k < BULLET_SPRITES.length; k++) BULLET_SPRITES[k].visible = false;
    const now = clockNow();
    let j = 0;
    for (const b of BURSTS) {
      if (j >= BURST_SPRITES.length) break;
      const sp = BURST_SPRITES[j++];
      const u = clamp01((now - b.t0) / 0.5);
      sp.visible = true;
      sp.position.set(b.pos[0], b.pos[1], b.pos[2]);
      const s = 0.5 + 0.9 * u; sp.scale.set(s, s, 1);
      sp.material.opacity = 0.9 * (1 - u);
      sp.material.color.set(b.kind === 'air' ? 0xffd27a : 0xff9a5a);
    }
    for (; j < BURST_SPRITES.length; j++) BURST_SPRITES[j].visible = false;
  }

  function bulletTick() {
    const now = clockNow();
    for (const b of BULLETS) b.update(now);
    for (let i = BURSTS.length - 1; i >= 0; i--) if (now - BURSTS[i].t0 > 0.5) BURSTS.splice(i, 1);
    for (let i = BULLETS.length - 1; i >= 0; i--) {
      const b = BULLETS[i];
      if (b.state !== 'flying' && now - (b.burstT || b.t0) > 0.25) BULLETS.splice(i, 1);
    }
    syncBulletSprites();
  }

  window.__BULLETS = {
    /* kind: 'shell' 坦克炮弹（平飞落地爆）| 'missile' 导弹（弹道空爆）| 'bullet' 通用直射弹 */
    spawn(kind, from, to, opts = {}) {
      const b = new Bullet({ kind, from, to, t0: clockNow(), hp: opts.hp, faction: opts.faction,
                             dur: opts.dur, altitude: opts.altitude, arcH: opts.arcH, payload: opts.payload });
      BULLETS.push(b);
      return { uid: b.uid, kind: b.kind, hp: b.hp, maxHp: b.maxHp, state: b.state };
    },
    list: () => BULLETS.map(b => ({ uid: b.uid, kind: b.kind, state: b.state, hp: b.hp, maxHp: b.maxHp, u: b.u, pos: b.pos })),
    takeDamage(uid, n) { const b = BULLETS.find(q => q.uid === uid); return b ? b.takeDamage(n) : null; },
    clear() { BULLETS.length = 0; BURSTS.length = 0; syncBulletSprites(); }
  };
"""
    rep(anchor, bullet_block, "v322-anchor")

    # ---- 2) 主循环挂接：在开出 tween tick 之后跑 bulletTick ----
    rep("""      v39Tick();
      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */""",
        """      v39Tick();
      v315DriveTick();                  /* v3.16：开出 tween 到点 → spawnUnitAt 落位 */
      bulletTick();                     /* v3.22：bullet 飞行 / 拦截 / 引爆推进 */""",
        "v322-hook")

    # ---- 3) 版本号 3.21.0 → 3.22.0 ----
    n0 = s.count("3.21.0")
    assert n0 >= 8, ("v322-version-count", n0)
    s = s.replace("3.21.0", "3.22.0")
    assert "3.21.0" not in s
    assert "class Bullet" in s and "window.__BULLETS" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v322(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v322 patched", p)
