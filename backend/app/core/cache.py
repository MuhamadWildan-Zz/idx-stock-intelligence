"""Unified cache layer supporting Redis with automatic free in-memory fallback."""

import logging
import time
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("idx_intelligence.cache")


class CacheManager:
    """Async cache manager using Redis when enabled, or in-memory TTL store otherwise."""

    def __init__(self, redis_enabled: bool = False, redis_url: str = "") -> None:
        self._redis_enabled = redis_enabled
        self._redis_url = redis_url
        self._redis_client: Any = None
        self._memory_store: Dict[str, Tuple[Any, Optional[float]]] = {}
        self.backend_name: str = "memory"

    async def connect(self) -> None:
        """Initialize Redis connection if enabled; fall back cleanly to memory."""
        if not self._redis_enabled or not self._redis_url:
            self.backend_name = "memory"
            logger.info("Cache initialized in free local in-memory mode.")
            return

        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self._redis_url, decode_responses=True)
            await client.ping()
            self._redis_client = client
            self.backend_name = "redis"
            logger.info("Cache connected to Redis at %s", self._redis_url)
        except Exception as exc:
            self._redis_client = None
            self.backend_name = "memory"
            logger.warning("Redis unavailable (%s); falling back to in-memory cache.", exc)

    async def disconnect(self) -> None:
        """Close Redis connection if active."""
        if self._redis_client is not None:
            await self._redis_client.aclose()
            self._redis_client = None

    async def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        """Store a string value with optional TTL in seconds."""
        if self._redis_client is not None:
            await self._redis_client.set(key, value, ex=ttl_seconds)
            return
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
        self._memory_store[key] = (value, expires_at)

    async def get(self, key: str) -> Optional[str]:
        """Retrieve a cached string value if present and not expired."""
        if self._redis_client is not None:
            return await self._redis_client.get(key)
        entry = self._memory_store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and time.monotonic() > expires_at:
            self._memory_store.pop(key, None)
            return None
        return value

    async def health(self) -> Dict[str, str]:
        """Return cache backend health status."""
        if self._redis_client is not None:
            try:
                await self._redis_client.ping()
                return {"status": "healthy", "backend": "redis"}
            except Exception as exc:
                return {"status": "degraded", "backend": "redis", "error": str(exc)}
        return {"status": "healthy", "backend": "memory"}
