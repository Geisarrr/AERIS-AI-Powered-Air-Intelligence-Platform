from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AirQualityBriefResponse(BaseModel):
    station_id: int
    generated_at: datetime
    summary: str
    recommendation: str
    data_status: Literal["fresh", "stale", "no_data"]
    source: str | None = None
    forecast_available: bool
    forecast_pm25: float | None = None
    forecast_for: datetime | None = None
