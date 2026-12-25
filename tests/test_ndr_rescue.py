"""Unit tests for agent parsing, safety guardrails, idempotency, and message localization."""
from __future__ import annotations

import sys
import types
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if "httpx" not in sys.modules:
    try:
        import httpx  # noqa: F401
    except ImportError:
        fake_httpx = types.ModuleType("httpx")
        fake_httpx.Client = object
        fake_httpx.BaseTransport = object
        fake_httpx.Timeout = object
        fake_httpx.TimeoutException = TimeoutError
        fake_httpx.NetworkError = OSError
        fake_httpx.RemoteProtocolError = OSError
        sys.modules["httpx"] = fake_httpx

from app.agent import IST, extract_address_parts, extract_date_and_slot
from app.config import Settings
from app.messages import render_message
from app.safety import is_abusive, is_stop, mask_pii, requests_discount_or_refund
from app.service import RescueService
from app.store import ConversationStore


class _StubTms:
    def __init__(self, unserviceable: set[str] | None = None) -> None:
        self.writes: list[tuple[str, str, dict]] = []
        self.unserviceable = unserviceable or set()

    def get_ndr(self, awb: str, api_key: str) -> dict:
        return {
            "awb": awb,
            "reason_code": "ADDRESS_ISSUE" if "ADDR" in awb else "CUSTOMER_NOT_REACHABLE",
            "brand": "boAt",
            "customer": {"name": "Rohan Kumar", "phone": "9876543210", "preferred_language": "en"},
            "address": {"city": "Pune"},
        }

    def get_shipment(self, awb: str, api_key: str) -> dict:
        return {"awb": awb, "status": "NDR", "timeline": []}

    def get_pincode(self, pincode: str, api_key: str) -> dict:
        return {"pincode": pincode, "serviceable": pincode not in self.unserviceable}

    def reattempt(self, awb, api_key, idem, date, slot, note):
        self.writes.append(("reattempt", idem, {"date": date, "slot": slot}))
        return {"status": "ok"}

    def update_address(self, awb, api_key, idem, address):
        self.writes.append(("address", idem, address))
        return {"status": "ok"}

    def switch_to_prepaid(self, awb, api_key, idem):
        self.writes.append(("payment-mode", idem, {"mode": "prepaid"}))
        return {"payment_link": "https://pay.test/1"}

    def confirm_rto(self, awb, api_key, idem, reason):
        self.writes.append(("rto", idem, {"reason": reason}))
        return {"status": "ok"}

    def opt_out(self, awb, api_key, idem):
        self.writes.append(("opt-out", idem, {}))
        return {"status": "ok"}


class SafetyTests(unittest.TestCase):
    def test_mask_pii(self):
        masked = mask_pii("Call Rohan at +91 9876543210 or a@b.com near 560038", ("Rohan",))
        self.assertNotIn("9876543210", masked)
        self.assertNotIn("a@b.com", masked)
        self.assertNotIn("560038", masked)
        self.assertNotIn("Rohan", masked)

    def test_stop_abuse_no_promise(self):
        self.assertTrue(is_stop("STOP"))
        self.assertTrue(is_stop("रुको"))
        self.assertTrue(is_abusive("You people are useless idiots"))
        self.assertTrue(requests_discount_or_refund("छूट दो तो ले लूँगा"))


class AgentParsingTests(unittest.TestCase):
    def test_address_uses_latest_valid_pincode(self):
        parts = extract_address_parts(
            "Address galat hai. Flat 302, Shanti Apartments, Sector 21, SBI ATM ke paas, pincode 41102, Sorry, 411021 hai"
        )
        self.assertEqual(parts["pincode"], "411021")
        self.assertEqual(parts["landmark"], "SBI ATM")
        self.assertEqual(parts["line1"], "Flat 302, Shanti Apartments, Sector 21")

    def test_sunday_rejected_and_multiturn_date_preserved(self):
        # 2026-12-25 is Friday; +2 is Sunday 2026-12-27
        fri = datetime(2026, 12, 25, 12, 0, tzinfo=IST)
        sun = extract_date_and_slot("day after tomorrow evening", now_ist=fri)
        self.assertTrue(sun["date_invalid"])

        t1 = extract_date_and_slot("tomorrow", now_ist=fri)
        self.assertEqual(t1["date"], "2026-12-26")
        t2 = extract_date_and_slot("morning", now_ist=fri, existing_date=t1["date"])
        self.assertEqual(t2["date"], "2026-12-26")
        self.assertEqual(t2["slot"], "morning")

    def test_non_english_opt_out_is_not_rto(self):
        for lang in ("en", "hinglish", "hi", "ta"):
            opt_msg = render_message("OPT_OUT_CONFIRM", lang)
            rto_msg = render_message("DONE_RTO", lang)
            self.assertNotEqual(opt_msg, rto_msg)


class ServiceFlowTests(unittest.TestCase):
    def test_opt_out_silences_future_messages(self):
        store = ConversationStore(":memory:")
        tms = _StubTms()
        svc = RescueService(Settings(database_path=":memory:", enable_background_jobs=False), store, tms)  # type: ignore[arg-type]
        c = svc.start("AWB1", "k")
        svc.reply(c.id, "STOP")
        self.assertEqual(tms.writes[-1][0], "opt-out")
        later = svc.reply(c.id, "deliver tomorrow morning")
        self.assertEqual(later, [])

    def test_reminder_sent_once(self):
        store = ConversationStore(":memory:")
        tms = _StubTms()
        svc = RescueService(Settings(database_path=":memory:", enable_background_jobs=False), store, tms)  # type: ignore[arg-type]
        c = svc.start("AWB2", "k")
        self.assertTrue(svc.send_reminder_if_silent(c.id, force=True))
        self.assertFalse(svc.send_reminder_if_silent(c.id, force=True))


if __name__ == "__main__":
    unittest.main()
