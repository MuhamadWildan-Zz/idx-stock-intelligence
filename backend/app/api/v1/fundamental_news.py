"""REST API endpoints for Fundamentals, Corporate Actions, Macroeconomic Sensitivity, and News Sentiment."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import pandas as pd
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data_providers.fundamental_provider import YFinanceFundamentalProvider
from app.data_providers.macro_provider import FreeMacroProvider
from app.data_providers.news_provider import FreeRSSNewsProvider
from app.db.models import (
    CorporateAction,
    FundamentalRecord,
    MacroIndicator,
    MarketOHLCV,
    NewsArticle,
    NewsTickerMap,
    Stock,
)
from app.db.session import get_db
from app.engines.fundamental import analyze_fundamentals
from app.engines.macro import compute_macro_sensitivity
from app.services.phase4_ingestion import (
    process_and_save_news,
    save_fundamentals_and_actions,
    save_macro_records,
)

router = APIRouter(prefix="/api/v1", tags=["Fundamental, Macro & News"])
JKT_TZ = ZoneInfo("Asia/Jakarta")

_fund_provider = YFinanceFundamentalProvider()
_macro_provider = FreeMacroProvider()
_news_provider = FreeRSSNewsProvider()


class ManualNewsInput(BaseModel):
    """Schema for ingesting official disclosures or custom news articles."""

    source: str = Field(default="IDX_DISCLOSURE")
    title: str
    summary: str = ""
    url: str
    published_at: Optional[datetime] = None


class ManualMacroInput(BaseModel):
    """Schema for ingesting official BI/BPS macro announcements with publication timestamp."""

    indicator_code: str
    value: float
    timestamp: datetime
    published_at: datetime
    source: str = "BI_BPS_OFFICIAL"


@router.post("/fundamentals/ingest/{ticker}")
async def ingest_fundamentals(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Fetch and store fundamental statements & corporate actions via free yfinance."""
    clean = ticker.strip().upper()
    payload = await _fund_provider.fetch_fundamentals_and_actions(clean)
    saved = await save_fundamentals_and_actions(db, clean, payload)
    return {"status": "ok", "ticker": clean, **saved}


