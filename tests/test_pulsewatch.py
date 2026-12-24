"""Comprehensive unit and API integration tests for PulseWatch."""

import asyncio
import csv
import io
import json
import socket
import ssl
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import routes as api_routes
from app.models.models import AlertEvent, CheckResult, Target, utc_now
from app.services.checker import HealthChecker, classify_error, evaluate_response
from app.services.metrics import compute_p95
from app.services.seed import seed_demo_data


def test_health_and_ui_pages(seeded_client):
    res_health = seeded_client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "ok"

    res_home = seeded_client.get("/")
    assert res_home.status_code == 200
    assert "PulseWatch" in res_home.text
    assert "latency-chart" in res_home.text

    res_docs = seeded_client.get("/docs")
    assert res_docs.status_code == 200
    assert "Swagger UI" in res_docs.text or "swagger" in res_docs.text.lower()


def test_mock_demo_endpoints(client):
    assert client.get("/mock/healthy").status_code == 200
    assert "healthy" in client.get("/mock/healthy").json()["status"]

    slow = client.get("/mock/slow?delay_ms=10")
    assert slow.status_code == 200
    assert slow.json()["delay_ms"] == 10

    assert client.get("/mock/flaky?force=200").status_code == 200
    assert client.get("/mock/flaky?force=503").status_code == 503
    assert client.get("/mock/down").status_code == 500


def test_seed_demo_data_is_idempotent(db: Session):
    created_first = seed_demo_data(db, base_url="http://127.0.0.1:8000")
    assert created_first == 5

    created_second = seed_demo_data(db, base_url="http://127.0.0.1:8000")
    assert created_second == 0

    targets = db.scalars(select(Target)).all()
    assert len(targets) == 5
    results = db.scalars(select(CheckResult)).all()
    assert len(results) == 5 * 48
    alerts = db.scalars(select(AlertEvent)).all()
    assert len(alerts) == 4


