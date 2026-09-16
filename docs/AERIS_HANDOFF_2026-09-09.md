# AERIS — Project Progress & Chat Handoff

Snapshot: **9 September 2026, WIB**
Repository: /Users/geisarrampan/Project/AERIS-AI-Powered-Air-Intelligence-Platform

Dokumen ini merangkum kondisi file dan dataset yang diperiksa pada sesi terakhir.
Dokumen handoff bertanggal 4 September tetap merupakan catatan historis; sejumlah
keterangannya mengenai backend dan archive forecast sudah tidak sesuai kondisi terbaru.

## Addendum — Backend vertical slice, 16 September 2026

Status berikut menggantikan bagian lama yang menyatakan database belum terisi.

- PostgreSQL/PostGIS lokal telah menjalankan migration sampai
  `7c8fd0a1b2e3` dan backend Docker tersedia di `http://localhost:8000`.
- Loader idempotent `backend/scripts/load_v3_3_data.py` memuat **hanya**
  station identity, `datetime_utc`, PM2.5, dan PM10 dari
  `dataset_aeris_v3.3_ml_ready.parquet`; feature ML dan target masa depan tidak
  masuk tabel aplikasi.
- Lima stasiun V3.3 telah masuk ke `stations` dengan geometri SRID 4326 dan
  **62.103** observasi telah masuk ke `air_quality`. Constraint unik
  `station_id + recorded_at` memastikan rerun loader tidak membuat duplikasi.
- Endpoint yang terbukti memakai PostgreSQL nyata: `GET /api/stations`,
  `GET /api/air-quality/latest`, dan `GET /api/historical`. CORS dari
  `http://localhost:3000` juga lolos verifikasi.
- Database lokal sebelumnya berisi satu stasiun uji `JKT001` dengan dua
  observasi. Artefak tersebut tidak dihapus; total database saat addendum ini
  adalah enam stasiun dan 62.105 observasi.

