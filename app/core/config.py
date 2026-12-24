"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or `.env`."""

    APP_NAME: str = "PulseWatch"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite:///./pulsewatch.db"
    BASE_URL: str = "http://127.0.0.1:8000"

    MAX_CONCURRENT_CHECKS: int = 10
    SCHEDULER_INTERVAL_SECONDS: int = 30
    ENABLE_SCHEDULER: bool = True
    SEED_DEMO_DATA: bool = True

    WEBHOOK_URL: str = ""
    WEBHOOK_TIMEOUT_SECONDS: float = 5.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
