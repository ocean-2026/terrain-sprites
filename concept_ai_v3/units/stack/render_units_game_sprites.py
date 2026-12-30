#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""游戏内建筑 / 折叠集装箱 精灵渲染 + 图集打包（TACTICAL GRID v3.2 · UNITS）。

契约（与 tactical_grid_original / v3 完全一致）：
  isometric-2:1 · yaw 45° · pitch 30° · 1 格 = 128×64 atlas px 底菱形；anchor = 底菱形中心
  4×4 → 画布宽 512 · S=2.78 · HALF_H=128；2×2 → 画布宽 256 · S=256/(96√2)=1.8856 · HALF_H=64
每类 6 变体：intact{,_red,_placeholder} + damaged{,_red,_placeholder}（damaged = 去饱和压暗 + 焦斑 + 余烬）。
「集装箱」= 折叠体（fold_unfold.FoldRenderer t=0）：建筑各层部件折叠收缩后的紧凑体，
   与展开动画第 0 帧逐像素一致（游戏内放置后自动接展开动画，无跳变）。
输出：
  concept_ai_v3/units/sprites/game_units/<type>_<variant>.png （30 张）
  build/units_game/building_atlas.png + building_meta.json
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import unit_render as UR  # noqa: E402
import fold_unfold as FU  # noqa: E402

UNITS = HERE.parent
PROJ = UNITS.parent.parent          # terrain-sprites/
RIGS = UNITS / "rigs"
OUT_SPR = UNITS / "sprites" / "game_units"
OUT_BUILD = PROJ / "build" / "units_game"
OUT_SPR.mkdir(parents=True, exist_ok=True)
OUT_BUILD.mkdir(parents=True, exist_ok=True)

YAW, PITCH = 45.0, 30.0
S2 = 256.0 / (96.0 * math.sqrt(2.0))
TEAM = {
    "blue": None,
    "red": [((47, 143, 216), (216, 74, 58)), ((74, 168, 236), (240, 112, 94)), ((32, 99, 158), (156, 47, 36))],
    "placeholder": [((47, 143, 216), (230, 234, 236)), ((74, 168, 236), (238, 241, 242)), ((32, 99, 158), (208, 214, 218))],
}
VARIANTS = ["blue", "red", "placeholder"]

