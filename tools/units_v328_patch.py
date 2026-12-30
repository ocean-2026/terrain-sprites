# -*- coding: utf-8 -*-
"""v3.28 补丁（补丁链第 41 步，3.27.0 → 3.28.0）。

规格见 COMBAT_SPEC.md §14、TODO.md D1–D5：

  D3 开出修复：核对载具卡下单 / T 命令两条完工路径。载具卡下单（printJob）分支
    已在 v316 接入同一套 startDrive / DRIVES 开出 tween（自检探针确认 ≥2 型坦克
    进入 DRIVES 并最终到格 spawn）；本补丁保留该共享开出分支，不再保留第二条
    绕过 DRIVES 的完工路径。
  D4 去 T 命令：解绑打印厂「· T 打印运输车」状态文案、移除 T 键 keydown 监听与
    浮动「打印运输车 · T」按钮；运输车自身类型 / 精灵 / HP / 装载卸载逻辑保留，
    仅不再由 T 命令 / 按钮触达（debug 口 __UNITS.printStart 保留供非回归）。
  D5 去进度 UI：撤掉生产卡进度底条（.bi-prog）、百分比角标（.bi-pct）节点、
    状态栏 `PRODUCING · xx · nn%` 进度文案、打印厂头顶 canvas 进度条；
    printJob / jobProgress / __PRINT / __DRIVES316 等数据层全部保留。
  D1 完工反馈：展开成型 / 直建落地 / 打印出载具瞬间触发一次完工标记（灯条亮 +
    摆臂回落近似），挂只读调试口 __ANIM328。
  D2 idle 第一版：运行态建筑持续轻量呼吸辉光 / 旋扫近似（静态素材手段，不新增
    序列帧），离线待机与运行态可区分，相位经 __ANIM328 只读口观测。

约束：字符串替换 + 唯一命中断言 + 幂等；不动 v322 Bullet / v325 弹道 / v326
中继 / v327 拾取；beam 即时命中、战斗 / 选中 / 碰撞语义不被动画破坏。
"""
from __future__ import annotations


