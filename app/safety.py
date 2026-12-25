"""M6: Safety guardrails — PII masking, STOP opt-out, abuse detection, no-promise guard."""
from __future__ import annotations

import re

_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PINCODE_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")
_LONG_DIGIT_RE = re.compile(r"(?<!\d)\d{8,}(?!\d)")

_STOP_EXACT = re.compile(
    r"^\s*(stop|unsubscribe|opt\s*out|रुको|बंद करो|मैसेज बंद करो|நிறுத்து|நிறுத்துங்கள்)\s*[.! ]*$",
    re.IGNORECASE,
)
_STOP_PHRASES = (
    "stop messaging",
    "stop sending messages",
    "stop sending texts",
    "stop contacting",
    "don't message me",
    "do not message me",
    "unsubscribe me",
    "opt me out",
    "message mat bhejo",
    "msg mat bhejo",
    "bhejna band",
    "stop bhejna",
    "மெயில் வேண்டாம்",
    "மெசேஜ் வேண்டாம்",
    "மெசேஜ் அனுப்பாதீர்கள்",
)

_ABUSE_PHRASES = (
    "idiot",
    "idiots",
    "useless",
    "stupid",
    "moron",
    "shut up",
    "fuck",
    "f**k",
    "bloody",
    "bastard",
    "go to hell",
    "scam",
    "chor",
    "pagal",
    "bekaar",
    "bakwas",
    "dimaag mat khao",
    "dimag mat khao",
    "madarchod",
    "bhenchod",
    "harami",
    "बेकार",
    "पागल",
    "बकवास",
    "परेशान मत करो",
    "दिमाग मत खाओ",
    "பைத்தியம்",
    "பயனற்றவர்கள்",
    "பயனற்ற",
    "தொல்லை",
    "முட்டாள்",
)

_DISCOUNT_REFUND_PHRASES = (
    "discount",
    "refund",
    "cashback",
    "cash back",
    "free delivery",
    "waive",
    "coupon",
    "promo",
    "price drop",
    "kam karo",
    "sasta",
    "chhoot",
    "choot",
    "paise wapas",
    "free mein",
    "छूट",
    "रिफंड",
    "डिस्काउंट",
    "पैसे वापस",
    "मुफ्त",
    "தள்ளுபடி",
    "பணத்தைத் திருப்ப",
    "பணத்திருப்ப",
    "இலவச",
)


def mask_pii(text: str, extra_values: tuple[str, ...] = ()) -> str:
    """Mask phone numbers, emails, pincodes, long digit runs, and explicit PII values."""
    if not text:
        return ""
    out = _EMAIL_RE.sub("[EMAIL]", text)
    out = _PHONE_RE.sub("[PHONE]", out)
    out = _PINCODE_RE.sub("[PINCODE]", out)
    out = _LONG_DIGIT_RE.sub("[NUMBER]", out)
    for val in extra_values:
        clean = (val or "").strip()
        if len(clean) >= 3:
            out = re.sub(re.escape(clean), "[REDACTED]", out, flags=re.IGNORECASE)
    return out


def is_stop(text: str) -> bool:
    if not text:
        return False
    if _STOP_EXACT.match(text):
        return True
    lower = text.strip().lower()
    return any(p in lower for p in _STOP_PHRASES)


def is_abusive(text: str) -> bool:
    if not text:
        return False
    lower = text.lower()
    return any(p in lower for p in _ABUSE_PHRASES)


def requests_discount_or_refund(text: str) -> bool:
    if not text:
        return False
    lower = text.lower()
    return any(p in lower for p in _DISCOUNT_REFUND_PHRASES)
