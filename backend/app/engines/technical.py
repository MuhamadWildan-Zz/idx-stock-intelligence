"""Configurable Technical Analysis Engine (Trend, Momentum, Volatility, Volume)."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field


class TechnicalConfig(BaseModel):
    """Configurable parameters for technical indicators."""

    sma_short: int = Field(default=20, ge=2)
    sma_mid: int = Field(default=50, ge=5)
    sma_long: int = Field(default=200, ge=10)
    ema_fast: int = Field(default=12, ge=2)
    ema_slow: int = Field(default=26, ge=3)
    ema_trend: int = Field(default=50, ge=5)
    macd_signal: int = Field(default=9, ge=2)
    adx_period: int = Field(default=14, ge=2)
    psar_step: float = Field(default=0.02, gt=0, le=0.2)
    psar_max: float = Field(default=0.2, gt=0, le=0.5)
    rsi_period: int = Field(default=14, ge=2)
    stoch_k: int = Field(default=14, ge=2)
    stoch_d: int = Field(default=3, ge=2)
    roc_period: int = Field(default=10, ge=1)
    mom_period: int = Field(default=10, ge=1)
    willr_period: int = Field(default=14, ge=2)
    bb_period: int = Field(default=20, ge=2)
    bb_std: float = Field(default=2.0, gt=0)
    atr_period: int = Field(default=14, ge=2)
    hv_window: int = Field(default=20, ge=5)
    mfi_period: int = Field(default=14, ge=2)
    rvol_window: int = Field(default=20, ge=2)


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    return num / den.replace(0, np.nan)


def compute_parabolic_sar(
    high: pd.Series,
    low: pd.Series,
    step: float = 0.02,
    max_step: float = 0.2,
) -> pd.Series:
    """Compute Wilder's Parabolic SAR."""
    n = len(high)
    if n == 0:
        return pd.Series(dtype=float, index=high.index)
    h = high.to_numpy(dtype=float)
    l = low.to_numpy(dtype=float)
    sar = np.zeros(n, dtype=float)
    bull = True
    af = step
    ep = h[0]
    sar[0] = l[0]

    for i in range(1, n):
        prev_sar = sar[i - 1]
        if bull:
            curr_sar = prev_sar + af * (ep - prev_sar)
            curr_sar = min(curr_sar, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < curr_sar:
                bull = False
                curr_sar = ep
                ep = l[i]
                af = step
            else:
                if h[i] > ep:
                    ep = h[i]
                    af = min(af + step, max_step)
        else:
            curr_sar = prev_sar + af * (ep - prev_sar)
            curr_sar = max(curr_sar, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > curr_sar:
                bull = True
                curr_sar = ep
                ep = h[i]
                af = step
            else:
                if l[i] < ep:
                    ep = l[i]
                    af = min(af + step, max_step)
        sar[i] = curr_sar

    return pd.Series(sar, index=high.index)


def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.DataFrame:
    """Compute ADX, +DI, and -DI using Wilder smoothing."""
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=high.index)
    minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=high.index)

    alpha = 1.0 / period
    atr = tr.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
    plus_di = 100.0 * _safe_div(plus_dm.ewm(alpha=alpha, adjust=False, min_periods=period).mean(), atr)
    minus_di = 100.0 * _safe_div(minus_dm.ewm(alpha=alpha, adjust=False, min_periods=period).mean(), atr)
    dx = 100.0 * _safe_div((plus_di - minus_di).abs(), (plus_di + minus_di))
    adx = dx.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
    return pd.DataFrame({"adx": adx, "plus_di": plus_di, "minus_di": minus_di, "atr": atr})


