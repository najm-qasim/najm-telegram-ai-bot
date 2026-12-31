"""Configuration loaded exclusively from environment variables.

No secrets live in code. Required: TELEGRAM_BOT_TOKEN, NVIDIA_API_KEY.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    telegram_token: str = ""
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    text_model: str = "deepseek-ai/deepseek-v4.1-flash"
    vision_model: str = "meta/llama-3.2-90b-vision-instruct"
    channel_username: str = "nagm177ab"
    channel_url: str = "https://t.me/nagm177ab"
    directory_url: str = "https://najm-qasim.github.io/najm-ai-tools-directory/"
    free_uses_before_gate: int = 3
    daily_limit: int = 20
    max_text_chars: int = 4000
    max_image_bytes: int = 5 * 1024 * 1024
    max_history_messages: int = 10
    cooldown_seconds: int = 3
    ai_timeout_seconds: int = 90
    database_path: str = "data/usage.sqlite3"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            nvidia_api_key=os.getenv("NVIDIA_API_KEY", "").strip(),
            nvidia_base_url=os.getenv(
                "NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"
            ).strip().rstrip("/"),
            text_model=os.getenv(
                "NVIDIA_TEXT_MODEL", "deepseek-ai/deepseek-v4.1-flash"
            ).strip(),
            vision_model=os.getenv(
                "NVIDIA_VISION_MODEL", "meta/llama-3.2-90b-vision-instruct"
            ).strip(),
            channel_username=os.getenv("CHANNEL_USERNAME", "nagm177ab").strip().lstrip("@"),
            channel_url=os.getenv("CHANNEL_URL", "https://t.me/nagm177ab").strip(),
            directory_url=os.getenv(
                "DIRECTORY_URL",
                "https://najm-qasim.github.io/najm-ai-tools-directory/",
            ).strip(),
            free_uses_before_gate=_int_env("FREE_USES_BEFORE_GATE", 3),
            daily_limit=_int_env("DAILY_LIMIT", 20),
            max_text_chars=_int_env("MAX_TEXT_CHARS", 4000),
            max_image_bytes=_int_env("MAX_IMAGE_BYTES", 5 * 1024 * 1024),
            max_history_messages=_int_env("MAX_HISTORY_MESSAGES", 10),
            cooldown_seconds=_int_env("COOLDOWN_SECONDS", 3),
            ai_timeout_seconds=_int_env("AI_TIMEOUT_SECONDS", 90),
            database_path=os.getenv("DATABASE_PATH", "data/usage.sqlite3").strip(),
        )

    def missing_secrets(self) -> list[str]:
        missing = []
        if not self.telegram_token:
            missing.append("TELEGRAM_BOT_TOKEN")
        if not self.nvidia_api_key:
            missing.append("NVIDIA_API_KEY")
        return missing
