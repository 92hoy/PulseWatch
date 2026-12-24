"""PulseWatch FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.mock import router as mock_router
from app.api.routes import router as api_router
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.schemas.schemas import HealthResponse
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.seed import seed_demo_data

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize DB, seed demo data if empty, and manage APScheduler lifecycle."""
    init_db()
    if settings.SEED_DEMO_DATA:
        db = SessionLocal()
        try:
            seed_demo_data(db, base_url=settings.BASE_URL)
        finally:
            db.close()

    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


OPENAPI_TAGS = [
    {"name": "Overview", "description": "Global uptime, latency, and alert KPI summaries."},
    {"name": "Targets", "description": "CRUD operations and manual health-check triggers."},
    {"name": "Metrics & Export", "description": "Time-series latency metrics and CSV history export."},
    {"name": "Alerts", "description": "State-transition alert feed and acknowledgment endpoints."},
    {"name": "Demo Mock", "description": "Built-in demo endpoints for immediate local verification."},
]

app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version=settings.APP_VERSION,
    description=(
        "실시간 웹사이트·API 상태 모니터링 & 알림 대시보드 REST API. "
        "비동기 병렬 헬스체크(`httpx` + `asyncio` + `APScheduler`), 상태 전환 알림(Flapping 방지), "
        "시계열 P95/가동률 집계 및 CSV 내보내기를 제공합니다."
    ),
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app.include_router(api_router)
app.include_router(mock_router)


@app.get("/health", response_model=HealthResponse, tags=["Overview"], summary="Service health probe")
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", version=settings.APP_VERSION)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard_home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.APP_NAME,
            "app_version": settings.APP_VERSION,
        },
    )
