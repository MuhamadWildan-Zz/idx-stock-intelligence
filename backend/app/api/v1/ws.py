"""WebSocket streaming endpoint for live/simulated market quotes."""

import asyncio
import logging
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import desc, select

from app.data_providers.simulated_adapter import SimulatedStreamAdapter
from app.data_providers.yfinance_adapter import YFinanceAdapter
from app.db.models import MarketOHLCV
from app.db.session import AsyncSessionLocal

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger("idx_intelligence.ws")


@router.websocket("/ws/market/{ticker}")
async def stream_market_quote(
    websocket: WebSocket,
    ticker: str,
    mode: str = Query(default="simulated"),
) -> None:
    """Stream quote updates every 2s (SIMULATED replay or DELAYED polling)."""
    await websocket.accept()
    clean = ticker.strip().upper()
    sim_adapter = SimulatedStreamAdapter()
    yf_adapter = YFinanceAdapter()

    # Seed simulated price from latest stored DB close if available
    try:
        async with AsyncSessionLocal() as db:
            stmt = (
                select(MarketOHLCV.close)
                .where(MarketOHLCV.ticker == clean, MarketOHLCV.timeframe == "1d")
                .order_by(desc(MarketOHLCV.timestamp))
                .limit(1)
            )
            last_close = (await db.execute(stmt)).scalar_one_or_none()
            if last_close is not None:
                sim_adapter.seed_price(clean, float(last_close))
    except Exception as exc:
        logger.debug("Could not seed simulated price for %s: %s", clean, exc)

    try:
        while True:
            adapter = yf_adapter if mode == "delayed" else sim_adapter
            quote = await adapter.fetch_latest_quote(clean)
            if quote is not None:
                await websocket.send_json(quote.model_dump(mode="json"))
            await asyncio.sleep(5 if mode == "delayed" else 2)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for %s", clean)
    except Exception as exc:
        logger.warning("WebSocket error for %s: %s", clean, exc)
        await websocket.close()
