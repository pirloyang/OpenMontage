# -*- coding: utf-8 -*-
"""Generic WYSIWYG renderer for WeChat Channels news videos.

Reads <project>/project.json; preview.html stays the layout/copy source of truth.

Usage:
    python render.py [--project DIR] [--config project.json] [--out out.mp4]
"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

DEFAULTS = {
    'fps': 30,
    'entry_ms': 300,
    'preview': 'preview.html',
    'output': 'out.mp4',
    'width': 1080,
    'height': 1920,
    'fade_out_s': 1,
    'crf': 18,
    'preset': 'medium',
    'audio_bitrate': '128k',
}


def load_config(project, config_path):
    path = config_path if os.path.isabs(config_path) else os.path.join(project, config_path)
    with open(path, encoding='utf-8') as f:
        cfg = json.load(f)
    video = cfg.get('video', {})
    for k, v in DEFAULTS.items():
        video.setdefault(k, v)
    durations = video.get('durations_ms') or video.get('dur_ms')
    if not durations:
        raise SystemExit('project.json: missing video.durations_ms')
    video['durations_ms'] = durations
    video['video_cards'] = sorted(set(video.get('video_cards', [])))
    cfg['video'] = video
    return cfg


def resolve(project, p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(project, p))


def frame_state(f, fps, durations, entry_ms, video_cards):
    t = f * 1000.0 / fps
    start = 0
    for i, d in enumerate(durations):
        if t < start + d or i == len(durations) - 1:
            lt = t - start
            if i in video_cards:
                return i, 1.0, lt
            x = max(0.0, min(1.0, lt / float(entry_ms or 1)))
            return i, 1.0 - (1.0 - x) ** 3, lt
        start += d
    return len(durations) - 1, 1.0, 0.0


def ffmpeg_bin():
    path = shutil.which('ffmpeg')
    if path:
        return path
    for p in (r'C:\ffmpeg\bin\ffmpeg.exe', r'C:\Program Files\ffmpeg\bin\ffmpeg.exe'):
        if os.path.exists(p):
            return p
    raise SystemExit('ffmpeg not found in PATH')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project', default=os.getcwd())
    ap.add_argument('--config', default='project.json')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    project = os.path.abspath(args.project)
    cfg = load_config(project, args.config)
    video = cfg['video']

    fps = int(video['fps'])
    entry_ms = video.get('entry_ms', 300)
    durations = [int(x) for x in video['durations_ms']]
    video_cards = set(video.get('video_cards', []))
    total_ms = sum(durations)
    total_s = total_ms / 1000.0
    total_frames = int(round(total_s * fps))
    width, height = int(video['width']), int(video['height'])
    preview = resolve(project, video['preview'])
    out = os.path.abspath(args.out) if args.out else resolve(project, video['output'])

    bgm = video.get('bgm') or ''
    bgm = resolve(project, bgm) if bgm else ''
    if not bgm or not os.path.exists(bgm):
        raise SystemExit('missing bgm: ' + (bgm or '(empty)'))

    base = tempfile.gettempdir()
    if shutil.disk_usage(base).free < 1_500_000_000:
        base = os.path.join(project, '_render_tmp')
        os.makedirs(base, exist_ok=True)
        print('low temp space, using ' + base)
    frames_dir = tempfile.mkdtemp(prefix='swframes_', dir=base)
    print('project: ' + project)
    print('frames dir: ' + frames_dir)
    print('total frames: %d  (%.2fs @ %d fps)' % (total_frames, total_s, fps))

    videos = cfg.get('videos', {})
    init_cfg = {
        'fps': fps,
        'durations_ms': durations,
        'entry_ms': entry_ms,
        'video_cards': sorted(video_cards),
        'videos': videos,
        'frame_fps': cfg.get('frame_fps', 10),
    }
    url = 'file:///' + preview.replace('\\', '/') + '?capture=1'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={'width': width, 'height': height},
                                    device_scale_factor=1)
            page.add_init_script('window.__WX_CONFIG = %s;' %
                                 json.dumps(init_cfg, ensure_ascii=False))
            page.goto(url)
            page.wait_for_load_state('load')
            page.wait_for_timeout(1500)
            board = page.locator('#board')
            cache = {}
            for f in range(total_frames):
                i, p, lt = frame_state(f, fps, durations, entry_ms, video_cards)
                dst = os.path.join(frames_dir, 'f%05d.png' % f)
                key = (i, round(p, 6))
                if i not in video_cards and key in cache:
                    try:
                        os.link(cache[key], dst)
                    except OSError:
                        shutil.copyfile(cache[key], dst)
                else:
                    page.evaluate('([i,p,t]) => window.__cap(i,p,t)', [i, p, lt])
                    if i in video_cards:
                        page.wait_for_function('(i) => window.__vidReady(i)', arg=i,
                                               timeout=5000, polling=10)
                    board.screenshot(path=dst)
                    if i not in video_cards:
                        cache[key] = dst
                if f % 90 == 0:
                    print('frame %d/%d  card=%d p=%.2f' % (f, total_frames, i, p))
            browser.close()
        print('capture done')

        bgm_start = float(video.get('bgm_start_s', 0) or 0)
        fade = float(video.get('fade_out_s', 1) or 0)
        afilter = []
        if bgm_start:
            afilter.append('atrim=start=%g' % bgm_start)
        if fade:
            fade_st = max(0.0, total_s - fade)
            afilter.append('afade=t=out:st=%g:d=%g' % (fade_st, fade))
        cmd = [ffmpeg_bin(), '-y',
               '-framerate', str(fps), '-i', os.path.join(frames_dir, 'f%05d.png'),
               '-i', bgm]
        if afilter:
            cmd += ['-filter:a', ','.join(afilter)]
        cmd += ['-t', '%g' % total_s,
                '-r', str(fps), '-pix_fmt', 'yuv420p', '-crf', str(video['crf']),
                '-c:v', 'libx264', '-preset', str(video['preset']),
                '-c:a', 'aac', '-b:a', str(video['audio_bitrate']),
                '-movflags', '+faststart', out]
        print('encoding...')
        subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('out: ' + out)
    finally:
        shutil.rmtree(frames_dir, ignore_errors=True)


if __name__ == '__main__':
    main()