# 类型表：kind=rig（静态建筑，整座 rig 渲染）/ kind=fold（折叠集装箱，FoldRenderer t=0）
ASSETS = [
    dict(type="construction_yard", kind="fold", target="yard", cells=4, sprite_t=39.0,
         name="Construction Yard", nameZh="盟军建造场", short="建造场", category="command", kindTag="std",
         tags=["command", "ally", "4x4", "yard-v2"],
         desc="RA2 盟军建造场（基地）：大跨度圆拱机库 + 卷帘大门 + 翼徽 + 回旋吊机塔 / 格构吊臂 + 方形混凝土基座，占地 4×4 格；"
              "折叠态 = 各层部件收缩成的紧凑折叠体（30×54×20 vox，比运输车还小）。"),
    dict(type="printer_factory", kind="rig", rig="war_factory_rig", cells=4, depth=3,
         name="3D Printing Factory", nameZh="3D打印厂", short="打印工厂", category="production", kindTag="std",
         tags=["production", "printer", "4x3", "rig-v3.36"],
         desc="全封闭盟军风格战车工厂（4 长 × 3 宽，近立方体）：钢灰钢板外墙 + 阵营蓝腰线 + 高位高窗带 + 可开合平屋顶 + 正面卷帘大门；"
              "装配期外墙封闭，完工开门、车辆由大门开出到前坪。"),
    dict(type="vehicle_factory", kind="rig", rig="vehicle_factory_rig", cells=2,
         name="Vehicle Assembly Plant", nameZh="载具装配厂", short="装配厂", category="production", kindTag="std",
         tags=["production", "vehicle-factory", "2x2", "rig-v1"],
         desc="盟军载具装配厂：拱顶厂房 + 卷帘出车大门 + 顶部行车吊机 + 装配轨道，2×2 格；下线 / 卷出动画见载具装配厂动画页。"),
    # ---- v3.7 全新三座能源建筑（2026-12-24，全新 rig，不复用旧聚变/反物质资产）----
    dict(type="fusion_plant", kind="rig", rig="fusion_plant_rig", cells=2, S=1.39,
         name="Nuclear Fusion Power Plant", nameZh="核聚变发电站", short="聚变电站", category="power", kindTag="std",
         tags=["power", "fusion", "2x2", "rig-v3.7"],
         desc="核聚变发电站（2×2，v3.11 起由 4×4 改为 2×2）：环形托架 + D 截面真空室（一侧剖开展示等离子体环带）+ 8 组 D 形超导线圈 + 中央低温恒温柱与检修平台 + 3 组散热翅片塔 + 双曲线冷却塔 + 变压器列 / 铜母线桥 / 低温冷却液罐；裙边与环壳腰部留阵营蓝带（red/placeholder 变体自动换色）。"),
    dict(type="confinement_ring", kind="rig", rig="confinement_ring_rig", cells=2,
         name="Confinement Ring Device", nameZh="约束环装置", short="约束环", category="power", kindTag="std",
         tags=["power", "confinement", "2x2", "rig-v3.7"],
         desc="约束环装置（2×2）：四根立柱托起环形真空室（铜绕组 + 青色状态条）+ 中央约束磁通芯与上下磁镜极靴 + 顶部信标 + 液氦杜瓦罐 ×2 + 低温管路 / 控制柜；立柱腰环与底裙蓝带为阵营色位。"),
    dict(type="antimatter_plant", kind="rig", rig="antimatter_plant_rig", cells=4,
         name="Antimatter Power Plant", nameZh="反物质发电站", short="反物质站", category="power", kindTag="std",
         tags=["power", "antimatter", "4x4", "rig-v3.7"],
         desc="反物质发电站（4×4）：六边形钨黑屏蔽墙（压顶石 + 扶壁 + 冷紫腰线）围合大厅，中央下沉彭宁阱（同心电极环 ×3 + 悬浮的品红反物质芯，极小克制），墙顶 6 组六边形超导线圈环 + 环向冷却主管，四角放电针角塔，厅内 6 根电容柱；裙边 / 墙腰 / 角塔 / 电容蓝带为阵营色位。"),
    # ---- v3.9：运输车（单位，由 3D 打印厂逐层打印下线；1×1 占地 · 专用画幅 = 体素紧包围盒）----
    dict(type="transport", kind="unit", rig="vehicle_unit_rig", cells=1, unitS=1.55, unitPad=8, kindTag="unit",
         name="Transport Truck", nameZh="运输车", short="运输车", category="vehicle",
         tags=["vehicle", "unit", "truck", "printer-made", "1x1"],
         desc="运输车（六轮重型卡车，由 3D 激光打印厂逐层打印下线）：1×1 占位、可点选，蓝色装甲驾驶室 + 载货平板 + 青色灯带。"),
    dict(type="yard_container", kind="fold", target="yard", cells=4, foldOf="construction_yard",
         name="Yard Fold-Out Bundle", nameZh="建造场·折叠集装箱", short="建造场箱", category="command", kindTag="container",
         tags=["container", "fold-out", "4x4", "unfold"],
         desc="「集装箱」只是叫法：实为整座盟军建造场各层部件折叠收缩后的紧凑体（30×54×20 vox）。放置后自动展开："
              "底座铺开溶解为混凝土基座 → 墙体 / 塔架自地底升起 → 屋顶 / 吊臂 / 细部充气展开。"),
    dict(type="printer_container", kind="fold", target="printer", cells=4, depth=3, foldOf="printer_factory",
         name="Printer Fold-Out Bundle", nameZh="打印厂·折叠集装箱", short="打印厂箱", category="production", kindTag="container",
         tags=["container", "fold-out", "4x3", "unfold"],
         desc="「集装箱」只是叫法：实为整座全封闭战车工厂（4×3）各层部件折叠收缩后的紧凑体。放置后自动展开："
              "基座铺开 → 墙体自地底升起 → 卷帘大门上滑 → 平屋顶翻合 → 细部铺开。"),
    # ---- v3.8：三座能源建筑的折叠集装箱（同一 rig 各层部件折叠收缩后的紧凑体，底 30×54 · 高 18~21 vox）----
    dict(type="fusion_container", kind="fold", target="fusion", cells=2, foldOf="fusion_plant",
         name="Fusion Plant Fold-Out Bundle", nameZh="核聚变站·折叠集装箱", short="聚变站箱", category="power", kindTag="container",
         tags=["container", "fold-out", "2x2", "unfold"],
         desc="核聚变发电站·折叠集装箱：各层部件（基座 / 真空室 / 冷却塔 / 恒温柱 / 线圈 / 变压器）折叠收缩后的紧凑体（底 30×54 · 高 20 vox，比运输车小）。放置后选中按 D 展开：基座铺开 → 真空室 / 冷却塔 / 恒温柱自地底升起 → 8 组线圈绕铰链翻到位 → 细部铺开。"),
    dict(type="ring_container", kind="fold", target="ring", cells=2, foldOf="confinement_ring",
         name="Confinement Ring Fold-Out Bundle", nameZh="约束环·折叠集装箱", short="约束环箱", category="power", kindTag="container",
         tags=["container", "fold-out", "2x2", "unfold"],
         desc="约束环装置·折叠集装箱：基座 / 四柱 / 磁通芯 / 约束环 / 杜瓦罐折叠收缩后的紧凑体（底 30×54 · 高 18 vox）。放置后选中按 D 展开：四柱与磁通芯自地底升起 → 约束环绕铰链翻到位 → 细部铺开。"),
    dict(type="antimatter_container", kind="fold", target="antimatter", cells=4, foldOf="antimatter_plant",
         name="Antimatter Plant Fold-Out Bundle", nameZh="反物质站·折叠集装箱", short="反物质箱", category="power", kindTag="container",
         tags=["container", "fold-out", "4x4", "unfold"],
         desc="反物质发电站·折叠集装箱：六边形屏蔽墙 / 角塔 / 彭宁阱 / 线圈 / 电容折叠收缩后的紧凑体（底 30×54 · 高 20 vox，比运输车小）。放置后选中按 D 展开：基座铺开 → 屏蔽墙 / 角塔 / 彭宁阱自地底升起 → 线圈环绕铰链翻到位 → 细部铺开。"),
    # ---- v3.14：防御建筑「电磁线圈巨炮」（2×2 · 线圈 / 轨道攻城炮）----
    dict(type="coilcannon", kind="rig", rig="coilcannon_rig", cells=2, topPad=6.0, wpx=472,
         name="Coil Cannon Emplacement", nameZh="电磁线圈巨炮", short="线圈巨炮", category="defense", kindTag="std",
         tags=["defense", "coilcannon", "2x2", "rig-v3.19"],
         desc="电磁线圈巨炮（2×2 防御建筑，v3.19 红警2法国巨炮式 · 放平长炮）：十字四足基座 + 齿圈回转炮塔 + 方形装甲大炮塔（rrect 72×72、顶甲板、装甲缝/铆钉/阵营蓝腰带、耳轴两侧扇形护甲 mantlet fan、后坐凹槽）+ 218 体素细长一体身管（x124..342，≈基座直径 2.84 倍；炮尾 r11 从炮塔后方穿出、穿颚滑筒 r10.5、复进套筒 r12、中段 r7.2、前段 r3.8、制退器 r6.2，线圈箍中段 3 + 前段 4 青/紫交替）+ 两根液压俯仰缸（黄环 / 镀铬活塞杆）+ 基座四向电容储能舱 + 控制柜 / 电枢弹箱。L2_mount 可 360° 回转（齿圈 z=12）、L3_coilgun 可俯仰 −14°..+32°（静置 22° → 俯角 10°..仰角 36°）。画幅 472×202（仍 2×2 占地 cells=2）。超远程、慢射速、高单发伤害的固定攻城炮。"),
    dict(type="coilcannon_container", kind="fold", target="coilcannon", cells=2, foldOf="coilcannon",
         name="Coil Cannon Fold-Out Bundle", nameZh="电磁线圈巨炮·折叠集装箱", short="线圈巨炮箱", category="defense", kindTag="container",
         tags=["container", "fold-out", "2x2", "unfold", "defense"],
         desc="电磁线圈巨炮·折叠集装箱：基座 / 方形装甲炮塔 / 细长线圈炮身 / 电容储能舱 / 细部折叠收缩后的紧凑体（底 44×52 · 高 20 vox，105×70 px）。放置后选中按 D 展开：基座铺开 → 炮塔与电容储能舱自地底升起 → 炮身与细部铺开。"),
    # ---- v3.21：两座 1×1 防御建筑（无折叠集装箱，直接建造 + 生长式落地动画）----
    dict(type="laser_tower", kind="rig", rig="laser_tower_rig", cells=1, topPad=6.0,
         name="Laser Defense Tower", nameZh="激光塔", short="激光塔", category="defense", kindTag="std",
         tags=["defense", "laser-tower", "1x1", "rig-v3.21"],
         desc="激光塔（1×1 防御建筑，v3.21 红警光棱塔式）：圆形混凝土基座 + 高耸装甲塔身（腰环 / 识别条为阵营色位）+ 齿圈回转炮塔（L3 yaw ±180°）+ 俯仰发射器（L4 pitch −10°..+32°，静置 18°）+ 青色能量透镜 / 电容储能细部。定点近程 / 中程光棱防御塔。防御类：无折叠集装箱，直接建造，落地后从一点生长成型。"),
    dict(type="prism_tower", kind="rig", rig="prism_tower_rig", cells=1, topPad=6.0,
         name="Prism Relay Tower", nameZh="棱镜塔", short="棱镜塔", category="defense", kindTag="std",
         tags=["defense", "prism-relay", "1x1", "rig-v3.21"],
         desc="棱镜塔（1×1 静态中继防御塔，v3.21）：加高装甲柱座 + 鞍座集光环 + 阶梯立方结晶簇（基座 8×8 → 主立方 6×6 → 顶冠 4×4，两侧 3×3 小立方）+ 后侧受光透镜；接收上游激光塔光束并中继放大。L3/L4 均为静态件，无回转 / 俯仰。防御类：无折叠集装箱，直接建造，落地后从一点生长成型。"),
]

