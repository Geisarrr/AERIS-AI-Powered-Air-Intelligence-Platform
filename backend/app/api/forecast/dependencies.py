from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.air_quality import AirQualityRepository
from app.repositories.station import StationRepository
from app.services.pm25_forecast import Pm25ForecastService


async def get_pm25_forecast_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Pm25ForecastService:
    """Build the PM2.5 model service with request-scoped repositories."""
    return Pm25ForecastService(
        AirQualityRepository(session),
        StationRepository(session),
    )
