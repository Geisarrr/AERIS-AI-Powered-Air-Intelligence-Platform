from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.repositories.air_quality import AirQualityRepository
from app.repositories.station import StationRepository
from app.services.intelligence import IntelligenceService
from app.services.pm25_forecast import Pm25ForecastService


async def get_intelligence_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> IntelligenceService:
    """Build data-backed intelligence services using the request session."""
    air_quality_repository = AirQualityRepository(session)
    station_repository = StationRepository(session)
    forecast_service = Pm25ForecastService(air_quality_repository, station_repository)
    return IntelligenceService(
        air_quality_repository,
        station_repository,
        forecast_service,
        stale_after_minutes=settings.air_quality_stale_after_minutes,
    )
