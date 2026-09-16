from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AERIS API"
    app_version: str = "0.1.0"
    environment: str = "development"

    database_url: str
    redis_url: str

    frontend_origin: str = "http://localhost:3000"
    air_quality_stale_after_minutes: int = Field(default=180, ge=1)
    artifact_dir: str = Field(default="/models", validation_alias="MODEL_DIR")
    forecast_min_history_hours: int = Field(default=168, ge=24, le=720)
    forecast_max_observation_age_minutes: int = Field(default=180, ge=1)

    live_ingestion_enabled: bool = True
    live_ingestion_interval_minutes: int = Field(default=15, ge=5, le=1_440)
    live_ingestion_timeout_seconds: int = Field(default=20, ge=5, le=120)
    live_ingestion_regions: str = (
        "jakarta_pusat,jakarta_selatan,jakarta_timur,jakarta_barat,jakarta_utara"
    )
    open_meteo_air_quality_url: str = (
        "https://air-quality-api.open-meteo.com/v1/air-quality"
    )
    open_meteo_weather_url: str = "https://api.open-meteo.com/v1/forecast"

    jwt_secret_key: str = "development-only-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1_440)

    cache_enabled: bool = True
    cache_default_ttl_seconds: int = Field(default=30, ge=1, le=3_600)
    rate_limit_enabled: bool = True
    rate_limit_requests: int = Field(default=120, ge=1, le=10_000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3_600)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_production_security(self) -> None:
        """Reject unsafe JWT configuration before a production server can boot."""
        if not self.is_production():
            return
        if self.jwt_secret_key == "development-only-change-before-production":
            raise RuntimeError("JWT_SECRET_KEY must be changed in production")
        if len(self.jwt_secret_key) < 32:
            raise RuntimeError(
                "JWT_SECRET_KEY must be at least 32 characters in production"
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
