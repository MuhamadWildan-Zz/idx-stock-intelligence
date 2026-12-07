"""Phase 7 tests: IDX rules, PnL/cost math, walk-forward backtest, CSCV PBO, and API."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.backtesting.engine import run_backtest
from app.backtesting.idx_rules import (
    BacktestCostConfig,
    compute_affordable_lots,
    get_idx_tick_size,
    snap_to_idx_tick,
)
from app.backtesting.overfitting import evaluate_pbo_cscv
from app.core.cache import CacheManager
from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord
from app.db.session import AsyncSessionLocal, init_db
from app.main import app
from app.services.ingestion import ingest_historical_ohlcv

JKT_TZ = ZoneInfo("Asia/Jakarta")


def _make_bt_df(n: int = 120, seed: int = 21) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base_dt = datetime(2026, 4, 1, 9, 0, tzinfo=JKT_TZ)
    rows = []
    p = 5000.0
    for i in range(n):
        step = 18.0 * np.sin(i / 8.0) + 6.0 + float(rng.normal(0, 40))
        o = p
        c = max(o + step, 100.0)
        h = max(o, c) + 25.0
        l = min(o, c) - 25.0
        rows.append(
            {
                "timestamp": base_dt + timedelta(days=i),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": int(2_000_000 + rng.integers(0, 500_000)),
                "data_mode": "HISTORICAL",
            }
        )
        p = c
    return pd.DataFrame(rows)


def test_idx_tick_and_lot_constraints():
    assert get_idx_tick_size(150) == 1.0
    assert get_idx_tick_size(350) == 2.0
    assert get_idx_tick_size(1200) == 5.0
    assert get_idx_tick_size(3500) == 10.0
    assert get_idx_tick_size(9500) == 25.0
    assert snap_to_idx_tick(9512, "BUY") == 9525.0
    assert snap_to_idx_tick(9512, "SELL") == 9500.0

    cfg = BacktestCostConfig(initial_capital_idr=100_000_000.0, max_volume_participation=0.10)
    # Only 5,000 shares volume -> 10% participation = 500 shares = 5 lots max
    lots = compute_affordable_lots(100_000_000.0, 5000.0, bar_volume_shares=5_000, cfg=cfg)
    assert lots == 5


def test_backtest_pnl_costs_and_suspended_bar():
    df = _make_bt_df(50, seed=5)
    # Deterministic signal: buy on bar 5 close (executes bar 6 open), exit bar 20 close (executes bar 21 open)
    sig = pd.Series(0, index=df.index, dtype=int)
    sig.iloc[5:20] = 1
    # Simulate suspension on bar 10 (volume = 0) -> no trades should trigger there
    df.loc[10, "volume"] = 0

    res = run_backtest("TESTBT", df, override_signals=sig)
    assert res["metrics"]["num_trades"] == 1
    tr = res["trades"][0]
    expected_net = round(tr["gross_pnl_idr"] - tr["transaction_cost_idr"], 2)
    assert pytest.approx(expected_net, abs=0.05) == tr["net_pnl_idr"]
    assert res["metrics"]["total_tx_cost_idr"] > 0


def test_walk_forward_ml_backtest_and_pbo_cscv():
    df = _make_bt_df(120, seed=33)
    wf_res = run_backtest("TESTWF", df, strategy_name="ML_WALK_FORWARD")
    assert wf_res["strategy_name"] == "ML_WALK_FORWARD"
    assert len(wf_res["equity_curve"]) == len(df)
    assert "sharpe_ratio" in wf_res["metrics"]

    pbo = evaluate_pbo_cscv(df, n_blocks=6)
    assert pbo["splits_evaluated"] == 20  # C(6,3) = 20
    assert 0.0 <= pbo["pbo_score"] <= 1.0
    assert pbo["overfitting_risk"] in {"LOW", "MODERATE", "HIGH"}


class _BTAdapter(BaseMarketAdapter):
    provider_name = "bt_test"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker

    async def fetch_historical_ohlcv(self, ticker: str, timeframe: str = "1d", period: str = "1y"):
        df = _make_bt_df(100, seed=88)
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
async def test_phase7_backtest_api():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        await ingest_historical_ohlcv(db, _BTAdapter(), "BTIDX", "1d", "1y")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        run_res = await client.post(
            "/api/v1/backtest/run",
            json={"ticker": "BTIDX", "strategy_name": "TECHNICAL_CONSENSUS", "compute_pbo": True},
        )
        assert run_res.status_code == 200
        body = run_res.json()
        run_id = body["run_id"]
        assert body["overfitting_analysis"]["splits_evaluated"] == 20

        list_res = await client.get("/api/v1/backtest/runs?ticker=BTIDX")
        assert list_res.status_code == 200
        assert list_res.json()["count"] >= 1

        det_res = await client.get(f"/api/v1/backtest/runs/{run_id}")
        assert det_res.status_code == 200
        assert len(det_res.json()["equity_curve"]) == 100

    await cache.disconnect()
