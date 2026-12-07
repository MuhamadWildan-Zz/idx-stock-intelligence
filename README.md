# IDX Real-Time Stock Market Analysis & Intelligence System

Sistem analisis pasar saham modular untuk **Bursa Efek Indonesia (IDX / BEI)** (`Asia/Jakarta`, `IDR`), dirancang dengan **100% stack gratis/open-source** untuk mode lokal dan siap ditingkatkan ke mode produksi Docker (TimescaleDB + Redis) serta adapter data real-time berlisensi.

## Fitur Stack Gratis (Mode Lokal)
- **Database:** SQLite (`sqlite+aiosqlite`) otomatis untuk pengembangan lokal tanpa Docker, dengan skema SQLAlchemy 2.0 yang kompatibel penuh dengan **PostgreSQL + TimescaleDB** (via `docker-compose.yml`).
- **Cache:** In-memory TTL cache otomatis ketika Redis tidak aktif, dengan antarmuka identik ke **Redis** ketika diaktifkan.
- **Data Mode Transparan:** Sistem memisahkan secara eksplisit mode `DELAYED`, `HISTORICAL`, `SIMULATED`, dan `REALTIME` (tidak pernah mengklaim data gratis tertunda sebagai real-time).

## Struktur Folder (Phase 1)
```text
idx-stock-intelligence/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── docs/
│   └── PHASE_1.md
├── backend/
│   ├── .env
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        # config, logging, cache (Redis + In-Memory fallback)
│   │   ├── db/          # async SQLAlchemy session & models
│   │   └── api/v1/      # health & system info endpoints
│   └── tests/
│       └── test_phase1_foundation.py
└── frontend/
    ├── package.json
    └── src/app/         # Next.js Dark Mode skeleton
```

## Cara Menjalankan (Mode Gratis Lokal)

### 1. Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
Endpoint verifikasi:
- Health Check: `http://localhost:8000/health`
- System Info: `http://localhost:8000/api/v1/system/info`
- Swagger UI: `http://localhost:8000/docs`

### 2. Pengujian Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 3. Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```
Akses dashboard di `http://localhost:3000`.
