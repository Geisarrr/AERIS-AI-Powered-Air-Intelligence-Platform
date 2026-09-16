from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.anomaly.schema import Pm25AnomalyResponse
from app.api.intelligence_dependencies import get_intelligence_service
from app.services.intelligence import IntelligenceService
from app.services.pm25_forecast import (
    ForecastStationNotFoundError,
    ForecastUnavailableError,
)

router = APIRouter(prefix="/anomaly", tags=["Anomaly"])


@router.get("", response_model=Pm25AnomalyResponse)
async def get_pm25_anomalies(
    station_id: Annotated[int, Query(ge=1)],
    service: Annotated[IntelligenceService, Depends(get_intelligence_service)],
) -> Pm25AnomalyResponse:
    """Score the latest PM2.5 point with a transparent rolling z-score."""
    try:
        result = await service.anomaly(station_id)
    except ForecastStationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ForecastUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return Pm25AnomalyResponse(
        station_id=result.station_id,
        observed_at=result.observed_at,
        pm25=result.pm25,
        baseline_pm25=result.baseline_pm25,
        anomaly_score=result.anomaly_score,
        is_anomaly=result.is_anomaly,
        method="rolling_z_score",
        source=result.source,
        is_stale=result.is_stale,
    )
