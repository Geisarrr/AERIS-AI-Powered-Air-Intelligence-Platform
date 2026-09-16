from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.air_quality.dependencies import get_air_quality_service
from app.api.air_quality.schema import AirQualityResponse
from app.models.air_quality import AirQuality
from app.services.air_quality import AirQualityService


router = APIRouter(prefix="/historical", tags=["Historical"])


def require_aware_datetime(value: datetime | None, field_name: str) -> None:
    """Require an offset-aware timestamp when the optional filter is supplied."""
    if value is not None and (value.tzinfo is None or value.utcoffset() is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field_name} must include a UTC offset, for example Z",
        )


@router.get("", response_model=list[AirQualityResponse])
async def get_historical_air_quality(
    station_id: Annotated[int, Query(ge=1)],
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=5_000)] = 500,
) -> list[AirQuality]:
    """Return one station's PM2.5 time series in chronological order."""
    require_aware_datetime(start_at, "start_at")
    require_aware_datetime(end_at, "end_at")
    if start_at is not None and end_at is not None and start_at > end_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_at must be earlier than or equal to end_at",
        )

    return await service.get_historical_air_quality(
        station_id=station_id,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
    )
