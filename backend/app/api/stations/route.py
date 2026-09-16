from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth.dependencies import require_roles
from app.api.stations.schema import StationCreate, StationResponse, StationUpdate
from app.db.session import get_db
from app.models.station import Station
from app.models.user import User
from app.repositories.station import StationRepository
from app.services.station import StationService

router = APIRouter(prefix="/stations", tags=["Stations"])


async def get_station_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> StationService:
    """Build the station service using the injected database session."""
    repository = StationRepository(session)
    return StationService(repository)


@router.get("", response_model=list[StationResponse])
async def get_all_stations(
    service: Annotated[StationService, Depends(get_station_service)],
) -> list[Station]:
    """Return all stations through the service layer."""
    return await service.get_all_stations()


@router.get("/{station_id}", response_model=StationResponse)
async def get_station_by_id(
    station_id: int,
    service: Annotated[StationService, Depends(get_station_service)],
) -> Station:
    """Return the requested station through the service layer."""
    station = await service.get_station_by_id(station_id)
    if station is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Station not found",
        )
    return station


@router.post("", response_model=StationResponse)
async def create_station(
    data: StationCreate,
    service: Annotated[StationService, Depends(get_station_service)],
    _: Annotated[User, Depends(require_roles("admin"))],
) -> Station:
    """Create a station through the service layer."""
    station = Station(
        code=data.code,
        name=data.name,
        region=data.region,
        latitude=data.latitude,
        longitude=data.longitude,
    )
    return await service.create_station(station)


@router.put("/{station_id}", response_model=StationResponse)
async def update_station(
    station_id: int,
    data: StationUpdate,
    service: Annotated[StationService, Depends(get_station_service)],
    _: Annotated[User, Depends(require_roles("admin"))],
) -> Station:
    """Update supplied non-null station fields through the service layer."""
    station = await service.update_station(
        station_id,
        data.model_dump(exclude_unset=True, exclude_none=True),
    )
    if station is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Station not found",
        )
    return station


@router.delete("/{station_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_station(
    station_id: int,
    service: Annotated[StationService, Depends(get_station_service)],
    _: Annotated[User, Depends(require_roles("admin"))],
) -> None:
    """Delete the requested station through the service layer."""
    deleted = await service.delete_station(station_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Station not found",
        )
