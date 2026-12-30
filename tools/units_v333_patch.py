# -*- coding: utf-8 -*-
"""v3.33 补丁（补丁链第 46 步，3.32.0 → 3.33.0，Batch A 第一段低风险子集）。

COMBAT_SPEC.md §19.1 / TODO I-A 第一段：
  - C6 受损档接伤害链路：cApplyDamage 按 HP 占比推 完好/受损/重伤 档并写 state，复用既有精灵切换。
  - F5 车斗叠载具缩略精灵：载货单位按 key 查 BY_KEY 精灵贴车斗；箱体精灵保留；卸货后移除。
  - C5 中继遮挡视线：相邻节点间建筑/地形遮挡则该跳断链；relayChains() 段带 blocked 标记。
  - F6 残留：coilcannon_container 的 meta/槽位由 build 源 meta 清理（见 build_units_game /
    build/units_game/*.json），运行时清单在 v329 已剔除；本补丁不重复处理。

约束：不改战斗/弹道/中继基础链路/寻路/AI 走位语义；阈值为合理默认，记 TODO 依据。
约定：锚点 rep 命中 == 1；幂等；版本整串 replace。
"""
from __future__ import annotations

import json
import re

REPO = __import__("pathlib").Path(__file__).resolve().parent.parent

_DROP = "coilcannon_container"


def _strip_meta_after_var(s: str, varname: str) -> str:
    """F6：从注入的 `window.__VAR__ = {...};</script>` 数据行剔除 coilcannon_container 残留。"""
    pre = "window." + varname + " = "
    i = s.find(pre)
    if i < 0:
        return s
    j = s.find("</script>", i)
    if j < 0:
        return s
    seg = s[i + len(pre):j].strip().rstrip(";").strip()
    data = json.loads(seg)
    changed = False
    if isinstance(data.get("types"), list):
        keep = [t for t in data["types"] if t.get("type") != _DROP]
        changed = changed or len(keep) != len(data["types"])
        data["types"] = keep
    if isinstance(data.get("sprites"), list):
        keep = [sp for sp in data["sprites"] if sp.get("type") != _DROP]
        changed = changed or len(keep) != len(data["sprites"])
        data["sprites"] = keep
    if isinstance(data.get("sequences"), dict) and _DROP in data["sequences"]:
        del data["sequences"][_DROP]
        changed = True
    if isinstance(data.get("atlas"), dict):
        a = data["atlas"]
        if "spriteCount" in a:
            a["spriteCount"] = len(data.get("sprites", []))
        if "typeCount" in a:
            a["typeCount"] = len(data.get("types", []))
        if "sequences" in a:
            a["sequences"] = len(data.get("sequences", {}))
        for k, v in (("blueSprites", "blue"), ("redSprites", "red"), ("placeholderSprites", "placeholder")):
            if k in a:
                a[k] = sum(1 for sp in data.get("sprites", []) if sp.get("variant") == v)
    if not changed:
        return s
    newseg = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";"
    return s[:i + len(pre)] + newseg + s[j:]


def _rep_once(s: str, old: str, new: str, label: str) -> str:
    n = s.count(old)
    if n == 0:
        if new in s:
            return s
        raise AssertionError(f"[{label}] 锚点未命中")
    if n != 1:
        raise AssertionError(f"[{label}] 锚点命中 {n} 次（期望 1）")
    return s.replace(old, new)


# 掉档阈值（合理默认，待策划调优）：>0.66 完好；0.33..0.66 受损；≤0.33 重伤
C333_TIER_INTACT = 0.66
C333_TIER_CRIT = 0.33


