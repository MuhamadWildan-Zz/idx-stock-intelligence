"""Market data, ingestion, and monitoring REST API endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_providers.simulated_adapter import SimulatedStreamAdapter
from app.data_providers.yfinance_adapter import YFinanceAdapter
from app.db.models import MarketOHLCV, Stock, SystemMonitoringLog
from app.db.session import get_db
from app.services.ingestion import ingest_historical_ohlcv, seed_idx_universe

router = APIRouter(prefix="/api/v1", tags=["Market Data"])

_yf_adapter = YFinanceAdapter()
_sim_adapter = SimulatedStreamAdapter()


@router.get("/market/stocks")
async def list_stocks(
    exchange: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """List tracked stocks; auto-seeds curated IDX universe on first call."""
    res = await db.execute(select(Stock).order_by(Stock.ticker))
    stocks = res.scalars().all()
    if len(stocks) <= 1:
        await seed_idx_universe(db)
        res = await db.execute(select(Stock).order_by(Stock.ticker))
        stocks = res.scalars().all()

    if exchange:
        stocks = [s for s in stocks if s.exchange.upper() == exchange.upper()]

    return {
        "count": len(stocks),
        "stocks": [
            {
                "ticker": s.ticker,
                "exchange": s.exchange,
                "company_name": s.company_name,
                "sector": s.sector,
                "lot_size": s.lot_size,
                "is_active": s.is_active,
                "is_suspended": s.is_suspended,
            }
            for s in stocks
        ],
    }


@router.post("/market/ingest/{ticker}")
async def ingest_ticker_ohlcv(
    ticker: str,
    timeframe: str = Query(default="1d"),
    period: str = Query(default="1y"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Trigger historical OHLCV ingestion for a ticker using free YFinanceAdapter."""
    try:
        result = await ingest_historical_ohlcv(
            db=db,
            adapter=_yf_adapter,
            ticker=ticker,
            timeframe=timeframe,
            period=period,
        )
        return {"status": "ok", **result}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Ingestion failed: {exc}") from exc


@router.get("/market/ohlcv/{ticker}")
async def get_ohlcv(
    ticker: str,
    timeframe: str = Query(default="1d"),
    limit: int = Query(default=200, ge=1, le=2000),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return stored OHLCV candles ordered chronologically."""
    clean = ticker.strip().upper()
    stmt = (
        select(MarketOHLCV)
        .where(MarketOHLCV.ticker == clean, MarketOHLCV.timeframe == timeframe)
        .order_by(desc(MarketOHLCV.timestamp))
        .limit(limit)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    rows.reverse()

    return {
        "ticker": clean,
        "timeframe": timeframe,
        "count": len(rows),
        "candles": [
            {
                "timestamp": r.timestamp.isoformat(),
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "adj_close": float(r.adj_close) if r.adj_close is not None else None,
                "volume": int(r.volume),
                "is_adjusted": r.is_adjusted,
                "data_mode": r.data_mode,
                "received_at": r.received_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/market/quote/{ticker}")
async def get_latest_quote(
    ticker: str,
    mode: str = Query(default="delayed", pattern="^(delayed|simulated)$"),
) -> dict:
    """Return latest quote from delayed provider or simulated stream."""
    adapter = _sim_adapter if mode == "simulated" else _yf_adapter
    quote = await adapter.fetch_latest_quote(ticker)
    if quote is None:
        raise HTTPException(status_code=404, detail=f"Quote not available for {ticker}")
    return quote.model_dump(mode="json")


@router.get("/monitoring/logs")
async def get_monitoring_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return recent data ingestion and provider monitoring logs."""
    stmt = select(SystemMonitoringLog).order_by(desc(SystemMonitoringLog.logged_at)).limit(limit)
    logs = (await db.execute(stmt)).scalars().all()
    return {
        "count": len(logs),
        "logs": [
            {
                "id": log.id,
                "service_name": log.service_name,
                "provider_name": log.provider_name,
                "status": log.status,
                "latency_ms": float(log.latency_ms) if log.latency_ms is not None else None,
                "missing_count": log.missing_count,
                "duplicate_count": log.duplicate_count,
                "error_message": log.error_message,
                "logged_at": log.logged_at.isoformat(),
            }
            for log in logs
        ],
    }
