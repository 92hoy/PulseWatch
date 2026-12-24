"""Shared pytest fixtures using an isolated temporary SQLite database."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import Base, create_db_engine, get_db, init_db
from app.main import app
from app.services.seed import seed_demo_data


@pytest.fixture()
def db_session_factory(tmp_path: Path):
    db_file = tmp_path / "test_pulsewatch.db"
    test_engine = create_db_engine(f"sqlite:///{db_file}")
    init_db(test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def db(db_session_factory) -> Generator[Session, None, None]:
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session_factory, monkeypatch) -> Generator[TestClient, None, None]:
    # Disable background APScheduler and external lifespan seeding on production DB during tests.
    monkeypatch.setattr(settings, "ENABLE_SCHEDULER", False)
    monkeypatch.setattr(settings, "SEED_DEMO_DATA", False)
    monkeypatch.setattr(settings, "WEBHOOK_URL", "")

    def _override_get_db() -> Generator[Session, None, None]:
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_client(client: TestClient, db: Session) -> TestClient:
    seed_demo_data(db, base_url="http://testserver")
    return client
