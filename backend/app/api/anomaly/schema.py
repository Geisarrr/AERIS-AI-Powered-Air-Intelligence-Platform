from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Pm25AnomalyResponse(BaseModel):
    station_id: int
    observed_at: datetime
    pm25: float = Field(ge=0)
    baseline_pm25: float = Field(ge=0)
    anomaly_score: float
    is_anomaly: bool
    method: Literal["rolling_z_score"]
    source: str
    is_stale: bool
