"""Phase 4 tests: fundamentals, peer comparison, macro sensitivity, RSS parser, and NLP sentiment."""

from datetime import date, datetime, timedelta
import uuid
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.cache import CacheManager
from app.data_providers.news_provider import parse_rss_xml
from app.db.session import AsyncSessionLocal, init_db
from app.engines.fundamental import analyze_fundamentals
from app.engines.macro import compute_macro_sensitivity
from app.engines.sentiment import analyze_news_item, compute_url_hash, jaccard_similarity
from app.main import app
from app.services.ingestion import seed_idx_universe
from app.services.phase4_ingestion import save_fundamentals_and_actions

JKT_TZ = ZoneInfo("Asia/Jakarta")


def test_fundamental_health_and_peer_comparison():
    records = [
        {
            "period_end": date(2025, 12, 31),
            "published_at": datetime(2026, 3, 31, tzinfo=JKT_TZ),
            "revenue": 110_000_000_000.0,
            "net_income": 55_000_000_000.0,
            "operating_income": 70_000_000_000.0,
            "gross_profit": 85_000_000_000.0,
            "ebitda": 72_000_000_000.0,
            "ocf": 60_000_000_000.0,
            "fcf": 52_000_000_000.0,
            "roe": 0.21,
            "roa": 0.04,
            "der": 0.85,
            "per": 18.5,
            "pbv": 3.8,
        },
        {
            "period_end": date(2024, 12, 31),
            "published_at": datetime(2025, 3, 31, tzinfo=JKT_TZ),
            "revenue": 95_000_000_000.0,
            "net_income": 48_000_000_000.0,
        },
    ]
    peers = [
        {"ticker": "BBRI", "roe": 0.18, "per": 12.0, "pbv": 2.2},
        {"ticker": "BMRI", "roe": 0.19, "per": 11.5, "pbv": 2.1},
    ]
    res = analyze_fundamentals(records, sector_peers=peers)
    assert res["available"] is True
    assert res["health_rating"] == "STRONG"
    assert res["growth"]["revenue_yoy_pct"] > 10
    assert res["margins"]["net_margin_pct"] == 50.0
    assert res["peer_comparison"]["sector_median_per"] == 11.75


def test_macro_sensitivity_point_in_time():
    base = datetime(2026, 8, 1, 16, 0, tzinfo=JKT_TZ)
    rng = np.random.default_rng(7)
    dates = [base + timedelta(days=i) for i in range(40)]
    macro_vals = np.cumprod(1 + rng.normal(0.001, 0.01, 40)) * 15800.0
    # Stock positively correlated with macro series
    stock_vals = macro_vals * 0.5 + rng.normal(0, 5, 40)

    stock_df = pd.DataFrame({"timestamp": dates, "close": stock_vals})
    macro_df = pd.DataFrame(
        {
            "timestamp": dates,
            "indicator_code": ["USD_IDR"] * 40,
            "value": macro_vals,
            "published_at": dates,
        }
    )
    res = compute_macro_sensitivity(stock_df, macro_df, sector="Financials")
    assert res["available"] is True
    assert res["sensitivities"][0]["indicator"] == "USD_IDR"
    assert res["sensitivities"][0]["correlation"] > 0.7


def test_bilingual_nlp_rss_and_deduplication():
    pos = analyze_news_item(
        "Laba Bank Central Asia (BBCA) Melonjak 15% dan Umumkan Dividen",
        "Pertumbuhan kredit BCA sangat kuat tahun ini.",
    )
    assert pos["sentiment_label"] == "POSITIVE"
    assert pos["event_type"] in {"DIVIDEND", "EARNINGS"}
    assert any(t["ticker"] == "BBCA" for t in pos["tickers"])

    neg = analyze_news_item(
        "Emiten Terancam Suspensi BEI Akibat Gagal Bayar Utang PKPU",
        "Risiko default meningkat tajam.",
    )
    assert neg["sentiment_label"] == "NEGATIVE"
    assert neg["event_type"] in {"SUSPENSION", "DEBT_RISK"}

    # Negation handling
    negated = analyze_news_item("BBCA Tidak Rugi di Kuartal Ini")
    assert negated["sentiment_score"] >= 0

    # Viral repost similarity & URL deduplication
    assert compute_url_hash("https://example.com/news/1?utm_source=x") == compute_url_hash(
        "https://example.com/news/1/"
    )
    sim = jaccard_similarity(
        "Laba BBCA Melonjak 15 Persen Tahun Ini",
        "Laba BBCA Melonjak 15 Persen di Tahun Ini",
    )
    assert sim >= 0.78

    sample_rss = """<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0"><channel><title>Test</title>
    <item>
        <title>Laba BBCA Tumbuh Rekor</title>
        <link>https://example.com/bbca-rekor</link>
        <description>Kinerja positif Bank Central Asia</description>
        <pubDate>Mon, 07 Dec 2026 08:00:00 +0700</pubDate>
    </item>
    </channel></rss>"""
    parsed = parse_rss_xml(sample_rss, "TEST_FEED")
    assert len(parsed) == 1
    assert parsed[0]["source"] == "TEST_FEED"


