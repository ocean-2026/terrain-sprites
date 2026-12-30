# -*- coding: utf-8 -*-
"""v3.27 补丁：Bug B1 修复 —— 建筑拾取不再按整张贴图包围盒回退（透明空白误选）。

根因：
  基座 `pickBuildingAt` 先按图集包围盒 W×H 粗筛，再 `bldAlphaAt` 判实心像素；alpha 未命中
  进 `loose`，`cands` 为空时回退返回 `loose` 里深度最近的一个——整张贴图包围盒内的透明
  像素都算命中。高塔/窄塔四周与上方透明区很大，点空白也选中；单位 `pickUnitAt` 严格 alpha、
  无 loose 回退，故只建筑过度选中。

修复（COMBAT 不改，只改拾取）：
  1. 主判定保持实心像素 alpha 命中不变；去掉整张贴图包围盒的 loose 回退。
  2. loose 候选改为按建筑占地格地面足迹判定：点击屏幕坐标经 `bldPickGround` 反投影到地面
     平面 (gx, gz)，只在足迹 [col, col+size0) × [row, row+size1) 内才算命中；足迹外、贴图
     四周/上方透明天空一律返回 null。
  3. 镂空/细长塔身中心小范围保留容差（BLD_PICK_CENTER_TOL，世界单位，占位常量可配）：距足迹
     中心该半径内仍放宽；四周留白不计入。
  4. 所有走 `pickBuildingAt` 的路径（悬停 / 左键选中 / 右键拆除 / Ctrl 强击解析 / v320 装载
     点击）汇聚到这一处，改这一处即一致。

挂在 `apply_v326` 之后（build_units_game.py 第 40 步）。不改 v322 Bullet、v325 弹道/minRange、
v326 中继逻辑。字符串替换 + 唯一命中断言 + 幂等。
"""
from __future__ import annotations


PICK_JS = r"""
/* ---------------- v3.27 · B1 建筑拾取修复：透明像素不再按整张贴图包围盒回退 ---------------- */
const BLD_PICK_CENTER_TOL = 0.35;   /* 占位容差半径（世界单位）：镂空/细长塔身足迹中心小范围放宽；四周留白不计入 */

/* 屏幕点击 → 地面平面 (y=0) 世界坐标；视线平行地面或未命中地面返回 null */
function bldPickGround(cx, cy) {
  const r = renderer.domElement.getBoundingClientRect();
  _ndc.x = ((cx - r.left) / r.width) * 2 - 1;
  _ndc.y = -((cy - r.top) / r.height) * 2 + 1;
  _ray.setFromCamera(_ndc, camera);
  const o = _ray.ray.origin, d = _ray.ray.direction;
  if (Math.abs(d.y) < 1e-6) return null;
  const t = -o.y / d.y; if (!(t > 0)) return null;
  return { x: o.x + d.x * t, z: o.z + d.z * t };
}

/* loose 判定（B1）：仅当点击落在占地足迹内，或距足迹中心 BLD_PICK_CENTER_TOL 半径内（镂空/细长塔身中心）
   才允许透明像素回退；足迹外、贴图四周/上方透明天空一律不命中。 */
function bldPickLoose(b, cx, cy) {
  const g = bldPickGround(cx, cy);
  if (!g) return false;
  const c = g.x + HALF_W, r = g.z + HALF_D;
  if (c >= b.col && c < b.col + b.size[0] && r >= b.row && r < b.row + b.size[1]) return true;
  const cc = b.col + b.size[0] / 2 - HALF_W, cr = b.row + b.size[1] / 2 - HALF_D;
  return Math.hypot(g.x - cc, g.z - cr) <= BLD_PICK_CENTER_TOL;
}

function footprintOf(b) {
  return { col: b.col, row: b.row, size: [b.size[0], b.size[1]],
           cx: b.col + b.size[0] / 2 - HALF_W, cz: b.row + b.size[1] / 2 - HALF_D };
}

const _pickGroundV = new THREE.Vector3();
/* 地面世界点 (gx, gz) → 屏幕客户坐标（自检/调试用，只读） */
function groundPointClient(gx, gz) {
  const r = renderer.domElement.getBoundingClientRect();
  _pickGroundV.set(gx, 0, gz).project(camera);
  return { x: r.left + (_pickGroundV.x * 0.5 + 0.5) * r.width,
           y: r.top + (-_pickGroundV.y * 0.5 + 0.5) * r.height };
}

/* 自检/调试：在贴图包围盒内找一个实心像素，返回其屏幕坐标（u,v 为贴图归一化坐标） */
function solidPointOf(b) {
  const scr = bldScreenOf(b); if (!scr) return null;
  const sid = bldSpriteId(b.type, b.state, b.accent);
  for (let fy = 0.25; fy <= 0.80; fy += 0.05) {
    for (let fx = 0.30; fx <= 0.70; fx += 0.04) {
      if (bldAlphaAt(sid, fx, fy)) return { x: scr.x + scr.w * fx, y: scr.y + scr.h * fy, u: fx, v: fy };
    }
  }
  return { x: scr.cx, y: scr.cy, u: 0.5, v: 0.5 };
}

/* 自检/调试只读入口：返回某屏幕点对该建筑的 alpha / 足迹 / 容差 / loose 判定细节（不做任何破坏性操作） */
function bldPickDebug(b, cx, cy) {
  const scr = bldScreenOf(b); if (!scr) return null;
  const u = (cx - scr.x) / scr.w, v = (cy - scr.y) / scr.h;
  const sid = bldSpriteId(b.type, b.state, b.accent);
  const alpha = bldAlphaAt(sid, u, v);
  const g = bldPickGround(cx, cy);
  const c = g ? g.x + HALF_W : null, r = g ? g.z + HALF_D : null;
  const inFoot = g ? (c >= b.col && c < b.col + b.size[0] && r >= b.row && r < b.row + b.size[1]) : false;
  const cc = b.col + b.size[0] / 2 - HALF_W, cr = b.row + b.size[1] / 2 - HALF_D;
  const inTol = g ? Math.hypot(g.x - cc, g.z - cr) <= BLD_PICK_CENTER_TOL : false;
  const hit = pickBuildingAt(cx, cy);
  return { u, v, alpha, g, c, r, inFoot, inTol, loose: bldPickLoose(b, cx, cy),
           hit: hit ? hit.uid : null };
}

function pickBuildingAt(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  const mx = clientX - rect.left, my = clientY - rect.top;
  const cands = []; const loose = [];
  for (const b of BUILDINGS) {
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    if (!sp) continue;
    const W = sp.atlasRect[2], H = sp.atlasRect[3];
    const [gx, gy, gz] = bldGroundAnchor(b);
    _pickV.set(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX)
      .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX);
    const depth = _pickV.dot(camOffset);
    _pickV.project(camera);
    const sx = (_pickV.x * 0.5 + 0.5) * rect.width, sy = (-_pickV.y * 0.5 + 0.5) * rect.height;
    const hw = W * BLD_S_PX * 0.5 * PPU * camera.zoom, hh = H * BLD_S_PX * 0.5 * PPU * camera.zoom;
    if (mx < sx - hw || mx > sx + hw || my < sy - hh || my > sy + hh) continue;
    const u = (mx - (sx - hw)) / (2 * hw), v = (my - (sy - hh)) / (2 * hh);
    const sid = bldSpriteId(b.type, b.state, b.accent);
    if (!bldAlphaAt(sid, u, v)) {
      /* v3.27：透明像素不按包围盒回退；仅足迹内 / 中心容差内才进 loose 候选 */
      if (bldPickLoose(b, clientX, clientY)) loose.push({ b, depth });
      continue;
    }
    cands.push({ b, depth });
  }
  cands.sort((a, b) => b.depth - a.depth);
  if (cands.length) return cands[0].b;
  loose.sort((a, b) => b.depth - a.depth);
  return loose.length ? loose[0].b : null;
}
"""


