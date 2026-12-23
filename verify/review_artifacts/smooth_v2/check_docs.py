#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立核对 README_v2.md §5 声称的 md5/大小 与磁盘实测；并核对 results json 自述 md5。"""
import os, json, hashlib, re

ROOT = "/home/user/Doubao/chats/38461200079432194/terrain-sprites"
WORK = "/home/user/.doubao/agent_mode/workspace/.sessions/38461200079432194/agents/s_000og3ma9mp/smooth_review"

# README §5 表（文件, 声称大小, 声称 md5）
CLAIMS = [
    ("build/fusion_atlas_v2.png", 159933, "7fe3c2cea7089e7e062819e27fb2a1ed"),
    ("build/fusion_atlas_v2.json", 12542, "635ca0e55541cf926defcb14807aff6c"),
    ("build/fusion_atlas_v2_labeled.png", 189518, "ff9fb7b80a4ee0ab17f3285e7286a038"),
    ("build/fusion_preview_v2_1x.png", 139824, "dec239b5b48467d3c5722f5d9dc410b4"),
    ("build/fusion_preview_v2_2x.png", 179043, "3ea9e0da59d121de0a00548425d3d643"),
    ("build/ply2d_v2/index.json", 1899, "93af3655c52aa7040e74772bf8bc081f"),
    ("build/building_atlas_v2.png", 381047, "5d174278855760af06350f9a7422977c"),
    ("build/building_atlas_v2.json", 36188, "b6747bfba38ba5c5b1e39e79b6d47aa2"),
    ("build/building_atlas_v2_labeled.png", 453734, "8236ebe55d5b50dd7c31baed299e1706"),
    ("build/building_preview_v2_1x.png", 346446, "451135b9a8a91e4b89d526e431930fd5"),
    ("build/building_preview_v2_2x.png", 451827, "b01e2f717b7fed771d14418706b578ea"),
    ("tactical_grid_v2.html", 4074425, "a70cce70b44974704ec387d236eba827"),
    ("tools/smooth_v2.py", 27400, "fc2def1183aa3eb8dc770aa823eabac4"),
    ("tools/gen_fusion_atlas_v2.py", 17034, "86bf5e836719cd9310154a92139a0982"),
    ("tools/gen_building_atlas_v2.py", 10622, "03a6a1ff826e04f3c951180101023ad0"),
    ("tools/build_v2_html.py", 18155, "3b6c070cb3d72ba12ed3cb47b1c30b5a"),
    ("tools/v2_ext.js", 2632, "57924e1e87189b7f02437899382e8146"),
    ("tools/shot_v2.py", 11849, "31649b8df14582dd980c5e09410cdc58"),
    ("tools/make_v2_compare.py", 7750, "6ecfeb16c3c9bf693f2d05316ce6b330"),
    ("tools/make_smooth_candidates.py", 4989, "09cf6435881123217dbae494e8900a6d"),
    ("tools/v2_scene.py", 4398, "c0e57b772e3d903b0b1dd86294cd3f10"),
    ("verify/verify_smooth_v2.py", 75613, "1878e64fcbc09a6ff9f08d9a77c08a4d"),
    ("verify/verify_smooth_v2_results.json", 12851, "0a5865b517fbf59d40acf20e7dc26c9c"),
    ("verify/smooth_v2_diff_stats.json", 6077, "92d9cf38439705e5ea742d847c8145fe"),
    ("verify/cleanroom_smooth_v2.json", 1965, "23cfb8f2e0ad1eb4c92fba797a629da2"),
    ("build/smooth_v2/blind_pick.json", 1081, "aba6fb89a856560592822687fd66d392"),
]

def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()

rows = []
for rel, size_claim, md5_claim in CLAIMS:
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        rows.append({"rel": rel, "issue": "missing"}); continue
    actual_size = os.path.getsize(p)
    actual_md5 = md5(p)
    rows.append({"rel": rel, "size_claim": size_claim, "size_actual": actual_size,
                 "size_ok": actual_size == size_claim,
                 "md5_claim": md5_claim, "md5_actual": actual_md5,
                 "md5_ok": actual_md5 == md5_claim})

bad = [r for r in rows if not r.get("size_ok", True) or not r.get("md5_ok", True)]
out = os.path.join(WORK, "evidence", "doc_check.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
for r in rows:
    flag = "" if (r.get("size_ok") and r.get("md5_ok")) else "  <<< MISMATCH"
    print(f"{r['rel']:42s} size {r.get('size_actual')}/{r.get('size_claim')} md5 {'ok' if r.get('md5_ok') else 'DIFF'}{flag}")
print("\nmismatches:", [r["rel"] for r in bad])
print("evidence:", out)
