"""Probability of Backtest Overfitting (PBO) via CSCV (Bailey, Borwein, Lopez de Prado, Zhu 2017)."""

from itertools import combinations
import math
from typing import Any, Dict, List
import numpy as np
import pandas as pd

from app.engines.technical import TechnicalConfig, compute_technical_indicators


def _strategy_variant_returns(df: pd.DataFrame, sma_s: int, sma_m: int, rsi_low: float) -> np.ndarray:
    """Compute realistic bar-t+1 daily strategy returns for a parameter variant."""
    cfg = TechnicalConfig(sma_short=sma_s, sma_mid=sma_m)
    ind = compute_technical_indicators(df, config=cfg)
    close = ind["close"].astype(float)
    s_col = f"sma_{sma_s}"
    m_col = f"sma_{sma_m}"

    signal = (
        (close > ind[s_col])
        & (ind[s_col] >= ind[m_col])
        & (ind["rsi"] >= rsi_low)
    ).astype(float)

    # Execute next bar (shift 1) with 40 bps round-trip cost approximation on switches
    pos = signal.shift(1).fillna(0.0)
    mkt_ret = close.pct_change().fillna(0.0)
    turnover = pos.diff().abs().fillna(0.0)
    strat_ret = pos * mkt_ret - turnover * 0.0020
    return strat_ret.to_numpy(dtype=float)


def _sharpe(r: np.ndarray) -> float:
    if len(r) < 3:
        return 0.0
    sd = float(np.std(r, ddof=1))
    if sd <= 1e-10:
        return 0.0
    return float(np.mean(r) / sd * math.sqrt(252.0))


def evaluate_pbo_cscv(stock_df: pd.DataFrame, n_blocks: int = 6) -> Dict[str, Any]:
    """Estimate Probability of Backtest Overfitting (PBO) across parameter variants via CSCV."""
    if stock_df.empty or len(stock_df) < 60:
        return {
            "pbo_score": None,
            "overfitting_risk": "INSUFFICIENT_DATA",
            "splits_evaluated": 0,
            "oos_degradation_pct": None,
        }

    df = stock_df.sort_values("timestamp").drop_duplicates("timestamp").reset_index(drop=True)
    variants = [
        (10, 30, 40.0),
        (10, 30, 50.0),
        (15, 40, 40.0),
        (15, 40, 50.0),
        (20, 50, 40.0),
        (20, 50, 50.0),
        (25, 60, 45.0),
        (30, 60, 50.0),
    ]

    # Matrix M of shape (T, N_variants)
    mat = np.column_stack([_strategy_variant_returns(df, s, m, rl) for s, m, rl in variants])
    # Trim warm-up
    mat = mat[30:, :]
    t_len = mat.shape[0]
    if t_len < n_blocks * 4:
        return {
            "pbo_score": None,
            "overfitting_risk": "INSUFFICIENT_DATA",
            "splits_evaluated": 0,
            "oos_degradation_pct": None,
        }

    # Partition into S equal-length chronological blocks
    block_len = t_len // n_blocks
    blocks = [mat[i * block_len : (i + 1) * block_len, :] for i in range(n_blocks)]

    half = n_blocks // 2
    overfit_count = 0
    total_splits = 0
    is_sharpes: List[float] = []
    oos_sharpes: List[float] = []

    for is_indices in combinations(range(n_blocks), half):
        oos_indices = [i for i in range(n_blocks) if i not in is_indices]
        is_mat = np.vstack([blocks[i] for i in is_indices])
        oos_mat = np.vstack([blocks[i] for i in oos_indices])

        is_scores = np.array([_sharpe(is_mat[:, j]) for j in range(mat.shape[1])])
        oos_scores = np.array([_sharpe(oos_mat[:, j]) for j in range(mat.shape[1])])

        best_idx = int(np.argmax(is_scores))
        oos_best_perf = oos_scores[best_idx]
        oos_median = float(np.median(oos_scores))

        if oos_best_perf < oos_median:
            overfit_count += 1
        total_splits += 1
        is_sharpes.append(float(is_scores[best_idx]))
        oos_sharpes.append(float(oos_best_perf))

    pbo = overfit_count / total_splits if total_splits > 0 else 0.5
    mean_is = float(np.mean(is_sharpes)) if is_sharpes else 0.0
    mean_oos = float(np.mean(oos_sharpes)) if oos_sharpes else 0.0
    degradation = ((mean_is - mean_oos) / abs(mean_is) * 100.0) if abs(mean_is) > 1e-6 else 0.0

    risk_label = "LOW" if pbo < 0.25 else "MODERATE" if pbo < 0.50 else "HIGH"
    return {
        "pbo_score": round(float(pbo), 4),
        "overfitting_risk": risk_label,
        "splits_evaluated": total_splits,
        "mean_is_sharpe": round(mean_is, 3),
        "mean_oos_sharpe": round(mean_oos, 3),
        "oos_degradation_pct": round(float(degradation), 2),
    }
