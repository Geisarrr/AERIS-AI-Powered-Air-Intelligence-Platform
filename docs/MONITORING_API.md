# Monitoring API

Base path: `/api`. All observation timestamps are ISO 8601 UTC timestamps.

## Observation feed

`GET /api/air-quality` returns observations newest first. It accepts these
optional filters:

- `station_id` — positive station ID.
- `region` — canonical station region, for example `jakarta_pusat`.
- `source` — provenance label, for example `aeris_v3_3_historical`.
- `start_at` and `end_at` — inclusive ISO 8601 timestamps with a UTC offset,
  for example `2026-08-01T00:00:00Z`.
- `limit` — `1` through `1000`, default `100`.
- `offset` — zero-based offset, default `0`.

Example:

```text
GET /api/air-quality?region=jakarta_pusat&source=aeris_v3_3_historical&limit=100&offset=0
```

The response contains `items` and explicit pagination metadata:

```json
{
  "items": [
    {
      "id": 11743,
      "station_id": 3,
      "pm25": 59.6,
      "recorded_at": "2026-08-26T05:00:00Z",
      "source": "aeris_v3_3_historical",
      "ingested_at": "2026-09-16T07:58:19Z"
    }
  ],
  "pagination": {
    "limit": 100,
    "offset": 0,
    "total": 11741,
    "has_more": true
  }
}
```

`recorded_at` is the observation time. `ingested_at` is the timestamp at
which the row was first persisted in AERIS. Historical rows that existed
before provenance was added were backfilled with the provenance-migration
timestamp.

## Latest station readings

`GET /api/air-quality/latest` returns the latest PM2.5 observation for every
matching station. It accepts `station_id`, `region`, and `source`.

Every result includes `source`, `ingested_at`, `age_minutes`,
`stale_after_minutes`, and `is_stale`. The age is calculated from
`recorded_at`, not from when the dataset was loaded.

## Freshness status

`GET /api/air-quality/freshness` accepts the same scope filters as `latest`:
`station_id`, `region`, and `source`. It returns one of:

- `fresh` — newest matching PM2.5 observation is within the configured age
  threshold.
- `stale` — data exists but is older than the threshold.
- `no_data` — no matching PM2.5 observation exists.

The default threshold is 180 minutes and can be changed through
`AIR_QUALITY_STALE_AFTER_MINUTES`.

At the current V3.3 load boundary, the source is explicitly labelled
`aeris_v3_3_historical`; it is historical training data and must be expected
to return `stale` until a live incremental ingestion source is connected.
