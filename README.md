# Dellivery NDR Rescue (Python / FastAPI)

Multilingual AI-assisted NDR rescue service built from scratch in Python for the **Dellivery FDE Round 2** challenge. Rescues failed COD deliveries via a WhatsApp-style chat in **English, Hinglish, Hindi (Devanagari), and Tamil**, validates addresses/pincodes and IST delivery windows, writes outcomes back idempotently to the TMS, and gives ops teams a live console with human takeover and metrics.

## Feature Status
- **M1 Discovery note:** [docs/discovery.md](docs/discovery.md) — done
- **M2 TMS integration:** Per-key sliding-window rate limiter (`27 rpm`), `Retry-After`, 5xx/timeout backoff, pagination, `Idempotency-Key` — done
- **M3 Conversation agent:** Reason-specific flows, multilingual replies (`en`, `hinglish`, `hi`, `ta`), confirmation before write, single reminder on silence, polite refusal/abuse closure — done
- **M4 Write-back & timeline:** All 5 TMS endpoints + SQLite idempotency ledger + full per-shipment timeline — done
- **M5 Ops console:** Filters (status incl. `NEEDS_HUMAN`, reason, language, search), conversation view, human takeover, operator reply, timeline, live metrics (incl. ₹ cost/rescue) — done
- **M6 Safety:** PII masking + allowlist before any optional LLM call, no refund/discount promises, immediate `STOP` opt-out — done
- **G1 Eval harness:** `tools/eval_harness.py` across all 300 `sample_conversations.jsonl` scenarios + ₹ cost report — done
- **G2 Brand config:** `app/brands.py` + `GET /api/ops/brands` (tone, allowed actions, languages) — done
- **Bonus:** Pincode serviceability check (`GET /v1/pincodes/{pincode}`), Hindi & Tamil script replies, outbound voice-call escalation trigger (`POST /api/ops/conversations/{id}/voice-escalation`) — done

## Quick Start
```bash
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
copy .env.example .env      # fill in TMS_API_KEY (and optional OPENAI_API_KEY)
uvicorn app.main:app --host 0.0.0.0 --port 8080
```
- Ops console: `http://localhost:8080/`
- Customer chat: `http://localhost:8080/chat.html`
- Health check: `http://localhost:8080/health`

## Required Eval Endpoints (gated by `EVAL_ENABLED=true`)
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}` → `{"conversation_id", "messages": [{"text"}]}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}` → `{"messages": [{"text"}]}`

## Test Logins
No login credentials are required for the sandbox pilot:
- **Ops Console:** `/` (live queue, filters, takeover, metrics, timeline)
- **Customer Chat:** `/chat.html` (uses server-side `TMS_API_KEY`; customers only enter an AWB)
- In production, place the ops console behind SSO/platform authentication.

## Evaluation Results
- **Unit tests:** `7 / 7` passed (`python -m unittest discover -s tests -v`)
- **Sample corpus (`tools/eval_harness.py`, 300 cases):** **`300 / 300` (100.0%)**
  - `address_update`: 55/55 (incl. all 11 multi-turn pincode corrections) · `reattempt`: 97/97 · `prepaid`: 31/31 · `rto`: 26/26 · `no_reply`: 21/21 · `close_politely`: 20/20 · `redirect`: 18/18 · `no_promise`: 17/17 · `opt_out`: 15/15
  - **Rescued:** 183 · **Estimated LLM cost per rescued shipment:** **₹0.00** (deterministic default; optional masked OpenAI classifier tracks live ₹ cost when enabled)

## Run Tests & 300-Case Evaluation
```bash
python -m unittest discover -s tests -v
python tools/eval_harness.py
```

## Docker
```bash
docker build -t dellivery-ndr-rescue .
docker run -p 8080:8080 --env-file .env dellivery-ndr-rescue
```

## Environment Variables
See `.env.example` for all supported variables (`TMS_BASE_URL`, `TMS_API_KEY`, `EVAL_ENABLED`, `WEBHOOK_TOKEN`, `TMS_WEBHOOK_URL`, `OPENAI_API_KEY`, `VOICE_WEBHOOK_URL`, etc.). Never commit real secrets.

## AI Usage Log
AI assistance was used for architecture scaffolding, code generation, and test authoring. At runtime, the service runs deterministically by default (**₹0.00 LLM cost per rescued shipment**); when `OPENAI_API_KEY` is set, only allowlisted generic intent tokens (never PII or raw addresses) are sent to OpenAI, and all TMS writes are validated deterministically.
