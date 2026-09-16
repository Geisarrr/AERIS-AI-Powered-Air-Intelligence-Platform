from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AlertResponse(BaseModel):
    id: str
    station_id: int
    severity: Literal["low", "medium", "high", "critical"]
    message: str
    pm25: float | None = Field(default=None, ge=0)
    observed_at: datetime
    generated_at: datetime
    source: str
    rule: Literal["pm25_threshold"]
