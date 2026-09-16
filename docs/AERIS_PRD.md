# AERIS — AI-Powered Air Intelligence Platform

**Know Your Air. Protect Your Day.**

## 1. Latar Belakang & Objektif

AERIS adalah platform berbasis Artificial Intelligence, Machine Learning, dan Geospatial Intelligence yang dirancang untuk memantau, memprediksi, dan menganalisis kualitas udara dengan **PM2.5 sebagai fokus utama**, di Jakarta Metropolitan Area.
AERIS tidak hanya menampilkan kondisi kualitas udara, tetapi mengubah data lingkungan menjadi *actionable insights* yang dapat membantu pengguna mengambil keputusan terkait aktivitas dan paparan polusi.
Sistem mengintegrasikan:

- data PM2.5 dan kualitas udara pendukung;
- data cuaca;
- data geospasial;
- data historis.

Kemudian data diproses menggunakan Machine Learning untuk menghasilkan:

- PM2.5 monitoring.
- PM2.5 forecasting 1–48 jam.
- Pollution anomaly detection.
- Pollution source analysis.
- Health-based recommendations.
- Explainable AI insights.

AERIS mendukung:

- SDG 3 — Good Health and Well-being
- SDG 11 — Sustainable Cities and Communities

## 2. Ruang Lingkup Geografis & Data

**Target Wilayah**
Fokus awal:

- Jakarta Pusat
- Jakarta Selatan
- Jakarta Barat
- Jakarta Timur
- Jakarta Utara

Pengembangan selanjutnya dapat mencakup: Bogor, Depok, Tangerang, Bekasi (Jabodetabek).

## 3. Target Pengguna

- **Komuter:** Mendapatkan informasi kualitas udara real-time dan peringatan dini di wilayah aktivitas mereka.
- **Outdoor Activity Users (runner, cyclist, walker, outdoor worker):** Mendapatkan forecast dan smart alert untuk membantu menentukan kondisi udara sebelum beraktivitas di luar ruangan.
- **Masyarakat Umum:** Mendapatkan informasi kualitas udara yang sederhana dan mudah dipahami.
- **Keluarga:** Mendapatkan peringatan dan rekomendasi kesehatan berdasarkan kondisi udara terkini.
- **Technical Users:** Mendapatkan forecasting, anomaly detection, pollution source attribution (SHAP-based insights), dan environmental insights.

## 4. Sumber Data

| **Sumber**             | **Data**                                                                |
| ---------------------- | ----------------------------------------------------------------------- |
| **OpenAQ / IQAir**     | PM2.5 sebagai target utama; PM10, AQI, dan monitoring stations sebagai konteks |
| **BMKG Open Data**     | Temperature, humidity, rainfall, wind, atmospheric conditions           |
| **OpenStreetMap**      | Geographic reference data                                               |
| **Historical Dataset** | Historical environmental data (untuk training model & korelasi anomali) |

## 5. Fitur Utama

| **No.** | **Fitur**                                  | **Deskripsi**                                                                                          |
| ------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| 1       | **Live Spatio-Temporal Map & AQI Monitor** | Peta interaktif kondisi PM2.5 dengan AQI dan monitoring station.                                      |
| 2       | **Forecasting Dashboard**                  | Prediksi PM2.5 untuk horizon 1, 6, 12, 24, dan 48 jam menggunakan XGBoost.                            |
| 3       | **Smart Alert & Health Recommendations**   | Peringatan otomatis ketika kondisi udara memburuk serta rekomendasi tindakan.                          |
| 4       | **Pollution Event Detection**              | Mendeteksi lonjakan/anomali kualitas udara yang tidak normal dan menghubungkannya dengan faktor cuaca. |
| 5       | **Pollution Source Attribution**           | Menggunakan SHAP untuk menjelaskan faktor yang berkontribusi terhadap prediksi.                        |
| 6       | **AI Air Quality Brief**                   | Ringkasan otomatis mengenai kondisi, forecast, faktor penyebab, dan rekomendasi.                       |

## 6. AERIS Air Intelligence Engine

Core intelligence AERIS menggunakan alur:
Environmental Data → Data Processing → Machine Learning → AERIS Intelligence Engine → Insights → Recommendations → User Action

