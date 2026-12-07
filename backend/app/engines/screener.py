"""12-Category Stock Screener & Multi-Factor Ranking Engine."""

from typing import Any, Dict, List, Optional
import pandas as pd

from app.engines.price_action import analyze_price_action
from app.engines.relative_strength import compute_relative_strength
from app.engines.scoring import compute_comprehensive_score
from app.engines.technical import compute_technical_indicators, summarize_technical_consensus
from app.engines.volatility import classify_volatility_regime
from app.engines.volume_anomaly import detect_volume_anomalies

SCANNER_CATEGORIES = {
    "COMPOSITE_RANKING",
    "TOP_GAINERS",
    "TOP_LOSERS",
    "HIGHEST_VOLUME",
    "UNUSUAL_VOLUME",
    "STRONG_MOMENTUM",
    "POTENTIAL_BREAKOUT",
    "POTENTIAL_BREAKDOWN",
    "HIGH_VOLATILITY",
    "LOW_VOLATILITY",
    "BULLISH_SIGNAL",
    "BEARISH_SIGNAL",
    "HIGH_RELATIVE_STRENGTH",
}


def scan_and_rank_stocks(
    stock_dfs: Dict[str, pd.DataFrame],
    stock_meta: Dict[str, Dict[str, Any]],
    benchmark_df: Optional[pd.DataFrame] = None,
    category: str = "COMPOSITE_RANKING",
    exclude_illiquid: bool = True,
    min_daily_turnover_idr: float = 500_000_000.0,
    min_bars: int = 25,
) -> Dict[str, Any]:
    """Scan all eligible stocks, compute breadth, and rank by selected category."""
    cat = category.strip().upper()
    if cat not in SCANNER_CATEGORIES:
        cat = "COMPOSITE_RANKING"

    advancing = 0
    declining = 0
    unchanged = 0
    above_sma20 = 0
    evaluated_count = 0

    candidates: List[Dict[str, Any]] = []
    excluded_count = 0

    for ticker, df in stock_dfs.items():
        if ticker == "^JKSE" or df.empty or len(df) < min_bars:
            excluded_count += 1
            continue

        df_ind = compute_technical_indicators(df)
        last = df_ind.iloc[-1]
        prev = df_ind.iloc[-2]
        close = float(last["close"])
        prev_close = float(prev["close"])
        pct_change = ((close - prev_close) / prev_close * 100.0) if prev_close > 0 else 0.0

        evaluated_count += 1
        if pct_change > 0.05:
            advancing += 1
        elif pct_change < -0.05:
            declining += 1
        else:
            unchanged += 1

        sma20 = last.get("sma_20")
        if pd.notna(sma20) and close > float(sma20):
            above_sma20 += 1

        avg_turnover = float((df_ind.tail(20)["close"] * df_ind.tail(20)["volume"]).mean())
        if exclude_illiquid and avg_turnover < min_daily_turnover_idr:
            excluded_count += 1
            continue

        vol_info = classify_volatility_regime(df_ind)
        vol_anom = detect_volume_anomalies(df)
        pa = analyze_price_action(df)
        rs = compute_relative_strength(df, benchmark_df=benchmark_df)
        consensus = summarize_technical_consensus(df_ind)

        score_res = compute_comprehensive_score(
            ticker=ticker,
            df_ind=df_ind,
            volatility_info=vol_info,
            volume_anom=vol_anom,
            rs_info=rs,
        )

        rs_20 = rs.get("excess_return_vs_ihsg", {}).get("20d") or 0.0
        vol_z = vol_anom.get("latest_z_score") or 0.0
        rvol = vol_anom.get("latest_rvol") or 1.0
        hv = vol_info.get("hist_volatility") or 0.0

        row = {
            "ticker": ticker,
            "company_name": stock_meta.get(ticker, {}).get("company_name", ticker),
            "sector": stock_meta.get(ticker, {}).get("sector"),
            "last_price": round(close, 2),
            "change_pct": round(pct_change, 2),
            "volume": int(last["volume"]),
            "avg_turnover_idr": round(avg_turnover, 0),
            "rvol": round(float(rvol), 2),
            "vol_z_score": round(float(vol_z), 2),
            "hist_volatility": round(float(hv), 4),
            "volatility_regime": vol_info.get("regime"),
            "excess_vs_ihsg_20d": round(float(rs_20), 2),
            "breakout": bool(pa.get("breakout")),
            "breakdown": bool(pa.get("breakdown")),
            "technical_signal": consensus["signal"],
            "total_score": score_res["total_score"],
            "momentum_score": score_res["category_scores"].get("momentum_score", 50.0),
            "liquidity_score": score_res["category_scores"].get("liquidity_score", 50.0),
            "risk_classification": score_res["risk_classification"],
            "data_mode": str(df["data_mode"].iloc[-1]) if "data_mode" in df else "HISTORICAL",
        }
        candidates.append(row)

    # Category-specific filtering & sorting (never solely by % gain for composite/signal rankings)
    if cat == "TOP_GAINERS":
        candidates.sort(key=lambda x: (x["change_pct"], x["rvol"]), reverse=True)
    elif cat == "TOP_LOSERS":
        candidates.sort(key=lambda x: x["change_pct"])
    elif cat == "HIGHEST_VOLUME":
        candidates.sort(key=lambda x: x["avg_turnover_idr"], reverse=True)
    elif cat == "UNUSUAL_VOLUME":
        candidates = [c for c in candidates if c["vol_z_score"] >= 1.5 or c["rvol"] >= 1.5] or candidates
        candidates.sort(key=lambda x: x["vol_z_score"], reverse=True)
    elif cat == "STRONG_MOMENTUM":
        candidates.sort(key=lambda x: (x["momentum_score"], x["excess_vs_ihsg_20d"]), reverse=True)
    elif cat == "POTENTIAL_BREAKOUT":
        candidates = [c for c in candidates if c["breakout"]] or candidates
        candidates.sort(key=lambda x: (x["breakout"], x["rvol"], x["total_score"]), reverse=True)
    elif cat == "POTENTIAL_BREAKDOWN":
        candidates = [c for c in candidates if c["breakdown"]] or candidates
        candidates.sort(key=lambda x: (x["breakdown"], -x["total_score"]), reverse=True)
    elif cat == "HIGH_VOLATILITY":
        candidates.sort(key=lambda x: x["hist_volatility"], reverse=True)
    elif cat == "LOW_VOLATILITY":
        candidates.sort(key=lambda x: x["hist_volatility"])
    elif cat == "BULLISH_SIGNAL":
        candidates = [c for c in candidates if c["technical_signal"] == "BULLISH"] or candidates
        candidates.sort(key=lambda x: x["total_score"], reverse=True)
    elif cat == "BEARISH_SIGNAL":
        candidates = [c for c in candidates if c["technical_signal"] == "BEARISH"] or candidates
        candidates.sort(key=lambda x: x["total_score"])
    elif cat == "HIGH_RELATIVE_STRENGTH":
        candidates.sort(key=lambda x: x["excess_vs_ihsg_20d"], reverse=True)
    else:
        candidates.sort(key=lambda x: (x["total_score"], x["liquidity_score"]), reverse=True)

    breadth = {
        "available": evaluated_count > 0,
        "evaluated_stocks": evaluated_count,
        "advancing": advancing,
        "declining": declining,
        "unchanged": unchanged,
        "advancing_ratio": round(advancing / evaluated_count, 4) if evaluated_count > 0 else 0.5,
        "above_sma20_count": above_sma20,
    }

    return {
        "category": cat,
        "exclude_illiquid": exclude_illiquid,
        "matched_count": len(candidates),
        "excluded_count": excluded_count,
        "market_breadth": breadth,
        "results": candidates,
    }
