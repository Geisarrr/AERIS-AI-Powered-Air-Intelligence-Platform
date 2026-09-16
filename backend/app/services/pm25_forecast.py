"""Runtime feature construction and serving for the exported PM2.5 models."""

from __future__ import annotations

import json
import math
import pickle
import warnings
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pandas as pd

from app.core.config import settings
from app.models.station import Station
from app.repositories.air_quality import AirQualityRepository
from app.repositories.station import StationRepository

HORIZONS = (1, 6, 12, 24, 48)
JAKARTA_TIMEZONE = ZoneInfo("Asia/Jakarta")
WEATHER_VARIABLES = (
    "temperature_2m,relative_humidity_2m,precipitation,surface_pressure,"
    "wind_speed_10m,wind_direction_10m,boundary_layer_height,dew_point_2m,"
    "cloud_cover,cloud_cover_low,shortwave_radiation,wind_gusts_10m,"
    "wind_speed_100m,wind_direction_100m"
)


class ForecastUnavailableError(RuntimeError):
    """The request is valid but there is not enough safe input data yet."""


class ForecastStationNotFoundError(RuntimeError):
    """Raised when the requested station does not exist."""


@dataclass(frozen=True)
class ForecastPoint:
    horizon_hours: int
    forecast_for: datetime
    predicted_pm25: float


@dataclass(frozen=True)
class ForecastResult:
    station_id: int
    generated_at: datetime
    model_version: str
    source_observed_at: datetime
    source: str
    feature_completeness: float
    forecasts: tuple[ForecastPoint, ...]


@dataclass(frozen=True)
class LoadedModel:
    model: Any
    features: tuple[str, ...]
    version: str


class Pm25ModelRegistry:
    """Load only validated, user-provided local model artifacts once per process."""

    _models: dict[int, LoadedModel] | None = None

    @classmethod
    def get_models(cls) -> dict[int, LoadedModel]:
        if cls._models is None:
            cls._models = cls._load_models()
        return cls._models

    @staticmethod
    def _load_models() -> dict[int, LoadedModel]:
        model_dir = Path(settings.artifact_dir)
        metadata_path = model_dir / "feature_schema (1).json"
        if not metadata_path.is_file():
            raise ForecastUnavailableError(
                f"Feature schema is unavailable in configured MODEL_DIR: {model_dir}"
            )

        schema = json.loads(metadata_path.read_text(encoding="utf-8"))
        expected_features = tuple(str(value) for value in schema.get("features", []))
        if len(expected_features) != int(schema.get("feature_count", 0)):
            raise ForecastUnavailableError("Model feature schema is internally inconsistent")

        models: dict[int, LoadedModel] = {}
        for horizon in HORIZONS:
            artifact_path = model_dir / f"aeris_pm25_forecast_{horizon}h.pkl"
            if not artifact_path.is_file():
                raise ForecastUnavailableError(f"Model artifact is missing: {artifact_path.name}")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with artifact_path.open("rb") as artifact_file:
                    artifact = pickle.load(artifact_file)

            if not isinstance(artifact, dict) or artifact.get("horizon") != horizon:
                raise ForecastUnavailableError(
                    f"Model artifact failed horizon validation: {artifact_path.name}"
                )
            model = artifact.get("model")
            features = tuple(str(value) for value in artifact.get("features", []))
            if model is None or features != expected_features:
                raise ForecastUnavailableError(
                    f"Model artifact failed feature-contract validation: {artifact_path.name}"
                )
            models[horizon] = LoadedModel(
                model=model,
                features=features,
                version=str(artifact.get("version", "unknown")),
            )
        return models