# 旧 meta（v3.1）里 construction_yard / printer_factory 的 theory 文本可复用；新条目手写
THEORY = {
    "construction_yard": {
        "zh": "盟军建造场",
        "basis": "大跨度圆拱机库（拱形受力屋面 + 卷帘大门 + 翼徽）+ 回旋吊机塔 / 格构吊臂 + 方形混凝土基座；折叠时各层（基座 / 车库体 / 拱顶 / 塔架 / 吊臂 / 细部）逐层压缩叠放成 30×54×20 vox 的紧凑折叠体，展开即折叠逆过程。",
    },
    "printer_factory": {
        "zh": "3D打印厂（全封闭战车工厂）",
        "basis": "4 长 × 3 宽近立方体全封闭厂房：钢灰钢板外墙 + 阵营蓝腰线 + 高位青色高窗带 + 可开合平屋顶（天窗 + 滤风筒 + 空调箱）+ 正面拱形卷帘大门；装配期外墙封闭，完工开门、车辆由大门开出到前坪。",
    },
    "vehicle_factory": {
        "zh": "载具装配厂",
        "basis": "拱顶厂房 + 卷帘出车大门 + 顶部行车吊机 + 装配轨道，2×2 格；用于载具下线 / 卷出。",
    },
    "fusion_plant": {
        "zh": "核聚变发电站",
        "basis": "托卡马克式环形真空室（D 截面环壳 + 等离子体环带 + 8 组 D 形超导线圈）+ 中央低温恒温柱 + 散热翅片塔 / 冷却塔 + 变压器与母线；4×4 格。",
    },
    "confinement_ring": {
        "zh": "约束环装置",
        "basis": "四柱托举的环形约束室 + 中央磁通芯 / 上下磁镜极靴 + 液氦杜瓦罐与低温管路；2×2 格。",
    },
    "antimatter_plant": {
        "zh": "反物质发电站",
        "basis": "六边形屏蔽墙围合彭宁阱（同心电极环 + 悬浮反物质芯），墙顶超导线圈环、四角放电针角塔、厅内电容柱；4×4 格。",
    },
    "fusion_container": {
        "zh": "聚变站 · 折叠集装箱",
        "basis": "并非箱体：是核聚变发电站 6 层部件折叠收缩后的紧凑体（底 30×54 · 高 20 vox）。展开 = 折叠逆过程（纯部件运动）。",
    },
    "ring_container": {
        "zh": "约束环 · 折叠集装箱",
        "basis": "并非箱体：是约束环装置 5 层部件折叠收缩后的紧凑体（底 30×54 · 高 18 vox）。展开 = 折叠逆过程（纯部件运动）。",
    },
    "antimatter_container": {
        "zh": "反物质站 · 折叠集装箱",
        "basis": "并非箱体：是反物质发电站 6 层部件折叠收缩后的紧凑体（底 30×54 · 高 20 vox）。展开 = 折叠逆过程（纯部件运动）。",
    },
    "yard_container": {
        "zh": "建造场 · 折叠集装箱",
        "basis": "并非箱体：是建造场各层部件折叠收缩后的紧凑体（基座垫底、车库体 / 拱顶 / 塔架 / 吊臂 / 细部逐层叠放，总高 20 vox）。放置后自动展开 → 盟军建造场。",
    },
    "printer_container": {
        "zh": "打印厂 · 折叠集装箱",
        "basis": "并非箱体：是打印厂各层部件折叠收缩后的紧凑体（底板垫底、框架 / 玻璃 / 龙门 / 横梁 / 内构逐层叠放，总高 20 vox）。放置后自动展开 → 3D 打印厂。",
    },
    "coilcannon": {
        "zh": "电磁线圈巨炮",
        "basis": "多级同轴感应线圈加速（线圈炮）：炮尾脉冲耦合块（Marx / PFN 脉冲形成网络）→ 复进套筒 → 10 级驱动线圈（外护环 + 青/紫发光衬环 + 铜绕组 + 钢卡箍）→ 炮口聚能环 → 四叉放电爪；车尾 3 联横置超级电容罐 + 汇流母线（脉冲功率源）+ 液压驻锄；2×2 格。",
    },
    "coilcannon_container": {
        "zh": "线圈巨炮 · 折叠集装箱",
        "basis": "并非箱体：是电磁线圈巨炮 5 层部件（基座 / 回转炮座 / 线圈炮身 / 脉冲电源舱 / 细部）折叠收缩后的紧凑体（底 30×54 · 高 18 vox）。展开 = 折叠逆过程（纯部件运动）。",
    },
    "laser_tower": {
        "zh": "激光塔",
        "basis": "定向能量束（激光）：基座电容储能舱 → 塔身冷却管路 / 识别条 → 齿圈回转炮塔 → 俯仰发射器聚光透镜（青色能量流）；1×1 格。",
    },
    "prism_tower": {
        "zh": "棱镜塔",
        "basis": "立方结晶阵列光中继：鞍座集光环 → 阶梯立方晶簇（主立方折射 / 放大）→ 顶冠耦合；后侧受光透镜接收上游光束并中继；1×1 格，静态无关节。",
    },
}


