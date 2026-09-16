# Live ingestion and PM2.5 intelligence

## Live ingestion worker

The `ingestion` Docker Compose service runs one collection immediately and
then repeats at `LIVE_INGESTION_INTERVAL_MINUTES` (default: 15 minutes). It
upserts one current condition for each region in `LIVE_INGESTION_REGIONS`.

The default provider is Open-Meteo's Air Quality API, labelled in AERIS as
`open_meteo_cams_model_nowcast`. This is a current CAMS model condition, not a
ground-sensor measurement. The source label is deliberately preserved in every
stored row and API response. A measured source such as OpenAQ must be added as
a distinct provider rather than being passed off as the default source.

The worker is safe to restart: records are unique on `(station_id, recorded_at)`
and are upserted. Relevant configuration is in `backend/.env.example`.

## Forecast serving

`GET /api/forecast?station_id={id}` loads the five local V3.4 XGBoost model
artifacts for horizons +1, +6, +12, +24, and +48 hours. The endpoint validates
the exported 221-feature schema before it runs a model.

Forecasting intentionally returns HTTP 503 until all of these are true:

- a PM2.5 record is newer than `FORECAST_MAX_OBSERVATION_AGE_MINUTES`;
- there is a contiguous lookback of `FORECAST_MIN_HISTORY_HOURS` (default 168)
  hours plus the current hourly PM2.5 value; and
- live weather input is available from Open-Meteo.

This prevents a forecast that bridges the gap between the historical V3.3 load
and newly ingested live data. The response exposes `source_observed_at`,
`source`, and `feature_completeness` for auditability.

## Intelligence endpoints

All intelligence endpoints are data-backed and return a normal response or an
actionable 404/503; none use the former placeholder 501 response.

| Endpoint | Current method | Important limitation |
| --- | --- | --- |
| `GET /api/anomaly?station_id=` | Rolling z-score against recent PM2.5 observations | An evaluated Isolation Forest artifact has not been exported. |
| `GET /api/alerts?station_id=` | Active fresh-data PM2.5 threshold rules: medium 35, high 55, critical 125 µg/m³ | Alerts are computed at request time; notification delivery and durable user acknowledgement are future work. |
| `GET /api/attribution?station_id=&horizon_hours=` | Heuristic proxy factors from PM2.5 trend, baseline, and PM10 ratio | Explicitly labelled `heuristic_proxy`; it is not SHAP. |
| `GET /api/brief?station_id=` | Freshness-aware PM2.5 summary and general exposure recommendation | A +24h forecast is included only after the forecast readiness checks pass. |

The separate source, method, and availability fields are part of the contract:
the frontend must not label a heuristic proxy as model/SHAP attribution, or a
CAMS nowcast as a sensor observation.
