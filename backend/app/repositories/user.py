from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import AlertSubscription, User, UserStationPreference


class UserRepository:
    """Persist users and their station/alert preferences."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def create(self, user: User) -> User:
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def set_role(self, user: User, role: str) -> User:
        user.role = role
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def get_preferences(self, user_id: int) -> list[UserStationPreference]:
        result = await self.session.execute(
            select(UserStationPreference)
            .options(selectinload(UserStationPreference.station))
            .where(UserStationPreference.user_id == user_id)
            .order_by(UserStationPreference.display_order, UserStationPreference.id)
        )
        return list(result.scalars().all())

    async def upsert_preference(
        self,
        *,
        user_id: int,
        station_id: int,
        is_favorite: bool,
        display_order: int,
    ) -> UserStationPreference:
        result = await self.session.execute(
            select(UserStationPreference).where(
                UserStationPreference.user_id == user_id,
                UserStationPreference.station_id == station_id,
            )
        )
        preference = result.scalar_one_or_none()
        if preference is None:
            preference = UserStationPreference(
                user_id=user_id,
                station_id=station_id,
                is_favorite=is_favorite,
                display_order=display_order,
            )
            self.session.add(preference)
        else:
            preference.is_favorite = is_favorite
            preference.display_order = display_order
        await self.session.commit()
        await self.session.refresh(preference, attribute_names=["station"])
        return preference

    async def delete_preference(self, user_id: int, station_id: int) -> bool:
        result = await self.session.execute(
            select(UserStationPreference).where(
                UserStationPreference.user_id == user_id,
                UserStationPreference.station_id == station_id,
            )
        )
        preference = result.scalar_one_or_none()
        if preference is None:
            return False
        await self.session.delete(preference)
        await self.session.commit()
        return True

    async def get_subscriptions(self, user_id: int) -> list[AlertSubscription]:
        result = await self.session.execute(
            select(AlertSubscription)
            .options(selectinload(AlertSubscription.station))
            .where(AlertSubscription.user_id == user_id)
            .order_by(AlertSubscription.id)
        )
        return list(result.scalars().all())

    async def upsert_subscription(
        self,
        *,
        user_id: int,
        station_id: int,
        minimum_severity: str,
        enabled: bool,
    ) -> AlertSubscription:
        result = await self.session.execute(
            select(AlertSubscription).where(
                AlertSubscription.user_id == user_id,
                AlertSubscription.station_id == station_id,
            )
        )
        subscription = result.scalar_one_or_none()
        if subscription is None:
            subscription = AlertSubscription(
                user_id=user_id,
                station_id=station_id,
                minimum_severity=minimum_severity,
                enabled=enabled,
            )
            self.session.add(subscription)
        else:
            subscription.minimum_severity = minimum_severity
            subscription.enabled = enabled
        await self.session.commit()
        await self.session.refresh(subscription, attribute_names=["station"])
        return subscription

    async def delete_subscription(self, user_id: int, station_id: int) -> bool:
        result = await self.session.execute(
            select(AlertSubscription).where(
                AlertSubscription.user_id == user_id,
                AlertSubscription.station_id == station_id,
            )
        )
        subscription = result.scalar_one_or_none()
        if subscription is None:
            return False
        await self.session.delete(subscription)
        await self.session.commit()
        return True
