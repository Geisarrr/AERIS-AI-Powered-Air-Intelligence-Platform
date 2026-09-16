from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AirQualityCreate(BaseModel):
    station_id: int
    pm25: float | None = None
    pm10: float | None = None
    co: float | None = None
    no2: float | None = None
    so2: float | None = None
    o3: float | None = None
    aqi: float | None = None
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = Field(default="manual", min_length=1, max_length=100)


class AirQualityUpdate(BaseModel):
    station_id: int | None = None
    pm25: float | None = None
    pm10: float | None = None
    co: float | None = None
    no2: float | None = None
    so2: float | None = None
    o3: float | None = None
    aqi: float | None = None
    recorded_at: datetime | None = None
    source: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("station_id", "recorded_at", "source")
    @classmethod
    def reject_null_required_fields(
        cls,
        value: int | datetime | str | None,
    ) -> int | datetime | str:
        if value is None:
            raise ValueError("Field cannot be null; omit it to keep the current value")
        return value


class AirQualityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    pm25: float | None
    pm10: float | None
    co: float | None
    no2: float | None
    so2: float | None
    o3: float | None
    aqi: float | None
    recorded_at: datetime
    source: str
    ingested_at: datetime


class PaginationMetadata(BaseModel):
    limit: int
    offset: int
    total: int
    has_more: bool


class AirQualityPageResponse(BaseModel):
    items: list[AirQualityResponse]
    pagination: PaginationMetadata


class AirQualityLatestResponse(AirQualityResponse):
    age_minutes: float = Field(ge=0)
    stale_after_minutes: int = Field(ge=1)
    is_stale: bool


class AirQualityFreshnessResponse(BaseModel):
    status: Literal["fresh", "stale", "no_data"]
    latest_observed_at: datetime | None = None
    latest_ingested_at: datetime | None = None
    source: str | None = None
    age_minutes: float | None = Field(default=None, ge=0)
    stale_after_minutes: int = Field(ge=1)
    is_stale: bool
