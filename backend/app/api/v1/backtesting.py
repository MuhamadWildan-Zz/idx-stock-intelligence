"""Backtesting & Strategy Evaluation REST API endpoints."""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backtesting.engine import run_backtest
from app.backtesting.idx_rules import BacktestCostConfig
from app.backtesting.overfitting import evaluate_pbo_cscv
from app.db.models import BacktestRun, BacktestTrade, MarketOHLCV
from app.db.session import get_db

router = APIRouter(prefix="/api/v1/backtest", tags=["Backtesting & Evaluation"])
JKT_TZ = ZoneInfo("Asia/Jakarta")


class BacktestRequest(BaseModel):
    """Configurable request payload for running a backtest simulation."""

    ticker: str = Field(default="BBCA")
    strategy_name: str = Field(default="TECHNICAL_CONSENSUS")
    initial_capital_idr: float = Field(default=100_000_000.0, gt=0)
    buy_fee_rate: float = Field(default=0.0015, ge=0)
    sell_fee_and_tax_rate: float = Field(default=0.0025, ge=0)
    half_spread_rate: float = Field(default=0.0010, ge=0)
    slippage_rate: float = Field(default=0.0010, ge=0)
    compute_pbo: bool = Field(default=True)


@router.post("/run")
async def execute_backtest(
    req: BacktestRequest = Body(...),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Run chronological IDX backtest with transaction costs, partial-fill cap, and PBO check."""
    clean = req.ticker.strip().upper()
    rows = list(
        (
            await db.execute(
                select(MarketOHLCV)
                .where(MarketOHLCV.ticker == clean, MarketOHLCV.timeframe == "1d")
                .order_by(MarketOHLCV.timestamp)
            )
        ).scalars().all()
    )
    if len(rows) < 35:
        raise HTTPException(
            status_code=400,
            detail=f"Data historis {clean} kurang dari 35 bar. Jalankan ingestion OHLCV periode >= 3mo/1y terlebih dahulu.",
        )

    stock_df = pd.DataFrame(
        [
            {
                "timestamp": r.timestamp,
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "volume": int(r.volume),
            }
            for r in rows
        ]
    )

    bench_rows = list(
        (
            await db.execute(
                select(MarketOHLCV)
                .where(MarketOHLCV.ticker == "^JKSE", MarketOHLCV.timeframe == "1d")
                .order_by(MarketOHLCV.timestamp)
            )
        ).scalars().all()
    )
    bench_df = (
        pd.DataFrame([{"timestamp": b.timestamp, "open": float(b.open), "high": float(b.high), "low": float(b.low), "close": float(b.close), "volume": int(b.volume)} for b in bench_rows])
        if bench_rows
        else None
    )

    cost_cfg = BacktestCostConfig(
        initial_capital_idr=req.initial_capital_idr,
        buy_fee_rate=req.buy_fee_rate,
        sell_fee_and_tax_rate=req.sell_fee_and_tax_rate,
        half_spread_rate=req.half_spread_rate,
        slippage_rate=req.slippage_rate,
    )

    result = run_backtest(
        ticker=clean,
        stock_df=stock_df,
        strategy_name=req.strategy_name,
        cost_config=cost_cfg,
        benchmark_df=bench_df,
    )
    pbo_info = evaluate_pbo_cscv(stock_df) if req.compute_pbo else {"pbo_score": None, "overfitting_risk": "SKIPPED"}

    m = result["metrics"]
    now = datetime.now(JKT_TZ)
    run_row = BacktestRun(
        ticker=clean,
        strategy_name=result["strategy_name"],
        start_date=datetime.fromisoformat(result["start_date"]).date(),
        end_date=datetime.fromisoformat(result["end_date"]).date(),
        initial_capital=result["initial_capital"],
        final_equity=result["final_equity"],
        total_return_pct=m["total_return_pct"],
        cagr_pct=m["cagr_pct"],
        max_drawdown_pct=m["max_drawdown_pct"],
        sharpe_ratio=m["sharpe_ratio"],
        sortino_ratio=m["sortino_ratio"],
        calmar_ratio=m["calmar_ratio"],
        win_rate_pct=m["win_rate_pct"],
        profit_factor=m["profit_factor"],
        num_trades=m["num_trades"],
        total_tx_cost_idr=m["total_tx_cost_idr"],
        annual_turnover=m["annual_turnover"],
        pbo_score=pbo_info.get("pbo_score"),
        config_json=cost_cfg.model_dump_json(),
        equity_curve_json=json.dumps(result["equity_curve"]),
        created_at=now,
    )
    db.add(run_row)
    await db.flush()

    for tr in result["trades"]:
        db.add(
            BacktestTrade(
                run_id=run_row.id,
                ticker=tr["ticker"],
                entry_time=datetime.fromisoformat(tr["entry_time"]),
                exit_time=datetime.fromisoformat(tr["exit_time"]),
                entry_price=tr["entry_price"],
                exit_price=tr["exit_price"],
                lots=tr["lots"],
                gross_pnl_idr=tr["gross_pnl_idr"],
                transaction_cost_idr=tr["transaction_cost_idr"],
                net_pnl_idr=tr["net_pnl_idr"],
                return_pct=tr["return_pct"],
            )
        )
    await db.commit()

    return {
        "run_id": run_row.id,
        **result,
        "overfitting_analysis": pbo_info,
    }


@router.get("/runs")
async def list_backtest_runs(
    ticker: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """List past backtest runs for strategy comparison."""
    stmt = select(BacktestRun).order_by(desc(BacktestRun.created_at)).limit(limit)
    if ticker:
        stmt = (
            select(BacktestRun)
            .where(BacktestRun.ticker == ticker.strip().upper())
            .order_by(desc(BacktestRun.created_at))
            .limit(limit)
        )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "count": len(rows),
        "runs": [
            {
                "run_id": r.id,
                "ticker": r.ticker,
                "strategy_name": r.strategy_name,
                "start_date": str(r.start_date),
                "end_date": str(r.end_date),
                "total_return_pct": float(r.total_return_pct),
                "cagr_pct": float(r.cagr_pct),
                "max_drawdown_pct": float(r.max_drawdown_pct),
                "sharpe_ratio": float(r.sharpe_ratio),
                "win_rate_pct": float(r.win_rate_pct),
                "num_trades": r.num_trades,
                "pbo_score": float(r.pbo_score) if r.pbo_score is not None else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/runs/{run_id}")
async def get_backtest_detail(run_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Return full equity curve and executed trades for a specific backtest run."""
    run_row = await db.get(BacktestRun, run_id)
    if run_row is None:
        raise HTTPException(status_code=404, detail="Backtest run tidak ditemukan.")
    trades = (
        await db.execute(select(BacktestTrade).where(BacktestTrade.run_id == run_id))
    ).scalars().all()
    return {
        "run_id": run_row.id,
        "ticker": run_row.ticker,
        "strategy_name": run_row.strategy_name,
        "initial_capital": float(run_row.initial_capital),
        "final_equity": float(run_row.final_equity),
        "total_return_pct": float(run_row.total_return_pct),
        "max_drawdown_pct": float(run_row.max_drawdown_pct),
        "sharpe_ratio": float(run_row.sharpe_ratio),
        "pbo_score": float(run_row.pbo_score) if run_row.pbo_score is not None else None,
        "equity_curve": json.loads(run_row.equity_curve_json),
        "trades": [
            {
                "entry_time": t.entry_time.isoformat(),
                "exit_time": t.exit_time.isoformat(),
                "entry_price": float(t.entry_price),
                "exit_price": float(t.exit_price),
                "lots": t.lots,
                "net_pnl_idr": float(t.net_pnl_idr),
                "transaction_cost_idr": float(t.transaction_cost_idr),
                "return_pct": float(t.return_pct),
            }
            for t in trades
        ],
    }
