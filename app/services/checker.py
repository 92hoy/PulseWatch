"""Async parallel health-check engine with error classification and flapping prevention."""

import asyncio
import logging
import socket
import ssl
import time
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import AlertEvent, CheckResult, Target, utc_now
from app.services.notifier import send_webhook_notification

logger = logging.getLogger(__name__)


def classify_error(exc: BaseException) -> tuple[str, str]:
    """Map an HTTP/network exception to a structured error type and readable message."""
    if isinstance(exc, httpx.TimeoutException):
        return "TIMEOUT", f"Request timed out: {exc or 'deadline exceeded'}"

    cause_chain = [exc]
    current = exc.__cause__ or exc.__context__
    while current is not None and len(cause_chain) < 5:
        cause_chain.append(current)
        current = current.__cause__ or current.__context__

    raw_message = " | ".join(str(item) for item in cause_chain if str(item))
    lower_msg = raw_message.lower()

    for item in cause_chain:
        if isinstance(item, ssl.SSLError):
            return "SSL_ERROR", f"SSL/TLS verification failed: {item}"
        if isinstance(item, socket.gaierror):
            return "DNS_ERROR", f"DNS lookup failed: {item}"

    if any(token in lower_msg for token in ("ssl", "certificate", "tls")):
        return "SSL_ERROR", f"SSL/TLS error: {raw_message[:400]}"

    if any(
        token in lower_msg
        for token in (
            "name or service not known",
            "nodename nor servname",
            "temporary failure in name resolution",
            "getaddrinfo failed",
            "dns",
        )
    ):
        return "DNS_ERROR", f"DNS resolution failed: {raw_message[:400]}"

    if isinstance(exc, (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError)):
        return "CONNECTION_ERROR", f"Connection failed: {raw_message[:400] or type(exc).__name__}"

    return "UNKNOWN_ERROR", f"Unexpected error: {raw_message[:400] or type(exc).__name__}"


def evaluate_response(
    target: Target,
    status_code: int,
    latency_ms: float,
    body_text: str,
) -> tuple[str, Optional[bool], Optional[str], Optional[str]]:
    """Evaluate HTTP response against target rules.

    Returns (status, keyword_matched, error_type, error_message).
    """
    keyword_matched: Optional[bool] = None

    if status_code != target.expected_status:
        return (
            "DOWN",
            None,
            "HTTP_ERROR",
            f"Expected HTTP {target.expected_status}, got {status_code}",
        )

    if target.expected_keyword:
        keyword_matched = target.expected_keyword in body_text
        if not keyword_matched:
            return (
                "DOWN",
                False,
                "KEYWORD_MISMATCH",
                f"Expected keyword '{target.expected_keyword}' not found in response body",
            )

    if latency_ms > target.latency_threshold_ms:
        return (
            "DEGRADED",
            keyword_matched,
            "LATENCY_HIGH",
            f"Response latency {latency_ms:.1f}ms exceeded threshold {target.latency_threshold_ms}ms",
        )

    return "UP", keyword_matched, None, None


def _severity_for_status(new_status: str) -> str:
    if new_status == "DOWN":
        return "CRITICAL"
    if new_status == "DEGRADED":
        return "WARNING"
    return "RECOVERY"


def _alert_message(
    target: Target,
    previous_status: str,
    new_status: str,
    result: CheckResult,
) -> str:
    if new_status == "UP":
        return (
            f"{target.name} recovered from {previous_status} to UP "
            f"({result.status_code}, {result.latency_ms:.1f}ms)."
        )
    detail = result.error_message or f"status={result.status_code}"
    return f"{target.name} transitioned from {previous_status} to {new_status}: {detail}"


