"""Environment-driven application configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return int(raw)


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return float(raw)


@dataclass(frozen=True)
class Settings:
    port: int = _int("PORT", 8080)
    database_path: str = os.getenv("DATABASE_PATH", "./data/ndr_rescue.db")
    tms_base_url: str = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net").rstrip("/")
    tms_api_key: str = os.getenv("TMS_API_KEY", "")
    tms_requests_per_minute: int = max(1, _int("TMS_REQUESTS_PER_MINUTE", 27))
    tms_per_page: int = max(1, min(100, _int("TMS_PER_PAGE", 50)))
    tms_timeout_seconds: float = max(1.0, _float("TMS_TIMEOUT_SECONDS", 10.0))
    eval_enabled: bool = _bool("EVAL_ENABLED", True)
    webhook_token: str = os.getenv("WEBHOOK_TOKEN", "")
    webhook_public_url: str = os.getenv("TMS_WEBHOOK_URL", "")
    reminder_delay_minutes: int = max(1, _int("REMINDER_DELAY_MINUTES", 30))
    reminder_check_interval_seconds: int = max(1, _int("REMINDER_CHECK_INTERVAL_SECONDS", 60))
    poll_interval_seconds: int = max(5, _int("NDR_POLL_INTERVAL_SECONDS", 300))
    enable_background_jobs: bool = _bool("ENABLE_BACKGROUND_JOBS", True)
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    openai_input_cost_per_1k_inr: float = _float("OPENAI_INPUT_COST_PER_1K_INR", 0.013)
    openai_output_cost_per_1k_inr: float = _float("OPENAI_OUTPUT_COST_PER_1K_INR", 0.052)
    voice_webhook_url: str = os.getenv("VOICE_WEBHOOK_URL", "")


def load_settings() -> Settings:
    return Settings(
        port=_int("PORT", 8080),
        database_path=os.getenv("DATABASE_PATH", "./data/ndr_rescue.db"),
        tms_base_url=os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net").rstrip("/"),
        tms_api_key=os.getenv("TMS_API_KEY", ""),
        tms_requests_per_minute=max(1, _int("TMS_REQUESTS_PER_MINUTE", 27)),
        tms_per_page=max(1, min(100, _int("TMS_PER_PAGE", 50))),
        tms_timeout_seconds=max(1.0, _float("TMS_TIMEOUT_SECONDS", 10.0)),
        eval_enabled=_bool("EVAL_ENABLED", True),
        webhook_token=os.getenv("WEBHOOK_TOKEN", ""),
        webhook_public_url=os.getenv("TMS_WEBHOOK_URL", ""),
        reminder_delay_minutes=max(1, _int("REMINDER_DELAY_MINUTES", 30)),
        reminder_check_interval_seconds=max(1, _int("REMINDER_CHECK_INTERVAL_SECONDS", 60)),
        poll_interval_seconds=max(5, _int("NDR_POLL_INTERVAL_SECONDS", 300)),
        enable_background_jobs=_bool("ENABLE_BACKGROUND_JOBS", True),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        openai_input_cost_per_1k_inr=_float("OPENAI_INPUT_COST_PER_1K_INR", 0.013),
        openai_output_cost_per_1k_inr=_float("OPENAI_OUTPUT_COST_PER_1K_INR", 0.052),
        voice_webhook_url=os.getenv("VOICE_WEBHOOK_URL", ""),
    )
