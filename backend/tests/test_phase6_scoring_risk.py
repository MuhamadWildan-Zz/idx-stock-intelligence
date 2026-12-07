"""Phase 6 tests: 10-factor scoring, 7-dimension risk, 12-category screener, and alerts."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord
from app.db.session import AsyncSessionLocal, init_db
from app.engines.risk import evaluate_stock_risk
from app.engines.scoring import compute_comprehensive_score
from app.engines.screener import scan_and_rank_stocks
from app.engines.technical import compute_technical_indicators
from app.engines.volatility import classify_volatility_regime
from app.engines.volume_anomaly import detect_volume_anomalies
from app.main import app
from app.services.alerts import evaluate_alert_rules
from app.services.ingestion import ingest_historical_ohlcv

JKT_TZ = ZoneInfo("Asia/Jakarta")


def _make_df(n: int = 60, price_start: float = 8000.0, daily_vol: int = 2_000_000, spike_last: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    base_dt = datetime(2026, 7, 1, 9, 0, tzinfo=JKT_TZ)
    rows = []
    p = price_start
    for i in range(n):
        step = 15.0 + float(rng.normal(0, 35))
        o = p
        c = max(o + step, 100.0)
        h = max(o, c) + 25.0
        l = min(o, c) - 25.0
        v = daily_vol
        if spike_last and i == n - 1:
            c = o * 1.06
            h = c + 20.0
            v = daily_vol * 5
        rows.append(
            {
                "timestamp": base_dt + timedelta(days=i),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": v,
                "data_mode": "HISTORICAL",
            }
        )
        p = c
    return pd.DataFrame(rows)


def test_scoring_and_risk_and_alerts():
    df = _make_df(70, price_start=8000.0, daily_vol=3_000_000, spike_last=True)
    df_ind = compute_technical_indicators(df)
    vol_info = classify_volatility_regime(df_ind)
    vol_anom = detect_volume_anomalies(df)

    score = compute_comprehensive_score(
        ticker="BBCA",
        df_ind=df_ind,
        volatility_info=vol_info,
        volume_anom=vol_anom,
        rs_info={"excess_return_vs_ihsg": {"20d": 4.5}},
        fundamental_info={"available": True, "fundamental_score": 82.0},
        news_items=[{"sentiment_score": 0.7, "confidence": 0.85, "is_viral_repost": False}],
        market_breadth={"available": True, "advancing_ratio": 0.65, "ihsg_above_sma20": True},
        prediction_info={"prob_bullish": 0.68, "prob_bearish": 0.12, "confidence": 0.52},
    )
    assert 0 <= score["total_score"] <= 100
    assert score["category_scores"]["orderflow_score"] is None
    assert pytest.approx(sum(score["weights_used"].values()), abs=1e-2) == 1.0
    assert len(score["explanations"]) >= 4

    risk = evaluate_stock_risk(
        ticker="BBCA",
        df_ind=df_ind,
        volatility_info=vol_info,
        data_quality_score=score["data_quality_score"],
    )
    assert risk["estimated_risk_level"] in {"LOW", "MODERATE", "HIGH", "EXTREME"}
    assert len(risk["dimensions"]) == 7

    alerts = evaluate_alert_rules(
        ticker="BBCA",
        change_pct=6.0,
        volume_anom=vol_anom,
        price_action={"breakout": True, "resistance": 8900.0, "breakdown": False},
        volatility_info=vol_info,
        data_quality_score=score["data_quality_score"],
        news_items=[{"title": "Laba BBCA Rekor", "sentiment_score": 0.7}],
        ai_prediction={"signal_label": "BULLISH", "confidence": 0.52},
    )
    alert_types = {a["alert_type"] for a in alerts}
    assert {"PRICE_MOVE", "VOLUME_SPIKE", "BREAKOUT", "SENTIMENT_SHIFT", "AI_SIGNAL_SHIFT"}.issubset(alert_types)


def test_screener_excludes_illiquid_and_ranks():
    liq_df = _make_df(60, price_start=9000.0, daily_vol=5_000_000)
    illiq_df = _make_df(60, price_start=100.0, daily_vol=10_000)  # Rp 1 juta/day -> illiquid

    res = scan_and_rank_stocks(
        stock_dfs={"LIQIDX": liq_df, "ILLIQIDX": illiq_df},
        stock_meta={"LIQIDX": {"company_name": "Liquid Tbk", "sector": "Financials"}, "ILLIQIDX": {"company_name": "Illiquid Tbk", "sector": "Energy"}},
        category="COMPOSITE_RANKING",
        exclude_illiquid=True,
        min_daily_turnover_idr=500_000_000.0,
    )
    tickers = [r["ticker"] for r in res["results"]]
    assert "LIQIDX" in tickers
    assert "ILLIQIDX" not in tickers
    assert res["excluded_count"] >= 1


class _Phase6Adapter(BaseMarketAdapter):
    provider_name = "phase6_test"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker

    async def fetch_historical_ohlcv(self, ticker: str, timeframe: str = "1d", period: str = "1y"):
        df = _make_df(60, price_start=5000.0, daily_vol=3_000_000, spike_last=True)
        return [
            OHLCVRecord(
                ticker=ticker,
                timeframe=timeframe,
                timestamp=r["timestamp"].to_pydatetime(),
                received_at=r["timestamp"].to_pydatetime(),
                open=float(r["open"]),
                high=float(r["high"]),
                low=float(r["low"]),
                close=float(r["close"]),
                adj_close=float(r["close"]),
                volume=int(r["volume"]),
                is_adjusted=False,
                data_mode=DataMode.HISTORICAL,
                provider_name=self.provider_name,
            )
            for _, r in df.iterrows()
        ]

    async def fetch_latest_quote(self, ticker: str):
        return None


@pytest.mark.asyncio
async def test_phase6_api_integration():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        await ingest_historical_ohlcv(db, _Phase6Adapter(), "SCRIDX", "1d", "3mo")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sc_res = await client.get("/api/v1/scores/SCRIDX")
        assert sc_res.status_code == 200
        assert 0 <= sc_res.json()["total_score"] <= 100

        rk_res = await client.get("/api/v1/risk/SCRIDX")
        assert rk_res.status_code == 200
        assert len(rk_res.json()["dimensions"]) == 7

        scr_res = await client.get("/api/v1/screener?category=STRONG_MOMENTUM&exclude_illiquid=true")
        assert scr_res.status_code == 200
        assert scr_res.json()["matched_count"] >= 1

        ov_res = await client.get("/api/v1/market/overview")
        assert ov_res.status_code == 200
        assert "market_breadth" in ov_res.json()

        al_post = await client.post("/api/v1/alerts/evaluate/SCRIDX")
        assert al_post.status_code == 200
        al_get = await client.get("/api/v1/alerts")
        assert al_get.status_code == 200

    await cache.disconnect()
