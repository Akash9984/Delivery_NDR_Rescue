"""M2: Resilient, rate-limited, paginated, idempotent TMS API client."""
from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from email.utils import parsedate_to_datetime
from typing import Any, Callable

import httpx

logger = logging.getLogger(__name__)


class TmsError(RuntimeError):
    """Raised when a TMS request fails after exhausting retries or on non-retryable 4xx."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class SlidingWindowRateLimiter:
    """Thread-safe per-API-key sliding 60-second rate limiter."""

    def __init__(self, requests_per_minute: int = 27, window_seconds: float = 60.0) -> None:
        self.limit = max(1, requests_per_minute)
        self.window = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def acquire(self, api_key: str) -> None:
        while True:
            wait_for = 0.0
            with self._lock:
                bucket = self._buckets.setdefault(api_key, deque())
                now = time.monotonic()
                while bucket and (now - bucket[0]) >= self.window:
                    bucket.popleft()
                if len(bucket) < self.limit:
                    bucket.append(now)
                    return
                wait_for = max(0.05, self.window - (now - bucket[0]))
            time.sleep(min(wait_for, 1.0))


class HttpTmsClient:
    """Client for the Dellivery TMS sandbox API with retries, backoff, and idempotency."""

    def __init__(
        self,
        base_url: str,
        requests_per_minute: int = 27,
        per_page: int = 50,
        timeout_seconds: float = 10.0,
        max_attempts: int = 6,
        sleep_fn: Callable[[float], None] = time.sleep,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.per_page = per_page
        self.max_attempts = max(1, max_attempts)
        self.sleep_fn = sleep_fn
        self.limiter = SlidingWindowRateLimiter(requests_per_minute)
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds)),
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _headers(self, api_key: str, idempotency_key: str | None = None) -> dict[str, str]:
        if not api_key or not api_key.strip():
            raise TmsError("TMS API key is required")
        headers = {
            "Authorization": f"Bearer {api_key.strip()}",
            "Accept": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _retry_after_seconds(self, header_value: str | None, attempt: int) -> float:
        if header_value:
            val = header_value.strip()
            try:
                return max(0.1, float(val))
            except ValueError:
                try:
                    dt = parsedate_to_datetime(val)
                    return max(0.1, dt.timestamp() - time.time())
                except Exception:
                    pass
        return self._backoff_seconds(attempt)

    def _backoff_seconds(self, attempt: int) -> float:
        base = min(8.0, 0.25 * (2 ** min(attempt, 4)))
        return base + random.uniform(0.0, 0.15)

    def _request(
        self,
        method: str,
        path: str,
        api_key: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = self._headers(api_key, idempotency_key)
        last_err: Exception | None = None
        for attempt in range(self.max_attempts):
            self.limiter.acquire(api_key)
            try:
                resp = self._client.request(
                    method,
                    path,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                last_err = exc
                logger.warning(
                    "TMS transport error on %s %s (attempt %d/%d): %s",
                    method, path, attempt + 1, self.max_attempts, type(exc).__name__,
                )
                if attempt < self.max_attempts - 1:
                    self.sleep_fn(self._backoff_seconds(attempt))
                    continue
                break

            if resp.status_code == 429:
                last_err = TmsError(f"TMS 429 rate limited on {path}", status_code=429)
                if attempt < self.max_attempts - 1:
                    self.sleep_fn(self._retry_after_seconds(resp.headers.get("Retry-After"), attempt))
                    continue
                break

            if 500 <= resp.status_code <= 599:
                last_err = TmsError(f"TMS {resp.status_code} on {path}", status_code=resp.status_code)
                if attempt < self.max_attempts - 1:
                    self.sleep_fn(self._backoff_seconds(attempt))
                    continue
                break

            if resp.status_code >= 400:
                raise TmsError(f"TMS {resp.status_code} on {path}", status_code=resp.status_code)

            if not resp.content:
                return {}
            payload = resp.json()
            return payload if isinstance(payload, dict) else {"data": payload}

        raise TmsError(f"TMS request failed after {self.max_attempts} attempts: {last_err}")

    def get_ndr(self, awb: str, api_key: str) -> dict[str, Any]:
        raw = self._request("GET", "/v1/ndr", api_key, params={"awb": awb})
        data = raw.get("data", raw.get("ndr", raw))
        if isinstance(data, list):
            return data[0] if data and isinstance(data[0], dict) else {}
        if isinstance(data, dict) and isinstance(data.get("ndr"), dict):
            return data["ndr"]
        return data if isinstance(data, dict) else {}

    def list_ndr(self, status: str, api_key: str, max_pages: int = 1000) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        page: int | None = 1
        seen: set[int] = set()
        while page is not None and page > 0 and page not in seen and len(seen) < max_pages:
            seen.add(page)
            raw = self._request(
                "GET",
                "/v1/ndr",
                api_key,
                params={"status": status, "page": page, "per_page": self.per_page},
            )
            data = raw.get("data", raw.get("items", []))
            if isinstance(data, dict):
                data = data.get("items", [])
            if isinstance(data, list):
                results.extend(row for row in data if isinstance(row, dict))
            next_page = raw.get("next_page")
            if next_page is None and isinstance(raw.get("pagination"), dict):
                next_page = raw["pagination"].get("next_page")
            if isinstance(next_page, int):
                page = next_page
            elif isinstance(next_page, str) and next_page.isdigit():
                page = int(next_page)
            else:
                page = None
        return results

    def get_shipment(self, awb: str, api_key: str) -> dict[str, Any]:
        raw = self._request("GET", f"/v1/shipments/{awb}", api_key)
        data = raw.get("data", raw)
        return data if isinstance(data, dict) else {}

    def get_pincode(self, pincode: str, api_key: str) -> dict[str, Any]:
        try:
            raw = self._request("GET", f"/v1/pincodes/{pincode}", api_key)
        except TmsError as exc:
            if exc.status_code in (400, 404):
                return {"pincode": pincode, "serviceable": False}
            raise
        data = raw.get("data", raw)
        return data if isinstance(data, dict) else {"pincode": pincode, "serviceable": False}

    def reattempt(
        self,
        awb: str,
        api_key: str,
        idempotency_key: str,
        date: str,
        slot: str,
        note: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            api_key,
            json_body={"date": date, "slot": slot, "note": note},
            idempotency_key=idempotency_key,
        )

    def update_address(
        self,
        awb: str,
        api_key: str,
        idempotency_key: str,
        address: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/address",
            api_key,
            json_body=address,
            idempotency_key=idempotency_key,
        )

    def switch_to_prepaid(
        self,
        awb: str,
        api_key: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            api_key,
            json_body={"mode": "prepaid"},
            idempotency_key=idempotency_key,
        )

    def confirm_rto(
        self,
        awb: str,
        api_key: str,
        idempotency_key: str,
        reason: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            api_key,
            json_body={"reason": reason},
            idempotency_key=idempotency_key,
        )

    def opt_out(self, awb: str, api_key: str, idempotency_key: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            api_key,
            json_body={},
            idempotency_key=idempotency_key,
        )

    def register_webhook(self, url: str, api_key: str) -> dict[str, Any]:
        return self._request("POST", "/v1/webhooks", api_key, json_body={"url": url})
