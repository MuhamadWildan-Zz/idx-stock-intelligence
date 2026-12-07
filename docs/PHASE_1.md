# Dokumentasi Phase 1 — Project Setup & Foundation

## 1. Fungsi Modul
- `backend/app/core/config.py`: Memuat konfigurasi dari `.env` (timezone `Asia/Jakarta`, mata uang `IDR`, `DATABASE_URL`, `REDIS_ENABLED`, `DEFAULT_DATA_MODE`).
- `backend/app/core/logging.py`: Logging terstruktur dengan timestamp lokal `Asia/Jakarta`.
- `backend/app/core/cache.py`: `CacheManager` asinkron yang mendukung Redis dan *fallback* otomatis ke *in-memory TTL store* gratis.
- `backend/app/db/models.py`: Definisi tabel inti `stocks`, `market_ohlcv` (dengan kolom `is_adjusted` dan `data_mode`), serta `system_monitoring_logs`.
- `backend/app/db/session.py`: Engine SQLAlchemy async (`aiosqlite` untuk mode lokal gratis atau `asyncpg` untuk PostgreSQL/TimescaleDB).
- `backend/app/api/v1/health.py`: Endpoint `/health` dan `/api/v1/system/info`.
- `frontend/src/app/page.tsx`: Halaman Dark Mode yang terhubung langsung ke `/health` backend.

## 2. Keterbatasan Phase 1 & Pengembangan Berikutnya
- Belum ada ingestion data pasar aktual (akan dibangun di **Phase 2** menggunakan adapter gratis `yfinance` + `SimulatedStreamAdapter`).
- Di lingkungan tanpa Docker, penyimpanan berjalan di SQLite lokal; saat Docker tersedia, cukup aktifkan `docker compose up -d` dan ubah `DATABASE_URL` ke PostgreSQL/TimescaleDB di `.env`.
