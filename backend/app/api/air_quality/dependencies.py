from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories.air_quality import AirQualityRepository
from app.services.air_quality import AirQualityService


async def get_air_quality_service(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AirQualityService:
    """Build the air-quality service using the request database session."""
    return AirQualityService(AirQualityRepository(session))
