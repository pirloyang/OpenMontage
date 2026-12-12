# -*- coding: utf-8 -*-
"""渲染成片：Remotion → 可选混入 BGM → ffprobe 验收。

用法：
  python render.py <项目目录> [--music <BGM路径>] [--crf 18]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"d:\Work\AI-Workspace\Project\OpenMontage")
COMPOSER = REPO / "remotion-composer"


def ensure_junction(proj: Path) -> Path:
    link = COMPOSER / "projects" / proj.name
    if not link.exists():
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(proj)], check=True)
    return link


VARIANTS = [
    # props, 原始渲染, 混音成片, 首帧封面（视频号以首帧为封面）
    ("props.json", "video.mp4", "final.mp4", "cover_9x16.jpg"),
    ("props_generic.json", "video_generic.mp4", "final_generic.mp4", "cover_9x16_generic.jpg"),
]


def mux(src: Path, final: Path, music: str) -> None:
    if music and Path(music).exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y",
                        "-i", str(src), "-i", music,
                        "-filter_complex", "[0:a]volume=1.9[v];[1:a]volume=0.20[b];"
                                           "[v][b]amix=inputs=2:normalize=0:duration=first[ax];"
                                           "[ax]loudnorm=I=-16:TP=-1.5:LRA=9,"
                                           "alimiter=limit=0.65:level=false[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest",
                        "-movflags", "+faststart", str(final)], check=True)
    else:
        # 无 BGM 时同样做响度归一
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src),
                        "-af", "volume=1.9,loudnorm=I=-16:TP=-1.5:LRA=9,alimiter=limit=0.65:level=false",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", str(final)], check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("proj")
    ap.add_argument("--music", default="")
    ap.add_argument("--crf", default="18")
    ap.add_argument("--composition", default="GhWeekly")
    args = ap.parse_args()

    proj = Path(args.proj).resolve()
    ensure_junction(proj)
    rel = f"projects/{proj.name}/bespoke/index.tsx"
    (proj / "renders").mkdir(parents=True, exist_ok=True)
    npx = shutil.which("npx") or "npx.cmd"

    for props_name, video_name, final_name, cover_name in VARIANTS:
        props = proj / "bespoke" / props_name
        if not props.exists():
            print(f"skip {props_name} (not found)")
            continue
        out = proj / "renders" / video_name
        cmd = [npx, "remotion", "render", rel, args.composition,
               str(out), f"--public-dir={proj / 'bespoke' / 'public'}",
               f"--props={props}",
               "--concurrency=4", f"--crf={args.crf}"]
        print(" ".join(cmd))
        rc = subprocess.run(cmd, cwd=COMPOSER).returncode
        if rc != 0:
            return rc

        final = proj / "renders" / final_name
        mux(out, final, args.music)
        # 用首帧导出 9:16 封面，保证封面与视频号自动抓取的首帧完全一致
        covers = proj / "covers"
        covers.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(final),
                        "-frames:v", "1", "-q:v", "2", str(covers / cover_name)], check=True)
        info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                               "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                               "-of", "json", str(final)], capture_output=True, text=True).stdout
        print(final.name, info)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
