# Dokumentasi Phase 4 — Fundamental, Macro & News Sentiment Analysis

## 1. Fungsi Modul
- `backend/app/data_providers/fundamental_provider.py`: Pengambil laporan keuangan & *corporate actions* (dividen, split) gratis via `yfinance` dengan konservasi lag publikasi `published_at` (+90 hari setelah `period_end` bila tanggal rilis eksak tidak tersedia) untuk mencegah *look-ahead bias*.
- `backend/app/engines/fundamental.py`: Analisis pertumbuhan YoY pendapatan & laba, margin (Gross/Operating/Net), ROE, ROA, DER, Current Ratio, PER, PBV, kualitas arus kas (OCF/FCF), skor kesehatan fundamental, dan perbandingan median *peer* dalam sektor IDX yang sama.
- `backend/app/data_providers/macro_provider.py` & `backend/app/engines/macro.py`: Pengambil data makro/komoditas gratis (`USD_IDR`, `OIL_BRENT`, `GOLD`, `COPPER`, `VIX`, `US_10Y`, `SP500`) + input manual pengumuman resmi BI/BPS dengan `published_at` eksplisit, serta perhitungan korelasi & beta sensitivitas per saham.
- `backend/app/data_providers/news_provider.py` & `backend/app/engines/sentiment.py`: Pengumpul RSS berita keuangan legal (Antara Ekonomi, CNBC Indonesia, Yahoo Finance RSS) dengan pipeline NLP dwibahasa (ID/EN): deteksi sentimen (`POSITIVE`/`NEGATIVE`/`NEUTRAL`), skor kepercayaan, ekstraksi event (`EARNINGS`, `DIVIDEND`, `SUSPENSION`, `M&A`, dll.), pengenalan ticker/nama emiten, deduplikasi URL (`url_hash`), serta deteksi berita lama yang kembali viral (`content_hash` + Jaccard similarity).

## 2. Endpoint API Phase 4
- `POST /api/v1/fundamentals/ingest/{ticker}` & `GET /api/v1/fundamentals/{ticker}`
- `POST /api/v1/macro/ingest`, `GET /api/v1/macro/indicators`, & `GET /api/v1/macro/sensitivity/{ticker}`
- `POST /api/v1/news/ingest` & `GET /api/v1/news`
