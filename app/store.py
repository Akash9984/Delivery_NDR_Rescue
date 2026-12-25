"""Durable SQLite conversation, timeline, and idempotency write ledger store."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Conversation:
    id: str
    awb: str
    reason_code: str
    courier_remark: str = ""
    brand: str = "default"
    city: str = ""
    customer_name: str = ""
    customer_phone: str = ""
    shipment_status: str = ""
    language: str = "en"
    status: str = "ACTIVE"  # ACTIVE | NEEDS_HUMAN | CLOSED
    outcome: str = ""  # REATTEMPT_SCHEDULED | ADDRESS_UPDATED | PREPAID_REQUESTED | RTO_CONFIRMED | OPTED_OUT | CLOSED_ABUSE
    owner: str = "agent"
    human_takeover: bool = False
    opted_out: bool = False
    reminder_sent: bool = False
    voice_escalated: bool = False
    pending_type: str = ""
    pending_payload: dict[str, Any] = field(default_factory=dict)
    address_draft: str = ""
    date_draft: str = ""
    slot_draft: str = ""
    llm_cost_inr: float = 0.0
    llm_calls: int = 0
    messages: list[dict[str, Any]] = field(default_factory=list)
    timeline: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)
    last_customer_at: str | None = None
    resolved_at: str | None = None

    def add_message(self, direction: str, text: str) -> None:
        self.messages.append({"direction": direction, "text": text, "at": utc_now_iso()})

    def add_event(self, event_type: str, summary: str, actor: str = "agent") -> None:
        self.timeline.append(
            {"type": event_type, "summary": summary, "actor": actor, "at": utc_now_iso()}
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Conversation":
        return cls(**data)


class ConversationStore:
    """Thread-safe SQLite store supporting file paths or ':memory:'."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    awb TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_conversations_awb ON conversations(awb);
                CREATE TABLE IF NOT EXISTS idempotency_ledger (
                    idem_key TEXT PRIMARY KEY,
                    awb TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def save(self, conv: Conversation) -> None:
        payload = json.dumps(conv.to_dict(), ensure_ascii=False)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO conversations (id, awb, payload)
                VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET awb = excluded.awb, payload = excluded.payload
                """,
                (conv.id, conv.awb, payload),
            )
            self._conn.commit()

    def get(self, conv_id: str) -> Conversation | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM conversations WHERE id = ?", (conv_id,)
            ).fetchone()
        return Conversation.from_dict(json.loads(row["payload"])) if row else None

    def get_by_awb(self, awb: str) -> Conversation | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM conversations WHERE awb = ? ORDER BY rowid DESC LIMIT 1",
                (awb,),
            ).fetchone()
        return Conversation.from_dict(json.loads(row["payload"])) if row else None

    def list_all(self) -> list[Conversation]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM conversations ORDER BY rowid DESC").fetchall()
        return [Conversation.from_dict(json.loads(r["payload"])) for r in rows]

    def get_ledger(self, idem_key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT status, response_json FROM idempotency_ledger WHERE idem_key = ?",
                (idem_key,),
            ).fetchone()
        if not row:
            return None
        return {"status": row["status"], "response": json.loads(row["response_json"])}

    def record_ledger(self, idem_key: str, awb: str, action: str, status: str, response: dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO idempotency_ledger (idem_key, awb, action, status, response_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(idem_key) DO UPDATE SET status = excluded.status, response_json = excluded.response_json
                """,
                (idem_key, awb, action, status, json.dumps(response, ensure_ascii=False), utc_now_iso()),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