- **Monitor** → What is happening?
- **Predict** → What will happen?
- **Explain** → Why is it happening?
- **Personalize** → How does it affect me? (melalui Smart Alert & Recommendations)
- **Recommend** → What should I do?

## 7. Pollution Event Detection

AERIS mendeteksi perubahan PM2.5 yang tidak normal.
Contoh:
PM2.5: 42 µg/m³ ↓ 58 µg/m³ ↓ 97 µg/m³
Sistem kemudian melakukan korelasi dengan:

- wind;
- rainfall;
- humidity;
- temperature;
- monitoring stations;
- historical patterns.

## 8. Pollution Source Attribution

SHAP digunakan untuk mengetahui faktor yang memengaruhi prediksi.
Contoh:
**PM2.5 Prediction: 81 µg/m³**

- Wind Speed: +31%
- Traffic / Urban Activity: +24% *(Sebagai pengganti faktor api, bisa menggunakan proxy waktu sibuk/lokasi)*
- Humidity: +13%
- Temperature: +11%
- Rainfall: +8%
- Other: +13%

## 9. Machine Learning

- **Forecasting:** XGBoost Regressor
  - *Target MVP:* PM2.5 pada horizon +1, +6, +12, +24, dan +48 jam.
  - *Features:* historical PM2.5, PM10 sebagai fitur pendukung bila tersedia, temperature, humidity, wind speed, rainfall, pressure, time, day, spatial features, dan weather forecast yang tersedia pada waktu prediksi.
- **Anomaly Detection:** Isolation Forest
- **Explainable AI:** SHAP untuk menjelaskan prediksi PM2.5.
- **ML Utilities:** Scikit-learn

### 9.1 Batasan MVP Model

- PM2.5 adalah satu-satunya target model pada MVP AERIS.
- PM10 tidak diprediksi pada fase awal; nilainya hanya dipertahankan sebagai observasi atau fitur pendukung jika kualitas dan ketersediaan datanya memadai.
- Setiap horizon PM2.5 harus dievaluasi dengan split waktu yang eksplisit, tanpa random split atau penggunaan fitur masa depan.
- Model hanya dapat dipromosikan ke API produk setelah metrik, feature schema, data version, dan artefaknya tersimpan serta dapat direproduksi.

## 10. Frontend Architecture

**Next.js + React + TypeScript**
Bertanggung jawab terhadap: landing page, dashboard, interactive map, charts, user profile, alerts, responsive interface.

- **UI Stack:** Tailwind CSS, shadcn/ui, Lucide React, Framer Motion
- **Visualization:** Mapbox GL JS, Recharts
- **Target desain:** Modern + Clean + Data-driven + Responsive + Premium

## 11. Backend Architecture

**FastAPI**
Menjadi API layer antara frontend, database, dan ML engine.
Contoh Endpoints:

- GET /api/air-quality
- GET /api/forecast
- GET /api/stations
- GET /api/historical
- GET /api/alerts
- GET /api/attribution
- GET /api/brief

**Pydantic:** request/response validation, API schema, serialization.

## 12. Database

- **PostgreSQL:** Menyimpan users, observasi PM2.5 dan data pendukung, weather, stations, PM2.5 forecasts, alerts, preferences, historical data.
- **PostGIS:** Menangani coordinates, points, polygons, affected areas, spatial queries.

## 13. Data Processing

- **Polars:** ingestion, cleaning, transformation, aggregation, feature engineering.
- **Pandas:** Digunakan jika diperlukan oleh library ML tertentu.

## 14. Geospatial Technology

| **Teknologi**    | **Fungsi**            |
| ---------------- | --------------------- |
| **GeoPandas**    | Spatial analysis      |
| **Shapely**      | Geometry manipulation |
| **PostGIS**      | Spatial database      |
| **Mapbox GL JS** | Interactive map       |

## 15. Cache

**Redis** digunakan untuk caching: AQI, weather, forecast, geospatial data.
External APIs → Redis → FastAPI → Next.js

## 16. Data Pipeline

**Prefect**
Fetch → Validate → Clean → Transform → Store → Feature Engineering → Prediction → Anomaly Detection → Alert

## 17. MLOps

