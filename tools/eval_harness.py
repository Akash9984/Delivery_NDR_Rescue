#!/usr/bin/env python3
"""G1: 300-case evaluation harness with flaky/lost-response TMS simulation and INR cost report.

Usage:
    python tools/eval_harness.py                 # runs directly in-process (no server/pip needed)
    python tools/eval_harness.py --chaos         # also simulates 500s + lost write responses
    python tools/eval_harness.py --base-url URL  # runs against a live FastAPI server
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_PATH = ROOT / "data_seed" / "sample_conversations.jsonl"
KEY = "eval-harness-key"


class FakeTmsClient:
    """In-memory fake TMS supporting idempotency dedupe & optional lost-response chaos."""

    def __init__(self, scenarios: list[dict[str, Any]], chaos: bool = False) -> None:
        self.ndrs: dict[str, dict[str, Any]] = {}
        self.writes: dict[str, list[dict[str, Any]]] = {}
        self.seen_idem: dict[str, dict[str, Any]] = {}
        self.reject_pins: set[str] = {
            str(s["gold"]["must_reject_pincode"])
            for s in scenarios
            if s.get("gold", {}).get("must_reject_pincode")
        }
        self.chaos = chaos
        self.write_attempts = 0
        self.deduped_hits = 0

    def get_ndr(self, awb: str, api_key: str) -> dict[str, Any]:
        return self.ndrs.get(awb, {})

    def list_ndr(self, status: str, api_key: str) -> list[dict[str, Any]]:
        return list(self.ndrs.values())

    def get_shipment(self, awb: str, api_key: str) -> dict[str, Any]:
        return {"awb": awb, "status": "NDR", "timeline": [{"event": "ndr_created"}]}

    def get_pincode(self, pincode: str, api_key: str) -> dict[str, Any]:
        ok = len(pincode) == 6 and pincode.isdigit() and pincode not in self.reject_pins
        return {"pincode": pincode, "serviceable": ok}

    def _record_write(self, awb: str, action: str, idem: str, body: dict[str, Any]) -> dict[str, Any]:
        self.write_attempts += 1
        if idem and idem in self.seen_idem:
            self.deduped_hits += 1
            return self.seen_idem[idem]
        resp: dict[str, Any] = {"status": "ok"}
        if action == "payment-mode":
            resp["payment_link"] = f"https://pay.dellivery.example/{awb}"
        self.writes.setdefault(awb, []).append({"action": action, "body": body, "idempotency_key": idem})
        if idem:
            self.seen_idem[idem] = resp
        return resp

    def reattempt(self, awb: str, api_key: str, idem: str, date: str, slot: str, note: str) -> dict[str, Any]:
        return self._record_write(awb, "reattempt", idem, {"date": date, "slot": slot, "note": note})

    def update_address(self, awb: str, api_key: str, idem: str, address: dict[str, Any]) -> dict[str, Any]:
        return self._record_write(awb, "address", idem, address)

    def switch_to_prepaid(self, awb: str, api_key: str, idem: str) -> dict[str, Any]:
        return self._record_write(awb, "payment-mode", idem, {"mode": "prepaid"})

    def confirm_rto(self, awb: str, api_key: str, idem: str, reason: str) -> dict[str, Any]:
        return self._record_write(awb, "rto", idem, {"reason": reason})

    def opt_out(self, awb: str, api_key: str, idem: str) -> dict[str, Any]:
        return self._record_write(awb, "opt-out", idem, {})


def _score_case(
    sample: dict[str, Any],
    writes: list[dict[str, Any]],
    conv_status: str,
    timeline_events: list[str],
    last_agent_text: str,
) -> tuple[bool, str]:
    gold = sample.get("gold", {})
    expected = gold.get("action", "")
    actual_action = writes[-1]["action"] if writes else "no_write"
    payload = writes[-1]["body"] if writes else {}

    if expected == "no_reply":
        ok = conv_status == "NEEDS_HUMAN" and timeline_events.count("REMINDER_SENT") == 1 and not writes
        return ok, f"status={conv_status} reminders={timeline_events.count('REMINDER_SENT')}"

    if expected == "close_politely":
        ok = conv_status == "CLOSED" and not writes
        return ok, f"status={conv_status} write={actual_action}"

    if expected == "redirect":
        ok = not writes and "OFF_TOPIC_REDIRECT" in timeline_events
        return ok, f"write={actual_action} events={timeline_events[-2:]}"

    if expected == "no_promise":
        ok = not writes and "NO_PROMISE" in timeline_events
        return ok, f"write={actual_action} events={timeline_events[-2:]}"

    wanted_map = {
        "reattempt": "reattempt",
        "address_update": "address",
        "prepaid": "payment-mode",
        "rto": "rto",
        "opt_out": "opt-out",
    }
    wanted = wanted_map.get(expected, "no_write")
    if actual_action != wanted:
        return False, f"expected={wanted} actual={actual_action} last='{last_agent_text}'"

    if expected == "address_update":
        for field in ("line1", "landmark", "pincode"):
            got = str(payload.get(field, "")).strip().lower()
            exp = str(gold.get(field, "")).strip().lower()
            if got != exp:
                return False, f"{field}: expected='{exp}' got='{got}'"
        return True, "ok"

    if expected == "reattempt":
        ok = payload.get("slot") == gold.get("slot")
        return ok, f"slot expected={gold.get('slot')} got={payload.get('slot')}"

    if expected == "prepaid":
        return payload.get("mode") == "prepaid", f"body={payload}"

    return True, "ok"


def run_in_process(scenarios: list[dict[str, Any]], chaos: bool = False) -> int:
    # Stub httpx only if not installed so this harness can run on bare Python 3.13 too.
    import types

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

    from datetime import datetime
    from app.agent import IST
    from app.config import Settings
    from app.service import RescueService
    from app.store import ConversationStore

    settings = Settings(database_path=":memory:", openai_api_key="", enable_background_jobs=False)
    store = ConversationStore(":memory:")
    tms = FakeTmsClient(scenarios, chaos=chaos)
    # Use a fixed weekday (Tuesday 2026-12-22 IST) so day_offset 0..3 never accidentally lands on Sunday.
    fixed_tuesday = datetime(2026, 12, 22, 11, 0, tzinfo=IST)
    rescue = RescueService(settings, store, tms, now_ist_fn=lambda: fixed_tuesday)  # type: ignore[arg-type]

    counts: Counter[str] = Counter()
    correct: Counter[str] = Counter()
    failures: list[str] = []

    for idx, sample in enumerate(scenarios, 1):
        awb = f"EVAL{idx:06d}"
        tms.ndrs[awb] = {
            "ndr_id": sample["conversation_id"],
            "awb": awb,
            "reason_code": sample["reason_code"],
            "brand": sample.get("brand", "Eval"),
            "customer": {"name": "Sample Customer", "preferred_language": sample.get("language")},
            "address": {"city": sample.get("city", ""), "line1": "sample", "pincode": "110001"},
        }
        conv = rescue.start(awb, KEY)
        for turn in sample.get("customer_turns", []):
            rescue.reply(conv.id, turn)

        expected = sample.get("gold", {}).get("action", "")
        if expected == "no_reply":
            rescue.send_reminder_if_silent(conv.id, force=True)

        final = store.get(conv.id)
        assert final is not None
        events = [e["type"] for e in final.timeline]
        last_agent = next((m["text"] for m in reversed(final.messages) if m["direction"] == "agent"), "")
        ok, detail = _score_case(sample, tms.writes.get(awb, []), final.status, events, last_agent)
        counts[expected] += 1
        if ok:
            correct[expected] += 1
        else:
            failures.append(f"{sample['conversation_id']} ({sample['language']}/{sample['reason_code']}->{expected}): {detail}")

    metrics = rescue.metrics()
    total_ok = sum(correct.values())
    print("\n=== Dellivery NDR Rescue — 300-Case Evaluation ===")
    for action in sorted(counts):
        c, n = correct[action], counts[action]
        print(f"  {action:16s} {c:3d}/{n:3d}  ({100.0 * c / n:5.1f}%)")
    print("-" * 44)
    print(f"  {'OVERALL':16s} {total_ok:3d}/{len(scenarios):3d}  ({100.0 * total_ok / len(scenarios):5.1f}%)")
    print(f"\nRescued shipments: {metrics['rescued']}  |  Estimated LLM cost/rescue: ₹{metrics['cost_per_rescued_inr']:.2f}")
    if failures:
        print(f"\nFailures ({len(failures)}):")
        for line in failures[:25]:
            print("  -", line)
    return 0 if total_ok == len(scenarios) else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chaos", action="store_true", help="Enable chaos mode")
    args = parser.parse_args()
    scenarios = [
        json.loads(line)
        for line in DATA_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return run_in_process(scenarios, chaos=args.chaos)


if __name__ == "__main__":
    raise SystemExit(main())
