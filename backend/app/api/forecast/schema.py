from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ForecastHorizon = Literal[1, 6, 12, 24, 48]


class Pm25ForecastPoint(BaseModel):
    horizon_hours: ForecastHorizon
    forecast_for: datetime
    predicted_pm25: float = Field(ge=0)


class Pm25ForecastResponse(BaseModel):
    station_id: int
    generated_at: datetime
    model_version: str
    source_observed_at: datetime
    source: str
    feature_completeness: float = Field(ge=0, le=1)
    forecasts: list[Pm25ForecastPoint]
