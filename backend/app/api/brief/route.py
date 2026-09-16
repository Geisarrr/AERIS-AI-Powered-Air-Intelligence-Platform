from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.brief.schema import AirQualityBriefResponse
from app.api.intelligence_dependencies import get_intelligence_service
from app.services.intelligence import IntelligenceService
from app.services.pm25_forecast import ForecastStationNotFoundError

router = APIRouter(prefix="/brief", tags=["Brief"])


@router.get("", response_model=AirQualityBriefResponse)
async def get_air_quality_brief(
    service: Annotated[IntelligenceService, Depends(get_intelligence_service)],
    station_id: Annotated[int, Query(ge=1)],
) -> AirQualityBriefResponse:
    """Generate a concise PM2.5 status brief, including data freshness."""
    try:
        result = await service.brief(station_id)
    except ForecastStationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return AirQualityBriefResponse(
        station_id=result.station_id,
        generated_at=result.generated_at,
        summary=result.summary,
        recommendation=result.recommendation,
        data_status=result.data_status,
        source=result.source,
        forecast_available=result.forecast_available,
        forecast_pm25=result.forecast_pm25,
        forecast_for=result.forecast_for,
    )
