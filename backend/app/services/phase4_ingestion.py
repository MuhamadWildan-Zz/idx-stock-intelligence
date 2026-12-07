"""Persistence and ingestion services for fundamentals, corporate actions, macro, and news."""

from datetime import datetime
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CorporateAction,
    FundamentalRecord,
    MacroIndicator,
    NewsArticle,
    NewsTickerMap,
    Stock,
)
from app.engines.sentiment import analyze_news_item, compute_url_hash, jaccard_similarity

JKT_TZ = ZoneInfo("Asia/Jakarta")


async def save_fundamentals_and_actions(
    db: AsyncSession,
    ticker: str,
    payload: Dict[str, Any],
) -> Dict[str, int]:
    """Persist fundamental records and corporate actions without duplicating period_end/ex_date."""
    clean = ticker.strip().upper()
    if await db.get(Stock, clean) is None:
        db.add(Stock(ticker=clean, exchange="IDX", company_name=clean, sector="Unknown"))
        await db.flush()

    existing_periods = set(
        (
            await db.execute(
                select(FundamentalRecord.period_end).where(FundamentalRecord.ticker == clean)
            )
        ).scalars().all()
    )

    fund_added = 0
    for rec in payload.get("fundamentals", []):
        if rec["period_end"] in existing_periods:
            continue
        db.add(FundamentalRecord(**rec))
        existing_periods.add(rec["period_end"])
        fund_added += 1

    existing_actions = set(
        (
            await db.execute(
                select(CorporateAction.action_type, CorporateAction.ex_date).where(
                    CorporateAction.ticker == clean
                )
            )
        ).all()
    )

    act_added = 0
    for act in payload.get("corporate_actions", []):
        key = (act["action_type"], act["ex_date"])
        if key in existing_actions:
            continue
        db.add(CorporateAction(**act))
        existing_actions.add(key)
        act_added += 1

    await db.commit()
    return {"fundamentals_added": fund_added, "actions_added": act_added}


async def save_macro_records(
    db: AsyncSession,
    records: List[Dict[str, Any]],
) -> int:
    """Persist macro indicator records while skipping duplicate (timestamp, indicator_code)."""
    if not records:
        return 0
    codes = {r["indicator_code"] for r in records}
    existing_rows = (
        await db.execute(
            select(MacroIndicator.timestamp, MacroIndicator.indicator_code).where(
                MacroIndicator.indicator_code.in_(codes)
            )
        )
    ).all()
    existing_keys = {
        (
            ts.replace(tzinfo=JKT_TZ) if ts.tzinfo is None else ts.astimezone(JKT_TZ),
            code,
        )
        for ts, code in existing_rows
    }

    added = 0
    for r in records:
        ts = r["timestamp"]
        ts_norm = ts.replace(tzinfo=JKT_TZ) if ts.tzinfo is None else ts.astimezone(JKT_TZ)
        key = (ts_norm, r["indicator_code"])
        if key in existing_keys:
            continue
        db.add(
            MacroIndicator(
                timestamp=ts_norm,
                indicator_code=r["indicator_code"],
                value=r["value"],
                published_at=r["published_at"],
                source=r["source"],
                data_mode=r.get("data_mode", "DELAYED"),
            )
        )
        existing_keys.add(key)
        added += 1

    await db.commit()
    return added


async def process_and_save_news(
    db: AsyncSession,
    articles: List[Dict[str, Any]],
) -> Dict[str, int]:
    """Run NLP sentiment, deduplicate by URL & content similarity, and persist news + ticker maps."""
    now = datetime.now(JKT_TZ)
    stocks_rows = (await db.execute(select(Stock.ticker, Stock.company_name))).all()
    known_stocks = {t: name for t, name in stocks_rows}

    existing_urls = set((await db.execute(select(NewsArticle.url_hash))).scalars().all())
    recent_articles = (
        await db.execute(
            select(NewsArticle.content_hash, NewsArticle.title)
            .order_by(desc(NewsArticle.published_at))
            .limit(200)
        )
    ).all()
    existing_content_hashes = {ch for ch, _ in recent_articles}
    recent_titles = [t for _, t in recent_articles]

    inserted = 0
    skipped_duplicates = 0
    viral_reposts = 0

    for art in articles:
        url_hash = compute_url_hash(art["url"])
        if url_hash in existing_urls:
            skipped_duplicates += 1
            continue

        nlp = analyze_news_item(art["title"], art.get("summary", ""), known_stocks=known_stocks)
        is_viral = nlp["content_hash"] in existing_content_hashes or any(
            jaccard_similarity(art["title"], prev_t) >= 0.78 for prev_t in recent_titles
        )
        if is_viral:
            viral_reposts += 1

        news_row = NewsArticle(
            published_at=art["published_at"],
            fetched_at=now,
            source=art["source"],
            title=art["title"],
            summary=art.get("summary", ""),
            url=art["url"],
            url_hash=url_hash,
            content_hash=nlp["content_hash"],
            sentiment_label=nlp["sentiment_label"],
            sentiment_score=nlp["sentiment_score"],
            confidence=nlp["confidence"],
            event_type=nlp["event_type"],
            impact_score=nlp["impact_score"],
            is_viral_repost=is_viral,
        )
        db.add(news_row)
        await db.flush()

        for match in nlp["tickers"]:
            if match["ticker"] in known_stocks:
                db.add(
                    NewsTickerMap(
                        news_id=news_row.id,
                        ticker=match["ticker"],
                        relevance_score=match["relevance_score"],
                    )
                )

        existing_urls.add(url_hash)
        existing_content_hashes.add(nlp["content_hash"])
        recent_titles.append(art["title"])
        inserted += 1

    await db.commit()
    return {
        "received": len(articles),
        "inserted": inserted,
        "skipped_duplicates": skipped_duplicates,
        "viral_reposts_flagged": viral_reposts,
    }
