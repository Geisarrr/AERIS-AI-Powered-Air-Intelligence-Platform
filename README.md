# AERIS — AI-Powered Air Intelligence Platform

> Intelligence behind the air you breathe.

AERIS adalah platform intelligence kualitas udara yang berfokus pada PM2.5. Platform ini menyatukan data historis, nowcast kualitas udara, monitoring API, forecast PM2.5, anomaly detection, brief, dan attribution agar kondisi udara lebih mudah dipahami dan ditindaklanjuti.

## Status proyek

Backend MVP AERIS telah terintegrasi dengan PostgreSQL/PostGIS dan Redis. Dataset historis utama adalah `dataset_aeris_v3.3_ml_ready.parquet`; dataset tersebut dipakai untuk modelling dan data historis, sedangkan worker ingestion memasukkan kondisi udara terbaru secara berkala.

| Area | Status |
| --- | --- |
| Data historis V3.3 di PostgreSQL | Siap |
| Monitoring, filter, pagination, freshness, provenance | Siap |
| Live ingestion Open-Meteo/CAMS | Siap |
| Forecast PM2.5 dan anomaly API | Siap, aktif setelah histori live mencukupi |
| Alert, brief, attribution API | Siap |
| JWT, role, preference user, preference alert | Siap |
| Redis cache, rate limit, structured logging, health readiness | Siap |
| Test otomatis dan CI image publishing | Siap |
| Frontend dashboard | Belum diintegrasikan; handoff tersedia |
| Pengiriman email/WhatsApp/push alert | Belum dipilih/dihubungkan |
| Deployment server HTTPS | Konfigurasi siap, belum dijalankan ke server eksternal |

`Subscription alert` di AERIS berarti preference pengguna untuk mengikuti alert di suatu stasiun. Ini **bukan** subscription atau payment SaaS.

## Arsitektur

```text
Browser / Next.js
        |
        | REST API
        v
FastAPI backend  <---->  PostgreSQL + PostGIS
        |                         ^
        v                         |
Redis cache/rate limit       V3.3 historical loader
        ^
        |
Live ingestion worker ----> Open-Meteo / CAMS air-quality model
```

Service development berjalan melalui Docker Compose:

- `frontend` — Next.js pada port `3000`.
- `backend` — FastAPI pada port `8000`.
- `ingestion` — worker pengambilan kualitas udara terbaru setiap 15 menit.
- `db` — PostgreSQL 16 + PostGIS pada port host `5433`.
- `redis` — cache dan rate limiting pada port `6379`.

## Fitur backend

### Monitoring dan intelligence PM2.5

- Observasi PM2.5 terkini dan historis per stasiun.
- Filter berdasarkan stasiun, region, sumber, dan waktu; pagination eksplisit.
- Freshness/status stale serta metadata `source`, `recorded_at`, dan `ingested_at`.
- Nowcast terjadwal dari Open-Meteo/CAMS untuk wilayah Jakarta yang dikonfigurasi.
- Forecast PM2.5 untuk horizon 1, 6, 12, 24, dan 48 jam.
- Anomaly rolling z-score, rule-based alert, brief operasional, dan attribution heuristik.

Forecast memerlukan minimal 168 jam histori live yang segar per stasiun. Bila belum cukup, endpoint mengembalikan `503` yang harus ditampilkan frontend sebagai state “model menunggu histori live”, bukan kegagalan aplikasi.

### User dan keamanan

- Register dan login JWT bearer dengan password hash Argon2.
- Role `viewer`, `analyst`, dan `admin`.
- Preference stasiun favorit dan subscription alert per user/stasiun.
- Hanya `analyst`/`admin` yang dapat menulis observasi; hanya `admin` dapat mengelola stasiun dan role.
- Redis fixed-window rate limit, request ID, structured JSON log, cache monitoring, dan readiness check database/Redis.

## Menjalankan development

### 1. Siapkan environment lokal

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

Isi placeholder pada file lokal tersebut. Jangan pernah memasukkan secret asli ke file `*.example`.

### 2. Jalankan service

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose ps
```

Periksa readiness API:

```bash
curl http://localhost:8000/api/health
```

Dokumentasi interaktif tersedia di:

```text
http://localhost:8000/docs
```

### 3. Jalankan test backend

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## API ringkas

Semua endpoint API menggunakan prefix `/api`.

| Area | Endpoint utama |
| --- | --- |
| Stations | `GET /api/stations` |
| Monitoring | `GET /api/air-quality`, `GET /api/air-quality/latest`, `GET /api/air-quality/freshness` |
| Historis | `GET /api/historical?station_id={id}` |
| Intelligence | `GET /api/forecast`, `GET /api/anomaly`, `GET /api/alerts`, `GET /api/brief`, `GET /api/attribution` |
| Auth | `POST /api/auth/register`, `POST /api/auth/token`, `GET /api/auth/me` |
| User settings | `GET|PUT|DELETE /api/users/me/preferences`, `GET|PUT|DELETE /api/users/me/alert-subscriptions` |
| Readiness | `GET /api/health` |

Lihat [MONITORING_API.md](docs/MONITORING_API.md) dan [LIVE_INTELLIGENCE_API.md](docs/LIVE_INTELLIGENCE_API.md) untuk konteks endpoint. Kontrak lengkap dan state frontend ada di [FRONTEND_HANDOFF.md](docs/FRONTEND_HANDOFF.md).

## Frontend handoff

Frontend harus memakai backend sebagai satu-satunya sumber data dan tidak boleh membaca Parquet, Redis, PostgreSQL, atau API provider langsung dari browser.

Prioritas implementasi frontend:

1. Dashboard PM2.5: selector stasiun, kondisi terkini, freshness, chart histori, forecast, alert, anomaly, brief, dan attribution.
2. Login/register serta halaman settings user.
3. Favorit stasiun dan preference alert personal.
4. Empty, stale, `401`, `403`, `429`, dan `503` states yang ramah pengguna.

Detail endpoint, role, payload, dan error state: [FRONTEND_HANDOFF.md](docs/FRONTEND_HANDOFF.md).

## Deployment production

Gunakan konfigurasi berikut untuk deployment:

- [docker-compose.production.yml](docker-compose.production.yml)
- [.env.production.example](.env.production.example)
- [BACKEND_PRODUCTION.md](docs/BACKEND_PRODUCTION.md)

Production Compose menjalankan migrasi sebelum backend dan worker ingestion. Image dijalankan sebagai non-root, backend secara default hanya bind ke `127.0.0.1:8000`, dan harus ditempatkan di belakang reverse proxy/load balancer HTTPS.

GitHub Actions melakukan validasi backend pada pull request/push dan menerbitkan Docker image backend ke GHCR saat push ke branch `main`.

## Struktur proyek

```text
.
├── backend/                 # FastAPI, Alembic, services, tests, Dockerfiles
├── data/                    # Data lokal/hasil pipeline (tidak di-commit)
├── docs/                    # PRD, handoff, kontrak API, panduan production
├── frontend/                # Next.js application
├── ml/models/               # Artefak model lokal (tidak di-commit)
├── pipeline/                # Data cleaning dan feature engineering
├── docker-compose.yml       # Development stack
└── docker-compose.production.yml
```

## Keamanan repository

Repository mengabaikan `.env`, secret, private key/certificate, token, data interim/raw/processed, artefak model, log, dan cache lokal. Commit hanya template aman seperti `.env.example` dan `.env.production.example`.

Sebelum push, periksa perubahan dengan:

```bash
git status
git diff --check
```

Jangan commit credential database, `JWT_SECRET_KEY`, API key provider, token GitHub, service account, dataset mentah, maupun model artifact.
