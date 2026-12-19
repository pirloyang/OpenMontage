# -*- coding: utf-8 -*-
"""Instantiate a new WeChat Channels news-video project from this scaffold.

Usage:
    python new_project.py <target_dir> [--name my-video] [--force]

Copies the generic pipeline scripts, reference layout templates and a
project.json config; the episode still needs its own copy, assets and layout edits.
"""
import argparse
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--name', default=None)
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    target = os.path.abspath(args.target)
    os.makedirs(os.path.join(target, 'tools'), exist_ok=True)
    os.makedirs(os.path.join(target, 'assets', 'raw', 'vid'), exist_ok=True)
    os.makedirs(os.path.join(target, 'assets', 'vid'), exist_ok=True)

    def copy(src, dst):
        if os.path.exists(dst) and not args.force:
            print('skip (exists): %s' % dst)
            return
        shutil.copyfile(src, dst)
        print('copy: %s' % dst)

    copy(os.path.join(HERE, 'render.py'), os.path.join(target, 'render.py'))
    for name in sorted(os.listdir(os.path.join(HERE, 'tools'))):
        if name.endswith('.py'):
            copy(os.path.join(HERE, 'tools', name), os.path.join(target, 'tools', name))
    copy(os.path.join(HERE, 'templates', 'preview.html'), os.path.join(target, 'preview.html'))
    copy(os.path.join(HERE, 'templates', 'cover.html'), os.path.join(target, 'tools', 'cover.html'))

    cfg_dst = os.path.join(target, 'project.json')
    if os.path.exists(cfg_dst) and not args.force:
        print('skip (exists): %s' % cfg_dst)
    else:
        with open(os.path.join(HERE, 'project.example.json'), encoding='utf-8') as f:
            cfg = json.load(f)
        if args.name:
            cfg['project'] = args.name
        with open(cfg_dst, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        print('write: %s' % cfg_dst)

    print('\nnext: edit project.json (durations/videos/bgm/source_patterns/media),')
    print('      replace reference copy + layout in preview.html / tools/cover.html,')
    print('      then run: make_frames.py -> shoot_cards.py -> render.py ->')
    print('      shoot_cover.py -> make_variants.py -> lint_publish.py')


if __name__ == '__main__':
    main()
