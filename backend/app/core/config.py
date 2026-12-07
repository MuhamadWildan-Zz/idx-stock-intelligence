"""Application configuration using environment variables."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings loaded from .env and environment variables."""

    APP_NAME: str = "IDX Stock Market Intelligence System"
    APP_ENV: str = "development"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    TIMEZONE: str = "Asia/Jakarta"
    DEFAULT_EXCHANGE: str = "IDX"
    DEFAULT_CURRENCY: str = "IDR"

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/idx_intelligence.db"
    REDIS_ENABLED: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"

    DEFAULT_DATA_MODE: str = "DELAYED"
    STALE_THRESHOLD_SECONDS: int = 60
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
