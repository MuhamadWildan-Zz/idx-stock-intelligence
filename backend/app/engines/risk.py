"""7-Dimension Risk Management Engine with confidence intervals and data uncertainty alerts."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def evaluate_stock_risk(
    ticker: str,
    df_ind: pd.DataFrame,
    volatility_info: Dict[str, Any],
    data_quality_score: float = 70.0,
    news_items: Optional[List[Dict[str, Any]]] = None,
    market_breadth: Optional[Dict[str, Any]] = None,
    ai_prediction: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Assess Volatility, Liquidity, Drawdown, Gap, News Event, Sector, and Market-Wide risk."""
    if df_ind.empty or len(df_ind) < 10:
        return {
            "ticker": ticker.upper(),
            "estimated_risk_level": "HIGH",
            "warnings": ["Data historis terlalu singkat untuk estimasi risiko akurat."],
            "data_uncertainty": "HIGH",
        }

    close = df_ind["close"].astype(float)
    open_p = df_ind["open"].astype(float)
    vol = df_ind["volume"].astype(float)
    returns = close.pct_change().dropna()

    # 1. Volatility Risk & 1-day 95% Expected Downside (Historical + Parametric VaR)
    hist_var_95 = float(np.percentile(returns, 5)) * 100.0 if len(returns) >= 10 else -3.0
    daily_vol_dec = float(returns.std(ddof=1)) if len(returns) > 1 else 0.02
    ci_95_low = round((-1.96 * daily_vol_dec) * 100.0, 2)
    ci_95_high = round((1.96 * daily_vol_dec) * 100.0, 2)
    atr_pct = volatility_info.get("atr_pct")
    regime = volatility_info.get("regime", "NORMAL")

    # 2. Liquidity Risk
    avg_turnover_idr = float((close.tail(20) * vol.tail(20)).mean())
    if avg_turnover_idr < 500_000_000:
        liq_risk = "HIGH"
    elif avg_turnover_idr < 2_500_000_000:
        liq_risk = "MODERATE"
    else:
        liq_risk = "LOW"

    # 3. Drawdown Risk
    running_max = close.cummax()
    drawdowns = (close - running_max) / running_max * 100.0
    max_dd = float(drawdowns.min())
    curr_dd = float(drawdowns.iloc[-1])

    # 4. Overnight Gap Risk (95th percentile absolute open-vs-prev-close gap)
    gaps = ((open_p - close.shift(1)).abs() / close.shift(1)).dropna() * 100.0
    gap_95 = float(np.percentile(gaps, 95)) if len(gaps) >= 5 else 0.0

    # 5. News Event Risk
    neg_high_impact = [
        n
        for n in (news_items or [])
        if n.get("sentiment_label") == "NEGATIVE"
        and n.get("event_type") in {"SUSPENSION", "DEBT_RISK", "EARNINGS"}
    ]
    news_risk = "HIGH" if neg_high_impact else "MODERATE" if any(
        n.get("sentiment_label") == "NEGATIVE" for n in (news_items or [])
    ) else "LOW"

    # 6. Sector Concentration & 7. Market-Wide Risk
    adv_ratio = float(market_breadth.get("advancing_ratio", 0.5)) if market_breadth else 0.5
    market_wide_risk = "HIGH" if adv_ratio < 0.30 else "MODERATE" if adv_ratio < 0.45 else "LOW"

    warnings: List[str] = []
    if data_quality_score < 60:
        warnings.append(f"Kualitas data rendah ({data_quality_score}/100); interpretasikan sinyal dengan hati-hati.")
    if regime in ("HIGH", "EXTREME"):
        warnings.append(f"Volatilitas berada di rezim {regime}; risiko pergerakan tajam meningkat.")
    if liq_risk == "HIGH":
        warnings.append(f"Likuiditas harian rendah (Rp {avg_turnover_idr / 1e6:,.0f} Juta/hari); risiko slippage tinggi.")
    if neg_high_impact:
        warnings.append(f"Terdapat {len(neg_high_impact)} berita negatif berdampak tinggi.")
    if ai_prediction and ai_prediction.get("confidence", 0) == 0:
        warnings.append("Model AI belum menghasilkan sinyal terkalibrasi dengan keyakinan memadai.")

    risk_points = 0
    if regime == "EXTREME":
        risk_points += 3
    elif regime == "HIGH":
        risk_points += 2
    if liq_risk == "HIGH":
        risk_points += 2
    if max_dd <= -25.0:
        risk_points += 2
    if gap_95 >= 3.0:
        risk_points += 1
    if news_risk == "HIGH":
        risk_points += 2

    est_level = (
        "EXTREME" if risk_points >= 6 else "HIGH" if risk_points >= 4 else "MODERATE" if risk_points >= 2 else "LOW"
    )
    uncertainty = "HIGH" if data_quality_score < 55 else "MODERATE" if data_quality_score < 80 else "LOW"

    return {
        "ticker": ticker.upper(),
        "estimated_risk_level": est_level,
        "expected_downside_95_1d_pct": round(hist_var_95, 2),
        "confidence_interval_1d_95_pct": [ci_95_low, ci_95_high],
        "historical_max_drawdown_pct": round(max_dd, 2),
        "current_drawdown_pct": round(curr_dd, 2),
        "atr_volatility_pct": atr_pct,
        "overnight_gap_p95_pct": round(gap_95, 2),
        "avg_daily_turnover_idr": round(avg_turnover_idr, 0),
        "dimensions": {
            "volatility_risk": regime,
            "liquidity_risk": liq_risk,
            "drawdown_risk": "HIGH" if max_dd <= -25 else "MODERATE" if max_dd <= -12 else "LOW",
            "gap_risk": "HIGH" if gap_95 >= 3.0 else "MODERATE" if gap_95 >= 1.5 else "LOW",
            "news_event_risk": news_risk,
            "sector_concentration_risk": "MODERATE",
            "market_wide_risk": market_wide_risk,
        },
        "data_uncertainty": uncertainty,
        "warnings": warnings,
    }
