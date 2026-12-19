# -*- coding: utf-8 -*-
"""Render the 3:4 cover from tools/cover.html using config in project.json.

Usage: python tools/shoot_cover.py [--project DIR] [--config project.json]
"""
import argparse
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT = os.path.normpath(os.path.join(HERE, '..'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project', default=DEFAULT_PROJECT)
    ap.add_argument('--config', default='project.json')
    args = ap.parse_args()
    root = os.path.abspath(args.project)
    cfg_path = args.config if os.path.isabs(args.config) else os.path.join(root, args.config)
    cfg = {}
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding='utf-8') as f:
            cfg = json.load(f)
    cover = cfg.get('cover', {})
    html = cover.get('html', 'tools/cover.html')
    html_path = html if os.path.isabs(html) else os.path.join(root, html)
    out = cover.get('output', 'cover_3x4.png')
    out_path = out if os.path.isabs(out) else os.path.join(root, out)
    vw, vh = cover.get('viewport', [1080, 1440])
    scale = cover.get('scale', 2)
    selector = cover.get('selector', '#cover')
    wait_ms = cover.get('wait_ms', 1200)

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        p = b.new_page(viewport={'width': int(vw), 'height': int(vh)}, device_scale_factor=scale)
        p.goto('file:///' + html_path.replace('\\', '/'))
        p.wait_for_load_state('load')
        p.wait_for_timeout(wait_ms)
        p.locator(selector).screenshot(path=out_path)
        print('out:', out_path)
        b.close()


if __name__ == '__main__':
    main()
