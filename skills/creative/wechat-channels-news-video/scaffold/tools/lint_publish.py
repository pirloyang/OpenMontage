# -*- coding: utf-8 -*-
"""Generic pre-publish cleanliness lint for WeChat Channels news videos.

Reads <project>/project.json (lint / cover sections).
Usage: python tools/lint_publish.py [--project DIR] [--config project.json]
Exit code 0 = pass (warnings allowed), 1 = blocking issues.
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT = os.path.normpath(os.path.join(HERE, '..'))

ERROR_WORDS = [
    '官方录屏', '官方产品录屏', '官方图片', '本片观察', '本片认为',
    '设计稿', '占位', '待定', 'TODO', '痛点', '解法', '编排层', '开发者入口',
    '取代', '失业', '变天', '截至目前',
]
WARN_WORDS = ['口径']


def visible_text(html):
    s = re.sub(r'<!--.*?-->', ' ', html, flags=re.S)
    s = re.sub(r'<style[^>]*>.*?</style>', ' ', s, flags=re.S | re.I)
    s = re.sub(r'<script[^>]*>.*?</script>', ' ', s, flags=re.S | re.I)
    alts = re.findall(r'alt="([^"]*)"', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return s + ' ' + ' '.join(alts)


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
    lint = cfg.get('lint', {})
    errors, warns = [], []

    error_words = list(ERROR_WORDS) + list(lint.get('error_words_extra', []))
    warn_words = lint.get('warn_words', WARN_WORDS)
    src_word = lint.get('source_label', '素材来源')
    patterns = lint.get('source_patterns', [])
    allowed_src = None
    if patterns:
        allowed_src = re.compile(re.escape(src_word) + r'[：:]\s*(' + '|'.join(patterns) + r')')

    def check_text(label, text):
        for w in error_words:
            if w in text:
                errors.append('[%s] 出现内部/过程词「%s」' % (label, w))
        for w in warn_words:
            if w in text:
                warns.append('[%s] 出现统计术语「%s」（确认观众需要再保留）' % (label, w))
        if allowed_src is not None and src_word in text:
            for m in re.finditer(src_word, text):
                tail = text[m.start():m.start() + 80]
                if not allowed_src.match(tail):
                    errors.append('[%s] 「%s」标注格式不在白名单：%s' % (label, src_word, tail[:40]))

    # 1) HTML layout/cover sources
    html_files = lint.get('html_files', ['preview.html', 'tools/cover.html'])
    for rel in html_files:
        p = os.path.join(root, rel)
        if os.path.exists(p):
            with io.open(p, encoding='utf-8') as f:
                check_text(rel, visible_text(f.read()))
        else:
            errors.append('缺少文件：%s' % rel)

    # 2) publish.json visible fields
    p = os.path.join(root, lint.get('publish', 'publish.json'))
    if os.path.exists(p):
        with io.open(p, encoding='utf-8') as f:
            pub = json.load(f)
        fields = [('title', pub.get('title', '')), ('description', pub.get('description', '')),
                  ('pinned_comment', pub.get('pinned_comment', ''))]
        fields += [('short_titles[%d]' % i, t) for i, t in enumerate(pub.get('short_titles', []))]
        for label, text in fields:
            check_text('publish.json:' + label, text)
        max_st = int(lint.get('short_title_max', 16))
        for i, t in enumerate(pub.get('short_titles', [])):
            core = t.replace('（推荐）', '')
            if len(core) > max_st:
                warns.append('short_titles[%d] 超过 %d 字（%d 字）：%s' % (i, max_st, len(core), core))
        desc_len = len(pub.get('description', ''))
        max_desc = int(lint.get('description_max', 500))
        if desc_len > max_desc:
            warns.append('description 偏长（%d 字，建议 ≤%d）' % (desc_len, max_desc))
    else:
        errors.append('缺少 publish.json')

    # 3) cover variants consistency
    cover = cfg.get('cover', {})
    cover_main = cover.get('output', 'cover_3x4.png')
    main_png = os.path.join(root, cover_main)
    variants = cover.get('variants', [])
    try:
        from PIL import Image, ImageChops
        if not os.path.exists(main_png):
            errors.append('缺少 %s' % cover_main)
        else:
            base = Image.open(main_png).convert('RGB')
            for v in variants:
                name = v.get('file')
                if not name:
                    continue
                fp = os.path.join(root, name)
                if not os.path.exists(fp):
                    errors.append('缺少 %s' % name)
                    continue
                if v.get('mode', 'copy') == 'copy':
                    if open(main_png, 'rb').read() != open(fp, 'rb').read():
                        errors.append('%s 与 %s 不一致（旧版未同步）' % (name, cover_main))
                    continue
                w, h = v.get('width', 1080), v.get('height', 1440)
                img = Image.open(fp).convert('RGB')
                if img.size != (w, h):
                    errors.append('%s 尺寸不是 %d×%d：%s' % (name, w, h, img.size))
                    continue
                expected = base.resize((w, h), Image.LANCZOS)
                if ImageChops.difference(img, expected).getbbox() is not None:
                    stat = ImageChops.difference(img, expected).convert('L')
                    hist = stat.histogram()
                    total = sum(hist)
                    avg = sum(i * c for i, c in enumerate(hist)) / total if total else 0
                    if avg > 6:
                        errors.append('%s 与主封面内容不一致（疑似旧版，平均差 %.1f）' % (name, avg))
    except Exception as e:
        errors.append('封面一致性检查失败：%s' % e)

    for w in warns:
        print('WARN ', w)
    for e in errors:
        print('ERROR', e)
    if errors:
        print('\n结果：未通过（%d 个阻断项，%d 个警告）' % (len(errors), len(warns)))
        sys.exit(1)
    print('\n结果：通过（0 个阻断项，%d 个警告）' % len(warns))


if __name__ == '__main__':
    main()
