"""Pydantic v2 request and response schemas for PulseWatch."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_METHODS = {"GET", "HEAD", "POST"}
TargetStatus = Literal["UP", "DEGRADED", "DOWN", "UNKNOWN"]
MetricRange = Literal["1h", "24h", "7d"]


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"


class RecentCheckPoint(BaseModel):
    """Compact check status item used for mini uptime spark bars."""

    model_config = ConfigDict(from_attributes=True)

    status: str
    latency_ms: float
    status_code: Optional[int] = None
    checked_at: datetime


class TargetBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, examples=["Production Auth API"])
    url: str = Field(..., min_length=7, max_length=500, examples=["https://api.example.com/health"])
    method: str = Field(default="GET", examples=["GET"])
    interval_seconds: int = Field(default=60, ge=10, le=3600, examples=[60])
    timeout_seconds: float = Field(default=5.0, ge=0.5, le=60.0, examples=[5.0])
    expected_status: int = Field(default=200, ge=100, le=599, examples=[200])
    expected_keyword: Optional[str] = Field(default=None, max_length=255, examples=["healthy"])
    latency_threshold_ms: int = Field(default=800, ge=50, le=60000, examples=[500])
    is_active: bool = Field(default=True)

    @field_validator("url")
    @classmethod
    def validate_url_scheme(cls, value: str) -> str:
        trimmed = value.strip()
        if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        return trimmed

    @field_validator("method")
    @classmethod
    def validate_method(cls, value: str) -> str:
        upper = value.strip().upper()
        if upper not in ALLOWED_METHODS:
            raise ValueError(f"method must be one of {sorted(ALLOWED_METHODS)}")
        return upper

    @field_validator("expected_keyword")
    @classmethod
    def normalize_keyword(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed if trimmed else None


class TargetCreate(TargetBase):
    """Payload to register a new monitoring target."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Payment Gateway Health",
                "url": "http://127.0.0.1:8000/mock/healthy",
                "method": "GET",
                "interval_seconds": 60,
                "timeout_seconds": 5.0,
                "expected_status": 200,
                "expected_keyword": "healthy",
                "latency_threshold_ms": 500,
                "is_active": True,
            }
        }
    )


class TargetUpdate(BaseModel):
    """Partial update payload for an existing target."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    url: Optional[str] = Field(default=None, min_length=7, max_length=500)
    method: Optional[str] = Field(default=None)
    interval_seconds: Optional[int] = Field(default=None, ge=10, le=3600)
    timeout_seconds: Optional[float] = Field(default=None, ge=0.5, le=60.0)
    expected_status: Optional[int] = Field(default=None, ge=100, le=599)
    expected_keyword: Optional[str] = Field(default=None, max_length=255)
    latency_threshold_ms: Optional[int] = Field(default=None, ge=50, le=60000)
    is_active: Optional[bool] = Field(default=None)

    @field_validator("url")
    @classmethod
    def validate_url_scheme(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        trimmed = value.strip()
        if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        return trimmed

    @field_validator("method")
    @classmethod
    def validate_method(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        upper = value.strip().upper()
        if upper not in ALLOWED_METHODS:
            raise ValueError(f"method must be one of {sorted(ALLOWED_METHODS)}")
        return upper

    @field_validator("expected_keyword")
    @classmethod
    def normalize_keyword(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed if trimmed else None


class TargetRead(BaseModel):
    """Full target representation enriched with latest uptime metrics."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    method: str
    interval_seconds: int
    timeout_seconds: float
    expected_status: int
    expected_keyword: Optional[str] = None
    latency_threshold_ms: int
    is_active: bool
    current_status: str
    last_checked_at: Optional[datetime] = None
    last_latency_ms: Optional[float] = None
    last_status_code: Optional[int] = None
    last_error: Optional[str] = None
    uptime_24h_pct: float = 0.0
    recent_checks: list[RecentCheckPoint] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DeleteResponse(BaseModel):
    deleted: bool = True
    id: int


class CheckResultRead(BaseModel):
    """Health check result returned by manual check endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    status: str
    status_code: Optional[int] = None
    latency_ms: float
    keyword_matched: Optional[bool] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    checked_at: datetime


class CheckAllResponse(BaseModel):
    checked_count: int
    results: list[CheckResultRead]


class MetricPoint(BaseModel):
    checked_at: datetime
    latency_ms: float
    status: str
    status_code: Optional[int] = None


class TargetMetricsResponse(BaseModel):
    """Aggregated time-series metrics for a target."""

    target_id: int
    target_name: str
    range: MetricRange
    avg_latency_ms: float
    p95_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    uptime_pct: float
    total_checks: int
    up_checks: int
    degraded_checks: int
    down_checks: int
    points: list[MetricPoint]


class OverviewResponse(BaseModel):
    """Top-level KPI summary shown on the PulseWatch dashboard."""

    total_targets: int
    active_targets: int
    up_count: int
    degraded_count: int
    down_count: int
    unknown_count: int
    avg_latency_ms: float
    p95_latency_ms: float
    overall_uptime_pct: float
    unacked_alerts_count: int
    last_updated_at: datetime


class AlertEventRead(BaseModel):
    """State-transition alert item enriched with target metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    target_id: int
    target_name: str
    target_url: str
    previous_status: str
    new_status: str
    severity: str
    message: str
    webhook_sent: bool
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    created_at: datetime
