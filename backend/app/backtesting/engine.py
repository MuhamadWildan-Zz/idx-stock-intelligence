"""Chronological & Walk-Forward Out-of-Sample Backtesting Engine for IDX."""

import math
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.backtesting.idx_rules import (
    IDX_LOT_SIZE,
    BacktestCostConfig,
    compute_affordable_lots,
    compute_execution_price,
)
from app.engines.technical import TechnicalConfig, compute_technical_indicators
from app.ml.features import FEATURE_COLUMNS, build_point_in_time_features, create_supervised_targets


def _generate_technical_signals(df_ind: pd.DataFrame) -> pd.Series:
    """Signal (+1 BUY/HOLD, 0 EXIT/FLAT) using multi-factor consensus (bar t -> execute t+1)."""
    sig = pd.Series(0, index=df_ind.index, dtype=int)
    in_pos = False
    for i in range(25, len(df_ind)):
        row = df_ind.iloc[i]
        close = float(row["close"])
        sma20 = row.get("sma_20")
        sma50 = row.get("sma_50")
        macd = row.get("macd")
        macd_sig = row.get("macd_signal")
        rsi = row.get("rsi")
        rvol = row.get("relative_volume")

        if pd.isna(sma20) or pd.isna(macd) or pd.isna(macd_sig) or pd.isna(rsi):
            sig.iloc[i] = 1 if in_pos else 0
            continue

        trend_ok = close > float(sma20) and (pd.isna(sma50) or float(sma20) >= float(sma50) * 0.99)
        macd_ok = float(macd) > float(macd_sig)
        mom_ok = 45.0 <= float(rsi) <= 75.0
        vol_ok = pd.isna(rvol) or float(rvol) >= 0.85

        if not in_pos and trend_ok and macd_ok and mom_ok and vol_ok:
            in_pos = True
        elif in_pos and (close < float(sma20) * 0.985 or float(macd) < float(macd_sig)):
            in_pos = False
        sig.iloc[i] = 1 if in_pos else 0
    return sig


def _generate_breakout_signals(df_ind: pd.DataFrame) -> pd.Series:
    """Momentum breakout strategy: 20-bar high breakout with RVOL >= 1.15 & SMA20 exit."""
    sig = pd.Series(0, index=df_ind.index, dtype=int)
    in_pos = False
    roll_high_20 = df_ind["high"].shift(1).rolling(20, min_periods=20).max()

    for i in range(25, len(df_ind)):
        row = df_ind.iloc[i]
        close = float(row["close"])
        res_20 = roll_high_20.iloc[i]
        sma20 = row.get("sma_20")
        rvol = row.get("relative_volume")

        if pd.isna(res_20) or pd.isna(sma20):
            sig.iloc[i] = 1 if in_pos else 0
            continue

        if not in_pos and close > float(res_20) and (pd.isna(rvol) or float(rvol) >= 1.15):
            in_pos = True
        elif in_pos and close < float(sma20):
            in_pos = False
        sig.iloc[i] = 1 if in_pos else 0
    return sig


def _generate_ml_walk_forward_signals(
    stock_df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
    retrain_step: int = 15,
) -> pd.Series:
    """Strictly out-of-sample expanding walk-forward ML signals (train [0:t], predict [t+1:t+step])."""
    feat_df = build_point_in_time_features(stock_df, benchmark_df=benchmark_df)
    X_all, y_all, _, _ = create_supervised_targets(feat_df, horizon_bars=1)
    sig = pd.Series(0, index=stock_df.index, dtype=int)

    n = len(X_all)
    min_train = max(45, int(n * 0.45))
    if n <= min_train + 5:
        return sig

    in_pos = False
    for start in range(min_train, n, retrain_step):
        end = min(n, start + retrain_step)
        X_tr = X_all.iloc[15:start]
        y_tr = y_all.iloc[15:start]
        if len(np.unique(y_tr)) < 2:
            continue

        clf = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=600, C=0.5, class_weight="balanced")),
            ]
        )
        clf.fit(X_tr, y_tr)

        # Predict strictly out-of-sample block [start + 1 : end] (1-bar purge gap)
        oos_start = min(start + 1, end)
        if oos_start >= end:
            continue
        X_oos = X_all.iloc[oos_start:end]
        raw_probs = clf.predict_proba(X_oos)
        classes = list(clf.classes_)
        bull_idx = classes.index(2) if 2 in classes else None
        bear_idx = classes.index(0) if 0 in classes else None

        for local_i, df_idx in enumerate(X_oos.index):
            p_bull = float(raw_probs[local_i, bull_idx]) if bull_idx is not None else 0.0
            p_bear = float(raw_probs[local_i, bear_idx]) if bear_idx is not None else 0.0
            if not in_pos and p_bull >= 0.40 and p_bull > p_bear:
                in_pos = True
            elif in_pos and p_bear > p_bull:
                in_pos = False
            sig.loc[df_idx] = 1 if in_pos else 0

    return sig


