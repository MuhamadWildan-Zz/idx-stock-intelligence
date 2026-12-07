"""Relative Strength Analysis against IHSG (^JKSE), sector peers, and self-history."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def _period_return_pct(close: pd.Series, bars: int) -> Optional[float]:
    if len(close) <= bars:
        return None
    start = float(close.iloc[-(bars + 1)])
    end = float(close.iloc[-1])
    if start <= 0:
        return None
    return round((end - start) / start * 100.0, 2)


def compute_relative_strength(
    stock_df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
    peer_returns_20d: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compare stock momentum vs benchmark (^JKSE), sector peers, and own historical percentile."""
    if stock_df.empty or len(stock_df) < 6:
        return {
            "stock_returns": {},
            "benchmark_returns": {},
            "excess_return_vs_ihsg": {},
            "relative_strength_ratio": None,
            "sector_peer_rank": None,
            "historical_return_percentile_20d": None,
            "driver_assessment": "INSUFFICIENT_DATA",
        }

    s_close = stock_df["close"].astype(float)
    stock_ret = {
        "5d": _period_return_pct(s_close, 5),
        "20d": _period_return_pct(s_close, 20),
        "60d": _period_return_pct(s_close, 60),
    }

    # Historical self-percentile of 20d rolling return
    roll_20d = s_close.pct_change(20).dropna() * 100.0
    hist_pct = None
    if len(roll_20d) >= 10 and stock_ret["20d"] is not None:
        hist_pct = round(float((roll_20d <= stock_ret["20d"]).mean() * 100.0), 1)

    bench_ret: Dict[str, Optional[float]] = {}
    excess_ret: Dict[str, Optional[float]] = {}
    rs_ratio = None

    if benchmark_df is not None and len(benchmark_df) >= 6:
        b_close = benchmark_df["close"].astype(float)
        bench_ret = {
            "5d": _period_return_pct(b_close, 5),
            "20d": _period_return_pct(b_close, 20),
            "60d": _period_return_pct(b_close, 60),
        }
        for k in ("5d", "20d", "60d"):
            if stock_ret[k] is not None and bench_ret[k] is not None:
                excess_ret[k] = round(stock_ret[k] - bench_ret[k], 2)

        # Normalized RS ratio over 20d
        if len(s_close) > 20 and len(b_close) > 20:
            s_norm = s_close.iloc[-1] / s_close.iloc[-21]
            b_norm = b_close.iloc[-1] / b_close.iloc[-21]
            if b_norm > 0:
                rs_ratio = round(float(s_norm / b_norm), 4)

    # Sector peer comparison (if peers provided)
    peer_rank = None
    if peer_returns_20d and stock_ret["20d"] is not None:
        valid_peers = [p for p in peer_returns_20d if p.get("return_20d") is not None]
        if valid_peers:
            peer_vals = [float(p["return_20d"]) for p in valid_peers]
            sector_avg = float(np.mean(peer_vals))
            beating = sum(1 for v in peer_vals if stock_ret["20d"] > v)
            peer_rank = {
                "peers_count": len(valid_peers),
                "sector_avg_20d_pct": round(sector_avg, 2),
                "excess_vs_sector_20d_pct": round(stock_ret["20d"] - sector_avg, 2),
                "outperforms_peers_pct": round(beating / len(valid_peers) * 100.0, 1),
            }

    # Distinguish idiosyncratic momentum vs market-driven beta
    ex_20 = excess_ret.get("20d")
    s_20 = stock_ret.get("20d")
    if s_20 is None or ex_20 is None:
        assessment = "BENCHMARK_UNAVAILABLE"
    elif s_20 > 0 and ex_20 >= 3.0:
        assessment = "OUTPERFORMING_IDIOSYNCRATIC_MOMENTUM"
    elif s_20 > 0 and ex_20 > -2.0:
        assessment = "FOLLOWING_MARKET_BETA"
    elif s_20 < 0 and ex_20 <= -3.0:
        assessment = "UNDERPERFORMING_WEAKNESS"
    else:
        assessment = "NEUTRAL_RELATIVE_STRENGTH"

    return {
        "stock_returns": stock_ret,
        "benchmark_returns": bench_ret,
        "excess_return_vs_ihsg": excess_ret,
        "relative_strength_ratio": rs_ratio,
        "sector_peer_rank": peer_rank,
        "historical_return_percentile_20d": hist_pct,
        "driver_assessment": assessment,
    }
