# -*- coding: utf-8 -*-
"""用 DASHSCOPE CosyVoice v2 的个人克隆音生成三段口播。

音色 id 优先取 --voice，其次 .env 的 DASHSCOPE_CLONE_VOICE_ID，
最后取 <OpenMontage>/projects/voice_clone/voice_id.txt（历史克隆音）。

用法：
  python voice.py <项目目录> [--tempo 1.22] [--voice <id>] [--force]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

OPENMONTAGE = Path(r"d:\Work\AI-Workspace\Project\OpenMontage")
VOICE_FILE = OPENMONTAGE / "projects" / "voice_clone" / "voice_id.txt"
INTRO_TEXT = "一周 GitHub，掘金，最火开源项目盘点。"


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


def dur(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("proj")
    ap.add_argument("--tempo", type=float, default=1.22, help="语速倍率，默认 1.22")
    ap.add_argument("--voice", default="", help="克隆音 voice_id")
    ap.add_argument("--force", action="store_true", help="忽略 raw 缓存重新合成")
    ap.add_argument("--intro", action="store_true", help="只合成系列口号（首帧封面页那句）")
    args = ap.parse_args()

    proj = Path(args.proj).resolve()
    env = load_env(OPENMONTAGE)
    api_key = os.environ.get("DASHSCOPE_API_KEY") or env.get("DASHSCOPE_API_KEY")
    if not api_key:
        print("缺少 DASHSCOPE_API_KEY，无法生成克隆音")
        return 1

    voice = args.voice or env.get("DASHSCOPE_CLONE_VOICE_ID", "")
    if not voice and VOICE_FILE.exists():
        voice = VOICE_FILE.read_text(encoding="utf-8").strip()
    if not voice:
        print("没有克隆音 voice_id：用 --voice 指定，或把 id 写进项目 voice_clone/voice_id.txt")
        return 1

    import dashscope

    client = dashscope.Client(api_key=api_key)
    voice_dir = proj / "assets" / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    copy = json.loads((proj / "data" / "copy.json").read_text(encoding="utf-8"))

    jobs: list[tuple[str, str]] = []
    if args.intro:
        jobs.append(("intro", INTRO_TEXT))
    else:
        jobs += [(f"c{i}", c["voiceover"]) for i, c in enumerate(copy, 1)]

    for key, text in jobs:
        raw, out = voice_dir / f"{key}_raw.wav", voice_dir / f"{key}.wav"
        if args.force or not raw.exists():
            audio = client.audio.tts.synthesize(text, model="cosyvoice-v2", voice=voice,
                                                format="wav", sample_rate=24000)
            raw.write_bytes(audio)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-filter:a",
                        f"atempo={args.tempo:.4f},adelay=80:all=1",
                        "-ar", "24000", "-ac", "1", str(out)], check=True)
        print(f"{key}. {dur(out):.2f}s  {text[:24]}")
    print("voice:", voice)
    return 0


if __name__ == "__main__":
    sys.exit(main())
