"""DashScope (Alibaba Cloud Bailian) text-to-speech.

Supports two DashScope-native families:
- Qwen-TTS models via the multimodal-generation endpoint.
- CosyVoice models (including cloned voice IDs such as cosyvoice-v2-xzv-...)
  via the SpeechSynthesizer endpoint.

Both responses contain a temporary audio URL that must be downloaded
separately — unlike OpenAI TTS which returns raw audio bytes.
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


class DashscopeTTS(BaseTool):
    name = "dashscope_tts"
    version = "0.2.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "dashscope"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    dependencies = []
    install_instructions = (
        "Set DASHSCOPE_API_KEY to your Alibaba Cloud DashScope API key.\n"
        "  Get one at https://dashscope.aliyun.com/\n"
        "Optional defaults: DASHSCOPE_TTS_MODEL (e.g. cosyvoice-v2) and\n"
        "DASHSCOPE_TTS_VOICE (a system voice name or cloned voice ID)."
    )
    fallback = "piper_tts"
    fallback_tools = [
        "doubao_tts",
        "elevenlabs_tts",
        "openai_tts",
        "piper_tts",
    ]
    agent_skills = ["dashscope"]

    capabilities = [
        "text_to_speech",
        "voice_selection",
        "multilingual",
    ]
    supports = {
        "voice_cloning": False,
        "multilingual": True,
        "offline": False,
        "native_audio": True,
    }
    best_for = [
        "natural Mandarin and multilingual narration via Qwen-TTS",
        "pre-cloned CosyVoice v2 voices (e.g. cosyvoice-v2-xzv-...)",
        "cost-effective TTS via Alibaba Cloud",
        "Chinese-language voiceover production",
    ]
    not_good_for = [
        "fully offline production",
        "voice clone matching",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "text": {
                "type": "string",
                "description": (
                    "Text to convert to speech "
                    "(max 600 chars for qwen3-tts-flash)."
                ),
            },
            "model": {
                "type": "string",
                "enum": [
                    "qwen3-tts-flash",
                    "qwen3-tts-instruct-flash",
                    "qwen-tts-2025-05-22",
                    "cosyvoice-v2",
                ],
                "default": "qwen3-tts-flash",
                "description": (
                    "TTS model. Use cosyvoice-v2 for cloned voice IDs created "
                    "by DashScope CosyVoice voice cloning."
                ),
            },
            "voice": {
                "type": "string",
                "default": "Cherry",
                "description": (
                    'DashScope voice name or cloned voice ID. Qwen-TTS examples: '
                    '"Cherry", "Ethan", "Chelsie". CosyVoice cloned IDs look like '
                    '"cosyvoice-v2-xzv-...". Defaults to DASHSCOPE_TTS_VOICE for '
                    "CosyVoice models."
                ),
            },
            "language_type": {
                "type": "string",
                "default": "Auto",
                "enum": ["Auto", "Chinese", "English", "Japanese", "Korean"],
                "description": "Language hint for the TTS model.",
            },
            "instructions": {
                "type": "string",
                "description": (
                    "Natural language delivery instructions "
                    "(only for qwen3-tts-instruct-flash)."
                ),
            },
            "format": {
                "type": "string",
                "enum": ["mp3", "pcm", "wav", "opus"],
                "default": "mp3",
                "description": (
                    "Audio container for CosyVoice models. Ignored by Qwen-TTS, "
                    "which returns WAV."
                ),
            },
            "sample_rate": {
                "type": "integer",
                "description": (
                    "Audio sample rate in Hz for CosyVoice models "
                    "(8000/12000/16000/22050/24000/44100/48000). "
                    "Provider default: 22050."
                ),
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
    idempotency_key_fields = ["text", "voice", "model", "language_type", "instructions"]
    side_effects = [
        "writes audio file to output_path",
        "calls DashScope (Alibaba Cloud) TTS API",
    ]
    user_visible_verification = [
        "Listen to generated audio for naturalness and pacing"
    ]

    ENDPOINT = (
        "https://dashscope.aliyuncs.com/api/v1/services/aigc/"
        "multimodal-generation/generation"
    )
    COSYVOICE_ENDPOINT = (
        "https://dashscope.aliyuncs.com/api/v1/services/audio/tts/"
        "SpeechSynthesizer"
    )

    def get_status(self) -> ToolStatus:
        if os.environ.get("DASHSCOPE_API_KEY"):
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        # Conservative per-character estimate; DashScope bills by character.
        return round(len(inputs.get("text", "")) * 0.000015, 4)

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        api_key = os.environ.get("DASHSCOPE_API_KEY")
        if not api_key:
            return ToolResult(
                success=False,
                error="DASHSCOPE_API_KEY not set. " + self.install_instructions,
            )

        import requests

        from tools.analysis.audio_probe import probe_duration

        start = time.time()
        try:
            payload = self._build_payload(inputs)
            is_cosy = self._is_cosyvoice(payload["model"])
            endpoint = self.COSYVOICE_ENDPOINT if is_cosy else self.ENDPOINT
            response = requests.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()

            audio_info = data.get("output", {}).get("audio", {})
            audio_url = audio_info.get("url")
            if not audio_url:
                return ToolResult(
                    success=False,
                    error="DashScope TTS returned no audio URL",
                )

            # Download the audio from the temporary URL (valid ~24h).
            download = requests.get(audio_url, timeout=120)
            download.raise_for_status()

            default_ext = payload["input"].get("format", "wav")
            output_path = Path(
                inputs.get("output_path") or f"dashscope_tts.{default_ext}"
            )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(download.content)

            audio_duration = probe_duration(output_path)
            usage = data.get("usage", {})

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"DashScope TTS failed: {self._safe_error(e)}",
            )

        result_data = {
            "provider": "dashscope",
            "model": payload["model"],
            "voice": payload["input"]["voice"],
            "language_type": (
                None if is_cosy else payload["input"].get("language_type", "Auto")
            ),
            "text_length": len(inputs["text"]),
            "audio_duration_seconds": (
                round(audio_duration, 2) if audio_duration else None
            ),
            "output": str(output_path),
            "audio_url": audio_url,
            "usage": usage,
        }
        if is_cosy:
            result_data["format"] = payload["input"].get("format", "mp3")
            result_data["sample_rate"] = payload["input"].get("sample_rate")

        return ToolResult(
            success=True,
            data=result_data,
            artifacts=[str(output_path)],
            cost_usd=self.estimate_cost(inputs),
            duration_seconds=round(time.time() - start, 2),
            model=payload["model"],
        )

    def _build_payload(self, inputs: dict[str, Any]) -> dict[str, Any]:
        model = (
            inputs.get("model")
            or os.environ.get("DASHSCOPE_TTS_MODEL")
            or "qwen3-tts-flash"
        )
        if self._is_cosyvoice(model):
            voice = inputs.get("voice") or os.environ.get("DASHSCOPE_TTS_VOICE")
            if not voice:
                raise ValueError(
                    "CosyVoice requires a voice ID. Pass voice or set "
                    "DASHSCOPE_TTS_VOICE."
                )
            input_data: dict[str, Any] = {
                "text": inputs["text"],
                "voice": voice,
                "format": inputs.get("format", "mp3"),
            }
            if inputs.get("sample_rate"):
                input_data["sample_rate"] = int(inputs["sample_rate"])
            return {"model": model, "input": input_data}

        input_data = {
            "text": inputs["text"],
            "voice": inputs.get("voice") or "Cherry",
            "language_type": inputs.get("language_type", "Auto"),
        }
        if inputs.get("instructions"):
            input_data["instructions"] = inputs["instructions"]
            input_data["optimize_instructions"] = True
        return {"model": model, "input": input_data}

    @staticmethod
    def _is_cosyvoice(model: str) -> bool:
        return model.startswith("cosyvoice")

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).replace(
            os.environ.get("DASHSCOPE_API_KEY", ""), "[redacted]"
        )
