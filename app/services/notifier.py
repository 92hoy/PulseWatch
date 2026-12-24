"""Slack and Discord compatible asynchronous webhook notifier."""

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.models.models import AlertEvent, Target

logger = logging.getLogger(__name__)

_SEVERITY_COLOR_HEX = {
    "CRITICAL": 0xF43F5E,  # Rose 500
    "WARNING": 0xF59E0B,   # Amber 500
    "RECOVERY": 0x10B981,  # Emerald 500
}

_SEVERITY_SLACK_COLOR = {
    "CRITICAL": "#F43F5E",
    "WARNING": "#F59E0B",
    "RECOVERY": "#10B981",
}


def build_webhook_payload(alert: AlertEvent, target: Target) -> dict[str, Any]:
    """Build a JSON payload compatible with both Slack and Discord webhooks."""
    emoji = {
        "CRITICAL": "[CRITICAL]",
        "WARNING": "[WARNING]",
        "RECOVERY": "[RECOVERY]",
    }.get(alert.severity, "[ALERT]")

    summary = (
        f"{emoji} {target.name}: {alert.previous_status} → {alert.new_status}\n"
        f"{alert.message}\n"
        f"URL: {target.url}"
    )

    return {
        "text": summary,
        "content": summary,
        "attachments": [
            {
                "color": _SEVERITY_SLACK_COLOR.get(alert.severity, "#64748B"),
                "title": f"{target.name} ({alert.previous_status} → {alert.new_status})",
                "text": alert.message,
                "fields": [
                    {"title": "Severity", "value": alert.severity, "short": True},
                    {"title": "Target URL", "value": target.url, "short": True},
                ],
                "footer": "PulseWatch Uptime Monitor",
            }
        ],
        "embeds": [
            {
                "title": f"{emoji} {target.name}",
                "description": alert.message,
                "color": _SEVERITY_COLOR_HEX.get(alert.severity, 0x64748B),
                "fields": [
                    {"name": "Transition", "value": f"{alert.previous_status} → {alert.new_status}", "inline": True},
                    {"name": "Severity", "value": alert.severity, "inline": True},
                    {"name": "URL", "value": target.url, "inline": False},
                ],
                "footer": {"text": "PulseWatch Uptime Monitor"},
            }
        ],
    }


async def send_webhook_notification(
    webhook_url: str,
    alert: AlertEvent,
    target: Target,
    *,
    timeout_seconds: float | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """Send an alert notification via webhook. Returns True on 2xx response, never raises."""
    if not webhook_url or not webhook_url.strip():
        return False

    payload = build_webhook_payload(alert, target)
    timeout = timeout_seconds if timeout_seconds is not None else settings.WEBHOOK_TIMEOUT_SECONDS

    try:
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            response = await client.post(webhook_url.strip(), json=payload)
            if 200 <= response.status_code < 300:
                return True
            logger.warning(
                "Webhook delivery returned non-2xx status %s for alert %s",
                response.status_code,
                alert.id,
            )
            return False
    except Exception as exc:
        logger.warning("Webhook delivery failed for alert %s: %s", alert.id, exc)
        return False
