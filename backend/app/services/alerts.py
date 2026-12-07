"""Automated Alert Rule Evaluator & Free Telegram/Dashboard Dispatcher."""

from datetime import datetime, timedelta
import logging
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import AlertEvent

logger = logging.getLogger("idx_intelligence.alerts")
JKT_TZ = ZoneInfo("Asia/Jakarta")


def evaluate_alert_rules(
    ticker: str,
    change_pct: float,
    volume_anom: Dict[str, Any],
    price_action: Dict[str, Any],
    volatility_info: Dict[str, Any],
    data_quality_score: float,
    news_items: Optional[List[Dict[str, Any]]] = None,
    ai_prediction: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """Evaluate all alert triggers and return list of triggered alert payloads."""
    triggered: List[Dict[str, str]] = []
    clean = ticker.upper()

    if abs(change_pct) >= 3.5:
        direction = "melonjak" if change_pct > 0 else "turun tajam"
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "PRICE_MOVE",
                "severity": "WARNING" if abs(change_pct) < 7.0 else "CRITICAL",
                "message": f"{clean} {direction} {change_pct:+.2f}% pada bar terakhir.",
            }
        )

    vol_z = volume_anom.get("latest_z_score")
    if vol_z is not None and vol_z >= 2.0:
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "VOLUME_SPIKE",
                "severity": "WARNING",
                "message": f"{clean} mengalami lonjakan volume tidak normal (Z-Score={vol_z:.2f}, RVOL={volume_anom.get('latest_rvol')}x).",
            }
        )

    if price_action.get("breakout"):
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "BREAKOUT",
                "severity": "INFO",
                "message": f"{clean} menembus resistance ({price_action.get('resistance')}).",
            }
        )
    elif price_action.get("breakdown"):
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "BREAKDOWN",
                "severity": "WARNING",
                "message": f"{clean} menembus turun di bawah support ({price_action.get('support')}).",
            }
        )

    if volatility_info.get("regime") == "EXTREME":
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "VOLATILITY_SPIKE",
                "severity": "CRITICAL",
                "message": f"{clean} memasuki rezim EXTREME VOLATILITY.",
            }
        )

    if news_items:
        strong_neg = [n for n in news_items if n.get("sentiment_score", 0) <= -0.5]
        strong_pos = [n for n in news_items if n.get("sentiment_score", 0) >= 0.5]
        if strong_neg:
            triggered.append(
                {
                    "ticker": clean,
                    "alert_type": "SENTIMENT_SHIFT",
                    "severity": "WARNING",
                    "message": f"Sentimen berita negatif kuat terdeteksi untuk {clean}: {strong_neg[0].get('title', '')[:80]}",
                }
            )
        elif strong_pos:
            triggered.append(
                {
                    "ticker": clean,
                    "alert_type": "SENTIMENT_SHIFT",
                    "severity": "INFO",
                    "message": f"Sentimen berita positif kuat terdeteksi untuk {clean}: {strong_pos[0].get('title', '')[:80]}",
                }
            )

    if ai_prediction and ai_prediction.get("confidence", 0) >= 0.30 and ai_prediction.get("signal_label") != "NEUTRAL":
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "AI_SIGNAL_SHIFT",
                "severity": "INFO",
                "message": (
                    f"Model AI mendeteksi sinyal {ai_prediction['signal_label']} pada {clean} "
                    f"(confidence={ai_prediction['confidence'] * 100:.1f}%)."
                ),
            }
        )

    if data_quality_score < 50:
        triggered.append(
            {
                "ticker": clean,
                "alert_type": "STALE_DATA",
                "severity": "WARNING",
                "message": f"Kualitas data {clean} rendah ({data_quality_score}/100) atau belum lengkap.",
            }
        )

    return triggered


async def _send_telegram_if_configured(text: str) -> bool:
    settings = get_settings()
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
        return False
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json={"chat_id": settings.TELEGRAM_CHAT_ID, "text": text})
            return resp.status_code == 200
    except Exception as exc:
        logger.warning("Telegram dispatch skipped/failed: %s", exc)
        return False


async def persist_and_dispatch_alerts(
    db: AsyncSession,
    candidates: List[Dict[str, str]],
) -> List[Dict[str, Any]]:
    """Persist new alerts while suppressing identical alerts within the last hour."""
    now = datetime.now(JKT_TZ)
    cutoff = now - timedelta(hours=1)
    recent_rows = (
        await db.execute(
            select(AlertEvent.ticker, AlertEvent.alert_type).where(AlertEvent.triggered_at >= cutoff)
        )
    ).all()
    recent_keys = {(t, atype) for t, atype in recent_rows}

    created: List[Dict[str, Any]] = []
    for item in candidates:
        key = (item["ticker"], item["alert_type"])
        if key in recent_keys:
            continue

        sent_tg = await _send_telegram_if_configured(f"[{item['severity']}] {item['message']}")
        channels = "DASHBOARD,TELEGRAM" if sent_tg else "DASHBOARD"

        row = AlertEvent(
            ticker=item["ticker"],
            alert_type=item["alert_type"],
            severity=item["severity"],
            message=item["message"],
            triggered_at=now,
            is_acknowledged=False,
            dispatched_channels=channels,
        )
        db.add(row)
        await db.flush()
        recent_keys.add(key)
        created.append(
            {
                "id": row.id,
                "ticker": row.ticker,
                "alert_type": row.alert_type,
                "severity": row.severity,
                "message": row.message,
                "triggered_at": row.triggered_at.isoformat(),
                "dispatched_channels": channels,
            }
        )

    if created:
        await db.commit()
    return created
