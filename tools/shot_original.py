#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截取原版 tactical_grid_original.html 作为对照（输出 shots/original.png）。"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "tactical_grid_original.html")
CHROME = "/usr/local/bin/chromium"
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "shots", "original.png")
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 1280, 'height': 760})
    msgs = []
    pg.on('console', lambda m: msgs.append(m.type + ': ' + m.text[:200]))
    pg.on('pageerror', lambda e: msgs.append('PAGEERROR: ' + str(e)[:300]))
    pg.goto('file://' + HTML)
    time.sleep(4)
    pg.screenshot(path=out)
    print('\n'.join(msgs[:20]))
    b.close()