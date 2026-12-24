"""Built-in demo endpoints for immediate local testing and demonstrations."""

import asyncio
import random

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/mock", tags=["Demo Mock"])


@router.get(
    "/healthy",
    summary="Demo healthy endpoint (200 OK)",
    description="Returns a fast 200 JSON response containing the keyword 'healthy'.",
)
async def mock_healthy() -> dict:
    return {"status": "healthy", "service": "pulsewatch-demo", "ok": True}


@router.get(
    "/slow",
    summary="Demo slow endpoint (simulated latency)",
    description="Waits for `delay_ms` (capped at 5000ms) before returning 200 OK.",
)
async def mock_slow(
    delay_ms: int = Query(default=950, ge=0, le=5000, description="Simulated latency in milliseconds"),
) -> dict:
    clamped = min(delay_ms, 5000)
    await asyncio.sleep(clamped / 1000.0)
    return {"status": "slow", "delay_ms": clamped}


@router.get(
    "/flaky",
    summary="Demo flaky endpoint (intermittent 503)",
    description="Returns HTTP 503 roughly 35% of the time and 200 otherwise. Pass `?force=200` or `?force=503` for deterministic tests.",
)
async def mock_flaky(
    force: int | None = Query(default=None, description="Optional forced status code (200 or 503)"),
) -> JSONResponse:
    if force == 503:
        should_fail = True
    elif force == 200:
        should_fail = False
    else:
        should_fail = random.random() < 0.35

    if should_fail:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "detail": "Simulated intermittent 503 error"},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "healthy", "detail": "Recovered response"},
    )


@router.get(
    "/down",
    summary="Demo failing endpoint (500 error)",
    description="Always returns HTTP 500 to simulate an upstream service outage.",
)
async def mock_down() -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"status": "down", "detail": "Simulated upstream failure"},
    )
