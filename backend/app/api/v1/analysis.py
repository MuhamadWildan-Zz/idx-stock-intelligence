"""Market Analysis REST API endpoints (Technical, Volatility, Anomalies, RS, Order Flow)."""

from typing import Any, Dict, List, Optional
import pandas as pd
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_providers.yfinance_adapter import YFinanceAdapter
from app.db.models import MarketOHLCV, Stock
from app.db.session import get_db
from app.engines.orderflow import OrderBookInput, compute_order_flow_metrics
from app.engines.price_action import analyze_price_action
from app.engines.relative_strength import compute_relative_strength
from app.engines.technical import (
    TechnicalConfig,
    compute_technical_indicators,
    summarize_technical_consensus,
)
from app.engines.volatility import classify_volatility_regime
from app.engines.volume_anomaly import detect_volume_anomalies
from app.services.ingestion import ingest_historical_ohlcv

router = APIRouter(prefix="/api/v1/analysis", tags=["Market Analysis"])
_yf_adapter = YFinanceAdapter()


async def _load_ohlcv_df(
    db: AsyncSession,
    ticker: str,
    timeframe: str = "1d",
    limit: int = 300,
    auto_ingest: bool = False,
) -> pd.DataFrame:
    clean = ticker.strip().upper()
    stmt = (
        select(MarketOHLCV)
        .where(MarketOHLCV.ticker == clean, MarketOHLCV.timeframe == timeframe)
        .order_by(desc(MarketOHLCV.timestamp))
        .limit(limit)
    )
    rows = list((await db.execute(stmt)).scalars().all())

    if not rows and auto_ingest:
        await ingest_historical_ohlcv(db, _yf_adapter, clean, timeframe=timeframe, period="1y")
        rows = list((await db.execute(stmt)).scalars().all())

    if not rows:
        return pd.DataFrame()

    rows.reverse()
    return pd.DataFrame(
        [
            {
                "timestamp": r.timestamp,
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "volume": int(r.volume),
                "data_mode": r.data_mode,
            }
            for r in rows
        ]
    )


def _clean_val(val: Any) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 4)


