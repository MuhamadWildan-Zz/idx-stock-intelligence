"""REST API endpoints for 10-factor Scoring, Risk Management, Stock Screener, Overview & Alerts."""

from datetime import datetime, timedelta
import json
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AlertEvent,
    FundamentalRecord,
    MLPrediction,
    MarketOHLCV,
    NewsArticle,
    NewsTickerMap,
    Stock,
    StockScore,
)
from app.db.session import get_db
from app.engines.fundamental import analyze_fundamentals
from app.engines.price_action import analyze_price_action
from app.engines.relative_strength import compute_relative_strength
from app.engines.risk import evaluate_stock_risk
from app.engines.scoring import compute_comprehensive_score
from app.engines.screener import scan_and_rank_stocks
from app.engines.technical import compute_technical_indicators
from app.engines.volatility import classify_volatility_regime
from app.engines.volume_anomaly import detect_volume_anomalies
from app.services.alerts import evaluate_alert_rules, persist_and_dispatch_alerts

router = APIRouter(prefix="/api/v1", tags=["Scoring, Screener, Risk & Alerts"])
JKT_TZ = ZoneInfo("Asia/Jakarta")


async def _load_all_ohlcv_map(db: AsyncSession, limit_per_stock: int = 200) -> Dict[str, pd.DataFrame]:
    rows = (
        await db.execute(
            select(MarketOHLCV)
            .where(MarketOHLCV.timeframe == "1d")
            .order_by(MarketOHLCV.ticker, MarketOHLCV.timestamp)
        )
    ).scalars().all()

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        grouped.setdefault(r.ticker, []).append(
            {
                "timestamp": r.timestamp,
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "volume": int(r.volume),
                "data_mode": r.data_mode,
            }
        )

    return {
        t: pd.DataFrame(items[-limit_per_stock:])
        for t, items in grouped.items()
        if items
    }


async def _build_ticker_context(db: AsyncSession, ticker: str) -> Dict[str, Any]:
    clean = ticker.strip().upper()
    ohlcv_map = await _load_all_ohlcv_map(db)
    stock_df = ohlcv_map.get(clean, pd.DataFrame())
    if stock_df.empty or len(stock_df) < 20:
        raise HTTPException(
            status_code=404,
            detail=f"Data historis {clean} belum memadai (minimal 20 bar). Jalankan ingestion terlebih dahulu.",
        )

    bench_df = ohlcv_map.get("^JKSE")
    df_ind = compute_technical_indicators(stock_df)
    vol_info = classify_volatility_regime(df_ind)
    vol_anom = detect_volume_anomalies(stock_df)
    pa_info = analyze_price_action(stock_df)
    rs_info = compute_relative_strength(stock_df, benchmark_df=bench_df)

    # Fundamentals
    f_rows = (
        await db.execute(
            select(FundamentalRecord)
            .where(FundamentalRecord.ticker == clean)
            .order_by(desc(FundamentalRecord.period_end))
        )
    ).scalars().all()
    fund_records = [
        {
            "period_end": f.period_end,
            "published_at": f.published_at,
            "revenue": float(f.revenue) if f.revenue is not None else None,
            "net_income": float(f.net_income) if f.net_income is not None else None,
            "operating_income": float(f.operating_income) if f.operating_income is not None else None,
            "gross_profit": float(f.gross_profit) if f.gross_profit is not None else None,
            "ebitda": float(f.ebitda) if f.ebitda is not None else None,
            "ocf": float(f.ocf) if f.ocf is not None else None,
            "fcf": float(f.fcf) if f.fcf is not None else None,
            "roe": float(f.roe) if f.roe is not None else None,
            "der": float(f.der) if f.der is not None else None,
            "per": float(f.per) if f.per is not None else None,
            "pbv": float(f.pbv) if f.pbv is not None else None,
        }
        for f in f_rows
    ]
    fund_info = analyze_fundamentals(fund_records)

    # Recent news (last 14 days)
    cutoff = datetime.now(JKT_TZ) - timedelta(days=14)
    n_rows = (
        await db.execute(
            select(NewsArticle)
            .join(NewsTickerMap, NewsArticle.id == NewsTickerMap.news_id)
            .where(NewsTickerMap.ticker == clean, NewsArticle.published_at >= cutoff)
            .order_by(desc(NewsArticle.published_at))
            .limit(20)
        )
    ).scalars().all()
    news_items = [
        {
            "title": n.title,
            "sentiment_label": n.sentiment_label,
            "sentiment_score": float(n.sentiment_score),
            "confidence": float(n.confidence),
            "event_type": n.event_type,
            "is_viral_repost": n.is_viral_repost,
        }
        for n in n_rows
    ]

    # Latest AI prediction
    pred_row = (
        await db.execute(
            select(MLPrediction)
            .where(MLPrediction.ticker == clean, MLPrediction.horizon == "1d")
            .order_by(desc(MLPrediction.prediction_time))
            .limit(1)
        )
    ).scalar_one_or_none()
    ai_info = (
        {
            "prob_bullish": float(pred_row.prob_bullish),
            "prob_bearish": float(pred_row.prob_bearish),
            "signal_label": pred_row.signal_label,
            "confidence": float(pred_row.confidence),
        }
        if pred_row
        else None
    )

    # Lightweight breadth across stored stocks
    adv = 0
    ev_cnt = 0
    for t, df in ohlcv_map.items():
        if t == "^JKSE" or len(df) < 2:
            continue
        ev_cnt += 1
        if float(df["close"].iloc[-1]) > float(df["close"].iloc[-2]):
            adv += 1
    ihsg_above = False
    if bench_df is not None and len(bench_df) >= 20:
        ihsg_sma20 = float(bench_df["close"].tail(20).mean())
        ihsg_above = float(bench_df["close"].iloc[-1]) > ihsg_sma20

    breadth = {
        "available": ev_cnt > 0,
        "advancing_ratio": (adv / ev_cnt) if ev_cnt > 0 else 0.5,
        "ihsg_above_sma20": ihsg_above,
    }

    return {
        "ticker": clean,
        "stock_df": stock_df,
        "df_ind": df_ind,
        "vol_info": vol_info,
        "vol_anom": vol_anom,
        "pa_info": pa_info,
        "rs_info": rs_info,
        "fund_info": fund_info,
        "news_items": news_items,
        "ai_info": ai_info,
        "breadth": breadth,
    }


