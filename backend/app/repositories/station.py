from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.station import Station


class StationRepository:
    """Access stations using the supplied session, committing writes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all(self) -> list[Station]:
        result = await self.session.execute(select(Station).order_by(Station.id))
        return list(result.scalars().all())

    async def get_by_id(self, station_id: int) -> Station | None:
        return await self.session.get(Station, station_id)

    async def get_by_regions(self, regions: list[str]) -> list[Station]:
        """Return stations in the configured live-ingestion regions."""
        result = await self.session.execute(
            select(Station)
            .where(Station.region.in_(regions))
            .order_by(Station.id)
        )
        return list(result.scalars().all())

    async def create(self, station: Station) -> Station:
        self.session.add(station)
        await self.session.commit()
        await self.session.refresh(station)
        return station

    async def update(
        self,
        station_id: int,
        data: dict[str, str | float],
    ) -> Station | None:
        """Update the supplied fields and return the station if it exists."""
        station = await self.get_by_id(station_id)
        if station is None:
            return None

        for field, value in data.items():
            setattr(station, field, value)

        await self.session.commit()
        await self.session.refresh(station)
        return station

    async def delete(self, station_id: int) -> bool:
        station = await self.get_by_id(station_id)
        if station is None:
            return False

        await self.session.delete(station)
        await self.session.commit()
        return True
