# Dellivery NDR Rescue: Discovery Note (M1)

## Problem & Context
Dellivery ships for **2,000 D2C brands**. Roughly **18% of COD orders fail on the first delivery attempt** (NDR: unreachable, wrong/incomplete address, "not ordered", refused, or COD not ready). Every failure that becomes an RTO costs the brand **₹150–₹200** in two-way freight.

## Users
- **COD Customers:** Receive a WhatsApp-style chat in their preferred language (English, Hinglish, Hindi Devanagari, Tamil) to pick a new delivery slot, fix an address + landmark + pincode, switch to prepaid, or cancel/opt out.
- **Gurugram NDR Desk (40 ops agents):** Currently calls customers from a spreadsheet and reaches ~35%, often after the courier has marked the shipment for return. In the pilot they monitor live chats, handle escalations, and take over any conversation.
- **Ops Head (Ritu) & Brand Partners:** Track RTO rate, rescue rate, time to resolve, and ₹ cost per rescued shipment (target **< ₹10**).
- **TMS (Transport Management System):** Emits NDR events (webhook + paginated polling, 30 req/min per key, flaky 5xxs) and stores validated write-backs.

## Today's Process vs. Pilot Workflow
1. **Today:** NDR event → spreadsheet → manual phone call (35% reach) → late/inconsistent updates → high RTO (31%) and occasional duplicate reschedules.
2. **Pilot:** NDR event (webhook + 5-min poll fallback) → automated multilingual chat within 30 min → structured confirmation → pincode & date validation → idempotent TMS write-back → single reminder on silence → human takeover & optional outbound voice escalation → live ops console & timeline.

## Success Metrics (4-Week Pilot Targets)
| Metric | Definition | Baseline | Target |
|---|---|---:|---:|
| **RTO Rate** | RTO-confirmed / eligible NDR shipments | 31% | **< 24%** |
| **Re-attempt Success** | Delivered after rescue / scheduled re-attempts | — | **> 70%** |
| **Median Time to Resolve** | Median(outcome timestamp − NDR received) | > 4 hrs | **< 2 hrs** |
| **Response SLA** | NDR ingested → first customer message | manual | **< 30 min** |
| **Cost per Rescued Shipment** | (LLM + infra + voice) / rescued shipments | manual desk | **< ₹10** |
| **Safety Guardrails** | Duplicate reschedules, opt-out violations, false promises | — | **0** |

## Scope & Non-Scope
**In scope:** Paginated open-NDR polling + webhook receiver; reason-specific flows (`CUSTOMER_NOT_REACHABLE`, `FUTURE_DELIVERY_REQUESTED`, `ADDRESS_ISSUE`, `CUSTOMER_REFUSED` / not ordered, `COD_NOT_READY`); English, Hinglish, Hindi, Tamil; pincode serviceability validation; date window (today to +3 days IST, no Sundays); confirmation before write; idempotent TMS write-backs; single reminder + handoff; STOP opt-out; abuse closure; PII masking before LLM/logs; ops console with takeover & metrics; per-brand config (tone, allowed actions, languages); outbound voice-call escalation trigger for silent customers.

**Out of scope:** Collecting online payments inside chat (TMS sends the payment link); offering refunds, discounts, or free delivery; changing the recipient; WhatsApp Business BSP approval; autonomous handling of abusive/legal disputes.

## Key Risks & Mitigations
| Risk | Mitigation |
|---|---|
| **TMS drops response after write succeeded** | Deterministic `Idempotency-Key` per `(awb, action, canonical_payload)` + persisted write ledger + safe retries. |
| **TMS rate limit (30 rpm) & random 5xx** | Per-key sliding-window limiter (default 27 rpm), `Retry-After` handling on 429, bounded exponential backoff on 5xx/timeouts. |
| **Wrong address / unserviceable pincode** | Require house/flat, landmark, and valid 6-digit pincode; check `GET /v1/pincodes/{pincode}` before confirming; take latest corrected pincode. |
| **Wrong reschedule (Sunday / out of window)** | Enforce IST date bounds (`today` .. `today+3`, non-Sunday) and explicit customer confirmation before calling TMS. |
| **PII leak to LLM or logs** | Regex masking + strict allowlist before any optional OpenAI call; redacted log helpers. |
| **Prompting false promises (refund/discount)** | Deterministic guard intercepts refund/discount requests before LLM; never promises discounts/refunds. |
| **Spam / opt-out violation** | Exactly one reminder per silent conversation; immediate `STOP` handling calls TMS `opt-out` and suppresses all future messages. |

## Week-1 Rollout Plan
1. Run shadow mode on 2 pilot brands for 48 hours to validate reason classification, extraction accuracy, and pincode rejection rates.
2. Enable write-backs on 10% → 50% of pilot volume with ops monitoring `NEEDS_HUMAN` escalations and zero tolerance for duplicate reschedules or opt-out violations.
3. Track daily: contact rate, rescue rate, re-attempt success, median resolve time, human takeover rate, and ₹ cost per rescued shipment.
