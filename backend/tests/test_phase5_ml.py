"""Phase 5 tests: zero-leakage feature engineering, chronological walk-forward CV, ensemble, and API."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord
from app.db.session import AsyncSessionLocal, init_db
from app.main import app
from app.ml.features import build_point_in_time_features, create_supervised_targets
from app.ml.pipeline import (
    _chronological_walk_forward_splits,
    predict_latest_horizon,
    train_and_evaluate_models,
)
from app.services.ingestion import ingest_historical_ohlcv

JKT_TZ = ZoneInfo("Asia/Jakarta")


def _make_ohlcv_df(n: int = 120, seed: int = 101) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base_dt = datetime(2026, 3, 1, 9, 0, tzinfo=JKT_TZ)
    rows = []
    price = 5000.0
    for i in range(n):
        step = 12.0 * np.sin(i / 6.0) + float(rng.normal(2.0, 55.0))
        o = price
        c = max(o + step, 100.0)
        h = max(o, c) + abs(float(rng.normal(20, 8)))
        l = min(o, c) - abs(float(rng.normal(20, 8)))
        rows.append(
            {
                "timestamp": base_dt + timedelta(days=i),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": int(1_000_000 + rng.integers(0, 500_000)),
                "data_mode": "HISTORICAL",
            }
        )
        price = c
    return pd.DataFrame(rows)


def test_point_in_time_no_future_leakage():
    stock_df = _make_ohlcv_df(80)
    t_mid = stock_df["timestamp"].iloc[40]
    t_future = stock_df["timestamp"].iloc[60]

    fund_a = pd.DataFrame(
        [
            {"published_at": stock_df["timestamp"].iloc[10], "roe": 0.15, "der": 0.8},
            {"published_at": t_future, "roe": 0.45, "der": 0.2},
        ]
    )
    fund_b = pd.DataFrame(
        [
            {"published_at": stock_df["timestamp"].iloc[10], "roe": 0.15, "der": 0.8},
            {"published_at": t_future, "roe": 0.99, "der": 9.9},
        ]
    )

    news_a = pd.DataFrame([{"published_at": t_future, "sentiment_score": 0.9}])
    news_b = pd.DataFrame([{"published_at": t_future, "sentiment_score": -0.9}])

    feat_a = build_point_in_time_features(stock_df, fundamentals_df=fund_a, news_df=news_a)
    feat_b = build_point_in_time_features(stock_df, fundamentals_df=fund_b, news_df=news_b)

    # Features at t_mid MUST be identical even when future fundamental/news values change drastically
    assert feat_a.loc[40, "fundamental_roe"] == feat_b.loc[40, "fundamental_roe"] == 0.15
    assert feat_a.loc[40, "news_sentiment_7d"] == feat_b.loc[40, "news_sentiment_7d"] == 0.0
    assert t_mid < t_future


def test_walk_forward_chronological_order_and_purge():
    splits = _chronological_walk_forward_splits(n_samples=100, n_folds=3, purge_gap=2)
    assert len(splits) == 3
    for tr_idx, te_idx in splits:
        assert int(np.max(tr_idx)) + 2 <= int(np.min(te_idx))


def test_multi_model_training_and_prediction():
    stock_df = _make_ohlcv_df(130, seed=77)
    bench_df = _make_ohlcv_df(130, seed=99)

    report = train_and_evaluate_models(
        ticker="TESTML",
        stock_df=stock_df,
        benchmark_df=bench_df,
        horizon="1d",
        horizon_bars=1,
    )
    assert report["walk_forward_folds"] == 3
    model_names = {e["model_name"] for e in report["evaluations"]}
    assert {"Linear_Ridge", "LogisticRegression", "RandomForest", "HistGradientBoosting", "SVM_RBF", "MLP_NeuralNet"}.issubset(
        model_names
    )

    weights = [e["ensemble_weight"] for e in report["evaluations"]]
    eligible = [e for e in report["evaluations"] if e["is_eligible"]]
    if eligible:
        assert pytest.approx(sum(weights), abs=1e-2) == 1.0

    pred = predict_latest_horizon(
        ticker="TESTML",
        stock_df=stock_df,
        benchmark_df=bench_df,
        horizon="1d",
    )
    prob_sum = pred["prob_bullish"] + pred["prob_neutral"] + pred["prob_bearish"]
    assert pytest.approx(prob_sum, abs=1e-2) == 1.0
    assert pred["signal_label"] in {"BULLISH", "NEUTRAL", "BEARISH"}
    assert 0.0 <= pred["confidence"] <= 1.0


class _MLTestAdapter(BaseMarketAdapter):
    provider_name = "ml_test_adapter"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker

    async def fetch_historical_ohlcv(self, ticker: str, timeframe: str = "1d", period: str = "1y"):
        df = _make_ohlcv_df(120, seed=55)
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
async def test_phase5_prediction_api():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        await ingest_historical_ohlcv(db, _MLTestAdapter(), "MLIDX", "1d", "1y")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tr_res = await client.post("/api/v1/predictions/train/MLIDX?horizon=1d")
        assert tr_res.status_code == 200
        assert len(tr_res.json()["evaluations"]) >= 6

        mod_res = await client.get("/api/v1/predictions/models/MLIDX?horizon=1d")
        assert mod_res.status_code == 200
        assert len(mod_res.json()["evaluations"]) >= 6

        pred_res = await client.get("/api/v1/predictions/MLIDX?horizon=1d")
        assert pred_res.status_code == 200
        pdata = pred_res.json()
        assert pdata["signal_label"] in {"BULLISH", "NEUTRAL", "BEARISH"}
        assert "top_factors" in pdata

    await cache.disconnect()
