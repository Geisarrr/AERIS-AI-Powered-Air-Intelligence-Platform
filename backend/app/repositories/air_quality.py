from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.air_quality import AirQuality
from app.models.station import Station


class AirQualityRepository:
    """Access air quality records using the supplied session, committing writes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _apply_filters(
        statement,
        *,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ):
        if region is not None:
            statement = statement.join(Station).where(Station.region == region)
        if station_id is not None:
            statement = statement.where(AirQuality.station_id == station_id)
        if source is not None:
            statement = statement.where(AirQuality.source == source)
        if start_at is not None:
            statement = statement.where(AirQuality.recorded_at >= start_at)
        if end_at is not None:
            statement = statement.where(AirQuality.recorded_at <= end_at)
        return statement

    async def get_page(
        self,
        *,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[AirQuality], int]:
        """Return a filtered, newest-first observation page and its total."""
        statement = self._apply_filters(
            select(AirQuality),
            station_id=station_id,
            region=region,
            source=source,
            start_at=start_at,
            end_at=end_at,
        )
        count_statement = self._apply_filters(
            select(func.count(AirQuality.id)),
            station_id=station_id,
            region=region,
            source=source,
            start_at=start_at,
            end_at=end_at,
        )
        result = await self.session.execute(
            statement.order_by(AirQuality.recorded_at.desc(), AirQuality.id.desc())
            .offset(offset)
            .limit(limit)
        )
        total = await self.session.scalar(count_statement)
        return list(result.scalars().all()), total or 0

    async def get_by_id(self, air_quality_id: int) -> AirQuality | None:
        return await self.session.get(AirQuality, air_quality_id)

    async def get_latest(
        self,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
    ) -> list[AirQuality]:
        """Return the most recent record for every matching station."""
        latest_rank = (
            select(
                AirQuality.id.label("air_quality_id"),
                func.row_number()
                .over(
                    partition_by=AirQuality.station_id,
                    order_by=(AirQuality.recorded_at.desc(), AirQuality.id.desc()),
                )
                .label("latest_rank"),
            )
            .where(AirQuality.pm25.is_not(None))
        )

        latest_rank = self._apply_filters(
            latest_rank,
            station_id=station_id,
            region=region,
            source=source,
        )

        latest_records = latest_rank.subquery()
        statement = (
            select(AirQuality)
            .join(
                latest_records,
                AirQuality.id == latest_records.c.air_quality_id,
            )
            .where(latest_records.c.latest_rank == 1)
            .order_by(AirQuality.station_id)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_freshness_record(
        self,
        *,
        station_id: int | None = None,
        region: str | None = None,
        source: str | None = None,
    ) -> AirQuality | None:
        """Return the latest observed PM2.5 row for API freshness reporting."""
        statement = self._apply_filters(
            select(AirQuality).where(AirQuality.pm25.is_not(None)),
            station_id=station_id,
            region=region,
            source=source,
        )
        result = await self.session.execute(
            statement.order_by(AirQuality.recorded_at.desc(), AirQuality.id.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_recent_by_station(
        self,
        station_id: int,
        *,
        start_at: datetime,
    ) -> list[AirQuality]:
        """Return a station's PM2.5 history in chronological order."""
        result = await self.session.execute(
            select(AirQuality)
            .where(
                AirQuality.station_id == station_id,
                AirQuality.pm25.is_not(None),
                AirQuality.recorded_at >= start_at,
            )
            .order_by(AirQuality.recorded_at, AirQuality.id)
        )
        return list(result.scalars().all())

    async def upsert_observations(self, observations: list[dict]) -> int:
        """Idempotently persist observations collected from one source batch."""
        if not observations:
            return 0

        statement = insert(AirQuality).values(observations)
        statement = statement.on_conflict_do_update(
            index_elements=[AirQuality.station_id, AirQuality.recorded_at],
            set_={
                "pm25": statement.excluded.pm25,
                "pm10": statement.excluded.pm10,
                "co": statement.excluded.co,
                "no2": statement.excluded.no2,
                "so2": statement.excluded.so2,
                "o3": statement.excluded.o3,
                "aqi": statement.excluded.aqi,
                "source": statement.excluded.source,
            },
        )
        await self.session.execute(statement)
        await self.session.commit()
        return len(observations)

    async def get_historical(
        self,
        station_id: int,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int = 500,
    ) -> list[AirQuality]:
        """Return an ascending time series for one station."""
        statement = select(AirQuality).where(AirQuality.station_id == station_id)

        if start_at is not None:
            statement = statement.where(AirQuality.recorded_at >= start_at)
        if end_at is not None:
            statement = statement.where(AirQuality.recorded_at <= end_at)

        statement = statement.order_by(AirQuality.recorded_at, AirQuality.id).limit(limit)
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def create(self, air_quality: AirQuality) -> AirQuality:
        self.session.add(air_quality)
        await self.session.commit()
        await self.session.refresh(air_quality)
        return air_quality

    async def update(
        self,
        air_quality_id: int,
        data: dict[str, int | float | str | datetime | None],
    ) -> AirQuality | None:
        """Update the supplied fields and return the record if it exists."""
        air_quality = await self.get_by_id(air_quality_id)
        if air_quality is None:
            return None

        for field, value in data.items():
            setattr(air_quality, field, value)

        await self.session.commit()
        await self.session.refresh(air_quality)
        return air_quality

    async def delete(self, air_quality_id: int) -> bool:
        air_quality = await self.get_by_id(air_quality_id)
        if air_quality is None:
            return False

        await self.session.delete(air_quality)
        await self.session.commit()
        return True