def apply_v333(s: str) -> str:
    # ---- C5：中继节点间视线遮挡判定（Bresenham 格线，中间格有建筑/不可通行即阻断） ----
    s = _rep_once(
        s,
        "  function cHeadTarget(x) {",
        """  /* v3.33 C5：中继相邻节点间视线遮挡——中间格有建筑足迹或不可通行地形即视为被遮 */
  function c333LosBlocked(a, b) {
    if (!a || !b) return false;
    let x0 = a.col, y0 = a.row, x1 = b.col, y1 = b.row;
    const dx = Math.abs(x1 - x0), dy = Math.abs(y1 - y0);
    const sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    let err = dx - dy;
    while (true) {
      const isEnd = (x0 === a.col && y0 === a.row) || (x0 === b.col && y0 === b.row);
      if (!isEnd) {
        if (bldGetBuildingAtCell(x0, y0)) return true;
        if (!cellLandOK(x0, y0)) return true;
      }
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * err;
      if (e2 > -dy) { err -= dy; x0 += sx; }
      if (e2 < dx) { err += dx; y0 += sy; }
    }
    return false;
  }
  function cHeadTarget(x) {""",
        "C5 LoS helper",
    )

    # ---- C5：选曲时跳过被遮挡的中继候选 ----
    s = _rep_once(
        s,
        "          if (used.has(q.uid) || q === node || q.team !== head.team) continue;",
        """          if (used.has(q.uid) || q === node || q.team !== head.team) continue;
          if (c333LosBlocked(node, q)) continue;   /* v3.33 C5：节点间被建筑/地形遮挡，该跳断链 */""",
        "C5 skip blocked hop",
    )

    # ---- C5：链路段信息带 blocked 标记（供自检/可视化观测） ----
    s = _rep_once(
        s,
        """      chain.prisms.forEach((q, i) => {
        segs.push({ from: prev.uid, to: q.uid, kind: i === 0 ? 'head' : 'relay' });
        prev = q;
      });
      segs.push({ from: prev.uid, to: chain.target.uid, kind: 'relay' });""",
        """      chain.prisms.forEach((q, i) => {
        segs.push({ from: prev.uid, to: q.uid, kind: i === 0 ? 'head' : 'relay', blocked: c333LosBlocked(prev, q) });
        prev = q;
      });
      segs.push({ from: prev.uid, to: chain.target.uid, kind: 'relay', blocked: c333LosBlocked(prev, chain.target) });""",
        "C5 seg blocked flag",
    )

    # ---- C6：伤害结算驱动档位（完好/受损/重伤），写 state 与 damageTier ----
    s = _rep_once(
        s,
        """  function cApplyDamage(t, raw) {
    if (!t || !t.alive) return 0;
    const armor = Math.max(0, Math.min(0.9, (t.stats && t.stats.armor) || 0));
    const dmg = Math.max(1, Math.round(raw * (1 - armor)));
    const cur = t.hp == null ? t.maxHp : t.hp;
    t.hp = cur - dmg;
    if (t.hp <= 0) { t.hp = 0; cKill(t); }
    return dmg;
  }""",
        """  function cApplyDamage(t, raw) {
    if (!t || !t.alive) return 0;
    const armor = Math.max(0, Math.min(0.9, (t.stats && t.stats.armor) || 0));
    const dmg = Math.max(1, Math.round(raw * (1 - armor)));
    const cur = t.hp == null ? t.maxHp : t.hp;
    t.hp = cur - dmg;
    if (t.hp <= 0) { t.hp = 0; cKill(t); }
    else {
      /* v3.33 C6：按 HP 占比推档位（>0.66 完好 / 0.33..0.66 受损 / ≤0.33 重伤），复用既有 intact/damaged 精灵 */
      const ratio = t.maxHp ? Math.max(0, Math.min(1, t.hp / t.maxHp)) : 1;
      t.damageTier = ratio > 0.66 ? 0 : ratio > 0.33 ? 1 : 2;
      t.state = ratio > 0.66 ? 'intact' : 'damaged';
    }
    return dmg;
  }""",
        "C6 damage tier",
    )

    # ---- C6：自检 API 暴露 state / damageTier ----
    s = _rep_once(
        s,
        "      powerDrain: o.powerDrain || 0, upstream:",
        "      state: o.state || 'intact', damageTier: o.damageTier || 0, powerDrain: o.powerDrain || 0, upstream:",
        "C6 pack tier api",
    )

    # ---- 自检钩子：C6 直接结算伤害读档位；C5 格线遮挡判定 ----
    s = _rep_once(
        s,
        "    relayChains: cRelayChains,",
        """    relayChains: cRelayChains,
    applyDamage: (uid, raw) => { const u = cUnitByUid(uid); if (!u) return null; cApplyDamage(u, raw); return { hp: u.hp, maxHp: u.maxHp, tier: u.damageTier, state: u.state }; },
    losBlockedCells: (a, b) => c333LosBlocked({ col: a[0], row: a[1] }, { col: b[0], row: b[1] }),
    rosterSprite: (key) => !!(BY_KEY[key] && BY_KEY[key].sprites && BY_KEY[key].sprites.intact && BY_KEY[key].sprites.intact.atlasRect),""",
        "C6/C5 self-test hooks",
    )

    # ---- F5：载货单位车斗叠载具缩略精灵（箱体精灵路径保持不变） ----
    s = _rep_once(
        s,
        """    if (b.cargo.kind === 'unit') {
      if (isSel) {
        const lbl = `载货 · ${shortOf(b.cargo.type)}`;
        ctx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
        const tw = ctx.measureText(lbl).width + 10;
        const cx = s.cx - vr.left, by = Math.round(s.y + s.h * 0.142 - vr.top - 29);
        ctx.fillStyle = 'rgba(28,18,4,0.88)'; ctx.fillRect(Math.round(cx - tw / 2), by, Math.round(tw), 14);
        ctx.fillStyle = '#ffd977'; ctx.fillText(lbl, cx, by + 11);
      }
      return;
    }""",
        """    if (b.cargo.kind === 'unit') {
      /* v3.33 F5：所载单位缩略精灵贴到车斗（按 roster key 查单位图集），不再仅文字标签 */
      const uk = b.cargo.key || b.cargo.type;
      const us = (typeof BY_KEY !== 'undefined' && BY_KEY[uk] && BY_KEY[uk].sprites && BY_KEY[uk].sprites.intact) ? BY_KEY[uk].sprites.intact : null;
      if (us) {
        const r = us.atlasRect, bb = us.localBBox || [0, 0, r[2], r[3]];
        const bw = Math.max(1, bb[2] - bb[0]), bh = Math.max(1, bb[3] - bb[1]);
        const dw = Math.max(20, s.w * 0.5), k = dw / bw, dh = bh * k;
        const dx = s.x + s.w * 0.38 - vr.left - dw / 2, dy = s.y + s.h * 0.30 - vr.top - dh / 2;
        ctx.save(); ctx.imageSmoothingEnabled = false;
        ctx.shadowColor = 'rgba(0,0,0,0.60)'; ctx.shadowBlur = 4; ctx.shadowOffsetY = 2;
        ctx.drawImage(atlasImg, r[0] + bb[0], r[1] + bb[1], bw, bh, dx, dy, dw, dh);
        ctx.restore();
      }
      if (isSel) {
        const lbl = `载货 · ${shortOf(b.cargo.type)}`;
        ctx.font = '600 10px ui-monospace, Menlo, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
        const tw = ctx.measureText(lbl).width + 10;
        const cx = s.cx - vr.left, by = Math.round(s.y + s.h * 0.142 - vr.top - 29);
        ctx.fillStyle = 'rgba(28,18,4,0.88)'; ctx.fillRect(Math.round(cx - tw / 2), by, Math.round(tw), 14);
        ctx.fillStyle = '#ffd977'; ctx.fillText(lbl, cx, by + 11);
      }
      return;
    }""",
        "F5 unit thumbnail",
    )

    # ---- F6：剔除内嵌 meta / 动画 meta 中 coilcannon_container 类型与精灵槽位残留 ----
    s = _strip_meta_after_var(s, "__BUILDING_META__")
    s = _strip_meta_after_var(s, "__ANIM_META__")

    # ---- 版本整串 replace 3.32.0 → 3.33.0 ----
    n0 = s.count("3.32.0")
    assert n0 >= 8, ("v333-version-count", n0)
    s = s.replace("3.32.0", "3.33.0")
    assert "3.32.0" not in s, "版本 3.32.0 残留"
    return s


if __name__ == "__main__":
    target = REPO / "tactical_grid_v3.html"
    text = target.read_text(encoding="utf-8")
    target.write_text(apply_v333(text), encoding="utf-8")
    print("v333 patched", target)
