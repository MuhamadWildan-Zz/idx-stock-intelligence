"""Legal & free RSS news collector for Indonesian and global financial feeds."""

from datetime import datetime
from email.utils import parsedate_to_datetime
import logging
from typing import Any, Dict, List
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

import httpx

logger = logging.getLogger("idx_intelligence.news_provider")
JKT_TZ = ZoneInfo("Asia/Jakarta")

FREE_RSS_FEEDS: List[Dict[str, str]] = [
    {"source": "ANTARA_EKONOMI", "url": "https://www.antaranews.com/rss/ekonomi-bursa.xml"},
    {"source": "CNBC_ID_MARKET", "url": "https://www.cnbcindonesia.com/market/rss"},
    {"source": "YAHOO_BBCA", "url": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=BBCA.JK&region=US&lang=en-US"},
    {"source": "YAHOO_JKSE", "url": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EJKSE&region=US&lang=en-US"},
]


def _parse_pub_date(raw_dt: str | None) -> datetime:
    if not raw_dt:
        return datetime.now(JKT_TZ)
    try:
        dt = parsedate_to_datetime(raw_dt)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=JKT_TZ)
        return dt.astimezone(JKT_TZ)
    except Exception:
        return datetime.now(JKT_TZ)


def parse_rss_xml(xml_text: str, source_name: str) -> List[Dict[str, Any]]:
    """Parse standard RSS 2.0 XML into normalized article dictionaries."""
    articles: List[Dict[str, Any]] = []
    root = ET.fromstring(xml_text)
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        pub_raw = item.findtext("pubDate")
        if not title or not link:
            continue
        articles.append(
            {
                "source": source_name,
                "title": title,
                "summary": desc[:800],
                "url": link,
                "published_at": _parse_pub_date(pub_raw),
            }
        )
    return articles


class FreeRSSNewsProvider:
    """Async RSS collector with per-feed error isolation and timeouts."""

    async def fetch_all_feeds(self, extra_feeds: List[Dict[str, str]] | None = None) -> Dict[str, Any]:
        feeds = list(FREE_RSS_FEEDS) + (extra_feeds or [])
        collected: List[Dict[str, Any]] = []
        feed_errors: List[Dict[str, str]] = []

        headers = {"User-Agent": "IDX-Stock-Intelligence/0.1 (Educational Research Reader)"}
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
            for feed in feeds:
                try:
                    resp = await client.get(feed["url"])
                    resp.raise_for_status()
                    parsed = parse_rss_xml(resp.text, feed["source"])
                    collected.extend(parsed[:20])
                except Exception as exc:
                    logger.warning("RSS feed %s unavailable: %s", feed["source"], exc)
                    feed_errors.append({"source": feed["source"], "error": str(exc)})

        return {"articles": collected, "errors": feed_errors}
