# Dokumentasi Phase 5 — Machine Learning & Prediction Engine

## 1. Fungsi Modul
- `backend/app/ml/features.py`: Menggabungkan fitur OHLCV, indikator teknikal, anomali volume, *market regime* IHSG, makroekonomi (`published_at`), fundamental (`published_at`), dan sentimen berita 7 hari (`published_at`) menggunakan `merge_asof(..., direction="backward")` untuk menjamin **zero future data leakage**. Target 3-kelas (`BEARISH`, `NEUTRAL`, `BULLISH`) menggunakan ambang batas dinamis berbasis volatilitas & estimasi biaya transaksi BEI.
- `backend/app/ml/pipeline.py`: Melakukan *chronological expanding walk-forward validation* (dengan *purge gap*), membandingkan multi-model (`Linear_Ridge`, `LogisticRegression`, `RandomForest`, `HistGradientBoosting`, `SVM_RBF`, `MLP_NeuralNet`, serta `LightGBM`/`XGBoost` jika terpasang), mengkalibrasi probabilitas, menghitung metrik *out-of-sample* (Accuracy, Precision, Recall, F1, ROC-AUC, Brier Score, MAE, RMSE, Directional Accuracy), dan menentukan bobot ensemble berbasis kualitas (tidak memaksakan sinyal jika model gagal melewati *quality gate*).
- `backend/app/api/v1/predictions.py`: Endpoint training, perbandingan model, dan inferensi multi-horizon (`1d`, `5d`).

## 2. Endpoint API Phase 5
- `POST /api/v1/predictions/train/{ticker}?horizon=1d`
- `GET /api/v1/predictions/models/{ticker}?horizon=1d`
- `GET /api/v1/predictions/{ticker}?horizon=1d&auto_train=true`
