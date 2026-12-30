# -*- coding: utf-8 -*-
"""v3.36.0 补丁（补丁链第 50 步，3.35.0 → 3.36.0，现场反馈收口 · 第一批代码项）。

本批只做不依赖新美术资产的代码修正：
  - P1 去掉运行态建筑常驻的蓝色呼吸外框 / 顶部灯条 / 旋扫弧（v328 overlay）；
    完工瞬时金色反馈（doneFx）保留；选中框仍只在选中时出现。
  - P4 单位渲染去掉「整张贴图在世界面内按 heading 旋转」的基向量扭转：
    实例矩阵恢复轴对齐基向量；朝向帧（sprites.dir[8]）待资产管线补齐后按
    lastHeading 选帧，当前缺帧时回退单帧直立显示，不再把平面贴图打转。

装配不外显于前坪（P3）、地图建造进度条（P2）、封闭厂房与 8 向精灵资产
在后续增量落地；本批不新增面板 / 弹窗 / 装饰元素。

约定：rep 锚点命中 == 1、幂等；版本整串 replace；不手改产物 HTML。
"""
import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


def apply_v336(s: str) -> str:
    # ============================ P1：去掉常驻蓝色呼吸框 ============================
    s = _rep_once(
        s,
        """      if (running) {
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
      }""",
        """      if (running) {
        phase = (now * 1.6 + b.uid * 0.7) % (Math.PI * 2);
        breath = 0.5 + 0.5 * Math.sin(phase);
        /* v3.36：去掉常驻蓝色呼吸外框 / 灯条 / 旋扫弧；仅保留运行态数据快照，不再叠画装饰框。 */
      }""",
        "P1 remove idle blue frame",
    )

    # ============================ P4：去掉贴图平面整体旋转 ============================
    s = _rep_once(
        s,
        """    const _hd = (opt && opt.heading) || 0;
    const _cs = Math.cos(_hd), _sn = Math.sin(_hd);
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc * _cs).addScaledVector(CAM_U, W * BLD_S_PX * sc * _sn);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc * _cs).addScaledVector(CAM_R, -H * BLD_S_PX * sc * _sn);
    _m4.makeBasis(_uR, _uU, CAM_N);""",
        """    /* v3.36：不再按 heading 把整张贴图在世界面内扭转；实例保持轴对齐基向量。
       朝向帧 sprites.dir[8] 补齐后在此按 lastHeading 选帧，缺帧回退单帧直立。 */
    const _hd = (opt && opt.heading) || 0;   /* 保留入参供后续选帧使用，当前不参与基向量旋转 */
    _uR.copy(CAM_R).multiplyScalar(W * BLD_S_PX * sc);
    _uU.copy(CAM_U).multiplyScalar(H * BLD_S_PX * sc);
    _m4.makeBasis(_uR, _uU, CAM_N);""",
        "P4 stop flat sprite rotation",
    )

    # ============================ P3：装配体不再显示在前坪预留格 ============================
    s = _rep_once(
        s,
        """    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      const [c, r] = j.cell; const lvl = (MAP.lvl && MAP.lvl[r * MAP_COLS + c] != null) ? MAP.lvl[r * MAP_COLS + c] : 0;
      const pf = printFrameOf(j);
      j._pf = pf ? pf.k : null;
      if (pf) { if (pslot < PCAP) putFrame(pslot++, pf.f, pf.k, c, r, lvl); }
      else if (slot < UCAP) {
        const _metaJ = BY_KEY[j.key] || __C3331_TRANSPORT_META;
        if (!_metaJ || !_metaJ.sprites) { continue; }
        const sp = _metaJ.sprites.intact;
        const p = jobProgress(j);
        const sc = 0.58 + 0.42 * p;
        const lo = revealLo(sp);
        putInstance(slot++, j.key, c, r, lvl, sc, lo + (1 - lo) * Math.max(0.02, p), 1);
      }
    }""",
        """    for (const b of BUILDINGS) {
      const j = b.printJob; if (!j) continue;
      /* v3.36：装配过程封在厂房内，不在前坪预留格绘制半成体 / 装配帧；进度交给头顶进度条（P2），完工再由 startDrive 开出。 */
      b._printPct = jobProgress(j);
      j._pf = null;
    }""",
        "P3 hide pad half-built",
    )

    # ============================ P2：地图头顶建造进度条 ============================
    s = _rep_once(
        s,
        """      hpCtx.fillStyle = 'rgba(255,255,255,0.26)';
      hpCtx.fillRect(x, y, Math.max(1, bw * frac), Math.max(1, Math.round(bh * 0.34)));""",
        """      hpCtx.fillStyle = 'rgba(255,255,255,0.26)';
      hpCtx.fillRect(x, y, Math.max(1, bw * frac), Math.max(1, Math.round(bh * 0.34)));
      if (b.printJob && b._printPct != null) {
        const p2 = Math.max(0, Math.min(1, b._printPct));
        const py = y - bh - 7;
        hpCtx.fillStyle = 'rgba(2,10,16,0.90)';
        hpCtx.fillRect(x - 1.5, py - 1.5, bw + 3, bh + 3);
        hpCtx.fillStyle = 'rgba(120,160,175,0.30)';
        hpCtx.fillRect(x, py, bw, bh);
        hpCtx.fillStyle = '#3fd8ff';
        hpCtx.fillRect(x, py, Math.max(1, bw * p2), bh);
      }""",
        "P2 construction progress bar",
    )

    # ---- 版本整串 replace 3.35.0 → 3.36.0 ----
    if "3.35.0" in s:
        s = s.replace("3.35.0", "3.36.0")
    assert "3.35.0" not in s, "版本 3.35.0 残留"

    return s
