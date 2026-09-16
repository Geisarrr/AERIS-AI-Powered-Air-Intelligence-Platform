from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StationCreate(BaseModel):
    code: str
    name: str
    region: str
    latitude: float
    longitude: float


class StationUpdate(BaseModel):
    code: str | None = None
    name: str | None = None
    region: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class StationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    region: str
    latitude: float
    longitude: float
    created_at: datetime
