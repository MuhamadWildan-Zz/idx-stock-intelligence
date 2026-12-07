"""Free historical and delayed market data adapter using yfinance."""

import asyncio
from datetime import datetime
import logging
from typing import List, Optional
from zoneinfo import ZoneInfo

from app.data_providers.base import BaseMarketAdapter, DataMode, OHLCVRecord, QuoteTick

logger = logging.getLogger("idx_intelligence.yfinance")
JKT_TZ = ZoneInfo("Asia/Jakarta")

_TIMEFRAME_MAP = {
    "1m": "1m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "60m",
    "1d": "1d",
    "1w": "1wk",
    "1mo": "1mo",
}


class YFinanceAdapter(BaseMarketAdapter):
    """Adapter for Yahoo Finance (free; IDX data is DELAYED ~15-20m or EOD)."""

    provider_name = "yfinance"

    def normalize_ticker(self, ticker: str, exchange: str = "IDX") -> str:
        clean = ticker.strip().upper()
        if clean.startswith("^") or "." in clean:
            return clean
        if exchange.upper() == "IDX":
            return f"{clean}.JK"
        if exchange.upper() == "SGX":
            return f"{clean}.SI"
        return clean

    def _download_sync(self, yf_symbol: str, interval: str, period: str):
        import yfinance as yf

        ticker_obj = yf.Ticker(yf_symbol)
        # auto_adjust=False keeps raw Close and Adj Close separate
        df = ticker_obj.history(period=period, interval=interval, auto_adjust=False)
        return df

    async def fetch_historical_ohlcv(
        self,
        ticker: str,
        timeframe: str = "1d",
        period: str = "1y",
    ) -> List[OHLCVRecord]:
        interval = _TIMEFRAME_MAP.get(timeframe, "1d")
        yf_symbol = self.normalize_ticker(ticker)
        received_at = datetime.now(JKT_TZ)

        df = await asyncio.to_thread(self._download_sync, yf_symbol, interval, period)
        if df is None or df.empty:
            return []

        records: List[OHLCVRecord] = []
        for idx, row in df.iterrows():
            ts = idx.to_pydatetime()
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=JKT_TZ)
            else:
                ts = ts.astimezone(JKT_TZ)

            open_p = float(row["Open"])
            high_p = float(row["High"])
            low_p = float(row["Low"])
            close_p = float(row["Close"])
            adj_p = float(row["Adj Close"]) if "Adj Close" in row and row["Adj Close"] == row["Adj Close"] else None
            vol = int(row["Volume"]) if row["Volume"] == row["Volume"] else 0

            if open_p <= 0 or high_p <= 0 or low_p <= 0 or close_p <= 0:
                continue

            records.append(
                OHLCVRecord(
                    ticker=ticker.strip().upper(),
                    timeframe=timeframe,
                    timestamp=ts,
                    received_at=received_at,
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    adj_close=adj_p,
                    volume=max(vol, 0),
                    is_adjusted=False,
                    data_mode=DataMode.HISTORICAL,
                    provider_name=self.provider_name,
                )
            )
        return records

    async def fetch_latest_quote(self, ticker: str) -> Optional[QuoteTick]:
        yf_symbol = self.normalize_ticker(ticker)
        received_at = datetime.now(JKT_TZ)
        df = await asyncio.to_thread(self._download_sync, yf_symbol, "1d", "5d")
        if df is None or df.empty:
            return None

        last_row = df.iloc[-1]
        prev_close = float(df.iloc[-2]["Close"]) if len(df) >= 2 else float(last_row["Open"])
        last_price = float(last_row["Close"])
        change = last_price - prev_close
        change_pct = (change / prev_close * 100.0) if prev_close > 0 else 0.0

        exch_ts = df.index[-1].to_pydatetime()
        if exch_ts.tzinfo is None:
            exch_ts = exch_ts.replace(tzinfo=JKT_TZ)
        else:
            exch_ts = exch_ts.astimezone(JKT_TZ)

        latency_ms = max((received_at - exch_ts).total_seconds() * 1000.0, 0.0)
        return QuoteTick(
            ticker=ticker.strip().upper(),
            exchange_timestamp=exch_ts,
            received_at=received_at,
            latency_ms=round(latency_ms, 2),
            last_price=last_price,
            open_price=float(last_row["Open"]),
            high_price=float(last_row["High"]),
            low_price=float(last_row["Low"]),
            prev_close=prev_close,
            change=round(change, 4),
            change_pct=round(change_pct, 4),
            volume=int(last_row["Volume"]) if last_row["Volume"] == last_row["Volume"] else 0,
            data_mode=DataMode.DELAYED,
            provider_name=self.provider_name,
            is_stale=latency_ms > 60_000,
        )
