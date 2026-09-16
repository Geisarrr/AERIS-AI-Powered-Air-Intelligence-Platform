from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.api.stations.schema import StationResponse

Severity = Literal["medium", "high", "critical"]


class StationPreferenceUpsert(BaseModel):
    station_id: int = Field(ge=1)
    is_favorite: bool = True
    display_order: int = Field(default=0, ge=0, le=1_000)


class StationPreferenceResponse(BaseModel):
    id: int
    station_id: int
    is_favorite: bool
    display_order: int
    created_at: datetime
    updated_at: datetime
    station: StationResponse


class AlertSubscriptionUpsert(BaseModel):
    station_id: int = Field(ge=1)
    minimum_severity: Severity = "medium"
    enabled: bool = True


class AlertSubscriptionResponse(BaseModel):
    id: int
    station_id: int
    minimum_severity: Severity
    enabled: bool
    created_at: datetime
    updated_at: datetime
    station: StationResponse
