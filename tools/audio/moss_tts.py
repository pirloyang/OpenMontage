"""MOSS text-to-speech via the OpenAI-shaped `/v1/audio/speech` endpoint.

Two capabilities matter for the video pipeline and are not available in the
other TTS adapters:

* ``expected_duration_sec`` — ask for a target length instead of measuring it
  afterwards and re-running with a different rate multiplier.
* inline ``[pause 0.5s]`` (0.1s-10.0s) — explicit beats inside a sentence,
  which replaces trial-and-error sentence pauses.

TTS accepts a ``voice_id`` only (no reference audio / voice_url); pick one at
https://create.moss.cn/voice/library. Streaming (``stream=true``) exists but
forces PCM output, so this adapter uses the non-streaming binary delivery —
the pipeline needs a file on disk, not a live stream.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)


class MossTTS(BaseTool):
    name = "moss_tts"
    version = "0.1.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "moss"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    dependencies = []
    install_instructions = (
        "Set MOSS_API_KEY to your MOSS platform API key "
        "(https://platform.moss.cn/), and MOSS_TTS_VOICE_ID to a voice id "
        "from https://create.moss.cn/voice/library."
    )
    fallback = "piper_tts"
    fallback_tools = [
        "doubao_tts",
        "dashscope_tts",
        "elevenlabs_tts",
        "piper_tts",
    ]
    agent_skills = ["moss-tts"]

    capabilities = [
        "text_to_speech",
        "voice_selection",
        "multilingual",
        "duration_control",
    ]
    supports = {
        "voice_cloning": False,
        "multilingual": True,
        "offline": False,
        "native_audio": True,
        "streaming": True,
        "timestamps": False,
        "duration_control": True,
    }
    best_for = [
        "natural Mandarin narration (language='Chinese')",
        "slot-fitting narration via expected_duration_sec",
        "inline [pause 0.5s] beat control inside a sentence",
    ]
    not_good_for = [
        "word-level timestamp alignment (returns audio only)",
        "fully offline production",
        "passing a reference audio for cloning (voice_id only)",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "text": {
                "type": "string",
                "description": (
                    "Text to convert to speech. moss-tts-1.5-flash and "
                    "moss-tts-2.0-flash-preview accept inline `[pause 0.1s]` "
                    "to `[pause 10.0s]`."
                ),
            },
            "voice_id": {
                "type": "string",
                "description": (
                    "MOSS voice id. Defaults to MOSS_TTS_VOICE_ID. "
                    "List voices at https://create.moss.cn/voice/library."
                ),
            },
            "model": {
                "type": "string",
                "enum": [
                    "moss-tts-1.5-flash",
                    "moss-tts-2.0-flash-preview",
                    "moss-tts-1.0-pro",
                ],
                "default": "moss-tts-1.5-flash",
                "description": (
                    "Stable default is moss-tts-1.5-flash. 2.0-flash-preview "
                    "adds phoneme-level control (pinyin) and more languages "
                    "but is still a preview model."
                ),
            },
            "language": {
                "type": "string",
                "default": "Chinese",
                "description": (
                    "Target pronunciation language as an English full name "
                    "('Chinese', 'English', 'Cantonese', ...). Codes such as "
                    "'zh' are rejected. Omit to let the model infer."
                ),
            },
            "expected_duration_sec": {
                "type": "number",
                "description": (
                    "Desired audio length in seconds (> 0). Used to fit a "
                    "narration slot without post-hoc rate adjustments."
                ),
            },
            "response_format": {
                "type": "string",
                "enum": ["wav", "mp3", "flac", "aac", "opus", "pcm"],
                "default": "wav",
            },
            "output_path": {"type": "string"},
        },
    }

    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=50, network_required=True
    )
    retry_policy = RetryPolicy(
        max_retries=2, retryable_errors=["rate_limit", "timeout"]
    )
    idempotency_key_fields = [
        "text",
        "voice_id",
        "model",
        "language",
        "expected_duration_sec",
        "response_format",
    ]
    side_effects = [
        "writes audio file to output_path",
        "calls the MOSS API (api.mosi.cn) TTS endpoint",
    ]
    user_visible_verification = [
        "Listen to generated audio for naturalness; compare against the "
        "expected_duration_sec slot length",
    ]

    ENDPOINT = "https://api.mosi.cn/v1/audio/speech"

    def get_status(self) -> ToolStatus:
        if os.environ.get("MOSS_API_KEY"):
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        # ¥1.20 per 10k characters at the current six-off discount,
        # converted at roughly 7.1 CNY/USD.
        return round(len(inputs.get("text", "")) * 0.000017, 4)

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        api_key = os.environ.get("MOSS_API_KEY")
        if not api_key:
            return ToolResult(
                success=False,
                error="MOSS_API_KEY not set. " + self.install_instructions,
            )

        voice_id = inputs.get("voice_id") or os.environ.get("MOSS_TTS_VOICE_ID")
        if not voice_id:
            return ToolResult(
                success=False,
                error=(
                    "No MOSS voice_id provided. Pass voice_id or set "
                    "MOSS_TTS_VOICE_ID (list voices at "
                    "https://create.moss.cn/voice/library)."
                ),
            )

        import requests

        from tools.analysis.audio_probe import probe_duration

        start = time.time()
        payload = self._build_payload(inputs, voice_id)
        try:
            response = requests.post(
                self.ENDPOINT,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=180,
            )
            if not response.ok:
                return ToolResult(
                    success=False,
                    error=(
                        "MOSS TTS HTTP "
                        f"{response.status_code}: {self._extract_error(response)}"
                    ),
                )

            content_type = response.headers.get("Content-Type", "")
            if "application/json" in content_type:
                # delivery_method='url' or an error envelope.
                return ToolResult(
                    success=False,
                    error=(
                        "MOSS TTS returned JSON instead of audio bytes: "
                        f"{self._extract_error(response)}"
                    ),
                )

            output_path = Path(
                inputs.get("output_path", f"moss_tts.{payload['response_format']}")
            )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(response.content)

            audio_duration = probe_duration(output_path)

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"MOSS TTS failed: {self._safe_error(e)}",
            )

        return ToolResult(
            success=True,
            data={
                "provider": "moss",
                "model": payload["model"],
                "voice_id": voice_id,
                "language": payload.get("language"),
                "text_length": len(inputs["text"]),
                "expected_duration_sec": payload.get("expected_duration_sec"),
                "audio_duration_seconds": (
                    round(audio_duration, 2) if audio_duration else None
                ),
                "output": str(output_path),
            },
            artifacts=[str(output_path)],
            cost_usd=self.estimate_cost(inputs),
            duration_seconds=round(time.time() - start, 2),
            model=payload["model"],
        )

    def _build_payload(
        self, inputs: dict[str, Any], voice_id: str
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": inputs.get("model", "moss-tts-1.5-flash"),
            "input": inputs["text"],
            "voice_id": voice_id,
            "response_format": inputs.get("response_format", "wav"),
        }
        if inputs.get("language"):
            payload["language"] = inputs["language"]
        if inputs.get("expected_duration_sec"):
            payload["expected_duration_sec"] = float(
                inputs["expected_duration_sec"]
            )
        return payload

    @staticmethod
    def _extract_error(response: Any) -> str:
        try:
            body = response.json()
        except Exception:
            return (response.text or "")[:300]
        error = body.get("error") if isinstance(body, dict) else None
        if isinstance(error, dict):
            return str(error.get("message") or error.get("code") or error)[:300]
        return str(body)[:300]

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).replace(os.environ.get("MOSS_API_KEY", ""), "[redacted]")
