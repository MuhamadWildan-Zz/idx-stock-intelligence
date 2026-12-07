"""Phase 3 tests: technical indicators, GARCH/volatility regime, volume anomalies, price action, RS, order flow."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord, QuoteTick
from app.db.session import AsyncSessionLocal, init_db
from app.engines.orderflow import OrderBookInput, OrderBookLevel, compute_order_flow_metrics
from app.engines.price_action import analyze_price_action
from app.engines.relative_strength import compute_relative_strength
from app.engines.technical import (
    TechnicalConfig,
    compute_technical_indicators,
    summarize_technical_consensus,
)
from app.engines.volatility import classify_volatility_regime
from app.engines.volume_anomaly import detect_volume_anomalies
from app.main import app
from app.services.ingestion import ingest_historical_ohlcv

JKT_TZ = ZoneInfo("Asia/Jakarta")


def _make_sample_df(n: int = 80, spike_last_vol: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    base_dt = datetime(2026, 6, 1, 9, 0, tzinfo=JKT_TZ)
    rows = []
    price = 9000.0
    for i in range(n):
        drift = 18.0 if i > 30 else 5.0
        step = drift + float(rng.normal(0, 45))
        open_p = price
        close_p = max(open_p + step, 100.0)
        high_p = max(open_p, close_p) + abs(float(rng.normal(25, 10)))
        low_p = min(open_p, close_p) - abs(float(rng.normal(25, 10)))
        vol = int(1_000_000 + rng.integers(0, 200_000))
        if spike_last_vol and i == n - 1:
            vol = 8_500_000
            close_p = high_p + 120.0
            high_p = close_p + 20.0
        rows.append(
            {
                "timestamp": base_dt + timedelta(days=i),
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": vol,
                "data_mode": "HISTORICAL",
            }
        )
        price = close_p
    return pd.DataFrame(rows)


def test_technical_indicators_and_consensus():
    df = _make_sample_df(80)
    cfg = TechnicalConfig(sma_short=10, sma_mid=20)
    ind = compute_technical_indicators(df, config=cfg)

    expected_cols = {
        "sma_10", "sma_20", "ema_12", "ema_26", "macd", "macd_signal", "macd_hist",
        "adx", "plus_di", "minus_di", "psar", "rsi", "stoch_k", "stoch_d",
        "roc", "momentum", "williams_r", "bb_upper", "bb_middle", "bb_lower",
        "atr", "hist_volatility", "realized_volatility", "obv", "mfi", "vwap",
        "ad_line", "relative_volume",
    }
    assert expected_cols.issubset(set(ind.columns))

    # Verify exact SMA_10 on the last row
    expected_sma10 = df["close"].tail(10).mean()
    assert pytest.approx(expected_sma10, rel=1e-6) == float(ind["sma_10"].iloc[-1])

    # RSI bounded [0, 100]
    rsi_valid = ind["rsi"].dropna()
    assert ((rsi_valid >= 0) & (rsi_valid <= 100)).all()

    consensus = summarize_technical_consensus(ind, config=cfg)
    assert consensus["signal"] in {"BULLISH", "NEUTRAL", "BEARISH"}
    assert 0 <= consensus["score"] <= 100
    assert len(consensus["factors"]) >= 1


def test_volatility_regime_and_garch():
    df = _make_sample_df(90)
    ind = compute_technical_indicators(df)
    vol_info = classify_volatility_regime(ind)
    assert vol_info["regime"] in {"LOW", "NORMAL", "HIGH", "EXTREME"}
    assert vol_info["garch_annualized_vol"] is not None
    assert vol_info["garch_annualized_vol"] > 0


def test_volume_anomaly_and_price_action():
    df = _make_sample_df(60, spike_last_vol=True)
    anom = detect_volume_anomalies(df, window=20, z_threshold=2.0)
    assert anom["latest_z_score"] is not None
    assert anom["latest_z_score"] >= 2.0
    assert "ABNORMAL_VOLUME_SPIKE" in anom["current_flags"]

    pa = analyze_price_action(df, lookback=20)
    assert pa["support"] is not None and pa["resistance"] is not None
    assert pa["breakout"] is True
    assert pa["structure"] in {"UPTREND_HH_HL", "DOWNTREND_LH_LL", "CONSOLIDATION"}


def test_relative_strength_and_orderflow():
    stock_df = _make_sample_df(50)
    bench_df = _make_sample_df(50)
    bench_df["close"] = 7000.0  # Flat benchmark -> stock outperforms
    rs = compute_relative_strength(
        stock_df,
        benchmark_df=bench_df,
        peer_returns_20d=[{"ticker": "BBRI", "return_20d": 1.0}],
    )
    assert rs["excess_return_vs_ihsg"]["20d"] > 0
    assert rs["sector_peer_rank"]["peers_count"] == 1

    # Order flow unavailable without L2
    no_l2 = compute_order_flow_metrics(None)
    assert no_l2["available"] is False

    # Order flow with L2 snapshots
    prev = OrderBookInput(
        ticker="BBCA",
        bids=[OrderBookLevel(price=9800, volume=5000)],
        asks=[OrderBookLevel(price=9825, volume=4000)],
    )
    curr = OrderBookInput(
        ticker="BBCA",
        bids=[OrderBookLevel(price=9800, volume=9000)],
        asks=[OrderBookLevel(price=9825, volume=2000)],
        buyer_initiated_volume=3000,
        seller_initiated_volume=1000,
        trade_count=120,
        window_seconds=60,
    )
    l2_res = compute_order_flow_metrics(curr, prev)
    assert l2_res["available"] is True
    assert l2_res["metrics"]["spread"] == 25.0
    assert l2_res["metrics"]["order_book_imbalance"] > 0
    assert l2_res["metrics"]["order_flow_imbalance"] == 6000
    assert l2_res["metrics"]["pressure_label"] == "BUY_PRESSURE"


class _SyntheticSeriesAdapter(BaseMarketAdapter):
    provider_name = "synthetic_test"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker

    async def fetch_historical_ohlcv(self, ticker: str, timeframe: str = "1d", period: str = "1y"):
        df = _make_sample_df(70)
        return [
            OHLCVRecord(
                ticker=ticker,
                timeframe=timeframe,
                timestamp=row["timestamp"].to_pydatetime(),
                received_at=row["timestamp"].to_pydatetime(),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                adj_close=float(row["close"]),
                volume=int(row["volume"]),
                is_adjusted=False,
                data_mode=DataMode.HISTORICAL,
                provider_name=self.provider_name,
            )
            for _, row in df.iterrows()
        ]

    async def fetch_latest_quote(self, ticker: str):
        return None


@pytest.mark.asyncio
async def test_analysis_api_endpoints():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        await ingest_historical_ohlcv(db, _SyntheticSeriesAdapter(), "TESTIDX", "1d", "3mo")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tech_res = await client.get("/api/v1/analysis/technical/TESTIDX?sma_short=10&sma_mid=20")
        assert tech_res.status_code == 200
        data = tech_res.json()
        assert data["ticker"] == "TESTIDX"
        assert data["consensus"]["signal"] in {"BULLISH", "NEUTRAL", "BEARISH"}
        assert "garch_annualized_vol" in data["volatility"]
        assert len(data["series"]) == 70

        rs_res = await client.get("/api/v1/analysis/relative-strength/TESTIDX")
        assert rs_res.status_code == 200
        assert "stock_returns" in rs_res.json()

        of_res = await client.get("/api/v1/analysis/orderflow/TESTIDX")
        assert of_res.status_code == 200
        assert of_res.json()["available"] is False

    await cache.disconnect()
