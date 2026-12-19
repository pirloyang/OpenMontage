# -*- coding: utf-8 -*-
"""Shoot each card of preview.html for visual QA, report overflow/overlap.

Card count / viewport come from <project>/project.json.
Usage: python tools/shoot_cards.py [--project DIR] [--config project.json]
"""
import argparse
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT = os.path.normpath(os.path.join(HERE, '..'))

MEASURE = r'''
() => {
  const out = {panel: [], titles: [], cards: []};
  document.querySelectorAll('.panel .ln').forEach((el, i) => {
    out.panel.push({i, sw: el.scrollWidth, cw: el.clientWidth, w: Math.round(el.getBoundingClientRect().width)});
  });
  document.querySelectorAll('.t0,.t1,.t2,.t3').forEach((el) => {
    const r = el.getBoundingClientRect();
    out.titles.push({cls: el.className, text: el.textContent, right: Math.round(r.right), sw: el.scrollWidth, cw: el.clientWidth});
  });
  const card = document.querySelector('.card.on');
  if (card) {
    const cb = card.getBoundingClientRect();
    card.querySelectorAll('*').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) return;
      const over = [];
      if (r.right > cb.right + 1) over.push('right+' + Math.round(r.right - cb.right));
      if (r.left < cb.left - 1) over.push('left+' + Math.round(cb.left - r.left));
      if (r.bottom > cb.bottom + 1) over.push('bottom+' + Math.round(r.bottom - cb.bottom));
      if (el.scrollWidth > el.clientWidth + 2) over.push('scroll+' + (el.scrollWidth - el.clientWidth));
      if (over.length) out.cards.push({cls: (el.className && el.className.toString()) || el.tagName, over});
    });
  }
  return out;
}
'''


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
    video = cfg.get('video', {})
    durations = video.get('durations_ms') or []
    width, height = int(video.get('width', 1080)), int(video.get('height', 1920))
    preview = video.get('preview', 'preview.html')
    html_path = preview if os.path.isabs(preview) else os.path.join(root, preview)
    out_dir = os.path.join(root, cfg.get('qa', {}).get('out_dir', 'assets'))
    os.makedirs(out_dir, exist_ok=True)
    n = cfg.get('qa', {}).get('cards') or len(durations)

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        p = b.new_page(viewport={'width': width, 'height': height}, device_scale_factor=1)
        p.goto('file:///' + html_path.replace('\\', '/') + '?capture=1')
        p.wait_for_load_state('load')
        p.wait_for_timeout(1500)
        if not n:
            n = p.evaluate("() => document.querySelectorAll('.card').length")
        for i in range(int(n)):
            p.evaluate('([i,p,t]) => window.__cap(i,p,t)', [i, 1.0, 2200])
            p.wait_for_function('(i) => window.__vidReady(i)', arg=i, timeout=5000, polling=10)
            p.wait_for_timeout(150)
            m = p.evaluate(MEASURE)
            if i == 0:
                print('PANEL:', m['panel'])
                print('TITLES:', m['titles'])
            seen, uniq = set(), []
            for c in m['cards']:
                k = (c['cls'], tuple(c['over']))
                if k not in seen:
                    seen.add(k)
                    uniq.append(c)
            print('qa_%d' % i, 'OVERFLOW:', uniq)
            p.locator('#board').screenshot(path=os.path.join(out_dir, 'qa_%d.png' % i))
        b.close()
    print('cards shot: %d -> %s' % (int(n), out_dir))


if __name__ == '__main__':
    main()
