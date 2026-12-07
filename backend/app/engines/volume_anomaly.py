"""Volume Anomaly Detection using Z-Score, rolling averages, and price-volume divergence."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd


def detect_volume_anomalies(
    df: pd.DataFrame,
    window: int = 20,
    z_threshold: float = 2.0,
) -> Dict[str, Any]:
    """Detect abnormal volume spikes, price-up-without-volume, and heavy sell-off volume."""
    if df.empty or len(df) < window + 2:
        return {
            "latest_z_score": None,
            "latest_rvol": None,
            "volume_acceleration": None,
            "current_flags": [],
            "recent_events": [],
        }

    work = df.copy()
    vol = work["volume"].astype(float)
    close = work["close"].astype(float)

    roll_mean = vol.rolling(window, min_periods=window).mean()
    roll_std = vol.rolling(window, min_periods=window).std(ddof=0).replace(0, np.nan)
    work["vol_z"] = (vol - roll_mean) / roll_std
    work["rvol"] = vol / roll_mean.replace(0, np.nan)
    work["ret_pct"] = close.pct_change() * 100.0
    # Volume acceleration: ratio of 3-bar mean volume to previous 10-bar mean volume
    vol_3 = vol.rolling(3, min_periods=3).mean()
    vol_10_prev = vol.shift(3).rolling(10, min_periods=5).mean().replace(0, np.nan)
    work["vol_accel"] = vol_3 / vol_10_prev

    recent_events: List[Dict[str, Any]] = []
    tail = work.tail(30)
    for _, row in tail.iterrows():
        z = row["vol_z"]
        ret = row["ret_pct"]
        rvol = row["rvol"]
        if pd.isna(z) or pd.isna(ret):
            continue

        ts_str = row["timestamp"].isoformat() if hasattr(row["timestamp"], "isoformat") else str(row["timestamp"])
        flags: List[str] = []
        if z >= z_threshold:
            flags.append("ABNORMAL_VOLUME_SPIKE")
        if ret >= 1.5 and rvol < 0.8:
            flags.append("PRICE_UP_LOW_VOLUME")
        if ret <= -1.5 and z >= 1.5:
            flags.append("HEAVY_SELL_VOLUME")

        if flags:
            recent_events.append(
                {
                    "timestamp": ts_str,
                    "close": round(float(row["close"]), 2),
                    "return_pct": round(float(ret), 2),
                    "volume": int(row["volume"]),
                    "vol_z_score": round(float(z), 2),
                    "rvol": round(float(rvol), 2) if pd.notna(rvol) else None,
                    "flags": flags,
                }
            )

    last = work.iloc[-1]
    latest_flags = recent_events[-1]["flags"] if recent_events and recent_events[-1]["timestamp"] == (
        last["timestamp"].isoformat() if hasattr(last["timestamp"], "isoformat") else str(last["timestamp"])
    ) else []

    return {
        "latest_z_score": round(float(last["vol_z"]), 2) if pd.notna(last["vol_z"]) else None,
        "latest_rvol": round(float(last["rvol"]), 2) if pd.notna(last["rvol"]) else None,
        "volume_acceleration": round(float(last["vol_accel"]), 2) if pd.notna(last["vol_accel"]) else None,
        "current_flags": latest_flags,
        "recent_events": recent_events[-10:],
    }