TEAM_SRC = [(47, 143, 216), (74, 168, 236), (32, 99, 158)]     # BL / BL_L / BL_D（与 team_color.CODES 同序）
_LUM = np.array([0.299, 0.587, 0.114], np.float32)


def recolor_rig(ld, mapping):
    """按 rig 自带的 team 掩码换阵营色（保留明暗：按亮度比例缩放目标色）。
    旧 rig 没有 team strip 时退回精确 RGB 相等（兼容）。"""
    if not mapping:
        return ld
    dsts = [m[1] for m in mapping]
    for v in ld["vols"].values():
        team = v.get("team")
        if team is not None and team.any():
            for code, (src, dst) in enumerate(zip(TEAM_SRC, dsts), 1):
                m = team == code
                if not m.any():
                    continue
                s_ = np.asarray(src, np.float32); d_ = np.asarray(dst, np.float32)
                t = (v["rgb"][m].astype(np.float32) @ _LUM) / float(s_ @ _LUM)
                v["rgb"][m] = np.clip(d_[None, :] * t[:, None], 0, 255).astype(np.uint8)
        else:
            rgb = v["rgb"]
            for src, dst in mapping:
                m = (rgb[..., 0] == src[0]) & (rgb[..., 1] == src[1]) & (rgb[..., 2] == src[2])
                rgb[m] = dst
    return ld


