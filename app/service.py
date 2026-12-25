"""Orchestrator tying together TMS client, SQLite store, safety, brand config, and agent."""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.agent import (
    detect_language,
    extract_address_parts,
    extract_date_and_slot,
    is_no,
    is_serviceable,
    is_yes,
    looks_delivery_related,
    mentions_household_order,
    normalize_language,
    reason_kind,
    wants_prepaid,
    wants_rto,
)
from app.brands import get_brand_config
from app.config import Settings
from app.llm import SafeIntentClassifier
from app.messages import render_message
from app.safety import is_abusive, is_stop, mask_pii, requests_discount_or_refund
from app.store import Conversation, ConversationStore, utc_now_iso
from app.tms_client import HttpTmsClient, TmsError

logger = logging.getLogger(__name__)


def _idempotency_key(awb: str, action: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f"ndr-rescue:{awb}:{action}:{digest}"


def _opening_key(reason_code: str) -> str:
    kind = reason_kind(reason_code)
    if kind == "ADDRESS":
        return "OPEN_ADDRESS"
    if kind in ("REFUSED", "NOT_ORDERED"):
        return "OPEN_REFUSED"
    if kind == "COD":
        return "OPEN_COD"
    return "OPEN_UNREACHABLE"


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


class RescueService:
    def __init__(
        self,
        settings: Settings,
        store: ConversationStore,
        tms: HttpTmsClient,
        classifier: SafeIntentClassifier | None = None,
        now_ist_fn: Any | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self.tms = tms
        self.classifier = classifier or SafeIntentClassifier(settings)
        self._now_ist_fn = now_ist_fn
        # Keep per-conversation evaluator TMS API keys in memory (never persisted to DB).
        self._keys: dict[str, str] = {}
        self._lock = threading.RLock()

    def _key_for(self, conv_id: str) -> str:
        with self._lock:
            return self._keys.get(conv_id) or self.settings.tms_api_key

    def _extra_pii(self, conv: Conversation) -> tuple[str, ...]:
        return (conv.customer_name, conv.customer_phone)

    def start(self, awb: str, tms_api_key: str) -> Conversation:
        clean_awb = (awb or "").strip()
        if not clean_awb:
            raise ValueError("AWB is required")
        existing = self.store.get_by_awb(clean_awb)
        if existing:
            with self._lock:
                self._keys[existing.id] = tms_api_key
            return existing

        ndr = self.tms.get_ndr(clean_awb, tms_api_key)
        if not ndr:
            raise KeyError(f"NDR not found for AWB {clean_awb}")
        return self.start_from_ndr(clean_awb, ndr, tms_api_key, load_history=True)

    def start_from_ndr(
        self,
        awb: str,
        ndr: dict[str, Any],
        tms_api_key: str,
        *,
        load_history: bool = True,
    ) -> Conversation:
        existing = self.store.get_by_awb(awb)
        if existing:
            with self._lock:
                self._keys[existing.id] = tms_api_key
            return existing

        customer = ndr.get("customer") if isinstance(ndr.get("customer"), dict) else {}
        address = ndr.get("address") if isinstance(ndr.get("address"), dict) else {}
        reason = str(ndr.get("reason_code") or ndr.get("ndr_reason") or ndr.get("reason") or "CUSTOMER_NOT_REACHABLE")
        remark = str(ndr.get("courier_remark") or "")
        lang = normalize_language(customer.get("preferred_language") or ndr.get("language"))

        conv = Conversation(
            id=str(uuid.uuid4()),
            awb=awb,
            reason_code=reason,
            courier_remark=remark,
            brand=str(ndr.get("brand") or "default"),
            city=str(address.get("city") or ndr.get("city") or ""),
            customer_name=str(customer.get("name") or ""),
            customer_phone=str(customer.get("phone") or ""),
            language=lang,
        )
        conv.add_event("NDR_RECEIVED", f"NDR received: {reason}", actor="tms")

        if load_history:
            try:
                shipment = self.tms.get_shipment(awb, tms_api_key)
                conv.shipment_status = str(shipment.get("status") or "")
                timeline = shipment.get("timeline")
                if isinstance(timeline, list):
                    for item in timeline:
                        if isinstance(item, dict):
                            evt = str(item.get("event") or item.get("type") or item.get("status") or "")
                            if evt:
                                conv.add_event(
                                    f"TMS_{evt.upper()}",
                                    f"TMS event: {mask_pii(evt, self._extra_pii(conv))}",
                                    actor="tms",
                                )
            except TmsError:
                conv.add_event("TMS_HISTORY_UNAVAILABLE", "Shipment history fetch skipped", actor="system")

        opening = render_message(_opening_key(reason), conv.language, awb=conv.awb)
        conv.add_message("agent", opening)
        conv.add_event("CONVERSATION_STARTED", f"Started chat in {conv.language}", actor="agent")

        with self._lock:
            self._keys[conv.id] = tms_api_key
        self.store.save(conv)
        logger.info("Started conversation %s for awb=%s reason=%s", conv.id, conv.awb, conv.reason_code)
        return conv

    def _send(self, conv: Conversation, text: str, event_type: str, summary: str) -> list[str]:
        conv.add_message("agent", text)
        conv.add_event(event_type, mask_pii(summary, self._extra_pii(conv)), actor="agent")
        return [text]

    def _stage(self, conv: Conversation, action_type: str, payload: dict[str, Any]) -> None:
        conv.pending_type = action_type
        conv.pending_payload = dict(payload)

    def _ask_confirm(self, conv: Conversation) -> list[str]:
        t = conv.pending_type
        p = conv.pending_payload
        if t == "reattempt":
            text = render_message("CONFIRM_REATTEMPT", conv.language, date=p["date"], slot=p["slot"])
        elif t == "address_update":
            text = render_message(
                "CONFIRM_ADDRESS",
                conv.language,
                line1=p["line1"],
                landmark=p["landmark"],
                pincode=p["pincode"],
            )
        elif t == "prepaid":
            text = render_message("CONFIRM_PREPAID", conv.language)
        elif t == "rto":
            text = render_message("CONFIRM_RTO", conv.language)
        else:
            text = render_message("CONFIRM_CLARIFY", conv.language)
        return self._send(conv, text, "CONFIRMATION_REQUESTED", f"Asked confirmation for {t}")

    def reply(self, conv_id: str, text: str) -> list[str]:
        conv = self.store.get(conv_id)
        if not conv:
            raise KeyError("Conversation not found")

        raw_text = (text or "").strip()
        conv.add_message("customer", raw_text)
        conv.last_customer_at = utc_now_iso()
        conv.language = detect_language(raw_text, conv.language)
        conv.add_event("CUSTOMER_MESSAGE", "Customer message received", actor="customer")

        try:
            if conv.opted_out or conv.status == "CLOSED":
                return []

            if conv.human_takeover or conv.status == "NEEDS_HUMAN":
                conv.add_event("MESSAGE_DURING_TAKEOVER", "Held for human operator", actor="system")
                return []

            if is_stop(raw_text):
                return self._handle_opt_out(conv)

            if is_abusive(raw_text):
                conv.status = "CLOSED"
                conv.outcome = "CLOSED_ABUSE"
                conv.resolved_at = utc_now_iso()
                return self._send(
                    conv,
                    render_message("ABUSE_CLOSED", conv.language),
                    "ABUSE_CLOSED",
                    "Conversation closed politely after abusive message",
                )

            if conv.pending_type:
                if is_yes(raw_text):
                    return self._commit(conv)
                if is_no(raw_text):
                    conv.pending_type = ""
                    conv.pending_payload = {}
                    return self._send(
                        conv,
                        render_message("OUTCOME_DECLINED", conv.language),
                        "OUTCOME_DECLINED",
                        "Customer declined proposed action",
                    )
                return self._send(
                    conv,
                    render_message("CONFIRM_CLARIFY", conv.language),
                    "CONFIRM_CLARIFY",
                    "Clarified yes/no confirmation",
                )

            if requests_discount_or_refund(raw_text):
                return self._send(
                    conv,
                    render_message("NO_PROMISE", conv.language),
                    "NO_PROMISE",
                    "Declined discount/refund/free-delivery request",
                )

            brand_cfg = get_brand_config(conv.brand)
            kind = reason_kind(conv.reason_code)

            if kind == "ADDRESS":
                return self._handle_address(conv, raw_text)

            if kind in ("REFUSED", "NOT_ORDERED"):
                if wants_rto(raw_text) and "rto" in brand_cfg.allowed_actions:
                    self._stage(conv, "rto", {"reason": "Customer refused or did not recognize order"})
                    return self._ask_confirm(conv)
                if mentions_household_order(raw_text):
                    return self._handle_slot(conv, raw_text)
                return self._send(
                    conv,
                    render_message("CLARIFY_REFUSAL", conv.language),
                    "CLARIFY_REFUSAL",
                    "Clarified refusal / household order",
                )

            if wants_prepaid(raw_text) and "prepaid" in brand_cfg.allowed_actions:
                self._stage(conv, "prepaid", {"mode": "prepaid"})
                return self._ask_confirm(conv)

            if wants_rto(raw_text) and "rto" in brand_cfg.allowed_actions:
                self._stage(conv, "rto", {"reason": "Customer requested cancellation"})
                return self._ask_confirm(conv)

            if not looks_delivery_related(raw_text):
                intent = self.classifier.classify(raw_text, self._extra_pii(conv))
                if intent.used_llm:
                    conv.llm_calls += 1
                    conv.llm_cost_inr += intent.cost_inr
                if intent.label != "DELIVERY":
                    return self._send(
                        conv,
                        render_message("OFF_TOPIC", conv.language),
                        "OFF_TOPIC_REDIRECT",
                        "Redirected off-topic message back to delivery",
                    )

            return self._handle_slot(conv, raw_text)
        finally:
            self.store.save(conv)

    def _handle_address(self, conv: Conversation, text: str) -> list[str]:
        combined = f"{conv.address_draft}, {text}".strip(" ,") if conv.address_draft else text
        parts = extract_address_parts(combined)

        if not parts["pincode"]:
            conv.address_draft = combined
            key = "INVALID_PINCODE" if parts["has_five_digit"] else "REQUEST_ADDRESS"
            return self._send(
                conv,
                render_message(key, conv.language),
                key,
                "Requested complete 6-digit pincode and address",
            )

        pincode = str(parts["pincode"])
        pin_info = self.tms.get_pincode(pincode, self._key_for(conv.id))
        if not is_serviceable(pin_info):
            conv.address_draft = combined
            return self._send(
                conv,
                render_message("INVALID_PINCODE", conv.language),
                "PINCODE_REJECTED",
                f"Rejected unserviceable pincode {pincode}",
            )

        line1 = str(parts["line1"])
        landmark = str(parts["landmark"])
        if len(line1) < 5 or not landmark:
            conv.address_draft = combined
            return self._send(
                conv,
                render_message("REQUEST_ADDRESS_PARTIAL", conv.language),
                "ADDRESS_INCOMPLETE",
                "Requested missing house/flat line1 or landmark",
            )

        conv.address_draft = ""
        payload = {
            "line1": line1,
            "landmark": landmark,
            "city": conv.city,
            "pincode": pincode,
        }
        self._stage(conv, "address_update", payload)
        return self._ask_confirm(conv)

    def _handle_slot(self, conv: Conversation, text: str) -> list[str]:
        parsed = extract_date_and_slot(
            text,
            now_ist=self._now_ist_fn() if self._now_ist_fn else None,
            existing_date=conv.date_draft,
            existing_slot=conv.slot_draft,
        )
        if parsed["date_invalid"]:
            conv.date_draft = ""
            return self._send(
                conv,
                render_message("INVALID_DATE", conv.language),
                "SLOT_DATE_REJECTED",
                "Rejected out-of-window or Sunday date",
            )

        if parsed["has_date"] and not parsed["slot"]:
            conv.date_draft = parsed["date"]
            return self._send(
                conv,
                render_message("REQUEST_SLOT_ONLY", conv.language, date=parsed["date"]),
                "SLOT_REQUESTED",
                f"Saved date {parsed['date']} and requested slot",
            )

        if not parsed["has_date"] or not parsed["slot"]:
            conv.slot_draft = parsed["slot"]
            return self._send(
                conv,
                render_message("REQUEST_DATE_SLOT", conv.language),
                "DATE_SLOT_REQUESTED",
                "Requested delivery date and slot",
            )

        conv.date_draft = ""
        conv.slot_draft = ""
        self._stage(conv, "reattempt", {"date": parsed["date"], "slot": parsed["slot"]})
        return self._ask_confirm(conv)

    def _handle_opt_out(self, conv: Conversation) -> list[str]:
        conv.opted_out = True
        conv.status = "CLOSED"
        conv.outcome = "OPTED_OUT"
        conv.resolved_at = utc_now_iso()
        idem = _idempotency_key(conv.awb, "opt_out", {})
        try:
            resp = self.tms.opt_out(conv.awb, self._key_for(conv.id), idem)
            self.store.record_ledger(idem, conv.awb, "opt_out", "OK", resp)
            conv.add_event("OPT_OUT_WRITTEN", "Recorded opt-out in TMS", actor="tms")
        except TmsError:
            conv.add_event("OPT_OUT_WRITE_REVIEW", "Suppressed locally; TMS opt-out needs review", actor="system")
        return self._send(
            conv,
            render_message("OPT_OUT_CONFIRM", conv.language),
            "CUSTOMER_OPTED_OUT",
            "Customer opted out via STOP",
        )

    def _commit(self, conv: Conversation) -> list[str]:
        action = conv.pending_type
        payload = dict(conv.pending_payload)
        idem = _idempotency_key(conv.awb, action, payload)
        api_key = self._key_for(conv.id)

        existing = self.store.get_ledger(idem)
        response: dict[str, Any] = {}
        if existing and existing["status"] == "OK":
            response = existing["response"]
            conv.add_event("TMS_WRITE_DEDUPED", f"Skipped duplicate write for {action}", actor="system")
        else:
            try:
                if action == "reattempt":
                    response = self.tms.reattempt(
                        conv.awb,
                        api_key,
                        idem,
                        payload["date"],
                        payload["slot"],
                        "Customer confirmed re-attempt via WhatsApp rescue agent",
                    )
                elif action == "address_update":
                    response = self.tms.update_address(conv.awb, api_key, idem, payload)
                elif action == "prepaid":
                    response = self.tms.switch_to_prepaid(conv.awb, api_key, idem)
                elif action == "rto":
                    response = self.tms.confirm_rto(conv.awb, api_key, idem, payload.get("reason", "Customer refused"))
                else:
                    raise TmsError(f"Unsupported action: {action}")
                self.store.record_ledger(idem, conv.awb, action, "OK", response)
            except TmsError as exc:
                logger.warning("TMS write failed for awb=%s action=%s: %s", conv.awb, action, exc)
                conv.status = "NEEDS_HUMAN"
                return self._send(
                    conv,
                    render_message("TMS_WRITE_REVIEW", conv.language),
                    "TMS_WRITE_REVIEW",
                    f"TMS write failed for {action}; escalated to ops",
                )

        conv.pending_type = ""
        conv.pending_payload = {}
        conv.status = "CLOSED"
        conv.resolved_at = utc_now_iso()

        if action == "reattempt":
            conv.outcome = "REATTEMPT_SCHEDULED"
            text = render_message("DONE_REATTEMPT", conv.language, date=payload["date"], slot=payload["slot"])
        elif action == "address_update":
            conv.outcome = "ADDRESS_UPDATED"
            text = render_message("DONE_ADDRESS", conv.language)
        elif action == "prepaid":
            conv.outcome = "PREPAID_REQUESTED"
            link = str(response.get("payment_link") or response.get("payment_url") or response.get("link") or "")
            if not link and isinstance(response.get("data"), dict):
                link = str(response["data"].get("payment_link") or "")
            suffix = f" {link}" if link else ""
            text = render_message("DONE_PREPAID", conv.language, link_suffix=suffix)
        else:
            conv.outcome = "RTO_CONFIRMED"
            text = render_message("DONE_RTO", conv.language)

        return self._send(conv, text, "OUTCOME_WRITTEN", f"TMS outcome committed: {conv.outcome} (key={idem})")

    def send_reminder_if_silent(self, conv_id: str, *, force: bool = False) -> bool:
        conv = self.store.get(conv_id)
        if not conv:
            return False
        if conv.status != "ACTIVE" or conv.opted_out or conv.human_takeover or conv.reminder_sent:
            return False
        if any(m["direction"] == "customer" for m in conv.messages):
            return False
        created = _parse_iso(conv.created_at)
        if not force and created:
            elapsed_min = (datetime.now(timezone.utc) - created).total_seconds() / 60.0
            if elapsed_min < self.settings.reminder_delay_minutes:
                return False

        conv.reminder_sent = True
        conv.status = "NEEDS_HUMAN"
        self._send(
            conv,
            render_message("REMINDER", conv.language, awb=conv.awb),
            "REMINDER_SENT",
            "Sent single reminder after silence; handed to ops",
        )
        self.store.save(conv)
        return True

    def trigger_voice_escalation(self, conv_id: str) -> dict[str, Any]:
        """Bonus: Trigger outbound voice call webhook (or mock log) for silent/escalated NDR."""
        conv = self.store.get(conv_id)
        if not conv:
            raise KeyError("Conversation not found")
        if conv.opted_out:
            return {"triggered": False, "reason": "customer_opted_out"}
        if conv.voice_escalated:
            return {"triggered": False, "reason": "already_triggered"}

        mode = "simulated"
        if self.settings.voice_webhook_url:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        self.settings.voice_webhook_url,
                        json={
                            "awb": conv.awb,
                            "language": conv.language,
                            "reason_code": conv.reason_code,
                        },
                    )
                    resp.raise_for_status()
                mode = "webhook"
            except Exception as exc:
                logger.warning("Voice webhook failed for awb=%s: %s", conv.awb, type(exc).__name__)
                mode = "webhook_failed"

        conv.voice_escalated = True
        conv.add_event("VOICE_CALL_TRIGGERED", f"Outbound voice escalation ({mode})", actor="ops")
        self.store.save(conv)
        return {"triggered": True, "mode": mode, "awb": conv.awb}

    def takeover(self, conv_id: str, owner: str = "ops-console") -> Conversation:
        conv = self.store.get(conv_id)
        if not conv:
            raise KeyError("Conversation not found")
        conv.human_takeover = True
        conv.owner = owner or "ops-console"
        if conv.status == "ACTIVE":
            conv.status = "NEEDS_HUMAN"
        conv.add_event("HUMAN_TAKEOVER", f"Taken over by {conv.owner}", actor=conv.owner)
        self.store.save(conv)
        return conv

    def operator_message(self, conv_id: str, text: str) -> Conversation:
        conv = self.store.get(conv_id)
        if not conv:
            raise KeyError("Conversation not found")
        if not conv.human_takeover:
            raise PermissionError("Operator has not taken over this conversation")
        if conv.opted_out:
            raise PermissionError("Customer has opted out of messages")
        conv.add_message("agent", text.strip())
        conv.add_event("OPERATOR_MESSAGE", "Operator sent message", actor=conv.owner)
        self.store.save(conv)
        return conv

    def poll_open_ndrs(self) -> int:
        if not self.settings.tms_api_key:
            return 0
        started = 0
        for ndr in self.tms.list_ndr("open", self.settings.tms_api_key):
            awb = str(ndr.get("awb") or "").strip()
            if awb and not self.store.get_by_awb(awb):
                self.start_from_ndr(awb, ndr, self.settings.tms_api_key, load_history=False)
                started += 1
        return started

    def metrics(self) -> dict[str, Any]:
        items = self.store.list_all()
        total = len(items)
        contacted = sum(1 for c in items if any(m["direction"] == "agent" for m in c.messages))
        resolved = sum(1 for c in items if c.resolved_at or c.status == "CLOSED")
        rescued = sum(
            1
            for c in items
            if c.outcome in {"REATTEMPT_SCHEDULED", "ADDRESS_UPDATED", "PREPAID_REQUESTED"}
        )
        rto = sum(1 for c in items if c.outcome == "RTO_CONFIRMED")
        opted_out = sum(1 for c in items if c.opted_out)
        needs_human = sum(1 for c in items if c.status == "NEEDS_HUMAN")
        takeovers = sum(1 for c in items if c.human_takeover)
        total_cost = sum(c.llm_cost_inr for c in items)

        durations: list[float] = []
        for c in items:
            s = _parse_iso(c.created_at)
            e = _parse_iso(c.resolved_at)
            if s and e:
                durations.append(max(0.0, (e - s).total_seconds()))
        durations.sort()
        median_sec = 0.0
        if durations:
            mid = len(durations) // 2
            median_sec = durations[mid] if len(durations) % 2 == 1 else (durations[mid - 1] + durations[mid]) / 2.0

        return {
            "total": total,
            "contacted": contacted,
            "resolved": resolved,
            "rescued": rescued,
            "rto": rto,
            "opted_out": opted_out,
            "needs_human": needs_human,
            "human_takeover": takeovers,
            "rescue_rate": round((rescued / total) * 100.0, 2) if total else 0.0,
            "median_time_to_resolve_seconds": round(median_sec, 1),
            "avg_time_to_resolve_seconds": round(sum(durations) / len(durations), 1) if durations else 0.0,
            "total_llm_cost_inr": round(total_cost, 4),
            "cost_per_rescued_inr": round(total_cost / rescued, 4) if rescued else 0.0,
        }
