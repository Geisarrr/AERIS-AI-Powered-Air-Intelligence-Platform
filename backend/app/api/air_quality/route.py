from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.air_quality.dependencies import get_air_quality_service
from app.api.air_quality.schema import (
    AirQualityCreate,
    AirQualityFreshnessResponse,
    AirQualityLatestResponse,
    AirQualityPageResponse,
    AirQualityResponse,
    AirQualityUpdate,
    PaginationMetadata,
)
from app.api.auth.dependencies import require_roles
from app.core.cache import (
    get_cached_json,
    invalidate_cache_namespace,
    set_cached_json,
)
from app.models.air_quality import AirQuality
from app.models.user import User
from app.services.air_quality import AirQualityService

router = APIRouter(prefix="/air-quality", tags=["Air Quality"])


def validate_time_range(start_at: datetime | None, end_at: datetime | None) -> None:
    """Validate optional API time filters before querying PostgreSQL."""
    for value, name in ((start_at, "start_at"), (end_at, "end_at")):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{name} must include a UTC offset, for example Z",
            )
    if start_at is not None and end_at is not None and start_at > end_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_at must be earlier than or equal to end_at",
        )


@router.get("", response_model=AirQualityPageResponse)
async def get_all_air_quality(
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    station_id: Annotated[int | None, Query(ge=1)] = None,
    region: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    source: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=1_000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AirQualityPageResponse:
    """Return filtered PM2.5 observations with explicit pagination metadata."""
    validate_time_range(start_at, end_at)
    items, total = await service.get_air_quality_page(
        station_id=station_id,
        region=region,
        source=source,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
        offset=offset,
    )
    return AirQualityPageResponse(
        items=items,
        pagination=PaginationMetadata(
            limit=limit,
            offset=offset,
            total=total,
            has_more=offset + len(items) < total,
        ),
    )


@router.get("/latest", response_model=list[AirQualityLatestResponse])
async def get_latest_air_quality(
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    station_id: Annotated[int | None, Query(ge=1)] = None,
    region: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    source: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> list[AirQualityLatestResponse]:
    """Return the latest PM2.5 reading for every matching station."""
    cache_key = {"station_id": station_id, "region": region, "source": source}
    cached = await get_cached_json("monitoring-latest", cache_key)
    if cached is not None:
        return [AirQualityLatestResponse.model_validate(item) for item in cached]
    result = await service.get_latest_air_quality(
        station_id=station_id,
        region=region,
        source=source,
    )
    await set_cached_json(
        "monitoring-latest",
        cache_key,
        [item.model_dump(mode="json") for item in result],
    )
    return result


@router.get("/freshness", response_model=AirQualityFreshnessResponse)
async def get_air_quality_freshness(
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    station_id: Annotated[int | None, Query(ge=1)] = None,
    region: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    source: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> AirQualityFreshnessResponse:
    """Report source and staleness of the newest matching PM2.5 observation."""
    cache_key = {"station_id": station_id, "region": region, "source": source}
    cached = await get_cached_json("monitoring-freshness", cache_key)
    if cached is not None:
        return AirQualityFreshnessResponse.model_validate(cached)
    result = await service.get_freshness(
        station_id=station_id,
        region=region,
        source=source,
    )
    await set_cached_json(
        "monitoring-freshness", cache_key, result.model_dump(mode="json")
    )
    return result


@router.get("/{air_quality_id}", response_model=AirQualityResponse)
async def get_air_quality_by_id(
    air_quality_id: int,
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
) -> AirQuality:
    """Return the requested air quality record through the service layer."""
    air_quality = await service.get_air_quality_by_id(air_quality_id)
    if air_quality is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Air quality record not found",
        )
    return air_quality


@router.post("", response_model=AirQualityResponse)
async def create_air_quality(
    data: AirQualityCreate,
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    _: Annotated[User, Depends(require_roles("admin", "analyst"))],
) -> AirQuality:
    """Create an air quality record through the service layer."""
    air_quality = AirQuality(**data.model_dump(exclude_unset=True))
    result = await service.create_air_quality(air_quality)
    await invalidate_cache_namespace("monitoring-latest")
    await invalidate_cache_namespace("monitoring-freshness")
    return result


@router.put("/{air_quality_id}", response_model=AirQualityResponse)
async def update_air_quality(
    air_quality_id: int,
    data: AirQualityUpdate,
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    _: Annotated[User, Depends(require_roles("admin", "analyst"))],
) -> AirQuality:
    """Update supplied fields, allowing nullable measurements to be cleared."""
    air_quality = await service.update_air_quality(
        air_quality_id,
        data.model_dump(exclude_unset=True),
    )
    if air_quality is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Air quality record not found",
        )
    await invalidate_cache_namespace("monitoring-latest")
    await invalidate_cache_namespace("monitoring-freshness")
    return air_quality


@router.delete("/{air_quality_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_air_quality(
    air_quality_id: int,
    service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    _: Annotated[User, Depends(require_roles("admin", "analyst"))],
) -> None:
    """Delete the requested air quality record through the service layer."""
    deleted = await service.delete_air_quality(air_quality_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Air quality record not found",
        )
    await invalidate_cache_namespace("monitoring-latest")
    await invalidate_cache_namespace("monitoring-freshness")