- **MLflow:** experiment tracking, metrics, parameters, model versioning, model registry.
- **DVC:** dataset versioning, reproducibility, dataset tracking.

## 18. Testing

- **Pytest:** unit testing, API testing, pipeline testing, ML utility testing.
- **Ruff:** linting, formatting, code quality.

## 19. Deployment

- **Docker & Docker Compose:**
  - Next.js
  - FastAPI
  - PostgreSQL + PostGIS
  - Redis
  - Data / ML Pipeline
- **GitHub Actions:** Git Push → Tests → Lint → Build → Deploy

## 20. Arsitektur Sistem

```text
                 DATA SOURCES
                         │
       ┌─────────────────┴─────────────────┐
       │                                   │
     OpenAQ                               BMKG
       │                                   │
       └─────────────────┬─────────────────┘
                         ↓
                ┌─────────────────┐
                │  DATA PIPELINE  │
                │ Prefect + Polars│
                └────────┬────────┘
                         ↓
                ┌──────────────────┐
                │ PostgreSQL       │
                │ + PostGIS        │
                └────────┬─────────┘
                         │
            ┌────────────┼────────────┐
            ↓            ↓            ↓
        XGBoost   Isolation Forest   GIS
            │            │            │
            └────────────┼────────────┘
                         ↓
              ┌────────────────────┐
              │ AERIS INTELLIGENCE │
              │      ENGINE        │
              ├────────────────────┤
│ PM2.5 Forecast     │
              │ Anomaly            │
              │ Attribution        │
              │ Recommendation     │
              └──────────┬─────────┘
                         ↓
                      FastAPI
                         ↓
                       Redis
                         ↓
              ┌────────────────────┐
              │      NEXT.JS       │
              │     FRONTEND       │
              ├────────────────────┤
              │ Live Map           │
              │ Forecast           │
              │ Smart Alert        │
              │ Anomaly Analyzer   │
              │ Source Attribution │
              │ AI Brief           │
              └────────────────────┘
```

## 21. Final Technology Stack

- **Frontend:** Next.js + React + TypeScript
- **UI/Icons/Animation:** Tailwind CSS + shadcn/ui, Lucide React, Framer Motion
- **Maps/Charts:** Mapbox GL JS, Recharts
- **Backend & Validation:** FastAPI, Pydantic
- **Database:** PostgreSQL + PostGIS (Spatial), Redis (Cache)
- **Data Processing:** Polars + Pandas
- **Geospatial:** GeoPandas + Shapely
- **Machine Learning:** XGBoost (Forecasting), Isolation Forest (Anomaly), SHAP (Explainable AI), Scikit-learn
- **Pipeline & MLOps:** Prefect, MLflow, DVC
- **Testing/QA:** Pytest, Ruff
- **DevOps:** Docker, GitHub Actions
- **Design:** Figma
  *(Tidak ada Streamlit lagi. ✅)*

## 22. Development Roadmap

- **Phase 1 — Foundation:** Next.js, FastAPI, PostgreSQL+PostGIS, Docker, Auth, data ingestion, dan PM2.5 monitoring map.
- **Phase 2 — Machine Learning:** Data preprocessing, feature engineering, XGBoost PM2.5, evaluasi per horizon, Isolation Forest, SHAP, dan PM2.5 Forecasting Dashboard.
- **Phase 3 — Intelligence:** Pollution Event Detection, Smart Alert & Health Recommendations, Pollution Source Attribution, AI Air Quality Brief.
- **Phase 4 — Geospatial Intelligence:** Spatial pollution correlation analysis, Weather-pollution spatial clustering, Geographic anomaly mapping.
- **Phase 5 — MLOps & Scalability:** MLflow, DVC, Prefect, Redis, GitHub Actions, Monitoring.

## 23. Product Differentiator

AERIS bukan sekadar Air Quality Monitoring Website. AERIS menggunakan pendekatan:
Monitor → Predict → Explain → Personalize → Act

- **Monitor** → What is happening?
- **Predict** → What will happen?
- **Explain** → Why is it happening?
- **Personalize** → How does it affect me?
- **Act** → What should I do?

**AERIS AI-Powered Air Intelligence — Know Your Air. Protect Your Day.**
