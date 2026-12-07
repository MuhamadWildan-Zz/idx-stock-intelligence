"""Phase 1 tests: configuration, cache fallback, database health, and API endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.core.config import get_settings
from app.db.session import init_db
from app.main import app


def test_settings_defaults():
    """Verify IDX-specific defaults and timezone configuration."""
    settings = get_settings()
    assert settings.TIMEZONE == "Asia/Jakarta"
    assert settings.DEFAULT_EXCHANGE == "IDX"
    assert settings.DEFAULT_CURRENCY == "IDR"
    assert settings.DEFAULT_DATA_MODE in {"DELAYED", "SIMULATED", "REALTIME", "HISTORICAL"}


@pytest.mark.asyncio
async def test_in_memory_cache_fallback():
    """Verify free in-memory cache works when Redis is disabled."""
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    assert cache.backend_name == "memory"

    await cache.set("idx:test", "BBCA", ttl_seconds=30)
    assert await cache.get("idx:test") == "BBCA"
    health = await cache.health()
    assert health["status"] == "healthy"
    assert health["backend"] == "memory"
    await cache.disconnect()


@pytest.mark.asyncio
async def test_health_and_system_info_endpoints():
    """Verify /health and /api/v1/system/info return 200 OK with expected fields."""
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res_health = await client.get("/health")
        assert res_health.status_code == 200
        data = res_health.json()
        assert data["status"] == "ok"
        assert data["timezone"] == "Asia/Jakarta"
        assert data["database"]["status"] == "healthy"
        assert data["cache"]["status"] == "healthy"

        res_info = await client.get("/api/v1/system/info")
        assert res_info.status_code == 200
        info = res_info.json()
        assert info["default_exchange"] == "IDX"
        assert info["default_currency"] == "IDR"
        assert info["cost_tier"] == "FREE_LOCAL_STACK"

    await cache.disconnect()
