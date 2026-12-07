"""Chronological Walk-Forward Training, Multi-Model Evaluation, Calibration, and Ensemble Inference."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from app.engines.volatility import classify_volatility_regime
from app.ml.features import (
    FEATURE_COLUMNS,
    build_point_in_time_features,
    create_supervised_targets,
)

JKT_TZ = ZoneInfo("Asia/Jakarta")
MODEL_DIR = Path("./artifacts/models")


def _multiclass_brier(y_true: np.ndarray, probs: np.ndarray) -> float:
    """Compute multi-class Brier score across 3 classes (0, 1, 2)."""
    n = len(y_true)
    if n == 0:
        return 1.0
    one_hot = np.zeros((n, 3), dtype=float)
    for idx, cls_id in enumerate(y_true):
        if cls_id in (0, 1, 2):
            one_hot[idx, int(cls_id)] = 1.0
    return float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))


def _align_proba_3class(classes: np.ndarray, raw_probs: np.ndarray) -> np.ndarray:
    """Ensure probability matrix always has 3 columns [P(BEARISH=0), P(NEUTRAL=1), P(BULLISH=2)]."""
    out = np.zeros((raw_probs.shape[0], 3), dtype=float)
    for col_idx, cls_val in enumerate(classes):
        if int(cls_val) in (0, 1, 2):
            out[:, int(cls_val)] = raw_probs[:, col_idx]
    row_sums = out.sum(axis=1, keepdims=True)
    out = np.where(row_sums > 0, out / row_sums, 1.0 / 3.0)
    return out


class RidgeDirectionWrapper:
    """Linear (Ridge) return regression mapped to calibrated 3-class probabilities."""

    def __init__(self, alpha: float = 5.0) -> None:
        self.alpha = alpha
        self.pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("reg", Ridge(alpha=alpha)),
            ]
        )
        self.resid_std: float = 0.015
        self.classes_ = np.array([0, 1, 2])

    def fit(self, X: pd.DataFrame, y_cls: pd.Series, y_ret: pd.Series) -> "RidgeDirectionWrapper":
        self.pipe.fit(X, y_ret)
        preds = self.pipe.predict(X)
        self.resid_std = max(float(np.std(y_ret.to_numpy() - preds)), 0.005)
        return self

    def predict_return(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipe.predict(X)

    def predict_proba(self, X: pd.DataFrame, threshold: float = 0.008) -> np.ndarray:
        pred_r = self.predict_return(X)
        scale = max(self.resid_std, 0.005)
        z_bull = (pred_r - threshold) / scale
        z_bear = (-pred_r - threshold) / scale
        p_bull = 1.0 / (1.0 + np.exp(-np.clip(z_bull, -8, 8)))
        p_bear = 1.0 / (1.0 + np.exp(-np.clip(z_bear, -8, 8)))
        p_neu = np.maximum(0.05, 1.0 - np.maximum(p_bull, p_bear))
        mat = np.column_stack([p_bear, p_neu, p_bull])
        return mat / mat.sum(axis=1, keepdims=True)


def _build_candidate_classifiers() -> Dict[str, Any]:
    """Instantiate diverse baseline, tree-based, kernel, and neural models."""
    candidates: Dict[str, Any] = {
        "LogisticRegression": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, C=0.5, class_weight="balanced")),
            ]
        ),
        "RandomForest": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=120,
                        max_depth=5,
                        min_samples_leaf=5,
                        class_weight="balanced_subsample",
                        random_state=42,
                    ),
                ),
            ]
        ),
        "HistGradientBoosting": HistGradientBoostingClassifier(
            max_iter=80,
            max_depth=4,
            learning_rate=0.05,
            min_samples_leaf=8,
            random_state=42,
        ),
        "SVM_RBF": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clf", SVC(kernel="rbf", C=1.0, probability=True, class_weight="balanced", random_state=42)),
            ]
        ),
        "MLP_NeuralNet": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "clf",
                    MLPClassifier(
                        hidden_layer_sizes=(32, 16),
                        alpha=0.1,
                        max_iter=400,
                        early_stopping=False,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }

    try:
        from xgboost import XGBClassifier

        candidates["XGBoost"] = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    XGBClassifier(
                        n_estimators=80,
                        max_depth=3,
                        learning_rate=0.05,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        eval_metric="mlogloss",
                        random_state=42,
                    ),
                ),
            ]
        )
    except Exception:
        pass

    try:
        from lightgbm import LGBMClassifier

        candidates["LightGBM"] = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    LGBMClassifier(
                        n_estimators=80,
                        max_depth=4,
                        num_leaves=15,
                        learning_rate=0.05,
                        min_child_samples=8,
                        verbose=-1,
                        random_state=42,
                    ),
                ),
            ]
        )
    except Exception:
        pass

    return candidates


def _chronological_walk_forward_splits(
    n_samples: int,
    n_folds: int = 3,
    purge_gap: int = 1,
) -> List[Tuple[np.ndarray, np.ndarray]]:
    """Generate expanding chronological walk-forward folds with purge gap (zero leakage)."""
    min_train = max(35, int(n_samples * 0.45))
    remaining = n_samples - min_train - purge_gap
    if remaining < n_folds * 8:
        split_pt = max(25, int(n_samples * 0.70))
        if split_pt + purge_gap >= n_samples - 3:
            return []
        return [(np.arange(0, split_pt), np.arange(split_pt + purge_gap, n_samples))]

    fold_size = remaining // n_folds
    splits: List[Tuple[np.ndarray, np.ndarray]] = []
    for f in range(n_folds):
        train_end = min_train + f * fold_size
        test_start = train_end + purge_gap
        test_end = min(n_samples, test_start + fold_size) if f < n_folds - 1 else n_samples
        if test_end - test_start >= 4:
            splits.append((np.arange(0, train_end), np.arange(test_start, test_end)))
    return splits


def train_and_evaluate_models(
    ticker: str,
    stock_df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
    fundamentals_df: Optional[pd.DataFrame] = None,
    macro_df: Optional[pd.DataFrame] = None,
    news_df: Optional[pd.DataFrame] = None,
    horizon: str = "1d",
    horizon_bars: int = 1,
) -> Dict[str, Any]:
    """Train multiple models via chronological walk-forward validation and build calibrated ensemble."""
    clean_ticker = ticker.strip().upper()
    feat_df = build_point_in_time_features(
        stock_df=stock_df,
        benchmark_df=benchmark_df,
        fundamentals_df=fundamentals_df,
        macro_df=macro_df,
        news_df=news_df,
        timeframe="1d",
    )
    if feat_df.empty or len(feat_df) < 55:
        raise ValueError(
            f"Data historis {clean_ticker} terlalu sedikit ({len(feat_df)} bar). Minimal 55 bar diperlukan untuk walk-forward ML."
        )

    X, y, y_ret, dyn_th = create_supervised_targets(feat_df, horizon_bars=horizon_bars)
    # Drop early rows where rolling features are mostly NaN
    warm_start = min(20, len(X) // 4)
    X = X.iloc[warm_start:].reset_index(drop=True)
    y = y.iloc[warm_start:].reset_index(drop=True)
    y_ret = y_ret.iloc[warm_start:].reset_index(drop=True)
    dyn_th = dyn_th.iloc[warm_start:].reset_index(drop=True)

    splits = _chronological_walk_forward_splits(len(X), n_folds=3, purge_gap=horizon_bars)
    if not splits:
        raise ValueError("Jumlah observasi tidak mencukupi untuk walk-forward split.")

    # Mean return per class learned on train folds to convert classifier probs into expected return
    results: List[Dict[str, Any]] = []

    # 1. Evaluate Linear/Ridge Regression Model
    ridge_oof_probs = []
    ridge_oof_true = []
    ridge_oof_pred_ret = []
    ridge_oof_true_ret = []

    for tr_idx, te_idx in splits:
        rw = RidgeDirectionWrapper(alpha=5.0)
        rw.fit(X.iloc[tr_idx], y.iloc[tr_idx], y_ret.iloc[tr_idx])
        th_mean = float(dyn_th.iloc[tr_idx].mean())
        probs = rw.predict_proba(X.iloc[te_idx], threshold=th_mean)
        pred_r = rw.predict_return(X.iloc[te_idx])
        ridge_oof_probs.append(probs)
        ridge_oof_true.append(y.iloc[te_idx].to_numpy())
        ridge_oof_pred_ret.append(pred_r)
        ridge_oof_true_ret.append(y_ret.iloc[te_idx].to_numpy())

    results.append(
        _compute_model_metrics(
            model_name="Linear_Ridge",
            y_true=np.concatenate(ridge_oof_true),
            probs=np.vstack(ridge_oof_probs),
            y_ret_true=np.concatenate(ridge_oof_true_ret),
            y_ret_pred=np.concatenate(ridge_oof_pred_ret),
        )
    )

    # 2. Evaluate all classification models with out-of-sample probability calibration check
    candidates = _build_candidate_classifiers()
    for name, _ in candidates.items():
        oof_probs = []
        oof_true = []
        oof_ret_true = []
        oof_ret_pred = []

        for tr_idx, te_idx in splits:
            clf = _build_candidate_classifiers()[name]
            y_tr = y.iloc[tr_idx].to_numpy()
            unique_cls = np.unique(y_tr)
            if len(unique_cls) < 2:
                continue

            # For tree/SVM/XGB/LGBM: wrap with sigmoid calibration when sample count allows
            X_tr = X.iloc[tr_idx]
            X_te = X.iloc[te_idx]

            # XGBoost/LightGBM require contiguous class labels starting at 0 if classes are missing
            label_map = {int(c): idx for idx, c in enumerate(sorted(unique_cls))}
            inv_map = {idx: c for c, idx in label_map.items()}
            y_tr_mapped = np.array([label_map[int(v)] for v in y_tr])

            if name in ("XGBoost", "LightGBM"):
                clf.fit(X_tr, y_tr_mapped)
                raw_p = clf.predict_proba(X_te)
                mapped_classes = np.array([inv_map[i] for i in range(raw_p.shape[1])])
                probs = _align_proba_3class(mapped_classes, raw_p)
            else:
                # Calibrate if enough samples per class
                min_cls_count = int(pd.Series(y_tr).value_counts().min())
                if min_cls_count >= 6 and name in ("RandomForest", "HistGradientBoosting"):
                    cal = CalibratedClassifierCV(clf, method="sigmoid", cv=3)
                    cal.fit(X_tr, y_tr)
                    probs = _align_proba_3class(cal.classes_, cal.predict_proba(X_te))
                else:
                    clf.fit(X_tr, y_tr)
                    probs = _align_proba_3class(clf.classes_, clf.predict_proba(X_te))

            # Expected return implied from train fold conditional class means
            cls_ret_means = np.array(
                [
                    float(y_ret.iloc[tr_idx][y_tr == c].mean()) if (y_tr == c).any() else 0.0
                    for c in (0, 1, 2)
                ]
            )
            pred_r = probs @ cls_ret_means

            oof_probs.append(probs)
            oof_true.append(y.iloc[te_idx].to_numpy())
            oof_ret_true.append(y_ret.iloc[te_idx].to_numpy())
            oof_ret_pred.append(pred_r)

        if oof_probs:
            results.append(
                _compute_model_metrics(
                    model_name=name,
                    y_true=np.concatenate(oof_true),
                    probs=np.vstack(oof_probs),
                    y_ret_true=np.concatenate(oof_ret_true),
                    y_ret_pred=np.concatenate(oof_ret_pred),
                )
            )

    # Compute quality-gated ensemble weights from out-of-sample Brier & F1
    eligible_scores: Dict[str, float] = {}
    for res in results:
        is_ok = res["accuracy"] >= 0.34 and res["brier_score"] <= 0.72
        res["is_eligible"] = is_ok
        if is_ok:
            skill = max(0.01, (0.75 - res["brier_score"]) + 0.5 * max(0.0, res["f1_macro"] - 0.25))
            eligible_scores[res["model_name"]] = skill

    total_skill = sum(eligible_scores.values())
    for res in results:
        if res["model_name"] in eligible_scores and total_skill > 0:
            res["ensemble_weight"] = round(eligible_scores[res["model_name"]] / total_skill, 4)
        else:
            res["ensemble_weight"] = 0.0

    results.sort(key=lambda r: (r["ensemble_weight"], r["f1_macro"]), reverse=True)

    # Fit final active models on full historical supervised dataset for live inference
    trained_bundle = _fit_final_bundle(
        X=X,
        y=y,
        y_ret=y_ret,
        dyn_th=dyn_th,
        evaluations=results,
        ticker=clean_ticker,
        horizon=horizon,
    )

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_version = f"{clean_ticker}_{horizon}_{datetime.now(JKT_TZ).strftime('%Y%m%d_%H%M%S')}"
    trained_bundle["model_version"] = model_version
    joblib.dump(trained_bundle, MODEL_DIR / f"{clean_ticker}_{horizon}.joblib")

    return {
        "ticker": clean_ticker,
        "horizon": horizon,
        "model_version": model_version,
        "samples_used": len(X),
        "walk_forward_folds": len(splits),
        "evaluations": results,
        "optional_models_status": _check_optional_deep_models(),
    }


def _compute_model_metrics(
    model_name: str,
    y_true: np.ndarray,
    probs: np.ndarray,
    y_ret_true: np.ndarray,
    y_ret_pred: np.ndarray,
) -> Dict[str, Any]:
    y_pred = np.argmax(probs, axis=1)
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    rec = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    brier = _multiclass_brier(y_true, probs)

    roc_auc = None
    try:
        if len(np.unique(y_true)) == 3:
            roc_auc = round(float(roc_auc_score(y_true, probs, multi_class="ovr", average="macro")), 4)
    except Exception:
        roc_auc = None

    mae = float(mean_absolute_error(y_ret_true, y_ret_pred))
    rmse = float(np.sqrt(mean_squared_error(y_ret_true, y_ret_pred)))

    # Directional accuracy on non-zero actual returns
    nz_mask = np.abs(y_ret_true) > 1e-6
    dir_acc = (
        float(np.mean(np.sign(y_ret_pred[nz_mask]) == np.sign(y_ret_true[nz_mask])))
        if nz_mask.any()
        else acc
    )

    return {
        "model_name": model_name,
        "accuracy": round(acc, 4),
        "precision_macro": round(prec, 4),
        "recall_macro": round(rec, 4),
        "f1_macro": round(f1, 4),
        "roc_auc_ovr": roc_auc,
        "brier_score": round(brier, 4),
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "directional_accuracy": round(dir_acc, 4),
        "ensemble_weight": 0.0,
        "is_eligible": False,
    }


def _fit_final_bundle(
    X: pd.DataFrame,
    y: pd.Series,
    y_ret: pd.Series,
    dyn_th: pd.Series,
    evaluations: List[Dict[str, Any]],
    ticker: str,
    horizon: str,
) -> Dict[str, Any]:
    """Fit eligible models on full supervised history for out-of-sample forward inference."""
    weights = {e["model_name"]: e["ensemble_weight"] for e in evaluations if e["ensemble_weight"] > 0}
    fitted_models: Dict[str, Any] = {}
    label_maps: Dict[str, Dict[int, int]] = {}

    y_arr = y.to_numpy()
    unique_cls = sorted(np.unique(y_arr))
    cls_ret_means = np.array(
        [float(y_ret[y_arr == c].mean()) if (y_arr == c).any() else 0.0 for c in (0, 1, 2)]
    )

    candidates = _build_candidate_classifiers()
    for m_name, w in weights.items():
        if w <= 0:
            continue
        if m_name == "Linear_Ridge":
            rw = RidgeDirectionWrapper(alpha=5.0)
            rw.fit(X, y, y_ret)
            fitted_models[m_name] = rw
        elif m_name in candidates:
            clf = candidates[m_name]
            if m_name in ("XGBoost", "LightGBM"):
                lmap = {int(c): idx for idx, c in enumerate(unique_cls)}
                imap = {idx: c for c, idx in lmap.items()}
                clf.fit(X, np.array([lmap[int(v)] for v in y_arr]))
                label_maps[m_name] = imap
            else:
                clf.fit(X, y_arr)
            fitted_models[m_name] = clf

    # Feature importance summary from RandomForest or feature std
    feat_means = X.median().to_dict()
    feat_stds = X.std(ddof=0).replace(0, 1.0).to_dict()

    return {
        "ticker": ticker,
        "horizon": horizon,
        "weights": weights,
        "models": fitted_models,
        "label_maps": label_maps,
        "cls_ret_means": cls_ret_means,
        "threshold_ref": float(dyn_th.iloc[-1]),
        "feat_means": feat_means,
        "feat_stds": feat_stds,
    }


def _check_optional_deep_models() -> Dict[str, str]:
    status = {}
    for pkg, desc in (
        ("catboost", "CatBoostClassifier"),
        ("torch", "PyTorch LSTM / GRU / Transformer / DeepLOB"),
        ("statsmodels", "ARIMA / SARIMAX"),
    ):
        try:
            __import__(pkg)
            status[desc] = "AVAILABLE"
        except ImportError:
            status[desc] = "OPTIONAL_DEPENDENCY_NOT_INSTALLED"
    return status


def predict_latest_horizon(
    ticker: str,
    stock_df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
    fundamentals_df: Optional[pd.DataFrame] = None,
    macro_df: Optional[pd.DataFrame] = None,
    news_df: Optional[pd.DataFrame] = None,
    horizon: str = "1d",
) -> Dict[str, Any]:
    """Generate forward-looking probability & expected return using saved trained ensemble."""
    clean_ticker = ticker.strip().upper()
    bundle_path = MODEL_DIR / f"{clean_ticker}_{horizon}.joblib"
    if not bundle_path.exists():
        raise FileNotFoundError(
            f"Model terlatih untuk {clean_ticker} ({horizon}) belum tersedia. Jalankan training terlebih dahulu."
        )

    bundle = joblib.load(bundle_path)
    feat_df = build_point_in_time_features(
        stock_df=stock_df,
        benchmark_df=benchmark_df,
        fundamentals_df=fundamentals_df,
        macro_df=macro_df,
        news_df=news_df,
        timeframe="1d",
    )
    latest_row = feat_df.iloc[[-1]][FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan)
    vol_info = classify_volatility_regime(feat_df)
    pred_vol = vol_info.get("garch_annualized_vol") or vol_info.get("hist_volatility") or 0.25

    weights: Dict[str, float] = bundle["weights"]
    models: Dict[str, Any] = bundle["models"]

    if not weights or not models:
        return {
            "ticker": clean_ticker,
            "horizon": horizon,
            "model_version": bundle.get("model_version", "untrained"),
            "prediction_time": datetime.now(JKT_TZ).isoformat(),
            "prob_bullish": 0.3333,
            "prob_neutral": 0.3334,
            "prob_bearish": 0.3333,
            "expected_return": 0.0,
            "predicted_volatility": round(float(pred_vol), 4),
            "signal_label": "NEUTRAL",
            "confidence": 0.0,
            "top_factors": ["Tidak ada model yang lolos quality gate out-of-sample; sinyal tidak dipaksakan."],
            "data_mode": str(stock_df["data_mode"].iloc[-1]) if "data_mode" in stock_df else "HISTORICAL",
        }

    ens_probs = np.zeros(3, dtype=float)
    ens_ret = 0.0
    total_w = 0.0

    for m_name, w in weights.items():
        model = models.get(m_name)
        if model is None or w <= 0:
            continue
        if m_name == "Linear_Ridge":
            p = model.predict_proba(latest_row, threshold=bundle["threshold_ref"])[0]
            r = float(model.predict_return(latest_row)[0])
        elif m_name in ("XGBoost", "LightGBM"):
            raw_p = model.predict_proba(latest_row)
            imap = bundle["label_maps"][m_name]
            mapped_classes = np.array([imap[i] for i in range(raw_p.shape[1])])
            p = _align_proba_3class(mapped_classes, raw_p)[0]
            r = float(p @ bundle["cls_ret_means"])
        else:
            p = _align_proba_3class(model.classes_, model.predict_proba(latest_row))[0]
            r = float(p @ bundle["cls_ret_means"])

        ens_probs += w * p
        ens_ret += w * r
        total_w += w

    if total_w > 0:
        ens_probs /= total_w
        ens_ret /= total_w

    p_bear, p_neu, p_bull = [round(float(x), 4) for x in ens_probs]
    if p_bull >= max(p_bear, p_neu) and p_bull >= 0.40:
        signal_label = "BULLISH"
    elif p_bear >= max(p_bull, p_neu) and p_bear >= 0.40:
        signal_label = "BEARISH"
    else:
        signal_label = "NEUTRAL"

    confidence = round(float(max(ens_probs) - (1.0 / 3.0)) / (2.0 / 3.0), 4)

    # Explain top active standardized feature drivers
    z_drivers = []
    for col in FEATURE_COLUMNS:
        val = latest_row[col].iloc[0]
        if pd.isna(val):
            continue
        med = bundle["feat_means"].get(col, 0.0)
        sd = bundle["feat_stds"].get(col, 1.0) or 1.0
        z = (float(val) - float(med)) / float(sd)
        z_drivers.append((abs(z), f"{col} (z={z:+.2f})"))
    z_drivers.sort(reverse=True)

    return {
        "ticker": clean_ticker,
        "horizon": horizon,
        "model_version": bundle.get("model_version", "unknown"),
        "prediction_time": datetime.now(JKT_TZ).isoformat(),
        "prob_bullish": p_bull,
        "prob_neutral": p_neu,
        "prob_bearish": p_bear,
        "expected_return": round(float(ens_ret), 6),
        "predicted_volatility": round(float(pred_vol), 4),
        "signal_label": signal_label,
        "confidence": max(0.0, min(1.0, confidence)),
        "top_factors": [desc for _, desc in z_drivers[:5]],
        "data_mode": str(stock_df["data_mode"].iloc[-1]) if "data_mode" in stock_df else "HISTORICAL",
    }
