"""Prediction & Model Evaluation REST API endpoints."""

from datetime import datetime
import json
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    FundamentalRecord,
    MLModelEvaluation,
    MLPrediction,
    MacroIndicator,
    MarketOHLCV,
    NewsArticle,
    NewsTickerMap,
)
from app.db.session import get_db
from app.ml.features import HORIZON_TO_BARS_1D
from app.ml.pipeline import predict_latest_horizon, train_and_evaluate_models

router = APIRouter(prefix="/api/v1/predictions", tags=["AI Prediction & ML"])
JKT_TZ = ZoneInfo("Asia/Jakarta")


async def _load_ml_context(db: AsyncSession, ticker: str) -> Dict[str, pd.DataFrame]:
    clean = ticker.strip().upper()

    async def _ohlcv_df(sym: str) -> pd.DataFrame:
        rows = list(
            (
                await db.execute(
                    select(MarketOHLCV)
                    .where(MarketOHLCV.ticker == sym, MarketOHLCV.timeframe == "1d")
                    .order_by(desc(MarketOHLCV.timestamp))
                    .limit(1000)
                )
            ).scalars().all()
        )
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

    stock_df = await _ohlcv_df(clean)
    bench_df = await _ohlcv_df("^JKSE")

    fund_rows = (
        await db.execute(
            select(FundamentalRecord)
            .where(FundamentalRecord.ticker == clean)
            .order_by(FundamentalRecord.published_at)
        )
    ).scalars().all()
    fund_df = pd.DataFrame(
        [
            {
                "published_at": f.published_at,
                "roe": float(f.roe) if f.roe is not None else 0.0,
                "der": float(f.der) if f.der is not None else 0.0,
            }
            for f in fund_rows
        ]
    )

    macro_rows = (
        await db.execute(select(MacroIndicator).order_by(MacroIndicator.published_at))
    ).scalars().all()
    macro_df = pd.DataFrame(
        [
            {
                "published_at": m.published_at,
                "indicator_code": m.indicator_code,
                "value": float(m.value),
            }
            for m in macro_rows
        ]
    )

    news_rows = (
        await db.execute(
            select(NewsArticle.published_at, NewsArticle.sentiment_score)
            .join(NewsTickerMap, NewsArticle.id == NewsTickerMap.news_id)
            .where(NewsTickerMap.ticker == clean)
            .order_by(NewsArticle.published_at)
        )
    ).all()
    news_df = pd.DataFrame(
        [
            {"published_at": pub, "sentiment_score": float(sc)}
            for pub, sc in news_rows
        ]
    )

    return {
        "stock_df": stock_df,
        "bench_df": bench_df,
        "fund_df": fund_df,
        "macro_df": macro_df,
        "news_df": news_df,
    }


