from datetime import datetime, timezone

from app.api.air_quality.schema import (
    AirQualityFreshnessResponse,
    AirQualityLatestResponse,
    AirQualityResponse,
)
from app.core.config import settings
from app.models.air_quality import AirQuality
from app.repositories.air_quality import AirQualityRepository


class AirQualityService:
    """Provide air quality operations between the API and repository layers.

    Delegate persistence to the injected repository, which manages database
    access and transactions.
    """

    def __init__(self, repository: AirQualityRepository) -> None:
        self.repository = repository

    async def get_air_quality_page(
        self,
        **filters,
    ) -> tuple[list[AirQuality], int]:
        """Return a filtered observation page and its total row count."""
        return await self.repository.get_page(**filters)

    async def get_air_quality_by_id(self, air_quality_id: int) -> AirQuality | None:
        """Return the matching record, or None if it does not exist."""
        return await self.repository.get_by_id(air_quality_id)

    async def get_latest_air_quality(
        self,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
    ) -> list[AirQualityLatestResponse]:
        """Return the newest reading for every matching station."""
        records = await self.repository.get_latest(station_id, region, source)
        return [self._as_latest_response(record) for record in records]

    async def get_freshness(
        self,
        *,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
    ) -> AirQualityFreshnessResponse:
        """Report whether the newest PM2.5 observation is within the freshness SLA."""
        record = await self.repository.get_freshness_record(
            station_id=station_id,
            region=region,
            source=source,
        )
        if record is None:
            return AirQualityFreshnessResponse(
                status="no_data",
                stale_after_minutes=settings.air_quality_stale_after_minutes,
                is_stale=True,
            )

        latest = self._as_latest_response(record)
        return AirQualityFreshnessResponse(
            status="stale" if latest.is_stale else "fresh",
            latest_observed_at=record.recorded_at,
            latest_ingested_at=record.ingested_at,
            source=record.source,
            age_minutes=latest.age_minutes,
            stale_after_minutes=latest.stale_after_minutes,
            is_stale=latest.is_stale,
        )

    @staticmethod
    def _as_latest_response(record: AirQuality) -> AirQualityLatestResponse:
        """Add time-relative freshness fields to a persisted observation."""
        observed_at = record.recorded_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=timezone.utc)
        age_minutes = max(
            0.0,
            (datetime.now(timezone.utc) - observed_at).total_seconds() / 60,
        )
        stale_after_minutes = settings.air_quality_stale_after_minutes
        base_response = AirQualityResponse.model_validate(record)
        return AirQualityLatestResponse(
            **base_response.model_dump(),
            age_minutes=round(age_minutes, 2),
            stale_after_minutes=stale_after_minutes,
            is_stale=age_minutes > stale_after_minutes,
        )

    async def get_historical_air_quality(
        self,
        station_id: int,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int = 500,
    ) -> list[AirQuality]:
        """Return a bounded chronological series for one station."""
        return await self.repository.get_historical(
            station_id=station_id,
            start_at=start_at,
            end_at=end_at,
            limit=limit,
        )

    async def create_air_quality(self, air_quality: AirQuality) -> AirQuality:
        """Persist an air quality record and return the created instance."""
        return await self.repository.create(air_quality)

    async def update_air_quality(
        self,
        air_quality_id: int,
        data: dict[str, int | float | str | datetime | None],
    ) -> AirQuality | None:
        """Update a record and return it, or None if it does not exist."""
        return await self.repository.update(air_quality_id, data)

    async def delete_air_quality(self, air_quality_id: int) -> bool:
        """Delete an air quality record and return whether it existed."""
        return await self.repository.delete(air_quality_id)