def rig_layout(rig_name, S, cells, depth=None, top_pad=1.5, w_px=None):
    """自然取景窗（体素级包围盒，与 fold_unfold.game_fit 同一公式）：返回 fit,w,h,anchor_x,anchor_y。
    cells=宽（x 格），depth=深（y 格，默认=cells）。top_pad：顶部留白 px。"""
    depth = cells if depth is None else depth
    ld = UR.load_rig(RIGS / rig_name / "rig.json")
    mnx, mxx, mny, mxy = FU.voxel_extent(ld)
    cx, cy = float(ld["center"][0]), float(ld["center"][1])
    w = int(w_px) if w_px else 128 * cells
    half_h = 32 * depth
    a_w0 = (cx - cy) / math.sqrt(2.0)
    a_wy = ((cx + cy) / math.sqrt(2.0)) * 0.5
    fit = (a_w0 - w * 0.5 / S, a_w0 + w * 0.5 / S, mny - top_pad / S, a_wy + half_h / S)
    w_ = int(math.ceil((fit[1] - fit[0]) * S))
    h_ = int(math.ceil((fit[3] - fit[2]) * S))
    ax = int(round(S * (a_w0 - fit[0])))
    ay = int(round(S * (a_wy - fit[2])))
    return fit, w_, h_, ax, ay


