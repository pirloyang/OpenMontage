# -*- coding: utf-8 -*-
"""Sync cover variants from the main 3:4 cover using project.json config.

Usage: python tools/make_variants.py [--project DIR] [--config project.json]
"""
import argparse
import json
import os
import shutil

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT = os.path.normpath(os.path.join(HERE, '..'))
DEFAULT_VARIANTS = [
    {'file': 'cover_3x4_latest.png', 'mode': 'copy'},
    {'file': 'cover_3x4_mobile.jpg', 'mode': 'resize', 'width': 1080, 'height': 1440, 'quality': 92},
]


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
    main_name = cover.get('output', 'cover_3x4.png')
    main_path = main_name if os.path.isabs(main_name) else os.path.join(root, main_name)
    base = None
    for v in cover.get('variants', DEFAULT_VARIANTS):
        name = v.get('file')
        if not name:
            continue
        dst = name if os.path.isabs(name) else os.path.join(root, name)
        if v.get('mode', 'copy') == 'copy':
            shutil.copyfile(main_path, dst)
            continue
        if base is None:
            base = Image.open(main_path).convert('RGB')
        w, h = v.get('width', 1080), v.get('height', 1440)
        im = base if base.size == (w, h) else base.resize((w, h), Image.LANCZOS)
        im.save(dst, quality=int(v.get('quality', 92)))
    print('variants synced')


if __name__ == '__main__':
    main()
