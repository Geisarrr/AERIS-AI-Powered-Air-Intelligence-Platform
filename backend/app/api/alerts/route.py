from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.alerts.schema import AlertResponse
from app.api.intelligence_dependencies import get_intelligence_service
from app.services.intelligence import IntelligenceService

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertResponse])
async def get_alerts(
    service: Annotated[IntelligenceService, Depends(get_intelligence_service)],
    station_id: Annotated[int | None, Query(ge=1)] = None,
) -> list[AlertResponse]:
    """Return active threshold alerts for fresh PM2.5 observations only."""
    results = await service.alerts(station_id)
    return [
        AlertResponse(
            id=result.id,
            station_id=result.station_id,
            severity=result.severity,
            message=result.message,
            pm25=result.pm25,
            observed_at=result.observed_at,
            generated_at=result.generated_at,
            source=result.source,
            rule="pm25_threshold",
        )
        for result in results
    ]
