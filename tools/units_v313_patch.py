# -*- coding: utf-8 -*-
"""v3.13 补丁：第 9 台载具 K-90「雷枷」电磁线圈巨炮（key = coilgun）接入 3D 打印厂打印线。

叠在 `apply_v312` 之后（`tools/build_units_game.py` 第 26 步）。
ROSTER / 载具页签卡片 / 图集 / 打印耗时 / HP 全部来自
`concept_ai_v3/units/stack/render_unit_game_sprites.py` 的 `ROSTER` → `build/units_game/unit_meta.json`
→ `window.__UNIT_META__` 自动注入（9 台），JS 侧没有写死的载具名单，所以本补丁只做 3 件事：

  1) 载具页签默认说明里的静态文案「8 台已设计载具」→「9 台已设计载具」
     （动态文案本来就是 `${ROSTER.length} 台已设计载具`，会自动变 9）
  2) 版本号 3.12.0 → 3.13.0（标题 / 品牌副标 / 面板 v 标 / UNITS_API.version / U.version / window.__UNITS.version）
  3) 兜底断言：注入的 __UNIT_META__ 里确有 coilgun，且 time=12.0 / hp=850 / 卡在 ROSTER 末尾，图集矩形在图集内
"""


def apply_v313(s):
    # ---- 1) 载具页签静态说明 8 → 9 台 ----
    n8 = s.count("8 台已设计载具")
    assert n8 == 1, ("v313-desc-count", n8)
    s = s.replace("8 台已设计载具", "9 台已设计载具")

    # ---- 2) 版本号 3.12.0 → 3.13.0 ----
    n0 = s.count("3.12.0")
    assert n0 >= 8, ("v313-version-count", n0)
    s = s.replace("3.12.0", "3.13.0")
    assert s.count("UNITS v3.13.0") >= 5, "v313 title version not applied"
    assert "version: '3.13.0', types: BLD_META.types" in s, "v313 UNITS_API version not applied"
    assert "U.version = '3.13.0';" in s and "window.__UNITS.version = '3.13.0'" in s, "v313 window.__UNITS.version not applied"
    assert "3.12.0" not in s, "v313 left 3.12.0 behind"

    # ---- 3) 兜底断言：coilgun 已在注入的元数据里（ROSTER 末尾，第 9 台） ----
    assert '"key": "coilgun"' in s, "v313 coilgun meta missing"
    i = s.find('"key": "coilgun"')
    blk = s[i - 10:i + 1400]
    assert '"short": "雷枷"' in blk and '"time": 12.0' in blk and '"hp": 850' in blk, blk[:300]
    assert '"en": "K-90 THUNDERLOCK"' in blk and '"name": "K-90「雷枷」电磁线圈巨炮"' in blk, blk[:200]
    # coilgun 是 ROSTER 最后一台（其后不再出现别的 "key":）
    tail = s[i:]
    assert tail.count('"key": "') == 1, "v313 coilgun is not the last roster entry"
    # 图集矩形不越界（atlas 宽 2048）
    import re
    m = re.search(r'"key": "coilgun".*?"atlasRect": \[\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\]', s, re.S)
    assert m, "v313 coilgun atlasRect missing"
    rx, ry, rw, rh = (int(x) for x in m.groups())
    am = re.search(r'"atlas": \{\s*"image": "unit_atlas\.png",\s*"width": (\d+),\s*"height": (\d+)', s)
    assert am, "v313 atlas meta missing"
    aw, ah = int(am.group(1)), int(am.group(2))
    assert 0 <= rx and rx + rw <= aw and 0 <= ry and ry + rh <= ah, ("v313 coilgun atlas out of bounds", (rx, ry, rw, rh), (aw, ah))
    assert '"S": 0.66' in s, "v313 sprite scale changed (expect 0.66)"
    return s