@router.post("/train/{ticker}")
async def train_models_endpoint(
    ticker: str,
    horizon: str = Query(default="1d", pattern="^(1d|5d)$"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Train and evaluate multiple ML models via chronological walk-forward validation."""
    clean = ticker.strip().upper()
    ctx = await _load_ml_context(db, clean)
    if ctx["stock_df"].empty or len(ctx["stock_df"]) < 55:
        raise HTTPException(
            status_code=400,
            detail=f"Data historis {clean} kurang dari 55 bar. Jalankan ingestion OHLCV periode >= 3mo/1y terlebih dahulu.",
        )

    h_bars = HORIZON_TO_BARS_1D.get(horizon, 1)
    report = train_and_evaluate_models(
        ticker=clean,
        stock_df=ctx["stock_df"],
        benchmark_df=ctx["bench_df"],
        fundamentals_df=ctx["fund_df"],
        macro_df=ctx["macro_df"],
        news_df=ctx["news_df"],
        horizon=horizon,
        horizon_bars=h_bars,
    )

    now = datetime.now(JKT_TZ)
    for ev in report["evaluations"]:
        db.add(
            MLModelEvaluation(
                ticker=clean,
                horizon=horizon,
                model_name=ev["model_name"],
                model_version=report["model_version"],
                accuracy=ev["accuracy"],
                precision_macro=ev["precision_macro"],
                recall_macro=ev["recall_macro"],
                f1_macro=ev["f1_macro"],
                roc_auc_ovr=ev["roc_auc_ovr"],
                brier_score=ev["brier_score"],
                mae=ev["mae"],
                rmse=ev["rmse"],
                directional_accuracy=ev["directional_accuracy"],
                ensemble_weight=ev["ensemble_weight"],
                is_eligible=ev["is_eligible"],
                trained_at=now,
            )
        )
    await db.commit()
    return {"status": "ok", **report}


@router.get("/models/{ticker}")
async def get_model_evaluations(
    ticker: str,
    horizon: str = Query(default="1d"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Return latest out-of-sample walk-forward model comparison metrics."""
    clean = ticker.strip().upper()
    latest_ver_row = (
        await db.execute(
            select(MLModelEvaluation.model_version)
            .where(MLModelEvaluation.ticker == clean, MLModelEvaluation.horizon == horizon)
            .order_by(desc(MLModelEvaluation.trained_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    if not latest_ver_row:
        return {"ticker": clean, "horizon": horizon, "model_version": None, "evaluations": []}

    rows = (
        await db.execute(
            select(MLModelEvaluation)
            .where(MLModelEvaluation.model_version == latest_ver_row)
            .order_by(desc(MLModelEvaluation.ensemble_weight), desc(MLModelEvaluation.f1_macro))
        )
    ).scalars().all()

    return {
        "ticker": clean,
        "horizon": horizon,
        "model_version": latest_ver_row,
        "evaluations": [
            {
                "model_name": r.model_name,
                "accuracy": float(r.accuracy),
                "precision_macro": float(r.precision_macro),
                "recall_macro": float(r.recall_macro),
                "f1_macro": float(r.f1_macro),
                "roc_auc_ovr": float(r.roc_auc_ovr) if r.roc_auc_ovr is not None else None,
                "brier_score": float(r.brier_score),
                "mae": float(r.mae),
                "rmse": float(r.rmse),
                "directional_accuracy": float(r.directional_accuracy),
                "ensemble_weight": float(r.ensemble_weight),
                "is_eligible": r.is_eligible,
                "trained_at": r.trained_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/{ticker}")
async def get_prediction(
    ticker: str,
    horizon: str = Query(default="1d", pattern="^(1d|5d)$"),
    auto_train: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Generate and persist multi-horizon prediction using calibrated ensemble."""
    clean = ticker.strip().upper()
    ctx = await _load_ml_context(db, clean)
    if ctx["stock_df"].empty or len(ctx["stock_df"]) < 55:
        raise HTTPException(
            status_code=404,
            detail=f"Data historis {clean} kurang dari 55 bar. Jalankan ingestion terlebih dahulu.",
        )

    try:
        pred = predict_latest_horizon(
            ticker=clean,
            stock_df=ctx["stock_df"],
            benchmark_df=ctx["bench_df"],
            fundamentals_df=ctx["fund_df"],
            macro_df=ctx["macro_df"],
            news_df=ctx["news_df"],
            horizon=horizon,
        )
    except FileNotFoundError:
        if not auto_train:
            raise HTTPException(
                status_code=404,
                detail=f"Model untuk {clean} ({horizon}) belum dilatih. Klik Train ML atau panggil POST /api/v1/predictions/train/{clean}.",
            )
        await train_models_endpoint(clean, horizon=horizon, db=db)
        pred = predict_latest_horizon(
            ticker=clean,
            stock_df=ctx["stock_df"],
            benchmark_df=ctx["bench_df"],
            fundamentals_df=ctx["fund_df"],
            macro_df=ctx["macro_df"],
            news_df=ctx["news_df"],
            horizon=horizon,
        )

    db.add(
        MLPrediction(
            ticker=clean,
            prediction_time=datetime.fromisoformat(pred["prediction_time"]),
            horizon=horizon,
            model_version=pred["model_version"],
            prob_bullish=pred["prob_bullish"],
            prob_neutral=pred["prob_neutral"],
            prob_bearish=pred["prob_bearish"],
            expected_return=pred["expected_return"],
            predicted_volatility=pred["predicted_volatility"],
            signal_label=pred["signal_label"],
            confidence=pred["confidence"],
            top_factors_json=json.dumps(pred["top_factors"]),
            data_mode=pred["data_mode"],
        )
    )
    await db.commit()
    return pred