class OpenMeteoWeatherClient:
    """Get weather history and forecast values required by the feature contract."""

    async def get_weather_frame(self, station: Station) -> pd.DataFrame:
        timeout = httpx.Timeout(settings.live_ingestion_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                settings.open_meteo_weather_url,
                params={
                    "latitude": station.latitude,
                    "longitude": station.longitude,
                    "hourly": WEATHER_VARIABLES,
                    "past_hours": 24,
                    "forecast_hours": 48,
                    "timezone": "UTC",
                },
            )
        response.raise_for_status()
        hourly = response.json().get("hourly")
        if not isinstance(hourly, dict) or not hourly.get("time"):
            raise ForecastUnavailableError("Weather provider did not return hourly forecast data")

        frame = pd.DataFrame(hourly)
        frame["time"] = pd.to_datetime(frame["time"], utc=True, errors="coerce")
        frame = frame.dropna(subset=["time"]).set_index("time").sort_index()
        return frame


def as_float(value: object) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return math.nan
    return numeric if math.isfinite(numeric) else math.nan


def wind_component(speed: float, direction_degrees: float, axis: str) -> float:
    if not math.isfinite(speed) or not math.isfinite(direction_degrees):
        return math.nan
    radians = math.radians(direction_degrees)
    if axis == "u":
        return -speed * math.sin(radians)
    return -speed * math.cos(radians)


def vapour_pressure_deficit(temperature: float, humidity: float) -> float:
    if not math.isfinite(temperature) or not math.isfinite(humidity):
        return math.nan
    saturation_pressure = 0.6108 * math.exp((17.27 * temperature) / (temperature + 237.3))
    return saturation_pressure * (1 - humidity / 100)


