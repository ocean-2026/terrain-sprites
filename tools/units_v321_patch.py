# -*- coding: utf-8 -*-
"""v3.21 补丁：两座 1×1 防御建筑「激光塔 laser_tower」「棱镜塔 prism_tower」接入防御栏。

规则（用户既定）：
  - 防御类建筑**没有折叠集装箱**，直接建造；落地后从一个点生长成型（生长式动画，无 unfold 帧）。
  - 两座塔均为 1×1，category=defense；不进 UNFOLD_TYPES / containerTypes，不挂 D 展开按钮。

叠在 `apply_v320` 之后（`tools/build_units_game.py` 第 34 步）。精灵 / 图集 / building_meta 由
`stack/render_units_game_sprites.py`（ASSETS + THEORY）产出；本补丁把新类型挂进运行时各处硬编码名单、
生产队列（直建条目 direct:true）、卡片说明、生长式落地动画与右栏防御页签。

  1) V3_SHORT / FOG_R / BLD_HP_MAX / isBldType(×2) 追加两座塔
  2) PROD 追加两条直建防御条目（direct:true，无集装箱；c=b=塔类型）
  3) deliver()：直建条目直接 placeBuilding(b)，并打 growT 生长时间戳
  4) placeBldMatrix：growT 进行中的建筑按 easeOutCubic 绕地面锚点从 0 缩放到 1（生长成型）
  5) v3.11 生产 tick()：生长达标后清除 growT 并重建静态层
  6) 卡片标题 / 悬停说明 / 防御栏默认文案区分「直建生长」与「集装箱展开」
  7) 版本号 3.20.0 → 3.21.0
"""
from __future__ import annotations