@router.get("/fundamentals/{ticker}")
async def get_fundamentals(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Return fundamental ratios, growth, margins, health score, corporate actions, and sector peer stats."""
    clean = ticker.strip().upper()
    rows = (
        await db.execute(
            select(FundamentalRecord)
            .where(FundamentalRecord.ticker == clean)
            .order_by(desc(FundamentalRecord.period_end))
        )
    ).scalars().all()

    records = [
        {
            "period_end": r.period_end,
            "published_at": r.published_at,
            "revenue": float(r.revenue) if r.revenue is not None else None,
            "net_income": float(r.net_income) if r.net_income is not None else None,
            "operating_income": float(r.operating_income) if r.operating_income is not None else None,
            "gross_profit": float(r.gross_profit) if r.gross_profit is not None else None,
            "ebitda": float(r.ebitda) if r.ebitda is not None else None,
            "ocf": float(r.ocf) if r.ocf is not None else None,
            "fcf": float(r.fcf) if r.fcf is not None else None,
            "eps": float(r.eps) if r.eps is not None else None,
            "roe": float(r.roe) if r.roe is not None else None,
            "roa": float(r.roa) if r.roa is not None else None,
            "der": float(r.der) if r.der is not None else None,
            "current_ratio": float(r.current_ratio) if r.current_ratio is not None else None,
            "per": float(r.per) if r.per is not None else None,
            "pbv": float(r.pbv) if r.pbv is not None else None,
            "dividend_yield": float(r.dividend_yield) if r.dividend_yield is not None else None,
        }
        for r in rows
    ]

    stock_meta = await db.get(Stock, clean)
    peer_data: List[Dict[str, Any]] = []
    if stock_meta and stock_meta.sector and stock_meta.sector not in ("INDEX", "Unknown"):
        peer_tickers = list(
            (
                await db.execute(
                    select(Stock.ticker).where(
                        Stock.sector == stock_meta.sector,
                        Stock.ticker != clean,
                    )
                )
            ).scalars().all()
        )
        for pt in peer_tickers:
            latest_peer = (
                await db.execute(
                    select(FundamentalRecord)
                    .where(FundamentalRecord.ticker == pt)
                    .order_by(desc(FundamentalRecord.period_end))
                    .limit(1)
                )
            ).scalar_one_or_none()
            if latest_peer:
                peer_data.append(
                    {
                        "ticker": pt,
                        "roe": float(latest_peer.roe) if latest_peer.roe is not None else None,
                        "per": float(latest_peer.per) if latest_peer.per is not None else None,
                        "pbv": float(latest_peer.pbv) if latest_peer.pbv is not None else None,
                    }
                )

    analysis = analyze_fundamentals(records, sector_peers=peer_data)

    actions = (
        await db.execute(
            select(CorporateAction)
            .where(CorporateAction.ticker == clean)
            .order_by(desc(CorporateAction.ex_date))
            .limit(15)
        )
    ).scalars().all()

    return {
        "ticker": clean,
        "sector": stock_meta.sector if stock_meta else None,
        **analysis,
        "corporate_actions": [
            {
                "action_type": a.action_type,
                "ex_date": str(a.ex_date),
                "ratio_or_amount": float(a.ratio_or_amount),
                "description": a.description,
            }
            for a in actions
        ],
    }


@router.post("/macro/ingest")
async def ingest_macro_indicators(
    period: str = Query(default="6mo"),
    manual_items: Optional[List[ManualMacroInput]] = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest free global/commodity macro series or official BI/BPS macro points."""
    records: List[Dict[str, Any]] = []
    if manual_items:
        for item in manual_items:
            records.append(
                {
                    "timestamp": item.timestamp,
                    "indicator_code": item.indicator_code.upper(),
                    "value": item.value,
                    "published_at": item.published_at,
                    "source": item.source,
                    "data_mode": "HISTORICAL",
                }
            )
    else:
        records = await _macro_provider.fetch_macro_series(period=period)

    added = await save_macro_records(db, records)
    return {"status": "ok", "fetched": len(records), "inserted": added}


@router.get("/macro/indicators")
async def get_latest_macro_indicators(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Return latest stored value and publication timestamp for each macro indicator."""
    rows = (
        await db.execute(select(MacroIndicator).order_by(desc(MacroIndicator.timestamp)))
    ).scalars().all()

    latest_by_code: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.indicator_code not in latest_by_code:
            latest_by_code[r.indicator_code] = {
                "indicator_code": r.indicator_code,
                "value": float(r.value),
                "timestamp": r.timestamp.isoformat(),
                "published_at": r.published_at.isoformat(),
                "source": r.source,
                "data_mode": r.data_mode,
            }

    return {"count": len(latest_by_code), "indicators": list(latest_by_code.values())}


@router.get("/macro/sensitivity/{ticker}")
async def get_macro_sensitivity(
    ticker: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Analyze stock sensitivity (correlation & beta) against stored macro indicators."""
    clean = ticker.strip().upper()
    stock_rows = list(
        (
            await db.execute(
                select(MarketOHLCV)
                .where(MarketOHLCV.ticker == clean, MarketOHLCV.timeframe == "1d")
                .order_by(desc(MarketOHLCV.timestamp))
                .limit(200)
            )
        ).scalars().all()
    )
    if not stock_rows:
        raise HTTPException(status_code=404, detail=f"Data historis {clean} belum tersedia.")
    stock_rows.reverse()
    stock_df = pd.DataFrame(
        [{"timestamp": r.timestamp, "close": float(r.close)} for r in stock_rows]
    )

    macro_rows = (
        await db.execute(select(MacroIndicator).order_by(MacroIndicator.timestamp))
    ).scalars().all()
    macro_df = pd.DataFrame(
        [
            {
                "timestamp": m.timestamp,
                "indicator_code": m.indicator_code,
                "value": float(m.value),
                "published_at": m.published_at,
            }
            for m in macro_rows
        ]
    )

    stock_meta = await db.get(Stock, clean)
    sector = stock_meta.sector if stock_meta else None
    result = compute_macro_sensitivity(stock_df, macro_df, sector=sector)
    return {"ticker": clean, "sector": sector, **result}


@router.post("/news/ingest")
async def ingest_news(
    manual_articles: Optional[List[ManualNewsInput]] = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Collect news from free financial RSS feeds (or manual disclosures) and run NLP."""
    feed_errors: List[Dict[str, str]] = []
    if manual_articles:
        articles = [
            {
                "source": a.source,
                "title": a.title,
                "summary": a.summary,
                "url": a.url,
                "published_at": a.published_at or datetime.now(JKT_TZ),
            }
            for a in manual_articles
        ]
    else:
        res = await _news_provider.fetch_all_feeds()
        articles = res["articles"]
        feed_errors = res["errors"]

    stats = await process_and_save_news(db, articles)
    return {"status": "ok", **stats, "feed_errors": feed_errors}


@router.get("/news")
async def list_news(
    ticker: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """List deduplicated news with sentiment, confidence, event type, and ticker relevance."""
    if ticker:
        clean = ticker.strip().upper()
        stmt = (
            select(NewsArticle, NewsTickerMap.relevance_score)
            .join(NewsTickerMap, NewsArticle.id == NewsTickerMap.news_id)
            .where(NewsTickerMap.ticker == clean)
            .order_by(desc(NewsArticle.published_at))
            .limit(limit)
        )
        rows = (await db.execute(stmt)).all()
        items = [(art, float(rel)) for art, rel in rows]
    else:
        stmt = select(NewsArticle).order_by(desc(NewsArticle.published_at)).limit(limit)
        arts = (await db.execute(stmt)).scalars().all()
        items = [(art, None) for art in arts]

    if sentiment:
        items = [(art, rel) for art, rel in items if art.sentiment_label == sentiment.upper()]

    # Fetch mapped tickers per article
    news_ids = [art.id for art, _ in items]
    ticker_map: Dict[str, List[Dict[str, Any]]] = {}
    if news_ids:
        map_rows = (
            await db.execute(
                select(NewsTickerMap).where(NewsTickerMap.news_id.in_(news_ids))
            )
        ).scalars().all()
        for mr in map_rows:
            ticker_map.setdefault(mr.news_id, []).append(
                {"ticker": mr.ticker, "relevance": float(mr.relevance_score)}
            )

    return {
        "count": len(items),
        "articles": [
            {
                "id": art.id,
                "published_at": art.published_at.isoformat(),
                "source": art.source,
                "title": art.title,
                "url": art.url,
                "sentiment_label": art.sentiment_label,
                "sentiment_score": float(art.sentiment_score),
                "confidence": float(art.confidence),
                "event_type": art.event_type,
                "impact_score": float(art.impact_score),
                "is_viral_repost": art.is_viral_repost,
                "relevance_score": rel,
                "tickers": ticker_map.get(art.id, []),
            }
            for art, rel in items
        ],
    }
