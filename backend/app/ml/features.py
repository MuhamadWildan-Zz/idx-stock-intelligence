"""Point-in-Time Feature Engineering with strict anti-data-leakage alignment."""

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.engines.technical import TechnicalConfig, compute_technical_indicators

# Horizon mapping to forward trading bars when using daily or intraday candles
HORIZON_TO_BARS_1D: Dict[str, int] = {
    "1d": 1,
    "5d": 5,
}

HORIZON_TO_BARS_INTRADAY: Dict[str, Dict[str, int]] = {
    "1m": {"5m": 5, "15m": 15, "30m": 30, "1h": 60, "1d": 330},
    "5m": {"5m": 1, "15m": 3, "30m": 6, "1h": 12, "1d": 66},
    "15m": {"15m": 1, "30m": 2, "1h": 4, "1d": 22},
    "1h": {"1h": 1, "1d": 6},
}

FEATURE_COLUMNS: List[str] = [
    "ret_1",
    "ret_5",
    "ret_10",
    "ret_20",
    "sma_ratio_20",
    "sma_ratio_50",
    "ema_crossover",
    "macd_hist_norm",
    "rsi_14",
    "stoch_k",
    "adx_14",
    "bb_pos",
    "atr_pct",
    "hist_vol_20",
    "relative_volume",
    "volume_z_20",
    "volume_accel",
    "market_excess_ret_5",
    "market_regime_vol",
    "macro_usd_idr_ret_5",
    "macro_vix_level",
    "fundamental_roe",
    "fundamental_der",
    "news_sentiment_7d",
    "news_count_7d",
]


def _normalize_ts_series(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True)


def build_point_in_time_features(
    stock_df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
    fundamentals_df: Optional[pd.DataFrame] = None,
    macro_df: Optional[pd.DataFrame] = None,
    news_df: Optional[pd.DataFrame] = None,
    timeframe: str = "1d",
) -> pd.DataFrame:
    """Build combined feature matrix strictly using information available at timestamp t.

    All external tables (fundamentals, macro, news) are joined via backward merge_asof
    on published_at <= timestamp to eliminate future data leakage.
    """
    if stock_df.empty:
        return pd.DataFrame()

    df = stock_df.sort_values("timestamp").drop_duplicates("timestamp").copy()
    df["ts_utc"] = _normalize_ts_series(df["timestamp"])

    cfg = TechnicalConfig()
    ind = compute_technical_indicators(df, config=cfg)

    close = ind["close"].astype(float)
    vol = ind["volume"].astype(float)

    ind["ret_1"] = close.pct_change(1)
    ind["ret_5"] = close.pct_change(5)
    ind["ret_10"] = close.pct_change(10)
    ind["ret_20"] = close.pct_change(20)

    ind["sma_ratio_20"] = (close / ind["sma_20"].replace(0, np.nan)) - 1.0
    ind["sma_ratio_50"] = (close / ind["sma_50"].replace(0, np.nan)) - 1.0
    ind["ema_crossover"] = (ind["ema_12"] - ind["ema_26"]) / close.replace(0, np.nan)
    ind["macd_hist_norm"] = ind["macd_hist"] / close.replace(0, np.nan)
    ind["rsi_14"] = ind["rsi"] / 100.0
    ind["stoch_k"] = ind["stoch_k"] / 100.0
    ind["adx_14"] = ind["adx"] / 100.0

    bb_span = (ind["bb_upper"] - ind["bb_lower"]).replace(0, np.nan)
    ind["bb_pos"] = (close - ind["bb_lower"]) / bb_span
    ind["atr_pct"] = ind["atr"] / close.replace(0, np.nan)
    ind["hist_vol_20"] = ind["hist_volatility"]

    vol_mean = vol.rolling(20, min_periods=10).mean()
    vol_std = vol.rolling(20, min_periods=10).std(ddof=0).replace(0, np.nan)
    ind["volume_z_20"] = (vol - vol_mean) / vol_std
    vol_3 = vol.rolling(3, min_periods=3).mean()
    vol_10_prev = vol.shift(3).rolling(10, min_periods=5).mean().replace(0, np.nan)
    ind["volume_accel"] = (vol_3 / vol_10_prev) - 1.0

    # Benchmark / Market Regime features (backward asof <= ts_utc)
    if benchmark_df is not None and not benchmark_df.empty:
        b = benchmark_df.sort_values("timestamp").drop_duplicates("timestamp").copy()
        b["ts_utc"] = _normalize_ts_series(b["timestamp"])
        b["bench_ret_5"] = b["close"].astype(float).pct_change(5)
        b["bench_log_ret"] = np.log(b["close"].astype(float) / b["close"].astype(float).shift(1))
        b["market_regime_vol"] = b["bench_log_ret"].rolling(20, min_periods=10).std() * np.sqrt(252.0)
        merged_b = pd.merge_asof(
            ind[["ts_utc"]].sort_values("ts_utc"),
            b[["ts_utc", "bench_ret_5", "market_regime_vol"]].sort_values("ts_utc"),
            on="ts_utc",
            direction="backward",
        )
        ind["market_excess_ret_5"] = ind["ret_5"].to_numpy() - merged_b["bench_ret_5"].to_numpy()
        ind["market_regime_vol"] = merged_b["market_regime_vol"].to_numpy()
    else:
        ind["market_excess_ret_5"] = 0.0
        ind["market_regime_vol"] = ind["hist_vol_20"]

    # Macro features strictly using published_at <= ts_utc
    ind["macro_usd_idr_ret_5"] = 0.0
    ind["macro_vix_level"] = 0.0
    if macro_df is not None and not macro_df.empty:
        m = macro_df.copy()
        m["pub_utc"] = _normalize_ts_series(m["published_at"])
        usd = m[m["indicator_code"] == "USD_IDR"].sort_values("pub_utc").drop_duplicates("pub_utc")
        if not usd.empty:
            usd["usd_ret_5"] = usd["value"].astype(float).pct_change(5)
            m_usd = pd.merge_asof(
                ind[["ts_utc"]].sort_values("ts_utc"),
                usd[["pub_utc", "usd_ret_5"]].sort_values("pub_utc"),
                left_on="ts_utc",
                right_on="pub_utc",
                direction="backward",
            )
            ind["macro_usd_idr_ret_5"] = m_usd["usd_ret_5"].fillna(0.0).to_numpy()

        vix = m[m["indicator_code"] == "VIX"].sort_values("pub_utc").drop_duplicates("pub_utc")
        if not vix.empty:
            m_vix = pd.merge_asof(
                ind[["ts_utc"]].sort_values("ts_utc"),
                vix[["pub_utc", "value"]].sort_values("pub_utc"),
                left_on="ts_utc",
                right_on="pub_utc",
                direction="backward",
            )
            ind["macro_vix_level"] = (m_vix["value"].fillna(20.0) / 100.0).to_numpy()

    # Fundamental features strictly using published_at <= ts_utc
    ind["fundamental_roe"] = 0.0
    ind["fundamental_der"] = 0.0
    if fundamentals_df is not None and not fundamentals_df.empty:
        f = fundamentals_df.copy()
        f["pub_utc"] = _normalize_ts_series(f["published_at"])
        f = f.sort_values("pub_utc").drop_duplicates("pub_utc")
        m_f = pd.merge_asof(
            ind[["ts_utc"]].sort_values("ts_utc"),
            f[["pub_utc", "roe", "der"]].sort_values("pub_utc"),
            left_on="ts_utc",
            right_on="pub_utc",
            direction="backward",
        )
        ind["fundamental_roe"] = m_f["roe"].astype(float).fillna(0.0).to_numpy()
        ind["fundamental_der"] = m_f["der"].astype(float).fillna(0.0).to_numpy()

    # News Sentiment features strictly inside [t - 7d, t] using published_at <= ts_utc
    ind["news_sentiment_7d"] = 0.0
    ind["news_count_7d"] = 0.0
    if news_df is not None and not news_df.empty:
        n = news_df.copy()
        n["pub_utc"] = _normalize_ts_series(n["published_at"])
        n = n.sort_values("pub_utc")
        sent_vals = []
        cnt_vals = []
        pub_arr = n["pub_utc"].to_numpy()
        score_arr = n["sentiment_score"].astype(float).to_numpy()
        for t in ind["ts_utc"]:
            t_np = np.datetime64(t.tz_convert("UTC").tz_localize(None))
            t_start = t_np - np.timedelta64(7, "D")
            pub_naive = pd.to_datetime(pub_arr).tz_localize(None).to_numpy()
            mask = (pub_naive <= t_np) & (pub_naive >= t_start)
            if mask.any():
                sent_vals.append(float(np.mean(score_arr[mask])))
                cnt_vals.append(float(np.sum(mask)))
            else:
                sent_vals.append(0.0)
                cnt_vals.append(0.0)
        ind["news_sentiment_7d"] = sent_vals
        ind["news_count_7d"] = cnt_vals

    ind["timeframe"] = timeframe
    return ind