class HealthChecker:
    """Asyncio semaphore-bounded HTTP health checker."""

    def __init__(
        self,
        *,
        max_concurrency: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        webhook_url: str | None = None,
        webhook_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        limit = max_concurrency if max_concurrency is not None else settings.MAX_CONCURRENT_CHECKS
        self.semaphore = asyncio.Semaphore(max(1, limit))
        self.transport = transport
        self.webhook_url = settings.WEBHOOK_URL if webhook_url is None else webhook_url
        self.webhook_transport = webhook_transport

    async def probe(self, target: Target) -> dict:
        """Execute a single HTTP check without mutating the database."""
        async with self.semaphore:
            started = time.perf_counter()
            try:
                async with httpx.AsyncClient(
                    timeout=target.timeout_seconds,
                    follow_redirects=True,
                    transport=self.transport,
                ) as client:
                    response = await client.request(target.method.upper(), target.url)
                latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                body = "" if target.method.upper() == "HEAD" else response.text
                status, keyword_matched, error_type, error_message = evaluate_response(
                    target,
                    response.status_code,
                    latency_ms,
                    body,
                )
                return {
                    "status": status,
                    "status_code": response.status_code,
                    "latency_ms": latency_ms,
                    "keyword_matched": keyword_matched,
                    "error_type": error_type,
                    "error_message": error_message,
                    "checked_at": utc_now(),
                }
            except Exception as exc:
                latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                error_type, error_message = classify_error(exc)
                return {
                    "status": "DOWN",
                    "status_code": None,
                    "latency_ms": latency_ms,
                    "keyword_matched": False if target.expected_keyword else None,
                    "error_type": error_type,
                    "error_message": error_message[:500],
                    "checked_at": utc_now(),
                }

    async def _persist_probe(self, db: Session, target: Target, probe_data: dict) -> CheckResult:
        previous_status = target.current_status or "UNKNOWN"
        new_status = probe_data["status"]

        check_result = CheckResult(
            target_id=target.id,
            status=new_status,
            status_code=probe_data["status_code"],
            latency_ms=probe_data["latency_ms"],
            keyword_matched=probe_data["keyword_matched"],
            error_type=probe_data["error_type"],
            error_message=probe_data["error_message"],
            checked_at=probe_data["checked_at"],
        )
        db.add(check_result)

        target.current_status = new_status
        target.last_checked_at = probe_data["checked_at"]
        target.last_latency_ms = probe_data["latency_ms"]
        target.last_status_code = probe_data["status_code"]
        target.last_error = probe_data["error_message"]
        target.updated_at = utc_now()

        alert: Optional[AlertEvent] = None
        # Flapping prevention: emit an AlertEvent only on real state transitions.
        if previous_status not in (None, "UNKNOWN") and previous_status != new_status:
            alert = AlertEvent(
                target_id=target.id,
                previous_status=previous_status,
                new_status=new_status,
                severity=_severity_for_status(new_status),
                message=_alert_message(target, previous_status, new_status, check_result),
                webhook_sent=False,
                acknowledged=False,
                created_at=probe_data["checked_at"],
            )
            db.add(alert)

        db.commit()
        db.refresh(check_result)
        db.refresh(target)

        if alert is not None and self.webhook_url:
            db.refresh(alert)
            sent = await send_webhook_notification(
                self.webhook_url,
                alert,
                target,
                transport=self.webhook_transport,
            )
            if sent:
                alert.webhook_sent = True
                db.commit()

        return check_result

    async def check_target(self, db: Session, target: Target) -> CheckResult:
        """Probe a single target and persist result + transition alert if applicable."""
        probe_data = await self.probe(target)
        return await self._persist_probe(db, target, probe_data)

    async def check_all_targets(self, db: Session, targets: list[Target]) -> list[CheckResult]:
        """Probe multiple targets concurrently (bounded by semaphore) and persist sequentially."""
        if not targets:
            return []

        probe_results = await asyncio.gather(*(self.probe(target) for target in targets))
        persisted: list[CheckResult] = []
        for target, probe_data in zip(targets, probe_results):
            persisted.append(await self._persist_probe(db, target, probe_data))
        return persisted


default_checker = HealthChecker()
