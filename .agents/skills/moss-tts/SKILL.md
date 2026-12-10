---
name: moss-tts
description: MOSS (platform.moss.cn) text-to-speech via the OpenAI-shaped POST https://api.mosi.cn/v1/audio/speech — moss-tts-1.5-flash / 2.0-flash-preview. Use for Mandarin narration, slot-fitting via expected_duration_sec, and inline [pause 0.5s] beat control. voice_id only (no reference audio).
---

# MOSS TTS

Requires `MOSS_API_KEY` in `.env` (get one at https://platform.moss.cn/) and a
`voice_id` — either passed as input or set as `MOSS_TTS_VOICE_ID`. Voices are
listed at https://create.moss.cn/voice/library and can be copied from the card.

## Endpoint

```text
POST https://api.mosi.cn/v1/audio/speech
Authorization: Bearer $MOSS_API_KEY
Content-Type: application/json
```

Note the API host is `api.mosi.cn`; the console/docs live on `platform.moss.cn`.

## Models

| Model | Notes |
|---|---|
| `moss-tts-1.5-flash` | Stable default. Streaming + async. Chinese + Cantonese. |
| `moss-tts-2.0-flash-preview` | 40+ languages, phoneme control (Chinese pinyin). Still **preview**. |
| `moss-tts-1.0-pro` | Non-streaming only. No advantage for this pipeline. |

Billing: ¥1.20 per 10k characters (after the current six-off discount).
Limits: 70 RPM, 30k RPD, 4 concurrent requests per model.

## Request body

```json
{
  "model": "moss-tts-1.5-flash",
  "input": "训练损失归零。 [pause 0.4s] 但这不等于学会。",
  "voice_id": "<voice-id>",
  "language": "Chinese",
  "response_format": "wav",
  "expected_duration_sec": 8.5
}
```

- `input` — 1.5-flash and 2.0-preview accept `[pause 0.1s]` … `[pause 10.0s]`.
  `1.0-pro` does not.
- `voice_id` — **required**. No `voice_url` / `voice_data` / inline reference audio.
- `language` — English full name (`Chinese`, `Cantonese`, `English`, …).
  Codes like `zh` are rejected. Omit to let the model infer.
- `expected_duration_sec` — target length in seconds. This is the reason to
  prefer MOSS when a narration slot has a fixed budget.
- `response_format` — `wav` (default here), `mp3`, `flac`, `aac`, `opus`, `pcm`.
- `stream=true` — forces `pcm` and rejects `sample_rate` / `delivery_method`;
  not used by the adapter because the pipeline needs a file on disk.
- `delivery_method` — `audio` (default, raw bytes) or `url` (JSON + result URL).
- `async=true` — job object; cannot combine with `stream`.

## What it does NOT give you

- No word-level or character-level timestamps. "Token-level duration control"
  is an input control, not returned alignment. For subtitles, use acoustic
  detection (`ffmpeg silencedetect`) or the authored-inline caption path.
- No SSML. Timing is expressed through `[pause Xs]` plus `expected_duration_sec`.

## Pitfalls

- Sending `stream=true` with `response_format=wav` fails (`unsupported_for_stream`
  / `unsupported_stream`).
- A `voice_id` from a different account or an expired cloned voice returns a
  voice-not-found error; re-copy the id from the voice library.
- Preview models can change under you — pin the snapshot id
  (`moss-tts-2.0-flash-preview-2026-11-04`) when reproducibility matters.
