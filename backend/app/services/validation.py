"""Data validation, deduplication, and stale feed detection."""

from datetime import datetime
from typing import List, Set, Tuple
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.data_providers.base import OHLCVRecord, QuoteTick

JKT_TZ = ZoneInfo("Asia/Jakarta")


class ValidationSummary(BaseModel):
    """Result summary after validating a batch of OHLCV records."""

    valid_records: List[OHLCVRecord]
    invalid_count: int = 0
    duplicate_count: int = 0


def validate_ohlcv_batch(records: List[OHLCVRecord]) -> ValidationSummary:
    """Validate OHLCV integrity and remove duplicate (ticker, timeframe, timestamp)."""
    seen: Set[Tuple[str, str, datetime]] = set()
    valid: List[OHLCVRecord] = []
    invalid_count = 0
    duplicate_count = 0

    for rec in records:
        key = (rec.ticker, rec.timeframe, rec.timestamp)
        if key in seen:
            duplicate_count += 1
            continue

        # OHLC sanity invariants
        if (
            rec.open <= 0
            or rec.high <= 0
            or rec.low <= 0
            or rec.close <= 0
            or rec.high < rec.low
            or rec.high < max(rec.open, rec.close)
            or rec.low > min(rec.open, rec.close)
            or rec.volume < 0
        ):
            invalid_count += 1
            continue

        seen.add(key)
        valid.append(rec)

    return ValidationSummary(
        valid_records=valid,
        invalid_count=invalid_count,
        duplicate_count=duplicate_count,
    )


def is_quote_stale(quote: QuoteTick, threshold_seconds: int = 60) -> bool:
    """Return True when quote age exceeds threshold_seconds."""
    now = datetime.now(JKT_TZ)
    exch_ts = quote.exchange_timestamp
    if exch_ts.tzinfo is None:
        exch_ts = exch_ts.replace(tzinfo=JKT_TZ)
    return (now - exch_ts).total_seconds() > threshold_seconds
