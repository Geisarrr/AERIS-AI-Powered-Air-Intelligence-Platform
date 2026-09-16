from app.models.station import Station
from app.repositories.station import StationRepository


class StationService:
    """Provide station operations between the API and repository layers.

    Delegate persistence to the injected repository, which manages database
    access and transactions.
    """

    def __init__(self, repository: StationRepository) -> None:
        self.repository = repository

    async def get_all_stations(self) -> list[Station]:
        """Return all stations from the repository."""
        return await self.repository.get_all()

    async def get_station_by_id(self, station_id: int) -> Station | None:
        """Return the matching station, or None if it does not exist."""
        return await self.repository.get_by_id(station_id)

    async def create_station(self, station: Station) -> Station:
        """Persist a station and return the created instance."""
        return await self.repository.create(station)

    async def update_station(
        self,
        station_id: int,
        data: dict[str, str | float],
    ) -> Station | None:
        """Update a station and return it, or None if it does not exist."""
        return await self.repository.update(station_id, data)

    async def delete_station(self, station_id: int) -> bool:
        """Delete a station and return whether it existed."""
        return await self.repository.delete(station_id)
