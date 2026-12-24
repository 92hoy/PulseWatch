"""Metrics aggregation helpers for overview KPIs and time-series charts."""

import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import AlertEvent, CheckResult, Target, utc_now
from app.schemas.schemas import (
    MetricPoint,
    MetricRange,
    OverviewResponse,
    RecentCheckPoint,
    TargetMetricsResponse,
    TargetRead,
)

RANGE_DELTAS: dict[str, timedelta] = {
    "1h": timedelta(hours=1),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive SQLite datetimes to timezone-aware UTC datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_p95(values: list[float]) -> float:
    """Compute the 95th percentile using nearest-rank interpolation."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return round(float(ordered[idx]), 2)


def compute_uptime_pct(statuses: list[str]) -> float:
    """Compute uptime percentage treating UP and DEGRADED as available."""
    if not statuses:
        return 0.0
    available = sum(1 for s in statuses if s in ("UP", "DEGRADED"))
    return round((available / len(statuses)) * 100.0, 2)


def enrich_target_read(db: Session, target: Target) -> TargetRead:
    """Convert a Target ORM instance to TargetRead enriched with 24h uptime & recent 10 bars."""
    cutoff_24h = utc_now() - timedelta(hours=24)

    recent_rows = (
        db.scalars(
            select(CheckResult)
            .where(CheckResult.target_id == target.id)
            .order_by(CheckResult.checked_at.desc(), CheckResult.id.desc())
            .limit(10)
        )
        .all()
    )
    recent_rows_ordered = list(reversed(recent_rows))

    statuses_24h = list(
        db.scalars(
            select(CheckResult.status).where(
                CheckResult.target_id == target.id,
                CheckResult.checked_at >= cutoff_24h,
            )
        ).all()
    )

    recent_checks = [
        RecentCheckPoint(
            status=row.status,
            latency_ms=round(row.latency_ms, 2),
            status_code=row.status_code,
            checked_at=ensure_utc(row.checked_at) or utc_now(),
        )
        for row in recent_rows_ordered
    ]

    return TargetRead(
        id=target.id,
        name=target.name,
        url=target.url,
        method=target.method,
        interval_seconds=target.interval_seconds,
        timeout_seconds=target.timeout_seconds,
        expected_status=target.expected_status,
        expected_keyword=target.expected_keyword,
        latency_threshold_ms=target.latency_threshold_ms,
        is_active=target.is_active,
        current_status=target.current_status,
        last_checked_at=ensure_utc(target.last_checked_at),
        last_latency_ms=round(target.last_latency_ms, 2) if target.last_latency_ms is not None else None,
        last_status_code=target.last_status_code,
        last_error=target.last_error,
        uptime_24h_pct=compute_uptime_pct(statuses_24h),
        recent_checks=recent_checks,
        created_at=ensure_utc(target.created_at) or utc_now(),
        updated_at=ensure_utc(target.updated_at) or utc_now(),
    )


def get_overview(db: Session) -> OverviewResponse:
    """Calculate top-level dashboard KPI summary."""
    targets = db.scalars(select(Target)).all()
    cutoff_24h = utc_now() - timedelta(hours=24)

    up_count = sum(1 for t in targets if t.current_status == "UP")
    degraded_count = sum(1 for t in targets if t.current_status == "DEGRADED")
    down_count = sum(1 for t in targets if t.current_status == "DOWN")
    unknown_count = sum(1 for t in targets if t.current_status not in ("UP", "DEGRADED", "DOWN"))
    active_targets = sum(1 for t in targets if t.is_active)

    rows_24h = db.execute(
        select(CheckResult.latency_ms, CheckResult.status).where(
            CheckResult.checked_at >= cutoff_24h
        )
    ).all()

    latencies = [float(r.latency_ms) for r in rows_24h if r.latency_ms is not None]
    statuses = [str(r.status) for r in rows_24h]

    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    p95_latency = compute_p95(latencies)
    uptime_pct = compute_uptime_pct(statuses)

    unacked_alerts = db.scalar(
        select(func.count(AlertEvent.id)).where(AlertEvent.acknowledged.is_(False))
    ) or 0

    return OverviewResponse(
        total_targets=len(targets),
        active_targets=active_targets,
        up_count=up_count,
        degraded_count=degraded_count,
        down_count=down_count,
        unknown_count=unknown_count,
        avg_latency_ms=avg_latency,
        p95_latency_ms=p95_latency,
        overall_uptime_pct=uptime_pct,
        unacked_alerts_count=int(unacked_alerts),
        last_updated_at=utc_now(),
    )


def get_target_metrics(db: Session, target: Target, range_key: MetricRange) -> TargetMetricsResponse:
    """Return time-series latency points and summary metrics for a target."""
    delta = RANGE_DELTAS.get(range_key, timedelta(hours=24))
    cutoff = utc_now() - delta

    rows = (
        db.scalars(
            select(CheckResult)
            .where(
                CheckResult.target_id == target.id,
                CheckResult.checked_at >= cutoff,
            )
            .order_by(CheckResult.checked_at.asc(), CheckResult.id.asc())
        )
        .all()
    )

    latencies = [round(float(r.latency_ms), 2) for r in rows]
    statuses = [r.status for r in rows]

    up_checks = sum(1 for s in statuses if s == "UP")
    degraded_checks = sum(1 for s in statuses if s == "DEGRADED")
    down_checks = sum(1 for s in statuses if s == "DOWN")

    points = [
        MetricPoint(
            checked_at=ensure_utc(r.checked_at) or utc_now(),
            latency_ms=round(float(r.latency_ms), 2),
            status=r.status,
            status_code=r.status_code,
        )
        for r in rows
    ]

    return TargetMetricsResponse(
        target_id=target.id,
        target_name=target.name,
        range=range_key,
        avg_latency_ms=round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        p95_latency_ms=compute_p95(latencies),
        min_latency_ms=min(latencies) if latencies else 0.0,
        max_latency_ms=max(latencies) if latencies else 0.0,
        uptime_pct=compute_uptime_pct(statuses),
        total_checks=len(rows),
        up_checks=up_checks,
        degraded_checks=degraded_checks,
        down_checks=down_checks,
        points=points,
    )
