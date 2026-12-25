# Architecture — Dellivery NDR Rescue (Python)

```mermaid
flowchart LR
  TMS["Dellivery TMS Sandbox<br/>(30 rpm, 5xx, paginated)"] -->|webhook + 5m poll| API["FastAPI App (app/main.py)"]
  API --> SVC["RescueService Orchestrator (app/service.py)"]
  SVC --> AGENT["Multilingual Agent (app/agent.py + messages.py)"]
  SVC --> SAFETY["Safety Guardrails (app/safety.py)"]
  SVC --> BRAND["Brand Config (app/brands.py)"]
  SVC -.->|masked allowlist only| LLM["Optional OpenAI Intent Hint (app/llm.py)"]
  SVC --> STORE[("SQLite Store + Idempotency Ledger")]
  SVC --> CLIENT["HttpTmsClient (rate limit, retry, idem)"]
  CLIENT --> TMS
  OPS["Ops Console (/)"] --> API
  CHAT["Customer Chat (/chat.html)"] --> API
```

## Module Layout
- `app/config.py`: Env-driven settings dataclass.
- `app/brands.py` (G2): Per-brand tone, allowed actions, languages, and voice escalation flag.
- `app/safety.py` (M6): Regex PII masking, `STOP` detection, abuse closure, discount/refund guard.
- `app/llm.py`: Optional OpenAI classifier that only ever sees allowlisted generic intent tokens and tracks ₹ cost per call.
- `app/tms_client.py` (M2): Thread-safe per-key sliding-window rate limiter (`27 rpm`), `Retry-After` handling, bounded exponential backoff on 5xx and timeouts, pagination, pincode check, and `Idempotency-Key` headers.
- `app/store.py` (M4): SQLite persistence for conversations, timeline events, and an idempotency write ledger to prevent duplicate writes even under retries/dropped responses.
- `app/messages.py`: Keyed templates in English, Hinglish, Hindi Devanagari, and Tamil (no fragile substring fallbacks).
- `app/agent.py` (M3): Language detection, confirmation parser, address/landmark/latest-6-digit-pincode extractor, and IST date/slot parser with Sunday/window enforcement and multi-turn state retention.
- `app/service.py`: Coordinates ingestion, chat turns, single silent reminder, human takeover, outbound voice escalation webhook, metrics, and write-backs.
- `app/main.py`: FastAPI routes including exact `/api/eval/conversations` hooks, `/api/chat/*`, `/api/ops/*`, and `/api/webhooks/ndr`.

## Trade-offs
- **Deterministic policy + optional LLM hint:** Keeps cost near **₹0/rescue**, avoids hallucinated promises or wrong TMS writes, and guarantees zero PII leakage.
- **SQLite with idempotency ledger:** Zero-ops single-container durability; swap to PostgreSQL for multi-replica production scaling.
- **Webhook + polling fallback:** Webhook lowers latency while polling catches events dropped by the legacy TMS.
