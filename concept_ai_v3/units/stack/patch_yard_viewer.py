#!/usr/bin/env python3
"""对 articulate.py 生成的 construction_yard_viewer.html 做图层化改造：
  - Explode 改为「按层秩竖直拆层」（LAYER_RANK），各层等距上下展开
  - 图层中文别名 LAYER_LABEL（侧栏显示）
  - 初始缩放放大（640/maxSpan）
用法：python3 patch_yard_viewer.py [html路径]"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
P = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "rigs" / "construction_yard_rig" / "construction_yard_viewer.html"
s = P.read_text(encoding="utf-8")
if "LAYER_RANK" not in s:
    inject = '''const LAYER_RANK = { L1_base: 0, L2_body: 1, L3_roof: 2, L4_tower: 3, L5_boom: 4, L6_details: 5 };
const LAYER_LABEL = {
  L1_base: "L1 · 基座地台",
  L2_body: "L2 · 机库墙体 / 卷帘门 / 翼徽 / 蓝色竖鳍",
  L3_roof: "L3 · 圆拱屋面 + 棱肋 + 通风箱",
  L4_tower: "L4 · 回旋吊机塔 + 配重",
  L5_boom: "L5 · 格构吊臂 + 缆绳 + 抓斗",
  L6_details: "L6 · 细节（油桶 / 货箱 / 灯杆 / 天线）"
};
'''
    s = s.replace("function computePartTransforms(parts, center, expK) {", inject + "function computePartTransforms(parts, center, expK) {", 1)
    old = '''    const ex = (p.mid[0] - rcx) * expK * 0.55;
    const ey = (p.mid[1] - rcy) * expK * 0.55;
    const ez = p.mid[2] * expK * 0.65;'''
    new = '''    const lr = LAYER_RANK[p.name];
    const isLayer = lr !== undefined;
    const ex = isLayer ? 0 : (p.mid[0] - rcx) * expK * 0.55;
    const ey = isLayer ? 0 : (p.mid[1] - rcy) * expK * 0.55;
    const ez = isLayer ? (lr - 2.5) * expK * 11 : p.mid[2] * expK * 0.65;'''
    assert old in s
    s = s.replace(old, new, 1)
    s = s.replace('lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : p.name));',
                  'lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : (LAYER_LABEL[p.name] || p.name)));', 1)
    s = s.replace('<div class="section-label">Articulated Parts</div>',
                  '<div class="section-label">图层 · Layers（复选显隐 · Explode 拆层）</div>', 1)
    s = s.replace('state.scale = clamp(Math.floor(420 / Math.max(32, maxSpan)), 2, 6);',
                  'state.scale = clamp(Math.floor(640 / Math.max(32, maxSpan)), 2, 6);', 1)
    s = s.replace('<title>Sprite Stack — 3D Articulated Rig Viewer</title>',
                  '<title>盟军建造场 · 图层拆解 · ALLIED CONSTRUCTION YARD (6 LAYERS)</title>', 1)
    P.write_text(s, encoding="utf-8")
    print("patched", P, len(s))
else:
    print("already patched")
