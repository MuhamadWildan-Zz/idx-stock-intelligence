"""Market data ingestion service for seeding universe and persisting OHLCV."""

from datetime import datetime
import time
from typing import Dict, List
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_providers.base import BaseMarketAdapter
from app.data_providers.idx_universe import IDX_DEFAULT_UNIVERSE
from app.db.models import MarketOHLCV, Stock, SystemMonitoringLog
from app.services.validation import validate_ohlcv_batch

JKT_TZ = ZoneInfo("Asia/Jakarta")


async def seed_idx_universe(db: AsyncSession) -> int:
    """Insert curated IDX liquid stocks & IHSG benchmark if not already present."""
    existing_res = await db.execute(select(Stock.ticker))
    existing = set(existing_res.scalars().all())

    added = 0
    for item in IDX_DEFAULT_UNIVERSE:
        if item["ticker"] not in existing:
            db.add(
                Stock(
                    ticker=item["ticker"],
                    exchange=item["exchange"],
                    company_name=item["company_name"],
                    sector=item["sector"],
                    lot_size=100,
                    is_active=True,
                    is_suspended=False,
                )
            )
            added += 1
    if added > 0:
        await db.commit()
    return added


async def ingest_historical_ohlcv(
    db: AsyncSession,
    adapter: BaseMarketAdapter,
    ticker: str,
    timeframe: str = "1d",
    period: str = "1y",
) -> Dict[str, object]:
    """Fetch, validate, and store historical OHLCV candles with monitoring log."""
    clean_ticker = ticker.strip().upper()
    t0 = time.perf_counter()
    now = datetime.now(JKT_TZ)

    # Ensure stock row exists
    stock_exists = await db.get(Stock, clean_ticker)
    if stock_exists is None:
        db.add(
            Stock(
                ticker=clean_ticker,
                exchange="IDX",
                company_name=clean_ticker,
                sector="Unknown",
                lot_size=100,
                is_active=True,
                is_suspended=False,
            )
        )
        await db.flush()

    try:
        raw_records = await adapter.fetch_historical_ohlcv(
            ticker=clean_ticker,
            timeframe=timeframe,
            period=period,
        )
        summary = validate_ohlcv_batch(raw_records)

        # Query existing timestamps for this ticker & timeframe to avoid PK collision
        existing_ts_res = await db.execute(
            select(MarketOHLCV.timestamp).where(
                MarketOHLCV.ticker == clean_ticker,
                MarketOHLCV.timeframe == timeframe,
            )
        )
        existing_ts = {
            ts.replace(tzinfo=JKT_TZ) if ts.tzinfo is None else ts.astimezone(JKT_TZ)
            for ts in existing_ts_res.scalars().all()
        }

        inserted = 0
        skipped_existing = 0
        for rec in summary.valid_records:
            rec_ts = rec.timestamp.astimezone(JKT_TZ) if rec.timestamp.tzinfo else rec.timestamp.replace(tzinfo=JKT_TZ)
            if rec_ts in existing_ts:
                skipped_existing += 1
                continue
            db.add(
                MarketOHLCV(
                    timestamp=rec_ts,
                    ticker=clean_ticker,
                    timeframe=rec.timeframe,
                    open=rec.open,
                    high=rec.high,
                    low=rec.low,
                    close=rec.close,
                    adj_close=rec.adj_close,
                    volume=rec.volume,
                    is_adjusted=rec.is_adjusted,
                    data_mode=rec.data_mode.value,
                    received_at=rec.received_at,
                )
            )
            inserted += 1

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        db.add(
            SystemMonitoringLog(
                service_name="ingestion",
                provider_name=adapter.provider_name,
                status="OK" if len(summary.valid_records) > 0 else "EMPTY",
                latency_ms=latency_ms,
                missing_count=summary.invalid_count,
                duplicate_count=summary.duplicate_count + skipped_existing,
                logged_at=now,
            )
        )
        await db.commit()
        return {
            "ticker": clean_ticker,
            "timeframe": timeframe,
            "provider": adapter.provider_name,
            "fetched": len(raw_records),
            "inserted": inserted,
            "invalid": summary.invalid_count,
            "duplicates": summary.duplicate_count + skipped_existing,
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        await db.rollback()
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        db.add(
            SystemMonitoringLog(
                service_name="ingestion",
                provider_name=adapter.provider_name,
                status="ERROR",
                latency_ms=latency_ms,
                error_message=str(exc),
                logged_at=now,
            )
        )
        await db.commit()
        raise
