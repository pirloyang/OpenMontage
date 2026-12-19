# -*- coding: utf-8 -*-
"""Extract frame sequences and still crops using project.json [media] config.

Usage:
  python tools/make_frames.py [--project DIR] [--config project.json]
  python tools/make_frames.py --only v0,v1
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT = os.path.normpath(os.path.join(HERE, '..'))
DEFAULT_MEDIA = {
    'raw_dir': 'assets/raw/vid',
    'vid_dir': 'assets/vid',
    'assets_dir': 'assets',
}


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        sys.stderr.write(r.stderr.decode('utf-8', 'replace'))
        raise SystemExit('ffmpeg failed: ' + ' '.join(cmd[:8]))


def ffmpeg_exe():
    return shutil.which('ffmpeg') or 'ffmpeg'


def resolve(root, p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(root, p))


def seq(src, start, n, fps, w, h, out_id, vid_dir):
    outdir = os.path.join(vid_dir, out_id)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    vf = 'fps=%s,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d' % (fps, w, h, w, h)
    pattern = os.path.join(outdir, 'tmp_%04d.jpg')
    run([ffmpeg_exe(), '-y', '-v', 'error', '-ss', str(start), '-i', src,
         '-frames:v', str(n), '-vf', vf, '-q:v', '2', pattern])
    files = sorted(glob.glob(os.path.join(outdir, 'tmp_*.jpg')))
    if len(files) != n:
        print('WARN %s expected %d got %d' % (out_id, n, len(files)))
    for k, f in enumerate(files, 1):
        os.replace(f, os.path.join(outdir, 'f%04d.jpg' % k))
    print(out_id, len(files), 'frames')
    return len(files)


def hook_seq(clips, n_each, fps, w, h, out_id, vid_dir, raw_dir):
    outdir = os.path.join(vid_dir, out_id)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    tmp = tempfile.mkdtemp(prefix='hook_')
    vf = 'fps=%s,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d' % (fps, w, h, w, h)
    idx = 0
    for ci, clip in enumerate(clips):
        src = resolve(raw_dir, clip[0])
        start = clip[1]
        pat = os.path.join(tmp, 'c%d_%%04d.jpg' % ci)
        run([ffmpeg_exe(), '-y', '-v', 'error', '-ss', str(start), '-i', src,
             '-frames:v', str(n_each), '-vf', vf, '-q:v', '2', pat])
        for f in sorted(glob.glob(os.path.join(tmp, 'c%d_*.jpg' % ci))):
            idx += 1
            os.replace(f, os.path.join(outdir, 'f%04d.jpg' % idx))
    shutil.rmtree(tmp, ignore_errors=True)
    print(out_id, idx, 'frames')
    return idx


def still(src, t, w, h, out_name, focus, assets_dir):
    os.makedirs(assets_dir, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix='_still_')
    tmp = os.path.join(tmpdir, 'still.png')
    run([ffmpeg_exe(), '-y', '-v', 'error', '-ss', str(t), '-i', src, '-frames:v', '1', tmp])
    im = Image.open(tmp).convert('RGB')
    W, H = im.size
    target = w / float(h)
    if W / float(H) > target:
        nw = int(round(H * target))
        x0 = (W - nw) // 2
        im = im.crop((x0, 0, x0 + nw, H))
    else:
        nh = int(round(W / target))
        y0 = int(round((H - nh) * focus))
        y0 = max(0, min(H - nh, y0))
        im = im.crop((0, y0, W, y0 + nh))
    im = im.resize((w, h), Image.LANCZOS)
    out = os.path.join(assets_dir, out_name)
    im.save(out, quality=93)
    shutil.rmtree(tmpdir, ignore_errors=True)
    print('still', out_name, im.size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project', default=DEFAULT_PROJECT)
    ap.add_argument('--config', default='project.json')
    ap.add_argument('--only', default='', help='comma separated sequence/still ids')
    args = ap.parse_args()
    root = os.path.abspath(args.project)
    cfg_path = args.config if os.path.isabs(args.config) else os.path.join(root, args.config)
    with open(cfg_path, encoding='utf-8') as f:
        cfg = json.load(f)
    media = dict(DEFAULT_MEDIA)
    media.update(cfg.get('media', {}))
    raw_dir = resolve(root, media['raw_dir'])
    vid_dir = resolve(root, media['vid_dir'])
    assets_dir = resolve(root, media['assets_dir'])
    os.makedirs(vid_dir, exist_ok=True)
    os.makedirs(assets_dir, exist_ok=True)
    only = set(x.strip() for x in args.only.split(',') if x.strip())

    for s in media.get('hooks', []):
        if only and s['out'] not in only:
            continue
        hook_seq(s['clips'], s.get('frames_each', 13), s.get('fps', 15),
                 s.get('w', 952), s.get('h', 430), s['out'], vid_dir, raw_dir)

    for s in media.get('sequences', []):
        if only and s['out'] not in only:
            continue
        src = resolve(raw_dir, s['src'])
        seq(src, s.get('start', 0), s.get('frames', 40), s.get('fps', 10),
            s.get('w', 470), s.get('h', 264), s['out'], vid_dir)

    for s in media.get('stills', []):
        out_name = s['out']
        if only and out_name not in only:
            continue
        src = resolve(raw_dir, s['src'])
        still(src, s.get('t', 0), s.get('w', 952), s.get('h', 330),
              out_name, s.get('focus', 0.5), assets_dir)


if __name__ == '__main__':
    main()
