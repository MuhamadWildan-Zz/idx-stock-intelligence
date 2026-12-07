"""Async SQLAlchemy engine, session management, and database health check."""

import os
from pathlib import Path
from typing import AsyncGenerator, Dict
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Base

settings = get_settings()
database_url = make_url(settings.DATABASE_URL)

if database_url.get_backend_name() == "sqlite" and database_url.database:
    database_path = Path(database_url.database)
    if os.getenv("VERCEL") and not database_path.is_absolute():
        database_url = database_url.set(database=f"/tmp/{database_path.name}")
    else:
        database_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_async_engine(
    database_url,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Create database tables if they do not exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_db_health() -> Dict[str, str]:
    """Verify database connectivity via lightweight SELECT 1."""
    dialect = engine.dialect.name
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "healthy", "dialect": dialect}
    except Exception as exc:
        return {"status": "unhealthy", "dialect": dialect, "error": str(exc)}