class Pm25ForecastService:
    """Serve model forecasts only when current input history is complete enough."""

    def __init__(
        self,
        air_quality_repository: AirQualityRepository,
        station_repository: StationRepository,
    ) -> None:
        self.air_quality_repository = air_quality_repository
        self.station_repository = station_repository
        self.weather_client = OpenMeteoWeatherClient()

    async def forecast(self, station_id: int) -> ForecastResult:
        station = await self.station_repository.get_by_id(station_id)
        if station is None:
            raise ForecastStationNotFoundError(f"Station {station_id} was not found")

        generated_at = datetime.now(timezone.utc)
        history_start = generated_at - timedelta(
            hours=settings.forecast_min_history_hours + 4
        )
        observations = await self.air_quality_repository.get_recent_by_station(
            station_id,
            start_at=history_start,
        )
        hourly_history, latest_observed_at, latest_source = self._hourly_history(
            observations,
            generated_at,
        )
        try:
            weather = await self.weather_client.get_weather_frame(station)
        except httpx.HTTPError as exc:
            raise ForecastUnavailableError(
                "Weather forecast input is temporarily unavailable"
            ) from exc
        models = Pm25ModelRegistry.get_models()
        feature_values = self._build_features(hourly_history, weather, latest_observed_at)

        first_model = models[HORIZONS[0]]
        completeness = sum(
            math.isfinite(as_float(feature_values[name])) for name in first_model.features
        ) / len(first_model.features)
        if completeness < 0.75:
            raise ForecastUnavailableError(
                "Live inputs do not meet the minimum model-feature completeness (75%)"
            )

        input_frame = pd.DataFrame(
            [[feature_values[name] for name in first_model.features]],
            columns=list(first_model.features),
        )
        forecasts = tuple(
            ForecastPoint(
                horizon_hours=horizon,
                forecast_for=latest_observed_at + timedelta(hours=horizon),
                predicted_pm25=max(
                    0.0,
                    round(float(models[horizon].model.predict(input_frame)[0]), 2),
                ),
            )
            for horizon in HORIZONS
        )
        versions = {model.version for model in models.values()}
        model_version = versions.pop() if len(versions) == 1 else "mixed-artifact-version"
        return ForecastResult(
            station_id=station_id,
            generated_at=generated_at,
            model_version=model_version,
            source_observed_at=latest_observed_at,
            source=latest_source,
            feature_completeness=round(completeness, 4),
            forecasts=forecasts,
        )

    @staticmethod
    def _hourly_history(
        observations: list,
        generated_at: datetime,
    ) -> tuple[pd.DataFrame, datetime, str]:
        if not observations:
            raise ForecastUnavailableError("No PM2.5 history is available for this station")

        raw = pd.DataFrame(
            [
                {
                    "recorded_at": observation.recorded_at,
                    "pm25": observation.pm25,
                    "pm10": observation.pm10,
                    "source": observation.source,
                }
                for observation in observations
            ]
        )
        raw["recorded_at"] = pd.to_datetime(raw["recorded_at"], utc=True)
        raw = raw.sort_values("recorded_at")
        latest = raw.iloc[-1]
        latest_observed_at = latest["recorded_at"].to_pydatetime()
        age_minutes = (generated_at - latest_observed_at).total_seconds() / 60
        if age_minutes > settings.forecast_max_observation_age_minutes:
            raise ForecastUnavailableError(
                "Newest PM2.5 input is stale; wait for live ingestion before forecasting"
            )

        raw["hour"] = raw["recorded_at"].dt.floor("h")
        hourly = raw.groupby("hour", as_index=True).agg({"pm25": "last", "pm10": "last"})
        latest_hour = hourly.index.max()
        required_index = pd.date_range(
            end=latest_hour,
            periods=settings.forecast_min_history_hours + 1,
            freq="h",
            tz="UTC",
        )
        hourly = hourly.reindex(required_index)
        if hourly["pm25"].isna().any():
            raise ForecastUnavailableError(
                "Forecast requires contiguous hourly PM2.5 history for "
                f"{settings.forecast_min_history_hours} hours"
            )
        return hourly, latest_hour.to_pydatetime(), str(latest["source"])

    @staticmethod
    def _build_features(
        history: pd.DataFrame,
        weather: pd.DataFrame,
        observed_at: datetime,
    ) -> dict[str, float]:
        models = Pm25ModelRegistry.get_models()
        features = models[HORIZONS[0]].features
        values: dict[str, float] = {feature: math.nan for feature in features}
        as_of = pd.Timestamp(observed_at)
        if as_of.tzinfo is None:
            as_of = as_of.tz_localize("UTC")
        else:
            as_of = as_of.tz_convert("UTC")

        def set_value(name: str, value: object) -> None:
            if name in values:
                values[name] = as_float(value)

        def history_value(column: str, hours_ago: int = 0) -> float:
            timestamp = as_of - pd.Timedelta(hours=hours_ago)
            if timestamp not in history.index:
                return math.nan
            return as_float(history.loc[timestamp, column])

        def weather_value(column: str, timestamp: pd.Timestamp) -> float:
            if timestamp not in weather.index or column not in weather.columns:
                return math.nan
            return as_float(weather.loc[timestamp, column])

        current_pm25 = history_value("pm25")
        current_pm10 = history_value("pm10")
        set_value("pm10", current_pm10)

        current_weather = {
            column: weather_value(column, as_of)
            for column in WEATHER_VARIABLES.split(",")
        }
        for column, value in current_weather.items():
            set_value(column, value)

        local_time = as_of.tz_convert(JAKARTA_TIMEZONE)
        hour_local = local_time.hour
        day_of_week = local_time.dayofweek
        month = local_time.month
        set_value("hour_local", hour_local)
        set_value("dayofweek_local", day_of_week)
        set_value("month_local", month)
        set_value("is_weekend", int(day_of_week >= 5))
        set_value("hour_sin", math.sin(2 * math.pi * hour_local / 24))
        set_value("hour_cos", math.cos(2 * math.pi * hour_local / 24))
        set_value("dow_sin", math.sin(2 * math.pi * day_of_week / 7))
        set_value("dow_cos", math.cos(2 * math.pi * day_of_week / 7))
        set_value("month_sin", math.sin(2 * math.pi * month / 12))
        set_value("month_cos", math.cos(2 * math.pi * month / 12))
        set_value("rush_hour_flag", int(hour_local in {7, 8, 9, 16, 17, 18, 19}))
        set_value("night_flag", int(hour_local < 6 or hour_local >= 20))

        for lag in (1, 3, 6, 12, 24, 48, 72, 168):
            set_value(f"pm25_lag_{lag}h", history_value("pm25", lag))
        for lag in (1, 6, 12, 24, 48):
            set_value(f"pm10_lag_{lag}h", history_value("pm10", lag))

        pm25_series = history["pm25"].astype(float)
        pm10_series = history["pm10"].astype(float)
        for window in (3, 6, 12, 24, 72, 168):
            set_value(f"pm25_roll_mean_{window}h", pm25_series.tail(window).mean())
        set_value("pm25_roll_std_6h", pm25_series.tail(6).std(ddof=0))
        set_value("pm25_roll_std_24h", pm25_series.tail(24).std(ddof=0))
        set_value("pm25_roll_min_24h", pm25_series.tail(24).min())
        set_value("pm25_roll_max_24h", pm25_series.tail(24).max())
        set_value("pm10_roll_mean_24h", pm10_series.tail(24).mean())
        set_value("pm10_roll_std_24h", pm10_series.tail(24).std(ddof=0))
        set_value("pm25_ema_12h", pm25_series.ewm(span=12, adjust=False).mean().iloc[-1])
        set_value("pm25_ema_24h", pm25_series.ewm(span=24, adjust=False).mean().iloc[-1])
        set_value("pm25_history_count_24h", pm25_series.tail(24).count())
        set_value("pm25_history_count_168h", pm25_series.tail(168).count())
        for lag in (1, 3, 6, 24):
            set_value(f"pm25_change_{lag}h", current_pm25 - history_value("pm25", lag))

        past_pm25 = pm25_series.tail(168)
        baseline_mean = as_float(past_pm25.mean())
        baseline_std = as_float(past_pm25.std(ddof=0))
        set_value("station_pm25_past_mean", baseline_mean)
        set_value("station_pm25_past_std", baseline_std)
        set_value("pm25_vs_station_baseline", current_pm25 - baseline_mean)
        set_value("pm25_outlier_flag", int(abs(current_pm25 - baseline_mean) > 3 * baseline_std))
        set_value("pm10_outlier_flag", int(current_pm10 > pm10_series.tail(168).mean() + 3 * pm10_series.tail(168).std(ddof=0)))
        set_value("pm25_high_event_flag_250", int(current_pm25 >= 250))
        set_value("pm10_high_event_flag_300", int(current_pm10 >= 300))

        wind_10 = current_weather["wind_speed_10m"]
        wind_direction_10 = current_weather["wind_direction_10m"]
        wind_100 = current_weather["wind_speed_100m"]
        wind_direction_100 = current_weather["wind_direction_100m"]
        boundary_layer_height = current_weather["boundary_layer_height"]
        wind_u_10 = wind_component(wind_10, wind_direction_10, "u")
        wind_v_10 = wind_component(wind_10, wind_direction_10, "v")
        wind_u_100 = wind_component(wind_100, wind_direction_100, "u")
        wind_v_100 = wind_component(wind_100, wind_direction_100, "v")
        ventilation_index = wind_10 * boundary_layer_height
        stagnation_index = 1 / max(wind_10, 0.1) if math.isfinite(wind_10) else math.nan
        set_value("wind_u_10m", wind_u_10)
        set_value("wind_v_10m", wind_v_10)
        set_value("wind_u_100m", wind_u_100)
        set_value("wind_v_100m", wind_v_100)
        set_value("wind_speed_shear_100m_10m", wind_100 - wind_10)
        set_value("ventilation_index", ventilation_index)
        set_value("blh_inverse_index", 1 / max(boundary_layer_height, 1) if math.isfinite(boundary_layer_height) else math.nan)
        set_value("stagnation_index", stagnation_index)
        set_value("wind_stagnation_flag", int(math.isfinite(wind_10) and wind_10 < 2))
        set_value(
            "humidity_temperature_interaction",
            current_weather["relative_humidity_2m"] * current_weather["temperature_2m"],
        )

        for column in (
            "temperature_2m",
            "relative_humidity_2m",
            "surface_pressure",
            "wind_speed_10m",
            "boundary_layer_height",
        ):
            for lag in (3, 6, 24):
                set_value(
                    f"{column}_change_{lag}h",
                    current_weather[column] - weather_value(column, as_of - pd.Timedelta(hours=lag)),
                )

        weather_missing = any(not math.isfinite(value) for value in current_weather.values())
        set_value("weather_missing_flag", int(weather_missing))
        current_vpd = vapour_pressure_deficit(
            current_weather["temperature_2m"],
            current_weather["relative_humidity_2m"],
        )
        forecast_weather_names = (
            "temperature_2m",
            "relative_humidity_2m",
            "surface_pressure",
            "wind_speed_10m",
            "wind_direction_10m",
            "boundary_layer_height",
            "dew_point_2m",
            "cloud_cover",
            "precipitation",
            "shortwave_radiation",
        )
        for horizon in HORIZONS:
            forecast_time = as_of + pd.Timedelta(hours=horizon)
            forecast_weather = {
                name: weather_value(name, forecast_time) for name in WEATHER_VARIABLES.split(",")
            }
            for name in forecast_weather_names:
                set_value(f"{name}_forecast_{horizon}h", forecast_weather[name])
            if horizon == 1:
                set_value(
                    "forecast_available_1h",
                    int(math.isfinite(forecast_weather["temperature_2m"])),
                )
            for name in (
                "temperature_2m",
                "relative_humidity_2m",
                "surface_pressure",
                "wind_speed_10m",
                "boundary_layer_height",
                "precipitation",
                "dew_point_2m",
            ):
                set_value(
                    f"{name}_forecast_delta_{horizon}h",
                    forecast_weather[name] - current_weather.get(name, math.nan),
                )
            forecast_vpd = vapour_pressure_deficit(
                forecast_weather["temperature_2m"],
                forecast_weather["relative_humidity_2m"],
            )
            set_value(f"vapour_pressure_deficit_forecast_delta_{horizon}h", forecast_vpd - current_vpd)
            forecast_u = wind_component(
                forecast_weather["wind_speed_10m"],
                forecast_weather["wind_direction_10m"],
                "u",
            )
            forecast_v = wind_component(
                forecast_weather["wind_speed_10m"],
                forecast_weather["wind_direction_10m"],
                "v",
            )
            forecast_ventilation = (
                forecast_weather["wind_speed_10m"] * forecast_weather["boundary_layer_height"]
            )
            forecast_stagnation = (
                1 / max(forecast_weather["wind_speed_10m"], 0.1)
                if math.isfinite(forecast_weather["wind_speed_10m"])
                else math.nan
            )
            set_value(f"wind_u_10m_forecast_{horizon}h", forecast_u)
            set_value(f"wind_v_10m_forecast_{horizon}h", forecast_v)
            set_value(f"ventilation_index_forecast_{horizon}h", forecast_ventilation)
            set_value(f"ventilation_delta_{horizon}h", forecast_ventilation - ventilation_index)
            set_value(f"stagnation_index_forecast_{horizon}h", forecast_stagnation)
            accumulation = int(
                math.isfinite(forecast_weather["wind_speed_10m"])
                and math.isfinite(forecast_weather["relative_humidity_2m"])
                and forecast_weather["wind_speed_10m"] < 2
                and forecast_weather["relative_humidity_2m"] >= 80
            )
            set_value(f"pollution_accumulation_forecast_{horizon}h", accumulation)

        set_value(
            "pollution_accumulation_flag",
            int(math.isfinite(wind_10) and wind_10 < 2 and current_weather["relative_humidity_2m"] >= 80),
        )
        set_value("pollution_dispersion_flag", int(math.isfinite(wind_10) and wind_10 >= 5))
        return values