@router.get("/scores/{ticker}")
async def get_comprehensive_score(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Compute and persist 10-category calibrated score and factor explanations."""
    ctx = await _build_ticker_context(db, ticker)
    score_res = compute_comprehensive_score(
        ticker=ctx["ticker"],
        df_ind=ctx["df_ind"],
        volatility_info=ctx["vol_info"],
        volume_anom=ctx["vol_anom"],
        rs_info=ctx["rs_info"],
        fundamental_info=ctx["fund_info"],
        news_items=ctx["news_items"],
        market_breadth=ctx["breadth"],
        prediction_info=ctx["ai_info"],
    )

    cats = score_res["category_scores"]
    now = datetime.now(JKT_TZ)
    db.add(
        StockScore(
            timestamp=now,
            ticker=ctx["ticker"],
            technical_score=cats["technical_score"],
            momentum_score=cats["momentum_score"],
            volume_score=cats["volume_score"],
            liquidity_score=cats["liquidity_score"],
            orderflow_score=cats.get("orderflow_score"),
            fundamental_score=cats["fundamental_score"],
            sentiment_score=cats["sentiment_score"],
            market_condition_score=cats["market_condition_score"],
            volatility_risk_score=cats["volatility_risk_score"],
            ai_prediction_score=cats["ai_prediction_score"],
            total_score=score_res["total_score"],
            confidence_level=score_res["confidence_level"],
            bullish_probability=score_res["bullish_probability"],
            bearish_probability=score_res["bearish_probability"],
            risk_classification=score_res["risk_classification"],
            data_quality_score=score_res["data_quality_score"],
            explanations_json=json.dumps(score_res["explanations"]),
        )
    )
    await db.commit()
    return score_res


@router.get("/risk/{ticker}")
async def get_risk_assessment(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Return 7-dimension risk profile, VaR 95%, max drawdown, and data uncertainty warnings."""
    ctx = await _build_ticker_context(db, ticker)
    score_res = compute_comprehensive_score(
        ticker=ctx["ticker"],
        df_ind=ctx["df_ind"],
        volatility_info=ctx["vol_info"],
        volume_anom=ctx["vol_anom"],
        rs_info=ctx["rs_info"],
        fundamental_info=ctx["fund_info"],
        news_items=ctx["news_items"],
        market_breadth=ctx["breadth"],
        prediction_info=ctx["ai_info"],
    )
    return evaluate_stock_risk(
        ticker=ctx["ticker"],
        df_ind=ctx["df_ind"],
        volatility_info=ctx["vol_info"],
        data_quality_score=score_res["data_quality_score"],
        news_items=ctx["news_items"],
        market_breadth=ctx["breadth"],
        ai_prediction=ctx["ai_info"],
    )


@router.get("/screener")
async def run_stock_screener(
    category: str = Query(default="COMPOSITE_RANKING"),
    exclude_illiquid: bool = Query(default=True),
    min_turnover_idr: float = Query(default=500_000_000.0, ge=0),
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Scan all stored IDX stocks and rank by selected multi-factor category."""
    ohlcv_map = await _load_all_ohlcv_map(db)
    stock_rows = (await db.execute(select(Stock))).scalars().all()
    meta_map = {
        s.ticker: {"company_name": s.company_name, "sector": s.sector}
        for s in stock_rows
    }

    res = scan_and_rank_stocks(
        stock_dfs=ohlcv_map,
        stock_meta=meta_map,
        benchmark_df=ohlcv_map.get("^JKSE"),
        category=category,
        exclude_illiquid=exclude_illiquid,
        min_daily_turnover_idr=min_turnover_idr,
    )
    res["results"] = res["results"][:limit]
    return res


@router.get("/market/overview")
async def get_market_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Return IHSG summary, market breadth, top gainers, top losers, most active, and market status."""
    ohlcv_map = await _load_all_ohlcv_map(db)
    stock_rows = (await db.execute(select(Stock))).scalars().all()
    meta_map = {
        s.ticker: {"company_name": s.company_name, "sector": s.sector}
        for s in stock_rows
    }

    scan = scan_and_rank_stocks(
        stock_dfs=ohlcv_map,
        stock_meta=meta_map,
        benchmark_df=ohlcv_map.get("^JKSE"),
        category="COMPOSITE_RANKING",
        exclude_illiquid=False,
        min_bars=2,
    )
    rows = scan["results"]

    ihsg_df = ohlcv_map.get("^JKSE")
    ihsg_summary = None
    if ihsg_df is not None and len(ihsg_df) >= 2:
        c_now = float(ihsg_df["close"].iloc[-1])
        c_prev = float(ihsg_df["close"].iloc[-2])
        ihsg_summary = {
            "ticker": "^JKSE",
            "last_price": round(c_now, 2),
            "change_pct": round((c_now - c_prev) / c_prev * 100.0, 2) if c_prev > 0 else 0.0,
            "data_mode": str(ihsg_df["data_mode"].iloc[-1]),
        }

    now_jkt = datetime.now(JKT_TZ)
    is_weekday = now_jkt.weekday() < 5
    hhmm = now_jkt.hour * 100 + now_jkt.minute
    market_open = is_weekday and (900 <= hhmm <= 1600)

    return {
        "server_time_jkt": now_jkt.isoformat(timespec="seconds"),
        "market_status": "OPEN (IDX HOURS)" if market_open else "CLOSED / AFTER-HOURS",
        "ihsg": ihsg_summary,
        "market_breadth": scan["market_breadth"],
        "top_gainers": sorted(rows, key=lambda x: x["change_pct"], reverse=True)[:5],
        "top_losers": sorted(rows, key=lambda x: x["change_pct"])[:5],
        "most_active": sorted(rows, key=lambda x: x["avg_turnover_idr"], reverse=True)[:5],
    }


@router.post("/alerts/evaluate/{ticker}")
async def evaluate_and_create_alerts(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Evaluate all alert triggers for a ticker and dispatch/persist new alerts."""
    ctx = await _build_ticker_context(db, ticker)
    df = ctx["stock_df"]
    c_now = float(df["close"].iloc[-1])
    c_prev = float(df["close"].iloc[-2])
    chg_pct = ((c_now - c_prev) / c_prev * 100.0) if c_prev > 0 else 0.0

    score_res = compute_comprehensive_score(
        ticker=ctx["ticker"],
        df_ind=ctx["df_ind"],
        volatility_info=ctx["vol_info"],
        volume_anom=ctx["vol_anom"],
        rs_info=ctx["rs_info"],
        fundamental_info=ctx["fund_info"],
        news_items=ctx["news_items"],
        market_breadth=ctx["breadth"],
        prediction_info=ctx["ai_info"],
    )

    candidates = evaluate_alert_rules(
        ticker=ctx["ticker"],
        change_pct=chg_pct,
        volume_anom=ctx["vol_anom"],
        price_action=ctx["pa_info"],
        volatility_info=ctx["vol_info"],
        data_quality_score=score_res["data_quality_score"],
        news_items=ctx["news_items"],
        ai_prediction=ctx["ai_info"],
    )
    created = await persist_and_dispatch_alerts(db, candidates)
    return {"ticker": ctx["ticker"], "evaluated_triggers": len(candidates), "new_alerts_created": created}


@router.get("/alerts")
async def list_alerts(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """List recent automated alerts."""
    rows = (
        await db.execute(select(AlertEvent).order_by(desc(AlertEvent.triggered_at)).limit(limit))
    ).scalars().all()
    return {
        "count": len(rows),
        "alerts": [
            {
                "id": a.id,
                "ticker": a.ticker,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "message": a.message,
                "triggered_at": a.triggered_at.isoformat(),
                "is_acknowledged": a.is_acknowledged,
                "dispatched_channels": a.dispatched_channels,
            }
            for a in rows
        ],
    }


@router.post("/alerts/{alert_id}/ack")
async def acknowledge_alert(alert_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Mark an alert as acknowledged."""
    row = await db.get(AlertEvent, alert_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Alert tidak ditemukan.")
    row.is_acknowledged = True
    await db.commit()
    return {"status": "ok", "id": alert_id, "is_acknowledged": True}