def render_rig(rig_name, variant, S, cells, fit):
    ld = recolor_rig(UR.load_rig(RIGS / rig_name / "rig.json"), TEAM[variant])
    # v3.8 修复：UR.render_scene 对 rig 用「世界坐标 = 画布坐标 − center」渲染，而 rig_layout / game_fit 给出的 fit 与
    # 锚点都是**画布坐标**（FoldRenderer 的 make_item 也按画布坐标摆位）→ 不归零 center 时静态精灵整体上移
    # (cx+cy)/√2*0.5*S 像素（4×4 约 132px：底边跑到锚点之上、顶部被裁、与占地菱形/选中框错位）。
    # 把 center 置零 → 渲染与 fit 同处画布坐标系；归零后末帧折叠画面与静态精灵逐像素一致（render_unfold_game_frames 的断言）。
    ld["center"] = np.zeros(3, dtype=np.float64)
    buf, _ = UR.render_scene([{"loaded": ld, "pos": (0.0, 0.0, 0.0)}], YAW, PITCH, S, pad=0, fit=fit, outline=True)
    return buf


def unit_layout(rig_name, S, pad):
    """单位精灵取景窗：紧包围盒 + pad（画布坐标 = rig 画布坐标；原点在 rig 中心的地面投影）。"""
    ld = UR.load_rig(RIGS / rig_name / "rig.json")
    cx, cy = float(ld["center"][0]), float(ld["center"][1])      # 占地中心（画布坐标）
    ld["center"] = np.zeros(3, dtype=np.float64)
    mnx, mxx, mny, mxy = UR.camera_extent([{"loaded": ld}], YAW, PITCH)
    w_ = int(math.ceil((mxx - mnx) * S)) + 2 * pad
    h_ = int(math.ceil((mxy - mny) * S)) + 2 * pad
    fit = (mnx, mxx, mny, mxy)          # render_scene 在 fit 两侧各加 pad
    # 锚点 = 占地中心 (cx,cy,0) 的投影（yaw45/pitch30）
    ax = pad + S * ((cx - cy) / math.sqrt(2.0) - mnx)
    ay = pad + S * ((cx + cy) / math.sqrt(2.0) * 0.5 - mny)
    return fit, w_, h_, ax, ay


def render_unit(rig_name, variant, S, pad, fit):
    ld = recolor_rig(UR.load_rig(RIGS / rig_name / "rig.json"), TEAM[variant])
    ld["center"] = np.zeros(3, dtype=np.float64)
    buf, _ = UR.render_scene([{"loaded": ld, "pos": (0.0, 0.0, 0.0)}], YAW, PITCH, S, pad=pad, fit=fit, outline=True)
    return buf


def render_fold(target, variant, t=0.0):
    fit, S, w, h, ax, ay = FU.game_fit(target)
    R = FU.FoldRenderer(target, N=FU.SCHED_LEN, yaw=YAW, pitch=PITCH, fit=fit, S=S, pad=0, outline=True,
                        recolor=TEAM[variant])
    buf, _ = R.render(t)
    assert buf.shape[1] == w, (buf.shape, w)
    if buf.shape[0] != h:
        out = np.zeros((h, w, 4), np.uint8)
        n = min(h, buf.shape[0])
        out[:n] = buf[:n]
        buf = out
    return buf, (fit, S, w, h, ax, ay)


