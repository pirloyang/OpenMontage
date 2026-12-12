# -*- coding: utf-8 -*-
"""合成配音并组装 Remotion props（竖屏 1080x1920 / 30fps）。"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

FPS = 30
ROOT = Path(r"d:\Work\AI-Workspace\Project\OpenMontage")
sys.path.insert(0, str(ROOT))

VOICE = "Ethan"
RATE = 1.0


def dur(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "default=nw=1:nk=1", str(p)],
                                capture_output=True, text=True).stdout.strip() or 0)


def main(proj: Path) -> int:
    repos = json.loads((proj / "data" / "repos.json").read_text(encoding="utf-8"))
    copy = json.loads((proj / "data" / "copy.json").read_text(encoding="utf-8"))
    voice_dir = proj / "assets" / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    pub = proj / "bespoke" / "public"
    pub.mkdir(parents=True, exist_ok=True)
    tpl = Path(__file__).resolve().parent.parent / "remotion" / "index.tsx"
    entry = proj / "bespoke" / "index.tsx"
    # 模板是唯一来源：每次都同步，避免旧版合成留在项目里
    if tpl.exists():
        shutil.copy2(tpl, entry)

    from tools.audio.dashscope_tts import DashscopeTTS  # noqa: E402

    cards = []
    for i, (r, c) in enumerate(zip(repos, copy), 1):
        wav = voice_dir / f"c{i}.wav"
        if not wav.exists():
            res = DashscopeTTS().execute({
                "text": c["voiceover"], "voice": VOICE, "model": "qwen3-tts-flash",
                "language_type": "Chinese", "output_path": str(wav)})
            if not res.success:
                print("TTS FAIL", r["full_name"], res.error)
                return 1
        d = dur(wav)
        # 入 public
        shutil.copy2(wav, pub / f"voice{i}.wav")
        img = ""
        for cand in ([r.get("og_file")] + r.get("readme_images", []) + [r.get("avatar_file")]):
            if cand and Path(cand).exists() and Path(cand).stat().st_size > 5000:
                img = cand
                break
        if img:
            ext = Path(img).suffix.lower()
            shutil.copy2(img, pub / f"shot{i}{ext}")
        if r.get("avatar_file") and Path(r["avatar_file"]).exists():
            shutil.copy2(r["avatar_file"], pub / f"avatar{i}.png")
        cards.append({
            "rank": i,
            "full_name": r["full_name"],
            "owner": r["owner"],
            "name": r["name"],
            "label": c["label"],
            "name_cn": c.get("name_cn", ""),
            "headline": c["headline"],
            "subtitle": c["subtitle"],
            "voiceover": c["voiceover"],
            "stars": r["total_stars"],
            "weekly": r["weekly_stars"],
            "lang": r.get("language", ""),
            "desc": (r.get("description") or "")[:120],
            "image": f"shot{i}{Path(img).suffix.lower()}" if img else "",
            "avatar": f"avatar{i}.png" if (pub / f"avatar{i}.png").exists() else "",
            "voice": f"voice{i}.wav",
            "voice_dur": round(d, 2),
            "duration": round(max(6.2, d + 1.6), 2),
        })
        print(f"{i}. {r['full_name']}  voice={d:.2f}s  card={cards[-1]['duration']}s")

    intro = 0.0
    outro = 3.0
    # 系列口号配音（首帧封面页）：有就播，并把片头留够时长
    pre = 2.0
    intro_wav = voice_dir / "intro.wav"
    if intro_wav.exists() and dur(intro_wav) > 0.3:
        shutil.copy2(intro_wav, pub / "intro.wav")
        pre = round(max(2.0, dur(intro_wav) + 0.5), 2)
    total = round(intro + sum(c["duration"] for c in cards) + outro, 2)
    from datetime import date, timedelta
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    week_range = f"{monday:%m.%d}–{sunday:%m.%d}"
    props = {
        "brand": "GitHub 周榜",
        "date": "",
        "week": week_range,
        "weekLabel": f"{monday:%Y.%m.%d} – {sunday:%m.%d}",
        "intro": {"title": "一周 GitHub · 掘金", "sub": "最火开源项目盘点", "duration": 0},
        "cards": cards,
        "outro": {"text": "每周三个", "sub": "关注 · 每周一更", "duration": outro,
                  "account": {"name": "AI爱研究666", "avatar": "avatar.png"}},
        "hashtags": "#GitHub #开源 #AI",
        "total": total,
        "fps": FPS,
        # 首帧封面片头：既当封面又是开场，不再单独放大字页；有口号配音则按配音长度留足
        "preRoll": {"duration": pre},
        "introVoice": "intro.wav" if intro_wav.exists() else "",
    }
    props["date"] = today.isoformat()
    # 头像：开场账号行与片尾账号行共用，两版都要拷
    acc = Path(__file__).resolve().parent.parent / "assets" / "avatar.png"
    if acc.exists():
        shutil.copy2(acc, pub / "avatar.png")
    # 通用版：不带开场账号行，可发其他平台（片尾账号行保留）
    generic = json.loads(json.dumps(props))
    # 视频号版：开场卡加账号行（头像 + 账号名 + 视频号）
    if acc.exists():
        props["account"] = {"name": "AI爱研究666", "avatar": "avatar.png"}
    (proj / "bespoke" / "props.json").write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
    (proj / "bespoke" / "props_generic.json").write_text(
        json.dumps(generic, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total", total, "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