def run_backtest(
    ticker: str,
    stock_df: pd.DataFrame,
    strategy_name: str = "TECHNICAL_CONSENSUS",
    cost_config: Optional[BacktestCostConfig] = None,
    benchmark_df: Optional[pd.DataFrame] = None,
    override_signals: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    """Simulate chronological trading on IDX with fees, tax, spread, slippage, lot=100, and tick rules."""
    if stock_df.empty or len(stock_df) < 35:
        raise ValueError("Minimal 35 bar historis diperlukan untuk menjalankan backtesting.")

    cfg = cost_config or BacktestCostConfig()
    df = stock_df.sort_values("timestamp").drop_duplicates("timestamp").reset_index(drop=True)
    df_ind = compute_technical_indicators(df, config=TechnicalConfig())

    strat = strategy_name.strip().upper()
    if override_signals is not None:
        signals = override_signals.reset_index(drop=True)
    elif strat == "MOMENTUM_BREAKOUT":
        signals = _generate_breakout_signals(df_ind)
    elif strat == "ML_WALK_FORWARD":
        signals = _generate_ml_walk_forward_signals(df, benchmark_df=benchmark_df)
    else:
        strat = "TECHNICAL_CONSENSUS"
        signals = _generate_technical_signals(df_ind)

    cash = float(cfg.initial_capital_idr)
    held_lots = 0
    entry_price = 0.0
    entry_time = None
    entry_fee = 0.0
    total_tx_cost = 0.0
    total_traded_notional = 0.0

    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []

    # Signal at bar i close -> executed at bar i+1 open (no look-ahead)
    for i in range(len(df)):
        row = df.iloc[i]
        ts = row["timestamp"]
        bar_open = float(row["open"])
        bar_close = float(row["close"])
        bar_vol = int(row["volume"])
        bar_turnover = max(bar_open * bar_vol, 1.0)

        # Execute pending decision from bar i-1 at bar i open (skip if bar volume == 0 / suspended)
        if i > 0 and bar_vol > 0:
            desired_pos = int(signals.iloc[i - 1])
            if desired_pos == 1 and held_lots == 0:
                est_price = compute_execution_price(bar_open, "BUY", cash * cfg.position_size_pct, bar_turnover, cfg)
                lots = compute_affordable_lots(cash, est_price, bar_vol, cfg)
                if lots > 0:
                    gross_val = lots * IDX_LOT_SIZE * est_price
                    exec_price = compute_execution_price(bar_open, "BUY", gross_val, bar_turnover, cfg)
                    gross_val = lots * IDX_LOT_SIZE * exec_price
                    fee = gross_val * cfg.buy_fee_rate
                    if gross_val + fee <= cash:
                        cash -= (gross_val + fee)
                        held_lots = lots
                        entry_price = exec_price
                        entry_time = ts
                        entry_fee = fee
                        total_tx_cost += fee
                        total_traded_notional += gross_val

            elif desired_pos == 0 and held_lots > 0:
                est_val = held_lots * IDX_LOT_SIZE * bar_open
                exec_price = compute_execution_price(bar_open, "SELL", est_val, bar_turnover, cfg)
                gross_val = held_lots * IDX_LOT_SIZE * exec_price
                sell_fee = gross_val * cfg.sell_fee_and_tax_rate
                cash += (gross_val - sell_fee)

                gross_pnl = (exec_price - entry_price) * held_lots * IDX_LOT_SIZE
                trade_cost = entry_fee + sell_fee
                net_pnl = gross_pnl - trade_cost
                invested = entry_price * held_lots * IDX_LOT_SIZE
                ret_pct = (net_pnl / invested * 100.0) if invested > 0 else 0.0

                total_tx_cost += sell_fee
                total_traded_notional += gross_val
                trades.append(
                    {
                        "ticker": ticker.upper(),
                        "entry_time": entry_time.isoformat() if hasattr(entry_time, "isoformat") else str(entry_time),
                        "exit_time": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
                        "entry_price": round(entry_price, 2),
                        "exit_price": round(exec_price, 2),
                        "lots": held_lots,
                        "gross_pnl_idr": round(gross_pnl, 2),
                        "transaction_cost_idr": round(trade_cost, 2),
                        "net_pnl_idr": round(net_pnl, 2),
                        "return_pct": round(ret_pct, 2),
                    }
                )
                held_lots = 0
                entry_price = 0.0
                entry_time = None
                entry_fee = 0.0

        mark_equity = cash + (held_lots * IDX_LOT_SIZE * bar_close)
        equity_curve.append(
            {
                "date": ts.strftime("%Y-%m-%d") if hasattr(ts, "strftime") else str(ts)[:10],
                "equity": round(mark_equity, 2),
                "close": round(bar_close, 2),
            }
        )

    eq_series = pd.Series([pt["equity"] for pt in equity_curve], dtype=float)
    running_peak = eq_series.cummax()
    dd_series = (eq_series - running_peak) / running_peak * 100.0
    for idx, pt in enumerate(equity_curve):
        pt["drawdown_pct"] = round(float(dd_series.iloc[idx]), 2)

    final_equity = float(eq_series.iloc[-1])
    total_return_pct = (final_equity - cfg.initial_capital_idr) / cfg.initial_capital_idr * 100.0

    days = max((df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]).days, 1)
    years = max(days / 365.25, 1 / 252.0)
    cagr_pct = ((final_equity / cfg.initial_capital_idr) ** (1.0 / years) - 1.0) * 100.0 if final_equity > 0 else -100.0
    max_drawdown_pct = float(dd_series.min())

    daily_ret = eq_series.pct_change().dropna()
    rf_daily = 0.05 / 252.0  # ~5% risk-free proxy for IDR
    excess = daily_ret - rf_daily
    std_all = float(daily_ret.std(ddof=1)) if len(daily_ret) > 1 else 0.0
    sharpe = (float(excess.mean()) / std_all * math.sqrt(252.0)) if std_all > 1e-10 else 0.0

    downside = excess[excess < 0]
    down_std = float(np.sqrt(np.mean(downside ** 2))) if len(downside) > 0 else 0.0
    sortino = (float(excess.mean()) / down_std * math.sqrt(252.0)) if down_std > 1e-10 else 0.0
    calmar = (cagr_pct / abs(max_drawdown_pct)) if max_drawdown_pct < -1e-6 else 0.0

    wins = [t["net_pnl_idr"] for t in trades if t["net_pnl_idr"] > 0]
    losses = [t["net_pnl_idr"] for t in trades if t["net_pnl_idr"] <= 0]
    win_rate = (len(wins) / len(trades) * 100.0) if trades else 0.0
    gross_wins = sum(wins)
    gross_losses = abs(sum(losses))
    profit_factor = (gross_wins / gross_losses) if gross_losses > 0 else (99.0 if gross_wins > 0 else 0.0)
    avg_pnl = (sum(t["net_pnl_idr"] for t in trades) / len(trades)) if trades else 0.0
    annual_turnover = (total_traded_notional / cfg.initial_capital_idr) / years

    return {
        "ticker": ticker.upper(),
        "strategy_name": strat,
        "start_date": str(df["timestamp"].iloc[0].date()),
        "end_date": str(df["timestamp"].iloc[-1].date()),
        "initial_capital": round(cfg.initial_capital_idr, 2),
        "final_equity": round(final_equity, 2),
        "metrics": {
            "total_return_pct": round(total_return_pct, 2),
            "cagr_pct": round(cagr_pct, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "sharpe_ratio": round(sharpe, 3),
            "sortino_ratio": round(sortino, 3),
            "calmar_ratio": round(calmar, 3),
            "win_rate_pct": round(win_rate, 2),
            "profit_factor": round(min(profit_factor, 99.0), 2),
            "avg_profit_loss_idr": round(avg_pnl, 2),
            "num_trades": len(trades),
            "total_tx_cost_idr": round(total_tx_cost, 2),
            "annual_turnover": round(annual_turnover, 2),
        },
        "equity_curve": equity_curve,
        "trades": trades,
    }
