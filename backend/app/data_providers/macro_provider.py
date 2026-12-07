"""Free Macroeconomic & Commodity data provider using Yahoo Finance."""

import asyncio
from datetime import datetime
import logging
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

logger = logging.getLogger("idx_intelligence.macro_provider")
JKT_TZ = ZoneInfo("Asia/Jakarta")

FREE_MACRO_SYMBOLS: Dict[str, str] = {
    "USD_IDR": "USDIDR=X",
    "OIL_BRENT": "BZ=F",
    "GOLD": "GC=F",
    "COPPER": "HG=F",
    "VIX": "^VIX",
    "US_10Y": "^TNX",
    "SP500": "^GSPC",
}


class FreeMacroProvider:
    """Fetches global macro, FX, and commodity series via yfinance."""

    def _download_one(self, symbol: str, period: str = "6mo"):
        import yfinance as yf

        return yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=False)

    async def fetch_macro_series(self, period: str = "6mo") -> List[Dict[str, Any]]:
        """Download daily close series for all configured free macro indicators."""
        records: List[Dict[str, Any]] = []
        now = datetime.now(JKT_TZ)

        for code, symbol in FREE_MACRO_SYMBOLS.items():
            try:
                df = await asyncio.to_thread(self._download_one, symbol, period)
                if df is None or df.empty:
                    continue
                for ts, row in df.iterrows():
                    val = float(row["Close"])
                    if val != val:  # NaN check
                        continue
                    dt = ts.to_pydatetime()
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=JKT_TZ)
                    else:
                        dt = dt.astimezone(JKT_TZ)
                    records.append(
                        {
                            "timestamp": dt,
                            "indicator_code": code,
                            "value": round(val, 6),
                            # Market-traded macro indicators are observable at market close timestamp
                            "published_at": dt,
                            "source": f"yfinance:{symbol}",
                            "data_mode": "DELAYED",
                        }
                    )
            except Exception as exc:
                logger.warning("Failed fetching macro %s (%s): %s", code, symbol, exc)

        if not records:
            logger.info("No macro records fetched at %s", now.isoformat())
        return records
