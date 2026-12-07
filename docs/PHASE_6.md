# Dokumentasi Phase 6 — Scoring, Stock Scanner, Risk Management & Alerts

## 1. Fungsi Modul
- `backend/app/engines/scoring.py`: Penilaian saham 10 kategori ortogonal (Technical Trend, Momentum, Volume, Liquidity, Order Flow, Fundamental, Sentiment, Market Condition, Volatility Risk, AI Prediction) tanpa *double counting* indikator berkorelasi, dilengkapi *Data Quality Score* dan penjelasan faktor paling berpengaruh.
- `backend/app/engines/risk.py`: Evaluasi risiko 7 dimensi (Volatility, Liquidity, Drawdown, Overnight Gap, News Event, Sector Concentration, Market-Wide Risk), VaR 95% 1-hari, interval kepercayaan 95%, serta peringatan otomatis jika kualitas data rendah atau volatilitas ekstrem.
- `backend/app/engines/screener.py`: Pemindai 12 kategori + `COMPOSITE_RANKING` yang mengecualikan saham tidak likuid atau datanya kurang (`exclude_illiquid=true`).
- `backend/app/services/alerts.py`: Evaluasi kondisi alert (lonjakan harga, volume spike, breakout/breakdown, pergeseran sentimen, volatilitas ekstrem, sinyal AI, data stale) dengan penyimpanan dashboard & pengiriman opsional gratis ke **Telegram Bot API** (melalui `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`).

## 2. Endpoint API Phase 6
- `GET /api/v1/scores/{ticker}`
- `GET /api/v1/risk/{ticker}`
- `GET /api/v1/screener?category=COMPOSITE_RANKING&exclude_illiquid=true`
- `GET /api/v1/market/overview`
- `POST /api/v1/alerts/evaluate/{ticker}`, `GET /api/v1/alerts`, `POST /api/v1/alerts/{alert_id}/ack`