@router.get("/technical/{ticker}")
async def get_technical_analysis(
    ticker: str,
    timeframe: str = Query(default="1d"),
    limit: int = Query(default=250, ge=30, le=1000),
    sma_short: int = Query(default=20, ge=2, le=100),
    sma_mid: int = Query(default=50, ge=5, le=200),
    rsi_period: int = Query(default=14, ge=2, le=50),
    bb_period: int = Query(default=20, ge=2, le=100),
    atr_period: int = Query(default=14, ge=2, le=50),
    auto_ingest: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Compute technical indicators, volatility regime, price action, and volume anomalies."""
    clean = ticker.strip().upper()
    df = await _load_ohlcv_df(db, clean, timeframe=timeframe, limit=limit, auto_ingest=auto_ingest)
    if df.empty:
        raise HTTPException(
            status_code=404,
            detail=f"Belum ada data historis untuk {clean} ({timeframe}). Jalankan ingestion terlebih dahulu.",
        )

    cfg = TechnicalConfig(
        sma_short=sma_short,
        sma_mid=sma_mid,
        rsi_period=rsi_period,
        bb_period=bb_period,
        atr_period=atr_period,
    )
    df_ind = compute_technical_indicators(df, config=cfg)
    consensus = summarize_technical_consensus(df_ind, config=cfg)
    volatility = classify_volatility_regime(df_ind)
    volume_anom = detect_volume_anomalies(df)
    price_action = analyze_price_action(df)

    last = df_ind.iloc[-1]
    latest_indicators = {
        "close": _clean_val(last["close"]),
        f"sma_{cfg.sma_short}": _clean_val(last.get(f"sma_{cfg.sma_short}")),
        f"sma_{cfg.sma_mid}": _clean_val(last.get(f"sma_{cfg.sma_mid}")),
        f"sma_{cfg.sma_long}": _clean_val(last.get(f"sma_{cfg.sma_long}")),
        f"ema_{cfg.ema_fast}": _clean_val(last.get(f"ema_{cfg.ema_fast}")),
        f"ema_{cfg.ema_slow}": _clean_val(last.get(f"ema_{cfg.ema_slow}")),
        "macd": _clean_val(last.get("macd")),
        "macd_signal": _clean_val(last.get("macd_signal")),
        "macd_hist": _clean_val(last.get("macd_hist")),
        "adx": _clean_val(last.get("adx")),
        "plus_di": _clean_val(last.get("plus_di")),
        "minus_di": _clean_val(last.get("minus_di")),
        "psar": _clean_val(last.get("psar")),
        "rsi": _clean_val(last.get("rsi")),
        "stoch_k": _clean_val(last.get("stoch_k")),
        "stoch_d": _clean_val(last.get("stoch_d")),
        "roc": _clean_val(last.get("roc")),
        "momentum": _clean_val(last.get("momentum")),
        "williams_r": _clean_val(last.get("williams_r")),
        "bb_upper": _clean_val(last.get("bb_upper")),
        "bb_middle": _clean_val(last.get("bb_middle")),
        "bb_lower": _clean_val(last.get("bb_lower")),
        "atr": _clean_val(last.get("atr")),
        "obv": _clean_val(last.get("obv")),
        "mfi": _clean_val(last.get("mfi")),
        "vwap": _clean_val(last.get("vwap")),
        "ad_line": _clean_val(last.get("ad_line")),
        "relative_volume": _clean_val(last.get("relative_volume")),
    }

    series_tail = df_ind.tail(120)
    chart_series: List[Dict[str, Any]] = []
    for _, row in series_tail.iterrows():
        ts = row["timestamp"]
        chart_series.append(
            {
                "time": ts.strftime("%Y-%m-%d") if timeframe in ("1d", "1w", "1mo") else ts.isoformat(),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row["volume"]),
                "sma_short": _clean_val(row.get(f"sma_{cfg.sma_short}")),
                "sma_mid": _clean_val(row.get(f"sma_{cfg.sma_mid}")),
                "bb_upper": _clean_val(row.get("bb_upper")),
                "bb_lower": _clean_val(row.get("bb_lower")),
                "rsi": _clean_val(row.get("rsi")),
                "macd": _clean_val(row.get("macd")),
                "macd_signal": _clean_val(row.get("macd_signal")),
            }
        )

    return {
        "ticker": clean,
        "timeframe": timeframe,
        "data_mode": str(df["data_mode"].iloc[-1]),
        "bars_count": len(df),
        "config": cfg.model_dump(),
        "consensus": consensus,
        "latest_indicators": latest_indicators,
        "volatility": volatility,
        "volume_anomaly": volume_anom,
        "price_action": price_action,
        "series": chart_series,
    }


@router.get("/relative-strength/{ticker}")
async def get_relative_strength(
    ticker: str,
    timeframe: str = Query(default="1d"),
    auto_ingest: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Compare stock performance against IHSG (^JKSE) and sector peers in DB."""
    clean = ticker.strip().upper()
    stock_df = await _load_ohlcv_df(db, clean, timeframe=timeframe, limit=250, auto_ingest=auto_ingest)
    if stock_df.empty:
        raise HTTPException(status_code=404, detail=f"Data historis {clean} belum tersedia.")

    bench_df = await _load_ohlcv_df(db, "^JKSE", timeframe=timeframe, limit=250, auto_ingest=auto_ingest)

    stock_meta = await db.get(Stock, clean)
    peer_returns: List[Dict[str, Any]] = []
    if stock_meta and stock_meta.sector and stock_meta.sector != "INDEX":
        peer_stmt = select(Stock.ticker).where(
            Stock.sector == stock_meta.sector,
            Stock.ticker != clean,
        )
        peer_tickers = list((await db.execute(peer_stmt)).scalars().all())
        for pt in peer_tickers[:10]:
            pdf = await _load_ohlcv_df(db, pt, timeframe=timeframe, limit=30, auto_ingest=False)
            if len(pdf) > 20:
                c = pdf["close"].astype(float)
                r20 = (float(c.iloc[-1]) - float(c.iloc[-21])) / float(c.iloc[-21]) * 100.0
                peer_returns.append({"ticker": pt, "return_20d": round(r20, 2)})

    rs = compute_relative_strength(
        stock_df=stock_df,
        benchmark_df=bench_df if not bench_df.empty else None,
        peer_returns_20d=peer_returns,
    )
    return {
        "ticker": clean,
        "sector": stock_meta.sector if stock_meta else None,
        "benchmark": "^JKSE",
        **rs,
    }


@router.get("/orderflow/{ticker}")
async def get_orderflow_status(ticker: str) -> Dict[str, Any]:
    """Report Order Flow capability status on current data tier."""
    return {
        "ticker": ticker.strip().upper(),
        **compute_order_flow_metrics(snapshot=None),
    }


@router.post("/orderflow")
async def analyze_orderflow_snapshot(
    snapshot: OrderBookInput = Body(...),
    prev_snapshot: Optional[OrderBookInput] = Body(default=None),
) -> Dict[str, Any]:
    """Compute microstructure metrics when an external L2 order book payload is provided."""
    return compute_order_flow_metrics(snapshot=snapshot, prev_snapshot=prev_snapshot)