def apply_v328(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:120]!r}"
        s = s.replace(old, new)

    # ------------------------------------------------------------------ D4
    # 1) 选中打印厂状态文案：去掉尾部「· T 打印运输车」三元
    rep(
        "    setStatus(`${v39IsUnit(b.type) ? 'VEHICLE' : 'BUILDING'} · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(b.cargo ? ' · 载货 ' + (BLD_SHORT[b.cargo.type] || b.cargo.type) + ' · D 卸货部署（再点自身 = 部署）' : '')}${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开（再点自身 = 部署）' : ''}${(b.type === 'printer_factory' && b.printT == null && b.state === 'intact' && b.airT == null && b.unfoldT == null) ? ' · T 打印运输车' : ''}`);",
        "    setStatus(`${v39IsUnit(b.type) ? 'VEHICLE' : 'BUILDING'} · ${b.nameZh} · ${b.state.toUpperCase()} · RMB 拆除${(b.cargo ? ' · 载货 ' + (BLD_SHORT[b.cargo.type] || b.cargo.type) + ' · D 卸货部署（再点自身 = 部署）' : '')}${(window.__UNITS && window.__UNITS.seq[b.type] && window.__UNITS.seq[b.type].unfold && b.unfoldT == null && b.airT == null) ? ' · D 展开（再点自身 = 部署）' : ''}`);",
        "v328-status-no-t")

    # 2) 浮动按钮：移除节点创建 / 挂载 / 点击监听
    rep(
        """  /* 浮动按钮（选中打印厂时出现；样式同 D·展开集装箱 按钮，琥珀色区分） */
  let _pbtnMode = '';
  const pbtn = document.createElement('button');
  pbtn.id = 'print-btn'; pbtn.textContent = '⚙ 打印运输车 · T';
  pbtn.style.cssText = 'position:absolute;left:50%;bottom:108px;transform:translateX(-50%);z-index:9;display:none;cursor:pointer;pointer-events:auto;' +
    'padding:8px 18px;font:600 12px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.08em;color:#1a1204;background:#ffc23c;border:1px solid #ffe6a6;border-radius:3px;box-shadow:0 0 14px rgba(255,194,60,.5);';
  viewport.appendChild(pbtn);
  pbtn.addEventListener('click', (e) => { e.preventDefault(); const b = BUILDINGS.find((q) => q.uid === bldSelectedUid); if (b) v39StartPrint(b); });""",
        """  /* v3.28 D4：「打印运输车 · T」浮动按钮已移除（T 命令解绑）；保留 _pbtnMode / 空同步实现兼容旧调用 */
  let _pbtnMode = '';""",
        "v328-remove-print-btn")

    # 3) 按钮同步：空实现（v39Tick 仍调用，不报错）
    rep(
        """  function v39SyncPrintBtn() {
    const b = bldSelectedUid != null ? BUILDINGS.find((q) => q.uid === bldSelectedUid) : null;
    let mode = '';
    if (b && b.type === 'printer_factory' && b.state === 'intact' && b.airT == null && b.unfoldT == null) mode = b.printT != null ? 'busy' : 'ready';
    if (mode !== _pbtnMode) {
      _pbtnMode = mode;
      pbtn.style.display = mode ? 'block' : 'none';
      pbtn.textContent = mode === 'busy' ? '⏳ 打印中 · 运输车…' : '⚙ 打印运输车 · T';
      pbtn.style.opacity = mode === 'busy' ? '0.72' : '1';
    }
  }""",
        """  function v39SyncPrintBtn() { /* v3.28：按钮已移除，空实现兼容 v39Tick 调用 */ }""",
        "v328-sync-btn-noop")

    # 4) 解绑 T 键 keydown 监听
    rep(
        """  window.addEventListener('keydown', (e) => {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key !== 't' && e.key !== 'T') return;
    const b = BUILDINGS.find((q) => q.uid === bldSelectedUid);
    if (b && v39StartPrint(b)) e.preventDefault();
  });""",
        """  /* v3.28 D4：T 键打印运输车监听已解绑（运输车不再由键盘命令触达） */""",
        "v328-remove-t-key")

    # 5) 侧边栏说明文案：去掉「按 T」表述（数据 / 逻辑不变）
    rep(
        "      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：选中完好的 3D 打印厂按 T 逐层打印（82 帧）；9 台已设计载具：点单位卡下单，由 3D 打印厂逐层打印后从前坪出场。不可直接购买；折叠集装箱在「建筑」页签。v3.20：选中运输车 → 左键点集装箱/建造场 = 装载（车上叠画折叠集装箱），按 D 或再点自身 = 卸货部署；已展开建造场被装走后",
        "      vehicle: { t: '载具 · VEHICLE', b: '运输车（车辆单位）：由 3D 打印厂逐层打印下线；9 台已设计载具：点单位卡下单，由 3D 打印厂逐层打印后从前坪出场。不可直接购买；折叠集装箱在「建筑」页签。v3.20：选中运输车 → 左键点集装箱/建造场 = 装载（车上叠画折叠集装箱），按 D 或再点自身 = 卸货部署；已展开建造场被装走后",
        "v328-desc-vehicle")
    rep(
        '    if (b) b.textContent = `运输车（选中打印厂按 T，82 帧逐层打印）+ ${ROSTER.length} 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造。v3.20：运输车可「攻击」集装箱 = 装上车（选中运输车 → 左键点集装箱/建造场），按 D 或再点自身 = 卸货部署。`;',
        '    if (b) b.textContent = `运输车（82 帧逐层打印下线）+ ${ROSTER.length} 台已设计载具（点单位卡下单）：全部由 3D 打印厂制造。v3.20：运输车可「攻击」集装箱 = 装上车（选中运输车 → 左键点集装箱/建造场），按 D 或再点自身 = 卸货部署。`;',
        "v328-desc-vehicle2")

    # ------------------------------------------------------------------ D5
    # 6) 生产卡：不创建进度底条 / 百分比角标节点
    rep(
        """      const bar = document.createElement('i'); bar.className = 'bi-prog'; const fill = document.createElement('s'); bar.appendChild(fill);
      const pct = document.createElement('span'); pct.className = 'bi-pct'; pct.textContent = '';
      const wt = document.createElement('span'); wt.className = 'bi-wait-t'; wt.textContent = '等待';
      const qb = document.createElement('span'); qb.className = 'bi-q-t'; qb.textContent = '排队';
      btn.append(cv, tx, bar, pct, wt, qb);""",
        """      const wt = document.createElement('span'); wt.className = 'bi-wait-t'; wt.textContent = '等待';
      const qb = document.createElement('span'); qb.className = 'bi-q-t'; qb.textContent = '排队';
      btn.append(cv, tx, wt, qb);   /* v3.28 D5：进度底条 / % 角标节点已撤（jobProgress 数据层保留） */""",
        "v328-card-no-progress-nodes")

    # 7) 卡片同步：不再写底条宽度 / 角标百分比（保留 active / queued / wait 状态类）
    rep(
        """      const fill = el.querySelector('.bi-prog > s'); if (fill) fill.style.width = (s.st === 'active' ? (s.p * 100).toFixed(1) : '0') + '%';
      const pctEl = el.querySelector('.bi-pct'); if (pctEl) pctEl.textContent = s.st === 'active' ? pct + '%' : '';""",
        """      /* v3.28 D5：进度底条 / 角标写法已撤，仅保留状态类 */""",
        "v328-card-sync-no-pct")

    # 8) 状态栏：撤掉 `PRODUCING · xx · nn%` 进度刷新块
    rep(
        """    /* 4) 进度百分比刷新到状态栏（每 10% 一次） */
    if (Q.job) {
      const pr = clamp01((t - Q.job.t0) / Q.job.dur);
      const pct = Math.floor(pr * 10) * 10;
      if (pct !== _lastPctMsg) {
        _lastPctMsg = pct;
        setStatus(`PRODUCING · ${BY_C[Q.job.c].zh} · ${Math.round(pr * 100)}% · ${Math.max(0, Q.job.dur - (t - Q.job.t0)).toFixed(1)}s 后完工 → 自动出现在建造场旁`);
      }
    }""",
        """    /* v3.28 D5：状态栏 nn% 进度文案已撤（完工反馈改由 D1 动画 + PRINTED ✓ 提示） */""",
        "v328-status-no-pct")

    # 9) 开工首条状态栏：去掉 PRODUCING 计时进度措辞
    rep(
        "    setStatus(`PRODUCING · ${p.zh} · ${p.time.toFixed(0)}s · 完工后自动出现在建造场旁`);",
        "    setStatus(`START · ${p.zh} · 完工后自动出现在建造场旁`);",
        "v328-status-start")

    # 10) 打印厂头顶 canvas 进度条（8a）整块移除
    rep(
        """    /* 8a) 打印厂进度条（建筑血条上方） */
    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
      const s = bldScreenOf(b); if (!sp || !s) continue;
      const SH = (sp.atlasRect && sp.atlasRect[3]) || 297;
      const topInset = (sp.localBBox && sp.localBBox[1] != null) ? sp.localBBox[1] : (sp.topPx || 0);
      const cx = s.cx - vr.left, topY = (s.cy - vr.top) - (SH / 2 - topInset) * zs;
      const u = BY_KEY[j.key], p = jobProgress(j);
      const bw = 76, bh = 5, x = Math.round(cx - bw / 2), y = Math.round(topY - 30);
      uxCtx.font = '600 10px ui-monospace, Menlo, Consolas, monospace';
      uxCtx.textAlign = 'center'; uxCtx.textBaseline = 'alphabetic';
      uxCtx.fillStyle = 'rgba(2,10,16,0.88)'; uxCtx.fillRect(x - 2, y - 2, bw + 4, bh + 4);
      uxCtx.fillStyle = 'rgba(80,150,170,0.32)'; uxCtx.fillRect(x, y, bw, bh);
      const grd = uxCtx.createLinearGradient(x, 0, x + bw, 0);
      grd.addColorStop(0, '#2fb7e0'); grd.addColorStop(1, '#8ff2ff');
      uxCtx.fillStyle = grd; uxCtx.fillRect(x, y, Math.max(1, bw * p), bh);
      uxCtx.fillStyle = 'rgba(255,255,255,0.35)'; uxCtx.fillRect(x, y, Math.max(1, bw * p), 2);
      uxCtx.fillStyle = '#bff4ff';
      uxCtx.fillText(`${u.short} · 3D 打印 ${Math.round(p * 100)}%`, cx, y - 5);
    }""",
        """    /* v3.28 D5：打印厂头顶进度条 / % 文案已撤（printJob 数据层保留） */""",
        "v328-overlay-no-print-bar")

    # --------------------------------------------------- D1 完工标记挂钩
    # 11) 集装箱展开成型完成 → 完工反馈
    rep(
        "      b._unfolded = (b._unfolded || 0) + 1;\n      rebuildBuildings(); v3SyncAnimLayer();",
        "      b._unfolded = (b._unfolded || 0) + 1;\n      if (typeof window.__ANIM328_mark === 'function') window.__ANIM328_mark(b, 'unfold');\n      rebuildBuildings(); v3SyncAnimLayer();",
        "v328-hook-unfold")

    # 12) 直建防御塔落地（生长成型起点）→ 完工反馈
    rep(
        "      if (p.direct) { b.growT = nowSec(); b.growDur = 0.6; }   /* v3.21：生长式落地（静态层绕地面锚点 0→1 缩放） */",
        "      if (p.direct) { b.growT = nowSec(); b.growDur = 0.6; }   /* v3.21：生长式落地（静态层绕地面锚点 0→1 缩放） */\n      if (typeof window.__ANIM328_mark === 'function') window.__ANIM328_mark(b, 'deliver');",
        "v328-hook-deliver")

    # 13) 打印出载具、进入开出 tween → 给打印厂打完工反馈标记
    rep(
        "      startDrive(b, j, cell);                           /* v3.16：打印完成 → 开出 tween 1.0s → 到格后 v315DriveTick 才 spawnUnitAt */",
        "      startDrive(b, j, cell);                           /* v3.16：打印完成 → 开出 tween 1.0s → 到格后 v315DriveTick 才 spawnUnitAt */\n      if (typeof window.__ANIM328_mark === 'function') window.__ANIM328_mark(b, 'print');",
        "v328-hook-print")

    # ------------------------------------------------- v3.28 动画模块
    rep(
        "/* =====================================================================\n * UNITS v3.19",
        """/* =====================================================================
 * UNITS v3.28 · D1 完工反馈 + D2 运行态 idle 第一版（tools/units_v328_patch.py）
 *   - 静态素材手段：灯条亮灭 / 呼吸辉光 / 旋扫 / 偏移摆臂近似，不新增序列帧；
 *     不参与战斗 / 选中 / 碰撞，纯 2D fx 层覆盖。
 *   - 只读调试口：window.__ANIM328.{done(), idle(), running(), mark(uid)}
 * ===================================================================== */
(() => {
  'use strict';
  const DONE_FX_DUR = 0.9;
  const nowSec = () => (window.__UNITS && typeof window.__UNITS.holdClock === 'function')
    ? window.__UNITS.holdClock() : performance.now() / 1000;

  const cv = document.createElement('canvas');
  cv.id = 'fx-anim328';
  cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:8;';
  const _vp = document.getElementById('viewport') || document.querySelector('#viewport') || document.body;
  _vp.appendChild(cv);
  const ctx = cv.getContext('2d');

  const doneEvents = [];
  let idleSnap = [];

  function markDone(b, kind) {
    if (!b) return;
    b._doneFxT = nowSec();
    b._doneFxKind = kind;
    doneEvents.push({ uid: b.uid, type: b.type, kind: kind, t0: b._doneFxT, dur: DONE_FX_DUR });
    if (doneEvents.length > 60) doneEvents.shift();
  }
  window.__ANIM328_mark = markDone;

  const IDLE_RUNNING = new Set([
    'laser_tower', 'prism_tower', 'coilcannon', 'coilcannon_container',
    'fusion_plant', 'confinement_ring', 'antimatter_plant', 'printer_factory',
  ]);
  function isRunning(b) {
    if (b.state !== 'intact' || b.airT != null || b.unfoldT != null || b.growT != null) return false;
    if (b.printJob) return true;
    return IDLE_RUNNING.has(b.type);
  }

  function frame() {
    const vw = _vp.clientWidth, vh = _vp.clientHeight;
    if (vw < 2 || vh < 2) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (cv.width !== Math.round(vw * dpr) || cv.height !== Math.round(vh * dpr)) { cv.width = Math.round(vw * dpr); cv.height = Math.round(vh * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, vw, vh);
    const vr = _vp.getBoundingClientRect();
    const now = nowSec();
    const snap = [];

    for (const b of BUILDINGS) {
      const s = bldScreenOf(b); if (!s) continue;
      const x = s.x - vr.left, y = s.y - vr.top;

      /* D2 idle：运行态呼吸辉光 + 缓慢旋扫（离线待机不亮） */
      const running = isRunning(b);
      let breath = 0, phase = 0;
      if (running) {
        phase = (now * 1.6 + b.uid * 0.7) % (Math.PI * 2);
        breath = 0.5 + 0.5 * Math.sin(phase);
        const a = 0.08 + 0.12 * breath;
        ctx.save();
        ctx.strokeStyle = `rgba(120,220,255,${a.toFixed(3)})`;
        ctx.lineWidth = 1.2;
        ctx.strokeRect(x + 1, y + 1, s.w - 2, s.h - 2);
        /* 顶部灯条呼吸 */
        ctx.fillStyle = `rgba(140,235,255,${(0.10 + 0.22 * breath).toFixed(3)})`;
        ctx.fillRect(x + 3, y + 2, s.w - 6, 2);
        /* 缓慢旋扫弧（小角度） */
        ctx.beginPath();
        ctx.arc(s.cx - vr.left, s.cy - vr.top, Math.max(8, s.w * 0.6), phase, phase + 0.9);
        ctx.strokeStyle = `rgba(150,225,255,${(0.10 + 0.10 * breath).toFixed(3)})`;
        ctx.stroke();
        ctx.restore();
      }
      snap.push({ uid: b.uid, type: b.type, running: running, state: b.state,
                   phase: +phase.toFixed(3), breath: +breath.toFixed(3),
                   idle: running ? 'run' : 'standby' });

      /* D1 完工反馈：灯条亮 + 摆臂回落近似（0.9s 内衰减） */
      if (b._doneFxT != null) {
        const el = now - b._doneFxT;
        if (el >= 0 && el < DONE_FX_DUR) {
          const k = 1 - el / DONE_FX_DUR;
          ctx.save();
          ctx.fillStyle = `rgba(255,240,190,${(0.16 * k).toFixed(3)})`;
          ctx.fillRect(x, y, s.w, s.h);
          ctx.strokeStyle = `rgba(255,220,120,${(0.7 * k).toFixed(3)})`;
          ctx.lineWidth = 1.6;
          ctx.strokeRect(x + 1, y + 1, s.w - 2, s.h - 2);
          /* 摆臂：顶部短横件随正弦摆动后回落 */
          const sw = Math.sin(el * 9) * 0.28 * k;
          ctx.translate(s.cx - vr.left, y + 6);
          ctx.rotate(sw);
          ctx.fillStyle = `rgba(255,225,150,${(0.8 * k).toFixed(3)})`;
          ctx.fillRect(-s.w * 0.18, -3, s.w * 0.36, 6);
          ctx.restore();
        } else { delete b._doneFxT; delete b._doneFxKind; }
      }
    }
    idleSnap = snap;
  }

  const _prevAnim328 = animate;
  animate = function (t) { try { frame(); } catch (e) { console.error('[v328]', e); } _prevAnim328(t); };

  window.__ANIM328 = {
    version: '1.0.0',
    done: () => doneEvents.slice(),
    idle: () => idleSnap.slice(),
    running: () => idleSnap.filter((x) => x.running),
    mark: (uid) => { const b = BUILDINGS.find((q) => q.uid === uid); if (b) { markDone(b, 'api'); return true; } return false; },
  };
})();

/* =====================================================================
 * UNITS v3.19""",
        "v328-anim-module")

    # ---------------------------------------------------------------- 版本
    n0 = s.count("3.27.0")
    assert n0 >= 8, ("v328-version-count", n0)
    s = s.replace("3.27.0", "3.28.0")
    assert "3.27.0" not in s
    assert "version: '3.28.0', types: BLD_META.types" in s and "U.version = '3.28.0';" in s
    # 兜底：D4 解绑后不再存在 T 键监听 / 打印按钮 / 状态 T 文案（代码注释里的历史表述除外）
    assert "T 打印运输车" not in s
    assert "print-btn" not in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v328(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v328 patched", p)
