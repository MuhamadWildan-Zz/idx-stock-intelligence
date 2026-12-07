"""Simulated stream adapter for 24/7 WebSocket testing outside IDX trading hours."""

from datetime import datetime
import random
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord, QuoteTick

JKT_TZ = ZoneInfo("Asia/Jakarta")


class SimulatedStreamAdapter(BaseMarketAdapter):
    """Generates clearly labeled SIMULATED ticks around a reference price."""

    provider_name = "simulated_replay"

    def __init__(self) -> None:
        self._state: Dict[str, float] = {
            "BBCA": 9850.0,
            "BBRI": 4650.0,
            "BMRI": 6350.0,
            "TLKM": 2850.0,
            "^JKSE": 7250.0,
        }

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        return ticker.strip().upper()

    def seed_price(self, ticker: str, price: float) -> None:
        """Seed initial reference price from latest historical close."""
        if price > 0:
            self._state[ticker.strip().upper()] = price

    async def fetch_historical_ohlcv(
        self,
        ticker: str,
        timeframe: str = "1d",
        period: str = "1y",
    ) -> List[OHLCVRecord]:
        return []

    async def fetch_latest_quote(self, ticker: str) -> Optional[QuoteTick]:
        clean = self.normalize_ticker(ticker)
        base = self._state.get(clean, 5000.0)
        # Small random walk step (-0.3% to +0.3%) rounded to IDX-like step
        delta_pct = random.uniform(-0.003, 0.003)
        new_price = round(max(base * (1.0 + delta_pct), 50.0), 2)
        self._state[clean] = new_price

        now = datetime.now(JKT_TZ)
        change = new_price - base
        change_pct = (change / base * 100.0) if base > 0 else 0.0

        return QuoteTick(
            ticker=clean,
            exchange_timestamp=now,
            received_at=now,
            latency_ms=1.0,
            last_price=new_price,
            prev_close=base,
            change=round(change, 2),
            change_pct=round(change_pct, 4),
            volume=random.randint(100, 25000) * 100,
            data_mode=DataMode.SIMULATED,
            provider_name=self.provider_name,
            is_stale=False,
        )
