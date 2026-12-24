#!/usr/bin/env python3
"""把 articulate.py 生成的 rig viewer 改成「图层拆解」版（通用，按预设）：
  - Explode 按层秩竖直等距拆层（LAYER_RANK）
  - 侧栏中文图层名（LAYER_LABEL）
  - 初始缩放放大（640/maxSpan）
用法：python3 patch_layer_viewer.py <html路径> <yard|printer>"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = {
    "yard": {
        "rank": "const LAYER_RANK = { L1_base: 0, L2_body: 1, L3_roof: 2, L4_tower: 3, L5_boom: 4, L6_details: 5 };",
        "label": '''const LAYER_LABEL = {
  L1_base: "L1 · 基座地台",
  L2_body: "L2 · 机库墙体 / 卷帘门 / 翼徽 / 蓝色竖鳍",
  L3_roof: "L3 · 圆拱屋面 + 棱肋 + 通风箱",
  L4_tower: "L4 · 回旋吊机塔 + 配重",
  L5_boom: "L5 · 格构吊臂 + 缆绳 + 抓斗",
  L6_details: "L6 · 细节（油桶 / 货箱 / 灯杆 / 天线）"
};''',
        "title": "盟军建造场 · 图层拆解 · ALLIED CONSTRUCTION YARD (6 LAYERS)",
        "scale_px": 640,
    },
    "vf": {
        "rank": "const LAYER_RANK = { L1_base: 0, L2_walls: 1, L3_roof: 2, L4_door: 3, L5_crane: 4, L6_details: 5 };",
        "label": '''const LAYER_LABEL = {
  L1_base: "L1 · 基座地台（混凝土板 / 拼缝 / 蓝裙边 / 行车引导线 / 警示条 / 柱脚墩）",
  L2_walls: "L2 · 三面厂房墙 + 角楼 + 门楣横梁 + 门导轨",
  L3_roof: "L3 · 平屋顶（女儿墙 / 蓝檐带 / 天窗 / 通风筒 / 空调箱 / 航标灯 / 天线）",
  L4_door: "L4 · 正面卷帘门（钢帘 ×10 + 警示底缘 + 卷轴箱）",
  L5_crane: "L5 · 室内天车（行车轨 ×2 + 工字主梁 + 小车 + 吊索吊钩）",
  L6_details: "L6 · 装配台 / 焊装机械臂 ×2 / 轮胎架 / 工具柜 / 控制台"
};''',
        "title": "载具装配厂 · 车厂 · 图层拆解 · VEHICLE ASSEMBLY PLANT (6 LAYERS)",
        "scale_px": 520,
    },
    "printer": {
        "rank": "const LAYER_RANK = { L1_base: 0, L2_frame: 1, L3_glass: 2, L4_gantry: 3, L5_bridge: 4, L6_details: 5 };",
        "label": '''const LAYER_LABEL = {
  L1_base: "L1 · 基座地台（混凝土板 / 拼缝 / 蓝裙边 / 警示条 / 柱脚墩）",
  L2_frame: "L2 · 四角格构立柱（弦杆 + 交叉斜撑 + 柱箍）",
  L3_glass: "L3 · 后侧玻璃幕墙（恒温罩 + 高光 + 竖框）",
  L4_gantry: "L4 · 顶部桁架梁框 + 青色激光扫描网格",
  L5_bridge: "L5 · 中置横梁 + 滑座 + 悬吊打印头",
  L6_details: "L6 · 材料卷轴 ×5 / 机械臂 ×3 / 控制台"
};''',
        "title": "3D激光打印工厂 · 图层拆解 · 3D LASER PRINTING FACTORY (6 LAYERS)",
        "scale_px": 480,
    },
    "yard_container": {
        "rank": "const LAYER_RANK = { base: 0, lock0: 1, lock1: 1, lock2: 1, lock3: 1, wall_l: 2, wall_r: 2, wall_f: 2, wall_b: 2, lid_l: 3, lid_r: 3 };",
        "label": '''const LAYER_LABEL = {
  base: "0 · 底架（滑橇 / 底板引导圈 / 底角件 / 铰链座）",
  lock0: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock1: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock2: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock3: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  wall_l: "2 · 左长边壁（瓦楞 + 白蓝双翼 + 盾徽 · 轴 y −90°）",
  wall_r: "2 · 右长边壁（瓦楞 + 白蓝双翼 + 盾徽 · 轴 y +90°）",
  wall_f: "2 · 前端壁（锁杆 ×4 / 把手 / 警示带 · 轴 x +90°）",
  wall_b: "2 · 后端壁（百叶 ×2 / 警示带 · 轴 x −90°）",
  lid_l: "3 · 左顶盖（parent=wall_l · 再折 +100°）",
  lid_r: "3 · 右顶盖（parent=wall_r · 再折 −100°）"
};''',
        "title": "盟军建造场 · 折叠集装箱（展开前）· ALLIED FOLD-OUT CONTAINER",
        "scale_px": 600,
    },
    "printer_container": {
        "rank": "const LAYER_RANK = { base: 0, lock0: 1, lock1: 1, lock2: 1, lock3: 1, wall_l: 2, wall_r: 2, wall_f: 2, wall_b: 2, lid_l: 3, lid_r: 3 };",
        "label": '''const LAYER_LABEL = {
  base: "0 · 底架（滑橇 / 底板引导圈 / 底角件 / 铰链座）",
  lock0: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock1: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock2: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  lock3: "1 · 角部扭转锁（轴 z · 0→75° 解锁）",
  wall_l: "2 · 左长边壁（瓦楞 + 青色虚线光带 + 蓝白铭牌 · 轴 y −90°）",
  wall_r: "2 · 右长边壁（瓦楞 + 青色虚线光带 + 蓝白铭牌 · 轴 y +90°）",
  wall_f: "2 · 前端壁（锁杆 ×4 / 把手 / 警示带 · 轴 x +90°）",
  wall_b: "2 · 后端壁（百叶 ×2 / 警示带 · 轴 x −90°）",
  lid_l: "3 · 左顶盖（青色激光格 / 琥珀打印床圈 · parent=wall_l）",
  lid_r: "3 · 右顶盖（青色激光格 / 琥珀打印床圈 · parent=wall_r）"
};''',
        "title": "3D 打印厂 · 折叠集装箱（展开前）· FAB-PRINT FOLD-OUT CONTAINER",
        "scale_px": 600,
    },
}

if __name__ == "__main__":
    P = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "rigs" / "printer_factory_rig" / "printer_factory_viewer.html"
    preset = sys.argv[2] if len(sys.argv) > 2 else ("yard" if "construction_yard" in P.name else "printer")
    cfg = PRESETS[preset]
    s = P.read_text(encoding="utf-8")
    if "LAYER_RANK" in s:
        print("already patched"); sys.exit(0)
    inject = cfg["rank"] + "\n" + cfg["label"] + "\n"
    s = s.replace("function computePartTransforms(parts, center, expK) {", inject + "function computePartTransforms(parts, center, expK) {", 1)
    old = '''    const ex = (p.mid[0] - rcx) * expK * 0.55;
    const ey = (p.mid[1] - rcy) * expK * 0.55;
    const ez = p.mid[2] * expK * 0.65;'''
    new = '''    const lr = LAYER_RANK[p.name];
    const isLayer = lr !== undefined;
    const ex = isLayer ? 0 : (p.mid[0] - rcx) * expK * 0.55;
    const ey = isLayer ? 0 : (p.mid[1] - rcy) * expK * 0.55;
    const ez = isLayer ? (lr - 2.5) * expK * 11 : p.mid[2] * expK * 0.65;'''
    assert old in s, "explode block not found"
    s = s.replace(old, new, 1)
    s = s.replace('lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : p.name));',
                  'lbl.append(chk, document.createTextNode(dep > 0 ? `↳ ${p.name}` : (LAYER_LABEL[p.name] || p.name)));', 1)
    s = s.replace('<div class="section-label">Articulated Parts</div>',
                  '<div class="section-label">图层 · Layers（复选显隐 · Explode 拆层）</div>', 1)
    s = s.replace('state.scale = clamp(Math.floor(420 / Math.max(32, maxSpan)), 2, 6);',
                  f'state.scale = clamp(Math.floor({cfg["scale_px"]} / Math.max(32, maxSpan)), 2, 6);', 1)
    s = s.replace('<title>Sprite Stack — 3D Articulated Rig Viewer</title>', f'<title>{cfg["title"]}</title>', 1)
    P.write_text(s, encoding="utf-8")
    print("patched", P, len(s))