def compute_technical_indicators(
    df: pd.DataFrame,
    config: Optional[TechnicalConfig] = None,
) -> pd.DataFrame:
    """Compute all required Trend, Momentum, Volatility, and Volume indicators on OHLCV DataFrame."""
    cfg = config or TechnicalConfig()
    out = df.copy()
    for col in ("open", "high", "low", "close", "volume"):
        out[col] = out[col].astype(float)

    close = out["close"]
    high = out["high"]
    low = out["low"]
    volume = out["volume"]

    # --- Trend Indicators ---
    out[f"sma_{cfg.sma_short}"] = close.rolling(cfg.sma_short, min_periods=cfg.sma_short).mean()
    out[f"sma_{cfg.sma_mid}"] = close.rolling(cfg.sma_mid, min_periods=cfg.sma_mid).mean()
    out[f"sma_{cfg.sma_long}"] = close.rolling(cfg.sma_long, min_periods=cfg.sma_long).mean()

    ema_fast = close.ewm(span=cfg.ema_fast, adjust=False, min_periods=cfg.ema_fast).mean()
    ema_slow = close.ewm(span=cfg.ema_slow, adjust=False, min_periods=cfg.ema_slow).mean()
    out[f"ema_{cfg.ema_fast}"] = ema_fast
    out[f"ema_{cfg.ema_slow}"] = ema_slow
    out[f"ema_{cfg.ema_trend}"] = close.ewm(span=cfg.ema_trend, adjust=False, min_periods=cfg.ema_trend).mean()

    macd_line = ema_fast - ema_slow
    macd_signal = macd_line.ewm(span=cfg.macd_signal, adjust=False, min_periods=cfg.macd_signal).mean()
    out["macd"] = macd_line
    out["macd_signal"] = macd_signal
    out["macd_hist"] = macd_line - macd_signal

    adx_df = compute_adx(high, low, close, period=cfg.adx_period)
    out["adx"] = adx_df["adx"]
    out["plus_di"] = adx_df["plus_di"]
    out["minus_di"] = adx_df["minus_di"]
    out["atr"] = adx_df["atr"]
    out["psar"] = compute_parabolic_sar(high, low, step=cfg.psar_step, max_step=cfg.psar_max)

    # --- Momentum Indicators ---
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / cfg.rsi_period, adjust=False, min_periods=cfg.rsi_period).mean()
    avg_loss = loss.ewm(alpha=1.0 / cfg.rsi_period, adjust=False, min_periods=cfg.rsi_period).mean()
    rs = _safe_div(avg_gain, avg_loss)
    out["rsi"] = np.where(avg_loss == 0, 100.0, 100.0 - (100.0 / (1.0 + rs)))

    lowest_low = low.rolling(cfg.stoch_k, min_periods=cfg.stoch_k).min()
    highest_high = high.rolling(cfg.stoch_k, min_periods=cfg.stoch_k).max()
    stoch_k = 100.0 * _safe_div(close - lowest_low, highest_high - lowest_low)
    out["stoch_k"] = stoch_k
    out["stoch_d"] = stoch_k.rolling(cfg.stoch_d, min_periods=cfg.stoch_d).mean()

    out["roc"] = 100.0 * _safe_div(close - close.shift(cfg.roc_period), close.shift(cfg.roc_period))
    out["momentum"] = close - close.shift(cfg.mom_period)

    willr_hh = high.rolling(cfg.willr_period, min_periods=cfg.willr_period).max()
    willr_ll = low.rolling(cfg.willr_period, min_periods=cfg.willr_period).min()
    out["williams_r"] = -100.0 * _safe_div(willr_hh - close, willr_hh - willr_ll)

    # --- Volatility Indicators ---
    bb_mid = close.rolling(cfg.bb_period, min_periods=cfg.bb_period).mean()
    bb_sd = close.rolling(cfg.bb_period, min_periods=cfg.bb_period).std(ddof=0)
    out["bb_middle"] = bb_mid
    out["bb_upper"] = bb_mid + cfg.bb_std * bb_sd
    out["bb_lower"] = bb_mid - cfg.bb_std * bb_sd
    out["bb_bandwidth"] = _safe_div(out["bb_upper"] - out["bb_lower"], bb_mid)

    log_ret = np.log(_safe_div(close, close.shift(1)))
    out["log_return"] = log_ret
    out["hist_volatility"] = log_ret.rolling(cfg.hv_window, min_periods=cfg.hv_window).std(ddof=1) * np.sqrt(252.0)
    out["realized_volatility"] = np.sqrt((log_ret ** 2).rolling(cfg.hv_window, min_periods=cfg.hv_window).sum() * (252.0 / cfg.hv_window))

    # --- Volume Indicators ---
    direction = np.sign(close.diff()).fillna(0.0)
    out["obv"] = (direction * volume).cumsum()

    typical_price = (high + low + close) / 3.0
    raw_money_flow = typical_price * volume
    tp_diff = typical_price.diff()
    pos_mf = pd.Series(np.where(tp_diff > 0, raw_money_flow, 0.0), index=out.index)
    neg_mf = pd.Series(np.where(tp_diff < 0, raw_money_flow, 0.0), index=out.index)
    pos_sum = pos_mf.rolling(cfg.mfi_period, min_periods=cfg.mfi_period).sum()
    neg_sum = neg_mf.rolling(cfg.mfi_period, min_periods=cfg.mfi_period).sum()
    mfr = _safe_div(pos_sum, neg_sum)
    out["mfi"] = np.where(neg_sum == 0, 100.0, 100.0 - (100.0 / (1.0 + mfr)))

    # Cumulative VWAP (for daily/intraday series window) and rolling 20-bar VWAP
    cum_pv = (typical_price * volume).cumsum()
    cum_vol = volume.cumsum()
    out["vwap"] = _safe_div(cum_pv, cum_vol)
    out["rolling_vwap_20"] = _safe_div(
        (typical_price * volume).rolling(20, min_periods=1).sum(),
        volume.rolling(20, min_periods=1).sum(),
    )

    clv = _safe_div((close - low) - (high - close), high - low).fillna(0.0)
    out["ad_line"] = (clv * volume).cumsum()

    vol_ma = volume.rolling(cfg.rvol_window, min_periods=cfg.rvol_window).mean()
    out["relative_volume"] = _safe_div(volume, vol_ma)
    return out


