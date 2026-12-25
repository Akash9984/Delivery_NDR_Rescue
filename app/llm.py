"""Optional OpenAI intent classifier with strict PII masking and INR cost tracking."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import httpx

from app.config import Settings
from app.safety import mask_pii

logger = logging.getLogger(__name__)

# Only generic non-PII intent vocabulary is ever forwarded to the LLM.
_SAFE_TERMS = frozenset({
    "delivery", "deliver", "attempt", "reattempt", "time", "date", "slot",
    "tomorrow", "today", "morning", "afternoon", "evening", "night", "day",
    "after", "address", "house", "flat", "landmark", "pincode", "pin", "code",
    "order", "cancel", "return", "prepaid", "online", "payment", "upi", "cod",
    "cash", "help", "please", "yes", "no", "confirm", "score", "cricket",
    "match", "movie", "weather", "recommend", "phone", "joke", "news",
    "haan", "nahi", "kal", "parso", "subah", "shaam", "dopahar", "aaj", "sahi",
    "डिलीवरी", "कल", "परसों", "सुबह", "दोपहर", "शाम", "हाँ", "नहीं", "मैच", "स्कोर", "मदद",
    "நாளை", "காலை", "மாலை", "மதியம்", "விநியோகம்", "ஆம்", "இல்லை", "மேட்ச்", "ஸ்கோர்",
})
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


@dataclass
class IntentResult:
    label: str  # "DELIVERY" | "OTHER"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_inr: float = 0.0
    used_llm: bool = False


class SafeIntentClassifier:
    """Strictly read-only LLM hint. Cannot choose or execute TMS actions."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.enabled = bool(settings.openai_api_key.strip())

    def classify(self, text: str, extra_pii: tuple[str, ...] = ()) -> IntentResult:
        if not self.enabled or not text:
            return IntentResult(label="OTHER")
        masked = mask_pii(text, extra_pii)
        safe_words = []
        seen = set()
        for token in _WORD_RE.findall(masked):
            low = token.lower()
            if low in _SAFE_TERMS and low not in seen:
                seen.add(low)
                safe_words.append(low)
        if not safe_words:
            return IntentResult(label="OTHER")
        safe_prompt = " ".join(safe_words)
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                    json={
                        "model": self.settings.openai_model,
                        "temperature": 0,
                        "max_tokens": 5,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "Classify whether the tokens relate to parcel delivery. "
                                    "Reply with exactly one word: DELIVERY or OTHER."
                                ),
                            },
                            {"role": "user", "content": safe_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            usage = data.get("usage", {})
            p_tok = int(usage.get("prompt_tokens", 0))
            c_tok = int(usage.get("completion_tokens", 0))
            cost = (
                (p_tok / 1000.0) * self.settings.openai_input_cost_per_1k_inr
                + (c_tok / 1000.0) * self.settings.openai_output_cost_per_1k_inr
            )
            content = (
                data.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
                .upper()
            )
            label = "DELIVERY" if content.startswith("DELIVERY") else "OTHER"
            return IntentResult(
                label=label,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                cost_inr=cost,
                used_llm=True,
            )
        except Exception as exc:
            logger.warning("Optional LLM intent classifier failed: %s", type(exc).__name__)
            return IntentResult(label="OTHER")
