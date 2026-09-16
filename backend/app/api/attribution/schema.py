from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Pm25AttributionFactor(BaseModel):
    feature: str
    contribution: float
    direction: Literal["increases_risk", "decreases_risk", "neutral"]
    rationale: str


class Pm25AttributionResponse(BaseModel):
    station_id: int
    horizon_hours: Literal[1, 6, 12, 24, 48]
    predicted_pm25: float | None = None
    factors: list[Pm25AttributionFactor]
    method: Literal["heuristic_proxy"]
    model_attribution_available: bool
    forecast_available: bool
    source_observed_at: datetime
    source: str
