# -*- coding: utf-8 -*-
"""用 DashScope CosyVoice v2 从参考音频克隆音色。

用法：
  python clone_voice.py <参考音频.wav> [--prefix kepu] [--voice-file voice_id.txt]
                        [--test-text "试听文案"] [--test-out sample.mp3]

参考音频要求：10–20 s 干净人声，16 kHz 单声道 wav（从参考视频停顿处截取）。
通过 base64 data URI 上传，无需公网 URL。克隆成功后把新 voice ID 写入 --voice-file。
"""
import argparse
import base64
import os
import sys
import warnings
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("OPENMONTAGE_ROOT") or SKILL_DIR.parents[2])
MODEL = "cosyvoice-v2"


def load_key() -> str:
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if s.startswith("DASHSCOPE_API_KEY="):
                os.environ.setdefault("DASHSCOPE_API_KEY", s.split("=", 1)[1].strip().strip('"').strip("'"))
    key = os.environ.get("DASHSCOPE_API_KEY", "")
    if not key:
        sys.exit("缺少 DASHSCOPE_API_KEY（请配置在仓库 .env 或环境变量）")
    return key


def main() -> None:
    ap = argparse.ArgumentParser(description="DashScope CosyVoice v2 音色克隆")
    ap.add_argument("ref_wav", help="10–20s 干净人声 wav（16k 单声道）")
    ap.add_argument("--prefix", default="kepu", help="音色 ID 前缀（字母数字，≤10 位）")
    ap.add_argument("--voice-file", default=str(SKILL_DIR / "voice_id.txt"), help="新 voice ID 写入位置")
    ap.add_argument("--test-text", help="可选：克隆后合成一句试听")
    ap.add_argument("--test-out", default=None, help="试听输出路径（默认 sample_test.mp3）")
    args = ap.parse_args()

    ref = Path(args.ref_wav)
    if not ref.exists():
        sys.exit(f"找不到参考音频：{ref}")
    if ref.stat().st_size > 8 * 1024 * 1024:
        sys.exit("参考音频过大（>8MB），请裁成 10–20s 的 16k 单声道 wav")

    warnings.filterwarnings("ignore", message="no workspace configured.*")
    import dashscope

    client = dashscope.Client(api_key=load_key())
    uri = "data:audio/wav;base64," + base64.b64encode(ref.read_bytes()).decode()
    v = client.audio.voices.create(target_model=MODEL, prefix=args.prefix, url=uri)
    voice_id = v.voice_id
    Path(args.voice_file).write_text(voice_id + "\n", encoding="utf-8")
    print("克隆成功:", voice_id)
    print("已写入:", args.voice_file)
    print("提示：在 .env 追加 DASHSCOPE_SCIENCE_VOICE_ID=%s 后 voice.py 会自动使用该音色" % voice_id)

    if args.test_text:
        out = Path(args.test_out or (Path(args.voice_file).parent / "sample_test.mp3"))
        audio = client.audio.tts.synthesize(args.test_text, model=MODEL, voice=voice_id, format="mp3", sample_rate=24000)
        out.write_bytes(audio)
        print("试听样例:", out, len(audio), "bytes")


if __name__ == "__main__":
    main()
