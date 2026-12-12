# -*- coding: utf-8 -*-
"""给成片混入 BGM：人声优先，BGM 压在人声下方 14dB，输出 -15 LUFS / 峰值 -1dB。

用法：
  python mix.py <项目目录>                          # 用 --auto 之外的方式须给 --music
  python mix.py <项目目录> --auto                   # 从 Freesound 拉一首科技电子底乐（缓存复用）
  python mix.py <项目目录> --music <路径>            # 指定已下好的曲子

产物：renders/final.mp4、renders/final_generic.mp4（视频流直接 copy，不重编码）
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

OPENMONTAGE = Path(r"d:\Work\AI-Workspace\Project\OpenMontage")
VARIANTS = [("video.mp4", "final.mp4"), ("video_generic.mp4", "final_generic.mp4")]
TARGET_LUFS = -15.0
BGM_OFFSET = 14.0  # BGM 比人声低多少 dB
SEARCH = "upbeat technology background electronic"


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def dur(p: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(p)]).stdout.strip()
    return float(out or 0)


def lufs(p: Path) -> float:
    out = run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128", "-f", "null", "-"]).stderr
    vals = re.findall(r"I:\s+(-?\d+\.\d+) LUFS", out)
    return float(vals[-1]) if vals else -14.0


def load_env(root: Path) -> dict:
    env = {}
    f = root / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def fetch_music(proj: Path) -> Path | None:
    """从 Freesound 拉一首科技电子底乐，返回本地路径。"""
    dst = proj / "assets" / "bgm_src.mp3"
    if dst.exists() and dst.stat().st_size > 200_000:
        return dst
    import json
    import urllib.parse
    import urllib.request

    key = load_env(OPENMONTAGE).get("FREESOUND_API_KEY", "")
    if not key:
        print("没有 FREESOUND_API_KEY，跳过 --auto 取曲")
        return None
    qs = urllib.parse.urlencode({
        "query": SEARCH, "token": key,
        "fields": "name,duration,license,previews,username",
        "filter": "duration:[60 TO 240]", "sort": "score", "page_size": 12})
    with urllib.request.urlopen(f"https://freesound.org/apiv2/search/text/?{qs}", timeout=30) as r:
        res = json.loads(r.read().decode("utf-8"))["results"]
    if not res:
        print("Freesound 没搜到可用曲子")
        return None
    pick = res[0]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(pick["previews"]["preview-hq-mp3"], timeout=90) as r:
        dst.write_bytes(r.read())
    print(f"BGM: {pick['name']} / {pick['username']} / {pick['license']}")
    return dst


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("proj")
    ap.add_argument("--music", default="")
    ap.add_argument("--auto", action="store_true", help="从 Freesound 自动取一首")
    args = ap.parse_args()

    proj = Path(args.proj).resolve()
    src = Path(args.music) if args.music else (fetch_music(proj) if args.auto else None)
    pairs = [(proj / "renders" / a, proj / "renders" / b) for a, b in VARIANTS
             if (proj / "renders" / a).exists()]
    if not pairs:
        print("没有找到 video.mp4 / video_generic.mp4，请先跑 render.py")
        return 1
    if not src or not src.exists():
        print("没有 BGM：用 --music 指定，或加 --auto 自动取曲")
        return 1

    total = max(dur(p) for p, _ in pairs)
    bgm = proj / "assets" / "bgm.mp3"
    fade_out = 3.5
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", f"{total + 1:.2f}",
         "-af", f"afade=t=in:st=0:d=1.2,afade=t=out:st={total + 1 - fade_out:.2f}:d={fade_out}",
         "-c:a", "libmp3lame", "-b:a", "192k", str(bgm)])
    print(f"bgm {dur(bgm):.2f}s / 片长 {total:.2f}s")

    g_bgm = 10 ** ((TARGET_LUFS - BGM_OFFSET - lufs(bgm)) / 20)
    for vo, dst in pairs:
        g_vo = 10 ** ((TARGET_LUFS - lufs(vo)) / 20)
        run(["ffmpeg", "-v", "error", "-y", "-i", str(vo), "-i", str(bgm),
             "-filter_complex",
             f"[0:a]volume={g_vo:.3f}[v];[1:a]volume={g_bgm:.3f}[b];"
             "[v][b]amix=inputs=2:normalize=0:duration=first[ax];"
             "[ax]alimiter=limit=0.85:level=false[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", str(dst)])
        print(f"{dst.name}  {dur(dst):.2f}s  {dst.stat().st_size / 1e6:.2f}MB  "
              f"vo×{g_vo:.2f} bgm×{g_bgm:.3f}  {lufs(dst):.1f} LUFS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
