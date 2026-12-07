"""Macroeconomic sensitivity and sector-relationship engine (point-in-time safe)."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd

SECTOR_MACRO_DRIVERS: Dict[str, List[str]] = {
    "Financials": ["USD_IDR", "BI_RATE", "US_10Y", "VIX", "SP500"],
    "Energy": ["OIL_BRENT", "COAL", "USD_IDR", "SP500"],
    "Basic Materials": ["GOLD", "COPPER", "NICKEL", "USD_IDR"],
    "Consumer Non-Cyclicals": ["USD_IDR", "INFLATION_ID", "CPO"],
    "Industrials": ["USD_IDR", "OIL_BRENT", "GDP_GROWTH_ID"],
    "Technology": ["US_10Y", "VIX", "SP500"],
}


def compute_macro_sensitivity(
    stock_df: pd.DataFrame,
    macro_df: pd.DataFrame,
    sector: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute stock return correlation/beta to macro indicators using point-in-time published_at."""
    if stock_df.empty or len(stock_df) < 20 or macro_df.empty:
        return {
            "available": False,
            "sector_key_drivers": SECTOR_MACRO_DRIVERS.get(sector or "", ["USD_IDR", "VIX", "US_10Y"]),
            "sensitivities": [],
            "note": "Data historis saham atau makro belum mencukupi untuk menghitung sensitivitas.",
        }

    s_work = stock_df.copy()
    s_work["date"] = pd.to_datetime(s_work["timestamp"], utc=True).dt.tz_convert("Asia/Jakarta").dt.date
    s_work = s_work.sort_values("date").drop_duplicates("date")
    s_work["stock_ret"] = s_work["close"].astype(float).pct_change()
    s_work = s_work[["date", "stock_ret"]].dropna()

    m_work = macro_df.copy()
    m_work["pub_date"] = pd.to_datetime(m_work["published_at"], utc=True).dt.tz_convert("Asia/Jakarta").dt.date

    sensitivities: List[Dict[str, Any]] = []
    for code, grp in m_work.groupby("indicator_code"):
        g = grp.sort_values("pub_date").drop_duplicates("pub_date")
        g["macro_ret"] = g["value"].astype(float).pct_change()
        merged = pd.merge(s_work, g[["pub_date", "macro_ret", "value"]], left_on="date", right_on="pub_date", how="inner").dropna()
        if len(merged) < 15:
            continue

        x = merged["macro_ret"].to_numpy(dtype=float)
        y = merged["stock_ret"].to_numpy(dtype=float)
        std_x = float(np.std(x))
        std_y = float(np.std(y))
        if std_x <= 1e-10 or std_y <= 1e-10:
            continue

        corr = float(np.corrcoef(x, y)[0, 1])
        beta = float(np.cov(x, y, ddof=1)[0, 1] / np.var(x, ddof=1))
        latest_val = float(g["value"].iloc[-1])

        sensitivities.append(
            {
                "indicator": str(code),
                "latest_value": round(latest_val, 4),
                "correlation": round(corr, 4),
                "beta": round(beta, 4),
                "observations": int(len(merged)),
                "direction": "POSITIVE" if corr > 0.15 else "NEGATIVE" if corr < -0.15 else "NEUTRAL",
            }
        )

    sensitivities.sort(key=lambda item: abs(item["correlation"]), reverse=True)
    return {
        "available": len(sensitivities) > 0,
        "sector_key_drivers": SECTOR_MACRO_DRIVERS.get(sector or "", ["USD_IDR", "VIX", "US_10Y"]),
        "sensitivities": sensitivities,
    }