Workflow Docker untuk rerun:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/load_v3_3_data.py
```

`/api/forecast` tetap belum aktif karena inference harus memakai feature builder
221-kolom yang identik dengan notebook Kaggle; jangan menggunakan endpoint itu
untuk mengklaim forecast sudah tersedia.

## 1. Tujuan proyek

AERIS — AI Powered Air Intelligence Platform — adalah platform informasi kualitas
udara Jakarta. Alur produk yang dituju:

Monitor → Predict → Explain → Personalize → Act

Target pengembangan meliputi monitoring polusi, prakiraan PM2.5, deteksi anomali,
penjelasan SHAP, dan penyajian hasil melalui FastAPI serta frontend Next.js.
Kapabilitas tersebut memiliki tingkat penyelesaian berbeda; jangan menganggap
semua sudah tersedia hanya karena folder atau nama modelnya sudah dibuat.

## 2. Status aktual

| Area | Status yang sudah terverifikasi | Pekerjaan yang tersisa |
|---|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind; halaman awal bawaan masih digunakan | Dashboard AERIS, peta, grafik, koneksi API |
| Backend | FastAPI, settings, async SQLAlchemy session, central router, CRUD Station | Integration test database nyata dan fitur produk lainnya |
| Database | Konfigurasi PostgreSQL/PostGIS, model Station, file migrasi stations tersedia | Penerapan migrasi dan isi database belum diverifikasi pada handoff ini |
| Redis | Service dan URL konfigurasi tersedia | Cache/queue aplikasi belum diimplementasikan |
| Data | Dataset aktif V3.2 dan archive historical forecast tersedia | Kualitas temporal dan validitas ketersediaan forecast perlu ditangani |
| ML | Spesifikasi notebook dan draft penyusunan tersedia di lokasi sementara | Notebook final, training, evaluasi, SHAP, Isolation Forest, model export |
| Integrasi | Registrasi route Station berhasil diimpor | Alur frontend → API → database → ML belum dibuktikan end-to-end |

CRUD Station telah diperiksa pada sesi sebelumnya menggunakan database session
tiruan, melewati route, service, dan repository yang sebenarnya. Import aplikasi
dan daftar route diperiksa kembali untuk handoff ini. Hal tersebut tidak sama
dengan pengujian persistensi pada PostgreSQL yang hidup.

## 3. Tree folder aktual

Tree berikut menampilkan file utama; dependency, cache, file environment,
arsip besar, dan sebagian file __init__.py disembunyikan agar mudah dibaca.
Keterangan placeholder berarti file/folder memang ada tetapi belum berisi
implementasi fitur.

~~~text
AERIS-AI-Powered-Air-Intelligence-Platform/
├── frontend/
│   ├── app/
│   │   ├── page.tsx                 # Halaman awal; masih template Next.js
│   │   ├── layout.tsx               # Layout utama aplikasi
│   │   ├── globals.css              # Styling global
│   │   └── favicon.ico
│   ├── public/                      # Aset statis, masih aset template
│   ├── package.json
│   ├── package-lock.json
│   ├── next.config.ts
│   ├── tsconfig.json
│   ├── eslint.config.mjs
│   ├── postcss.config.mjs
│   ├── AGENTS.md
│   ├── CLAUDE.md
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point
│   │   ├── core/
│   │   │   └── config.py            # Settings dari environment
│   │   ├── db/
│   │   │   ├── base.py              # SQLAlchemy declarative base
│   │   │   └── session.py           # Async engine/session dan get_db()
│   │   ├── models/
│   │   │   ├── station.py           # Model Station sudah diimplementasikan
│   │   │   ├── air_quality.py       # Placeholder
│   │   │   ├── weather.py           # Placeholder
│   │   │   ├── forecast.py          # Placeholder
│   │   │   ├── anomaly.py           # Placeholder
│   │   │   └── alert.py             # Placeholder
│   │   ├── repositories/
│   │   │   └── station.py           # Operasi database Station
│   │   ├── services/
│   │   │   └── station.py           # Service Station
│   │   └── api/
│   │       ├── router.py            # Central API router
│   │       ├── stations/
│   │       │   ├── route.py         # Lima operasi CRUD Station
│   │       │   └── schema.py        # Create, Update, Response
│   │       ├── air_quality/         # Placeholder route/schema
│   │       ├── historical/          # Placeholder route/schema
│   │       ├── forecast/            # Placeholder route/schema
│   │       ├── anomaly/             # Placeholder route/schema
│   │       ├── attribution/         # Placeholder route/schema
│   │       ├── alerts/              # Placeholder route/schema
│   │       ├── brief/               # Placeholder route/schema
│   │       └── health/              # Placeholder; /health ada di main.py
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 1a94b71904bb_create_stations_table.py
│   ├── alembic.ini
│   ├── requirements.txt
│   └── Dockerfile
├── data/
│   ├── raw/
│   │   ├── openaq/
│   │   ├── openmeteo/
│   │   ├── openmeteo_enriched/
│   │   └── ispu/
│   ├── interim/
│   │   ├── weather_forecast_raw_chunks/
│   │   ├── weather_forecast_historical_raw.state.json
│   │   ├── weather_forecast_historical.state.json
│   │   └── weather_forecast_historical.partial.csv
│   └── processed/
│       ├── dataset_aeris_v3.2_forecast_ready.parquet   # DATASET AKTIF
│       ├── weather_forecast_historical_raw.parquet    # Archive forecast
│       ├── aeris_v3_missing_report.csv
│       ├── weather_enriched_master.parquet
│       ├── ispu_master.parquet
│       ├── dataset_openaq_all.csv
│       ├── dataset_aeris_final.csv
│       ├── dataset_aeris_final_merged_all.csv
│       ├── dataset_aeris_v3_forecast_ready.parquet
│       ├── dataset_aeris_v3_forecast_ready_clean.parquet
│       └── weather_forecast_historical.parquet
├── ml/                              # Belum ada notebook/model final
├── pipeline/
│   ├── fetch/
│   │   ├── openaq_historical.py
│   │   ├── process_openaq.py
│   │   ├── openmeteo_historical.py
│   │   ├── weather_enrichment.py
│   │   ├── fetch_aeris_historical_weather_forecasts.py
│   │   ├── ispu.py
│   │   ├── ispu_resume.py
│   │   ├── merge_data.py
│   │   └── osm_features.py
│   └── clean/
│       ├── merge_aeris_all_by_station.py
│       ├── build_aeris_v3_forecast_features.py
│       ├── build_aeris_v3_forecast_features_v2.py
│       ├── clean_aeris_v3_forecast_dataset.py
│       ├── validate_locations.py
│       └── explore/
│           └── test.py
├── docs/
│   ├── AERIS_PROGRESS_HANDOFF.md     # Snapshot lama
│   ├── BACKEND_PROGRESS_HANDOFF.md   # Snapshot lama
│   └── AERIS_HANDOFF_2026-09-09.md   # Handoff ini
├── reports/
├── docker-compose.yml
└── README.md
~~~

## 4. Fungsi tiap bagian

**frontend/** adalah lapisan antarmuka pengguna. Nantinya menampilkan pilihan
stasiun, kualitas udara, grafik historis, prediksi, anomali, dan penjelasan model.
Implementasi saat ini masih halaman awal Next.js; belum terdapat dashboard AERIS.

**backend/** menyediakan API dan menjalankan aturan aplikasi. route.py menerima
request dan membentuk response, schema.py memvalidasi input/output, service
menangani operasi aplikasi, repository menangani akses database, dan model
memetakan tabel. Modul selain Station masih placeholder.

**data/raw/** menyimpan sumber hasil pengambilan data. **data/interim/** menyimpan
hasil antara, chunk forecast, dan state untuk melanjutkan pengambilan yang
terputus. **data/processed/** menyimpan tabel hasil pengolahan; input ML aktif
adalah dataset_aeris_v3.2_forecast_ready.parquet.

**pipeline/** berisi proses pengambilan, penggabungan, pembersihan, dan pembuatan
fitur dataset. pipeline/clean/explore/test.py saat ini hanya membaca archive
forecast dan menampilkan beberapa kolom waktunya; file tersebut bukan test suite.

**ml/** ditujukan untuk eksperimen dan engine prediksi: quality audit, feature
engineering, pelatihan, tuning, evaluasi, deteksi anomali, SHAP, dan ekspor model.
Foldernya sudah ada, tetapi belum memiliki file notebook atau artefak model.

**docker-compose.yml** mendefinisikan frontend, backend, PostgreSQL/PostGIS,
dan Redis. Port host yang dikonfigurasi: frontend 3000, backend 8000,
PostgreSQL 5433 → container 5432, dan Redis 6379. Status container berjalan
tidak diperiksa dalam handoff ini.

## 5. Backend Station yang sudah dikerjakan

Alur aktual:

main.py → api/router.py → api/stations/route.py → StationService
→ StationRepository → SQLAlchemy AsyncSession → Database

| Method | Endpoint | Perilaku |
|---|---|---|
| GET | / | Status dasar aplikasi |
| GET | /health | Respons statis healthy; bukan pemeriksaan DB/Redis |
| GET | /api/stations | Daftar Station melalui StationService |
| GET | /api/stations/{station_id} | Detail Station; 404 jika tidak ditemukan |
| POST | /api/stations | StationCreate → Station → service.create_station() |
| PUT | /api/stations/{station_id} | Update field yang dikirim dan non-null |
| DELETE | /api/stations/{station_id} | Hapus Station; 204 tanpa body jika berhasil |

GET by ID, PUT, dan DELETE mengembalikan 404 dengan detail "Station not found"
ketika station tidak ada. Response list/detail/create/update menggunakan
StationResponse. POST mempertahankan status default 200 dari implementasi awal.

Skema yang tersedia: StationCreate, StationUpdate, StationResponse.
Model Station mempunyai id, code, name, region, latitude, longitude, geom
opsional, dan created_at. File migrasi awal stations sudah ada, tetapi status
applied-nya tidak diverifikasi pada sesi ini.

Syntax, imports, route registration, dan perilaku CRUD dengan mocked database
session sudah diperiksa. Belum ada klaim integration test PostgreSQL nyata.

## 6. Dataset yang dipakai sekarang

Input utama:

data/processed/dataset_aeris_v3.2_forecast_ready.parquet

| Pemeriksaan | Hasil |
|---|---:|
| Baris | 62.103 |
| Kolom | 97 |
| Stasiun | 5 |
| Waktu minimum | 2024-01-01 00:00 UTC |
| Waktu maksimum | 2026-08-29 00:00 UTC |
| Duplicate target_name + datetime_utc | 0 |
| PM2.5 kosong pada baris yang ada | 0 |
| Kolom weather forecast | 55 = 11 variabel × 5 horizon |

PM2.5 tidak kosong pada baris yang tersedia bukan berarti semua jam tersedia.
Dataset memiliki banyak gap timestamp dan coverage antarstasiun tidak merata.

| Stasiun | Baris | Observasi terakhir, UTC |
|---|---:|---|
| Bunderan HI / US Embassy | 11.741 | 2026-08-26 05:00 |
| Jagakarsa | 14.471 | 2025-11-22 13:00 |
| Jatinegara | 6.755 | 2024-11-12 19:00 |
| Kebon Jeruk | 15.805 | 2025-11-04 20:00 |
| Kelapa Gading | 13.331 | 2026-08-29 00:00 |

Kolom utama meliputi datetime_utc, target_region, target_name, target_lat,
target_lon, pm25, pm10, observed weather, enriched weather, ISPU context,
dan forecast weather untuk +1h, +6h, +12h, +24h, +48h.

Contoh nama forecast sebenarnya:
temperature_2m_forecast_24h, relative_humidity_2m_forecast_24h,
wind_speed_10m_forecast_24h, boundary_layer_height_forecast_24h.

Archive pendukung data/processed/weather_forecast_historical_raw.parquet
sudah tersedia dengan **1.202.310 baris**. Ini memperbarui snapshot lama
yang menyatakan archive tersebut belum ada.

## 7. Temuan penting sebelum training

**Kelengkapan validasi.** Split yang diminta adalah train 2024–2025,
validation Januari–Mei 2026, test Juni–Agustus 2026. Pada input sekarang,
validation hanya mempunyai 19 baris sumber. Pasangan observasi origin/target
dengan selisih tepat sesuai horizon dan tetap di periode validasi:

| Horizon | Pasangan validasi |
|---|---:|
| +1h | 2 |
| +6h | 0 |
| +12h | 0 |
| +24h | 0 |
| +48h | 0 |

Jangan mengklaim tuning atau evaluasi model berhasil memakai split tersebut.
Lengkapi data atau tetapkan revisi tanggal secara eksplisit; jangan memakai
random split atau mengisi label masa depan untuk melewati kendala ini.

**Lag dan target.** groupby(station).shift(h) hanya berarti h jam jika indeks
stasiun sudah merupakan grid hourly yang benar. Reindex per stasiun atau
gunakan exact timestamp joins. Jam yang kosong harus tetap dapat diaudit.

**Ketersediaan forecast.** Builder build_aeris_v3_forecast_features_v2.py
memilih run berdasarkan forecast_run_initialized_utc <= origin, lalu tidak
menyertakan metadata ketersediaan pada ready table. Archive memiliki
forecast_available_utc; fetcher memakai asumsi delay 6 jam. Run yang sudah
diinisialisasi belum tentu sudah tersedia saat prediksi.

Untuk fitur model, lakukan as-of selection dengan:

- forecast_run_initialized_utc <= forecast_available_utc <= origin;
- forecast_valid_utc = origin + horizon;
- identitas station/region sesuai;
- asumsi publication delay disimpan sebagai metadata.

Tanpa provenance yang memadai, jangan diam-diam memakai kolom forecast lama.

**Outlier dan sumber.** Polusi ekstrem harus dipertahankan dan ditandai.
Threshold statistik, imputer, encoder, dan model anomaly harus belajar
dari training saja. Audit pula lineage imputasi dataset lama dan semantik
ISPU; jangan langsung menyamakan nilai ISPU dengan concentration PM2.5.

## 8. Pekerjaan ML yang diminta dan belum selesai

Nama notebook yang diminta:

ml/AERIS_V3_PM25_FORECAST_ENGINE.ipynb

Path di atas adalah **target output**, bukan file yang sudah ada.
Penyusunan belum menghasilkan notebook final dan belum ada model terlatih.

Spesifikasi terbaru berisi 20 bagian:

00 configuration/upload/environment; 01 profiling; 02 quality audit;
03 cleaning flags; 04 outlier flags/score; 05 EDA; 06 feature engineering;
07 target generation; 08 chronological split; 09 persistence baseline;
10 XGBoost baseline; 11 importance; 12 Optuna per horizon;
13 final train + validation; 14 test evaluation; 15 SHAP;
16 Isolation Forest; 17 predict_pm25_forecast(); 18 model export;
19 experiment summary.

Fungsi utama ML yang dituju:

| Komponen | Fungsi |
|---|---|
| Feature engineering | Kalender, lag 1/3/6/12/24/48h, rolling, trend, interaksi cuaca, available forecast |
| XGBoost | Lima model langsung untuk prediksi PM2.5 per horizon |
| Optuna | Mencari parameter terbaik menggunakan validation RMSE |
| SHAP | Menjelaskan pengaruh fitur secara global dan per prediksi |
| Isolation Forest | Menandai observasi yang tidak biasa; bukan diagnosis sumber polusi |
| predict_pm25_forecast() | Mengembalikan lima prediksi dan faktor SHAP untuk station/waktu tertentu |
| Model export | Menyimpan model dan kontrak fitur untuk integrasi FastAPI berikutnya |

Artefak yang direncanakan, **belum dibuat**:

- models/xgb_pm25_1h.pkl, xgb_pm25_6h.pkl, xgb_pm25_12h.pkl,
  xgb_pm25_24h.pkl, xgb_pm25_48h.pkl.
- models/isolation_forest.pkl.
- models/shap_explainer.pkl.
- models/feature_list.json.
- models/model_config.json.
- Laporan quality, feature importance, parameter tuning, dan evaluasi.

Catatan melanjutkan pekerjaan lokal:

- Draft generator belum selesai: /private/tmp/build_aeris_notebook.py;
  draft mencakup bagian sampai final training, belum seluruh bagian akhir.
- Helper forecast sementara: /private/tmp/aeris_forecast_cell.py.
- Keduanya bukan artefak repository dan belum tervalidasi end-to-end.
- Teks request terbaru berada di
  /Users/geisarrampan/.codex/attachments/7097d76e-9418-4f30-a1a8-fefb1736af3a/pasted-text.txt.
- Instalasi dependency validasi lokal belum berhasil lengkap: percobaan
  download timeout dan percobaan berikutnya gagal membangun llvmlite.
  Jangan menganggap notebook telah dieksekusi atau dependency siap.

## 9. Aturan kerja dan langkah berikutnya

Pertahankan struktur folder yang ada. Backend tetap mengikuti route → service
→ repository → database. Jangan melakukan query database langsung dari route.
Jangan mengubah model, migrasi, atau konfigurasi database hanya untuk
menyelesaikan notebook.

Perubahan backend terbaru masih mencakup file modified dan folder untracked
seperti repositories, services, dan alembic/versions. Baca git status sebelum
mengedit; jangan reset, menghapus, atau menimpa progres pengguna.
data/raw dan data/processed diabaikan Git. Keberadaan file lokal tidak menjamin
file tersebut ikut clone; dataset perlu disediakan di Colab secara terpisah.

Urutan lanjut yang sesuai permintaan terbaru:

1. Baca handoff ini dan request notebook terbaru.
2. Periksa kembali schema dan coverage V3.2.
3. Selesaikan notebook Colab di ml/ dengan quality gate yang jujur terhadap
   kekurangan validation data dan provenance forecast.
4. Verifikasi seluruh alur notebook pada data yang memadai. Jika memakai
   fixture sintetis untuk smoke test, labeli hasilnya dan jangan menyebutnya
   performa AERIS pada dataset asli.
5. Setelah data dan eksperimen valid, hasilkan model serta artefak SHAP/anomaly.
6. Lanjutkan integrasi inference FastAPI dan dashboard sebagai pekerjaan berikutnya.

## 10. Prompt siap salin untuk chat baru

Saya melanjutkan proyek AERIS — AI Powered Air Intelligence Platform.
Baca docs/AERIS_HANDOFF_2026-09-09.md dan periksa repository serta git status.
Jangan restructure folder atau menghapus perubahan/untracked files.

Frontend berada di frontend/app dan masih template Next.js. Backend FastAPI
sudah memiliki CRUD Station melalui route → service → repository → database.
Fitur backend lain masih placeholder. CRUD sudah diperiksa dengan mocked
database session; jangan menganggap integration test PostgreSQL telah selesai.

Dataset aktif adalah data/processed/dataset_aeris_v3.2_forecast_ready.parquet:
62.103 baris, 97 kolom, 5 stasiun, 2024-01-01–2026-08-29 UTC.
Kolom identitasnya target_name dan datetime_utc; target ML pm25.

Tugas yang belum selesai adalah membuat notebook Colab
ml/AERIS_V3_PM25_FORECAST_ENGINE.ipynb dengan forecasting +1/6/12/24/48h,
persistence baseline, XGBoost, Optuna, SHAP, Isolation Forest, fungsi
predict_pm25_forecast(), dan ekspor model untuk integrasi FastAPI.
Folder ml masih belum berisi notebook atau model final.

Perhatikan dua kendala: validation Januari–Mei 2026 hanya 19 source rows
dan pasangan validasi exact-hour adalah 2/0/0/0/0; forecast V3.2 juga belum
memeriksa forecast_available_utc. Jangan membuat hasil training palsu,
random split, membuang outlier, atau membocorkan data masa depan.
Pertahankan tanggal split yang diminta sampai ada keputusan revisi eksplisit.
Lanjutkan pekerjaan dari kondisi nyata yang dijelaskan dalam handoff.
