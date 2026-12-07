# Dokumentasi Phase 2 — Data Collection & Data Engineering

## 1. Fungsi Modul
- `backend/app/data_providers/base.py`: Interface `BaseMarketAdapter` dan skema `OHLCVRecord` / `QuoteTick` dengan label eksplisit `DataMode` (`REALTIME`, `DELAYED`, `HISTORICAL`, `SIMULATED`).
- `backend/app/data_providers/yfinance_adapter.py`: Adapter gratis untuk saham IDX (`.JK`) dan IHSG (`^JKSE`) yang memisahkan `close` (raw) dan `adj_close` (`auto_adjust=False`).
- `backend/app/data_providers/simulated_adapter.py`: Adapter simulasi 24/7 untuk menguji WebSocket streaming di luar jam bursa BEI.
- `backend/app/services/validation.py`: Validasi integritas OHLC, penghapusan duplikat, dan deteksi *stale data*.
- `backend/app/services/ingestion.py`: Seeding 20 emiten/indeks IDX awal serta penyimpanan historis OHLCV dan log monitoring.
- `backend/app/api/v1/market.py` & `ws.py`: Endpoint REST (`/api/v1/market/stocks`, `/ingest/{ticker}`, `/ohlcv/{ticker}`, `/quote/{ticker}`, `/monitoring/logs`) dan WebSocket (`/ws/market/{ticker}`).

## 2. Keterbatasan Sumber Gratis
- `yfinance` bersifat *delayed* (~15–20 menit) / *End-of-Day* dan tidak menyediakan Level 2 Order Book. Oleh karena itu sistem selalu menandainya sebagai `DELAYED` atau `HISTORICAL`.
