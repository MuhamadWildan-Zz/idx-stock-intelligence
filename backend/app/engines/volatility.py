"""Volatility forecasting (GARCH 1,1) and Volatility Regime Detection."""

from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd


def _garch11_fallback(returns_pct: np.ndarray) -> Tuple[float, Dict[str, float], str]:
    """Pure-NumPy/SciPy quasi-MLE GARCH(1,1) fallback when arch is unavailable."""
    var_uncond = float(np.var(returns_pct, ddof=1)) if len(returns_pct) > 1 else 1.0
    var_uncond = max(var_uncond, 1e-6)

    def neg_ll(params: np.ndarray) -> float:
        omega, alpha, beta = params
        if omega <= 0 or alpha < 0 or beta < 0 or (alpha + beta) >= 0.999:
            return 1e12
        n = len(returns_pct)
        h = np.empty(n, dtype=float)
        h[0] = var_uncond
        for t in range(1, n):
            h[t] = omega + alpha * (returns_pct[t - 1] ** 2) + beta * h[t - 1]
            if h[t] <= 1e-10:
                return 1e12
        return float(0.5 * np.sum(np.log(h) + (returns_pct ** 2) / h))

    try:
        from scipy.optimize import minimize

        x0 = np.array([0.05 * var_uncond, 0.08, 0.87])
        res = minimize(
            neg_ll,
            x0,
            method="Nelder-Mead",
            options={"maxiter": 400},
        )
        omega, alpha, beta = [float(v) for v in res.x]
        if omega <= 0 or alpha < 0 or beta < 0 or (alpha + beta) >= 0.999:
            omega, alpha, beta = 0.05 * var_uncond, 0.08, 0.87
    except Exception:
        omega, alpha, beta = 0.05 * var_uncond, 0.08, 0.87

    h_t = var_uncond
    for r in returns_pct:
        h_t = omega + alpha * (float(r) ** 2) + beta * h_t
    next_var = omega + alpha * (float(returns_pct[-1]) ** 2) + beta * h_t
    # Convert daily % std to annualized decimal volatility
    ann_vol = float(np.sqrt(max(next_var, 1e-8)) / 100.0 * np.sqrt(252.0))
    return ann_vol, {"omega": round(omega, 6), "alpha": round(alpha, 4), "beta": round(beta, 4)}, "numpy_qmle"


def forecast_garch_volatility(close: pd.Series) -> Dict[str, Any]:
    """Forecast 1-step ahead annualized volatility using GARCH(1,1)."""
    clean = close.dropna().astype(float)
    log_ret = np.log(clean / clean.shift(1)).dropna()
    if len(log_ret) < 30:
        return {
            "garch_annualized_vol": None,
            "method": "insufficient_data",
            "params": {},
            "note": "Minimal 30 observasi return diperlukan untuk estimasi GARCH(1,1).",
        }

    returns_pct = (log_ret * 100.0).to_numpy(dtype=float)

    try:
        from arch import arch_model

        model = arch_model(returns_pct, vol="GARCH", p=1, q=1, mean="Zero", dist="normal")
        fit = model.fit(disp="off")
        fcast = fit.forecast(horizon=1)
        next_var = float(fcast.variance.iloc[-1, 0])
        ann_vol = float(np.sqrt(max(next_var, 1e-8)) / 100.0 * np.sqrt(252.0))
        params = {k: round(float(v), 6) for k, v in fit.params.items()}
        return {
            "garch_annualized_vol": round(ann_vol, 4),
            "method": "arch_garch11",
            "params": params,
        }
    except Exception:
        ann_vol, params, method = _garch11_fallback(returns_pct)
        return {
            "garch_annualized_vol": round(ann_vol, 4),
            "method": method,
            "params": params,
        }


def classify_volatility_regime(df_ind: pd.DataFrame) -> Dict[str, Any]:
    """Classify current volatility regime into LOW, NORMAL, HIGH, or EXTREME."""
    hv = df_ind["hist_volatility"].dropna() if "hist_volatility" in df_ind else pd.Series(dtype=float)
    rv = df_ind["realized_volatility"].dropna() if "realized_volatility" in df_ind else pd.Series(dtype=float)
    atr_series = df_ind["atr"].dropna() if "atr" in df_ind else pd.Series(dtype=float)

    garch_res = forecast_garch_volatility(df_ind["close"]) if "close" in df_ind else {}
    current_hv = float(hv.iloc[-1]) if not hv.empty else None
    current_rv = float(rv.iloc[-1]) if not rv.empty else None
    current_atr = float(atr_series.iloc[-1]) if not atr_series.empty else None
    last_close = float(df_ind["close"].iloc[-1]) if not df_ind.empty else None
    atr_pct = round((current_atr / last_close) * 100.0, 2) if (current_atr and last_close) else None

    if current_hv is None or len(hv) < 10:
        return {
            "regime": "NORMAL",
            "percentile": None,
            "hist_volatility": current_hv,
            "realized_volatility": current_rv,
            "atr": round(current_atr, 2) if current_atr else None,
            "atr_pct": atr_pct,
            **garch_res,
        }

    # Historical percentile of current HV within available window
    ref_vol = garch_res.get("garch_annualized_vol") or current_hv
    percentile = float((hv <= ref_vol).mean() * 100.0)

    if percentile >= 90.0 or ref_vol >= 0.60:
        regime = "EXTREME"
    elif percentile >= 70.0 or ref_vol >= 0.40:
        regime = "HIGH"
    elif percentile <= 25.0 and ref_vol <= 0.18:
        regime = "LOW"
    else:
        regime = "NORMAL"

    return {
        "regime": regime,
        "percentile": round(percentile, 1),
        "hist_volatility": round(current_hv, 4),
        "realized_volatility": round(current_rv, 4) if current_rv is not None else None,
        "atr": round(current_atr, 2) if current_atr is not None else None,
        "atr_pct": atr_pct,
        **garch_res,
    }
