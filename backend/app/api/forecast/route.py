from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.forecast.dependencies import get_pm25_forecast_service
from app.api.forecast.schema import Pm25ForecastResponse
from app.services.pm25_forecast import (
    ForecastStationNotFoundError,
    ForecastUnavailableError,
    Pm25ForecastService,
)

router = APIRouter(prefix="/forecast", tags=["Forecast"])


@router.get("", response_model=Pm25ForecastResponse)
async def get_pm25_forecast(
    station_id: Annotated[int, Query(ge=1)],
    service: Annotated[Pm25ForecastService, Depends(get_pm25_forecast_service)],
) -> Pm25ForecastResponse:
    """Run validated V3.4 models once enough fresh hourly history exists."""
    try:
        result = await service.forecast(station_id)
    except ForecastStationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ForecastUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return Pm25ForecastResponse(
        station_id=result.station_id,
        generated_at=result.generated_at,
        model_version=result.model_version,
        source_observed_at=result.source_observed_at,
        source=result.source,
        feature_completeness=result.feature_completeness,
        forecasts=list(result.forecasts),
    )
