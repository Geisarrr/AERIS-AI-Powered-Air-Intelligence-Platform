from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth.dependencies import get_current_user
from app.api.users.schema import (
    AlertSubscriptionResponse,
    AlertSubscriptionUpsert,
    StationPreferenceResponse,
    StationPreferenceUpsert,
)
from app.db.session import get_db
from app.models.user import User
from app.repositories.station import StationRepository
from app.repositories.user import UserRepository
from app.services.auth import UserNotFoundError
from app.services.user_preferences import UserPreferenceService

router = APIRouter(prefix="/users/me", tags=["Users"])


async def get_user_preference_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> UserPreferenceService:
    return UserPreferenceService(UserRepository(session), StationRepository(session))


@router.get("/preferences", response_model=list[StationPreferenceResponse])
async def get_station_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> list[StationPreferenceResponse]:
    return [
        _preference_response(value)
        for value in await service.get_preferences(current_user.id)
    ]


@router.put("/preferences", response_model=StationPreferenceResponse)
async def upsert_station_preference(
    data: StationPreferenceUpsert,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> StationPreferenceResponse:
    try:
        value = await service.save_preference(
            user_id=current_user.id,
            station_id=data.station_id,
            is_favorite=data.is_favorite,
            display_order=data.display_order,
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return _preference_response(value)


@router.delete("/preferences/{station_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_station_preference(
    station_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> None:
    if not await service.delete_preference(current_user.id, station_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Preference not found"
        )


@router.get("/alert-subscriptions", response_model=list[AlertSubscriptionResponse])
async def get_alert_subscriptions(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> list[AlertSubscriptionResponse]:
    return [
        _subscription_response(value)
        for value in await service.get_subscriptions(current_user.id)
    ]


@router.put("/alert-subscriptions", response_model=AlertSubscriptionResponse)
async def upsert_alert_subscription(
    data: AlertSubscriptionUpsert,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> AlertSubscriptionResponse:
    try:
        value = await service.save_subscription(
            user_id=current_user.id,
            station_id=data.station_id,
            minimum_severity=data.minimum_severity,
            enabled=data.enabled,
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return _subscription_response(value)


@router.delete(
    "/alert-subscriptions/{station_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_alert_subscription(
    station_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserPreferenceService, Depends(get_user_preference_service)],
) -> None:
    if not await service.delete_subscription(current_user.id, station_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Alert subscription not found"
        )


def _preference_response(value) -> StationPreferenceResponse:
    return StationPreferenceResponse(
        id=value.id,
        station_id=value.station_id,
        is_favorite=value.is_favorite,
        display_order=value.display_order,
        created_at=value.created_at,
        updated_at=value.updated_at,
        station=value.station,
    )


def _subscription_response(value) -> AlertSubscriptionResponse:
    return AlertSubscriptionResponse(
        id=value.id,
        station_id=value.station_id,
        minimum_severity=value.minimum_severity,
        enabled=value.enabled,
        created_at=value.created_at,
        updated_at=value.updated_at,
        station=value.station,
    )