def test_targets_crud_and_validation(client):
    # Validation failure for non-http URL
    bad = client.post(
        "/api/targets",
        json={"name": "Bad Scheme", "url": "ftp://example.com/file"},
    )
    assert bad.status_code == 422

    # Create
    create_res = client.post(
        "/api/targets",
        json={
            "name": "Orders API",
            "url": "https://orders.example.com/health",
            "method": "get",
            "interval_seconds": 30,
            "timeout_seconds": 3.0,
            "expected_status": 200,
            "expected_keyword": "ok",
            "latency_threshold_ms": 400,
            "is_active": True,
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["method"] == "GET"
    target_id = created["id"]

    # List & Get
    assert len(client.get("/api/targets").json()) == 1
    got = client.get(f"/api/targets/{target_id}")
    assert got.status_code == 200
    assert got.json()["name"] == "Orders API"

    # Update
    patch_res = client.patch(
        f"/api/targets/{target_id}",
        json={"name": "Orders API v2", "latency_threshold_ms": 250},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Orders API v2"
    assert patch_res.json()["latency_threshold_ms"] == 250

    # Delete
    del_res = client.delete(f"/api/targets/{target_id}")
    assert del_res.status_code == 200
    assert del_res.json() == {"deleted": True, "id": target_id}

    # Not found
    assert client.get(f"/api/targets/{target_id}").status_code == 404
    assert client.patch(f"/api/targets/{target_id}", json={"name": "Ghost"}).status_code == 404
    assert client.delete(f"/api/targets/{target_id}").status_code == 404


def test_error_classification_and_evaluation():
    target = Target(
        name="Unit Target",
        url="https://unit.example.com",
        method="GET",
        expected_status=200,
        expected_keyword="ready",
        latency_threshold_ms=300,
    )

    assert evaluate_response(target, 200, 120.0, "service ready")[0] == "UP"

    status, kw, err_type, _ = evaluate_response(target, 200, 450.0, "service ready")
    assert status == "DEGRADED"
    assert kw is True
    assert err_type == "LATENCY_HIGH"

    status, kw, err_type, _ = evaluate_response(target, 200, 80.0, "missing word")
    assert status == "DOWN"
    assert kw is False
    assert err_type == "KEYWORD_MISMATCH"

    status, _, err_type, _ = evaluate_response(target, 503, 50.0, "ready")
    assert status == "DOWN"
    assert err_type == "HTTP_ERROR"

    assert classify_error(httpx.ReadTimeout("timeout"))[0] == "TIMEOUT"

    dns_exc = httpx.ConnectError("failed")
    dns_exc.__cause__ = socket.gaierror(-2, "Name or service not known")
    assert classify_error(dns_exc)[0] == "DNS_ERROR"

    ssl_exc = httpx.ConnectError("tls fail")
    ssl_exc.__cause__ = ssl.SSLCertVerificationError("certificate verify failed")
    assert classify_error(ssl_exc)[0] == "SSL_ERROR"

    assert classify_error(httpx.ConnectError("Connection refused"))[0] == "CONNECTION_ERROR"


@pytest.mark.asyncio
async def test_flapping_prevention_and_webhook_dispatch(db: Session):
    target = Target(
        name="Billing API",
        url="https://billing.example.com/health",
        method="GET",
        expected_status=200,
        expected_keyword="ok",
        latency_threshold_ms=500,
        timeout_seconds=2.0,
        is_active=True,
        current_status="UNKNOWN",
    )
    db.add(target)
    db.commit()
    db.refresh(target)

    mode = {"response": "up"}
    webhook_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        if mode["response"] == "up":
            return httpx.Response(200, text="status: ok")
        if mode["response"] == "down":
            return httpx.Response(500, text="error")
        if mode["response"] == "timeout":
            raise httpx.ReadTimeout("timed out", request=request)
        return httpx.Response(200, text="missing keyword")

    def webhook_handler(request: httpx.Request) -> httpx.Response:
        webhook_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"ok": True})

    checker = HealthChecker(
        max_concurrency=4,
        transport=httpx.MockTransport(handler),
        webhook_url="https://hooks.example.com/notify",
        webhook_transport=httpx.MockTransport(webhook_handler),
    )

    # Initial check UNKNOWN -> UP should NOT emit an alert
    res1 = await checker.check_target(db, target)
    assert res1.status == "UP"
    assert db.scalars(select(AlertEvent)).all() == []

    # Repeated UP -> UP should NOT emit an alert
    res2 = await checker.check_target(db, target)
    assert res2.status == "UP"
    assert db.scalars(select(AlertEvent)).all() == []

    # Transition UP -> DOWN should emit CRITICAL alert and call webhook
    mode["response"] = "down"
    res3 = await checker.check_target(db, target)
    assert res3.status == "DOWN"
    alerts = db.scalars(select(AlertEvent)).all()
    assert len(alerts) == 1
    assert alerts[0].severity == "CRITICAL"
    assert alerts[0].webhook_sent is True
    assert len(webhook_payloads) == 1
    assert "embeds" in webhook_payloads[0] and "text" in webhook_payloads[0]

    # Repeated DOWN -> DOWN (even with different error) should NOT emit another alert
    mode["response"] = "timeout"
    res4 = await checker.check_target(db, target)
    assert res4.status == "DOWN"
    assert res4.error_type == "TIMEOUT"
    assert len(db.scalars(select(AlertEvent)).all()) == 1

    # Recovery DOWN -> UP should emit RECOVERY alert
    mode["response"] = "up"
    res5 = await checker.check_target(db, target)
    assert res5.status == "UP"
    alerts_after = db.scalars(select(AlertEvent).order_by(AlertEvent.id.asc())).all()
    assert len(alerts_after) == 2
    assert alerts_after[1].severity == "RECOVERY"
    assert len(webhook_payloads) == 2


def test_check_all_endpoint_with_mock_transport(client, db: Session, monkeypatch):
    t1 = Target(name="Svc A", url="https://a.example.com", method="GET", expected_status=200, latency_threshold_ms=500, is_active=True)
    t2 = Target(name="Svc B", url="https://b.example.com", method="GET", expected_status=200, latency_threshold_ms=500, is_active=True)
    t_inactive = Target(name="Paused", url="https://p.example.com", method="GET", expected_status=200, latency_threshold_ms=500, is_active=False)
    db.add_all([t1, t2, t_inactive])
    db.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if "a.example.com" in str(request.url):
            return httpx.Response(200, text="ok")
        return httpx.Response(503, text="unavailable")

    mock_checker = HealthChecker(max_concurrency=2, transport=httpx.MockTransport(handler), webhook_url="")
    monkeypatch.setattr(api_routes, "default_checker", mock_checker)

    res = client.post("/api/targets/check-all")
    assert res.status_code == 200
    body = res.json()
    assert body["checked_count"] == 2
    statuses = sorted(item["status"] for item in body["results"])
    assert statuses == ["DOWN", "UP"]


def test_overview_metrics_csv_and_alerts_flow(seeded_client, db: Session):
    overview = seeded_client.get("/api/overview")
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["total_targets"] == 5
    assert ov["up_count"] + ov["degraded_count"] + ov["down_count"] == 5
    assert ov["p95_latency_ms"] >= ov["avg_latency_ms"] > 0
    assert ov["unacked_alerts_count"] == 2

    targets = seeded_client.get("/api/targets").json()
    assert len(targets[0]["recent_checks"]) == 10
    target_id = targets[0]["id"]

    # Add an old 3-day-ago point to test 7d vs 1h/24h range slicing
    db.add(
        CheckResult(
            target_id=target_id,
            status="UP",
            status_code=200,
            latency_ms=42.0,
            checked_at=utc_now() - timedelta(days=3),
        )
    )
    db.commit()

    m1h = seeded_client.get(f"/api/targets/{target_id}/metrics?range=1h").json()
    m24h = seeded_client.get(f"/api/targets/{target_id}/metrics?range=24h").json()
    m7d = seeded_client.get(f"/api/targets/{target_id}/metrics?range=7d").json()
    assert m1h["total_checks"] <= m24h["total_checks"] < m7d["total_checks"]
    assert m24h["p95_latency_ms"] >= m24h["avg_latency_ms"]

    # CSV Export
    csv_res = seeded_client.get(f"/api/targets/{target_id}/export.csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert f"pulsewatch-target-{target_id}.csv" in csv_res.headers["content-disposition"]
    parsed_rows = list(csv.reader(io.StringIO(csv_res.text)))
    assert parsed_rows[0][0] == "id"
    assert len(parsed_rows) > 40

    # Alerts & ack
    unacked = seeded_client.get("/api/alerts?unacked_only=true").json()
    assert len(unacked) == 2
    alert_id = unacked[0]["id"]

    ack_res = seeded_client.post(f"/api/alerts/{alert_id}/ack")
    assert ack_res.status_code == 200
    assert ack_res.json()["acknowledged"] is True
    assert ack_res.json()["acknowledged_at"] is not None

    assert len(seeded_client.get("/api/alerts?unacked_only=true").json()) == 1
    assert seeded_client.post("/api/alerts/999999/ack").status_code == 404


def test_compute_p95_helper():
    assert compute_p95([]) == 0.0
    assert compute_p95([10.0]) == 10.0
    assert compute_p95([float(i) for i in range(1, 101)]) == 95.0