@pytest.mark.asyncio
async def test_phase4_api_integration():
    await init_db()
    cache = CacheManager(redis_enabled=False)
    await cache.connect()
    app.state.cache = cache

    async with AsyncSessionLocal() as db:
        await seed_idx_universe(db)
        await save_fundamentals_and_actions(
            db,
            "BBCA",
            {
                "fundamentals": [
                    {
                        "ticker": "BBCA",
                        "period_end": date(2025, 12, 31),
                        "published_at": datetime(2026, 3, 20, tzinfo=JKT_TZ),
                        "period_type": "FY",
                        "revenue": 100e12,
                        "net_income": 54e12,
                        "ocf": 58e12,
                        "fcf": 50e12,
                        "roe": 0.21,
                        "der": 0.8,
                        "per": 18.0,
                        "pbv": 3.8,
                        "source": "test_seed",
                    }
                ],
                "corporate_actions": [
                    {
                        "ticker": "BBCA",
                        "action_type": "DIVIDEND",
                        "announcement_date": date(2026, 3, 1),
                        "ex_date": date(2026, 4, 1),
                        "ratio_or_amount": 250.0,
                        "description": "Final dividend",
                    }
                ],
            },
        )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        f_res = await client.get("/api/v1/fundamentals/BBCA")
        assert f_res.status_code == 200
        assert f_res.json()["available"] is True
        assert f_res.json()["health_rating"] in {"STRONG", "HEALTHY"}

        # News ingestion + deduplication + viral repost detection
        run_tag = uuid.uuid4().hex[:8]
        articles_payload = [
            {
                "source": "TEST_PORTAL",
                "title": f"Laba Bank Central Asia (BBCA) Melonjak {run_tag}",
                "summary": "Pertumbuhan laba bersih sangat kuat.",
                "url": f"https://news.example.id/bbca-{run_tag}",
            },
            {
                "source": "TEST_PORTAL",
                "title": f"Laba Bank Central Asia (BBCA) Melonjak {run_tag}",
                "summary": "Duplikat URL harus diabaikan.",
                "url": f"https://news.example.id/bbca-{run_tag}",
            },
            {
                "source": "REPOST_PORTAL",
                "title": f"Laba Bank Central Asia BBCA Melonjak {run_tag}",
                "summary": "Berita lama yang kembali viral di portal lain.",
                "url": f"https://repost.example.id/bbca-viral-{run_tag}",
            },
        ]
        n_post = await client.post("/api/v1/news/ingest", json=articles_payload)
        assert n_post.status_code == 200
        stats = n_post.json()
        assert stats["inserted"] == 2
        assert stats["skipped_duplicates"] == 1
        assert stats["viral_reposts_flagged"] >= 1

        n_get = await client.get("/api/v1/news?ticker=BBCA")
        assert n_get.status_code == 200
        assert n_get.json()["count"] >= 1

        # Manual macro ingestion
        m_post = await client.post(
            "/api/v1/macro/ingest",
            json=[
                {
                    "indicator_code": "BI_RATE",
                    "value": 5.75,
                    "timestamp": "2026-11-20T14:00:00+07:00",
                    "published_at": "2026-11-20T14:30:00+07:00",
                    "source": "BANK_INDONESIA",
                }
            ],
        )
        assert m_post.status_code == 200
        m_get = await client.get("/api/v1/macro/indicators")
        assert m_get.status_code == 200
        assert any(i["indicator_code"] == "BI_RATE" for i in m_get.json()["indicators"])

    await cache.disconnect()
