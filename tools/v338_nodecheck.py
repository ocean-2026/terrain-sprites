#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.38.0 内联脚本语法检查：抽取全部内联 <script>（plain 与 module 分开；importmap JSON 不参与），
逐个 `node --check`，记录 rc。用法：python3 tools/v338_nodecheck.py"""
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tactical_grid_v3.html"

s = HTML.read_text(encoding="utf-8")
# 匹配 <script ...> ... </script>（非贪婪）
blocks = re.findall(r"<script([^>]*)>(.*?)</script>", s, flags=re.S)
plain, module = [], []
for attrs, body in blocks:
    if "importmap" in attrs:
        continue  # JSON，不参与 JS 语法检查
    if "module" in attrs:
        module.append(body)
    else:
        plain.append(body)

print(f"plain scripts: {len(plain)}  module scripts: {len(module)}")

rc_all = 0
with tempfile.TemporaryDirectory() as td:
    for idx, body in enumerate(plain):
        f = Path(td) / f"plain_{idx}.js"
        f.write_text(body, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        print(f"[plain {idx}] rc={r.returncode}")
        if r.returncode != 0:
            print(r.stderr[:800])
            rc_all = r.returncode
    for idx, body in enumerate(module):
        f = Path(td) / f"module_{idx}.mjs"
        f.write_text(body, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        print(f"[module {idx}] rc={r.returncode}")
        if r.returncode != 0:
            print(r.stderr[:800])
            rc_all = r.returncode

print("NODE CHECK RC =", rc_all)
raise SystemExit(rc_all)
