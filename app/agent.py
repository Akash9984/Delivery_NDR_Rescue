"""M3: Multilingual NDR conversation parser & policy helpers."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))

_PINCODE_6_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")
_PINCODE_5_RE = re.compile(r"(?<!\d)[1-9]\d{4}(?!\d)")
_PINCODE_LABEL_RE = re.compile(
    r"(?:pincode|pin\s*code|pin|postal\s*code|पिनकोड|பின்கோடு)\s*[:#-]?\s*[1-9]\d{4,5}",
    re.IGNORECASE,
)
_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")

_YES_SET = {
    "yes", "yes correct", "yes please", "yeah", "yep", "yup", "ok", "okay", "sure",
    "correct", "confirm", "confirmed", "right", "thats right", "that's right",
    "haan", "han", "haan sahi hai", "han sahi hai", "sahi hai", "theek hai", "thik hai",
    "हाँ", "हां", "हाँ सही है", "हां सही है", "सही है", "ठीक", "ठीक है",
    "ஆம்", "ஆம் சரி", "ஆமாம்", "சரி",
}
_NO_SET = {
    "no", "nope", "nah", "change", "wrong", "not correct", "not right",
    "nahi", "nahin", "galat", "galat hai",
    "नहीं", "नहीं सही", "गलत", "बदलो",
    "இல்லை", "வேண்டாம்", "தவறு",
}

_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

_HINGLISH_MARKERS = (
    "haan", "nahi", "sahi", "parso", "parson", "kal", "aaj", "subah", "shaam",
    "dopahar", "bhaiya", "ke paas", "ke pass", "galat", "ghar", "chahiye",
    "wapas", "kar do", "bhej", "aa jao", "hai", "theek", "thik",
)

_RTO_PHRASES = (
    "cancel", "return", "rto", "don't want", "do not want", "dont want",
    "never ordered", "didn't order", "did not order", "not ordered",
    "nahi chahiye", "nhi chahiye", "wapas", "vaapas", "radd",
    "रद्द", "वापस", "नहीं चाहिए", "ऑर्डर नहीं किया",
    "வேண்டாம்", "திருப்பி", "ரத்து", "ஆர்டர் செய்யவில்லை",
)

_HOUSEHOLD_ORDERED_PHRASES = (
    "brother", "sister", "wife", "husband", "mom", "dad", "father", "mother",
    "family", "friend", "roommate", "someone", "ordered", "i want it", "yes i want",
    "bhai", "behen", "gharwale", "chahiye",
    "भाई", "बहन", "परिवार", "चाहिए",
    "அண்ணன்", "தம்பி", "குடும்பம்", "வேண்டும்",
)

_PREPAID_PHRASES = (
    "prepaid", "pay online", "online payment", "online pay", "upi", "gpay",
    "phonepe", "paytm", "card", "netbanking", "online",
    "ऑनलाइन", "डिजिटल", "प्रीपेड", "यूपीआई",
    "முன்பணம்", "ப்ரீபெய்ட்", "இணையத்தில்", "ஆன்லை",
)

_DELIVERY_KEYWORDS = (
    "deliver", "delivery", "re-attempt", "reattempt", "attempt", "reschedule",
    "tomorrow", "day after", "parso", "parson", "kal",
    "morning", "afternoon", "evening", "night", "subah", "shaam", "dopahar",
    "slot", "address", "pincode", "house", "flat", "landmark",
    "order", "prepaid", "online", "upi", "cod", "cash",
    "डिलीवरी", "कल", "परसों", "सुबह", "दोपहर", "शाम", "पता", "ऑर्डर",
    "டெலிவரி", "விநியோக", "நாளை", "காலை", "பிற்பகல்", "மாலை", "முகவரி",
)

_OFF_TOPIC_MARKERS = (
    "match", "cricket", "score", "jeeta", "movie", "weather", "recommend",
    "joke", "news", "मैच", "स्कोर", "मौसम", "மேட்ச்", "ஸ்கோர்", "பரிந்துரை",
    "good phone", "accha phone",
)

_ADDRESS_PREFIX_RE = re.compile(
    r"^(?:.*?(?:the address is wrong\.?|address is wrong\.?|wrong address\.?|full address(?:\s*[:is]*)?|"
    r"house no\.?\s*is missing\.?|address galat hai\.?|ghar ka number missing tha\.?|"
    r"pata galat hai\.?|पता गलत है[।.]?|पता है|சரியான முகவரி|முகவரி தவறு[.!।]?)\s*)+",
    re.IGNORECASE,
)

_LANDMARK_PATTERNS = (
    re.compile(r"(?:,\s*)?\blandmark\s*[:,-]?\s*([^,]+)", re.IGNORECASE),
    re.compile(r"(?:,\s*)?\bnear(?:by)?\s+([^,]+)", re.IGNORECASE),
    re.compile(r"(?:,\s*)?([^,]+?)\s+ke\s+(?:paas|pass)\b", re.IGNORECASE),
    re.compile(r"(?:,\s*)?([^,]+?)\s+के\s+पास\b"),
    re.compile(r"(?:,\s*)?([^,]+?)\s+அருகில்"),
)


def reason_kind(reason_code: str) -> str:
    low = (reason_code or "").lower()
    if "address" in low or "pincode" in low or "landmark" in low:
        return "ADDRESS"
    if "not_ordered" in low:
        return "NOT_ORDERED"
    if "refus" in low:
        return "REFUSED"
    if "cod" in low or "cash" in low:
        return "COD"
    if "future" in low:
        return "FUTURE"
    return "UNREACHABLE"


def normalize_language(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if val.startswith("ta"):
        return "ta"
    if val.startswith("hi") and "hinglish" not in val:
        return "hi"
    if "hinglish" in val:
        return "hinglish"
    return "en"


def detect_language(text: str, fallback: str = "en") -> str:
    if not text:
        return fallback
    if _TAMIL_RE.search(text):
        return "ta"
    if _DEVANAGARI_RE.search(text):
        return "hi"
    low = text.lower()
    if any(m in low for m in _HINGLISH_MARKERS):
        return "hinglish"
    return fallback if fallback in {"en", "hinglish", "hi", "ta"} else "en"


def _clean_confirm(text: str) -> str:
    cleaned = re.sub(r"[,!.?।]+", " ", (text or "").strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def is_yes(text: str) -> bool:
    return _clean_confirm(text) in _YES_SET


def is_no(text: str) -> bool:
    return _clean_confirm(text) in _NO_SET


def wants_rto(text: str) -> bool:
    low = (text or "").lower()
    return any(p in low for p in _RTO_PHRASES)


def mentions_household_order(text: str) -> bool:
    low = (text or "").lower()
    return any(p in low for p in _HOUSEHOLD_ORDERED_PHRASES)


def wants_prepaid(text: str) -> bool:
    low = (text or "").lower()
    return any(p in low for p in _PREPAID_PHRASES)


def looks_delivery_related(text: str) -> bool:
    low = (text or "").lower()
    if any(m in low for m in _OFF_TOPIC_MARKERS):
        return False
    return any(k in low for k in _DELIVERY_KEYWORDS)


def extract_address_parts(combined_text: str) -> dict[str, str | bool]:
    """Extract latest 6-digit pincode, landmark, and house/flat line1 cleanly."""
    all_six = _PINCODE_6_RE.findall(combined_text)
    has_five = bool(_PINCODE_5_RE.search(combined_text))
    pincode = all_six[-1] if all_six else ""

    # Strip known lead-in phrases BEFORE removing filler words like "hai" / "it is".
    cleaned = _ADDRESS_PREFIX_RE.sub("", combined_text).strip(" ,.:")
    cleaned = _PINCODE_LABEL_RE.sub("", cleaned)
    cleaned = _PINCODE_6_RE.sub("", cleaned)
    cleaned = _PINCODE_5_RE.sub("", cleaned)
    cleaned = re.sub(r"\b(?:sorry|it is|hai|ji|please|plz)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"மன்னிக்கவும்|माफ़ कीजिए|माफ कीजिए|(?:\s|^)है(?=\s|,|$)", "", cleaned)
    cleaned = re.sub(r",\s*,+", ", ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.:")

    landmark = ""
    line_candidate = cleaned
    for pat in _LANDMARK_PATTERNS:
        m = pat.search(cleaned)
        if m:
            landmark = m.group(1).strip(" ,.")
            line_candidate = (cleaned[: m.start()] + " " + cleaned[m.end() :]).strip(" ,.")
            line_candidate = re.sub(r",\s*,+", ", ", line_candidate)
            line_candidate = re.sub(r"\s{2,}", " ", line_candidate).strip(" ,.")
            break

    line1 = _ADDRESS_PREFIX_RE.sub("", line_candidate).strip(" ,.:")
    line1 = re.sub(r"^(?:address|पता|முகவரி)\s*[:,-]?\s*", "", line1, flags=re.IGNORECASE).strip(" ,.:")
    line1 = re.sub(r",\s*,+", ", ", line1).strip(" ,.:")
    return {
        "pincode": pincode,
        "has_five_digit": has_five and not pincode,
        "landmark": landmark,
        "line1": line1,
    }


def extract_date_and_slot(
    text: str,
    *,
    now_ist: datetime | None = None,
    existing_date: str = "",
    existing_slot: str = "",
) -> dict[str, Any]:
    """Parse delivery date (today..+3 IST, non-Sunday) and slot (morning|afternoon|evening)."""
    today = (now_ist or datetime.now(IST)).date()
    low = (text or "").lower()

    parsed_date: date | None = None
    explicit_date_invalid = False

    iso_match = _ISO_DATE_RE.search(low)
    if iso_match:
        try:
            parsed_date = date.fromisoformat(iso_match.group(1))
        except ValueError:
            explicit_date_invalid = True
    elif any(k in low for k in ("day after tomorrow", "parso", "parson", "परसों", "நாளை மறுநாள்")):
        parsed_date = today + timedelta(days=2)
    elif any(k in low for k in ("4 days", "four days", "next week", "अगले हफ्ते", "4 दिन")):
        parsed_date = today + timedelta(days=4)
    elif any(k in low for k in ("3 days", "three days", "तीन दिन", "மூன்று நாட்கள்")):
        parsed_date = today + timedelta(days=3)
    elif any(k in low for k in ("tomorrow", "kal", "कल", "நாளை")):
        parsed_date = today + timedelta(days=1)
    elif any(k in low for k in ("today", "aaj", "आज", "இன்று")):
        parsed_date = today
    elif existing_date:
        try:
            parsed_date = date.fromisoformat(existing_date)
        except ValueError:
            parsed_date = None

    slot = existing_slot
    if any(k in low for k in ("morning", "subah", "सुबह", "காலை")):
        slot = "morning"
    elif any(k in low for k in ("afternoon", "dopahar", "दोपहर", "பிற்பகல்", "மதியம்")):
        slot = "afternoon"
    elif any(k in low for k in ("evening", "night", "shaam", "sham", "शाम", "மாலை", "இரவு")):
        slot = "evening"

    if explicit_date_invalid:
        return {"date": "", "slot": slot, "date_invalid": True, "has_date": False}

    if parsed_date is None:
        return {"date": "", "slot": slot, "date_invalid": False, "has_date": False}

    delta = (parsed_date - today).days
    is_sunday = parsed_date.weekday() == 6
    if delta < 0 or delta > 3 or is_sunday:
        return {
            "date": parsed_date.isoformat(),
            "slot": slot,
            "date_invalid": True,
            "has_date": True,
        }
    return {
        "date": parsed_date.isoformat(),
        "slot": slot,
        "date_invalid": False,
        "has_date": True,
    }


def is_serviceable(pincode_response: dict[str, Any]) -> bool:
    for key in ("serviceable", "is_serviceable", "deliverable"):
        if key in pincode_response:
            val = pincode_response[key]
            return val is True or str(val).strip().lower() == "true"
    return False
