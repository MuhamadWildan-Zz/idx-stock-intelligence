"""Base interfaces and schemas for market data provider adapters."""

from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class DataMode(str, Enum):
    """Explicit data timeliness/origin classification."""

    REALTIME = "REALTIME"
    DELAYED = "DELAYED"
    HISTORICAL = "HISTORICAL"
    SIMULATED = "SIMULATED"


class OHLCVRecord(BaseModel):
    """Normalized OHLCV candle record with exchange & received timestamps."""

    ticker: str
    timeframe: str
    timestamp: datetime
    received_at: datetime
    open: float = Field(..., gt=0)
    high: float = Field(..., gt=0)
    low: float = Field(..., gt=0)
    close: float = Field(..., gt=0)
    adj_close: Optional[float] = None
    volume: int = Field(default=0, ge=0)
    is_adjusted: bool = False
    data_mode: DataMode
    provider_name: str


class QuoteTick(BaseModel):
    """Normalized quote/tick message for WebSocket streaming."""

    ticker: str
    exchange_timestamp: datetime
    received_at: datetime
    latency_ms: float
    last_price: float
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    prev_close: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    volume: int = 0
    data_mode: DataMode
    provider_name: str
    is_stale: bool = False


class BaseMarketAdapter(ABC):
    """Abstract adapter interface so data providers can be swapped cleanly."""

    provider_name: str = "base"

    @abstractmethod
    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        """Convert internal ticker (e.g., BBCA) to provider-specific symbol."""

    @abstractmethod
    async def fetch_historical_ohlcv(
        self,
        ticker: str,
        timeframe: str = "1d",
        period: str = "1y",
    ) -> List[OHLCVRecord]:
        """Fetch historical OHLCV candles."""

    @abstractmethod
    async def fetch_latest_quote(self, ticker: str) -> Optional[QuoteTick]:
        """Fetch the latest available quote."""
