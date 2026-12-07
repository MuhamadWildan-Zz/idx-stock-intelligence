"""Phase 2 tests: adapters, validation, stale detection, ingestion, and market API."""

from datetime import datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord, QuoteTick
from app.data_providers.simulated_adapter import SimulatedStreamAdapter
from app.data_providers.yfinance_adapter import YFinanceAdapter
from app.db.session import AsyncSessionLocal, init_db
from app.main import app
from app.services.ingestion import ingest_historical_ohlcv
from app.services.validation import is_quote_stale, validate_ohlcv_batch

JKT_TZ = ZoneInfo("Asia/Jakarta")


class MockHistoricalAdapter(BaseMarketAdapter):
    """Deterministic adapter for offline unit/integration testing."""

    provider_name = "mock_adapter"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker.strip().upper()

    async def fetch_historical_ohlcv(
        self, ticker: str, timeframe: str = "1d", period: str = "1y"
    ) -> List[OHLCVRecord]:
        now = datetime(2026, 12, 1, 9, 0, tzinfo=JKT_TZ)
        return [
            OHLCVRecord(
                ticker=ticker,
                timeframe=timeframe,
                timestamp=now,
                received_at=now,
                open=9800.0,
                high=9950.0,
                low=9750.0,
                close=9900.0,
                adj_close=9900.0,
                volume=1_500_000,
                is_adjusted=False,
                data_mode=DataMode.HISTORICAL,
                provider_name=self.provider_name,
            ),
            # Duplicate timestamp to test deduplication
            OHLCVRecord(
                ticker=ticker,
                timeframe=timeframe,
                timestamp=now,
                received_at=now,
                open=9800.0,
                high=9950.0,
                low=9750.0,
                close=9900.0,
                adj_close=9900.0,
                volume=1_500_000,
                is_adjusted=False,
                data_mode=DataMode.HISTORICAL,
                provider_name=self.provider_name,
            ),
        ]

    async def fetch_latest_quote(self, ticker: str) -> Optional[QuoteTick]:
        return None


def test_yfinance_ticker_normalization():
    adapter = YFinanceAdapter()
    assert adapter.normalize_ticker("bbca") == "BBCA.JK"
    assert adapter.normalize_ticker("^JKSE") == "^JKSE"
    assert adapter.normalize_ticker("BBCA.JK") == "BBCA.JK"


def test_validation_and_stale_detector():
    now = datetime.now(JKT_TZ)
    records = [
        OHLCVRecord(
            ticker="BBCA",
            timeframe="1d",
            timestamp=now,
            received_at=now,
            open=9000,
            high=9200,
            low=8900,
            close=9100,
            volume=1000,
            data_mode=DataMode.HISTORICAL,
            provider_name="test",
        ),
        # Invalid: high < low
        OHLCVRecord(
            ticker="BBCA",
            timeframe="1d",
            timestamp=now + timedelta(days=1),
            received_at=now,
            open=9000,
            high=8800,
            low=8900,
            close=8850,
            volume=1000,
            data_mode=DataMode.HISTORICAL,
            provider_name="test",
        ),
    ]
    summary = validate_ohlcv_batch(records)
    assert len(summary.valid_records) == 1
    assert summary.invalid_count == 1

    stale_quote = QuoteTick(
        ticker="BBCA",
        exchange_timestamp=now - timedelta(seconds=120),
        received_at=now,
        latency_ms=120_000,
        last_price=9100,
        data_mode=DataMode.DELAYED,
        provider_name="test",
    )
    assert is_quote_stale(stale_quote, threshold_seconds=60) is True


@pytest.mark.asyncio
async def test_ingestion_and_market_api():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        res = await ingest_historical_ohlcv(db, MockHistoricalAdapter(), "BBCA", "1d", "1mo")
        assert res["fetched"] == 2
        assert res["duplicates"] >= 1

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        stocks_res = await client.get("/api/v1/market/stocks")
        assert stocks_res.status_code == 200
        assert stocks_res.json()["count"] >= 20

        ohlcv_res = await client.get("/api/v1/market/ohlcv/BBCA?timeframe=1d")
        assert ohlcv_res.status_code == 200
        assert ohlcv_res.json()["count"] >= 1

        sim_res = await client.get("/api/v1/market/quote/BBCA?mode=simulated")
        assert sim_res.status_code == 200
        assert sim_res.json()["data_mode"] == "SIMULATED"

        logs_res = await client.get("/api/v1/monitoring/logs")
        assert logs_res.status_code == 200
        assert logs_res.json()["count"] >= 1

    await cache.disconnect()
