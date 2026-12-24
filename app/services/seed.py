"""Initial demo target and 24-hour time-series seeding."""

import random
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import AlertEvent, CheckResult, Target, utc_now


def seed_demo_data(db: Session, base_url: str | None = None) -> int:
    """Seed realistic demo targets, 24h time-series history, and sample alerts if DB is empty.

    Returns the number of targets created (0 if already seeded).
    """
    existing = db.scalar(select(func.count(Target.id))) or 0
    if existing > 0:
        return 0

    resolved_base = (base_url or settings.BASE_URL).rstrip("/")
    rng = random.Random(42)
    now = utc_now()

    demo_specs = [
        {
            "name": "Demo · Healthy API",
            "url": f"{resolved_base}/mock/healthy",
            "expected_keyword": "healthy",
            "latency_threshold_ms": 500,
            "interval_seconds": 60,
            "profile": "healthy",
        },
        {
            "name": "Demo · Slow Checkout API",
            "url": f"{resolved_base}/mock/slow",
            "expected_keyword": None,
            "latency_threshold_ms": 600,
            "interval_seconds": 60,
            "profile": "slow",
        },
        {
            "name": "Demo · Flaky Auth Service",
            "url": f"{resolved_base}/mock/flaky",
            "expected_keyword": None,
            "latency_threshold_ms": 500,
            "interval_seconds": 60,
            "profile": "flaky",
        },
        {
            "name": "Demo · Failing Webhook Receiver",
            "url": f"{resolved_base}/mock/down",
            "expected_keyword": None,
            "latency_threshold_ms": 500,
            "interval_seconds": 60,
            "profile": "down",
        },
        {
            "name": "External · HTTPBin Status 200",
            "url": "https://httpbin.org/status/200",
            "expected_keyword": None,
            "latency_threshold_ms": 1500,
            "interval_seconds": 120,
            "profile": "external",
        },
    ]

    targets_by_profile: dict[str, Target] = {}
    points_count = 48  # 48 * 30 minutes = 24 hours

    for spec in demo_specs:
        target = Target(
            name=spec["name"],
            url=spec["url"],
            method="GET",
            interval_seconds=spec["interval_seconds"],
            timeout_seconds=5.0,
            expected_status=200,
            expected_keyword=spec["expected_keyword"],
            latency_threshold_ms=spec["latency_threshold_ms"],
            is_active=True,
            current_status="UNKNOWN",
            created_at=now - timedelta(hours=25),
            updated_at=now,
        )
        db.add(target)
        db.flush()
        targets_by_profile[spec["profile"]] = target

        last_result: CheckResult | None = None
        for step in range(points_count, 0, -1):
            ts = now - timedelta(minutes=step * 30)
            profile = spec["profile"]

            if profile == "healthy":
                latency = round(rng.uniform(28.0, 92.0), 2)
                status, code, kw_ok, err_type, err_msg = "UP", 200, True, None, None
            elif profile == "slow":
                if step % 6 == 0:
                    latency = round(rng.uniform(860.0, 1280.0), 2)
                    status, code, kw_ok = "DEGRADED", 200, None
                    err_type = "LATENCY_HIGH"
                    err_msg = f"Response latency {latency:.1f}ms exceeded threshold {target.latency_threshold_ms}ms"
                elif step == 1:
                    latency = 964.2
                    status, code, kw_ok = "DEGRADED", 200, None
                    err_type = "LATENCY_HIGH"
                    err_msg = f"Response latency {latency:.1f}ms exceeded threshold {target.latency_threshold_ms}ms"
                else:
                    latency = round(rng.uniform(620.0, 980.0), 2)
                    status, code, kw_ok = "DEGRADED", 200, None
                    err_type = "LATENCY_HIGH"
                    err_msg = f"Response latency {latency:.1f}ms exceeded threshold {target.latency_threshold_ms}ms"
            elif profile == "flaky":
                if step in (4, 11, 19, 27, 36, 42):
                    latency = round(rng.uniform(110.0, 340.0), 2)
                    status, code, kw_ok = "DOWN", 503, None
                    err_type = "HTTP_ERROR"
                    err_msg = "Expected HTTP 200, got 503"
                elif step in (5, 20):
                    latency = round(rng.uniform(540.0, 740.0), 2)
                    status, code, kw_ok = "DEGRADED", 200, None
                    err_type = "LATENCY_HIGH"
                    err_msg = f"Response latency {latency:.1f}ms exceeded threshold {target.latency_threshold_ms}ms"
                else:
                    latency = round(rng.uniform(65.0, 195.0), 2)
                    status, code, kw_ok, err_type, err_msg = "UP", 200, None, None, None
            elif profile == "down":
                if step > 10:
                    latency = round(rng.uniform(45.0, 130.0), 2)
                    status, code, kw_ok, err_type, err_msg = "UP", 200, None, None, None
                else:
                    latency = round(rng.uniform(95.0, 260.0), 2)
                    status, code, kw_ok = "DOWN", 500, None
                    err_type = "HTTP_ERROR"
                    err_msg = "Expected HTTP 200, got 500"
            else:  # external
                if step == 14:
                    latency = round(rng.uniform(1580.0, 1920.0), 2)
                    status, code, kw_ok = "DEGRADED", 200, None
                    err_type = "LATENCY_HIGH"
                    err_msg = f"Response latency {latency:.1f}ms exceeded threshold {target.latency_threshold_ms}ms"
                else:
                    latency = round(rng.uniform(180.0, 520.0), 2)
                    status, code, kw_ok, err_type, err_msg = "UP", 200, None, None, None

            result = CheckResult(
                target_id=target.id,
                status=status,
                status_code=code,
                latency_ms=latency,
                keyword_matched=kw_ok,
                error_type=err_type,
                error_message=err_msg,
                checked_at=ts,
            )
            db.add(result)
            last_result = result

        if last_result is not None:
            target.current_status = last_result.status
            target.last_checked_at = last_result.checked_at
            target.last_latency_ms = last_result.latency_ms
            target.last_status_code = last_result.status_code
            target.last_error = last_result.error_message

    sample_alerts = [
        AlertEvent(
            target_id=targets_by_profile["down"].id,
            previous_status="UP",
            new_status="DOWN",
            severity="CRITICAL",
            message="Demo · Failing Webhook Receiver transitioned from UP to DOWN: Expected HTTP 200, got 500",
            webhook_sent=False,
            acknowledged=False,
            created_at=now - timedelta(hours=5),
        ),
        AlertEvent(
            target_id=targets_by_profile["slow"].id,
            previous_status="UP",
            new_status="DEGRADED",
            severity="WARNING",
            message="Demo · Slow Checkout API transitioned from UP to DEGRADED: Response latency 964.2ms exceeded threshold 600ms",
            webhook_sent=False,
            acknowledged=False,
            created_at=now - timedelta(hours=3, minutes=15),
        ),
        AlertEvent(
            target_id=targets_by_profile["flaky"].id,
            previous_status="UP",
            new_status="DOWN",
            severity="CRITICAL",
            message="Demo · Flaky Auth Service transitioned from UP to DOWN: Expected HTTP 200, got 503",
            webhook_sent=False,
            acknowledged=True,
            acknowledged_at=now - timedelta(hours=1, minutes=40),
            created_at=now - timedelta(hours=2),
        ),
        AlertEvent(
            target_id=targets_by_profile["flaky"].id,
            previous_status="DOWN",
            new_status="UP",
            severity="RECOVERY",
            message="Demo · Flaky Auth Service recovered from DOWN to UP (200, 124.5ms).",
            webhook_sent=False,
            acknowledged=True,
            acknowledged_at=now - timedelta(minutes=50),
            created_at=now - timedelta(hours=1, minutes=30),
        ),
    ]
    db.add_all(sample_alerts)
    db.commit()
    return len(demo_specs)
