"""Comprehensive 10-category Stock Scoring System avoiding correlated double counting."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def _clip_score(val: float) -> float:
    return round(float(max(0.0, min(100.0, val))), 2)


def compute_comprehensive_score(
    ticker: str,
    df_ind: pd.DataFrame,
    volatility_info: Dict[str, Any],
    volume_anom: Dict[str, Any],
    rs_info: Dict[str, Any],
    fundamental_info: Optional[Dict[str, Any]] = None,
    news_items: Optional[List[Dict[str, Any]]] = None,
    market_breadth: Optional[Dict[str, Any]] = None,
    prediction_info: Optional[Dict[str, Any]] = None,
    orderflow_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute 10 orthogonal category scores, calibrated total score, and top factor explanations."""
    if df_ind.empty or len(df_ind) < 20:
        return {
            "ticker": ticker.upper(),
            "total_score": 50.0,
            "confidence_level": 0.0,
            "bullish_probability": 0.3333,
            "bearish_probability": 0.3333,
            "risk_classification": "HIGH",
            "data_quality_score": 15.0,
            "category_scores": {},
            "explanations": ["Data historis tidak memadai (< 20 bar) untuk penilaian penuh."],
        }

    last = df_ind.iloc[-1]
    close = float(last["close"])
    explanations: List[Dict[str, Any]] = []

    # 1. Technical Score (Trend structure ONLY: SMA20/50, MACD, ADX+DI/-DI, PSAR)
    tech_pts = 50.0
    sma20 = last.get("sma_20")
    sma50 = last.get("sma_50")
    if pd.notna(sma20) and pd.notna(sma50):
        if close > sma20 > sma50:
            tech_pts += 22.0
        elif close < sma20 < sma50:
            tech_pts -= 22.0
    macd_h = last.get("macd_hist")
    if pd.notna(macd_h):
        tech_pts += 12.0 if macd_h > 0 else -12.0
    adx = last.get("adx")
    p_di = last.get("plus_di")
    m_di = last.get("minus_di")
    if pd.notna(adx) and pd.notna(p_di) and pd.notna(m_di) and adx >= 20:
        tech_pts += 14.0 if p_di > m_di else -14.0
    technical_score = _clip_score(tech_pts)

    # 2. Momentum Score (Orthogonal: RSI zone, ROC 10d, RS excess vs IHSG — no MA overlap)
    mom_pts = 50.0
    rsi = last.get("rsi")
    if pd.notna(rsi):
        if 52 <= rsi <= 72:
            mom_pts += 16.0
        elif rsi > 78:
            mom_pts += 4.0  # Overheated penalty
        elif 28 <= rsi < 45:
            mom_pts -= 14.0
        elif rsi < 28:
            mom_pts -= 18.0
    roc = last.get("roc")
    if pd.notna(roc):
        mom_pts += float(np.clip(roc * 2.0, -18.0, 18.0))
    ex_20 = rs_info.get("excess_return_vs_ihsg", {}).get("20d")
    if ex_20 is not None:
        mom_pts += float(np.clip(ex_20 * 1.5, -16.0, 16.0))
    momentum_score = _clip_score(mom_pts)

    # 3. Volume Score (RVOL, Z-score, OBV 10d slope — no price trend overlap)
    vol_pts = 50.0
    rvol = volume_anom.get("latest_rvol")
    if rvol is not None:
        vol_pts += float(np.clip((rvol - 1.0) * 20.0, -15.0, 22.0))
    obv = df_ind["obv"].dropna()
    if len(obv) >= 11:
        obv_up = float(obv.iloc[-1]) > float(obv.iloc[-11])
        vol_pts += 14.0 if obv_up else -12.0
    flags = set(volume_anom.get("current_flags", []))
    if "PRICE_UP_LOW_VOLUME" in flags:
        vol_pts -= 12.0
    if "HEAVY_SELL_VOLUME" in flags:
        vol_pts -= 18.0
    volume_score = _clip_score(vol_pts)

    # 4. Liquidity Score (20d average daily IDR turnover + active bar ratio)
    tail20 = df_ind.tail(20)
    turnover_20d = float((tail20["close"].astype(float) * tail20["volume"].astype(float)).mean())
    active_ratio = float((tail20["volume"] > 0).mean())
    if turnover_20d >= 50_000_000_000:      # >= Rp 50 Miliar/hari
        liq_pts = 95.0
    elif turnover_20d >= 10_000_000_000:    # >= Rp 10 Miliar/hari
        liq_pts = 82.0
    elif turnover_20d >= 1_000_000_000:     # >= Rp 1 Miliar/hari
        liq_pts = 65.0
    elif turnover_20d >= 200_000_000:       # >= Rp 200 Juta/hari
        liq_pts = 40.0
    else:
        liq_pts = 15.0
    liquidity_score = _clip_score(liq_pts * active_ratio)

    # 5. Order Flow Score (only active when L2 feed is available)
    orderflow_score: Optional[float] = None
    if orderflow_info and orderflow_info.get("available") and orderflow_info.get("metrics"):
        obi = float(orderflow_info["metrics"].get("order_book_imbalance", 0.0))
        orderflow_score = _clip_score(50.0 + obi * 45.0)

    # 6. Fundamental Score
    has_fund = bool(fundamental_info and fundamental_info.get("available"))
    fundamental_score = _clip_score(float(fundamental_info["fundamental_score"])) if has_fund else 50.0

    # 7. Sentiment Score (excluding viral reposts from full weight to avoid double counting)
    has_news = bool(news_items)
    if news_items:
        weighted_sum = 0.0
        weight_tot = 0.0
        for item in news_items:
            w = float(item.get("confidence", 0.5)) * (0.25 if item.get("is_viral_repost") else 1.0)
            weighted_sum += float(item.get("sentiment_score", 0.0)) * w
            weight_tot += w
        avg_sent = (weighted_sum / weight_tot) if weight_tot > 0 else 0.0
        sentiment_score = _clip_score(50.0 + avg_sent * 45.0)
    else:
        sentiment_score = 50.0

    # 8. Market Condition Score (IHSG & Breadth)
    if market_breadth and market_breadth.get("available"):
        adv_ratio = float(market_breadth.get("advancing_ratio", 0.5))
        ihsg_above = bool(market_breadth.get("ihsg_above_sma20", True))
        market_condition_score = _clip_score(35.0 + adv_ratio * 45.0 + (15.0 if ihsg_above else -10.0))
    else:
        market_condition_score = 55.0

    # 9. Volatility Risk Score (higher = calmer / lower risk)
    regime = volatility_info.get("regime", "NORMAL")
    regime_map = {"LOW": 88.0, "NORMAL": 74.0, "HIGH": 42.0, "EXTREME": 15.0}
    volatility_risk_score = regime_map.get(regime, 60.0)

    # 10. AI Prediction Score
    has_ai = bool(prediction_info and prediction_info.get("confidence", 0) > 0)
    if has_ai:
        p_bull = float(prediction_info["prob_bullish"])
        p_bear = float(prediction_info["prob_bearish"])
        ai_conf = float(prediction_info["confidence"])
        ai_prediction_score = _clip_score(50.0 + (p_bull - p_bear) * 60.0 * max(0.35, ai_conf))
        bull_prob = p_bull
        bear_prob = p_bear
    else:
        ai_prediction_score = 50.0
        bull_prob = round(float(np.clip(0.33 + (technical_score - 50) * 0.003, 0.15, 0.70)), 4)
        bear_prob = round(float(np.clip(0.33 + (50 - technical_score) * 0.003, 0.15, 0.70)), 4)

    # Calibrated dynamic weights across available components
    raw_weights: Dict[str, float] = {
        "technical_score": 0.18,
        "momentum_score": 0.14,
        "volume_score": 0.10,
        "liquidity_score": 0.08,
        "fundamental_score": 0.14 if has_fund else 0.04,
        "sentiment_score": 0.08 if has_news else 0.02,
        "market_condition_score": 0.08,
        "volatility_risk_score": 0.08,
        "ai_prediction_score": 0.16 if has_ai else 0.04,
    }
    if orderflow_score is not None:
        raw_weights["orderflow_score"] = 0.08

    scores_map: Dict[str, float] = {
        "technical_score": technical_score,
        "momentum_score": momentum_score,
        "volume_score": volume_score,
        "liquidity_score": liquidity_score,
        "fundamental_score": fundamental_score,
        "sentiment_score": sentiment_score,
        "market_condition_score": market_condition_score,
        "volatility_risk_score": volatility_risk_score,
        "ai_prediction_score": ai_prediction_score,
    }
    if orderflow_score is not None:
        scores_map["orderflow_score"] = orderflow_score

    w_sum = sum(raw_weights.values())
    norm_weights = {k: round(v / w_sum, 4) for k, v in raw_weights.items()}
    total_score = _clip_score(sum(scores_map[k] * norm_weights[k] for k in norm_weights))

    # Factor explanations ranked by contribution deviation from 50
    for k, sc in scores_map.items():
        contrib = (sc - 50.0) * norm_weights[k]
        explanations.append(
            {
                "factor": k,
                "score": sc,
                "weight": norm_weights[k],
                "impact_on_total": round(contrib, 2),
            }
        )
    explanations.sort(key=lambda x: abs(x["impact_on_total"]), reverse=True)

    # Data quality score based on coverage and history length
    dq = 40.0
    if len(df_ind) >= 120:
        dq += 25.0
    elif len(df_ind) >= 60:
        dq += 15.0
    if has_fund:
        dq += 12.0
    if has_news:
        dq += 8.0
    if has_ai:
        dq += 10.0
    if market_breadth and market_breadth.get("available"):
        dq += 5.0
    data_quality_score = _clip_score(dq)

    risk_cls = (
        "EXTREME"
        if regime == "EXTREME" or liquidity_score < 30
        else "HIGH"
        if regime == "HIGH" or liquidity_score < 50
        else "LOW"
        if regime == "LOW" and liquidity_score >= 70
        else "MODERATE"
    )
    confidence_level = round(min(1.0, (data_quality_score / 100.0) * (0.6 + 0.4 * (1.0 if has_ai else 0.5))), 4)

    return {
        "ticker": ticker.upper(),
        "total_score": total_score,
        "confidence_level": confidence_level,
        "bullish_probability": bull_prob,
        "bearish_probability": bear_prob,
        "risk_classification": risk_cls,
        "data_quality_score": data_quality_score,
        "category_scores": {
            **scores_map,
            "orderflow_score": orderflow_score,
        },
        "weights_used": norm_weights,
        "explanations": explanations[:6],
    }
