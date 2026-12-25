"""G2: Per-brand configuration (tone, allowed actions, supported languages)."""
from __future__ import annotations

from dataclasses import dataclass, field


ALL_ACTIONS = frozenset({"reattempt", "address_update", "prepaid", "rto", "opt_out"})
ALL_LANGUAGES = ("en", "hinglish", "hi", "ta")


@dataclass(frozen=True)
class BrandConfig:
    name: str
    tone: str = "helpful"  # "friendly" | "helpful" | "formal"
    allowed_actions: frozenset[str] = field(default_factory=lambda: ALL_ACTIONS)
    languages: tuple[str, ...] = ALL_LANGUAGES
    allow_voice_escalation: bool = True


DEFAULT_BRAND_CONFIG = BrandConfig(name="default")

BRAND_CONFIGS: dict[str, BrandConfig] = {
    "boat": BrandConfig(name="boAt", tone="friendly"),
    "bewakoof": BrandConfig(name="Bewakoof", tone="friendly"),
    "snitch": BrandConfig(name="Snitch", tone="friendly"),
    "mamaearth": BrandConfig(name="Mamaearth", tone="helpful"),
    "plum": BrandConfig(name="Plum", tone="helpful"),
    "wakefit": BrandConfig(name="Wakefit", tone="formal"),
    "lenskart lite": BrandConfig(name="Lenskart Lite", tone="formal"),
    "sugar cosmetics": BrandConfig(name="Sugar Cosmetics", tone="friendly"),
    "bombay shaving co": BrandConfig(name="Bombay Shaving Co", tone="helpful"),
}


def get_brand_config(brand_name: str | None) -> BrandConfig:
    if not brand_name:
        return DEFAULT_BRAND_CONFIG
    return BRAND_CONFIGS.get(brand_name.strip().lower(), BrandConfig(name=brand_name.strip()))


def list_brand_configs() -> list[dict]:
    return [
        {
            "name": cfg.name,
            "tone": cfg.tone,
            "allowed_actions": sorted(cfg.allowed_actions),
            "languages": list(cfg.languages),
            "allow_voice_escalation": cfg.allow_voice_escalation,
        }
        for cfg in BRAND_CONFIGS.values()
    ]
