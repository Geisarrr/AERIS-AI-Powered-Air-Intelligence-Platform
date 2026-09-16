"""Scheduled ingestion of live, modelled air-quality conditions."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from app.core.cache import close_redis, initialise_redis, invalidate_cache_namespace
from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.models.station import Station
from app.repositories.air_quality import AirQualityRepository
from app.repositories.station import StationRepository

logger = logging.getLogger(__name__)

LIVE_SOURCE = "open_meteo_cams_model_nowcast"
CURRENT_VARIABLES = (
    "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,us_aqi"
)


class LiveIngestionError(RuntimeError):
    """Raised when a provider response cannot be safely ingested."""


@dataclass(frozen=True)
class LiveIngestionResult:
    stations_requested: int
    observations_upserted: int
    failures: tuple[str, ...]


def configured_regions() -> list[str]:
    return [
        region.strip()
        for region in settings.live_ingestion_regions.split(",")
        if region.strip()
    ]


def parse_provider_timestamp(value: str) -> datetime:
    """Open-Meteo returns an ISO value without an offset for timezone=UTC."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class OpenMeteoAirQualityClient:
    """Fetch current CAMS air-quality model values for a target station."""

    async def fetch_current(
        self,
        client: httpx.AsyncClient,
        station: Station,
    ) -> dict:
        response = await client.get(
            settings.open_meteo_air_quality_url,
            params={
                "latitude": station.latitude,
                "longitude": station.longitude,
                "current": CURRENT_VARIABLES,
                "timezone": "UTC",
            },
        )
        response.raise_for_status()
        payload = response.json()
        current = payload.get("current")
        if not isinstance(current, dict):
            raise LiveIngestionError(
                "Provider response does not contain current conditions"
            )

        observed_at = parse_provider_timestamp(str(current.get("time", "")))
        if observed_at > datetime.now(timezone.utc) + timedelta(minutes=10):
            raise LiveIngestionError(
                "Provider current-condition timestamp is in the future"
            )

        pm25 = current.get("pm2_5")
        if pm25 is None or float(pm25) < 0:
            raise LiveIngestionError(
                "Provider current-condition PM2.5 is missing or invalid"
            )

        def nullable_number(field: str) -> float | None:
            value = current.get(field)
            return None if value is None else float(value)

        return {
            "station_id": station.id,
            "recorded_at": observed_at,
            "pm25": float(pm25),
            "pm10": nullable_number("pm10"),
            "co": nullable_number("carbon_monoxide"),
            "no2": nullable_number("nitrogen_dioxide"),
            "so2": nullable_number("sulphur_dioxide"),
            "o3": nullable_number("ozone"),
            "aqi": nullable_number("us_aqi"),
            "source": LIVE_SOURCE,
        }


class LiveAirQualityIngestionService:
    """Collect and upsert current air-quality conditions for AERIS stations."""

    def __init__(self) -> None:
        self.provider = OpenMeteoAirQualityClient()

    async def run_once(self) -> LiveIngestionResult:
        """Fetch one live value per configured station and upsert valid results."""
        if not settings.live_ingestion_enabled:
            return LiveIngestionResult(0, 0, ("Live ingestion is disabled",))

        async with AsyncSessionLocal() as session:
            station_repository = StationRepository(session)
            stations = await station_repository.get_by_regions(configured_regions())

            timeout = httpx.Timeout(settings.live_ingestion_timeout_seconds)
            async with httpx.AsyncClient(timeout=timeout) as client:
                fetched = await asyncio.gather(
                    *(self._fetch_station(client, station) for station in stations),
                    return_exceptions=True,
                )

            observations: list[dict] = []
            failures: list[str] = []
            for station, result in zip(stations, fetched, strict=True):
                if isinstance(result, Exception):
                    failures.append(f"station_id={station.id}: {result}")
                else:
                    observations.append(result)

            upserted = await AirQualityRepository(session).upsert_observations(
                observations
            )
            if upserted:
                await invalidate_cache_namespace("monitoring-latest")
                await invalidate_cache_namespace("monitoring-freshness")
            return LiveIngestionResult(len(stations), upserted, tuple(failures))

    async def _fetch_station(
        self,
        client: httpx.AsyncClient,
        station: Station,
    ) -> dict:
        try:
            return await self.provider.fetch_current(client, station)
        except (httpx.HTTPError, TypeError, ValueError, LiveIngestionError) as exc:
            raise LiveIngestionError(str(exc)) from exc


async def run_ingestion_forever() -> None:
    """Run one initial collection, then repeat on the configured interval."""
    service = LiveAirQualityIngestionService()
    await initialise_redis()
    try:
        while True:
            result = await service.run_once()
            if result.failures:
                logger.warning(
                    "Live ingestion completed with failures: requested=%s upserted=%s failures=%s",
                    result.stations_requested,
                    result.observations_upserted,
                    "; ".join(result.failures),
                )
            else:
                logger.info(
                    "Live ingestion completed: requested=%s upserted=%s",
                    result.stations_requested,
                    result.observations_upserted,
                )
            await asyncio.sleep(settings.live_ingestion_interval_minutes * 60)
    finally:
        await close_redis()
        await engine.dispose()
