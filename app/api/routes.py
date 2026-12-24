"""REST API routes for PulseWatch monitoring, metrics, CSV export, and alerts."""

import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.models import AlertEvent, CheckResult, Target, utc_now
from app.schemas.schemas import (
    AlertEventRead,
    CheckAllResponse,
    CheckResultRead,
    DeleteResponse,
    OverviewResponse,
    TargetCreate,
    TargetMetricsResponse,
    TargetRead,
    TargetUpdate,
)
from app.services.checker import default_checker
from app.services.metrics import (
    enrich_target_read,
    ensure_utc,
    get_overview,
    get_target_metrics,
)

router = APIRouter(prefix="/api")


def _get_target_or_404(db: Session, target_id: int) -> Target:
    target = db.get(Target, target_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target {target_id} not found",
        )
    return target


@router.get(
    "/overview",
    response_model=OverviewResponse,
    tags=["Overview"],
    summary="Get global KPI summary",
)
def read_overview(db: Session = Depends(get_db)) -> OverviewResponse:
    return get_overview(db)


@router.get(
    "/targets",
    response_model=list[TargetRead],
    tags=["Targets"],
    summary="List all monitored targets",
)
def list_targets(db: Session = Depends(get_db)) -> list[TargetRead]:
    targets = db.scalars(select(Target).order_by(Target.id.asc())).all()
    return [enrich_target_read(db, target) for target in targets]


@router.post(
    "/targets",
    response_model=TargetRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Targets"],
    summary="Create a new monitoring target",
)
def create_target(payload: TargetCreate, db: Session = Depends(get_db)) -> TargetRead:
    target = Target(**payload.model_dump())
    db.add(target)
    db.commit()
    db.refresh(target)
    return enrich_target_read(db, target)


@router.post(
    "/targets/check-all",
    response_model=CheckAllResponse,
    tags=["Targets"],
    summary="Run immediate async health checks across all active targets",
)
async def check_all_targets(db: Session = Depends(get_db)) -> CheckAllResponse:
    targets = list(
        db.scalars(
            select(Target).where(Target.is_active.is_(True)).order_by(Target.id.asc())
        ).all()
    )
    results = await default_checker.check_all_targets(db, targets)
    return CheckAllResponse(
        checked_count=len(results),
        results=[CheckResultRead.model_validate(item) for item in results],
    )


@router.get(
    "/targets/{target_id}",
    response_model=TargetRead,
    tags=["Targets"],
    summary="Get a single target by ID",
)
def get_target(target_id: int, db: Session = Depends(get_db)) -> TargetRead:
    target = _get_target_or_404(db, target_id)
    return enrich_target_read(db, target)


@router.patch(
    "/targets/{target_id}",
    response_model=TargetRead,
    tags=["Targets"],
    summary="Update target configuration",
)
def update_target(
    target_id: int,
    payload: TargetUpdate,
    db: Session = Depends(get_db),
) -> TargetRead:
    target = _get_target_or_404(db, target_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(target, field, value)
    target.updated_at = utc_now()
    db.commit()
    db.refresh(target)
    return enrich_target_read(db, target)


@router.delete(
    "/targets/{target_id}",
    response_model=DeleteResponse,
    tags=["Targets"],
    summary="Delete a target and its history",
)
def delete_target(target_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    target = _get_target_or_404(db, target_id)
    db.delete(target)
    db.commit()
    return DeleteResponse(deleted=True, id=target_id)


@router.post(
    "/targets/{target_id}/check",
    response_model=CheckResultRead,
    tags=["Targets"],
    summary="Trigger an immediate health check for a target",
)
async def check_single_target(
    target_id: int,
    db: Session = Depends(get_db),
) -> CheckResultRead:
    target = _get_target_or_404(db, target_id)
    result = await default_checker.check_target(db, target)
    return CheckResultRead.model_validate(result)


@router.get(
    "/targets/{target_id}/metrics",
    response_model=TargetMetricsResponse,
    tags=["Metrics & Export"],
    summary="Get time-series metrics for a target",
)
def read_target_metrics(
    target_id: int,
    range: Literal["1h", "24h", "7d"] = Query(default="24h", description="Lookback window"),
    db: Session = Depends(get_db),
) -> TargetMetricsResponse:
    target = _get_target_or_404(db, target_id)
    return get_target_metrics(db, target, range)


@router.get(
    "/targets/{target_id}/export.csv",
    tags=["Metrics & Export"],
    summary="Export check history as CSV",
    responses={
        200: {
            "content": {"text/csv": {}},
            "description": "CSV attachment containing historical check results",
        }
    },
)
def export_target_csv(target_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    target = _get_target_or_404(db, target_id)
    rows = db.scalars(
        select(CheckResult)
        .where(CheckResult.target_id == target.id)
        .order_by(CheckResult.checked_at.desc(), CheckResult.id.desc())
    ).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "target_id",
            "target_name",
            "checked_at",
            "status",
            "status_code",
            "latency_ms",
            "keyword_matched",
            "error_type",
            "error_message",
        ]
    )
    for row in rows:
        checked_at = ensure_utc(row.checked_at)
        writer.writerow(
            [
                row.id,
                row.target_id,
                target.name,
                checked_at.isoformat() if checked_at else "",
                row.status,
                row.status_code if row.status_code is not None else "",
                f"{row.latency_ms:.2f}",
                "" if row.keyword_matched is None else str(row.keyword_matched).lower(),
                row.error_type or "",
                row.error_message or "",
            ]
        )

    buffer.seek(0)
    filename = f"pulsewatch-target-{target.id}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _to_alert_read(alert: AlertEvent) -> AlertEventRead:
    return AlertEventRead(
        id=alert.id,
        target_id=alert.target_id,
        target_name=alert.target.name if alert.target else f"Target #{alert.target_id}",
        target_url=alert.target.url if alert.target else "",
        previous_status=alert.previous_status,
        new_status=alert.new_status,
        severity=alert.severity,
        message=alert.message,
        webhook_sent=alert.webhook_sent,
        acknowledged=alert.acknowledged,
        acknowledged_at=ensure_utc(alert.acknowledged_at),
        created_at=ensure_utc(alert.created_at) or utc_now(),
    )


@router.get(
    "/alerts",
    response_model=list[AlertEventRead],
    tags=["Alerts"],
    summary="List recent state-transition alerts",
)
def list_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    unacked_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[AlertEventRead]:
    stmt = (
        select(AlertEvent)
        .options(joinedload(AlertEvent.target))
        .order_by(AlertEvent.created_at.desc(), AlertEvent.id.desc())
        .limit(limit)
    )
    if unacked_only:
        stmt = stmt.where(AlertEvent.acknowledged.is_(False))
    alerts = db.scalars(stmt).all()
    return [_to_alert_read(a) for a in alerts]


@router.post(
    "/alerts/{alert_id}/ack",
    response_model=AlertEventRead,
    tags=["Alerts"],
    summary="Acknowledge an alert event",
)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertEventRead:
    alert = db.scalar(
        select(AlertEvent)
        .options(joinedload(AlertEvent.target))
        .where(AlertEvent.id == alert_id)
    )
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert {alert_id} not found",
        )
    if not alert.acknowledged:
        alert.acknowledged = True
        alert.acknowledged_at = utc_now()
        db.commit()
        db.refresh(alert)
    return _to_alert_read(alert)
