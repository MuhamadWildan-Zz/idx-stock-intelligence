"""Health check and system metadata API endpoints."""

from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.db.session import check_db_health

router = APIRouter(tags=["System"])


@router.get("/health")
async def health_check(request: Request) -> dict:
    """Return service, database, and cache health status."""
    settings = get_settings()
    db_status = await check_db_health()
    cache_status = await request.app.state.cache.health()

    overall = (
        "ok"
        if db_status.get("status") == "healthy" and cache_status.get("status") == "healthy"
        else "degraded"
    )
    now_jkt = datetime.now(ZoneInfo(settings.TIMEZONE)).isoformat(timespec="seconds")

    return {
        "status": overall,
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "timezone": settings.TIMEZONE,
        "server_time": now_jkt,
        "data_mode": settings.DEFAULT_DATA_MODE,
        "database": db_status,
        "cache": cache_status,
    }


@router.get("/api/v1/system/info")
async def system_info() -> dict:
    """Return non-sensitive platform configuration for frontend display."""
    settings = get_settings()
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "default_exchange": settings.DEFAULT_EXCHANGE,
        "default_currency": settings.DEFAULT_CURRENCY,
        "timezone": settings.TIMEZONE,
        "data_mode": settings.DEFAULT_DATA_MODE,
        "supported_exchanges": ["IDX", "NYSE", "NASDAQ", "SGX"],
        "cost_tier": "FREE_LOCAL_STACK",
    }
