from app.models.user import AlertSubscription, UserStationPreference
from app.repositories.station import StationRepository
from app.repositories.user import UserRepository
from app.services.auth import UserNotFoundError


class UserPreferenceService:
    """Manage a user's station view preferences and alert subscriptions."""

    def __init__(
        self,
        user_repository: UserRepository,
        station_repository: StationRepository,
    ) -> None:
        self.user_repository = user_repository
        self.station_repository = station_repository

    async def get_preferences(self, user_id: int) -> list[UserStationPreference]:
        return await self.user_repository.get_preferences(user_id)

    async def save_preference(
        self,
        *,
        user_id: int,
        station_id: int,
        is_favorite: bool,
        display_order: int,
    ) -> UserStationPreference:
        await self._require_station(station_id)
        return await self.user_repository.upsert_preference(
            user_id=user_id,
            station_id=station_id,
            is_favorite=is_favorite,
            display_order=display_order,
        )

    async def delete_preference(self, user_id: int, station_id: int) -> bool:
        return await self.user_repository.delete_preference(user_id, station_id)

    async def get_subscriptions(self, user_id: int) -> list[AlertSubscription]:
        return await self.user_repository.get_subscriptions(user_id)

    async def save_subscription(
        self,
        *,
        user_id: int,
        station_id: int,
        minimum_severity: str,
        enabled: bool,
    ) -> AlertSubscription:
        await self._require_station(station_id)
        return await self.user_repository.upsert_subscription(
            user_id=user_id,
            station_id=station_id,
            minimum_severity=minimum_severity,
            enabled=enabled,
        )

    async def delete_subscription(self, user_id: int, station_id: int) -> bool:
        return await self.user_repository.delete_subscription(user_id, station_id)

    async def _require_station(self, station_id: int) -> None:
        if await self.station_repository.get_by_id(station_id) is None:
            raise UserNotFoundError("Station not found")