def apply_v321(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 短名 / 视野 / 血量 / 建筑判定 ----
    rep("""    coilcannon: '线圈巨炮', coilcannon_container: '线圈巨炮箱',
    transport: '运输车',""",
        """    coilcannon: '线圈巨炮', coilcannon_container: '线圈巨炮箱',
    laser_tower: '激光塔', prism_tower: '棱镜塔',
    transport: '运输车',""", "v321-short")

    rep("antimatter_container: 5.5, coilcannon: 6.0, coilcannon_container: 4.5, transport: 3.0 };",
        "antimatter_container: 5.5, coilcannon: 6.0, coilcannon_container: 4.5, laser_tower: 4.0, prism_tower: 3.5, transport: 3.0 };",
        "v321-fogr")

    rep("antimatter_container: 1100, coilcannon: 1200, coilcannon_container: 600, transport: 320 };",
        "antimatter_container: 1100, coilcannon: 1200, coilcannon_container: 600, laser_tower: 500, prism_tower: 350, transport: 320 };",
        "v321-hpmax")

    rep("t === 'antimatter_plant' || t === 'coilcannon';",
        "t === 'antimatter_plant' || t === 'coilcannon' || t === 'laser_tower' || t === 'prism_tower';",
        "v321-isbld", cnt=2)

    # ---- 2) 生产队列：两条直建防御条目（无集装箱，direct:true） ----
    rep("""    { c: 'coilcannon_container', b: 'coilcannon',       zh: '线圈巨炮箱', time: 10.0, tab: 'defense' },   /* v3.14：防御页签 */
  ];""",
        """    { c: 'coilcannon_container', b: 'coilcannon',       zh: '线圈巨炮箱', time: 10.0, tab: 'defense' },   /* v3.14：防御页签 */
    { c: 'laser_tower',  b: 'laser_tower',  zh: '激光塔', time: 8.0, tab: 'defense', direct: true },    /* v3.21：1×1 直接建造（无集装箱 · 生长成型） */
    { c: 'prism_tower',  b: 'prism_tower',  zh: '棱镜塔', time: 6.0, tab: 'defense', direct: true },   /* v3.21：1×1 中继棱镜塔（静态 · 生长成型） */
  ];""", "v321-prod")

    # ---- 3) 卡片 / 说明：直建条目走「生长成型」文案 ----
    rep("""  function showProdDesc(p) {
    const t = BLD_TYPES[p.c], bt = BLD_TYPES[p.b]; if (!t || !bt) return;
    setRaDesc(`${p.zh} · ${t.name}`,
      `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。落地后选中按 D 展开为 ${bt.nameZh}（${bt.size[0]}×${bt.size[1]}）。价格：待实装。` + (p.c === 'yard_container' ? ' 建造场仅生产集装箱 / 落位，不制造载具（载具 = 3D 打印厂）。' : ''));
  }""",
        """  function showProdDesc(p) {
    const t = BLD_TYPES[p.c], bt = BLD_TYPES[p.b]; if (!t || !bt) return;
    if (p.direct) {
      setRaDesc(`${p.zh} · ${t.name}`,
        `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工直接在己方建造场周围 1–8 格内成型（${bt.size[0]}×${bt.size[1]}，无折叠集装箱，无需按 D 展开）；落地后从一个点生长为 ${bt.nameZh}。价格：待实装。`);
      return;
    }
    setRaDesc(`${p.zh} · ${t.name}`,
      `生产 ${p.time.toFixed(0)}s（红警式计时：可排队，再点一次取消）→ 完工自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。落地后选中按 D 展开为 ${bt.nameZh}（${bt.size[0]}×${bt.size[1]}）。价格：待实装。` + (p.c === 'yard_container' ? ' 建造场仅生产集装箱 / 落位，不制造载具（载具 = 3D 打印厂）。' : ''));
  }""", "v321-showdesc")

    rep("""  const DB_DEFAULT_D = '防御只能造防御建筑集装箱：点卡按时间生产（可排队；再点一次取消），完工后自动出现在己方建造场周围 1–8 格内；周围无空位时图标变灰显示「等待」。落地后选中按 D 展开为电磁线圈巨炮（2×2 固定攻城炮：超远程 · 慢射速 · 高单发伤害）。';""",
        """  const DB_DEFAULT_D = '防御建筑：线圈巨炮（2×2 集装箱展开）+ 激光塔 / 棱镜塔（1×1 直接建造）。直建塔无折叠集装箱：点卡按时间生产，完工自动落在建造场周围 1–8 格内，从一个点生长成型；周围无空位时图标变灰显示「等待」。线圈巨炮落地后仍需选中按 D 展开。';""",
        "v321-desc-defense-default")

    rep("""      defense: { t: '防御 · DEFENSE', b: '防御建筑：电磁线圈巨炮（2×2 固定攻城炮 · 超远程 / 慢射速 / 高单发伤害）。v3.19 红警2 法国巨炮式 · 放平长炮：方形装甲大炮塔 + 218 体素细长身管（炮尾从炮塔后方穿出、炮口前伸 170 体素）+ 两根液压俯仰缸；炮塔可 360° 回转、炮身俯仰 俯角 10° ~ 仰角 36°（静置 22°）。只能由建造场生产其折叠集装箱（防御页签 → 线圈巨炮箱 → 10 s）→ 完工自动落在建造场周围 → 落地后选中按 D 展开。' },""",
        """      defense: { t: '防御 · DEFENSE', b: '防御建筑：线圈巨炮（2×2 集装箱展开 · 超远程慢射速攻城炮）+ 激光塔（1×1 回转炮塔 · 近中程光棱）+ 棱镜塔（1×1 静态立方结晶中继 · 接收上游光束并放大）。激光塔 / 棱镜塔为直建防御：无折叠集装箱，完工后从一点生长成型；线圈巨炮落地后选中按 D 展开。' },""",
        "v321-desc-defense")

    # ---- 4) deliver：直建条目直接落位并打生长时间戳 ----
    rep("""  function deliver(c, spot) {
    const p = BY_C[c];
    const b = placeBuilding(c, spot[0], spot[1], 'intact', ACCENT);
    if (b) {
      try { rebuildBuildings(); } catch (e) {}
      setStatus(`DELIVERED · ${p.zh} 完工 → @ ${spot[0]},${spot[1]} · 选中后按 D 展开为 ${BLD_TYPES[p.b].nameZh}`);
      return true;
    }
    return false;
  }""",
        """  function deliver(c, spot) {
    const p = BY_C[c];
    const btype = p.direct ? p.b : c;
    const b = placeBuilding(btype, spot[0], spot[1], 'intact', ACCENT);
    if (b) {
      if (p.direct) { b.growT = nowSec(); b.growDur = 0.6; }   /* v3.21：生长式落地（静态层绕地面锚点 0→1 缩放） */
      try { rebuildBuildings(); } catch (e) {}
      setStatus(p.direct
        ? `DELIVERED · ${p.zh} 直接成型 → @ ${spot[0]},${spot[1]}（生长中）`
        : `DELIVERED · ${p.zh} 完工 → @ ${spot[0]},${spot[1]} · 选中后按 D 展开为 ${BLD_TYPES[p.b].nameZh}`);
      return true;
    }
    return false;
  }""", "v321-deliver")

    # ---- 5) tick()：生长达标后清除 growT 并重建 ----
    rep("""        setStatus(`PRODUCING · ${BY_C[Q.job.c].zh} · ${Math.round(pr * 100)}% · ${Math.max(0, Q.job.dur - (t - Q.job.t0)).toFixed(1)}s 后完工 → 自动出现在建造场旁`);
      }
    }
    syncCards();""",
        """        setStatus(`PRODUCING · ${BY_C[Q.job.c].zh} · ${Math.round(pr * 100)}% · ${Math.max(0, Q.job.dur - (t - Q.job.t0)).toFixed(1)}s 后完工 → 自动出现在建造场旁`);
      }
    }
    /* v3.21：直建防御塔生长动画收尾：达标后清除 growT，静态层恢复正常缩放 */
    let _growing = false;
    for (const b of BUILDINGS) {
      if (b.growT == null) continue;
      if (nowSec() - b.growT >= (b.growDur || 0.6)) { delete b.growT; delete b.growDur; }
      else _growing = true;
    }
    if (_growing) { try { rebuildBuildings(); } catch (e) {} }
    syncCards();""", "v321-tick-grow")

    # ---- 6) 卡片标题：直建条目不再写「折叠集装箱 / D 展开」 ----
    rep("""      btn.title = `${p.zh} · ${t.nameZh} 折叠集装箱 · 生产 ${p.time.toFixed(0)}s · 完工自动出现在建造场周围 → 选中按 D 展开为 ${bt.nameZh}`;""",
        """      btn.title = p.direct
        ? `${p.zh} · ${t.nameZh} · 生产 ${p.time.toFixed(0)}s · 直接在建造场旁生长成型（1×1 · 无集装箱）`
        : `${p.zh} · ${t.nameZh} 折叠集装箱 · 生产 ${p.time.toFixed(0)}s · 完工自动出现在建造场周围 → 选中按 D 展开为 ${bt.nameZh}`;""",
        "v321-card-title")

    # ---- 7) 生产自检 API：带上 direct 标记 ----
    rep("prod: () => PROD.map((p) => ({ c: p.c, b: p.b, zh: p.zh, time: p.time, price: null, tab: p.tab || 'build' })),",
        "prod: () => PROD.map((p) => ({ c: p.c, b: p.b, zh: p.zh, time: p.time, price: null, tab: p.tab || 'build', direct: !!p.direct })),",
        "v321-prod-api")

    # ---- 7b) 图标绘制：补齐 #defense-grid（此前防御页签卡片缩略图空白，线圈巨炮箱同款问题） ----
    rep("document.querySelectorAll('#build-grid canvas.bi-ic, #vehicle-grid canvas.bi-ic')",
        "document.querySelectorAll('#build-grid canvas.bi-ic, #vehicle-grid canvas.bi-ic, #defense-grid canvas.bi-ic')",
        "v321-icon-defense", cnt=2)

    # ---- 8) 静态层矩阵：生长中的建筑绕地面锚点从 0 缩放到 1 ----
    rep("""const _bPos = new THREE.Vector3();
const _bRight = new THREE.Vector3();
const _bUp = new THREE.Vector3();""",
        """const _bPos = new THREE.Vector3();
const _bRight = new THREE.Vector3();
const _bUp = new THREE.Vector3();
const _gAnchor = new THREE.Vector3();""", "v321-grow-anchor")

    rep("""  _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX);
  _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX);
  _m4.makeBasis(_bRight, _bUp, CAM_N);""",
        """  let _grow = 1;
  if (b.growT != null) {
    const _nowG = (window.__UNITS && typeof window.__UNITS.holdClock === 'function') ? window.__UNITS.holdClock() : performance.now() / 1000;
    const _gk = Math.max(0, Math.min(1, (_nowG - b.growT) / (b.growDur || 0.6)));
    _grow = 1 - Math.pow(1 - _gk, 3);   /* v3.21：生长式落地 easeOutCubic，从地面锚点长出 */
  }
  if (_grow !== 1) {
    _gAnchor.set(gx, gy, gz);
    _bPos.sub(_gAnchor).multiplyScalar(_grow).add(_gAnchor);
  }
  _bRight.copy(CAM_R).multiplyScalar(W * BLD_S_PX * _grow);
  _bUp.copy(CAM_U).multiplyScalar(H * BLD_S_PX * _grow);
  _m4.makeBasis(_bRight, _bUp, CAM_N);""", "v321-grow-matrix")

    # ---- 9) 版本号 3.20.0 → 3.21.0 ----
    n0 = s.count("3.20.0")
    assert n0 >= 8, ("v321-version-count", n0)
    s = s.replace("3.20.0", "3.21.0")
    assert "3.20.0" not in s
    assert "version: '3.21.0', types: BLD_META.types" in s and "U.version = '3.21.0';" in s
    # 兜底断言：两座塔 meta 已注入
    assert '"type": "laser_tower"' in s and '"type": "prism_tower"' in s, "v321 tower meta missing"
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v321(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v321 patched", p)
