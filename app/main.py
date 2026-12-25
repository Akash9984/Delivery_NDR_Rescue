"""FastAPI entrypoint exposing exact eval hooks, customer chat, ops console, and webhook."""
from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.brands import list_brand_configs
from app.config import Settings, load_settings
from app.service import RescueService
from app.store import ConversationStore
from app.tms_client import HttpTmsClient, TmsError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


class EvalStartRequest(BaseModel):
    awb: str
    tms_api_key: str


class ChatStartRequest(BaseModel):
    awb: str


class MessageRequest(BaseModel):
    text: str


class TakeoverRequest(BaseModel):
    owner: str = "ops-console"


def _conv_summary(c: Any) -> dict[str, Any]:
    return {
        "id": c.id,
        "awb": c.awb,
        "brand": c.brand,
        "city": c.city,
        "reason_code": c.reason_code,
        "language": c.language,
        "status": c.status,
        "outcome": c.outcome,
        "opted_out": c.opted_out,
        "human_takeover": c.human_takeover,
        "reminder_sent": c.reminder_sent,
        "voice_escalated": c.voice_escalated,
        "created_at": c.created_at,
        "resolved_at": c.resolved_at,
    }


def _conv_detail(c: Any) -> dict[str, Any]:
    return {
        **_conv_summary(c),
        "owner": c.owner,
        "courier_remark": c.courier_remark,
        "shipment_status": c.shipment_status,
        "llm_calls": c.llm_calls,
        "llm_cost_inr": round(c.llm_cost_inr, 4),
        "messages": c.messages,
        "timeline": c.timeline,
    }


