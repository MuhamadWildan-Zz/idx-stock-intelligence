"""FastAPI application entry point for IDX Stock Market Intelligence System."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.analysis import router as analysis_router
from app.api.v1.backtesting import router as backtesting_router
from app.api.v1.fundamental_news import router as fundamental_news_router
from app.api.v1.health import router as health_router
from app.api.v1.market import router as market_router
from app.api.v1.predictions import router as predictions_router
from app.api.v1.screener_risk import router as screener_risk_router
from app.api.v1.ws import router as ws_router
from app.core.cache import CacheManager
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import AsyncSessionLocal, init_db
from app.services.ingestion import seed_idx_universe

settings = get_settings()
setup_logging(logging.DEBUG if settings.DEBUG else logging.INFO)
logger = logging.getLogger("idx_intelligence.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and cache on startup; clean up on shutdown."""
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.TIMEZONE)
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_idx_universe(db)
    cache = CacheManager(
        redis_enabled=settings.REDIS_ENABLED,
        redis_url=settings.REDIS_URL,
    )
    await cache.connect()
    app.state.cache = cache
    yield
    await cache.disconnect()
    logger.info("Shutdown complete.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Real-Time Stock Market Analysis & Intelligence System (IDX / BEI)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(market_router)
app.include_router(analysis_router)
app.include_router(fundamental_news_router)
app.include_router(predictions_router)
app.include_router(screener_risk_router)
app.include_router(backtesting_router)
app.include_router(ws_router)
