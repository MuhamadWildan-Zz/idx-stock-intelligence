# Dokumentasi Phase 3 — Market Analysis Engine

## 1. Fungsi Modul
- `backend/app/engines/technical.py`: Menghitung indikator Trend (SMA, EMA, MACD, ADX/+DI/-DI, Parabolic SAR), Momentum (RSI, Stochastic, ROC, Momentum, Williams %R), Volatility (Bollinger Bands, ATR, Historical Volatility, Realized Volatility), dan Volume (OBV, MFI, VWAP, A/D Line, Relative Volume) dengan parameter terkonfigurasi (`TechnicalConfig`) serta konsensus multi-faktor (`summarize_technical_consensus`).
- `backend/app/engines/volatility.py`: Peramalan volatilitas 1-step ke depan menggunakan **GARCH(1,1)** (`arch` dengan fallback *quasi-MLE* NumPy/SciPy) dan klasifikasi rezim volatilitas (`LOW`, `NORMAL`, `HIGH`, `EXTREME`).
- `backend/app/engines/volume_anomaly.py`: Deteksi lonjakan volume (*Z-Score*, *RVOL*, *volume acceleration*) dan divergensi harga-volume (*price up low volume*, *heavy sell volume*).
- `backend/app/engines/price_action.py`: Support/Resistance, Breakout/Breakdown, Gap Up/Down, struktur swing (HH/HL/LH/LL), pola candlestick (Doji, Hammer, Shooting Star, Engulfing), dan sinyal potensi pembalikan tren.
- `backend/app/engines/relative_strength.py`: Perbandingan return 5d/20d/60d terhadap IHSG (`^JKSE`), *peer* satu sektor di DB, dan persentil historis.
- `backend/app/engines/orderflow.py`: Kalkulasi Bid-Ask Spread, OBI, Microprice, OFI, Volume Delta, dan Trade Intensity ketika snapshot L2 Order Book tersedia, serta status transparan `available: false` ketika data L2 tidak tersedia pada feed gratis.

## 2. Endpoint API Phase 3
- `GET /api/v1/analysis/technical/{ticker}`
- `GET /api/v1/analysis/relative-strength/{ticker}`
- `GET /api/v1/analysis/orderflow/{ticker}`
- `POST /api/v1/analysis/orderflow`
