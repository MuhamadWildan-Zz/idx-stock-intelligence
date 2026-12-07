"""Price Action, Market Structure (HH/HL/LH/LL), Support/Resistance, and Candlestick Patterns."""

from typing import Any, Dict, List
import pandas as pd


def _detect_candlestick_patterns(df: pd.DataFrame) -> List[str]:
    """Detect classic candlestick patterns on the latest 2 bars."""
    if len(df) < 2:
        return []

    prev = df.iloc[-2]
    curr = df.iloc[-1]

    o1, h1, l1, c1 = float(prev["open"]), float(prev["high"]), float(prev["low"]), float(prev["close"])
    o2, h2, l2, c2 = float(curr["open"]), float(curr["high"]), float(curr["low"]), float(curr["close"])

    body2 = abs(c2 - o2)
    range2 = max(h2 - l2, 1e-9)
    upper_wick2 = h2 - max(o2, c2)
    lower_wick2 = min(o2, c2) - l2

    patterns: List[str] = []
    if body2 / range2 <= 0.12:
        patterns.append("DOJI")
    if lower_wick2 >= 2.0 * max(body2, 1e-9) and upper_wick2 <= 0.3 * range2 and body2 / range2 <= 0.35:
        patterns.append("HAMMER")
    if upper_wick2 >= 2.0 * max(body2, 1e-9) and lower_wick2 <= 0.3 * range2 and body2 / range2 <= 0.35:
        patterns.append("SHOOTING_STAR")
    if c1 < o1 and c2 > o2 and o2 <= c1 and c2 >= o1:
        patterns.append("BULLISH_ENGULFING")
    if c1 > o1 and c2 < o2 and o2 >= c1 and c2 <= o1:
        patterns.append("BEARISH_ENGULFING")

    return patterns


def analyze_price_action(df: pd.DataFrame, lookback: int = 20) -> Dict[str, Any]:
    """Analyze support/resistance, breakouts, gaps, swing structure, and candlesticks."""
    if df.empty or len(df) < max(lookback, 6):
        return {
            "support": None,
            "resistance": None,
            "breakout": False,
            "breakdown": False,
            "gap": None,
            "structure": "INSUFFICIENT_DATA",
            "patterns": [],
            "trend_reversal": None,
        }

    work = df.copy()
    prior = work.iloc[-(lookback + 1) : -1]
    curr = work.iloc[-1]
    prev = work.iloc[-2]

    support = float(prior["low"].min())
    resistance = float(prior["high"].max())
    curr_close = float(curr["close"])
    curr_open = float(curr["open"])
    prev_high = float(prev["high"])
    prev_low = float(prev["low"])
    prev_close = float(prev["close"])

    breakout = curr_close > resistance
    breakdown = curr_close < support

    # Gap detection relative to previous candle range or close
    gap = None
    if curr_open > prev_high * 1.005:
        gap = {"type": "GAP_UP", "pct": round((curr_open - prev_close) / prev_close * 100.0, 2)}
    elif curr_open < prev_low * 0.995:
        gap = {"type": "GAP_DOWN", "pct": round((curr_open - prev_close) / prev_close * 100.0, 2)}

    # Swing structure (compare recent half vs prior half of lookback window)
    half = max(lookback // 2, 3)
    seg1 = work.iloc[-(2 * half) : -half]
    seg2 = work.iloc[-half:]
    hh = float(seg2["high"].max()) > float(seg1["high"].max())
    hl = float(seg2["low"].min()) > float(seg1["low"].min())
    lh = float(seg2["high"].max()) < float(seg1["high"].max())
    ll = float(seg2["low"].min()) < float(seg1["low"].min())

    swing_tags: List[str] = []
    swing_tags.append("HH" if hh else "LH")
    swing_tags.append("HL" if hl else "LL")

    if hh and hl:
        structure = "UPTREND_HH_HL"
    elif lh and ll:
        structure = "DOWNTREND_LH_LL"
    else:
        structure = "CONSOLIDATION"

    patterns = _detect_candlestick_patterns(work)

    trend_reversal = None
    if structure == "DOWNTREND_LH_LL" and ("BULLISH_ENGULFING" in patterns or "HAMMER" in patterns or breakout):
        trend_reversal = "POTENTIAL_BULLISH_REVERSAL"
    elif structure == "UPTREND_HH_HL" and ("BEARISH_ENGULFING" in patterns or "SHOOTING_STAR" in patterns or breakdown):
        trend_reversal = "POTENTIAL_BEARISH_REVERSAL"

    return {
        "support": round(support, 2),
        "resistance": round(resistance, 2),
        "breakout": breakout,
        "breakdown": breakdown,
        "gap": gap,
        "structure": structure,
        "swing_tags": swing_tags,
        "patterns": patterns,
        "trend_reversal": trend_reversal,
    }