def create_app(
    settings: Settings | None = None,
    tms_client: HttpTmsClient | None = None,
) -> FastAPI:
    cfg = settings or load_settings()
    store = ConversationStore(cfg.database_path)
    tms = tms_client or HttpTmsClient(
        base_url=cfg.tms_base_url,
        requests_per_minute=cfg.tms_requests_per_minute,
        per_page=cfg.tms_per_page,
        timeout_seconds=cfg.tms_timeout_seconds,
    )
    rescue = RescueService(cfg, store, tms)
    stop_event = threading.Event()

    def _background_loop() -> None:
        last_poll = 0.0
        last_reminder = 0.0
        if cfg.tms_api_key and cfg.webhook_public_url:
            try:
                tms.register_webhook(cfg.webhook_public_url, cfg.tms_api_key)
                logger.info("Registered TMS webhook")
            except TmsError as exc:
                logger.warning("Webhook registration skipped: %s", exc)
        while not stop_event.is_set():
            now = time.monotonic()
            if cfg.tms_api_key and (now - last_poll) >= cfg.poll_interval_seconds:
                last_poll = now
                try:
                    n = rescue.poll_open_ndrs()
                    if n:
                        logger.info("Polled %d new open NDR(s)", n)
                except TmsError as exc:
                    logger.warning("NDR poll failed: %s", exc)
            if (now - last_reminder) >= cfg.reminder_check_interval_seconds:
                last_reminder = now
                for conv in store.list_all():
                    rescue.send_reminder_if_silent(conv.id, force=False)
            stop_event.wait(2.0)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        thread = None
        if cfg.enable_background_jobs:
            thread = threading.Thread(target=_background_loop, daemon=True)
            thread.start()
        yield
        stop_event.set()
        if thread:
            thread.join(timeout=3.0)
        if tms_client is None:
            tms.close()
        store.close()

    app = FastAPI(title="Dellivery NDR Rescue", version="1.0.0", lifespan=lifespan)
    app.state.rescue = rescue
    app.state.store = store
    app.state.settings = cfg

    def _require_eval() -> None:
        if not cfg.eval_enabled:
            raise HTTPException(status_code=404, detail="Eval hooks disabled")

    # ---- Health ----
    @app.get("/health")
    @app.get("/actuator/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # ---- Exact Eval Hooks required by automated grading ----
    @app.post("/api/eval/conversations")
    def eval_start(req: EvalStartRequest) -> dict[str, Any]:
        _require_eval()
        try:
            conv = rescue.start(req.awb, req.tms_api_key)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (TmsError, ValueError) as exc:
            raise HTTPException(status_code=502, detail=f"Could not load NDR from TMS: {exc}") from exc
        return {
            "conversation_id": conv.id,
            "messages": [{"text": m["text"]} for m in conv.messages],
        }

    @app.post("/api/eval/conversations/{conv_id}/messages")
    def eval_message(conv_id: str, req: MessageRequest) -> dict[str, Any]:
        _require_eval()
        try:
            replies = rescue.reply(conv_id, req.text)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found") from exc
        return {"messages": [{"text": t} for t in replies]}

    @app.post("/api/eval/conversations/{conv_id}/reminder")
    def eval_reminder(conv_id: str, force: bool = Query(default=False)) -> dict[str, bool]:
        _require_eval()
        return {"sent": rescue.send_reminder_if_silent(conv_id, force=force)}

    # ---- Customer WhatsApp-style Web Chat API ----
    @app.post("/api/chat/conversations")
    def chat_start(req: ChatStartRequest) -> dict[str, Any]:
        if not cfg.tms_api_key:
            raise HTTPException(status_code=503, detail="Server TMS_API_KEY not configured")
        try:
            conv = rescue.start(req.awb, cfg.tms_api_key)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (TmsError, ValueError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {"conversation_id": conv.id, "messages": conv.messages}

    @app.get("/api/chat/conversations/{conv_id}")
    def chat_view(conv_id: str) -> dict[str, Any]:
        conv = store.get(conv_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return {
            "status": conv.status,
            "opted_out": conv.opted_out,
            "messages": conv.messages,
        }

    @app.post("/api/chat/conversations/{conv_id}/messages")
    def chat_message(conv_id: str, req: MessageRequest) -> dict[str, Any]:
        try:
            replies = rescue.reply(conv_id, req.text)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found") from exc
        return {"messages": [{"text": t} for t in replies]}

    # ---- Ops Console API ----
    @app.get("/api/ops/conversations")
    def ops_list() -> list[dict[str, Any]]:
        return [_conv_summary(c) for c in store.list_all()]

    @app.get("/api/ops/conversations/{conv_id}")
    def ops_detail(conv_id: str) -> dict[str, Any]:
        conv = store.get(conv_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return _conv_detail(conv)

    @app.post("/api/ops/conversations/{conv_id}/takeover")
    def ops_takeover(conv_id: str, req: TakeoverRequest | None = None) -> dict[str, Any]:
        try:
            conv = rescue.takeover(conv_id, req.owner if req else "ops-console")
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found") from exc
        return {"status": "taken_over", "owner": conv.owner}

    @app.post("/api/ops/conversations/{conv_id}/operator-messages")
    def ops_operator_message(conv_id: str, req: MessageRequest) -> dict[str, str]:
        try:
            rescue.operator_message(conv_id, req.text)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found") from exc
        except PermissionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"status": "sent"}

    @app.post("/api/ops/conversations/{conv_id}/reminder")
    def ops_reminder(conv_id: str, force: bool = Query(default=True)) -> dict[str, bool]:
        return {"sent": rescue.send_reminder_if_silent(conv_id, force=force)}

    @app.post("/api/ops/conversations/{conv_id}/voice-escalation")
    def ops_voice(conv_id: str) -> dict[str, Any]:
        try:
            return rescue.trigger_voice_escalation(conv_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found") from exc

    @app.get("/api/ops/metrics")
    def ops_metrics() -> dict[str, Any]:
        return rescue.metrics()

    @app.get("/api/ops/brands")
    def ops_brands() -> list[dict[str, Any]]:
        return list_brand_configs()

    # ---- TMS Webhook Receiver ----
    @app.post("/api/webhooks/ndr")
    def webhook_ndr(token: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not cfg.webhook_token or token != cfg.webhook_token:
            raise HTTPException(status_code=403, detail="Invalid webhook token")
        body = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        awb = str(body.get("awb") or "").strip()
        if not awb:
            raise HTTPException(status_code=400, detail="Missing AWB")
        try:
            conv = rescue.start(awb, cfg.tms_api_key)
        except (KeyError, TmsError, ValueError) as exc:
            raise HTTPException(status_code=502, detail=f"Could not ingest NDR: {exc}") from exc
        return {"accepted": True, "conversation_id": conv.id}

    # ---- Static UIs ----
    @app.get("/")
    def index_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/chat.html")
    def chat_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "chat.html")

    return app


app = create_app()
