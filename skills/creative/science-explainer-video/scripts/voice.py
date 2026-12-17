# -*- coding: utf-8 -*-
"""科普口播短视频配音脚本（DashScope CosyVoice v2 克隆音）。

用法：
  python voice.py <项目目录> [--tempo 1.05] [--voice <voice_id>] [--force]
  python voice.py --text "一段文案" --out out/sample.wav [--tempo 1.1]

项目模式读取 <项目目录>/data/copy.json（{"segments":[{id,text},...]} 或 [...]），
逐段合成到 <项目目录>/assets/voice/<id>.wav，原始未变速文件缓存为 <id>_raw.wav。
音色优先级：--voice > .env 的 DASHSCOPE_SCIENCE_VOICE_ID > 技能目录 voice_id.txt。
"""
import argparse
import array
import json
import os
import subprocess
import sys
import warnings
import wave
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("OPENMONTAGE_ROOT") or SKILL_DIR.parents[2])
MODEL = "cosyvoice-v2"
SAMPLE_RATE = 24000
DEFAULT_TEMPO = 1.05  # 克隆音 tempo=1.0 实测约 5.3 字/秒，1.05 贴近参考片 5.8 字/秒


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


def resolve_voice(cli_voice: str | None) -> str:
    if cli_voice:
        return cli_voice
    if os.environ.get("DASHSCOPE_SCIENCE_VOICE_ID"):
        return os.environ["DASHSCOPE_SCIENCE_VOICE_ID"].strip()
    f = SKILL_DIR / "voice_id.txt"
    if f.exists() and f.read_text(encoding="utf-8").strip():
        return f.read_text(encoding="utf-8").strip()
    sys.exit("找不到克隆音色 ID：请传入 --voice，或在 .env 设置 DASHSCOPE_SCIENCE_VOICE_ID，或写入 voice_id.txt")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    return round(float(out.stdout.strip() or 0), 2)


def apply_tempo(raw: Path, dst: Path, tempo: float, lead_ms: int = 60) -> None:
    af = f"atempo={tempo:.3f}" if abs(tempo - 1.0) > 1e-3 else "anull"
    af = f"{af},adelay={lead_ms}:all=1"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", af, "-ac", "1", "-ar", str(SAMPLE_RATE),
           "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)


def trim_tail(path: Path, keep_ms: int = 120, thresh: float = 0.012) -> None:
    """裁掉 TTS 尾部多余静音（CosyVoice 常在句尾多出 0.5–1 s），只保留 keep_ms 尾巴。"""
    with wave.open(str(path), "rb") as w:
        params = w.getparams()
        frames = w.readframes(w.getnframes())
    pcm = array.array("h")
    pcm.frombytes(frames)
    sr = params.framerate
    step = max(1, int(sr * 0.01))
    last = 0
    for i in range(0, len(pcm), step):
        if max(abs(v) for v in pcm[i:i + step]) > thresh * 32768:
            last = min(len(pcm), i + step)
    end = min(len(pcm), last + int(sr * keep_ms / 1000))
    if end <= 0:
        return
    with wave.open(str(path), "wb") as w:
        w.setparams(params)
        w.writeframes(pcm[:end].tobytes())


def synth(client, text: str, voice: str) -> bytes:
    audio = client.audio.tts.synthesize(text, model=MODEL, voice=voice, format="wav", sample_rate=SAMPLE_RATE)
    if isinstance(audio, (bytes, bytearray)):
        return bytes(audio)
    if hasattr(audio, "read"):
        return audio.read()
    if isinstance(audio, str) and Path(audio).exists():
        return Path(audio).read_bytes()
    raise RuntimeError("DashScope 未返回音频数据")


def synth_one(client, voice: str, text: str, out_path: Path, tempo: float, force: bool, cache_dir: Path | None = None):
    """合成单段音频，返回 (out_path, 时长秒, 字数)。共同结果会写 meta 缓存。"""
    chars = sum(1 for c in text if c.isalnum() or "\u4e00" <= c <= "\u9fff")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw = (cache_dir or out_path.parent) / f"{out_path.stem}_raw.wav"
    meta_file = out_path.with_suffix(".json")
    meta = {"text": text, "voice": voice, "tempo": round(tempo, 3)}
    if not force and out_path.exists() and raw.exists() and meta_file.exists():
        try:
            if json.loads(meta_file.read_text(encoding="utf-8")) == meta:
                dur = probe_duration(out_path)
                return out_path, dur, chars
        except Exception:
            pass
    raw.write_bytes(synth(client, text, voice))
    apply_tempo(raw, out_path, tempo)
    trim_tail(out_path)
    meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return out_path, probe_duration(out_path), chars


def main() -> None:
    ap = argparse.ArgumentParser(description="科普口播克隆音配音")
    ap.add_argument("project_dir", nargs="?", help="项目目录（含 data/copy.json）")
    ap.add_argument("--text", help="直接合成一段文字（配合 --out）")
    ap.add_argument("--out", help="--text 模式的输出 wav 路径")
    ap.add_argument("--tempo", type=float, default=DEFAULT_TEMPO, help=f"语速倍率，默认 {DEFAULT_TEMPO}")
    ap.add_argument("--voice", help="覆盖音色 ID")
    ap.add_argument("--force", action="store_true", help="忽略缓存重新合成")
    args = ap.parse_args()
    if not (0.5 <= args.tempo <= 2.0):
        sys.exit("tempo 需在 0.5–2.0 之间")

    warnings.filterwarnings("ignore", message="no workspace configured.*")
    import dashscope

    client = dashscope.Client(api_key=load_key())
    voice = resolve_voice(args.voice)

    if args.text:
        if not args.out:
            sys.exit("--text 模式需要指定 --out")
        out = Path(args.out)
        out, dur, chars = synth_one(client, voice, args.text, out, args.tempo, args.force)
        print(f"{out.name}: {chars} 字 / {dur}s = {chars / max(dur, 0.01):.2f} 字/秒")
        return

    if not args.project_dir:
        sys.exit("请提供项目目录，或使用 --text + --out 单句模式")
    proj = Path(args.project_dir)
    copy_file = proj / "data" / "copy.json"
    if not copy_file.exists():
        sys.exit(f"找不到 {copy_file}")
    data = json.loads(copy_file.read_text(encoding="utf-8-sig"))
    segs = data.get("segments", data) if isinstance(data, dict) else data
    voice_dir = proj / "assets" / "voice"
    total_t, total_c, total_d = 0.0, 0, 0.0
    for i, seg in enumerate(segs, 1):
        text = seg.get("voiceover") or seg.get("text") or ""
        if not text.strip():
            continue
        seg_id = seg.get("id") or f"s{i:02d}"
        out, dur, chars = synth_one(client, voice, text, voice_dir / f"{seg_id}.wav", args.tempo, args.force)
        total_t += dur
        total_c += chars
        total_d += dur
        print(f"{seg_id}: {chars:3d} 字 / {dur:5.2f}s = {chars / max(dur, 0.01):4.2f} 字/秒 | {text[:24]}")
    print(f"合计 {len(segs)} 段 / {total_c} 字 / 配音 {total_t:.1f}s | 平均 {total_c / max(total_t, 0.01):.2f} 字/秒 | voice={voice}")


if __name__ == "__main__":
    main()