def summarize_technical_consensus(
    df_ind: pd.DataFrame,
    config: Optional[TechnicalConfig] = None,
) -> Dict[str, Any]:
    """Build multi-factor consensus (never relying on a single overbought/oversold indicator)."""
    cfg = config or TechnicalConfig()
    if df_ind.empty or len(df_ind) < 2:
        return {"signal": "NEUTRAL", "score": 50.0, "factors": [], "warnings": ["Insufficient data"]}

    last = df_ind.iloc[-1]
    close = float(last["close"])
    factors: List[str] = []
    warnings: List[str] = []
    points = 0.0
    max_points = 0.0

    # 1. Trend alignment (SMA & EMA & MACD)
    sma_s = last.get(f"sma_{cfg.sma_short}")
    sma_m = last.get(f"sma_{cfg.sma_mid}")
    if pd.notna(sma_s) and pd.notna(sma_m):
        max_points += 2.0
        if close > sma_s > sma_m:
            points += 2.0
            factors.append("Bullish MA alignment (Price > SMA20 > SMA50)")
        elif close < sma_s < sma_m:
            factors.append("Bearish MA alignment (Price < SMA20 < SMA50)")
        else:
            points += 1.0
            factors.append("Mixed MA alignment")

    macd_val = last.get("macd")
    macd_sig = last.get("macd_signal")
    if pd.notna(macd_val) and pd.notna(macd_sig):
        max_points += 1.5
        if macd_val > macd_sig:
            points += 1.5
            factors.append("MACD above signal line")
        else:
            factors.append("MACD below signal line")

    adx_val = last.get("adx")
    plus_di = last.get("plus_di")
    minus_di = last.get("minus_di")
    if pd.notna(adx_val) and pd.notna(plus_di) and pd.notna(minus_di):
        max_points += 1.5
        if adx_val >= 20 and plus_di > minus_di:
            points += 1.5
            factors.append(f"Strong bullish trend (ADX={adx_val:.1f}, +DI>-DI)")
        elif adx_val >= 20 and minus_di > plus_di:
            factors.append(f"Strong bearish trend (ADX={adx_val:.1f}, -DI>+DI)")
        else:
            points += 0.75
            factors.append(f"Weak/ranging trend (ADX={adx_val:.1f})")

    # 2. Multi-indicator Momentum (never isolated)
    rsi = last.get("rsi")
    mfi = last.get("mfi")
    if pd.notna(rsi) and pd.notna(mfi):
        max_points += 1.5
        if 45 <= rsi <= 70 and mfi >= 50:
            points += 1.5
            factors.append(f"Healthy bullish momentum with money flow (RSI={rsi:.1f}, MFI={mfi:.1f})")
        elif rsi > 75 and mfi > 75:
            points += 0.75
            warnings.append("RSI & MFI overbought simultaneously; watch for exhaustion")
        elif rsi < 30 and mfi < 30:
            points += 0.5
            warnings.append("RSI & MFI oversold; wait for trend/volume confirmation")
        else:
            points += 0.75

    # 3. Volume confirmation
    rvol = last.get("relative_volume")
    if pd.notna(rvol):
        max_points += 1.0
        if rvol >= 1.2:
            points += 1.0
            factors.append(f"Volume confirmation active (RVOL={rvol:.2f}x)")
        elif rvol < 0.7:
            points += 0.25
            warnings.append(f"Low relative volume (RVOL={rvol:.2f}x)")
        else:
            points += 0.5

    score = round((points / max_points) * 100.0, 2) if max_points > 0 else 50.0
    if score >= 65.0:
        signal = "BULLISH"
    elif score <= 35.0:
        signal = "BEARISH"
    else:
        signal = "NEUTRAL"

    return {
        "signal": signal,
        "score": score,
        "factors": factors,
        "warnings": warnings,
    }
