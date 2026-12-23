#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TACTICAL GRID v3 // 17 类新建筑元数据（映射表唯一来源）。

type            : 精灵 ID 前缀（JSON / HTML / 动画共用）
size            : 1 → 1×1 占地（逻辑 64×32，atlas 128×64 底菱形）；2 → 2×2（逻辑 128×64，atlas 256×128）
top             : 顶部预留像素（逻辑 1× 坐标；生成器会按需自动补足，绝不裁切）
kind            : 'fusion' → 4 档损坏态 (intact / damaged_l1 / damaged_l2 / damaged)，damageLevels 写入 JSON；
                  'std'    → intact / damaged / intact_red 三态（沿用 buildings_ext 默认状态机）
anim            : 每类动画序列（帧数, fps）；idle/active 循环，action 单次，dmg 循环
"""
TYPES = [
    # ---- 一、基础建筑 ----
    dict(type="mobile_base", name="Mobile Base", nameZh="机动基地", category="command", size=2, top=112, kind="std", short="机动基地",
         desc="六边形可展开平台 + 中央指挥塔 + 折叠建造臂 + 磁悬浮基座；青色指挥灯带 / 大型舱门 / 资源接口 / 无人机停机坪",
         anim=dict(idle=(6, 8), active=(6, 12), action=(8, 9), dmg=(4, 6))),
    dict(type="fusion_ring", name="Fusion Ring Reactor", nameZh="核聚变电站·环", category="power", size=1, top=84, kind="fusion", short="聚变·环",
         desc="1×1 球形托卡马克：白灰球腔 + 环形磁约束线圈 + 散热塔 + 淡蓝热雾；4 档损坏 L0–L3（熄灭的蓝色心脏）",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 5))),
    dict(type="fusion_titan", name="Fusion Titan Reactor", nameZh="核聚变电站·泰坦", category="power", size=2, top=104, kind="fusion", short="聚变·泰坦",
         desc="2×2 大型球形托卡马克：巨型球腔 + 主环 + 两道纵向线圈 + 3 座散热塔 + 冷却管；4 档损坏 L0–L3",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 5))),
    dict(type="comms_station", name="Comms Station", nameZh="通讯站", category="support", size=1, top=92, kind="std", short="通讯站",
         desc="方形基座 + 可旋转大型抛物面雷达碟（深灰碟面、青色发光边缘）+ 小型天线阵 + 信号灯",
         anim=dict(idle=(6, 6), active=(6, 14), action=(8, 9), dmg=(4, 6))),
    dict(type="quantum_center", name="Quantum Relay Center", nameZh="量子超距通信中心", category="support", size=2, top=136, kind="std", short="量子中心",
         desc="实验室化高级雷达：悬浮量子纠缠球 + 三层旋转金属环 + 顶部超距天线阵 + 卫星链路锅；环间蓝紫电弧",
         anim=dict(idle=(6, 7), active=(6, 12), action=(8, 8), dmg=(4, 6))),
    dict(type="resource_plant", name="Resource Processing Plant", nameZh="资源处理厂", category="economy", size=2, top=92, kind="std", short="资源处理",
         desc="高科技精炼厂：大型矿斗 + 倾斜传送带（蓝色扫描光）+ 两个精炼罐 + 粗短排气塔 + 卸矿口 + 资源管道接口",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 6))),
    dict(type="printer_factory", name="3D Laser Printing Factory", nameZh="3D激光打印工厂", category="production", size=2, top=112, kind="std", short="打印工厂",
         desc="开放式龙门架工厂：中央打印头 + 材料卷轴 + 机械臂 + 顶部激光扫描网格 + 半透明外墙内蓝色线框成型",
         anim=dict(idle=(6, 7), active=(6, 12), action=(8, 9), dmg=(4, 6))),
    # ---- 二、防御与支援建筑 ----
    dict(type="laser_tower", name="Type-II Laser Tower", nameZh="II型激光武器", category="defense", size=1, top=104, kind="std", short="激光塔",
         desc="五棱镜塔：厚重底座（大齿轮 + 液压缓冲器）+ 可旋转塔身 + 五个花瓣状激光发射口；聚焦时五束合一",
         anim=dict(idle=(6, 6), active=(6, 12), action=(8, 9), dmg=(4, 6))),
    dict(type="railgun", name="Medium Railgun", nameZh="中程电磁轨道炮", category="defense", size=1, top=104, kind="std", short="轨道炮",
         desc="竖立双轨长炮：两根平行电磁轨 + 炮塔后部电容组与散热片 + 液压支撑；蓄力电弧 / 电容逐格亮起 / 紫色反物质涂层弹",
         anim=dict(idle=(6, 6), active=(6, 12), action=(8, 9), dmg=(4, 6))),
    dict(type="drone_nest", name="Drone Nest", nameZh="无人机巢", category="aviation", size=1, top=92, kind="std", short="无人机巢",
         desc="倒扣蜂巢塔：六边形巢体格栅起降口 + 顶部旋转侦察天线 + 底部弹射轨；五个编号舱口（1 攻击/2 防御/3 后援/4 自爆/5 维修）",
         anim=dict(idle=(6, 7), active=(6, 12), action=(8, 9), dmg=(4, 6))),
    dict(type="repair_dome", name="Nano Repair Bay", nameZh="纳米修复仓", category="support", size=1, top=78, kind="std", short="修复仓",
         desc="白色圆顶医疗舱 + 多节机械维修臂；半透明穹顶内纳米修复液与绿色扫描光（呼吸明暗）+ 顶部修复信标",
         anim=dict(idle=(6, 6), active=(6, 11), action=(8, 8), dmg=(4, 6))),
    dict(type="emp_tower", name="EMP Disruptor", nameZh="电磁干扰仪", category="support", size=1, top=108, kind="std", short="干扰仪",
         desc="高塔 + 多个环形 EMP 线圈 + 中央旋转干扰核心 + 全息投影柱；主动 EMP 电弧与范围波纹、海市蜃楼假建筑投影",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 9), dmg=(4, 6))),
    # ---- 三、科技与战略建筑 ----
    dict(type="containment_ring", name="Containment Ring Field", nameZh="约束环反应场", category="tech", size=2, top=106, kind="std", short="约束环",
         desc="大型粒子对撞环：悬浮真空球 + 多层巨大约束环 + 紫色反物质警示灯 + 隔离沟 / 防爆墙 / 污染标记",
         anim=dict(idle=(6, 8), active=(6, 12), action=(8, 8), dmg=(4, 6))),
    dict(type="skyhook", name="Skyhook Launch Base", nameZh="天钩航天基地", category="tech", size=2, top=196, kind="std", short="天钩基地",
         desc="高塔式磁轨弹射器：细长塔架 + 顶部太空对接环 + 侧面磁悬浮发射轨 + 空投舱挂架；银白塔身 + 青色升降光带",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 6))),
    dict(type="silo", name="Nuclear Silo", nameZh="地基核弹井", category="tech", size=1, top=68, kind="std", short="核弹井",
         desc="混凝土圆堡 + 厚重圆形井盖（黄黑警示纹 + 紫色反物质导弹标记）+ 发射井架 + 警戒塔；开井 → 导弹升起 → 尾焰",
         anim=dict(idle=(6, 6), active=(6, 9), action=(8, 9), dmg=(4, 6))),
    # ---- 四、经济与电力建筑 ----
    dict(type="molecular_cracker", name="Molecular Cracker", nameZh="分子裂解站", category="economy", size=1, top=92, kind="std", short="分子裂解",
         desc="小型化工厂：两个高耸裂解炉（橙色加热缝）+ 球形反应釜 + 斜向输送管 + 废墟入口；反物质催化时炉体泛紫",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 6))),
    dict(type="antimatter_reactor", name="Antimatter Reactor", nameZh="反物质反应堆", category="power", size=2, top=124, kind="std", short="反物质堆",
         desc="悬浮紫白反物质球 + 巨大环形磁约束笼 + 多重隔离环 + 巨型散热塔 + 防爆堤 / 隔离沟 / 紧急停机井",
         anim=dict(idle=(6, 7), active=(6, 11), action=(8, 8), dmg=(4, 6))),
]

TMAP = {t["type"]: t for t in TYPES}
TYPE_ORDER = [t["type"] for t in TYPES]
FUSION_TYPES = [t["type"] for t in TYPES if t["kind"] == "fusion"]
ANIM_SEQS = ("idle", "active", "action", "dmg")