def make_damaged(buf):
    """受损态：去饱和 + 压暗 + 焦黑烟斑 + 少量余烬（确定性）。"""
    rng = np.random.default_rng(7)
    img = buf.astype(np.float32).copy()
    a = img[..., 3] > 24
    rgb = img[..., :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    rgb = lum[..., None] * 0.42 + rgb * 0.58 * 0.70
    H, W = a.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for (px, py, r, k) in [(W * 0.42, H * 0.62, 0.09 * W, 0.62), (W * 0.62, H * 0.70, 0.07 * W, 0.55),
                           (W * 0.30, H * 0.52, 0.06 * W, 0.45)]:
        d = np.sqrt((xx - px) ** 2 + ((yy - py) * 1.25) ** 2) / max(6.0, r)
        blot = np.clip(1.0 - d, 0, 1) ** 1.4 * k
        rgb = rgb * (1 - blot[..., None]) + np.array([18, 16, 15], np.float32) * blot[..., None]
    for _ in range(26):
        y0 = rng.integers(int(H * 0.42), int(H * 0.80)); x0 = rng.integers(int(W * 0.2), int(W * 0.8))
        if 0 <= y0 < H and 0 <= x0 < W and a[y0, x0]:
            r = int(rng.integers(1, 3))
            rgb[max(0, y0 - r):y0 + r, max(0, x0 - r):x0 + r] = np.array([255, 150, 40], np.float32)
    out = buf.copy()
    out[..., :3] = np.rint(np.clip(rgb, 0, 255)).astype(np.uint8)
    return out


def sprite_entry(a, variant, buf, anchor, atlas_rect, state):
    H, W = buf.shape[:2]
    a_ = buf[..., 3] > 24
    ys = np.nonzero(a_.any(axis=1))[0]; xs = np.nonzero(a_.any(axis=0))[0]
    top_y = int(ys.min()) if len(ys) else 0
    topPx = int(anchor[1] - top_y)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    cell = a["cells"]
    depth = int(a.get("depth", cell))
    fp_w, fp_h = 128 * cell, 64 * depth
    sk = "intact_placeholder" if variant == "placeholder" else ("intact_red" if variant == "red" else "intact")
    if state == "damaged":
        sk = "damaged_placeholder" if variant == "placeholder" else ("damaged_red" if variant == "red" else "damaged")
    return {
        "id": f"{a['type']}_{sk}", "type": a["type"], "name": a["name"], "nameZh": a["nameZh"],
        "category": a["category"], "size": [cell, depth], "state": state, "stateKey": sk,
        "accent": variant, "variant": variant,
        "tags": a["tags"] + [state, f"{variant}-variant", f"{variant}-accent"],
        "atlasRect": [int(atlas_rect[0]), int(atlas_rect[1]), int(W), int(H)],
        "anchor": [int(anchor[0]), int(anchor[1])],
        "footprint": {"cols": cell, "rows": depth, "w": fp_w, "h": fp_h,
                      "top": [fp_w // 2, int(anchor[1]) - fp_h // 2], "right": [fp_w, int(anchor[1])],
                      "bottom": [fp_w // 2, int(anchor[1]) + fp_h // 2], "left": [0, int(anchor[1])],
                      "center": [fp_w // 2, int(anchor[1])]},
        "topPx": topPx, "height": round(topPx / 2.0, 1), "worldHeight": round(topPx * 0.01104854, 3),
        "localBBox": bbox, "teamColorKey": "#e6eaec",
    }


def pack_shelf(items, max_w=4096, pad=4):
    """货架装箱：按高度降序逐行摆放。items = [(id, buf)] → [(id, buf, [x,y])], (W,H)。"""
    order = sorted(range(len(items)), key=lambda i: (-items[i][1].shape[0], -items[i][1].shape[1], items[i][0]))
    pos = {}
    x = pad; y = pad; row_h = 0
    for i in order:
        _, buf = items[i]
        h, w = buf.shape[:2]
        if x + w + pad > max_w:
            x = pad; y += row_h + pad; row_h = 0
        pos[i] = (x, y)
        x += w + pad
        row_h = max(row_h, h)
    total_h = y + row_h + pad
    W = max(pos[i][0] + items[i][1].shape[1] + pad for i in range(len(items)))
    W = min(max_w, max(W, 2048 if W > 1024 else W))
    atlas = np.zeros((total_h, W, 4), np.uint8)
    for i, (sid, buf) in enumerate(items):
        px, py = pos[i]
        atlas[py:py + buf.shape[0], px:px + buf.shape[1]] = buf
    return atlas, pos


def main():
    # 预取旧 meta 的 theory 兜底文本（若无则用内置）
    sprites = []
    types = []
    items = []      # (sprite_id, buf, anchor, state, asset_idx)

    for ai, a in enumerate(ASSETS):
        cell = a["cells"]
        depth = int(a.get("depth", cell))
        if a["kind"] == "fold":
            fit, S, w, h, ax, ay = FU.game_fit(a["target"])
        elif a["kind"] == "unit":
            S = float(a.get("unitS", 2.78))
            fit, w, h, ax, ay = unit_layout(a["rig"], S, int(a.get("unitPad", 10)))
        else:
            S = float(a.get("S", 2.78 if cell == 4 else S2))
            fit, w, h, ax, ay = rig_layout(a["rig"], S, cell, depth, float(a.get("topPad", 1.5)), a.get("wpx"))
            assert w == int(a.get("wpx") or 128 * cell), (a["type"], w)
        print(a["type"], "canvas", w, "x", h, "anchor", (ax, ay), flush=True)
        bufs = {}
        for v in VARIANTS:
            if a["kind"] == "fold":
                buf, _ = render_fold(a["target"], v, a.get("sprite_t", 0.0))
            elif a["kind"] == "unit":
                buf = render_unit(a["rig"], v, S, int(a.get("unitPad", 10)), fit)
            else:
                buf = render_rig(a["rig"], v, S, cell, fit)
            assert buf.shape[:2] == (h, w), (a["type"], v, buf.shape, (h, w))
            bufs[v] = buf
            Image.fromarray(buf, "RGBA").save(OUT_SPR / f"{a['type']}_{'intact_' + v if v != 'blue' else 'intact'}.png")
            key = "intact" if v == "blue" else f"intact_{v}"
            items.append((f"{a['type']}_{key}", buf, (ax, ay), "intact", ai))
        for v in VARIANTS:
            d = make_damaged(bufs[v])
            Image.fromarray(d, "RGBA").save(OUT_SPR / f"{a['type']}_{'damaged_' + v if v != 'blue' else 'damaged'}.png")
            key = "damaged" if v == "blue" else f"damaged_{v}"
            items.append((f"{a['type']}_{key}", d, (ax, ay), "damaged", ai))

    atlas, pos = pack_shelf([(it[0], it[1]) for it in items])
    AH, AW = atlas.shape[:2]
    print("atlas", AW, "x", AH, flush=True)
    Image.fromarray(atlas, "RGBA").save(OUT_BUILD / "building_atlas.png")

    sp_meta = []
    for i, (sid, buf, anchor, state, ai) in enumerate(items):
        a = ASSETS[ai]
        x, y = pos[i]
        sp_meta.append(sprite_entry(a, sid.rsplit("_", 1)[-1] if False else (
            "blue" if not (sid.endswith("_red") or sid.endswith("_placeholder")) else ("red" if sid.endswith("_red") else "placeholder")),
            buf, anchor, (x, y, buf.shape[1], buf.shape[0]), state))
    # 修正 id 以 sprite_entry 内规则为准
    for e in sp_meta:
        pass
    for i, (sid, buf, anchor, state, ai) in enumerate(items):
        sp_meta[i]["id"] = sid

    for ai, a in enumerate(ASSETS):
        keys = {}
        for state in ("intact", "damaged"):
            for v in VARIANTS:
                sk = state if v == "blue" else f"{state}_{v}"
                keys[sk] = f"{a['type']}_{sk}"
        t = {"type": a["type"], "name": a["name"], "nameZh": a["nameZh"], "short": a["short"],
             "category": a["category"], "size": [a["cells"], int(a.get("depth", a["cells"]))], "kind": a["kindTag"],
             "tags": a["tags"], "desc": a["desc"], "theory": THEORY.get(a["type"]),
             "teamColorKey": "#e6eaec", "sprites": keys}
        if a.get("foldOf"):
            t["unfoldTo"] = a["foldOf"]
            t["unfoldSeq"] = "unfold"
        types.append(t)

    # 旧 meta 的 projection / teamColor 直接复用
    old = None
    for cand in (PROJ / "_v3meta" / "building_meta_v3_yard.json", Path("/tmp/v3ref/building_meta_v3_yard.json")):
        if cand.exists():
            old = json.loads(cand.read_text(encoding="utf-8")); break
    proj = old["projection"] if old else {
        "type": "isometric-2:1", "pitchDeg": 30, "yawDeg": 45, "ppu": 73.2, "logicalCell": [64, 32],
        "atlasScale": 2, "atlasCell": [128, 64], "terrainAnchorLiftPx": 224, "worldPerAtlasPx": 0.01104854,
    }
    meta = {
        "version": "3.2.0", "name": "TACTICAL GRID // UNITS v3.2", "roster": "units",
        "smooth": {"level": "light"},
        "atlas": {"image": "building_atlas.png", "width": AW, "height": AH, "scale": 2, "packing": "shelf",
                  "padPx": 4, "spriteCount": len(sp_meta), "typeCount": len(types),
                  "blueSprites": len(types) * 2, "redSprites": len(types) * 2, "placeholderSprites": len(types) * 2},
        "projection": proj,
        "types": types, "sprites": sp_meta,
    }
    (OUT_BUILD / "building_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print("types", len(types), "sprites", len(sp_meta), "->", OUT_BUILD)


if __name__ == "__main__":
    main()