def create_supervised_targets(
    feat_df: pd.DataFrame,
    horizon_bars: int = 1,
    tx_cost_roundtrip: float = 0.004,
) -> Tuple[pd.DataFrame, pd.Series, pd.Series, pd.Series]:
    """Create volatility- & transaction-cost-aware 3-class labels (0=BEARISH, 1=NEUTRAL, 2=BULLISH).

    Returns (features_X, class_y, forward_return, dynamic_threshold).
    Rows without future horizon bars are dropped ONLY for training/evaluation.
    """
    work = feat_df.copy()
    close = work["close"].astype(float)
    fwd_ret = (close.shift(-horizon_bars) - close) / close

    # Dynamic neutrality band: transaction cost + fraction of daily realized volatility * sqrt(h)
    daily_vol = work["hist_vol_20"].fillna(0.20) / np.sqrt(252.0)
    dyn_thresh = np.maximum(0.005, tx_cost_roundtrip + 0.35 * daily_vol * np.sqrt(horizon_bars))

    y_cls = pd.Series(1, index=work.index, dtype=int)  # 1 = NEUTRAL
    y_cls = y_cls.mask(fwd_ret >= dyn_thresh, 2)       # 2 = BULLISH
    y_cls = y_cls.mask(fwd_ret <= -dyn_thresh, 0)      # 0 = BEARISH

    valid_mask = fwd_ret.notna()
    for col in FEATURE_COLUMNS:
        if col not in work.columns:
            work[col] = 0.0

    X = work.loc[valid_mask, FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan)
    y = y_cls.loc[valid_mask]
    r = fwd_ret.loc[valid_mask]
    th = dyn_thresh.loc[valid_mask]
    return X, y, r, th
