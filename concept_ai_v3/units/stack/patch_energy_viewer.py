#!/usr/bin/env python3
"""把 articulate.py 生成的能源建筑查看器改造成「图层化」版本（同 patch_yard_viewer.py 的做法）：
  - Explode 改为按层秩竖直拆层
  - 侧栏显示中文图层名
  - 初始缩放放大（640/maxSpan）
用法：python3 patch_energy_viewer.py fusion|ring|antimatter
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RIGS = HERE.parent / "rigs"

CFG = {
    "fusion": dict(
        html=RIGS / "fusion_plant_rig" / "fusion_plant_viewer.html",
        title="核聚变发电站 · 分层拆解 · FUSION POWER PLANT (6 LAYERS)",
        layers=[
            ("L1_base", "L1 · 基座地台（混凝土板 / 蓝裙边 / 青引导线 / 警示条）"),
            ("L2_vessel", "L2 · 真空室（D 截面环壳 + 1/4 剖开 + 等离子体环带）"),
            ("L3_coils", "L3 · 8 组 D 形环向场线圈抱箍 + 磁体夹座"),
            ("L4_core", "L4 · 中央低温恒温器立柱 + 检修平台环 + 宝顶灯"),
            ("L5_cooling", "L5 · 散热翅片塔 ×3 + 双曲线冷却塔 ×2（蒸汽）"),
            ("L6_details", "L6 · 变压器列 ×3 + 铜母线桥 + 控制柜 + 低温罐 + 灯杆"),
        ],
    ),
    "ring": dict(
        html=RIGS / "confinement_ring_rig" / "confinement_ring_viewer.html",
        title="约束环装置 · 分层拆解 · CONFINEMENT RING (5 LAYERS)",
        layers=[
            ("L1_base", "L1 · 圆形刻度地台 + 低温管路"),
            ("L2_pillars", "L2 · 4 根低温杜瓦立柱 + 冷头"),
            ("L3_ring", "L3 · 分段超导磁体环 + 冷却管 + 引线盒"),
            ("L4_core", "L4 · 上下磁镜极靴 + 约束磁通芯"),
            ("L5_details", "L5 · 液氦杜瓦罐 ×2 + 控制柜 + 警示柱"),
        ],
    ),
    "antimatter": dict(
        html=RIGS / "antimatter_plant_rig" / "antimatter_plant_viewer.html",
        title="反物质发电站 · 分层拆解 · ANTIMATTER POWER PLANT (6 LAYERS)",
        layers=[
            ("L1_base", "L1 · 黑色装甲基座 + 磁悬浮轨道环 + 品红引导线"),
            ("L2_shield", "L2 · 六边形屏蔽墙 + 压顶石"),
            ("L3_coils", "L3 · 墙顶超导线圈环 ×6 + 冷却管"),
            ("L4_trap", "L4 · 彭宁阱电极环 + 悬停反物质芯"),
            ("L5_towers", "L5 · 角塔 ×4（排气 + 放电针）"),
            ("L6_details", "L6 · 电容组 / 储能环 + 铜排 + 控制柜"),
        ],
    ),
}


def main():
    key = sys.argv[1]
    c = CFG[key]
    P = c["html"]
    s = P.read_text(encoding="utf-8")
    if "LAYER_RANK" in s:
        print("already patched"); return
    names = [n for n, _ in c["layers"]]
    rank = ", ".join(f"{n}: {i}" for i, n in enumerate(names))
    labels = ",\n  ".join(f'{n}: "{lbl}"' for n, lbl in c["layers"])
    mid = (len(names) - 1) / 2.0
    inject = f'''const LAYER_RANK = {{ {rank} }};
const LAYER_LABEL = {{
  {labels}
}};
'''
    assert "function computePartTransforms(parts, center, expK) {" in s
    s = s.replace("function computePartTransforms(parts, center, expK) {", inject + "function computePartTransforms(parts, center, expK) {", 1)
    old = '''    const ex = (p.mid[0] - rcx) * expK * 0.55;
    const ey = (p.mid[1] - rcy) * expK * 0.55;
    const ez = p.mid[2] * expK * 0.65;'''
    new = f'''    const lr = LAYER_RANK[p.name];
    const isLayer = lr !== undefined;
    const ex = isLayer ? 0 : (p.mid[0] - rcx) * expK * 0.55;
    const ey = isLayer ? 0 : (p.mid[1] - rcy) * expK * 0.55;
    const ez = isLayer ? (lr - {mid}) * expK * 12 : p.mid[2] * expK * 0.65;'''
    assert old in s
    s = s.replace(old, new, 1)
    assert 'lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : p.name));' in s
    s = s.replace('lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : p.name));',
                  'lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : (LAYER_LABEL[p.name] || p.name)));', 1)
    s = s.replace('<div class="section-label">Articulated Parts</div>',
                  '<div class="section-label">图层 · Layers（复选显隐 · Explode 拆层）</div>', 1)
    old_sc = 'state.scale = clamp(Math.floor(420 / Math.max(32, maxSpan)), 2, 6);'
    if old_sc in s:
        s = s.replace(old_sc, 'state.scale = clamp(Math.floor(540 / Math.max(32, maxSpan)), 2, 7);', 1)
    old_t = '<title>Sprite Stack — 3D Articulated Rig Viewer</title>'
    if old_t in s:
        s = s.replace(old_t, f'<title>{c["title"]}</title>', 1)
    P.write_text(s, encoding="utf-8")
    print("patched", P, len(s))


if __name__ == "__main__":
    main()