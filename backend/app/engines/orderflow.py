"""Capability-aware Order Flow & Market Microstructure Engine."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class OrderBookLevel(BaseModel):
    """Single price level in an order book."""

    price: float = Field(..., gt=0)
    volume: int = Field(..., ge=0)


class OrderBookInput(BaseModel):
    """Order book snapshot + optional trade tick summary for microstructure calculation."""

    ticker: str
    bids: List[OrderBookLevel] = Field(default_factory=list)
    asks: List[OrderBookLevel] = Field(default_factory=list)
    buyer_initiated_volume: int = Field(default=0, ge=0)
    seller_initiated_volume: int = Field(default=0, ge=0)
    trade_count: int = Field(default=0, ge=0)
    window_seconds: int = Field(default=60, ge=1)


def compute_order_flow_metrics(
    snapshot: Optional[OrderBookInput],
    prev_snapshot: Optional[OrderBookInput] = None,
) -> Dict[str, Any]:
    """Compute spread, OBI, microprice, OFI, volume delta, and trade intensity.

    Does NOT fabricate order book or broker/institutional identity when L2 feed is absent.
    """
    if snapshot is None or not snapshot.bids or not snapshot.asks:
        return {
            "available": False,
            "reason": (
                "Level 2 Order Book feed tidak tersedia pada sumber data gratis (yfinance). "
                "Sambungkan adapter redistributor resmi BEI atau API broker berlisensi untuk mengaktifkan metrik live."
            ),
            "metrics": None,
        }

    best_bid = max(snapshot.bids, key=lambda x: x.price)
    best_ask = min(snapshot.asks, key=lambda x: x.price)
    mid_price = (best_bid.price + best_ask.price) / 2.0
    spread = best_ask.price - best_bid.price
    spread_bps = (spread / mid_price * 10_000.0) if mid_price > 0 else 0.0

    total_bid_vol = sum(b.volume for b in snapshot.bids)
    total_ask_vol = sum(a.volume for a in snapshot.asks)
    denom = total_bid_vol + total_ask_vol
    obi = ((total_bid_vol - total_ask_vol) / denom) if denom > 0 else 0.0

    # Microprice (top-of-book volume-weighted mid)
    top_denom = best_bid.volume + best_ask.volume
    microprice = (
        (best_bid.price * best_ask.volume + best_ask.price * best_bid.volume) / top_denom
        if top_denom > 0
        else mid_price
    )

    # Order Flow Imbalance (Cont, Kukanov, Stoikov 2014) if previous snapshot exists
    ofi = None
    if prev_snapshot and prev_snapshot.bids and prev_snapshot.asks:
        p_bid = max(prev_snapshot.bids, key=lambda x: x.price)
        p_ask = min(prev_snapshot.asks, key=lambda x: x.price)

        if best_bid.price > p_bid.price:
            bid_flow = best_bid.volume
        elif best_bid.price == p_bid.price:
            bid_flow = best_bid.volume - p_bid.volume
        else:
            bid_flow = -p_bid.volume

        if best_ask.price < p_ask.price:
            ask_flow = best_ask.volume
        elif best_ask.price == p_ask.price:
            ask_flow = best_ask.volume - p_ask.volume
        else:
            ask_flow = -p_ask.volume

        ofi = int(bid_flow - ask_flow)

    volume_delta = snapshot.buyer_initiated_volume - snapshot.seller_initiated_volume
    trade_intensity = round(snapshot.trade_count / snapshot.window_seconds, 4)

    if obi > 0.2 or volume_delta > 0:
        pressure = "BUY_PRESSURE"
    elif obi < -0.2 or volume_delta < 0:
        pressure = "SELL_PRESSURE"
    else:
        pressure = "BALANCED"

    return {
        "available": True,
        "ticker": snapshot.ticker.upper(),
        "metrics": {
            "best_bid": best_bid.price,
            "best_ask": best_ask.price,
            "mid_price": round(mid_price, 4),
            "microprice": round(microprice, 4),
            "spread": round(spread, 4),
            "spread_bps": round(spread_bps, 2),
            "total_bid_volume": total_bid_vol,
            "total_ask_volume": total_ask_vol,
            "order_book_imbalance": round(obi, 4),
            "order_flow_imbalance": ofi,
            "volume_delta": volume_delta,
            "trade_intensity_per_sec": trade_intensity,
            "pressure_label": pressure,
        },
    }
