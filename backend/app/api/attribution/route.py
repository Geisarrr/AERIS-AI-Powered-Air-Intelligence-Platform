from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.attribution.schema import Pm25AttributionFactor, Pm25AttributionResponse
from app.api.intelligence_dependencies import get_intelligence_service
from app.services.intelligence import IntelligenceService
from app.services.pm25_forecast import ForecastStationNotFoundError

router = APIRouter(prefix="/attribution", tags=["Attribution"])


@router.get("", response_model=Pm25AttributionResponse)
async def get_pm25_attribution(
    service: Annotated[IntelligenceService, Depends(get_intelligence_service)],
    station_id: Annotated[int, Query(ge=1)],
    horizon_hours: Annotated[int, Query(ge=1, le=48)] = 24,
) -> Pm25AttributionResponse:
    """Return transparent heuristic drivers; this is not a SHAP explanation."""
    if horizon_hours not in {1, 6, 12, 24, 48}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="horizon_hours must be one of: 1, 6, 12, 24, 48",
        )
    try:
        result = await service.attribution(station_id, horizon_hours)
    except ForecastStationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Pm25AttributionResponse(
        station_id=result.station_id,
        horizon_hours=result.horizon_hours,
        predicted_pm25=result.predicted_pm25,
        factors=[
            Pm25AttributionFactor(
                feature=factor.feature,
                contribution=factor.contribution,
                direction=factor.direction,
                rationale=factor.rationale,
            )
            for factor in result.factors
        ],
        method="heuristic_proxy",
        model_attribution_available=False,
        forecast_available=result.forecast_available,
        source_observed_at=result.source_observed_at,
        source=result.source,
    )