def apply_v327(s: str) -> str:
    def rep(old, new, label="", cnt=1):
        nonlocal s
        c = s.count(old)
        assert c == cnt, f"[{label}] expect {cnt} hit, got {c}: {old[:100]!r}"
        s = s.replace(old, new)

    # ---- 1) 替换 pickBuildingAt：去掉包围盒 loose 回退，新增足迹/容差判定与调试入口 ----
    old_fn = """function pickBuildingAt(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  const mx = clientX - rect.left, my = clientY - rect.top;
  const cands = []; const loose = [];
  for (const b of BUILDINGS) {
    const sp = BLD_SPR[bldSpriteId(b.type, b.state, b.accent)];
    if (!sp) continue;
    const W = sp.atlasRect[2], H = sp.atlasRect[3];
    const [gx, gy, gz] = bldGroundAnchor(b);
    _pickV.set(gx, gy, gz)
      .addScaledVector(CAM_R, (W / 2 - sp.anchor[0]) * BLD_S_PX)
      .addScaledVector(CAM_U, (sp.anchor[1] - H / 2) * BLD_S_PX);
    const depth = _pickV.dot(camOffset);
    _pickV.project(camera);
    const sx = (_pickV.x * 0.5 + 0.5) * rect.width, sy = (-_pickV.y * 0.5 + 0.5) * rect.height;
    const hw = W * BLD_S_PX * 0.5 * PPU * camera.zoom, hh = H * BLD_S_PX * 0.5 * PPU * camera.zoom;
    if (mx < sx - hw || mx > sx + hw || my < sy - hh || my > sy + hh) continue;
    const u = (mx - (sx - hw)) / (2 * hw), v = (my - (sy - hh)) / (2 * hh);
    const sid = bldSpriteId(b.type, b.state, b.accent);
    if (!bldAlphaAt(sid, u, v)) { loose.push({ b, depth }); continue; }
    cands.push({ b, depth });
  }
  cands.sort((a, b) => b.depth - a.depth);
  if (cands.length) return cands[0].b;
  // 镂空/细长结构（如采集井塔身中心）在包围盒内无实心像素时，退回最近的包围盒命中
  loose.sort((a, b) => b.depth - a.depth);
  return loose.length ? loose[0].b : null;
}"""
    rep(old_fn, PICK_JS.strip() + "\n", "v327-pick-building")

    # ---- 2) BLD_API 透出只读调试入口（不暴露破坏性操作） ----
    rep(
        """  updateTarget: updateTargetReadoutBld,
  screenOf: bldScreenOf, tileToScreen: bldTileToScreen,""",
        """  updateTarget: updateTargetReadoutBld,
  screenOf: bldScreenOf, tileToScreen: bldTileToScreen,
  groundOf: bldPickGround, footprintOf, groundPointClient, solidPointOf, pickDebug: bldPickDebug,""",
        "v327-api")

    # ---- 3) 版本号 3.26.0 → 3.27.0 ----
    n0 = s.count("3.26.0")
    assert n0 >= 8, ("v327-version-count", n0)
    s = s.replace("3.26.0", "3.27.0")
    assert "3.26.0" not in s
    assert "BLD_PICK_CENTER_TOL" in s and "bldPickLoose" in s and "bldPickDebug" in s
    return s


if __name__ == "__main__":
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "tactical_grid_v3.html"
    p.write_text(apply_v327(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("v327 patched", p)
